"""Highest-quality Douyin share-link parser and stream selector."""

from __future__ import annotations

import json
import random
import re
import time
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import requests

from .models import ImageItem, MediaItem, VideoStream

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 "
    "Mobile/15E148 Safari/604.1"
)

DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

URL_REGEX = re.compile(r"https?://[^\s<>\"'，。！？；：、\]）)]+", re.IGNORECASE)
AWEME_ID_PATTERNS = [
    re.compile(r"/(?:video|note|slides|share/video|share/note|share/slides)/(\d{15,22})"),
    re.compile(r"[?&](?:modal_id|aweme_id|item_ids?)=(\d{15,22})"),
    re.compile(r"(?<!\d)(\d{18,20})(?!\d)"),
]

CAPTCHA_MARKERS = (
    "captcha",
    "verifycenter",
    "baxia-dialog",
    "secsdk-captcha",
    "验证码中间页",
    "请完成安全验证",
)


class ParseError(Exception):
    """Raised when a Douyin link cannot be parsed."""


def extract_douyin_targets(text: str) -> list[str]:
    """Extract deduplicated Douyin URLs or raw 18-20 digit aweme IDs from pasted text."""
    if not text:
        return []

    targets: list[str] = []
    seen: set[str] = set()

    for match in URL_REGEX.finditer(text):
        url = match.group(0).rstrip(".,;:!?)】》」'\"")
        parsed = urlparse(url)
        host = (parsed.netloc or "").lower()
        if any(domain in host for domain in ("douyin.com", "iesdouyin.com", "snssdk.com")):
            if url not in seen:
                seen.add(url)
                targets.append(url)

    if not targets:
        for line in text.splitlines():
            stripped = line.strip()
            if re.fullmatch(r"\d{15,22}", stripped) and stripped not in seen:
                seen.add(stripped)
                targets.append(stripped)

    return targets


def extract_aweme_id(url_or_text: str) -> tuple[str | None, str]:
    """Extract numeric aweme_id and media hint ('images' or 'video') from URL/text."""
    hint = "images" if any(k in url_or_text.lower() for k in ("/note/", "/slides/")) else "video"
    for pattern in AWEME_ID_PATTERNS:
        m = pattern.search(url_or_text)
        if m:
            return m.group(1), hint
    return None, hint


def to_watermark_free_url(url: str, preferred_ratio: str | None = None) -> str:
    """Convert watermarked playwm URL to clean watermark-free play URL."""
    if not url:
        return ""
    clean = url.replace("/playwm/", "/play/").replace("playwm", "play")
    if preferred_ratio and "aweme/v1/play" in clean:
        parsed = urlparse(clean)
        query = parse_qs(parsed.query, keep_blank_values=True)
        query["ratio"] = [preferred_ratio]
        query.setdefault("line", ["0"])
        clean = urlunparse(parsed._replace(query=urlencode(query, doseq=True)))
    return clean


def _extract_json_after_marker(html: str, marker: str) -> dict[str, Any] | None:
    """Safely decode JSON object appearing after a JavaScript assignment marker."""
    idx = html.find(marker)
    if idx < 0:
        return None
    brace_start = html.find("{", idx + len(marker))
    if brace_start < 0:
        return None
    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(html, brace_start)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def _find_aweme_item(router_data: dict[str, Any]) -> dict[str, Any] | None:
    """Locate the primary aweme item dict inside window._ROUTER_DATA."""
    loader = router_data.get("loaderData")
    if not isinstance(loader, dict):
        return None

    for key, value in loader.items():
        if not isinstance(value, dict):
            continue
        video_res = value.get("videoInfoRes")
        if isinstance(video_res, dict):
            item_list = video_res.get("item_list")
            if isinstance(item_list, list) and item_list:
                return item_list[0]
        if isinstance(value.get("aweme_detail"), dict):
            return value["aweme_detail"]
        if isinstance(value.get("item_list"), list) and value["item_list"]:
            return value["item_list"][0]

    # Deep recursive fallback for unexpected page keys
    def _walk(node: Any) -> dict[str, Any] | None:
        if isinstance(node, dict):
            if "item_list" in node and isinstance(node["item_list"], list) and node["item_list"]:
                first = node["item_list"][0]
                if isinstance(first, dict) and ("video" in first or "images" in first):
                    return first
            if "aweme_detail" in node and isinstance(node["aweme_detail"], dict):
                return node["aweme_detail"]
            for v in node.values():
                found = _walk(v)
                if found:
                    return found
        elif isinstance(node, list):
            for entry in node:
                found = _walk(entry)
                if found:
                    return found
        return None

    return _walk(loader)


