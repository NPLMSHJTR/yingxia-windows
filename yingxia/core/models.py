"""Data models for Douyin media items and quality streams."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


def format_size(num_bytes: int | None) -> str:
    """Format byte size into human-readable string."""
    if not num_bytes or num_bytes <= 0:
        return "未知大小"
    units = ["B", "KB", "MB", "GB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0 or unit == units[-1]:
            return f"{size:.2f} {unit}" if unit in ("MB", "GB") else f"{size:.0f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def format_duration(ms: int | None) -> str:
    """Format millisecond duration into MM:SS."""
    if not ms or ms <= 0:
        return "00:00"
    total_sec = int(round(ms / 1000))
    minutes, seconds = divmod(total_sec, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def quality_tier_label(width: int, height: int, gear_name: str = "") -> str:
    """Determine crisp quality tier label from resolution and gear name."""
    short_edge = min(width, height) if width and height else 0
    long_edge = max(width, height) if width and height else 0
    gear = (gear_name or "").lower()

    if short_edge >= 2160 or long_edge >= 3840 or "2160" in gear or "4k" in gear:
        return "4K 超清原画"
    if short_edge >= 1440 or long_edge >= 2560 or "1440" in gear or "2k" in gear:
        return "2K 极清原画"
    if short_edge >= 1080 or long_edge >= 1920 or "1080" in gear:
        return "1080P 原画"
    if short_edge >= 720 or long_edge >= 1280 or "720" in gear:
        return "720P 高清"
    if short_edge >= 540 or "540" in gear:
        return "540P 标清"
    if short_edge > 0:
        return f"{short_edge}P"
    return "原画无水印"


@dataclass
class VideoStream:
    """Represents a single downloadable watermark-free video stream quality."""

    url: str
    backup_urls: list[str] = field(default_factory=list)
    uri: str = ""
    width: int = 0
    height: int = 0
    bitrate: int = 0
    fps: int = 0
    codec: str = "H.264"
    is_h265: bool = False
    gear_name: str = ""
    data_size: int = 0
    quality_type: int = 0
    is_watermark_free: bool = True

    @property
    def pixel_area(self) -> int:
        return self.width * self.height

    @property
    def resolution_text(self) -> str:
        if self.width and self.height:
            return f"{self.width}×{self.height}"
        return "原始分辨率"

    @property
    def bitrate_mbps(self) -> str:
        if self.bitrate > 0:
            return f"{self.bitrate / 1_000_000:.2f} Mbps"
        return ""

    @property
    def tier_label(self) -> str:
        return quality_tier_label(self.width, self.height, self.gear_name)

    @property
    def display_label(self) -> str:
        parts = [self.tier_label]
        if self.width and self.height:
            parts.append(self.resolution_text)
        if self.fps and self.fps >= 45:
            parts.append(f"{self.fps}fps")
        parts.append(self.codec)
        if self.bitrate > 0:
            parts.append(self.bitrate_mbps)
        if self.data_size > 0:
            parts.append(format_size(self.data_size))
        return " · ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tier_label"] = self.tier_label
        data["resolution_text"] = self.resolution_text
        data["bitrate_mbps"] = self.bitrate_mbps
        data["size_text"] = format_size(self.data_size)
        data["display_label"] = self.display_label
        return data


@dataclass
class ImageItem:
    """Represents a single high-res image (or live photo) in a Douyin note/slideshow."""

    index: int
    url: str
    backup_urls: list[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    live_video_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MediaItem:
    """Parsed Douyin video or image-note item with all highest-quality streams."""

    aweme_id: str
    media_type: str  # "video" or "images"
    title: str
    author_name: str
    author_id: str = ""
    author_avatar: str = ""
    cover_url: str = ""
    duration_ms: int = 0
    create_time: int = 0
    share_url: str = ""
    digg_count: int = 0
    comment_count: int = 0
    collect_count: int = 0
    share_count: int = 0
    music_title: str = ""
    music_author: str = ""
    music_url: str = ""
    streams: list[VideoStream] = field(default_factory=list)
    images: list[ImageItem] = field(default_factory=list)

    @property
    def best_stream(self) -> VideoStream | None:
        return self.streams[0] if self.streams else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "aweme_id": self.aweme_id,
            "media_type": self.media_type,
            "title": self.title,
            "author_name": self.author_name,
            "author_id": self.author_id,
            "author_avatar": self.author_avatar,
            "cover_url": self.cover_url,
            "duration_ms": self.duration_ms,
            "duration_text": format_duration(self.duration_ms),
            "create_time": self.create_time,
            "share_url": self.share_url,
            "stats": {
                "digg_count": self.digg_count,
                "comment_count": self.comment_count,
                "collect_count": self.collect_count,
                "share_count": self.share_count,
            },
            "music": {
                "title": self.music_title,
                "author": self.music_author,
                "url": self.music_url,
            },
            "best_stream": self.best_stream.to_dict() if self.best_stream else None,
            "streams": [s.to_dict() for s in self.streams],
            "images": [img.to_dict() for img in self.images],
        }
