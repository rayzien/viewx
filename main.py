# ViewX — Headless Stream Engine & Control Panel
# Built & maintained by rayzien (https://github.com/rayzien)

import threading
import asyncio
import os
import time
import json
from flask import Flask, render_template, request, redirect, url_for, jsonify
from logger import log
from view import ViewEngine

app = Flask(__name__)

STATE_FILE = os.environ.get("VIEWX_STATE_FILE", "bot_state.json")

DEFAULT_STATE = {
    "raw_urls": "",
    "target_url": "",
    "url_queue": [],
    "current_video": "None Active",
    "watch_mode": "actual",
    "watch_time": 60,
    "watch_time_custom": 60,
    "max_loops_requested": 10,
    "infinite_loops": False,
    "search_mode": False,
    "search_query": "",
    "target_channel": "",
    "mock_geo": True,
    "auto_proxy_scrape": True,
    "current_loop_count": 0,
    "elapsed_seconds": 0,
    "total_views": 0,
    "errors": 0,
    "bytes_saved_mb": 0.0,
    "status": "Idle / Waiting",
    "view_verified": "Waiting...",
    "current_action": "Sleeping",
    "last_active_timestamp": time.time(),
    "watchdog_trips": 0,
    "current_country": "System Idle",
    "current_city": "Awaiting Pipeline...",
    "region_route": "AUTO",
    "cooldown_delay": 0,
    "current_video_muted": False,
    "awake_peers": [],
    "self_url": None
}

def load_persisted_state():
    """Loads previous session metrics and target details if available on disk."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                saved["last_active_timestamp"] = time.time()
                saved["status"] = saved.get("status", "Idle / Waiting")
                saved["current_action"] = "System Ready"
                # Ensure defaults for new fields:
                saved["watch_mode"] = saved.get("watch_mode", "actual")
                saved["watch_time_custom"] = saved.get("watch_time_custom", 60)
                saved["infinite_loops"] = saved.get("infinite_loops", False)
                saved["search_mode"] = saved.get("search_mode", False)
                saved["search_query"] = saved.get("search_query", "")
                saved["target_channel"] = saved.get("target_channel", "")
                saved["mock_geo"] = saved.get("mock_geo", True)
                saved["auto_proxy_scrape"] = saved.get("auto_proxy_scrape", True)
                saved["current_country"] = saved.get("current_country", "System Idle")
                saved["current_city"] = saved.get("current_city", "Awaiting Pipeline...")
                saved["region_route"] = saved.get("region_route", "AUTO")
                saved["cooldown_delay"] = saved.get("cooldown_delay", 0)
                saved["current_video_muted"] = saved.get("current_video_muted", False)
                saved["awake_peers"] = saved.get("awake_peers", [])
                saved["self_url"] = saved.get("self_url", None)
                log.info("💾 State persistence file successfully recovered and mounted.")
                return saved
        except Exception as e:
            log.error(f"Failed to read persistence file: {e}. Building clean default database state.")
    
    initial_state = DEFAULT_STATE.copy()
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(initial_state, f, indent=4)
    except:
        pass
    return initial_state

def save_persisted_state(state):
    """Flushes active config fields and view score metrics straight to storage layer."""
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=4)
    except Exception as e:
        log.error(f"Failed to commit operational data block to disk infrastructure: {e}")

BOT_STATE = load_persisted_state()

import urllib.request
import re

def fetch_youtube_metadata_direct(url):
    try:
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        )
        with urllib.request.urlopen(req, timeout=4) as response:
            html = response.read().decode('utf-8', errors='ignore')
            
        match = re.search(r'ytInitialPlayerResponse\s*=\s*({.+?});', html)
        if not match:
            match = re.search(r'var\s+ytInitialPlayerResponse\s*=\s*({.+?});', html)
        
        if match:
            data = json.loads(match.group(1))
            details = data.get("videoDetails", {})
            title = details.get("title", "YouTube Video")
            views = details.get("viewCount", "N/A")
            if views != "N/A" and views.isdigit():
                views = f"{int(views):,}"
            channel = details.get("author", "N/A")
            return title, views, channel
            
        title_match = re.search(r'<meta name="title" content="([^"]+)">', html)
        title = title_match.group(1) if title_match else "YouTube Video"
        return title, "N/A", "N/A"
    except Exception as e:
        log.warning(f"Fast metadata preloader encountered a non-fatal error: {e}")
        return None

def preload_metadata_worker(url, state):
    res = fetch_youtube_metadata_direct(url)
    if res:
        title, views, channel = res
        state["current_video_title"] = title
        state["current_video_views"] = views
        state["current_video_channel"] = channel
        save_persisted_state(state)
        log.info(f"📊 Live Telemetry Preloaded: Title='{title}' | Views={views} | Channel='{channel}'")

# Preload target URL on startup
if BOT_STATE.get("target_url"):
    threading.Thread(target=preload_metadata_worker, args=(BOT_STATE["target_url"], BOT_STATE), daemon=True).start()

from info import info_engine
info_engine.selected_region = BOT_STATE.get("region_route", "AUTO")
if BOT_STATE.get("cooldown_delay", 0) > 0:
    info_engine.trigger_cooldown_break(BOT_STATE["cooldown_delay"])


def start_bot_worker(state):
    """Playlist processor loops parsing the targeted queues one by one."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    engine = ViewEngine(state)
    
    log.info("=== Background Engine Spun Up ===")
    
    while True:
        if state["status"] == "Running Loops" or state["status"] == "Engine Cooldown":
            if not state.get("infinite_loops", False) and state["current_loop_count"] >= state["max_loops_requested"]:
                state["status"] = "Completed Targets"
                state["current_action"] = "All requested loop cycles finished."
                state["current_country"] = "System Idle"
                state["current_city"] = "Batch Completed"
                save_persisted_state(state)
                time.sleep(2)
                continue

            # Process every link in the queue one by one
            for target_url in list(state["url_queue"]):
                if state["status"] != "Running Loops": 
                    break # Break instantly if the user updates or stops the process
                
                target_url = target_url.strip()
                if not target_url: continue
                
                try:
                    # Enforce strict automated timeout safety ceiling based on user configuration inputs
                    max_execution_limit = state["watch_time"] + 120
                    if state.get("watch_mode") == "actual":
                        max_execution_limit = 7200
                    loop.run_until_complete(asyncio.wait_for(engine.run_view_cycle(target_url), timeout=max_execution_limit))
                    save_persisted_state(state) # Save progress after successful stream cycles
                except asyncio.TimeoutError:
                    log.critical("⚠️ [WATCHDOG] Execution pipeline hung up! Automated context cancellation executed.")
                    state["errors"] += 1
                    state["watchdog_trips"] += 1
                    state["current_action"] = "Watchdog flushed frozen pipeline..."
                    save_persisted_state(state)
                except Exception as e:
                    log.error(f"Worker iteration crash: {e}")
                    state["errors"] += 1
                    save_persisted_state(state)
                
                time.sleep(3) # Small breathing cooldown between target switches
                
            state["current_loop_count"] += 1
            save_persisted_state(state) # Save after incrementing loop tracking sets
        else:
            time.sleep(2) # Prevent CPU spiking when in idle sleep states

