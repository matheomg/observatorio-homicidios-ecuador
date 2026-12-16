"""Carga a esquema modelos: decretos, ambito territorial, episodios de toque y resultados causales.
Cada cifra causal se EXTRAE por expresion regular de la linea original del archivo de salida y se guarda con esa linea
(fuente_archivo, linea_origen, texto_original). Si una linea esperada no aparece exactamente una vez, el script se detiene."""
import io, re, pathlib, hashlib
import numpy as np, pandas as pd, psycopg
raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l: k, v = l.split("=", 1); env[k.strip()] = v.strip()
if not env.get("PAPER_BASE"): raise SystemExit("Define PAPER_BASE en .env: carpeta con los resultados de los artículos previos (ver .env.example).")
EXC = pathlib.Path(env["PAPER_BASE"]) / "articulo_excepcion"
c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"]); cur = c.cursor()
def copiar(tabla, df):
    b = io.StringIO(); df.to_csv(b, index=False, header=False, na_rep="")
    with cur.copy(f"copy {tabla} ({','.join(df.columns)}) from stdin with (format csv, null '')") as cp: cp.write(b.getvalue())
def leer(path): return pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False).replace("", np.nan)
cur.execute("drop table if exists modelos.decreto, modelos.decreto_ambito, modelos.episodio_toque, modelos.episodio_canton, modelos.resultado_causal, modelos.criterio_causal cascade")

# ---- decretos y ambito (tal cual, como texto)
D = leer(EXC / "datos/decretos_2024_2026.csv")
D["fecha_original"] = D["fecha"]
_mal = D[~D.fecha.fillna("").str.match(r"^\d{4}-\d{2}-\d{2}$")]
print("decretos con fecha incompleta (se conserva el texto, fecha exacta = NULL):", list(zip(_mal.num_decreto, _mal.fecha)))
D.loc[_mal.index, "fecha"] = np.nan
cur.execute("create table modelos.decreto (" + ",".join(f"{col} " + ("date" if col == "fecha" else "text") for col in D.columns) + ")"); copiar("modelos.decreto", D)
A = leer(EXC / "datos/agentes/ambito_excepcion.csv")
cur.execute("create table modelos.decreto_ambito (" + ",".join(f"{col} text" for col in A.columns) + ")"); copiar("modelos.decreto_ambito", A)

# ---- episodios de toque (parseados del script de pilas) y roles de cantones
src = (EXC / "scripts/09_prep_stacks.py").read_text(encoding="utf-8")
EP = []
for m in re.finditer(r'^\s*"(S\d[ab]?)":\s*\("(\d{4}-\d{2}-\d{2})",\s*(\d+),.*\[([\d, ]+)\]\),?\s*$', src, re.M):
    EP.append({"pila": m.group(1), "inicio": m.group(2), "semanas_posteriores": int(m.group(3)), "horas_noche": "{" + m.group(4).replace(" ", "") + "}"})
assert [e["pila"] for e in EP] == ["S0a", "S0b", "S1", "S2", "S3", "S4"], [e["pila"] for e in EP]
cur.execute("create table modelos.episodio_toque (pila text primary key, inicio date, semanas_posteriores int, horas_noche int[], fuente text)")
for e in EP: cur.execute("insert into modelos.episodio_toque values (%s,%s,%s,%s,%s)", (e["pila"], e["inicio"], e["semanas_posteriores"], e["horas_noche"], "articulo_excepcion/scripts/09_prep_stacks.py"))
roles = []
for diseno, f in (("D7", "pilas.csv"), ("M1", "pilas_M1.csv")):
    x = pd.read_csv(EXC / "datos" / f, dtype={"canton_id": str}).drop_duplicates(["canton_id", "pila", "trat"])
    roles.append(pd.DataFrame({"diseno": diseno, "pila": x.pila, "canton_id": x.canton_id, "rol": np.where(x.trat == 1, "tratado", "control")}))
