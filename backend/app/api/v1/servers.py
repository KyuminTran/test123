@@
 from fastapi import APIRouter, HTTPException, Query
 from fastapi.responses import StreamingResponse
 from typing import Optional
 from app.influx_client import query_influx_v3_sql, _normalize_sql_result, BUCKET
 import asyncio
 import json
 import datetime
+import os
+import math
+import random
@@
 router = APIRouter()
@@
 def _to_iso8601(t):
@@
     try:
         return str(t)
     except Exception:
         return None
+
+
+# Demo mode: generate synthetic data when DEMO=true
+DEMO_MODE = os.getenv("DEMO", "false").lower() in ("1", "true", "yes")
+
+
+def _generate_demo_points(start_dt: datetime.datetime, interval_seconds: int, count: int):
+    pts = []
+    for i in range(count):
+        ts = start_dt + datetime.timedelta(seconds=i * interval_seconds)
+        iso = ts.replace(microsecond=0).isoformat() + 'Z'
+        # synthetic signals
+        cpu = max(0.0, 20 + 15 * math.sin(i / 5.0) + random.uniform(-3, 3))
+        mem_used = 1024 + 100 * math.sin(i / 7.0) + random.uniform(-10, 10)
+        mem_total = 8192
+        disk_used = 50 + 5 * math.sin(i / 11.0) + random.uniform(-2, 2)
+        disk_total = 100
+        net_rx = abs(1000 * math.sin(i / 3.0) + random.uniform(-50, 50))
+        net_tx = abs(800 * math.cos(i / 4.0) + random.uniform(-40, 40))
+        pts.append({
+            'time': iso,
+            'cpu_percent': round(cpu, 2),
+            'mem_used': round(mem_used, 2),
+            'mem_total': mem_total,
+            'disk_used': round(disk_used, 2),
+            'disk_total': disk_total,
+            'net_rx': round(net_rx, 2),
+            'net_tx': round(net_tx, 2),
+        })
+    return pts
@@
 @router.get("/servers/{server_id}/metrics")
 async def get_metrics(
     server_id: str,
     start: str = Query("-1h"),
     interval: str = Query("1m"),
     limit: int = Query(1000),
 ):
-    # If client requested realtime via interval param, instruct them to use SSE endpoint
+    # If client requested realtime via interval param, instruct them to use SSE endpoint
     if interval.lower() in ("realtime", "real-time", "rt"):
         raise HTTPException(status_code=400, detail="Use the /metrics/realtime SSE endpoint for realtime data")
