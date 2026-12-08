"""Reusable CareBloom UI components with tone-matched icons and row-diff HistoryList (E-NEW-12)."""
from datetime import datetime, timezone

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


def label(text="", role=None):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setWordWrap(True)
    if role:
        item.setProperty("role", role)
    item.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return item


def button(text, *, primary=False):
    item = QPushButton(text)
    item.setMinimumHeight(52)
    item.setCursor(Qt.PointingHandCursor)
    item.setAccessibleName(text)
    if primary:
        item.setProperty("role", "primary")
    return item


def panel(role="panel"):
    widget = QFrame()
    widget.setProperty("role", role)
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(20, 16, 20, 16)
    layout.setSpacing(8)
    return widget, layout


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        if item.layout():
            clear_layout(item.layout())


def local_time(value, *, date=True):
    if value is None:
        return "未知"
    return datetime.fromtimestamp(value, timezone.utc).astimezone().strftime("%m月%d日 %H:%M:%S" if date else "%H:%M:%S")


def duration(value):
    if value is None:
        return "未知"
    return f"{int(value) // 60}分{int(value) % 60:02}秒"


SHAPES = {
    "leaf": '<path d="M8 38C5 16 24 7 49 9c0 24-8 42-31 38M10 50 37 23M23 35v-9M25 34h10"/>',
    "normal": '<circle cx="32" cy="32" r="24"/><path d="m19 32 9 9 18-20"/>',
    "watering": '<path d="M32 7C24 20 13 29 13 40a19 19 0 0 0 38 0C51 29 40 20 32 7Z"/><path d="M22 40a10 10 0 0 0 10 10"/>',
    "cold": '<path d="M32 7v50M11 20l42 24M11 44l42-24M25 12l7 7 7-7M25 52l7-7 7 7"/>',
    "hot": '<circle cx="32" cy="32" r="13"/><path d="M32 5v7M32 52v7M5 32h7M52 32h7M13 13l5 5M46 46l5 5M13 51l5-5M46 18l5-5"/>',
    "fault": '<path d="m32 8 25 45H7Z"/><path d="M32 24v13M32 44v1"/>',
    "offline": '<path d="M8 21a37 37 0 0 1 43 0M18 32a22 22 0 0 1 25 0M27 43a8 8 0 0 1 10 0M8 7l48 48"/>',
    "clock": '<circle cx="32" cy="32" r="24"/><path d="M32 17v17l12 7"/>',
}

TONE_ICON_COLORS = {
    "normal": "#356349",
    "cold": "#2A5C8A",
    "hot": "#9C5B15",
    "fault": "#A94D36",
    "offline": "#56675A",
}


def icon_pixmap(name, color="#356349", size=64):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><g fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{SHAPES.get(name, SHAPES["normal"])}</g></svg>'
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def app_icon():
    return QIcon(icon_pixmap("leaf", size=256))


class HistoryList(QWidget):
    """Row-diffing history list that reuses QWidget rows instead of thrashing the DOM on 5s refresh (E-NEW-12)."""

    def __init__(self, empty_text):
        super().__init__()
        self.empty_text = empty_text
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(16)
        self._empty_label = label(self.empty_text, "secondary")
        self.layout.addWidget(self._empty_label)
        self._pool: list[tuple[QWidget, QLabel, QLabel, QLabel]] = []
        self._last_rows: list[tuple[str, str, str]] | None = None

    def set_rows(self, rows):
        normalized = [(str(t), str(b), str(f or "")) for t, b, f in rows]
        if normalized == self._last_rows:
            return
        self._last_rows = normalized
        if not normalized:
            self._empty_label.show()
            for container, _h, _b, _f in self._pool:
                container.hide()
            return
        self._empty_label.hide()
        while len(self._pool) < len(normalized):
            item = QWidget()
            v = QVBoxLayout(item)
            v.setContentsMargins(0, 4, 0, 12)
            v.setSpacing(6)
            h_lbl = label("")
            h_lbl.setStyleSheet("font-weight:600;")
            b_lbl = label("")
            f_lbl = label("", "secondary")
            v.addWidget(h_lbl)
            v.addWidget(b_lbl)
            v.addWidget(f_lbl)
            self.layout.addWidget(item)
            self._pool.append((item, h_lbl, b_lbl, f_lbl))
        for idx, (title, body, foot) in enumerate(normalized):
            container, h_lbl, b_lbl, f_lbl = self._pool[idx]
            h_lbl.setText(title)
            b_lbl.setText(body)
            f_lbl.setText(foot)
            f_lbl.setVisible(bool(foot))
            container.show()
        for idx in range(len(normalized), len(self._pool)):
            self._pool[idx][0].hide()


class Pager(QWidget):
    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        self.previous = button("上一页")
        self.next = button("下一页")
        self.info = label("每页最多100条", "secondary")
        layout.addWidget(self.previous)
        layout.addWidget(self.info, 1)
        layout.addWidget(self.next)
        self.previous.setEnabled(False)
        self.next.setEnabled(False)
