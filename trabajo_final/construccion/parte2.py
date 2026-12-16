M(r'''
### 1.7 Funciones de construcción del panel analítico

Todas las variables explicativas de una fila `(cantón, año t)` se miden con información hasta el año *t*. Los objetivos miran hacia adelante:

- `y2` (objetivo pre-especificado): régimen alto en los años *(t, t+1)*, es decir, tasa de dos años ≥ 10 por 100.000. Es el mismo umbral del análisis exploratorio previo. **Nota:** este objetivo incluye el año *t*, que ya forman parte de las variables explicativas; eso favorece a cualquier modelo de persistencia.
- `y1` (objetivo de sensibilidad, más limpio): tasa del año *t+1* ≥ 10 por 100.000, sin traslape con el año *t*.
''')

C(r'''
COSTA = {"07", "08", "09", "12", "13", "24"}        # El Oro, Esmeraldas, Guayas, Los Ríos, Manabí, Santa Elena
ORIENTE = {"14", "15", "16", "19", "21", "22"}      # Morona S., Napo, Pastaza, Zamora Ch., Sucumbíos, Orellana
# Variables explicativas de los modelos: las tasas entran en log(1 + tasa) porque la tasa es muy asimétrica (sección 2.1)
PROPIO = ["l_tasa", "l_tasa_l1", "l_tasa_l2", "l_dtasa", "l_ma3", "ln_pob", "alto", "costa", "oriente"]   # historia y tamaño del propio cantón
NACIONAL = ["l_nac"]                                                                                     # choque común (nivel nacional)
ESPACIAL = ["l_vec_tasa", "l_vec_tasa_l1", "vec_alto"]                                                   # información de los vecinos
X_TODAS = PROPIO + NACIONAL + ESPACIAL
# Las mismas variables en niveles (por 100.000): solo para descripción, correlaciones y reglas de decisión legibles
X_NIVELES = ["tasa", "tasa_l1", "tasa_l2", "dtasa", "ma3", "ln_pob", "alto", "costa", "oriente", "nac", "vec_tasa", "vec_tasa_l1", "vec_alto"]

def matriz_vecindad(aristas, ids):
    """Matriz de contigüidad binaria y su versión normalizada por filas."""
    idx = {c: i for i, c in enumerate(ids)}
    A = np.zeros((len(ids), len(ids)))
    for a, b in zip(aristas.iloc[:, 0], aristas.iloc[:, 1]):
        if a in idx and b in idx:
            A[idx[a], idx[b]] = A[idx[b], idx[a]] = 1
    return A, A / np.maximum(A.sum(1, keepdims=True), 1)

def construir_panel(p, aristas, umbral=10.0):
    """Panel cantón-año con tasas, objetivos y variables explicativas (todas medidas hasta t)."""
    p = p.sort_values(["canton_id", "anio"]).reset_index(drop=True).copy()
    p["tasa"] = p.hom_total / p.poblacion * 1e5
    g = p.groupby("canton_id")
    p["tasa2"] = (p.hom_total + g.hom_total.shift(1)) / (p.poblacion + g.poblacion.shift(1)) * 1e5
    p["alto"] = (p.tasa2 >= umbral).astype(float).where(p.tasa2.notna())
    p["alto1"] = (p.tasa >= umbral).astype(float)
    g = p.groupby("canton_id")
    p["y2"], p["y1"], p["tasa_sig"] = g.alto.shift(-1), g.alto1.shift(-1), g.tasa.shift(-1)
    p["tasa_l1"], p["tasa_l2"] = g.tasa.shift(1), g.tasa.shift(2)
    p["dtasa"] = p.tasa - p.tasa_l1
    p["ma3"] = g.tasa.transform(lambda s: s.rolling(3).mean())
    p["ln_pob"] = np.log(p.poblacion)
    prov = p.canton_id.str[:2]
    p["costa"], p["oriente"] = prov.isin(COSTA).astype(int), prov.isin(ORIENTE).astype(int)
    ids = sorted(p.canton_id.unique()); _, Wn = matriz_vecindad(aristas, ids)
    for var, col in [("tasa", "vec_tasa"), ("tasa_l1", "vec_tasa_l1"), ("alto", "vec_alto")]:
        w = p.pivot(index="canton_id", columns="anio", values=var).reindex(ids)
        lag = pd.DataFrame(Wn @ w.fillna(0).values, index=ids, columns=w.columns).stack()
        p[col] = p.set_index(["canton_id", "anio"]).index.map(lag)
    p["nac"] = p.anio.map(p.groupby("anio").apply(lambda d: d.hom_total.sum() / d.poblacion.sum() * 1e5))
    for c in ("tasa", "tasa_l1", "tasa_l2", "ma3", "vec_tasa", "vec_tasa_l1", "nac"):    # transformación logarítmica de las tasas
        p["l_" + c] = np.log1p(p[c])
    p["l_dtasa"] = p.l_tasa - p.l_tasa_l1                                                 # cambio en logaritmos
    return p

with medir("Construcción del panel analítico"):
    pan = construir_panel(panel, aristas)
print(pan.shape, "| filas con todas las variables explicativas y el objetivo y2:", int(pan.dropna(subset=X_TODAS + ["y2"]).shape[0]))
pan[["canton", "anio", "poblacion", "hom_total", "tasa", "tasa2", "alto", "y2", "vec_tasa", "nac"]].tail(4)
''')

