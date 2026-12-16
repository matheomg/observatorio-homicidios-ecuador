import sys, pickle, glob, numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
from sklearn.metrics import roc_auc_score, brier_score_loss, f1_score, mean_squared_error, mean_absolute_error, r2_score
D = SAL = (__import__("pathlib").Path(__file__).resolve().parents[1] / "salidas").as_posix() + "/"
FACTOR = sys.argv[1] if len(sys.argv) > 1 else "1.401"
MOD = ["Regresión logística (ridge)", "Vecinos más cercanos (KNN)", "Bosque aleatorio", "Boosting de gradiente"]
rng = np.random.default_rng(2026)
corto = {"Regresión logística (ridge)": "Logit ridge", "Vecinos más cercanos (KNN)": "KNN", "Bosque aleatorio": "Bosque", "Boosting de gradiente": "Boosting"}

def met(df, y, col, esquema, anios):
    s = df[df.anio.isin(anios)]
    if col == "R1": p = s["R1"].values; yh = p.astype(int)
    elif col == "R0": p = s["R0"].values; yh = np.zeros(len(s), int)
    else: p = s[col + "|" + esquema].values; yh = (p >= s[col + "|" + esquema + "_u"].values).astype(int)
    yy = s[y].values.astype(int)
    fp = int(((yh == 1) & (yy == 0)).sum()); fn = int(((yh == 0) & (yy == 1)).sum())
    return {"AUC": roc_auc_score(yy, p), "Brier": brier_score_loss(yy, p), "F1": f1_score(yy, yh), "Exact.": float((yh == yy).mean()), "FP": fp, "FN": fn, "n": len(s)}

def boot_dif(df, y, a, b, anios, B=500):
    """a y b = (col, esquema); diferencia de Brier y AUC (a - b) remuestreando cantones."""
    s = df[df.anio.isin(anios)].reset_index(drop=True); ids = s.canton_id.unique(); idx = {c: np.flatnonzero((s.canton_id == c).values) for c in ids}
    def pred(col, es): return (s["R1"].values if col == "R1" else s[col + "|" + es].values)
    pa, pb, yy = pred(*a), pred(*b), s[y].values.astype(int); db, da = [], []
    for _ in range(B):
        r = np.concatenate([idx[c] for c in rng.choice(ids, len(ids))])
        if yy[r].min() == yy[r].max(): continue
        db.append(brier_score_loss(yy[r], pa[r]) - brier_score_loss(yy[r], pb[r])); da.append(roc_auc_score(yy[r], pa[r]) - roc_auc_score(yy[r], pb[r]))
    f = lambda v: (float(np.mean(v)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
    return {"ΔBrier": f(db), "ΔAUC": f(da)}

salida = {}
for y in ("y2", "y1"):
    P = pickle.load(open(D + f"rod_{y}_{FACTOR}.pkl", "rb")); df = P["preds"]
    print(f"\n================ {y} ================")
    for etiqueta, anios in (("2023-2024 (comparable con el cuaderno)", (2023, 2024)), ("2023-2025 (con 2025)", (2023, 2024, 2025)), ("solo 2025", (2025,)), ("solo 2024", (2024,)), ("solo 2023", (2023,))):
        filas = {"R0 tasa base": met(df, y, "R0", None, anios), "R1 persistencia": met(df, y, "R1", None, anios)}
        for m in MOD:
            filas[corto[m] + " (estático)"] = met(df, y, m, "est", anios); filas[corto[m] + " (origen móvil)"] = met(df, y, m, "rod", anios)
        t = pd.DataFrame(filas).T; t["positivos %"] = round(100 * df[df.anio.isin(anios)][y].mean(), 1)
        print(f"\n--- Prueba {etiqueta}; positivos {t['positivos %'].iloc[0]} % ---"); print(t.drop(columns="positivos %").round(3).to_string())
        salida[(y, etiqueta)] = t
    # replicación del cuaderno
    nbk = pd.read_csv(SAL + f"clasificacion_{y}.csv", index_col=0)
    print("\nReplicación (estático 2023-24) frente a la tabla del cuaderno, AUC / Brier / F1:")
    for m in MOD:
        a = met(df, y, m, "est", (2023, 2024)); b = nbk.loc[m]; print(f"  {corto[m]:12s} réplica {a['AUC']:.3f} {a['Brier']:.3f} {a['F1']:.2f} | cuaderno {b['AUC']:.3f} {b['Brier']:.3f} {b['F1']:.2f}")
    print("\nIntervalos (remuestreo de cantones), diferencia de Brier y AUC; negativo en Brier = mejor el primero:")
    for anios, et in (((2023, 2024), "2023-24"), ((2023, 2024, 2025), "2023-25")):
        for m in ("Regresión logística (ridge)", "Boosting de gradiente"):
            r1 = boot_dif(df, y, (m, "rod"), ("R1", None), anios); r2 = boot_dif(df, y, (m, "rod"), (m, "est"), anios)
            f = lambda d: f"ΔBrier {d['ΔBrier'][0]:+.4f} [{d['ΔBrier'][1]:+.4f}; {d['ΔBrier'][2]:+.4f}] | ΔAUC {d['ΔAUC'][0]:+.4f} [{d['ΔAUC'][1]:+.4f}; {d['ΔAUC'][2]:+.4f}]"
            print(f"  {et} {corto[m]:12s} móvil−persistencia: {f(r1)}\n  {et} {corto[m]:12s} móvil−estático:      {f(r2)}")
pickle.dump(salida, open(D + "resumen_rod.pkl", "wb"))

# ---------------- regresión
R = pickle.load(open(D + f"rod_reg_{FACTOR}.pkl", "rb"))
for etiqueta, df in R.items():
    print(f"\n================ Regresión, {etiqueta} ================")
    for nom, anios in (("2023-2024", (2023, 2024)), ("2023-2025", (2023, 2024, 2025)), ("solo 2025", (2025,))):
        s = df[df.anio.isin(anios)]; filas = {}
        cols = ["Persistencia", "Media móvil 3 años"] + [m + "|" + e for m in ("Mínimos cuadrados (OLS)", "Ridge", "Lasso", "Bosque aleatorio", "Boosting de gradiente") for e in ("est", "rod")]
        for c in cols:
            p = s[c].values; filas[c.replace("|est", " (estático)").replace("|rod", " (origen móvil)")] = {"RMSE": float(np.sqrt(mean_squared_error(s.ly, p))), "R²": float(r2_score(s.ly, p)), "MAE tasa": float(mean_absolute_error(s.tasa_sig, np.expm1(p)))}
        print(f"\n--- {nom} ---"); print(pd.DataFrame(filas).T.round(3).to_string())
