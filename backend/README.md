# Backend

## Environment
Copy `.env.example` to `.env` and set MongoDB URL.

## Run (PowerShell)
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\backend"
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Health
- http://localhost:8000/health

## Auth
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me` (Bearer token)
- Registration now accepts `cameras: string[]` for multi-camera setup.

Protected routes now require `Authorization: Bearer <jwt>` and logs are scoped per user.
`POST /api/predict-frame` also accepts `camera_name` (multipart form field) and stores camera-specific logs.

## Full System
Run `ml_service` and `frontend` in parallel terminals as documented in root `README.md`.
