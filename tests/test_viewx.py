import importlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent


def _read_text(rel_path: str) -> str:
    return (REPO_ROOT / rel_path).read_text(encoding="utf-8")


def test_readme_credits_rayzien_and_uses_viewx_repo():
    readme = _read_text("README.md")
    assert "https://github.com/rayzien" in readme
    assert "cd viewx2" not in readme
    assert "pheonix14" not in readme.lower()


def test_license_exists_and_credits_rayzien():
    license_text = _read_text("LICENSE")
    assert "MIT License" in license_text
    assert "rayzien" in license_text
    assert "https://github.com/rayzien" in license_text


def test_awake_docs_and_config_credit_rayzien_without_proprietary_notice():
    awake_readme = _read_text("awake/README.md")
    assert "https://github.com/rayzien" in awake_readme
    assert "Closed Source" not in awake_readme
    assert "XTREME CORE" not in awake_readme

    targets = json.loads(_read_text("awake/targets.json"))
    assert targets.get("targets") == []

    awake_py = _read_text("awake/main.py")
    assert "xtreme-f6jh.onrender.com" not in awake_py
    assert "github.com/rayzien" in awake_py


def test_templates_display_rayzien_github_credit():
    for rel in (
        "templates/index.html",
        "templates/analytics.html",
        "templates/settings.html",
        "awake/templates/index.html",
    ):
        html = _read_text(rel)
        assert "https://github.com/rayzien" in html, f"Missing rayzien credit link in {rel}"


def test_security_and_cleanliness_guards():
    forbidden_paths = [
        "test_oauth_creds.py",
        "test_oauth.py",
        "COMMANDS_SPEC.md",
        "src",
        "database",
        "static",
        "bot_state.json",
    ]
    for rel in forbidden_paths:
        assert not (REPO_ROOT / rel).exists(), f"Unexpected leftover path exists: {rel}"

    for py_file in REPO_ROOT.rglob("*.py"):
        if ".venv" in py_file.parts or py_file.resolve() == Path(__file__).resolve():
            continue
        text = py_file.read_text(encoding="utf-8", errors="ignore")
        assert "CLIENT_SECRET" not in text
        assert "9CaSTWNQmj" not in text


def test_main_default_state_and_routes(tmp_path, monkeypatch):
    monkeypatch.setenv("VIEWX_STATE_FILE", str(tmp_path / "state.json"))
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if "main" in sys.modules:
        del sys.modules["main"]
    main_mod = importlib.import_module("main")
    monkeypatch.setattr(main_mod, "STATE_FILE", str(tmp_path / "state.json"))
    monkeypatch.setattr(main_mod, "preload_metadata_worker", lambda url, state: None)

    assert main_mod.DEFAULT_STATE["status"] == "Idle / Waiting"
    assert main_mod.DEFAULT_STATE["url_queue"] == []
    assert main_mod.DEFAULT_STATE["total_views"] == 0
    assert main_mod.DEFAULT_STATE["errors"] == 0

    client = main_mod.app.test_client()

    for route in ("/", "/analytics", "/settings"):
        resp = client.get(route)
        assert resp.status_code == 200
        body = resp.get_data(as_text=True)
        assert "ViewX" in body
        assert "https://github.com/rayzien" in body

    stats_resp = client.get("/api/stats")
    assert stats_resp.status_code == 200
    stats_data = stats_resp.get_json()
    assert "status" in stats_data
    assert "total_views" in stats_data

    toggle_resp = client.post("/api/toggle")
    assert toggle_resp.status_code == 200
    assert toggle_resp.get_json()["status"] == "Running Loops"

    toggle_back = client.post("/api/toggle")
    assert toggle_back.status_code == 200
    assert toggle_back.get_json()["status"] == "Idle / Waiting"

    headless_before = main_mod.BOT_STATE.get("headless", True)
    headless_resp = client.post("/api/toggle_headless")
    assert headless_resp.status_code == 200
    assert headless_resp.get_json()["headless"] is (not headless_before)

    hook_opt = client.options("/hook")
    assert hook_opt.status_code == 204
    assert hook_opt.headers.get("Access-Control-Allow-Origin") == "*"

    hook_get = client.get("/hook")
    assert hook_get.status_code == 200
    assert hook_get.get_json()["node"] == "VIEWX-CORE"

    update_resp = client.post(
        "/update",
        data={
            "target_url": "https://youtu.be/dQw4w9WgXcQ",
            "watch_mode": "custom",
            "watch_time_custom": "15",
            "max_loops": "2",
        },
        follow_redirects=False,
    )
    assert update_resp.status_code == 302
    assert main_mod.BOT_STATE["url_queue"] == ["https://youtu.be/dQw4w9WgXcQ"]
    assert main_mod.BOT_STATE["watch_time"] == 15


def test_youtube_video_id_extraction():
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    import view

    assert view.get_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert view.get_youtube_video_id("https://youtu.be/dQw4w9WgXcQ?si=abc") == "dQw4w9WgXcQ"
    assert view.get_youtube_video_id("https://www.youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert view.get_youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert view.get_youtube_video_id("https://example.com/not-youtube") is None


def test_awake_wsgi_endpoints(tmp_path, monkeypatch):
    monkeypatch.setenv("AWAKE_NO_THREADS", "1")
    monkeypatch.setenv("AWAKE_TARGETS_FILE", str(tmp_path / "targets.json"))
    awake_dir = str(REPO_ROOT / "awake")
    if awake_dir not in sys.path:
        sys.path.insert(0, awake_dir)
    if "awake.main" in sys.modules:
        del sys.modules["awake.main"]
    awake_main = importlib.import_module("awake.main")

    def call_wsgi(path: str, method: str = "GET", payload: dict | None = None):
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)

        body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else b""
        environ = {
            "PATH_INFO": path,
            "REQUEST_METHOD": method,
            "CONTENT_LENGTH": str(len(body_bytes)),
            "wsgi.input": io.BytesIO(body_bytes),
        }
        chunks = b"".join(awake_main.app(environ, start_response))
        return captured["status"], captured["headers"], chunks

    status, _, body = call_wsgi("/")
    assert status == "200 OK"
    assert b"https://github.com/rayzien" in body

    status, _, body = call_wsgi("/api/status")
    assert status == "200 OK"
    assert "targets" in json.loads(body.decode("utf-8"))

    status, _, body = call_wsgi("/api/add", "POST", {"url": "https://example.com/hook", "label": "TEST"})
    assert status == "200 OK"
    assert json.loads(body.decode("utf-8"))["success"] is True

    status, _, body = call_wsgi("/api/status")
    urls = [t["url"] for t in json.loads(body.decode("utf-8"))["targets"]]
    assert "https://example.com/hook" in urls

    status, _, body = call_wsgi("/api/remove", "POST", {"url": "https://example.com/hook"})
    assert status == "200 OK"


def test_template_inline_scripts_valid_js(tmp_path):
    for rel in (
        "templates/index.html",
        "templates/analytics.html",
        "templates/settings.html",
        "awake/templates/index.html",
    ):
        html = _read_text(rel)
        scripts = [s for s in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S) if s.strip()]
        assert scripts, f"Expected inline script in {rel}"
        for idx, script in enumerate(scripts):
            js_file = tmp_path / f"{Path(rel).stem}_{idx}.js"
            js_file.write_text(script, encoding="utf-8")
            proc = subprocess.run(["node", "--check", str(js_file)], capture_output=True, text=True)
            assert proc.returncode == 0, f"Invalid JS in {rel} script #{idx}: {proc.stderr}"
