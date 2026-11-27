# -*- coding: utf-8 -*-
"""
generar_bp.py - Genera el Blueprint BP_Director (logica interactiva) en el DSL de Unreal 5.8.

Escribe en CardioMapping/Saved/BP/:
  spec.json          variables, funciones y parametros
  <Funcion>.txt      codigo DSL de cada funcion
  EventGraph.txt     eventos BeginPlay y Tick
El script de Unreal (MCP) lee estos archivos y construye el Blueprint.
"""
import json
import os

UPROJ = r'C:\Users\marco\Documents\Unreal Projects\CardioMapping'
OUT = os.path.join(UPROJ, 'Saved', 'BP')
os.makedirs(OUT, exist_ok=True)


def G(v):
    return f'(Variables|Default|Get{v})'


def S(v, e):
    return f'(Variables|Default|Set{v} {e})'


def CALL(f, **kw):
    args = ' '.join(f':{k} {v}' for k, v in kw.items())
    return f'(CallFunction|{f} {args})'.replace(' )', ')')


CL = 'Math|Float|Clamp(Float)'
FI = 'Math|Interpolation|FInterpTo'
MLC = 'Utilities|Struct|MakeLinearColor'
LLC = 'Math|Color|Lerp(LinearColor)'
EXP = 'Math|Float|Exp'
SQ = 'Math|Float|Square'
MAXF = 'Math|Float|Max(Float)'
MINF = 'Math|Float|Min(Float)'
RND = 'Math|Random|RandomFloatinRange'
MPC = '"/Game/Materiales/MPC_Cardio.MPC_Cardio"'


SONIDO = False   # el usuario pidio una proyeccion sin sonido


def snd(nombre, vol=1.0, pitch=None):
    if not SONIDO:
        return ''
    p = f' :PitchMultiplier {pitch}' if pitch is not None else ''
    return f'(Audio|PlaySound2D :Sound "/Game/Audio/{nombre}.{nombre}" :VolumeMultiplier {vol}{p})'


def setv(param, valor):
    return f'(Rendering|Material|SetVectorParameterValue :Collection {MPC} :ParameterName "{param}" :ParameterValue {valor})'


def lc(a, b, c, d):
    return f'({MLC} {a} {b} {c} {d})'


def fi(cur, tgt, speed, delta='Delta'):
    return f'({FI} {cur} {tgt} {delta} {speed})'


def suma(*xs):
    e = xs[0]
    for x in xs[1:]:
        e = f'(+ {e} {x})'
    return e


def mul(*xs):
    e = xs[0]
    for x in xs[1:]:
        e = f'(* {e} {x})'
    return e


# ------------------------------------------------------------------------------------------
# Variables: nombre -> (tipo, valor por defecto)
# ------------------------------------------------------------------------------------------
F = 'float'
VARS = {
    'SimTime': (F, 0.0), 'RealTime': (F, 0.0), 'TimeScale': (F, 1.0), 'HR': (F, 72.0), 'HRTarget': (F, 72.0),
    'BeatStart': (F, 0.0), 'RR': (F, 0.833), 'PrevBeatStart': (F, -0.833), 'PrevRR': (F, 0.833),
    'H0': (F, -1.67), 'H1': (F, -2.5), 'H2': (F, -3.33), 'H3': (F, -4.17), 'H4': (F, -5.0), 'H5': (F, -5.83),
    'H6': (F, -6.67), 'H7': (F, -7.5),
    'FlowA': (F, 0.0), 'FlowV': (F, 0.0), 'Breath': (F, 0.0), 'RespRate': (F, 14.0), 'SpO2': (F, 0.98),
    'AFib': (F, 0.0), 'AFibT': (F, 0.0), 'VFib': (F, 0.0), 'VFibT': (F, 0.0), 'Asyst': (F, 0.0), 'AsystT': (F, 0.0),
    'MI': (F, 0.0), 'MIT': (F, 0.0), 'MITime': (F, 0.0), 'ArrestTime': (F, 0.0),
    'DefibTime': (F, 10000000.0), 'DefibState': (F, 0.0), 'ChargeStart': (F, 0.0),
    'CompDepth': (F, 0.0), 'LastComp': (F, -100.0), 'CompRate': (F, 0.0), 'CompCount': (F, 0.0),
    'Feedback': (F, 0.0), 'CPRAmt': (F, 0.0),
    'Exer': (F, 0.0), 'ExerT': (F, 0.0), 'IntroFront': (F, 99999.0), 'BodyOut': (F, 0.0), 'BodyOutT': (F, 0.0),
    'Sys': (F, 120.0), 'Dia': (F, 80.0), 'CO': (F, 5.0), 'SV': (F, 70.0),
    'LastTap': (F, -100.0), 'TapRate': (F, 72.0),
    'Title': (F, 1.0), 'Sub': (F, 21.0), 'Warn': (F, 0.0), 'TitleA': (F, 0.0), 'SubA': (F, 0.0), 'WarnA': (F, 0.0),
    'MsgTime': (F, 0.0), 'WarnTime': (F, -100.0), 'Mode': (F, 1.0),
    'LabF': (F, 1.0), 'LabFT': (F, 1.0), 'HudF': (F, 1.0), 'HudFT': (F, 1.0), 'FlipF': (F, 0.0),
    'TourStep': (F, 0.0), 'TourTime': (F, 0.0), 'Vol': (F, 1.0),
    'S1Done': ('bool', False), 'S2Done': ('bool', False), 'IntroOn': ('bool', False), 'TourOn': ('bool', False),
    'Slow': ('bool', False),
    'C1': ('LinearColor', (1, 0.7, 1, 0)), 'C1T': ('LinearColor', (1, 0.7, 1, 0)),
    'C2': ('LinearColor', (0, 1, 0.5, 1)), 'C2T': ('LinearColor', (0, 1, 0.5, 1)),
    'C3': ('LinearColor', (0, 0, 0, 0)), 'C3T': ('LinearColor', (0, 0, 0, 0)),
}
OBJ_VARS = {'AlarmComp': '/Script/Engine.AudioComponent'}

