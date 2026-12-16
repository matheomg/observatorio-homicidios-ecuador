M(r'''
## 4. Modelización supervisada

### 4.1 Protocolo de evaluación

- **Unidad y estructura.** Cada fila es un cantón en el año *t*; la información es jerárquica (cantones dentro de provincias) y temporal. **Nunca se mezclan años al azar.**
- **Partición temporal (≈ 70 / 15 / 15 en años de predicción).** Entrenamiento: *t* = 2016-2021 (6 años); validación: *t* = 2022; prueba: *t* = 2023-2024 (2 años, sin tocar hasta el final). Con solo nueve años de predicción posibles, la granularidad anual impide una proporción exacta; las proporciones reales de filas se imprimen abajo.
- **Selección de hiperparámetros.** Validación cruzada temporal de **ventana expansiva** sobre *t* = 2019, 2020, 2021 y 2022: cada pliegue entrena con los años anteriores y valida en el siguiente. Criterio: Brier (clasificación; Brier, 1950) o RMSE (regresión). Los pliegues usan solo años ≤ 2022.
- **Umbral de decisión.** Se elige con las predicciones de validación (máximo F1) y se aplica sin cambios a la prueba.
- **Evaluación final.** Los modelos se reajustan con *t* ≤ 2022 y se evalúan en *t* = 2023-2024.
- **Condiciones equivalentes.** Mismas filas, mismas variables, misma validación y misma semilla para todos los modelos.
- **Líneas base.** R0: proporción de positivos del entrenamiento. R1: persistencia (el régimen del año *t* se repite). Un modelo solo es útil si supera a R1.
''')

