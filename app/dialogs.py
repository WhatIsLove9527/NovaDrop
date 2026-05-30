from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.bin_finder import _app_root, _bundle_root
from app.utils import find_all_tools
from app.widgets import light_stylesheet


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
