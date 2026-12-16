M(r'''
## 5. Aprendizaje no supervisado: agrupamiento y puntos calientes

Se comparan cinco métodos sobre las **ubicaciones distintas** de los homicidios de 2025 (una ubicación cuenta una vez, porque las coordenadas repetidas crean densidad artificial), proyectadas a kilómetros: densidad (DBSCAN y HDBSCAN), centroides (K-means), mezcla gaussiana (GMM) y jerárquico de Ward. Las métricas internas —silueta (Rousseeuw, 1987), Davies-Bouldin y Calinski-Harabasz— se calculan solo sobre los puntos que cada método asigna a un grupo. **Advertencia metodológica:** las tres suponen grupos compactos y redondos y favorecen a K-means y GMM, que además asignan *todos* los puntos a algún grupo; por eso se acompañan con la proporción de ruido, la estabilidad de los grupos al mover los puntos y, en la sección 5.2, con una prueba de persistencia en el tiempo.
''')

C(r'''
from sklearn.cluster import DBSCAN, HDBSCAN, KMeans, AgglomerativeClustering
from sklearn.mixture import GaussianMixture
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score, adjusted_rand_score

def a_km(lon, lat, lat0=-1.8):
    """Proyección equirrectangular aproximada a kilómetros (suficiente para distancias de pocos km)."""
    return np.column_stack([(lon + 80.0) * 111.32 * np.cos(np.radians(lat0)), lat * 110.57])

def ubicaciones(e, anios, distintas=True):
    d = e[e.anio.isin(anios) & e.coord_valida]
    if distintas: d = d.drop_duplicates(["lon", "lat"])
    return a_km(d.lon.values, d.lat.values), d

AJUSTES = {
    "DBSCAN (ε = 1,2 km, 10 puntos)": lambda X: DBSCAN(eps=1.2, min_samples=10).fit_predict(X),
    "HDBSCAN (grupo mínimo 15, 10 puntos)": lambda X: HDBSCAN(min_cluster_size=15, min_samples=10).fit_predict(X),
    "K-means (k = 12)": lambda X: KMeans(12, n_init=10, random_state=SEMILLA).fit_predict(X),
    "Mezcla gaussiana (12 componentes)": lambda X: GaussianMixture(12, covariance_type="full", random_state=SEMILLA).fit(X).predict(X),
    "Ward jerárquico (k = 12; muestra de 5.000)": lambda X: AgglomerativeClustering(12, linkage="ward").fit_predict(X),
}

def evaluar_agrupamiento(nombre, ajustar, X, repeticiones=5, sigma_km=.1):
    """Métricas internas, ruido y estabilidad (ARI entre el agrupamiento original y el de los puntos movidos ~100 m)."""
    with medir(f"Agrupamiento: {nombre}"):
        lab = ajustar(X)
    ok = lab != -1; k = len(set(lab[ok])); out = {"n": len(X), "grupos": k, "ruido %": 100 * (~ok).mean()}
    if k >= 2 and ok.sum() > k:
        out.update({"silueta": silhouette_score(X[ok], lab[ok]), "Davies-Bouldin": davies_bouldin_score(X[ok], lab[ok]), "Calinski-Harabasz": calinski_harabasz_score(X[ok], lab[ok])})
    out["estabilidad (ARI)"] = float(np.mean([adjusted_rand_score(lab, ajustar(X + RNG.normal(0, sigma_km, X.shape))) for _ in range(repeticiones)]))
    out["segundos"], out["pico_MB"] = REGISTRO[-1]["segundos"], REGISTRO[-1]["pico_python_MB"]
    return out, lab

X25, E25 = ubicaciones(eventos, [2025])
idx_w = np.random.RandomState(SEMILLA).choice(len(X25), min(5000, len(X25)), replace=False)
filas, etiquetas = {}, {}
for nombre, f in AJUSTES.items():
    X = X25[idx_w] if nombre.startswith("Ward") else X25
    filas[nombre], etiquetas[nombre] = evaluar_agrupamiento(nombre, f, X)
agr = pd.DataFrame(filas).T
print(f"Ubicaciones distintas de 2025: {len(X25):,} (de {int(((eventos.anio==2025)&eventos.coord_valida).sum()):,} homicidios con coordenada válida)")
display(agr.round(3)); agr.to_csv(SAL / "agrupamiento_metodos.csv")
RESUMEN["agrupamiento"] = agr.round(3).reset_index().rename(columns={"index": "método"}).to_dict("records"); RESUMEN["n_ubicaciones_2025"] = int(len(X25))
''')

