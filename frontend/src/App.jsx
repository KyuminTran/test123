import React from 'react'
import { Routes, Route, Link } from 'react-router-dom'
import Dashboard from './pages/Dashboard'
import Inventory from './pages/Inventory'
import ServerDetail from './pages/ServerDetail'

export default function App(){
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white shadow p-4">
        <div className="container mx-auto flex gap-4">
          <Link to="/">Dashboard</Link>
          <Link to="/inventory">Inventory</Link>
        </div>
      </header>
      <main className="container mx-auto p-4">
        <Routes>
          <Route path="/" element={<Dashboard/>} />
          <Route path="/inventory" element={<Inventory/>} />
          <Route path="/servers/:id" element={<ServerDetail/>} />
        </Routes>
      </main>
    </div>
  )
}
