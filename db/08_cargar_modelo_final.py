"""Carga el modelo final combinado al esquema modelos (no entrena nada nuevo; reproduce y verifica).

Modelo final = candidato PL de plan_combinacion.md (mezcla 50/50 de la distribucion NB2 con la media base A y del modelo de dos etapas HU),
elegido con la validacion 2024 por la regla fijada. Intervalos 90 % = conformales por grupos (Mondrian, M1) y el adaptativo global A1_g0.1
(el recomendado por la regla de amplitud de plan_conformal.md), ambos construidos sobre la media base A, como en el script 25.

Antes de escribir nada se comprueba que el calculo reproduce las cifras ya reportadas en combinacion_resultados.txt y conformal_resultados.txt.
"""
import hashlib, pathlib, warnings, datetime as dt
import numpy as np, psycopg
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson
warnings.filterwarnings("ignore")

raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l: k, v = l.split("=", 1); env[k.strip()] = v.strip()
if not env.get("PAPER_BASE"): raise SystemExit("Define PAPER_BASE en .env: carpeta con los resultados de los artículos previos (ver .env.example).")
OUT = pathlib.Path(env["PAPER_BASE"]) / "articulo_prediccion" / "output"
MU_MIN, A_MIN = 0.005, 1e-5

Z = np.load(OUT / "sub_componentes.npz", allow_pickle=True)
S = np.load(OUT / "sub_mu.npz", allow_pickle=True)
ORIG = [int(o) for o in Z["orig"]]
A, PI, NU, YY, IDS = Z["A"], Z["pi"], Z["nu"], Z["y"], [str(i) for i in Z["ids"]]
assert list(map(str, S["ids"])) == IDS and np.array_equal(S["y"], YY) and [int(o) for o in S["orig"]] == ORIG, "sub_mu y sub_componentes no coinciden"
MU = np.maximum(S["mu"], MU_MIN)
print("media base A de sub_componentes == media T0 de sub_mu:", bool(np.allclose(A, S["mu"])))
n = YY.shape[1]
TODOS, VAL, TEST, CONF = list(range(47, 80)), list(range(47, 59)), list(range(59, 71)), list(range(71, 80))

def logpmf(y, mu, a):
    a = np.asarray(a, float) * np.ones_like(mu, dtype=float)
    nn = 1.0 / np.maximum(a, A_MIN)
    return np.where(a <= A_MIN, poisson.logpmf(y, mu), nbinom.logpmf(y, nn, nn / (nn + mu)))

def mle_alpha(y, mu):
    r = minimize_scalar(lambda la: -logpmf(y, mu, np.exp(la)).sum(), bounds=(np.log(A_MIN), 3.0), method="bounded")
    return float(np.exp(r.x))

def clase(mu):
    return np.where(mu < 0.05, 0, np.where(mu < 0.3, 1, 2))

def qc(s, nivel):
    m = len(s)
    return float(np.quantile(s, min(1.0, np.ceil((m + 1) * nivel) / m), method="higher"))

def intervalo(mu, sig, q):
    return np.maximum(0, mu - q * sig), mu + q * sig

# ---------------------------------------------------------------- modelo final PL y sus componentes
R = {}
for t in TODOS:
    k = ORIG.index(t); kw = [ORIG.index(o) for o in range(t - 12, t)]
    y, mu = YY[k], A[k]
    yc = YY[kw].ravel()
    mc, muc = np.maximum(A[kw].ravel(), MU_MIN), np.maximum(mu, MU_MIN)
    a1 = mle_alpha(yc, mc); cl = clase(mc)
    a2 = np.array([mle_alpha(yc[cl == c], mc[cl == c]) if (cl == c).sum() >= 200 else a1 for c in range(3)])[clase(muc)]
    ls0, p0 = logpmf(y, muc, a2), 1 - np.exp(logpmf(0, muc, a2))
    pos = yc >= 1; ah = mle_alpha(yc[pos] - 1, NU[kw].ravel()[pos])
    pi, nu = PI[k], NU[k]
    lsh = np.where(y >= 1, np.log(pi) + logpmf(np.maximum(y - 1, 0), nu, ah), np.log(1 - pi))
    R[t] = dict(ls=np.log(0.5 * np.exp(ls0) + 0.5 * np.exp(lsh)), p=0.5 * p0 + 0.5 * pi, p0=p0, ph=pi, mu_f=0.5 * mu + 0.5 * pi * (1 + nu), mu_a=mu, y=y)

def medio(og, campo):
    return float(np.mean([R[t][campo].mean() for t in og]))
def brier(og):
    return float(np.mean([((R[t]["p"] - (R[t]["y"] >= 1)) ** 2).mean() for t in og]))
rep = {"val2024": (VAL, -0.6986, 0.1339), "test2025": (TEST, -0.7979, 0.1400), "conf2026": (CONF, -0.7654, 0.1394)}
for nom, (og, ls_rep, br_rep) in rep.items():
    ls_c, br_c = medio(og, "ls"), brier(og)
    print(f"PL {nom}: log-score {ls_c:.4f} (reportado {ls_rep}) | Brier {br_c:.4f} (reportado {br_rep})")
    assert abs(ls_c - ls_rep) < 2e-4 and abs(br_c - br_rep) < 2e-4, f"PL {nom} no reproduce lo reportado"

