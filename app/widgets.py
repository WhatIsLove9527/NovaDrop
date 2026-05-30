from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QWidget,
)


class LogOutput(QPlainTextEdit):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.document().setMaximumBlockCount(3000)
        self.setPlaceholderText("yt-dlp 日志会显示在这里。")

    def append_log(self, text: str, is_error: bool = False) -> None:
        clean_text = text.rstrip()
        if not clean_text:
            return

        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        if self.document().blockCount() > 1 or self.toPlainText():
            cursor.insertBlock()

        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#B83838" if is_error else "#5C564F"))
        cursor.insertText(clean_text, fmt)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()


class TwoLineElidedLabel(QLabel):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(parent)
        self._full_text = text
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setText(text)

    def setText(self, text: str) -> None:
        self._full_text = text
        self.setToolTip("" if text in ("--", "—", "") else text)
        self._update_display_text()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_display_text()

    def _update_display_text(self) -> None:
        width = max(1, self.contentsRect().width())
        line_height = self.fontMetrics().lineSpacing()
        max_height = line_height * 2 + 4
        self.setMaximumHeight(max_height)

        if self._wrapped_height(self._full_text, width) <= max_height:
            super().setText(self._full_text)
            return

        left, right = 0, len(self._full_text)
        while left < right:
            middle = (left + right + 1) // 2
            candidate = f"{self._full_text[:middle].rstrip()}..."
            if self._wrapped_height(candidate, width) <= max_height:
                left = middle
            else:
                right = middle - 1

        super().setText(f"{self._full_text[:left].rstrip()}...")

    def _wrapped_height(self, text: str, width: int) -> int:
        bounds = self.fontMetrics().boundingRect(
            QRect(0, 0, width, 2000),
            Qt.TextFlag.TextWordWrap,
            text,
        )
        return bounds.height()


class SegmentedControl(QWidget):
    """Two-or-more button segment selector styled as a joined toggle group."""

    selectionChanged = Signal(int)

    def __init__(self, options: list[str], parent=None) -> None:
        super().__init__(parent)
        self._selected = 0
        self._buttons: list[QPushButton] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        n = len(options)
        for i, text in enumerate(options):
            btn = QPushButton(text)
            btn.setCheckable(True)
            if n == 1:
                position = "only"
            elif i == 0:
                position = "left"
            elif i == n - 1:
                position = "right"
            else:
                position = "mid"
            btn.setObjectName(f"Segment_{position}")
            btn.clicked.connect(lambda _checked, idx=i: self._select(idx))
            layout.addWidget(btn)
            self._buttons.append(btn)

        self._select(0)

    def _select(self, index: int) -> None:
        self._selected = index
        for i, btn in enumerate(self._buttons):
            btn.setChecked(i == index)
        self.selectionChanged.emit(index)

    def currentIndex(self) -> int:
        return self._selected

    def setCurrentIndex(self, index: int) -> None:
        if 0 <= index < len(self._buttons):
            self._select(index)

class Toast(QWidget):
    """Lightweight, non-modal success notification card.

    Floats above the lower edge of its parent.  Fades in on success,
    auto-dismisses after a few seconds, and never stacks — subsequent
    calls reuse the same instance.
    """

    open_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setVisible(False)
        self.setObjectName("Toast")

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.dismiss)

        self._opacity_effect = QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity_effect)
        self._anim: QPropertyAnimation | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 13, 12, 13)
        layout.setSpacing(10)

        checkmark = QLabel("\u2713")
        checkmark.setObjectName("ToastCheck")
        checkmark.setFixedWidth(18)
        checkmark.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._message = QLabel()
        self._message.setObjectName("ToastMessage")
        self._message.setWordWrap(True)

        self._action_btn = QPushButton("打开文件夹")
        self._action_btn.setObjectName("ToastAction")

        layout.addWidget(checkmark)
        layout.addWidget(self._message, 1)
        layout.addWidget(self._action_btn)

        self.setFixedWidth(420)
        self._action_btn.clicked.connect(self._on_action)

    def show_toast(self, message: str, *, show_action: bool = True) -> None:
        """Display the toast with *message* and optional action button."""
        self._message.setText(message)
        self._action_btn.setVisible(show_action)

        if self._anim and self._anim.state() == QPropertyAnimation.State.Running:
            self._anim.stop()

        self.adjustSize()
        self._reposition()
        self.raise_()
        self.setVisible(True)

        anim = QPropertyAnimation(self._opacity_effect, b"opacity", self)
        anim.setDuration(260)
        anim.setStartValue(self._opacity_effect.opacity())
        anim.setEndValue(1.0)
        anim.start()
        self._anim = anim

        self._dismiss_timer.start(6000)

    def dismiss(self) -> None:
        """Fade out and hide the toast."""
        if not self.isVisible():
            return
        self._dismiss_timer.stop()
        if self._anim and self._anim.state() == QPropertyAnimation.State.Running:
            self._anim.stop()

        anim = QPropertyAnimation(self._opacity_effect, b"opacity", self)
        anim.setDuration(200)
        anim.setStartValue(self._opacity_effect.opacity())
        anim.setEndValue(0.0)
        anim.finished.connect(self._on_hidden)
        anim.start()
        self._anim = anim

    def _on_hidden(self) -> None:
        self.setVisible(False)

    def _on_action(self) -> None:
        self.open_requested.emit()
        self.dismiss()

    def _reposition(self) -> None:
        p = self.parent()
        if p is None:
            return
        pw = p.width()
        ph = p.height()
        x = (pw - self.width()) // 2
        y = ph - self.height() - 20
        self.move(x, y)