@@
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
-    try:
-        raw = query_influx_v3_sql(sql)
-        rows = _normalize_sql_result(raw)
-        normalized = []
-        for r in rows:
-            t_raw = r.get('time') or r.get('minute') or r.get('_time')
-            t = _to_iso8601(t_raw)
-            obj = {
-                'time': t,
-                'cpu_percent': r.get('cpu_percent'),
-                'mem_used': r.get('mem_used'),
-                'mem_total': r.get('mem_total'),
-                'disk_used': r.get('disk_used'),
-                'disk_total': r.get('disk_total'),
-                'net_rx': r.get('net_rx'),
-                'net_tx': r.get('net_tx'),
-            }
-            normalized.append(obj)
-    except Exception as e:
-        raise HTTPException(status_code=502, detail=str(e))
-
-    return {"data": normalized}
+    # If DEMO mode is enabled, generate synthetic points instead of querying Influx
+    if DEMO_MODE:
+        # determine interval seconds
+        import re
+        m = re.match(r"(\d+)([smhd])$", interval)
+        if m:
+            n = int(m.group(1))
+            unit = m.group(2)
+            unit_map = {'s':1, 'm':60, 'h':3600, 'd':86400}
+            secs = n * unit_map.get(unit, 60)
+        else:
+            secs = 60
+        # compute start datetime
+        # reuse _parse_start_to_sql but simpler: support '-Nm' '-Nh'
+        now = datetime.datetime.utcnow()
+        import re as _re
+        m2 = _re.match(r"-\s*(\d+)\s*([smhd])$", start)
+        if m2:
+            n2 = int(m2.group(1)); u2 = m2.group(2)
+            umap = {'s':'seconds','m':'minutes','h':'hours','d':'days'}
+            kwargs = {umap.get(u2,'minutes'): n2}
+            start_dt = now - datetime.timedelta(**kwargs)
+        else:
+            start_dt = now - datetime.timedelta(hours=1)
+        # compute number of points
+        total_seconds = int((now - start_dt).total_seconds())
+        count = max(1, min(limit, total_seconds // max(1, secs)))
+        pts = _generate_demo_points(start_dt, secs, count)
+        return {"data": pts}
+
+    try:
+        raw = query_influx_v3_sql(sql)
+        rows = _normalize_sql_result(raw)
+        normalized = []
+        for r in rows:
+            t_raw = r.get('time') or r.get('minute') or r.get('_time')
+            t = _to_iso8601(t_raw)
+            obj = {
+                'time': t,
+                'cpu_percent': r.get('cpu_percent'),
+                'mem_used': r.get('mem_used'),
+                'mem_total': r.get('mem_total'),
+                'disk_used': r.get('disk_used'),
+                'disk_total': r.get('disk_total'),
+                'net_rx': r.get('net_rx'),
+                'net_tx': r.get('net_tx'),
+            }
+            normalized.append(obj)
+    except Exception as e:
+        raise HTTPException(status_code=502, detail=str(e))
+
+    return {"data": normalized}
@@
     async def event_generator():
         last_time = None
         # Keep a small lookback window to avoid missing points
         lookback_seconds = max(10, poll_interval * 3)
         while True:
             try:
-                sql = f"SELECT time, cpu_percent, mem_used, mem_total, disk_used, disk_total, net_rx, net_tx FROM {BUCKET} WHERE server_id = '{server_id}' AND time >= now() - interval '{lookback_seconds} second' ORDER BY time;"
-                raw = query_influx_v3_sql(sql)
-                rows = _normalize_sql_result(raw)
-                for r in rows:
-                    t_raw = r.get('time') or r.get('_time') or r.get('minute')
-                    t = _to_iso8601(t_raw)
-                    # Only emit rows newer than last_time
-                    if last_time is None or (t and str(t) > str(last_time)):
-                        payload = {
-                            'time': t,
-                            'cpu_percent': r.get('cpu_percent'),
-                            'mem_used': r.get('mem_used'),
-                            'mem_total': r.get('mem_total'),
-                            'disk_used': r.get('disk_used'),
-                            'disk_total': r.get('disk_total'),
-                            'net_rx': r.get('net_rx'),
-                            'net_tx': r.get('net_tx'),
-                        }
-                        yield f"data: {json.dumps(payload)}\n\n"
-                        last_time = t
+                if DEMO_MODE:
+                    # generate a single new synthetic point
+                    now = datetime.datetime.utcnow().replace(microsecond=0)
+                    iso = now.isoformat() + 'Z'
+                    cpu = max(0.0, 20 + 15 * math.sin(random.random() * 10) + random.uniform(-3, 3))
+                    payload = {
+                        'time': iso,
+                        'cpu_percent': round(cpu, 2),
+                        'mem_used': round(1024 + random.uniform(-20,20),2),
+                        'mem_total': 8192,
+                        'disk_used': round(50 + random.uniform(-2,2),2),
+                        'disk_total': 100,
+                        'net_rx': round(abs(1000 * random.random()),2),
+                        'net_tx': round(abs(800 * random.random()),2),
+                    }
+                    yield f"data: {json.dumps(payload)}\n\n"
+                    last_time = payload['time']
+                else:
+                    sql = f"SELECT time, cpu_percent, mem_used, mem_total, disk_used, disk_total, net_rx, net_tx FROM {BUCKET} WHERE server_id = '{server_id}' AND time >= now() - interval '{lookback_seconds} second' ORDER BY time;"
+                    raw = query_influx_v3_sql(sql)
+                    rows = _normalize_sql_result(raw)
+                    for r in rows:
+                        t_raw = r.get('time') or r.get('_time') or r.get('minute')
+                        t = _to_iso8601(t_raw)
+                        # Only emit rows newer than last_time
+                        if last_time is None or (t and str(t) > str(last_time)):
+                            payload = {
+                                'time': t,
+                                'cpu_percent': r.get('cpu_percent'),
+                                'mem_used': r.get('mem_used'),
+                                'mem_total': r.get('mem_total'),
+                                'disk_used': r.get('disk_used'),
+                                'disk_total': r.get('disk_total'),
+                                'net_rx': r.get('net_rx'),
+                                'net_tx': r.get('net_tx'),
+                            }
+                            yield f"data: {json.dumps(payload)}\n\n"
+                            last_time = t
             except Exception:
                 # On error, continue and retry after sleep; optionally emit comments
                 yield f": error polling InfluxDB\n\n"
             await asyncio.sleep(poll_interval)
@@
 services:
-  influx:
-    image: influxdb:2.7
-    restart: unless-stopped
-    environment:
-      - INFLUXDB_ADMIN_USER=admin
-      - INFLUXDB_ADMIN_PASSWORD=admin
-    ports:
-      - '8086:8086'
-    volumes:
-      - influx-data:/var/lib/influxdb2
+  # Note: For demo mode we don't need a running InfluxDB service. Keep this
+  # service definition if you want to run a real InfluxDB instead of demo mode.
+  influx:
+    image: influxdb:2.7
+    restart: unless-stopped
+    environment:
+      - INFLUXDB_ADMIN_USER=admin
+      - INFLUXDB_ADMIN_PASSWORD=admin
+    ports:
+      - '8086:8086'
+    volumes:
+      - influx-data:/var/lib/influxdb2
@@
   backend:
     build:
       context: .
       dockerfile: backend/Dockerfile
     restart: unless-stopped
     environment:
+      - DEMO=true
       - INFLUX_URL=http://influx:8181
       - INFLUX_TOKEN=changeme
       - INFLUX_ORG=my-org
       - INFLUX_BUCKET=metrics
       - DATABASE_URL=postgresql://postgres:postgres@postgres:5432/test123
     ports:
       - '8000:8000'
     depends_on:
-      - influx
-      - postgres
+      - influx
+      - postgres
*** End Patch