def _pick_best_image_url(url_list: list[str]) -> tuple[str, list[str]]:
    """Prefer original JPEG/PNG over WEBP in Douyin image url_list."""
    valid = [u for u in url_list if isinstance(u, str) and u.startswith("http")]
    if not valid:
        return "", []
    non_webp = [u for u in valid if ".webp" not in u.lower() and "~tplv-dy-resize" not in u.lower()]
    ordered = non_webp + [u for u in valid if u not in non_webp]
    return ordered[0], ordered[1:]


def _infer_dimensions_from_gear(gear_name: str, fallback_w: int, fallback_h: int) -> tuple[int, int]:
    """Infer dimensions if missing on a bit_rate entry using gear_name and aspect ratio."""
    if fallback_w > 0 and fallback_h > 0:
        return fallback_w, fallback_h
    gear = (gear_name or "").lower()
    for edge in (2160, 1440, 1080, 720, 540):
        if str(edge) in gear:
            return edge, int(edge * 16 / 9)
    return 0, 0


def parse_aweme_item(
    item: dict[str, Any],
    aweme_id: str = "",
    prefer_h264: bool = False,
) -> MediaItem:
    """Convert raw Douyin aweme JSON dict into MediaItem with sorted highest-quality streams."""
    resolved_id = str(item.get("aweme_id") or aweme_id or "")
    author = item.get("author") or {}
    stats = item.get("statistics") or {}
    music = item.get("music") or {}
    video = item.get("video") or {}

    desc = (item.get("desc") or "").strip() or f"抖音作品_{resolved_id}"
    author_name = (author.get("nickname") or "未知作者").strip()
    author_id = str(author.get("unique_id") or author.get("short_id") or "")

    avatar_urls = (author.get("avatar_larger") or author.get("avatar_thumb") or {}).get("url_list") or []
    author_avatar = avatar_urls[0] if avatar_urls else ""

    # Cover: prefer origin_cover > cover > dynamic_cover
    cover_url = ""
    for cover_key in ("origin_cover", "cover", "dynamic_cover"):
        cover_obj = video.get(cover_key)
        if isinstance(cover_obj, dict) and cover_obj.get("url_list"):
            cover_url, _ = _pick_best_image_url(cover_obj["url_list"])
            if cover_url:
                break

    # Music
    music_play = music.get("play_url") or {}
    music_urls = music_play.get("url_list") or ([music_play.get("uri")] if music_play.get("uri") else [])
    music_url = next((u for u in music_urls if isinstance(u, str) and u.startswith("http")), "")
    music_title = (music.get("title") or "").strip()
    music_author = (music.get("author") or "").strip()

    # Detect images / slides (图集)
    raw_images = item.get("images") or []
    parsed_images: list[ImageItem] = []
    if isinstance(raw_images, list) and raw_images:
        for idx, img in enumerate(raw_images, start=1):
            if not isinstance(img, dict):
                continue
            url_list = img.get("url_list") or img.get("download_url_list") or []
            best_url, backups = _pick_best_image_url(url_list)
            if not best_url:
                continue
            live_video_url = ""
            live_video = img.get("video")
            if isinstance(live_video, dict):
                lv_urls = (live_video.get("play_addr") or {}).get("url_list") or []
                if lv_urls:
                    live_video_url = to_watermark_free_url(lv_urls[0])
            parsed_images.append(
                ImageItem(
                    index=idx,
                    url=best_url,
                    backup_urls=backups,
                    width=int(img.get("width") or 0),
                    height=int(img.get("height") or 0),
                    live_video_url=live_video_url,
                )
            )
        if not cover_url and parsed_images:
            cover_url = parsed_images[0].url

    # Extract ALL video streams & rank by highest quality
    streams: list[VideoStream] = []
    seen_keys: set[tuple[str, int, int, int, bool]] = set()

    def _add_stream(
        urls: list[str],
        uri: str,
        width: int,
        height: int,
        bitrate: int,
        fps: int,
        is_h265: bool,
        gear_name: str,
        data_size: int,
        quality_type: int,
    ) -> None:
        clean_urls = [to_watermark_free_url(u) for u in urls if isinstance(u, str) and u.startswith("http")]
        if not clean_urls and uri:
            clean_urls = [f"https://aweme.snssdk.com/aweme/v1/play/?video_id={uri}&ratio=1080p&line=0"]
        if not clean_urls:
            return

        dedup_key = (uri or clean_urls[0], width, height, bitrate, is_h265)
        if dedup_key in seen_keys:
            return
        seen_keys.add(dedup_key)

        streams.append(
            VideoStream(
                url=clean_urls[0],
                backup_urls=clean_urls[1:],
                uri=uri,
                width=width,
                height=height,
                bitrate=bitrate,
                fps=fps,
                codec="HEVC (H.265)" if is_h265 else "H.264",
                is_h265=is_h265,
                gear_name=gear_name,
                data_size=data_size,
                quality_type=quality_type,
                is_watermark_free=True,
            )
        )

    # 1. Inspect every entry in video.bit_rate (contains 4K / 2K / 1080P60 / 1080P / 720P streams)
    base_w = int(video.get("width") or 0)
    base_h = int(video.get("height") or 0)
    for br in video.get("bit_rate") or []:
        if not isinstance(br, dict):
            continue
        play_addr = br.get("play_addr") or {}
        urls = play_addr.get("url_list") or []
        uri = str(play_addr.get("uri") or "")
        w = int(play_addr.get("width") or 0)
        h = int(play_addr.get("height") or 0)
        gear_name = str(br.get("gear_name") or "")
        if not w or not h:
            w, h = _infer_dimensions_from_gear(gear_name, base_w, base_h)
        bitrate = int(br.get("bit_rate") or 0)
        fps = int(br.get("FPS") or br.get("fps") or 0)
        is_h265 = bool(br.get("is_h265") or br.get("is_bytevc1") or "265" in gear_name or "bytevc1" in gear_name)
        data_size = int(play_addr.get("data_size") or 0)
        quality_type = int(br.get("quality_type") or 0)
        _add_stream(urls, uri, w, h, bitrate, fps, is_h265, gear_name, data_size, quality_type)

    # 2. Inspect top-level play_addr_265 / play_addr_h264 / play_addr
    for addr_key, is_h265_flag, label in (
        ("play_addr_265", True, "origin_265"),
        ("play_addr_h264", False, "origin_h264"),
        ("play_addr", False, "origin_play"),
    ):
        addr = video.get(addr_key)
        if not isinstance(addr, dict):
            continue
        urls = addr.get("url_list") or []
        uri = str(addr.get("uri") or "")
        w = int(addr.get("width") or base_w)
        h = int(addr.get("height") or base_h)
        data_size = int(addr.get("data_size") or 0)
        _add_stream(urls, uri, w, h, 0, 0, is_h265_flag, label, data_size, 0)

    # 3. Also provide high-ratio aweme/v1/play direct candidate from primary video URI
    primary_uri = str((video.get("play_addr") or {}).get("uri") or "")
    if primary_uri and not primary_uri.startswith("http"):
        snssdk_1080 = f"https://aweme.snssdk.com/aweme/v1/play/?video_id={primary_uri}&ratio=1080p&line=0"
        if not any(s.url == snssdk_1080 for s in streams):
            _add_stream(
                [snssdk_1080],
                primary_uri,
                base_w or 1080,
                base_h or 1920,
                0,
                0,
                False,
                "snssdk_1080p",
                int((video.get("play_addr") or {}).get("data_size") or 0),
                0,
            )

    # Sort streams: highest pixel area -> highest bitrate -> highest fps -> codec preference -> largest size
    def _rank_key(s: VideoStream) -> tuple[int, int, int, int, int]:
        codec_score = (0 if s.is_h265 else 1) if prefer_h264 else (1 if s.is_h265 else 0)
        return (s.pixel_area, s.bitrate, s.fps, s.data_size, codec_score)

    streams.sort(key=_rank_key, reverse=True)

    media_type = "images" if parsed_images and not streams else ("images" if parsed_images and item.get("aweme_type") == 68 else "video")
    if parsed_images and not streams:
        media_type = "images"

    duration_ms = int(item.get("duration") or video.get("duration") or 0)
    if 0 < duration_ms < 1000:
        # Some responses store seconds instead of ms
        duration_ms *= 1000

    return MediaItem(
        aweme_id=resolved_id,
        media_type=media_type,
        title=desc,
        author_name=author_name,
        author_id=author_id,
        author_avatar=author_avatar,
        cover_url=cover_url,
        duration_ms=duration_ms,
        create_time=int(item.get("create_time") or 0),
        share_url=f"https://www.douyin.com/{'note' if media_type == 'images' else 'video'}/{resolved_id}",
        digg_count=int(stats.get("digg_count") or 0),
        comment_count=int(stats.get("comment_count") or 0),
        collect_count=int(stats.get("collect_count") or 0),
        share_count=int(stats.get("share_count") or 0),
        music_title=music_title,
        music_author=music_author,
        music_url=music_url,
        streams=streams,
        images=parsed_images,
    )


