"""Agrupamiento espacial de los puntos de homicidios (DBSCAN, HDBSCAN y K-means).

Las coordenadas se proyectan a kilometros con una proyeccion equirectangular centrada en el
ecuador (error menor al 1 % en Ecuador continental), de modo que `eps` y las distancias estan en km.
"""
import math
import numpy as np
from shapely.geometry import MultiPoint, Point, Polygon, MultiPolygon
from shapely.ops import unary_union
from sklearn.cluster import DBSCAN, HDBSCAN, KMeans
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score

LAT0 = math.radians(-1.5)
KX, KY = 111.32 * math.cos(LAT0), 110.57          # km por grado de longitud y de latitud
JITTER_KM = 0.1                                      # perturbacion de la prueba de estabilidad


def proyectar(lon, lat):
    return np.column_stack([np.asarray(lon) * KX, np.asarray(lat) * KY])


def a_lonlat(xy):
    return [float(xy[0] / KX), float(xy[1] / KY)]


CELDA_KM = 0.5
AREA_PAIS_KM2 = 256370.0     # area de Ecuador, denominador del PAI


def _rejilla(X, w):
    """Suma de pesos por celda de CELDA_KM sobre la caja que contiene los puntos."""
    mn = X.min(axis=0) - 5 * CELDA_KM
    ij = np.floor((X - mn) / CELDA_KM).astype(int)
    G = np.zeros(ij.max(axis=0) + 6); np.add.at(G, (ij[:, 0], ij[:, 1]), w)
    return G, ij


def _etiquetas_por_celdas(caliente, ij):
    """Componentes conexos de celdas calientes (8 vecinos); cada punto toma el de su celda, o -1."""
    from scipy import ndimage
    comp, _ = ndimage.label(caliente, structure=np.ones((3, 3)))
    return comp[ij[:, 0], ij[:, 1]] - 1


def _gi_estrella(X, w, radio_km, z_min=2.58):
    """Getis-Ord Gi* sobre rejilla con vecindario binario dentro de `radio_km`. Caliente si z >= z_min (99 %)."""
    from scipy.signal import fftconvolve
    G, ij = _rejilla(X, w)
    r = max(1, int(round(radio_km / CELDA_KM)))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    K = ((yy ** 2 + xx ** 2) <= r ** 2).astype(float)
    k = K.sum(); N = G.size
    media = G.mean(); s = np.sqrt((G ** 2).mean() - media ** 2)
    suma = np.maximum(fftconvolve(G, K, mode="same"), 0)
    z = (suma - media * k) / (s * np.sqrt((N * k - k ** 2) / (N - 1)))
    return _etiquetas_por_celdas(z >= z_min, ij)


def _kde_hdr(X, w, sigma_km, masa=0.5):
    """Densidad de nucleo gaussiano sobre rejilla; zona caliente = celdas mas densas que reunen `masa` de los homicidios."""
    from scipy import ndimage
    G, ij = _rejilla(X, w)
    D = ndimage.gaussian_filter(G, sigma=max(0.5, sigma_km / CELDA_KM))
    v = np.sort(D.ravel())[::-1]; acum = np.cumsum(v) / v.sum()
    umbral = v[min(int(np.searchsorted(acum, masa)), len(v) - 1)]
    return _etiquetas_por_celdas(D >= umbral, ij)


def _ajustar(metodo, X, p):
    if metodo == "gi":
        return _gi_estrella(X, p["_n"], p["eps_km"], p.get("z", 2.58))
    if metodo == "kde":
        return _kde_hdr(X, p["_n"], p["eps_km"], p.get("masa", 0.5))
    if metodo == "dbscan":
        return DBSCAN(eps=p["eps_km"], min_samples=p["min_muestras"]).fit_predict(X)
    if metodo == "hdbscan":
        return HDBSCAN(min_cluster_size=p["tamano_min"], min_samples=p["min_muestras"]).fit_predict(X)
    if p.get("solo_densos"):
        # K-means solo sobre los puntos que DBSCAN no descarta como ruido; el ruido queda fuera de todo grupo
        denso = DBSCAN(eps=p["eps_km"], min_samples=p["min_muestras"]).fit_predict(X) >= 0
        if denso.sum() < p["k"]:
            raise ValueError("Con estos parametros quedan menos puntos densos que grupos pedidos: baja los puntos minimos o sube la distancia.")
        lab = np.full(len(X), -1); lab[denso] = KMeans(n_clusters=p["k"], n_init=10, random_state=0).fit(X[denso]).labels_
        return lab
    return KMeans(n_clusters=p["k"], n_init=10, random_state=0).fit(X).labels_


