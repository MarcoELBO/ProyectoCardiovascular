# -*- coding: utf-8 -*-
"""
generar_textos.py - Texturas de texto para la proyeccion (se leen desde el maniqui por su lado DERECHO,
es decir, el texto queda derecho para quien mira la imagen con la cabeza a la izquierda).

  T_Textos.png      atlas de frases (titulos, subtitulos, avisos): 2048 x (N*84), una frase por renglon
  T_Digitos.png     digitos 0-9 y simbolos para el monitor: 16 celdas de 64x96
  T_Etiquetas.png   etiquetas anatomicas a pantalla completa (1920x1080), un grupo por canal:
                      R = vista general (vasos y organos)   G = corazon ampliado
                      B = puntos de pulso                    A = reparto del flujo (%)
  T_Monitor.png     marco y rotulos del monitor de signos vitales (800x210)
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geometria as G   # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'texturas')
FONT_B = r'C:\Windows\Fonts\segoeuib.ttf'
FONT_R = r'C:\Windows\Fonts\segoeui.ttf'
FONT_N = r'C:\Windows\Fonts\bahnschrift.ttf'

FRASES = [
    '',
    'SISTEMA CARDIOVASCULAR',
    'EL CORAZÓN: UNA BOMBA DE 4 CÁMARAS',
    'SISTEMA ELÉCTRICO DEL CORAZÓN',
    'CIRCULACIÓN PULMONAR',
    'CIRCULACIÓN SISTÉMICA',
    'PUNTOS DE PULSO',
    '¿A DÓNDE VA LA SANGRE?',
    'EJERCICIO',
    'INFARTO AGUDO DE MIOCARDIO',
    'FIBRILACIÓN AURICULAR',
    'PARO CARDIACO: FIBRILACIÓN VENTRICULAR',
    'ASISTOLIA',
    'RITMO RECUPERADO',
    'RCP',
    'TU PULSO',
    'CUIDA TU CORAZÓN',
    'CÁMARA LENTA  x0.25',
    'CARGANDO DESFIBRILADOR...',
    '¡LISTO! PRESIONA D PARA DESCARGAR',
    'REPERFUSIÓN: ANGIOPLASTIA',
    'Rojo: sangre con oxígeno   ·   Azul: sangre sin oxígeno',
    'Las aurículas reciben la sangre y los ventrículos la impulsan',
    'Nodo SA  →  Nodo AV  →  Haz de His  →  Fibras de Purkinje',
    'Corazón → pulmones → corazón: la sangre suelta CO₂ y toma O₂',
    'Corazón → todo el cuerpo → corazón: lleva oxígeno a cada célula',
    'La onda de pulso llega primero al cuello y al final a los pies',
    'En reposo: cerebro 15% · riñones 20% · digestivo 25% · músculos 20%',
    'Late más rápido y más fuerte: más sangre para los músculos',
    'Un trombo tapa una arteria coronaria: el músculo se queda sin oxígeno',
    'Las aurículas tiemblan: pulso irregular y riesgo de coágulos',
    'El corazón tiembla y no bombea:  ESPACIO = RCP   ·   D = desfibrilador',
    'Presiona ESPACIO de 100 a 120 veces por minuto',
    '¡MÁS RÁPIDO!',
    '¡BIEN! SIGUE ASÍ',
    'MÁS LENTO',
    'Tócate el pulso en la muñeca y presiona ESPACIO con cada latido',
    'Dolor que se irradia al brazo izquierdo y a la mandíbula',
    'Más de 100,000 latidos al día   ·   unos 5 litros de sangre por minuto',
    'Se retira el trombo y se coloca un stent: vuelve el flujo',
    'Sin actividad eléctrica no se desfibrila: compresiones (RCP)',
    'La descarga reinicia el sistema eléctrico del corazón',
    'Cardioversión eléctrica: vuelve el ritmo sinusal',
    'ASISTOLIA: NO DESFIBRILABLE · HAZ RCP',
    'RITMO NORMAL: NO SE DESFIBRILA',
    'Sístole auricular',
    'Contracción isovolumétrica',
    'Eyección ventricular',
    'Relajación isovolumétrica',
    'Llenado ventricular',
]
SLOT_H = 84
ATLAS_W = 2048


def atlas():
    n = len(FRASES)
    im = Image.new('L', (ATLAS_W, n * SLOT_H), 0)
    d = ImageDraw.Draw(im)
    for i, txt in enumerate(FRASES):
        if not txt:
            continue
        size = 60
        while True:
            f = ImageFont.truetype(FONT_B, size)
            w = d.textlength(txt, font=f)
            if w < ATLAS_W - 40 or size < 30:
                break
            size -= 2
        d.text((ATLAS_W / 2, i * SLOT_H + SLOT_H / 2), txt, font=f, fill=255, anchor='mm')
    im.save(os.path.join(OUT, 'T_Textos.png'))
    return n


def digitos():
    chars = '0123456789/-.% '
    im = Image.new('L', (64 * 16, 96), 0)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT_N, 92)
    for i, c in enumerate(chars):
        d.text((i * 64 + 32, 50), c, font=f, fill=255, anchor='mm')
    im.save(os.path.join(OUT, 'T_Digitos.png'))


# ------------------------------------------------------------------------------------------
# Etiquetas anatomicas (texto + linea guia)
# ------------------------------------------------------------------------------------------
def capa_etiquetas(items, tam=20):
    """items: (texto, punto_anatomico, posicion_texto, alineacion 'l'|'r'|'c')"""
    ss = 2
    im = Image.new('L', (G.W * ss, G.H * ss), 0)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT_B, tam * ss)
    for txt, ancla, pos, al in items:
        ax, ay = ancla[0] * ss, ancla[1] * ss
        tx, ty = pos[0] * ss, pos[1] * ss
        w = d.textlength(txt, font=f)
        if al == 'l':
            bx0, bx1 = tx, tx + w
        elif al == 'r':
            bx0, bx1 = tx - w, tx
        else:
            bx0, bx1 = tx - w / 2, tx + w / 2
        # linea guia: del ancla al borde mas cercano del texto
        ex = min(max(ax, bx0), bx1)
        ey = ty + (tam * ss * 0.65 if ay > ty else -tam * ss * 0.65)
        d.line([(ax, ay), (ex, ey)], fill=170, width=2 * ss)
        d.ellipse([ax - 3 * ss, ay - 3 * ss, ax + 3 * ss, ay + 3 * ss], fill=255)
        anchor = {'l': 'lm', 'r': 'rm', 'c': 'mm'}[al]
        d.text((tx, ty), txt, font=f, fill=255, anchor=anchor)
    im = im.resize((G.W, G.H), Image.LANCZOS)
    return np.asarray(im)


def hz(u, v):
    return G.hl(u, v, G.HEART_ZOOM_C, G.HEART_ZOOM_S)


ETQ_GENERAL = [
    ('Cerebro', (236, 500), (232, 410), 'c'),
    ('Arteria carótida', (352, 518), (352, 434), 'c'),
    ('Vena yugular', (348, 590), (330, 690), 'c'),
    ('Corazón', (540, 495), (410, 234), 'c'),
    ('Pulmón izquierdo', (560, 400), (555, 234), 'c'),
    ('Aorta', (640, 515), (690, 234), 'c'),
    ('Riñón', (742, 470), (790, 234), 'c'),
    ('Arteria radial', (880, 300), (935, 234), 'c'),
    ('Arteria femoral', (1180, 491), (1180, 345), 'c'),
    ('Pulmón derecho', (560, 680), (470, 848), 'c'),
    ('Hígado', (650, 640), (610, 848), 'c'),
    ('Vena cava inferior', (720, 566), (750, 848), 'c'),
    ('Intestino', (830, 600), (895, 848), 'c'),
    ('Vena cefálica', (950, 784), (1035, 848), 'c'),
    ('Vena safena', (1250, 526), (1250, 735), 'c'),
]
ETQ_CORAZON = [
    # fila superior externa (y=246) e interna (y=290)
    ('Arteria pulmonar', hz(0.45, -1.0), (445, 246), 'c'),
    ('Aurícula izquierda', hz(0.18, -0.50), (640, 246), 'c'),
    ('Válvula mitral', hz(0.27, -0.22), (825, 246), 'c'),
    ('Venas pulmonares', hz(0.80, -0.72), (420, 290), 'c'),
    ('Válvula pulmonar', hz(0.02, -0.60), (600, 290), 'c'),
    ('Ventrículo izquierdo', hz(0.42, 0.36), (800, 290), 'c'),
    # fila inferior interna (y=792) y externa (y=836)
    ('Vena cava superior', hz(-0.86, -1.30), (420, 792), 'c'),
    ('Nodo SA', hz(-0.80, -0.46), (585, 792), 'c'),
    ('Aurícula derecha', hz(-0.72, -0.16), (725, 792), 'c'),
    ('Vena cava inferior', hz(-0.80, 0.70), (905, 792), 'c'),
    ('Válvula aórtica', hz(-0.20, -0.47), (455, 836), 'c'),
    ('Nodo AV', hz(-0.42, 0.06), (615, 836), 'c'),
    ('Válvula tricúspide', hz(-0.53, 0.12), (765, 836), 'c'),
    ('Ventrículo derecho', hz(-0.24, 0.45), (945, 836), 'c'),
    ('Aorta', hz(-0.35, -1.25), (430, 540), 'r'),
    ('Tabique', hz(0.05, 0.40), (905, 520), 'l'),
]
ETQ_PULSOS = []
for nombre, p in G.PULSOS:
    arriba = p[1] < 540
    ETQ_PULSOS.append((nombre, p, (p[0], p[1] - 60 if arriba else p[1] + 60), 'c'))
ETQ_FLUJO = [
    ('Cerebro 15%', (236, 540), (236, 420), 'c'),
    ('Corazón 5%', (515, 520), (515, 205), 'c'),
    ('Hígado y digestivo 25%', (760, 560), (800, 880), 'c'),
    ('Riñones 20%', (742, 470), (800, 240), 'c'),
    ('Músculos 20%', (1170, 462), (1170, 345), 'c'),
    ('Piel y resto 15%', (1530, 592), (1530, 720), 'c'),
]


def etiquetas():
    r = capa_etiquetas(ETQ_GENERAL, 19)
    g = capa_etiquetas(ETQ_CORAZON, 21)
    b = capa_etiquetas(ETQ_PULSOS, 18)
    a = capa_etiquetas(ETQ_FLUJO, 24)
    Image.fromarray(np.stack([r, g, b, a], -1).astype(np.uint8), 'RGBA').save(os.path.join(OUT, 'T_Etiquetas.png'))


def monitor():
    W_, H_ = 800, 210
    im = Image.new('L', (W_, H_), 0)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([2, 2, W_ - 3, H_ - 3], radius=14, outline=150, width=3)
    d.line([(440, 14), (440, H_ - 14)], fill=90, width=2)
    fb = ImageFont.truetype(FONT_B, 22)
    fs = ImageFont.truetype(FONT_R, 18)
    d.text((18, 12), 'ECG II', font=fb, fill=230)
    d.text((18, 112), 'Pleth (SpO₂)', font=fb, fill=230)
    d.text((456, 10), 'FC', font=fb, fill=255)
    d.text((456, 34), 'lpm', font=fs, fill=200)
    d.text((630, 10), 'SpO₂', font=fb, fill=255)
    d.text((630, 34), '%', font=fs, fill=200)
    d.text((456, 110), 'PA', font=fb, fill=255)
    d.text((456, 134), 'mmHg', font=fs, fill=200)
    d.text((660, 110), 'FR', font=fb, fill=255)
    d.text((660, 134), 'rpm', font=fs, fill=200)
    im.save(os.path.join(OUT, 'T_Monitor.png'))


if __name__ == '__main__':
    n = atlas()
    digitos()
    etiquetas()
    monitor()
    print('frases', n, 'alto atlas', n * SLOT_H)

