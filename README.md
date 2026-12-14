# Uptime Pulse Monitor — self-hosted uptime monitoring with Discord & Telegram alerts

**Open-source website and API uptime monitor you can host yourself.** Checks your HTTP/HTTPS
endpoints on a schedule, measures latency, records incident history, alerts you on Discord and
Telegram the moment something goes down, and publishes a shareable public status page.

A free, self-hosted alternative to UptimeRobot, Better Uptime, Pingdom and StatusPage — no SaaS
account, no per-monitor pricing, your data stays on your own server.

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/flask-3.x-black)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Stars](https://img.shields.io/github/stars/techwithhanis/uptime-pulse-monitor?style=social)](https://github.com/techwithhanis/uptime-pulse-monitor/stargazers)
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


## FAQ

**Is this a free alternative to UptimeRobot?**
Yes. It is MIT licensed and self-hosted, so there is no monitor limit and no subscription.

**How do I get Discord or Telegram downtime alerts?**
Put a Discord webhook URL or a Telegram bot token and chat ID in `.env`. You get a `DOWN`
notification on the first failed check and a `RECOVERED` one when the service comes back.

**Can I monitor an API endpoint, not just a website?**
Yes — any HTTP/HTTPS URL, with the expected status code and check interval set per monitor.

**Where is the data stored?**
In a local SQLite file. No external database to run, and nothing leaves your server.

**Can I share a status page with customers?**
Yes, `/status` is a public page with uptime percentages and a recent incident timeline.

---

**Keywords:** self-hosted uptime monitor, open source uptime monitoring, website monitoring tool,
API monitoring, Discord uptime alerts, Telegram downtime bot, public status page, UptimeRobot
alternative, Better Uptime alternative, Pingdom alternative, Python Flask monitoring, SRE tooling.

Built by [TechWithHanish](https://github.com/techwithhanis). If it saves you a subscription, a star helps.