MOTIVOS = ["A", "B", "C", "D", "E", "F", "SIN_GRUPO"]


def _contorno(metodo, Xg, p):
    """Contorno de la zona. DBSCAN/HDBSCAN: union de discos alrededor de los puntos (sigue la forma real, puede tener
    varias partes y huecos). K-means: casco convexo, porque sus grupos son regiones compactas por construccion."""
    if metodo == "kmeans":
        h = MultiPoint(Xg).convex_hull
        return h if isinstance(h, Polygon) else None
    r = p["eps_km"] / 2 if metodo == "dbscan" else 0.3
    u = unary_union([Point(q).buffer(r, 8) for q in Xg]).simplify(0.02)
    return u if isinstance(u, (Polygon, MultiPolygon)) and not u.is_empty else None


def _perfil(attrs, m, tot):
    """Porcentajes del grupo (m: mascara de sus puntos) sobre el total de homicidios del grupo."""
    if attrs is None or tot <= 0: return None
    mot = {k: int(attrs["mot_" + k][m].sum()) for k in MOTIVOS}
    principal = max(mot, key=mot.get) if sum(mot.values()) else None
    return {"pct_fuego": round(float(attrs["fuego"][m].sum()) / tot * 100, 1),
            "pct_noche": round(float(attrs["noche"][m].sum()) / tot * 100, 1),
            "motivos": mot, "motivo_principal": principal,
            "pct_motivo_principal": round(mot[principal] / tot * 100, 1) if principal else None}


def calcular(metodo, lon, lat, n, p, estabilidad=False, attrs=None):
    """lon, lat, n: un elemento por punto (o por evento si no se colapsan las coordenadas).
    attrs: opcional, dict de arrays por punto con 'fuego', 'noche' y 'mot_A'..'mot_SIN_GRUPO' (conteos)."""
    X = proyectar(lon, lat); n = np.asarray(n, dtype=float)
    p = {**p, "_n": n}
    npts = len(X)
    if metodo == "kmeans" and npts < p["k"]:
        raise ValueError("Hay menos puntos que grupos pedidos.")
    if npts < 3:
        raise ValueError("No hay puntos suficientes con estos filtros.")
    lab = _ajustar(metodo, X, p)
    ids = sorted(int(i) for i in set(lab) if i >= 0)
    ev_total = float(n.sum())
    ruido = float(n[lab < 0].sum() / ev_total * 100) if ev_total else 0.0

    grupos, zonas = [], []
    for g in ids:
        m = lab == g; Xg = X[m]; wg = n[m]
        c = np.average(Xg, axis=0, weights=wg)
        radio = float(np.sqrt(np.average(((Xg - c) ** 2).sum(axis=1), weights=wg)))
        hull = _contorno(metodo, Xg, p)
        area = float(hull.area) if hull is not None else 0.0
        perfil = _perfil(attrs, m, float(wg.sum()))
        grupos.append({"id": g, "homicidios": int(wg.sum()), "puntos": int(m.sum()), "lon": a_lonlat(c)[0], "lat": a_lonlat(c)[1],
                       "radio_km": round(radio, 3), "area_km2": round(area, 3),
                       "densidad": round(float(wg.sum() / area), 1) if area > 0.01 else None, "perfil": perfil})
        if hull is not None:
            polis = list(hull.geoms) if isinstance(hull, MultiPolygon) else [hull]
            coords = [[[a_lonlat(q) for q in pl.exterior.coords]] + [[a_lonlat(q) for q in h.coords] for h in pl.interiors] for pl in polis]
            geom = {"type": "Polygon", "coordinates": coords[0]} if len(coords) == 1 else {"type": "MultiPolygon", "coordinates": coords}
            zonas.append({"type": "Feature", "geometry": geom,
                          "properties": {"id": g, "homicidios": int(wg.sum()), "puntos": int(m.sum()), "area_km2": round(area, 2)}})
    grupos.sort(key=lambda r: -r["homicidios"])

    metricas = {"silhouette": None, "davies_bouldin": None, "calinski_harabasz": None, "ari_estabilidad": None, "dbcv": None, "dbcv_n": None, "dbcv_rango": None, "estabilidad": None}
    dentro = lab >= 0
    if len(ids) >= 2 and dentro.sum() > len(ids):
        Xd, ld = X[dentro], lab[dentro]
        metricas["silhouette"] = round(float(silhouette_score(Xd, ld, sample_size=min(4000, len(Xd)), random_state=0)), 3)
        metricas["davies_bouldin"] = round(float(davies_bouldin_score(Xd, ld)), 3)
        metricas["calinski_harabasz"] = round(float(calinski_harabasz_score(Xd, ld)), 1)
    if estabilidad:
        metricas["dbcv"], metricas["dbcv_n"], metricas["dbcv_rango"] = dbcv(X, lab)
        est = estabilidad_multiple(metodo, X, lab, p)
        metricas["estabilidad"] = est; metricas["ari_estabilidad"] = est["movimiento"]["media"]

    puntos = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(float(a), 5), round(float(b), 5)]},
               "properties": {"g": int(l), "n": int(w)}} for a, b, l, w in zip(lon, lat, lab, n)]
    todos = np.ones(npts, bool)
    return {"n_puntos": int(npts), "n_eventos": int(ev_total), "n_grupos": len(ids), "ruido_pct": round(ruido, 1),
            "metricas": metricas, "grupos": grupos, "perfil_global": _perfil(attrs, todos, ev_total),
            "geojson_puntos": {"type": "FeatureCollection", "features": puntos},
            "geojson_zonas": {"type": "FeatureCollection", "features": zonas}}


