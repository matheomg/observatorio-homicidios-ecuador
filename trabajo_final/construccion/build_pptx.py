import json, shutil, os, re
def ic_fmt(x):
    nums = re.findall(r"-?\d+\.\d+", str(x))
    return "(" + "; ".join(f"{float(v):.4f}".replace(".", ",") for v in nums[:2]) + ")" if len(nums) >= 2 else str(x)

from pptx import Presentation
from pptx.util import Cm, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

RAIZ = __import__("pathlib").Path(__file__).resolve().parents[1].as_posix() + "/"
R = json.load(open(RAIZ + "salidas/resumen.json", encoding="utf-8"))
AZUL = RGBColor(0x1F, 0x3A, 0x5F); GRIS = RGBColor(0x44, 0x44, 0x44)

prs = Presentation(); prs.slide_width = Cm(33.867); prs.slide_height = Cm(19.05)
vacio = prs.slide_layouts[6]

def texto(s, x, y, w, h, lineas, tam=18, color=GRIS, negrita_primera=False):
    tb = s.shapes.add_textbox(Cm(x), Cm(y), Cm(w), Cm(h)); tf = tb.text_frame; tf.word_wrap = True
    for i, l in enumerate(lineas):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = l; r.font.size = Pt(tam); r.font.color.rgb = color; r.font.name = "Calibri"
        if negrita_primera and i == 0: r.font.bold = True
        p.space_after = Pt(8)
    return tb
def diapo(titulo, notas=None):
    s = prs.slides.add_slide(vacio)
    texto(s, 1.5, 0.8, 30.8, 2.4, [titulo], tam=28, color=AZUL, negrita_primera=True)
    if notas: s.notes_slide.notes_text_frame.text = notas
    return s
def imagen(s, f, x, y, w): s.shapes.add_picture(RAIZ + "figuras/" + f, Cm(x), Cm(y), width=Cm(w))

# 1 portada
s = prs.slides.add_slide(vacio)
texto(s, 2, 5.5, 30, 4, ["Predictibilidad del régimen alto de homicidios y puntos calientes en los cantones de Ecuador, 2014-2026"], tam=34, color=AZUL, negrita_primera=True)
texto(s, 2, 12, 30, 3, ["Matheo Morales Gualotuña", "Diciembre de 2026"], tam=20)

# 2 problema
s = diapo("Problema y pregunta", "La tasa pasó de 6,8 en 2019 a 51,3 por 100.000 en 2025, con enorme heterogeneidad entre cantones.")
texto(s, 1.5, 3.6, 30.8, 14, [
    "• La tasa nacional pasó de 6,8 (2019) a 51,3 (2025) por 100.000 habitantes; el aumento fue muy desigual entre cantones.",
    "• Un análisis previo no pudo distinguir contagio secuencial de choque común.",
    "• Pregunta: ¿qué tan bien puede anticiparse qué cantones estarán en régimen alto (tasa de dos años ≥ 10 por 100.000) y los vecinos mejoran esa anticipación?",
    "• Enfoque: medir la capacidad predictiva de cada tipo de información, con partición temporal y comparación con reglas simples."], tam=22)

# 3 datos
s = diapo("Datos y calidad", "Los defectos del registro condicionan el análisis; se documentan en el cuaderno.")
c = R["calidad"]
texto(s, 1.5, 3.6, 16, 14, [
    f"• {R['n_eventos']:,} homicidios (ene-2014 a sep-2026), anonimizados".replace(",", "."),
    "• Panel de 221 cantones, 2014-2025; vecindad por contigüidad",
    f"• {str(c['Sin coordenada válida']).replace('.', ',')} % sin coordenada válida",
    f"• {round(c['Hora redondeada a múltiplo de 5 min'])} % de las horas redondeadas a 5 min",
    "• Cambio de criterio del motivo en 2020",
    "• pandas y scikit-learn bastan: el volumen cabe en memoria"], tam=20)
imagen(s, "f01_serie_nacional.png", 17.5, 4.5, 15.5)

# 4 EDA
s = diapo("Exploración: concentración y dependencia espacial", "Concentración alta, agrupamiento espacial creciente.")
imagen(s, "f03_territorio.png", 1.5, 3.6, 17)
texto(s, 19.5, 4, 13.5, 14, [
    "• Los diez cantones con más homicidios reúnen entre 48 % y 61 % del total.",
    "• Gini de 0,84 en 2025.",
    "• La Costa tiene varias veces la tasa de la Sierra.",
    "• El I de Moran subió de 0,13 (2016) a 0,53 (2025).",
    "• 30 cantón-año atípicos, conservados: son cantones muy pequeños y las dos mayores ciudades."], tam=18)