C(r'''
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression, LinearRegression, Ridge, Lasso
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import (RandomForestClassifier, RandomForestRegressor, HistGradientBoostingClassifier, HistGradientBoostingRegressor)
from sklearn.metrics import (roc_auc_score, average_precision_score, brier_score_loss, accuracy_score, precision_score, recall_score, f1_score,
                             confusion_matrix, roc_curve, mean_squared_error, mean_absolute_error, r2_score)

MODELOS_CLF = ["Regresión logística (ridge)", "Vecinos más cercanos (KNN)", "Bosque aleatorio", "Boosting de gradiente"]
R0, R1 = "Línea base R0 (tasa base)", "Línea base R1 (persistencia)"

def fabricar_clf(nombre, **hp):
    """Construye un clasificador. El escalado vive dentro del Pipeline: se ajusta solo con los datos de entrenamiento."""
    if nombre == MODELOS_CLF[0]:
        return make_pipeline(StandardScaler(), LogisticRegression(C=hp.get("C", 1.0), class_weight=hp.get("cw"), max_iter=3000))
    if nombre == MODELOS_CLF[1]:
        return make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=hp.get("k", 25), weights="distance"))
    if nombre == MODELOS_CLF[2]:
        return RandomForestClassifier(n_estimators=300, max_depth=hp.get("max_depth", 6), min_samples_leaf=hp.get("min_samples_leaf", 20),
                                      class_weight=hp.get("cw"), random_state=SEMILLA, n_jobs=-1)
    return HistGradientBoostingClassifier(learning_rate=.05, max_iter=hp.get("max_iter", 150), max_depth=hp.get("max_depth", 3),
                                          min_samples_leaf=20, l2_regularization=2.0, random_state=SEMILLA)

GRID_CLF = {MODELOS_CLF[0]: [{"C": c} for c in (.01, .1, 1, 10)],
            MODELOS_CLF[1]: [{"k": k} for k in (10, 25, 50)],
            MODELOS_CLF[2]: [{"max_depth": d, "min_samples_leaf": m} for d in (4, 6, 8) for m in (10, 20)],
            MODELOS_CLF[3]: [{"max_depth": d, "max_iter": i} for d in (2, 3, 4) for i in (100, 200)]}

def pliegues_temporales(d, anios):
    """Ventana expansiva: entrena con los años anteriores al pliegue y valida en el año del pliegue."""
    return [(np.flatnonzero((d.anio < a).values), np.flatnonzero((d.anio == a).values)) for a in anios]

def buscar_hp(d, X, objetivo, fabricar, nombre, grid, tipo, anios_val):
    """Búsqueda de hiperparámetros con validación cruzada temporal. Devuelve (puntaje, hp, predicciones fuera de muestra)."""
    plie, mejor = pliegues_temporales(d, anios_val), None
    for hp in grid:
        oof = np.full(len(d), np.nan)
        for itr, iva in plie:
            m = fabricar(nombre, **hp).fit(d.iloc[itr][X], d.iloc[itr][objetivo])
            oof[iva] = m.predict_proba(d.iloc[iva][X])[:, 1] if tipo == "clf" else m.predict(d.iloc[iva][X])
        ok = ~np.isnan(oof); y = d[objetivo].values[ok]
        punt = brier_score_loss(y, oof[ok]) if tipo == "clf" else float(np.sqrt(mean_squared_error(y, oof[ok])))
        if mejor is None or punt < mejor[0]:
            mejor = (punt, hp, oof)
    return mejor

def umbral_f1(y, p):
    """Umbral que maximiza el F1 (se calcula con datos de validación)."""
    g = np.arange(.05, .96, .01)
    return float(g[int(np.argmax([f1_score(y, p >= u) for u in g]))])

def aciertos_top(df, col, objetivo, k=10):
    """Aciertos entre los k cantones con mayor probabilidad cada año (desempate aleatorio con semilla)."""
    tot = 0
    for _, s in df.groupby("anio"):
        r = s[col].values + RNG.uniform(0, 1e-9, len(s)); tot += s[objetivo].values[np.argsort(-r)[:k]].sum()
    return int(tot)

def metricas_clf(df, col, objetivo, umbral):
    y, p = df[objetivo].values, df[col].values; yh = (p >= umbral).astype(int)
    vn, fp, fn, vp = confusion_matrix(y, yh, labels=[0, 1]).ravel()
    return {"AUC": roc_auc_score(y, p) if len(np.unique(p)) > 1 else .5, "AUC-PR": average_precision_score(y, p), "Brier": brier_score_loss(y, p),
            "Exactitud": accuracy_score(y, yh), "Precisión": precision_score(y, yh, zero_division=0), "Exhaustividad": recall_score(y, yh),
            "F1": f1_score(y, yh), "VN": vn, "FP": fp, "FN": fn, "VP": vp, "Aciertos top-10": aciertos_top(df, col, objetivo), "Umbral": round(umbral, 2)}

def correr_clasificacion(p, objetivo, X, anios_val=(2019, 2020, 2021, 2022), anios_test=(2023, 2024)):
    """Ajusta todos los modelos con el mismo protocolo y evalúa en los años de prueba."""
    base = "alto" if objetivo == "y2" else "alto1"
    d = p.dropna(subset=X + [objetivo]).copy()
    tr, te = d[d.anio <= max(anios_val)].reset_index(drop=True), d[d.anio.isin(anios_test)].reset_index(drop=True)
    preds = te[["canton_id", "anio", objetivo, base]].copy()
    preds[R0], preds[R1] = tr[objetivo].mean(), te[base].values
    filas = {R0: {"Brier validación": np.nan, **metricas_clf(preds, R0, objetivo, .5)}, R1: {"Brier validación": np.nan, **metricas_clf(preds, R1, objetivo, .5)}}
    hps, modelos = {}, {}
    for nombre in MODELOS_CLF:
        with medir(f"Clasificación {objetivo}: {nombre} (búsqueda + ajuste final)"):
            punt, hp, oof = buscar_hp(tr, X, objetivo, fabricar_clf, nombre, GRID_CLF[nombre], "clf", anios_val)
            ok = ~np.isnan(oof); u = umbral_f1(tr[objetivo].values[ok], oof[ok])
            m = fabricar_clf(nombre, **hp).fit(tr[X], tr[objetivo]); preds[nombre] = m.predict_proba(te[X])[:, 1]
        filas[nombre] = {"Brier validación": punt, **metricas_clf(preds, nombre, objetivo, u)}; hps[nombre] = hp; modelos[nombre] = m
    tabla = pd.DataFrame(filas).T
    return {"tabla": tabla, "preds": preds, "hps": hps, "modelos": modelos, "tr": tr, "te": te, "objetivo": objetivo, "X": X,
            "filas": (len(tr), int((d.anio == 2022).sum()), len(te))}

def bootstrap_dif(preds, objetivo, a, b, B=500):
    """Diferencia (a - b) de Brier y de AUC con intervalo de 95 % por remuestreo de cantones."""
    idx = {c: np.flatnonzero(preds.canton_id.values == c) for c in preds.canton_id.unique()}; cs = list(idx)
    y, pa, pb = preds[objetivo].values, preds[a].values, preds[b].values; o = []
    for _ in range(B):
        i = np.concatenate([idx[c] for c in RNG.choice(cs, len(cs))])
        o.append((brier_score_loss(y[i], pa[i]) - brier_score_loss(y[i], pb[i]), roc_auc_score(y[i], pa[i]) - roc_auc_score(y[i], pb[i])))
    o = np.array(o); return {"ΔBrier": o[:, 0].mean(), "IC ΔBrier": tuple(np.percentile(o[:, 0], [2.5, 97.5]).round(4)),
                             "ΔAUC": o[:, 1].mean(), "IC ΔAUC": tuple(np.percentile(o[:, 1], [2.5, 97.5]).round(4))}
''')