C(r'''
fig, ax = plt.subplots(1, 3, figsize=(15, 5.2))
lonlat = E25[["lon", "lat"]].values
for a, nombre in zip(ax, ["DBSCAN (ε = 1,2 km, 10 puntos)", "HDBSCAN (grupo mínimo 15, 10 puntos)", "K-means (k = 12)"]):
    lab = etiquetas[nombre]; ruido = lab == -1
    a.scatter(lonlat[ruido, 0], lonlat[ruido, 1], s=2, c="#cfcfcf"); a.scatter(lonlat[~ruido, 0], lonlat[~ruido, 1], s=4, c=lab[~ruido] % 20, cmap="tab20")
    a.set_title(nombre.split(" (")[0] + f"  ·  {len(set(lab[~ruido]))} grupos, {100*ruido.mean():.0f} % ruido"); a.set_xlabel("Longitud"); a.set_ylabel("Latitud"); a.set_aspect("equal"); a.grid(False)
plt.tight_layout(); plt.savefig(FIG / "f07_agrupamientos.png"); plt.show()
''')

M(r'''
**Lectura.** DBSCAN obtiene la mejor silueta (0,70), el mejor Davies-Bouldin (0,20) y el mayor Calinski-Harabasz, con una estabilidad alta (ARI 0,96). Pero deja el 38 % de las ubicaciones como ruido y calcula sus métricas solo sobre el resto, mientras que K-means, GMM y Ward asignan **todos** los puntos: las métricas no son estrictamente comparables entre métodos. K-means tiene silueta (0,63) y estabilidad (0,97) altas, pero reparte todo el país en 12 regiones y no identifica puntos calientes. La mezcla gaussiana es la peor (silueta 0,38; Davies-Bouldin 1,08; ARI 0,86). HDBSCAN encuentra más grupos (79) con menos ruido (19 %) y es menos estable (0,91).
''')

M(r'''
### 5.2 Persistencia de los puntos calientes en el tiempo

Las métricas internas no dicen si las zonas sirven. Prueba: se ajusta el método con las ubicaciones de **2024** y se mide qué parte de los homicidios de **2025** cae dentro de las zonas, comparado con una referencia de **igual área**: las celdas de 0,5 km con más homicidios en 2024, en la misma cantidad que celdas ocupan las zonas. El intervalo de la diferencia viene de remuestrear los homicidios de 2025. K-means, GMM y Ward cubren todo el territorio con grupos, por lo que no son comparables en esta prueba.
''')

C(r'''
def celdas(X, tam=.5):
    c = np.floor(X / tam).astype(np.int64); return c[:, 0] * 1_000_000 + c[:, 1]

X24, _ = ubicaciones(eventos, [2024]); X24_todos, _ = ubicaciones(eventos, [2024], distintas=False); X25_todos, _ = ubicaciones(eventos, [2025], distintas=False)
pers = []
for nombre in list(AJUSTES)[:2]:
    lab = AJUSTES[nombre](X24); zona = celdas(X24[lab != -1]); zset = np.unique(zona); k = len(zset)
    vc = pd.Series(celdas(X24_todos)).value_counts(); ref = vc.index[:k].values
    en_z, en_r = np.isin(celdas(X25_todos), zset), np.isin(celdas(X25_todos), ref)
    b = [(en_z[i].mean() - en_r[i].mean()) for i in (RNG.integers(0, len(en_z), len(en_z)) for _ in range(500))]
    pers.append({"método": nombre.split(" (")[0], "celdas de 0,5 km": k, "área aprox. (km²)": k * .25, "% de homicidios 2025 en las zonas": 100 * en_z.mean(),
                 "% en celdas más densas de igual área": 100 * en_r.mean(), "diferencia (p.p.)": 100 * (en_z.mean() - en_r.mean()),
                 "IC 95 % (p.p.)": f"[{100*np.percentile(b, 2.5):.1f}; {100*np.percentile(b, 97.5):.1f}]"})
pers = pd.DataFrame(pers); display(pers.round(1)); pers.to_csv(SAL / "agrupamiento_persistencia.csv", index=False)
RESUMEN["persistencia"] = pers.round(2).astype(str).to_dict("records")
''')

