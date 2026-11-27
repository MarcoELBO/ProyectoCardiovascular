// ============================================================================================
//  PROYECCION DEL SISTEMA CARDIOVASCULAR - shader principal (nodo Custom de Unreal)
//  Entradas: UV (ViewportUV), TM (Time), texturas VRA VRB VAA VAB ORA ORB y vectores del MPC.
//  Todo se calcula en pixeles del cuadro de 1920x1080 (cabeza a la izquierda).
// ============================================================================================
struct CardioFX
{
    // ------------------------------------------------------------------ utilidades
    float h11(float n) { return frac(sin(n * 127.1) * 43758.5453); }
    float h21(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
    float smin(float a, float b, float k)
    {
        float h = saturate(0.5 + 0.5 * (b - a) / k);
        return lerp(b, a, h) - k * h * (1.0 - h);
    }
    float sdE(float2 q, float2 c, float2 r, float th)
    {
        float ca = cos(th), sa = sin(th);
        float2 d = q - c;
        float2 dr = float2(d.x * ca + d.y * sa, -d.x * sa + d.y * ca);
        return (length(dr / r) - 1.0) * min(r.x, r.y);
    }
    float sdC(float2 q, float2 a, float2 b, float r)
    {
        float2 pa = q - a, ba = b - a;
        float h = saturate(dot(pa, ba) / max(dot(ba, ba), 1e-6));
        return length(pa - ba * h) - r;
    }
    // distancia a un segmento y parametro t en [0,1]
    float segT(float2 q, float2 a, float2 b, out float t)
    {
        float2 pa = q - a, ba = b - a;
        t = saturate(dot(pa, ba) / max(dot(ba, ba), 1e-6));
        return length(pa - ba * t);
    }
    // polilinea de 4 puntos: distancia y fraccion de longitud recorrida
    float poli4(float2 q, float2 p0, float2 p1, float2 p2, float2 p3, out float f)
    {
        float l0 = length(p1 - p0), l1 = length(p2 - p1), l2 = length(p3 - p2);
        float L = l0 + l1 + l2;
        float t0, t1, t2;
        float d0 = segT(q, p0, p1, t0);
        float d1 = segT(q, p1, p2, t1);
        float d2 = segT(q, p2, p3, t2);
        float d = d0; f = (t0 * l0) / L;
        if (d1 < d) { d = d1; f = (l0 + t1 * l1) / L; }
        if (d2 < d) { d = d2; f = (l0 + l1 + t2 * l2) / L; }
        return d;
    }
    float cubre(float d, float px) { return saturate(0.5 - d / px); }
    float3 sobre(float3 c, float3 nuevo, float a) { return lerp(c, nuevo, saturate(a)); }

    // ------------------------------------------------------------------ ciclo cardiaco
    // t = tiempo desde el inicio de la onda P, RR = duracion del latido (s)
    // Devuelve: a (contraccion auricular 0..1), w (contraccion ventricular 0..1),
    // av (valvulas AV abiertas), sl (valvulas semilunares abiertas), llenadoA (auriculas llenandose)
    void ciclo(float t, float RR, out float a, out float w, out float av, out float sl, out float llenA,
               out float qrs, out float qt)
    {
        float k = sqrt(clamp(RR / 0.8, 0.35, 2.0));
        qrs = 0.16 - 0.03 * saturate((0.8 - RR) / 0.45);           // intervalo PR
        qt = 0.40 * k;                                             // QT (Bazett)
        float tEj0 = qrs + 0.09 * k;                               // apertura de semilunares
        float tEj1 = qrs + qt - 0.02;                              // cierre de semilunares (R2)
        float tRel = tEj1 + 0.07 * k;                              // apertura de AV
        float tS1 = qrs + 0.03;                                    // cierre de AV (R1)
        // contraccion auricular (despues de P)
        a = smoothstep(0.06, 0.12, t) * (1.0 - smoothstep(0.15, 0.24, t));
        // ventriculo: 0 = lleno (diastole), 1 = vaciado (fin de sistole)
        float ej = smoothstep(tEj0, tEj1, t);
        float fill = (t > tRel) ? exp(-(t - tRel) / (0.07 * k)) : 1.0;
        float preA = 0.10 * (1.0 - smoothstep(0.06, 0.20, t));     // ultimo llenado por la patada auricular
        w = (t < tEj0) ? preA : ((t < tRel) ? ej : 0.10 + 0.90 * fill);
        av = saturate(1.0 - smoothstep(tS1 - 0.02, tS1, t) + smoothstep(tRel, tRel + 0.04, t));
        sl = smoothstep(tEj0, tEj0 + 0.03, t) * (1.0 - smoothstep(tEj1 - 0.02, tEj1 + 0.01, t));
        llenA = smoothstep(tS1, tEj1 + 0.05, t) * (1.0 - smoothstep(tRel, tRel + 0.12, t));
    }

    // ECG normal (mV) en el instante t del latido
    float ecgNormal(float t, float RR, float st)
    {
        float k = sqrt(clamp(RR / 0.8, 0.35, 2.0));
        float qrs = 0.16 - 0.03 * saturate((0.8 - RR) / 0.45);
        float qt = 0.40 * k;
        float e = 0.15 * exp(-pow((t - 0.055) / 0.022, 2.0));                  // P
        e += -0.10 * exp(-pow((t - (qrs + 0.012)) / 0.007, 2.0));              // Q
        e += 1.25 * exp(-pow((t - (qrs + 0.035)) / 0.0095, 2.0));              // R
        e += -0.28 * exp(-pow((t - (qrs + 0.058)) / 0.009, 2.0));              // S
        float tT = qrs + 0.72 * qt;
        e += (0.30 + 0.25 * st) * exp(-pow((t - tT) / (0.055 * k), 2.0));    // T
        // elevacion del ST (infarto): meseta entre S y T
        e += st * 0.32 * smoothstep(qrs + 0.06, qrs + 0.09, t) * (1.0 - smoothstep(tT, tT + 0.08, t));
        return e;
    }

    // ------------------------------------------------------------------ texto desde el atlas (84 px por frase)
    float texto(Texture2D T, SamplerState S, float slot, float2 p, float2 c, float h, float flip)
    {
        float w = h * (2048.0 / 84.0);
        float2 l = (p - c) / float2(w, h);
        if (flip > 0.5) l = -l;
        float2 uv = l + 0.5;
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0 || slot < 0.5) return 0.0;
        return T.SampleLevel(S, float2(uv.x, (slot + uv.y) * 84.0 / 4200.0), 0).r;
    }
    // sombra (dilatacion) para que el texto se lea sobre los vasos
    float sombra(Texture2D T, SamplerState S, float slot, float2 p, float2 c, float h, float flip)
    {
        float s = 0.0;
        s = max(s, texto(T, S, slot, p + float2(3, 0), c, h, flip));
        s = max(s, texto(T, S, slot, p - float2(3, 0), c, h, flip));
        s = max(s, texto(T, S, slot, p + float2(0, 3), c, h, flip));
        s = max(s, texto(T, S, slot, p - float2(0, 3), c, h, flip));
        return s;
    }
    // un digito (0-9, 10='/', 11='-') del atlas de 16 celdas
    float digito(Texture2D T, SamplerState S, float d, float2 p, float2 esq, float h)
    {
        float w = h * 64.0 / 96.0;
        float2 uv = (p - esq) / float2(w, h);
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return 0.0;
        return T.SampleLevel(S, float2((d + uv.x) / 16.0, uv.y), 0).r;
    }
    // numero entero alineado a la derecha; guion si vale < 0
    float numero(Texture2D T, SamplerState S, float v, float2 p, float2 derecha, float h)
    {
        float w = h * 64.0 / 96.0 * 0.78;
        float acc = 0.0;
        float n = round(max(v, 0.0));
        [unroll] for (int i = 0; i < 3; i++)
        {
            float pot = (i == 0) ? 1.0 : ((i == 1) ? 10.0 : 100.0);
            float dg = (v < 0.0) ? 11.0 : fmod(floor(n / pot), 10.0);
            bool vis = (v < 0.0) ? (i < 2) : (i == 0 || n >= pot);
            if (vis) acc = max(acc, digito(T, S, dg, p, derecha - float2(w * (i + 1) + 0.11 * h, 0.0), h));
        }
        return acc;
    }
};

