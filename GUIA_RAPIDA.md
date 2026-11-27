# Proyección del sistema cardiovascular: guía rápida

## Cómo se ejecuta
1. Conecta el cargador de la laptop. Con el ahorro de batería, Windows deja de dibujar las ventanas.
2. Doble clic en `1_Proyeccion_en_ventana.bat`. Se abre Unreal en una ventana de 1920×1080 y el espectáculo arranca solo y en bucle (unos 2 min 45 s).
   - Si no vas a usar Map Club, usa `2_Proyeccion_pantalla_completa.bat` (Alt+F4 para salir).
3. Abre OBS, ve a **Colección de escenas → CardioMapping** y luego a **Perfil → CardioMapping**:
   - `1 Unreal en vivo`: captura la ventana del juego.
   - `2 Video grabado`: reproduce `video/proyeccion_cardiovascular.mp4` en bucle, cuando exista.
   - `3 Calibracion`: muestra la cuadrícula con la silueta.
   - Pulsa **Iniciar cámara virtual**.
4. En https://map.club agrega una Surface con capa **Webcam**, elige **OBS Virtual Camera** y pásala a pantalla completa en el proyector.
5. Calibra el día de la demo: pon OBS en la escena `3 Calibracion` y ajusta en Map Club con *corner pin* y *mesh warp* hasta que la silueta coincida con el maniquí. Luego vuelve a `1 Unreal en vivo`.

## Orden del espectáculo automático
Intro (el árbol vascular crece desde el corazón) → vista general → corazón de 4 cámaras (válvulas y fases del ciclo) → sistema eléctrico (nodo SA, nodo AV, haz de His, Purkinje) → circulación pulmonar → circulación sistémica → puntos de pulso → reparto del flujo → ejercicio → infarto (trombo, zona isquémica, dolor irradiado) → angioplastia → fibrilación ventricular → desfibrilación → "Cuida tu corazón".

## Teclas opcionales (con la ventana del juego activa)
| Tecla | Acción | Tecla | Acción |
|---|---|---|---|
| 1-8 | Escenas | 9 | Reiniciar el recorrido automático |
| 0 | Volver a lo normal | E | Ejercicio |
| I | Infarto | A | Angioplastia |
| F | Fibrilación auricular | V | Fibrilación ventricular |
| D / Enter | Desfibrilador (cargar y descargar) | Espacio | RCP en paro; si no hay paro, "tócate el pulso" |
| S | Cámara lenta | H | Monitor de signos vitales |
| L | Etiquetas | T | Voltear textos 180° |
| ↑ ↓ | Subir o bajar la frecuencia cardiaca | | |

## Dónde está cada cosa
- Proyecto de Unreal: `CardioMapping.uproject`, en la raíz de esta carpeta.
  - Mapa: `Mapa_Car`.
  - Material: `M_Proyeccion` (shader HLSL).
  - Lógica: `BP_Director` (Blueprint).
  - Parámetros: `MPC_Cardio`.
- Herramientas que generan todo, en `herramientas\` (Python):
  - `geometria.py`, `corazon.py` y `hornear.py`: anatomía y texturas.
  - `generar_textos.py`: textos y etiquetas.
  - `generar_shader.py`: shader.
  - `generar_bp.py`: Blueprint.
  - `configurar_obs.py`: OBS.
- Shader fuente: `shaders\proyeccion.hlsl`.
- Calibración: `mapclub\Calibracion_1920x1080.png`.
