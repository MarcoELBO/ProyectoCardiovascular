# -*- coding: utf-8 -*-
"""
hornear.py - Convierte la anatomia (geometria.py) en texturas para el material de Unreal.

Salidas (carpeta texturas/):
  T_VasosRojos_A.png  (RGBA 16 bits)  R=dist. a la pared  G=coord. de flujo  B=offset lateral  A=radio
  T_VasosRojos_B.png  (RGBA 8 bits)   R=arteria  G=pulmonar  B=microvaso  A=region
  T_VasosAzules_A/B   igual para la sangre desoxigenada
  T_Organos_A.png     (RGBA 8 bits, campos de distancia) R=pulmones G=cerebro B=higado A=rinones
  T_Organos_B.png     R=intestino G=bazo B=musculos A=silueta del cuerpo
Tambien escribe datos.json (puntos de pulso con su distancia al corazon, etc.) y una vista previa.
"""
import json
import math
import os
import sys
import time

import numpy as np
import png
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geometria as G   # noqa: E402
import corazon as C     # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'texturas')
PREV = os.path.join(BASE, 'referencias', 'previas')
os.makedirs(OUT, exist_ok=True)
os.makedirs(PREV, exist_ok=True)

W, H = G.W, G.H
M_MIN, M_RANGE = -16.0, 64.0     # dist. a la pared codificada en [-16, 48] px
LAT_RANGE = 64.0                 # offset lateral en [-32, 32] px


# ------------------------------------------------------------------------------------------
# Mascaras de organos y silueta
# ------------------------------------------------------------------------------------------
def mascara_poligono(pts, ss=4):
    poly = G.poligono_suave(pts)
    im = Image.new('L', (W * ss, H * ss), 0)
    ImageDraw.Draw(im).polygon([(float(x) * ss, float(y) * ss) for x, y in poly], fill=255)
    im = im.resize((W, H), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255.0


def sdf_de_mascara(m):
    inside = m > 0.5
    d_out = ndi.distance_transform_edt(~inside)
    d_in = ndi.distance_transform_edt(inside)
    return (d_out - d_in).astype(np.float32)


def silueta():
    im = np.array(Image.open(os.path.join(BASE, 'referencias', 'T_SiluetaManiqui.png')).convert('L')).astype(int)
    m = im >= 30
    m = ndi.binary_opening(m, structure=np.ones((7, 7)))
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m)
    sizes = ndi.sum(m, lab, range(1, n + 1))
    return lab == (int(np.argmax(sizes)) + 1)


