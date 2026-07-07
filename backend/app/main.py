from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import servers, auth

app = FastAPI(title="test123 - Monitoring Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(servers.router, prefix="/api/v1", tags=["servers"])


@app.get("/health")
async def health():
    return {"status": "ok"}