M(r'''
### 4.2 Clasificación: ¿qué cantones estarán en régimen alto?

Modelos: regresión logística con penalización ridge, vecinos más cercanos, bosque aleatorio (Breiman, 2001) y boosting de gradiente (Friedman, 2001). Se corre el mismo protocolo para los dos objetivos: `y2` (pre-especificado) e `y1` (sensibilidad, sin traslape con el año *t*).
''')

C(r'''
res = {}
for obj, etiqueta in [("y2", "y2: régimen alto en (t, t+1), objetivo pre-especificado"), ("y1", "y1: tasa de t+1 ≥ 10 por 100.000, sensibilidad")]:
    res[obj] = correr_clasificacion(pan, obj, X_TODAS)
    r = res[obj]; a, b, c = r["filas"]
    print(f"\n=== {etiqueta} ===\nFilas: entrenamiento {a} ({100*a/(a+b+c):.0f} %), validación 2022 {b} ({100*b/(a+b+c):.0f} %), prueba 2023-2024 {c} ({100*c/(a+b+c):.0f} %)  "
          f"| positivos en prueba: {r['te'][obj].mean():.1%}")
    print("Hiperparámetros elegidos:", {k.split(" (")[0]: v for k, v in r["hps"].items()})
    display(r["tabla"].round(3))
    r["tabla"].to_csv(SAL / f"clasificacion_{obj}.csv")
''')

C(r'''
# Intervalos para las diferencias frente a las referencias (remuestreo de cantones)
ic = []
for obj in ("y2", "y1"):
    r = res[obj]; mejor = r["tabla"].loc[MODELOS_CLF, "Brier validación"].idxmin()   # el mejor se elige con validación, nunca con la prueba
    for ref in (R1, MODELOS_CLF[0]):
        for m in MODELOS_CLF:
            if m == ref: continue
            ic.append({"objetivo": obj, "modelo": m, "referencia": ref.split(" (")[0], **bootstrap_dif(r["preds"], obj, m, ref)})
    r["mejor"] = mejor
ic = pd.DataFrame(ic); ic.to_csv(SAL / "clasificacion_intervalos.csv", index=False)
print("Mejor modelo según la validación:", {o: res[o]["mejor"] for o in res})
display(ic[ic.referencia.isin(["Línea base R1", "Regresión logística"])].round(4).sort_values(["objetivo", "referencia", "modelo"]))
RESUMEN["clasificacion"] = {o: {"tabla": res[o]["tabla"].round(4).reset_index().rename(columns={"index": "modelo"}).to_dict("records"), "mejor": res[o]["mejor"],
                                "hps": {k: v for k, v in res[o]["hps"].items()}} for o in res}
RESUMEN["clasificacion_ic"] = ic.round(4).astype(str).to_dict("records")
''')

