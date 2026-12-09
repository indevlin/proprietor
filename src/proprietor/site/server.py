"""Preview server: builds into build/preview, serves it, rebuilds when a file
changes, and reloads open browser tabs.

The reload script is added to HTML as it is served; files on disk are never
touched by it. Watching is by polling modification times, which behaves the
same on every platform and needs nothing installed.
"""

from __future__ import annotations

import os
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional

RELOAD_PATH = "/__reload"
SCRIPT = (b"<script>(function(){var s=new EventSource('" + RELOAD_PATH.encode() +
          b"');s.onmessage=function(e){if(e.data==='reload')location.reload()};})();</script>")


def _snapshot(folders: list[Path]) -> dict[str, float]:
    state: dict[str, float] = {}
    for folder in folders:
        if not folder.exists():
            continue
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                p = os.path.join(root, f)
                try:
                    state[p] = os.stat(p).st_mtime
                except OSError:
                    pass
    return state


class Preview:
    """A running preview. start() returns at once; stop() shuts it down."""

    def __init__(self, ws, port: int = 1313, on_build: Optional[Callable] = None,
                 host: str = "127.0.0.1"):
        self.ws = ws
        self.port = port
        self.host = host
        self.on_build = on_build or (lambda result, error: None)
        self.generation = 0
        self._stop = threading.Event()
        self._cond = threading.Condition()
        self.httpd: Optional[ThreadingHTTPServer] = None
        self.last_error: Optional[str] = None

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    @property
    def out(self) -> Path:
        return self.ws.build_dir / "preview"

    def watched(self) -> list[Path]:
        from ..paths import bundled
        folders = [self.ws.site_dir, self.ws.records_dir, self.ws.brand_dir,
                   self.ws.root / "business.toml", bundled("themes")]
        for p in self.ws.plugins():
            d = p.template_dir()
            if d:
                folders.append(d)
        return [f for f in folders if f.is_dir()]

    def rebuild(self) -> None:
        from .build import Builder
        try:
            result = Builder(self.ws, preview=True, out=self.out).build()
            self.last_error = None
            self.on_build(result, None)
        except Exception as exc:
            self.last_error = str(exc)
            self.on_build(None, exc)
        with self._cond:
            self.generation += 1
            self._cond.notify_all()

    def _watch(self) -> None:
        before = _snapshot(self.watched())
        while not self._stop.wait(0.6):
            now = _snapshot(self.watched())
            if now != before:
                before = now
                time.sleep(0.15)  # let an editor finish writing
                self.rebuild()

    def _handler(self):
        preview = self

        class Handler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path == RELOAD_PATH:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    seen = preview.generation
                    try:
                        while not preview._stop.is_set():
                            with preview._cond:
                                preview._cond.wait(timeout=15)
                            if preview.generation != seen:
                                seen = preview.generation
                                self.wfile.write(b"data: reload\n\n")
                            else:
                                self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                    return
                path = self.translate_path(self.path)
                if os.path.isdir(path):
                    path = os.path.join(path, "index.html")
                if path.endswith(".html") and os.path.isfile(path):
                    data = Path(path).read_bytes()
                    if preview.last_error:
                        data = (f"<div style='position:fixed;inset:auto 0 0 0;padding:1rem;background:#a32626;color:#fff;"
                                f"font:14px system-ui;z-index:9999'>The last change could not be built: "
                                f"{preview.last_error}</div>").encode() + data
                    data = data.replace(b"</body>", SCRIPT + b"</body>") if b"</body>" in data else data + SCRIPT
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if not os.path.exists(path):
                    missing = preview.out / "404.html"
                    if missing.is_file():
                        data = missing.read_bytes().replace(b"</body>", SCRIPT + b"</body>")
                        self.send_response(404)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.end_headers()
                        self.wfile.write(data)
                        return
                super().do_GET()

        return Handler

    def start(self) -> "Preview":
        self.rebuild()
        for attempt in range(20):
            try:
                self.httpd = ThreadingHTTPServer((self.host, self.port),
                                                 partial(self._handler(), directory=str(self.out)))
                break
            except OSError:
                self.port += 1
        if self.httpd is None:
            raise OSError("no free port for the preview")
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()
        return self

    def stop(self) -> None:
        self._stop.set()
        with self._cond:
            self._cond.notify_all()
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()


def serve(ws, port: int = 1313) -> None:
    def report(result, error):
        if error:
            print(f"  ! build failed: {error}")
        else:
            for w in result.warnings:
                print(f"  ! {w}")
            print(f"built {result.pages} pages in {result.seconds:.2f}s")
    p = Preview(ws, port=port, on_build=report).start()
    print(f"previewing at {p.url}  (Ctrl-C to stop)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        p.stop()