R = pd.concat(roles, ignore_index=True)
cur.execute("create table modelos.episodio_canton (diseno text, pila text, canton_id char(4), rol text, primary key (diseno, pila, canton_id))"); copiar("modelos.episodio_canton", R)

# ---- resultados causales (extraidos de las lineas originales)
RE_THETA = re.compile(r"theta\s*([+-]?\d+\.\d+)\s*\(ee\s*([\d.]+)\)\s*IC95\s*\[([+-]?\d+\.\d+);\s*([+-]?\d+\.\d+)\]")
RE_TAU = re.compile(r"tau\s*=\s*([+-]?\d+\.\d+)\s*\(ee\s*([\d.]+)[^)]*\)\s*IC95\s*\[([+-]?\d+\.\d+);\s*([+-]?\d+\.\d+)\]")
RE_RR = re.compile(r"razón de razones\s*([\d.]+).*?IC95\s*\[([\d.]+);\s*([\d.]+)\]")
RE_PCT = re.compile(r"\|\s*(?:razón noche/día\s*)?([+-]?\d+)\s*%")
RE_PERC = re.compile(r"IC95 percentil\s*\[([+-]?\d+\.\d+);\s*([+-]?\d+\.\d+)\]")
ARCH = {k: (EXC / "output" / f) for k, f in {"robustez": "robustez.txt", "m1": "M1.txt", "triple": "triple_A.txt", "desv": "triple_desv.txt", "m28": "modelos_M2_M8.txt"}.items()}
TXT = {k: p.read_text(encoding="utf-8", errors="replace").split("\n") for k, p in ARCH.items()}
def una(arch, patron):
    hit = [(i + 1, l) for i, l in enumerate(TXT[arch]) if re.search(patron, l)]
    assert len(hit) == 1, f"{arch}: {patron!r} aparece {len(hit)} veces"
    return hit[0]
