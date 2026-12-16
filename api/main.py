"""API de lectura del observatorio de homicidios (v1). Documentacion interactiva en /docs y /redoc."""
import pathlib
from contextlib import contextmanager
from datetime import date
from typing import Optional
import psycopg
from psycopg.rows import dict_row
from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel
from api.diccionario import CONJUNTOS, descripcion

raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
if (raiz / ".env").exists():
    for l in open(raiz / ".env", encoding="utf-8-sig"):
        if "=" in l:
            k, v = l.split("=", 1); env[k.strip()] = v.strip()
for _k in ("PGHOST", "PGPORT", "APP_DB", "APP_USER", "APP_PASSWORD"):   # en Docker llegan como variables de entorno
    if _k in __import__("os").environ:
        env.setdefault(_k, __import__("os").environ[_k])

DESCRIPCION = """
Datos y resultados del estudio **Violencia letal y toques de queda en Ecuador**: homicidios intencionales registrados por el Ministerio del Interior
(enero de 2014 a septiembre de 2026), semáforo cantonal, pronósticos por subcircuito con intervalos y estimaciones causales de los toques de queda.

**Cómo usarla**
- Todas las rutas son de lectura (`GET`) y devuelven JSON. Están bajo `/v1`.
- `GET /v1/conjuntos` lista los conjuntos de datos, y `GET /v1/descargas/{conjunto}.csv` los descarga completos en CSV.
- `GET /v1/diccionario` describe cada columna. Las fechas van en formato ISO y `mes` es el primer día del mes.
- Los cantones se identifican con 4 dígitos (provincia y cantón) y los subcircuitos con su código policial.

**Lo que conviene saber antes de citar una cifra**
- El total de homicidios es un indicador de violencia letal, no de crimen organizado.
- Las estimaciones causales son exploratorias o sugerentes hasta la prueba confirmatoria con el Decreto 519. Cada cifra trae el archivo y la línea de origen.
- El pronóstico sobreestima en los cambios de régimen y mejora poco el ranking frente al promedio de 12 meses.
- Los homicidios de octubre a diciembre de 2026 son una reserva sellada y no se publican.
"""
TAGS = [
    {"name": "sistema", "description": "Estado del servicio."},
    {"name": "datos", "description": "Catálogo de conjuntos, diccionario de datos y descargas en CSV."},
    {"name": "eventos", "description": "Homicidios evento por evento, con filtros y paginación."},
    {"name": "cantones", "description": "Semáforo cantonal, pronóstico trimestral y series mensuales."},
    {"name": "subcircuitos", "description": "Catálogo policial y pronósticos por subcircuito."},
    {"name": "nacional", "description": "Serie mensual del país."},
    {"name": "toques", "description": "Decretos de estado de excepción y episodios de toque de queda."},
    {"name": "causal", "description": "Estimaciones causales con su trazabilidad."},
    {"name": "metodologia", "description": "Trazabilidad (archivo de origen y SHA-256) y validación de los pronósticos."},
    {"name": "geo", "description": "Polígonos cantonales simplificados en GeoJSON."},
]
app = FastAPI(title="Observatorio de homicidios - Ecuador", version="1.0.0", description=DESCRIPCION, openapi_tags=TAGS)
# La API es de solo lectura y sin credenciales: se permite consultarla desde cualquier origen.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])
router = APIRouter(prefix="/v1")

def _conn(**kw):
    return psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"], **kw)

@contextmanager
def cur():
    c = _conn(row_factory=dict_row)
    try:
        yield c.cursor()
    finally:
        c.close()

# ------------------------------------------------------------------ modelos de respuesta
class Canton(BaseModel):
    canton_id: str; canton: str; provincia_id: str; provincia: Optional[str] = None
    poblacion_2025: Optional[float] = None; tasa_obs_12m: Optional[float] = None; tasa_obs_ult_trim: Optional[float] = None
    color_actual: Optional[str] = None; color_pronosticado: Optional[str] = None; tasa_pronosticada: Optional[float] = None
    homicidios_esperados: Optional[float] = None; prob_rojo: Optional[float] = None; alerta_ascenso: Optional[bool] = None
    puerto: Optional[bool] = None; dist_frontera_km: Optional[float] = None

class PuntoSerie(BaseModel):
    mes: date; total: int; fuego: int; noche: int; dia: int

class PuntoPronostico(BaseModel):
    origen_mes: date; mes_objetivo: date; mu_modelo: float; media_12m: float; y_obs: Optional[float] = None
    p_al_menos_1: Optional[float] = None; lo90: Optional[float] = None; hi90: Optional[float] = None

class PuntoFinal(BaseModel):
    origen_mes: date; mes_objetivo: date; mu_final: float; mu_base: float; media_12m: float; y_obs: Optional[float] = None
    p_al_menos_1_final: float; p_al_menos_1_base: float; lo90_grupos: float; hi90_grupos: float; lo90_adaptativo: float; hi90_adaptativo: float

class Subcircuito(BaseModel):
    codigo_subcircuito: str; subcircuito: Optional[str] = None; circuito: Optional[str] = None; distrito: Optional[str] = None; subzona: Optional[str] = None
    zona: Optional[str] = None; canton_id: Optional[str] = None; n_eventos: int; lon_mediana: Optional[float] = None; lat_mediana: Optional[float] = None; en_universo_modelos: bool

class Evento(BaseModel):
    id: int; fuente: Optional[str] = None; fecha: date; anio: int; mes: date; canton_id: Optional[str] = None; provincia_id: Optional[str] = None
    hora: Optional[int] = None; minuto: Optional[int] = None; hora_defecto_0000: Optional[bool] = None; hora_multiplo5: Optional[bool] = None; noche_23_05: Optional[bool] = None
    coord_cero: Optional[bool] = None; coord_valida: Optional[bool] = None; lon: Optional[float] = None; lat: Optional[float] = None; coord_repetida: Optional[bool] = None
    codigo_subcircuito: Optional[str] = None; edad_anios: Optional[int] = None; tipo_muerte: Optional[str] = None; area_hecho: Optional[str] = None
    lugar: Optional[str] = None; tipo_lugar: Optional[str] = None; arma: Optional[str] = None; tipo_arma: Optional[str] = None
    presunta_motivacion: Optional[str] = None; presun_motiva_observada: Optional[str] = None; probable_causa_motivada: Optional[str] = None
    sexo: Optional[str] = None; genero: Optional[str] = None; etnia: Optional[str] = None; estado_civil: Optional[str] = None; nacionalidad: Optional[str] = None
    discapacidad: Optional[str] = None; profesion_registro_civil: Optional[str] = None; instruccion: Optional[str] = None
    grupo_motivo: Optional[str] = None; ab: Optional[bool] = None; arma_fuego: Optional[bool] = None; n_campos_sin_dato: Optional[int] = None; fila_duplicada: Optional[bool] = None

