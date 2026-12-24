# ◈ ViewX Awake — Keep-Alive Heartbeat Engine

> **ViewX Awake** · Ultra-Low-Latency Multi-Target Heartbeat Engine  
> Wasmer-Native · Zero-Dependency · P2P Mesh Synchronisation · Configurable Pulse Emitter  
> Built and maintained by **[rayzien](https://github.com/rayzien)**

---

## ◎ Overview

**ViewX Awake** is the standalone watchdog and keep-alive engine bundled with ViewX. Built entirely on Python's standard library with no third-party dependencies, it runs natively on **Wasmer**, Render, or any WSGI runner.

Its mission is to keep registered nodes, mirrors, and ViewX `/hook` telemetry endpoints awake — avoiding idle sleep timeouts on cloud platforms — through a configurable pulse cycle and **P2P Gossip Mesh Networking**.

---

## ◉ Key Features

| Feature | Description |
| :--- | :--- |
| **Multi-Target Pulsing** | Simultaneously manages keep-alive targets via parallel threads |
| **Configurable Frequency** | Pulse interval from 1s to 120s (default 30s) |
| **P2P Gossip Mesh** | Nodes exchange active peer lists via `X-Peers` headers for dynamic auto-discovery |
| **Self-Ping Watchdog** | Internal 55s loop hits `/api/cron-pulse` to maintain liveness |
| **Atomic Persistence** | Target state writes atomically to `targets.json` via `.tmp` swap |
| **Zero External Dependencies** | Pure Python (`urllib`, `threading`, `json`, `os`) |
| **Auto Self-URL Detection** | Detects and registers its public URL on the first external request |
| **CORS-Ready WSGI** | CORS headers on every response for cross-origin dashboard access |

---

## ◈ API Specification

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Main real-time dashboard UI |
| `/api/status` | `GET` | Returns full global watchdog state as JSON |
| `/api/cron-pulse` | `GET` | Internal cron heartbeat — streams keepalive spaces then returns `{"status":"ok"}` |
| `/hook`, `/api/hook`, `/hook.html` | `GET` | Inbound pulse receiver; returns peer list for gossip mesh |
| `/api/add` | `POST` | Register a target URL with optional label |
| `/api/remove` | `POST` | Remove a target by URL |
| `/api/toggle` | `POST` | Pause or resume a target pulse |
| `/api/set-self-url` | `POST` | Configure this node's public self-URL |
| `/api/set-config` | `POST` | Update runtime config (`ping_interval`, `p2p_mesh`) |

---

## ◎ Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `PORT` | `8080` | HTTP server port |
| `SELF_URL` | auto-detected | This deployer instance's public URL |
| `AWAKE_URL` | alias for `SELF_URL` | Alternative self-URL env override |
| `AWAKE_TARGETS` | `[]` | JSON array of target URLs/objects to inject at startup |
| `AWAKE_TARGETS_FILE` | `awake/targets.json` | Optional custom path for persisted targets |

---

## ◫ Local Development

```bash
python awake/main.py
```

---

## Credits & License

Built by **[rayzien](https://github.com/rayzien)** — [https://github.com/rayzien/viewx](https://github.com/rayzien/viewx).  
Licensed under the **MIT License** (see root [LICENSE](../LICENSE)).