# 5 diseño
s = diapo("Diseño de la evaluación", "Nunca se mezclan años; el umbral se fija en validación; la prueba se usa una sola vez.")
texto(s, 1.5, 3.6, 30.8, 14, [
    "• Entrenamiento 2016-2021 · validación 2022 · prueba 2023-2024 (70/10/20 %).",
    "• Validación cruzada temporal de ventana expansiva para elegir hiperparámetros.",
    "• Objetivo pre-especificado y2 (incluye el año actual) y objetivo sin traslape y1.",
    "• Líneas base: tasa base y persistencia. Modelos: logit ridge, KNN, bosque aleatorio, boosting.",
    "• Intervalos de 95 % remuestreando cantones; origen móvil 2018-2024 para la ablación.",
    "• Prevención de fuga: variables solo de años pasados, escalado dentro del entrenamiento."], tam=21)

# 6 clasificación
cl2 = {d["modelo"]: d for d in R["clasificacion"]["y2"]["tabla"]}; cl1 = {d["modelo"]: d for d in R["clasificacion"]["y1"]["tabla"]}
s = diapo("Clasificar el régimen alto: la persistencia es muy exigente", "Con y2 los modelos no superan a la persistencia en F1; con y1 sí mejoran las probabilidades.")
fil = [("Modelo", "AUC y2", "F1 y2", "Brier y2", "AUC y1", "F1 y1", "Brier y1")]
for k, v in (("Línea base R1 (persistencia)", "Persistencia"), ("Regresión logística (ridge)", "Logit ridge"), ("Bosque aleatorio", "Bosque"), ("Boosting de gradiente", "Boosting")):
    a, b = cl2[k], cl1[k]
    fil.append((v, *[s_.replace('.', ',') for s_ in (f"{a['AUC']:.3f}", f"{a['F1']:.2f}", f"{a['Brier']:.3f}", f"{b['AUC']:.3f}", f"{b['F1']:.2f}", f"{b['Brier']:.3f}")]))
t = s.shapes.add_table(len(fil), 7, Cm(1.5), Cm(3.8), Cm(30.8), Cm(7)).table
for i, f in enumerate(fil):
    for j, v in enumerate(f):
        ce = t.cell(i, j); ce.text = str(v)
        for p in ce.text_frame.paragraphs:
            for r in p.runs: r.font.size = Pt(18); r.font.bold = (i == 0)
            if j: p.alignment = PP_ALIGN.CENTER
texto(s, 1.5, 12, 30.8, 6, [
    "• Con y2: AUC más alto (0,96 frente a 0,91), pero F1 de 0,88 a 0,90 frente a 0,92 de la persistencia.",
    "• Con y1: la persistencia es débil y los modelos la superan en probabilidades (Brier 0,13-0,16 frente a 0,21).",
    "• Aporte del aprendizaje automático: mejores probabilidades y mejor orden, no mejores decisiones sí/no."], tam=19)

# 7 matriz y calibración
s = diapo("Matriz de confusión, ROC y calibración", "Boosting, objetivo y2, prueba 2023-2024. En 2023-2024 el 57 % de los cantones está en régimen alto, frente al 23 % del entrenamiento.")
imagen(s, "f06_clasificacion.png", 2.5, 3.6, 28.5)

# 8 vecinos
ab = {(d["modelo"], d["comparación"]): d for d in R["ablacion"]["dif"]}
s = diapo("¿Aportan los vecinos? No más allá de la historia propia", "Compatible con choque común o persistencia compartida; no demuestra ausencia de contagio.")
fil = [("Comparación", "ΔBrier boosting", "IC 95 %", "ΔBrier logit", "IC 95 %")]
for c_, nombre in (("B frente a A", "Nivel nacional (B frente a A)"), ("C frente a B", "Vecinos (C frente a B)")):
    b, l = ab[("boost", c_)], ab[("logit", c_)]
    fil.append((nombre, f"{float(b['ΔBrier']):.4f}", ic_fmt(b["IC ΔBrier"]), f"{float(l['ΔBrier']):.4f}", ic_fmt(l["IC ΔBrier"])))
t = s.shapes.add_table(len(fil), 5, Cm(1.5), Cm(3.8), Cm(30.8), Cm(5)).table
for i, f in enumerate(fil):
    for j, v in enumerate(f):
        ce = t.cell(i, j); ce.text = str(v).replace(".", ",") if j else str(v)
        for p in ce.text_frame.paragraphs:
            for r in p.runs: r.font.size = Pt(18); r.font.bold = (i == 0)
texto(s, 1.5, 10.5, 30.8, 7.5, [
    "• ΔBrier negativo = mejora. El nivel nacional ayuda al boosting; los vecinos no ayudan a ninguno de los dos modelos.",
    "• El modelo con vecinos depende de esa información (permutación), pero la ablación muestra que es redundante.",
    "• Es una prueba de capacidad predictiva, no de causalidad ni de mecanismo."], tam=19)

