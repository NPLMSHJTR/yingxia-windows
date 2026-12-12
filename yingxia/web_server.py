"""Built-in lightweight HTTP server powering YingXia Local Web Mode & API."""

from __future__ import annotations

import json
import mimetypes
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

import requests

from .core.downloader import sanitize_filename
from .core.parser import MOBILE_UA, DouyinParser, ParseError
from .version import __app_name__, __version__


def resolve_web_root() -> Path:
    """Locate bundled docs/ directory in both source checkout and PyInstaller bundle."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "docs")
    candidates.append(Path(__file__).resolve().parent.parent / "docs")
    candidates.append(Path.cwd() / "docs")
    for path in candidates:
        if (path / "app.html").is_file():
            return path
    return candidates[0]


def _is_allowed_media_url(url: str) -> bool:
    """Restrict proxy/download forwarding strictly to known Douyin/ByteDance media hosts."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    allowed_suffixes = (
        "douyin.com",
        "iesdouyin.com",
        "snssdk.com",
        "douyinvod.com",
        "douyinpic.com",
        "byteimg.com",
        "bytedance.com",
        "bytevcloud.com",
        "zjcdn.com",
        "ixigua.com",
        "pstatp.com",
        "amemv.com",
        "ibytedtos.com",
        "muscdn.com",
    )
    return any(host == suffix or host.endswith(f".{suffix}") for suffix in allowed_suffixes)