def start_watchdog(state):
    """Protects against frozen browsers on headless server infrastructures."""
    while True:
        time.sleep(5)
        if state["status"] == "Running Loops":
            now = time.time()
            # If engine telemetry stops reporting activity updates, flag status onto UI metrics interface
            if (now - state["last_active_timestamp"]) > (state["watch_time"] + 50):
                log.warning("⚠️ [WATCHDOG] Telemetry drop detected. Syncing pipeline variables for automated recycling...")
                state["current_action"] = "Recycling internal execution engine..."
                state["last_active_timestamp"] = time.time()

# ──────────────────────────────────────────────
# CORE AWAKE SYNC AND HEARTBEAT GOSSIP ENGINE
# ──────────────────────────────────────────────

def merge_peers_in_state(peer_list, state):
    if not peer_list or not isinstance(peer_list, list):
        return
    
    changed = False
    peers = state.setdefault("awake_peers", [])
    
    self_url = state.get("self_url") or os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_URL")
    self_norm = ""
    if self_url:
        self_norm = self_url.replace("http://", "").replace("https://", "").rstrip("/")
        
    for url in peer_list:
        if not isinstance(url, str):
            continue
        url = url.strip()
        if not url:
            continue
            
        norm_url = url
        if norm_url.startswith("http://"):
            norm_url = norm_url[7:]
        elif norm_url.startswith("https://"):
            norm_url = norm_url[8:]
        norm_url = norm_url.rstrip("/")
        
        # Don't add ourselves as a peer
        if self_norm and norm_url == self_norm:
            continue
            
        exists = False
        for p in peers:
            p_norm = p
            if p_norm.startswith("http://"):
                p_norm = p_norm[7:]
            elif p_norm.startswith("https://"):
                p_norm = p_norm[8:]
            p_norm = p_norm.rstrip("/")
            if p_norm == norm_url:
                exists = True
                break
                
        if not exists:
            full_url = url if url.startswith("http") else "https://" + url
            peers.append(full_url)
            log.info(f"🌐 [AWAKE] Gossip Discovered peer node: {full_url}")
            changed = True
            
    if changed:
        save_persisted_state(state)

