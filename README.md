# Theft Detection Full Stack

Monorepo with:
- `frontend`: React + Tailwind dashboard (live camera, predictions, alerts, history)
- `backend`: FastAPI API gateway + Socket.IO + MongoDB logging + alert triggers
- `ml_service`: FastAPI ML inference service (dummy CNN+LSTM-style pipeline placeholder)

## Security Update
- JWT login/register is enabled.
- New users register with installer profile details:
  - Name
  - Installation location
  - CCTV camera type
  - Number of cameras and camera names
- Multi-camera monitoring is enabled with camera-specific alerts/logs.

## Python Version
Project targets **Python 3.14**.

## Quick Start
1. Copy env templates:
   - `backend/.env.example` -> `backend/.env`
   - `ml_service/.env.example` -> `ml_service/.env`
   - `frontend/.env.example` -> `frontend/.env`
2. Replace `MONGODB_URI` in `backend/.env` with your real MongoDB URL.
3. Start all services using 3 terminals.

## Run All Services (PowerShell)

### Terminal 1: ML Service
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\ml_service"
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### Terminal 2: Backend
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\backend"
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Terminal 3: Frontend
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\frontend"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
npm run dev
```

## URLs
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- ML service: http://localhost:8001
- Backend health: http://localhost:8000/health
- ML health: http://localhost:8001/health

## Notes
- If `py -3.14` is unavailable, run `py -0p` to see installed Python versions.
- Keep all 3 terminals running together for end-to-end output.
