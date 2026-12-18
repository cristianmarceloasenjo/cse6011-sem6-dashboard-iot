"""Lee el monitor serie del ESP32, sin cambiar el sketch. Envía lecturas nuevas a FastAPI."""
import argparse
from getpass import getpass
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import serial

p=argparse.ArgumentParser()
p.add_argument('puerto',help='Ejemplo: COM6')
p.add_argument('--limite',type=int,default=3)
p.add_argument('--api',default='http://127.0.0.1:8000')
args=p.parse_args()
if not 1 <= args.limite <= 100:
    p.error('El límite debe estar entre 1 y 100')
if not (args.api.startswith('https://') or args.api == 'http://127.0.0.1:8000'):
    p.error('Usa localhost predeterminado o HTTPS con un certificado válido')
token=getpass('JWT de la estación (no se muestra): ').strip()
pattern=re.compile(r'Temperatura:\s*(-?[\d.,]+)\s*°?C\s*\|\s*Humedad:\s*([\d.,]+)\s*%',re.I)
try:
    with serial.Serial(args.puerto,115200,timeout=10) as device:
        accepted=0
        while accepted < args.limite:
            line=device.readline().decode('utf-8',errors='replace')
            match=pattern.search(line)
            if not match:
                if not line: print('Esperando datos del ESP32…',flush=True)
                continue
            t,h=(float(v.replace(',','.')) for v in match.groups())
            req=Request(args.api.rstrip('/')+'/api/lecturas',method='POST',
                data=json.dumps({'temperatura':t,'humedad':h}).encode(),
                headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
            with urlopen(req,timeout=10) as res:
                reading=json.load(res)
                accepted+=1
                print(f"Serie: {t} °C / {h} % → HTTP {res.status} → ID {reading['id']} | {reading['fecha_hora']}",flush=True)
except (HTTPError,URLError,serial.SerialException,TimeoutError) as e:
    raise SystemExit(f'No se completó el envío: {e}')
