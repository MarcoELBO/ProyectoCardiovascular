# -*- coding: utf-8 -*-
"""
configurar_obs.py - Crea en OBS Studio la coleccion de escenas y el perfil "CardioMapping".

Escenas:
  1 Unreal en vivo   captura de la ventana del juego de Unreal (CardioMapping)
  2 Video grabado    el MP4 de la proyeccion en bucle (respaldo sin Unreal)
  3 Calibracion      cuadricula con la silueta para alinear en Map Club
Perfil: 1920x1080 a 60 fps, grabacion MP4 hibrido (no se corrompe si se cierra OBS) en video/.
OBS debe estar CERRADO al ejecutar este script.
"""
import json
import os
import uuid

APP = os.path.join(os.environ['APPDATA'], 'obs-studio')
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO = os.path.join(BASE, 'video').replace('\\', '/')
MP4 = VIDEO + '/proyeccion_cardiovascular.mp4'
CALIB = os.path.join(BASE, 'mapclub', 'Calibracion_1920x1080.png').replace('\\', '/')


def fuente(tipo, nombre, settings):
    return {
        'prev_ver': 536870913, 'name': nombre, 'uuid': str(uuid.uuid4()), 'id': tipo, 'versioned_id': tipo,
        'settings': settings, 'mixers': 255 if tipo == 'ffmpeg_source' else 0, 'sync': 0, 'flags': 0,
        'volume': 1.0, 'balance': 0.5, 'enabled': True, 'muted': False, 'push-to-mute': False,
        'push-to-mute-delay': 0, 'push-to-talk': False, 'push-to-talk-delay': 0, 'hotkeys': {},
        'deinterlace_mode': 0, 'deinterlace_field_order': 0, 'monitoring_type': 0, 'private_settings': {},
    }


def escena(nombre, hijo):
    item = {
        'name': hijo['name'], 'source_uuid': hijo['uuid'], 'visible': True, 'locked': False,
        'rot': 0.0, 'scale_ref': {'x': 1920.0, 'y': 1080.0}, 'align': 5, 'bounds_type': 2, 'bounds_align': 0,
        'bounds_crop': False, 'crop_left': 0, 'crop_top': 0, 'crop_right': 0, 'crop_bottom': 0, 'id': 1,
        'group_item_backup': False, 'pos': {'x': 0.0, 'y': 0.0}, 'pos_rel': {'x': -1.7777777, 'y': -1.0},
        'scale': {'x': 1.0, 'y': 1.0}, 'scale_rel': {'x': 1.0, 'y': 1.0}, 'bounds': {'x': 1920.0, 'y': 1080.0},
        'bounds_rel': {'x': 3.5555555, 'y': 2.0}, 'scale_filter': 'disable', 'blend_method': 'default',
        'blend_type': 'normal', 'show_transition': {'duration': 0}, 'hide_transition': {'duration': 0},
        'private_settings': {},
    }
    s = fuente('scene', nombre, {'id_counter': 1, 'custom_size': False, 'items': [item]})
    s['mixers'] = 0
    return s


def main():
    ventana = fuente('window_capture', 'Ventana Unreal (juego)', {
        'window': 'CardioMapping (64-bit Development PCD3D_SM6):UnrealWindow:UnrealEditor.exe',
        'method': 2, 'priority': 0, 'cursor': False, 'client_area': True, 'compatibility': False,
        'force_sdr': False})
    video = fuente('ffmpeg_source', 'Video proyeccion', {
        'local_file': MP4, 'is_local_file': True, 'looping': True, 'restart_on_activate': False,
        'close_when_inactive': False, 'hw_decode': True})
    calib = fuente('image_source', 'Cuadricula de calibracion', {'file': CALIB, 'unload': False})
    e1, e2, e3 = escena('1 Unreal en vivo', ventana), escena('2 Video grabado', video), escena('3 Calibracion', calib)
    col = {
        'current_scene': e1['name'], 'current_program_scene': e1['name'],
        'scene_order': [{'name': e['name']} for e in (e1, e2, e3)],
        'name': 'CardioMapping', 'sources': [ventana, video, calib, e1, e2, e3], 'groups': [],
        'quick_transitions': [], 'transitions': [], 'saved_projectors': [], 'current_transition': 'Fade',
        'transition_duration': 300, 'preview_locked': False, 'scaling_enabled': False, 'scaling_level': 0,
        'scaling_off_x': 0.0, 'scaling_off_y': 0.0, 'virtual-camera': {'type2': 3}, 'modules': {
            'scripts-tool': [], 'output-timer': {'streamTimerHours': 0, 'streamTimerMinutes': 15,
                                                 'streamTimerSeconds': 30, 'recordTimerHours': 0,
                                                 'recordTimerMinutes': 15, 'recordTimerSeconds': 30,
                                                 'autoStartStreamTimer': False, 'autoStartRecordTimer': False,
                                                 'pauseRecordTimer': True}},
    }
    os.makedirs(os.path.join(APP, 'basic', 'scenes'), exist_ok=True)
    with open(os.path.join(APP, 'basic', 'scenes', 'CardioMapping.json'), 'w', encoding='utf-8') as f:
        json.dump(col, f, indent=4, ensure_ascii=False)

    prof = os.path.join(APP, 'basic', 'profiles', 'CardioMapping')
    os.makedirs(prof, exist_ok=True)
    ini = f"""[General]
Name=CardioMapping

[Video]
BaseCX=1920
BaseCY=1080
OutputCX=1920
OutputCY=1080
FPSType=1
FPSInt=60
FPSCommon=60
ScaleType=bicubic
ColorFormat=NV12
ColorSpace=709
ColorRange=Partial

[Output]
Mode=Simple

[SimpleOutput]
FilePath={VIDEO.replace('/', chr(92))}
RecFormat2=hybrid_mp4
RecQuality=HQ
RecEncoder=nvenc
StreamEncoder=nvenc
FileNameWithoutSpace=true
RecRB=false

[Audio]
SampleRate=48000
ChannelSetup=Stereo
"""
    with open(os.path.join(prof, 'basic.ini'), 'w', encoding='utf-8') as f:
        f.write(ini)
    print('OBS listo:', os.path.join(APP, 'basic', 'scenes', 'CardioMapping.json'))


if __name__ == '__main__':
    main()