C(r'''
fig, ax = plt.subplots(1, 3, figsize=(14, 4))
r = res["y2"]; y = r["preds"].y2.values
colores = ["#7a7a7a", "#6a8f4e", "#3b6ea5", "#b5532a"]
for m, c in zip(MODELOS_CLF, colores):
    f, t, _ = roc_curve(y, r["preds"][m]); ax[0].plot(f, t, color=c, label=f"{m.split(' (')[0]} (AUC {roc_auc_score(y, r['preds'][m]):.2f})")
f, t, _ = roc_curve(y, r["preds"][R1]); ax[0].plot(f, t, "--", color="k", label=f"Persistencia R1 (AUC {roc_auc_score(y, r['preds'][R1]):.2f})")
ax[0].plot([0, 1], [0, 1], ":", color="#999"); ax[0].set_xlabel("Falsos positivos / negativos reales"); ax[0].set_ylabel("Verdaderos positivos / positivos reales"); ax[0].set_title("Curvas ROC, prueba 2023-2024 (y2)"); ax[0].legend(fontsize=7.5)
mj = r["mejor"]; q = pd.qcut(r["preds"][mj].rank(method="first"), 10, labels=False)
cal = r["preds"].groupby(q).agg(pred=(mj, "mean"), obs=("y2", "mean")); ax[1].plot(cal.pred, cal.obs, "o-", color="#b5532a"); ax[1].plot([0, 1], [0, 1], ":", color="#999")
ax[1].set_xlabel("Probabilidad predicha (media del decil)"); ax[1].set_ylabel("Frecuencia observada"); ax[1].set_title(f"Calibración: {mj.split(' (')[0]}")
cm = np.array([[r["tabla"].loc[mj, "VN"], r["tabla"].loc[mj, "FP"]], [r["tabla"].loc[mj, "FN"], r["tabla"].loc[mj, "VP"]]], dtype=int)
ax[2].imshow(cm, cmap="Blues"); ax[2].grid(False); ax[2].set_xticks([0, 1]); ax[2].set_xticklabels(["Predice bajo", "Predice alto"]); ax[2].set_yticks([0, 1]); ax[2].set_yticklabels(["Bajo real", "Alto real"])
for i in range(2):
    for j in range(2): ax[2].text(j, i, cm[i, j], ha="center", va="center", fontsize=14, color="w" if cm[i, j] > cm.max() / 2 else "k")
ax[2].set_title(f"Matriz de confusión: {mj.split(' (')[0]}\numbral {r['tabla'].loc[mj, 'Umbral']}")
plt.tight_layout(); plt.savefig(FIG / "f06_clasificacion.png"); plt.show()
''')

M(r'''
**Lectura de la prueba (2023-2024).**

- **Objetivo pre-especificado (`y2`).** La persistencia es una referencia muy exigente: acierta el 91 % (F1 0,92), porque el régimen de dos años que se predice incluye el año *t*. Los cuatro modelos tienen AUC de 0,96 frente a 0,91, una diferencia de unos 0,05 con intervalo que no incluye el cero; pero esa ventaja es en parte aritmética, porque la persistencia solo emite 0 o 1 y empata muchas parejas. En las métricas de decisión los modelos **no la superan**: F1 de 0,88 a 0,90 frente a 0,92 y exactitud de 0,85 a 0,89 frente a 0,91. En Brier (0,071 a 0,078 frente a 0,088) son mejores en la estimación puntual, pero los intervalos de la diferencia incluyen el cero. Entre los cuatro modelos no hay diferencias distinguibles (boosting frente a logit: ΔBrier −0,004, intervalo −0,013 a 0,007).
- **Objetivo sin traslape (`y1`).** La persistencia es mucho más débil (AUC 0,79; F1 0,80) y los modelos la superan con claridad en probabilidades: Brier de 0,13 a 0,16 frente a 0,21 y AUC de 0,90 a 0,91 frente a 0,79, con intervalos que no incluyen el cero. En la clasificación dura el F1 es igual (0,80): los modelos ganan exhaustividad (0,93 a 0,95) a costa de precisión (0,69 a 0,71) y de más falsos positivos. Los modelos no lineales mejoran algo a la regresión logística en Brier (ΔBrier de −0,011 a −0,025, intervalos que excluyen el cero); en AUC solo difiere el KNN, algo peor.
- **Qué significa.** El aprendizaje automático aporta **mejores probabilidades y un mejor orden de los cantones**, pero no mejores decisiones sí/no que una regla de persistencia cuando el objetivo incluye el año actual.
- **Cautelas.** (i) En 2023-2024 el 57 % de los cantones está en régimen alto, frente al 23 % del entrenamiento (2016-2021) y al 52 % de 2022: el entorno cambió y los umbrales elegidos con 2022 pueden no ser óptimos allí. (ii) Los aciertos entre los 10 cantones de mayor riesgo llegan al máximo posible (20 de 20) en `y2` y no discriminan. (iii) Con dos años de prueba y 221 cantones los intervalos son amplios. (iv) El mejor modelo se elige con la validación: boosting para `y2` y KNN para `y1`; las diferencias con los demás son pequeñas.
''')