# 9 regresión
rs = {d["modelo"]: d for d in R["regresion"]["sin el nivel nacional"]}
s = diapo("Predecir la tasa del año siguiente", "Con logaritmos y sin nivel nacional, los lineales igualan o superan a los árboles. Se reportan ambas especificaciones.")
fil = [("Modelo (sin nivel nacional)", "RMSE", "R²")]
for k, v in (("Persistencia (tasa de t)", "Persistencia"), ("Media móvil de 3 años", "Media móvil 3 años"), ("Mínimos cuadrados (OLS)", "OLS"), ("Ridge", "Ridge"), ("Bosque aleatorio", "Bosque aleatorio"), ("Boosting de gradiente", "Boosting")):
    fil.append((v, f"{rs[k]['RMSE']:.2f}".replace(".", ","), f"{rs[k]['R²']:.2f}".replace(".", ",")))
t = s.shapes.add_table(len(fil), 3, Cm(1.5), Cm(3.8), Cm(16), Cm(9)).table
for i, f in enumerate(fil):
    for j, v in enumerate(f):
        ce = t.cell(i, j); ce.text = str(v)
        for p in ce.text_frame.paragraphs:
            for r in p.runs: r.font.size = Pt(17); r.font.bold = (i == 0)
texto(s, 18.5, 4, 14.5, 14, [
    "• Un modelo lineal en logaritmos (R² 0,62) iguala o supera a árboles y media móvil.",
    "• Con el nivel nacional los lineales empeoran: sale del rango de entrenamiento.",
    "• Ningún modelo mejora el error medio en tasa de la persistencia (17,1 por 100.000)."], tam=18)

# 10 puntos calientes
s = diapo("Puntos calientes: estables y modestamente útiles", "DBSCAN de 2024 captura el 48,6 % de 2025; la referencia de igual área, 43,6 %.")
imagen(s, "f07_agrupamientos.png", 1.5, 3.6, 21)
texto(s, 22.8, 4, 10.5, 14, [
    "• DBSCAN: silueta 0,70, Davies-Bouldin 0,20, estabilidad 0,96; 38 % de ruido.",
    "• Zonas de 2024 contienen 48,6 % de los homicidios de 2025, frente a 43,6 % de celdas densas de igual área: +5,0 puntos (IC 4,4 a 5,8).",
    "• K-means tiene métricas altas pero no identifica puntos calientes."], tam=16)

# 11 IA
s = diapo("IA generativa: clasificar el lugar del hecho", "Verificación con una regla de palabras clave escrita por el mismo asistente: comprobación de consistencia, no validación independiente.")
texto(s, 1.5, 3.6, 30.8, 14.5, [
    "• Claude (claude-sonnet-5-5) asignó 104 descripciones a siete categorías, con confianza y nota.",
    "• Verificación: cobertura 100 %; concordancia con la regla 96 % (kappa 0,95); 4 desacuerdos y 21 valores de baja confianza revisados a mano.",
    "• Hallazgo: «terreno baldío» (1.091 hechos) estaba mal asignado a espacio rural: 49 % ocurre en área urbana. Se separó en una categoría propia.",
    "• Limitaciones: una sola ejecución; el contraste no es independiente; aporta poco frente a una tabla manual."], tam=20)

# 12 observatorio
s = diapo("Observatorio interactivo", "El observatorio reemplaza al tablero. Se entrega con instrucciones y capturas.")
if os.path.exists(RAIZ + "observatorio/capturas/03_puntos_calientes.png"): s.shapes.add_picture(RAIZ + "observatorio/capturas/03_puntos_calientes.png", Cm(14.5), Cm(3.6), width=Cm(18.5))
texto(s, 1.5, 3.6, 12.5, 14, [
    "• Mapa de puntos con filtros por periodo, territorio, arma, horario y motivo.",
    "• Exploración y calidad de los datos.",
    "• Puntos calientes con métricas y comparación de métodos.",
    "• Alerta de régimen alto por cantón con matriz de confusión."], tam=17)

# 13 conclusiones
s = diapo("Conclusiones, límites y futuro", "Resultados descriptivos y predictivos, sin identificación causal.")
texto(s, 1.5, 3.6, 30.8, 14.5, [
    "• La violencia cantonal es muy persistente: una regla de persistencia ya hace casi todo; los modelos aportan mejores probabilidades y orden.",
    "• Los vecinos no mejoran la predicción: coherente con choque común, no prueba que no haya contagio.",
    "• Los puntos calientes son estables y capturan 5 puntos más que una referencia de igual área.",
    "• Límites: dos años de prueba y cambio de entorno; umbral convencional; sin SHAP ni XGBoost; todo es asociación y predicción.",
    "• Riesgo ético: estigmatización territorial y alertas con revisión humana.",
    "• Futuro: conteo por trimestre, variables de economía criminal, diseño temporal para el contagio."], tam=20)

prs.save(RAIZ + "informe/presentacion.pptx"); print("diapositivas:", len(prs.slides))
