import json, re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

RAIZ = __import__("pathlib").Path(__file__).resolve().parents[1].as_posix() + "/"
R = json.load(open(RAIZ + "salidas/resumen.json", encoding="utf-8"))

def ic_fmt(x):
    nums = re.findall(r"-?\d+\.\d+", str(x))
    return "(" + "; ".join(f"{float(v):.4f}".replace(".", ",") for v in nums[:2]) + ")" if len(nums) >= 2 else str(x)
def n(x, d=2): return f"{x:.{d}f}".replace(".", ",")
def mil(x): return f"{int(round(x)):,}".replace(",", ".")

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.3); sec.top_margin = Cm(2.2); sec.bottom_margin = Cm(2.0)
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.paragraph_format.space_after = Pt(5); st.paragraph_format.line_spacing = 1.08
for nombre, tam, antes in (("Heading 1", 13, 12), ("Heading 2", 11, 8)):
    h = doc.styles[nombre]; h.font.name = "Calibri"; h.font.size = Pt(tam); h.font.bold = True; h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri"); h.paragraph_format.space_before = Pt(antes); h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True

def P(texto, estilo=None, negrita=False, cursiva=False, alinear=None, tam=None, despues=None):
    p = doc.add_paragraph(style=estilo) if estilo else doc.add_paragraph()
    for t in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", texto):
        if not t: continue
        if t.startswith("`"): r = p.add_run(t[1:-1]); r.font.name = "Consolas"; r.font.size = Pt((tam or 10.5) - 1)
        elif t.startswith("**"): r = p.add_run(t[2:-2]); r.bold = True
        elif t.startswith("*"): r = p.add_run(t[1:-1]); r.italic = True
        else: r = p.add_run(t)
        if negrita: r.bold = True
        if cursiva: r.italic = True
        if tam: r.font.size = Pt(tam)
    if alinear is not None: p.alignment = alinear
    if despues is not None: p.paragraph_format.space_after = Pt(despues)
    return p
def H1(t): return doc.add_heading(t, level=1)
def H2(t): return doc.add_heading(t, level=2)

def sombrear(celda, color):
    tcPr = celda._tc.get_or_add_tcPr(); s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), color); tcPr.append(s)
