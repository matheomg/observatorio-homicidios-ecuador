"""Carga cruda de los homicidios del MDI a PostgreSQL (esquema crudo).
- crudo.homicidios_mdi: 2014-01-01 a 2026-09-30 (periodo de analisis).
- crudo.reserva_2026_q4: desde 2026-10-01 (reserva sellada; ningun modelo debe leerla).
Todas las columnas del archivo original se guardan como texto, sin transformar."""
import sys, pathlib, psycopg, pandas as pd
raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l:
        k, v = l.split("=", 1); env[k.strip()] = v.strip()
a = pd.read_pickle(raiz / "data" / "pact.pkl"); a["fuente"] = "mdi_2014_2025"
b = pd.read_pickle(raiz / "data" / "p26.pkl");  b["fuente"] = "mdi_2026"
d = pd.concat([a, b], ignore_index=True)
cols = [c for c in a.columns if c not in ("fuente",)]
d["fecha"] = pd.to_datetime(d["fecha"]); d["fecha_infraccion"] = pd.to_datetime(d["fecha_infraccion"])
corte = pd.Timestamp("2026-10-01")
principal, reserva = d[d.fecha < corte].copy(), d[d.fecha >= corte].copy()
def ddl(nombre):
    cs = ",\n".join(f"  {c} date" if c in ("fecha", "fecha_infraccion") else f"  {c} text" for c in cols)
    return f"drop table if exists crudo.{nombre};\ncreate table crudo.{nombre} (\n  id bigserial primary key,\n  fuente text not null,\n{cs}\n);"
c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"])
cur = c.cursor()
for nombre, df in (("homicidios_mdi", principal), ("reserva_2026_q4", reserva)):
    cur.execute(ddl(nombre))
    colsql = ", ".join(["fuente"] + cols)
    with cur.copy(f"copy crudo.{nombre} ({colsql}) from stdin") as cp:
        for fila in df[["fuente"] + cols].itertuples(index=False, name=None):
            cp.write_row([None if (isinstance(x, float) and x != x) or x is pd.NaT else (x.date() if hasattr(x, "date") and not isinstance(x, str) else x) for x in fila])
    cur.execute(f"comment on table crudo.{nombre} is 'Carga cruda del MDI; texto sin transformar'")
c.commit()
# verificacion contra el origen
for nombre, df in (("homicidios_mdi", principal), ("reserva_2026_q4", reserva)):
    cur.execute(f"select count(*), min(fecha), max(fecha) from crudo.{nombre}"); n, mn, mx = cur.fetchone()
    print(f"{nombre}: filas={n} (origen={len(df)}) rango={mn}..{mx}", "OK" if n == len(df) else "DIFERENCIA")
    cur.execute(f"select extract(year from fecha)::int, count(*) from crudo.{nombre} group by 1 order by 1")
    bd = dict(cur.fetchall()); og = df.fecha.dt.year.value_counts().sort_index().to_dict()
    print("  por anio coincide:", bd == og)
cur.execute("select count(*) from (select 1 from crudo.homicidios_mdi group by " + ",".join(cols) + " having count(*)>1) t"); print("grupos de filas identicas conservados:", cur.fetchone()[0])

