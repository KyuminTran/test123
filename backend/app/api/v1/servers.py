@@
 from fastapi import APIRouter, HTTPException, Query
 from fastapi.responses import StreamingResponse
 from typing import Optional
 from app.influx_client import query_influx_v3_sql, _normalize_sql_result, BUCKET
 import asyncio
 import json
+import datetime
@@
 def _time_bucket_expr(interval: str) -> str:
@@
     return "date_trunc('minute', time) AS time"
+
+
+def _to_iso8601(t):
+    """Convert various time representations returned from Influx into an ISO8601 UTC string.
+
+    Handles:
+    - ISO strings (returns as-is)
+    - numeric epoch seconds or milliseconds
+    - objects that implement __str__ with ISO format
+    """
+    if t is None:
+        return None
+    # If already a string that looks like ISO, return it
+    if isinstance(t, str):
+        if 'T' in t or t.endswith('Z'):
+            return t
+        # try to interpret as number in string form
+        try:
+            num = float(t)
+            t = num
+        except Exception:
+            return t
+    # If numeric, determine seconds vs milliseconds
+    if isinstance(t, (int, float)):
+        # If it's in milliseconds (large number), convert
+        if t > 1e12:
+            ts = float(t) / 1000.0
+        else:
+            ts = float(t)
+        dt = datetime.datetime.utcfromtimestamp(ts)
+        return dt.replace(microsecond=0).isoformat() + 'Z'
+    # Fallback to str()
+    try:
+        return str(t)
+    except Exception:
+        return None
@@
-        normalized = []
-        for r in rows:
-            t = r.get('time') or r.get('minute') or r.get('_time')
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
@@
-                    t = r.get('time') or r.get('_time') or r.get('minute')
+                    t_raw = r.get('time') or r.get('_time') or r.get('minute')
+                    t = _to_iso8601(t_raw)
@@
-                        last_time = t
+                        last_time = t
*** End Patch