def tabla(titulo, cab, filas, anchos=None, tam=8, nota=None):
    c = P(titulo, negrita=True, tam=9.5, despues=2); c.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(cab)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(cab):
        ce = t.rows[0].cells[i]; ce.text = ""; r = ce.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(tam); sombrear(ce, "DCE6F1")
        ce.paragraphs[0].paragraph_format.space_after = Pt(0)
    for f in filas:
        cs = t.add_row().cells
        for i, v in enumerate(f):
            cs[i].text = ""; r = cs[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(tam); cs[i].paragraphs[0].paragraph_format.space_after = Pt(0)
            if i > 0: cs[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if anchos:
        for fila in t.rows:
            for i, w in enumerate(anchos): fila.cells[i].width = Cm(w)
    if nota: P(nota, tam=8, cursiva=True, despues=6)
    else: doc.add_paragraph().paragraph_format.space_after = Pt(2)
def fig(archivo, ancho, pie):
    doc.add_picture(RAIZ + "figuras/" + archivo, width=Cm(ancho)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    P(pie, tam=8.5, cursiva=True, alinear=WD_ALIGN_PARAGRAPH.CENTER, despues=8)

def numero_pagina(seccion):
    p = seccion.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for tipo, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        if tipo: e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tipo); r._r.append(e)
        else: e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt; r._r.append(e)
        r.font.size = Pt(9)
numero_pagina(sec)
J = WD_ALIGN_PARAGRAPH.JUSTIFY

# ------------------------------------------------------------------ portada y resumen
P("Predictibilidad del régimen alto de homicidios y puntos calientes en los cantones de Ecuador, 2014-2026", negrita=True, tam=16, alinear=WD_ALIGN_PARAGRAPH.CENTER, despues=4)
P("Matheo Morales Gualotuña", alinear=WD_ALIGN_PARAGRAPH.CENTER, despues=0)
P("Diciembre de 2026", alinear=WD_ALIGN_PARAGRAPH.CENTER, despues=10)
P("**Resumen.** Este trabajo evalúa qué tan bien puede anticiparse qué cantones de Ecuador estarán en régimen alto de homicidios (tasa de dos años igual o superior a 10 por 100.000 habitantes) y si la información de los cantones vecinos mejora esa anticipación. Con 46.135 homicidios georreferenciados (enero de 2014 a septiembre de 2026) y un panel de 221 cantones, se comparan dos líneas base y cuatro modelos supervisados con partición temporal (entrenamiento 2016-2021, validación 2022, prueba 2023-2024) y cinco métodos de agrupamiento para identificar puntos calientes. En la prueba los modelos alcanzan un AUC de 0,96, pero no superan a la regla de persistencia en las decisiones sí/no (F1 de 0,88 a 0,90 frente a 0,92); con un objetivo sin traslape con el año actual mejoran con claridad las probabilidades (Brier de 0,13 a 0,16 frente a 0,21). La información de los vecinos no agrega capacidad predictiva (ΔBrier de −0,0003; intervalo de −0,004 a 0,003). Las zonas de DBSCAN de 2024 contienen el 49 % de los homicidios de 2025, cinco puntos porcentuales más que las celdas más densas de igual área. Se documenta el uso de inteligencia artificial generativa para clasificar el lugar del hecho y su verificación. Los resultados describen y predicen; no identifican causas.", alinear=J)
P("**Palabras clave:** homicidios, Ecuador, persistencia, aprendizaje automático, puntos calientes, DBSCAN.", despues=6)

# ------------------------------------------------------------------ 1
H1("1. Planteamiento del problema")
P("La tasa de homicidios de Ecuador pasó de 6,8 por 100.000 habitantes en 2019 a 46,2 en 2023 y a 51,3 en 2025. El aumento fue muy desigual entre cantones: unos superan las 100 muertes por 100.000 y otros casi no registran casos. Esa heterogeneidad plantea dos preguntas prácticas para quien debe asignar recursos de seguridad: ¿puede anticiparse qué cantones estarán en régimen alto el año siguiente?, y ¿sirve para ello mirar lo que ocurre en los cantones vecinos?", alinear=J)
P("Un análisis exploratorio previo del autor mostró que la violencia está agrupada entre cantones vecinos, pero que los datos no permiten distinguir un *contagio secuencial* (un cantón contagia a otro después) de un *choque común* (varios cantones son golpeados a la vez por una causa compartida). Este trabajo cambia el enfoque: en lugar de intentar identificar el mecanismo, mide cuánta capacidad predictiva tiene cada tipo de información.", alinear=J)
P("**Pregunta de investigación.** ¿Qué tan bien puede anticiparse qué cantones estarán en régimen alto de homicidios, y la información de los cantones vecinos mejora esa anticipación más allá de la propia historia del cantón y del nivel nacional?", alinear=J)
P("**Objetivo general.** Evaluar con rigor la capacidad predictiva de modelos de aprendizaje automático sobre el régimen de violencia cantonal y describir, con métodos no supervisados validados, dónde se concentran los homicidios. **Objetivos específicos:** (1) documentar las fuentes, la calidad de los datos y el costo computacional; (2) caracterizar la heterogeneidad territorial y temporal; (3) comparar, en condiciones equivalentes y con partición temporal, líneas base y cuatro modelos supervisados, y medir cuánto aporta la información espacial; (4) identificar puntos calientes con cinco métodos de agrupamiento y evaluar su estabilidad y persistencia; (5) interpretar los modelos distinguiendo asociación, predicción y causalidad; y (6) documentar una aplicación de inteligencia artificial generativa y su verificación.", alinear=J)
H2("1.1 Revisión de la literatura")
P("**Concentración del delito en el espacio.** La criminología del lugar parte de que el delito no se reparte al azar. Sherman et al. (1989) mostraron, con las llamadas a la policía de Minneapolis, que alrededor del 3 % de los lugares generaba la mitad de ellas, una distribución incompatible con un reparto aleatorio. Weisburd (2015) formuló la *ley de concentración del delito en el lugar*: para una medida de delito y una unidad geográfica pequeña, la concentración se mantiene dentro de una banda estrecha de porcentajes, y es estable en el tiempo pese a la volatilidad de los hechos. De ahí surge el interés por los *mapas de puntos calientes*, cuya utilidad predictiva evalúan Chainey et al. (2008): las zonas calientes del pasado capturan una parte importante de los hechos futuros.", alinear=J)
P("**Dependencia espacial y difusión del homicidio.** Messner et al. (1999) emplearon el análisis exploratorio de datos espaciales para mostrar que las tasas de homicidio de los condados estadounidenses se agrupan en el espacio de forma no aleatoria y que los correlatos estructurales habituales no explican esa distribución. Baller et al. (2001) encontraron un agrupamiento fuerte que la similitud estructural entre vecinos no explica del todo, diferencias regionales en el efecto de los correlatos y evidencia de un proceso de difusión en el Sur de Estados Unidos entre 1960 y 1990. Cohen y Tita (1999) advierten que un agrupamiento espacial no equivale a difusión y proponen métodos que ordenan los eventos en el tiempo para distinguirla de un efecto común. Las herramientas de medición son el índice de Moran (1950) y los indicadores locales de Anselin (1995).", alinear=J)
P("**Dinámica y predicción.** Mohler et al. (2011) adaptaron a la criminalidad los procesos puntuales autoexcitados de la sismología: un hecho eleva por un tiempo el riesgo de otros cercanos, como las réplicas de un terremoto. Es un mecanismo de contagio de corto plazo y a escala de barrio, distinto de la escala anual y cantonal de este trabajo. En conjunto, la literatura muestra que el delito se concentra, que se agrupa y que a veces se difunde, pero deja abierto cuánto de eso ayuda a anticipar el año siguiente más allá de lo que ya dice el historial del propio territorio.", alinear=J)
P("**El caso de Ecuador.** El aumento reciente de la violencia en el país se atribuye en los análisis del caso al crimen organizado (Botero, 2024). Guevara Rosero et al. (2026) analizan el agrupamiento espacial del crimen en Ecuador con indicadores locales y un modelo de rezago espacial de panel hasta 2021, antes del salto de 2022-2025 que cubre este trabajo. En cuanto a métodos, el agrupamiento por densidad sigue a Ester et al. (1996) y Campello et al. (2013).", alinear=J)
P("**Vacío que atiende este trabajo.** Los estudios anteriores documentan concentración y dependencia espacial, pero rara vez comparan, con partición temporal e intervalos, cuánto aporta cada tipo de información (historia propia, nivel nacional, vecinos) frente a una regla de persistencia, ni lo hacen para el período posterior a 2021 en Ecuador.", alinear=J)
P("**Contribución y justificación del enfoque.** El trabajo aporta (i) una medida honesta de cuánto agregan los modelos complejos frente a reglas de persistencia, con intervalos; (ii) una prueba de si la información de los vecinos añade predicción, que acota la pregunta del contagio sin resolverla; y (iii) un procedimiento reproducible de puntos calientes con validación. El volumen de datos (46 mil registros) no exige herramientas distribuidas y se trabaja con `pandas` y `scikit-learn`, midiendo el costo (sección 2.3); el aprendizaje automático se justifica porque el régimen puede depender de interacciones no lineales entre historia, tamaño y entorno, una hipótesis que aquí se contrasta.", alinear=J)

# ------------------------------------------------------------------ 2
H1("2. Fuentes de información e ingeniería de datos")
H2("2.1 Fuentes, unidad de análisis y cobertura")
tabla("Tabla 1. Fuentes de información", ["Fuente", "Unidad", "Cobertura", "Tamaño"], [
    ["Registro de homicidios intencionales (Ministerio del Interior)", "Un homicidio", "Ene-2014 a sep-2026", f"{mil(R['n_eventos'])} filas, 25 columnas"],
    ["Panel cantón-año (Ministerio del Interior; población del INEC)", "Cantón-año", "2014-2025; 221 cantones", "Una fila por cantón y año"],
    ["Vecindad por contigüidad (límites CONALI, 2022)", "Par de cantones", "Nacional", "Lista de aristas"],
    ["Categoría del lugar del hecho (IA generativa)", "Valor del campo `lugar`", "Todos los valores del registro", "104 valores"]],
    anchos=[6.2, 2.8, 4.0, 3.7], nota="El diccionario de variables (52 variables, con unidades, categorías y fuente) se entrega en `diccionario_variables.csv`.")
H2("2.2 ETL y calidad de los datos")
P("*Extracción:* los registros provienen de las bases abiertas de homicidios del Ministerio del Interior; el extracto de la investigación se anonimizó (sin fecha exacta ni identificadores, con las coordenadas redondeadas a 0,001°, unos 110 m). *Transformación:* normalización de texto, indicadores de calidad (hora por defecto, hora redondeada, coordenada repetida, fila duplicada) y agrupación del motivo en seis grupos. *Carga:* el cuaderno lee los archivos y construye el panel analítico; una consulta de conciliación compara el panel con el recuento de eventos.", alinear=J)
c = R["calidad"]
P(f"La calidad del registro es buena en lo esencial y deficiente en detalles que condicionan el análisis: {n(c['Filas marcadas como duplicadas'],1)} % de las filas está marcado como duplicado (se conservan, porque el panel oficial también las cuenta), {n(c['Sin coordenada válida'],1)} % no tiene coordenada válida, {n(c['Hora 00:00 asignada por defecto'],1)} % tiene la hora 00:00 asignada por defecto, {n(c['Hora redondeada a múltiplo de 5 min'],0)} % de las horas está redondeado a múltiplos de cinco minutos y la edad falta en {n(c['Edad ausente'],1)} %. El criterio de clasificación del motivo cambió en enero de 2020, de modo que no es comparable con años anteriores. Las filas sin coordenada solo se excluyen de los mapas y del agrupamiento; el panel de cantón-año está completo y no requiere imputación.", alinear=J)
H2("2.3 Herramientas, tiempo y memoria")
e = R["escalamiento"][-1]; ag_e = R["agrupamiento_escalamiento"]
P(f"Se usó `pandas` y `scikit-learn` porque el volumen cabe en memoria con holgura. Para comprobar el margen, se replicó el registro 400 veces ({n(e['filas']/1e6,1)} millones de filas): la agregación a cantón-año tardó {n(e['segundos'],1)} s con un pico de {mil(e['pico_python_MB'])} MB. `polars` y `PySpark` no estaban instalados, así que no se comparó contra ellos. El tiempo total medido de las operaciones principales del cuaderno es de {mil(R['tiempo_total_s'])} s y la memoria máxima del proceso, de {mil(R['memoria_max_MB'])} MB, en un equipo con 12 procesadores lógicos; el detalle por operación está en la sección 8 del cuaderno.", alinear=J)

# ------------------------------------------------------------------ 3
H1("3. Análisis exploratorio")
nac = {d["anio"]: d for d in R["nacional"]}; pa = R["pct_alto"]; reg = {d["region"]: d for d in R["region"]}; per = R["perfil_2025"]
P(f"**Evolución.** La tasa nacional se mantuvo por debajo de 8 por 100.000 hasta 2020 y subió a {n(nac[2025]['tasa_100k'],1)} en 2025 ({mil(nac[2025]['homicidios'])} homicidios). La proporción de cantones en régimen alto pasó de {n(pa['2016'],1)} % en 2016 a {n(pa['2025'],1)} % en 2025 (Figura 1).", alinear=J)
fig("f01_serie_nacional.png", 14.5, "Figura 1. Homicidios registrados por año y proporción de cantones en régimen alto. Fuente: elaboración propia con datos del Ministerio del Interior e INEC.")
P(f"**Concentración y heterogeneidad.** En 2023-2025 la tasa agregada de la Costa ({n(reg['Costa']['tasa agregada'],1)} por 100.000) es varias veces la de la Sierra ({n(reg['Sierra']['tasa agregada'],1)}). Los diez cantones con más homicidios reúnen entre 48 % y 61 % del total cada año, con un coeficiente de Gini cercano a 0,84 en 2025. Los cantones pequeños tienen tasas muy inestables, y por eso el régimen se define con la tasa de dos años (Figura 2).", alinear=J)
fig("f03_territorio.png", 14.5, "Figura 2. Tasa según el tamaño del cantón (2023-2025) y concentración de homicidios en los diez cantones con más casos.")
P(f"**Perfil del hecho.** En 2025, {n(per['% con arma de fuego'],1)} % de los homicidios se cometió con arma de fuego, {n(per['% hombres'],1)} % de las víctimas son hombres, la mediana de edad es de {n(per['mediana de edad'],0)} años y {n(per['% área urbana'],1)} % ocurrió en área urbana.", alinear=J)
mo = {d["año"]: d for d in R["moran"]}
P(f"**Análisis multivariante y dependencia espacial.** Las variables de tasa están muy correlacionadas entre sí; el primer componente principal explica el 49 % de la varianza de las variables explicativas. El agrupamiento espacial aumentó: el I de Moran del logaritmo de la tasa de dos años pasó de {n(mo[2016]['I de Moran (log 1+tasa de 2 años)'],2)} en 2016 a {n(mo[2025]['I de Moran (log 1+tasa de 2 años)'],2)} en 2025. Un análisis de valores atípicos con distancia de Mahalanobis robusta identifica 30 cantón-año atípicos en conjunto y ninguno en una sola dimensión; son cantones muy pequeños con un solo hecho y las dos mayores ciudades, extremas en tamaño. Se conservan: no hay indicios de error y eliminarlos borraría el fenómeno o introduciría un sesgo de selección.", alinear=J)

# ------------------------------------------------------------------ 4
H1("4. Preparación de datos y diseño de la evaluación")
P("**Variables.** Trece variables explicativas, todas medidas hasta el año *t*: historia propia del cantón (tasa en *t*, *t*−1 y *t*−2, cambio, media móvil de tres años, régimen en *t*, logaritmo de la población y región), nivel nacional (tasa nacional en *t*) e información espacial (tasa de los vecinos contiguos en *t* y *t*−1 y fracción de vecinos en régimen alto). Las tasas entran en logaritmo de 1 + tasa por su fuerte asimetría; la transformación se aplica a todos los modelos por igual. El escalado se hace dentro de un `Pipeline`, ajustado solo con los datos de entrenamiento. El régimen alto es el 23 % de las filas de entrenamiento y más de la mitad desde 2022; no se remuestrea ni se ponderan las clases (la ponderación empeora la calibración, sección 5.1). No se reduce la dimensionalidad.", alinear=J)
P("**Objetivos.** `y2` (pre-especificado): régimen alto en *(t, t+1)*, es decir, tasa de dos años ≥ 10 por 100.000; incluye el año *t*, ya conocido, y por eso favorece a una regla de persistencia. `y1` (sensibilidad, sin traslape): tasa del año *t*+1 ≥ 10. Para la regresión, el objetivo es el logaritmo de 1 + tasa del año *t*+1.", alinear=J)
P("**Partición y validación.** Nunca se mezclan años. Entrenamiento: *t* = 2016-2021 (1.547 filas, 70 %); validación: 2022 (221 filas, 10 %); prueba: 2023-2024 (442 filas, 20 %); con ocho años de predicción posibles, la granularidad anual impide una proporción exacta de 70/15/15. Los hiperparámetros se eligen con validación cruzada temporal de ventana expansiva sobre 2019-2022 (criterio: Brier o RMSE); el umbral de decisión maximiza el F1 en validación; los modelos se reajustan con *t* ≤ 2022 y se evalúan una sola vez en la prueba. Para tener más años se repite la comparación con un origen móvil (2018-2024). Se evita la fuga de información (Kaufman et al., 2012) con variables solo de años pasados, escalado dentro del entrenamiento y selección de hiperparámetros y umbral sin la prueba.", alinear=J)
P("**Modelos y métricas.** Líneas base: R0 (proporción de positivos del entrenamiento) y R1 (persistencia: el régimen de este año se repite). Clasificación: regresión logística con penalización ridge, vecinos más cercanos, bosque aleatorio (Breiman, 2001) y boosting de gradiente (Friedman, 2001). Regresión: mínimos cuadrados, Ridge, Lasso, bosque y boosting, frente a la persistencia y a la media móvil. Métricas: AUC, AUC-PR, Brier (Brier, 1950), exactitud, precisión, exhaustividad, F1 y matriz de confusión; RMSE, MAE y R²; para el agrupamiento, silueta (Rousseeuw, 1987), Davies-Bouldin, Calinski-Harabasz y estabilidad (índice de Rand ajustado al mover los puntos unos 100 m). Los intervalos de 95 % salen de remuestrear cantones (500 réplicas). Semilla única: 2026.", alinear=J)

# ------------------------------------------------------------------ 5
H1("5. Resultados")
H2("5.1 Clasificación del régimen alto")
cl2 = {d["modelo"]: d for d in R["clasificacion"]["y2"]["tabla"]}; cl1 = {d["modelo"]: d for d in R["clasificacion"]["y1"]["tabla"]}
nom = {"Línea base R0 (tasa base)": "R0 tasa base", "Línea base R1 (persistencia)": "R1 persistencia", "Regresión logística (ridge)": "Logit ridge", "Vecinos más cercanos (KNN)": "KNN", "Bosque aleatorio": "Bosque aleatorio", "Boosting de gradiente": "Boosting"}
filas = []
for k, v in nom.items():
    a, b = cl2[k], cl1[k]
    filas.append([v, n(a["AUC"], 3), n(a["Brier"], 3), n(a["F1"], 2), n(a["Exactitud"], 2), f"{int(a['FP'])}/{int(a['FN'])}", n(b["AUC"], 3), n(b["Brier"], 3), n(b["F1"], 2), f"{int(b['FP'])}/{int(b['FN'])}"])
tabla("Tabla 2. Clasificación del régimen alto, prueba 2023-2024 (442 cantón-año)", ["Modelo", "AUC", "Brier", "F1", "Exact.", "FP/FN", "AUC", "Brier", "F1", "FP/FN"], filas,
      anchos=[3.0, 1.35, 1.35, 1.1, 1.2, 1.5, 1.35, 1.35, 1.1, 1.5], tam=8,
      nota="Columnas 2 a 6: objetivo pre-especificado `y2` (57,0 % de positivos en la prueba). Columnas 7 a 10: objetivo sin traslape `y1` (54,1 %). FP/FN: falsos positivos y falsos negativos. Umbral de decisión elegido con la validación de 2022.")
P("**Con el objetivo pre-especificado, los modelos no superan a la persistencia en las decisiones.** Los cuatro tienen un AUC de 0,96 frente a 0,91, pero esa ventaja es en parte aritmética: la persistencia solo emite 0 o 1 y empata muchas parejas. En F1 (0,88 a 0,90 frente a 0,92) y exactitud (0,85 a 0,89 frente a 0,91) no la superan, y en Brier (0,071 a 0,078 frente a 0,088) la mejora no se distingue de cero con el intervalo de 95 %. Entre los cuatro modelos no hay diferencias distinguibles (boosting frente a regresión logística: ΔBrier −0,004, intervalo −0,013 a 0,007). **Con el objetivo sin traslape, en cambio, la persistencia es débil** (AUC 0,79; F1 0,80) y los modelos la superan con claridad en probabilidades: Brier de 0,13 a 0,16 frente a 0,21 y AUC de 0,90 a 0,91, con intervalos que excluyen el cero; en F1 igualan (0,80), ganando exhaustividad (0,93 a 0,95) a costa de precisión (0,69 a 0,71). El aporte del aprendizaje automático es, entonces, **mejores probabilidades y un mejor orden de los cantones**, no mejores decisiones sí/no cuando el objetivo incluye el año actual.", alinear=J)
fig("f06_clasificacion.png", 16.0, "Figura 3. Curvas ROC, calibración y matriz de confusión del mejor modelo según la validación, objetivo `y2`, prueba 2023-2024.")
P("Dos cautelas: en 2023-2024 el 57 % de los cantones está en régimen alto, frente al 23 % del entrenamiento y al 52 % de 2022, de modo que el entorno cambió; y con dos años de prueba los intervalos son amplios. La sensibilidad al umbral del régimen (5 a 20 por 100.000) no cambia la conclusión: el modelo supera a la persistencia en Brier con los seis umbrales. Ponderar las clases no mejora el AUC y empeora el Brier de la regresión logística (de 0,078 a 0,116).", alinear=J)
H2("5.2 ¿Aporta la información de los vecinos?")
ab = {(d["modelo"], d["comparación"]): d for d in R["ablacion"]["dif"]}
def fa(m, c):
    d = ab[(m, c)]
    return [("Regresión logística" if m == "logit" else "Boosting"), c, n(float(d["ΔBrier"]), 4), ic_fmt(d["IC ΔBrier"])]
tabla("Tabla 3. Ablación de la información: ΔBrier (negativo = mejora), origen móvil 2018-2024", ["Modelo", "Comparación", "ΔBrier", "IC 95 %"],
      [fa("boost", "B frente a A"), fa("boost", "C frente a B"), fa("logit", "B frente a A"), fa("logit", "C frente a B")], anchos=[4, 4, 3, 5], tam=8.5,
      nota="A: historia propia; B: A más el nivel nacional; C: B más la información de los vecinos.")
P("El nivel nacional mejora al boosting (ΔBrier de −0,006, intervalo de −0,010 a −0,003), pero **añadir los vecinos no mejora a ninguno de los dos modelos**: −0,0003 con boosting (intervalo de −0,004 a 0,003; mejora en 2 de 7 años) y +0,001 con la regresión logística. La importancia por permutación muestra que el modelo con vecinos *depende* de esa información (su grupo sube el Brier en 0,02 al permutarlo, frente a 0,27 de la historia propia), pero la ablación muestra que es *redundante*. Con estos datos, conocer la violencia de los vecinos no mejora la predicción más allá de la historia del cantón y del nivel nacional. Eso es lo que se esperaría si el agrupamiento espacial proviene de un choque común o de una persistencia compartida, pero también es compatible con un contagio ya reflejado en la historia del propio cantón: no demuestra que el contagio no exista.", alinear=J)
H2("5.3 Regresión de la tasa del año siguiente")
rc = {d["modelo"]: d for d in R["regresion"]["con el nivel nacional"]}; rs = {d["modelo"]: d for d in R["regresion"]["sin el nivel nacional"]}
nr = {"Persistencia (tasa de t)": "Persistencia", "Media móvil de 3 años": "Media móvil 3 años", "Mínimos cuadrados (OLS)": "OLS", "Ridge": "Ridge", "Lasso": "Lasso", "Bosque aleatorio": "Bosque aleatorio", "Boosting de gradiente": "Boosting"}
tabla("Tabla 4. Regresión del log(1 + tasa) del año siguiente, prueba 2023-2024", ["Modelo", "RMSE con nivel nacional", "R² con", "RMSE sin nivel nacional", "R² sin", "MAE en tasa (sin)"],
      [[v, n(rc[k]["RMSE"], 2), n(rc[k]["R²"], 2), n(rs[k]["RMSE"], 2), n(rs[k]["R²"], 2), n(rs[k]["MAE en tasa (por 100.000)"], 1)] for k, v in nr.items()],
      anchos=[3.6, 2.6, 1.8, 2.8, 1.8, 2.6], tam=8.5, nota="MAE en tasa: error medio absoluto en puntos por 100.000. Las dos especificaciones se reportan porque la ausencia del nivel nacional se observó con la prueba a la vista; la validación la favorece para OLS y Ridge, no para Lasso ni los árboles.")
P("Con las tasas en logaritmo, un modelo lineal **sin el nivel nacional** (R² de 0,62) iguala o supera a los árboles (0,59) y a la media móvil (0,58), y claramente a la persistencia (0,45). Incluir el nivel nacional empeora a los lineales porque en 2023-2024 sale del rango de entrenamiento (46,2 y 39,3 por 100.000 frente a un máximo de 27,6): un modelo lineal extrapola ese efecto y un árbol lo trata como una constante. Con las tasas en niveles, en cambio, los lineales fallan por completo, un error de especificación y no del método. Ningún modelo mejora el error medio en tasa de la persistencia (17,1 por 100.000), que pesa más a los cantones muy violentos.", alinear=J)
H2("5.4 Puntos calientes")
ag = R["agrupamiento"]
nm = ["DBSCAN", "HDBSCAN", "K-means", "Mezcla gaussiana", "Ward (muestra 5.000)"]
tabla(f"Tabla 5. Agrupamiento de las {mil(R['n_ubicaciones_2025'])} ubicaciones distintas de 2025", ["Método", "Grupos", "Ruido %", "Silueta", "Davies-Bouldin", "Calinski-Harabasz", "Estabilidad (ARI)"],
      [[nm[i], int(d["grupos"]), n(d["ruido %"], 0), n(d["silueta"], 2), n(d["Davies-Bouldin"], 2), mil(d["Calinski-Harabasz"]), n(d["estabilidad (ARI)"], 2)] for i, d in enumerate(ag)],
      anchos=[3.4, 1.6, 1.7, 1.7, 2.6, 2.9, 2.6], tam=8.5, nota="Métricas internas calculadas solo sobre los puntos asignados a un grupo; K-means, mezcla gaussiana y Ward asignan todos los puntos, por lo que no son estrictamente comparables con DBSCAN y HDBSCAN. DBSCAN: ε = 1,2 km y 10 puntos; HDBSCAN: grupo mínimo 15 y 10 puntos; K-means, mezcla y Ward: 12 grupos.")
P("DBSCAN obtiene la mejor silueta (0,70), el mejor Davies-Bouldin (0,20) y una estabilidad alta (0,96), pero deja el 38 % de las ubicaciones como ruido. K-means tiene métricas altas, pero reparte todo el país en 12 regiones y no identifica puntos calientes. La mezcla gaussiana es la peor (silueta de 0,38). Como las métricas internas no dicen si las zonas sirven, se ajustó cada método con las ubicaciones de 2024 y se midió qué parte de los homicidios de 2025 cae dentro, frente a las celdas de 0,5 km más densas de 2024 con igual área. Las zonas de DBSCAN (unos 354 km²) contienen el 48,6 % de los homicidios de 2025, frente al 43,6 % de la referencia: una ventaja de **5,0 puntos porcentuales** (intervalo de 4,4 a 5,8). HDBSCAN ocupa más área (604 km²) y su ventaja es de 2,4 puntos. La ventaja existe, pero es modesta: cerca del 90 % de lo que capturan las zonas lo capturaría también una lista de las celdas más densas del año anterior.", alinear=J)
fig("f07_agrupamientos.png", 16.0, "Figura 4. Ubicaciones de los homicidios de 2025 agrupadas por DBSCAN, HDBSCAN y K-means (gris: ruido).")

# ------------------------------------------------------------------ 6
H1("6. Interpretabilidad")
P("Para el mejor modelo según la validación (boosting, objetivo `y2`), la variable decisiva es la tasa del año *t*: permutarla sube el Brier en 0,21. La historia propia como grupo sube el Brier en 0,27 y los vecinos en 0,02. El nivel nacional aparece con importancia exactamente cero por una razón técnica: en 2023-2024 queda por encima de todo lo visto en el entrenamiento y un árbol trata esos valores igual; no significa que no importe. En la regresión logística casi todos los coeficientes son positivos (régimen actual, tasa, cambio reciente, región Costa, vecinos), con razones de momios de 1,1 a 1,7 por desviación estándar. Un árbol de tres niveles, legible, alcanza un AUC de 0,95 frente a 0,96 del mejor modelo: tasa por encima de unas 10 por 100.000 con media de tres años también alta implica régimen alto; por debajo de 6,5, régimen bajo; en el tramo intermedio decide la tasa de los vecinos. **Estos resultados son asociación y predicción, no causalidad:** que la tasa reciente y el tamaño del cantón predigan el régimen no los convierte en palancas de política, y nada en el análisis identifica efectos causales.", alinear=J)

# ------------------------------------------------------------------ 7
H1("7. Aplicación de inteligencia artificial generativa")
ia = R["ia"]
P("**Problema.** El campo `lugar` del registro tiene más de cien descripciones, con frecuencias muy desiguales: «vía pública» reúne el 61 % de los casos y decenas de descripciones tienen menos de 20. Interesa saber si el hecho ocurre en una vivienda, en la calle, en un comercio, en un vehículo, en una institución o en un espacio natural; la etiqueta pública o privada del registro es poco informativa y a veces contradictoria (16 hechos en vivienda marcados como públicos y 172 en vía pública u otros espacios urbanos marcados como privados).", alinear=J)
P(f"**Herramienta y procedimiento.** Claude (Anthropic), modelo `claude-sonnet-5-5`, mediante Claude Code, el 15 de diciembre de 2026. Se le entregó la lista de valores distintos con su frecuencia y se le pidió asignar cada uno a una de siete categorías, con un nivel de confianza y una nota para los casos dudosos. El prompt, el resultado y su corrección están en `datos/`. Se usó una sola vez y el resultado se guarda como archivo, de modo que el cuaderno no llama a ninguna API y es reproducible sin credenciales. **Verificación.** (1) Cobertura: el 100 % de los eventos tiene categoría. (2) Concordancia con una regla de palabras clave: 96 % de los valores y kappa de Cohen de {n(ia['kappa'],2)} ({n(ia['kappa_ponderado'],2)} ponderado por frecuencia); hay {ia['desacuerdos']} desacuerdos. (3) Revisión manual de los desacuerdos y de los 21 valores de baja confianza. **Resultado de la revisión.** En los desacuerdos no hubo error de la IA: dos eran errores de la regla (por las palabras «vehículo» y «casa») y dos, casos ambiguos. Pero la comparación de los valores dudosos con el área del hecho encontró **un error de la IA**: «terreno baldío» (1.091 hechos) había sido asignado a espacio natural o rural, y el 49 % de esos hechos ocurre en área urbana frente al 31 % de esa categoría; se separó en una categoría propia.", alinear=J)
P("**Limitaciones.** Es un campo categórico corto y no texto libre, de modo que la IA aporta poco frente a una tabla hecha a mano: sirve para agilizar la tarea y señalar valores dudosos. La clasificación se generó una vez, sin medir su variabilidad. La regla de contraste la escribió el mismo asistente, por lo que sus errores pueden estar correlacionados con los del mapa: la concordancia es una comprobación de consistencia, no una validación independiente. Claude Code se usó, además, como asistente para escribir y revisar código; la responsabilidad de verificar los resultados es del autor, y todas las cifras de este informe salen de la ejecución del cuaderno.", alinear=J)

# ------------------------------------------------------------------ 8
H1("8. Herramienta interactiva")
P("Los resultados se comunican con un observatorio web propio (Angular, FastAPI y PostgreSQL) que acompaña a esta investigación. Incluye el mapa de puntos con filtros por periodo, territorio, arma, horario y motivo; una exploración con series, rankings, patrón horario y calidad de los datos; los puntos calientes con DBSCAN, estimación de densidad (KDE) y Getis-Ord, con sus métricas y la comparación entre métodos; la alerta de régimen alto por cantón con matriz de confusión; y los resultados de un estudio causal de toques de queda que se presenta aparte, como evidencia exploratoria. El observatorio depende de una base de datos local, por lo que se entrega con instrucciones y capturas (carpeta `observatorio/`); el cuaderno no depende de él.", alinear=J)

# ------------------------------------------------------------------ 9
H1("9. Discusión y conclusiones")
P("**Respuesta a la pregunta de investigación.** (1) Anticipar el régimen alto es posible, pero una regla de persistencia ya hace casi todo: con el objetivo pre-especificado los modelos alcanzan un AUC de 0,96 y un F1 de 0,88 a 0,90, frente a un F1 de 0,92 de la persistencia; con un objetivo sin traslape sí mejoran claramente las probabilidades (Brier de 0,13 a 0,16 frente a 0,21) pero igualan su F1. (2) La información de los vecinos no mejora la predicción más allá de la historia del cantón y del nivel nacional. (3) Para la tasa del año siguiente, un modelo lineal en logaritmos (R² de 0,62) iguala o supera a los árboles. (4) Los puntos calientes son estables y modestamente útiles: las zonas de DBSCAN de 2024 contienen el 49 % de los homicidios de 2025, cinco puntos más que una referencia de igual área.", alinear=J)
P("**Interpretación y contraste con la literatura.** La violencia homicida de un cantón es muy persistente: lo mejor que se sabe sobre el año siguiente es lo que ocurrió este año. La concentración es alta y el agrupamiento espacial existe y creció, en línea con la dependencia espacial que Guevara Rosero et al. (2026) documentan hasta 2021, pero no agrega capacidad predictiva, lo que es coherente con un choque común o una persistencia compartida y **no distingue** un contagio secuencial; para eso se necesitaría un diseño como el que Cohen y Tita (1999) describen, que este trabajo no tiene. Que los puntos calientes anticipan una parte de los hechos futuros coincide con Chainey et al. (2008), aunque aquí la ventaja sobre una referencia de igual área es de cinco puntos.", alinear=J)
P("**Implicaciones para la toma de decisiones.** Un sistema de alerta puede basarse en reglas simples y transparentes (la tasa reciente y su media de tres años) con poca pérdida de exactitud, lo que facilita auditarlo. Los modelos complejos se justifican por entregar probabilidades y un orden de prioridad mejores, no por decidir mejor «alto o bajo». Los puntos calientes de un año son una referencia razonable para el siguiente, con la salvedad de que más de la mitad de los hechos cae fuera de ellos. Nada de esto sirve para evaluar políticas: no hay identificación causal.", alinear=J)
P("**Limitaciones.** Solo hay dos años de prueba y un cambio fuerte de entorno; el umbral de 10 por 100.000 es una convención; el objetivo pre-especificado incluye el año actual y favorece a la persistencia; el nivel nacional queda fuera del rango de entrenamiento; el panel y los eventos difieren en 2025 para dos cantones sin explicación verificada; el criterio del motivo cambió en 2020; las coordenadas están redondeadas y 3,4 % de los hechos carece de coordenada válida; no se pudo probar XGBoost ni SHAP por no estar instalados en el entorno de ejecución, y se usó un boosting de `scikit-learn` con importancia por permutación; la clasificación con IA se hizo una sola vez. Todo es asociación y predicción.", alinear=J)
P("**Sesgos, riesgos éticos y representatividad.** El registro describe muertes de personas y puede contener errores de clasificación y un subregistro que no se puede medir. Clasificar a un cantón como «de régimen alto» tiene un riesgo de estigmatización territorial y puede orientar recursos en un círculo, porque más atención genera más registro. Los cantones pequeños tienen tasas inestables. El extracto publicado carece de identificadores, de fechas exactas y de coordenadas precisas para reducir el riesgo de reidentificar a las víctimas, y no debe combinarse con otras fuentes con ese fin. Cualquier uso operativo de las alertas debería tener revisión humana.", alinear=J)
P("**Líneas futuras.** Más años de prueba con evaluación por origen móvil trimestral; modelos de conteo por cantón y trimestre; variables socioeconómicas y de economía criminal (puertos, fronteras, minería); un diseño que ordene los eventos en el tiempo para distinguir contagio de choque común, por ejemplo con choques exógenos conocidos; XGBoost y SHAP donde estén disponibles; y un análisis de decisión que ponga costos a los falsos positivos y negativos.", alinear=J)

# ------------------------------------------------------------------ Referencias
H1("Referencias")
REFS = [
"Anselin, L. (1995). Local indicators of spatial association—LISA. *Geographical Analysis, 27*(2), 93-115. https://doi.org/10.1111/j.1538-4632.1995.tb00338.x",
"Baller, R. D., Anselin, L., Messner, S. F., Deane, G. y Hawkins, D. F. (2001). Structural covariates of U.S. county homicide rates: Incorporating spatial effects. *Criminology, 39*(3), 561-590. https://doi.org/10.1111/j.1745-9125.2001.tb00933.x",
"Botero, F. (2024). *Organized crime declares war: The road to chaos in Ecuador*. Global Initiative Against Transnational Organized Crime.",
"Breiman, L. (2001). Random forests. *Machine Learning, 45*(1), 5-32.",
"Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review, 78*(1), 1-3.",
"Campello, R. J. G. B., Moulavi, D. y Sander, J. (2013). Density-based clustering based on hierarchical density estimates. En J. Pei et al. (Eds.), *Advances in Knowledge Discovery and Data Mining* (pp. 160-172). Springer.",
"Chainey, S., Tompson, L. y Uhlig, S. (2008). The utility of hotspot mapping for predicting spatial patterns of crime. *Security Journal, 21*(1-2), 4-28.",
"Cohen, J. y Tita, G. (1999). Diffusion in homicide: Exploring a general method for detecting spatial diffusion processes. *Journal of Quantitative Criminology, 15*(4), 451-493. https://doi.org/10.1023/A:1007596225550",
"Comité Nacional de Límites Internos (CONALI). (2022). *Límite cantonal de Ecuador* [Datos geoespaciales].",
"Ester, M., Kriegel, H.-P., Sander, J. y Xu, X. (1996). A density-based algorithm for discovering clusters in large spatial databases with noise. En *Proceedings of the Second International Conference on Knowledge Discovery and Data Mining* (pp. 226-231). AAAI Press.",
"Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. *The Annals of Statistics, 29*(5), 1189-1232.",
"Guevara Rosero, C., Flores, M., Llumiquinga, M. y Tulcán, M. (2026). Spatial patterns of crime in Ecuador: Analyzing the impact of judicial systems and geographic elements. *Investigaciones Regionales - Journal of Regional Research, 64*(1), 149-173. https://doi.org/10.38191/iirr-jorr.25.001",
"Instituto Nacional de Estadística y Censos (INEC). *Proyecciones de población por cantón* [Datos].",
"Kaufman, S., Rosset, S., Perlich, C. y Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. *ACM Transactions on Knowledge Discovery from Data, 6*(4), Artículo 15.",
"Ministerio del Interior de Ecuador. *Bases de datos abiertas de homicidios intencionales, 2014-2026* [Datos].",
"Messner, S. F., Anselin, L., Baller, R. D., Hawkins, D. F., Deane, G. y Tolnay, S. E. (1999). The spatial patterning of county homicide rates: An application of exploratory spatial data analysis. *Journal of Quantitative Criminology, 15*(4), 423-450. https://doi.org/10.1023/A:1007544208712",
"Mohler, G. O., Short, M. B., Brantingham, P. J., Schoenberg, F. P. y Tita, G. E. (2011). Self-exciting point process modeling of crime. *Journal of the American Statistical Association, 106*(493), 100-108. https://doi.org/10.1198/jasa.2011.ap09546",
"Moran, P. A. P. (1950). Notes on continuous stochastic phenomena. *Biometrika, 37*(1-2), 17-23. https://doi.org/10.1093/biomet/37.1-2.17",
"Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., … Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research, 12*, 2825-2830.",
"Rousseeuw, P. J. (1987). Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. *Journal of Computational and Applied Mathematics, 20*, 53-65.",
"Sherman, L. W., Gartin, P. R. y Buerger, M. E. (1989). Hot spots of predatory crime: Routine activities and the criminology of place. *Criminology, 27*(1), 27-56. https://doi.org/10.1111/j.1745-9125.1989.tb00862.x",
"Weisburd, D. (2015). The law of crime concentration and the criminology of place. *Criminology, 53*(2), 133-157. https://doi.org/10.1111/1745-9125.12070",
]
for r in REFS:
    p = P(r, tam=9, despues=2); p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)

H1("Anexo. Reproducibilidad")
P("El cuaderno `trabajo_final.ipynb` reproduce todas las cifras, tablas y figuras de este informe desde una sesión limpia en Google Colab o en un entorno local, con semilla 2026 y sin credenciales; el `README.md` detalla los pasos. Las versiones de las librerías con que se ejecutó son: Python 3.14.3, numpy 2.4.2, pandas 3.0.1, scipy 1.17.1, scikit-learn 1.9.0, matplotlib 3.10.9 y psutil 7.2.2. Las cifras del texto provienen de `salidas/resumen.json`, que el cuaderno genera al terminar.", tam=9.5, alinear=J)

doc.core_properties.author = "Matheo Morales Gualotuña"; doc.core_properties.title = "Predictibilidad del régimen alto de homicidios y puntos calientes en los cantones de Ecuador"
doc.save(RAIZ + "informe/informe_investigacion.docx")
txt = "\n".join(p.text for p in doc.paragraphs)
print("palabras (párrafos):", len(txt.split()))
for pat in ("rúbrica", "guía", "curso", "docente", "adaptación", "entregable", "profesor", "FLACSO"):
    if re.search(pat, txt, re.I): print("CONTIENE:", pat)
