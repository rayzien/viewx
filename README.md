# ViewX

Headless stream engine and web control panel built with Flask and Playwright, bundled with the ViewX Awake keep-alive heartbeat service.

Built and maintained by [rayzien](https://github.com/rayzien) at [https://github.com/rayzien/viewx](https://github.com/rayzien/viewx).

## Overview

ViewX provides a browser-based dashboard to configure, monitor, and verify headless or headed Playwright media playback sessions in real time, along with an optional multi-peer heartbeat service (`awake/`) for keeping deployed instances responsive.

## Features

- **Web Control Panel**: Flask dashboard with Dashboard (`/`), Analytics (`/analytics`), and Settings (`/settings`) views plus live telemetry polling (`/api/stats`).
- **Multi-Candidate Playback Flow**: Resolves video IDs across standard watch, mobile watch, short, and embed URLs, with optional search-and-find navigation.
- **Data Diet Resource Filtering**: Aborts selected ad, tracking, image, and font requests to reduce bandwidth and memory usage, tracking estimated megabytes saved.
- **Watchdog & Cooldown Controls**: Tracks heartbeat timestamps in `main.py`, cancels stalled runs on timeout, and supports configurable cooldown delays and region profiles.
- **State Persistence**: Stores runtime metrics and settings in `bot_state.json` (overrideable via `VIEWX_STATE_FILE`).
- **Awake Heartbeat Mesh**: Exposes `/hook` and `/hook.html` endpoints with CORS headers and gossip peer synchronization alongside the standalone WSGI server in [awake/README.md](awake/README.md).

## Project Structure

- `main.py` - Flask control panel, state persistence, background loop worker, watchdog, and Awake gossip sync.
- `view.py` - Playwright `ViewEngine`, URL ID extraction, resource filtering, playback controls, and telemetry capture.
- `info.py` - Geographic region profiles and cooldown timer engine.
- `logger.py` - Console stream wrapper and ANSI log formatter.
- `templates/` - Dashboard (`index.html`), Analytics (`analytics.html`), and Settings (`settings.html`) templates.
- `awake/` - Standalone zero-dependency WSGI keep-alive service (`awake/main.py`, `awake/templates/index.html`, `awake/wasmer.toml`).
- `tests/test_viewx.py` - Unit and integration tests for routes, templates, JS syntax, and Awake endpoints.

## Local Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/rayzien/viewx.git
   cd viewx
   ```

2. Create a virtual environment and install dependencies (Python 3.10+):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m playwright install chromium
   ```
   On Linux or macOS:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python -m playwright install chromium
   ```

3. Start the Flask control panel:
   ```bash
   python main.py
   ```
   Open `http://127.0.0.1:8080/` in your browser.

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `PORT` | `8080` | HTTP server port for Flask |
| `VIEWX_STATE_FILE` | `bot_state.json` | Path to the persisted JSON state file |
| `SELF_URL` | `None` | Explicit external URL advertised in Awake gossip headers |
| `RENDER_EXTERNAL_URL` | `None` | External URL auto-read when running on Render |

## Endpoints

| Route | Method | Purpose |
| :--- | :--- | :--- |
| `/` | `GET` | Main control panel dashboard |
| `/analytics` | `GET` | Telemetry history and summary metrics |
| `/settings` | `GET` | Engine and browser configuration form |
| `/update` | `POST` | Applies configuration form changes |
| `/api/stats` | `GET` | Returns live `BOT_STATE` JSON payload |
| `/api/toggle` | `POST` | Toggles engine loop state (`Running Loops` / `Idle / Waiting`) |
| `/api/toggle_headless` | `POST` | Toggles headless browser mode |
| `/hook`, `/hook.html` | `GET`, `POST`, `OPTIONS` | Awake peer discovery and pulse endpoint |

## Deployment

- **Docker**: Build and run using `Dockerfile` (based on `mcr.microsoft.com/playwright/python:v1.42.0-jammy`, exposing port `8080`).
- **Render**: Use `render.yaml` with `build.sh` as the build script and `python main.py` as the start command.
- **Replit**: Configured via `replit.nix`.
- **Awake Standalone**: See [awake/README.md](awake/README.md) for standalone WSGI and Wasmer configuration.

## Testing

Run the test suite with `pytest` (ensure no runtime `bot_state.json` exists in the repo root if running cleanliness guards):

```bash
pytest -v
```

## License

Licensed under the [MIT License](LICENSE) - Copyright 2026 [rayzien](https://github.com/rayzien).
