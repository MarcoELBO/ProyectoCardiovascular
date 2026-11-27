# -*- coding: utf-8 -*-
"""
generar_video.py - Version ligera: genera un MP4 en bucle (1920x1080, fondo negro) con el
sistema cardiovascular latiendo, la onda de pulso y el flujo de sangre.
No necesita Unreal ni OBS en vivo: el MP4 se carga directo en Map Club.

Uso:  py herramientas\\generar_video.py            (video completo)
      py herramientas\\generar_video.py --previa   (solo un fotograma PNG de prueba)
"""
import os
import subprocess
import sys

import numpy as np
import png
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geometria as G   # noqa: E402
import corazon as C     # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(BASE, 'texturas')
OUT = os.path.join(BASE, 'video')
os.makedirs(OUT, exist_ok=True)

W, H = G.W, G.H
FPS = 30
LATIDO = 0.8            # s por latido (75 lpm)
DURACION = 8.0          # 10 latidos exactos: el bucle no tiene salto
V_PULSO = 2000.0        # px/s de la onda de pulso


def leer16(nombre):
    w, h, filas, info = png.Reader(filename=os.path.join(TEX, nombre)).asDirect()
    a = np.vstack([np.asarray(f, np.float32) for f in filas]).reshape(h, w, info['planes'])
    return a / (2 ** info['bitdepth'] - 1)


def leer8(nombre):
    return np.asarray(Image.open(os.path.join(TEX, nombre)).convert('RGBA'), np.float32) / 255.0


def preparar_red(nombre, color):
    a = leer16(f'T_{nombre}_A.png')
    m = a[..., 0] * 64.0 - 16.0          # distancia a la pared (negativo = dentro)
    s = a[..., 1] * G.S_ESCALA           # coordenada de flujo (px desde el corazon)
    lat = (a[..., 2] - 0.5) * 64.0
    r = np.maximum(a[..., 3] * 32.0, 0.5)
    core = np.clip(0.5 - m, 0, 1)
    glow = np.exp(-np.maximum(m, 0) / 5.0) * 0.35 * (m < 40)
    tubo = np.clip(1.0 - (np.abs(lat) / r) ** 2, 0, 1) * 0.6 + 0.4
    idx = np.nonzero((core + glow).ravel() > 0.004)[0]   # solo los pixeles que se ven
    return dict(idx=idx, s=s.ravel()[idx], core=core.ravel()[idx], glow=glow.ravel()[idx],
                tubo=tubo.ravel()[idx], col=np.array(color, np.float32))


def capa_corazon(av, sl):
    img = np.zeros((H, W, 3), np.float32)
    C.render_preview(img, G.HEART_C, G.HEART_S, abierto_av=av, abierto_sl=sl)
    return img


def main():
    previa = '--previa' in sys.argv
    print('Cargando texturas...')
    rojo = preparar_red('VasosRojos', (1.0, 0.12, 0.10))
    azul = preparar_red('VasosAzules', (0.15, 0.40, 1.0))
    fondo = np.zeros((H * W, 3), np.float32)   # negro puro: el proyector no ilumina el fondo
    diastole = capa_corazon(1.0, 0.0).reshape(-1, 3)
    sistole = capa_corazon(0.0, 1.0).reshape(-1, 3)

    n = 1 if previa else int(round(DURACION * FPS))
    ff = None
    if not previa:
        import imageio_ffmpeg
        ruta = os.path.join(OUT, 'proyeccion_cardiovascular.mp4')
        ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error',
                               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                               '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
                               '-preset', 'medium', '-movflags', '+faststart', ruta],
                              stdin=subprocess.PIPE)

    for i in range(n):
        t = 0.3 if previa else i / FPS
        fase = (t % LATIDO) / LATIDO
        latido = np.exp(-((fase - 0.12) / 0.07) ** 2) + 0.5 * np.exp(-((fase - 0.38) / 0.06) ** 2)
        img = fondo.copy()
        frente = (t % LATIDO) * V_PULSO
        for red, sentido in ((azul, -1.0), (rojo, 1.0)):
            s = red['s']
            # globulos que avanzan (arterias salen del corazon, venas regresan)
            flujo = 0.75 + 0.25 * np.sin(2 * np.pi * (s / 70.0 - sentido * t / LATIDO * 2))
            brillo = red['core'] * red['tubo'] * flujo + red['glow'] * (1 + 0.6 * latido)
            if sentido > 0:   # onda de pulso que recorre las arterias
                onda = np.exp(-((s - frente) / 90.0) ** 2)
                brillo = brillo + (red['core'] * 0.9 + red['glow'] * 1.5) * onda
            c = red['col'][None, :] * brillo[:, None]
            img[red['idx']] = img[red['idx']] * (1 - red['core'][:, None] * 0.85) + c
        mezcla = np.clip(np.sin(np.pi * np.clip(fase / 0.45, 0, 1)), 0, 1)   # sistole y regreso
        corazon = diastole * (1 - mezcla) + sistole * mezcla
        corazon *= 0.85 + 0.45 * latido
        img = np.maximum(img, corazon)
        cuadro = (np.clip(img, 0, 1) * 255).astype(np.uint8).reshape(H, W, 3)
        if previa:
            ruta = os.path.join(OUT, 'previa.png')
            Image.fromarray(cuadro).save(ruta)
            print('Previa:', ruta)
            return
        ff.stdin.write(cuadro.tobytes())
        if i % 30 == 0:
            print(f'  cuadro {i}/{n}')
    ff.stdin.close()
    ff.wait()
    print('Listo:', ruta)


if __name__ == '__main__':
    main()