FUNCS = {}   # nombre -> (parametros, codigo)


def fn(nombre, params, *stmts):
    cuerpo = '\n  '.join(stmts)
    p = ' '.join(params)
    FUNCS[nombre] = (params, f'(fn {nombre} ({p})\n  {cuerpo})')


# ------------------------------------------------------------------------------------------
# Mensajes en pantalla
# ------------------------------------------------------------------------------------------
fn('Mensaje', ['T', 'Sb'], S('Title', 'T'), S('Sub', 'Sb'), S('MsgTime', '0.0'), S('TitleA', '0.0'), S('SubA', '0.0'))
fn('Aviso', ['Slot'], S('Warn', 'Slot'), S('WarnTime', G('RealTime')))

# ------------------------------------------------------------------------------------------
# Nuevo latido: historial, siguiente intervalo RR (irregular en fibrilacion auricular)
# ------------------------------------------------------------------------------------------
fn('NuevoLatido', [],
   S('H7', G('H6')), S('H6', G('H5')), S('H5', G('H4')), S('H4', G('H3')), S('H3', G('H2')),
   S('H2', G('H1')), S('H1', G('H0')), S('H0', G('PrevBeatStart')),
   S('PrevBeatStart', G('BeatStart')), S('PrevRR', G('RR')),
   f'(bind atraso (- {G("SimTime")} (+ {G("BeatStart")} {G("RR")})))',
   f'(if (> atraso 0.3)\n    {S("BeatStart", G("SimTime"))}\n    (else {S("BeatStart", suma(G("BeatStart"), G("RR")))}))',
   f'(bind base (/ 60.0 ({MAXF} {G("HR")} 20.0)))',
   f'(if (> {G("AFib")} 0.5)\n    {S("RR", mul("base", f"({RND} 0.6 1.45)"))}\n    (else {S("RR", mul("base", f"({RND} 0.97 1.03)"))}))',
   S('S1Done', 'false'), S('S2Done', 'false'))

# ------------------------------------------------------------------------------------------
# Sonidos sincronizados con el ciclo: R1 (cierre AV) + pitido del monitor, R2 (cierre semilunar)
# ------------------------------------------------------------------------------------------
fn('Sonidos', [],
   f'(bind tb (- {G("SimTime")} {G("BeatStart")}))',
   f'(bind k (Math|Float|Sqrt ({CL} (/ {G("RR")} 0.8) 0.35 2.0)))',
   f'(bind pr (- 0.16 (* 0.03 ({CL} (/ (- 0.8 {G("RR")}) 0.45) 0.0 1.0))))',
   f'(bind late (< (+ {G("VFib")} {G("Asyst")}) 0.5))',
   f'(if (and (not {G("S1Done")}) (>= tb (+ pr 0.03)))\n'
   f'    {S("S1Done", "true")}\n'
   f'    (if late\n'
   f'      {snd("S1_lub", mul("0.9", G("Vol")))}\n'
   f'      {snd("Monitor_beep", mul("0.35", G("Vol")), f"({CL} (- (* 1.5 {G(chr(83) + chr(112) + chr(79) + chr(50))}) 0.5) 0.6 1.0)")}))',
   f'(if (and (not {G("S2Done")}) (>= tb (+ pr (- (* 0.40 k) 0.02))))\n'
   f'    {S("S2Done", "true")}\n'
   f'    (if late\n'
   f'      {snd("S2_dub", mul("0.75", G("Vol")))}))')