# ---------------------------------------------------------------- metricas de evaluacion adicionales
def dbcv(X, lab, max_puntos=8000, semillas=5):
    """DBCV (Moulavi et al., 2014): validez de grupos definidos por densidad. Rango [-1, 1], mayor es mejor.
    El ruido (-1) se excluye. Con mas de `max_puntos` puntos agrupados se calcula sobre una submuestra aleatoria fija.

    La distancia de alcanzabilidad mutua tiene muchos valores repetidos, y entonces el arbol de expansion minima no es unico:
    segun como se desempate cambian los nodos 'internos' y el valor (con desempate fijo de scipy el resultado salia inflado
    entre 0,1 y 0,15). Por eso se promedia sobre `semillas` desempates aleatorios.
    Devuelve (media o None, n_usados, (minimo, maximo) entre desempates)."""
    from scipy.sparse.csgraph import minimum_spanning_tree
    from scipy.spatial.distance import cdist
    m = lab >= 0
    X, lab = X[m], lab[m]
    if len(X) > max_puntos:
        idx = np.random.default_rng(0).choice(len(X), max_puntos, replace=False); X, lab = X[idx], lab[idx]
    ids = [g for g in np.unique(lab) if (lab == g).sum() >= 3]
    if len(ids) < 2: return None, int(len(X)), None
    N = sum(int((lab == g).sum()) for g in ids)
    d = 2
    base = {}
    for g in ids:
        P = X[lab == g]; D = cdist(P, P); n = len(P)
        D0 = D.copy(); np.fill_diagonal(D0, np.inf)
        core = (np.sum((1.0 / np.where(D0 > 0, D0, 1e-12)) ** d, axis=1) / (n - 1)) ** (-1.0 / d)
        M = np.maximum(D, np.maximum(core[:, None], core[None, :])); np.fill_diagonal(M, 0)
        base[g] = (P, core, M, n)
    valores = []
    for s in range(semillas):
        rng = np.random.default_rng(s)
        nodos, nucleo, dsc = {}, {}, {}
        for g in ids:
            P, core, M, n = base[g]
            R = np.triu(M + rng.random(M.shape) * 1e-9, 1); R = R + R.T          # desempate aleatorio
            T = minimum_spanning_tree(R).tocoo()
            grado = np.bincount(np.concatenate([T.row, T.col]), minlength=n)
            interno = grado > 1
            if not interno.any(): interno = np.ones(n, bool)
            w = np.array([v for a, b, v in zip(T.row, T.col, T.data) if interno[a] and interno[b]])
            dsc[g] = float(w.max()) if len(w) else 0.0
            nodos[g] = P[interno]; nucleo[g] = core[interno]
        dspc = {g: np.inf for g in ids}
        for i, gi in enumerate(ids):
            for gj in ids[i + 1:]:
                D = cdist(nodos[gi], nodos[gj])
                v = float(np.maximum(D, np.maximum(nucleo[gi][:, None], nucleo[gj][None, :])).min())
                dspc[gi] = min(dspc[gi], v); dspc[gj] = min(dspc[gj], v)
        vc = 0.0
        for g in ids:
            den = max(dspc[g], dsc[g])
            vc += (base[g][3] / N) * ((dspc[g] - dsc[g]) / den if den > 0 else 0.0)
        valores.append(vc)
    return round(float(np.mean(valores)), 3), int(len(X)), (round(float(np.min(valores)), 3), round(float(np.max(valores)), 3))


