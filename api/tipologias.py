"""Tipologias de canton: K-means sobre el perfil de violencia de cada canton, con evaluacion.

Caracteristicas por canton (periodo elegido): tasa anual por 100.000 habitantes (log), % con arma de fuego, % con motivo del grupo A (microtrafico, trafico, secuestro, trata) y % en espacio publico. Se probaron tambien el % de noche
y el % de victimas hombres, pero aportan poca estructura (la silueta cae de 0,32 a 0,22 con K = 3) y se dejaron fuera.
Los porcentajes se encogen hacia la media nacional (m = 10 homicidios) para que los cantones con pocos casos no generen
perfiles extremos por azar. Los cantones se unen por codigo, no por nombre.
"""
import numpy as np
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

CARACT = [("log_tasa", "Tasa por 100.000 hab. (log)"), ("pct_fuego", "% arma de fuego"),
          ("pct_grupo_a", "% motivo grupo A (tráfico, secuestro…)"), ("pct_publico", "% en espacio público")]
M_ENCOGE = 10
K_RANGO = list(range(2, 9))


def _stab(X, k, B=30, seed=0):
    """ARI entre la particion con todos los cantones y la de un 80 % al azar (comparada en ese 80 %)."""
    rng = np.random.default_rng(seed)
    base = KMeans(n_clusters=k, n_init=20, random_state=0).fit_predict(X)
    v = []
    for _ in range(B):
        idx = rng.choice(len(X), int(len(X) * 0.8), replace=False)
        v.append(adjusted_rand_score(base[idx], KMeans(n_clusters=k, n_init=10, random_state=int(rng.integers(1e6))).fit_predict(X[idx])))
    return float(np.mean(v)), float(np.std(v))


def _sil_azar(X, k, B=20, seed=0):
    """Silueta de K-means en datos con cada columna permutada por separado (sin estructura conjunta): referencia de 'lo que da el azar'."""
    rng = np.random.default_rng(seed); v = []
    for _ in range(B):
        Xp = np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])])
        v.append(silhouette_score(Xp, KMeans(n_clusters=k, n_init=5, random_state=0).fit_predict(Xp)))
    return float(np.mean(v)), float(np.percentile(v, 95))


def calcular(filas, pob, anios, min_hom=15):
    """filas: dict canton_id -> dict con n, fuego, noche, grupo_a, publico, hombres. pob: dict canton_id -> poblacion."""
    ids = [c for c, f in filas.items() if f["n"] >= min_hom and pob.get(c)]
    if len(ids) < 20: raise ValueError("Hay menos de 20 cantones con suficientes homicidios: amplía el periodo o baja el mínimo.")
    n = np.array([filas[c]["n"] for c in ids], float)
    tot = {k: sum(filas[c][k] for c in filas) / sum(filas[c]["n"] for c in filas) for k in ("fuego", "grupo_a", "publico")}
    def enc(k): return np.array([(filas[c][k] + M_ENCOGE * tot[k]) / (filas[c]["n"] + M_ENCOGE) for c in ids]) * 100
    tasa = n / anios / np.array([pob[c] for c in ids], float) * 1e5
    raw = np.column_stack([np.log1p(tasa), enc("fuego"), enc("grupo_a"), enc("publico")])
    X = StandardScaler().fit_transform(raw)

    tabla = []
    for k in K_RANGO:
        lab = KMeans(n_clusters=k, n_init=20, random_state=0).fit_predict(X)
        est, de = _stab(X, k)
        ward = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X)
        gmm = GaussianMixture(n_components=k, random_state=0, n_init=3).fit(X)
        sa, sa95 = _sil_azar(X, k)
        tabla.append({"k": k, "silueta": round(float(silhouette_score(X, lab)), 3), "davies_bouldin": round(float(davies_bouldin_score(X, lab)), 3),
                      "calinski_harabasz": round(float(calinski_harabasz_score(X, lab)), 1), "estabilidad": round(est, 3), "estabilidad_de": round(de, 3),
                      "silueta_azar": round(sa, 3), "silueta_azar_p95": round(sa95, 3),
                      "silueta_ward": round(float(silhouette_score(X, ward)), 3), "bic_mezcla": round(float(gmm.bic(X)), 1),
                      "tamano_min": int(np.bincount(lab).min())})
    cand = [t for t in tabla if 3 <= t["k"] <= 6]
    elegido = max(cand, key=lambda t: t["silueta"])["k"]
    lab = KMeans(n_clusters=elegido, n_init=50, random_state=0).fit_predict(X)

    perfiles = []
    nombres = [c[1] for c in CARACT]
    for g in range(elegido):
        m = lab == g; z = X[m].mean(axis=0)
        altos = [(nombres[j], z[j]) for j in np.argsort(-np.abs(z)) if abs(z[j]) >= 0.5][:3]
        desc = ", ".join(("más " if v > 0 else "menos ") + nm[0].lower() + nm[1:] for nm, v in altos) if altos else "cerca del promedio en todo"
        perfiles.append({"id": int(g), "cantones": int(m.sum()), "homicidios": int(n[m].sum()),
                         "medias": {CARACT[j][0]: round(float(raw[m, j].mean()), 1) for j in range(len(CARACT))},
                         "tasa_media": round(float(tasa[m].mean()), 1), "z": {CARACT[j][0]: round(float(z[j]), 2) for j in range(len(CARACT))}, "descripcion": desc})
    perfiles.sort(key=lambda p: -p["medias"]["log_tasa"])
    orden = {p["id"]: i for i, p in enumerate(perfiles)}
    for p in perfiles: p["id"] = orden[p["id"]]
    cantones = [{"canton_id": c, "tipo": orden[int(l)], "homicidios": int(nn), "tasa": round(float(t), 1)} for c, l, nn, t in zip(ids, lab, n, tasa)]
    return {"caracteristicas": [{"id": a, "nombre": b} for a, b in CARACT], "k_elegido": elegido, "n_cantones": len(ids), "min_homicidios": min_hom, "anios": anios,
            "tabla_k": tabla, "perfiles": perfiles, "cantones": cantones, "nacional": {k: round(v * 100, 1) for k, v in tot.items()}}