M(r'''
## 2. Análisis exploratorio

### 2.1 Serie nacional y distribución de las tasas (univariante)
''')

C(r'''
nacional = panel.groupby("anio").agg(homicidios=("hom_total", "sum"), poblacion=("poblacion", "sum"))
nacional["tasa_100k"] = nacional.homicidios / nacional.poblacion * 1e5
cant_alto = pan.dropna(subset=["alto"]).groupby("anio").alto.mean().mul(100).rename("% cantones en régimen alto")
display(nacional.join(cant_alto).round(1))

fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].bar(nacional.index, nacional.homicidios, color="#3b6ea5"); ax[0].set_title("Homicidios registrados por año"); ax[0].set_ylabel("Homicidios"); ax[0].set_xlabel("Año")
ax[1].plot(cant_alto.index, cant_alto.values, marker="o", color="#b5532a"); ax[1].set_title("Cantones en régimen alto (tasa de 2 años ≥ 10 por 100.000)")
ax[1].set_ylabel("% de cantones"); ax[1].set_xlabel("Año")
plt.tight_layout(); plt.savefig(FIG / "f01_serie_nacional.png"); plt.show()
RESUMEN["nacional"] = nacional.round(2).reset_index().to_dict("records")
RESUMEN["pct_alto"] = cant_alto.round(1).to_dict()
''')

C(r'''
t = pan[pan.anio >= 2016]
desc = t.tasa.describe(percentiles=[.5, .9, .99]).round(2)
print("Tasa cantón-año por 100.000 (2016-2025):\n", desc.to_string())
print(f"\nCantón-año sin homicidios: {100*(t.hom_total==0).mean():.1f} % | asimetría de la tasa: {t.tasa.skew():.1f} | asimetría de log(1+tasa): {np.log1p(t.tasa).skew():.2f}")
tam = pd.cut(t.poblacion, [0, 5000, 20000, 100000, 1e8], labels=["<5 mil", "5-20 mil", "20-100 mil", ">100 mil"])
print("\nCantón-año sin homicidios según el tamaño del cantón (%):")
print(t.groupby(tam).apply(lambda d: round(100*(d.hom_total==0).mean(), 1)).to_string())

fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].hist(t.tasa.clip(upper=200), bins=50, color="#3b6ea5"); ax[0].set_title("Tasa por 100.000 (recortada en 200)"); ax[0].set_xlabel("Tasa"); ax[0].set_ylabel("Cantón-año")
ax[1].hist(np.log1p(t.tasa), bins=50, color="#6a8f4e"); ax[1].set_title("log(1 + tasa)"); ax[1].set_xlabel("log(1 + tasa)")
plt.tight_layout(); plt.savefig(FIG / "f02_distribucion_tasa.png"); plt.show()
''')

