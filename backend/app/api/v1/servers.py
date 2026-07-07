from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from app.influx_client import query_metrics_flux

router = APIRouter()

# simple in-memory server list placeholder
SERVERS = [
    {"id": "srv-1", "name": "server-1", "ip": "10.0.0.1"},
    {"id": "srv-2", "name": "server-2", "ip": "10.0.0.2"},
]

@router.get("/servers")
async def list_servers():
    return {"data": SERVERS}

@router.get("/servers/{server_id}/metrics")
async def get_metrics(server_id: str, start: Optional[str] = Query("-1h"), interval: Optional[str] = Query("1m")):
    # Example Flux query; customize fields/tags to your Influx schema
    flux = f'''
from(bucket: "{BUCKET}")
  |> range(start: {start})
  |> filter(fn: (r) => r._measurement == "metrics" and r.server_id == "{server_id}")
  |> aggregateWindow(every: {interval}, fn: mean)
  |> yield(name: "mean")
'''
    try:
        data = query_metrics_flux(flux)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"data": data}