M(r'''
**Lectura.** Las zonas de DBSCAN de 2024 (1.416 celdas, unos 354 km²) contienen el 48,6 % de los homicidios de 2025, frente al 43,6 % de las celdas simplemente más densas de igual área: una ventaja de **5,0 puntos porcentuales** (intervalo 4,4 a 5,8). HDBSCAN ocupa más área (604 km²) y su ventaja es menor (2,4 puntos). La ventaja es real pero modesta: cerca del 90 % de lo que capturan las zonas (43,6 de 48,6 puntos) lo capturaría también una lista de las celdas más densas del año anterior.
''')

M(r'''
### 5.3 Escalamiento del agrupamiento

Tiempo y memoria de DBSCAN y HDBSCAN al aumentar el número de ubicaciones (tomadas de todos los años, para tener más puntos).
''')

C(r'''
Xall, _ = ubicaciones(eventos, list(range(2014, 2027))); esc2 = []
tam = [1000, 2500, 5000, 10000, len(Xall)]
for n in tam:
    Xs = Xall[np.random.RandomState(SEMILLA).choice(len(Xall), n, replace=False)] if n < len(Xall) else Xall
    for nombre in list(AJUSTES)[:2]:
        tracemalloc.start(); t0 = time.perf_counter(); AJUSTES[nombre](Xs); seg = time.perf_counter() - t0; _, pico = tracemalloc.get_traced_memory(); tracemalloc.stop()
        esc2.append({"método": nombre.split(" (")[0], "ubicaciones": n, "segundos": round(seg, 2), "pico_python_MB": round(pico / 1e6)})
esc2 = pd.DataFrame(esc2); display(esc2.pivot(index="ubicaciones", columns="método", values=["segundos", "pico_python_MB"])); esc2.to_csv(SAL / "agrupamiento_escalamiento.csv", index=False)
RESUMEN["agrupamiento_escalamiento"] = esc2.to_dict("records")
''')

M(r'''
**Lectura.** DBSCAN procesa unas 27.000 ubicaciones en menos de un segundo y HDBSCAN en unos nueve; la memoria de Python se mantiene por debajo de 10 MB. Para este volumen no hace falta una herramienta distribuida.
''')

M(r'''
## 6. Interpretabilidad

Se explica el **mejor modelo según la validación** (nunca según la prueba) para el objetivo `y2`.

### 6.1 Importancia de las variables
''')

C(r'''
from sklearn.inspection import permutation_importance, PartialDependenceDisplay
from sklearn.tree import DecisionTreeClassifier, export_text
r = res["y2"]; mj = r["mejor"]; modelo = r["modelos"][mj]; te, tr = r["te"], r["tr"]
print("Modelo explicado:", mj, r["hps"][mj])
pi = permutation_importance(modelo, te[X_TODAS], te.y2, scoring="neg_brier_score", n_repeats=30, random_state=SEMILLA)
imp = pd.DataFrame({"aumento del Brier al permutar": pi.importances_mean, "desv. est.": pi.importances_std}, index=X_TODAS).sort_values("aumento del Brier al permutar", ascending=False)
display(imp.round(4))

def importancia_grupo(modelo, te, X, objetivo, grupos, n=30):
    """Aumento del Brier al permutar conjuntamente todas las variables de un grupo."""
    base = brier_score_loss(te[objetivo], modelo.predict_proba(te[X])[:, 1]); out = {}
    for g, cols in grupos.items():
        d = []
        for _ in range(n):
            t = te[X].copy(); t[cols] = t[cols].values[RNG.permutation(len(t))]; d.append(brier_score_loss(te[objetivo], modelo.predict_proba(t)[:, 1]) - base)
        out[g] = (np.mean(d), np.std(d))
    return pd.DataFrame(out, index=["aumento del Brier", "desv. est."]).T

gi_ = importancia_grupo(modelo, te, X_TODAS, "y2", {"Historia propia": PROPIO, "Nivel nacional": NACIONAL, "Vecinos": ESPACIAL})
display(gi_.round(4)); RESUMEN["importancia_grupo"] = gi_.round(4).reset_index().rename(columns={"index": "grupo"}).to_dict("records")
RESUMEN["importancia_var"] = imp.round(4).head(6).reset_index().rename(columns={"index": "variable"}).to_dict("records")
''')