M(r'''
**Lectura.** La tasa es muy asimétrica y tiene muchos ceros, concentrados en cantones pequeños: con poca población, un solo homicidio mueve la tasa mucho. Por eso los modelos usan la tasa de **dos años** para definir el régimen y, para la regresión, el logaritmo de 1 + tasa.

### 2.2 Heterogeneidad territorial y concentración (bivariante)
''')

C(r'''
reg = np.where(pan.costa == 1, "Costa", np.where(pan.oriente == 1, "Oriente e Insular", "Sierra"))
pan["region"] = reg
r3 = pan[pan.anio.between(2023, 2025)]
tab_reg = r3.groupby("region").apply(lambda d: pd.Series({"cantones": d.canton_id.nunique(), "homicidios": int(d.hom_total.sum()),
        "tasa agregada": d.hom_total.sum() / d.poblacion.sum() * 1e5, "tasa mediana del cantón": d.tasa.median()})).round(1)
display(tab_reg)
from scipy import stats
H, pv = stats.kruskal(*[g.tasa.values for _, g in r3.groupby("region")]); print(f"Kruskal-Wallis de la tasa entre regiones (2023-2025): H = {H:.1f}, p = {pv:.2g}")

def concentracion(df, k=10):
    """Parte de los homicidios que reúnen los k cantones con más casos, por año."""
    return df.groupby("anio").apply(lambda d: d.nlargest(k, "hom_total").hom_total.sum() / d.hom_total.sum()).mul(100)

def gini(x):
    x = np.sort(np.asarray(x, float)); n = len(x)
    return (2 * np.arange(1, n + 1) - n - 1) @ x / (n * x.sum()) if x.sum() > 0 else np.nan

conc = concentracion(panel); gi = panel.groupby("anio").hom_total.apply(gini)
print("\nHomicidios reunidos por los 10 cantones con más casos (%):", conc.round(0).astype(int).to_dict())
print("Gini de los homicidios entre cantones:", gi.round(2).to_dict())

corr = stats.spearmanr(r3.ln_pob, r3.tasa); print(f"\nCorrelación de Spearman entre ln(población) y tasa, 2023-2025: {corr.statistic:.2f} (p = {corr.pvalue:.2g})")
fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
for nombre, c in zip(["Costa", "Sierra", "Oriente e Insular"], ["#b5532a", "#3b6ea5", "#6a8f4e"]):
    d = r3[r3.region == nombre]; ax[0].scatter(d.poblacion, d.tasa.clip(lower=.3), s=14, alpha=.5, label=nombre, color=c)
ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_xlabel("Población (escala log)"); ax[0].set_ylabel("Tasa por 100.000 (escala log; ceros en 0,3)")
ax[0].set_title("Tasa y tamaño del cantón, 2023-2025"); ax[0].legend()
ax[1].plot(conc.index, conc.values, marker="o", color="#3b6ea5"); ax[1].set_ylim(0, 100); ax[1].set_title("Homicidios en los 10 cantones con más casos"); ax[1].set_ylabel("% del total"); ax[1].set_xlabel("Año")
plt.tight_layout(); plt.savefig(FIG / "f03_territorio.png"); plt.show()
RESUMEN["region"] = tab_reg.reset_index().to_dict("records"); RESUMEN["concentracion_top10"] = conc.round(1).to_dict(); RESUMEN["gini"] = gi.round(3).to_dict()
''')

M(r'''
### 2.3 Patrón horario y características del hecho
''')