# ------------------------------------------------------------------------------------------
# Simulacion por cuadro
# ------------------------------------------------------------------------------------------
fn('Simular', ['Delta'],
   f'(bind dt (* Delta {G("TimeScale")}))',
   S('SimTime', suma(G('SimTime'), 'dt')),
   S('RealTime', suma(G('RealTime'), 'Delta')),
   S('MsgTime', suma(G('MsgTime'), 'Delta')),
   f'(bind kc (- 1.0 ({EXP} (* -2.2 Delta))))',
   S('C1', f'({LLC} {G("C1")} {G("C1T")} kc)'),
   S('C2', f'({LLC} {G("C2")} {G("C2T")} kc)'),
   S('C3', f'({LLC} {G("C3")} {G("C3T")} kc)'),
   S('HR', fi(G('HR'), G('HRTarget'), 0.8)),
   S('AFib', fi(G('AFib'), G('AFibT'), 1.5)),
   S('VFib', fi(G('VFib'), G('VFibT'), 4.0)),
   S('Asyst', fi(G('Asyst'), G('AsystT'), 4.0)),
   S('MI', fi(G('MI'), G('MIT'), 0.6)),
   S('Exer', fi(G('Exer'), G('ExerT'), 0.5)),
   S('BodyOut', fi(G('BodyOut'), G('BodyOutT'), 1.5)),
   S('LabF', fi(G('LabF'), G('LabFT'), 3.0)),
   S('HudF', fi(G('HudF'), G('HudFT'), 3.0)),
   S('CompDepth', fi(G('CompDepth'), '0.0', 7.0)),
   S('TitleA', fi(G('TitleA'), f'(select (< {G("MsgTime")} 8.0) 1.0 0.0)', 3.0)),
   S('SubA', fi(G('SubA'), f'(select (< {G("MsgTime")} 10.0) 1.0 0.0)', 3.0)),
   S('WarnA', fi(G('WarnA'), f'(select (< (- {G("RealTime")} {G("WarnTime")}) 2.5) 1.0 0.0)', 6.0)),
   # latidos (solo si el corazon bombea)
   f'(bind paro (> (+ {G("VFibT")} {G("AsystT")}) 0.5))',
   f'(if (not paro)\n    (if (>= (- {G("SimTime")} {G("BeatStart")}) {G("RR")})\n      {CALL("NuevoLatido")}))',
   # flujo de sangre (gasto cardiaco) y RCP
   f'(bind bomba (- 1.0 ({CL} (+ {G("VFib")} {G("Asyst")}) 0.0 1.0)))',
   f'(bind rcp (* (- 1.0 bomba) ({EXP} (* -1.2 (- {G("RealTime")} {G("LastComp")})))))',
   S('CPRAmt', 'rcp'),
   f'(bind tb (- {G("SimTime")} {G("BeatStart")}))',
   f'(bind pulsatil (+ 0.55 (* 0.9 ({EXP} (* -1.0 ({SQ} (/ (- tb 0.36) 0.12)))))))',
   f'(bind ritmo (* (/ {G("HR")} 72.0) (+ 1.0 (* 0.6 {G("Exer")}))))',
   S('FlowA', suma(G('FlowA'), mul('dt', suma(mul('120.0', 'ritmo', 'bomba', 'pulsatil'), mul('60.0', 'rcp'))))),
   S('FlowV', suma(G('FlowV'), mul('dt', suma(mul('70.0', 'ritmo', 'bomba'), mul('30.0', 'rcp'))))),
   # respiracion
   S('RespRate', fi(G('RespRate'), suma('14.0', mul('16.0', G('Exer')), mul('6.0', G('MI'))), 0.5)),
   S('Breath', suma(G('Breath'), mul('dt', f'(/ {G("RespRate")} 60.0)'))),
   # signos vitales
   S('SpO2', fi(G('SpO2'), f'(- 0.98 (+ (* 0.04 {G("MI")}) (* 0.22 (- 1.0 bomba))))', 0.15)),
   S('Sys', fi(G('Sys'), suma(mul('bomba', f'(- (+ 120.0 (* 45.0 {G("Exer")})) (* 28.0 {G("MI")}))'), mul('55.0', 'rcp')), 2.0)),
   S('Dia', fi(G('Dia'), suma(mul('bomba', f'(- 80.0 (+ (* 6.0 {G("Exer")}) (* 12.0 {G("MI")})))'), mul('15.0', 'rcp')), 2.0)),
   S('SV', mul('bomba', f'(- (+ 70.0 (* 35.0 {G("Exer")})) (* 25.0 {G("MI")}))')),
   S('CO', f'(/ (* {G("HR")} {G("SV")}) 1000.0)'),
   # desfibrilador: termina la carga
   f'(if (and (> {G("DefibState")} 0.5) (< {G("DefibState")} 1.5))\n'
   f'    (if (> (- {G("RealTime")} {G("ChargeStart")}) 2.6)\n'
   f'      {S("DefibState", "2.0")}\n'
   f'      {snd("Desfib_listo", 0.6)}\n'
   f'      {CALL("Aviso", Slot="19.0")}))',
   # la fibrilacion ventricular sin tratamiento degenera en asistolia
   f'(if (> {G("VFibT")} 0.5)\n'
   f'    (if (> (- {G("RealTime")} {G("ArrestTime")}) 50.0)\n'
   f'      {S("VFibT", "0.0")}\n'
   f'      {S("AsystT", "1.0")}\n'
   f'      {S("CompCount", "0.0")}\n'
   f'      {CALL("Mensaje", T="12.0", Sb="40.0")}))',
   # animacion de entrada: el arbol vascular crece desde el corazon
   f'(if {G("IntroOn")}\n'
   f'    {S("IntroFront", suma(G("IntroFront"), mul("Delta", "520.0")))}\n'
   f'    (if (> {G("IntroFront")} 2300.0)\n'
   f'      {S("IntroOn", "false")}\n'
   f'      {S("IntroFront", "99999.0")}\n'
   f'      {S("BodyOutT", "0.12")}))')

