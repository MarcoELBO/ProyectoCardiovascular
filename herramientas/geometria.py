# -*- coding: utf-8 -*-
"""
geometria.py - Anatomia 2D (vista cenital) del sistema cardiovascular para la proyeccion.

Marco de la imagen: 1920 x 1080 px. Cabeza a la IZQUIERDA, pies a la DERECHA.
El lado IZQUIERDO del maniqui queda ARRIBA (y < 540) y el DERECHO abajo (y > 540).
Escala: 1920 px = 216 cm  ->  8.89 px por cm (igual que la camara ortografica de Unreal).

Todos los vasos se dibujan "desde el corazon hacia afuera". La direccion real del flujo
la decide el tipo de vaso (arteria: sale del corazon; vena: regresa al corazon).
"""
import math
import random

import numpy as np

W, H = 1920, 1080
MID = 540.0
PX_CM = W / 216.0
SMAX = 2000.0          # coordenada de flujo de las venas = SMAX - distancia al corazon
S_ESCALA = 4096.0      # normalizacion de la coordenada de flujo en la textura

# ---------------------------------------------------------------------------------------
# Corazon. Coordenadas locales (u, v): u = hacia la IZQUIERDA del paciente, v = caudal.
# Es la vista frontal de libro de texto (cabeza arriba) girada para que la cabeza quede
# a la izquierda de la imagen.
# ---------------------------------------------------------------------------------------
HEART_C = (515.0, 520.0)   # centro in situ (px)
HEART_S = 80.0             # px por unidad local in situ (corazon ~1.5x tamano real)
HEART_ZOOM_C = (690.0, 540.0)
HEART_ZOOM_S = 170.0


def hl(u, v, C=HEART_C, S=HEART_S):
    """Local del corazon -> pixel de la imagen."""
    return (C[0] + S * v, C[1] - S * u)


def M(pts):
    """Espejo izquierda/derecha del paciente (refleja en la linea media y = 540)."""
    return [(x, 2 * MID - y) for (x, y) in pts]


# Regiones (para efectos por zona: ejercicio, dolor irradiado, etc.)
R_TRONCO, R_CABEZA, R_BRAZO_I, R_BRAZO_D, R_ABDOMEN, R_PIERNA_I, R_PIERNA_D, R_PULMON = range(8)


class Vaso:
    def __init__(self, nombre, pts, r, red, arteria, pulmonar=False, padre=None,
                 region=R_TRONCO, orden=0, suavizar=True):
        self.nombre = nombre
        self.pts = [tuple(map(float, p)) for p in pts]
        if isinstance(r, (int, float)):
            r = (float(r), float(r))
        self.r = list(r)              # 2 valores (inicio, fin) o uno por punto de control
        self.red = red                # 'roja' (oxigenada) | 'azul' (desoxigenada)
        self.arteria = arteria        # True: el flujo se aleja del corazon y lleva onda de pulso
        self.pulmonar = pulmonar
        self.padre = padre
        self.region = region
        self.orden = orden
        self.suavizar = suavizar
        # se llenan al muestrear
        self.poly = None              # (N,2)
        self.rad = None               # (N,)
        self.dist = None              # (N,) distancia al corazon a lo largo del arbol (px)


