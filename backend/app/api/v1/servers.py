from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from typing import Optional
from app.influx_client import query_influx_v3_sql, _normalize_sql_result, BUCKET
import asyncio
import json

router = APIRouter()

# simple in-memory server list placeholder
SERVERS = [
    {"id": "srv-1", "name": "server-1", "ip": "10.0.0.1"},
    {"id": "srv-2", "name": "server-2", "ip": "10.0.0.2"},
]


def _parse_start_to_sql(start: str) -> str:
    """Convert start shorthand like '-1h' or '-30m' into SQL expression like
    "now() - interval '1 hour'". If the input doesn't match, return it verbatim.
    """
    if not start:
        return "now() - interval '1 hour'"
    s = start.strip()
    if s.startswith("-"):
        # formats: -1h, -30m, -15s, -1d
        import re
        m = re.match(r"-\s*(\d+)\s*([smhd])$", s)
        if m:
            n = int(m.group(1))
            unit = m.group(2)
            unit_map = {"s": "second", "m": "minute", "h": "hour", "d": "day"}
            u = unit_map.get(unit, "minute")
            # singular or plural handled by SQL string (e.g. '1 minute')
            return f"now() - interval '{n} {u}'"
    # otherwise, assume the caller provided a valid SQL-date expression or absolute timestamp
    return s


def _time_bucket_expr(interval: str) -> str:
    """Return SQL expression to bucket time according to the provided interval string.

    Supported interval forms: '1m', '5m', '10m', '15m', '1h', etc.

    - For 1-minute buckets we use date_trunc('minute', time).
    - For N-minute (N>1) we use epoch-floor expression that returns a timestamp.
    """
    if not interval:
        interval = "1m"
    interval = interval.strip()
    # minute buckets
    import re
    m = re.match(r"(\d+)m$", interval)
    if m:
        n = int(m.group(1))
        if n == 1:
            return "date_trunc('minute', time) AS time"
        seconds = n * 60
        return f"TIMESTAMP 'epoch' + INTERVAL '1 second' * (FLOOR(EXTRACT(EPOCH FROM time)/{seconds}) * {seconds}) AS time"
    # hour buckets
    m = re.match(r"(\d+)h$", interval)
    if m:
        n = int(m.group(1))
        if n == 1:
            return "date_trunc('hour', time) AS time"
        seconds = n * 3600
        return f"TIMESTAMP 'epoch' + INTERVAL '1 second' * (FLOOR(EXTRACT(EPOCH FROM time)/{seconds}) * {seconds}) AS time"
    # default to 1 minute
    return "date_trunc('minute', time) AS time"


@router.get("/servers")
async def list_servers():
    return {"data": SERVERS}


@router.get("/servers/{server_id}/metrics")
async def get_metrics(
    server_id: str,
    start: str = Query("-1h"),
    interval: str = Query("1m"),
    limit: int = Query(1000),
):
    # If client requested realtime via interval param, instruct them to use SSE endpoint
    if interval.lower() in ("realtime", "real-time", "rt"):
        raise HTTPException(status_code=400, detail="Use the /metrics/realtime SSE endpoint for realtime data")

    # Validate interval allowed values (allow 1m,5m,10m,15m or any m/h)
    allowed = {"1m", "5m", "10m", "15m"}
    if interval.endswith('m'):
        pass

    # Build SQL query using date_trunc / epoch-floor bucket depending on interval
    start_sql = _parse_start_to_sql(start)
    time_expr = _time_bucket_expr(interval)

    sql = f"""
SELECT
  {time_expr},
  AVG(cpu_percent) AS cpu_percent,
  AVG(mem_used) AS mem_used,
  AVG(mem_total) AS mem_total,
  AVG(disk_used) AS disk_used,
  AVG(disk_total) AS disk_total,
  AVG(net_rx) AS net_rx,
  AVG(net_tx) AS net_tx
FROM
  {BUCKET}
WHERE
  server_id = '{server_id}' AND time >= {start_sql}
GROUP BY
  time
ORDER BY
  time
LIMIT {limit};
"""
    try:
        raw = query_influx_v3_sql(sql)
        rows = _normalize_sql_result(raw)
        normalized = []
        for r in rows:
            t = r.get('time') or r.get('minute') or r.get('_time')
            obj = {
                'time': t,
                'cpu_percent': r.get('cpu_percent'),
                'mem_used': r.get('mem_used'),
                'mem_total': r.get('mem_total'),
                'disk_used': r.get('disk_used'),
                'disk_total': r.get('disk_total'),
                'net_rx': r.get('net_rx'),
                'net_tx': r.get('net_tx'),
            }
            normalized.append(obj)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

    return {"data": normalized}


@router.get("/servers/{server_id}/metrics/realtime")
async def metrics_realtime(server_id: str, poll_interval: int = Query(2, ge=1, le=10)):
    """Stream realtime points for a server using Server-Sent Events (SSE).

    This implementation polls InfluxDB every `poll_interval` seconds and emits
    any new rows as SSE `data: <json>` events. Use this for simple realtime UI updates.
    """
    async def event_generator():
        last_time = None
        # Keep a small lookback window to avoid missing points
        lookback_seconds = max(10, poll_interval * 3)
        while True:
            try:
                sql = f"SELECT time, cpu_percent, mem_used, mem_total, disk_used, disk_total, net_rx, net_tx FROM {BUCKET} WHERE server_id = '{server_id}' AND time >= now() - interval '{lookback_seconds} second' ORDER BY time;"
                raw = query_influx_v3_sql(sql)
                rows = _normalize_sql_result(raw)
                for r in rows:
                    t = r.get('time') or r.get('_time') or r.get('minute')
                    # Only emit rows newer than last_time
                    if last_time is None or (t and str(t) > str(last_time)):
                        payload = {
                            'time': t,
                            'cpu_percent': r.get('cpu_percent'),
                            'mem_used': r.get('mem_used'),
                            'mem_total': r.get('mem_total'),
                            'disk_used': r.get('disk_used'),
                            'disk_total': r.get('disk_total'),
                            'net_rx': r.get('net_rx'),
                            'net_tx': r.get('net_tx'),
                        }
                        yield f"data: {json.dumps(payload)}\n\n"
                        last_time = t
            except Exception:
                # On error, continue and retry after sleep; optionally emit comments
                yield f": error polling InfluxDB\n\n"
            await asyncio.sleep(poll_interval)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
