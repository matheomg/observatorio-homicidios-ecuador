CELDAS = []
def M(t): CELDAS.append(("md", t.strip("\n")))
def C(t): CELDAS.append(("code", t.strip("\n")))

M(r'''
# Predictibilidad del régimen alto de homicidios y puntos calientes en los cantones de Ecuador, 2014-2026

**Autor:** Matheo Morales Gualotuña · **Fecha de ejecución del cuaderno:** se imprime en la sección 1.1

Este cuaderno reproduce de principio a fin el análisis: datos y calidad, exploración, ingeniería de características, modelos supervisados y no supervisados, interpretabilidad y una aplicación de inteligencia artificial generativa. Se ejecuta en orden, desde una sesión limpia, en Google Colab o en un entorno local de Python 3.10 o superior (se usa scikit-learn; Pedregosa et al., 2011). No necesita bases de datos ni credenciales: todo lo que lee está en la carpeta `datos/`.

## 0. Planteamiento

**Contexto.** La tasa nacional de homicidios intencionales de Ecuador pasó de 6,9 a 46,2 por 100.000 habitantes entre 2019 y 2023. El aumento fue muy desigual entre cantones: unos superan las 100 muertes por 100.000 y otros casi no registran casos. Un estudio exploratorio previo del mismo autor mostró que la violencia está agrupada entre cantones vecinos, pero que los datos no permiten separar un *contagio secuencial* (un cantón contagia a otro después) de un *choque común* (varios cantones son golpeados a la vez por una causa compartida); la dirección temporal de la asociación es simétrica (0,204 con los vecinos del año anterior frente a 0,206 con los del año siguiente). Distinguirlos es el tema de la literatura de difusión del homicidio (Cohen y Tita, 1999) y sigue sin resolverse aquí.

**Pregunta de investigación.** ¿Qué tan bien puede anticiparse qué cantones estarán en régimen alto de homicidios, y la información de los cantones vecinos mejora esa anticipación más allá de la propia historia del cantón y del nivel nacional?

**Objetivo general.** Evaluar con rigor la capacidad predictiva de modelos de aprendizaje automático sobre el régimen de violencia cantonal y describir, con métodos no supervisados validados, dónde se concentran los homicidios.

**Objetivos específicos.**
1. Documentar las fuentes, la calidad de los datos y el costo computacional del procesamiento.
2. Caracterizar la heterogeneidad territorial y temporal con estadística descriptiva, univariante, bivariante y multivariante.
3. Comparar, en condiciones equivalentes y con partición temporal, una línea base y cuatro modelos supervisados (regresión logística, vecinos más cercanos, bosque aleatorio, boosting), y medir cuánto aporta la información espacial.
4. Identificar puntos calientes con cinco métodos de agrupamiento y evaluarlos con métricas internas, estabilidad y persistencia en el tiempo.
5. Interpretar los modelos y distinguir asociación, predicción y causalidad.
6. Documentar una aplicación de inteligencia artificial generativa y su verificación.

**Contribución esperada.** (i) Una medida honesta de cuánto agregan los modelos complejos frente a reglas de persistencia, con intervalos; (ii) una prueba de si la información de los vecinos aporta predicción adicional, que acota —sin resolver— la pregunta del contagio; (iii) un procedimiento reproducible de puntos calientes con validación.

**Revisión breve de literatura.** La difusión espacial del homicidio se estudia desde Cohen y Tita (1999). La asociación espacial local se mide con los indicadores de Anselin (1995). Para Ecuador, Guevara Rosero et al. (2026) analizan el agrupamiento espacial del crimen con indicadores locales y un modelo de rezago espacial de panel hasta 2021, antes del salto de 2022-2025 que cubre este trabajo. Sobre el uso de mapas de puntos calientes para anticipar el delito, Chainey, Tompson y Uhlig (2008) muestran que las zonas del pasado capturan una parte importante de los hechos futuros. En agrupamiento por densidad se siguen Ester et al. (1996) y Campello et al. (2013).

**Por qué aprendizaje automático y por qué no herramientas distribuidas.** Los registros son 46.135 homicidios con coordenadas y 2.652 filas cantón-año: el volumen cabe en memoria y no exige Spark. Se usa `pandas` y se mide el costo (sección 1.4), incluido un experimento de escalamiento; el aprendizaje automático se justifica porque el régimen depende de interacciones no lineales entre historia propia, tamaño y entorno que un modelo lineal puede no captar, y esa es precisamente una hipótesis que se contrasta.
''')

