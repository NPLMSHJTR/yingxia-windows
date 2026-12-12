"""PySide6 Windows Desktop Main Window for YingXia (影匣)."""

from __future__ import annotations

import os
import sys
import threading
import webbrowser
from pathlib import Path

import requests
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import QUrl

from ..core.downloader import (
    DownloadError,
    DownloadManager,
    DownloadProgress,
    sanitize_filename,
    unique_target_path,
)
from ..core.models import MediaItem, format_duration, format_size
from ..core.parser import MOBILE_UA, DouyinParser, extract_douyin_targets
from ..version import __app_name__, __homepage__, __version__
from ..web_server import YingXiaWebServer
from .styles import OBSIDIAN_QSS


def resolve_icon_path() -> Path | None:
    """Find bundled icon.ico or icon.png."""
    bases = []
    if getattr(sys, "_MEIPASS", None):
        bases.append(Path(sys._MEIPASS))
    bases.append(Path(__file__).resolve().parent.parent.parent)
    for base in bases:
        for rel in ("assets/icon.ico", "assets/icon.png"):
            p = base / rel
            if p.is_file():
                return p
    return None


class ParseWorker(QObject):
    finished = Signal(list, list)
    failed = Signal(str)

    def __init__(self, text: str, cookie: str, prefer_h264: bool) -> None:
        super().__init__()
        self.text = text
        self.cookie = cookie
        self.prefer_h264 = prefer_h264

    def run(self) -> None:
        try:
            parser = DouyinParser(cookie=self.cookie, probe_streams=True)
            items, errors = parser.parse_batch(self.text, prefer_h264=self.prefer_h264)
            self.finished.emit(items, errors)
        except Exception as exc:
            self.failed.emit(str(exc))


class ThumbnailWorker(QObject):
    loaded = Signal(bytes)

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url

    def run(self) -> None:
        if not self.url:
            return
        try:
            resp = requests.get(
                self.url,
                headers={"User-Agent": MOBILE_UA, "Referer": "https://www.douyin.com/"},
                timeout=10,
            )
            if resp.ok and resp.content:
                self.loaded.emit(resp.content)
        except Exception:
            pass


class DownloadWorker(QObject):
    progress = Signal(float, str)
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, tasks: list[tuple[list[str], Path, bool]]) -> None:
        super().__init__()
        self.tasks = tasks
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        manager = DownloadManager()
        total_files = len(self.tasks)
        last_output: Path | None = None
        try:
            for idx, (urls, out_path, expect_media) in enumerate(self.tasks, start=1):
                if self.cancel_event.is_set():
                    raise DownloadError("已取消下载")

                def _on_progress(p: DownloadProgress, current_idx: int = idx) -> None:
                    overall = ((current_idx - 1) + (p.percent / 100.0)) / max(total_files, 1) * 100.0
                    speed_mb = p.speed_bps / (1024 * 1024)
                    if total_files > 1:
                        detail = f"第 {current_idx}/{total_files} 个 · {overall:.0f}% · {speed_mb:.2f} MB/s"
                    else:
                        detail = f"{format_size(p.downloaded_bytes)} / {format_size(p.total_bytes)} · {speed_mb:.2f} MB/s"
                    self.progress.emit(overall, detail)

                last_output = manager.download_file(
                    urls=urls,
                    output_path=out_path,
                    progress_cb=_on_progress,
                    cancel_event=self.cancel_event,
                    expect_media=expect_media,
                )

            target_dir = str(last_output.parent) if last_output else ""
            self.completed.emit(str(last_output) if total_files == 1 and last_output else target_dir)
        except Exception as exc:
            self.failed.emit(str(exc))