def bootstrap_awake_peers(state):
    peers = state.setdefault("awake_peers", [])
    
    # Merge from awake/targets.json if it exists
    targets_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "awake", "targets.json")
    if os.path.exists(targets_file):
        try:
            with open(targets_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                targets = data.get("targets", [])
                for t in targets:
                    url = t.get("url")
                    if url:
                        url = url.strip()
                        if url and url not in peers:
                            self_url = state.get("self_url") or os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_URL")
                            self_norm = ""
                            if self_url:
                                self_norm = self_url.replace("http://", "").replace("https://", "").rstrip("/")
                            
                            norm_url = url.replace("http://", "").replace("https://", "").rstrip("/")
                            if self_norm and self_norm in norm_url:
                                continue
                                
                            peers.append(url)
                            log.info(f"🌐 [AWAKE] Bootstrapped peer from config: {url}")
        except Exception as e:
            log.warning(f"Could not parse awake targets: {e}")
            
    # Clean self-loops in state
    self_url = state.get("self_url") or os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_URL")
    if self_url:
        self_norm = self_url.replace("http://", "").replace("https://", "").rstrip("/")
        state["awake_peers"] = [p for p in peers if self_norm not in p]
        
    save_persisted_state(state)

def awake_ping_loop(state):
    """Periodically pings all known awake nodes/peers to exchange heartbeats and maintain mutual 24/7 uptime."""
    import urllib.request
    import urllib.parse
    
    # Wait for Flask to boot completely
    time.sleep(10)
    log.info("🌐 Core Awake Sync Engine Initialized")
    
    while True:
        try:
            self_url = state.get("self_url") or os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_URL")
            peers = list(state.get("awake_peers", []))
            
            if peers:
                for peer in peers:
                    peer = peer.strip()
                    if not peer:
                        continue
                        
                    # Format the ping URL: ensure it hits /hook or /hook.html
                    ping_url = peer
                    parsed = urllib.parse.urlparse(ping_url)
                    if not parsed.path or parsed.path == '/':
                        ping_url = urllib.parse.urljoin(ping_url, "/hook.html")
                        
                    headers = {
                        "User-Agent": "ViewX-Core-Watchdog/1.0",
                    }
                    if self_url:
                        headers["X-Awake-URL"] = self_url
                        
                    # Filter out this target from X-Peers
                    active_peers = [p for p in peers if p != peer]
                    if self_url and self_url not in active_peers:
                        active_peers.append(self_url)
                        
                    if active_peers:
                        headers["X-Peers"] = ",".join(active_peers)
                        
                    try:
                        req = urllib.request.Request(ping_url, headers=headers)
                        with urllib.request.urlopen(req, timeout=5) as response:
                            body = response.read().decode('utf-8', errors='ignore')
                            
                            # Parse response for peer discovery
                            try:
                                data = json.loads(body)
                                if isinstance(data, dict) and "peers" in data:
                                    merge_peers_in_state(data["peers"], state)
                            except Exception:
                                pass
                    except Exception:
                        pass
        except Exception as loop_err:
            log.error(f"Error in awake_ping_loop iteration: {loop_err}")
            
        time.sleep(30)

@app.route('/hook', methods=['GET', 'POST', 'OPTIONS'])
@app.route('/hook.html', methods=['GET', 'POST', 'OPTIONS'])
def awake_telemetry_hook():
    if request.method == 'OPTIONS':
        resp = app.response_class(status=204)
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, X-Awake-URL, X-Peers'
        return resp

    # Parse gossip headers
    awake_url = request.headers.get('X-Awake-URL')
    peers_str = request.headers.get('X-Peers')
    
    peers_to_merge = []
    if awake_url:
        peers_to_merge.append(awake_url)
    if peers_str:
        try:
            peers_to_merge.extend([p.strip() for p in peers_str.split(',') if p.strip()])
        except Exception:
            pass
            
    if peers_to_merge:
        merge_peers_in_state(peers_to_merge, BOT_STATE)

    # Auto-detect self URL
    host = request.headers.get('Host')
    if host and not host.startswith("localhost") and not host.startswith("127.0.0.1"):
        scheme = request.headers.get('X-Forwarded-Proto', 'https')
        detected_url = f"{scheme}://{host}"
        if BOT_STATE.get("self_url") != detected_url:
            BOT_STATE["self_url"] = detected_url
            save_persisted_state(BOT_STATE)

    # Compile the active peers list to return (CORS allowed)
    peers_list = list(BOT_STATE.setdefault("awake_peers", []))
    self_url = BOT_STATE.get("self_url") or os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("SELF_URL")
    if self_url and self_url not in peers_list:
        peers_list.append(self_url)

    resp = jsonify({
        "status": "pulse received",
        "node": "VIEWX-CORE",
        "peers": peers_list
    })
    resp.headers['Access-Control-Allow-Origin'] = '*'
    return resp

@app.route('/')
def index():
    return render_template('index.html', state=BOT_STATE, active_page='dashboard')

@app.route('/analytics')
def analytics():
    return render_template('analytics.html', state=BOT_STATE, active_page='analytics')

@app.route('/settings')
def settings():
    return render_template('settings.html', state=BOT_STATE, active_page='settings')

@app.route('/api/toggle', methods=['POST'])
def toggle_engine():
    if BOT_STATE["status"] in ["Running Loops", "Engine Cooldown"]:
        BOT_STATE["status"] = "Idle / Waiting"
        BOT_STATE["current_action"] = "Stopped by user"
    else:
        from info import info_engine
        if info_engine.cooldown_active:
            BOT_STATE["status"] = "Engine Cooldown"
            BOT_STATE["current_action"] = f"Cooling automation pipelines ({info_engine.cooldown_remaining}s left)"
        else:
            BOT_STATE["status"] = "Running Loops"
            BOT_STATE["current_action"] = "Spawning fresh browser context..."
    
    save_persisted_state(BOT_STATE)
    return jsonify(BOT_STATE)

@app.route('/update', methods=['POST'])
def update_config():
    # Accept both target_url or target_urls to safeguard form changes
    raw_urls = request.form.get('target_url') or request.form.get('target_urls') or ''
    watch_mode = request.form.get('watch_mode', 'actual')
    watch_time_custom = request.form.get('watch_time_custom', '60')
    max_loops = request.form.get('max_loops') or '10'
    infinite_loops = 'infinite_loops' in request.form
    search_mode = 'search_mode' in request.form
    search_query = request.form.get('search_query', '')
    target_channel = request.form.get('target_channel', '')
    region_route = request.form.get('region_route', 'AUTO')
    cooldown_delay = request.form.get('cooldown_delay', type=int, default=0)

    parsed_queue = [url.strip() for url in raw_urls.replace(',', '\n').split('\n') if url.strip()]

    log.info(f"📥 Form Received raw_urls: '{raw_urls}' | Parsed items count: {len(parsed_queue)}")

    if parsed_queue:
        from info import info_engine
        
        # Commit manual custom engine rules securely
        info_engine.selected_region = region_route
        if cooldown_delay > 0:
            info_engine.trigger_cooldown_break(cooldown_delay)
        else:
            info_engine.trigger_cooldown_break(0)

        BOT_STATE["raw_urls"] = raw_urls
        BOT_STATE["target_url"] = raw_urls
        BOT_STATE["url_queue"] = parsed_queue
        
        BOT_STATE["watch_mode"] = watch_mode
        try:
            BOT_STATE["watch_time_custom"] = max(int(watch_time_custom), 5)
        except ValueError:
            BOT_STATE["watch_time_custom"] = 60
            
        if watch_mode == 'custom':
            BOT_STATE["watch_time"] = BOT_STATE["watch_time_custom"]
        # else watch_time will be dynamically updated in run_view_cycle

        try:
            BOT_STATE["max_loops_requested"] = max(int(max_loops), 1)
        except ValueError:
            BOT_STATE["max_loops_requested"] = 10
            
        BOT_STATE["infinite_loops"] = infinite_loops
        BOT_STATE["search_mode"] = search_mode
        BOT_STATE["search_query"] = search_query
        BOT_STATE["target_channel"] = target_channel
        BOT_STATE["current_loop_count"] = 0
        
        # Parse advanced settings if submitted from settings page
        BOT_STATE["headless"] = 'headless' in request.form
        BOT_STATE["mock_geo"] = 'mock_geo' in request.form
        BOT_STATE["auto_proxy_scrape"] = 'auto_proxy_scrape' in request.form
        BOT_STATE["data_diet"] = 'data_diet' in request.form
        BOT_STATE["auto_adjust"] = 'auto_adjust' in request.form
        BOT_STATE["user_agent"] = request.form.get('user_agent', 'Chrome (Desktop)')
        BOT_STATE["proxies"] = request.form.get('proxies', '')
        BOT_STATE["region_route"] = region_route
        BOT_STATE["cooldown_delay"] = cooldown_delay

        
        # Reflect actual cooldown condition status directly on initialization
        if info_engine.cooldown_active:
            BOT_STATE["status"] = "Engine Cooldown"
            BOT_STATE["current_action"] = f"Cooling automation pipelines ({info_engine.cooldown_remaining}s left)"
        else:
            BOT_STATE["status"] = "Running Loops"
            BOT_STATE["current_action"] = "Spawning fresh browser context..."
            
        BOT_STATE["last_active_timestamp"] = time.time()
        
        client_ip = request.headers.get('X-Forwarded-For', request.remote_addr or '127.0.0.1')
        geo_target = info_engine.capture_traffic_location(client_ip)
        BOT_STATE["current_country"] = geo_target["country"]
        BOT_STATE["current_city"] = geo_target["city"]
        BOT_STATE["cooldown_active"] = info_engine.cooldown_active
        BOT_STATE["cooldown_remaining"] = info_engine.cooldown_remaining
        
        # Trigger real-time preloader thread immediately on user URL submit
        threading.Thread(target=preload_metadata_worker, args=(parsed_queue[0], BOT_STATE), daemon=True).start()
        
        save_persisted_state(BOT_STATE)
        log.info(f"🔄 SYSTEM ACTUATED: Loop status set to '{BOT_STATE['status']}'. Processing begins now.")
    else:
        log.warning("⚠️ Form update submitted but no valid target video URLs could be extracted.")

    return redirect(url_for('index'))

@app.route('/api/toggle_headless', methods=['POST'])
def toggle_headless():
    BOT_STATE["headless"] = not BOT_STATE.get("headless", True)
    save_persisted_state(BOT_STATE)
    return jsonify(BOT_STATE)

@app.route('/api/stats')
def api_stats():
    """Syncs background cooldown timers and proxy geographic indicators before returning telemetry payload."""
    from info import info_engine
    
    # Run loop decay algorithm ticks sequentially
    info_engine.decrement_cooldown_clock()
    
    if info_engine.cooldown_active:
        BOT_STATE["cooldown_active"] = True
        BOT_STATE["cooldown_remaining"] = info_engine.cooldown_remaining
        BOT_STATE["status"] = "Engine Cooldown"
        BOT_STATE["current_action"] = f"Cooling automation pipelines ({info_engine.cooldown_remaining}s left)"
    else:
        BOT_STATE["cooldown_active"] = False
        BOT_STATE["cooldown_remaining"] = 0
        if BOT_STATE["status"] == "Engine Cooldown":
            BOT_STATE["status"] = "Running Loops"
            BOT_STATE["current_action"] = "Spawning fresh browser context..."

    # Re-evaluate explicit node locations based on user updates or internal rotations
    # Passing dummy value 'localhost' here triggers random choice if AUTO is selected, 
    # or retains the custom override value seamlessly
    geo_target = info_engine.capture_traffic_location("localhost")
    
    BOT_STATE["current_country"] = geo_target.get("country", "N/A")
    BOT_STATE["current_city"] = geo_target.get("city", "N/A")
    return jsonify(BOT_STATE)

if __name__ == '__main__':
    bootstrap_awake_peers(BOT_STATE)
    threading.Thread(target=awake_ping_loop, args=(BOT_STATE,), daemon=True).start()
    threading.Thread(target=start_bot_worker, args=(BOT_STATE,), daemon=True).start()
    threading.Thread(target=start_watchdog, args=(BOT_STATE,), daemon=True).start()
    
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port, debug=False)