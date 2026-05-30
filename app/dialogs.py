from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.bin_finder import _app_root, _bundle_root
from app.utils import default_download_directory, find_all_tools
from app.widgets import SegmentedControl, light_stylesheet


GITHUB_URL: str | None = None


def _load_icon_pixmap(size: int = 56) -> QPixmap:
    roots: list[Path] = [_app_root()]
    bundle = _bundle_root()
    if bundle is not None:
        roots.append(bundle)

    for root in roots:
        for candidate in (
            root / "icon.ico",
            root / "icon.png",
            root / "resources" / "icon.ico",
            root / "resources" / "icon.png",
        ):
            if candidate.is_file():
                pixmap = QIcon(str(candidate)).pixmap(size, size)
                if not pixmap.isNull():
                    return pixmap
    return QPixmap()


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("关于 NovaDrop")
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumWidth(420)
        self.setStyleSheet(light_stylesheet())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)

        icon_label = QLabel("N")
        icon_label.setObjectName("DialogIconFallback")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setFixedSize(58, 58)
        pixmap = _load_icon_pixmap(58)
        if not pixmap.isNull():
            icon_label.setText("")
            icon_label.setPixmap(pixmap)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("NovaDrop")
        title.setObjectName("DialogTitle")
        version = QLabel("v1.0.0")
        version.setObjectName("DialogSubtitle")
        desc = QLabel("轻量桌面视频下载工具")
        desc.setObjectName("MetaLabel")
        title_box.addWidget(title)
        title_box.addWidget(version)
        title_box.addWidget(desc)

        header.addWidget(icon_label)
        header.addLayout(title_box, 1)
        layout.addLayout(header)

        status_box = QFrame()
        status_box.setObjectName("CookieWarningBox")
        status_layout = QVBoxLayout(status_box)
        status_layout.setContentsMargins(14, 12, 14, 12)
        status_layout.setSpacing(7)
        for line in self._tool_status_lines():
            label = QLabel(line)
            label.setObjectName("ToolStatusLabel")
            status_layout.addWidget(label)
        layout.addWidget(status_box)

        self.update_label = QLabel("")
        self.update_label.setObjectName("MetaLabel")
        layout.addWidget(self.update_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        github_button = QPushButton("查看 GitHub ↗")
        github_button.setObjectName("GhostButton")
        if GITHUB_URL:
            github_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GITHUB_URL)))
        else:
            github_button.setEnabled(False)
            github_button.setToolTip("GitHub 仓库稍后开放")
        update_button = QPushButton("检查更新")
        update_button.setObjectName("GhostButton")
        update_button.clicked.connect(lambda: self.update_label.setText("检查更新功能即将推出。"))
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.close)
        buttons.addWidget(github_button)
        buttons.addWidget(update_button)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    @staticmethod
    def _tool_status_lines() -> list[str]:
        tools = find_all_tools()
        return [
            f"yt-dlp：{'已检测到' if tools.get('yt-dlp') else '未检测到'}",
            f"ffmpeg：{'已检测到' if tools.get('ffmpeg') else '未检测到'}",
            f"aria2：{'已检测到' if tools.get('aria2c') else '未检测到（可选）'}",
        ]


class CookieHelpDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cookie 使用说明")
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumWidth(460)
        self.setStyleSheet(light_stylesheet())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel("Cookie 使用说明")
        title.setObjectName("DialogTitle")
        layout.addWidget(title)

        intro = QLabel(
            "Cookies 是浏览器保存的网站登录状态。某些平台的视频需要登录后才能访问，"
            "这时可以导出 cookies.txt，并在 NovaDrop 的高级选项中选择它。"
        )
        intro.setObjectName("DialogBodyLabel")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        note_box = QFrame()
        note_box.setObjectName("CookieWarningBox")
        note_layout = QVBoxLayout(note_box)
        note_layout.setContentsMargins(14, 12, 14, 12)
        note_layout.setSpacing(8)
        for text in (
            "NovaDrop 不读取你的账号密码，也不会上传任何数据。",
            "只支持用户手动导出的 cookies.txt，不会自动读取浏览器 Cookie。",
            "YouTube、B站、抖音等平台在部分内容上可能需要 cookies。",
            "cookies 可能过期；如果下载失败，建议重新导出 cookies.txt。",
        ):
            label = QLabel(text)
            label.setObjectName("DialogBodyLabel")
            label.setWordWrap(True)
            note_layout.addWidget(label)
        layout.addWidget(note_box)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        learn_button = QPushButton("了解更多")
        learn_button.setObjectName("GhostButton")
        learn_button.setToolTip("即将推出")
        learn_button.clicked.connect(lambda: None)
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.close)
        buttons.addWidget(learn_button)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)


