"""High-speed streaming downloader with automatic temp cleanup (zero residue)."""

from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from .parser import MOBILE_UA

ILLEGAL_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]+')
RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


class DownloadError(Exception):
    """Raised when a download fails or is cancelled."""


@dataclass
class DownloadProgress:
    """Real-time progress snapshot for UI updates."""

    downloaded_bytes: int
    total_bytes: int
    speed_bps: float
    percent: float


def sanitize_filename(name: str, max_length: int = 80) -> str:
    """Make a safe, clean Windows filename without illegal characters."""
    cleaned = ILLEGAL_FILENAME_CHARS.sub(" ", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = "douyin_media"
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .")
    if cleaned.upper() in RESERVED_WINDOWS_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned


def unique_target_path(directory: Path, stem: str, ext: str) -> Path:
    """Generate a non-colliding file path inside directory."""
    ext = ext if ext.startswith(".") else f".{ext}"
    candidate = directory / f"{stem}{ext}"
    counter = 1
    while candidate.exists():
        candidate = directory / f"{stem} ({counter}){ext}"
        counter += 1
    return candidate


class DownloadManager:
    """Streams media files safely to disk with atomic rename & zero .part residue."""

    def __init__(self, timeout: int = 25, chunk_size: int = 1024 * 256) -> None:
        self.timeout = timeout
        self.chunk_size = chunk_size
        self.session = requests.Session()

    def download_file(
        self,
        urls: list[str],
        output_path: Path,
        progress_cb: Callable[[DownloadProgress], None] | None = None,
        cancel_event: threading.Event | None = None,
        expect_media: bool = True,
    ) -> Path:
        """Download from primary or fallback URLs into output_path cleanly."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        part_path = output_path.with_suffix(output_path.suffix + ".part")
        last_error = "下载失败"

        headers_variants = [
            {"User-Agent": MOBILE_UA, "Referer": "https://www.douyin.com/"},
            {"User-Agent": MOBILE_UA},
        ]

        for url in [u for u in urls if u]:
            for headers in headers_variants:
                try:
                    with self.session.get(
                        url,
                        headers=headers,
                        stream=True,
                        allow_redirects=True,
                        timeout=self.timeout,
                    ) as resp:
                        if resp.status_code not in (200, 206):
                            last_error = f"HTTP {resp.status_code}"
                            continue

                        ctype = (resp.headers.get("Content-Type") or "").lower()
                        if expect_media and "text/html" in ctype:
                            last_error = "源链接返回了 HTML 验证页而非媒体文件"
                            continue

                        total = int(resp.headers.get("Content-Length") or 0)
                        downloaded = 0
                        start_t = time.monotonic()
                        last_report_t = start_t

                        with open(part_path, "wb") as fp:
                            for chunk in resp.iter_content(chunk_size=self.chunk_size):
                                if cancel_event and cancel_event.is_set():
                                    raise DownloadError("已取消下载")
                                if not chunk:
                                    continue
                                fp.write(chunk)
                                downloaded += len(chunk)
                                now = time.monotonic()
                                if progress_cb and (now - last_report_t >= 0.08 or (total and downloaded >= total)):
                                    elapsed = max(now - start_t, 0.001)
                                    speed = downloaded / elapsed
                                    pct = min(100.0, (downloaded / total * 100.0)) if total else 0.0
                                    progress_cb(
                                        DownloadProgress(
                                            downloaded_bytes=downloaded,
                                            total_bytes=total,
                                            speed_bps=speed,
                                            percent=pct,
                                        )
                                    )
                                    last_report_t = now

                        if downloaded == 0:
                            last_error = "下载内容为空"
                            self._safe_remove(part_path)
                            continue

                        os.replace(part_path, output_path)
                        if progress_cb:
                            elapsed = max(time.monotonic() - start_t, 0.001)
                            progress_cb(
                                DownloadProgress(
                                    downloaded_bytes=downloaded,
                                    total_bytes=total or downloaded,
                                    speed_bps=downloaded / elapsed,
                                    percent=100.0,
                                )
                            )
                        return output_path
                except DownloadError:
                    self._safe_remove(part_path)
                    raise
                except Exception as exc:
                    self._safe_remove(part_path)
                    last_error = str(exc)

        self._safe_remove(part_path)
        raise DownloadError(f"所有节点下载失败：{last_error}")

    @staticmethod
    def _safe_remove(path: Path) -> None:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