M(r'''
### 4.3 Regresión: ¿cuánta violencia tendrá el cantón el año siguiente?

Objetivo: logaritmo de 1 + tasa del año *t+1*. Referencias: persistencia (la tasa de *t*) y la media móvil de tres años. Modelos: mínimos cuadrados, Ridge, Lasso, bosque aleatorio y boosting. Mismo protocolo de partición y validación temporal.
''')

C(r'''
MODELOS_REG = ["Mínimos cuadrados (OLS)", "Ridge", "Lasso", "Bosque aleatorio", "Boosting de gradiente"]

def fabricar_reg(nombre, **hp):
    if nombre == MODELOS_REG[0]: return make_pipeline(StandardScaler(), LinearRegression())
    if nombre == MODELOS_REG[1]: return make_pipeline(StandardScaler(), Ridge(alpha=hp.get("alpha", 1.0)))
    if nombre == MODELOS_REG[2]: return make_pipeline(StandardScaler(), Lasso(alpha=hp.get("alpha", .01), max_iter=20000))
    if nombre == MODELOS_REG[3]:
        return RandomForestRegressor(n_estimators=300, max_depth=hp.get("max_depth", 6), min_samples_leaf=hp.get("min_samples_leaf", 10), random_state=SEMILLA, n_jobs=-1)
    return HistGradientBoostingRegressor(learning_rate=.05, max_iter=hp.get("max_iter", 150), max_depth=hp.get("max_depth", 3), min_samples_leaf=20, l2_regularization=2.0, random_state=SEMILLA)

GRID_REG = {MODELOS_REG[0]: [{}], MODELOS_REG[1]: [{"alpha": a} for a in (.1, 1, 10, 100)], MODELOS_REG[2]: [{"alpha": a} for a in (.001, .01, .05, .2)],
            MODELOS_REG[3]: [{"max_depth": d, "min_samples_leaf": m} for d in (4, 6, 8) for m in (5, 10)],
            MODELOS_REG[4]: [{"max_depth": d, "max_iter": i} for d in (2, 3, 4) for i in (100, 200)]}

def metricas_reg(y, pred, tasa_real):
    return {"RMSE": float(np.sqrt(mean_squared_error(y, pred))), "MAE": float(mean_absolute_error(y, pred)), "R²": float(r2_score(y, pred)),
            "MAE en tasa (por 100.000)": float(mean_absolute_error(tasa_real, np.expm1(pred)))}

def correr_regresion(p, X, modelos=MODELOS_REG, anios_val=(2019, 2020, 2021, 2022), anios_test=(2023, 2024)):
    d = p.dropna(subset=X + ["tasa_sig"]).copy(); d["ly"] = np.log1p(d.tasa_sig)
    tr, te = d[d.anio <= max(anios_val)].reset_index(drop=True), d[d.anio.isin(anios_test)].reset_index(drop=True)
    pr = te[["canton_id", "anio", "ly"]].copy(); pr["Persistencia (tasa de t)"], pr["Media móvil de 3 años"] = np.log1p(te.tasa), np.log1p(te.ma3)
    filas = {k: {"RMSE validación": np.nan, **metricas_reg(te.ly, pr[k], te.tasa_sig)} for k in ("Persistencia (tasa de t)", "Media móvil de 3 años")}; hps = {}
    for nombre in modelos:
        with medir(f"Regresión: {nombre} (búsqueda + ajuste final)"):
            punt, hp, _ = buscar_hp(tr, X, "ly", fabricar_reg, nombre, GRID_REG[nombre], "reg", anios_val)
            m = fabricar_reg(nombre, **hp).fit(tr[X], tr.ly); pr[nombre] = m.predict(te[X])
        filas[nombre] = {"RMSE validación": punt, **metricas_reg(te.ly, pr[nombre], te.tasa_sig)}; hps[nombre] = hp
    return pd.DataFrame(filas).T, pr, hps

X_SIN_NAC = [x for x in X_TODAS if x not in NACIONAL]
reg_res = {}
for etiqueta, X in [("con el nivel nacional", X_TODAS), ("sin el nivel nacional", X_SIN_NAC)]:
    t_, pr_, hp_ = correr_regresion(pan, X); reg_res[etiqueta] = t_
    print(f"\n=== Regresión del log(1 + tasa) del año siguiente, {etiqueta}; prueba 2023-2024 ===\nHiperparámetros:", hp_)
    display(t_.round(3)); t_.to_csv(SAL / f"regresion_{etiqueta.replace(' ', '_')}.csv")
RESUMEN["regresion"] = {k: v.round(4).reset_index().rename(columns={"index": "modelo"}).to_dict("records") for k, v in reg_res.items()}

# Diagnóstico: los modelos lineales con las tasas en niveles (sin transformar)
t_niv, _, _ = correr_regresion(pan, X_NIVELES, modelos=MODELOS_REG[:3])
print("\n=== Diagnóstico: modelos lineales con las tasas en niveles (sin logaritmo) ===")
display(t_niv.loc[MODELOS_REG[:3], ["RMSE", "R²", "MAE en tasa (por 100.000)"]].round(3))
RESUMEN["regresion_niveles"] = t_niv.loc[MODELOS_REG[:3]].round(3).reset_index().rename(columns={"index": "modelo"}).to_dict("records")
''')

