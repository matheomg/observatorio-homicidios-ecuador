"""Construye el esquema analitico a partir de crudo (reglas identicas a articulo_semaforo/scripts/01_construir_paneles.py).
Tablas: eventos, dim_canton, dim_subcircuito, panel_canton_mes, panel_subcircuito_mes.
Solo usa crudo.homicidios_mdi (hasta 2026-09-30). La reserva (crudo.reserva_2026_q4) no se toca."""
import io, re, pathlib, unicodedata
import numpy as np, pandas as pd, psycopg
raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l:
        k, v = l.split("=", 1); env[k.strip()] = v.strip()
if not env.get("PAPER_BASE"): raise SystemExit("Define PAPER_BASE en .env: carpeta con los resultados de los artículos previos (ver .env.example).")
BASE = pathlib.Path(env["PAPER_BASE"])
c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"])
cur = c.cursor()
d = pd.read_sql("select * from crudo.homicidios_mdi order by id", c)

def limpiar(s):
    s = re.sub(r"[^A-Z ]", "", str(s).upper().replace("_", " "))
    return re.sub(r"\s+", " ", s).strip()
REGLAS = [("A", r"MICROTR|INTERNACIONAL DE DROGA|TRFICO DE ARMAS|CONTRABANDO|MIGRANTES|TRATA DE PERSONAS|SECUESTRO|TERRORISMO"),
          ("B", r"^AMENAZA$"), ("C", r"ROBO|ABIGEATO|RECEPTACI"),
          ("D", r"^RI.?AS$|EMOCIONAL|ACTOS DE ODIO|DEUDAS|LITIGIO|LINCHAMIENTO|DEFENSA PROPIA"),
          ("E", r"SENTIMENTAL|MALTRATO|VIOLACI"), ("F", r"TRANSTORNOS MENTALES|EVASI|SIN DATO")]
def grupo(obs, mot):
    t = limpiar(obs)
    for g, pat in REGLAS:
        if re.search(pat, t): return g
    return "A" if limpiar(mot) in ("TRANSNACIONAL", "TERRORISMO") else "SIN_GRUPO"

SIN = {"SIN_DATO", "SIN DATO", "", "NULL"}
def norm(s):
    return s.where(~s.isin(SIN), None)
def sinacento(s):  # normaliza variantes con/sin tilde y caracteres danados
    return s.map(lambda x: None if x is None else re.sub(r"[^A-Z0-9 /().,-]", "?", unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().upper()) if "\ufffd" not in x and "?" not in x else x)
txt = ["tipo_muerte","zona","subzona","distrito","circuito","codigo_subcircuito","subcircuito","provincia","canton","area_hecho","lugar","tipo_lugar","arma","tipo_arma","presunta_motivacion","presun_motiva_observada","probable_causa_motivada","sexo","genero","etnia","estado_civil","nacionalidad","discapacidad","profesion_registro_civil","instruccion"]
n_sin = pd.Series(0, index=d.index)
for col in txt:
    n_sin += d[col].isin(SIN).astype(int); d[col] = norm(d[col])
for col, pat, val in (("tipo_lugar", r"^P.BLICO$", "PUBLICO"), ("presunta_motivacion", r"^DELINCUENCIA COM.N$", "DELINCUENCIA COMUN"), ("presunta_motivacion", r"^PSICOPATOLOG.AS$", "PSICOPATOLOGIAS")):
    m = d[col].fillna("").str.match(pat); d.loc[m, col] = val