# ------------------------------------------------------------------------------------------
# Construccion del arbol vascular completo
# ------------------------------------------------------------------------------------------
def construir(org):
    rng = np.random.default_rng(7)
    vasos = G.arterias_sistemicas() + G.venas_sistemicas() + G.vasos_pulmonares()
    por_nombre = {v.nombre: v for v in vasos}

    def fin(nombre):
        return por_nombre[nombre].pts[-1]

    def dir_fin(nombre):
        p = np.array(por_nombre[nombre].pts)
        d = p[-1] - p[-2]
        return d / (np.linalg.norm(d) + 1e-9)

    def arbol(prefijo, raiz_vaso, mascara, n_att, red, arteria, pulmonar, region, r_raiz=None,
              seed=0, paso=5.0, inf=55.0, kill=9.0, r_hoja=0.85, desde=None, direccion=None):
        r = np.random.default_rng(seed)
        p0 = desde if desde is not None else fin(raiz_vaso)
        d0 = direccion if direccion is not None else dir_fin(raiz_vaso)
        if r_raiz is None:
            r_raiz = float(por_nombre[raiz_vaso].r[-1])
        cad = G.colonizar(p0, d0, mascara, n_att, r, paso=paso, radio_inf=inf, radio_muerte=kill,
                          r_raiz=r_raiz, r_hoja=r_hoja)
        nuevos = G.arbol_a_vasos(prefijo, cad, raiz_vaso, red, arteria, pulmonar, region)
        vasos.extend(nuevos)
        for v in nuevos:
            por_nombre[v.nombre] = v

    pul_i = org['pulmon_izq'] > 0.5
    pul_d = org['pulmon_der'] > 0.5
    xx = np.arange(W)[None, :]
    # Pulmones: arterias (azul) y venas (roja) entrelazadas
    arbol('pa_i', 'pulmonar_izq', pul_i, 340, 'azul', True, True, G.R_PULMON, seed=11, r_hoja=0.8)
    arbol('pa_d', 'pulmonar_der', pul_d, 360, 'azul', True, True, G.R_PULMON, seed=12, r_hoja=0.8)
    arbol('pv_si', 'pulm_vena_sup_izq', pul_i & (xx < 505), 170, 'roja', False, True, G.R_PULMON, seed=13, r_hoja=0.8)
    arbol('pv_ii', 'pulm_vena_inf_izq', pul_i & (xx >= 495), 170, 'roja', False, True, G.R_PULMON, seed=14, r_hoja=0.8)
    arbol('pv_sd', 'pulm_vena_sup_der', pul_d & (xx < 505), 180, 'roja', False, True, G.R_PULMON, seed=15, r_hoja=0.8)
    arbol('pv_id', 'pulm_vena_inf_der', pul_d & (xx >= 495), 180, 'roja', False, True, G.R_PULMON, seed=16, r_hoja=0.8)
    # Cerebro
    cer = org['cerebro'] > 0.5
    yy = np.arange(H)[:, None]
    arbol('acm_d', 'cerebral_media_der', cer & (yy > 548), 120, 'roja', True, False, G.R_CABEZA, seed=21)
    arbol('acm_i', 'cerebral_media_izq', cer & (yy < 532), 120, 'roja', True, False, G.R_CABEZA, seed=22)
    arbol('aca_d', 'cerebral_anterior_der', cer & (yy >= 540) & (yy < 575) & (xx < 250), 40, 'roja', True, False,
          G.R_CABEZA, seed=23)
    arbol('aca_i', 'cerebral_anterior_izq', cer & (yy < 540) & (yy > 505) & (xx < 250), 40, 'roja', True, False,
          G.R_CABEZA, seed=24)
    arbol('vcer_d', 'seno_sagital', cer & (yy > 546), 90, 'azul', False, False, G.R_CABEZA, seed=25,
          desde=(240, 543), direccion=(0.0, 1.0), r_raiz=2.2)
    arbol('vcer_i', 'seno_sagital', cer & (yy < 534), 90, 'azul', False, False, G.R_CABEZA, seed=26,
          desde=(240, 537), direccion=(0.0, -1.0), r_raiz=2.2)
    # Rinones
    arbol('ren_ai', 'renal_izq', org['rinon_izq'] > 0.5, 45, 'roja', True, False, G.R_ABDOMEN, seed=31, paso=4, inf=35,
          kill=6)
    arbol('ren_ad', 'renal_der', org['rinon_der'] > 0.5, 45, 'roja', True, False, G.R_ABDOMEN, seed=32, paso=4, inf=35,
          kill=6)
    arbol('ren_vi', 'renal_vena_izq', org['rinon_izq'] > 0.5, 40, 'azul', False, False, G.R_ABDOMEN, seed=33, paso=4,
          inf=35, kill=6)
    arbol('ren_vd', 'renal_vena_der', org['rinon_der'] > 0.5, 40, 'azul', False, False, G.R_ABDOMEN, seed=34, paso=4,
          inf=35, kill=6)
    # Higado y bazo
    hig = org['higado'] > 0.5
    arbol('hep_a', 'hepatica_comun', hig, 90, 'roja', True, False, G.R_ABDOMEN, seed=41)
    arbol('hep_v1', 'hepatica_vena_1', hig & (yy > 600), 60, 'azul', False, False, G.R_ABDOMEN, seed=42)
    arbol('hep_v2', 'hepatica_vena_2', hig & (yy > 560) & (xx > 630), 50, 'azul', False, False, G.R_ABDOMEN, seed=43)
    arbol('hep_v3', 'hepatica_vena_3', hig & (yy < 560), 40, 'azul', False, False, G.R_ABDOMEN, seed=44)
    baz = org['bazo'] > 0.5
    arbol('baz_a', 'esplenica', baz, 20, 'roja', True, False, G.R_ABDOMEN, seed=45, paso=4, inf=30, kill=6)
    arbol('baz_v', 'esplenica_vena', baz, 20, 'azul', False, False, G.R_ABDOMEN, seed=46, paso=4, inf=30, kill=6)
    # Intestino
    inte = org['intestino'] > 0.5
    arbol('ams', 'mesenterica_superior', inte & (yy > 470), 150, 'roja', True, False, G.R_ABDOMEN, seed=51)
    arbol('ami', 'mesenterica_inferior', inte & (yy <= 500), 70, 'roja', True, False, G.R_ABDOMEN, seed=52)
    arbol('vms', 'mesenterica_sup_vena', inte & (yy > 500), 140, 'azul', False, False, G.R_ABDOMEN, seed=53)
    # Musculos de las extremidades (ramas finas)
    for lado, reg_p, reg_b in (('izq', G.R_PIERNA_I, G.R_BRAZO_I), ('der', G.R_PIERNA_D, G.R_BRAZO_D)):
        arbol('mus_' + lado, 'femoral_profunda_' + lado, org['musculo_muslo_' + lado] > 0.5, 55, 'roja', True,
              False, reg_p, seed=61 if lado == 'izq' else 62, r_hoja=0.8)
        arbol('pan_' + lado, 'tibial_posterior_' + lado, org['musculo_pantorrilla_' + lado] > 0.5, 30, 'roja', True,
              False, reg_p, seed=63 if lado == 'izq' else 64, r_hoja=0.8,
              desde=(1440, 500 if lado == 'izq' else 580), direccion=(1.0, 0.0), r_raiz=2.0)
        arbol('bic_' + lado, 'braquial_' + lado, org['musculo_brazo_' + lado] > 0.5, 25, 'roja', True, False, reg_b,
              seed=65 if lado == 'izq' else 66, r_hoja=0.8, desde=(560, 309 if lado == 'izq' else 771),
              direccion=(1.0, 0.0), r_raiz=1.8)
    return vasos, por_nombre