CardioFX fx;
// ============================================================================================
// Lectura de parametros
// ============================================================================================
float2 p = UV * float2(1920.0, 1080.0);
float autonomo = TIEMPO.w;                      // 1 = el material se anima solo (sin Blueprint)
float tSim = lerp(TIEMPO.x, TM, autonomo);
float HR = max(RITMO.x, 20.0);
float RRa = 60.0 / HR;
float bIdx = floor(tSim / RRa);
float beat0 = lerp(LATIDO.x, bIdx * RRa, autonomo);
float RR0 = lerp(LATIDO.y, RRa, autonomo);
float beat1 = lerp(LATIDO.z, (bIdx - 1.0) * RRa, autonomo);
float RR1 = lerp(LATIDO.w, RRa, autonomo);
float afib = RITMO.y, vfib = RITMO.z, asist = RITMO.w;
float noBomba = saturate(vfib + asist);
float flujoA = lerp(FLUJO.x, tSim * 120.0, autonomo);
float flujoV = lerp(FLUJO.y, tSim * 70.0, autonomo);
float resp = lerp(RESP.x, tSim * 0.25, autonomo);
float tb = tSim - beat0;                         // tiempo dentro del latido actual

// ============================================================================================
// CAPA 1: ORGANOS
// ============================================================================================
float3 col = float3(0, 0, 0);
float respir = 0.5 - 0.5 * cos(6.2831853 * resp);          // 0 = espiracion, 1 = inspiracion
float4 oa = ORA.SampleLevel(ORASampler, UV, 0);
float4 ob = ORB.SampleLevel(ORBSampler, UV, 0);
// pulmones con expansion respiratoria (se muestrean escalados alrededor de cada hilio)
float2 cPul = (p.y < 540.0) ? float2(505.0, 425.0) : float2(505.0, 655.0);
float2 pPul = cPul + (p - cPul) / (1.0 + 0.045 * respir);
float sdPul = ORA.SampleLevel(ORASampler, pPul / float2(1920.0, 1080.0), 0).r * 64.0 - 32.0;
float sdCer = oa.g * 64.0 - 32.0, sdHig = oa.b * 64.0 - 32.0, sdRin = oa.a * 64.0 - 32.0;
float sdInt = ob.r * 64.0 - 32.0, sdBaz = ob.g * 64.0 - 32.0, sdMus = ob.b * 64.0 - 32.0, sdCue = ob.a * 64.0 - 32.0;
float opOrg = CAPAS1.y;
{
    float ruido = fx.h21(floor(p / 3.0));
    // pulmones: relleno alveolar que "respira"
    float fPul = saturate(0.5 - sdPul / 2.0);
    float bPul = exp(-sdPul * sdPul / 3.0);
    float3 cP = float3(0.45, 0.62, 1.0);
    float alv = 0.55 + 0.45 * sin(p.x * 0.21 + sin(p.y * 0.17) * 2.0) * sin(p.y * 0.19 + sin(p.x * 0.13) * 2.0);
    col += cP * (fPul * (0.05 + 0.07 * respir) * (0.6 + 0.4 * alv) + bPul * (0.35 + 0.25 * respir)) * opOrg * (1.0 + CAPAS3.x * 0.8);
    // cerebro con circunvoluciones
    float fCer = saturate(0.5 - sdCer / 2.0);
    float giros = 0.5 + 0.5 * sin(length(p - float2(236.0, 540.0)) * 0.35 + sin(atan2(p.y - 540.0, p.x - 236.0) * 9.0) * 1.6);
    col += float3(0.75, 0.55, 1.0) * (fCer * (0.04 + 0.05 * giros) + exp(-sdCer * sdCer / 3.0) * 0.35) * opOrg;
    // higado, rinones, intestino, bazo
    col += float3(0.85, 0.32, 0.22) * (saturate(0.5 - sdHig / 2.0) * 0.05 + exp(-sdHig * sdHig / 3.0) * 0.28) * opOrg;
    col += float3(1.0, 0.45, 0.32) * (saturate(0.5 - sdRin / 2.0) * 0.07 + exp(-sdRin * sdRin / 3.0) * 0.35) * opOrg;
    float asas = 0.5 + 0.5 * sin(p.x * 0.12 + 2.0 * sin(p.y * 0.08)) * sin(p.y * 0.11 + 2.0 * sin(p.x * 0.07));
    col += float3(0.95, 0.72, 0.45) * (saturate(0.5 - sdInt / 2.0) * (0.02 + 0.05 * asas) + exp(-sdInt * sdInt / 3.0) * 0.22) * opOrg;
    col += float3(0.75, 0.3, 0.65) * (saturate(0.5 - sdBaz / 2.0) * 0.05 + exp(-sdBaz * sdBaz / 3.0) * 0.3) * opOrg;
    // musculos: solo se encienden con el ejercicio
    float ej = EJER.x;
    col += float3(1.0, 0.35, 0.25) * saturate(0.5 - sdMus / 4.0) * (0.10 * ej) * (0.7 + 0.3 * sin(tSim * 6.0));
    // contorno del cuerpo (intro / guia)
    col += float3(0.85, 0.9, 1.0) * exp(-sdCue * sdCue / 2.0) * INTRO.z;
    col += float3(0.85, 0.9, 1.0) * saturate(0.5 - sdCue / 2.0) * 0.015 * INTRO.z;
}