# ---------------------------------------------------------------- intervalos 90 %: Mondrian (M1) y adaptativo global (A1, gamma 0.1)
NV, GAM = 0.9, 0.1
a_nom, st = 1 - NV, 1 - NV
IV = {}
for t in TODOS:
    k = ORIG.index(t); kw = [ORIG.index(o) for o in range(t - 12, t)]
    mc, yc = MU[kw].ravel(), YY[kw].ravel()
    a1 = mle_alpha(yc, mc)
    sw = np.abs(yc - mc) / np.sqrt(mc + a1 * mc ** 2); cw = clase(mc)
    mu, y = MU[k], YY[k]
    sig = np.sqrt(mu + a1 * mu ** 2); cl = clase(mu)
    q_glob = qc(sw, NV)
    q_cls = np.array([qc(sw[cw == c], NV) if (cw == c).sum() >= 200 else q_glob for c in range(3)])
    m1 = intervalo(mu, sig, q_cls[cl])
    ag = float(np.clip(st, 0.001, 0.5))
    a1i = intervalo(mu, sig, qc(sw, 1 - ag))
    IV[t] = dict(m1=m1, a1=a1i)
    inc = ((y >= a1i[0]) & (y <= a1i[1])).astype(float)
    st = st + GAM * (a_nom - (1 - inc.mean()))

def cob_amp(og, m):
    cob = np.mean([((YY[ORIG.index(t)] >= IV[t][m][0]) & (YY[ORIG.index(t)] <= IV[t][m][1])).mean() for t in og])
    amp = np.mean([(IV[t][m][1] - IV[t][m][0]).mean() for t in og])
    return float(cob), float(amp)
chk = [("m1", TEST + VAL, 0.902, 1.389), ("m1", CONF, 0.911, 1.453), ("a1", TEST + VAL, 0.899, 1.338)]
for m, og, cob_rep, amp_rep in chk:
    cob, amp = cob_amp(og, m)
    print(f"{m} origenes {min(og)}-{max(og)}: cobertura {cob:.4f} (reportada {cob_rep}) | amplitud {amp:.3f} (reportada {amp_rep})")
    assert abs(cob - cob_rep) < 6e-4 and abs(amp - amp_rep) < 1.5e-3, f"{m} no reproduce lo reportado"

# ---------------------------------------------------------------- base de datos
def mes_obj(o):
    d = dt.date(2023, 1, 1); a, m = d.year + (d.month - 1 + (o - 35)) // 12, (d.month - 1 + (o - 35)) % 12 + 1
    return dt.date(a, m, 1)
def mes_ant(d): return dt.date(d.year - (d.month == 1), 12 if d.month == 1 else d.month - 1, 1)

c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"])
cur = c.cursor()
db = {(r[0], r[1]): r[2] for r in cur.execute("select mes_objetivo, codigo_subcircuito, y_obs from modelos.pronostico_subcircuito")}
malos = sum(1 for t in TODOS for j, cod in enumerate(IDS) if db.get((mes_obj(t), cod)) != YY[ORIG.index(t), j])
print("celdas cuyo observado difiere del que ya esta en la base:", malos)
assert malos == 0, "el mapeo origen-mes no coincide con la base"

cur.execute("drop table if exists modelos.pronostico_final cascade")
cur.execute("""create table modelos.pronostico_final (
  origen_mes date, mes_objetivo date, codigo_subcircuito text, mu_final double precision, mu_base double precision,
  p_al_menos_1_final double precision, p_al_menos_1_base double precision, p_al_menos_1_hurdle double precision,
  lo90_grupos double precision, hi90_grupos double precision, lo90_adaptativo double precision, hi90_adaptativo double precision,
  y_obs double precision, primary key (mes_objetivo, codigo_subcircuito))""")
with cur.copy("copy modelos.pronostico_final from stdin") as cp:
    for t in TODOS:
        mo = mes_obj(t); r = R[t]; k = ORIG.index(t)
        for j, cod in enumerate(IDS):
            cp.write_row((mes_ant(mo), mo, cod, float(r["mu_f"][j]), float(r["mu_a"][j]), float(r["p"][j]), float(r["p0"][j]), float(r["ph"][j]),
                          float(IV[t]["m1"][0][j]), float(IV[t]["m1"][1][j]), float(IV[t]["a1"][0][j]), float(IV[t]["a1"][1][j]), float(YY[k, j])))
cur.execute("comment on table modelos.pronostico_final is 'Modelo final PL (mezcla NB2 + dos etapas) con intervalos 90 por ciento conformales por grupos (M1) y adaptativo (A1_g0.1) sobre la media base A. Origenes 47-79 (2024-01 a 2026-09).'")
cur.execute("delete from modelos.corrida where nombre in ('modelo_final_PL','intervalos_conformales')")
def sha(f): return hashlib.sha256((OUT / f).read_bytes()).hexdigest()
cur.executemany("insert into modelos.corrida (nombre, descripcion, archivo_origen, sha256) values (%s,%s,%s,%s)", [
    ("modelo_final_PL", "Componentes A, B, C, pi, nu (sub_componentes.npz); PL recalculado y verificado contra combinacion_resultados.txt", "articulo_prediccion/output/sub_componentes.npz", sha("sub_componentes.npz")),
    ("modelo_final_PL", "Eleccion de PL y criterios L1-L3 (resultado de referencia de la verificacion)", "articulo_prediccion/output/combinacion_resultados.txt", sha("combinacion_resultados.txt")),
    ("intervalos_conformales", "Media base sobre la que se construyen M1 y A1_g0.1 (sub_mu.npz)", "articulo_prediccion/output/sub_mu.npz", sha("sub_mu.npz")),
    ("intervalos_conformales", "Cobertura y amplitud de referencia de la verificacion", "articulo_prediccion/output/conformal_resultados.txt", sha("conformal_resultados.txt"))])
c.commit()
print("filas cargadas:", cur.execute("select count(*) from modelos.pronostico_final").fetchone()[0])