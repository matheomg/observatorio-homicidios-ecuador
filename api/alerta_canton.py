"""Alerta trimestral por canton: ¿estara el canton en 'rojo' (tasa anualizada >= 40 por 100.000) el trimestre siguiente?

El corte de 40 (y el de 10 entre verde y ambar) son los del semaforo del estudio, fijados de antemano. La tasa se calcula con la
poblacion 2025 para todos los anios. El modelo (gradient boosting) se entrena con trimestres objetivo de 2016 hasta el anio anterior
al evaluado; el umbral de decision se elige en 2024 (maximo F1) y se aplica sin cambios a 2025 y 2026 (ene-sep).
Referencias: promedio de los ultimos 4 trimestres y tasa del trimestre anterior.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix, f1_score, precision_recall_fscore_support,
                             roc_auc_score, roc_curve)

VERDE, ROJO = 10.0, 40.0
FEATS = ["r0", "r2", "r4", "r8", "tend", "mx4", "lpob", "n4"]
ROLES = {2024: "validación (elige el umbral)", 2025: "prueba", 2026: "confirmación (ene–sep)"}
CORTES = (20, 30, 40, 60, 80)


def _gb():
    return HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=2.0, random_state=0)


def _umbral(y, s):
    qs = np.unique(np.quantile(s, np.linspace(0.05, 0.95, 181)))
    f1 = [precision_recall_fscore_support(y, s >= q, average="binary", zero_division=0)[2] for q in qs]
    return float(qs[int(np.argmax(f1))])


def _clases(r):
    return np.where(r >= ROJO, 2, np.where(r >= VERDE, 1, 0))


def _panel(cursor):
    cursor.execute("select canton_id cn, canton, poblacion_2025 p from api.v_cantones where poblacion_2025 > 0")
    cant = {r["cn"]: (r["canton"], float(r["p"])) for r in cursor.fetchall()}
    cursor.execute("select canton_id cn, (extract(year from fecha)*4 + extract(quarter from fecha) - 1)::int q, count(*) n from api.v_eventos group by 1,2")
    ev = pd.DataFrame(cursor.fetchall())
    qs = list(range(2014 * 4, 2026 * 4 + 3))
    M = ev.pivot_table(index="cn", columns="q", values="n", fill_value=0).reindex(columns=qs, fill_value=0)
    M = M[M.index.isin(cant)]
    P = np.array([cant[c][1] for c in M.index]); R = M.values / P[:, None] * 4 * 1e5
    filas = []
    for t in range(7, len(qs)):
        f = pd.DataFrame({"cn": M.index, "origen": qs[t], "r0": R[:, t], "r2": R[:, t - 1:t + 1].mean(1), "r4": R[:, t - 3:t + 1].mean(1), "r8": R[:, t - 7:t + 1].mean(1),
                          "tend": R[:, t - 1:t + 1].mean(1) - R[:, t - 3:t - 1].mean(1), "mx4": R[:, t - 3:t + 1].max(1), "lpob": np.log(P), "n4": M.values[:, t - 3:t + 1].sum(1)})
        if t + 1 < len(qs):
            f["q"] = qs[t + 1]; f["anio"] = qs[t + 1] // 4; f["yr"] = R[:, t + 1]; f["yn"] = M.values[:, t + 1]
        filas.append(f)
    D = pd.concat(filas, ignore_index=True)
    return D, {c: cant[c][0] for c in cant}, qs


def _boot_auc(g, B, rng):
    idx = {c: x.index.values for c, x in g.groupby("cn")}; claves = list(idx); a, b = [], []
    for _ in range(B):
        pick = np.concatenate([idx[c] for c in rng.choice(claves, len(claves))]); gg = g.loc[pick]
        if gg.y.nunique() < 2: continue
        a.append(roc_auc_score(gg.y, gg.s)); b.append(roc_auc_score(gg.y, gg.r4))
    a, b = np.array(a), np.array(b)
    ic = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    return {"modelo": ic(a), "regla": ic(b), "diferencia": ic(a - b)}


def _metricas(y, s, u, roc=False):
    pred = (s >= u).astype(int); pr, rc, f1, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    out = {"umbral": round(float(u), 3), "auc": round(float(roc_auc_score(y, s)), 3), "pr_auc": round(float(average_precision_score(y, s)), 3), "precision": round(float(pr), 3),
           "recall": round(float(rc), 3), "especificidad": round(float(tn / (tn + fp)), 3), "f1": round(float(f1), 3), "exactitud": round(float((tp + tn) / len(y)), 3),
           "matriz": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}}
    if roc:
        fpr, tpr, _ = roc_curve(y, s); paso = max(1, len(fpr) // 60)
        out["roc"] = [[round(float(a), 4), round(float(b), 4)] for a, b in zip(fpr[::paso], tpr[::paso])]
    return out


def alerta_canton(cursor, B=300):
    D, nombres, qs = _panel(cursor)
    D = D.copy(); D["y"] = (D.yr >= ROJO).astype(int); D["y3"] = _clases(D.yr.fillna(0)); obs = D[D.yr.notna()].copy()
    def entrenar(Y, y="y"):
        tr = obs[(obs.anio < Y) & (obs.anio >= 2016)]; return _gb().fit(tr[FEATS], tr[y])
    m24 = entrenar(2024); v = obs[obs.anio == 2024]
    u = _umbral(v.y, m24.predict_proba(v[FEATS])[:, 1]); ub = _umbral(v.y, v.r4.values)
    rng = np.random.default_rng(0); anios = []
    for a in (2024, 2025, 2026):
        g = obs[obs.anio == a].reset_index(drop=True); m = entrenar(a); g["s"] = m.predict_proba(g[FEATS])[:, 1]
        fila = {"anio": a, "rol": ROLES[a], "n": int(len(g)), "trimestres": int(g.q.nunique()), "tasa_rojo": round(float(g.y.mean()), 3), "ic_auc": _boot_auc(g, B, rng), "modelos": {
            "modelo": {"nombre": "Modelo", **_metricas(g.y, g.s.values, u, True)},
            "regla": {"nombre": "Promedio de 12 meses", **_metricas(g.y, g.r4.values, ub, True)},
            "anterior": {"nombre": "Trimestre anterior", **_metricas(g.y, g.r0.values, ROJO)}}}
        fila["exactitud_siempre_no"] = round(float(1 - g.y.mean()), 3)
        # tres clases
        m3 = entrenar(a, "y3"); p3 = m3.predict(g[FEATS])
        fila["tres_clases"] = {"modelo": {"exactitud": round(float(accuracy_score(g.y3, p3)), 3), "f1_macro": round(float(f1_score(g.y3, p3, average="macro")), 3), "matriz": confusion_matrix(g.y3, p3, labels=[0, 1, 2]).tolist()},
                               "anterior": {"exactitud": round(float(accuracy_score(g.y3, _clases(g.r0.values))), 3), "f1_macro": round(float(f1_score(g.y3, _clases(g.r0.values), average="macro")), 3)},
                               "regla": {"exactitud": round(float(accuracy_score(g.y3, _clases(g.r4.values))), 3), "f1_macro": round(float(f1_score(g.y3, _clases(g.r4.values), average="macro")), 3)}}
        # ranking con capacidad fija
        rk = {}
        for k in (10, 20):
            rk[str(k)] = {}
            for nom, col in (("modelo", "s"), ("anterior", "r0"), ("regla", "r4"), ("poblacion", "lpob")):
                rk[str(k)][nom] = round(100 * float(np.mean([x.sort_values(col, ascending=False).head(k).yn.sum() / max(1, x.yn.sum()) for _, x in g.groupby("q")])), 1)
        fila["ranking"] = rk
        anios.append(fila)
    # sensibilidad al corte
    sens = []
    for corte in CORTES:
        fila = {"corte": corte, "anios": {}}
        obs["yy"] = (obs.yr >= corte).astype(int); uu = None
        for a in (2024, 2025, 2026):
            tr = obs[(obs.anio < a) & (obs.anio >= 2016)]; mm = _gb().fit(tr[FEATS], tr.yy); g = obs[obs.anio == a]; s = mm.predict_proba(g[FEATS])[:, 1]
            if a == 2024: uu = _umbral(g.yy, s); continue
            f1 = precision_recall_fscore_support(g.yy, s >= uu, average="binary", zero_division=0)[2]
            fila["anios"][str(a)] = {"tasa_base": round(float(g.yy.mean()), 3), "auc": round(float(roc_auc_score(g.yy, s)), 3), "auc_regla": round(float(roc_auc_score(g.yy, g.r4)), 3), "f1": round(float(f1), 3)}
        sens.append(fila)
    # trimestre siguiente (sin resultado observado todavia)
    ult = D[D.origen == qs[-1]].copy(); mf = _gb().fit(obs[obs.anio >= 2016][FEATS], obs[obs.anio >= 2016].y); ult["p"] = mf.predict_proba(ult[FEATS])[:, 1]
    ult["canton"] = ult.cn.map(nombres); top = ult.sort_values("p", ascending=False).head(15)
    proximo = [{"canton_id": r.cn, "canton": r.canton, "prob_rojo": round(float(r.p), 3), "tasa_ultimo_trimestre": round(float(r.r0), 1)} for r in top.itertuples()]
    return {"evento": "Tasa anualizada de homicidios del cantón de 40 o más por 100.000 habitantes en el trimestre siguiente (rojo del semáforo)", "unidad": "cantón-trimestre",
            "cortes": {"verde": VERDE, "rojo": ROJO}, "cantones": int(D.cn.nunique()), "umbral_elegido_en": 2024, "anios": anios, "sensibilidad": sens,
            "proximo_trimestre": {"etiqueta": "octubre–diciembre de 2026", "cantones_en_riesgo": proximo, "n_rojo_esperado": round(float(ult.p.sum()), 1)}}