def ordenar_y_medir(vasos, por_nombre):
    """Muestrea cada vaso y calcula la distancia al corazon a lo largo del arbol."""
    for v in vasos:
        G.muestrear(v)
    hecho = set()
    pendientes = list(vasos)
    vueltas = 0
    while pendientes and vueltas < 50:
        vueltas += 1
        resto = []
        for v in pendientes:
            if v.padre is None:
                seg = np.linalg.norm(np.diff(v.poly, axis=0), axis=1)
                v.dist = np.concatenate([[0.0], np.cumsum(seg)])
                hecho.add(v.nombre)
            elif v.padre in hecho:
                p = por_nombre[v.padre]
                d = np.linalg.norm(p.poly - v.poly[0], axis=1)
                i = int(np.argmin(d))
                d0 = p.dist[i] + d[i]
                seg = np.linalg.norm(np.diff(v.poly, axis=0), axis=1)
                v.dist = d0 + np.concatenate([[0.0], np.cumsum(seg)])
                hecho.add(v.nombre)
            else:
                resto.append(v)
        pendientes = resto
    if pendientes:
        raise RuntimeError('Vasos sin padre valido: ' + ', '.join(v.nombre for v in pendientes[:10]))


# ------------------------------------------------------------------------------------------
# Rasterizado de cada red (nearest-wall)
# ------------------------------------------------------------------------------------------
def rasterizar(vasos, red):
    best = np.full((H, W), 1e9, np.float32)
    s_m = np.zeros((H, W), np.float32)
    lat = np.zeros((H, W), np.float32)
    rad = np.zeros((H, W), np.float32)
    art = np.zeros((H, W), np.float32)
    pul = np.zeros((H, W), np.float32)
    mic = np.zeros((H, W), np.float32)
    reg = np.zeros((H, W), np.float32)
    for v in vasos:
        if v.red != red:
            continue
        P = v.poly
        R = v.rad
        if v.arteria:
            S = v.dist
        else:
            S = G.SMAX - v.dist
        alcance = 48.0 if v.orden == 0 else 30.0
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]
            ra, rb = R[i], R[i + 1]
            x0 = int(math.floor(min(a[0], b[0]) - max(ra, rb) - alcance))
            x1 = int(math.ceil(max(a[0], b[0]) + max(ra, rb) + alcance))
            y0 = int(math.floor(min(a[1], b[1]) - max(ra, rb) - alcance))
            y1 = int(math.ceil(max(a[1], b[1]) + max(ra, rb) + alcance))
            x0, y0 = max(x0, 0), max(y0, 0)
            x1, y1 = min(x1, W - 1), min(y1, H - 1)
            if x1 < x0 or y1 < y0:
                continue
            ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1].astype(np.float32)
            xs += 0.5
            ys += 0.5
            ba = b - a
            L2 = float(ba @ ba) + 1e-9
            t = np.clip(((xs - a[0]) * ba[0] + (ys - a[1]) * ba[1]) / L2, 0.0, 1.0)
            cx = a[0] + t * ba[0]
            cy = a[1] + t * ba[1]
            dx = xs - cx
            dy = ys - cy
            d = np.sqrt(dx * dx + dy * dy)
            r = ra + (rb - ra) * t
            m = d - r
            blk = best[y0:y1 + 1, x0:x1 + 1]
            upd = m < blk
            if not np.any(upd):
                continue
            cross = ba[0] * dy - ba[1] * dx
            sgn = np.where(cross >= 0, 1.0, -1.0)
            blk[upd] = m[upd]
            s_m[y0:y1 + 1, x0:x1 + 1][upd] = (S[i] + (S[i + 1] - S[i]) * t)[upd]
            lat[y0:y1 + 1, x0:x1 + 1][upd] = (sgn * d)[upd]
            rad[y0:y1 + 1, x0:x1 + 1][upd] = r[upd]
            art[y0:y1 + 1, x0:x1 + 1][upd] = 1.0 if v.arteria else 0.0
            pul[y0:y1 + 1, x0:x1 + 1][upd] = 1.0 if v.pulmonar else 0.0
            mic[y0:y1 + 1, x0:x1 + 1][upd] = 1.0 if v.orden else 0.0
            reg[y0:y1 + 1, x0:x1 + 1][upd] = float(v.region)
    return dict(m=best, s=s_m, lat=lat, r=rad, art=art, pul=pul, mic=mic, reg=reg)