C(r'''
e25 = eventos[(eventos.anio == 2025) & (~eventos.hora_defecto_0000) & eventos.hora.notna()]
mh = e25.pivot_table(index="dia_semana", columns=e25.hora.astype(int), values="mes", aggfunc="size", fill_value=0)
dias = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
fig, ax = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw={"width_ratios": [1.5, 1]})
im = ax[0].imshow(mh.values, aspect="auto", cmap="Blues"); ax[0].set_yticks(range(7)); ax[0].set_yticklabels(dias); ax[0].set_xticks(range(0, 24, 3)); ax[0].set_xticklabels(range(0, 24, 3))
ax[0].set_xlabel("Hora del día"); ax[0].set_title(f"Homicidios 2025 por día y hora (n = {len(e25):,}; sin hora 00:00 por defecto)"); ax[0].grid(False); plt.colorbar(im, ax=ax[0], label="Homicidios")
arma = eventos.groupby("anio").arma_fuego.mean().mul(100); ax[1].plot(arma.index, arma.values, marker="o", color="#b5532a"); ax[1].set_ylim(0, 100)
ax[1].set_title("Homicidios con arma de fuego"); ax[1].set_ylabel("%"); ax[1].set_xlabel("Año")
plt.tight_layout(); plt.savefig(FIG / "f04_hora_arma.png"); plt.show()
e25a = eventos[eventos.anio == 2025]
perfil = pd.Series({"% con arma de fuego": 100 * e25a.arma_fuego.mean(), "% hombres": 100 * e25a.sexo.eq("HOMBRE").mean(), "mediana de edad": e25a.edad_anios.median(),
                    "% área urbana": 100 * e25a.area_hecho.eq("URBANO").mean(), "% de noche (23-05 h, sin hora 00:00)": 100 * e25.noche.mean()}).round(1)
print(perfil.to_string()); RESUMEN["perfil_2025"] = perfil.to_dict()
mot = eventos.groupby(["anio", "grupo_motivo"]).size().unstack(fill_value=0); mot = mot.div(mot.sum(1), axis=0).mul(100).round(1)
print("\nMotivo agrupado por año (%). El criterio cambió en enero de 2020, no comparar antes y después:"); display(mot.loc[[2016, 2019, 2020, 2023, 2025]])
''')

M(r'''
### 2.4 Valores perdidos
''')

C(r'''
perd = pd.DataFrame({"eventos (% perdido)": eventos.isna().mean().mul(100).round(2)})
perd = perd[perd["eventos (% perdido)"] > 0]
print("Variables con valores perdidos en los eventos:"); display(perd)
print("Valores perdidos en el panel:", int(panel.isna().sum().sum()), "| en las variables explicativas de modelado (2016-2024):",
      int(pan[pan.anio.between(2016, 2024)][X_TODAS + ["y2"]].isna().sum().sum()))
print("\nTratamiento: la hora 00:00 por defecto y la hora ausente se excluyen del análisis horario; la edad ausente (2,3 %) no se imputa porque\n"
      "ningún modelo usa la edad; las filas sin coordenada válida solo salen del agrupamiento. El panel de cantón-año está completo, por lo que\n"
      "los modelos supervisados no necesitan imputación.")
''')

M(r'''
### 2.5 Análisis multivariante: correlaciones y componentes principales
''')

C(r'''
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
base_m = pan[pan.anio.between(2016, 2025)].dropna(subset=X_TODAS).copy()
cor = base_m[X_NIVELES].corr(method="spearman")
fig, ax = plt.subplots(figsize=(7.4, 6.2)); im = ax.imshow(cor.values, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(X_NIVELES))); ax.set_xticklabels(X_NIVELES, rotation=90); ax.set_yticks(range(len(X_NIVELES))); ax.set_yticklabels(X_NIVELES); ax.grid(False)
for i in range(len(X_NIVELES)):
    for j in range(len(X_NIVELES)): ax.text(j, i, f"{cor.values[i, j]:.1f}", ha="center", va="center", fontsize=6.5)
plt.colorbar(im, label="Correlación de Spearman"); ax.set_title("Correlaciones entre variables explicativas"); plt.tight_layout(); plt.savefig(FIG / "f05_correlaciones.png"); plt.show()
alta = [(a, b, round(float(cor.loc[a, b]), 2)) for i, a in enumerate(X_NIVELES) for b in X_NIVELES[i + 1:] if abs(cor.loc[a, b]) >= .8]
print("Pares con |correlación| ≥ 0,8:", alta)

Z = StandardScaler().fit_transform(base_m[X_TODAS]); pca = PCA(random_state=SEMILLA).fit(Z)
var = pca.explained_variance_ratio_.round(3); print("Varianza explicada por componente:", var[:6], "| acumulada de los 3 primeros:", var[:3].sum().round(3))
carga = pd.DataFrame(pca.components_[:3].T, index=X_TODAS, columns=["CP1", "CP2", "CP3"]).round(2); display(carga)
RESUMEN["pca_var"] = var[:5].tolist()
''')