SPEC = []   # (arch, patron, grupo, analisis, sub, medida, resultado, estatus)
def add(arch, pat, grupo, analisis, sub, medida, res, est): SPEC.append((arch, pat, grupo, analisis, sub, medida, res, est))
add("m28", r"^Base D7 \(principal\)", "D7", "total_semanal", "agrupado", "theta_log", "total semanal de homicidios", "sugerente")
for s in ("S0a","S0b","S1","S2","S3","S4"): add("robustez", rf"^Sin {s}: theta", "R1", "quitar_una_pila", f"sin {s}", "theta_log", "total semanal", "robustez")
add("robustez", r"^Todas las pilas: theta", "R1", "quitar_una_pila", "todas", "theta_log", "total semanal", "robustez")
for s in ("S0a","S1","S2","S3","S4"): add("robustez", rf"^{s}: tratados .* tau", "R2", "sdid", s, "tau_log1p", "log(1 + homicidios)", "robustez")
add("robustez", r"^SDID agregado", "R2", "sdid", "agregado", "tau_log1p", "log(1 + homicidios)", "robustez")
add("robustez", r"^Efecto con tendencia por pila", "R3", "tendencia_por_pila", "agregado", "theta_log", "total semanal", "robustez")
add("m1", r"^Efecto agrupado", "M1", "toque_vs_excepcion_sin_toque", "agrupado", "theta_log", "total semanal", "sugerente")
for s in ("S2x","S3x","S4x"): add("m1", rf"^\s+{s}: theta", "M1", "toque_vs_excepcion_sin_toque", s, "theta_log", "total semanal", "sugerente")
add("m1", r"^Errores por provincia", "M1", "toque_vs_excepcion_sin_toque", "errores por provincia", "theta_log", "total semanal", "sugerente")
add("m1", r"^Agrupado: theta", "M1", "triple_diferencia_en_M1", "agrupado", "theta_log", "razon noche/dia", "exploratorio")
for s in ("S2x","S3x","S4x"): add("m1", rf"^\s+{s}: razón de razones", "M1", "triple_diferencia_en_M1", s, "razon_razones", "razon noche/dia", "exploratorio")
add("m1", r"^Haldane agregado", "M1", "triple_diferencia_en_M1", "Haldane agregado", "razon_razones", "razon noche/dia", "exploratorio")
add("triple", r"^Principal \(errores por cantón\)", "TRIPLE", "triple_diferencia", "principal (errores por canton)", "theta_log", "razon noche/dia", "exploratorio")
add("triple", r"^Errores por provincia", "TRIPLE", "triple_diferencia", "errores por provincia", "theta_log", "razon noche/dia", "exploratorio")
for s in ("S0a","S0b","S1","S2","S3","S4"): add("triple", rf"^Sin {s}: theta", "TRIPLE", "triple_quitar_una_pila", f"sin {s}", "theta_log", "razon noche/dia", "exploratorio")
add("triple", r"^Tarde-noche 18-21", "TRIPLE", "triple_placebo_tramo", "tarde-noche 18-21", "theta_log", "razon noche/dia (placebo)", "exploratorio")
add("triple", r"^Mañana 6-7", "TRIPLE", "triple_placebo_tramo", "manana 6-7", "theta_log", "razon noche/dia (placebo)", "exploratorio")
add("triple", r"^Bajo la mediana", "TRIPLE", "triple_por_tamano", "bajo la mediana", "theta_log", "razon noche/dia", "exploratorio")
add("triple", r"^Sobre la mediana", "TRIPLE", "triple_por_tamano", "sobre la mediana", "theta_log", "razon noche/dia", "exploratorio")
for s in ("S0a","S0b","S2","S3","S4"): add("triple", rf"^{s}: theta", "TRIPLE", "triple_por_pila", s, "theta_log", "razon noche/dia", "exploratorio")
for s in ("S0a","S0b","S1","S2","S3","S4"): add("desv", rf"^{s}: razón de razones", "D2", "razon_de_razones_haldane", s, "razon_razones", "razon noche/dia", "exploratorio")
add("desv", r"^Efectos fijos: razón de razones", "D2", "razon_de_razones_haldane", "efectos fijos", "razon_razones", "razon noche/dia", "exploratorio")
add("desv", r"^997 réplicas válidas", "D1", "remuestreo_provincias_corregido", "triple, percentil", "ic_remuestreo", "razon noche/dia", "exploratorio")
add("m28", r"^\(a\) Vecinos frente a lejanos", "M2", "desplazamiento_a_vecinos", "vecinos frente a lejanos", "theta_log", "total semanal", "exploratorio")
add("m28", r"^\(b\) Efecto principal solo con controles lejanos", "M2", "desplazamiento_a_vecinos", "solo controles lejanos", "theta_log", "total semanal", "exploratorio")
add("m28", r"^Durante el toque \(S2\+S3\)", "M3", "rebote", "durante el toque", "theta_log", "total semanal", "exploratorio")
add("m28", r"^Post-final", "M3", "rebote", "post-final", "theta_log", "total semanal", "exploratorio")
add("m28", r"^Efecto en horas de toque \(noche\)", "M4", "noche_frente_a_dia", "noche", "theta_log", "homicidios nocturnos", "exploratorio")
add("m28", r"^Efecto de 8:00 a 17:00", "M4", "noche_frente_a_dia", "dia 8-17", "theta_log", "homicidios diurnos", "exploratorio")
add("m28", r"^Errores agrupados por provincia", "M6", "inferencia_provincia", "t(G-1)", "theta_log", "total semanal", "exploratorio")
add("m28", r"^\(a\) Poisson", "M7", "estimadores_alternativos", "poisson", "theta_log", "total semanal", "exploratorio")
add("m28", r"^\(c\) Poisson solo cantones", "M7", "estimadores_alternativos", "poisson, cantones de total previo bajo", "theta_log", "total semanal", "exploratorio")
add("m28", r"^Efecto en llamadas de extorsión", "M8", "extorsion_ecu911", "llamadas de extorsion", "theta_log", "llamadas de extorsion ECU911", "exploratorio")
filas = []
for arch, pat, grupo, analisis, sub, medida, res, est in SPEC:
    n, linea = una(arch, pat)
    est_v = ee = lo = hi = pct = None
    if medida == "theta_log":
        m = RE_THETA.search(linea); assert m, linea; est_v, ee, lo, hi = map(float, m.groups())
    elif medida == "tau_log1p":
        m = RE_TAU.search(linea); assert m, linea; est_v, ee, lo, hi = map(float, m.groups())
    elif medida == "razon_razones":
        m = RE_RR.search(linea); assert m, linea; est_v, lo, hi = map(float, m.groups())
    elif medida == "ic_remuestreo":
        m = RE_PERC.search(linea); assert m, linea; lo, hi = map(float, m.groups())
    mp = RE_PCT.search(linea)
    if mp and medida == "theta_log": pct = float(mp.group(1))
    filas.append(dict(grupo=grupo, analisis=analisis, subanalisis=sub, medida=medida, resultado=res, estimador=est_v, ee=ee, ic95_lo=lo, ic95_hi=hi, efecto_pct=pct, estatus=est,
                      fuente_archivo=f"articulo_excepcion/output/{ARCH[arch].name}", linea_origen=n, texto_original=linea.strip()))