# ------------------------------------------------------------------------------------------
# Escribe todo en la Material Parameter Collection
# ------------------------------------------------------------------------------------------
fn('EscribirMPC', [],
   setv('TIEMPO', lc(G('SimTime'), G('RealTime'), G('TimeScale'), '0.0')),
   setv('LATIDO', lc(G('BeatStart'), G('RR'), G('PrevBeatStart'), G('PrevRR'))),
   setv('RITMO', lc(G('HR'), G('AFib'), G('VFib'), G('Asyst'))),
   setv('FLUJO', lc(G('FlowA'), G('FlowV'), '0.0', '0.0')),
   setv('RESP', lc(G('Breath'), G('RespRate'), G('SpO2'), '0.0')),
   setv('CAPAS1', G('C1')),
   f'(bind (c2r c2g c2b c2a) (Utilities|Struct|BreakLinearColor {G("C2")}))',
   setv('CAPAS2', lc('c2r', mul('c2g', G('LabF')), 'c2b', mul('c2a', G('HudF')))),
   setv('CAPAS3', G('C3')),
   setv('PATO', lc(G('MI'), G('MITime'), G('DefibTime'), G('CPRAmt'))),
   setv('RCPV', lc(G('CompDepth'), G('LastComp'), G('CompRate'), G('Feedback'))),
   setv('PRES', lc(G('Sys'), G('Dia'), G('CO'), G('SV'))),
   setv('INTRO', lc(G('IntroFront'), '0.0', G('BodyOut'), '1.0')),
   setv('EJER', lc(G('Exer'), '0.0', '0.0', '0.0')),
   setv('HIST0', lc(G('H0'), G('H1'), G('H2'), G('H3'))),
   setv('HIST1', lc(G('H4'), G('H5'), G('H6'), G('H7'))),
   setv('FISIO', lc('1800.0', '1.0', '0.25', '1.0')),
   setv('CONF', lc(G('FlipF'), '0.0', '1.0', '1.0')),
   setv('TEXTOS', lc(G('Title'), G('TitleA'), G('Sub'), G('SubA'))),
   setv('TEXTOS2', lc(G('Warn'), G('WarnA'), G('Mode'), '0.0')),
   setv('ECG', lc(G('MI'), '0.02', '250.0', '1.0')))

