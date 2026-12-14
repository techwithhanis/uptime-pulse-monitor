# Uptime Pulse Monitor — TechWithHanish

A lightweight, self-hosted HTTP/API uptime monitoring platform with **Discord & Telegram webhook alerts**, latency tracking, incident history, and a **Public Status Page** — built by **TechWithHanish** (`techwithhanish`).

## Features

- **Background Uptime Scheduler** — Periodically checks HTTP/HTTPS endpoints with configurable intervals and expected status codes.
- **Discord & Telegram Alerts (Add-on)** — Instant `DOWN` and `RECOVERED` notifications via webhook/bot API.
- **Public Status Page (`/status`)** — Shareable service status overview with uptime % and recent incident timeline.
- **Admin Dashboard (`/`)** — Dark-mode UI to add, pause/resume, delete, and manually trigger checks.
- **SQLite Persistence & Docker Ready** — Zero external database needed.

## Quick Start

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
python main.py
```

Open `http://127.0.0.1:5050` for the dashboard or `http://127.0.0.1:5050/status` for the public status page.

## Docker

```bash
docker build -t techwithhanish-uptime .
docker run -p 5050:5050 --env-file .env techwithhanish-uptime
```

## Testing

```bash
pytest -v
```

## Author & License

Built by **TechWithHanish** (`techwithhanish`) under the [MIT License](LICENSE).
