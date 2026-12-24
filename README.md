# Cargo-Tracking-System
An end-to-end cloud-native Cargo &amp; Logistics Tracking API built with Python and FastAPI, managed across the full SDLC with automated testing, CI/CD, Docker, and cloud deployment.

## Run locally

Install the dependencies and start the application from the project directory:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` for the cargo operations dashboard. The dashboard uses the same FastAPI service and database as the API; create, track, update, and cancel shipments from the interface. API documentation remains available at `http://127.0.0.1:8000/docs`.
