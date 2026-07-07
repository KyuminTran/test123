import React, {useEffect, useState, useRef} from 'react'
import axios from 'axios'
import { useParams } from 'react-router-dom'
import ReactECharts from 'echarts-for-react'

export default function ServerDetail(){
  const { id } = useParams()
  const [interval, setInterval] = useState('1m')
  const [points, setPoints] = useState([])
  const evtRef = useRef(null)

  useEffect(()=>{
    // fetch aggregated when interval != realtime
    if(interval !== 'realtime'){
      if(evtRef.current){
        evtRef.current.close()
        evtRef.current = null
      }
      axios.get(`/api/v1/servers/${id}/metrics?start=-1h&interval=${interval}`)
        .then(r=>{
          const data = r.data.data || []
          setPoints(data.map(p=>({time: p.time, cpu: p.cpu_percent})) )
        })
        .catch(()=>setPoints([]))
    } else {
      // realtime via SSE
      const es = new EventSource(`/api/v1/servers/${id}/metrics/realtime?poll_interval=2`)
      evtRef.current = es
      es.onmessage = e => {
        try{
          const p = JSON.parse(e.data)
          setPoints(prev=>{
            const next = [...prev, {time: p.time, cpu: p.cpu_percent}]
            // keep last 120 points
            if(next.length>120) next.splice(0, next.length-120)
            return next
          })
        }catch(err){ }
      }
      es.onerror = () => {
        // try to reconnect logic could go here
        // es.close()
      }
      return ()=>{ es.close(); evtRef.current = null }
    }
  },[id, interval])

  const times = points.map(p=>p.time)
  const cpus = points.map(p=>p.cpu)

  const option = {
    title: { text: `CPU % - ${id}` },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: times },
    yAxis: { type: 'value' },
    series: [ { name: 'cpu', type: 'line', data: cpus, smooth: true } ]
  }

  return (
    <div>
      <h1 className="text-2xl font-bold">Server {id}</h1>
      <div className="mt-4 flex gap-4 items-center">
        <label className="font-medium">Interval:</label>
        <select value={interval} onChange={e=>setInterval(e.target.value)} className="border p-1">
          <option value="1m">1 minute</option>
          <option value="5m">5 minutes</option>
          <option value="10m">10 minutes</option>
          <option value="15m">15 minutes</option>
          <option value="realtime">Realtime</option>
        </select>
      </div>
      <div className="mt-4" style={{height: 400}}>
        <ReactECharts option={option} style={{height: '100%'}} />
      </div>
    </div>
  )
}
