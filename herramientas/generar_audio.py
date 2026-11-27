# -*- coding: utf-8 -*-
"""
generar_audio.py - Sintetiza los efectos de sonido del proyecto (WAV 48 kHz, 16 bits, mono).

  S1_lub.wav        primer ruido cardiaco (cierre de valvulas mitral y tricuspide)
  S2_dub.wav        segundo ruido cardiaco (cierre de valvulas aortica y pulmonar)
  Monitor_beep.wav  pitido del monitor en cada complejo QRS
  Alarma_FV.wav     alarma de prioridad alta (patron IEC 60601-1-8), en bucle
  Asistolia.wav     tono continuo de linea plana, en bucle
  Desfib_carga.wav  carga del desfibrilador
  Desfib_listo.wav  aviso de "listo para descargar"
  Desfib_descarga.wav descarga electrica
  RCP_click.wav     metronomo para las compresiones
  Transicion.wav    "whoosh" para cambios de escena
Los archivos quedan en audio/sfx/ y luego se pulen en Audacity (normalizar, ecualizar).
"""
import os
import wave

import numpy as np

SR = 48000
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'audio', 'sfx')
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(3)


def t_(dur):
    return np.arange(int(SR * dur)) / SR


def guardar(nombre, x, pico=0.89):
    x = np.asarray(x, np.float64)
    m = np.max(np.abs(x)) + 1e-12
    x = x / m * pico
    data = (x * 32767).astype(np.int16)
    with wave.open(os.path.join(OUT, nombre), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def pasabajos(x, fc):
    # filtro de un polo (suave) aplicado dos veces
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.zeros_like(x)
    for _ in range(2):
        acc = 0.0
        for i in range(len(x)):
            acc = (1 - a) * x[i] + a * acc
            y[i] = acc
        x = y.copy()
    return y


def golpe(dur, f0, f1, decaimiento, brillo=0.35, ruido=0.25):
    """Golpe sordo con caida de tono: base de los ruidos cardiacos."""
    t = t_(dur)
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    fase = 2 * np.pi * np.cumsum(f) / SR
    env = (1 - np.exp(-t / 0.004)) * np.exp(-t / decaimiento)
    x = np.sin(fase) + brillo * np.sin(2 * fase + 0.5) + 0.15 * np.sin(3 * fase + 1.0)
    n = pasabajos(rng.normal(0, 1, len(t)), 380.0)
    x = x * env + ruido * n * np.exp(-t / (decaimiento * 0.4))
    return np.tanh(1.6 * x)       # saturacion suave: se oye mejor en bocinas pequenas


def s1():
    # dos componentes (mitral y tricuspide) separadas ~25 ms
    a = golpe(0.20, 120, 58, 0.045, brillo=0.45)
    b = golpe(0.20, 105, 52, 0.040, brillo=0.40) * 0.7
    x = np.zeros(int(SR * 0.24))
    x[:len(a)] += a
    k = int(SR * 0.025)
    x[k:k + len(b)] += b[:len(x) - k]
    return x


def s2():
    a = golpe(0.14, 165, 80, 0.028, brillo=0.55, ruido=0.3)
    b = golpe(0.14, 150, 74, 0.025, brillo=0.5, ruido=0.3) * 0.55   # desdoblamiento fisiologico
    x = np.zeros(int(SR * 0.17))
    x[:len(a)] += a
    k = int(SR * 0.03)
    x[k:k + len(b)] += b[:len(x) - k]
    return x


def beep(f=1000.0, dur=0.085):
    t = t_(dur)
    env = np.minimum(1, t / 0.004) * np.minimum(1, (dur - t) / 0.012)
    return (np.sin(2 * np.pi * f * t) + 0.08 * np.sin(2 * np.pi * 2 * f * t)) * env


def alarma():
    # patron de alarma de prioridad alta: 3 pulsos + pausa + 2 pulsos, repetido
    notas = [523.25, 440.0, 349.23, None, 440.0, 349.23]
    paso = 0.18
    out = []
    for nota in notas:
        if nota is None:
            out.append(np.zeros(int(SR * 0.25)))
            continue
        t = t_(0.15)
        env = np.minimum(1, t / 0.01) * np.minimum(1, (0.15 - t) / 0.02)
        tono = sum(np.sin(2 * np.pi * nota * k * t) / k for k in (1, 2, 3, 4, 5))
        out.append(tono * env)
        out.append(np.zeros(int(SR * (paso - 0.15))))
    out.append(np.zeros(int(SR * 0.9)))
    return np.concatenate(out)


def asistolia():
    t = t_(2.0)
    return np.sin(2 * np.pi * 1000 * t) * 0.6     # periodo entero -> bucle sin clic


def carga():
    t = t_(2.6)
    f = 700 + 2600 * (t / 2.6) ** 1.4
    fase = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(1, t / 0.05) * (0.55 + 0.45 * t / 2.6)
    return (np.sin(fase) + 0.25 * np.sin(2 * fase)) * env * (0.85 + 0.15 * np.sin(2 * np.pi * 18 * t))


def listo():
    t = t_(1.2)
    pulsos = (np.sin(2 * np.pi * 6 * t) > 0).astype(float)
    return np.sin(2 * np.pi * 2093 * t) * pulsos * np.minimum(1, (1.2 - t) / 0.02)


def descarga():
    t = t_(0.9)
    thump = np.sin(2 * np.pi * (60 + 90 * np.exp(-t / 0.05)) * t) * np.exp(-t / 0.18)
    crack = rng.normal(0, 1, len(t)) * np.exp(-t / 0.03)
    zumbido = np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.08) * 0.4
    return np.tanh(2.2 * (thump + 0.8 * crack + zumbido))


def click():
    t = t_(0.06)
    return (np.sin(2 * np.pi * 1800 * t) * 0.6 + np.sin(2 * np.pi * 900 * t)) * np.exp(-t / 0.008)


def transicion():
    t = t_(1.0)
    n = rng.normal(0, 1, len(t))
    env = np.sin(np.pi * t / 1.0) ** 2
    lp = pasabajos(n, 900.0)
    return lp * env * (0.6 + 0.4 * np.sin(2 * np.pi * 0.8 * t))


if __name__ == '__main__':
    guardar('S1_lub.wav', s1())
    guardar('S2_dub.wav', s2(), pico=0.75)
    guardar('Monitor_beep.wav', beep(), pico=0.6)
    guardar('Alarma_FV.wav', alarma(), pico=0.55)
    guardar('Asistolia.wav', asistolia(), pico=0.45)
    guardar('Desfib_carga.wav', carga(), pico=0.5)
    guardar('Desfib_listo.wav', listo(), pico=0.45)
    guardar('Desfib_descarga.wav', descarga(), pico=0.95)
    guardar('RCP_click.wav', click(), pico=0.7)
    guardar('Transicion.wav', transicion(), pico=0.5)
    print('listo:', sorted(os.listdir(OUT)))