class PaginaEventos(BaseModel):
    total: int; limite: int; desplazamiento: int; datos: list[Evento]

class Corrida(BaseModel):
    corrida_id: int; nombre: str; descripcion: Optional[str] = None; sha256: str; cargada: str

class Resumen(BaseModel):
    eventos: int; desde: date; hasta: date; cantones: int; subcircuitos_modelo: int; origenes: int; decretos: int; episodios: int; estimaciones_causales: int

class Validacion(BaseModel):
    anio: int; meses: int; celdas: int; observados: int; esperados_modelo: float; esperados_media12m: float
    sesgo_modelo_pct: Optional[float] = None; sesgo_media12m_pct: Optional[float] = None; cobertura90_todas: Optional[float] = None
    cobertura90_con_evento: Optional[float] = None; captura_top10_modelo: Optional[float] = None; captura_top10_media12m: Optional[float] = None

class ValidacionFinal(BaseModel):
    anio: int; meses: int; celdas: int; observados: int; esperados_final: float; esperados_base: float; esperados_media12m: float
    sesgo_final_pct: Optional[float] = None; sesgo_base_pct: Optional[float] = None; sesgo_media12m_pct: Optional[float] = None; brier_final: float; brier_base: float
    cobertura90_grupos_todas: Optional[float] = None; cobertura90_grupos_con_evento: Optional[float] = None
    cobertura90_adaptativo_todas: Optional[float] = None; cobertura90_adaptativo_con_evento: Optional[float] = None
    captura_top10_final: float; captura_top10_base: float; captura_top10_media12m: float

class Decreto(BaseModel):
    num_decreto: str; fecha: Optional[date] = None; fecha_original: Optional[str] = None; tipo: Optional[str] = None; decreto_relacionado: Optional[str] = None
    vigencia: Optional[str] = None; ambito: Optional[str] = None; territorio: Optional[str] = None; causal: Optional[str] = None; toque: Optional[str] = None
    dictamen: Optional[str] = None; nivel: Optional[str] = None; fuente: Optional[str] = None; notas: Optional[str] = None

class Episodio(BaseModel):
    pila: str; inicio: date; semanas_posteriores: int; horas_noche: list[int]; cantones_tratados: int; cantones_control_candidatos: int

class EpisodioCanton(BaseModel):
    canton_id: str; canton: Optional[str] = None; provincia: Optional[str] = None; rol: str

class Resultado(BaseModel):
    id: int; grupo: str; analisis: str; subanalisis: Optional[str] = None; medida: str; resultado: Optional[str] = None
    estimador: Optional[float] = None; ee: Optional[float] = None; ic95_lo: Optional[float] = None; ic95_hi: Optional[float] = None
    efecto_pct: Optional[float] = None; estatus: str; fuente_archivo: str; linea_origen: int; texto_original: str

class Criterio(BaseModel):
    id: int; analisis: str; cumple: Optional[bool] = None; texto_original: str; fuente_archivo: str; linea_origen: int

class ConjuntoInfo(BaseModel):
    conjunto: str; titulo: str; descripcion: str; filas: int; columnas: int; csv: str

class ColumnaInfo(BaseModel):
    conjunto: str; columna: str; tipo: str; descripcion: Optional[str] = None

# ------------------------------------------------------------------ sistema, catalogo, diccionario y descargas
@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/docs")

@app.get("/salud", tags=["sistema"], summary="Estado del servicio")
@router.get("/salud", tags=["sistema"], summary="Estado del servicio y ultimo mes con datos")
def salud():
    with cur() as c:
        c.execute("select max(mes) as ultimo_mes from api.v_nacional_mes"); return {"estado": "ok", "version": "1.0.0", **c.fetchone()}

def _columnas(vista):
    s, t = vista.split(".")
    with cur() as c:
        c.execute("select column_name, data_type from information_schema.columns where table_schema=%s and table_name=%s order by ordinal_position", (s, t))
        return c.fetchall()

@router.get("/conjuntos", response_model=list[ConjuntoInfo], tags=["datos"], summary="Catalogo de conjuntos de datos con su descarga en CSV")
def conjuntos():
    out = []
    for nombre, (vista, titulo, desc, _) in CONJUNTOS.items():
        with cur() as c:
            c.execute(f"select count(*) as n from {vista}"); n = c.fetchone()["n"]
        out.append({"conjunto": nombre, "titulo": titulo, "descripcion": desc, "filas": n, "columnas": len(_columnas(vista)), "csv": f"/v1/descargas/{nombre}.csv"})
    return out

@router.get("/diccionario", response_model=list[ColumnaInfo], tags=["datos"], summary="Diccionario de datos: nombre, tipo y descripcion de cada columna")
def diccionario(conjunto: Optional[str] = Query(None, description="Si se omite, devuelve todos los conjuntos")):
    if conjunto and conjunto not in CONJUNTOS: raise HTTPException(404, "conjunto inexistente; vea /v1/conjuntos")
    out = []
    for nombre, (vista, *_r) in CONJUNTOS.items():
        if conjunto and nombre != conjunto: continue
        for col in _columnas(vista):
            out.append({"conjunto": nombre, "columna": col["column_name"], "tipo": col["data_type"], "descripcion": descripcion(nombre, col["column_name"])})
    return out

@router.get("/descargas/{conjunto}.csv", tags=["datos"], summary="Descarga completa de un conjunto en CSV (UTF-8)",
            response_description="Archivo CSV con encabezado")