def estabilidad_multiple(metodo, X, lab, p, repeticiones=5):
    """ARI medio y desviacion al (a) mover cada punto ~0,1 km y (b) quitar al azar el 20 % de los puntos
    (el ARI de (b) se calcula solo sobre los puntos que quedan)."""
    rng = np.random.default_rng(0)
    a = [adjusted_rand_score(lab, _ajustar(metodo, X + rng.normal(0, JITTER_KM, X.shape), p)) for _ in range(repeticiones)]
    b = []
    for _ in range(repeticiones):
        keep = rng.random(len(X)) < 0.8
        b.append(adjusted_rand_score(lab[keep], _ajustar(metodo, X[keep], {**p, "_n": p["_n"][keep]} if "_n" in p else p)))
    f = lambda v: {"media": round(float(np.mean(v)), 3), "de": round(float(np.std(v)), 3), "min": round(float(np.min(v)), 3)}
    return {"movimiento": f(a), "submuestra": f(b), "repeticiones": repeticiones}


def validez_temporal(metodo, lon, lat, n, fechas_test_xy, p, lado=0.5, B=300):
    """Ajusta con el periodo de entrenamiento (lon, lat, n por ubicacion) y mide que porcentaje de los homicidios del
    periodo posterior (fechas_test_xy: array Nx2 en lon/lat) cae dentro de las zonas, frente a las celdas de `lado` km
    mas densas en entrenamiento que sumen la misma area. Intervalo bootstrap sobre los homicidios de prueba."""
    from shapely import contains_xy
    X = proyectar(lon, lat); Xt = proyectar(fechas_test_xy[:, 0], fechas_test_xy[:, 1]); n = np.asarray(n, float)
    if len(X) < max(3, p.get("k", 0)) or len(Xt) == 0: raise ValueError("No hay suficientes homicidios para validar en el tiempo.")
    lab = _ajustar(metodo, X, {**p, "_n": n})
    ids = [g for g in sorted(set(lab)) if g >= 0]
    if not ids: raise ValueError("Con estos parametros no hay grupos en el periodo de entrenamiento.")
    zonas = [z for z in (_contorno(metodo, X[lab == g], p) for g in ids) if z is not None]
    reg = unary_union(zonas)
    dentro = contains_xy(reg, Xt[:, 0], Xt[:, 1])
    area = float(reg.area)
    ix = np.floor(X / lado).astype(int); cnt = {}
    for (i, j), w in zip(map(tuple, ix), n): cnt[(i, j)] = cnt.get((i, j), 0) + w
    orden = sorted(cnt, key=lambda q: -cnt[q]); necesarias = int(round(area / lado ** 2))
    comparable = 0 < necesarias <= len(orden)
    top = set(orden[:max(necesarias, 1)])
    jx = np.floor(Xt / lado).astype(int)
    celdas = np.array([(i, j) in top for i, j in map(tuple, jx)])
    rng = np.random.default_rng(0)
    dif = [(dentro[s].mean() - celdas[s].mean()) for s in (rng.integers(0, len(Xt), len(Xt)) for _ in range(B))]
    return {"n_entrenamiento": int(n.sum()), "n_prueba": int(len(Xt)), "area_km2": round(area, 1),
            "captura_zonas_pct": round(float(dentro.mean() * 100), 1), "pai": round(float(dentro.mean() / (area / AREA_PAIS_KM2)), 1) if area > 0 else None, "captura_celdas_pct": round(float(celdas.mean() * 100), 1),
            "diferencia_pp": round(float((dentro.mean() - celdas.mean()) * 100), 1),
            "ic95_pp": [round(float(np.percentile(dif, 2.5) * 100), 1), round(float(np.percentile(dif, 97.5) * 100), 1)],
            "comparable": bool(comparable)}
