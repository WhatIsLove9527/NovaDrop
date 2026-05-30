from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QEasingCurve, QPropertyAnimation, QSettings, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QComboBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.bin_finder import find_aria2
from app.dialogs import GITHUB_URL, AboutDialog, CookieHelpDialog, SettingsDialog, WelcomeDialog
from app.downloader import (
    DownloadWorker,
    FormatOption,
    FormatParseWorker,
    VideoInfo,
    VideoInfoWorker,
)
from app.utils import (
    default_download_directory,
    env_status_lines,
    missing_required_tools,
    validate_download_directory,
    validate_url,
)
from app.widgets import LogOutput, SegmentedControl, Toast, TwoLineElidedLabel, light_stylesheet


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.worker: DownloadWorker | FormatParseWorker | VideoInfoWorker | None = None
        self.task_kind: str | None = None
        self.environment_ready = False
        self.settings = QSettings("yt-dlp-gui", "yt-dlp-gui")
        self.active_download_directory: Path | None = None
        self._about_dialog: AboutDialog | None = None
        self._cookie_help_dialog: CookieHelpDialog | None = None
        self._settings_dialog: SettingsDialog | None = None
        self._welcome_dialog: WelcomeDialog | None = None
        self._status_reset_timer = QTimer(self)
        self._status_reset_timer.setSingleShot(True)
        self._status_reset_timer.timeout.connect(lambda: self._set_status("ready"))
        self.network_manager = QNetworkAccessManager(self)
        self.network_manager.finished.connect(self._cover_loaded)

        self.setWindowTitle("NovaDrop")
        self.setMinimumSize(860, 640)
        self.resize(980, 760)
        self.setStyleSheet(light_stylesheet())

        self._build_menu_bar()
        self._build_ui()
        self._apply_startup_defaults()
        self._set_busy(False)

        self._toast = Toast(self.centralWidget())
        self._toast.open_requested.connect(self.open_download_directory)

        QTimer.singleShot(0, self._check_environment_on_startup)
        QTimer.singleShot(120, self._show_welcome_if_needed)

    # ── Layout assembly ────────────────────────────────────────────────────

    def _build_menu_bar(self) -> None:
        file_menu = self.menuBar().addMenu("文件(&F)")
        settings_action = QAction("设置...", self)
        settings_action.triggered.connect(self.show_settings_dialog)
        file_menu.addAction(settings_action)
        file_menu.addSeparator()
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        help_menu = self.menuBar().addMenu("帮助(&H)")
        cookie_help_action = QAction("Cookie 使用说明", self)
        cookie_help_action.triggered.connect(self.show_cookie_help_dialog)
        help_menu.addAction(cookie_help_action)
        help_menu.addSeparator()
        github_action = QAction("查看 GitHub ↗", self)
        if GITHUB_URL:
            github_action.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(GITHUB_URL)))
        else:
            github_action.setEnabled(False)
            github_action.setToolTip("GitHub 仓库稍后开放")
        help_menu.addAction(github_action)
        help_menu.addSeparator()
        about_action = QAction("关于 NovaDrop", self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)

    def _build_ui(self) -> None:
        root = QWidget(self)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(20, 12, 20, 12)
        root_layout.setSpacing(0)

        # Scrollable card area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        cards_widget = QWidget()
        cards_layout = QVBoxLayout(cards_widget)
        cards_layout.setContentsMargins(0, 0, 4, 0)
        cards_layout.setSpacing(8)
        cards_layout.addWidget(self._build_header())
        cards_layout.addWidget(self._build_url_row())
        cards_layout.addWidget(self._build_video_card())
        cards_layout.addWidget(self._build_settings_card())
        cards_layout.addWidget(self._build_advanced_section())
        cards_layout.addStretch(1)

        scroll.setWidget(cards_widget)
        root_layout.addWidget(scroll, 1)

        # Status bar — always visible below scroll
        root_layout.addSpacing(8)
        root_layout.addWidget(self._build_status_bar())

        # Log section — collapsible, below status
        root_layout.addSpacing(4)
        root_layout.addWidget(self._build_log_section())

        self.setCentralWidget(root)

    def _build_header(self) -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(2, 0, 2, 4)
        row.setSpacing(8)

        title = QLabel("NovaDrop")
        title.setObjectName("TitleLabel")

        hint = QLabel("轻量桌面视频下载工具 · 基于 yt-dlp & ffmpeg")
        hint.setObjectName("AppHintLabel")
        hint.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        row.addWidget(title)
        row.addWidget(hint)
        row.addStretch(1)
        return w

    def _build_url_row(self) -> QWidget:
        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 10, 12, 10)
        row.setSpacing(10)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("粘贴视频链接…")
        self.url_input.returnPressed.connect(self.download_video)
        self.url_input.textEdited.connect(self._url_edited)

        self.info_button = QPushButton("获取视频信息")
        self.info_button.setObjectName("InfoButton")
        self.info_button.setMinimumWidth(110)
        self.info_button.clicked.connect(self.fetch_video_info)

        row.addWidget(self.url_input, 1)
        row.addWidget(self.info_button)
        return card

    def _build_video_card(self) -> QWidget:
        """Central confirmation card: thumbnail + metadata + actions + progress."""
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 14)
        card_layout.setSpacing(10)

        # ── Content row: thumbnail + metadata ─────────────────────────────
        content_row = QHBoxLayout()
        content_row.setSpacing(16)
        content_row.setContentsMargins(0, 0, 0, 0)

        self.cover_label = QLabel()
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setFixedSize(200, 112)
        self.cover_label.setObjectName("CoverLabel")
        self.cover_label.setProperty("hasImage", "false")
        self.cover_label.setText("▶")

        details_widget = QWidget()
        self._details_widget = details_widget
        details = QVBoxLayout(details_widget)
        details.setSpacing(3)
        details.setContentsMargins(0, 0, 0, 0)

        self.video_title_label = TwoLineElidedLabel("—")
        self.video_title_label.setObjectName("VideoTitleLabel")

        self.video_meta_label = QLabel("粘贴视频链接，点击获取视频信息")
        self.video_meta_label.setObjectName("MetaLabel")

        self.metrics_label = QLabel("")
        self.metrics_label.setObjectName("MetaLabel")

        details.addWidget(self.video_title_label)
        details.addWidget(self.video_meta_label)
        details.addWidget(self.metrics_label)
        details.addStretch(1)

        self._details_effect = QGraphicsOpacityEffect(details_widget)
        self._details_effect.setOpacity(1.0)
        details_widget.setGraphicsEffect(self._details_effect)
        self._details_anim = None

        content_row.addWidget(self.cover_label)
        content_row.addWidget(details_widget, 1)

        # ── Thin divider ──────────────────────────────────────────────────
        divider = QWidget()
        divider.setObjectName("CardDivider")
        divider.setFixedHeight(1)

        # ── Action row: download + cancel ─────────────────────────────────
        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        action_row.setContentsMargins(0, 0, 0, 0)
        self.video_button = QPushButton("下载视频")
        self.video_button.setObjectName("PrimaryButton")
        self.video_button.setMinimumWidth(110)
        self.video_button.clicked.connect(self.download_video)
        self.audio_button = QPushButton("下载 MP3")
        self.audio_button.setObjectName("SecondaryButton")
        self.audio_button.setMinimumWidth(110)
        self.audio_button.clicked.connect(self.download_audio)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setObjectName("CancelButton")
        self.cancel_button.setMinimumWidth(80)
        self.cancel_button.clicked.connect(self.cancel_download)
        action_row.addWidget(self.video_button)
        action_row.addWidget(self.audio_button)
        action_row.addStretch(1)
        action_row.addWidget(self.cancel_button)

        # ── Progress bar ──────────────────────────────────────────────────
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        card_layout.addLayout(content_row)
        card_layout.addWidget(divider)
        card_layout.addLayout(action_row)
        card_layout.addWidget(self.progress_bar)

        self._pb_anim = None
        self._pb_opacity_effect = None

        self._video_card = card
        self._video_card.setProperty("active", "false")
        return card

    def _build_settings_card(self) -> QWidget:
        """Basic download options: scope, quality, directory."""
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 14)
        card_layout.setSpacing(8)

        section_lbl = QLabel("下载选项")
        section_lbl.setObjectName("SectionLabel")
        card_layout.addWidget(section_lbl)

        # ── Row 1: playlist scope + quality + parse ────────────────────────
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        row1.setContentsMargins(0, 0, 0, 0)

        self.playlist_mode = SegmentedControl(["单视频", "整个播放列表"])
        row1.addWidget(self.playlist_mode)
        row1.addSpacing(16)
        row1.addWidget(self._field_label("清晰度"), 0, Qt.AlignmentFlag.AlignVCenter)
        self.format_combo = QComboBox()
        self._reset_format_options()
        row1.addWidget(self.format_combo, 1)
        self.parse_formats_button = QPushButton("解析清晰度")
        self.parse_formats_button.setObjectName("GhostButton")
        self.parse_formats_button.setMinimumWidth(90)
        self.parse_formats_button.clicked.connect(self.parse_formats)
        row1.addWidget(self.parse_formats_button)

        card_layout.addLayout(row1)

        # ── Row 2: download directory ──────────────────────────────────────
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.setContentsMargins(0, 0, 0, 0)

        dir_lbl = self._field_label("下载目录")
        dir_lbl.setFixedWidth(54)
        row2.addWidget(dir_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        self.directory_input = QLineEdit(str(self._saved_download_directory()))
        self.directory_input.setPlaceholderText("选择本地下载目录")
        row2.addWidget(self.directory_input, 1)
        self.choose_directory_button = QPushButton("选择目录")
        self.choose_directory_button.setObjectName("GhostButton")
        self.choose_directory_button.setMinimumWidth(82)
        self.choose_directory_button.clicked.connect(self.choose_directory)
        row2.addWidget(self.choose_directory_button)
        self.open_directory_button = QPushButton("打开目录")
        self.open_directory_button.setObjectName("GhostButton")
        self.open_directory_button.setMinimumWidth(82)
        self.open_directory_button.clicked.connect(self.open_download_directory)
        row2.addWidget(self.open_directory_button)

        card_layout.addLayout(row2)
        return card

    def _build_advanced_section(self) -> QWidget:
        """Collapsible card for cookies + aria2. Header shows active features."""
        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 10, 14, 10)
        card_layout.setSpacing(0)

        self._advanced_expanded = False
        toggle_row = QHBoxLayout()
        toggle_row.setContentsMargins(0, 0, 0, 0)
        toggle_row.setSpacing(0)
        self._advanced_toggle = QPushButton("▶   高级选项")
        self._advanced_toggle.setObjectName("CollapseToggle")
        self._advanced_toggle.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._advanced_toggle.clicked.connect(self._toggle_advanced_section)
        toggle_row.addWidget(self._advanced_toggle)
        card_layout.addLayout(toggle_row)

        self._advanced_body = QWidget()
        self._advanced_body.setVisible(False)
        body_layout = QVBoxLayout(self._advanced_body)
        body_layout.setContentsMargins(0, 10, 0, 2)
        body_layout.setSpacing(8)

        # Cookies row
        cookies_row = QHBoxLayout()
        cookies_row.setSpacing(8)
        ck_lbl = self._field_label("Cookies")
        ck_lbl.setFixedWidth(70)
        cookies_row.addWidget(ck_lbl)
        self.cookie_help_button = QPushButton("?")
        self.cookie_help_button.setObjectName("FieldHelpButton")
        self.cookie_help_button.setFixedSize(24, 24)
        self.cookie_help_button.setToolTip("什么是 cookies？")
        self.cookie_help_button.clicked.connect(self.show_cookie_help_dialog)
        cookies_row.addWidget(self.cookie_help_button)
        self.cookies_input = QLineEdit(self._saved_cookies_path())
        self.cookies_input.setPlaceholderText("选择 cookies.txt 文件（可选）")
        self.cookies_input.textChanged.connect(self._update_advanced_toggle_label)
        cookies_row.addWidget(self.cookies_input, 1)
        self.choose_cookies_button = QPushButton("选择文件")
        self.choose_cookies_button.setObjectName("GhostButton")
        self.choose_cookies_button.setMinimumWidth(84)
        self.choose_cookies_button.clicked.connect(self.choose_cookies_file)
        cookies_row.addWidget(self.choose_cookies_button)
        self.clear_cookies_button = QPushButton("清除")
        self.clear_cookies_button.setObjectName("GhostButton")
        self.clear_cookies_button.setMinimumWidth(56)
        self.clear_cookies_button.clicked.connect(self.clear_cookies_file)
        cookies_row.addWidget(self.clear_cookies_button)
        body_layout.addLayout(cookies_row)

        # aria2 checkbox row
        cb_row = QHBoxLayout()
        cb_row.setSpacing(12)
        self.aria2_enabled_checkbox = QCheckBox("启用 aria2 加速")
        self.aria2_enabled_checkbox.setChecked(self._saved_aria2_enabled())
        self.aria2_enabled_checkbox.toggled.connect(self._save_aria2_enabled)
        self.aria2_enabled_checkbox.toggled.connect(self._update_advanced_toggle_label)
        cb_row.addWidget(self.aria2_enabled_checkbox)
        helper_lbl = QLabel("aria2 可提升大文件下载速度与稳定性。")
        helper_lbl.setObjectName("MetaLabel")
        cb_row.addWidget(helper_lbl)
        cb_row.addStretch(1)
        body_layout.addLayout(cb_row)

        # aria2 path row
        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        aria2_lbl = self._field_label("aria2 路径")
        aria2_lbl.setFixedWidth(70)
        path_row.addWidget(aria2_lbl)
        self.aria2_path_input = QLineEdit(self._saved_aria2_path())
        self.aria2_path_input.setPlaceholderText("选择 aria2c.exe（启用 aria2 时使用）")
        path_row.addWidget(self.aria2_path_input, 1)
        self.choose_aria2_button = QPushButton("选择文件")
        self.choose_aria2_button.setObjectName("GhostButton")
        self.choose_aria2_button.setMinimumWidth(84)
        self.choose_aria2_button.clicked.connect(self.choose_aria2_file)
        path_row.addWidget(self.choose_aria2_button)
        self.clear_aria2_button = QPushButton("清除")
        self.clear_aria2_button.setObjectName("GhostButton")
        self.clear_aria2_button.setMinimumWidth(56)
        self.clear_aria2_button.clicked.connect(self.clear_aria2_file)
        path_row.addWidget(self.clear_aria2_button)
        body_layout.addLayout(path_row)

        self._adv_opacity_effect = QGraphicsOpacityEffect(self._advanced_body)
        self._adv_opacity_effect.setOpacity(1.0)
        self._advanced_body.setGraphicsEffect(self._adv_opacity_effect)
        self._adv_anim = None

        card_layout.addWidget(self._advanced_body)
        self._update_advanced_toggle_label()
        return card

    def _toggle_advanced_section(self) -> None:
        self._advanced_expanded = not self._advanced_expanded
        self._update_advanced_toggle_label()

        if self._adv_anim:
            self._adv_anim.stop()

        if self._advanced_expanded:
            self._advanced_body.setVisible(True)
            anim = QPropertyAnimation(self._adv_opacity_effect, b"opacity", self)
            anim.setDuration(180)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.start()
            self._adv_anim = anim
        else:
            anim = QPropertyAnimation(self._adv_opacity_effect, b"opacity", self)
            anim.setDuration(150)
            anim.setStartValue(1.0)
            anim.setEndValue(0.0)
            anim.finished.connect(self._on_advanced_collapsed)
            anim.start()
            self._adv_anim = anim

    def _on_advanced_collapsed(self) -> None:
        if not self._advanced_expanded:
            self._advanced_body.setVisible(False)

    def _update_advanced_toggle_label(self) -> None:
        if not hasattr(self, "_advanced_toggle"):
            return
        indicators = []
        if hasattr(self, "cookies_input") and self.cookies_input.text().strip():
            indicators.append("cookies 已启用")
        if hasattr(self, "aria2_enabled_checkbox") and self.aria2_enabled_checkbox.isChecked():
            indicators.append("aria2 已启用")
        arrow = "▼" if self._advanced_expanded else "▶"
        label = f"{arrow}   高级选项"
        if indicators:
            label += f"  ·  {' / '.join(indicators)}"
        self._advanced_toggle.setText(label)

    def _build_status_bar(self) -> QWidget:
        """Clean product status, always visible below scroll area."""
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(7)

        self.status_icon_label = QLabel("●")
        self.status_icon_label.setObjectName("StatusIcon")
        self.status_icon_label.setFixedWidth(16)
        self.status_icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.status_label = QLabel("准备就绪")
        self.status_label.setObjectName("StatusLabel")
        self.status_label.setWordWrap(True)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        row.addWidget(self.status_icon_label)
        row.addWidget(self.status_label)
        self._set_status("ready")
        return w

    def _build_log_section(self) -> QWidget:
        """Collapsible log drawer. Collapsed by default."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        separator = QWidget()
        separator.setObjectName("LogSeparator")
        separator.setFixedHeight(1)
        layout.addWidget(separator)

        self._log_expanded = False
        toggle_row = QHBoxLayout()
        toggle_row.setContentsMargins(2, 2, 0, 2)
        toggle_row.setSpacing(0)
        self._log_toggle = QPushButton("▶   详细日志")
        self._log_toggle.setObjectName("LogToggle")
        self._log_toggle.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self._log_toggle.clicked.connect(self._toggle_log_section)
        toggle_row.addWidget(self._log_toggle)
        toggle_row.addStretch(1)
        layout.addLayout(toggle_row)

        self.log_output = LogOutput()
        self.log_output.setMinimumHeight(0)
        self.log_output.setMaximumHeight(200)
        self.log_output.setVisible(False)
        self._log_opacity_effect = QGraphicsOpacityEffect(self.log_output)
        self._log_opacity_effect.setOpacity(1.0)
        self.log_output.setGraphicsEffect(self._log_opacity_effect)
        self._log_height_anim = None
        self._log_opacity_anim = None
        layout.addWidget(self.log_output)
        return w

    def _toggle_log_section(self) -> None:
        self._log_expanded = not self._log_expanded
        self._log_toggle.setText("▼   详细日志" if self._log_expanded else "▶   详细日志")

        for a in (self._log_height_anim, self._log_opacity_anim):
            if a:
                a.stop()

        if self._log_expanded:
            self.log_output.setMinimumHeight(0)
            self.log_output.setMaximumHeight(0)
            self.log_output.setVisible(True)

            h_anim = QPropertyAnimation(self.log_output, b"maximumHeight", self)
            h_anim.setDuration(240)
            h_anim.setStartValue(0)
            h_anim.setEndValue(200)
            h_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            h_anim.start()
            self._log_height_anim = h_anim

            op_anim = QPropertyAnimation(self._log_opacity_effect, b"opacity", self)
            op_anim.setDuration(220)
            op_anim.setStartValue(0.0)
            op_anim.setEndValue(1.0)
            op_anim.start()
            self._log_opacity_anim = op_anim
        else:
            self.log_output.setMinimumHeight(0)
            current_h = self.log_output.height()

            h_anim = QPropertyAnimation(self.log_output, b"maximumHeight", self)
            h_anim.setDuration(200)
            h_anim.setStartValue(max(current_h, 1))
            h_anim.setEndValue(0)
            h_anim.setEasingCurve(QEasingCurve.Type.InCubic)
            h_anim.finished.connect(self._on_log_collapsed)
            h_anim.start()
            self._log_height_anim = h_anim

            op_anim = QPropertyAnimation(self._log_opacity_effect, b"opacity", self)
            op_anim.setDuration(160)
            op_anim.setStartValue(1.0)
            op_anim.setEndValue(0.0)
            op_anim.start()
            self._log_opacity_anim = op_anim

    def _on_log_collapsed(self) -> None:
        if not self._log_expanded:
            self.log_output.setVisible(False)
            self.log_output.setMaximumHeight(200)

    def _expand_log_section(self) -> None:
        if not getattr(self, "_log_expanded", False):
            self._toggle_log_section()

    def _set_status(self, kind: str, text: str | None = None, *, auto_reset: bool = False) -> None:
        if self._status_reset_timer.isActive():
            self._status_reset_timer.stop()

        presets = {
            "ready": ("●", "准备就绪", "#96908A", "#7A746E"),
            "active": ("●", text or "正在处理…", "#2F6DC4", "#2F6DC4"),
            "info": ("●", text or "正在获取视频信息…", "#2F6DC4", "#2F6DC4"),
            "parse": ("●", text or "正在解析清晰度…", "#2F6DC4", "#2F6DC4"),
            "download": ("●", text or "正在下载…", "#2F6DC4", "#2F6DC4"),
            "merge": ("●", text or "正在合并音视频…", "#2F6DC4", "#2F6DC4"),
            "success": ("✓", text or "下载完成", "#238636", "#238636"),
            "error": ("⚠", text or "下载失败：查看详细日志", "#B83838", "#B83838"),
            "warning": ("⚠", text or "缺少 yt-dlp 或 ffmpeg", "#B56B00", "#8A5A00"),
            "cancelled": ("○", text or "已取消", "#96908A", "#7A746E"),
        }
        icon, label, icon_color, text_color = presets.get(
            kind,
            ("●", text or "准备就绪", "#96908A", "#7A746E"),
        )
        self.status_icon_label.setText(icon)
        self.status_label.setText(label)
        self.status_icon_label.setStyleSheet(f"color: {icon_color};")
        self.status_label.setStyleSheet(f"color: {text_color};")

        if auto_reset:
            self._status_reset_timer.start(4200)

    def _handle_worker_status(self, message: str) -> None:
        kind = self._status_kind_from_text(message)
        self._set_status(kind, message)

    def _append_log_and_update_status(self, text: str, is_error: bool = False) -> None:
        self.log_output.append_log(text, is_error)
        if self.task_kind == "download":
            self._update_download_status_from_output(text)

    def _update_download_status_from_output(self, text: str) -> None:
        lowered = text.lower()
        if "merging formats" in lowered:
            self._set_status("merge")
        elif "destination" in lowered:
            self._set_status("download", "正在写入文件…")
        elif "deleting original file" in lowered:
            self._set_status("download", "正在清理临时文件…")
        elif "read timed out" in lowered or "retry" in lowered or "retrying" in lowered:
            self._set_status("download", "网络超时，yt-dlp 正在重试…")
        elif "fragment" in lowered:
            self._set_status("download", "正在下载分段…")

    @staticmethod
    def _status_kind_from_text(message: str) -> str:
        lowered = message.lower()
        if "获取视频信息" in message:
            return "info"
        if "解析清晰度" in message:
            return "parse"
        if "合并音视频" in message or "merging formats" in lowered:
            return "merge"
        if (
            "下载" in message
            or "重试" in message
            or "写入" in message
            or "清理" in message
            or "分段" in message
            or "aria2" in lowered
            or "fragment" in lowered
        ):
            return "download"
        if "取消" in message:
            return "cancelled"
        return "active"

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FieldLabel")
        return label

    # ── Startup ────────────────────────────────────────────────────────────

    def _check_environment_on_startup(self) -> None:
        missing = missing_required_tools()
        self.environment_ready = not missing

        for line in env_status_lines():
            self.log_output.append_log(line, is_error=line.startswith("✗"))

        if missing:
            tool_names = {"yt-dlp": "yt-dlp", "ffmpeg": "ffmpeg"}
            missing_display = "、".join(tool_names.get(m, m) for m in missing)
            self._set_status(
                "warning",
                f"未检测到 {missing_display}，请放入 bin/ 目录或安装到系统 PATH",
            )
            self._set_busy(False)
            return

        self._set_status("ready")

        # ── Auto-detect local aria2 ─────────────────────────────────────
        local_aria2 = find_aria2()
        if local_aria2 and not self.settings.contains("aria2_enabled_disabled"):
            self.aria2_enabled_checkbox.setChecked(True)
            self.settings.setValue("aria2_enabled", True)
            if not self.aria2_path_input.text().strip():
                self.aria2_path_input.setText(local_aria2)
                self.settings.setValue("aria2_path", local_aria2)
            self._update_advanced_toggle_label()

        self._set_busy(False)

    def _apply_startup_defaults(self) -> None:
        playlist_mode_val = self.settings.value(
            "default_playlist_mode", "single", type=str
        )
        self.playlist_mode.setCurrentIndex(1 if playlist_mode_val == "playlist" else 0)

        media_type = self.settings.value("default_media_type", "video", type=str)
        if media_type == "audio":
            self.video_button.setObjectName("SecondaryButton")
            self.audio_button.setObjectName("PrimaryButton")
            for button in (self.video_button, self.audio_button):
                button.style().unpolish(button)
                button.style().polish(button)
                button.update()

    # ── File / directory actions ───────────────────────────────────────────

    def show_about_dialog(self) -> None:
        if self._about_dialog is not None:
            self._about_dialog.show()
            self._about_dialog.raise_()
            self._about_dialog.activateWindow()
            return

        self._about_dialog = AboutDialog(self)
        self._about_dialog.destroyed.connect(lambda *_: setattr(self, "_about_dialog", None))
        self._about_dialog.show()

    def show_cookie_help_dialog(self) -> None:
        if self._cookie_help_dialog is not None:
            self._cookie_help_dialog.show()
            self._cookie_help_dialog.raise_()
            self._cookie_help_dialog.activateWindow()
            return

        self._cookie_help_dialog = CookieHelpDialog(self)
        self._cookie_help_dialog.destroyed.connect(
            lambda *_: setattr(self, "_cookie_help_dialog", None)
        )
        self._cookie_help_dialog.show()

    def show_settings_dialog(self) -> None:
        if self._settings_dialog is not None:
            self._settings_dialog.show()
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return

        self._settings_dialog = SettingsDialog(self.settings, self)
        self._settings_dialog.settings_saved.connect(self._apply_settings_from_storage)
        self._settings_dialog.finished.connect(
            lambda *_: setattr(self, "_settings_dialog", None)
        )
        self._settings_dialog.show()

    def _show_welcome_if_needed(self) -> None:
        if self.settings.value("welcome_completed", False, type=bool):
            return
        self.show_welcome_dialog()

    def show_welcome_dialog(self) -> None:
        if self._welcome_dialog is not None:
            self._welcome_dialog.show()
            self._welcome_dialog.raise_()
            self._welcome_dialog.activateWindow()
            return

        self._welcome_dialog = WelcomeDialog(self)
        self._welcome_dialog.started.connect(self._complete_welcome)
        self._welcome_dialog.cookie_help_requested.connect(self.show_cookie_help_dialog)
        self._welcome_dialog.about_requested.connect(self.show_about_dialog)
        self._welcome_dialog.destroyed.connect(self._welcome_dialog_destroyed)
        self._welcome_dialog.show()

    def _complete_welcome(self) -> None:
        self.settings.setValue("welcome_completed", True)
        self.settings.sync()

    def _welcome_dialog_destroyed(self, *_ignored) -> None:
        self._complete_welcome()
        self._welcome_dialog = None

    def choose_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "选择下载目录",
            self.directory_input.text().strip() or str(default_download_directory()),
        )
        if selected:
            self.directory_input.setText(selected)
            self.settings.setValue("download_directory", selected)

    def open_download_directory(self) -> None:
        directory_text = self.directory_input.text().strip()
        directory = Path(directory_text).expanduser() if directory_text else None

        if not directory or not directory.is_dir():
            self._show_directory_error("当前下载目录不存在，请先选择有效目录。")
            return

        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            self._show_directory_error("无法打开当前下载目录。")

    def choose_cookies_file(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "选择 cookies 文件",
            self.cookies_input.text().strip() or str(Path.home()),
            "Cookies 文件 (*.txt);;所有文件 (*)",
        )
        if selected:
            self.cookies_input.setText(selected)
            self.settings.setValue("cookies_path", selected)
            self._set_status("ready", "已启用 cookies 文件。", auto_reset=True)
            self.log_output.append_log("已启用 cookies 文件。")

    def clear_cookies_file(self) -> None:
        self.cookies_input.clear()
        self.settings.remove("cookies_path")
        self._set_status("ready", "已清除 cookies 文件。", auto_reset=True)

    def choose_aria2_file(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "选择 aria2 可执行文件",
            self.aria2_path_input.text().strip() or str(Path.home()),
            "aria2 可执行文件 (aria2c.exe);;可执行文件 (*.exe);;所有文件 (*)",
        )
        if selected:
            self.aria2_path_input.setText(selected)
            self.settings.setValue("aria2_path", selected)
            self._set_status("ready", "aria2 路径已保存。", auto_reset=True)

    def clear_aria2_file(self) -> None:
        self.aria2_path_input.clear()
        self.settings.remove("aria2_path")
        self._set_status("ready", "已清除 aria2 路径。", auto_reset=True)

    # ── Download actions ───────────────────────────────────────────────────

    def download_video(self) -> None:
        self._start_download(audio_only=False)

    def download_audio(self) -> None:
        self._start_download(audio_only=True)

    def fetch_video_info(self) -> None:
        missing = missing_required_tools()
        if missing:
            self.environment_ready = False
            self._show_validation_error(f"缺少外部工具：{', '.join(missing)}。")
            return

        url = self.url_input.text().strip()
        validation_error = validate_url(url)
        if validation_error:
            self._show_validation_error(validation_error)
            return

        if self.worker and self.worker.isRunning():
            return

        cookies_path = self._valid_cookies_path()
        if self.cookies_input.text().strip() and cookies_path is None:
            return

        self.log_output.append_log("")
        self.log_output.append_log("开始获取视频信息。")
        self.worker = VideoInfoWorker(url, cookies_path)
        self.worker.log_received.connect(self._append_log_and_update_status)
        self.worker.status_changed.connect(self._handle_worker_status)
        self.worker.info_finished.connect(self._info_finished)
        self.worker.finished.connect(self._worker_thread_finished)
        self.task_kind = "info"
        self._set_status("info")
        self._set_busy(True)
        self.worker.start()

    def parse_formats(self) -> None:
        missing = missing_required_tools()
        if missing:
            self.environment_ready = False
            self._show_validation_error(f"缺少外部工具：{', '.join(missing)}。")
            return

        url = self.url_input.text().strip()
        validation_error = validate_url(url)
        if validation_error:
            self._show_validation_error(validation_error)
            return

        if self.worker and self.worker.isRunning():
            return

        cookies_path = self._valid_cookies_path()
        if self.cookies_input.text().strip() and cookies_path is None:
            return

        self._reset_format_options()
        self.log_output.append_log("")
        self.log_output.append_log("开始解析清晰度。")
        self.worker = FormatParseWorker(url, cookies_path)
        self.worker.log_received.connect(self._append_log_and_update_status)
        self.worker.status_changed.connect(self._handle_worker_status)
        self.worker.parse_finished.connect(self._parse_finished)
        self.worker.finished.connect(self._worker_thread_finished)
        self.task_kind = "parse"
        self._set_status("parse")
        self._set_busy(True)
        self.worker.start()

    def _start_download(self, audio_only: bool) -> None:
        missing = missing_required_tools()
        if missing:
            self.environment_ready = False
            self._show_validation_error(f"缺少外部工具：{', '.join(missing)}。")
            return

        url = self.url_input.text().strip()
        directory_text = self.directory_input.text().strip()
        validation_error = validate_url(url) or validate_download_directory(directory_text)
        if validation_error:
            self._show_validation_error(validation_error)
            return

        if self.worker and self.worker.isRunning():
            return

        cookies_path = self._valid_cookies_path()
        if self.cookies_input.text().strip() and cookies_path is None:
            return
        aria2_path = self._valid_aria2_path()

        output_directory = Path(directory_text).expanduser()
        self.active_download_directory = output_directory
        self.progress_bar.setValue(0)
        self._reset_transfer_metrics()
        self._set_status("download", "正在下载…")
        self.log_output.append_log("")
        download_playlist = self.playlist_mode.currentIndex() == 1
        if download_playlist:
            self.log_output.append_log("开始下载播放列表音频 MP3。" if audio_only else "开始下载播放列表。")
        else:
            self.log_output.append_log("开始下载音频 MP3。" if audio_only else "开始下载视频。")

        video_format_id = None if audio_only else self.format_combo.currentData()
        self.worker = DownloadWorker(
            url,
            output_directory,
            audio_only,
            video_format_id,
            download_playlist,
            cookies_path,
            aria2_path,
        )
        self.worker.log_received.connect(self._append_log_and_update_status)
        self.worker.progress_changed.connect(self.progress_bar.setValue)
        self.worker.transfer_metrics_changed.connect(self._set_transfer_metrics)
        self.worker.status_changed.connect(self._handle_worker_status)
        self.worker.download_finished.connect(self._download_finished)
        self.worker.finished.connect(self._worker_thread_finished)
        self.task_kind = "download"
        self._set_busy(True)
        self.worker.start()

    def cancel_download(self) -> None:
        if not self.worker or not self.worker.isRunning():
            return

        if self.task_kind == "parse":
            action = "解析"
        elif self.task_kind == "info":
            action = "获取信息"
        else:
            action = "下载"
        self.log_output.append_log(f"用户取消{action}。")
        self._set_status("cancelled", f"正在取消{action}…")
        self.cancel_button.setEnabled(False)
        self.worker.cancel()

    # ── Worker callbacks ───────────────────────────────────────────────────

    def _download_finished(self, success: bool, cancelled: bool, message: str) -> None:
        if success:
            directory = self.active_download_directory or Path(self.directory_input.text()).expanduser()
            completion_message = f"下载完成，文件已保存到：{directory}"
            self._set_status("success", "下载完成", auto_reset=True)
            self.log_output.append_log(completion_message)
            self._toast.show_toast(f"下载完成  ·  {directory.name}")
        elif cancelled:
            self._set_status("cancelled", "已取消", auto_reset=True)
            self.log_output.append_log(message, is_error=False)
        else:
            self._set_status("error", "下载失败：查看详细日志")
            self.log_output.append_log(message, is_error=True)
            self._expand_log_section()

        self._set_busy(False)
        self._reset_transfer_metrics()
        self.active_download_directory = None

    def _parse_finished(
        self,
        success: bool,
        cancelled: bool,
        formats: list[FormatOption],
        message: str,
    ) -> None:
        if success:
            for format_option in formats:
                self.format_combo.addItem(format_option.label, format_option.format_id)

        if success:
            self._set_status("ready", message, auto_reset=True)
        elif cancelled:
            self._set_status("cancelled", "已取消", auto_reset=True)
        else:
            self._set_status("error", "解析失败：查看详细日志")
            self._expand_log_section()
        self.log_output.append_log(message, is_error=not success and not cancelled)
        self._set_busy(False)

    def _info_finished(
        self,
        success: bool,
        cancelled: bool,
        info: VideoInfo | None,
        message: str,
    ) -> None:
        if success and info:
            self._show_video_info(info)

        if success:
            self._set_status("ready", message, auto_reset=True)
        elif cancelled:
            self._set_status("cancelled", "已取消", auto_reset=True)
        else:
            self._set_status("error", "获取视频信息失败：查看详细日志")
            self._expand_log_section()
        self.log_output.append_log(message, is_error=not success and not cancelled)
        self._set_busy(False)

    def _worker_thread_finished(self) -> None:
        finished_worker = self.sender()
        if finished_worker:
            finished_worker.deleteLater()

        if finished_worker is self.worker:
            self.worker = None
            self.task_kind = None

    # ── UI helpers ─────────────────────────────────────────────────────────

    def _show_validation_error(self, message: str) -> None:
        kind = "warning" if "缺少" in message else "error"
        self._set_status(kind, message)
        self.log_output.append_log(message, is_error=True)
        self._expand_log_section()

    def _show_directory_error(self, message: str) -> None:
        self._set_status("error", message)
        self.log_output.append_log(message, is_error=True)
        self._expand_log_section()

    def _saved_download_directory(self) -> Path:
        saved_directory = self.settings.value("download_directory", "", type=str).strip()
        if saved_directory:
            return Path(saved_directory).expanduser()

        return default_download_directory()

    def _apply_settings_from_storage(self) -> None:
        self.directory_input.setText(str(self._saved_download_directory()))

        playlist_mode_val = self.settings.value(
            "default_playlist_mode", "single", type=str
        )
        self.playlist_mode.setCurrentIndex(1 if playlist_mode_val == "playlist" else 0)

        self.aria2_enabled_checkbox.setChecked(self._saved_aria2_enabled())
        self.aria2_path_input.setText(self._saved_aria2_path())
        self.cookies_input.setText(self._saved_cookies_path())
        self._update_advanced_toggle_label()
        self._set_status("ready", "设置已保存。", auto_reset=True)

    def _saved_cookies_path(self) -> str:
        return self.settings.value("cookies_path", "", type=str).strip()

    def _valid_cookies_path(self) -> Path | None:
        path_text = self.cookies_input.text().strip()
        if not path_text:
            return None

        cookies_path = Path(path_text).expanduser()
        if cookies_path.is_file():
            self.settings.setValue("cookies_path", str(cookies_path))
            self.log_output.append_log("已启用 cookies 文件。")
            return cookies_path

        message = "cookies 文件不存在，请重新选择。"
        self._set_status("error", message)
        self.log_output.append_log(message, is_error=True)
        self._expand_log_section()
        return None

    def _saved_aria2_path(self) -> str:
        return self.settings.value("aria2_path", "", type=str).strip()

    def _saved_aria2_enabled(self) -> bool:
        return self.settings.value("aria2_enabled", False, type=bool)

    def _save_aria2_enabled(self, enabled: bool) -> None:
        self.settings.setValue("aria2_enabled", enabled)
        if not enabled:
            self.settings.setValue("aria2_enabled_disabled", True)
        self._set_status("ready", "aria2 已启用。" if enabled else "aria2 已关闭。", auto_reset=True)

    def _valid_aria2_path(self) -> Path | None:
        if not self.aria2_enabled_checkbox.isChecked():
            return None

        path_text = self.aria2_path_input.text().strip()
        aria2_path = Path(path_text).expanduser() if path_text else None
        if aria2_path and aria2_path.is_file():
            self.settings.setValue("aria2_path", str(aria2_path))
            self.log_output.append_log("aria2 已启用。")
            return aria2_path

        message = "aria2 可执行文件不存在，正在回退到 yt-dlp 下载器。"
        self._set_status("warning", message)
        self.log_output.append_log(message, is_error=True)
        self._expand_log_section()
        return None

    def _url_edited(self, *_ignored) -> None:
        self._reset_format_options()
        self._reset_video_info()

    def _reset_format_options(self, *_ignored) -> None:
        if not hasattr(self, "format_combo"):
            return

        self.format_combo.clear()
        self.format_combo.addItem("自动最高画质", None)

    def _show_video_info(self, info: VideoInfo) -> None:
        self.video_title_label.setText(info.title)
        meta_parts: list[str] = []
        if info.author:
            meta_parts.append(info.author)
        if info.site:
            meta_parts.append(info.site)
        if info.duration is not None:
            meta_parts.append(self._format_duration(info.duration))
        self.video_meta_label.setText("  ·  ".join(meta_parts))
        if info.thumbnail_url:
            self.cover_label.setText("")
            self.network_manager.get(QNetworkRequest(QUrl(info.thumbnail_url)))
        else:
            self.cover_label.setText("暂无封面")
            self.cover_label.setPixmap(QPixmap())
        if self._details_anim:
            self._details_anim.stop()
        anim = QPropertyAnimation(self._details_effect, b"opacity", self)
        anim.setDuration(250)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start()
        self._details_anim = anim

    def _cover_loaded(self, reply) -> None:
        image = QPixmap()
        if reply.error() == QNetworkReply.NetworkError.NoError:
            image.loadFromData(reply.readAll())
        reply.deleteLater()

        if image.isNull():
            if not self.cover_label.pixmap():
                self.cover_label.setText("▶")
            return

        self.cover_label.setText("")
        self.cover_label.setProperty("hasImage", "true")
        self.cover_label.style().unpolish(self.cover_label)
        self.cover_label.style().polish(self.cover_label)
        scaled = image.scaled(
            self.cover_label.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        offset_x = max(0, (scaled.width() - self.cover_label.width()) // 2)
        offset_y = max(0, (scaled.height() - self.cover_label.height()) // 2)
        self.cover_label.setPixmap(
            scaled.copy(offset_x, offset_y, self.cover_label.width(), self.cover_label.height())
        )

    def _reset_video_info(self) -> None:
        self.video_title_label.setText("—")
        self.video_meta_label.setText("粘贴视频链接，点击获取视频信息")
        self.metrics_label.setText("")
        self.cover_label.setPixmap(QPixmap())
        self.cover_label.setText("▶")
        self.cover_label.setProperty("hasImage", "false")
        self.cover_label.style().unpolish(self.cover_label)
        self.cover_label.style().polish(self.cover_label)

    def _set_transfer_metrics(self, speed: str, eta: str) -> None:
        if speed and eta and eta not in ("--", ""):
            self.metrics_label.setText(f"{speed}  ·  剩余 {eta}")
        elif speed:
            self.metrics_label.setText(speed)
        else:
            self.metrics_label.setText("")

    def _reset_transfer_metrics(self) -> None:
        self._set_transfer_metrics("", "")

    @staticmethod
    def _format_duration(duration: int | None) -> str:
        if duration is None:
            return "--"

        hours, remainder = divmod(duration, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

        return f"{minutes:02d}:{seconds:02d}"

    def _set_busy(self, busy: bool) -> None:
        allow_download = self.environment_ready and not busy
        self.url_input.setEnabled(not busy)
        self.directory_input.setEnabled(not busy)
        self.choose_directory_button.setEnabled(not busy)
        self.cookies_input.setEnabled(not busy)
        self.cookie_help_button.setEnabled(not busy)
        self.choose_cookies_button.setEnabled(not busy)
        self.clear_cookies_button.setEnabled(not busy)
        self.aria2_enabled_checkbox.setEnabled(not busy)
        self.aria2_path_input.setEnabled(not busy)
        self.choose_aria2_button.setEnabled(not busy)
        self.clear_aria2_button.setEnabled(not busy)
        self.format_combo.setEnabled(not busy)
        self.playlist_mode.setEnabled(not busy)
        self.info_button.setEnabled(allow_download)
        self.parse_formats_button.setEnabled(allow_download)
        self.video_button.setEnabled(allow_download)
        self.audio_button.setEnabled(allow_download)
        self.cancel_button.setEnabled(busy)
        # Reflect task-active state on video card
        self._video_card.setProperty("active", "true" if busy else "false")
        self._video_card.style().unpolish(self._video_card)
        self._video_card.style().polish(self._video_card)
        self._video_card.update()

        # Progress bar breathing during active task
        if busy:
            self._pb_opacity_effect = QGraphicsOpacityEffect(self.progress_bar)
            self.progress_bar.setGraphicsEffect(self._pb_opacity_effect)
            pb_anim = QPropertyAnimation(self._pb_opacity_effect, b"opacity", self)
            pb_anim.setDuration(1600)
            pb_anim.setKeyValueAt(0.0, 0.45)
            pb_anim.setKeyValueAt(0.5, 1.0)
            pb_anim.setKeyValueAt(1.0, 0.45)
            pb_anim.setLoopCount(-1)
            pb_anim.start()
            self._pb_anim = pb_anim
        else:
            if self._pb_anim:
                self._pb_anim.stop()
                self._pb_anim = None
            self.progress_bar.setGraphicsEffect(None)
            self._pb_opacity_effect = None

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._toast._reposition()

    def closeEvent(self, event) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(3000)
        super().closeEvent(event)