def descargar(conjunto: str, bom: bool = Query(False, description="Anteponer la marca BOM para que Excel reconozca el UTF-8")):
    if conjunto not in CONJUNTOS: raise HTTPException(404, "conjunto inexistente; vea /v1/conjuntos")
    vista, _t, _d, orden = CONJUNTOS[conjunto]
    def gen():
        c = _conn()
        try:
            if bom: yield b"\xef\xbb\xbf"
            with c.cursor().copy(f"copy (select * from {vista} order by {orden}) to stdout with (format csv, header true)") as cp:
                for d in cp: yield bytes(d)
        finally:
            c.close()
    return StreamingResponse(gen(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{conjunto}.csv"'})

# ------------------------------------------------------------------ eventos
@router.get("/eventos", response_model=PaginaEventos, tags=["eventos"],
            summary="Homicidios evento por evento, con filtros y paginacion (use la descarga CSV para el conjunto completo)")
def eventos(desde: Optional[date] = None, hasta: Optional[date] = None, canton_id: Optional[str] = Query(None, min_length=4, max_length=4),
            provincia_id: Optional[str] = Query(None, min_length=2, max_length=2), codigo_subcircuito: Optional[str] = None,
            arma_fuego: Optional[bool] = None, noche: Optional[bool] = Query(None, description="Verdadero: entre 23:00 y 04:59"),
            grupo_motivo: Optional[str] = Query(None, pattern="^(A|B|C|D|E|F|SIN_GRUPO)$"),
            limite: int = Query(100, ge=1, le=1000), desplazamiento: int = Query(0, ge=0)):
    w, a = "true", []
    for cond, val in (("fecha >= %s", desde), ("fecha <= %s", hasta), ("canton_id = %s", canton_id), ("provincia_id = %s", provincia_id),
                      ("codigo_subcircuito = %s", codigo_subcircuito), ("arma_fuego = %s", arma_fuego), ("noche_23_05 = %s", noche), ("grupo_motivo = %s", grupo_motivo)):
        if val is not None: w += " and " + cond; a.append(val)
    with cur() as c:
        c.execute(f"select count(*) as n from api.v_eventos where {w}", a); total = c.fetchone()["n"]
        c.execute(f"select * from api.v_eventos where {w} order by fecha, id limit %s offset %s", a + [limite, desplazamiento]); datos = c.fetchall()
    return {"total": total, "limite": limite, "desplazamiento": desplazamiento, "datos": datos}

@router.get("/puntos", tags=["eventos"], summary="Puntos de homicidios para el mapa (GeoJSON)",
            description="Devuelve los homicidios que pasan los filtros como puntos GeoJSON. Los eventos con la misma coordenada se agrupan en un solo punto con su conteo `n`. "
                        "Los eventos sin coordenada utilizable (por defecto 0|0 en el registro) no se pueden ubicar y se cuentan aparte en `sin_coordenada`.")
def puntos(desde: Optional[date] = None, hasta: Optional[date] = None, canton_id: Optional[str] = Query(None, min_length=4, max_length=4),
           provincia_id: Optional[str] = Query(None, min_length=2, max_length=2), arma_fuego: Optional[bool] = None,
           noche: Optional[bool] = Query(None, description="Verdadero: entre 23:00 y 04:59"),
           grupo_motivo: Optional[str] = Query(None, pattern="^(A|B|C|D|E|F|SIN_GRUPO)$"),
           sexo: Optional[str] = Query(None, max_length=20)):
    w, a = "true", []
    for cond, val in (("fecha >= %s", desde), ("fecha <= %s", hasta), ("canton_id = %s", canton_id), ("provincia_id = %s", provincia_id),
                      ("arma_fuego = %s", arma_fuego), ("noche_23_05 = %s", noche), ("grupo_motivo = %s", grupo_motivo), ("sexo = %s", sexo)):
        if val is not None: w += " and " + cond; a.append(val)
    with cur() as c:
        c.execute(f"select count(*) as total, count(*) filter (where coord_valida) as con_coordenada from api.v_eventos where {w}", a); r = c.fetchone()
        c.execute(f"""select round(lon::numeric, 5)::float8 as lon, round(lat::numeric, 5)::float8 as lat, count(*) as n,
                             count(*) filter (where arma_fuego) as n_fuego, count(*) filter (where noche_23_05) as n_noche,
                             min(fecha) as f_min, max(fecha) as f_max, min(canton_id) as canton_id
                      from api.v_eventos where coord_valida and {w} group by 1, 2""", a)
        filas = c.fetchall()
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [f["lon"], f["lat"]]},
              "properties": {"n": f["n"], "n_fuego": f["n_fuego"], "n_noche": f["n_noche"], "f_min": f["f_min"].isoformat(), "f_max": f["f_max"].isoformat(), "canton_id": f["canton_id"]}} for f in filas]
    return JSONResponse({"total": r["total"], "con_coordenada": r["con_coordenada"], "sin_coordenada": r["total"] - r["con_coordenada"],
                         "puntos_unicos": len(feats), "geojson": {"type": "FeatureCollection", "features": feats}})

def _validez_temporal(metodo, w, a, colapsar, p):
    """Divide el periodo filtrado por fecha (70 % / 30 % de los homicidios), ajusta con el primer tramo y mide el segundo."""
    import numpy as np
    from api import agrupamiento as ag
    with cur() as c:
        c.execute(f"select fecha, lon::float8 as lon, lat::float8 as lat from api.v_eventos where coord_valida and {w} order by fecha, id", a); f = c.fetchall()
    if len(f) < 200: return {"error": "Hay menos de 200 homicidios con coordenada para validar en el tiempo."}
    corte = f[int(len(f) * 0.7)]["fecha"]
    tr = [x for x in f if x["fecha"] < corte]; te = [x for x in f if x["fecha"] >= corte]
    if not tr or not te: return {"error": "El periodo es demasiado corto para dividirlo."}
    agg = {}
    for x in tr:
        k_ = (round(x["lon"], 5), round(x["lat"], 5)); agg[k_] = agg.get(k_, 0) + 1
    lon = np.array([k_[0] for k_ in agg]); lat = np.array([k_[1] for k_ in agg]); n = np.array(list(agg.values()))
    try:
        r = ag.validez_temporal(metodo, lon, lat, n, np.array([[x["lon"], x["lat"]] for x in te]), p)
    except ValueError as e:
        return {"error": str(e)}
    r["corte"] = corte.isoformat(); r["inicio"] = f[0]["fecha"].isoformat(); r["fin"] = f[-1]["fecha"].isoformat()
    return r

