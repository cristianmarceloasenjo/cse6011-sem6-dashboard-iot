import React, { useEffect, useState } from 'react'
import { CAlert, CBadge, CButton, CCard, CCardBody, CCardHeader, CContainer,
  CFormInput, CFormSelect, CRow, CCol, CSpinner, CTable } from '@coreui/react'
import { CChartBar, CChartLine } from '@coreui/react-chartjs'
import './scss/style.scss'
import './weather.css'

const API = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const IDS = (import.meta.env.VITE_SENSOR_IDS || 'esp32-s3-dht11-01').split(',').map(x=>x.trim()).filter(Boolean)
const INTERVAL = 15000
const LIMIT = 25
const timezone = 'America/Santiago'
const date = new Intl.DateTimeFormat('es-CL',{timeZone:timezone,dateStyle:'short',timeStyle:'medium'})
const time = new Intl.DateTimeFormat('es-CL',{timeZone:timezone, hour:'2-digit',minute:'2-digit',second:'2-digit'})
const num = new Intl.NumberFormat('es-CL',{maximumFractionDigits:2})
const shortDate = v => v.split('-').reverse().join('/')
const SOURCES = {firebase_historico:'Histórico importado a MySQL',envio_api:'Recibida por la API'}
async function query(path, params, signal) {
  const res = await fetch(API + '/api/lecturas' + path + '?' + new URLSearchParams(params), {signal, credentials:'omit'})
  if (!res.ok) throw new Error('La API respondió HTTP ' + res.status)
  return res.json()
}

function Metric({label,value,unit,detail}) {
  return <CCol xs={12} sm={6} xl={3}><CCard className="h-100"><CCardBody>
    <div className="metric-label">{label}</div>
    <div className="metric">{value ?? '—'} {value != null && <small>{unit}</small>}</div>
    {detail && <div className="small text-body-secondary">{detail}</div>}
  </CCardBody></CCard></CCol>
}
function Chart({heading, rows, field, unit, color, daily=false}) {
  const C = daily ? CChartBar : CChartLine
  const labels = rows.map(r=>daily ? shortDate(r.fecha) : time.format(r.fecha_ms))
  return <CCard className="h-100"><CCardHeader>{heading}</CCardHeader><CCardBody>
    {rows.length ? <div className="chart" role="img" aria-label={heading}>
      <C data={{labels,datasets:[{label:unit,data:rows.map(r=>r[field]),borderColor:color,
        backgroundColor:color,pointRadius:rows.length>50?0:2,tension:0,fill:false}]}}
      options={{responsive:true,maintainAspectRatio:false,animation:false,
        plugins:{legend:{display:false},tooltip:{callbacks:{title:(ctx)=>{
          const row=rows[ctx[0]?.dataIndex]; return daily ? shortDate(row.fecha) : date.format(row.fecha_ms)
        }}}},
        scales:{x:{title:{display:true,text:daily?'Fecha de Chile':'Hora de Chile'},ticks:{maxTicksLimit:6}},
          y:{title:{display:true,text:unit}}}}}/>
    </div> : <p className="mb-0 text-body-secondary">No hay lecturas para graficar.</p>}
  </CCardBody></CCard>
}

