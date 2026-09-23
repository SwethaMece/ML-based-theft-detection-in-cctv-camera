# Backend

## Environment
Copy `.env.example` to `.env` and set MongoDB URL.

## Run (PowerShell)
```powershell
cd "C:\Users\Swetha\Desktop\theft detection\backend"
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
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

## Context-aware alerts and phone escalation

The inference service keeps a separate activity sequence for every camera. It uses multi-frame pickup/flee and motion cues, detects the number of people, and discounts normal multi-person activity. A single frame cannot create a theft decision.

Register an E.164 phone number (for example, `+919876543210`). Set these optional backend environment variables to send critical prolonged-activity alerts by SMS and automated call through Twilio:

```env
PROLONGED_SUSPICION_MINUTES=10
TWILIO_ACCOUNT_SID=...
TWILIO_AUTH_TOKEN=...
TWILIO_FROM_NUMBER=+1...
TWILIO_CALL_URL=https://your-server.example/voice-response
```

Without these values the dashboard alert remains active, but no third-party phone message or call is sent.

### Twilio setup checklist

1. Create a Twilio account and add billing/credits. Trial accounts can only message or call recipient numbers verified in the Twilio console.
2. Copy the **Account SID** and **Auth Token** from the Twilio Console into `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN`.
3. Buy or configure a Twilio phone number with both **SMS** and **Voice** capabilities. Put it in `TWILIO_FROM_NUMBER` using E.164 format.
4. Register the user's own phone number in the dashboard using E.164 format. On a trial account, verify that number in Twilio first. Ensure regional SMS/Voice permissions and any required regulatory registration are enabled for the destination country.
5. For automated calls, expose this backend over public HTTPS (localhost cannot be reached by Twilio) and set `PUBLIC_BASE_URL=https://your-domain.example`. The application then uses `/api/twilio/voice` as the TwiML call instruction. Alternatively set `TWILIO_CALL_URL` to another public TwiML endpoint.
6. Restart the backend after editing `.env`, then use **Send test SMS** in the dashboard. The UI lists every missing setting instead of a generic configuration message.

Twilio accepts a request before it delivers it to a handset; the dashboard's "accepted by delivery provider" status confirms that handoff, while Twilio Console message/call logs provide final carrier diagnostics.

## Telegram alerts

Telegram is the primary alert channel. Create a bot with [@BotFather](https://t.me/BotFather), copy its token into `TELEGRAM_BOT_TOKEN`, then send `/start` to that bot from the Telegram account that should receive alerts. Obtain that account's numeric chat ID (for example by calling the Bot API `getUpdates` after sending the bot a message), save it in the dashboard, and select **Send test Telegram alert**. The dashboard reports separately if the bot token or chat ID is missing.

## Full System
Run `ml_service` and `frontend` in parallel terminals as documented in root `README.md`.
