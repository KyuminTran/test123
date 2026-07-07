import os
import requests
from typing import Any

INFLUX_URL = os.getenv("INFLUX_URL", "http://influx:8086")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "changeme")
ORG = os.getenv("INFLUX_ORG", "my-org")
BUCKET = os.getenv("INFLUX_BUCKET", "metrics")


def query_metrics_flux(flux_query: str) -> Any:
    """Run a Flux query against Influx HTTP API and return raw text.

    Note: Adjust headers/endpoint if using a different InfluxDB version.
    """
    url = f"{INFLUX_URL}/api/v2/query"
    headers = {
        "Authorization": f"Token {INFLUX_TOKEN}",
        "Accept": "application/csv",
        "Content-Type": "application/vnd.flux",
    }
    params = {"org": ORG}
    resp = requests.post(url, params=params, data=flux_query.encode("utf-8"), headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.text