M(r'''
## 1. Fuentes de información e ingeniería de datos

### 1.1 Entorno, versiones y semillas
''')

C(r'''
import os, sys, time, platform, warnings, json, tracemalloc, unicodedata, re, datetime
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd
import psutil, scipy, sklearn, matplotlib
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
SEMILLA = 2026                      # una sola semilla para todo el cuaderno
np.random.seed(SEMILLA)
RNG = np.random.default_rng(SEMILLA)

plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "font.size": 10, "axes.titlesize": 11})

def localizar_datos():
    """Busca la carpeta `datos/` en las ubicaciones habituales (local, Colab, Google Drive)."""
    for c in (Path("datos"), Path("/content/datos"), Path("/content/trabajo_final/datos"),
              Path("/content/drive/MyDrive/trabajo_final/datos")):
        if (c / "eventos_homicidios.csv.gz").exists():
            return c
    raise FileNotFoundError("No se encuentra la carpeta `datos/`. En Colab, suba `datos/` a /content o monte Drive "
                            "(ver README.md).")

DATOS = localizar_datos()
FIG, SAL = Path("figuras"), Path("salidas")
FIG.mkdir(exist_ok=True); SAL.mkdir(exist_ok=True)
RESUMEN = {}                        # cifras que el informe consume (se guarda al final)

print("Ejecución:", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "| semilla:", SEMILLA)
print("Python", platform.python_version(), "|", platform.system(), platform.release(), "| CPU lógicas:", os.cpu_count(),
      "| RAM total GB:", round(psutil.virtual_memory().total / 1e9, 1))
for nombre, mod in [("numpy", np), ("pandas", pd), ("scipy", scipy), ("scikit-learn", sklearn), ("matplotlib", matplotlib), ("psutil", psutil)]:
    print(f"  {nombre:13s} {mod.__version__}")
''')

M(r'''
### 1.2 Medición de tiempo y memoria

La función `medir` registra, para cada operación importante, el tiempo (segundos), el pico de memoria asignada por Python (`tracemalloc`) y la memoria residente del proceso (`psutil`). El registro completo se muestra en la sección 8.
''')

C(r'''
REGISTRO = []

@contextmanager
def medir(operacion):
    """Registra tiempo y memoria de un bloque: `with medir("nombre"): ...`"""
    proc = psutil.Process()
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        yield
    finally:
        seg = time.perf_counter() - t0
        _, pico = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        REGISTRO.append({"operación": operacion, "segundos": round(seg, 2),
                         "pico_python_MB": round(pico / 1e6, 1), "memoria_proceso_MB": round(proc.memory_info().rss / 1e6)})
''')