def light_stylesheet() -> str:
    return """
        QWidget {
            background-color: #F4F1ED;
            color: #1C1A18;
            font-family: "Segoe UI";
            font-size: 10.5pt;
        }
        QLabel {
            background: transparent;
        }
        QMainWindow {
            background-color: #F4F1ED;
        }

        /* ── Card frames ── */
        QFrame#Card {
            background-color: #FFFFFF;
            border: 1px solid #E2DDD7;
            border-radius: 10px;
        }
        QFrame#Card[active="true"] {
            border-color: #6AAAE0;
            background-color: #F5F9FE;
        }
        QFrame#CookieWarningBox {
            background-color: #FAF8F5;
            border: 1px solid #E8E2DA;
            border-radius: 9px;
        }

        /* ── Card divider ── */
        QWidget#CardDivider {
            background-color: #ECEAE5;
        }

        /* ── Typography ── */
        QLabel#TitleLabel {
            font-size: 12pt;
            font-weight: 700;
            color: #1C1A18;
        }
        QLabel#DialogTitle {
            font-size: 16pt;
            font-weight: 700;
            color: #1C1A18;
        }
        QLabel#DialogSubtitle {
            font-size: 10pt;
            color: #8C867F;
        }
        QLabel#DialogBodyLabel {
            font-size: 10pt;
            color: #4A4540;
        }
        QLabel#ToolStatusLabel {
            font-size: 9.5pt;
            color: #5F5952;
        }
        QLabel#DialogIconFallback {
            background-color: #EBF1FC;
            border: 1px solid #C0D3EF;
            border-radius: 12px;
            color: #2F6DC4;
            font-size: 24pt;
            font-weight: 700;
        }
        QLabel#AppHintLabel {
            font-size: 9.5pt;
            color: #96908A;
        }
        QLabel#SectionLabel {
            font-size: 9pt;
            font-weight: 600;
            color: #9B948D;
            letter-spacing: 0.3px;
        }
        QLabel#FieldLabel {
            font-size: 9pt;
            color: #9B948D;
        }
        QLabel#VideoTitleLabel {
            font-size: 14pt;
            font-weight: 600;
            color: #1C1A18;
        }
        QLabel#MetaLabel {
            font-size: 9pt;
            color: #9A948D;
        }
        QLabel#SettingsErrorLabel {
            font-size: 9pt;
            color: #B83838;
        }
        QLabel#SettingsWarningLabel {
            font-size: 9pt;
            color: #9B6A1A;
        }
        QLabel#StatusIcon {
            font-size: 10pt;
            font-weight: 700;
            color: #96908A;
        }
        QLabel#StatusLabel {
            font-size: 9pt;
            color: #7A746E;
        }
        QLabel#CoverLabel {
            border: 1px solid #E2DDD7;
            border-radius: 8px;
            background-color: #EDE9E4;
            color: #A8A29C;
            font-size: 9pt;
        }
        QLabel#CoverLabel[hasImage="false"] {
            border-style: dashed;
            border-color: #D4CFC9;
            background-color: #F2EFEB;
            color: #CAC6C0;
            font-size: 20pt;
        }

        /* ── Inputs ── */
        QLineEdit {
            border: 1px solid #D6D0C9;
            border-radius: 7px;
            background-color: #FAFAF9;
            padding: 8px 10px;
            color: #1C1A18;
            selection-background-color: #3B7DD8;
            selection-color: #FFFFFF;
            min-height: 18px;
        }
        QLineEdit:focus {
            border-color: #3B7DD8;
            background-color: #FFFFFF;
        }
        QLineEdit:disabled {
            background-color: #F0EDE8;
            color: #B4AEA8;
            border-color: #E2DDD7;
        }
        QLineEdit#ReadOnlyPathInput {
            background-color: #F2EFEB;
            color: #4A4540;
            border-color: #E2DDD7;
        }
        QLineEdit#ReadOnlyPathInput:focus {
            border-color: #E2DDD7;
            background-color: #F2EFEB;
        }

        /* ── ComboBox ── */
        QComboBox {
            border: 1px solid #D6D0C9;
            border-radius: 7px;
            background-color: #FAFAF9;
            padding: 0 10px;
            color: #1C1A18;
            min-height: 36px;
        }
        QComboBox:focus {
            border-color: #3B7DD8;
        }
        QComboBox:disabled {
            background-color: #F0EDE8;
            color: #B4AEA8;
            border-color: #E2DDD7;
        }
        QComboBox::drop-down {
            border: none;
            width: 24px;
        }
        QComboBox QAbstractItemView {
            border: 1px solid #D6D0C9;
            border-radius: 6px;
            background-color: #FFFFFF;
            color: #1C1A18;
            selection-background-color: #EBF1FC;
            selection-color: #1C1A18;
            padding: 3px;
            outline: none;
        }

        /* ── Checkboxes ── */
        QCheckBox {
            color: #3B3733;
            spacing: 7px;
        }
        QCheckBox:disabled {
            color: #B4AEA8;
        }

        /* ── Collapsible toggle ── */
        QPushButton#CollapseToggle {
            background: transparent;
            border: none;
            text-align: left;
            padding: 2px 0px;
            color: #6C665F;
            font-size: 9.5pt;
            font-weight: 500;
            min-height: 22px;
        }
        QPushButton#CollapseToggle:hover:enabled {
            color: #2F6DC4;
            background: transparent;
            border: none;
        }
        QPushButton#CollapseToggle:pressed:enabled {
            color: #2158A4;
            background: transparent;
            border: none;
        }

        /* ── Log section toggle ── */
        QPushButton#LogToggle {
            background: transparent;
            border: none;
            text-align: left;
            padding: 4px 2px;
            color: #A4A09A;
            font-size: 9pt;
            font-weight: 400;
            min-height: 24px;
        }
        QPushButton#LogToggle:hover:enabled {
            color: #2F6DC4;
            background: transparent;
            border: none;
        }
        QPushButton#LogToggle:pressed:enabled {
            color: #2158A4;
            background: transparent;
            border: none;
        }

        /* ── Segmented control ── */
        QPushButton#Segment_left,
        QPushButton#Segment_right,
        QPushButton#Segment_mid,
        QPushButton#Segment_only {
            border-style: solid;
            border-color: #D6D0C9;
            border-width: 1px;
            border-radius: 0;
            background-color: #FAFAF9;
            color: #3B3733;
            min-height: 32px;
            padding: 0 14px;
            font-size: 9.5pt;
        }
        QPushButton#Segment_left {
            border-top-left-radius: 7px;
            border-bottom-left-radius: 7px;
            border-right-width: 0;
        }
        QPushButton#Segment_right {
            border-top-right-radius: 7px;
            border-bottom-right-radius: 7px;
        }
        QPushButton#Segment_only {
            border-radius: 7px;
        }
        QPushButton#Segment_left:hover:enabled,
        QPushButton#Segment_right:hover:enabled,
        QPushButton#Segment_mid:hover:enabled,
        QPushButton#Segment_only:hover:enabled {
            background-color: #F0ECE6;
            border-color: #C4BEB6;
        }
        QPushButton#Segment_left:checked,
        QPushButton#Segment_right:checked,
        QPushButton#Segment_mid:checked,
        QPushButton#Segment_only:checked {
            background-color: #2F6DC4;
            border-color: #2F6DC4;
            color: #FFFFFF;
            font-weight: 500;
        }
        QPushButton#Segment_left:hover:checked:enabled,
        QPushButton#Segment_right:hover:checked:enabled,
        QPushButton#Segment_mid:hover:checked:enabled,
        QPushButton#Segment_only:hover:checked:enabled {
            background-color: #2862B4;
            border-color: #2862B4;
        }
        QPushButton#Segment_left:disabled,
        QPushButton#Segment_right:disabled,
        QPushButton#Segment_mid:disabled,
        QPushButton#Segment_only:disabled {
            color: #B4AEA8;
            background-color: #F0EDE8;
            border-color: #E2DDD7;
        }

        /* ── Buttons (base) ── */
        QPushButton {
            min-height: 34px;
            border: 1px solid #D6D0C9;
            border-radius: 7px;
            background-color: #FFFFFF;
            color: #2C2825;
            padding: 0 14px;
        }
        QPushButton:hover:enabled {
            background-color: #F5F1EC;
            border-color: #C4BEB6;
        }
        QPushButton:pressed:enabled {
            background-color: #ECE8E2;
        }
        QPushButton:disabled {
            color: #C0BAB3;
            background-color: #F5F1EC;
            border-color: #E2DDD7;
        }

        /* Fetch info button — light blue accent, first step CTA */
        QPushButton#InfoButton {
            background-color: #EBF1FC;
            border-color: #C0D3EF;
            color: #2F6DC4;
            font-weight: 500;
        }
        QPushButton#InfoButton:hover:enabled {
            background-color: #D8E6F8;
            border-color: #A8C0E8;
        }
        QPushButton#InfoButton:pressed:enabled {
            background-color: #C4D6F4;
            border-color: #8AAEDD;
        }
        QPushButton#InfoButton:disabled {
            background-color: #F0EDE8;
            border-color: #E2DDD7;
            color: #B4AEA8;
        }

        /* Primary download button */
        QPushButton#PrimaryButton {
            background-color: #2F6DC4;
            border-color: #2F6DC4;
            color: #FFFFFF;
            font-weight: 600;
            padding: 0 20px;
            min-height: 36px;
        }
        QPushButton#PrimaryButton:hover:enabled {
            background-color: #2862B4;
            border-color: #2862B4;
        }
        QPushButton#PrimaryButton:pressed:enabled {
            background-color: #2158A4;
            border-color: #2158A4;
        }
        QPushButton#PrimaryButton:disabled {
            background-color: #C0D3EF;
            border-color: #C0D3EF;
            color: #FFFFFF;
        }

        /* Secondary download button */
        QPushButton#SecondaryButton {
            background-color: #F5F1EC;
            border: 1px solid #D6D0C9;
            color: #3B3733;
        }
        QPushButton#SecondaryButton:hover:enabled {
            background-color: #EDE9E3;
            border-color: #C4BEB6;
        }
        QPushButton#SecondaryButton:pressed:enabled {
            background-color: #E4E0D9;
        }
        QPushButton#SecondaryButton:disabled {
            background-color: #F5F1EC;
            color: #C0BAB3;
            border-color: #E2DDD7;
        }

        /* Cancel button — subdued, red-tinted */
        QPushButton#CancelButton {
            background-color: transparent;
            border: 1px solid #E8C8C8;
            color: #B83838;
            padding: 0 12px;
        }
        QPushButton#CancelButton:hover:enabled {
            background-color: #FDF3F3;
            border-color: #CF5050;
        }
        QPushButton#CancelButton:pressed:enabled {
            background-color: #FAE8E8;
        }
        QPushButton#CancelButton:disabled {
            color: #D9BABA;
            border-color: #F0DEDE;
            background-color: transparent;
        }

        /* ── Progress bar ── */
        QProgressBar {
            min-height: 5px;
            max-height: 5px;
            border: none;
            border-radius: 3px;
            background-color: #EAE5DE;
            text-align: center;
            color: transparent;
        }
        QProgressBar::chunk {
            border-radius: 3px;
            background-color: #2F6DC4;
        }

        /* ── Log output ── */
        QPlainTextEdit {
            border: 1px solid #E2DDD7;
            border-radius: 8px;
            background-color: #FAFAF9;
            color: #5C564F;
            font-family: "Consolas", "Courier New", monospace;
            font-size: 9pt;
            padding: 4px;
            selection-background-color: #3B7DD8;
            selection-color: #FFFFFF;
        }

        /* ── Scrollbars ── */
        QScrollBar:vertical {
            width: 7px;
            background: transparent;
            border-radius: 3px;
            margin: 2px;
        }
        QScrollBar::handle:vertical {
            background: #CEC8C0;
            border-radius: 3px;
            min-height: 24px;
        }
        QScrollBar::handle:vertical:hover {
            background: #B8B2A8;
        }
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            height: 0;
        }
        QScrollBar:horizontal {
            height: 7px;
            background: transparent;
            border-radius: 3px;
            margin: 2px;
        }
        QScrollBar::handle:horizontal {
            background: #CEC8C0;
            border-radius: 3px;
            min-width: 24px;
        }
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {
            width: 0;
        }

        /* ── Ghost / utility buttons ── */
        QPushButton#GhostButton {
            background-color: #F8F5F1;
            border: 1px solid #E2DDD7;
            border-radius: 7px;
            color: #7A736C;
            min-height: 34px;
            padding: 0 14px;
            font-size: 9.5pt;
        }
        QPushButton#GhostButton:hover:enabled {
            background-color: #EEE9E3;
            border-color: #C8C2BA;
            color: #5A5450;
        }
        QPushButton#GhostButton:pressed:enabled {
            background-color: #E6E2DC;
        }
        QPushButton#GhostButton:disabled {
            color: #C0BAB3;
            border-color: #ECEAE6;
            background-color: #F5F2EE;
        }
        QPushButton#FieldHelpButton {
            min-width: 24px;
            max-width: 24px;
            min-height: 24px;
            max-height: 24px;
            padding: 0;
            border-radius: 12px;
            background-color: #F8F5F1;
            border: 1px solid #E2DDD7;
            color: #7A736C;
            font-weight: 600;
        }
        QPushButton#FieldHelpButton:hover:enabled {
            background-color: #EBF1FC;
            border-color: #C0D3EF;
            color: #2F6DC4;
        }
        QPushButton#FieldHelpButton:pressed:enabled {
            background-color: #D8E6F8;
        }

        /* ── Log drawer separator ── */
        QWidget#LogSeparator {
            background-color: #E8E4DE;
        }

        /* ── Dialogs (About, Cookie Help, Welcome) ── */
        QLabel#DialogIconFallback {
            background-color: #2F6DC4;
            border-radius: 10px;
            color: #FFFFFF;
            font-size: 22pt;
            font-weight: 700;
        }
        QLabel#DialogTitle {
            font-size: 14pt;
            font-weight: 700;
            color: #1C1A18;
        }
        QLabel#DialogSubtitle {
            font-size: 9.5pt;
            color: #9B948D;
        }
        QLabel#DialogBodyLabel {
            font-size: 10pt;
            color: #3B3733;
        }
        QLabel#ToolStatusLabel {
            font-size: 9.5pt;
            color: #3B3733;
        }
        QFrame#CookieWarningBox {
            background-color: #F5F2EE;
            border: 1px solid #E8E4DE;
            border-radius: 7px;
        }

        /* ── Settings Dialog ── */
        QWidget#SettingsSectionBand {
            background-color: #EDEAE5;
        }
        QLabel#SettingsSectionTitle {
            font-size: 9pt;
            font-weight: 600;
            color: #5C5651;
            background: transparent;
        }
        QLabel#SettingsDialogTitle {
            font-size: 14pt;
            font-weight: 700;
            color: #1C1A18;
        }
        QLabel#SettingsDialogSubtitle {
            font-size: 9.5pt;
            color: #9B948D;
        }
        QLabel#SettingsHelperText {
            font-size: 9pt;
            color: #9B948D;
        }
        QLabel#SettingsErrorLabel {
            font-size: 9pt;
            color: #B83838;
        }
        QLabel#SettingsWarningLabel {
            font-size: 9pt;
            color: #C07830;
        }
        QLineEdit#ReadOnlyPathInput {
            background-color: #F2EFEB;
            color: #4A4540;
            border-color: #E2DDD7;
        }
        QLineEdit#ReadOnlyPathInput:focus {
            border-color: #E2DDD7;
            background-color: #F2EFEB;
        }

        /* ── Toast ── */
        QWidget#Toast {
            background-color: #FFFFFF;
            border: 1px solid #DEDAD4;
            border-radius: 10px;
        }
        QLabel#ToastCheck {
            font-size: 16pt;
            font-weight: 600;
            color: #2F6DC4;
            background: transparent;
            padding: 1px 0 0 0;
        }
        QLabel#ToastMessage {
            font-size: 9.5pt;
            color: #4A4540;
            background: transparent;
        }
        QPushButton#ToastAction {
            background-color: #EBF1FC;
            border: 1px solid #C0D3EF;
            border-radius: 6px;
            color: #2F6DC4;
            font-size: 9pt;
            font-weight: 500;
            padding: 4px 14px;
            min-height: 28px;
        }
        QPushButton#ToastAction:hover:enabled {
            background-color: #D8E6F8;
            border-color: #A8C0E8;
        }
        QPushButton#ToastAction:pressed:enabled {
            background-color: #C4D6F4;
        }
    """