export default function App() {
  const [sensor,setSensor]=useState(IDS[0])
  const [draft,setDraft]=useState({inicio:'',fin:''})
  const [range,setRange]=useState({inicio:'',fin:''})
  const [page,setPage]=useState(1)
  const [revision,refresh]=useState(0)
  const [status,setStatus]=useState({loading:true,error:'',data:null})
  const invalid=Boolean(draft.inicio && draft.fin && draft.inicio>draft.fin)
  useEffect(()=>{
    const stop=new AbortController()
    let current
    const run=async (showLoading=false)=>{
      current?.abort()
      current=new AbortController()
      const active=current
      const signal=AbortSignal.any([stop.signal,active.signal,AbortSignal.timeout(10000)])
      if(showLoading) setStatus({loading:true,error:'',data:null})
      const base={sensor_id:sensor}
      const filter={...base,...(range.inicio?{fecha_inicio:range.inicio}:{}),...(range.fin?{fecha_fin:range.fin}:{})}
      try {
        const [last,table,trend,avg]=await Promise.all([
          query('/ultima',base,signal), query('',{...filter,pagina:page,limite:LIMIT},signal),
          query('',{...filter,pagina:1,limite:200},signal),query('/promedios',filter,signal),
        ])
        if (!stop.signal.aborted && !active.signal.aborted)
          setStatus({loading:false,error:'',data:{last,table,trend:trend.items.toReversed(),avg}})
      } catch (e) {
        if(!stop.signal.aborted && !active.signal.aborted)
          setStatus({loading:false,error:e.message,data:null})
      }
    }
    run(true)
    const timer=setInterval(run,INTERVAL)
    return ()=>{stop.abort();current?.abort();clearInterval(timer)}
  },[sensor,range,page,revision])
  const {data,error,loading}=status
  const last=data?.last
  const trend=data?.trend||[]
  const avg=data?.avg||[]
  const total=data?.table.total||0
  const pages=Math.max(1,Math.ceil(total/LIMIT))
  useEffect(()=>{ if(data && page>pages) setPage(pages) },[data,page,pages])
  return <>
    <header className="mast">
      <CContainer fluid="xl" className="mast-inner">
        <strong>Estación meteorológica</strong>
        <nav aria-label="Ir a una sección"><a href="#resumen">Resumen</a><a href="#graficos">Gráficos</a><a href="#historial">Historial</a></nav>
      </CContainer>
    </header>
    <CContainer fluid="xl" as="main" className="workspace py-4">
      <section id="resumen">
        <div className="hero">
          <div><p className="eyebrow">CSE6011 · SEMANA 6</p><h1>Monitoreo ambiental</h1>
          <p className="mb-0">ESP32-S3 + DHT11 · Temperatura y humedad relativa</p></div>
          <CBadge color={error?'danger':'light'} textColor={error?'white':'dark'}>{error?'API no disponible':'Consulta pública · solo lectura'}</CBadge>
        </div>
        <div className="controls">
          <div><label htmlFor="sensor">Dispositivo</label><CFormSelect id="sensor" value={sensor} onChange={e=>{setSensor(e.target.value);setPage(1)}}>{IDS.map(id=><option key={id}>{id}</option>)}</CFormSelect></div>
          <CButton color="primary" onClick={()=>refresh(n=>n+1)} disabled={loading}>Actualizar datos</CButton>
          <small className="text-body-secondary">Actualización automática cada 15 s · hora de Chile</small>
        </div>
        {loading && <CAlert color="info" role="status"><CSpinner size="sm" className="me-2"/>Consultando mediciones…</CAlert>}
        {error && <CAlert color="danger" role="alert">No se pudo conectar con la API. {error}. Comprueba FastAPI y MySQL e inténtalo de nuevo.</CAlert>}
        {data && !last && <CAlert color="warning">No hay lecturas para este dispositivo.</CAlert>}
        <CRow className="g-3">
          <Metric label="Temperatura" value={last ? num.format(last.temperatura) : null} unit="°C"/>
          <Metric label="Humedad relativa" value={last ? num.format(last.humedad) : null} unit="%"/>
          <Metric label="Fecha y hora del último registro" value={last ? date.format(last.fecha_ms) : null} detail={last&&SOURCES[last.origen]}/>
          <Metric label="Dispositivo" value={last?.sensor_id || sensor} detail="Identificador de estación"/>
        </CRow>
      </section>
      <section id="graficos" className="mt-4">
        <h2>Explorar mediciones</h2>
        <form className="filters" onSubmit={e=>{e.preventDefault();if(!invalid){setRange({...draft});setPage(1)}}}>
          <div><label htmlFor="inicio">Fecha inicial</label><CFormInput id="inicio" type="date" value={draft.inicio} onChange={e=>setDraft({...draft,inicio:e.target.value})}/></div>
          <div><label htmlFor="fin">Fecha final</label><CFormInput id="fin" type="date" value={draft.fin} onChange={e=>setDraft({...draft,fin:e.target.value})}/></div>
          <CButton color="primary" type="submit" disabled={invalid}>Aplicar filtros</CButton>
          <CButton color="secondary" variant="outline" type="button" onClick={()=>{setDraft({inicio:'',fin:''});setRange({inicio:'',fin:''});setPage(1)}}>Limpiar filtros</CButton>
        </form>
        {invalid && <p className="text-danger" role="alert">La fecha inicial no puede ser posterior a la final.</p>}
        <p className="small text-body-secondary">La tabla y los gráficos usan el mismo filtro. La evolución muestra hasta las últimas 200 lecturas del intervalo; los promedios usan todo el intervalo.</p>
        {data && <CRow className="g-3">
          <CCol md={6}><Chart heading="Evolución de temperatura" rows={trend} field="temperatura" unit="°C" color="#c25227"/></CCol>
          <CCol md={6}><Chart heading="Evolución de humedad" rows={trend} field="humedad" unit="%" color="#007e90"/></CCol>
          <CCol md={6}><Chart heading="Promedio diario · temperatura" rows={avg} field="temperatura" unit="°C" color="#c25227" daily/></CCol>
          <CCol md={6}><Chart heading="Promedio diario · humedad" rows={avg} field="humedad" unit="%" color="#007e90" daily/></CCol>
        </CRow>}
      </section>
      <section id="historial" className="mt-4">
        <h2>Historial de lecturas</h2>
        <CCard><CCardBody>
          {data && !total && <p role="status" className="mb-0">No hay mediciones para el dispositivo y periodo seleccionados.</p>}
          {data && total>0 && <>
          <CTable responsive hover striped>
            <thead><tr><th scope="col">Lectura</th><th scope="col">Dispositivo</th><th scope="col">Fecha y hora (Chile)</th><th scope="col">Temperatura (°C)</th><th scope="col">Humedad (%)</th></tr></thead>
            <tbody>{data.table.items.map(r=><tr key={r.id}><td><code>{r.id}</code></td><td>{r.sensor_id}</td><td>{date.format(r.fecha_ms)}</td><td>{num.format(r.temperatura)}</td><td>{num.format(r.humedad)}</td></tr>)}</tbody>
          </CTable>
          <div className="pager"><span>{num.format(total)} registros · página {page} de {pages}</span>
            <CButton color="secondary" variant="outline" disabled={page===1} onClick={()=>setPage(page-1)}>Anterior</CButton>
            <CButton color="secondary" variant="outline" disabled={page>=pages} onClick={()=>setPage(page+1)}>Siguiente</CButton>
          </div></>}
          {!data && <p className="mb-0 text-body-secondary">{loading?'Cargando historial…':'Historial no disponible.'}</p>}
        </CCardBody></CCard>
      </section>
      <footer className="mt-4 small text-body-secondary">CSE6011 · Adaptación de CoreUI Free React Admin Template (MIT).</footer>
    </CContainer>
  </>
}
