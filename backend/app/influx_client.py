import os
import requests
from typing import Any, Dict, List
import math

INFLUX_URL = os.getenv("INFLUX_URL", "http://influx:8181")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "changeme")
ORG = os.getenv("INFLUX_ORG", "my-org")
BUCKET = os.getenv("INFLUX_BUCKET", "Monitoring")
# Default query endpoint for InfluxDB 3 Core. Can be overridden with INFLUX_QUERY_URL
QUERY_ENDPOINT = os.getenv("INFLUX_QUERY_URL", f"{INFLUX_URL}/api/v3/query")


def query_influx_v3_sql(sql: str, database: str = None) -> Any:
    """Send a SQL query to InfluxDB 3 Core (/api/v3/query) and return parsed JSON if available.

    The request body follows the common InfluxDB 3 JSON pattern. Different
    deployments may accept slightly different keys ("sql" vs "query", "database" vs "bucket").
    This function uses a common shape and returns the raw JSON for downstream parsing.
    """
    url = QUERY_ENDPOINT
    headers = {
        "Authorization": f"Token {INFLUX_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {"sql": sql}
    if database:
        payload["database"] = database
    else:
        payload["database"] = BUCKET

    resp = requests.post(url, json=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    try:
        return resp.json()
    except ValueError:
        return resp.text


def _normalize_sql_result(resp_json: Any) -> List[Dict[str, Any]]:
    """Heuristic parser to convert common InfluxDB SQL JSON responses into a
    list of row dictionaries: [{col: val, ...}, ...].

    Supported shapes (best-effort):
    - {"tables": [{"columns": [...], "rows": [[...], ...]}, ...]}
    - {"results": [{"series": [{"columns": [...], "values": [[...], ...]}, ...]}, ...]}
    - {"columns": [...], "values": [[...], ...]}
    - [{'col':.., ...}, ...]

    If none match, returns [resp_json] as a fallback.
    """
    rows: List[Dict[str, Any]] = []

    if resp_json is None:
        return rows

    # Already a list of dicts
    if isinstance(resp_json, list) and all(isinstance(r, dict) for r in resp_json):
        return resp_json

    if isinstance(resp_json, dict):
        # "tables" pattern
        if "tables" in resp_json and isinstance(resp_json["tables"], list):
            for t in resp_json["tables"]:
                cols = t.get("columns") or t.get("columns", [])
                values = t.get("rows") or t.get("values") or []
                for v in values:
                    if isinstance(v, list):
                        row = {cols[i]: v[i] for i in range(min(len(cols), len(v)))}
                        rows.append(row)
                    elif isinstance(v, dict):
                        rows.append(v)
            return rows

        # "results" -> "series" pattern
        if "results" in resp_json and isinstance(resp_json["results"], list):
            for res in resp_json["results"]:
                # series pattern
                if isinstance(res, dict) and "series" in res and isinstance(res["series"], list):
                    for s in res["series"]:
                        cols = s.get("columns", [])
                        values = s.get("values", [])
                        for v in values:
                            if isinstance(v, list):
                                row = {cols[i]: v[i] for i in range(min(len(cols), len(v)))}
                                rows.append(row)
                            elif isinstance(v, dict):
                                rows.append(v)
            if rows:
                return rows

        # Top-level columns/values
        if "columns" in resp_json and "values" in resp_json:
            cols = resp_json.get("columns", [])
            values = resp_json.get("values", [])
            for v in values:
                if isinstance(v, list):
                    row = {cols[i]: v[i] for i in range(min(len(cols), len(v)))}
                    rows.append(row)
                elif isinstance(v, dict):
                    rows.append(v)
            return rows

        # "rows" or "data" array
        if "rows" in resp_json and isinstance(resp_json["rows"], list):
            return resp_json["rows"]
        if "data" in resp_json and isinstance(resp_json["data"], list):
            return resp_json["data"]

    # Fallback: wrap whatever we received
    return [resp_json]
