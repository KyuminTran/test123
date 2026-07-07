# Backend for test123 (demo)

This backend supports a DEMO mode so you can run the app locally without an InfluxDB or Postgres instance. Set the environment variable `DEMO=true` and the backend will return synthetic metrics and a simulated realtime stream.

How to run the demo locally (using docker-compose):

1. In the repo root, ensure you're on branch `scaffold/influx-fastapi`.
2. Start the services (the backend will run in DEMO mode):

   DEMO=true docker compose -f infra/docker-compose.yml up --build

3. Open the frontend at http://localhost:5173 and navigate to a server (e.g., /servers/srv-1).

Notes:
- If you want to run against a real InfluxDB 3 Core, unset DEMO or set DEMO=false and configure INFLUX_URL / INFLUX_TOKEN / INFLUX_BUCKET accordingly.