_CACHE_AGR = {}

@router.get("/agrupamiento", tags=["eventos"], summary="Agrupamiento espacial de los homicidios (DBSCAN, HDBSCAN o K-means)",
            description="Agrupa los homicidios con coordenada que pasan los filtros y devuelve los puntos con su grupo (`g`, -1 es ruido), el contorno convexo de cada grupo, "
                        "un resumen por grupo y metricas de calidad. Por defecto cada ubicacion distinta cuenta una vez (`colapsar=true`), porque muchos homicidios comparten una misma coordenada exacta "
                        "y eso, sin colapsar, crea densidad artificial. Los grupos dependen de los parametros: no son zonas oficiales.")
def agrupamiento(metodo: str = Query("dbscan", pattern="^(dbscan|hdbscan|kmeans|gi|kde)$"),
                 eps_km: float = Query(1.2, ge=0.05, le=10, description="DBSCAN (y K-means con solo_densos): distancia maxima entre vecinos, en km. Gi*: radio del vecindario. KDE: ancho del suavizado"),
                 min_muestras: int = Query(10, ge=2, le=200, description="DBSCAN y HDBSCAN: puntos minimos en el vecindario"),
                 tamano_min: int = Query(15, ge=5, le=500, description="HDBSCAN: tamano minimo de un grupo"),
                 k: int = Query(12, ge=2, le=80, description="K-means: numero de grupos"),
                 solo_densos: bool = Query(False, description="K-means: aplicarlo solo a los puntos que DBSCAN no descarta como ruido. Puede unir zonas densas lejanas en un mismo grupo."),
                 gi_z: float = Query(3.29, ge=1.0, le=5.0, description="Gi*: z minimo para marcar una celda como punto caliente (3,29 = 99,9 %)"),
                 kde_masa: float = Query(0.5, ge=0.1, le=0.95, description="KDE: proporcion de homicidios que reunen las celdas mas densas"),
                 colapsar: bool = Query(True, description="Cada ubicacion distinta cuenta una vez"),
                 estabilidad: bool = Query(False, description="Evaluacion ampliada: DBCV, estabilidad (ARI) al mover los puntos 0,1 km y al quitar el 20 % de ellos (5 repeticiones), y validez temporal (zonas del primer 70 % del periodo frente a los homicidios del 30 % final)"),
                 desde: Optional[date] = None, hasta: Optional[date] = None, canton_id: Optional[str] = Query(None, min_length=4, max_length=4),
                 provincia_id: Optional[str] = Query(None, min_length=2, max_length=2), arma_fuego: Optional[bool] = None,
                 noche: Optional[bool] = Query(None, description="Verdadero: entre 23:00 y 04:59"),
                 grupo_motivo: Optional[str] = Query(None, pattern="^(A|B|C|D|E|F|SIN_GRUPO)$")):
    clave = (metodo, eps_km, min_muestras, tamano_min, k, solo_densos, gi_z, kde_masa, colapsar, estabilidad, desde, hasta, canton_id, provincia_id, arma_fuego, noche, grupo_motivo)
    if clave in _CACHE_AGR: return JSONResponse(_CACHE_AGR[clave])
    w, a = "true", []
    for cond, val in (("fecha >= %s", desde), ("fecha <= %s", hasta), ("canton_id = %s", canton_id), ("provincia_id = %s", provincia_id),
                      ("arma_fuego = %s", arma_fuego), ("noche_23_05 = %s", noche), ("grupo_motivo = %s", grupo_motivo)):
        if val is not None: w += " and " + cond; a.append(val)
    mot = ", ".join(f"count(*) filter (where coalesce(grupo_motivo, 'SIN_GRUPO') = '{g}') as mot_{g}" for g in ("A", "B", "C", "D", "E", "F", "SIN_GRUPO"))
    cnt = f"count(*) filter (where arma_fuego) as fuego, count(*) filter (where noche_23_05) as noche, {mot}"
    with cur() as c:
        if colapsar:
            c.execute(f"select round(lon::numeric, 5)::float8 as lon, round(lat::numeric, 5)::float8 as lat, count(*) as n, {cnt} from api.v_eventos where coord_valida and {w} group by 1, 2 order by 1, 2", a)
        else:
            c.execute(f"select lon::float8 as lon, lat::float8 as lat, 1 as n, {cnt} from api.v_eventos where coord_valida and {w} group by id, lon, lat order by id", a)
        filas = c.fetchall()
    if not filas: raise HTTPException(400, "No hay homicidios con coordenada con estos filtros.")
    if not colapsar and len(filas) > 25000: raise HTTPException(400, "Sin colapsar, el limite es 25.000 eventos: reduce el periodo o activa colapsar.")
    import numpy as np
    from api import agrupamiento as ag
    lon = np.array([f["lon"] for f in filas]); lat = np.array([f["lat"] for f in filas]); n = np.array([f["n"] for f in filas])
    try:
        attrs = {c_: np.array([f[c_.lower()] for f in filas], float) for c_ in ("fuego", "noche") + tuple(f"mot_{g}" for g in ("A", "B", "C", "D", "E", "F", "SIN_GRUPO"))}
        r = ag.calcular(metodo, lon, lat, n, {"eps_km": eps_km, "min_muestras": min_muestras, "tamano_min": tamano_min, "k": k, "solo_densos": solo_densos, "z": gi_z, "masa": kde_masa}, estabilidad, attrs)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if estabilidad:
        r["validez_temporal"] = _validez_temporal(metodo, w, a, colapsar, {"eps_km": eps_km, "min_muestras": min_muestras, "tamano_min": tamano_min, "k": k, "solo_densos": solo_densos, "z": gi_z, "masa": kde_masa})
    r.update({"metodo": metodo, "colapsar": colapsar, "parametros": {"eps_km": eps_km, "min_muestras": min_muestras, "tamano_min": tamano_min, "k": k, "solo_densos": solo_densos, "gi_z": gi_z, "kde_masa": kde_masa}})
    if len(_CACHE_AGR) >= 24: _CACHE_AGR.pop(next(iter(_CACHE_AGR)))
    _CACHE_AGR[clave] = r
    return JSONResponse(r)