M(r'''
### 1.3 Fuentes, unidad de análisis y cobertura

| Fuente | Contenido | Unidad | Cobertura |
|---|---|---|---|
| `eventos_homicidios.csv.gz` | Registro de homicidios intencionales del Ministerio del Interior (extracto sin identificadores personales; mes y no fecha exacta; coordenadas redondeadas a 0,001°, unos 110 m) | Un homicidio | Enero 2014 a septiembre 2026; 46.135 filas |
| `homicidios_panel_extendido_2014_2026.csv` | Homicidios por cantón y año y población (proyecciones cantonales del INEC) | Cantón-año | 2014-2025; 221 cantones |
| `vecindad_contigua_aristas.csv` | Pares de cantones que comparten frontera (límites cantonales CONALI, 2022) | Arista | 594 aristas |
| `cantones_ecuador.geojson` | Geometría simplificada de los cantones | Cantón | 2022 |
| `ia_clasificacion_lugar.csv` | Categoría del lugar del hecho asignada con IA generativa (sección 7) | Valor del campo `lugar` | 104 valores |

**ETL.** *Extracción:* los datos originales provienen de una base PostgreSQL local construida a partir de las bases de datos abiertas del Ministerio del Interior; el extracto de `datos/` se obtuvo con una consulta de lectura y se anonimizó (se eliminó la fecha exacta y el identificador, y se redondearon las coordenadas). *Transformación:* normalización de texto, indicadores de calidad (hora por defecto, hora redondeada, coordenada repetida, fila duplicada), agrupación del motivo en seis grupos. *Carga:* este cuaderno lee los archivos y construye el panel analítico.

El diccionario de variables está en `diccionario_variables.csv` y se muestra en la sección 1.5.
''')

C(r'''
def cargar_eventos(ruta):
    """Lee el extracto de eventos y fija tipos."""
    e = pd.read_csv(ruta, dtype={"canton_id": str, "provincia_id": str, "codigo_subcircuito": str}, low_memory=False)
    e["mes"] = pd.to_datetime(e["mes"])
    e["noche"] = e["noche_23_05"].astype(str).map({"True": 1.0, "False": 0.0})
    return e

def cargar_panel(ruta):
    p = pd.read_csv(ruta, dtype={"canton_id": str}, encoding="utf-8-sig")
    return p.sort_values(["canton_id", "anio"]).reset_index(drop=True)

def cargar_aristas(ruta):
    a = pd.read_csv(ruta, dtype=str)
    a.columns = [c.strip() for c in a.columns]
    return a

with medir("Carga de eventos, panel y vecindad"):
    eventos = cargar_eventos(DATOS / "eventos_homicidios.csv.gz")
    panel = cargar_panel(DATOS / "homicidios_panel_extendido_2014_2026.csv")
    aristas = cargar_aristas(DATOS / "vecindad_contigua_aristas.csv")

print(f"Eventos: {eventos.shape[0]:,} filas x {eventos.shape[1]} columnas | {eventos.mes.min():%Y-%m} a {eventos.mes.max():%Y-%m} | "
      f"{eventos.canton_id.nunique()} cantones | memoria {eventos.memory_usage(deep=True).sum()/1e6:.1f} MB")
print(f"Panel:   {panel.shape[0]:,} filas | {panel.canton_id.nunique()} cantones | años {panel.anio.min()}-{panel.anio.max()} | "
      f"{int(panel.hom_total.sum()):,} homicidios")
print(f"Aristas: {len(aristas)}")
RESUMEN["n_eventos"] = int(len(eventos)); RESUMEN["n_cantones_panel"] = int(panel.canton_id.nunique())
eventos.head(3).T
''')

M(r'''
### 1.4 Calidad de los datos y conciliación entre fuentes
''')