M(r'''
**Lectura.** Las variables de tasa (propia, rezagos, media móvil y vecinos) están muy correlacionadas entre sí, lo que es esperable: miden la misma persistencia con distintos rezagos. El primer componente principal resume ese eje de "nivel de violencia" y explica casi la mitad de la varianza (49 %); los tres primeros suman el 70 %. El segundo componente separa la Costa de las demás regiones y el tamaño del cantón. Esta redundancia es la razón por la que los modelos lineales sufren con muchos rezagos y por la que se regulariza la regresión logística.

### 2.6 Valores atípicos: univariantes y multivariantes
''')

C(r'''
from sklearn.covariance import MinCovDet
from scipy.stats import chi2
b = base_m.copy(); b["ltasa"] = np.log1p(b.tasa); b["lvec"] = np.log1p(b.vec_tasa)
q1, q3 = b.groupby("anio").ltasa.transform(lambda s: s.quantile(.25)), b.groupby("anio").ltasa.transform(lambda s: s.quantile(.75))
b["atip_uni"] = b.ltasa > q3 + 1.5 * (q3 - q1)
Zm = StandardScaler().fit_transform(b[["ltasa", "ln_pob", "lvec"]])
mcd = MinCovDet(random_state=SEMILLA).fit(Zm); b["mahal"] = mcd.mahalanobis(Zm); b["atip_multi"] = b.mahal > chi2.ppf(.999, 3)
print(f"Atípicos univariantes (log tasa > Q3 + 1,5 RIC dentro del año): {int(b.atip_uni.sum())} | multivariantes (Mahalanobis robusto, p<0,001): {int(b.atip_multi.sum())} | ambos: {int((b.atip_uni & b.atip_multi).sum())}")
print("Control de coherencia: cantón-año con más homicidios que habitantes:", int((panel.hom_total > panel.poblacion).sum()))
print(f"Entre los atípicos multivariantes, % con población < 10.000: {100*(b[b.atip_multi].poblacion<10000).mean():.0f} % (en todo el panel: {100*(b.poblacion<10000).mean():.0f} %)")
display(b[b.atip_multi].nlargest(8, "mahal")[["canton", "anio", "poblacion", "hom_total", "tasa", "vec_tasa", "mahal"]].round(1))
RESUMEN["atipicos"] = {"uni": int(b.atip_uni.sum()), "multi": int(b.atip_multi.sum()), "ambos": int((b.atip_uni & b.atip_multi).sum())}
''')

M(r'''
**Lectura.** Con el logaritmo de la tasa ningún cantón-año es atípico en una sola dimensión (la transformación comprime la cola), pero 30 lo son en conjunto: son combinaciones raras de tamaño, tasa y tasa de los vecinos. Entre los más extremos hay cantones muy pequeños con un solo homicidio (Pablo Sexto, Olmedo), las dos mayores ciudades (Guayaquil y Quito), extremas en tamaño frente al resto de cantones, y, en general, un exceso de cantones pequeños (30 % de los atípicos frente a 19 % del panel).

**Decisión.** Los atípicos **se conservan**. No son errores de registro: el control de coherencia no encuentra ningún cantón-año con más homicidios que habitantes, y los casos extremos son cantones muy violentos (que son justamente el objeto de estudio), ciudades grandes con combinaciones propias o cantones muy pequeños donde un solo hecho dispara la tasa. Eliminar los primeros borraría el fenómeno y eliminar los segundos introduciría un sesgo de selección. Lo que sí se hace es reducir su influencia con medidas que no dependen de eliminar casos: tasa de dos años para el régimen, logaritmo de 1 + tasa en la regresión y modelos de árboles, que son robustos a valores extremos. Un análisis de sensibilidad posterior (sección 5.3) verifica que las conclusiones no dependen del umbral elegido.

### 2.7 Dependencia espacial: I de Moran (Moran, 1950)
''')