# ------------------------------------------------------------------------------------------
# Escenas (teclas 1-8)
# ------------------------------------------------------------------------------------------
ESCENAS = {
    # modo: (CAPAS1 vasos/organos/corazon/-, CAPAS2 zoom/etiquetas/conduccion/monitor, CAPAS3 pulm/sist/pulsos/perfusion, titulo, subtitulo)
    1: ((1, 0.7, 1, 0), (0, 1, 0.5, 1), (0, 0, 0, 0), 1, 21),
    2: ((0.10, 0.12, 1, 0), (1, 1, 0.6, 1), (0, 0, 0, 0), 2, 22),
    3: ((0.06, 0.08, 1, 0), (1, 1, 1.0, 1), (0, 0, 0, 0), 3, 23),
    4: ((1, 0.8, 1, 0), (0, 1, 0.4, 1), (1, 0, 0, 0), 4, 24),
    5: ((1, 0.6, 1, 0), (0, 1, 0.4, 1), (0, 1, 0, 0), 5, 25),
    6: ((1, 0.4, 1, 0), (0, 1, 0.4, 1), (0, 0, 1, 0), 6, 26),
    7: ((0.7, 1, 1, 0), (0, 1, 0.4, 1), (0, 0, 0, 1), 7, 27),
}
casos = [f'(:0 {CALL("Mensaje", T="1.0", Sb="21.0")})']   # el switch del DSL exige casos 0..N consecutivos
for m, (c1, c2, c3, t, sb) in ESCENAS.items():
    casos.append(f'(:{m}\n      {S("C1T", lc(*c1))}\n      {S("C2T", lc(*c2))}\n      {S("C3T", lc(*c3))}\n'
                 f'      {CALL("Mensaje", T=f"{t}.0", Sb=f"{sb}.0")})')
casos.append(f'(:8\n      {S("C1T", lc(1, 0.7, 1, 0))}\n      {S("C2T", lc(0, 1, 0.5, 1))}\n      {S("C3T", lc(0, 0, 0, 0))}\n'
             f'      {S("IntroOn", "true")}\n      {S("IntroFront", "0.0")}\n      {S("BodyOutT", "1.0")}\n'
             f'      {snd("Transicion", 0.6)}\n      {CALL("Mensaje", T="1.0", Sb="21.0")})')
fn('Modo', ['M'], S('Mode', 'M'), '(switch int M\n    ' + '\n    '.join(casos) + ')')

# ------------------------------------------------------------------------------------------
# Alarma, desfibrilacion, compresiones, pulso del visitante, reinicio
# ------------------------------------------------------------------------------------------
fn('IniciarAlarma', [],
   S('AlarmComp', '(Audio|SpawnSound2D :Sound "/Game/Audio/Alarma_FV.Alarma_FV" :VolumeMultiplier 0.45)'))
fn('DetenerAlarma', [],
   f'(Utilities|IsValid {G("AlarmComp")}\n    (:"Is Valid"\n      (Audio|Components|Audio|Stop :self {G("AlarmComp")})))')
fn('Descarga', [],
   S('DefibState', '0.0'), S('DefibTime', G('SimTime')),
   snd('Desfib_descarga', 1.0),
   f'(if (> {G("VFibT")} 0.5)\n'
   f'    {S("VFibT", "0.0")}\n    {S("AsystT", "0.0")}\n    {S("HRTarget", "92.0")}\n    {S("HR", "92.0")}\n'
   f'    {S("BeatStart", suma(G("SimTime"), "0.9"))}\n    {S("RR", "0.65")}\n'
   f'    {S("S1Done", "true")}\n    {S("S2Done", "true")}\n'
   f'    {CALL("Mensaje", T="13.0", Sb="41.0")}\n'
   f'    (elif (> {G("AFibT")} 0.5)\n'
   f'      {S("AFibT", "0.0")}\n      {S("HRTarget", "75.0")}\n      {CALL("Mensaje", T="13.0", Sb="42.0")}\n'
   f'      (elif (> {G("AsystT")} 0.5)\n'
   f'        {CALL("Aviso", Slot="43.0")}\n'
   f'        (else {CALL("Aviso", Slot="44.0")}))))')
fn('Desfibrilador', [],
   f'(if (< {G("DefibState")} 0.5)\n'
   f'    {S("DefibState", "1.0")}\n    {S("ChargeStart", G("RealTime"))}\n'
   f'    {snd("Desfib_carga", 0.6)}\n    {CALL("Aviso", Slot="18.0")}\n'
   f'    (elif (> {G("DefibState")} 1.5)\n      {CALL("Descarga")}))')
