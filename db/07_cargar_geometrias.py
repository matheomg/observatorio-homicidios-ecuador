"""Carga poligonos de cantones simplificados (GeoJSON) a analitico.geom_canton.
Cruce por (provincia, nombre normalizado) contra analitico.dim_canton; se detiene si hay cantones sin pareja o con pareja repetida."""
import json, pathlib, re, unicodedata
import geopandas as gpd, pandas as pd, psycopg
raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l: k, v = l.split("=", 1); env[k.strip()] = v.strip()
if not env.get("PAPER_BASE"): raise SystemExit("Define PAPER_BASE en .env: carpeta con los resultados de los artículos previos (ver .env.example).")
SHP = env["PAPER_BASE"] + "/investigacion/bases de datos/dpa/LIMITE_CANTONAL_CONALI_CNE_2022/LIMITE_CANTONAL_CONALI_CNE_2022.shp"
def nm(s): return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper())
c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"]); cur = c.cursor()
dim = pd.read_sql("select canton_id, canton, provincia_id from analitico.dim_canton", c)
dim["prov"] = dim.provincia_id.where(dim.canton_id != "0808", "23"); dim["k"] = dim.prov + "|" + dim.canton.map(nm)
g = gpd.read_file(SHP, encoding="utf-8"); g["k"] = g.CODPRO.astype(str).str.zfill(2) + "|" + g.CANTON.map(nm)
print("poligonos:", len(g), "| cantones en la base:", len(dim))
print("claves repetidas en shapefile:", g.k[g.k.duplicated(keep=False)].tolist(), "| en base:", dim.k[dim.k.duplicated(keep=False)].tolist())
sin_pol = dim[~dim.k.isin(g.k)]; sin_can = g[~g.k.isin(dim.k)]
print("cantones de la base sin poligono:", list(zip(sin_pol.canton_id, sin_pol.canton)))
print("poligonos sin canton en la base:", list(zip(sin_can.CODPRO, sin_can.CANTON.map(nm))))
# Variantes de escritura: se empareja solo si en esa provincia queda exactamente UN cantón sin pareja de cada lado.
alias = {}
for pv in sorted(set(sin_pol.prov)):
    a, b = sin_pol[sin_pol.prov == pv], sin_can[sin_can.CODPRO.astype(str).str.zfill(2) == pv]
    if len(a) == 1 and len(b) == 1: alias[b.k.iloc[0]] = a.k.iloc[0]; print("variante de nombre aceptada (unica en la provincia):", a.canton.iloc[0], "<->", b.CANTON.iloc[0])
    else: print("AMBIGUO, no se empareja:", pv, list(a.canton), list(b.CANTON))
g["k"] = g.k.replace(alias)
print("poligonos descartados (no son cantones):", [(r.CODPRO, r.CANTON) for r in g[~g.k.isin(dim.k)].itertuples()])
g = g[g.k.isin(dim.k)].merge(dim[["k", "canton_id"]], on="k"); assert len(g) == len(dim) == g.canton_id.nunique(), "no se logro un cruce 1 a 1"
g = g.to_crs(4326); g["geometry"] = g.geometry.simplify(0.004, preserve_topology=True)
cur.execute("drop table if exists analitico.geom_canton"); cur.execute("create table analitico.geom_canton (canton_id char(4) primary key, geojson jsonb not null)")
tot = 0
for r in g.itertuples():
    gj = json.loads(gpd.GeoSeries([r.geometry]).to_json(show_bbox=False, drop_id=True, to_wgs84=False))["features"][0]["geometry"]
    def red(x): return [red(i) for i in x] if isinstance(x, list) else round(x, 4)
    gj["coordinates"] = red(gj["coordinates"]); s = json.dumps(gj, separators=(",", ":")); tot += len(s)
    cur.execute("insert into analitico.geom_canton values (%s, %s)", (r.canton_id, s))
c.commit(); print(f"cantones con poligono: {len(g)} | tamano total del GeoJSON: {tot/1e6:.2f} MB")
b = g.total_bounds; print("extension lon/lat:", [round(x, 2) for x in b])