class DouyinParser:
    """Resolves Douyin share links with polite rate-limiting, in-memory cache, and highest-quality selection."""

    _MEMORY_CACHE: dict[tuple[str, bool], tuple[float, MediaItem]] = {}
    _CACHE_TTL_SEC = 600.0

    def __init__(self, cookie: str = "", timeout: int = 15, probe_streams: bool = True) -> None:
        self.cookie = cookie.strip()
        self.timeout = timeout
        self.probe_streams = probe_streams
        self.session = requests.Session()
        self._last_request_ts = 0.0

    def _polite_pace(self, min_gap: float = 0.85, max_gap: float = 1.55) -> None:
        """Apply gentle randomized spacing between upstream requests to avoid burst throttling."""
        now = time.monotonic()
        if self._last_request_ts > 0:
            target_gap = random.uniform(min_gap, max_gap)
            elapsed = now - self._last_request_ts
            if elapsed < target_gap:
                time.sleep(target_gap - elapsed)
        self._last_request_ts = time.monotonic()

    def _mobile_headers(self, referer: str = "") -> dict[str, str]:
        headers = {
            "User-Agent": MOBILE_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Cache-Control": "no-cache",
            "Upgrade-Insecure-Requests": "1",
        }
        if referer:
            headers["Referer"] = referer
        if self.cookie:
            headers["Cookie"] = self.cookie
        return headers

    def resolve_aweme_id(self, raw_input: str) -> tuple[str, str]:
        """Resolve short link or pasted share text into (aweme_id, media_hint)."""
        targets = extract_douyin_targets(raw_input)
        candidate = targets[0] if targets else raw_input.strip()

        aweme_id, hint = extract_aweme_id(candidate)
        if aweme_id:
            return aweme_id, hint

        if not candidate.startswith("http"):
            raise ParseError("未在输入内容中识别到有效的抖音链接或作品 ID。")

        try:
            resp = self.session.get(
                candidate,
                headers=self._mobile_headers(),
                allow_redirects=True,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise ParseError(f"解析短链失败：{exc}") from exc

        final_url = resp.url or candidate
        aweme_id, hint = extract_aweme_id(final_url)
        if aweme_id:
            return aweme_id, hint

        # Check HTML body for embedded aweme_id as fallback
        aweme_id, hint = extract_aweme_id(resp.text[:40000])
        if aweme_id:
            return aweme_id, hint

        raise ParseError("无法从该短链中提取抖音作品 ID，请确认链接有效且作品未被删除或设为私密。")

    def _fetch_mobile_share_item(self, aweme_id: str, hint: str = "video") -> dict[str, Any]:
        """Fetch public iesdouyin share page and parse window._ROUTER_DATA."""
        paths = (
            [f"/share/slides/{aweme_id}/", f"/share/video/{aweme_id}/", f"/share/note/{aweme_id}/"]
            if hint == "images"
            else [f"/share/video/{aweme_id}/", f"/share/slides/{aweme_id}/"]
        )
        last_error = "未能获取到作品元数据"

        for path in paths:
            url = f"https://www.iesdouyin.com{path}"
            try:
                resp = self.session.get(
                    url,
                    headers=self._mobile_headers(),
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except requests.RequestException as exc:
                last_error = f"请求分享页失败：{exc}"
                continue

            html = resp.text or ""
            lower_html = html.lower()
            if any(marker in lower_html for marker in CAPTCHA_MARKERS):
                raise ParseError(
                    "抖音当前触发了安全验证页面。影匣不绕过验证码，请稍后重试，或在设置中填入您自己的浏览器 Cookie 后再试。"
                )

            router_data = _extract_json_after_marker(html, "window._ROUTER_DATA")
            if router_data:
                item = _find_aweme_item(router_data)
                if item:
                    return item
            last_error = "页面未返回公开作品数据（作品可能已删除、设为私密或仅限粉丝可见）"

        raise ParseError(last_error)

    def _fetch_web_detail_with_cookie(self, aweme_id: str) -> dict[str, Any] | None:
        """Optional desktop detail API when user explicitly provides their own Cookie."""
        if not self.cookie:
            return None
        url = f"https://www.douyin.com/aweme/v1/web/aweme/detail/?aweme_id={aweme_id}&device_platform=webapp&aid=6383"
        headers = {
            "User-Agent": DESKTOP_UA,
            "Referer": f"https://www.douyin.com/video/{aweme_id}",
            "Accept": "application/json, text/plain, */*",
            "Cookie": self.cookie,
        }
        try:
            resp = self.session.get(url, headers=headers, timeout=self.timeout)
            if resp.ok and resp.text.startswith("{"):
                payload = resp.json()
                detail = payload.get("aweme_detail")
                if isinstance(detail, dict) and (detail.get("video") or detail.get("images")):
                    return detail
        except Exception:
            return None
        return None

    def _probe_top_streams(self, streams: list[VideoStream]) -> None:
        """Minimal Range probe ONLY on the single best stream when size or redirect needs resolving."""
        if not streams:
            return
        top = streams[0]
        needs_probe = (top.data_size <= 0) or ("aweme/v1/play" in top.url)
        if not needs_probe:
            return
        probe_headers = {
            "User-Agent": MOBILE_UA,
            "Referer": "https://www.douyin.com/",
            "Range": "bytes=0-0",
        }
        try:
            resp = self.session.get(
                top.url,
                headers=probe_headers,
                allow_redirects=True,
                stream=True,
                timeout=min(self.timeout, 8),
            )
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if resp.status_code in (200, 206) and ("video" in ctype or "octet-stream" in ctype):
                if resp.url:
                    top.url = resp.url
                content_range = resp.headers.get("Content-Range", "")
                if "/" in content_range:
                    total_str = content_range.rsplit("/", 1)[-1]
                    if total_str.isdigit():
                        top.data_size = int(total_str)
                elif resp.headers.get("Content-Length", "").isdigit():
                    cl = int(resp.headers["Content-Length"])
                    if cl > top.data_size:
                        top.data_size = cl
            resp.close()
        except requests.RequestException:
            return

    def parse(self, raw_input: str, prefer_h264: bool = False) -> MediaItem:
        """Parse a single Douyin share link or text into a full MediaItem."""
        aweme_id, hint = self.resolve_aweme_id(raw_input)

        cache_key = (aweme_id, prefer_h264)
        cached = self._MEMORY_CACHE.get(cache_key)
        if cached and (time.monotonic() - cached[0] < self._CACHE_TTL_SEC):
            return cached[1]

        self._polite_pace()
        item = self._fetch_web_detail_with_cookie(aweme_id)
        if not item:
            item = self._fetch_mobile_share_item(aweme_id, hint=hint)

        media = parse_aweme_item(item, aweme_id=aweme_id, prefer_h264=prefer_h264)
        if self.probe_streams and media.streams:
            self._probe_top_streams(media.streams)

        self._MEMORY_CACHE[cache_key] = (time.monotonic(), media)
        return media

    def parse_batch(self, text: str, prefer_h264: bool = False) -> tuple[list[MediaItem], list[tuple[str, str]]]:
        """Parse multiple links from pasted text; returns (successes, [(target, error), ...])."""
        targets = extract_douyin_targets(text)
        if not targets:
            raise ParseError("未检测到有效的抖音链接，请粘贴抖音分享口令或作品链接。")

        items: list[MediaItem] = []
        errors: list[tuple[str, str]] = []
        seen_ids: set[str] = set()

        for target in targets:
            try:
                media = self.parse(target, prefer_h264=prefer_h264)
                if media.aweme_id not in seen_ids:
                    seen_ids.add(media.aweme_id)
                    items.append(media)
            except Exception as exc:
                errors.append((target, str(exc)))

        return items, errors
