import asyncio
import time
import re
import os
import random
import base64
from playwright.async_api import async_playwright

def get_youtube_video_id(url):
    # Match standard watch URL, embed URL, or short link share URL
    patterns = [
        r'(?:v=|\/v\/|embed\/|youtu\.be\/|\/shorts\/)([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

class ViewEngine:
    def __init__(self, state_tracker, save_callback=None):
        self.state = state_tracker
        self.save_callback = save_callback

    def log(self, message, log_type="info"):
        prefixes = {
            "info": "[INFO]",
            "success": "[SUCCESS]",
            "error": "[ERROR]",
            "warning": "[WARNING]",
            "start": "[START]"
        }
        prefix = prefixes.get(log_type, "[INFO]")
        formatted_msg = f"{prefix} {message}"
        
        from logger import log as local_logger
        if log_type == "success":
            local_logger.info(formatted_msg)
        elif log_type == "error":
            local_logger.error(formatted_msg)
        elif log_type == "warning":
            local_logger.warning(formatted_msg)
        else:
            local_logger.info(formatted_msg)
            
        if "logs" not in self.state:
            self.state["logs"] = []
        self.state["logs"].append({
            "timestamp": time.strftime("%H:%M:%S"),
            "msg": message,
            "type": log_type
        })
        if len(self.state["logs"]) > 50:
            self.state["logs"].pop(0)

    async def simulate_human_traffic(self, page):
        """Simulates random human interactions to bypass advanced bot detection."""
        try:
            # 1. Random mouse hover/movements on the video player
            await page.mouse.move(random.randint(100, 700), random.randint(100, 500))
            
            # 2. Occasional scroll down to mimic looking at comments/related videos
            if random.random() < 0.3:
                scroll_y = random.randint(200, 600)
                await page.evaluate(f"window.scrollTo(0, {scroll_y})")
                await asyncio.sleep(random.uniform(1.0, 3.0))
                # Scroll back to top to ensure video remains visible/active
                await page.evaluate("window.scrollTo(0, 0)")
                
            # 3. Occasional play/pause tap to mimic interactive engagement (very rarely)
            if random.random() < 0.05:
                await page.keyboard.press("k") # pause
                await asyncio.sleep(random.uniform(0.5, 1.5))
                await page.keyboard.press("k") # resume
        except Exception as e:
            # Fail silently to avoid breaking the stream cycle
            pass

    async def capture_live_view(self, page):
        """Captures a lightweight real-time JPEG screenshot of the browser window and pushes to state."""
        try:
            if page and not page.is_closed():
                screenshot_bytes = await page.screenshot(type="jpeg", quality=40)
                self.state["latest_screenshot"] = base64.b64encode(screenshot_bytes).decode('utf-8')
                if self.save_callback:
                    self.save_callback(self.state)
        except Exception as e:
            pass

    async def bypass_cookies(self, page):
        """Bypasses YouTube's cookie consent prompt if visible."""
        cookie_selectors = [
            "button[aria-label='Accept all']",
            "button[aria-label='Accept the use of cookies and other data for the purposes described']",
            "button:has-text('Accept all')",
            "button:has-text('I agree')",
            "button:has-text('Zustimmen')",
            "button:has-text('Alle akzeptieren')",
            "ytd-consent-bump-v2-renderer button"
        ]
        for selector in cookie_selectors:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible():
                    await btn.click(timeout=3000)
                    self.log(f"Clicked cookie accept button: {selector}", "info")
                    await asyncio.sleep(1)
                    return True
            except:
                continue
        return False

    async def run_search_and_find(self, page, target_url):
        """Navigates to YouTube, performs a search for the query, scrolls to find the target video ID, and clicks it."""
        video_id = get_youtube_video_id(target_url)
        if not video_id:
            raise Exception("Cannot perform Search & Find: target URL has no valid video ID.")

        search_query = self.state.get("search_query", "").strip()
        if not search_query:
            target_channel = self.state.get("target_channel", "").strip()
            if target_channel:
                search_query = target_channel
            else:
                search_query = video_id
        
        self.log(f"Starting Search & Find flow. Query: '{search_query}', Target Video ID: {video_id}", "info")
        
        user_agent = self.state.get("user_agent", "Chrome (Desktop)").lower()
        is_mobile = "mobile" in user_agent or "android" in user_agent or "iphone" in user_agent

        base_url = "https://m.youtube.com" if is_mobile else "https://www.youtube.com"
        
        self.log(f"Navigating to YouTube base: {base_url}", "info")
        await page.goto(base_url, timeout=25000, wait_until="domcontentloaded")
        await asyncio.sleep(2)
        await self.bypass_cookies(page)

        if is_mobile:
            search_icon_selectors = [
                "button.header-search-button",
                ".search-icon",
                "[aria-label='Search YouTube']",
                "a[href='/results']"
            ]
            clicked_search_icon = False
            for selector in search_icon_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible():
                        await btn.click(timeout=3000)
                        clicked_search_icon = True
                        self.log(f"Clicked mobile search icon: {selector}", "info")
                        await asyncio.sleep(1.5)
                        break
                except:
                    continue
            
            input_selectors = ["input.search-input", "input[name='search_query']", "input[type='search']"]
            filled = False
            for selector in input_selectors:
                try:
                    input_el = page.locator(selector).first
                    if await input_el.is_visible():
                        await input_el.fill(search_query)
                        await input_el.press("Enter")
                        filled = True
                        self.log(f"Filled search input: {selector}", "info")
                        break
                except:
                    continue
            if not filled:
                search_results_url = f"https://m.youtube.com/results?search_query={search_query}"
                self.log(f"Mobile search input interaction failed. Direct results nav: {search_results_url}", "warning")
                await page.goto(search_results_url, timeout=20000, wait_until="domcontentloaded")
        else:
            input_selectors = ["input#search", "input[name='search_query']", "input[type='search']"]
            filled = False
            for selector in input_selectors:
                try:
                    input_el = page.locator(selector).first
                    await input_el.scroll_into_view_if_needed()
                    await input_el.fill(search_query)
                    await input_el.press("Enter")
                    filled = True
                    self.log(f"Filled desktop search input: {selector}", "info")
                    break
                except:
                    continue
            if not filled:
                search_results_url = f"https://www.youtube.com/results?search_query={search_query}"
                self.log(f"Desktop search input interaction failed. Direct results nav: {search_results_url}", "warning")
                await page.goto(search_results_url, timeout=20000, wait_until="domcontentloaded")

        self.log("Waiting for search results to load...", "info")
        await asyncio.sleep(3)
        await self.bypass_cookies(page)

        video_selector = f"a[href*='{video_id}']"
        found = False
        
        for scroll_attempt in range(5):
            try:
                anchors = await page.locator(video_selector).all()
                if anchors:
                    for a in anchors:
                        if await a.is_visible():
                            self.log(f"Target video found in search results (attempt {scroll_attempt+1}). Clicking...", "success")
                            await a.scroll_into_view_if_needed()
                            await asyncio.sleep(1)
                            await a.click()
                            found = True
                            break
                    if found:
                        break
            except Exception as find_err:
                self.log(f"Error locating video element on scroll {scroll_attempt}: {find_err}", "warning")

            self.log(f"Target video not visible yet. Scrolling results (scroll {scroll_attempt+1}/5)...", "info")
            await page.mouse.wheel(0, 800)
            await asyncio.sleep(2)
            await self.bypass_cookies(page)

        if not found:
            href = None
            try:
                el = page.locator(f"a[href*='{video_id}']").first
                href = await el.get_attribute("href", timeout=2000)
            except Exception:
                pass
            if href:
                self.log(f"Target video link found via Playwright locator: {href}. Navigating directly...", "info")
                await page.goto(href, timeout=20000, wait_until="domcontentloaded")
                found = True
            else:
                raise Exception(f"Video ID '{video_id}' not found in search results for query '{search_query}' after scrolling.")

    async def fetch_free_proxies(self):
        """Fetches a list of free HTTP/SOCKS proxies from multiple public APIs."""
        urls = [
            "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=all",
            "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/http.txt",
            "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
            "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt"
        ]
        self.log("Fetching fresh public proxy list from multiple sources to simulate different geolocations...", "info")
        import urllib.request
        loop = asyncio.get_event_loop()
        
        all_proxies = []
        for url in urls:
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
                # Fetch in executor to prevent event loop blocking
                response = await loop.run_in_executor(None, lambda u=url: urllib.request.urlopen(req, timeout=5).read().decode('utf-8'))
                proxies = [p.strip() for p in response.split('\n') if p.strip()]
                all_proxies.extend(proxies)
                self.log(f"Fetched {len(proxies)} proxies from source: {url.split('/')[2]}", "info")
            except Exception as e:
                self.log(f"Failed to fetch proxies from source: {url.split('/')[2]} ({e})", "warning")
        
        # De-duplicate while preserving order
        unique_proxies = list(dict.fromkeys(all_proxies))
        self.log(f"Total unique public proxies compiled: {len(unique_proxies)}", "success")
        return unique_proxies


    async def run_view_cycle(self, target_url: str):
        """Runs an isolated view cycle tracking second-by-second progress."""
        watch_time = self.state["watch_time"]
        
        # Reset live metrics for the current active cycle
        self.state["current_video"] = target_url
        self.state["elapsed_seconds"] = 0
        self.state["view_verified"] = "Verifying..."
        self.state["current_action"] = "Spawning browser..."
        self.state["last_active_timestamp"] = time.time()
        self.state["current_video_muted"] = True  # Default to muted until confirmed otherwise

        self.log(f"Initiating stream sequence for: {target_url}", "start")

        # Log early record in recent videos telemetry for initial visibility
        if "recent_videos" not in self.state:
            self.state["recent_videos"] = []
        recent_record = {
            "url": target_url,
            "timestamp": time.time(),
            "status": "Initializing",
            "duration": watch_time
        }
        self.state["recent_videos"].append(recent_record)
        if len(self.state["recent_videos"]) > 20:
            self.state["recent_videos"].pop(0)

        # Dynamic Headless Mode
        is_headless = self.state.get("headless", True)
        if os.environ.get("RENDER") == "true" or (os.name == "posix" and not os.environ.get("DISPLAY")):
            is_headless = True
            self.state["headless"] = True
            self.log("Render environment detected or display missing. Forcing headless mode.", "info")

        async with async_playwright() as p:
            browser = None
            context = None
            try:
                launch_args = [
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--autoplay-policy=no-user-gesture-required",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=site-per-process",
                    "--js-flags=--max-old-space-size=512",
                    "--disable-software-rasterizer"
                ]
                try:
                    browser = await p.chromium.launch(headless=is_headless, args=launch_args)
                except Exception as launch_err:
                    self.log(f"Primary chromium launch failed: {launch_err}. Attempting playwright browser installation...", "warning")
                    try:
                        import subprocess
                        import sys
                        cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
                        self.log(f"Running command: {' '.join(cmd)}", "info")
                        loop = asyncio.get_event_loop()
                        await loop.run_in_executor(None, lambda: subprocess.run(cmd, check=True, capture_output=True, timeout=60))
                        browser = await p.chromium.launch(headless=is_headless, args=launch_args)
                        self.log("Browser launched successfully after installing chromium.", "success")
                    except Exception as install_err:
                        self.log(f"Playwright installation failed: {install_err}. Attempting system binary fallbacks...", "warning")
                        fallback_paths = [
                            "/usr/bin/chromium",
                            "/usr/bin/chromium-browser",
                            "/usr/bin/google-chrome"
                        ]
                        for path in fallback_paths:
                            if os.path.exists(path):
                                try:
                                    browser = await p.chromium.launch(
                                        headless=is_headless,
                                        executable_path=path,
                                        args=launch_args
                                    )
                                    self.log(f"Browser launched successfully using fallback path: {path}", "success")
                                    break
                                except Exception as path_err:
                                    self.log(f"Failed to launch using executable {path}: {path_err}", "warning")
                        
                        if not browser:
                            self.log("All chromium launch methods failed. Trying Firefox fallback...", "warning")
                            try:
                                browser = await p.firefox.launch(headless=is_headless)
                                self.log("Browser launched successfully using Firefox fallback.", "success")
                            except Exception as ff_err:
                                self.log(f"Firefox launch failed: {ff_err}. Trying WebKit fallback...", "warning")
                                try:
                                    browser = await p.webkit.launch(headless=is_headless)
                                    self.log("Browser launched successfully using WebKit fallback.", "success")
                                except Exception as wk_err:
                                    raise Exception(f"All browser engines (Chromium, Firefox, WebKit) failed to launch. Errors: Chromium: {launch_err}, Firefox: {ff_err}, WebKit: {wk_err}")

                # Dynamic User-Agent
                user_agent_map = {
                    "Chrome (Desktop)": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                    "Firefox (Desktop)": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
                    "Safari (Mac)": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
                    "Chrome (Android)": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"
                }
                selected_ua = self.state.get("user_agent", "Chrome (Desktop)")
                user_agent = user_agent_map.get(selected_ua, selected_ua)
                proxy_string = self.state.get("proxies", "")
                lines = []
                if proxy_string:
                    lines = [line.strip() for line in proxy_string.split('\n') if line.strip()]
                
                # Fallback to free public proxies if no user proxies configured and scraping is enabled
                if not lines and self.state.get("auto_proxy_scrape", True):
                    try:
                        fetched_proxies = await self.fetch_free_proxies()
                        if fetched_proxies:
                            lines = fetched_proxies
                    except Exception as proxy_fetch_err:
                        self.log(f"Auto proxy fetch error: {proxy_fetch_err}", "warning")


                if self.state.get("mock_geo", True):
                    from info import info_engine
                    # Force rotate active location on every new view cycle start
                    profile = info_engine.capture_traffic_location("localhost", force_rotate=True)
                    selected_locale = profile.get("locale", "en-US")
                    selected_timezone = profile.get("timezone", "America/New_York")
                    selected_coord = profile.get("coord", {"latitude": 40.7128, "longitude": -74.0060})
                    self.state["current_city"] = profile["city"]
                    self.state["current_country"] = profile["country"]
                    self.state["current_region_code"] = profile["code"]
                    self.log(f"Mock Geolocation enabled. Simulated Location: {profile['city']}, {profile['country']}", "info")
                else:
                    selected_locale = None
                    selected_timezone = None
                    selected_coord = None
                    self.state["current_city"] = "Direct Connection"
                    self.state["current_country"] = "Default"
                    self.log("Mock Geolocation disabled. Using default browser localization.", "info")

                # Data Diet Optimization (Blocking trackers, ads, heavy images and font assets)
                async def block_resources(route):
                    url = route.request.url
                    resource_type = route.request.resource_type
                    is_tracker = any(x in url.lower() for x in [
                        "google-analytics.com", "doubleclick.net", "googlesyndication.com",
                        "googleadservices.com", "/pagead/", "/ptracking", "/api/stats/ads",
                        "/youtubei/v1/log_event", "/log_event", "adsystem", "analytics",
                        "partner", "telemetry"
                    ])
                    if is_tracker:
                        self.state["bytes_saved_mb"] += 0.02
                        await route.abort()
                    elif self.state.get("data_diet", True) and resource_type in ["image", "font"] and "videoplayback" not in url:
                        self.state["bytes_saved_mb"] += 0.05
                        await route.abort()
                    else:
                        await route.continue_()

                success = False
                page = None
                attempt = 0
                max_attempts = 3
                proxy_opt = None

                while attempt < max_attempts:
                    if attempt > 0 and context:
                        try:
                            await context.close()
                        except:
                            pass

                    if lines:
                        if attempt < max_attempts - 1:
                            idx = random.randint(0, len(lines) - 1)
                            p_server = lines[idx]
                            if not p_server.startswith("http://") and not p_server.startswith("https://") and not p_server.startswith("socks4://") and not p_server.startswith("socks5://"):
                                p_server = "http://" + p_server
                            proxy_opt = {"server": p_server}
                            self.log(f"Applying rotated location proxy ({idx+1}/{len(lines)}): {p_server} (Attempt {attempt+1}/{max_attempts})", "info")
                        else:
                            proxy_opt = None
                            self.log(f"[FALLBACK] Previous navigation attempts with proxies failed. Re-launching clean browser session with direct connection (Attempt {attempt+1}/{max_attempts})...", "warning")
                    else:
                        proxy_opt = None
                        if attempt > 0:
                            break  # Direct connection failed already, no need to retry
                        self.log(f"No proxy addresses found or fetched. Simulating direct connection (Attempt {attempt+1}/{max_attempts})...", "warning")


                    try:
                        if not browser.is_connected():
                            self.log("Browser is disconnected. Relaunching...", "warning")
                            browser = await p.chromium.launch(headless=is_headless, args=launch_args)

                        loc_desc = selected_timezone if self.state.get("mock_geo", True) else "Default"
                        self.log(f"Initializing browser context (Attempt {attempt+1}/{max_attempts}, Proxy: {'ON' if proxy_opt else 'OFF'}, Location: {loc_desc})...", "info")
                        
                        context_args = {
                            "viewport": {"width": 800, "height": 600},
                            "user_agent": user_agent,
                            "ignore_https_errors": True
                        }
                        if proxy_opt:
                            context_args["proxy"] = proxy_opt
                        if self.state.get("mock_geo", True) and selected_locale:
                            context_args["locale"] = selected_locale
                            context_args["timezone_id"] = selected_timezone
                            context_args["geolocation"] = selected_coord
                            context_args["permissions"] = ["geolocation"]
                            
                        context = await browser.new_context(**context_args)
                        page = await context.new_page()
                        
                        # Prevent popups or separate tabs from spawning
                        context.on("page", lambda p: asyncio.create_task(p.close()))
                        
                        # Page loading telemetry hooks
                        page.on("domcontentloaded", lambda: self.log("Page DOM fully parsed and ready.", "info"))
                        page.on("load", lambda: self.log("Page onload resources completed.", "info"))
                        page.on("crash", lambda: self.log("Browser page crashed inside context.", "error"))

                        await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                        await page.route("**/*", block_resources)

                        self.state["current_action"] = "Navigating to URL..."
                        video_id = get_youtube_video_id(target_url)

                        # Check if Search & Find Mode is active
                        if self.state.get("search_mode", False):
                            try:
                                await self.run_search_and_find(page, target_url)
                                video_present = await page.locator("video").first.is_visible()
                                if not video_present:
                                    await page.wait_for_selector("video", timeout=10000, state="attached")
                                    video_present = True
                                    
                                if video_present:
                                    success = True
                                    self.log("Video element successfully verified after search & find sequence.", "success")
                                else:
                                    raise Exception("Video element not visible after search navigation.")
                            except Exception as search_err:
                                self.log(f"Search & Find sequence failed: {search_err}. Falling back to direct navigation candidates...", "warning")
                                self.state["current_action"] = "Navigating (Fallback)..."

                        if not success:
                            base_timeout = min(self.state.get("nav_timeout", 25000), 25000)
                            if proxy_opt:
                                # Speed Optimization: Fail fast on slow/dead proxies to rotate immediately
                                base_timeout = 12000
                            commit_timeout = max(8000, int(base_timeout * 0.83))

                            candidates = []
                            if video_id:
                                candidates.append((f"https://m.youtube.com/watch?v={video_id}", "domcontentloaded", base_timeout, "Mobile Watch Page (DOM Loaded)"))
                                candidates.append((f"https://www.youtube.com/watch?v={video_id}", "domcontentloaded", base_timeout, "Desktop Watch Page (DOM Loaded)"))
                            else:
                                candidates.append((target_url, "domcontentloaded", base_timeout, "Primary Target (DOM Loaded)"))
                                candidates.append((target_url, "commit", commit_timeout, "Primary Target (Commit)"))
                            
                            for idx, (url, wait_strategy, timeout, desc) in enumerate(candidates, 1):
                                if self.state.get("status") != "Running Loops":
                                    raise Exception("Engine stopped by user")
                                self.log(f"Attempting navigation to: {url} using {wait_strategy} ({desc}) with timeout {timeout}ms...", "info")
                                self.state["current_action"] = f"Navigating (Attempt {idx}/{len(candidates)})..."
                                
                                start_time = time.time()
                                try:
                                    await page.goto(url, timeout=timeout, wait_until=wait_strategy)
                                    load_duration = time.time() - start_time
                                    self.log(f"Navigation succeeded for: {url} ({desc}) in {load_duration:.1f}s", "success")
                                    
                                    await self.bypass_cookies(page)

                                    has_error_text = await page.evaluate("""() => {
                                        const bodyText = document.body.innerText;
                                        return bodyText.includes("Video unavailable") || 
                                               bodyText.includes("Video blockiert") || 
                                               bodyText.includes("Playback on other websites has been disabled");
                                    }""")
                                    
                                    if has_error_text:
                                        self.log(f"Candidate {desc} showed restricted/unavailable error text. Trying next candidate.", "warning")
                                        continue

                                    try:
                                        video_present = await page.locator("video").first.is_visible()
                                        if not video_present:
                                            await page.wait_for_selector("video", timeout=5000, state="attached")
                                            video_present = True
                                    except:
                                        video_present = False

                                    if video_present:
                                        self.log("Video element successfully verified on page.", "success")
                                        if self.state.get("auto_adjust", True):
                                            target_timeout = max(10000, min(30000, int((load_duration * 1.5 + 5) * 1000)))
                                            current_timeout = self.state.get("nav_timeout", 25000)
                                            new_timeout = int(current_timeout * 0.7 + target_timeout * 0.3)
                                            self.state["nav_timeout"] = max(10000, min(30000, new_timeout))
                                            self.log(f"[AUTO-ADJUST] Sweet spot tuned to {self.state['nav_timeout']}ms", "info")
                                            if self.save_callback:
                                                self.save_callback(self.state)
                                        success = True
                                        break
                                    else:
                                        self.log("Navigation succeeded, but no video element was found. Moving to next candidate.", "warning")
                                except Exception as goto_err:
                                    load_duration = time.time() - start_time
                                    self.log(f"Navigation attempt {idx} failed in {load_duration:.1f}s: {goto_err}", "warning")
                                    
                                    if self.state.get("auto_adjust", True):
                                        current_timeout = self.state.get("nav_timeout", 25000)
                                        new_timeout = min(30000, current_timeout + 5000)
                                        if new_timeout != current_timeout:
                                            self.state["nav_timeout"] = new_timeout
                                            self.log(f"[AUTO-ADJUST] Timeout scaled up to {new_timeout}ms due to navigation failure", "warning")
                                            if self.save_callback:
                                                self.save_callback(self.state)

                                    try:
                                        video_present = await asyncio.wait_for(page.evaluate("() => document.querySelector('video') !== null"), timeout=3.0)
                                        if video_present:
                                            self.log("Found active video DOM element despite navigation error. Proceeding with play stream.", "success")
                                            success = True
                                            break
                                    except Exception as e:
                                        self.log(f"Check for video element failed: {e}", "warning")

                        if success:
                            break
                        else:
                            raise Exception("All candidate links failed to load a playable video on this context.")
                    except Exception as loop_err:
                        self.log(f"Context navigation loop attempt {attempt+1} failed: {loop_err}", "warning")
                        attempt += 1
                        if attempt >= max_attempts or not proxy_opt:
                            raise loop_err

                if not success:
                    raise Exception("All navigation strategies and fallbacks failed to load a page with a video player.")

                if self.state.get("status") != "Running Loops":
                    raise Exception("Engine stopped by user")

                self.state["last_active_timestamp"] = time.time()
                await self.capture_live_view(page)

                # Extract YouTube metadata (Title, views, channel)
                try:
                    title = await page.evaluate("""() => {
                        let t = document.title;
                        if (t.endsWith(" - YouTube")) t = t.replace(" - YouTube", "");
                        let el = document.querySelector('h1.title yt-formatted-string') || document.querySelector('.ytp-title-link');
                        if (el && el.innerText.trim()) return el.innerText.trim();
                        try {
                            let resp = window.ytInitialPlayerResponse;
                            if (resp && resp.videoDetails && resp.videoDetails.title) return resp.videoDetails.title;
                        } catch(e) {}
                        return t;
                    }""")
                    if not title:
                        title = "YouTube Video"

                    views = await page.evaluate("""() => {
                        let el = document.querySelector('span.view-count') || 
                                 document.querySelector('span.ytd-video-view-count-renderer') ||
                                 document.querySelector('.ytm-slim-video-metadata-views') ||
                                 document.querySelector('.view-count');
                        if (el && el.innerText.trim()) return el.innerText.trim();
                        try {
                            let resp = window.ytInitialPlayerResponse;
                            if (resp && resp.videoDetails && resp.videoDetails.viewCount) return resp.videoDetails.viewCount + " views";
                        } catch(e) {}
                        return '';
                    }""")
                    if not views:
                        views = "N/A"
                    
                    channel = await page.evaluate("""() => {
                        let el = document.querySelector('#upload-info #channel-name a') || 
                                 document.querySelector('yt-formatted-string.ytd-channel-name a') ||
                                 document.querySelector('.ytm-channel-name') ||
                                 document.querySelector('.channel-name');
                        if (el && el.innerText.trim()) return el.innerText.trim();
                        try {
                            let resp = window.ytInitialPlayerResponse;
                            if (resp && resp.videoDetails && resp.videoDetails.author) return resp.videoDetails.author;
                        } catch(e) {}
                        return '';
                    }""")
                    if not channel:
                        channel = "N/A"
                    
                    self.state["current_video_title"] = title
                    self.state["current_video_views"] = views
                    self.state["current_video_channel"] = channel
                    self.log(f"Stream Telemetry: Title='{title}' | Views={views} | Channel='{channel}'", "info")
                    
                    # Verify both sides (requested vs loaded page) immediately
                    loaded_video_id = get_youtube_video_id(page.url)
                    requested_video_id = get_youtube_video_id(target_url)
                    if loaded_video_id == requested_video_id or (requested_video_id and requested_video_id in page.url):
                        self.log(f"VERIFIED: Both sides matched! Requested video ID [{requested_video_id}] matches loaded video ID [{loaded_video_id}]. YouTube Live Views: {views}", "info")
                        self.state["view_verified"] = "Verified (Telemetry OK)"
                    else:
                        self.log(f"VERIFICATION WARNING: Both sides mismatch! requested [{requested_video_id}] vs loaded [{loaded_video_id}]", "warning")
                        self.state["view_verified"] = "Mismatch Warning"
                except Exception as meta_err:
                    self.log(f"Could not extract video metadata: {meta_err}", "warning")
                    self.state["current_video_title"] = "Unknown Title"
                    self.state["current_video_views"] = "N/A"
                    self.state["current_video_channel"] = "N/A"
                
                if self.save_callback:
                    self.save_callback(self.state)

                # Bypass Cookie popups
                await self.bypass_cookies(page)

                if self.state.get("status") != "Running Loops":
                    raise Exception("Engine stopped by user")

                self.state["current_action"] = "Locating media player structures..."
                video = await page.wait_for_selector("video", timeout=15000, state="attached")
                
                if video:
                    # Force video initialization (DOM bypass removed in favor of Playwright pure interactions)
                    
                    # Playback Fallback Check: wait 2.5 seconds and verify if it's paused.
                    await asyncio.sleep(2.5)

                    # Extract actual video duration if in actual mode
                    if self.state.get("watch_mode") == "actual":
                        actual_duration = 0
                        for duration_attempt in range(10):
                            actual_duration = await page.evaluate("""() => {
                                const v = document.querySelector('video');
                                return (v && !isNaN(v.duration) && v.duration > 0) ? v.duration : 0;
                            }""")
                            if actual_duration > 0:
                                break
                            await asyncio.sleep(0.5)
                        
                        if actual_duration > 0:
                            watch_time = int(actual_duration)
                            self.state["watch_time"] = watch_time
                            recent_record["duration"] = watch_time
                            self.log(f"Detected actual video duration: {watch_time} seconds", "info")
                        else:
                            watch_time = self.state.get("watch_time_custom", 60)
                            self.state["watch_time"] = watch_time
                            recent_record["duration"] = watch_time
                            self.log(f"Could not detect actual video duration. Falling back to custom duration: {watch_time} seconds", "warning")
                    else:
                        watch_time = self.state.get("watch_time_custom", 60)
                        self.state["watch_time"] = watch_time
                        recent_record["duration"] = watch_time

                    # Use Playwright locators for video state
                    video_loc = page.locator("video").first
                    is_paused = True
                    try:
                        is_paused = await video_loc.evaluate("node => node.paused")
                    except:
                        pass
                    
                    if is_paused:
                        self.log("Primary play script paused. Attempting click playback fallback...", "warning")
                        try:
                            # Try to click large play button, standard play button, or video directly
                            large_play_btn = page.locator(".ytp-large-play-button").first
                            play_btn = page.locator(".ytp-play-button").first
                            
                            if await large_play_btn.is_visible():
                                await large_play_btn.click(timeout=3000)
                                self.log("Tapped play (large button) successfully.", "success")
                            elif await play_btn.is_visible():
                                await play_btn.click(timeout=3000)
                                self.log("Tapped play (standard button) successfully.", "success")
                            else:
                                await video_loc.click(timeout=3000)
                                self.log("Tapped play (video click) successfully.", "success")
                        except Exception as click_err:
                            self.log(f"Click playback fallback error: {click_err}. Retrying viewport center click fallback...", "warning")
                            try:
                                await page.mouse.click(400, 300)
                                self.log("Tapped play (center click) successfully.", "success")
                            except Exception as mouse_err:
                                self.log(f"Center click fallback error: {mouse_err}. Retrying keyboard play fallback...", "warning")
                                try:
                                    await page.keyboard.press("k")
                                    self.log("Tapped play (keyboard k) successfully.", "success")
                                except Exception as kb_err:
                                    self.log(f"Keyboard play fallback error: {kb_err}", "error")

                    self.state["current_action"] = "Streaming"
                    self.log(f"Playback engaged for video stream: {target_url}", "info")
                    recent_record["status"] = "Streaming"

                    # Immediately verify and set the audio state right before entering streaming loop
                    try:
                        _initial_muted = True
                        try:
                            _initial_muted = await video_loc.evaluate("node => node.muted || node.volume === 0")
                        except:
                            pass
                        
                        self.state["current_video_muted"] = _initial_muted
                        
                        unmute_attempts = 0
                        while _initial_muted and unmute_attempts < 3:
                            self.log(f"Video started MUTED (Attempt {unmute_attempts+1}/3). Forcing Playwright unmuting...", "warning")
                            
                            # 1. Focus video and click
                            try:
                                await page.mouse.click(400, 300)
                                await asyncio.sleep(0.5)
                            except:
                                pass

                            # 2. Click standard YouTube mute/volume button element
                            try:
                                mute_btn = page.locator(".ytp-mute-button").first
                                if await mute_btn.is_visible():
                                    await mute_btn.click(timeout=1500)
                            except:
                                pass
                            
                            # 3. Keypress toggling
                            await page.keyboard.press("m")
                            await asyncio.sleep(0.5)
                            for _ in range(3):
                                await page.keyboard.press("ArrowUp")
                                await asyncio.sleep(0.2)
                            
                            try:
                                _initial_muted = await video_loc.evaluate("node => node.muted || node.volume === 0")
                            except:
                                pass
                                
                            unmute_attempts += 1
                            
                        self.state["current_video_muted"] = _initial_muted
                        if _initial_muted:
                            raise Exception("Failed to unmute video. Audio is blocked by browser policy.")
                        else:
                            self.log("unmute sucessfll playing video", "success")
                    except Exception as audio_err:
                        self.log(f"Initial audio check error: {audio_err}", "error")
                        self.state["current_video_muted"] = True
                        raise Exception("Aborting: Video is muted and cannot be unmuted.")

                    # Second-by-Second loop iteration progress reporting engine
                    for second in range(1, watch_time + 1):
                        if self.state.get("status") != "Running Loops":
                            self.log("Engine stopped by user. Aborting playback cycle.", "warning")
                            break
                        await asyncio.sleep(1)
                        self.state["elapsed_seconds"] = second
                        self.state["last_active_timestamp"] = time.time()

                        # Capture live screenshot every 3 seconds for UI streaming
                        if second % 3 == 0:
                            await self.capture_live_view(page)

                        # Track live audio/mute state every second for real-time dashboard sync
                        try:
                            _live_muted = await video_loc.evaluate("node => node.muted || node.volume === 0")
                            self.state["current_video_muted"] = _live_muted
                        except:
                            pass

                        # Check for YouTube automute detection every 5 seconds and force unmute
                        if second % 5 == 0:
                            try:
                                is_muted = self.state.get("current_video_muted", True)
                                if is_muted:
                                    self.log("[WARNING] Automute active! Bypassing browser autoplay limits via Playwright events...", "warning")
                                    
                                    # Focus and click
                                    try:
                                        await page.mouse.click(400, 300)
                                        await asyncio.sleep(0.2)
                                    except:
                                        pass
                                    
                                    # Keyboard and click fallback to unmute
                                    try:
                                        mute_btn = page.locator(".ytp-mute-button").first
                                        if await mute_btn.is_visible():
                                            await mute_btn.click(timeout=1000)
                                    except:
                                        pass
                                    await page.keyboard.press("m")
                                    await asyncio.sleep(0.3)
                                    for _ in range(3):
                                        await page.keyboard.press("ArrowUp")
                                        await asyncio.sleep(0.1)
                                    
                                    try:
                                        _post_unmute = await video_loc.evaluate("node => node.muted || node.volume === 0")
                                    except:
                                        _post_unmute = True
                                    
                                    self.state["current_video_muted"] = _post_unmute
                                    if _post_unmute:
                                        raise Exception("Cannot recover from automute.")
                                    else:
                                        self.log("unmute sucessfll playing video", "success")
                            except Exception as automute_err:
                                self.log(f"Automute fix error: {automute_err}", "error")
                                raise Exception("Engine aborted: Audio blocked")
                        
                        # Live dynamic green console bar counting down execution time
                        percent_complete = int((second / watch_time) * 100)
                        bar_length = 20
                        filled_length = int(round(bar_length * second / watch_time))
                        
                        try:
                            encoding = getattr(sys.stdout, 'encoding', None) or 'utf-8'
                            "█░".encode(encoding)
                            char_fill, char_empty = '█', '░'
                        except Exception:
                            char_fill, char_empty = '#', '-'
                            
                        bar = char_fill * filled_length + char_empty * (bar_length - filled_length)
                        try:
                            print(f"\r\033[92m[STREAMING] [{bar}] {percent_complete}% | {second}s/{watch_time}s | Playback Active \033[0m", end="", flush=True)
                        except Exception:
                            pass

                        # Dynamically sync this progress bar to the UI console logs in-place
                        progress_msg = f"Streaming Playback: [{bar}] {percent_complete}% ({second}s/{watch_time}s)"
                        if "logs" not in self.state:
                            self.state["logs"] = []
                        
                        if self.state["logs"] and self.state["logs"][-1]["type"] == "progress":
                            self.state["logs"][-1]["msg"] = progress_msg
                            self.state["logs"][-1]["timestamp"] = time.strftime("%H:%M:%S")
                        else:
                            self.state["logs"].append({
                                "timestamp": time.strftime("%H:%M:%S"),
                                "msg": progress_msg,
                                "type": "progress"
                            })

                        # Save the state every second
                        if self.save_callback:
                            self.save_callback(self.state)

                        # Trigger human traffic simulation every 15 seconds
                        if second % 15 == 0:
                            await self.simulate_human_traffic(page)

                        # Network Verification Check: Validate if telemetry registers the stream as an active view
                        if second == min(10, watch_time):
                            player_state = await page.evaluate("""
                                () => {
                                    try {
                                        const p = document.querySelector('.html5-video-player');
                                        return p ? p.getPlayerState() : -1;
                                    } catch {
                                        return -1;
                                    }
                                }
                            """)
                            
                            # Both sides match check
                            loaded_video_id = get_youtube_video_id(page.url)
                            requested_video_id = get_youtube_video_id(target_url)
                            is_match = (loaded_video_id == requested_video_id) or (requested_video_id and requested_video_id in page.url)
                            
                            # YouTube Player API State Definition: 1 means Playing smoothly, 2 means Buffering
                            if player_state in [1, 2] and is_match:
                                self.state["view_verified"] = "Verified (Telemetry OK)"
                                self.log(f"VERIFIED: Both sides matched successfully! Playback active on Video ID: {requested_video_id}", "info")
                            else:
                                self.state["view_verified"] = "Unverified (Player Idle)"
                                self.log(f"VERIFICATION FAILED: Playback inactive or Video ID mismatch. State: {player_state} | Match: {is_match}", "warning")

                    print("") 
                    if self.state.get("status") == "Running Loops":
                        self.state["total_views"] += 1
                        self.state["current_action"] = "Completed"
                        self.log(f"Stream playback session fully processed for: {target_url}", "success")
                        recent_record["status"] = "Completed"
                    else:
                        recent_record["status"] = "Stopped"
                else:
                    raise Exception("Video DOM element missing or restricted.")

            except Exception as e:
                print("") # Flush layout lines safely
                self.state["view_verified"] = "Failed"
                err_msg = str(e)
                self.state["current_action"] = f"Error: {err_msg}"
                self.state["current_video_muted"] = False  # Reset on failure
                
                if "Target page, context or browser has been closed" in err_msg or "TargetClosedError" in err_msg:
                    self.log("Browser instance disconnected due to proxy timeout. Relaunching cleanly in next cycle...", "warning")
                elif "All candidate links failed" in err_msg:
                    self.log("Current proxy node failed to load playable video. Rotating to next candidate...", "warning")
                else:
                    self.log(f"Runtime cycle failed: {err_msg}", "error")
                    
                self.state["errors"] += 1
                recent_record["status"] = "Failed"
            finally:
                if context:
                    try:
                        await context.close()
                    except:
                        pass
                if browser:
                    try:
                        await browser.close()
                    except:
                        pass