class DownloadRowWidget(QFrame):
    def __init__(self, title: str, tasks: list[tuple[list[str], Path, bool]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("QueueCard")
        self.output_target = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        top = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("font-weight: 600; color: #F5F7FF;")
        self.status_label = QLabel("准备下载...")
        self.status_label.setObjectName("MetaText")

        self.action_btn = QPushButton("取消")
        self.action_btn.setObjectName("GhostBtn")
        self.action_btn.setFixedHeight(28)

        top.addWidget(self.title_label, 1)
        top.addWidget(self.status_label)
        top.addWidget(self.action_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        layout.addLayout(top)
        layout.addWidget(self.progress_bar)

        self._thread = QThread(self)
        self._worker = DownloadWorker(tasks)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.completed.connect(self._on_completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.completed.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self.action_btn.clicked.connect(self._on_action_clicked)
        self._thread.start()

    def _on_progress(self, pct: float, detail: str) -> None:
        self.progress_bar.setValue(int(pct))
        self.status_label.setText(detail)

    def _on_completed(self, target: str) -> None:
        self.output_target = target
        self.progress_bar.setValue(100)
        self.status_label.setText("已完成 ✓")
        self.status_label.setStyleSheet("color: #34D399; font-weight: 600; font-size: 12px;")
        self.action_btn.setText("打开位置")

    def _on_failed(self, err: str) -> None:
        self.status_label.setText(f"失败：{err}")
        self.status_label.setStyleSheet("color: #FB7185; font-size: 12px;")
        self.action_btn.setText("已停止")
        self.action_btn.setEnabled(False)

    def _on_action_clicked(self) -> None:
        if self.output_target:
            p = Path(self.output_target)
            folder = p.parent if p.is_file() else p
            if folder.exists():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        else:
            self._worker.cancel()
            self.action_btn.setEnabled(False)
            self.status_label.setText("正在取消...")


class MediaCardWidget(QFrame):
    download_requested = Signal(str, list)

    def __init__(self, media: MediaItem, save_dir_getter, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.media = media
        self.save_dir_getter = save_dir_getter
        self.setObjectName("MediaCard")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(16)

        # Cover thumbnail
        self.cover_label = QLabel("加载封面...")
        self.cover_label.setFixedSize(116, 154)
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setStyleSheet(
            "background-color: #0A0E19; border: 1px solid #232D48; border-radius: 12px; color: #64748B; font-size: 11px;"
        )
        outer.addWidget(self.cover_label)

        # Details column
        right = QVBoxLayout()
        right.setSpacing(8)

        title_row = QHBoxLayout()
        type_badge = QLabel("图集原图" if media.media_type == "images" else "最高画质无水印")
        type_badge.setObjectName("BestQualityTag")

        title_text = media.title if len(media.title) <= 72 else media.title[:72] + "..."
        title_lbl = QLabel(title_text)
        title_lbl.setObjectName("CardTitle")
        title_lbl.setWordWrap(True)

        title_row.addWidget(type_badge)
        title_row.addWidget(title_lbl, 1)
        right.addLayout(title_row)

        meta_parts = [f"@{media.author_name}"]
        if media.media_type == "images":
            meta_parts.append(f"共 {len(media.images)} 张高清原图")
        else:
            meta_parts.append(f"时长 {format_duration(media.duration_ms)}")
            if media.best_stream:
                meta_parts.append(f"最高 {media.best_stream.tier_label} ({media.best_stream.resolution_text})")
        if media.digg_count:
            meta_parts.append(f"赞 {media.digg_count:,}")
        meta_lbl = QLabel("  ·  ".join(meta_parts))
        meta_lbl.setObjectName("MetaText")
        right.addWidget(meta_lbl)

        # Quality selector for video
        self.quality_combo: QComboBox | None = None
        if media.streams:
            q_row = QHBoxLayout()
            q_label = QLabel("画质档位：")
            q_label.setObjectName("MetaText")
            self.quality_combo = QComboBox()
            for idx, stream in enumerate(media.streams):
                prefix = "★ 最高画质 · " if idx == 0 else ""
                self.quality_combo.addItem(f"{prefix}{stream.display_label}", idx)
            q_row.addWidget(q_label)
            q_row.addWidget(self.quality_combo, 1)
            right.addLayout(q_row)

        # Action buttons row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        if media.media_type == "images" and media.images:
            dl_main = QPushButton(f"一键下载全部图集 ({len(media.images)} 张)")
            dl_main.setObjectName("PrimaryBtn")
            dl_main.clicked.connect(self._download_all_images)
            btn_row.addWidget(dl_main)
        elif media.streams:
            dl_main = QPushButton("下载所选最高画质 (.mp4)")
            dl_main.setObjectName("PrimaryBtn")
            dl_main.clicked.connect(self._download_selected_video)
            btn_row.addWidget(dl_main)

        if media.cover_url:
            dl_cover = QPushButton("下载原图封面")
            dl_cover.clicked.connect(self._download_cover)
            btn_row.addWidget(dl_cover)

        if media.music_url:
            dl_audio = QPushButton("提取音频")
            dl_audio.clicked.connect(self._download_audio)
            btn_row.addWidget(dl_audio)

        copy_btn = QPushButton("复制直链")
        copy_btn.setObjectName("GhostBtn")
        copy_btn.clicked.connect(self._copy_direct_link)
        btn_row.addWidget(copy_btn)
        btn_row.addStretch(1)

        right.addLayout(btn_row)
        outer.addLayout(right, 1)

        # Async cover loading
        if media.cover_url:
            self._thumb_thread = QThread(self)
            self._thumb_worker = ThumbnailWorker(media.cover_url)
            self._thumb_worker.moveToThread(self._thumb_thread)
            self._thumb_thread.started.connect(self._thumb_worker.run)
            self._thumb_worker.loaded.connect(self._set_thumbnail)
            self._thumb_worker.loaded.connect(self._thumb_thread.quit)
            self._thumb_thread.start()

    def _set_thumbnail(self, data: bytes) -> None:
        pix = QPixmap()
        if pix.loadFromData(data):
            scaled = pix.scaled(
                self.cover_label.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.cover_label.setPixmap(scaled)

    def _base_stem(self) -> str:
        author = sanitize_filename(self.media.author_name, max_length=20)
        title = sanitize_filename(self.media.title, max_length=48)
        return f"[{author}] {title}"

    def _download_selected_video(self) -> None:
        if not self.media.streams:
            return
        idx = self.quality_combo.currentData() if self.quality_combo else 0
        stream = self.media.streams[idx]
        save_dir = Path(self.save_dir_getter())
        out_path = unique_target_path(save_dir, f"{self._base_stem()} [{stream.tier_label}]", ".mp4")
        urls = [stream.url, *stream.backup_urls]
        self.download_requested.emit(f"视频 · {self.media.title[:36]}", [(urls, out_path, True)])

    def _download_all_images(self) -> None:
        save_dir = Path(self.save_dir_getter()) / sanitize_filename(self._base_stem(), max_length=60)
        tasks = []
        for img in self.media.images:
            ext = ".png" if ".png" in img.url.lower() else ".jpg"
            out_path = unique_target_path(save_dir, f"img_{img.index:02d}", ext)
            tasks.append(([img.url, *img.backup_urls], out_path, True))
        self.download_requested.emit(f"图集 ({len(tasks)}张) · {self.media.title[:30]}", tasks)

    def _download_cover(self) -> None:
        save_dir = Path(self.save_dir_getter())
        out_path = unique_target_path(save_dir, f"{self._base_stem()}_封面", ".jpg")
        self.download_requested.emit(f"封面 · {self.media.title[:36]}", [([self.media.cover_url], out_path, True)])

    def _download_audio(self) -> None:
        save_dir = Path(self.save_dir_getter())
        out_path = unique_target_path(save_dir, f"{self._base_stem()}_音频", ".mp3")
        self.download_requested.emit(f"音频 · {self.media.title[:36]}", [([self.media.music_url], out_path, True)])

    def _copy_direct_link(self) -> None:
        link = ""
        if self.media.streams:
            idx = self.quality_combo.currentData() if self.quality_combo else 0
            link = self.media.streams[idx].url
        elif self.media.images:
            link = self.media.images[0].url
        if link:
            QApplication.clipboard().setText(link)
            QMessageBox.information(self, "已复制", "已将最高画质无水印直链复制到剪贴板。")


class SettingsDialog(QDialog):
    def __init__(self, save_dir: str, prefer_h264: bool, cookie: str, web_port: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("影匣设置 · 零残留绿色模式")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(12)

        dir_row = QHBoxLayout()
        self.dir_edit = QLineEdit(save_dir)
        browse_btn = QPushButton("选择目录")
        browse_btn.clicked.connect(self._browse_dir)
        dir_row.addWidget(self.dir_edit, 1)
        dir_row.addWidget(browse_btn)
        form.addRow("默认下载目录：", dir_row)

        self.h264_check = QCheckBox("优先兼容 H.264 编码（取消勾选则优先 4K/HEVC 极致原画）")
        self.h264_check.setChecked(prefer_h264)
        form.addRow("画质编码策略：", self.h264_check)

        self.port_spin = QSpinBox()
        self.port_spin.setRange(1024, 65535)
        self.port_spin.setValue(web_port)
        form.addRow("本地网页版端口：", self.port_spin)

        self.cookie_edit = QPlainTextEdit(cookie)
        self.cookie_edit.setPlaceholderText("可选：粘贴您自己浏览器的抖音 Cookie（仅存在内存中，关闭程序即清空，绝不写入硬盘）")
        self.cookie_edit.setMaximumHeight(90)
        form.addRow("内存 Cookie（可选）：", self.cookie_edit)

        layout.addLayout(form)

        tip = QLabel("安全承诺：影匣采用零残留绿色设计，不写注册表、不在 AppData 生成缓存文件，关闭程序后内存数据自动销毁。")
        tip.setObjectName("MetaText")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("GhostBtn")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存生效")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self.accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _browse_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "选择视频保存目录", self.dir_edit.text())
        if chosen:
            self.dir_edit.setText(chosen)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} v{__version__} — 抖音最高画质无水印下载")
        self.resize(1040, 760)
        self.setMinimumSize(860, 620)

        icon_path = resolve_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(str(icon_path)))

        self.save_dir = str(Path.home() / "Downloads" / "YingXia")
        self.prefer_h264 = False
        self.cookie = ""
        self.web_port = 18920
        self.web_server: YingXiaWebServer | None = None
        self._last_clipboard = ""
        self._parse_thread: QThread | None = None

        self._build_ui()

        self._clip_timer = QTimer(self)
        self._clip_timer.setInterval(1200)
        self._clip_timer.timeout.connect(self._poll_clipboard)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(14)

        # Header Bar
        header = QFrame()
        header.setObjectName("HeaderBar")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(18, 12, 18, 12)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(2)
        title_line = QHBoxLayout()
        brand_title = QLabel("影匣 YingXia")
        brand_title.setObjectName("BrandTitle")
        ver_pill = QLabel(f"v{__version__}")
        ver_pill.setObjectName("BadgePill")
        clean_pill = QLabel("零残留绿色版")
        clean_pill.setObjectName("ZeroResiduePill")
        title_line.addWidget(brand_title)
        title_line.addWidget(ver_pill)
        title_line.addWidget(clean_pill)
        title_line.addStretch(1)

        brand_sub = QLabel("抖音最高画质原画 4K / 2K / 1080P60 · 无水印视频 · 图集批量 · 封面音频提取")
        brand_sub.setObjectName("BrandSub")
        brand_col.addLayout(title_line)
        brand_col.addWidget(brand_sub)
        h_layout.addLayout(brand_col, 1)

        self.web_btn = QPushButton("启动网页版")
        self.web_btn.setObjectName("CyanBtn")
        self.web_btn.clicked.connect(self._toggle_web_server)

        self.clip_check = QCheckBox("剪贴板监听")
        self.clip_check.toggled.connect(self._toggle_clipboard_watch)

        settings_btn = QPushButton("设置")
        settings_btn.setObjectName("GhostBtn")
        settings_btn.clicked.connect(self._open_settings)

        h_layout.addWidget(self.clip_check)
        h_layout.addWidget(self.web_btn)
        h_layout.addWidget(settings_btn)
        root.addWidget(header)

        # Input Card
        input_card = QFrame()
        input_card.setObjectName("InputCard")
        in_layout = QVBoxLayout(input_card)
        in_layout.setContentsMargins(16, 14, 16, 14)
        in_layout.setSpacing(10)

        self.input_box = QPlainTextEdit()
        self.input_box.setPlaceholderText(
            "在此粘贴抖音分享口令、短链或作品链接（支持一次粘贴多条链接批量解析）...\n"
            "例如：4.89 复制打开抖音，看看【xxx的作品】 https://v.douyin.com/xxxxx/"
        )
        self.input_box.setFixedHeight(86)
        in_layout.addWidget(self.input_box)

        ctrl_row = QHBoxLayout()
        self.status_hint = QLabel(f"保存目录：{self.save_dir}")
        self.status_hint.setObjectName("MetaText")

        paste_btn = QPushButton("从剪贴板粘贴并解析")
        paste_btn.clicked.connect(self._paste_and_parse)

        clear_btn = QPushButton("清空")
        clear_btn.setObjectName("GhostBtn")
        clear_btn.clicked.connect(self._clear_all)

        self.parse_btn = QPushButton("解析最高画质")
        self.parse_btn.setObjectName("PrimaryBtn")
        self.parse_btn.clicked.connect(self._start_parse)

        ctrl_row.addWidget(self.status_hint, 1)
        ctrl_row.addWidget(clear_btn)
        ctrl_row.addWidget(paste_btn)
        ctrl_row.addWidget(self.parse_btn)
        in_layout.addLayout(ctrl_row)
        root.addWidget(input_card)

        # Parsed Media Results Scroll Area
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(0, 0, 4, 0)
        self.results_layout.setSpacing(12)

        self.empty_card = QFrame()
        self.empty_card.setObjectName("EmptyStateCard")
        empty_l = QVBoxLayout(self.empty_card)
        empty_l.setContentsMargins(30, 38, 30, 38)
        empty_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_title = QLabel("粘贴抖音链接，自动优选最高画质原画流")
        empty_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #E2E8F8;")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_desc = QLabel("自动比对全部分辨率、HEVC/H.264 码率与帧率，一键下载无水印原画视频、高清图集、原图封面与音频。")
        empty_desc.setObjectName("MetaText")
        empty_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_l.addWidget(empty_title)
        empty_l.addWidget(empty_desc)

        self.results_layout.addWidget(self.empty_card)
        self.results_layout.addStretch(1)
        self.results_scroll.setWidget(self.results_container)
        root.addWidget(self.results_scroll, 3)

        # Download Queue Area
        queue_header = QHBoxLayout()
        q_title = QLabel("下载队列")
        q_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #E7ECF8;")
        open_dir_btn = QPushButton("打开下载目录")
        open_dir_btn.setObjectName("GhostBtn")
        open_dir_btn.setFixedHeight(28)
        open_dir_btn.clicked.connect(self._open_download_dir)
        queue_header.addWidget(q_title)
        queue_header.addStretch(1)
        queue_header.addWidget(open_dir_btn)
        root.addLayout(queue_header)

        self.queue_scroll = QScrollArea()
        self.queue_scroll.setWidgetResizable(True)
        self.queue_scroll.setMaximumHeight(175)
        self.queue_container = QWidget()
        self.queue_layout = QVBoxLayout(self.queue_container)
        self.queue_layout.setContentsMargins(0, 0, 4, 0)
        self.queue_layout.setSpacing(8)
        self.queue_layout.addStretch(1)
        self.queue_scroll.setWidget(self.queue_container)
        root.addWidget(self.queue_scroll, 1)

    def _toggle_web_server(self) -> None:
        if self.web_server and self.web_server.is_running:
            self.web_server.stop()
            self.web_btn.setText("启动网页版")
            self.web_btn.setObjectName("CyanBtn")
            self.web_btn.style().unpolish(self.web_btn)
            self.web_btn.style().polish(self.web_btn)
            self.status_hint.setText(f"本地网页版已停止 · 保存目录：{self.save_dir}")
            return

        try:
            self.web_server = YingXiaWebServer(host="127.0.0.1", port=self.web_port, cookie=self.cookie)
            url = self.web_server.start()
            self.web_btn.setText(f"网页版运行中 :{self.web_server.port}")
            self.web_btn.setObjectName("WebActiveBtn")
            self.web_btn.style().unpolish(self.web_btn)
            self.web_btn.style().polish(self.web_btn)
            self.status_hint.setText(f"本地网页版已就绪：{url}")
            webbrowser.open(url)
        except Exception as exc:
            QMessageBox.warning(self, "启动失败", f"无法启动本地网页版服务：{exc}")

    def _toggle_clipboard_watch(self, enabled: bool) -> None:
        if enabled:
            self._last_clipboard = QApplication.clipboard().text()
            self._clip_timer.start()
            self.status_hint.setText("已开启剪贴板自动监听，复制抖音链接将自动解析...")
        else:
            self._clip_timer.stop()
            self.status_hint.setText(f"保存目录：{self.save_dir}")

    def _poll_clipboard(self) -> None:
        text = QApplication.clipboard().text()
        if not text or text == self._last_clipboard:
            return
        self._last_clipboard = text
        if extract_douyin_targets(text):
            self.input_box.setPlainText(text)
            self._start_parse()

    def _paste_and_parse(self) -> None:
        text = QApplication.clipboard().text()
        if text.strip():
            self.input_box.setPlainText(text)
            self._start_parse()
        else:
            QMessageBox.information(self, "提示", "剪贴板为空，请先复制抖音分享链接。")

    def _clear_all(self) -> None:
        self.input_box.clear()
        self._clear_results()

    def _clear_results(self) -> None:
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            widget = item.widget()
            if widget and widget is not self.empty_card:
                widget.deleteLater()
        self.empty_card.show()
        if self.results_layout.indexOf(self.empty_card) == -1:
            self.results_layout.insertWidget(0, self.empty_card)

    def _start_parse(self) -> None:
        text = self.input_box.toPlainText().strip()
        if not text:
            QMessageBox.information(self, "提示", "请先粘贴抖音分享链接或口令。")
            return

        self.parse_btn.setEnabled(False)
        self.parse_btn.setText("正在优选最高画质...")
        self.status_hint.setText("正在连接抖音节点并比对全分辨率画质流...")

        self._parse_thread = QThread(self)
        self._parse_worker = ParseWorker(text, cookie=self.cookie, prefer_h264=self.prefer_h264)
        self._parse_worker.moveToThread(self._parse_thread)
        self._parse_thread.started.connect(self._parse_worker.run)
        self._parse_worker.finished.connect(self._on_parse_finished)
        self._parse_worker.failed.connect(self._on_parse_failed)
        self._parse_worker.finished.connect(self._parse_thread.quit)
        self._parse_worker.failed.connect(self._parse_thread.quit)
        self._parse_thread.start()

    def _on_parse_finished(self, items: list[MediaItem], errors: list[tuple[str, str]]) -> None:
        self.parse_btn.setEnabled(True)
        self.parse_btn.setText("解析最高画质")

        if items:
            self.empty_card.hide()
            for media in items:
                card = MediaCardWidget(media, lambda: self.save_dir, self)
                card.download_requested.connect(self._enqueue_download)
                self.results_layout.insertWidget(0, card)
            self.status_hint.setText(f"解析成功 {len(items)} 条作品（已自动选中最高画质）")
        if errors:
            err_msg = "\n".join(f"• {t}: {e}" for t, e in errors[:5])
            QMessageBox.warning(self, "部分链接解析提示", err_msg)

    def _on_parse_failed(self, err: str) -> None:
        self.parse_btn.setEnabled(True)
        self.parse_btn.setText("解析最高画质")
        self.status_hint.setText(f"解析失败：{err}")
        QMessageBox.warning(self, "解析失败", err)

    def _enqueue_download(self, title: str, tasks: list) -> None:
        row = DownloadRowWidget(title, tasks, self)
        self.queue_layout.insertWidget(0, row)

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.save_dir, self.prefer_h264, self.cookie, self.web_port, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.save_dir = dlg.dir_edit.text().strip() or self.save_dir
            self.prefer_h264 = dlg.h264_check.isChecked()
            self.cookie = dlg.cookie_edit.toPlainText().strip()
            self.web_port = dlg.port_spin.value()
            if self.web_server:
                self.web_server.cookie = self.cookie
            self.status_hint.setText(f"设置已生效 · 保存目录：{self.save_dir}")

    def _open_download_dir(self) -> None:
        path = Path(self.save_dir)
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.web_server and self.web_server.is_running:
            self.web_server.stop()
        # Clear sensitive in-memory cookie on exit
        self.cookie = ""
        super().closeEvent(event)


def run_desktop_app() -> int:
    """Launch PySide6 Windows Desktop application."""
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setStyleSheet(OBSIDIAN_QSS)

    window = MainWindow()
    window.show()
    return app.exec()