fn('Compresion', [],
   f'(bind intervalo (- {G("RealTime")} {G("LastComp")}))',
   S('LastComp', G('RealTime')), S('CompDepth', '1.0'), S('CompCount', suma(G('CompCount'), '1.0')),
   f'(if (and (> intervalo 0.25) (< intervalo 2.0))\n'
   f'    {S("CompRate", f"(Math|Float|Lerp {G(chr(67) + chr(111) + chr(109) + chr(112) + chr(82) + chr(97) + chr(116) + chr(101))} (/ 60.0 intervalo) 0.5)")})',
   S('PrevBeatStart', G('BeatStart')), S('PrevRR', G('RR')),
   S('BeatStart', G('SimTime')), S('RR', f'({CL} intervalo 0.3 1.5)'),
   snd('RCP_click', 0.7),
   f'(if (< {G("CompRate")} 95.0)\n'
   f'    {S("Feedback", "1.0")}\n    {CALL("Aviso", Slot="33.0")}\n'
   f'    (elif (> {G("CompRate")} 125.0)\n'
   f'      {S("Feedback", "3.0")}\n      {CALL("Aviso", Slot="35.0")}\n'
   f'      (else {S("Feedback", "2.0")} {CALL("Aviso", Slot="34.0")})))',
   f'(if (and (> {G("AsystT")} 0.5) (> {G("CompCount")} 30.0))\n'
   f'    {S("AsystT", "0.0")}\n    {S("VFibT", "1.0")}\n    {S("CompCount", "0.0")}\n'
   f'    {S("ArrestTime", G("RealTime"))}\n    {CALL("Mensaje", T="11.0", Sb="31.0")})')
fn('TapPulso', [],
   f'(bind intervalo (- {G("RealTime")} {G("LastTap")}))',
   S('LastTap', G('RealTime')),
   f'(if (and (> intervalo 0.3) (< intervalo 2.0))\n'
   f'    {S("TapRate", f"(Math|Float|Lerp {G(chr(84) + chr(97) + chr(112) + chr(82) + chr(97) + chr(116) + chr(101))} (/ 60.0 intervalo) 0.5)")}\n'
   f'    {S("HRTarget", G("TapRate"))}\n'
   f'    {S("HR", f"(Math|Float|Lerp {G(chr(72) + chr(82))} {G(chr(84) + chr(97) + chr(112) + chr(82) + chr(97) + chr(116) + chr(101))} 0.5)")})',
   f'(if (!= {G("Mode")} 15.0)\n    {S("Mode", "15.0")}\n    {CALL("Mensaje", T="15.0", Sb="36.0")})')
fn('Reiniciar', [],
   S('AFibT', '0.0'), S('VFibT', '0.0'), S('AsystT', '0.0'), S('MIT', '0.0'), S('ExerT', '0.0'),
   S('HRTarget', '72.0'), S('TimeScale', '1.0'), S('Slow', 'false'), S('DefibState', '0.0'), S('TourOn', 'false'),
   CALL('Modo', M='1.0'))