M(r'''
**Lectura.** La variable decisiva es la tasa del año *t*: permutarla sube el Brier en 0,21; la historia propia como grupo, en 0,27, y los vecinos como grupo, en 0,02. Los valores cercanos a cero o ligeramente negativos son ruido. El **nivel nacional aparece con importancia exactamente cero por una razón técnica**: en 2023-2024 queda por encima de todo lo visto en el entrenamiento y un árbol trata esos dos valores igual, de modo que permutarlos no cambia nada. Eso no significa que no importe (la ablación de la sección 4.4 muestra que ayuda al boosting): significa que esta prueba, con un nivel nacional fuera de rango, no puede medirlo. Y la importancia por permutación mide dependencia del modelo, no información única.
''')

M(r'''
### 6.2 Coeficientes, reglas de decisión y efectos marginales
''')

C(r'''
lg = r["modelos"][MODELOS_CLF[0]].named_steps["logisticregression"]
coef = pd.DataFrame({"coeficiente estandarizado": lg.coef_[0], "razón de momios por +1 d.e.": np.exp(lg.coef_[0])}, index=X_TODAS).sort_values("coeficiente estandarizado", key=abs, ascending=False)
print("Regresión logística (variables estandarizadas con la media y desviación del entrenamiento):"); display(coef.round(3))
arbol = DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, random_state=SEMILLA).fit(tr[X_NIVELES], tr.y2)    # en niveles: las reglas se leen en tasas por 100.000
print("\nReglas de decisión (árbol de profundidad 3 entrenado con 2016-2022, variables en niveles):\n", export_text(arbol, feature_names=X_NIVELES))
print(f"AUC del árbol de 3 niveles en la prueba: {roc_auc_score(te.y2, arbol.predict_proba(te[X_NIVELES])[:, 1]):.3f} (frente a {roc_auc_score(te.y2, r['preds'][mj]):.3f} del mejor modelo)")
RESUMEN["arbol_auc"] = float(roc_auc_score(te.y2, arbol.predict_proba(te[X_NIVELES])[:, 1]))
fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
PartialDependenceDisplay.from_estimator(modelo, te[X_TODAS], ["l_tasa", "l_vec_tasa", "ln_pob"], ax=ax, line_kw={"color": "#b5532a"})
for a in ax: a.set_ylabel("Probabilidad media de régimen alto")
plt.suptitle(f"Efectos marginales parciales ({mj.split(' (')[0]})", y=1.02); plt.tight_layout(); plt.savefig(FIG / "f08_efectos_parciales.png", bbox_inches="tight"); plt.show()
''')

M(r'''
**Lectura.** En la regresión logística casi todos los coeficientes son positivos (régimen actual, tasa, cambio reciente, nivel nacional, región Costa, vecinos), con razones de momios de 1,1 a 1,7 por desviación estándar; el tamaño del cantón tiene un signo ligeramente negativo una vez controlada la tasa. Un árbol de tres niveles resume la lógica: tasa por encima de unas 10 por 100.000 con media de tres años también alta implica régimen alto; tasa menor de 6,5 implica régimen bajo; en el tramo intermedio decide la tasa de los vecinos. Esa regla de tres niveles alcanza un AUC de 0,95 frente a 0,96 del mejor modelo: casi todo el desempeño se reproduce con reglas simples y legibles.
''')

