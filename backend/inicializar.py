import argparse
import csv
from pathlib import Path
from db import SCHEMA, connect

parser=argparse.ArgumentParser()
parser.add_argument('--solo-esquema',action='store_true')
if parser.parse_args().solo_esquema:
    with connect() as (cn,cur):
        cur.execute(SCHEMA)
        cn.commit()
    print('Esquema creado. No se importaron datos privados.')
    raise SystemExit(0)

with (Path(__file__).resolve().parents[1]/'datos'/'lecturas.csv').open(encoding='utf-8',newline='') as f:
    rows=[(r['registro'],r['id_sensor'],r['temperatura_c'],r['humedad_porcentaje'],int(r['timestamp_unix_ms']),'firebase_historico') for r in csv.DictReader(f)]
assert len(rows)==len({r[0] for r in rows})==578
with connect() as (cn,cur):
    cur.execute(SCHEMA)
    cur.executemany("""INSERT INTO lecturas (id,sensor_id,temperatura,humedad,fecha_ms,origen)
       VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE id=lecturas.id""",rows)
    cn.commit()
    cur.execute("SELECT COUNT(*) AS total FROM lecturas WHERE origen='firebase_historico'")
    print(cur.fetchone())
