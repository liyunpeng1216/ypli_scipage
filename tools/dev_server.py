#!/usr/bin/env python3
"""
本地预览服务器：修改本地文件后浏览器自动刷新；可选定时同步论文数据。

用法：
  python tools/dev_server.py
  python tools/dev_server.py --port 8000 --interval 1800
  python tools/dev_server.py --no-auto-sync

说明：
  - 只监听 127.0.0.1，默认端口 8000
  - 自动刷新依赖注入到 index.html 的一段轮询脚本，不影响正式部署
  - 自动同步默认开启，但只有配置了 ORCID / Web of Science / ResearchGate 导入 /
    人工论文条目时才会真正执行
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SYNC_SCRIPT = ROOT / "tools" / "sync_publications.py"
BUILD_SCRIPT = ROOT / "tools" / "build_pages.py"
CONFIG_PATH = ROOT / "data" / "sync-config.json"
CONTENT_PATH = ROOT / "data" / "site-content.json"
MANUAL_PATH = ROOT / "data" / "manual-publications.json"
IMPORT_DIR = ROOT / "data" / "imports"
ADMIN_PATH = ROOT / "tools" / "admin.html"

VERSION = 0
VERSION_LOCK = threading.Lock()
SYNC_TRIGGER = threading.Event()

LIVE_RELOAD_SCRIPT = b"""
<script>
(function () {
  var current = null;
  function poll() {
    fetch("/__version", { cache: "no-store" })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        if (current === null) {
          current = data.version;
        } else if (data.version !== current) {
          window.location.reload();
          return;
        }
        window.setTimeout(poll, 800);
      })
      .catch(function () {
        window.setTimeout(poll, 1500);
      });
  }
  poll();
})();
</script>
"""


def snapshot() -> dict[str, tuple[int, int]]:
    paths: list[Path] = list(ROOT.glob("*.html"))
    paths.extend([
        ROOT / "styles.css",
        ROOT / "script.js",
        ROOT / "favicon.svg",
        ROOT / "og-cover.png",
    ])
    for folder in (ROOT / "data", ROOT / "assets"):
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(ROOT).as_posix()
            if relative.startswith("data/cache/") or relative == "data/site-content.json" or path.name.endswith(".tmp"):
                continue
            paths.append(path)

    result: dict[str, tuple[int, int]] = {}
    for path in paths:
        try:
            stat = path.stat()
            result[str(path)] = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            continue
    return result


def trigger_snapshot() -> dict[str, tuple[int, int]]:
    paths: list[Path] = [CONFIG_PATH, MANUAL_PATH, ROOT / ".env"]
    if IMPORT_DIR.exists():
        paths.extend(path for path in IMPORT_DIR.rglob("*") if path.is_file())
    result: dict[str, tuple[int, int]] = {}
    for path in paths:
        try:
            stat = path.stat()
            result[str(path)] = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            continue
    return result


def bump_version() -> None:
    global VERSION
    with VERSION_LOCK:
        VERSION += 1


def current_version() -> int:
    with VERSION_LOCK:
        return VERSION


def has_sync_sources() -> bool:
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    except Exception:
        config = {}
    profile = config.get("profile") or {}
    if str(profile.get("orcid") or "").strip():
        return True

    wos = config.get("wos") or {}
    if str(wos.get("query") or "").strip() or str(wos.get("researcherId") or "").strip():
        return True

    settings = config.get("researchGate") or {}
    for raw_path in settings.get("importFiles") or []:
        if (ROOT / str(raw_path)).exists():
            return True

    try:
        manual = json.loads(MANUAL_PATH.read_text(encoding="utf-8-sig"))
        if manual.get("entries"):
            return True
        if manual.get("overrides") or manual.get("featured") or manual.get("exclude"):
            return True
    except Exception:
        pass
    return False


def watch_files(stop_event: threading.Event) -> None:
    previous = snapshot()
    previous_triggers = trigger_snapshot()
    while not stop_event.wait(0.5):
        current = snapshot()
        if current != previous:
            time.sleep(0.12)
            previous = snapshot()
            bump_version()
            print("[刷新] 检测到本地文件变更", flush=True)
        current_triggers = trigger_snapshot()
        if current_triggers != previous_triggers:
            previous_triggers = current_triggers
            SYNC_TRIGGER.set()


def _run_script(script: Path) -> tuple[bool, str]:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            check=False,
        )
    except OSError as exc:
        return False, str(exc)
    output = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
    return result.returncode == 0, output


def run_build() -> tuple[bool, str]:
    ok, output = _run_script(BUILD_SCRIPT)
    print("[生成] " + ("页面已更新" if ok else "页面生成失败"), flush=True)
    if not ok and output:
        print(output, file=sys.stderr, flush=True)
    return ok, output


def run_sync() -> None:
    ok, output = _run_script(SYNC_SCRIPT)
    if output:
        print(output, flush=True)
    if not ok:
        print("[同步] 同步脚本返回非零状态", flush=True)


def run_sync_capture() -> tuple[bool, str]:
    ok, output = _run_script(SYNC_SCRIPT)
    if output:
        print(output, flush=True)
    return ok, output


def sync_loop(stop_event: threading.Event, interval: int) -> None:
    last_run = 0.0
    SYNC_TRIGGER.set()  # 启动后先同步一次
    while not stop_event.is_set():
        triggered = SYNC_TRIGGER.wait(timeout=5.0)
        if stop_event.is_set():
            break
        if triggered:
            SYNC_TRIGGER.clear()
        now = time.monotonic()
        due = (now - last_run) >= interval
        if not (triggered or due):
            continue
        if not has_sync_sources():
            last_run = now
            continue
        print("[同步] 正在更新论文数据……", flush=True)
        run_sync()
        last_run = time.monotonic()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, file_path: Path, inject: bool) -> None:
        content = file_path.read_bytes()
        if inject and b"</body>" in content:
            content = content.replace(b"</body>", LIVE_RELOAD_SCRIPT + b"\n</body>", 1)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/__version":
            self.send_json(200, {"version": current_version()})
            return

        if parsed.path in ("/admin", "/admin/"):
            if not ADMIN_PATH.is_file():
                self.send_error(404)
                return
            self.send_html(ADMIN_PATH, inject=False)
            return

        if parsed.path == "/tools/admin.html":
            self.send_response(302)
            self.send_header("Location", "/admin")
            self.end_headers()
            return

        if parsed.path == "/__content":
            if not CONTENT_PATH.is_file():
                self.send_json(404, {"ok": False, "message": "找不到 data/site-content.json"})
                return
            try:
                payload = json.loads(CONTENT_PATH.read_text(encoding="utf-8-sig"))
            except Exception as exc:
                self.send_json(500, {"ok": False, "message": f"内容文件格式错误：{exc}"})
                return
            self.send_json(200, payload)
            return

        path = parsed.path
        if path == "/":
            path = "/index.html"
        if path.endswith(".html"):
            relative = path.lstrip("/")
            file_path = (ROOT / relative).resolve()
            try:
                file_path.relative_to(ROOT)
            except ValueError:
                self.send_error(404)
                return
            if not file_path.is_file():
                self.send_error(404)
                return
            self.send_html(file_path, inject=True)
            return

        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self.send_json(400, {"ok": False, "message": "Content-Length 无效"})
            return
        if length > 4 * 1024 * 1024:
            self.send_json(413, {"ok": False, "message": "提交内容过大"})
            return
        raw = self.rfile.read(length) if length else b""

        if parsed.path == "/__content":
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                self.send_json(400, {"ok": False, "message": f"JSON 格式错误：{exc}"})
                return
            if not isinstance(payload, dict):
                self.send_json(400, {"ok": False, "message": "内容必须是一个 JSON 对象"})
                return
            try:
                tmp = CONTENT_PATH.with_suffix(CONTENT_PATH.suffix + ".tmp")
                tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                tmp.replace(CONTENT_PATH)
            except OSError as exc:
                self.send_json(500, {"ok": False, "message": f"保存内容失败：{exc}"})
                return

            ok, output = run_build()
            if not ok:
                self.send_json(500, {
                    "ok": False,
                    "message": "内容已保存，但页面生成失败，请检查内容字段。",
                    "log": output[-4000:],
                })
                return
            self.send_json(200, {
                "ok": True,
                "message": "已保存并生成全部页面。",
                "log": output[-2000:],
            })
            return

        if parsed.path == "/__build":
            ok, output = run_build()
            if not ok:
                self.send_json(500, {"ok": False, "message": "页面生成失败。", "log": output[-4000:]})
                return
            self.send_json(200, {"ok": True, "message": "页面已重新生成。", "log": output[-2000:]})
            return

        if parsed.path == "/__sync":
            ok, output = run_sync_capture()
            if ok:
                build_ok, build_output = run_build()
                ok = build_ok
                output = "\n".join(part for part in (output, build_output) if part)
            if ok and "未配置论文数据源" in output:
                message = "没有配置论文数据源，未执行同步。"
            else:
                message = "论文数据同步完成，页面已重新生成。" if ok else "论文同步未成功，请查看日志。"
            self.send_json(200, {"ok": ok, "message": message, "log": output[-6000:]})
            return

        self.send_json(404, {"ok": False, "message": "未知接口"})

    def log_message(self, fmt: str, *args) -> None:
        if not args:
            return
        # 只输出 4xx / 5xx，避免正常浏览时刷屏
        try:
            status = int(args[-1])
        except (TypeError, ValueError):
            status = 0
        if status >= 400:
            sys.stderr.write("[HTTP %s] %s\n" % (status, fmt % args))


def main() -> int:
    parser = argparse.ArgumentParser(description="个人科研主页本地预览服务器")
    parser.add_argument("--port", type=int, default=8000, help="端口，默认 8000")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    parser.add_argument("--interval", type=int, default=1800, help="自动同步间隔（秒），默认 1800")
    parser.add_argument("--no-auto-sync", action="store_true", help="关闭自动同步")
    parser.add_argument("--open", action="store_true", help="启动后自动打开首页")
    parser.add_argument("--open-admin", action="store_true", help="启动后自动打开内容编辑页 /admin")
    args = parser.parse_args()

    stop_event = threading.Event()
    threading.Thread(target=watch_files, args=(stop_event,), daemon=True).start()
    if not args.no_auto_sync:
        threading.Thread(target=sync_loop, args=(stop_event, max(15, args.interval)), daemon=True).start()

    try:
        server = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as exc:
        print(f"无法在 {args.host}:{args.port} 启动服务器：{exc}")
        print("请换一个端口，例如：python tools/dev_server.py --port 8001")
        return 1
    server.daemon_threads = True
    url = f"http://{args.host}:{args.port}/"
    print(f"本地预览：{url}", flush=True)
    print(f"内容编辑：{url}admin", flush=True)
    if args.no_auto_sync:
        print("自动同步：已关闭", flush=True)
    else:
        print(f"自动同步：已开启（仅在有数据源时执行，每 {max(15, args.interval)} 秒检查）", flush=True)
    print("按 Ctrl+C 停止。\n", flush=True)
    if args.open or args.open_admin:
        target = url + ("admin" if args.open_admin else "")
        threading.Timer(0.7, lambda: webbrowser.open(target)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n停止预览服务器。")
    finally:
        stop_event.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