M(r'''
**Lectura.**

- Con las tasas en logaritmo, los modelos lineales son competitivos. **Sin el nivel nacional**, OLS, Ridge y Lasso obtienen un RMSE de 1,05 y un R² de 0,62, mejor que la media móvil de tres años (1,09; 0,58), que el bosque aleatorio (1,09; 0,59) y el boosting (1,09; 0,59), y claramente mejor que la persistencia (1,26; 0,45).
- **Incluir el nivel nacional empeora a los lineales** (RMSE de 1,14 a 1,22), porque en 2023-2024 sale del rango de entrenamiento (46,2 y 39,3 por 100.000 frente a un máximo de 27,6): un modelo lineal extrapola ese efecto y un árbol lo trata como una constante. La validación apunta en el mismo sentido para OLS y Ridge (RMSE 1,06 sin el nivel nacional frente a 1,18 y 1,14 con él), no para Lasso ni los árboles, así que la preferencia por la especificación sin nivel nacional no sale solo de la prueba; aun así se observó con la prueba a la vista y por eso se reportan **ambas** especificaciones.
- **Con las tasas en niveles, los lineales fallan por completo** (error medio de 400 a 600 por 100.000): predicen un logaritmo a partir de variables en niveles y el error se amplifica al deshacer el logaritmo. Es un error de especificación, no del método, y es la razón por la que la transformación se aplica a todos los modelos.
- Las diferencias entre modelos son pequeñas (RMSE de 1,05 a 1,12) y ninguno mejora el error medio en tasa de la persistencia (17,1 por 100.000) ni de la media móvil (17,7): ese error pesa a los cantones muy violentos, donde el error en logaritmos importa menos.
''')

M(r'''
### 4.4 ¿Aporta algo la información de los vecinos? (ablación)

Esta es la pregunta que enlaza con el análisis exploratorio previo. Se comparan tres conjuntos de información con el mismo modelo:

- **A.** Solo la historia propia del cantón.
- **B.** A más el nivel nacional (un choque común que golpea a todos).
- **C.** B más la información de los vecinos contiguos.

Si el contagio entre vecinos importara más allá de un choque común, **C debería predecir mejor que B**. Para tener varios años de prueba y mayor potencia, se usa un **origen móvil**: para cada año *T* = 2018, …, 2024 se entrena con los años anteriores y se predice *T*, con hiperparámetros fijos de antemano (boosting: tasa 0,05, 150 iteraciones, profundidad 3; regresión logística con penalización elegida por validación cruzada temporal en el entrenamiento).
''')