e = pd.DataFrame({"id": d["id"], "fuente": d["fuente"], "fecha": pd.to_datetime(d["fecha"])})
e["anio"] = e.fecha.dt.year.astype("int16"); e["mes"] = e.fecha.dt.to_period("M").dt.to_timestamp().dt.date
e["canton_id"] = d["codigo_canton"].astype(int).astype(str).str.zfill(4); e.loc[e.canton_id == "2302", "canton_id"] = "0808"
e["provincia_id"] = d["codigo_provincia"].astype(int).astype(str).str.zfill(2)
h = d["hora_infraccion"].str.extract(r"^(\d{2}):(\d{2}):(\d{2})$").astype(float)
e["hora"] = h[0]; e["minuto"] = h[1]
e["hora_defecto_0000"] = (d["hora_infraccion"] == "00:00:00"); e["hora_multiplo5"] = (h[1] % 5 == 0)
e["noche_23_05"] = e.hora.isin([23, 0, 1, 2, 3, 4]).where(e.hora.notna())
x = pd.to_numeric(d["coordenada_x"].str.replace(",", ".", regex=False), errors="coerce"); y = pd.to_numeric(d["coordenada_y"].str.replace(",", ".", regex=False), errors="coerce")
e["coord_cero"] = (x == 0) & (y == 0)
e["coord_valida"] = ((x.between(-81.5, -75.0) & y.between(-5.1, 1.5)) | (x.between(-92.0, -89.0) & y.between(-1.5, 1.0))) & ~e.coord_cero  # continente o Galapagos
e["lon"] = x.where(e.coord_valida); e["lat"] = y.where(e.coord_valida)
clave = (x.round(6).astype(str) + "|" + y.round(6).astype(str)).where(e.coord_valida)
e["coord_repetida"] = clave.map(clave.value_counts()).gt(1).fillna(False)
e["codigo_subcircuito"] = d["codigo_subcircuito"]
e["edad_anios"] = pd.to_numeric(d["edad"], errors="coerce").where(d["medida_edad"] == "A")
for col in ("tipo_muerte","area_hecho","lugar","tipo_lugar","arma","tipo_arma","presunta_motivacion","presun_motiva_observada","probable_causa_motivada","sexo","genero","etnia","estado_civil","nacionalidad","discapacidad","profesion_registro_civil","instruccion"):
    e[col] = d[col]
e["grupo_motivo"] = [grupo(o, m) for o, m in zip(d["presun_motiva_observada"].fillna("SIN_DATO"), d["presunta_motivacion"].fillna("SIN_DATO"))]
e["ab"] = e.grupo_motivo.isin(["A", "B"]); e["arma_fuego"] = e.arma.fillna("").map(limpiar).eq("ARMA DE FUEGO")
e["n_campos_sin_dato"] = n_sin.astype("int16"); e["fila_duplicada"] = d.drop(columns=["id"]).duplicated(keep=False)
tipos = {"id":"bigint primary key","fuente":"text","fecha":"date","anio":"smallint","mes":"date","canton_id":"char(4)","provincia_id":"char(2)","hora":"smallint","minuto":"smallint","hora_defecto_0000":"boolean","hora_multiplo5":"boolean","noche_23_05":"boolean","coord_cero":"boolean","coord_valida":"boolean","lon":"double precision","lat":"double precision","coord_repetida":"boolean","codigo_subcircuito":"text","edad_anios":"smallint","grupo_motivo":"text","ab":"boolean","arma_fuego":"boolean","n_campos_sin_dato":"smallint","fila_duplicada":"boolean"}
for col in e.columns:
    tipos.setdefault(col, "text")
cur.execute("create schema if not exists analitico"); cur.execute("drop table if exists analitico.eventos cascade")
cur.execute("create table analitico.eventos (" + ",".join(f"{k} {tipos[k]}" for k in e.columns) + ")")
def copiar(tabla, df):
    b = io.StringIO(); df.to_csv(b, index=False, header=False, na_rep="")
    with cur.copy(f"copy {tabla} ({','.join(df.columns)}) from stdin with (format csv, null '')") as cp: cp.write(b.getvalue())
for col in ("hora","minuto","edad_anios"): e[col] = e[col].astype("Int64")
copiar("analitico.eventos", e)
cur.execute("create index on analitico.eventos (canton_id, mes)"); cur.execute("create index on analitico.eventos (codigo_subcircuito, mes)"); cur.execute("create index on analitico.eventos (fecha)")

cat = pd.read_csv(BASE / "articulo_contagio_espacial/datos/homicidios_grupos_panel.csv", dtype={"canton_id": str}, encoding="utf-8-sig")[["canton_id","canton"]].drop_duplicates("canton_id")
assert len(cat) == 221
prov = d.assign(pid=e.provincia_id).groupby("pid").provincia.agg(lambda s: s.mode().iat[0] if s.notna().any() else None)
cat["provincia_id"] = cat.canton_id.str[:2]; cat["provincia"] = cat.provincia_id.map(prov)
cur.execute("drop table if exists analitico.dim_canton cascade"); cur.execute("create table analitico.dim_canton (canton_id char(4) primary key, canton text, provincia_id char(2), provincia text)")
copiar("analitico.dim_canton", cat[["canton_id","canton","provincia_id","provincia"]])
sub = d.assign(canton_id=e.canton_id, lon=e.lon, lat=e.lat).dropna(subset=["codigo_subcircuito"])
dim = sub.groupby("codigo_subcircuito").agg(subcircuito=("subcircuito", lambda s: s.mode().iat[0] if s.notna().any() else None), circuito=("circuito","first"), distrito=("distrito","first"), subzona=("subzona","first"), zona=("zona","first"), canton_id=("canton_id", lambda s: s.mode().iat[0]), n_eventos=("id","size"), lon_mediana=("lon","median"), lat_mediana=("lat","median")).reset_index()
cur.execute("drop table if exists analitico.dim_subcircuito cascade"); cur.execute("create table analitico.dim_subcircuito (codigo_subcircuito text primary key, subcircuito text, circuito text, distrito text, subzona text, zona text, canton_id char(4), n_eventos int, lon_mediana double precision, lat_mediana double precision)")
copiar("analitico.dim_subcircuito", dim)

