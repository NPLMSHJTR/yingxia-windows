"""Main entry point for YingXia Windows Desktop and Local Web Mode."""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser

from .core.parser import extract_douyin_targets, parse_aweme_item
from .version import __app_name__, __version__
from .web_server import YingXiaWebServer


def run_self_test() -> int:
    """Headless smoke test executed in CI after building the Windows .exe."""
    targets = extract_douyin_targets("看看作品 https://v.douyin.com/iRNBho6/ 以及 https://www.douyin.com/video/7345678901234567890")
    assert len(targets) == 2, f"Expected 2 targets, got {targets}"

    sample_item = {
        "aweme_id": "7345678901234567890",
        "desc": "测试 4K 超清原画作品",
        "author": {"nickname": "测试作者"},
        "video": {
            "width": 2160,
            "height": 3840,
            "bit_rate": [
                {
                    "gear_name": "normal_1080_0",
                    "bit_rate": 4_500_000,
                    "FPS": 30,
                    "is_h265": 0,
                    "play_addr": {
                        "uri": "v0200fg100001080",
                        "width": 1080,
                        "height": 1920,
                        "data_size": 12_000_000,
                        "url_list": ["https://aweme.snssdk.com/aweme/v1/playwm/?video_id=v0200fg100001080"],
                    },
                },
                {
                    "gear_name": "adapt_2160_1",
                    "bit_rate": 18_000_000,
                    "FPS": 60,
                    "is_h265": 1,
                    "play_addr": {
                        "uri": "v0200fg100004k",
                        "width": 2160,
                        "height": 3840,
                        "data_size": 52_000_000,
                        "url_list": ["https://aweme.snssdk.com/aweme/v1/playwm/?video_id=v0200fg100004k"],
                    },
                },
            ],
        },
    }
    media = parse_aweme_item(sample_item)
    assert media.best_stream is not None
    assert media.best_stream.width == 2160
    assert "/playwm/" not in media.best_stream.url

    srv = YingXiaWebServer(host="127.0.0.1", port=0)
    url = srv.start()
    assert url.startswith("http://127.0.0.1:")
    srv.stop()

    if sys.stdout:
        print(f"[OK] {__app_name__} v{__version__} self-test passed.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="yingxia", description=f"{__app_name__} v{__version__}")
    parser.add_argument("--web", action="store_true", help="以本地网页版模式运行并打开浏览器")
    parser.add_argument("--host", default="127.0.0.1", help="网页版监听地址（默认 127.0.0.1，局域网共享可填 0.0.0.0）")
    parser.add_argument("--port", type=int, default=18920, help="网页版端口（默认 18920）")
    parser.add_argument("--no-browser", action="store_true", help="启动网页版时不自动打开浏览器")
    parser.add_argument("--self-test", action="store_true", help="运行无界面自检（用于自动化测试）")
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()

    if args.web:
        srv = YingXiaWebServer(host=args.host, port=args.port)
        url = srv.start()
        print(f"[{__app_name__}] 本地网页版已启动：{url}")
        print("按 Ctrl+C 停止服务（退出零残留）")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            srv.stop()
            return 0

    from .ui.main_window import run_desktop_app

    return run_desktop_app()


if __name__ == "__main__":
    sys.exit(main())