# ------------------------------------------------------------------------------------------
# Teclado: un solo punto de entrada con un codigo por tecla
# ------------------------------------------------------------------------------------------
TECLAS = {  # tecla de Unreal -> codigo
    '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, '0': 10,
    'E': 20, 'I': 21, 'A': 22, 'F': 23, 'V': 24, 'D': 25, 'SpaceBar': 26, 'P': 27, 'S': 28, 'H': 29, 'L': 30,
    'T': 31, 'Up': 32, 'Down': 33, 'Enter': 25,
}
casos = [f'(:{m} {CALL("Modo", M=f"{m}.0")})' for m in range(1, 9)]
casos += [
    f'(:9 {CALL("IniciarTour")})',
    f'(:10 {CALL("Reiniciar")})',
    f'(:20\n      (if (> {G("ExerT")} 0.5)\n        {S("ExerT", "0.0")}\n        {S("HRTarget", "72.0")}\n'
    f'        {CALL("Mensaje", T="1.0", Sb="21.0")}\n'
    f'        (else {S("ExerT", "1.0")} {S("HRTarget", "150.0")} {CALL("Mensaje", T="8.0", Sb="28.0")})))',
    f'(:21\n      {S("MIT", "1.0")}\n      {S("MITime", G("SimTime"))}\n      {S("HRTarget", "108.0")}\n'
    f'      {CALL("Mensaje", T="9.0", Sb="29.0")})',
    f'(:22\n      {S("MIT", "0.0")}\n      {S("HRTarget", "80.0")}\n      {CALL("Mensaje", T="20.0", Sb="39.0")})',
    f'(:23\n      (if (> {G("AFibT")} 0.5)\n        {S("AFibT", "0.0")}\n        {S("HRTarget", "72.0")}\n'
    f'        {CALL("Mensaje", T="1.0", Sb="21.0")}\n'
    f'        (else {S("AFibT", "1.0")} {S("HRTarget", "125.0")} {CALL("Mensaje", T="10.0", Sb="30.0")})))',
    f'(:24\n      (if (< {G("VFibT")} 0.5)\n        {S("VFibT", "1.0")}\n        {S("AsystT", "0.0")}\n'
    f'        {S("ArrestTime", G("RealTime"))}\n        {S("CompCount", "0.0")}\n'
    f'        {CALL("Mensaje", T="11.0", Sb="31.0")}))',
    f'(:25 {CALL("Desfibrilador")})',
    f'(:26\n      (if (> (+ {G("VFibT")} {G("AsystT")}) 0.5)\n        {CALL("Compresion")}\n'
    f'        (else {CALL("TapPulso")})))',
    f'(:27 {S("Mode", "15.0")} {CALL("Mensaje", T="15.0", Sb="36.0")})',
    f'(:28\n      (if {G("Slow")}\n        {S("Slow", "false")}\n        {S("TimeScale", "1.0")}\n'
    f'        (else {S("Slow", "true")} {S("TimeScale", "0.25")} {CALL("Aviso", Slot="17.0")})))',
    f'(:29 {S("HudFT", "(- 1.0 " + G("HudFT") + ")")})',
    f'(:30 {S("LabFT", "(- 1.0 " + G("LabFT") + ")")})',
    f'(:31 {S("FlipF", "(- 1.0 " + G("FlipF") + ")")})',
    f'(:32 {S("HRTarget", f"({MINF} (+ {G(chr(72) + chr(82) + chr(84) + chr(97) + chr(114) + chr(103) + chr(101) + chr(116))} 10.0) 190.0)")})',
    f'(:33 {S("HRTarget", f"({MAXF} (- {G(chr(72) + chr(82) + chr(84) + chr(97) + chr(114) + chr(103) + chr(101) + chr(116))} 10.0) 35.0)")})',
]
# el switch del DSL exige casos consecutivos 0..N: se renumeran los codigos
RENUM = {10: 0, 20: 10, 21: 11, 22: 12, 23: 13, 24: 14, 25: 15, 26: 16, 27: 17, 28: 18, 29: 19, 30: 20, 31: 21,
         32: 22, 33: 23}
import re as _re   # noqa: E402
casos = [_re.sub(r'^\(:(\d+)', lambda mm: f'(:{RENUM.get(int(mm.group(1)), int(mm.group(1)))}', c) for c in casos]
TECLAS = {k: RENUM.get(v, v) for k, v in TECLAS.items()}
fn('Tecla', ['Code'], '(switch int Code\n    ' + '\n    '.join(casos) + ')')

# ------------------------------------------------------------------------------------------
# Recorrido guiado (tecla 9): avanza solo de escena en escena
# ------------------------------------------------------------------------------------------
# Espectaculo automatico en bucle: (duracion en s, accion al entrar al paso)
LIMPIAR = ' '.join([S('AFibT', '0.0'), S('VFibT', '0.0'), S('AsystT', '0.0'), S('MIT', '0.0'), S('ExerT', '0.0'),
                    S('HRTarget', '72.0'), S('DefibState', '0.0')])
