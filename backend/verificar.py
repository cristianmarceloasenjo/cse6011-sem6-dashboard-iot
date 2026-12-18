"""Pruebas contra una instancia local MySQL de práctica. Borra solo la fila que crea."""
from datetime import datetime,timedelta,timezone
import jwt
import httpx
from db import SENSOR,connect
from main import AUDIENCE,ISSUER,signer

prefix='/api/lecturas'
q={'sensor_id':SENSOR}
with httpx.Client(base_url='http://127.0.0.1:8000',timeout=8,trust_env=False) as c:
    baseline=c.get(prefix+'/ultima',params=q)
    assert baseline.status_code==200
    print('GET público de última lectura: 200',baseline.json())
    h=c.get(prefix,params={**q,'fecha_inicio':'2026-12-12','fecha_fin':'2026-12-12','limite':10})
    assert h.status_code==200 and h.json()['total']==578 and len(h.json()['items'])==10
    p2=c.get(prefix,params={**q,'fecha_inicio':'2026-12-12','fecha_fin':'2026-12-12','pagina':2,'limite':10})
    assert {r['id'] for r in p2.json()['items']}.isdisjoint(r['id'] for r in h.json()['items'])
    assert h.json()['items'][0]['id']=='883195-807e1134'
    print('Historial público, 578 registros, filtro y dos páginas distintas: OK')
    avg=c.get(prefix+'/promedios',params=q)
    assert avg.status_code==200 and any(x['registros']==578 for x in avg.json())
    print('Promedios públicos:',avg.json())
    assert c.get(prefix,params={**q,'fecha_inicio':'2025-01-01','fecha_fin':'2025-01-01'}).json()['total']==0
    assert c.get(prefix+'/ultima',params={'sensor_id':'estacion-sin-datos'}).json() is None
    print('Periodo vacío y dispositivo sin datos: OK')
    origin='http://localhost:5173'
    assert c.get(prefix,params=q,headers={'Origin':origin}).headers.get('access-control-allow-origin')==origin
    payload={'temperatura':24,'humedad':48}
    assert c.post(prefix,json=payload).status_code==401
    assert c.put(prefix+'/no-existe',json=payload).status_code==401
    print('Creación y actualización sin JWT: 401')
    now=datetime.now(timezone.utc)
    claims={'sub':SENSOR,'aud':AUDIENCE,'iss':ISSUER,'iat':now,'exp':now+timedelta(minutes=5),'scope':'lecturas:write'}
    def headers(cl):
        return {'Authorization':'Bearer '+jwt.encode(cl,signer(),algorithm='HS256')}
    assert c.post(prefix,json=payload,headers=headers({**claims,'sub':'otro-sensor'})).status_code==403
    assert c.post(prefix,json={**payload,'humedad':140},headers=headers(claims)).status_code==422
    new=c.post(prefix,json=payload,headers=headers(claims))
    assert new.status_code==201, new.text
    rid=new.json()['id']
    try:
        assert c.get(prefix+'/ultima',params=q).json()['id']==rid
        with connect() as (_,cur):
            cur.execute('SELECT id,humedad FROM lecturas WHERE id=%s',[rid])
            assert float(cur.fetchone()['humedad'])==48
        assert c.put(prefix+'/'+rid,json={**payload,'humedad':50},headers=headers(claims)).status_code==200
        assert c.get(prefix+'/ultima',params=q).json()['humedad']==50
        print('Prueba sintética autorizada: POST 201, verificada en MySQL y API; PUT 200.')
    finally:
        with connect() as (cn,cur):
            cur.execute('DELETE FROM lecturas WHERE id=%s',[rid]);cn.commit()