// ============================================================================================
// CAPA 2: VASOS SANGUINEOS (azul primero, rojo encima)
// ============================================================================================
float pwv = max(FISIO.x, 100.0);                 // velocidad visual de la onda de pulso (px/s)
float distension = FISIO.z;
float frente = INTRO.x;                          // crecimiento del arbol en la intro (<0: todo visible)
float opV = CAPAS1.x;
[unroll] for (int red = 0; red < 2; red++)
{
    float4 A = (red == 0) ? VAA.SampleLevel(VAASampler, UV, 0) : VRA.SampleLevel(VRASampler, UV, 0);
    float4 B = (red == 0) ? VAB.SampleLevel(VABSampler, UV, 0) : VRB.SampleLevel(VRBSampler, UV, 0);
    float m = A.r * 64.0 - 16.0;
    if (m > 46.0) continue;
    float s = A.g * 4096.0;
    float lat = (A.b - 0.5) * 64.0;
    float r = max(A.a * 32.0, 0.6);
    float esArt = B.r, esPul = B.g, micro = B.b;
    float dCor = lerp(2000.0 - s, s, esArt);     // distancia al corazon por el arbol
    // resaltado por circuito
    float vis = opV * lerp(1.0, lerp(0.12, 1.0, esPul), CAPAS3.x) * lerp(1.0, lerp(1.0, 0.12, esPul), CAPAS3.y);
    vis *= lerp(1.0, 0.75, micro);
    vis *= saturate((frente - dCor) / 40.0);
    // onda de pulso (solo arterias): latido actual y anterior
    float pulso = 0.0;
    {
        float tE0 = tSim - (beat0 + 0.24);
        float tE1 = tSim - (beat1 + 0.24);
        float f0 = tE0 * pwv, f1 = tE1 * pwv;
        float amp = lerp(1.0, 0.55, esPul) * (1.0 - noBomba) * exp(-dCor / 1800.0);
        pulso = amp * (exp(-pow((dCor - f0) / 45.0, 2.0)) * step(0.0, tE0) + exp(-pow((dCor - f1) / 45.0, 2.0)) * step(0.0, tE1));
        pulso *= esArt;
    }
    float rEf = r * (1.0 + distension * pulso);
    float d = m + r;                             // distancia al eje
    float mEf = d - rEf;
    // particulas de sangre (eritrocitos) que viajan por el vaso
    float off = (red == 0) ? lerp(flujoV, flujoA * 0.8, esArt) : lerp(flujoV * 1.2, flujoA, esArt);
    float u = s - off;
    float lam = 11.0;
    float celda = floor(u / lam);
    float fase = frac(u / lam);
    float carril = (fx.h11(celda * 3.1 + red * 17.0) - 0.5) * 1.5 * rEf;
    float tam = clamp(rEf * 0.45, 0.9, 2.6);
    float part = exp(-(pow((fase - 0.5) * lam / (tam * 1.3), 2.0) + pow((lat - carril) / tam, 2.0)));
    float celda2 = floor(u / lam + 0.5);
    float carril2 = (fx.h11(celda2 * 7.3 + red * 5.0) - 0.5) * 1.5 * rEf;
    float part2 = exp(-(pow((frac(u / lam + 0.5) - 0.5) * lam / (tam * 1.3), 2.0) + pow((lat - carril2) / tam, 2.0)));
    float parts = saturate(part + part2 * 0.8) * (1.0 - 0.6 * noBomba);
    // color: oxigenada (roja) o desoxigenada (azul)
    float3 cBase = (red == 1) ? float3(1.0, 0.07, 0.05) : float3(0.09, 0.26, 1.0);
    float3 cPart = (red == 1) ? float3(1.0, 0.55, 0.42) : float3(0.55, 0.75, 1.0);
    float q = saturate(abs(lat) / rEf);
    float tubo = 0.45 + 0.55 * (1.0 - q * q);
    float dentro = saturate(0.5 - mEf);
    float brillo = 1.0 + 1.6 * pulso;
    float3 cV = cBase * tubo * brillo + cPart * parts * 1.4 + float3(1, 1, 1) * pulso * 0.25 * (1.0 - q);
    float halo = exp(-max(mEf, 0.0) / (2.5 + 0.55 * rEf)) * (0.30 + 0.5 * pulso) * (1.0 - dentro);
    col = lerp(col, cV, dentro * vis);
    col += cBase * halo * vis * 0.9;
}

