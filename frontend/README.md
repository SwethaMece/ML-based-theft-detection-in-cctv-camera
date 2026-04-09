# Frontend

## Environment
Copy `.env.example` to `.env`.

## Run (PowerShell)
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\frontend"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
npm run dev
```

## URL
- http://localhost:5173

## Full System
Run `ml_service` and `backend` in parallel terminals as documented in root `README.md`.
