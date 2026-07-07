import React, {useEffect, useState} from 'react'
import axios from 'axios'
import { Link } from 'react-router-dom'

export default function Inventory(){
  const [servers, setServers] = useState([])

  useEffect(()=>{
    axios.get('/api/v1/servers')
      .then(r=>setServers(r.data.data || []))
      .catch(()=>setServers([]))
  },[])

  return (
    <div>
      <h1 className="text-2xl font-bold">Server Inventory</h1>
      <table className="min-w-full mt-4">
        <thead>
          <tr>
            <th>ID</th>
            <th>Name</th>
            <th>IP</th>
          </tr>
        </thead>
        <tbody>
          {servers.map(s=> (
            <tr key={s.id}>
              <td><Link to={`/servers/${s.id}`}>{s.id}</Link></td>
              <td>{s.name}</td>
              <td>{s.ip}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