def catmull_rom(pts, paso=3.0):
    p = np.asarray(pts, dtype=float)
    if len(p) < 3:
        n = max(2, int(math.ceil(np.linalg.norm(p[-1] - p[0]) / paso)) + 1)
        t = np.linspace(0, 1, n)[:, None]
        return p[0] * (1 - t) + p[-1] * t, np.linspace(0, 1, n)
    ext = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out, tpar = [], []
    nseg = len(p) - 1
    for i in range(nseg):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        L = np.linalg.norm(p2 - p1)
        n = max(2, int(math.ceil(L / paso)))
        ts = np.linspace(0, 1, n, endpoint=(i == nseg - 1))
        for t in ts:
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                       (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(q)
            tpar.append((i + t) / nseg)
    return np.array(out), np.array(tpar)


def muestrear(v, paso=3.0):
    if v.suavizar:
        poly, tpar = catmull_rom(v.pts, paso)
    else:
        poly, tpar = _lineal(v.pts, paso)
    r = v.r
    if len(r) == 2 and len(v.pts) != 2:
        rad = r[0] + (r[1] - r[0]) * tpar
    else:
        # un radio por punto de control
        k = np.clip(tpar * (len(r) - 1), 0, len(r) - 1 - 1e-9)
        i0 = np.floor(k).astype(int)
        f = k - i0
        rr = np.asarray(r)
        rad = rr[i0] * (1 - f) + rr[np.minimum(i0 + 1, len(rr) - 1)] * f
    v.poly, v.rad = poly, rad


def _lineal(pts, paso):
    out, tpar = [], []
    p = np.asarray(pts, float)
    nseg = len(p) - 1
    for i in range(nseg):
        L = np.linalg.norm(p[i + 1] - p[i])
        n = max(2, int(math.ceil(L / paso)))
        ts = np.linspace(0, 1, n, endpoint=(i == nseg - 1))
        for t in ts:
            out.append(p[i] * (1 - t) + p[i + 1] * t)
            tpar.append((i + t) / nseg)
    return np.array(out), np.array(tpar)


# =======================================================================================
# ARTERIAS SISTEMICAS (red roja, arteria=True)
# =======================================================================================
def arterias_sistemicas():
    A = []
    a = lambda *args, **kw: A.append(Vaso(*args, red='roja', arteria=True, **kw))

    # Aorta
    a('aorta_ascendente', [hl(-0.20, -0.47), hl(-0.33, -0.74), hl(-0.42, -1.00)], (10.0, 9.5))
    a('arco_aortico', [hl(-0.42, -1.00), hl(-0.35, -1.25), hl(-0.15, -1.38), hl(0.08, -1.30),
                       hl(0.15, -1.08)], (9.5, 9.0), padre='aorta_ascendente')
    a('aorta_toracica', [hl(0.15, -1.08), hl(0.14, -0.60), hl(0.12, 0.20), hl(0.10, 1.00), (650, 515)],
      (8.6, 7.6), padre='arco_aortico')
    a('aorta_abdominal', [(650, 515), (720, 522), (790, 530), (855, 538)], (7.6, 6.4),
      padre='aorta_toracica', region=R_ABDOMEN)

    # Ramas del arco
    a('tronco_braquiocefalico', [hl(-0.30, -1.32), (396, 553), (385, 560)], (5.6, 5.0), padre='arco_aortico')
    a('carotida_comun_der', [(385, 560), (368, 562), (350, 563), (334, 563)], (4.3, 4.0),
      padre='tronco_braquiocefalico', region=R_CABEZA)
    a('subclavia_der', [(385, 560), (388, 590), (400, 640), (425, 700), (455, 743)], (5.0, 4.4),
      padre='tronco_braquiocefalico')
    a('carotida_comun_izq', [hl(-0.05, -1.38), (390, 521), (370, 518), (350, 517), (334, 517)], (4.3, 4.0),
      padre='arco_aortico', region=R_CABEZA)
    a('subclavia_izq', [hl(0.10, -1.30), (400, 499), (396, 470), (403, 435), (425, 380), (455, 337)],
      (5.0, 4.4), padre='arco_aortico')

    # Brazo izquierdo (arriba). Lateral (pulgar) = y menor.
    a('braquial_izq', [(455, 337), (490, 316), (560, 309), (650, 307), (745, 309)], (4.3, 3.5),
      padre='subclavia_izq', region=R_BRAZO_I)
    a('radial_izq', [(745, 309), (800, 303), (880, 300), (960, 301), (1000, 303)], (2.8, 2.2),
      padre='braquial_izq', region=R_BRAZO_I)
    a('cubital_izq', [(745, 309), (800, 316), (880, 321), (960, 325), (1004, 327)], (2.8, 2.2),
      padre='braquial_izq', region=R_BRAZO_I)
    a('arco_palmar_izq', [(1004, 327), (1026, 330), (1047, 325), (1058, 314)], (1.9, 1.6),
      padre='cubital_izq', region=R_BRAZO_I)
    a('radial_mano_izq', [(1000, 303), (1022, 302), (1042, 306), (1056, 312)], (1.8, 1.5),
      padre='radial_izq', region=R_BRAZO_I)
    a('digital1_izq', [(1047, 325), (1068, 329), (1092, 331)], (1.4, 1.1), padre='arco_palmar_izq', region=R_BRAZO_I)
    a('digital2_izq', [(1053, 320), (1074, 321), (1096, 320)], (1.4, 1.1), padre='arco_palmar_izq', region=R_BRAZO_I)
    a('digital3_izq', [(1056, 313), (1075, 311), (1094, 308)], (1.4, 1.1), padre='radial_mano_izq', region=R_BRAZO_I)
    a('pulgar_izq', [(1018, 302), (1036, 294), (1058, 289)], (1.4, 1.1), padre='radial_mano_izq', region=R_BRAZO_I)

    # Brazo derecho (abajo): espejo del izquierdo
    a('braquial_der', [(455, 743), (490, 764), (560, 771), (650, 773), (745, 771)], (4.3, 3.5),
      padre='subclavia_der', region=R_BRAZO_D)
    for nombre, padre in [('radial', 'braquial'), ('cubital', 'braquial'), ('arco_palmar', 'cubital'),
                          ('radial_mano', 'radial'), ('digital1', 'arco_palmar'), ('digital2', 'arco_palmar'),
                          ('digital3', 'radial_mano'), ('pulgar', 'radial_mano')]:
        src = next(v for v in A if v.nombre == nombre + '_izq')
        a(nombre + '_der', M(src.pts), tuple(src.r), padre=padre + '_der', region=R_BRAZO_D)

    # Cabeza y cuello
    a('carotida_interna_der', [(334, 563), (318, 562), (305, 557), (296, 551)], (3.3, 2.8),
      padre='carotida_comun_der', region=R_CABEZA)
    a('carotida_externa_der', [(334, 563), (327, 575), (320, 588)], (2.9, 2.6),
      padre='carotida_comun_der', region=R_CABEZA)
    a('facial_der', [(320, 588), (338, 591), (339, 578), (327, 567), (306, 561), (283, 556), (264, 553)],
      (2.0, 1.4), padre='carotida_externa_der', region=R_CABEZA)
    a('temporal_der', [(320, 588), (302, 604), (276, 612), (246, 610), (214, 600)], (2.0, 1.4),
      padre='carotida_externa_der', region=R_CABEZA)
    for nombre, padre in [('carotida_interna', 'carotida_comun'), ('carotida_externa', 'carotida_comun'),
                          ('facial', 'carotida_externa'), ('temporal', 'carotida_externa')]:
        src = next(v for v in A if v.nombre == nombre + '_der')
        a(nombre + '_izq', M(src.pts), tuple(src.r), padre=padre + '_izq', region=R_CABEZA)
    # Poligono de Willis y arterias cerebrales
    a('willis_der', [(296, 551), (286, 549), (281, 541)], (1.9, 1.8), padre='carotida_interna_der', region=R_CABEZA)
    a('willis_izq', [(296, 529), (286, 531), (281, 539)], (1.9, 1.8), padre='carotida_interna_izq', region=R_CABEZA)
    a('cerebral_media_der', [(296, 551), (289, 571), (270, 591), (243, 604), (214, 603)], (2.2, 1.5),
      padre='carotida_interna_der', region=R_CABEZA)
    a('cerebral_media_izq', M([(296, 551), (289, 571), (270, 591), (243, 604), (214, 603)]), (2.2, 1.5),
      padre='carotida_interna_izq', region=R_CABEZA)
    a('cerebral_anterior_der', [(282, 545), (255, 546), (222, 545), (190, 544)], (1.8, 1.3),
      padre='willis_der', region=R_CABEZA)
    a('cerebral_anterior_izq', M([(282, 545), (255, 546), (222, 545), (190, 544)]), (1.8, 1.3),
      padre='willis_izq', region=R_CABEZA)

    # Abdomen
    a('tronco_celiaco', [(660, 516), (668, 526), (674, 538)], (3.4, 3.2), padre='aorta_abdominal', region=R_ABDOMEN)
    a('hepatica_comun', [(674, 538), (682, 560), (690, 590), (683, 624)], (2.7, 2.0), padre='tronco_celiaco',
      region=R_ABDOMEN)
    a('esplenica', [(674, 538), (680, 510), (683, 478), (676, 448), (664, 420)], (2.7, 2.0), padre='tronco_celiaco',
      region=R_ABDOMEN)
    a('gastrica_izq', [(668, 526), (655, 505), (643, 482)], (1.7, 1.4), padre='tronco_celiaco', region=R_ABDOMEN)
    a('mesenterica_superior', [(688, 519), (708, 535), (742, 550), (790, 560), (840, 562)], (3.4, 2.4),
      padre='aorta_abdominal', region=R_ABDOMEN)
    a('renal_izq', [(702, 521), (716, 508), (731, 498)], (3.1, 2.8), padre='aorta_abdominal', region=R_ABDOMEN)
    a('renal_der', [(706, 524), (722, 556), (742, 579)], (3.1, 2.8), padre='aorta_abdominal', region=R_ABDOMEN)
    a('mesenterica_inferior', [(792, 530), (808, 512), (832, 494), (862, 481)], (2.1, 1.7),
      padre='aorta_abdominal', region=R_ABDOMEN)

    # Pierna izquierda (arriba). Medial = y mayor (hacia la linea media).
    a('iliaca_comun_izq', [(855, 538), (880, 524), (905, 510)], (5.6, 5.0), padre='aorta_abdominal', region=R_ABDOMEN)
    a('iliaca_interna_izq', [(905, 510), (918, 522), (930, 532)], (3.0, 2.4), padre='iliaca_comun_izq',
      region=R_ABDOMEN)
    a('iliaca_externa_izq', [(905, 510), (932, 494), (962, 480)], (5.0, 4.8), padre='iliaca_comun_izq',
      region=R_PIERNA_I)
    a('femoral_izq', [(962, 480), (1000, 482), (1080, 486), (1180, 491), (1280, 495), (1345, 497)], (4.8, 4.0),
      padre='iliaca_externa_izq', region=R_PIERNA_I)
    a('femoral_profunda_izq', [(1000, 482), (1040, 470), (1100, 462), (1180, 458), (1250, 461)], (3.3, 2.2),
      padre='femoral_izq', region=R_PIERNA_I)
    a('poplitea_izq', [(1345, 497), (1372, 495), (1395, 492)], (3.9, 3.7), padre='femoral_izq', region=R_PIERNA_I)
    a('tibial_anterior_izq', [(1395, 492), (1430, 478), (1500, 470), (1600, 468), (1690, 471)], (2.8, 2.3),
      padre='poplitea_izq', region=R_PIERNA_I)
    a('pedia_izq', [(1690, 471), (1716, 473), (1745, 477), (1768, 480)], (2.1, 1.7), padre='tibial_anterior_izq',
      region=R_PIERNA_I)
    a('tibial_posterior_izq', [(1395, 492), (1440, 500), (1520, 504), (1620, 503), (1700, 499)], (2.8, 2.3),
      padre='poplitea_izq', region=R_PIERNA_I)
    a('plantar_izq', [(1700, 499), (1728, 497), (1756, 492)], (1.8, 1.5), padre='tibial_posterior_izq',
      region=R_PIERNA_I)
    for nombre, padre in [('iliaca_comun', None), ('iliaca_interna', 'iliaca_comun'),
                          ('iliaca_externa', 'iliaca_comun'), ('femoral', 'iliaca_externa'),
                          ('femoral_profunda', 'femoral'), ('poplitea', 'femoral'),
                          ('tibial_anterior', 'poplitea'), ('pedia', 'tibial_anterior'),
                          ('tibial_posterior', 'poplitea'), ('plantar', 'tibial_posterior')]:
        src = next(v for v in A if v.nombre == nombre + '_izq')
        reg = R_ABDOMEN if src.region == R_ABDOMEN else R_PIERNA_D
        a(nombre + '_der', M(src.pts), tuple(src.r),
          padre=(padre + '_der') if padre else 'aorta_abdominal', region=reg)
    return A


# =======================================================================================
# VENAS SISTEMICAS (red azul, arteria=False)
# =======================================================================================
def venas_sistemicas():
    V = []
    v = lambda *args, **kw: V.append(Vaso(*args, red='azul', arteria=False, **kw))

    v('vena_cava_superior', [hl(-0.82, -0.50), hl(-0.85, -1.25), hl(-0.86, -1.42)], (8.2, 8.0))
    v('braquiocefalica_der', [hl(-0.86, -1.42), (393, 600), (386, 610)], (6.2, 5.8), padre='vena_cava_superior')
    v('braquiocefalica_izq', [hl(-0.86, -1.42), (394, 570), (391, 540), (392, 505), (388, 470)], (6.2, 5.8),
      padre='vena_cava_superior')
    # Cuello y cabeza
    v('yugular_interna_der', [(386, 610), (368, 598), (348, 590), (325, 586), (305, 582)], (5.2, 4.2),
      padre='braquiocefalica_der', region=R_CABEZA)
    v('seno_transverso_der', [(305, 582), (297, 568), (293, 552), (292, 541)], (3.6, 3.2),
      padre='yugular_interna_der', region=R_CABEZA)
    v('seno_sagital', [(292, 541), (258, 540), (220, 541), (182, 541)], (3.3, 2.4), padre='seno_transverso_der',
      region=R_CABEZA)
    v('yugular_interna_izq', M([(386, 610), (368, 598), (348, 590), (325, 586), (305, 582)]), (5.2, 4.2),
      padre='braquiocefalica_izq', region=R_CABEZA)
    v('seno_transverso_izq', M([(305, 582), (297, 568), (293, 552), (292, 541)]), (3.6, 3.2),
      padre='yugular_interna_izq', region=R_CABEZA)

    # Brazo derecho (abajo). Medial = y menor.
    v('subclavia_vena_der', [(386, 610), (395, 650), (418, 702), (448, 744), (482, 757)], (5.6, 5.0),
      padre='braquiocefalica_der')
    v('yugular_externa_der', [(392, 632), (372, 624), (349, 620), (323, 612)], (2.5, 2.0),
      padre='subclavia_vena_der', region=R_CABEZA)
    v('basilica_der', [(482, 757), (540, 751), (640, 749), (745, 751), (850, 750), (960, 748), (1003, 750)],
      (4.0, 2.3), padre='subclavia_vena_der', region=R_BRAZO_D)
    v('cefalica_der', [(448, 744), (468, 783), (520, 795), (620, 798), (745, 796), (850, 791), (960, 784),
                       (1003, 779)], (3.2, 2.0), padre='subclavia_vena_der', region=R_BRAZO_D)
    v('mediana_cubital_der', [(760, 796), (776, 773), (792, 751)], (2.3, 2.1), padre='cefalica_der',
      region=R_BRAZO_D)
    v('red_dorsal_mano_der', [(1003, 750), (1030, 744), (1058, 750), (1073, 765), (1058, 780), (1030, 784),
                              (1003, 779)], (1.8, 1.6), padre='basilica_der', region=R_BRAZO_D)
    # Brazo izquierdo (espejo)
    for nombre, padre in [('subclavia_vena', 'braquiocefalica'), ('yugular_externa', 'subclavia_vena'),
                          ('basilica', 'subclavia_vena'), ('cefalica', 'subclavia_vena'),
                          ('mediana_cubital', 'cefalica'), ('red_dorsal_mano', 'basilica')]:
        src = next(x for x in V if x.nombre == nombre + '_der')
        reg = {R_BRAZO_D: R_BRAZO_I}.get(src.region, src.region)
        v(nombre + '_izq', M(src.pts), tuple(src.r), padre=padre + '_izq', region=reg)

    # Vena cava inferior y abdomen
    v('vena_cava_inferior', [hl(-0.85, 0.20), hl(-0.80, 0.80), (640, 575), (720, 566), (790, 560),
                             (850, 555), (872, 552)], (9.0, 8.0), region=R_ABDOMEN)
    v('hepatica_vena_1', [(606, 580), (620, 608), (634, 641)], (3.6, 2.4), padre='vena_cava_inferior',
      region=R_ABDOMEN)
    v('hepatica_vena_2', [(604, 579), (624, 597), (654, 614)], (3.2, 2.2), padre='vena_cava_inferior',
      region=R_ABDOMEN)
    v('hepatica_vena_3', [(608, 578), (622, 552), (637, 520)], (3.0, 2.0), padre='vena_cava_inferior',
      region=R_ABDOMEN)
    v('renal_vena_izq', [(706, 567), (713, 545), (722, 520), (733, 500)], (3.6, 3.2), padre='vena_cava_inferior',
      region=R_ABDOMEN)
    v('renal_vena_der', [(710, 567), (728, 575), (748, 581)], (3.6, 3.2), padre='vena_cava_inferior',
      region=R_ABDOMEN)
    # Pierna izquierda (arriba)
    v('iliaca_comun_vena_izq', [(872, 552), (898, 532), (922, 516)], (6.2, 5.8), padre='vena_cava_inferior',
      region=R_ABDOMEN)
    v('iliaca_externa_vena_izq', [(922, 516), (948, 502), (970, 494)], (5.6, 5.2), padre='iliaca_comun_vena_izq',
      region=R_PIERNA_I)
    v('femoral_vena_izq', [(970, 494), (1000, 498), (1080, 503), (1180, 508), (1280, 512), (1345, 514)],
      (5.1, 4.4), padre='iliaca_externa_vena_izq', region=R_PIERNA_I)
    v('poplitea_vena_izq', [(1345, 514), (1372, 512), (1398, 508)], (4.2, 3.8), padre='femoral_vena_izq',
      region=R_PIERNA_I)
    v('safena_mayor_izq', [(1000, 498), (1050, 513), (1150, 522), (1250, 526), (1340, 527), (1430, 526),
                           (1530, 523), (1630, 519), (1700, 515), (1728, 509)], (3.4, 2.1),
      padre='femoral_vena_izq', region=R_PIERNA_I)
    v('red_dorsal_pie_izq', [(1728, 509), (1748, 498), (1760, 482), (1750, 465)], (1.8, 1.6),
      padre='safena_mayor_izq', region=R_PIERNA_I)
    for nombre, padre in [('iliaca_comun_vena', None), ('iliaca_externa_vena', 'iliaca_comun_vena'),
                          ('femoral_vena', 'iliaca_externa_vena'), ('poplitea_vena', 'femoral_vena'),
                          ('safena_mayor', 'femoral_vena'), ('red_dorsal_pie', 'safena_mayor')]:
        src = next(x for x in V if x.nombre == nombre + '_izq')
        reg = R_ABDOMEN if src.region == R_ABDOMEN else R_PIERNA_D
        v(nombre + '_der', M(src.pts), tuple(src.r),
          padre=(padre + '_der') if padre else 'vena_cava_inferior', region=reg)

    # Sistema porta (lleva sangre del intestino y bazo AL higado): raiz en el hilio hepatico
    v('porta', [(668, 592), (682, 578), (696, 566)], (5.0, 4.6), region=R_ABDOMEN)
    v('esplenica_vena', [(696, 566), (692, 535), (690, 500), (682, 462), (670, 428)], (3.3, 2.6), padre='porta',
      region=R_ABDOMEN)
    v('mesenterica_sup_vena', [(696, 566), (732, 576), (782, 584), (832, 588)], (3.7, 2.6), padre='porta',
      region=R_ABDOMEN)
    return V


# =======================================================================================
# CIRCULACION PULMONAR
# =======================================================================================
HILIO_ART_I = (445.0, 440.0)
HILIO_ART_D = (445.0, 618.0)


def vasos_pulmonares():
    P = []
    # Arterias pulmonares: sangre DESOXIGENADA -> red azul, pero son arterias (pulso)
    P.append(Vaso('tronco_pulmonar', [hl(0.02, -0.60), hl(0.10, -0.85), hl(0.12, -0.95)], (8.6, 8.0),
                  red='azul', arteria=True, pulmonar=True))
    P.append(Vaso('pulmonar_izq', [hl(0.12, -0.95), (435, 488), (438, 462), HILIO_ART_I], (6.6, 5.6),
                  red='azul', arteria=True, pulmonar=True, padre='tronco_pulmonar', region=R_PULMON))
    P.append(Vaso('pulmonar_der', [hl(0.12, -0.95), (437, 532), (437, 556), (440, 590), HILIO_ART_D], (6.6, 5.6),
                  red='azul', arteria=True, pulmonar=True, padre='tronco_pulmonar', region=R_PULMON))
    # Venas pulmonares: sangre OXIGENADA -> red roja, son venas (regresan a la auricula izquierda)
    P.append(Vaso('pulm_vena_sup_izq', [hl(0.42, -0.66), (457, 465), (468, 443)], (4.6, 4.2),
                  red='roja', arteria=False, pulmonar=True, region=R_PULMON))
    P.append(Vaso('pulm_vena_inf_izq', [hl(0.48, -0.42), (494, 464), (512, 448)], (4.6, 4.2),
                  red='roja', arteria=False, pulmonar=True, region=R_PULMON))
    P.append(Vaso('pulm_vena_sup_der', [hl(-0.30, -0.66), (458, 580), (468, 616)], (4.6, 4.2),
                  red='roja', arteria=False, pulmonar=True, region=R_PULMON))
    P.append(Vaso('pulm_vena_inf_der', [hl(-0.30, -0.42), (494, 586), (512, 614)], (4.6, 4.2),
                  red='roja', arteria=False, pulmonar=True, region=R_PULMON))
    return P


# =======================================================================================
# ORGANOS (contornos cerrados; se suavizan con Catmull-Rom)
# =======================================================================================
def elipse(cx, cy, rx, ry, n=48, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


ORGANOS = {
    'pulmon_izq': [(386, 474), (391, 436), (408, 400), (438, 375), (488, 364), (548, 363), (598, 372),
                   (624, 394), (632, 420), (614, 440), (590, 449), (566, 442), (540, 440), (516, 449),
                   (492, 462), (466, 478), (440, 488), (412, 490), (395, 486)],
    'pulmon_der': [(386, 606), (391, 644), (408, 680), (438, 705), (488, 716), (548, 717), (598, 708),
                   (622, 686), (628, 660), (608, 638), (578, 628), (548, 624), (518, 622), (492, 619),
                   (466, 613), (440, 602), (412, 594), (395, 594)],
    'cerebro': elipse(236, 540, 70, 70),
    'higado': [(598, 700), (600, 650), (604, 600), (608, 555), (613, 512), (623, 478), (642, 464),
               (662, 472), (670, 502), (674, 540), (692, 580), (716, 620), (729, 660), (723, 700),
               (700, 718), (660, 722), (620, 716)],
    'bazo': [(640, 382), (668, 372), (692, 386), (690, 410), (664, 415), (642, 403)],
    'rinon_izq': elipse(742, 470, 50, 27, ang=-0.10),
    'rinon_der': elipse(752, 610, 50, 27, ang=0.10),
    'intestino': [(738, 430), (790, 412), (850, 410), (905, 428), (925, 470), (928, 540), (925, 610),
                  (905, 652), (850, 670), (790, 668), (742, 650), (728, 600), (726, 540), (728, 470)],
    'musculo_muslo_izq': elipse(1170, 462, 175, 55, ang=0.03),
    'musculo_muslo_der': elipse(1170, 618, 175, 55, ang=-0.03),
    'musculo_pantorrilla_izq': elipse(1530, 488, 120, 34, ang=0.01),
    'musculo_pantorrilla_der': elipse(1530, 592, 120, 34, ang=-0.01),
    'musculo_brazo_izq': elipse(610, 312, 120, 24, ang=0.0),
    'musculo_brazo_der': elipse(610, 768, 120, 24, ang=0.0),
    'musculo_antebrazo_izq': elipse(870, 312, 95, 20, ang=0.03),
    'musculo_antebrazo_der': elipse(870, 768, 95, 20, ang=-0.03),
}


def poligono_suave(pts, paso=2.0):
    p = list(pts) + list(pts[:3])
    out = []
    n = len(pts)
    P = np.asarray(p, float)
    for i in range(n):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        L = np.linalg.norm(p2 - p1)
        k = max(2, int(L / paso))
        for t in np.linspace(0, 1, k, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


# =======================================================================================
# PUNTOS DE PULSO (donde el medico palpa el pulso)
# =======================================================================================
PULSOS = [
    ('Carotideo', (352, 518)), ('Carotideo', (352, 562)),
    ('Braquial', (742, 318)), ('Braquial', (742, 762)),
    ('Radial', (975, 301)), ('Radial', (975, 779)),
    ('Femoral', (968, 480)), ('Femoral', (968, 600)),
    ('Popliteo', (1372, 495)), ('Popliteo', (1372, 585)),
    ('Tibial post.', (1700, 499)), ('Tibial post.', (1700, 581)),
    ('Pedio', (1745, 477)), ('Pedio', (1745, 603)),
]


# =======================================================================================
# ARBOLES MICROVASCULARES (algoritmo de colonizacion del espacio)
# =======================================================================================
def colonizar(raiz, direccion, mascara, n_atractores, rng, paso=5.0, radio_inf=60.0, radio_muerte=9.0,
              max_iter=220, r_raiz=3.0, r_hoja=0.85, extra_pts=None):
    """Genera un arbol que llena 'mascara' (bool HxW) partiendo de 'raiz'.
    Devuelve lista de cadenas [(pts, radios)] con su indice de cadena padre."""
    ys, xs = np.nonzero(mascara)
    if len(xs) == 0:
        return []
    idx = rng.choice(len(xs), size=min(n_atractores, len(xs)), replace=False)
    att = np.stack([xs[idx], ys[idx]], 1).astype(float) + rng.uniform(-0.5, 0.5, (len(idx), 2))
    if extra_pts is not None:
        att = np.vstack([att, extra_pts])
    nodes = [np.array(raiz, float)]
    parent = [-1]
    d0 = np.array(direccion, float)
    d0 /= np.linalg.norm(d0) + 1e-9
    # tallo inicial hacia la direccion indicada hasta encontrar atractores
    for _ in range(40):
        N = np.array(nodes)
        dmin = np.min(np.linalg.norm(att[:, None, :] - N[None, -1:, :], axis=2))
        if dmin < radio_inf:
            break
        nodes.append(nodes[-1] + d0 * paso)
        parent.append(len(nodes) - 2)
    for _ in range(max_iter):
        if len(att) == 0:
            break
        N = np.array(nodes)
        D = np.linalg.norm(att[:, None, :] - N[None, :, :], axis=2)
        closest = np.argmin(D, axis=1)
        dc = D[np.arange(len(att)), closest]
        sel = dc < radio_inf
        if not np.any(sel):
            break
        grow = {}
        for a_i in np.nonzero(sel)[0]:
            n_i = closest[a_i]
            vec = att[a_i] - N[n_i]
            vec /= np.linalg.norm(vec) + 1e-9
            grow.setdefault(n_i, []).append(vec)
        nuevos = 0
        for n_i, vecs in grow.items():
            d = np.mean(vecs, axis=0)
            nd = np.linalg.norm(d)
            if nd < 1e-6:
                continue
            d = d / nd + rng.normal(0, 0.12, 2)
            d /= np.linalg.norm(d)
            p = N[n_i] + d * paso
            px, py = int(round(p[0])), int(round(p[1]))
            if not (0 <= px < mascara.shape[1] and 0 <= py < mascara.shape[0]):
                continue
            nodes.append(p)
            parent.append(n_i)
            nuevos += 1
        if nuevos == 0:
            break
        N = np.array(nodes)
        D2 = np.linalg.norm(att[:, None, :] - N[None, :, :], axis=2)
        keep = np.min(D2, axis=1) > radio_muerte
        att = att[keep]
    # radios por ley de Murray (r^3 padre = suma r^3 hijos)
    n = len(nodes)
    hijos = [[] for _ in range(n)]
    for i in range(1, n):
        hijos[parent[i]].append(i)
    r3 = np.zeros(n)
    for i in range(n - 1, -1, -1):
        r3[i] = sum(r3[c] for c in hijos[i]) if hijos[i] else r_hoja ** 3
    rad = np.cbrt(r3)
    rad *= r_raiz / max(rad[0], 1e-6)
    rad = np.maximum(rad, r_hoja * 0.8)
    # convertir en cadenas entre bifurcaciones
    cadenas = []

    def walk(start, cadena_padre):
        pila = [(start, cadena_padre)]
        while pila:
            s, cp = pila.pop()
            pts = [nodes[parent[s]] if parent[s] >= 0 else nodes[s]]
            rr = [rad[parent[s]] if parent[s] >= 0 else rad[s]]
            cur = s
            while True:
                pts.append(nodes[cur])
                rr.append(rad[cur])
                if len(hijos[cur]) == 1:
                    cur = hijos[cur][0]
                    continue
                break
            idx_c = len(cadenas)
            cadenas.append((np.array(pts), np.array(rr), cp))
            for h in hijos[cur]:
                pila.append((h, idx_c))
    for h in hijos[0]:
        walk(h, -1)
    return cadenas


def arbol_a_vasos(prefijo, cadenas, padre, red, arteria, pulmonar, region, min_len=4.0):
    out = []
    nombres = []      # nombre efectivo de cada cadena (si se omite, hereda el de su padre)
    for i, (pts, rr, cp) in enumerate(cadenas):
        nombre = f'{prefijo}_{i}'
        padre_ef = nombres[cp] if cp >= 0 else padre
        L = np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)) if len(pts) >= 2 else 0.0
        if L < min_len:
            nombres.append(padre_ef)
            continue
        nombres.append(nombre)
        # submuestrear puntos de control (cada ~2 nodos) para un trazo suave
        sel = list(range(0, len(pts), 2))
        if sel[-1] != len(pts) - 1:
            sel.append(len(pts) - 1)
        p_ctrl = [tuple(pts[k]) for k in sel]
        r_ctrl = [float(rr[k]) for k in sel]
        out.append(Vaso(nombre, p_ctrl, r_ctrl, red=red, arteria=arteria, pulmonar=pulmonar,
                        padre=padre_ef, region=region, orden=1))
    return out