RES = pd.DataFrame(filas); RES.insert(0, "id", range(1, len(RES) + 1))
cur.execute("""create table modelos.resultado_causal (id int primary key, grupo text, analisis text, subanalisis text, medida text, resultado text, estimador double precision,
 ee double precision, ic95_lo double precision, ic95_hi double precision, efecto_pct double precision, estatus text, fuente_archivo text, linea_origen int, texto_original text)""")
copiar("modelos.resultado_causal", RES)
# ---- criterios (linea literal + veredicto parseado)
CRIT = [("m1", r"^CRITERIO M1:", "M1"), ("m1", r"^Permutación:", "M1 (potencia)"), ("triple", r"^CRITERIOS PARTE A", "TRIPLE"),
        ("robustez", r"^R1: todas", "R1"), ("robustez", r"^R2: SE", "R2"), ("robustez", r"^R3: SE", "R3"), ("robustez", r"^R1=TRUE", "R1-R3 (lectura segun el plan)"),
        ("m28", r"^M2: ", "M2"), ("m28", r"^M5: ", "M5"), ("m28", r"^M6: ", "M6")]
cr = []
for arch, pat, nom in CRIT:
    n, linea = una(arch, pat)
    cumple = False if "NO SE CUMPLE" in linea else True if re.search(r"SE CUMPLE|SE SOSTIENE", linea) else None
    cr.append(dict(analisis=nom, cumple=cumple, texto_original=linea.strip(), fuente_archivo=f"articulo_excepcion/output/{ARCH[arch].name}", linea_origen=n))
CR = pd.DataFrame(cr); CR.insert(0, "id", range(1, len(CR) + 1))
cur.execute("create table modelos.criterio_causal (id int primary key, analisis text, cumple boolean, texto_original text, fuente_archivo text, linea_origen int)"); copiar("modelos.criterio_causal", CR)
c.commit()
for t in ("decreto", "decreto_ambito", "episodio_toque", "episodio_canton", "resultado_causal", "criterio_causal"):
    cur.execute(f"select count(*) from modelos.{t}"); print(f"modelos.{t}: {cur.fetchone()[0]} filas")
print(RES[RES.analisis.isin(["total_semanal", "toque_vs_excepcion_sin_toque", "triple_diferencia"]) & RES.subanalisis.isin(["agrupado", "principal (errores por canton)"])][["analisis", "estimador", "ic95_lo", "ic95_hi", "efecto_pct"]].to_string(index=False))
print(CR[["analisis", "cumple"]].to_string(index=False))