M(r'''
### 6.3 Análisis de sensibilidad

(a) Umbral del régimen alto; (b) ponderación de las clases. Con los hiperparámetros ya elegidos, se reentrena con *t* ≤ 2021, se fija el umbral de decisión con 2022 y se evalúa en 2023-2024.
''')

C(r'''
def evaluar_fijo(p_u, objetivo, X, nombre, hp):
    """Entrena con t ≤ 2021, fija el umbral con 2022, reentrena con t ≤ 2022 y evalúa en 2023-2024."""
    d = p_u.dropna(subset=X + [objetivo]).copy(); base = "alto" if objetivo == "y2" else "alto1"
    a, v, t = d[d.anio <= 2021], d[d.anio == 2022], d[d.anio.isin((2023, 2024))]
    u = umbral_f1(v[objetivo].values, fabricar_clf(nombre, **hp).fit(a[X], a[objetivo]).predict_proba(v[X])[:, 1])
    pr = fabricar_clf(nombre, **hp).fit(d[d.anio <= 2022][X], d[d.anio <= 2022][objetivo]).predict_proba(t[X])[:, 1]; y = t[objetivo].values
    return {"positivos %": 100 * y.mean(), "AUC": roc_auc_score(y, pr), "Brier": brier_score_loss(y, pr), "F1": f1_score(y, pr >= u),
            "AUC R1": roc_auc_score(y, t[base]), "Brier R1": brier_score_loss(y, t[base]), "ΔBrier frente a R1": brier_score_loss(y, pr) - brier_score_loss(y, t[base])}

with medir("Sensibilidad al umbral (6 umbrales)"):
    sens = pd.DataFrame({f"umbral {u}": evaluar_fijo(construir_panel(panel, aristas, umbral=float(u)), "y2", X_TODAS, mj, r["hps"][mj]) for u in (5, 8, 10, 12, 15, 20)}).T
print("(a) Sensibilidad al umbral del régimen alto (por 100.000), mejor modelo:"); display(sens.round(3)); sens.to_csv(SAL / "sensibilidad_umbral.csv")
cw = {}
for nombre in (MODELOS_CLF[0], MODELOS_CLF[2]):
    for w in (None, "balanced"):
        cw[f"{nombre.split(' (')[0]} · pesos {'balanceados' if w else 'sin pesos'}"] = evaluar_fijo(pan, "y2", X_TODAS, nombre, {**r["hps"][nombre], "cw": w})
cw = pd.DataFrame(cw).T[["AUC", "Brier", "F1"]]; print("\n(b) Ponderación de las clases:"); display(cw.round(3)); cw.to_csv(SAL / "sensibilidad_pesos.csv")
RESUMEN["sens_umbral"] = sens.round(3).reset_index().rename(columns={"index": "umbral"}).to_dict("records"); RESUMEN["sens_pesos"] = cw.round(3).reset_index().rename(columns={"index": "modelo"}).to_dict("records")
''')

M(r'''
**Lectura.** El modelo supera a la persistencia en Brier con los seis umbrales (ΔBrier de −0,013 a −0,035, estimaciones puntuales sin intervalo), y con el umbral de 10 la ventaja es la menor de todas. Ponderar las clases no mejora el AUC y **empeora** el Brier de la regresión logística (de 0,078 a 0,116) porque descalibra las probabilidades, aunque sube algo el F1; por eso no se pondera.
''')

