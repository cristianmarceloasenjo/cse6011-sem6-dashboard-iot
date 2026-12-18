import os
from datetime import date, datetime, time, timedelta
from typing import Annotated
from uuid import uuid4
from zoneinfo import ZoneInfo

import jwt
import mysql.connector
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from db import SENSOR, connect

ZONE = ZoneInfo('America/Santiago')
app = FastAPI(title='Estación meteorológica · SEM6')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('SEM6_ORIGINS',
    'http://localhost:5173,http://127.0.0.1:5173').split(','), allow_methods=['GET'],
    allow_headers=[], allow_credentials=False)
bearer = HTTPBearer(auto_error=False)
Sensor = Annotated[str, Query(min_length=1, max_length=64, pattern=r'^[a-zA-Z0-9_-]+$')]
COLUMNS = 'id, sensor_id, temperatura, humedad, fecha_ms, origen'
ISSUER = 'cse6011-sem6'
AUDIENCE = 'estacion-api'

class Reading(BaseModel):
    model_config = ConfigDict(extra='forbid')
    temperatura: Annotated[float, Field(ge=0, le=50, allow_inf_nan=False, strict=True)]
    humedad: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False, strict=True)]

def signer():
    secret = os.getenv('SEM6_JWT_SECRET','')
    if len(secret) < 32:
        raise HTTPException(503, 'La escritura no está configurada')
    return secret

def write_permission(cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    invalid = HTTPException(401, 'Se requiere un JWT válido', headers={'WWW-Authenticate':'Bearer'})
    if not cred:
        raise invalid
    try:
        claims = jwt.decode(cred.credentials, signer(), algorithms=['HS256'], issuer=ISSUER,
                            audience=AUDIENCE, options={'require':['sub','iat','exp']})
    except jwt.InvalidTokenError:
        raise invalid
    if claims['sub'] != SENSOR or claims.get('scope') != 'lecturas:write':
        raise HTTPException(403, 'El dispositivo no tiene permiso de escritura')
    return claims['sub']

@app.exception_handler(mysql.connector.Error)
def database_error(_request: Request, _exc: Exception):
    return JSONResponse(status_code=503, content={'detail':'MySQL no está disponible'})

def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, ZONE).isoformat(timespec='milliseconds')

def output(row):
    if row is None:
        return None
    return {**row, 'temperatura':float(row['temperatura']), 'humedad':float(row['humedad']),
            'fecha_hora':stamp(row['fecha_ms'])}

def window(sensor_id, inicio, fin):
    if inicio and fin and inicio > fin:
        raise HTTPException(422, 'La fecha inicial no puede ser posterior a la final')
    terms, args = ['sensor_id=%s'], [sensor_id]
    for d, op in [(inicio,'>='),(fin,'<')]:
        if d:
            if not 1970 <= d.year <= 2099:
                raise HTTPException(422, 'Seleccione fechas entre 1970 y 2099')
            bound = d + timedelta(days=1) if op == '<' else d
            terms.append(f'fecha_ms {op} %s')
            args.append(int(datetime.combine(bound,time.min,ZONE).timestamp()*1000))
    return ' AND '.join(terms), args

@app.get('/api/lecturas/ultima')
def last(sensor_id: Sensor):
    with connect() as (_, cur):
        cur.execute(f'SELECT {COLUMNS} FROM lecturas WHERE sensor_id=%s ORDER BY fecha_ms DESC, id DESC LIMIT 1', [sensor_id])
        return output(cur.fetchone())

@app.get('/api/lecturas')
def history(sensor_id: Sensor, fecha_inicio: date | None=None, fecha_fin: date | None=None,
            pagina: Annotated[int, Query(ge=1,le=10000)]=1,
            limite: Annotated[int, Query(ge=1,le=200)]=25):
    where, args = window(sensor_id,fecha_inicio,fecha_fin)
    with connect() as (_, cur):
        cur.execute(f'SELECT COUNT(*) AS total FROM lecturas WHERE {where}',args)
        total=cur.fetchone()['total']
        cur.execute(f'SELECT {COLUMNS} FROM lecturas WHERE {where} ORDER BY fecha_ms DESC,id DESC LIMIT %s OFFSET %s',
                    [*args,limite,(pagina-1)*limite])
        return {'items':[output(r) for r in cur.fetchall()],'total':total,'pagina':pagina,'limite':limite}

@app.get('/api/lecturas/promedios')
def averages(sensor_id: Sensor, fecha_inicio: date | None=None, fecha_fin: date | None=None):
    where, args = window(sensor_id,fecha_inicio,fecha_fin)
    grouped={}
    with connect() as (_, cur):
        cur.execute(f'SELECT fecha_ms, temperatura, humedad FROM lecturas WHERE {where}',args)
        for row in cur:
            day=stamp(row['fecha_ms'])[:10]
            accum=grouped.setdefault(day,[0,0,0])
            accum[0]+=row['temperatura']; accum[1]+=row['humedad']; accum[2]+=1
    return [{'fecha':day,'temperatura':round(float(t/n),2),'humedad':round(float(h/n),2),'registros':n}
            for day,(t,h,n) in sorted(grouped.items())]

@app.post('/api/lecturas', status_code=201)
def add(value: Reading, sensor: Annotated[str,Depends(write_permission)]):
    item={'id':uuid4().hex,'sensor_id':sensor,'temperatura':value.temperatura,'humedad':value.humedad,
          'fecha_ms':int(datetime.now().timestamp()*1000),'origen':'envio_api'}
    with connect() as (cn,cur):
        cur.execute(f'INSERT INTO lecturas ({COLUMNS}) VALUES (%s,%s,%s,%s,%s,%s)',list(item.values()))
        cn.commit()
    return output(item)

@app.put('/api/lecturas/{lectura_id}')
def update(lectura_id: str, value: Reading, sensor: Annotated[str,Depends(write_permission)]):
    with connect() as (cn,cur):
        cur.execute(f'SELECT {COLUMNS} FROM lecturas WHERE id=%s AND sensor_id=%s FOR UPDATE',[lectura_id,sensor])
        row=cur.fetchone()
        if not row:
            raise HTTPException(404,'Lectura no encontrada')
        cur.execute('UPDATE lecturas SET temperatura=%s, humedad=%s WHERE id=%s AND sensor_id=%s',
                    [value.temperatura,value.humedad,lectura_id,sensor])
        cn.commit()
        return output({**row,**value.model_dump()})
