"""Carga a esquema modelos los resultados congelados (no reentrena nada).
 - modelos.corrida: trazabilidad (archivo de origen + SHA-256).
 - modelos.pronostico_subcircuito: media del modelo elegido (G2_S3), linea base de 12 meses, observado,
   dispersion NB2 global por origen (misma funcion que 21_probabilistico_sub.py), P(y>=1) y cuantiles 5/95 %.
 - modelos.semaforo_canton: semaforo final 2026Q1 (articulo_semaforo/output/semaforo_final_2026Q1.csv)."""
import io, hashlib, pathlib, warnings
import numpy as np, pandas as pd, psycopg
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson
warnings.filterwarnings("ignore")
raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l: k, v = l.split("=", 1); env[k.strip()] = v.strip()
if not env.get("PAPER_BASE"): raise SystemExit("Define PAPER_BASE en .env: carpeta con los resultados de los artículos previos (ver .env.example).")
BASE = pathlib.Path(env["PAPER_BASE"])
PRED, SEM = BASE / "articulo_prediccion/output/sub_mu.npz", BASE / "articulo_semaforo/output/semaforo_final_2026Q1.csv"
sha = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"]); cur = c.cursor()
def copiar(tabla, df):
    b = io.StringIO(); df.to_csv(b, index=False, header=False, na_rep="")
    with cur.copy(f"copy {tabla} ({','.join(df.columns)}) from stdin with (format csv, null '')") as cp: cp.write(b.getvalue())

MU_MIN, A_MIN = 0.005, 1e-5
def _par(mu, a):
    a = np.asarray(a, float) * np.ones_like(mu, dtype=float); nn = 1.0 / np.maximum(a, A_MIN); return a, nn, nn / (nn + mu)
def logpmf(y, mu, a):
    a, nn, p = _par(mu, a); return np.where(a <= A_MIN, poisson.logpmf(y, mu), nbinom.logpmf(y, nn, p))
def ppf(q, mu, a):
    a, nn, p = _par(mu, a); return np.where(a <= A_MIN, poisson.ppf(q, mu), nbinom.ppf(q, nn, p))
def mle_alpha(y, mu):
    r = minimize_scalar(lambda la: -logpmf(y, mu, np.exp(la)).sum(), bounds=(np.log(A_MIN), 3.0), method="bounded"); return float(np.exp(r.x))

Z = np.load(PRED, allow_pickle=True)
ORIG = [int(t) for t in Z["orig"]]; ids = [str(s) for s in Z["ids"]]
MU, B2, YY = np.maximum(Z["mu"], MU_MIN), np.maximum(Z["b2"], MU_MIN), Z["y"]
cur.execute("create schema if not exists modelos")
cur.execute("drop table if exists modelos.pronostico_subcircuito, modelos.semaforo_canton, modelos.corrida cascade")
cur.execute("create table modelos.corrida (corrida_id serial primary key, nombre text, descripcion text, archivo_origen text, sha256 text, cargada timestamptz default now())")
cur.execute("insert into modelos.corrida (nombre, descripcion, archivo_origen, sha256) values (%s,%s,%s,%s),(%s,%s,%s,%s)",
            ("pronostico_subcircuito_G2_S3", "Bosque aleatorio de la media (G2_S3) con linea base de 12 meses; NB2 global por origen. Origenes 2022-12 a 2026-08 (objetivo 2023-01 a 2026-09). Intervalos NB2 (no conformales).", str(PRED), sha(PRED),
             "semaforo_cantonal_2026Q1", "Semaforo cantonal final: color actual A3/A4, color pronosticado, tasas y alertas.", str(SEM), sha(SEM)))
filas = []
for k, t in enumerate(ORIG):
    mo = pd.Timestamp("2020-01-01") + pd.DateOffset(months=t)
    if t - 12 >= ORIG[0]:
        kk = [ORIG.index(o) for o in range(t - 12, t)]
        a1 = mle_alpha(YY[kk].ravel(), MU[kk].ravel())
    else: a1 = np.nan
    lo = ppf(0.05, MU[k], a1) if a1 == a1 else np.full(len(ids), np.nan)
    hi = ppf(0.95, MU[k], a1) if a1 == a1 else np.full(len(ids), np.nan)
    p1 = 1 - np.exp(logpmf(0, MU[k], a1)) if a1 == a1 else np.full(len(ids), np.nan)
    filas.append(pd.DataFrame({"origen_mes": mo.date(), "mes_objetivo": (mo + pd.DateOffset(months=1)).date(), "codigo_subcircuito": ids,
        "mu_modelo": Z["mu"][k], "media_12m": Z["b2"][k], "y_obs": YY[k], "alpha_nb2": a1, "p_al_menos_1": p1, "lo90": lo, "hi90": hi}))
P = pd.concat(filas, ignore_index=True)
cur.execute("""create table modelos.pronostico_subcircuito (origen_mes date, mes_objetivo date, codigo_subcircuito text, mu_modelo double precision,
 media_12m double precision, y_obs double precision, alpha_nb2 double precision, p_al_menos_1 double precision, lo90 double precision, hi90 double precision,
 primary key (origen_mes, codigo_subcircuito))""")
copiar("modelos.pronostico_subcircuito", P)
S = pd.read_csv(SEM, dtype={"canton_id": str}, encoding="utf-8-sig")
print("semaforo: filas", len(S), "| cantones unicos", S.canton_id.nunique(), "| duplicados:", int(S.canton_id.duplicated().sum()))
S = S.drop_duplicates("canton_id")
_malos = S[pd.to_numeric(S["dist_frontera_km"], errors="coerce").isna() & S["dist_frontera_km"].notna()]
print("DEFECTO DE ORIGEN en dist_frontera_km (texto en vez de numero), se carga NULL:", list(zip(_malos.canton_id, _malos.canton)))
S["dist_frontera_km"] = pd.to_numeric(S["dist_frontera_km"], errors="coerce")
tip = {"canton_id": "char(4) primary key", "canton": "text", "puerto": "boolean", "alerta_ascenso": "boolean"}
cur.execute("create table modelos.semaforo_canton (" + ",".join(f"{col} " + tip.get(col, "double precision" if pd.api.types.is_numeric_dtype(S[col]) and not pd.api.types.is_bool_dtype(S[col]) else "text") for col in S.columns) + ")")
copiar("modelos.semaforo_canton", S)
c.commit()
cur.execute("select count(*), count(alpha_nb2), min(mes_objetivo), max(mes_objetivo) from modelos.pronostico_subcircuito"); print("pronostico:", cur.fetchone())
# verificacion: el observado del archivo debe coincidir con el panel de la base
cur.execute("""select count(*), sum((p.y_obs <> coalesce(m.total,0))::int), sum(p.y_obs), sum(coalesce(m.total,0))
 from modelos.pronostico_subcircuito p left join analitico.panel_subcircuito_mes m on m.codigo_subcircuito=p.codigo_subcircuito and m.mes=p.mes_objetivo""")
n, dif, sy, sm = cur.fetchone(); print(f"observado del modelo vs panel de la base: celdas={n} distintas={dif} suma_modelo={sy:.0f} suma_base={sm}")
cur.execute("select count(*) from modelos.semaforo_canton s join analitico.dim_canton d using (canton_id)"); print("semaforo con cantón en dim_canton:", cur.fetchone()[0])