def guardar_png16(path, canales):
    arr = np.stack([np.clip(c, 0, 1) for c in canales], -1)
    u16 = np.round(arr * 65535.0).astype(np.uint16)
    rows = u16.reshape(H, W * 4)
    with open(path, 'wb') as f:
        png.Writer(width=W, height=H, greyscale=False, alpha=True, bitdepth=16).write(f, rows)


def guardar_png8(path, canales):
    arr = np.stack([np.clip(c, 0, 1) for c in canales], -1)
    Image.fromarray(np.round(arr * 255).astype(np.uint8), 'RGBA').save(path)


def codificar_red(campos, nombre):
    far = campos['m'] > 1e8
    m = np.where(far, M_MIN + M_RANGE, campos['m'])
    A = [(m - M_MIN) / M_RANGE, campos['s'] / G.S_ESCALA, campos['lat'] / LAT_RANGE + 0.5, campos['r'] / 32.0]
    B = [campos['art'], campos['pul'], campos['mic'], campos['reg'] / 7.0]
    guardar_png16(os.path.join(OUT, f'T_{nombre}_A.png'), A)
    guardar_png8(os.path.join(OUT, f'T_{nombre}_B.png'), B)


# ------------------------------------------------------------------------------------------
# Vista previa estatica (para revisar la anatomia sin Unreal)
# ------------------------------------------------------------------------------------------
def vista_previa(rojo, azul, org, cuerpo, ruta, zoom=False):
    img = np.zeros((H, W, 3), np.float32)
    img += cuerpo[..., None] * np.array([0.07, 0.07, 0.08])
    for k, col in (('pulmon_izq', (0.35, 0.55, 0.9)), ('pulmon_der', (0.35, 0.55, 0.9)),
                   ('cerebro', (0.8, 0.6, 0.9)), ('higado', (0.6, 0.25, 0.2)), ('rinon_izq', (0.9, 0.4, 0.3)),
                   ('rinon_der', (0.9, 0.4, 0.3)), ('intestino', (0.8, 0.6, 0.4)), ('bazo', (0.6, 0.2, 0.4))):
        sd = org['sd_' + k]
        edge = np.clip(1.0 - np.abs(sd) / 1.2, 0, 1)
        fill = np.clip(0.5 - sd, 0, 1) * 0.10
        img += (edge * 0.5 + fill)[..., None] * np.array(col)
    for campos, col in ((azul, np.array([0.15, 0.4, 1.0])), (rojo, np.array([1.0, 0.12, 0.1]))):
        m = campos['m']
        core = np.clip(0.5 - m, 0, 1)
        r = np.maximum(campos['r'], 0.5)
        tube = np.clip(1.0 - (np.abs(campos['lat']) / r) ** 2, 0, 1) * 0.6 + 0.4
        glow = np.exp(-np.maximum(m, 0) / 5.0) * 0.35 * (m < 40)
        a = np.clip(core + glow, 0, 1)
        c = col[None, None, :] * (core * tube + glow)[..., None]
        img = img * (1 - core[..., None] * 0.85) + c
    if not zoom:
        C.render_preview(img, G.HEART_C, G.HEART_S)
    else:
        C.render_preview(img, G.HEART_ZOOM_C, G.HEART_ZOOM_S)
    for nombre, p in G.PULSOS:
        x, y = int(p[0]), int(p[1])
        img[y - 1:y + 2, x - 1:x + 2] = (1, 1, 0.3)
    Image.fromarray(np.round(np.clip(img, 0, 1) * 255).astype(np.uint8)).save(ruta)