// ============================================================================================
// CAPA 3: CORAZON (corte de 4 camaras, animado)
// ============================================================================================
float zoom = smoothstep(0.0, 1.0, CAPAS2.x);
float2 hc = lerp(float2(515.0, 520.0), float2(690.0, 540.0), zoom);
float hs = lerp(80.0, 170.0, zoom);
float2 q = float2(-(p.y - hc.y) / hs, (p.x - hc.x) / hs);    // u = izquierda del paciente, v = caudal
float pxh = 1.0 / hs;
float opC = CAPAS1.z;
if (opC > 0.001 && abs(q.x) < 1.6 && q.y > -1.7 && q.y < 1.3)
{
    float a, w, av, sl, llenA, qrs, qt;
    fx.ciclo(tb, RR0, a, w, av, sl, llenA, qrs, qt);
    // fibrilacion auricular: las auriculas tiemblan sin contraerse
    float temblorA = afib * (0.5 + 0.5 * sin(tSim * 41.0) * sin(tSim * 23.0 + 1.0));
    a = lerp(a, 0.25 * temblorA, afib);
    // fibrilacion ventricular: los ventriculos tiemblan, no bombean
    float temblorV = 0.5 + 0.5 * sin(tSim * 37.0 + sin(tSim * 11.0) * 2.0) * sin(tSim * 29.0);
    w = lerp(w, 0.12 + 0.12 * temblorV, vfib);
    w *= (1.0 - asist);
    av = lerp(av, 0.3, saturate(vfib + asist));
    sl = lerp(sl, 0.0, saturate(vfib + asist));
    // infarto: la zona de la punta se mueve menos
    float iam = PATO.x;
    // RCP: compresiones manuales aprietan el corazon
    float comp = RCPV.x * PATO.w;
    w = max(w, comp * 0.7);

    float sA = 1.0 - 0.11 * a + 0.05 * llenA;
    float sV = 1.0 - 0.20 * w;
    float sVD = 1.0 - 0.16 * w;
    float2 anAD = float2(-0.55, 0.05), anVD = float2(-0.42, 0.10), anAI = float2(0.24, -0.30), anVI = float2(0.22, -0.12);
    float2 qAD = anAD + (q - anAD) / sA, qAI = anAI + (q - anAI) / sA;
    float2 qVD = anVD + (q - anVD) / sVD, qVI = anVI + (q - anVI) / sV;
    float cAD = fx.sdE(qAD, float2(-0.72, -0.16), float2(0.33, 0.40), 0.0) * sA;
    float cVD = fx.sdE(qVD, float2(-0.24, 0.40), float2(0.50, 0.34), 0.55) * sVD;
    float cAI = fx.sdE(qAI, float2(0.18, -0.50), float2(0.38, 0.23), -0.15) * sA;
    float cVI = fx.sdE(qVI, float2(0.40, 0.34), float2(0.29, 0.58), -0.62) * sV;
    // canales valvulares y tractos de salida
    cAD = fx.smin(cAD, fx.sdC(q, float2(-0.66, -0.04), float2(-0.44, 0.24), 0.115 * lerp(0.55, 1.0, av)), 0.06);
    cAI = fx.smin(cAI, fx.sdC(q, float2(0.21, -0.40), float2(0.31, -0.02), 0.115 * lerp(0.55, 1.0, av)), 0.06);
    cVI = fx.smin(cVI, fx.sdC(q, float2(0.20, 0.06), float2(-0.20, -0.47), 0.095), 0.06);
    cVD = fx.smin(cVD, fx.sdC(q, float2(-0.06, 0.16), float2(0.02, -0.60), 0.095), 0.06);
    // envolvente del miocardio
    float oAD = fx.sdE(qAD, float2(-0.72, -0.16), float2(0.395, 0.465), 0.0) * sA;
    float oVD = fx.sdE(qVD, float2(-0.24, 0.40), float2(0.585, 0.425), 0.55) * sVD;
    float oAI = fx.sdE(qAI, float2(0.18, -0.50), float2(0.445, 0.295), -0.15) * sA;
    float oVI = fx.sdE(qVI, float2(0.40, 0.34), float2(0.46, 0.75), -0.62) * sV;
    float outer = fx.smin(fx.smin(oAD, oVD, 0.14), fx.smin(oAI, oVI, 0.14), 0.14);
    float der = min(cAD, cVD);
    float izq = min(cAI, cVI);

    float3 hcol = float3(0, 0, 0);
    float hal = 0.0;
    // --- vasos posteriores (aorta descendente, venas pulmonares derechas, arteria pulmonar derecha)
    {
        float dDesc = fx.sdC(q, float2(0.15, -1.08), float2(0.14, -0.62), 0.11);
        float dApd = fx.sdC(q, float2(0.12, -0.95), float2(-0.40, -0.97), 0.075);
        dApd = min(dApd, fx.sdC(q, float2(-0.40, -0.97), float2(-0.92, -0.93), 0.075));
        float dVpd = min(fx.sdC(q, float2(-0.10, -0.62), float2(-0.62, -0.74), 0.055), fx.sdC(q, float2(-0.10, -0.42), float2(-0.62, -0.40), 0.055));
        hcol = fx.sobre(hcol, float3(0.55, 0.05, 0.05), fx.cubre(dDesc, pxh)); hal = max(hal, fx.cubre(dDesc, pxh));
        hcol = fx.sobre(hcol, float3(0.06, 0.16, 0.6), fx.cubre(dApd, pxh)); hal = max(hal, fx.cubre(dApd, pxh));
        hcol = fx.sobre(hcol, float3(0.6, 0.06, 0.05), fx.cubre(dVpd, pxh)); hal = max(hal, fx.cubre(dVpd, pxh));
    }
    // --- miocardio con activacion electrica
    float tAtr = length(q - float2(-0.80, -0.46)) / 14.0;                     // activacion auricular
    float tVen = qrs + 0.012 + 0.05 * saturate(length(q - float2(0.15, 0.62)) / 1.2);  // ventricular
    float esAtr = 1.0 - saturate((-q.y - 0.05 + 0.3 * q.x) * 8.0);           // 0 auriculas, 1 ventriculos (aprox.)
    float tAct = lerp(tAtr, tVen, esAtr);
    float tRep = lerp(0.30, qrs + 0.72 * qt, esAtr);
    float frenteE = exp(-pow((tb - tAct) / 0.014, 2.0)) * (1.0 - noBomba);
    float despol = smoothstep(tAct, tAct + 0.02, tb) * (1.0 - smoothstep(tRep, tRep + 0.12, tb)) * (1.0 - noBomba);
    // en FA la actividad auricular es caotica
    float caos = afib * (1.0 - esAtr) * pow(saturate(sin(q.x * 23.0 + tSim * 31.0) * sin(q.y * 19.0 - tSim * 27.0)), 3.0);
    float caosV = vfib * esAtr * pow(saturate(sin(q.x * 17.0 + tSim * 25.0) * sin(q.y * 21.0 - tSim * 33.0) + 0.2), 3.0);
    float3 cMio = float3(0.62, 0.11, 0.15) * (1.0 + 0.35 * w * esAtr + 0.3 * a * (1.0 - esAtr));
    // zona isquemica del infarto (punta y tabique anterior)
    float zonaIAM = iam * saturate(1.0 - length((q - float2(0.40, 0.70)) / float2(0.45, 0.45)));
    zonaIAM = smoothstep(0.0, 0.35, zonaIAM);
    cMio = lerp(cMio, float3(0.25, 0.08, 0.28) * (0.75 + 0.25 * sin(tSim * 4.0)), zonaIAM);
    cMio += float3(1.0, 0.8, 0.3) * (despol * 0.22 + frenteE * 0.9 + caos * 0.8 + caosV * 0.9) * CAPAS2.z;
    float cm = fx.cubre(outer, pxh);
    hcol = fx.sobre(hcol, cMio, cm);
    hal = max(hal, cm);
    float borde = exp(-pow(outer / (1.3 * pxh), 2.0));
    hcol += float3(1.0, 0.55, 0.55) * borde * 0.6;
    // --- sangre en las cavidades con particulas en movimiento
    {
        float desp = w * 0.35 + floor(tSim / max(RR0, 0.2)) * 0.37;
        float2 dirD = normalize(float2(0.30, -1.0));
        float2 dirI = normalize(float2(-0.45, -1.0));
        float2 gD = (q - dirD * desp) / 0.075;
        float2 gI = (q - dirI * desp) / 0.075;
        float pD = exp(-pow(length(frac(gD) - 0.5 - (fx.h21(floor(gD)) - 0.5) * 0.5) / 0.16, 2.0));
        float pI = exp(-pow(length(frac(gI) - 0.5 - (fx.h21(floor(gI) + 3.0) - 0.5) * 0.5) / 0.16, 2.0));
        float3 bD = float3(0.10, 0.28, 1.0) + float3(0.45, 0.6, 0.6) * pD * 0.7;
        float3 bI = float3(1.0, 0.09, 0.07) + float3(0.6, 0.45, 0.35) * pI * 0.7;
        hcol = fx.sobre(hcol, bD, fx.cubre(der, pxh));
        hcol = fx.sobre(hcol, bI, fx.cubre(izq, pxh));
    }
    // --- valvulas (valvas blancas que abren y cierran)
    {
        float vd = 10.0;
        // tricuspide y mitral
        float2 cT = float2(-0.53, 0.12), nT = normalize(float2(0.55, 0.62));
        float2 cMi = float2(0.27, -0.22), nM = normalize(float2(0.20, 0.85));
        float2 cAo = float2(-0.20, -0.47), nA = normalize(float2(-0.20, -1.0));
        float2 cPu = float2(0.02, -0.60), nP = normalize(float2(0.22, -1.0));
        [unroll] for (int i = 0; i < 4; i++)
        {
            float2 c = (i == 0) ? cT : ((i == 1) ? cMi : ((i == 2) ? cAo : cPu));
            float2 n = (i == 0) ? nT : ((i == 1) ? nM : ((i == 2) ? nA : nP));
            float abierta = (i < 2) ? av : sl;
            float wv = (i < 2) ? 0.115 : 0.095;
            float L = (i < 2) ? 0.15 : 0.085;
            float2 perp = float2(-n.y, n.x);
            [unroll] for (int sgn = -1; sgn <= 1; sgn += 2)
            {
                float2 bis = c + perp * wv * sgn;
                float2 cerrada = -perp * sgn;
                float2 dirv = normalize(lerp(cerrada + n * 0.25, n, abierta));
                float largo = lerp(wv * 1.02, L, abierta);
                float dvv = fx.sdC(q, bis, bis + dirv * largo, 0.017);
                vd = min(vd, dvv);
            }
        }
        hcol = fx.sobre(hcol, float3(1.0, 0.95, 0.82), fx.cubre(vd, pxh));
    }
    // --- grandes vasos anteriores (aorta, tronco pulmonar, venas cavas, venas pulmonares izq.)
    {
        float dAo = 10.0;
        dAo = min(dAo, fx.sdC(q, float2(-0.20, -0.47), float2(-0.33, -0.74), 0.12));
        dAo = min(dAo, fx.sdC(q, float2(-0.33, -0.74), float2(-0.42, -1.00), 0.12));
        dAo = min(dAo, fx.sdC(q, float2(-0.42, -1.00), float2(-0.35, -1.25), 0.12));
        dAo = min(dAo, fx.sdC(q, float2(-0.35, -1.25), float2(-0.15, -1.38), 0.12));
        dAo = min(dAo, fx.sdC(q, float2(-0.15, -1.38), float2(0.08, -1.30), 0.12));
        dAo = min(dAo, fx.sdC(q, float2(0.08, -1.30), float2(0.15, -1.08), 0.115));
        float dTp = min(fx.sdC(q, float2(0.02, -0.60), float2(0.10, -0.85), 0.105), fx.sdC(q, float2(0.10, -0.85), float2(0.12, -0.95), 0.10));
        float dApi = min(fx.sdC(q, float2(0.12, -0.95), float2(0.45, -1.00), 0.075), fx.sdC(q, float2(0.45, -1.00), float2(0.82, -0.96), 0.075));
        float dVc = min(fx.sdC(q, float2(-0.80, -0.48), float2(-0.85, -1.25), 0.10), fx.sdC(q, float2(-0.85, -1.25), float2(-0.86, -1.42), 0.10));
        dVc = min(dVc, fx.sdC(q, float2(-0.84, 0.18), float2(-0.80, 0.80), 0.11));
        float dVpi = min(fx.sdC(q, float2(0.42, -0.62), float2(0.80, -0.72), 0.055), fx.sdC(q, float2(0.48, -0.42), float2(0.86, -0.40), 0.055));
        float bri = 1.0 + 0.8 * sl * (1.0 - noBomba);
        hcol = fx.sobre(hcol, float3(0.10, 0.26, 1.0), fx.cubre(dVc, pxh)); hal = max(hal, fx.cubre(dVc, pxh));
        hcol = fx.sobre(hcol, float3(1.0, 0.08, 0.06), fx.cubre(dVpi, pxh)); hal = max(hal, fx.cubre(dVpi, pxh));
        hcol = fx.sobre(hcol, float3(0.55, 0.12, 0.16), fx.cubre(dAo - 0.03, pxh)); hal = max(hal, fx.cubre(dAo - 0.03, pxh));
        hcol = fx.sobre(hcol, float3(1.0, 0.08, 0.06) * bri, fx.cubre(dAo, pxh));
        hcol = fx.sobre(hcol, float3(0.30, 0.20, 0.50), fx.cubre(min(dTp, dApi) - 0.03, pxh)); hal = max(hal, fx.cubre(min(dTp, dApi) - 0.03, pxh));
        hcol = fx.sobre(hcol, float3(0.10, 0.27, 1.0) * bri, fx.cubre(min(dTp, dApi), pxh));
    }
    // --- sistema de conduccion electrica (amarillo) con el impulso viajando
    {
        float f;
        float dc = 10.0, imp = 0.0;
        float d1 = fx.poli4(q, float2(-0.80, -0.46), float2(-0.70, -0.22), float2(-0.56, -0.02), float2(-0.42, 0.06), f);
        dc = min(dc, d1); imp = max(imp, exp(-pow((tb - lerp(0.0, 0.05, f)) / 0.01, 2.0)) * step(d1, 0.03));
        float d2 = fx.poli4(q, float2(-0.80, -0.46), float2(-0.45, -0.58), float2(-0.05, -0.62), float2(0.30, -0.60), f);
        dc = min(dc, d2); imp = max(imp, exp(-pow((tb - lerp(0.0, 0.06, f)) / 0.01, 2.0)) * step(d2, 0.03));
        float d3 = fx.poli4(q, float2(-0.42, 0.06), float2(-0.30, 0.16), float2(-0.18, 0.26), float2(-0.18, 0.44), f);
        dc = min(dc, d3); imp = max(imp, exp(-pow((tb - lerp(qrs - 0.03, qrs + 0.0, f)) / 0.008, 2.0)) * step(d3, 0.03));
        float d4 = fx.poli4(q, float2(-0.18, 0.44), float2(-0.06, 0.62), float2(0.10, 0.78), float2(-0.40, 0.70), f);
        dc = min(dc, d4); imp = max(imp, exp(-pow((tb - lerp(qrs + 0.0, qrs + 0.03, f)) / 0.008, 2.0)) * step(d4, 0.03));
        float d5 = fx.poli4(q, float2(-0.18, 0.26), float2(0.02, 0.36), float2(0.20, 0.56), float2(0.38, 0.78), f);
        dc = min(dc, d5); imp = max(imp, exp(-pow((tb - lerp(qrs - 0.005, qrs + 0.02, f)) / 0.008, 2.0)) * step(d5, 0.03));
        float d6 = fx.poli4(q, float2(0.38, 0.78), float2(0.58, 0.88), float2(0.74, 0.70), float2(0.70, 0.25), f);
        dc = min(dc, d6); imp = max(imp, exp(-pow((tb - lerp(qrs + 0.02, qrs + 0.045, f)) / 0.008, 2.0)) * step(d6, 0.03));
        float dSA = length(q - float2(-0.80, -0.46)) - 0.045;
        float dAV = length(q - float2(-0.42, 0.06)) - 0.04;
        float nodoSA = exp(-pow(tb / 0.02, 2.0)) + 0.3;
        float nodoAV = exp(-pow((tb - (qrs - 0.05)) / 0.04, 2.0)) * 0.8 + 0.3;
        imp *= (1.0 - noBomba) * (1.0 - afib * 0.7);
        float vis = CAPAS2.z * 0.85 + 0.15 * zoom;
        float cl = fx.cubre(dc - 0.012, pxh) * vis;
        hcol = fx.sobre(hcol, float3(1.0, 0.82, 0.25) * (0.7 + 2.5 * imp), cl);
        hcol += float3(1.0, 0.9, 0.5) * exp(-max(dc, 0.0) / 0.03) * imp * 1.5 * vis;
        hcol = fx.sobre(hcol, float3(1.0, 1.0, 0.7) * (0.8 + 2.0 * nodoSA * (1.0 - noBomba)), fx.cubre(dSA, pxh) * vis);
        hcol = fx.sobre(hcol, float3(1.0, 0.95, 0.6) * (0.8 + 2.0 * nodoAV * (1.0 - noBomba)), fx.cubre(dAV, pxh) * vis);
    }
    // --- arterias coronarias y trombo (modo infarto)
    if (iam > 0.001)
    {
        float f;
        float dDA = fx.poli4(q, float2(0.06, -0.40), float2(0.06, -0.05), float2(0.18, 0.34), float2(0.62, 0.90), f);
        float dCd = fx.poli4(q, float2(-0.24, -0.50), float2(-0.52, -0.30), float2(-0.66, 0.06), float2(-0.30, 0.74), f);
        float dCx = fx.poli4(q, float2(0.06, -0.40), float2(0.40, -0.30), float2(0.66, -0.05), float2(0.76, 0.22), f);
        float dCo = min(dDA, min(dCd, dCx)) - 0.022;
        // la DA queda sin flujo despues del trombo
        float distal = step(0.10, q.y) * step(dDA, 0.05);
        float3 cCor = lerp(float3(1.0, 0.3, 0.2), float3(0.3, 0.1, 0.15), distal * iam);
        hcol = fx.sobre(hcol, cCor, fx.cubre(dCo, pxh) * iam);
        float dTr = length(q - float2(0.10, 0.10)) - 0.06;
        float latTr = 0.6 + 0.4 * sin(tSim * 8.0);
        hcol = fx.sobre(hcol, float3(0.15, 0.0, 0.05), fx.cubre(dTr, pxh) * iam);
        hcol += float3(1.0, 0.9, 0.2) * exp(-pow((length(q - float2(0.10, 0.10)) - 0.10 - 0.05 * frac(tSim * 1.5)) / 0.012, 2.0)) * iam * latTr;
    }
    // halo de brillo alrededor del corazon
    float halo = exp(-max(outer, 0.0) / 0.12) * (1.0 - cm) * (0.25 + 0.35 * w * (1.0 - noBomba));
    col = lerp(col, hcol, saturate(hal) * opC);
    col += float3(1.0, 0.25, 0.25) * halo * opC;
}