M(r'''
### 6.4 Asociación, predicción y causalidad

- **Asociación.** Los coeficientes y la importancia por permutación describen qué variables acompañan al régimen alto. No dicen qué lo produce: la tasa propia reciente y el tamaño del cantón son *síntomas* de la persistencia, no palancas de política.
- **Predicción.** Que un modelo acierte qué cantones estarán en régimen alto no implica que entienda por qué. La capacidad predictiva se evalúa con años que el modelo no vio; no se evalúa con ningún criterio de causalidad.
- **Causalidad.** Nada en este cuaderno identifica efectos causales. En particular, la ablación de la sección 4.4 no distingue contagio de choque común: que la información de los vecinos añada o no capacidad predictiva es compatible con ambos. Los efectos causales de intervenciones (por ejemplo, los toques de queda) se tratan con otro diseño, fuera de este cuaderno.

## 7. Aplicación de inteligencia artificial generativa: clasificación del lugar del hecho

**Problema.** El campo `lugar` del registro es una lista de 107 descripciones (104 tras quitar acentos) con frecuencias muy desiguales: "vía pública" reúne 61 % de los casos y 40 descripciones tienen menos de 20. Interesa saber si el hecho ocurre en una vivienda, en la calle, en un comercio, en un vehículo, en una institución o en un espacio natural, pero la etiqueta `tipo_lugar` del registro (público o privado) es poco informativa y a veces contradictoria.

**Herramienta y procedimiento.** Claude (Anthropic), modelo `claude-sonnet-5-5`, mediante Claude Code, el 15 de diciembre de 2026. Se le entregó la lista de valores distintos (sin acentos y en mayúsculas) con su frecuencia y se le pidió asignar cada uno a una de siete categorías, con un nivel de confianza y una nota para los casos dudosos; tras la revisión manual se añadió una octava, `TERRENO_BALDIO` (ver más abajo). El prompt completo está en `datos/ia_prompt_clasificacion_lugar.md` y el resultado en `datos/ia_clasificacion_lugar.csv`. El modelo se usó **una sola vez** y su resultado se guarda como archivo, de modo que este cuaderno no llama a ninguna API y es reproducible sin credenciales.

**Verificación.** (1) Cobertura del mapa; (2) concordancia con una regla de palabras clave escrita de forma independiente (kappa de Cohen, 1960); (3) revisión manual de todos los casos de baja confianza y de todos los desacuerdos; (4) contradicciones con la etiqueta del propio registro.
''')

