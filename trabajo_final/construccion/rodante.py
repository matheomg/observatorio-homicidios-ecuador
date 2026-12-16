"""Evaluación con origen móvil, con 2025 como tercer año de prueba (objetivo de 2026 anualizado).
Uso: python rodante.py y1|y2|reg [factor_anualizacion]
Reutiliza las funciones del cuaderno (se ejecutan sus celdas de definiciones)."""
import sys, os, time, warnings, pickle
warnings.filterwarnings("ignore")
import nbformat, numpy as np, pandas as pd

MODO = sys.argv[1]
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
nb = nbformat.read("trabajo_final.ipynb", as_version=4)
celdas = {i: c.source for i, c in enumerate(nb.cells) if c.cell_type == "code"}
ns = {"display": lambda *a, **k: None, "__name__": "__main__"}
def correr(i, hasta=None):
    s = celdas[i]
    if hasta: s = s.split(hasta)[0]
    exec(compile(s, f"celda{i}", "exec"), ns)
for i in (2, 4, 6, 14): correr(i)
correr(32, hasta="res = {}")
correr(39, hasta="X_SIN_NAC =")
g = ns
pan, panel, aristas, eventos = g["pan"], g["panel"], g["aristas"], g["eventos"]
X_TODAS, NACIONAL = g["X_TODAS"], g["NACIONAL"]; X_SIN_NAC = [x for x in X_TODAS if x not in NACIONAL]

# ---- panel extendido con 2026 anualizado (solo sirve como desenlace de t = 2025)
FACTOR = float(sys.argv[2]) if len(sys.argv) > 2 else 1 / 0.7138      # 1/(parte media de ene-sep en el total anual, 2021-2025)
e26 = eventos[eventos.anio == 2026].groupby("canton_id").size()
p25 = panel[panel.anio == 2025].copy(); p26 = p25.copy(); p26["anio"] = 2026
p26["hom_total"] = (p26.canton_id.map(e26).fillna(0) * FACTOR).round().astype(p25.hom_total.dtype)
pan_e = g["construir_panel"](pd.concat([panel, p26], ignore_index=True), aristas)
print(f"[{MODO}] factor de anualización {FACTOR:.3f}; homicidios 2026 anualizados: {int(p26.hom_total.sum())}; filas t=2025: {int((pan_e.anio == 2025).sum())}", flush=True)

ANIOS = (2023, 2024, 2025)
fabricar_clf, GRID_CLF, MODELOS_CLF = g["fabricar_clf"], g["GRID_CLF"], g["MODELOS_CLF"]
fabricar_reg, GRID_REG, MODELOS_REG = g["fabricar_reg"], g["GRID_REG"], g["MODELOS_REG"]
buscar_hp, umbral_f1, metricas_reg = g["buscar_hp"], g["umbral_f1"], g["metricas_reg"]

def cv_anios(T, tr): return [a for a in (T - 4, T - 3, T - 2, T - 1) if a > tr.anio.min()]

if MODO in ("y1", "y2"):
    obj = MODO; base = "alto" if obj == "y2" else "alto1"
    d = pan_e.dropna(subset=X_TODAS + [obj]).copy()
    filas, info = [], {}
    fijo = {}                                   # modelos ajustados con t <= 2022 (protocolo estático del cuaderno)
    for T in ANIOS:
        tr, te = d[d.anio < T].reset_index(drop=True), d[d.anio == T].reset_index(drop=True)
        o = te[["canton_id", "anio", obj, base]].copy(); o["R0"] = tr[obj].mean(); o["R1"] = te[base].values
        print(f"[{MODO}] T={T}: entrenamiento {len(tr)} filas (t<{T}), prueba {len(te)}, positivos prueba {te[obj].mean():.3f}", flush=True)
        for nombre in MODELOS_CLF:
            t0 = time.time()
            punt, hp, oof = buscar_hp(tr, X_TODAS, obj, fabricar_clf, nombre, GRID_CLF[nombre], "clf", cv_anios(T, tr))
            ok = ~np.isnan(oof); u = umbral_f1(tr[obj].values[ok], oof[ok])
            m = fabricar_clf(nombre, **hp).fit(tr[X_TODAS], tr[obj])
            o[nombre + "|rod"] = m.predict_proba(te[X_TODAS])[:, 1]; o[nombre + "|rod_u"] = u
            if T == 2023: fijo[nombre] = (m, u, hp)
            m0, u0, _ = fijo[nombre]
            o[nombre + "|est"] = m0.predict_proba(te[X_TODAS])[:, 1]; o[nombre + "|est_u"] = u0
            info[(T, nombre)] = {"hp": hp, "umbral": round(u, 2), "seg": round(time.time() - t0)}
            print(f"[{MODO}] T={T} {nombre}: hp={hp} umbral={u:.2f} ({time.time()-t0:.0f} s)", flush=True)
        filas.append(o)
    pickle.dump({"preds": pd.concat(filas, ignore_index=True), "info": info, "factor": FACTOR}, open(rf"salidas/rod_{MODO}_{FACTOR:.3f}.pkl", "wb"))
    print(f"[{MODO}] LISTO", flush=True)

else:   # regresión
    out = {}
    for etiqueta, X in (("sin nivel nacional", X_SIN_NAC), ("con nivel nacional", X_TODAS)):
        d = pan_e.dropna(subset=X + ["tasa_sig"]).copy(); d["ly"] = np.log1p(d.tasa_sig)
        filas = []; fijo = {}
        for T in ANIOS:
            tr, te = d[d.anio < T].reset_index(drop=True), d[d.anio == T].reset_index(drop=True)
            pr = te[["canton_id", "anio", "ly", "tasa_sig"]].copy(); pr["Persistencia"], pr["Media móvil 3 años"] = np.log1p(te.tasa), np.log1p(te.ma3)
            for nombre in MODELOS_REG:
                punt, hp, _ = buscar_hp(tr, X, "ly", fabricar_reg, nombre, GRID_REG[nombre], "reg", cv_anios(T, tr))
                m = fabricar_reg(nombre, **hp).fit(tr[X], tr.ly); pr[nombre + "|rod"] = m.predict(te[X])
                if T == 2023: fijo[nombre] = m
                pr[nombre + "|est"] = fijo[nombre].predict(te[X])
                print(f"[reg {etiqueta}] T={T} {nombre}: {hp}", flush=True)
            filas.append(pr)
        out[etiqueta] = pd.concat(filas, ignore_index=True)
    pickle.dump(out, open(rf"salidas/rod_reg_{FACTOR:.3f}.pkl", "wb"))
    print("[reg] LISTO", flush=True)