// ============================================================================================
// CAPA 4: PUNTOS DE PULSO (anillos que se expanden cuando llega la onda)
// ============================================================================================
if (CAPAS3.z > 0.001)
{
    float2 PP[14] = { float2(352, 518), float2(352, 562), float2(742, 318), float2(742, 762),
                      float2(975, 301), float2(975, 779), float2(968, 480), float2(968, 600),
                      float2(1372, 495), float2(1372, 585), float2(1700, 499), float2(1700, 581),
                      float2(1745, 477), float2(1745, 603) };
    float DP[14] = { 148.6, 135.8, 596.7, 596.7, 829.9, 829.9, 681.3, 685.2, 1085.6, 1089.8, 1414.4, 1418.4, 1462.7, 1466.6 };
    [unroll] for (int i = 0; i < 14; i++)
    {
        float llegada = beat0 + 0.24 + DP[i] / pwv;
        float tl = tSim - llegada;
        if (tl < 0.0) tl = tSim - (beat1 + 0.24 + DP[i] / pwv);
        float rr = length(p - PP[i]);
        float anillo = exp(-pow((rr - (6.0 + tl * 60.0)) / 2.2, 2.0)) * saturate(1.0 - tl / 0.6) * step(0.0, tl);
        float nucleo = exp(-rr * rr / 18.0) * (0.35 + 0.65 * exp(-tl * 6.0) * step(0.0, tl));
        col += float3(1.0, 0.85, 0.3) * (anillo * 1.5 + nucleo) * CAPAS3.z * (1.0 - noBomba);
    }
}