C(r'''
from sklearn.metrics import cohen_kappa_score
def norm_texto(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c)).upper().strip()

mapa = pd.read_csv(DATOS / "ia_clasificacion_lugar.csv"); eventos["lugar_norm"] = eventos.lugar.map(norm_texto)
cob = eventos.lugar_norm.isin(mapa.lugar_norm).mean()
print(f"(1) Cobertura: {100*cob:.1f} % de los eventos tienen categoría | valores del mapa que no aparecen en los datos: {len(set(mapa.lugar_norm)-set(eventos.lugar_norm))} | "
      f"valores de los datos sin categoría: {len(set(eventos.lugar_norm)-set(mapa.lugar_norm))}")
print("    Valores con confianza baja según la IA:", int((mapa.confianza == 'baja').sum()), "de", len(mapa))
urb = eventos.groupby("lugar_norm").area_hecho.apply(lambda s: 100 * (s == "URBANO").mean())
baja_tab = mapa[mapa.confianza == "baja"].assign(n=lambda d: d.lugar_norm.map(eventos.lugar_norm.value_counts()), pct_urbano=lambda d: d.lugar_norm.map(urb).round(0)).sort_values("n", ascending=False)[["lugar_norm", "categoria", "n", "pct_urbano"]]
print("    Valores de baja confianza, con el % de hechos en área urbana (referencia por categoría en la tabla de perfiles):"); display(baja_tab)

REGLAS = [("INSTITUCION", r"REHABILITACION|HOSPITAL|CLINIC|SALUD|ESCUELA|COLEGIO|UNIVERSIDAD|IGLESIA|INSTITUTO|INFANTILES|CAPACITACION|FISCALIA|TRIBUNAL|PRESIDENCIA|ASAMBLEA|DEFENSORIA|CONSEJO|GOBIERNO|EMPRESAS PUBLICAS|SERVICIOS PUBLICOS|FUERZAS DE SEGURIDAD|REGULACION|BOMBEROS|FUNDACIONES"),
          ("TERRENO_BALDIO", r"TERRENO"),
          ("VIVIENDA", r"CASA|DEPARTAMENTO|INQUILINATO|COVACHA|HABITACIONAL|MEDIA AGUA"),
          ("VEHICULO_Y_TRANSPORTE", r"VEHICULO|TAXI|TRANSPORTE|PUERTOS|AEROPUERTO|TERMINAL|PARADA DE BUSES"),
          ("VIA_PUBLICA_Y_ESPACIO_URBANO", r"VIA PUBLICA|PARQUE|PLAZA|CANCHA|CEMENTERIO|CAJEROS"),
          ("ESPACIO_NATURAL_O_RURAL", r"FINCA|HACIENDA|RIO|^MAR$|QUEBRADA|BOSQUE|LAGUNA|PLAYA|QUINTA|RANCHO"),
          ("COMERCIO_Y_OCIO", r"BAR|RESTAURANTE|NIGHT|DISCOTECA|COMERCIAL|TIENDA|MERCADO|HOTEL|HOSTAL|LICORERIA|ALMACEN|GASOLINERA|MECANICA|SALA|LOCAL|PATIOS|BODEGA|INDUSTRIA|VULCANIZ|FERRETER|PAPELER|MOTEL|RESIDENCIAL|KARAOKE|CAFETER|HELADER|BANCO|GIMNASIO|AGENCIA|BAZAR|FARMACIA|CAMBIO|CABINAS|FERIA|ESTADIO|COLISEO|SEGURIDAD|COOPERATIVA|COMPANIAS|COMUNICACION|DIVERSION")]
def regla_palabras(s):
    for cat, patron in REGLAS:
        if re.search(patron, s): return cat
    return "SIN_REGLA"

mapa["regla"] = mapa.lugar_norm.map(regla_palabras); frec = eventos.lugar_norm.value_counts(); mapa["n"] = mapa.lugar_norm.map(frec).fillna(0).astype(int)
k_val = cohen_kappa_score(mapa.categoria, mapa.regla); k_pond = cohen_kappa_score(mapa.categoria, mapa.regla, sample_weight=mapa.n)
print(f"\n(2) Concordancia IA frente a regla de palabras clave: {100*(mapa.categoria==mapa.regla).mean():.0f} % de los valores | kappa = {k_val:.2f} | "
      f"ponderado por frecuencia: {100*np.average(mapa.categoria==mapa.regla, weights=mapa.n):.1f} % y kappa = {k_pond:.2f}")
des = mapa[mapa.categoria != mapa.regla][["lugar_norm", "n", "categoria", "regla", "confianza"]].sort_values("n", ascending=False)
print(f"\n(3) Desacuerdos ({len(des)} valores) para revisión manual:"); display(des)
RESUMEN["ia"] = {"cobertura": float(cob), "kappa": float(k_val), "kappa_ponderado": float(k_pond), "desacuerdos": int(len(des)), "baja_confianza": int((mapa.confianza == "baja").sum())}
''')

C(r'''
ev = eventos.merge(mapa[["lugar_norm", "categoria"]], on="lugar_norm", how="left")
print("(4) Contradicciones con la etiqueta `tipo_lugar` del propio registro:")
print("    VIVIENDA marcada como PUBLICO:", int(((ev.categoria == "VIVIENDA") & (ev.tipo_lugar == "PUBLICO")).sum()),
      "| VIA_PUBLICA_Y_ESPACIO_URBANO marcada como PRIVADO:", int(((ev.categoria == "VIA_PUBLICA_Y_ESPACIO_URBANO") & (ev.tipo_lugar == "PRIVADO")).sum()))
perfil_lugar = ev.groupby("categoria").agg(homicidios=("anio", "size"), pct_arma_fuego=("arma_fuego", lambda s: 100 * s.mean()), pct_noche=("noche", lambda s: 100 * s.mean()),
                                           pct_urbano=("area_hecho", lambda s: 100 * (s == "URBANO").mean())).sort_values("homicidios", ascending=False).round(1)
display(perfil_lugar); RESUMEN["perfil_lugar"] = perfil_lugar.reset_index().to_dict("records")
comp = ev.groupby(["anio", "categoria"]).size().unstack(fill_value=0); comp = comp.div(comp.sum(1), axis=0).mul(100)
fig, ax = plt.subplots(figsize=(8.5, 3.8)); comp.plot.bar(stacked=True, ax=ax, colormap="tab10", width=.85); ax.set_ylabel("% de los homicidios"); ax.set_xlabel("Año")
ax.set_title("Lugar del hecho según la clasificación con IA generativa"); ax.legend(fontsize=7, loc="center left", bbox_to_anchor=(1, .5)); plt.tight_layout(); plt.savefig(FIG / "f09_lugar_hecho.png"); plt.show()
''')

