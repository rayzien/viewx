<div align="center">

# ViewX — Headless Stream Engine & Control Panel

[![Developed By](https://img.shields.io/badge/Developer-rayzien-0affe4?style=for-the-badge&logo=github)](https://github.com/rayzien)
[![License: MIT](https://img.shields.io/badge/License-MIT-00ff66?style=for-the-badge)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

A modern, high-performance web dashboard and headless Playwright automation engine designed to simulate and verify YouTube video playback. Features real-time telemetry, bandwidth optimization ("Data Diet"), multi-tier fallback player navigation, and active watchdog protection.

</div>

---

## Features

- **Multi-Tier Navigation Fallbacks**: Traverses Embed Player -> Mobile Watch -> Desktop Watch for maximum reliability.
- **Dynamic Telemetry & Monitoring**: Dashboard tracks view statistics, active playback duration, audio state, and error codes in real-time.
- **Bandwidth Optimization**: Built-in "Data Diet" mode blocks ads, tracking analytics, and heavy image/font resources to minimize CPU, RAM, and bandwidth consumption.
- **Watchdog Pipeline Recovery**: Auto-recovering watchdog thread safely handles frozen or hung browser contexts.
- **Cross-Platform Compatibility**: Configured for Windows, Linux, Docker, Render, and Replit deployments.

---

## Installation & Local Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/rayzien/viewx.git
   cd viewx
   ```

2. **Create a virtual environment & install Python dependencies** (Python 3.10+):
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   # source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Install Playwright browser binaries**:
   ```bash
   python -m playwright install chromium
   ```

4. **Run the Flask application**:
   ```bash
   python main.py
   ```
   Open your browser and navigate to `http://127.0.0.1:8080` to access the Control Panel.

---

## Deployment Guides

### Deploying to Render

1. **Create a Web Service** on Render (or use `render.yaml`).
2. **Build Command**:
   ```bash
   chmod +x build.sh && ./build.sh
   ```
3. **Start Command**:
   ```bash
   python main.py
   ```
4. **Environment Variables**:
   - `PORT`: `8080` (Render sets this automatically, and Flask binds to it).
   - `SELF_URL`: (Optional) Explicit external URL of this service.
   - `RENDER_EXTERNAL_URL`: Auto-detected on Render containers.

### Awake Keep-Alive Heartbeat Mesh

ViewX includes a built-in Keep-Alive Gossip Sync Engine that integrates with the standalone **ViewX Awake** engine in `/awake`:

- **Endpoints Exposed**: `/hook` and `/hook.html` (`GET`, `POST`, and `OPTIONS` with CORS headers).
- **Bidirectional Gossip Protocol**: Captures peer URLs via `X-Awake-URL` and `X-Peers` headers, updates active nodes, and shares known peers.
- **Mutual Sync Thread**: `awake_ping_loop` periodically pings registered nodes every 30 seconds when peers are configured.

### Deploying to Replit

Use the included `replit.nix` configuration, install requirements, run `python -m playwright install chromium` if needed, and launch `python main.py`.

---

## Credits

Built and maintained by **[rayzien](https://github.com/rayzien)**.

- GitHub: [https://github.com/rayzien](https://github.com/rayzien)
- Repository: [https://github.com/rayzien/viewx](https://github.com/rayzien/viewx)

---

## License

Licensed under the [MIT License](LICENSE) — © 2026 [rayzien](https://github.com/rayzien).