TOUR = [
    (14.0, f'{LIMPIAR} {CALL("Modo", M="8.0")}'),                                     # intro: crece el arbol vascular
    (12.0, CALL('Modo', M='1.0')),                                                     # vista general
    (16.0, CALL('Modo', M='2.0')),                                                     # corazon ampliado
    (14.0, CALL('Modo', M='3.0')),                                                     # sistema electrico
    (12.0, CALL('Modo', M='4.0')),                                                     # circulacion pulmonar
    (12.0, CALL('Modo', M='5.0')),                                                     # circulacion sistemica
    (11.0, CALL('Modo', M='6.0')),                                                     # puntos de pulso
    (11.0, CALL('Modo', M='7.0')),                                                     # reparto del flujo
    (12.0, f'{CALL("Modo", M="1.0")} {S("ExerT", "1.0")} {S("HRTarget", "150.0")} {CALL("Mensaje", T="8.0", Sb="28.0")}'),
    (14.0, f'{S("ExerT", "0.0")} {S("MIT", "1.0")} {S("MITime", G("SimTime"))} {S("HRTarget", "108.0")} '
           f'{CALL("Mensaje", T="9.0", Sb="29.0")}'),
    (7.0, f'{S("MIT", "0.0")} {S("HRTarget", "80.0")} {CALL("Mensaje", T="20.0", Sb="39.0")}'),
    (8.0, f'{S("VFibT", "1.0")} {S("ArrestTime", G("RealTime"))} {CALL("Mensaje", T="11.0", Sb="31.0")}'),
    (3.0, CALL('Desfibrilador')),                                                      # carga
    (8.0, CALL('Desfibrilador')),                                                      # descarga -> ritmo recuperado
    (9.0, f'{CALL("Modo", M="1.0")} {CALL("Mensaje", T="16.0", Sb="38.0")}'),          # cierre
]
fn('IniciarTour', [], S('TourOn', 'true'), S('TourStep', '0.0'), S('TourTime', '0.0'), TOUR[0][1])
pasos = []
for i, (dur, _) in enumerate(TOUR):
    j = (i + 1) % len(TOUR)
    accion = f'{S("TourStep", f"{j}.0")} {S("TourTime", "0.0")} {TOUR[j][1]}'
    pasos.append(f'(:{i} (if (> {G("TourTime")} {dur}) {accion}))')
CAPTURAS = True   # guarda una captura 1920x1080 de cada escena (Saved/Screenshots) para revisar y para el reporte
fn('Tour', ['Delta'], S('TourTime', suma(G('TourTime'), 'Delta')),
   (f'(if (and (> {G("TourTime")} 6.0) (<= (- {G("TourTime")} Delta) 6.0))\n'
    f'    (Development|ExecuteConsoleCommand :Command "HighResShot 1920x1080"))') if CAPTURAS else '',
   f'(switch int {G("TourStep")}\n    ' + '\n    '.join(pasos) + ')')

# ------------------------------------------------------------------------------------------
# Eventos
# ------------------------------------------------------------------------------------------
EVENTOS = (
    '(event EventBeginPlay\n'
    '  (bind pc (Game|GetPlayerController 0))\n'
    '  (Input|EnableInput :PlayerController pc)\n'
    '  (bind cam (Actor|GetActorOfClass :ActorClass "/Script/Engine.CameraActor"))\n'
    '  (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget cam :BlendTime 0.0)\n'
    f'  {CALL("IniciarTour")})\n'
    '(event EventTick (DeltaSeconds)\n'
    f'  {CALL("Simular", Delta="DeltaSeconds")}\n'
    f'  (if (< {G("RealTime")} 2.0) (Game|Player|SetViewTargetwithBlend :self (Game|GetPlayerController 0) :NewViewTarget (Actor|GetActorOfClass :ActorClass "/Script/Engine.CameraActor") :BlendTime 0.0))\n'
    f'  (if {G("TourOn")} {CALL("Tour", Delta="DeltaSeconds")})\n'
    f'  {CALL("EscribirMPC")})')

ORDEN = ['Mensaje', 'Aviso', 'NuevoLatido', 'Simular', 'EscribirMPC', 'Modo', 'Descarga', 'Desfibrilador',
         'Compresion', 'TapPulso', 'Reiniciar', 'IniciarTour', 'Tour', 'Tecla']
OBJ_VARS = {}
PARAM_TIPOS = {'T': 'float', 'Sb': 'float', 'Slot': 'float', 'Delta': 'float', 'M': 'float', 'Code': 'int'}

spec = {
    'vars': [{'name': k, 'type': t, 'default': d} for k, (t, d) in VARS.items()],
    'obj_vars': [{'name': k, 'class': c} for k, c in OBJ_VARS.items()],
    'funcs': [{'name': n, 'params': [{'name': p, 'type': PARAM_TIPOS[p]} for p in FUNCS[n][0]]} for n in ORDEN],
    'keys': [{'key': k, 'code': c} for k, c in TECLAS.items()],
}
with open(os.path.join(OUT, 'spec.json'), 'w', encoding='utf-8') as f:
    json.dump(spec, f, indent=1)
for n in ORDEN:
    with open(os.path.join(OUT, n + '.txt'), 'w', encoding='utf-8') as f:
        f.write(FUNCS[n][1])
with open(os.path.join(OUT, 'EventGraph.txt'), 'w', encoding='utf-8') as f:
    f.write(EVENTOS)
total = sum(len(FUNCS[n][1]) for n in ORDEN) + len(EVENTOS)
print('funciones', len(ORDEN), 'variables', len(VARS), 'caracteres DSL', total)
