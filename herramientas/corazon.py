# -*- coding: utf-8 -*-
"""
corazon.py - Geometria del corazon (corte de 4 camaras) en coordenadas locales.

u = hacia la IZQUIERDA del paciente, v = caudal (hacia los pies). 1 unidad = 80 px in situ.
Estos mismos numeros se escriben como constantes en el shader HLSL de Unreal
(ver generar_shader.py), asi que la vista previa de Python y la proyeccion coinciden.
"""
import math

import numpy as np

# Cavidades: centro, radios (u, v), giro (rad), grosor de pared
CAMARAS = {
    'AD': dict(c=(-0.72, -0.16), r=(0.33, 0.40), th=0.00, pared=0.065),   # auricula derecha
    'VD': dict(c=(-0.24, 0.40), r=(0.50, 0.34), th=0.55, pared=0.085),    # ventriculo derecho
    'AI': dict(c=(0.18, -0.50), r=(0.38, 0.23), th=-0.15, pared=0.065),   # auricula izquierda
    'VI': dict(c=(0.40, 0.34), r=(0.29, 0.58), th=-0.62, pared=0.17),     # ventriculo izquierdo
}
# Punto fijo de cada cavidad al contraerse (cerca del anillo valvular)
ANCLAS = {'AD': (-0.55, 0.05), 'VD': (-0.42, 0.10), 'AI': (0.24, -0.30), 'VI': (0.22, -0.12)}

# Canales que unen cavidades (forman parte de la sangre): camara, p0, p1, radio
CANALES = [
    ('AD', (-0.66, -0.04), (-0.44, 0.24), 0.115),   # auricula der -> ventriculo der (tricuspide)
    ('AI', (0.21, -0.40), (0.31, -0.02), 0.115),    # auricula izq -> ventriculo izq (mitral)
    ('VI', (0.20, 0.06), (-0.20, -0.47), 0.095),    # tracto de salida izq -> valvula aortica
    ('VD', (-0.06, 0.16), (0.02, -0.60), 0.095),    # tracto de salida der -> valvula pulmonar
]

# Valvulas: centro del anillo, direccion del flujo, semiancho del orificio, largo de valva
VALVULAS = {
    'tricuspide': dict(c=(-0.53, 0.12), n=(0.55, 0.62), w=0.115, L=0.15, tipo='av'),
    'mitral': dict(c=(0.27, -0.22), n=(0.20, 0.85), w=0.115, L=0.15, tipo='av'),
    'aortica': dict(c=(-0.20, -0.47), n=(-0.20, -1.0), w=0.095, L=0.085, tipo='sl'),
    'pulmonar': dict(c=(0.02, -0.60), n=(0.22, -1.0), w=0.095, L=0.085, tipo='sl'),
}

# Grandes vasos que dibuja el propio shader del corazon: puntos, radio de luz, color
VASOS_C = [
    ('aorta', [(-0.20, -0.47), (-0.33, -0.74), (-0.42, -1.00), (-0.35, -1.25), (-0.15, -1.38),
               (0.08, -1.30), (0.15, -1.08), (0.14, -0.62)], 0.12, 'roja'),
    ('tronco_pulmonar', [(0.02, -0.60), (0.10, -0.85), (0.12, -0.95)], 0.105, 'azul'),
    ('ap_izq', [(0.12, -0.95), (0.45, -1.00), (0.82, -0.96)], 0.075, 'azul'),
    ('ap_der', [(0.12, -0.95), (-0.40, -0.97), (-0.92, -0.93)], 0.075, 'azul'),
    ('vcs', [(-0.80, -0.48), (-0.85, -1.25), (-0.86, -1.42)], 0.10, 'azul'),
    ('vci', [(-0.84, 0.18), (-0.80, 0.80)], 0.11, 'azul'),
    ('vp_sup_izq', [(0.42, -0.62), (0.80, -0.72)], 0.055, 'roja'),
    ('vp_inf_izq', [(0.48, -0.42), (0.86, -0.40)], 0.055, 'roja'),
    ('vp_sup_der', [(-0.10, -0.62), (-0.30, -0.66), (-0.62, -0.74)], 0.055, 'roja'),
    ('vp_inf_der', [(-0.10, -0.42), (-0.30, -0.42), (-0.62, -0.40)], 0.055, 'roja'),
]