C(r'''
BOOST_FIJO = {"max_depth": 3, "max_iter": 150}
CONJUNTOS = {"A. historia propia": PROPIO, "B. + nivel nacional": PROPIO + NACIONAL, "C. + vecinos": PROPIO + NACIONAL + ESPACIAL}

def origen_movil(p, objetivo, conjuntos, anios=range(2018, 2025)):
    d = p.dropna(subset=X_TODAS + [objetivo]).copy(); base = "alto" if objetivo == "y2" else "alto1"; salida = []
    for T in anios:
        tr, te = d[d.anio < T].reset_index(drop=True), d[d.anio == T].reset_index(drop=True); o = te[["canton_id", "anio", objetivo, base]].copy()
        cv_anios = [a for a in (T - 3, T - 2, T - 1) if a > tr.anio.min()]      # pliegues con al menos un año de entrenamiento
        for nombre, X in conjuntos.items():
            k = nombre[0]
            _, hp, _ = buscar_hp(tr, X, objetivo, fabricar_clf, MODELOS_CLF[0], GRID_CLF[MODELOS_CLF[0]], "clf", cv_anios)
            o[f"logit {k}"] = fabricar_clf(MODELOS_CLF[0], **hp).fit(tr[X], tr[objetivo]).predict_proba(te[X])[:, 1]
            o[f"boost {k}"] = fabricar_clf(MODELOS_CLF[3], **BOOST_FIJO).fit(tr[X], tr[objetivo]).predict_proba(te[X])[:, 1]
        salida.append(o)
    return pd.concat(salida, ignore_index=True)

with medir("Ablación con origen móvil (7 años x 3 conjuntos x 2 modelos)"):
    om = origen_movil(pan, "y2", CONJUNTOS)
cols = [c for c in om.columns if c.startswith(("logit", "boost"))]
ablacion = pd.DataFrame({c: {"AUC": roc_auc_score(om.y2, om[c]), "Brier": brier_score_loss(om.y2, om[c])} for c in cols}).T
ablacion.loc["R1 persistencia"] = [roc_auc_score(om.y2, om.alto), brier_score_loss(om.y2, om.alto)]
print(f"Origen móvil, {om.anio.nunique()} años de prueba (2018-2024), {len(om)} cantón-año"); display(ablacion.round(4))
dif_ab = []
for modelo in ("logit", "boost"):
    for a, b in (("B", "A"), ("C", "B"), ("C", "A")):
        dif_ab.append({"modelo": modelo, "comparación": f"{a} frente a {b}", **bootstrap_dif(om, "y2", f"{modelo} {a}", f"{modelo} {b}")})
dif_ab = pd.DataFrame(dif_ab); display(dif_ab.round(4))
ba = pd.DataFrame({c: [brier_score_loss(s.y2, s[c]) for _, s in om.groupby("anio")] for c in cols}, index=sorted(om.anio.unique()))
mejora = {m: int((ba[f"{m} C"] < ba[f"{m} B"]).sum()) for m in ("logit", "boost")}
print("Años (de 7) en que añadir los vecinos reduce el Brier (C < B):", mejora)
ablacion.to_csv(SAL / "ablacion_espacial.csv"); dif_ab.astype(str).to_csv(SAL / "ablacion_diferencias.csv", index=False)
RESUMEN["ablacion"] = {"tabla": ablacion.round(4).reset_index().rename(columns={"index": "modelo"}).to_dict("records"), "dif": dif_ab.round(4).astype(str).to_dict("records"), "anios_mejora": mejora}
''')

M(r'''
**Lectura de la ablación.**

- **El nivel nacional** (B frente a A) mejora al boosting (ΔBrier −0,006; intervalo −0,010 a −0,003) pero no a la regresión logística.
- **Los vecinos no aportan** (C frente a B): ΔBrier de −0,0003 con boosting (intervalo −0,004 a 0,003; mejora en 2 de 7 años) y de +0,001 con la regresión logística (intervalo −0,002 a 0,004; mejora en 6 de 7 años, pero el promedio agregado no mejora).
- **Interpretación.** Con estos datos, conocer la violencia de los cantones vecinos no mejora la predicción más allá de la historia del propio cantón y del nivel nacional. Es lo que se esperaría si el agrupamiento espacial se debe a un choque común o a una persistencia compartida, **pero también es compatible con un contagio que ya está reflejado en la propia historia del cantón**: no se puede concluir que el contagio no exista. La prueba mide capacidad predictiva adicional, no causalidad.
- La importancia por permutación (sección 6.1) muestra que el modelo con vecinos *depende* de esa información; la ablación muestra que esa información es *redundante*. Importancia no es información única.
''')