cur.execute("""drop table if exists analitico.panel_canton_mes cascade;
create table analitico.panel_canton_mes as
select k.canton_id, m.mes::date as mes, coalesce(count(e.id),0)::int as total, coalesce(sum(e.ab::int),0)::int as ab,
       coalesce(sum(e.arma_fuego::int),0)::int as fuego, coalesce(sum(e.noche_23_05::int),0)::int as noche,
       coalesce(sum((not e.noche_23_05)::int),0)::int as dia
from analitico.dim_canton k cross join generate_series('2014-01-01'::date,'2026-09-01'::date,'1 month') m(mes)
left join analitico.eventos e on e.canton_id=k.canton_id and e.mes=m.mes::date group by 1,2;
alter table analitico.panel_canton_mes add primary key (canton_id, mes);
drop table if exists analitico.panel_subcircuito_mes cascade;
create table analitico.panel_subcircuito_mes as
select s.codigo_subcircuito, m.mes::date as mes, count(e.id)::int as total
from (select distinct codigo_subcircuito from analitico.eventos where anio>=2020 and codigo_subcircuito is not null) s
cross join generate_series('2020-01-01'::date,'2026-09-01'::date,'1 month') m(mes)
left join analitico.eventos e on e.codigo_subcircuito=s.codigo_subcircuito and e.mes=m.mes::date group by 1,2;
alter table analitico.panel_subcircuito_mes add primary key (codigo_subcircuito, mes);""")
c.commit()
print("eventos:", len(e), "| dim_canton:", len(cat), "| dim_subcircuito:", len(dim))
# ---- validacion contra los paneles de los modelos
pc = pd.read_csv(BASE / "articulo_semaforo/datos/panel_canton_mes.csv", dtype={"canton_id": str}, encoding="utf-8-sig")
bd = pd.read_sql("select canton_id, to_char(mes,'YYYY-MM') mes, total, ab, fuego from analitico.panel_canton_mes where mes < '2026-01-01'", c)
j = pc.merge(bd, on=["canton_id","mes"], suffixes=("_m","_b"), how="outer", indicator=True)
print("panel canton-mes: filas modelo", len(pc), "| filas bd", len(bd), "| solo en uno:", int((j._merge != "both").sum()))
for v in ("total","ab","fuego"): print(f"  {v}: celdas distintas = {int((j[v+'_m'] != j[v+'_b']).sum())}  suma modelo={int(j[v+'_m'].sum())} bd={int(j[v+'_b'].sum())}")
ps = pd.read_csv(BASE / "investigacion/bases de datos/homicidios_subcircuito_mes.csv", dtype={"cant": str, "prov": str}, encoding="utf-8-sig")
pb = pd.read_sql("select codigo_subcircuito sc, extract(year from mes)::int anio, extract(month from mes)::int mes, total from analitico.panel_subcircuito_mes where mes < '2026-01-01'", c)
jj = ps[["sc","anio","mes","hom"]].merge(pb, on=["sc","anio","mes"], how="outer")
print("panel subcircuito (2020-2025): suma modelo", int(ps.hom.sum()), "| suma bd", int(pb.total.sum()), "| subcircuitos modelo", ps.sc.nunique(), "bd", pb.sc.nunique())
a = jj.fillna({"hom": 0, "total": 0}); print("  celdas con diferencia (union, ceros implicitos):", int((a.hom != a.total).sum()))
cur.execute("select count(*) filter (where coord_valida), count(*) filter (where coord_cero), count(*) filter (where coord_repetida), count(*) filter (where hora is null), count(*) filter (where edad_anios is null), count(*) filter (where fila_duplicada) from analitico.eventos"); print("banderas (coord valida, cero, repetida, hora nula, edad nula, fila duplicada):", cur.fetchone())
