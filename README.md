# 3D Mapping del Sistema Cardiovascular

Proyecto final de **Sistemas Inmersivos**. Se proyecta con luz el sistema cardiovascular sobre un maniquí
(torso de niño colgado en la pared). El fondo es negro y solo se iluminan el corazón, las arterias (rojo)
y las venas (azul), con latido, onda de pulso y flujo de sangre.

Herramientas: Unreal Engine 5.8, OBS Studio, Map Club (https://map.club), Audacity y Python.

## Uso rápido (demostración)
1. Conecta el proyector y extiende la pantalla (Win + P → Extender).
2. En Map Club crea una superficie y carga `mapclub/Calibracion_maniqui.png`.
3. Ajusta con *corner pin* y *mesh warp* hasta que el contorno coincida con el maniquí.
4. Cambia la capa por `video/proyeccion_maniqui.mp4`, actívale el bucle y ponla en pantalla completa.

## Contenido
| Carpeta / archivo | Qué es |
|---|---|
| `video/proyeccion_maniqui.mp4` | **Video final** para el maniquí (8 s en bucle) |
| `video/proyeccion_maniqui_con_audio.mp4` | El mismo video con latido (no se usó en la demo) |
| `video/proyeccion_cardiovascular.mp4` | Video base (cuerpo completo, horizontal) |
| `video/previa_maniqui.png` | Vista previa del video encimado sobre la foto del maniquí |
| `mapclub/` | Imágenes de calibración para Map Club |
| `audio/` | Efectos de sonido (latido S1/S2, monitor, alarma, desfibrilador) y pista de latido en bucle |
| `texturas/` | Texturas de la anatomía (vasos, órganos, textos) |
| `shaders/` | Shader HLSL del material de Unreal |
| `CardioMapping.uproject`, `Config/`, `Content/` | Proyecto de Unreal Engine 5.8 (versión interactiva con teclado) |
| `herramientas/` | Scripts de Python que generan todo |
| `guion/` | Guion de la proyección |
| `reporte/` | Reporte final (PDF y HTML) |
| `referencias/` | Foto y silueta del maniquí |
| `GUIA_RAPIDA.md` | Guía de la versión interactiva (Unreal + OBS + Map Club) |

## Regenerar los videos
```
py herramientas\generar_video.py      # video base
py herramientas\adaptar_maniqui.py    # video adaptado al maniquí
```
Requiere `numpy`, `pillow`, `pypng` e `imageio-ffmpeg` (`py -m pip install numpy pillow pypng imageio-ffmpeg`).
Las medidas de cada parte del maniquí están al inicio de `adaptar_maniqui.py`.

## Abrir en Unreal Engine
1. Instala **Unreal Engine 5.8** desde el Epic Games Launcher (con otra versión no abre).
2. Descarga el repositorio (Code → Download ZIP) y descomprímelo.
3. Doble clic en `CardioMapping.uproject`. La primera vez tarda varios minutos compilando shaders.
4. Se abre el mapa `Mapa_Car`; pulsa **Play**. El espectáculo arranca solo.

Para verlo sin abrir el editor usa `1_Proyeccion_en_ventana.bat` o `2_Proyeccion_pantalla_completa.bat`
(buscan Unreal en `C:\Program Files\Epic Games\UE_5.8`). Conecta el cargador: con ahorro de batería
Windows puede dejar de dibujar la ventana. Las teclas y escenas están en `GUIA_RAPIDA.md`.