// ============================================================================================
// EFECTOS GLOBALES
// ============================================================================================
// destello de la desfibrilacion
float tDesf = tSim - PATO.z;
if (tDesf >= 0.0 && tDesf < 1.2)
{
    float fl = exp(-tDesf * 7.0);
    float rayo = pow(saturate(sin(p.x * 0.05 + tSim * 80.0) * sin(p.y * 0.07 - tSim * 60.0)), 6.0) * saturate(1.0 - length((p - float2(560.0, 520.0)) / float2(320.0, 260.0)));
    col += float3(0.8, 0.9, 1.0) * (fl * 0.9 * saturate(1.0 - sdCue / 30.0) + rayo * exp(-tDesf * 4.0) * 2.0);
}
// dolor irradiado del infarto (brazo izquierdo y mandibula)
if (PATO.x > 0.001)
{
    float onda = frac(tSim * 0.6);
    float brazo = exp(-pow((p.y - 312.0) / 40.0, 2.0)) * step(430.0, p.x) * step(p.x, 1100.0);
    float pos = lerp(470.0, 1080.0, onda);
    float dolor = brazo * exp(-pow((p.x - pos) / 60.0, 2.0)) + exp(-pow(length(p - float2(345.0, 540.0)) / 45.0, 2.0)) * (0.5 + 0.5 * sin(tSim * 5.0));
    col += float3(1.0, 0.45, 0.1) * dolor * 0.45 * PATO.x * saturate(0.5 - sdCue / 3.0);
}
// ============================================================================================
// ETIQUETAS ANATOMICAS (un grupo por canal segun el modo)
// ============================================================================================
{
    float4 et = ETQ.SampleLevel(ETQSampler, UV, 0);
    float wZ = smoothstep(0.3, 0.9, CAPAS2.x);
    float wB = CAPAS3.z, wA = CAPAS3.w;
    float wR = (1.0 - wZ) * (1.0 - wB) * (1.0 - wA);
    float e = max(max(et.r * wR, et.g * wZ), max(et.b * wB, et.a * wA)) * saturate(CAPAS2.y);
    col = lerp(col, float3(0.95, 0.95, 0.88), e * 0.92);
}

