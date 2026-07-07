import React from 'react'
import { useParams } from 'react-router-dom'

export default function ServerDetail(){
  const { id } = useParams()
  return (
    <div>
      <h1 className="text-2xl font-bold">Server {id}</h1>
      <p className="mt-4">Placeholder for CPU / RAM / Disk / Network charts (time-series)</p>
    </div>
  )
}