_CACHE_CLASIF = {}

@router.get("/exploracion", tags=["eventos"], summary="Analisis exploratorio de los homicidios con los mismos filtros del mapa",
            description="Resumen para explorar: serie mensual, cantones con mas homicidios, dia de la semana por hora, edad, motivo, arma y calidad de los datos. "
                        "El mapa de dia por hora excluye las horas registradas como 00:00 por defecto (se informan aparte).")
def exploracion(desde: Optional[date] = None, hasta: Optional[date] = None, canton_id: Optional[str] = Query(None, min_length=4, max_length=4),
                provincia_id: Optional[str] = Query(None, min_length=2, max_length=2), arma_fuego: Optional[bool] = None,
                noche: Optional[bool] = Query(None, description="Verdadero: entre 23:00 y 04:59"),
                grupo_motivo: Optional[str] = Query(None, pattern="^(A|B|C|D|E|F|SIN_GRUPO)$")):
    w, a = "true", []
    for cond, val in (("e.fecha >= %s", desde), ("e.fecha <= %s", hasta), ("e.canton_id = %s", canton_id), ("e.provincia_id = %s", provincia_id),
                      ("e.arma_fuego = %s", arma_fuego), ("e.noche_23_05 = %s", noche), ("e.grupo_motivo = %s", grupo_motivo)):
        if val is not None: w += " and " + cond; a.append(val)
    with cur() as c:
        c.execute(f"""select count(*) n, min(fecha) f0, max(fecha) f1,
                             100.0 * avg((arma_fuego)::int) fuego, 100.0 * avg((sexo = 'HOMBRE')::int) hombres, 100.0 * avg((area_hecho = 'URBANO')::int) filter (where area_hecho is not null) urbano,
                             percentile_cont(0.5) within group (order by edad_anios) edad_med,
                             count(*) filter (where hora_defecto_0000) h0, count(*) filter (where hora_multiplo5) m5, count(*) filter (where not coord_valida) sc,
                             count(*) filter (where edad_anios is null) sin_edad, count(*) filter (where sexo = 'NO DETERMINADO' or sexo is null) sin_sexo,
                             count(*) filter (where grupo_motivo = 'SIN_GRUPO' or grupo_motivo is null) sin_motivo, count(*) filter (where fila_duplicada) dup
                      from api.v_eventos e where {w}""", a); r = c.fetchone()
        if not r["n"]: raise HTTPException(400, "No hay homicidios con esos filtros.")
        c.execute(f"select to_char(date_trunc('month', fecha), 'YYYY-MM') mes, count(*) n from api.v_eventos e where {w} group by 1 order by 1", a); serie = c.fetchall()
        dias = max(1, (r["f1"] - r["f0"]).days + 1)
        c.execute(f"""select e.canton_id, v.canton, v.provincia, v.poblacion_2025 pob, count(*) n from api.v_eventos e join api.v_cantones v using (canton_id)
                      where {w} group by 1,2,3,4 order by n desc limit 10""", a)
        tops = [{"canton_id": x["canton_id"], "canton": x["canton"], "provincia": x["provincia"], "n": x["n"],
                 "tasa_anual": round(x["n"] / (dias / 365.25) / float(x["pob"]) * 1e5, 1) if x["pob"] else None} for x in c.fetchall()]
        c.execute(f"""select (extract(isodow from fecha)::int - 1) d, hora h, count(*) n from api.v_eventos e where {w} and not hora_defecto_0000 and hora is not null group by 1,2""", a)
        mat = [[0] * 24 for _ in range(7)]
        for x in c.fetchall(): mat[x["d"]][int(x["h"])] = x["n"]
        c.execute(f"""select case when edad_anios is null then 'Sin dato' when edad_anios < 15 then '<15' when edad_anios < 20 then '15–19' when edad_anios < 25 then '20–24' when edad_anios < 30 then '25–29'
                             when edad_anios < 35 then '30–34' when edad_anios < 40 then '35–39' when edad_anios < 50 then '40–49' when edad_anios < 60 then '50–59' else '60+' end g, count(*) n
                      from api.v_eventos e where {w} group by 1""", a); ed = {x["g"]: x["n"] for x in c.fetchall()}
        c.execute(f"select coalesce(grupo_motivo, 'SIN_GRUPO') g, count(*) n from api.v_eventos e where {w} group by 1 order by 1", a); mot = c.fetchall()
        c.execute(f"select coalesce(tipo_arma, 'SIN DATO') g, count(*) n from api.v_eventos e where {w} group by 1 order by 2 desc", a); ar = c.fetchall()
    orden = ["<15", "15–19", "20–24", "25–29", "30–34", "35–39", "40–49", "50–59", "60+", "Sin dato"]
    n = r["n"]; arma = [{"arma": x["g"].capitalize(), "n": x["n"]} for x in ar[:7]]
    if len(ar) > 7: arma.append({"arma": "Otras", "n": sum(x["n"] for x in ar[7:])})
    pc = lambda k: round(100.0 * r[k] / n, 1)
    return {"total": n, "desde": r["f0"].isoformat(), "hasta": r["f1"].isoformat(),
            "kpi": {"pct_fuego": round(float(r["fuego"]), 1), "pct_hombres": round(float(r["hombres"]), 1), "pct_urbano": round(float(r["urbano"]), 1) if r["urbano"] is not None else None,
                    "edad_mediana": round(float(r["edad_med"]), 0) if r["edad_med"] is not None else None},
            "serie": serie, "cantones": tops, "dia_hora": {"matriz": mat, "excluidos": r["h0"]},
            "edad": [{"grupo": g, "n": ed.get(g, 0)} for g in orden], "motivo": [{"grupo": x["g"], "n": x["n"]} for x in mot], "arma": arma,
            "calidad": [{"campo": "Hora registrada como 00:00 por defecto", "n": r["h0"], "pct": pc("h0"), "nota": "se excluye del gráfico de día y hora"},
                        {"campo": "Hora redondeada a múltiplos de 5 minutos", "n": r["m5"], "pct": pc("m5"), "nota": "la hora exacta es aproximada"},
                        {"campo": "Sin coordenada utilizable", "n": r["sc"], "pct": pc("sc"), "nota": "no aparecen en el mapa"},
                        {"campo": "Edad sin dato", "n": r["sin_edad"], "pct": pc("sin_edad"), "nota": ""},
                        {"campo": "Sexo no determinado o sin dato", "n": r["sin_sexo"], "pct": pc("sin_sexo"), "nota": ""},
                        {"campo": "Motivo sin grupo", "n": r["sin_motivo"], "pct": pc("sin_motivo"), "nota": "el criterio de las etiquetas de motivo cambió en enero de 2020"},
                        {"campo": "Filas marcadas como duplicadas", "n": r["dup"], "pct": pc("dup"), "nota": "están marcadas en la base y se incluyen en los conteos"}]}