class YingXiaWebServer:
    """Thread-safe local HTTP server exposing /api/* and serving docs/app.html."""

    def __init__(self, host: str = "127.0.0.1", port: int = 18920, cookie: str = "") -> None:
        self.host = host
        self.port = port
        self.cookie = cookie
        self.web_root = resolve_web_root()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        display_host = "127.0.0.1" if self.host == "0.0.0.0" else self.host
        return f"http://{display_host}:{self.port}/app.html"

    @property
    def is_running(self) -> bool:
        return self._httpd is not None and self._thread is not None and self._thread.is_alive()

    def start(self) -> str:
        if self.is_running:
            return self.url

        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_cors_headers(self) -> None:
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-YingXia-Cookie")
                # Allow public HTTPS pages (GitHub Pages) to talk to localhost 127.0.0.1 in Chrome/Edge
                self.send_header("Access-Control-Allow-Private-Network", "true")

            def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self._send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self) -> None:  # noqa: N802
                self.send_response(HTTPStatus.NO_CONTENT)
                self._send_cors_headers()
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                query = parse_qs(parsed.query)

                if path == "/api/health":
                    self._send_json(
                        {
                            "ok": True,
                            "app": __app_name__,
                            "version": __version__,
                            "engine": "yingxia-local",
                        }
                    )
                    return

                if path == "/api/parse":
                    raw_url = (query.get("url") or [""])[0]
                    prefer_h264 = (query.get("prefer_h264") or ["0"])[0] in ("1", "true", "yes")
                    req_cookie = self.headers.get("X-YingXia-Cookie", "") or server_ref.cookie
                    self._handle_parse(raw_url, prefer_h264=prefer_h264, cookie=req_cookie)
                    return

                if path in ("/api/download", "/api/proxy"):
                    target_url = (query.get("url") or [""])[0]
                    filename = (query.get("filename") or [""])[0]
                    as_attachment = path == "/api/download"
                    self._handle_media_proxy(target_url, filename=filename, as_attachment=as_attachment)
                    return

                self._serve_static(path)

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                if parsed.path != "/api/parse":
                    self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                    return

                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    raw_body = self.rfile.read(min(length, 1024 * 256))
                    data = json.loads(raw_body.decode("utf-8") or "{}")
                except Exception:
                    self._send_json({"ok": False, "error": "无效的 JSON 请求体"}, status=HTTPStatus.BAD_REQUEST)
                    return

                text = str(data.get("text") or data.get("url") or "")
                prefer_h264 = bool(data.get("prefer_h264", False))
                req_cookie = str(data.get("cookie") or self.headers.get("X-YingXia-Cookie") or server_ref.cookie)
                self._handle_parse(text, prefer_h264=prefer_h264, cookie=req_cookie)

            def _handle_parse(self, text: str, prefer_h264: bool, cookie: str) -> None:
                if not text.strip():
                    self._send_json({"ok": False, "error": "请输入抖音分享链接或口令"}, status=HTTPStatus.BAD_REQUEST)
                    return
                parser = DouyinParser(cookie=cookie, probe_streams=True)
                try:
                    items, errors = parser.parse_batch(text, prefer_h264=prefer_h264)
                    self._send_json(
                        {
                            "ok": bool(items),
                            "items": [item.to_dict() for item in items],
                            "errors": [{"target": t, "error": e} for t, e in errors],
                            "error": errors[0][1] if (not items and errors) else "",
                        }
                    )
                except ParseError as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                except Exception as exc:
                    self._send_json({"ok": False, "error": f"解析异常：{exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

            def _handle_media_proxy(self, url: str, filename: str, as_attachment: bool) -> None:
                if not _is_allowed_media_url(url):
                    self._send_json({"ok": False, "error": "不允许代理该域名"}, status=HTTPStatus.FORBIDDEN)
                    return

                req_headers = {
                    "User-Agent": MOBILE_UA,
                    "Referer": "https://www.douyin.com/",
                }
                range_header = self.headers.get("Range")
                if range_header:
                    req_headers["Range"] = range_header

                try:
                    with requests.get(
                        url,
                        headers=req_headers,
                        stream=True,
                        allow_redirects=True,
                        timeout=25,
                    ) as upstream:
                        self.send_response(upstream.status_code)
                        self._send_cors_headers()
                        ctype = upstream.headers.get("Content-Type", "application/octet-stream")
                        self.send_header("Content-Type", ctype)
                        if upstream.headers.get("Content-Length"):
                            self.send_header("Content-Length", upstream.headers["Content-Length"])
                        if upstream.headers.get("Content-Range"):
                            self.send_header("Content-Range", upstream.headers["Content-Range"])
                        if upstream.headers.get("Accept-Ranges"):
                            self.send_header("Accept-Ranges", upstream.headers["Accept-Ranges"])
                        if as_attachment:
                            safe = sanitize_filename(filename or "yingxia_douyin")
                            if "." not in safe:
                                ext = ".mp4" if "video" in ctype else (".mp3" if "audio" in ctype else ".jpg")
                                safe += ext
                            encoded = quote(safe)
                            self.send_header(
                                "Content-Disposition",
                                f"attachment; filename=\"yingxia_media\"; filename*=UTF-8''{encoded}",
                            )
                        self.end_headers()
                        for chunk in upstream.iter_content(chunk_size=1024 * 128):
                            if chunk:
                                try:
                                    self.wfile.write(chunk)
                                except BrokenPipeError:
                                    break
                except Exception as exc:
                    self._send_json({"ok": False, "error": f"代理流失败：{exc}"}, status=HTTPStatus.BAD_GATEWAY)

            def _serve_static(self, req_path: str) -> None:
                rel = "app.html" if req_path in ("/", "") else req_path.lstrip("/")
                root = server_ref.web_root.resolve()
                target = (root / rel).resolve()
                if not str(target).startswith(str(root)) or not target.is_file():
                    self._send_json({"ok": False, "error": "文件不存在"}, status=HTTPStatus.NOT_FOUND)
                    return

                content = target.read_bytes()
                mime, _ = mimetypes.guess_type(str(target))
                if target.suffix == ".js":
                    mime = "application/javascript; charset=utf-8"
                elif target.suffix == ".css":
                    mime = "text/css; charset=utf-8"
                elif target.suffix == ".html":
                    mime = "text/html; charset=utf-8"
                elif not mime:
                    mime = "application/octet-stream"

                self.send_response(HTTPStatus.OK)
                self._send_cors_headers()
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

        self._httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        self._thread = None
