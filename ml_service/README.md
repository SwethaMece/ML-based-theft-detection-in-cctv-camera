# ML Service

## Environment
Copy `.env.example` to `.env`.

## Run (PowerShell)
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\ml_service"
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

## Health
- http://localhost:8001/health

## Full System
Run `backend` and `frontend` in parallel terminals as documented in root `README.md`.