_CACHE_ALERTA_CANTON: dict = {}


@router.get("/alerta/canton", tags=["clasificacion"], summary="Alerta trimestral por canton: ¿estara en rojo el trimestre siguiente?",
            description="Clasificacion binaria (rojo = tasa anualizada de 40 o mas por 100.000) y de tres clases (verde, ambar, rojo) a nivel de canton y trimestre, con metricas de 2024 (validacion), 2025 (prueba) y 2026 (confirmacion), "
                        "ranking con capacidad fija, sensibilidad al corte y los cantones con mayor probabilidad de rojo el trimestre siguiente.")
def alerta_canton():
    if "x" not in _CACHE_ALERTA_CANTON:
        from api import alerta_canton as ac
        try:
            with cur() as c:
                _CACHE_ALERTA_CANTON["x"] = ac.alerta_canton(c)
        except Exception as e:
            raise HTTPException(500, f"No se pudo calcular la alerta por cantón ({type(e).__name__}: {e}).")
    return _CACHE_ALERTA_CANTON["x"]


@router.get("/clasificacion/alerta-mensual", tags=["clasificacion"], summary="Clasificacion: ¿habra al menos un homicidio el proximo mes en el subcircuito?",
            description="Metricas de clasificacion binaria del modelo final frente a la regla simple del promedio de 12 meses, calculadas con los pronosticos guardados. "
                        "El umbral se elige en 2024 y se aplica sin cambios a 2025 (prueba) y 2026 (confirmacion). Los intervalos de AUC remuestrean subcircuitos completos.")
def clasif_alerta():
    if "alerta" not in _CACHE_CLASIF:
        from api import clasificacion as cl
        with cur() as c:
            _CACHE_CLASIF["alerta"] = cl.alerta_mensual(c)
    return JSONResponse(_CACHE_CLASIF["alerta"])

_CACHE_COMP = {}

@router.get("/agrupamiento/comparacion", tags=["eventos"], summary="Compara DBSCAN, HDBSCAN, K-means, Getis-Ord Gi* y KDE con las mismas metricas",
            description="Ejecuta los cinco metodos con parametros por defecto sobre los homicidios que pasan los filtros y devuelve, para cada uno, numero de grupos, ruido, silueta, Davies-Bouldin, "
                        "Calinski-Harabasz, DBCV, estabilidad (ARI) y validez temporal (captura, area, PAI). Tarda de 40 a 90 segundos; el resultado se guarda para los mismos filtros.")
def agrupamiento_comparacion(desde: Optional[date] = None, hasta: Optional[date] = None, canton_id: Optional[str] = Query(None, min_length=4, max_length=4),
                             provincia_id: Optional[str] = Query(None, min_length=2, max_length=2), arma_fuego: Optional[bool] = None,
                             noche: Optional[bool] = Query(None), grupo_motivo: Optional[str] = Query(None, pattern="^(A|B|C|D|E|F|SIN_GRUPO)$")):
    import json as _json
    clave = (desde, hasta, canton_id, provincia_id, arma_fuego, noche, grupo_motivo)
    if clave in _CACHE_COMP: return JSONResponse(_CACHE_COMP[clave])
    filas = []
    eps_por = {"dbscan": 1.2, "hdbscan": 1.2, "gi": 1.5, "kde": 2.0, "kmeans": 1.2}
    for met, nombre in (("dbscan", "DBSCAN"), ("hdbscan", "HDBSCAN"), ("gi", "Getis-Ord Gi*"), ("kde", "KDE (densidad)"), ("kmeans", "K-means")):
        try:
            r = _json.loads(agrupamiento(metodo=met, eps_km=eps_por[met], min_muestras=10, tamano_min=15, k=12, solo_densos=False, gi_z=3.29, kde_masa=0.5, colapsar=True, estabilidad=True,
                                         desde=desde, hasta=hasta, canton_id=canton_id, provincia_id=provincia_id, arma_fuego=arma_fuego, noche=noche, grupo_motivo=grupo_motivo).body)
        except HTTPException as e:
            filas.append({"metodo": met, "nombre": nombre, "error": e.detail}); continue
        mt, v = r["metricas"], r.get("validez_temporal") or {}
        est = mt.get("estabilidad")
        filas.append({"metodo": met, "nombre": nombre, "n_grupos": r["n_grupos"], "ruido_pct": r["ruido_pct"], "silueta": mt["silhouette"], "davies_bouldin": mt["davies_bouldin"],
                      "calinski_harabasz": mt["calinski_harabasz"], "dbcv": mt["dbcv"], "ari_movimiento": est["movimiento"]["media"] if est else None,
                      "ari_submuestra": est["submuestra"]["media"] if est else None, "area_km2": v.get("area_km2"), "captura_zonas_pct": v.get("captura_zonas_pct"),
                      "captura_celdas_pct": v.get("captura_celdas_pct") if v.get("comparable") else None, "diferencia_pp": v.get("diferencia_pp") if v.get("comparable") else None,
                      "ic95_pp": v.get("ic95_pp") if v.get("comparable") else None, "pai": v.get("pai"), "comparable": v.get("comparable")})
    res = {"metodos": filas, "parametros": {"dbscan": "1,2 km, 10 puntos", "hdbscan": "tamano 15, 10 puntos", "gi": "radio 1,5 km, z 3,29", "kde": "suavizado 2 km, 50 %", "kmeans": "k = 12", "celda_km": 0.5}}
    _CACHE_COMP[clave] = res
    return JSONResponse(res)