# Sistema de conduccion (polilineas) - tiempos de activacion en segundos desde el inicio de P
CONDUCCION = [
    ('nodo_sa_a_av', [(-0.80, -0.46), (-0.70, -0.22), (-0.56, -0.02), (-0.42, 0.06)]),   # vias internodales
    ('bachmann', [(-0.80, -0.46), (-0.45, -0.58), (-0.05, -0.62), (0.30, -0.60)]),       # haz de Bachmann (a la AI)
    ('his', [(-0.42, 0.06), (-0.30, 0.16), (-0.18, 0.26)]),                               # haz de His
    ('rama_der', [(-0.18, 0.26), (-0.18, 0.44), (-0.06, 0.62), (0.10, 0.78)]),             # rama derecha
    ('rama_izq', [(-0.18, 0.26), (0.02, 0.36), (0.20, 0.56), (0.38, 0.78)]),               # rama izquierda
    ('purkinje_vi', [(0.38, 0.78), (0.58, 0.88), (0.74, 0.70), (0.74, 0.40), (0.66, 0.10)]),
    ('purkinje_vd', [(0.10, 0.78), (-0.10, 0.84), (-0.40, 0.70), (-0.62, 0.50)]),
]
NODO_SA = (-0.80, -0.46)
NODO_AV = (-0.42, 0.06)

# Arterias coronarias (sobre la superficie, para el modo infarto)
CORONARIAS = [
    ('coronaria_der', [(-0.24, -0.50), (-0.52, -0.30), (-0.66, 0.06), (-0.58, 0.46), (-0.30, 0.74)]),
    ('tronco_izq', [(-0.16, -0.52), (0.06, -0.40)]),
    ('descendente_anterior', [(0.06, -0.40), (0.06, -0.05), (0.18, 0.34), (0.40, 0.70), (0.62, 0.90)]),
    ('circunfleja', [(0.06, -0.40), (0.40, -0.30), (0.66, -0.05), (0.76, 0.22)]),
]
OCLUSION_DA = (0.10, 0.10)   # trombo en la descendente anterior (infarto anterior)


# ------------------------------------------------------------------------------------------
# Version numpy (vista previa estatica)
# ------------------------------------------------------------------------------------------
def sd_elipse(q, c, r, th):
    ca, sa = math.cos(th), math.sin(th)
    x = q[..., 0] - c[0]
    y = q[..., 1] - c[1]
    xr = x * ca + y * sa
    yr = -x * sa + y * ca
    k = np.sqrt((xr / r[0]) ** 2 + (yr / r[1]) ** 2)
    return (k - 1.0) * min(r)


def sd_capsula(q, a, b, rad):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    pa = q - a
    ba = b - a
    h = np.clip((pa[..., 0] * ba[0] + pa[..., 1] * ba[1]) / (ba @ ba + 1e-9), 0, 1)
    d = pa - h[..., None] * ba
    return np.sqrt(d[..., 0] ** 2 + d[..., 1] ** 2) - rad


