# -*- coding: utf-8 -*-
"""Completa la plantilla del shader con datos horneados y la deja lista para Unreal."""
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPROJ = r'C:\Users\marco\Documents\Unreal Projects\CardioMapping'

datos = json.load(open(os.path.join(BASE, 'texturas', 'datos.json'), encoding='utf-8'))
dist = [max(0.0, p['dist_px']) for p in datos['pulsos']]
src = open(os.path.join(BASE, 'shaders', 'proyeccion.hlsl'), encoding='utf-8').read()
src = src.replace('PULSO_D0', ', '.join(f'{d:.1f}' for d in dist))
os.makedirs(os.path.join(BASE, 'shaders', 'generado'), exist_ok=True)
open(os.path.join(BASE, 'shaders', 'generado', 'proyeccion_final.hlsl'), 'w', encoding='utf-8').write(src)
os.makedirs(os.path.join(UPROJ, 'Saved', 'Shaders'), exist_ok=True)
open(os.path.join(UPROJ, 'Saved', 'Shaders', 'proyeccion.txt'), 'w', encoding='utf-8').write(src)
print('pulsos', [round(d) for d in dist])
print('lineas', src.count('\n'), 'caracteres', len(src))
