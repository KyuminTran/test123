# Backend for test123

FastAPI scaffold connecting to InfluxDB and a relational DB for metadata and alerts.

Structure:
- app/main.py: FastAPI app and router registration
- app/influx_client.py: small helper to query Influx using HTTP
- app/api/v1: servers and auth routes (skeleton)
- app/db: models (SQLAlchemy models placeholder)

This is a scaffold for local development.