M(r'''
**Revisión manual.**

- *Desacuerdos con la regla (tabla anterior).* `COOPERATIVA DE TRANSPORTES` (16 hechos): la IA lo clasificó como comercio y la regla como transporte; es la oficina de una empresa de transporte y ambas lecturas son defendibles, se deja como está y se anota la ambigüedad (0,03 % de los hechos). `CORTES` (9): ninguna lectura es posible, se mantiene como no clasificable. `FERIA DE VEHICULOS` (2) y `CASAS DE CAMBIO - EMPENO` (1): la IA acierta y la regla se equivoca por las palabras «vehículo» y «casa». En los desacuerdos no se encontró un error de la IA.
- *Valores de baja confianza (tabla anterior, 21 valores).* Se compararon con el área del hecho. Resultado: **un error de la IA**. `TERRENO BALDIO` (1.091 hechos, la mayor parte de lo dudoso) había sido asignado a espacio natural o rural, pero el 49 % de esos hechos ocurre en área urbana, frente al 31 % de esa categoría; se separó en una categoría propia (`TERRENO_BALDIO`) en lugar de forzarlo. Los 21 valores de baja confianza reúnen el 3,1 % de los hechos y, sin el terreno baldío, solo el 0,8 %: el resto son lugares poco frecuentes o ambiguos cuya asignación no cambia ninguna conclusión.
- *Lo que esto muestra sobre la herramienta.* La IA resolvió bien la gran mayoría de los valores y señaló correctamente lo dudoso, pero asignó un caso dudoso de gran peso a una categoría equivocada: la verificación con datos externos al texto (el área del hecho) fue la que lo detectó.

**Limitaciones de la aplicación.** (i) Es un campo categórico corto y no texto libre, de modo que la IA generativa aporta poco frente a una tabla de equivalencias hecha a mano: sirve para agilizar la tarea y para señalar valores dudosos, no para descubrir algo que una persona no pudiera ver. (ii) La clasificación se generó una vez; no se repitió con otro modelo ni con otra instancia, así que no se mide su variabilidad. (iii) La regla de palabras clave que se usa como contraste es cruda por diseño y no es una verdad de referencia: un desacuerdo puede ser error de la regla. Además, **la escribió el mismo asistente que generó el mapa**, de modo que sus errores pueden estar correlacionados con los de la clasificación: la concordancia es una comprobación de consistencia, no una validación independiente. (iv) Las categorías son una decisión analítica, no una clasificación oficial. (v) El uso de IA no sustituye la verificación: los resultados anteriores muestran qué se revisó y dónde se corrigió.

## 8. Costo computacional

Tiempo y memoria de las operaciones medidas con `medir` (entorno impreso en la sección 1.1). La memoria es el pico de Python (`tracemalloc`) y la memoria residente del proceso al terminar la operación.
''')

C(r'''
reg_t = pd.DataFrame(REGISTRO); display(reg_t.sort_values("segundos", ascending=False).head(15))
print(f"\nTiempo total medido: {reg_t.segundos.sum():.0f} s | pico de memoria de Python en una operación: {reg_t.pico_python_MB.max():.0f} MB | memoria máxima del proceso: {reg_t.memoria_proceso_MB.max():.0f} MB")
reg_t.to_csv(SAL / "costo_computacional.csv", index=False); RESUMEN["tiempo_total_s"] = float(reg_t.segundos.sum()); RESUMEN["memoria_max_MB"] = float(reg_t.memoria_proceso_MB.max())
''')
