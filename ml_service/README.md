# ML Service

## Environment
Copy `.env.example` to `.env`.

## Run (PowerShell)
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\ml_service"
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

## Health
- http://localhost:8001/health

## Model evaluation and training

`ContextualActivityModel` is a conservative real-time fallback, not a claim of a trained theft classifier. For production accuracy, train a video model on consented/licensed theft and normal-activity clips split by camera/site (never adjacent frames across train and test). Include indoor/outdoor scenes, day/night lighting, camera heights/angles, crowd sizes, object types, pickup-and-return cases, and genuine theft. Track precision, recall, F1, false alarms per camera-hour, and time-to-alert; review false positives regularly and recalibrate thresholds before deployment.

## Full System
Run `backend` and `frontend` in parallel terminals as documented in root `README.md`.