class WelcomeDialog(QDialog):
    cookie_help_requested = Signal()
    about_requested = Signal()
    started = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("欢迎使用 NovaDrop")
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumWidth(440)
        self.setStyleSheet(light_stylesheet())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)

        icon_label = QLabel("N")
        icon_label.setObjectName("DialogIconFallback")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setFixedSize(58, 58)
        pixmap = _load_icon_pixmap(58)
        if not pixmap.isNull():
            icon_label.setText("")
            icon_label.setPixmap(pixmap)

        title_box = QVBoxLayout()
        title_box.setSpacing(3)
        title = QLabel("NovaDrop")
        title.setObjectName("DialogTitle")
        subtitle = QLabel("轻量桌面视频下载工具")
        subtitle.setObjectName("DialogSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        header.addWidget(icon_label)
        header.addLayout(title_box, 1)
        layout.addLayout(header)

        body = QLabel(
            "欢迎使用 NovaDrop。\n\n"
            "只需三步：\n"
            "1. 粘贴视频链接\n"
            "2. 获取视频信息\n"
            "3. 下载视频或 MP3"
        )
        body.setObjectName("DialogBodyLabel")
        body.setWordWrap(True)
        layout.addWidget(body)

        note_box = QFrame()
        note_box.setObjectName("CookieWarningBox")
        note_layout = QVBoxLayout(note_box)
        note_layout.setContentsMargins(14, 12, 14, 12)
        note = QLabel("部分平台（如 Bilibili、YouTube、抖音）可能需要 cookies。")
        note.setObjectName("DialogBodyLabel")
        note.setWordWrap(True)
        note_layout.addWidget(note)
        layout.addWidget(note_box)

        links = QHBoxLayout()
        links.setContentsMargins(0, 0, 0, 0)
        cookie_button = QPushButton("Cookie 使用说明")
        cookie_button.setObjectName("GhostButton")
        cookie_button.clicked.connect(self.cookie_help_requested.emit)
        about_button = QPushButton("关于 NovaDrop")
        about_button.setObjectName("GhostButton")
        about_button.clicked.connect(self.about_requested.emit)
        links.addWidget(cookie_button)
        links.addWidget(about_button)
        links.addStretch(1)
        layout.addLayout(links)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        start_button = QPushButton("开始使用")
        start_button.setObjectName("PrimaryButton")
        start_button.clicked.connect(self._start)
        buttons.addWidget(start_button)
        layout.addLayout(buttons)

    def _start(self) -> None:
        self.started.emit()
        self.close()


class SettingsDialog(QDialog):
    settings_saved = Signal()

    def __init__(self, settings: QSettings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._aria2_full_path: str = ""
        self._cookies_full_path: str = ""
        self.setWindowTitle("NovaDrop 设置")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowFlag(Qt.WindowType.Dialog, True)
        self.setMinimumWidth(480)
        self.setStyleSheet(light_stylesheet())

        self._build_ui()
        self._load()
        self._connect_aria2()

    # ── Layout ────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_header())
        layout.addWidget(self._divider())

        layout.addWidget(self._section_band("下载"))
        layout.addWidget(self._build_download_section())

        layout.addWidget(self._divider())
        layout.addWidget(self._section_band("下载加速"))
        layout.addWidget(self._build_accelerator_section())

        layout.addWidget(self._divider())
        layout.addWidget(self._section_band("账号与认证"))
        layout.addWidget(self._build_auth_section())

        layout.addWidget(self._divider())
        layout.addWidget(self._build_footer())

    def _build_header(self) -> QWidget:
        header = QWidget()
        h_layout = QVBoxLayout(header)
        h_layout.setContentsMargins(24, 16, 24, 14)
        h_layout.setSpacing(3)
        title = QLabel("设置")
        title.setObjectName("SettingsDialogTitle")
        subtitle = QLabel("下载目录、格式偏好与工具配置")
        subtitle.setObjectName("SettingsDialogSubtitle")
        h_layout.addWidget(title)
        h_layout.addWidget(subtitle)
        return header

    def _build_download_section(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 10, 24, 14)
        layout.setSpacing(8)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        dir_row.addWidget(self._field_label("目录", 72))
        self._dir_display = QLineEdit()
        self._dir_display.setReadOnly(True)
        self._dir_display.setObjectName("ReadOnlyPathInput")
        dir_row.addWidget(self._dir_display, 1)
        change_btn = QPushButton("更改")
        change_btn.setObjectName("GhostButton")
        change_btn.clicked.connect(self._choose_directory)
        dir_row.addWidget(change_btn)
        layout.addLayout(dir_row)

        self._dir_error_lbl = QLabel("目录不存在，请重新选择")
        self._dir_error_lbl.setObjectName("SettingsErrorLabel")
        self._dir_error_lbl.setVisible(False)
        layout.addWidget(self._dir_error_lbl)

        media_row = QHBoxLayout()
        media_row.setSpacing(8)
        media_row.addWidget(self._field_label("默认类型", 72))
        self._media_seg = SegmentedControl(["视频", "MP3"])
        media_row.addWidget(self._media_seg)
        media_row.addStretch(1)
        layout.addLayout(media_row)

        scope_row = QHBoxLayout()
        scope_row.setSpacing(8)
        scope_row.addWidget(self._field_label("默认范围", 72))
        self._playlist_seg = SegmentedControl(["单视频", "整个播放列表"])
        scope_row.addWidget(self._playlist_seg)
        scope_row.addStretch(1)
        layout.addLayout(scope_row)

        return w

    def _build_accelerator_section(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 10, 24, 14)
        layout.setSpacing(0)

        self._aria2_checkbox = QCheckBox("使用 aria2 加速下载")
        layout.addWidget(self._aria2_checkbox)

        helper_container = QWidget()
        helper_layout = QVBoxLayout(helper_container)
        helper_layout.setContentsMargins(22, 2, 0, 8)
        helper_layout.setSpacing(0)
        helper = QLabel("下载大文件或网络不稳定时可以提速。如果不确定，保持关闭即可。")
        helper.setObjectName("SettingsHelperText")
        helper.setWordWrap(True)
        helper_layout.addWidget(helper)
        layout.addWidget(helper_container)

        self._aria2_path_row = QWidget()
        path_layout = QHBoxLayout(self._aria2_path_row)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(8)
        path_layout.addWidget(self._field_label("aria2 位置", 72))
        self._aria2_path_input = QLineEdit()
        self._aria2_path_input.setReadOnly(True)
        self._aria2_path_input.setObjectName("ReadOnlyPathInput")
        self._aria2_path_input.setPlaceholderText("未配置，将自动检测系统 PATH")
        path_layout.addWidget(self._aria2_path_input, 1)
        choose_btn = QPushButton("选择文件")
        choose_btn.setObjectName("GhostButton")
        choose_btn.clicked.connect(self._choose_aria2_file)
        path_layout.addWidget(choose_btn)
        clear_btn = QPushButton("清除")
        clear_btn.setObjectName("GhostButton")
        clear_btn.clicked.connect(self._clear_aria2_file)
        path_layout.addWidget(clear_btn)
        layout.addWidget(self._aria2_path_row)

        self._aria2_warning_lbl = QLabel("路径无效，将使用内置下载器")
        self._aria2_warning_lbl.setObjectName("SettingsWarningLabel")
        self._aria2_warning_lbl.setVisible(False)
        layout.addWidget(self._aria2_warning_lbl)

        return w

    def _build_auth_section(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 10, 24, 14)
        layout.setSpacing(8)

        cookies_row = QHBoxLayout()
        cookies_row.setSpacing(8)
        cookies_row.addWidget(self._field_label("Cookies 文件", 80))
        self._cookies_input = QLineEdit()
        self._cookies_input.setReadOnly(True)
        self._cookies_input.setObjectName("ReadOnlyPathInput")
        self._cookies_input.setPlaceholderText("未配置，可选")
        cookies_row.addWidget(self._cookies_input, 1)
        choose_btn = QPushButton("选择")
        choose_btn.setObjectName("GhostButton")
        choose_btn.clicked.connect(self._choose_cookies_file)
        cookies_row.addWidget(choose_btn)
        clear_btn = QPushButton("清除")
        clear_btn.setObjectName("GhostButton")
        clear_btn.clicked.connect(self._clear_cookies_file)
        cookies_row.addWidget(clear_btn)
        layout.addLayout(cookies_row)

        self._cookies_warning_lbl = QLabel("文件不存在，下载时 cookies 不会生效")
        self._cookies_warning_lbl.setObjectName("SettingsWarningLabel")
        self._cookies_warning_lbl.setVisible(False)
        layout.addWidget(self._cookies_warning_lbl)

        return w

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(24, 14, 24, 16)
        footer_layout.setSpacing(8)
        footer_layout.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("GhostButton")
        cancel_btn.setMinimumWidth(80)
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("保存设置")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setDefault(True)
        save_btn.setMinimumWidth(92)
        save_btn.clicked.connect(self._on_save)
        footer_layout.addWidget(cancel_btn)
        footer_layout.addWidget(save_btn)
        return footer

    # ── Data ──────────────────────────────────────────────────────────────

    def _load(self) -> None:
        dir_path = (
            self._settings.value("download_directory", "", type=str).strip()
            or str(default_download_directory())
        )
        self._dir_display.setText(dir_path)
        self._dir_display.setToolTip(dir_path)

        media_val = self._settings.value("default_media_type", "video", type=str)
        self._media_seg.setCurrentIndex(1 if media_val == "audio" else 0)

        playlist_val = self._settings.value("default_playlist_mode", "single", type=str)
        self._playlist_seg.setCurrentIndex(1 if playlist_val == "playlist" else 0)

        self._aria2_checkbox.setChecked(
            self._settings.value("aria2_enabled", False, type=bool)
        )
        self._set_aria2_path(self._settings.value("aria2_path", "", type=str).strip())
        self._set_cookies_path(self._settings.value("cookies_path", "", type=str).strip())
        self._update_soft_warnings()

    def _connect_aria2(self) -> None:
        self._aria2_checkbox.toggled.connect(self._aria2_path_row.setEnabled)
        self._aria2_checkbox.toggled.connect(lambda *_: self._update_soft_warnings())
        self._aria2_path_row.setEnabled(self._aria2_checkbox.isChecked())

    def _set_aria2_path(self, full_path: str) -> None:
        self._aria2_full_path = full_path
        self._aria2_path_input.setText(Path(full_path).name if full_path else "")
        self._aria2_path_input.setToolTip(full_path)

    def _set_cookies_path(self, full_path: str) -> None:
        self._cookies_full_path = full_path
        self._cookies_input.setText(Path(full_path).name if full_path else "")
        self._cookies_input.setToolTip(full_path)

    # ── Actions ───────────────────────────────────────────────────────────

    def _choose_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "选择下载目录",
            self._dir_display.text().strip() or str(default_download_directory()),
        )
        if selected:
            self._dir_display.setText(selected)
            self._dir_display.setToolTip(selected)
            self._dir_display.setStyleSheet("")
            self._dir_error_lbl.setVisible(False)

    def _choose_aria2_file(self) -> None:
        start = (
            str(Path(self._aria2_full_path).parent)
            if self._aria2_full_path
            else str(Path.home())
        )
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "选择 aria2 可执行文件",
            start,
            "aria2 可执行文件 (aria2c.exe);;可执行文件 (*.exe);;所有文件 (*)",
        )
        if selected:
            self._set_aria2_path(selected)
            self._update_soft_warnings()

    def _clear_aria2_file(self) -> None:
        self._set_aria2_path("")
        self._update_soft_warnings()

    def _choose_cookies_file(self) -> None:
        start = (
            str(Path(self._cookies_full_path).parent)
            if self._cookies_full_path
            else str(Path.home())
        )
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "选择 cookies 文件",
            start,
            "Cookies 文件 (*.txt);;所有文件 (*)",
        )
        if selected:
            self._set_cookies_path(selected)
            self._update_soft_warnings()

    def _clear_cookies_file(self) -> None:
        self._set_cookies_path("")
        self._update_soft_warnings()

    def _on_save(self) -> None:
        dir_text = self._dir_display.text().strip()
        if not dir_text or not Path(dir_text).expanduser().is_dir():
            self._dir_display.setStyleSheet(
                "QLineEdit { border-color: #B83838; background-color: #FDF5F5; }"
            )
            self._dir_error_lbl.setVisible(True)
            self._dir_display.setFocus()
            return

        self._dir_display.setStyleSheet("")
        self._dir_error_lbl.setVisible(False)
        self._update_soft_warnings()
        self._write_settings()
        self.settings_saved.emit()
        self.accept()

    def _write_settings(self) -> None:
        self._settings.setValue("download_directory", self._dir_display.text().strip())
        self._settings.setValue(
            "default_media_type",
            "audio" if self._media_seg.currentIndex() == 1 else "video",
        )
        self._settings.setValue(
            "default_playlist_mode",
            "playlist" if self._playlist_seg.currentIndex() == 1 else "single",
        )
        aria2_enabled = self._aria2_checkbox.isChecked()
        self._settings.setValue("aria2_enabled", aria2_enabled)
        if not aria2_enabled:
            self._settings.setValue("aria2_enabled_disabled", True)
        self._settings.setValue("aria2_path", self._aria2_full_path)
        if self._cookies_full_path:
            self._settings.setValue("cookies_path", self._cookies_full_path)
        else:
            self._settings.remove("cookies_path")
        self._settings.sync()

    def _update_soft_warnings(self) -> None:
        aria2_invalid = self._aria2_checkbox.isChecked() and (
            not self._aria2_full_path
            or not Path(self._aria2_full_path).expanduser().is_file()
        )
        self._aria2_warning_lbl.setVisible(aria2_invalid)

        cookies_invalid = bool(self._cookies_full_path) and not Path(
            self._cookies_full_path
        ).expanduser().is_file()
        self._cookies_warning_lbl.setVisible(cookies_invalid)

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _section_band(text: str) -> QWidget:
        band = QWidget()
        band.setObjectName("SettingsSectionBand")
        band.setFixedHeight(28)
        band_layout = QHBoxLayout(band)
        band_layout.setContentsMargins(24, 0, 24, 0)
        band_layout.setSpacing(0)
        label = QLabel(text)
        label.setObjectName("SettingsSectionTitle")
        band_layout.addWidget(label)
        band_layout.addStretch(1)
        return band

    @staticmethod
    def _field_label(text: str, width: int) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FieldLabel")
        label.setFixedWidth(width)
        label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        return label

    @staticmethod
    def _divider() -> QWidget:
        divider = QWidget()
        divider.setObjectName("CardDivider")
        divider.setFixedHeight(1)
        return divider