// ============================================================================================
// TEXTOS: titulo (pierna izquierda), subtitulo (pierna derecha), avisos y fase del ciclo
// ============================================================================================
{
    float flip = CONF.x;
    float2 cT = float2(1330.0, 458.0), cS = float2(1330.0, 612.0);
    float wa = TEXTOS2.y;
    float slotW = round(TEXTOS2.x);
    float aT = TEXTOS.y * (1.0 - wa), aS = TEXTOS.w;
    float tT = fx.texto(TXT, TXTSampler, round(TEXTOS.x), p, cT, 46.0, flip);
    float sT = fx.sombra(TXT, TXTSampler, round(TEXTOS.x), p, cT, 46.0, flip);
    float tS = fx.texto(TXT, TXTSampler, round(TEXTOS.z), p, cS, 27.0, flip);
    float sS = fx.sombra(TXT, TXTSampler, round(TEXTOS.z), p, cS, 27.0, flip);
    float tW = fx.texto(TXT, TXTSampler, slotW, p, cT, 50.0, flip);
    float sW = fx.sombra(TXT, TXTSampler, slotW, p, cT, 50.0, flip);
    col *= 1.0 - 0.85 * saturate(max(max(sT * aT, sS * aS), sW * wa));
    col += float3(1.0, 0.93, 0.78) * tT * aT * 1.3;
    col += float3(0.70, 0.86, 1.0) * tS * aS * 1.1;
    float3 cW = (slotW > 33.5 && slotW < 34.5) ? float3(0.3, 1.0, 0.4) :
                ((slotW > 42.5) ? float3(1.0, 0.25, 0.2) : float3(1.0, 0.78, 0.15));
    col += cW * tW * wa * (1.1 + 0.4 * sin(TIEMPO.y * 9.0));
    // nombre de la fase del ciclo cardiaco cuando el corazon esta ampliado
    if (CAPAS2.x > 0.3)
    {
        float a2, w2, av2, sl2, ll2, qrs2, qt2;
        fx.ciclo(tb, RR0, a2, w2, av2, sl2, ll2, qrs2, qt2);
        float k2 = sqrt(clamp(RR0 / 0.8, 0.35, 2.0));
        float tEj0 = qrs2 + 0.09 * k2, tEj1 = qrs2 + qt2 - 0.02, tRel = tEj1 + 0.07 * k2;
        float fase = (tb < qrs2 + 0.03) ? ((tb > 0.06) ? 45.0 : 49.0) :
                     ((tb < tEj0) ? 46.0 : ((tb < tEj1) ? 47.0 : ((tb < tRel) ? 48.0 : 49.0)));
        if (noBomba > 0.5 || afib > 0.5) fase = 0.0;
        float2 cF = float2(1010.0, 540.0);
        float tF = fx.texto(TXT, TXTSampler, fase, p, cF, 30.0, flip);
        float sF = fx.sombra(TXT, TXTSampler, fase, p, cF, 30.0, flip);
        float aF = smoothstep(0.3, 0.8, CAPAS2.x);
        col *= 1.0 - 0.8 * sF * aF;
        col += float3(1.0, 0.85, 0.35) * tF * aF * 1.2;
    }
}

