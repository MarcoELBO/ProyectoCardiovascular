# -*- coding: utf-8 -*-
"""
adaptar_maniqui.py - Deforma el video horizontal (cuerpo adulto acostado) para que encaje en el
maniqui real: torso de nino SIN cabeza, colgado vertical, brazos abiertos hacia abajo.

Cada parte (torso, 2 brazos, 2 piernas) se define en coordenadas de la FOTO del maniqui
(referencias/maniqui_foto.png, 728x1600). Si algo no cae bien, ajusta esos numeros.

Uso:  py herramientas\\adaptar_maniqui.py --previa   (PNG sobre la foto, para revisar)
      py herramientas\\adaptar_maniqui.py            (video final + imagen de calibracion)
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VID_IN = os.path.join(BASE, 'video', 'proyeccion_cardiovascular.mp4')
VID_OUT = os.path.join(BASE, 'video', 'proyeccion_maniqui.mp4')
FOTO = os.path.join(BASE, 'referencias', 'maniqui_foto.png')
W, H = 1920, 1080

# Foto -> salida del proyector: el maniqui ocupa casi toda la altura, centrado.
FOTO_CENTRO = np.array([345.0, 850.0])
ESCALA = 1080 * 0.96 / 730.0

# Partes: destino en la foto (eje A->B y medio ancho), origen en el video rotado (u=1080-y, v=x).
# 'perfil' = medio ancho del destino a lo largo del eje (t de 0 a 1).
PARTES = [
    dict(nombre='torso', A=(348, 485), B=(357, 928),
         perfil=([0, .12, .22, .31, .49, .72, .87, 1], [46, 58, 122, 138, 135, 132, 120, 102]),
         SA=(540, 320), SB=(540, 928), sw=205),
    dict(nombre='brazo_izq', A=(232, 632), B=(92, 822), perfil=([0, 1], [40, 30]),
         SA=(305, 400), SB=(305, 1110), sw=36),
    dict(nombre='brazo_der', A=(472, 632), B=(580, 792), perfil=([0, 1], [40, 30]),
         SA=(778, 400), SB=(778, 1110), sw=36),
    dict(nombre='pierna_izq', A=(302, 926), B=(276, 1208), perfil=([0, 1], [56, 40]),
         SA=(480, 928), SB=(480, 1775), sw=62),
    dict(nombre='pierna_der', A=(412, 926), B=(452, 1196), perfil=([0, 1], [56, 40]),
         SA=(600, 928), SB=(600, 1775), sw=62),
]


def mapa(P):
    """P: (N,2) puntos en coordenadas de la foto -> (sx, sy, dentro) en el video original."""
    sx = np.zeros(len(P), np.float32)
    sy = np.zeros(len(P), np.float32)
    dentro = np.zeros(len(P), bool)
    for p in PARTES:   # el torso va primero y tiene prioridad
        A, B = np.array(p['A'], float), np.array(p['B'], float)
        d = B - A
        L2 = d @ d
        perp = np.array([-d[1], d[0]]) / np.sqrt(L2)
        t = ((P - A) @ d) / L2
        w = np.interp(np.clip(t, 0, 1), *p['perfil'])
        n = ((P - A) @ perp) / w
        ok = (t >= 0) & (t <= 1) & (np.abs(n) <= 1) & ~dentro
        SA, SB = np.array(p['SA'], float), np.array(p['SB'], float)
        sd = SB - SA
        sperp = np.array([-sd[1], sd[0]]) / np.linalg.norm(sd)
        S = SA + t[:, None] * sd + (n * p['sw'])[:, None] * sperp   # (u, v)
        sx[ok] = S[ok, 1]                 # x = v
        sy[ok] = 1080 - S[ok, 0]          # y = 1080 - u
        dentro |= ok
    return sx, sy, dentro


def muestrear(frame, sx, sy):
    """Bilineal. frame (H,W,3) float."""
    x0 = np.clip(np.floor(sx).astype(int), 0, W - 2)
    y0 = np.clip(np.floor(sy).astype(int), 0, H - 2)
    fx = np.clip(sx - x0, 0, 1)[:, None]
    fy = np.clip(sy - y0, 0, 1)[:, None]
    a, b = frame[y0, x0], frame[y0, x0 + 1]
    c, d = frame[y0 + 1, x0], frame[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def frames(ruta):
    import imageio_ffmpeg
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-loglevel', 'error', '-i', ruta,
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32)


def silueta_contorno(dentro_img):
    m = dentro_img
    borde = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
    return borde


def main():
    if '--previa' in sys.argv:
        foto = np.asarray(Image.open(FOTO).convert('RGB'), np.float32)
        fh, fw = foto.shape[:2]
        yy, xx = np.mgrid[0:fh, 0:fw]
        P = np.stack([xx.ravel(), yy.ravel()], 1).astype(float)
        sx, sy, dentro = mapa(P)
        f0 = next(frames(VID_IN))
        col = np.zeros((fh * fw, 3), np.float32)
        col[dentro] = muestrear(f0, sx[dentro], sy[dentro])
        out = foto.reshape(-1, 3) * 0.55 + col * 1.2
        out[silueta_contorno(dentro.reshape(fh, fw)).ravel()] = (0, 255, 0)
        ruta = os.path.join(BASE, 'video', 'previa_maniqui.png')
        Image.fromarray(np.clip(out, 0, 255).astype(np.uint8).reshape(fh, fw, 3)).save(ruta)
        print('Previa:', ruta)
        return

    yy, xx = np.mgrid[0:H, 0:W]
    O = np.stack([xx.ravel(), yy.ravel()], 1).astype(float)
    P = (O - [W / 2, H / 2]) / ESCALA + FOTO_CENTRO
    sx, sy, dentro = mapa(P)
    idx = np.nonzero(dentro)[0]
    sx, sy = sx[idx], sy[idx]

    # Imagen de calibracion: contorno del maniqui en blanco, para alinear en Map Club
    cal = np.zeros((H, W, 3), np.uint8)
    cal[silueta_contorno(dentro.reshape(H, W))] = 255
    Image.fromarray(cal).save(os.path.join(BASE, 'mapclub', 'Calibracion_maniqui.png'))

    import imageio_ffmpeg
    ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error',
                           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
                           '-movflags', '+faststart', VID_OUT], stdin=subprocess.PIPE)
    out = np.zeros((H * W, 3), np.float32)
    for i, f in enumerate(frames(VID_IN)):
        out[idx] = muestrear(f, sx, sy)
        ff.stdin.write(np.clip(out, 0, 255).astype(np.uint8).tobytes())
        if i % 60 == 0:
            print('  cuadro', i)
    ff.stdin.close()
    ff.wait()
    print('Listo:', VID_OUT)


if __name__ == '__main__':
    main()