_CACHE_TIPO = {}

@router.get("/tipologias", tags=["eventos"], summary="Tipologias de canton por perfil de violencia (K-means) con evaluacion",
            description="Agrupa los cantones con al menos `min_homicidios` homicidios en el periodo segun su tasa por 100.000 habitantes, % con arma de fuego, % con motivo del grupo A y % en espacio publico "
                        "(porcentajes encogidos hacia la media nacional). Devuelve, para K de 2 a 8, silueta, Davies-Bouldin, Calinski-Harabasz, estabilidad por remuestreo, silueta de una referencia al azar, "
                        "silueta de Ward y BIC de mezcla gaussiana; el K elegido (mayor silueta entre 3 y 6), los perfiles y la asignacion por canton.")
def tipologias(desde: date = date(2023, 1, 1), hasta: date = date(2025, 12, 31), min_homicidios: int = Query(15, ge=5, le=200)):
    clave = (desde, hasta, min_homicidios)
    if clave in _CACHE_TIPO: return JSONResponse(_CACHE_TIPO[clave])
    from api import tipologias as tp
    with cur() as c:
        c.execute("""select canton_id, count(*) as n, count(*) filter (where arma_fuego) as fuego, count(*) filter (where grupo_motivo = 'A') as grupo_a,
                            count(*) filter (where tipo_lugar = 'PUBLICO') as publico
                     from api.v_eventos where fecha between %s and %s and canton_id is not null group by 1""", (desde, hasta))
        filas = {r["canton_id"]: r for r in c.fetchall()}
        c.execute("select canton_id, poblacion_2025 from api.v_cantones"); pob = {r["canton_id"]: r["poblacion_2025"] for r in c.fetchall()}
    anios = max(((hasta - desde).days + 1) / 365.25, 0.1)
    try: r = tp.calcular(filas, pob, anios, min_homicidios)
    except ValueError as e: raise HTTPException(400, str(e))
    r["periodo"] = {"desde": desde.isoformat(), "hasta": hasta.isoformat()}
    _CACHE_TIPO[clave] = r
    return JSONResponse(r)

# ------------------------------------------------------------------ cantones, nacional y subcircuitos
@router.get("/cantones", response_model=list[Canton], tags=["cantones"], summary="Cantones con semaforo y pronostico")
def cantones(provincia_id: Optional[str] = Query(None, min_length=2, max_length=2), color: Optional[str] = Query(None, pattern="^(verde|ambar|amarillo|rojo)$")):
    q, a = "select * from api.v_cantones where true", []
    if provincia_id: q += " and provincia_id=%s"; a.append(provincia_id)
    if color: q += " and (color_actual=%s or color_pronosticado=%s)"; a += [color, color]
    with cur() as c:
        c.execute(q + " order by canton_id", a); return c.fetchall()

@router.get("/cantones/{canton_id}", response_model=Canton, tags=["cantones"], summary="Ficha de un canton")
def un_canton(canton_id: str):
    with cur() as c:
        c.execute("select * from api.v_cantones where canton_id=%s", (canton_id,)); r = c.fetchone()
    if not r: raise HTTPException(404, "canton no encontrado")
    return r

@router.get("/cantones/{canton_id}/serie", response_model=list[PuntoSerie], tags=["cantones"], summary="Homicidios mensuales del canton (2014-01 a 2026-09)")
def serie_canton(canton_id: str, desde: Optional[date] = None):
    with cur() as c:
        c.execute("select mes, total, fuego, noche, dia from api.v_serie_canton where canton_id=%s and (%s::date is null or mes>=%s) order by mes", (canton_id, desde, desde))
        r = c.fetchall()
    if not r: raise HTTPException(404, "canton sin serie")
    return r

@router.get("/nacional/serie", response_model=list[PuntoSerie], tags=["nacional"], summary="Total nacional mensual")
def serie_nacional():
    with cur() as c:
        c.execute("select mes, total, fuego, noche, dia from api.v_nacional_mes order by mes"); return c.fetchall()

@router.get("/subcircuitos", response_model=list[Subcircuito], tags=["subcircuitos"], summary="Catalogo de subcircuitos policiales")
def subcircuitos(canton_id: Optional[str] = Query(None, min_length=4, max_length=4), en_universo_modelos: Optional[bool] = None):
    q, a = "select * from api.v_subcircuitos where true", []
    if canton_id: q += " and canton_id=%s"; a.append(canton_id)
    if en_universo_modelos is not None: q += " and en_universo_modelos=%s"; a.append(en_universo_modelos)
    with cur() as c:
        c.execute(q + " order by codigo_subcircuito", a); return c.fetchall()

@router.get("/subcircuitos/{codigo}/pronostico", response_model=list[PuntoPronostico], tags=["subcircuitos"],
            summary="Pronostico mensual del modelo base de un subcircuito (solo los 1.263 del universo de los modelos)")
def pronostico_sub(codigo: str):
    with cur() as c:
        c.execute("select origen_mes, mes_objetivo, mu_modelo, media_12m, y_obs, p_al_menos_1, lo90, hi90 from api.v_pronostico_subcircuito where codigo_subcircuito=%s order by origen_mes", (codigo,))
        r = c.fetchall()
    if not r: raise HTTPException(404, "subcircuito fuera del universo de los modelos o inexistente")
    return r

@router.get("/subcircuitos/{codigo}/pronostico-final", response_model=list[PuntoFinal], tags=["subcircuitos"],
            summary="Modelo final (PL) con intervalos 90 % por grupos y adaptativo, 2024-01 a 2026-09")
def pronostico_final(codigo: str):
    with cur() as c:
        c.execute("select origen_mes, mes_objetivo, mu_final, mu_base, media_12m, y_obs, p_al_menos_1_final, p_al_menos_1_base, lo90_grupos, hi90_grupos, lo90_adaptativo, hi90_adaptativo "
                  "from api.v_pronostico_final where codigo_subcircuito=%s order by mes_objetivo", (codigo,))
        r = c.fetchall()
    if not r: raise HTTPException(404, "subcircuito fuera del universo de los modelos o inexistente")
    return r