// ============================================================================================
// MONITOR DE SIGNOS VITALES (sobre la mesa, abajo a la derecha): ECG II, pletismografia y numeros
// ============================================================================================
float hud = CAPAS2.w;
float2 m0 = float2(1100.0, 852.0);
float2 lm = p - m0;
if (hud > 0.01 && lm.x >= 0.0 && lm.y >= 0.0 && lm.x < 800.0 && lm.y < 210.0)
{
    float3 mc = float3(0.0, 0.0, 0.0);
    mc += float3(0.45, 0.75, 1.0) * MON.SampleLevel(MONSampler, lm / float2(800.0, 210.0), 0).r * 0.85;
    // barrido del ECG y de la pletismografia
    float vel = 160.0;
    float anchoB = 410.0;
    if (lm.x > 18.0 && lm.x < 18.0 + anchoB)
    {
        float xs = lm.x - 18.0;
        float cab = frac(tSim * vel / anchoB) * anchoB;
        float atras = cab - xs;
        if (atras < 0.0) atras += anchoB;
        float borrar = step(12.0, atras);
        float ys[2];
        float yp[2];
        [unroll] for (int j = 0; j < 2; j++)
        {
            float t = tSim - (atras + j) / vel;
            // inicio del latido que contiene a t
            float st[10] = { beat0, beat1, HIST0.x, HIST0.y, HIST0.z, HIST0.w, HIST1.x, HIST1.y, HIST1.z, HIST1.w };
            float tbx = 0.0, rrx = RR0;
            bool hallado = false;
            float siguiente = beat0 + RR0;
            [unroll] for (int k = 0; k < 10; k++)
            {
                if (!hallado && t >= st[k])
                {
                    hallado = true;
                    tbx = t - st[k];
                    rrx = max(siguiente - st[k], 0.25);
                }
                siguiente = st[k];
            }
            if (!hallado || autonomo > 0.5) { tbx = fmod(t, RRa); rrx = RRa; }
            float e = fx.ecgNormal(tbx, rrx, ECG.x);
            // fibrilacion auricular: sin onda P, linea basal fibrilatoria
            e = lerp(e, fx.ecgNormal(max(tbx, 0.10), rrx, ECG.x) - 0.15 * exp(-pow((max(tbx, 0.10) - 0.055) / 0.022, 2.0))
                     + 0.06 * sin(t * 39.0) * sin(t * 7.0 + 1.3), afib);
            // fibrilacion ventricular (ondas caoticas) y asistolia (linea plana)
            float fv = 0.45 * sin(t * 31.0 + sin(t * 3.1) * 2.0) + 0.3 * sin(t * 47.0 + 1.0) + 0.15 * sin(t * 13.0);
            float artef = 0.9 * exp(-pow((tbx - 0.08) / 0.06, 2.0)) - 0.3 * exp(-pow((tbx - 0.25) / 0.08, 2.0));
            e = lerp(e, fv, vfib);
            e = lerp(e, 0.01 * sin(t * 50.0), asist);
            e += artef * PATO.w * noBomba;
            ys[j] = 62.0 - e * 30.0;
            // pletismografia (pulso en el dedo, ~0.25 s despues)
            float tp = tbx - 0.25;
            float pl = exp(-pow((tp - 0.10) / 0.075, 2.0)) + 0.35 * exp(-pow((tp - 0.33) / 0.09, 2.0));
            pl *= (1.0 - noBomba) * step(0.0, tp);
            yp[j] = 190.0 - pl * 52.0;
        }
        float dE = abs(lm.y - clamp(lm.y, min(ys[0], ys[1]) - 0.8, max(ys[0], ys[1]) + 0.8));
        float dP = abs(lm.y - clamp(lm.y, min(yp[0], yp[1]) - 0.8, max(yp[0], yp[1]) + 0.8));
        float3 cEcg = lerp(float3(0.2, 1.0, 0.35), float3(1.0, 0.3, 0.2), noBomba);
        mc += cEcg * saturate(1.6 - dE) * borrar * 1.3 * step(lm.y, 108.0);
        mc += float3(0.3, 0.85, 1.0) * saturate(1.6 - dP) * borrar * 1.1 * step(108.0, lm.y);
    }
    // numeros
    float fcV = (noBomba > 0.5) ? -1.0 : RITMO.x;
    float so = round(RESP.z * 100.0);
    float dFC = fx.numero(DIG, DIGSampler, fcV, p, m0 + float2(615.0, 30.0), 64.0);
    float dSO = fx.numero(DIG, DIGSampler, so, p, m0 + float2(790.0, 34.0), 52.0);
    float dSi = fx.numero(DIG, DIGSampler, (noBomba > 0.5 && PATO.w < 0.05) ? -1.0 : PRES.x, p, m0 + float2(612.0, 148.0), 40.0);
    float dBa = fx.digito(DIG, DIGSampler, 10.0, p, m0 + float2(612.0, 148.0), 40.0);
    float dDi = fx.numero(DIG, DIGSampler, (noBomba > 0.5 && PATO.w < 0.05) ? -1.0 : PRES.y, p, m0 + float2(690.0, 148.0), 40.0);
    float dFR = fx.numero(DIG, DIGSampler, RESP.y, p, m0 + float2(790.0, 148.0), 40.0);
    float parp = (noBomba > 0.5) ? (0.6 + 0.4 * step(0.5, frac(TIEMPO.y * 2.0))) : 1.0;
    mc += lerp(float3(0.2, 1.0, 0.35), float3(1.0, 0.25, 0.2), noBomba) * dFC * 1.3 * parp;
    mc += float3(0.3, 0.85, 1.0) * dSO * 1.2;
    mc += float3(1.0, 0.45, 0.45) * max(max(dSi, dBa), dDi) * 1.15;
    mc += float3(1.0, 0.9, 0.3) * dFR * 1.1;
    col = lerp(col, mc, hud);
}
// proteccion: un solo NaN/Inf se esparce con el bloom y deja toda la pantalla en negro
col = min(max(col * CONF.w, 0.0), 40.0);
return col;