def main():
    t0 = time.time()
    cuerpo = silueta()
    org = {}
    for k, pts in G.ORGANOS.items():
        org[k] = mascara_poligono(pts)
    for k in list(org.keys()):
        org['sd_' + k] = sdf_de_mascara(org[k])
    print(f'organos listos {time.time() - t0:.1f}s')

    vasos, por_nombre = construir(org)
    ordenar_y_medir(vasos, por_nombre)
    print(f'{len(vasos)} vasos ({sum(1 for v in vasos if v.orden)} microvasos) {time.time() - t0:.1f}s')

    rojo = rasterizar(vasos, 'roja')
    azul = rasterizar(vasos, 'azul')
    print(f'rasterizado {time.time() - t0:.1f}s')
    codificar_red(rojo, 'VasosRojos')
    codificar_red(azul, 'VasosAzules')

    def enc(sd):
        return (np.clip(sd, -32, 32) + 32) / 64.0
    sd = lambda k: org['sd_' + k]
    pulmones = np.minimum(sd('pulmon_izq'), sd('pulmon_der'))
    rinones = np.minimum(sd('rinon_izq'), sd('rinon_der'))
    musc = np.minimum.reduce([sd(k) for k in G.ORGANOS if k.startswith('musculo_')])
    sd_cuerpo = sdf_de_mascara(cuerpo.astype(np.float32))
    guardar_png8(os.path.join(OUT, 'T_Organos_A.png'),
                 [enc(pulmones), enc(sd('cerebro')), enc(sd('higado')), enc(rinones)])
    guardar_png8(os.path.join(OUT, 'T_Organos_B.png'),
                 [enc(sd('intestino')), enc(sd('bazo')), enc(musc), enc(sd_cuerpo)])

    # datos para el shader: distancia de cada punto de pulso al corazon por el arbol arterial
    datos = {'pulsos': []}
    for nombre, p in G.PULSOS:
        x, y = int(p[0]), int(p[1])
        datos['pulsos'].append(dict(nombre=nombre, x=p[0], y=p[1], dist_px=float(rojo['s'][y, x]),
                                    m=float(rojo['m'][y, x])))
    with open(os.path.join(OUT, 'datos.json'), 'w', encoding='utf-8') as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)

    vista_previa(rojo, azul, org, cuerpo, os.path.join(PREV, 'previa_vasos.png'))
    print(f'listo {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