C(r'''
def tabla_calidad(e):
    """Indicadores de calidad del registro de eventos."""
    def f(nombre, mask, nota=""):
        return {"indicador": nombre, "n": int(mask.sum()), "%": round(100 * mask.mean(), 2), "nota": nota}
    return pd.DataFrame([
        f("Filas marcadas como duplicadas", e.fila_duplicada, "se conservan: el panel oficial también las cuenta"),
        f("Hora 00:00 asignada por defecto", e.hora_defecto_0000, "no es una hora real; se excluye del análisis por hora"),
        f("Hora redondeada a múltiplo de 5 min", e.hora_multiplo5, "el reloj del registro es impreciso"),
        f("Sin coordenada válida", ~e.coord_valida, "no entran en los mapas ni en el agrupamiento"),
        f("Coordenada repetida en el mismo año", e.coord_repetida, "se cuenta una vez por ubicación en el agrupamiento"),
        f("Edad ausente", e.edad_anios.isna(), "no se usa en los modelos"),
        f("Sexo no determinado", e.sexo.eq("NO DETERMINADO")),
        f("Motivo sin grupo asignable", e.grupo_motivo.isin(["SIN_GRUPO", "SIN_DATO"]), "el criterio de motivo cambió en enero de 2020"),
        f("Área del hecho ausente", e.area_hecho.isna()),
    ])

calidad = tabla_calidad(eventos)
display(calidad)
calidad.to_csv(SAL / "calidad_datos.csv", index=False)
RESUMEN["calidad"] = calidad.set_index("indicador")["%"].to_dict()

def conciliar(e, p):
    """Compara los homicidios por cantón-año del panel con el recuento de eventos (2014-2025)."""
    c = e.groupby(["canton_id", "anio"]).size().rename("n_eventos").reset_index()
    m = p.merge(c, on=["canton_id", "anio"], how="left").fillna({"n_eventos": 0})
    m["dif"] = m.n_eventos - m.hom_total
    return m

m = conciliar(eventos, panel)
dif = m[m.dif != 0].sort_values("dif")
print(f"Cantón-año con diferencia entre panel y eventos: {len(dif)} de {len(m)}; "
      f"diferencia absoluta total {int(m.dif.abs().sum())} de {int(m.hom_total.sum())} homicidios ({100*m.dif.abs().sum()/m.hom_total.sum():.2f} %)")
display(dif[["canton_id", "canton", "anio", "hom_total", "n_eventos", "dif"]])
print("Cantones del panel sin eventos:", sorted(set(panel.canton_id) - set(eventos.canton_id)))
''')

M(r'''
**Lectura.** La conciliación es casi exacta: de 2.652 cantón-año, solo difieren unos pocos, y dos de ellos concentran casi toda la diferencia en 2025 (Machala con 36 homicidios más en los eventos y La Troncal con 37 menos). Que las diferencias sean casi simétricas sugiere una asignación distinta de cantón para unos 36 hechos entre las dos fuentes, pero **no se pudo verificar** y se deja como limitación; el panel es la fuente oficial y es la que usan los modelos supervisados, mientras que los eventos se usan para el análisis por hora, arma y coordenadas. Cinco cantones del panel no tienen ningún evento georreferenciado.

### 1.5 Diccionario de variables
''')

C(r'''
diccionario = pd.read_csv("diccionario_variables.csv")
print(len(diccionario), "variables documentadas. Primeras filas:")
display(diccionario.head(12))
''')

M(r'''
### 1.6 Herramientas y escalamiento

Se usa `pandas` y `scikit-learn` porque el volumen (46 mil eventos, 2,6 mil cantón-año) cabe en memoria con holgura. Para comprobar qué ocurriría con más datos, se replica el registro de eventos 1, 10, 100 y 400 veces y se mide la agregación a cantón-año, que es la operación central del ETL. `polars` y `PySpark` no están instalados en este entorno, de modo que **no se compara contra ellos**; la medición solo muestra hasta qué tamaño `pandas` sigue siendo cómodo.
''')

C(r'''
def agregar_cantonanio(e):
    return e.groupby(["canton_id", "anio"]).agg(n=("anio", "size"), fuego=("arma_fuego", "mean"), hombres=("hombre", "mean")).reset_index()

base = eventos[["canton_id", "anio", "arma_fuego"]].assign(hombre=eventos.sexo.eq("HOMBRE"))
esc = []
for veces in (1, 10, 100, 400):
    grande = pd.concat([base] * veces, ignore_index=True)
    proc = psutil.Process(); t0 = time.perf_counter(); tracemalloc.start()
    agregar_cantonanio(grande)
    seg = time.perf_counter() - t0; _, pico = tracemalloc.get_traced_memory(); tracemalloc.stop()
    esc.append({"filas": len(grande), "segundos": round(seg, 2), "pico_python_MB": round(pico / 1e6)})
    del grande
escalamiento = pd.DataFrame(esc)
display(escalamiento)
escalamiento.to_csv(SAL / "escalamiento_pandas.csv", index=False)
RESUMEN["escalamiento"] = escalamiento.to_dict("records")
''')