C(r'''
def moran_i(x, W, permutaciones=999, rng=RNG):
    """I de Moran con W normalizada por filas y p-valor por permutación (dos colas)."""
    z = x - x.mean(); I = (len(x) / W.sum()) * (z @ W @ z) / (z @ z)
    sim = np.array([(len(x) / W.sum()) * ((zz := rng.permutation(z)) @ W @ zz) / (z @ z) for _ in range(permutaciones)])
    return I, (1 + np.sum(np.abs(sim) >= abs(I))) / (permutaciones + 1)

ids = sorted(panel.canton_id.unique()); _, Wn = matriz_vecindad(aristas, ids)
fila = []
for a in range(2015, 2026):
    x = pan[pan.anio == a].set_index("canton_id").reindex(ids).tasa2.map(np.log1p).fillna(0).values
    I, pv = moran_i(x, Wn); fila.append({"año": a, "I de Moran (log 1+tasa de 2 años)": round(I, 3), "p (permutación)": round(pv, 3)})
mor = pd.DataFrame(fila); display(mor.set_index("año").T)
RESUMEN["moran"] = mor.to_dict("records")
''')

M(r'''
**Lectura.** Los cantones vecinos tienen niveles de violencia parecidos y ese parecido aumentó con los años. Esto es asociación espacial; **no distingue** entre contagio y choque común, que es la pregunta que la sección 5.2 aborda desde la capacidad predictiva.

## 3. Preparación de datos e ingeniería de características

- **Selección y justificación.** Tres grupos de variables, nombrados por lo que miden: *historia propia* (tasa en *t*, *t−1*, *t−2*, cambio, media móvil de tres años, régimen en *t*, logaritmo de la población y región); *nivel nacional* (tasa nacional en *t*), que captura un choque común; e *información espacial* (tasa de los vecinos contiguos en *t* y *t−1* y fracción de vecinos en régimen alto en *t*).
- **Indicadores nuevos.** Tasa de dos años (reduce el ruido de los cantones pequeños), media móvil y cambio interanual.
- **Codificación.** Región como dos variables indicadoras (Costa, Oriente e Insular; la Sierra es la categoría base). No hay otras variables categóricas en los modelos.
- **Estandarización.** Solo donde importa (regresión logística, vecinos más cercanos y regresiones lineales) y siempre **dentro de un `Pipeline`**, de modo que la media y la desviación se estiman únicamente con los datos de entrenamiento. Los árboles no necesitan escalado.
- **Transformaciones.** Todas las variables de tasa entran como logaritmo de 1 + tasa (la asimetría de la tasa baja de 4,1 a 0,24, sección 2.1) y el cambio se mide como diferencia de logaritmos; también se usa el logaritmo de la población. Se aplica **a todos los modelos por igual**: es indispensable para los lineales y para los vecinos más cercanos, y es neutra para los árboles, que solo dependen del orden. Una versión inicial con las tasas en niveles produjo errores enormes en los modelos lineales (sección 4.3).
- **Desbalance de clases.** El régimen alto es el 23 % (`y2`) y el 27 % (`y1`) de las filas de entrenamiento y más de la mitad desde 2022: un desbalance moderado que además cambia con el tiempo. No se remuestrea ni se ponderan las clases; se reportan métricas que no dependen de la proporción (AUC, AUC-PR, Brier) y el umbral de decisión se elige con datos de validación. La sección 5.3 comprueba que ponderar las clases no cambia el resultado.
- **Reducción de dimensionalidad.** No se aplica a los modelos: el PCA de la sección 2.5 muestra que hay un eje dominante, pero las variables originales son interpretables y son pocas (13). Se usa solo como diagnóstico.
- **Prevención de fuga de información.** (i) Ninguna variable usa datos posteriores al año *t*; (ii) las particiones son temporales y nunca se mezclan años al azar; (iii) los hiperparámetros se eligen con validación cruzada temporal dentro del entrenamiento; (iv) el escalado se ajusta solo con el entrenamiento; (v) el umbral de decisión se fija con las predicciones de validación (la fuga de información es una causa frecuente de resultados inflados; Kaufman et al., 2012); (vi) la población de cada año se toma de las proyecciones del INEC, sin información futura sobre los homicidios.
''')