def sd_polilinea(q, pts, rad):
    d = None
    for a, b in zip(pts[:-1], pts[1:]):
        di = sd_capsula(q, a, b, rad)
        d = di if d is None else np.minimum(d, di)
    return d


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def render_preview(img, C, S, abierto_av=1.0, abierto_sl=0.0):
    """Dibuja el corazon (diastole) sobre img (H,W,3 float) con centro C y escala S."""
    Hh, Ww = img.shape[:2]
    x0, x1 = int(C[0] - 1.7 * S), int(C[0] + 1.3 * S)
    y0, y1 = int(C[1] - 1.3 * S), int(C[1] + 1.3 * S)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, Ww), min(y1, Hh)
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(float)
    u = -(ys - C[1]) / S
    v = (xs - C[0]) / S
    q = np.stack([u, v], -1)
    px = 1.0 / S

    cav = {k: sd_elipse(q, d['c'], d['r'], d['th']) for k, d in CAMARAS.items()}
    for cam, a, b, rr in CANALES:
        cav[cam] = smin(cav[cam], sd_capsula(q, a, b, rr), 0.06)
    outer = None
    for k, d in CAMARAS.items():
        o = sd_elipse(q, d['c'], (d['r'][0] + d['pared'], d['r'][1] + d['pared']), d['th'])
        outer = o if outer is None else smin(outer, o, 0.14)
    right = np.minimum(cav['AD'], cav['VD'])
    left = np.minimum(cav['AI'], cav['VI'])
    blood = np.minimum(right, left)

    col = np.zeros(q.shape[:2] + (3,))
    alpha = np.zeros(q.shape[:2])

    def over(c, a):
        nonlocal col, alpha
        col = col * (1 - a[..., None]) + np.asarray(c) * a[..., None]
        alpha = alpha + a * (1 - alpha)

    cov = lambda d: np.clip(0.5 - d / px, 0, 1)
    # vasos detras (aorta descendente, venas pulmonares derechas)
    for nombre, pts, rr, color in VASOS_C:
        if nombre in ('vp_sup_der', 'vp_inf_der', 'ap_der'):
            dv = sd_polilinea(q, pts, rr)
            c = (0.9, 0.12, 0.12) if color == 'roja' else (0.15, 0.35, 1.0)
            over(np.asarray(c) * 0.6, cov(dv))
    # miocardio
    over((0.62, 0.16, 0.2), cov(outer))
    over((1.0, 0.45, 0.45), np.clip(1 - np.abs(outer) / (1.5 * px), 0, 1) * 0.8)
    # sangre
    over((0.15, 0.33, 1.0), cov(right))
    over((1.0, 0.13, 0.12), cov(left))
    # vasos delante
    for nombre, pts, rr, color in VASOS_C:
        if nombre in ('vp_sup_der', 'vp_inf_der', 'ap_der'):
            continue
        dv = sd_polilinea(q, pts, rr)
        dw = sd_polilinea(q, pts, rr + 0.035)
        c = np.array((1.0, 0.13, 0.12) if color == 'roja' else (0.15, 0.35, 1.0))
        over((0.62, 0.16, 0.2) if color == 'roja' else (0.35, 0.25, 0.55), cov(dw))
        over(c, cov(dv))
    # valvulas
    for nombre, d in VALVULAS.items():
        c = np.array(d['c'])
        n = np.array(d['n']) / np.linalg.norm(d['n'])
        perp = np.array([-n[1], n[0]])
        op = abierto_av if d['tipo'] == 'av' else abierto_sl
        for sgn in (1, -1):
            hinge = c + sgn * perp * d['w']
            closed = -sgn * perp
            dirv = closed * (1 - op) + n * op
            dirv /= np.linalg.norm(dirv)
            tip = hinge + dirv * (d['L'] if op > 0.5 else d['w'])
            over((1.0, 0.96, 0.85), cov(sd_capsula(q, hinge, tip, 0.016)))
    # sistema de conduccion
    for nombre, pts in CONDUCCION:
        over((1.0, 0.85, 0.2), cov(sd_polilinea(q, pts, 0.012)) * 0.9)
    over((1.0, 1.0, 0.6), cov(sd_capsula(q, NODO_SA, NODO_SA, 0.04)))
    over((1.0, 1.0, 0.6), cov(sd_capsula(q, NODO_AV, NODO_AV, 0.035)))

    reg = img[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = reg * (1 - alpha[..., None]) + col * alpha[..., None]
    return img
