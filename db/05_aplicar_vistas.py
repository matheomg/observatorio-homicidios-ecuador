import pathlib, psycopg
raiz = pathlib.Path(__file__).resolve().parent.parent
env = {}
for l in open(raiz / ".env", encoding="utf-8-sig"):
    if "=" in l: k, v = l.split("=", 1); env[k.strip()] = v.strip()
c = psycopg.connect(host=env["PGHOST"], port=env["PGPORT"], dbname=env["APP_DB"], user=env["APP_USER"], password=env["APP_PASSWORD"])
c.execute(open(raiz / "db" / "04_vistas_api.sql", encoding="utf-8-sig").read()); c.commit()
print("vistas creadas:", [r[0] for r in c.execute("select table_name from information_schema.views where table_schema='api' order by 1")])

