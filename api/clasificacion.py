"""Clasificacion binaria: ¿habra al menos un homicidio el proximo mes en el subcircuito?

Usa los pronosticos ya guardados en `modelos.pronostico_final` (probabilidad del modelo final) y la regla simple
'promedio de homicidios de los ultimos 12 meses' (`modelos.pronostico_subcircuito.media_12m`) como referencia.
El umbral de decision se elige en 2024 (maximiza F1) y se aplica sin cambios a 2025 (prueba) y 2026 (confirmacion).
"""
import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, precision_recall_fscore_support,
                             roc_auc_score, roc_curve)

MODELOS = {"modelo": ("Modelo final", "p"), "base": ("Promedio de 12 meses", "media_12m")}
ROLES = {2024: "validación (elige el umbral)", 2025: "prueba", 2026: "confirmación (ene–sep)"}


def _umbral(y, s):
    qs = np.unique(np.quantile(s, np.linspace(0.05, 0.95, 91)))
    f1 = [precision_recall_fscore_support(y, s >= q, average="binary", zero_division=0)[2] for q in qs]
    return float(qs[int(np.argmax(f1))])


def _boot(g, B, rng):
    """AUC de cada modelo y su diferencia, remuestreando subcircuitos completos."""
    idx = {s: x.index.values for s, x in g.groupby("codigo_subcircuito")}; claves = list(idx)
    a, b = [], []
    for _ in range(B):
        pick = np.concatenate([idx[s] for s in rng.choice(claves, len(claves))]); gg = g.loc[pick]
        a.append(roc_auc_score(gg.y, gg.p)); b.append(roc_auc_score(gg.y, gg.media_12m))
    a, b = np.array(a), np.array(b)
    ic = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    return {"modelo": ic(a), "base": ic(b), "diferencia": ic(a - b)}


def alerta_mensual(cursor, B=200):
    cursor.execute("""select f.mes_objetivo, f.codigo_subcircuito, f.p_al_menos_1_final p, f.y_obs, s.media_12m
                       from modelos.pronostico_final f join modelos.pronostico_subcircuito s using (origen_mes, mes_objetivo, codigo_subcircuito)""")
    d = pd.DataFrame(cursor.fetchall())
    d["anio"] = pd.to_datetime(d.mes_objetivo).dt.year; d["y"] = (d.y_obs.astype(float) >= 1).astype(int)
    for c in ("p", "media_12m"): d[c] = d[c].astype(float)
    val = d[d.anio == 2024]
    umb = {k: _umbral(val.y, val[col]) for k, (_, col) in MODELOS.items()}
    rng = np.random.default_rng(0)
    anios = []
    for a in (2024, 2025, 2026):
        g = d[d.anio == a].reset_index(drop=True); ic = _boot(g, B, rng); fila = {"anio": a, "rol": ROLES[a], "n": int(len(g)), "tasa_positivos": round(float(g.y.mean()), 3), "modelos": {}, "ic_auc": ic}
        for k, (nombre, col) in MODELOS.items():
            s = g[col].values; pred = (s >= umb[k]).astype(int)
            pr, rc, f1, _ = precision_recall_fscore_support(g.y, pred, average="binary", zero_division=0)
            tn, fp, fn, tp = confusion_matrix(g.y, pred).ravel()
            fpr, tpr, _ = roc_curve(g.y, s); paso = max(1, len(fpr) // 60)
            fila["modelos"][k] = {"nombre": nombre, "umbral": round(umb[k], 3), "auc": round(float(roc_auc_score(g.y, s)), 3),
                                  "pr_auc": round(float(average_precision_score(g.y, s)), 3), "precision": round(float(pr), 3), "recall": round(float(rc), 3),
                                  "especificidad": round(float(tn / (tn + fp)), 3), "f1": round(float(f1), 3), "exactitud": round(float((tp + tn) / len(g)), 3),
                                  "brier": round(float(brier_score_loss(g.y, np.clip(s, 0, 1))), 4) if k == "modelo" else None,
                                  "matriz": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
                                  "roc": [[round(float(x), 4), round(float(y), 4)] for x, y in zip(fpr[::paso], tpr[::paso])]}
        fila["exactitud_siempre_no"] = round(float(1 - g.y.mean()), 3)
        anios.append(fila)
    return {"evento": "Al menos un homicidio en el subcircuito el mes siguiente", "unidad": "subcircuito-mes", "umbral_elegido_en": 2024, "anios": anios}
