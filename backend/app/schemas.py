from pydantic import BaseModel
from typing import Optional, Dict, Any

class ServerOut(BaseModel):
    id: str
    name: str
    ip: Optional[str]
    meta: Optional[Dict[str, Any]] = None

class MetricsQuery(BaseModel):
    start: Optional[str] = "-1h"
    interval: Optional[str] = "1m"