# ------------------------------------------------------------------ metodologia
@router.get("/metodologia/corridas", response_model=list[Corrida], tags=["metodologia"], summary="Trazabilidad: archivo de origen y SHA-256 de cada resultado cargado")
def corridas():
    with cur() as c:
        c.execute("select corrida_id, nombre, descripcion, sha256, cargada::text as cargada from api.v_corridas order by corrida_id"); return c.fetchall()

@router.get("/metodologia/resumen", response_model=Resumen, tags=["metodologia"], summary="Conteos de datos y resultados cargados, calculados en la base")
def resumen():
    with cur() as c:
        c.execute("select * from api.v_resumen_datos"); return c.fetchone()

@router.get("/metodologia/validacion", response_model=list[Validacion], tags=["metodologia"],
            summary="Validacion del modelo base por subcircuito: sesgo, cobertura del intervalo 90 % y captura del 10 % superior")
def validacion():
    """Intervalos de binomial negativa. 2023 no tiene intervalo: la dispersion se estima con 12 origenes previos."""
    with cur() as c:
        c.execute("select * from api.v_validacion_pronostico order by anio"); return c.fetchall()

@router.get("/metodologia/validacion-final", response_model=list[ValidacionFinal], tags=["metodologia"],
            summary="Validacion del modelo final por ano: sesgo, Brier, cobertura del intervalo 90 % y captura del 10 % superior")
def validacion_final():
    """2024 es el periodo de validacion donde se eligio el modelo, 2025 la prueba y 2026 la confirmacion (ene-sep). La cobertura sobre celdas con evento condiciona al resultado y es mas baja por construccion."""
    with cur() as c:
        c.execute("select * from api.v_validacion_final order by anio"); return c.fetchall()


class PerfilGeneral(BaseModel):
    eventos: int; desde: date; hasta: date; cantones: int; provincias: int; subcircuitos: int; subcircuitos_modelo: int
    filas_duplicadas: int; coord_repetidas: int; coord_valida_pct: float

class PerfilAnual(BaseModel):
    anio: int; eventos: int; coord_valida_pct: float; hora_valida_pct: float; hora_multiplo5_pct: float; arma_fuego_pct: float; noche_pct: float; edad_pct: float

class PerfilCompletitud(BaseModel):
    campo: str; etiqueta: str; pct: float

class PerfilCategoria(BaseModel):
    variable: str; categoria: str; n: int

class Perfil(BaseModel):
    general: PerfilGeneral; anual: list[PerfilAnual]; completitud: list[PerfilCompletitud]; categorias: list[PerfilCategoria]

@router.get("/metodologia/perfil", response_model=Perfil, tags=["metodologia"],
            summary="Perfil de los datos: cobertura, calidad por ano, completitud de campos y composicion de las principales categorias")
def perfil():
    """Calculado en la base sobre los homicidios publicados (2014-01 a 2026-09). 2026 cubre solo enero a septiembre."""
    with cur() as c:
        c.execute("select * from api.v_perfil_general"); g = c.fetchone()
        c.execute("select * from api.v_perfil_anual order by anio"); an = c.fetchall()
        c.execute("select campo, etiqueta, pct from api.v_perfil_completitud order by orden"); co = c.fetchall()
        c.execute("select variable, categoria, n from api.v_perfil_categorias order by variable, n desc"); ca = c.fetchall()
    return {"general": g, "anual": an, "completitud": co, "categorias": ca}
# ------------------------------------------------------------------ toques de queda y resultados causales
@router.get("/toques/decretos", response_model=list[Decreto], tags=["toques"], summary="Decretos de estado de excepcion 2024-2026 con su nivel de verificacion")
def decretos():
    with cur() as c:
        c.execute("select * from api.v_decretos order by fecha nulls last, num_decreto collate \"C\", ambito collate \"C\", fuente collate \"C\", notas collate \"C\""); return c.fetchall()

@router.get("/toques/episodios", response_model=list[Episodio], tags=["toques"], summary="Los seis episodios de toque usados en el analisis causal")
def episodios():
    with cur() as c:
        c.execute("select * from api.v_episodios order by inicio"); return c.fetchall()

@router.get("/toques/episodios/{pila}/cantones", response_model=list[EpisodioCanton], tags=["toques"], summary="Cantones tratados y controles candidatos de un episodio")
def episodio_cantones(pila: str, diseno: str = Query("D7", pattern="^(D7|M1)$")):
    with cur() as c:
        c.execute("select canton_id, canton, provincia, rol from api.v_episodio_cantones where pila=%s and diseno=%s order by rol, canton_id", (pila, diseno)); r = c.fetchall()
    if not r: raise HTTPException(404, "episodio inexistente para ese diseno")
    return r

@router.get("/causal/resultados", response_model=list[Resultado], tags=["causal"],
            summary="Estimaciones causales (todas exploratorias o sugerentes). Cada cifra trae la linea original de su archivo de origen")
def resultados(grupo: Optional[str] = None, estatus: Optional[str] = None):
    q, a = "select * from api.v_resultados_causales where true", []
    if grupo: q += " and grupo=%s"; a.append(grupo)
    if estatus: q += " and estatus=%s"; a.append(estatus)
    with cur() as c:
        c.execute(q + " order by id", a); return c.fetchall()

@router.get("/causal/criterios", response_model=list[Criterio], tags=["causal"], summary="Criterios fijados de antemano y si se cumplieron (incluye los que NO se cumplieron)")
def criterios():
    with cur() as c:
        c.execute("select * from api.v_criterios_causales order by id"); return c.fetchall()

# ------------------------------------------------------------------ geometria
@router.get("/geo/cantones", tags=["geo"], summary="Poligonos de cantones (simplificados) con su semaforo, como GeoJSON")
def geo_cantones():
    with cur() as c:
        c.execute("select canton_id, geojson, props from api.v_geo_cantones order by canton_id"); rows = c.fetchall()
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "id": r["canton_id"], "geometry": r["geojson"], "properties": r["props"]} for r in rows]}

app.include_router(router)