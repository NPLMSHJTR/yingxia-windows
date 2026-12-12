"""Unit tests for YingXia highest-quality Douyin parser, downloader, and local Web API."""

from __future__ import annotations

import json
from urllib.request import urlopen

from yingxia.core.downloader import sanitize_filename
from yingxia.core.parser import (
    _extract_json_after_marker,
    _find_aweme_item,
    extract_aweme_id,
    extract_douyin_targets,
    parse_aweme_item,
    to_watermark_free_url,
)
from yingxia.web_server import YingXiaWebServer, _is_allowed_media_url


def test_extract_douyin_targets_batch_and_dedup() -> None:
    text = """
    4.89 复制打开抖音，看看【测试作品】 https://v.douyin.com/iRNBho6/ 复制此链接
    https://www.douyin.com/video/7345678901234567890
    重复链接 https://v.douyin.com/iRNBho6/
    """
    targets = extract_douyin_targets(text)
    assert targets == [
        "https://v.douyin.com/iRNBho6/",
        "https://www.douyin.com/video/7345678901234567890",
    ]


def test_extract_aweme_id_variants() -> None:
    assert extract_aweme_id("https://www.douyin.com/video/7345678901234567890") == ("7345678901234567890", "video")
    assert extract_aweme_id("https://www.douyin.com/note/7345678901234567891") == ("7345678901234567891", "images")
    assert extract_aweme_id("https://www.douyin.com/user/MS4wLjAB?modal_id=7345678901234567892") == (
        "7345678901234567892",
        "video",
    )


def test_watermark_free_url_conversion() -> None:
    wm = "https://aweme.snssdk.com/aweme/v1/playwm/?video_id=v0200abc&ratio=720p&line=0"
    clean = to_watermark_free_url(wm, preferred_ratio="1080p")
    assert "/playwm/" not in clean
    assert "/play/" in clean
    assert "ratio=1080p" in clean


def test_highest_quality_stream_ranking() -> None:
    sample = {
        "aweme_id": "7345678901234567890",
        "desc": "4K 航拍风景原画测试",
        "author": {"nickname": "风光摄影师"},
        "statistics": {"digg_count": 12345},
        "video": {
            "width": 1080,
            "height": 1920,
            "duration": 15400,
            "bit_rate": [
                {
                    "gear_name": "lower_720_0",
                    "bit_rate": 2_000_000,
                    "FPS": 30,
                    "is_h265": 0,
                    "play_addr": {
                        "uri": "uri_720",
                        "width": 720,
                        "height": 1280,
                        "data_size": 5_000_000,
                        "url_list": ["https://v26-web.douyinvod.com/playwm/720.mp4"],
                    },
                },
                {
                    "gear_name": "normal_1080_0",
                    "bit_rate": 6_500_000,
                    "FPS": 60,
                    "is_h265": 0,
                    "play_addr": {
                        "uri": "uri_1080_60",
                        "width": 1080,
                        "height": 1920,
                        "data_size": 18_000_000,
                        "url_list": ["https://v26-web.douyinvod.com/playwm/1080_60.mp4"],
                    },
                },
                {
                    "gear_name": "adapt_2160_1",
                    "bit_rate": 20_000_000,
                    "FPS": 60,
                    "is_h265": 1,
                    "play_addr": {
                        "uri": "uri_4k",
                        "width": 2160,
                        "height": 3840,
                        "data_size": 65_000_000,
                        "url_list": ["https://v26-web.douyinvod.com/playwm/4k.mp4"],
                    },
                },
            ],
        },
    }

    media = parse_aweme_item(sample)
    assert media.media_type == "video"
    assert media.best_stream is not None
    assert media.best_stream.width == 2160
    assert media.best_stream.height == 3840
    assert media.best_stream.tier_label == "4K 超清原画"
    assert "/playwm/" not in media.best_stream.url
    assert len(media.streams) >= 3
    assert media.streams[1].width == 1080


def test_images_slideshow_prefers_non_webp() -> None:
    sample = {
        "aweme_id": "7345678901234567899",
        "aweme_type": 68,
        "desc": "高清图集测试",
        "author": {"nickname": "图集作者"},
        "images": [
            {
                "width": 1440,
                "height": 1920,
                "url_list": [
                    "https://p3-sign.douyinpic.com/a.webp",
                    "https://p3-sign.douyinpic.com/a.jpeg",
                ],
            }
        ],
    }
    media = parse_aweme_item(sample)
    assert media.media_type == "images"
    assert len(media.images) == 1
    assert media.images[0].url.endswith(".jpeg")


def test_router_data_balanced_json_extraction() -> None:
    html = '<script>window._ROUTER_DATA = {"loaderData":{"video_(id)/page":{"videoInfoRes":{"item_list":[{"aweme_id":"123","desc":"hi {world}"}]}}}};</script>'
    data = _extract_json_after_marker(html, "window._ROUTER_DATA")
    assert data is not None
    item = _find_aweme_item(data)
    assert item is not None
    assert item["desc"] == "hi {world}"


def test_sanitize_filename_windows_safe() -> None:
    assert sanitize_filename('测试:视频/名称*?"<>|') == "测试 视频 名称"
    assert sanitize_filename("CON") == "_CON"


def test_web_server_health_and_ssrf_guard() -> None:
    assert _is_allowed_media_url("https://v26-web.douyinvod.com/test.mp4")
    assert not _is_allowed_media_url("http://127.0.0.1:8080/secret")
    assert not _is_allowed_media_url("https://example.com/evil.mp4")

    srv = YingXiaWebServer(host="127.0.0.1", port=0)
    srv.start()
    try:
        with urlopen(f"http://127.0.0.1:{srv.port}/api/health", timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["ok"] is True
        with urlopen(f"http://127.0.0.1:{srv.port}/app.html", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            assert "影匣网页版" in html
    finally:
        srv.stop()
