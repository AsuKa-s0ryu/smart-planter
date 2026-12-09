"""Reusable CareBloom V3.2 UI components with tactile ripple buttons, rounded accent pills, vector glyphs & A3/A4 timeline cards."""
from datetime import datetime, timezone

from PySide6.QtCore import QByteArray, QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ui.assets import asset_pixmap, raw_pixmap
from ui.theme import repolish


class TactileCeramicButton(QPushButton):
    """QPushButton with layered glass top specular rim and gentle click ripple (P.p #19 触点涟漪).

    Automatically honors MainWindow.reduce_motion or explicit set_reduce_motion(True) with zero timers at rest.
    """

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self._reduce_motion = False
        self._ripple_center = QPointF(-1.0, -1.0)
        self._ripple_progress = 1.0
        self._ripple_anim = QVariantAnimation(self)
        self._ripple_anim.setDuration(290)
        self._ripple_anim.setStartValue(0.0)
        self._ripple_anim.setEndValue(1.0)
        self._ripple_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ripple_anim.valueChanged.connect(self._on_ripple)

    def set_reduce_motion(self, enabled: bool) -> None:
        self._reduce_motion = bool(enabled)
        if self._reduce_motion and self._ripple_anim.state() == QVariantAnimation.State.Running:
            self._ripple_anim.stop()
            self._ripple_progress = 1.0
            self.update()

    def _is_motion_reduced(self) -> bool:
        if self._reduce_motion:
            return True
        win = self.window()
        return bool(win is not None and getattr(win, "reduce_motion", False))

    def _on_ripple(self, val) -> None:
        self._ripple_progress = float(val)
        self.update()

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.isEnabled()
            and not self._is_motion_reduced()
            and self.isVisible()
        ):
            self._ripple_center = event.position()
            self._ripple_progress = 0.0
            self._ripple_anim.stop()
            self._ripple_anim.start()
        super().mousePressEvent(event)

    def hideEvent(self, event) -> None:
        self._ripple_anim.stop()
        self._ripple_progress = 1.0
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        w, h = float(self.width()), float(self.height())
        if w <= 8.0 or h <= 8.0:
            return
        role = self.property("role") or ""
        radius = min(h * 0.5, 23.0 if role in ("navPill", "utilPill", "primary", "") else (20.0 if role == "keycap" else 18.0))
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), max(4.0, radius - 1.0), max(4.0, radius - 1.0))
        p.setClipPath(clip)

        # Subtle layered-glass top specular bevel (费纸张 step ④ 亮边)
        if self.isEnabled():
            dark_fill = self.isChecked() and role in ("navPill", "chipPill", "keycap", "iconCircle") or role == "primary"
            lip_alpha = 72 if dark_fill else 185
            lip = QLinearGradient(0, 1.0, 0, min(14.0, h * 0.35))
            lip.setColorAt(0.0, QColor(255, 255, 255, lip_alpha))
            lip.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(lip)
            p.drawRect(QRectF(0.0, 0.0, w, min(14.0, h * 0.35)))

        # Calm expanding tactile click ripple (P.p #19 触点涟漪)
        if self._ripple_progress < 1.0 and self._ripple_center.x() >= 0.0:
            max_r = max(w, h) * 0.85
            cur_r = 6.0 + self._ripple_progress * max_r
            alpha = int(56 * (1.0 - self._ripple_progress))
            accent = self.property("accent") or ""
            dark_fill = (self.isChecked() and role in ("navPill", "chipPill", "keycap")) or role == "primary"
            if dark_fill:
                rc = QColor(255, 255, 255, alpha)
            elif accent == "amber":
                rc = QColor(223, 141, 56, alpha)
            else:
                rc = QColor(46, 115, 81, alpha)
            grad = QRadialGradient(self._ripple_center, cur_r)
            grad.setColorAt(0.0, QColor(rc.red(), rc.green(), rc.blue(), int(alpha * 0.35)))
            grad.setColorAt(0.75, rc)
            grad.setColorAt(1.0, QColor(rc.red(), rc.green(), rc.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawEllipse(self._ripple_center, cur_r, cur_r)
        p.end()


def label(text="", role=None):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setWordWrap(True)
    if role:
        item.setProperty("role", role)
    item.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return item


def button(text, *, primary=False, role=None):
    item = TactileCeramicButton(text)
    item.setMinimumHeight(48)
    item.setCursor(Qt.PointingHandCursor)
    item.setAccessibleName(text)
    if role:
        item.setProperty("role", role)
    elif primary:
        item.setProperty("role", "primary")
    return item


def panel(role="panel"):
    widget = QFrame()
    widget.setProperty("role", role)
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(20, 16, 20, 16)
    layout.setSpacing(10)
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
    "pause": '<line x1="22" y1="14" x2="22" y2="50" stroke-width="5"/><line x1="42" y1="14" x2="42" y2="50" stroke-width="5"/>',
    "play": '<polygon points="21,14 49,32 21,50" fill="currentColor" stroke-width="4"/>',
    "pin": '<path d="M22 12h20l-4 14 8 8H18l8-8-4-14zM32 34v18" stroke-width="4"/>',
    "chevron_up": '<polyline points="16,40 32,24 48,40" stroke-width="5"/>',
    "chevron_down": '<polyline points="16,24 32,40 48,24" stroke-width="5"/>',
    "chevron_right": '<polyline points="24,16 40,32 24,48" stroke-width="5"/>',
    "refresh": '<path d="M50 32a18 18 0 1 1-5.3-12.7L50 24M50 12v12H38" stroke-width="4.5"/>',
    "download": '<path d="M32 12v30M20 30l12 12 12-12M14 52h36" stroke-width="4.8"/>',
    "check_filled": '<circle cx="32" cy="32" r="26" fill="currentColor" stroke="none"/><path d="m20 33 8 8 16-18" stroke="#FFFFFF" stroke-width="5.5"/>',
    "monitor": '<rect x="8" y="12" width="48" height="32" rx="5" stroke-width="4.2"/><line x1="22" y1="54" x2="42" y2="54" stroke-width="4.5"/><line x1="32" y1="44" x2="32" y2="54" stroke-width="4.5"/>',
}

TONE_ICON_COLORS = {
    "normal": "#2E7351",
    "cold": "#235480",
    "hot": "#8E4F0E",
    "fault": "#B4442E",
    "offline": "#5D6E62",
}

STRIPE_COLORS = {
    "normal": "#38915E",
    "cold": "#49A0DC",
    "hot": "#E5A037",
    "fault": "#D66045",
    "offline": "#8D978F",
    "cleared": "#49A0DC",
}


def icon_pixmap(name, color="#2E7351", size=64):
    shape = SHAPES.get(name, SHAPES["normal"]).replace("currentColor", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<g fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
        f'{shape}</g></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def glyph_icon(name, color="#2A4336", size=18):
    return QIcon(icon_pixmap(name, color=color, size=size * 2))


def app_icon():
    px = raw_pixmap("plant_calm")
    if not px.isNull():
        return QIcon(px.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    return QIcon(icon_pixmap("leaf", size=256))


class HistoryList(QWidget):
    """Porcelain timeline cards with standalone rounded vertical colored pill bars (matches A3 & A4 1:1!)."""

    def __init__(self, empty_text, *, inline_rows: bool = False):
        super().__init__()
        self.empty_text = empty_text
        self._inline_rows = bool(inline_rows)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(8 if inline_rows else 10)
        self._empty_label = label(self.empty_text, "secondary")
        self._empty_label.setStyleSheet("padding: 12px 6px; color: #6B7B70; font-size: 15px;")
        self.layout.addWidget(self._empty_label)
        self._pool: list[tuple[QFrame, QFrame, QLabel, QLabel, QLabel, QLabel, QLabel]] = []
        self._last_rows: list[tuple[str, str, str, str, str, str]] | None = None

    def set_rows(self, rows):
        normalized = []
        for entry in rows:
            t = str(entry[0])
            b = str(entry[1])
            f = str(entry[2] or "")
            tone = str(entry[3] or "normal") if len(entry) >= 4 else "normal"
            badge = str(entry[4] or "") if len(entry) >= 5 else ""
            ico = str(entry[5] or "") if len(entry) >= 6 else ""
            normalized.append((t, b, f, tone, badge, ico))
        if normalized == self._last_rows:
            return
        self._last_rows = normalized
        if not normalized:
            self._empty_label.show()
            for row_widgets in self._pool:
                row_widgets[0].hide()
            return
        self._empty_label.hide()
        while len(self._pool) < len(normalized):
            card = QFrame()
            card.setProperty("role", "timelineCard")
            outer = QHBoxLayout(card)
            outer.setContentsMargins(14, 10 if self._inline_rows else 12, 16, 10 if self._inline_rows else 12)
            outer.setSpacing(12)

            # Standalone thick rounded vertical pill bar (matches A3 & A4!)
            bar = QFrame()
            bar.setFixedSize(9, 28 if self._inline_rows else 42)
            bar.setStyleSheet("background: #38915E; border-radius: 4.5px;")
            outer.addWidget(bar, 0, Qt.AlignmentFlag.AlignVCenter)

            ico_lbl = QLabel()
            ico_lbl.setFixedSize(28 if self._inline_rows else 32, 28 if self._inline_rows else 32)
            ico_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ico_lbl.hide()
            outer.addWidget(ico_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

            if self._inline_rows:
                # A3 single-line clean horizontal strip: Time·Source | Duration·Reason | Temp·ADC | Badge
                h_lbl = label("")
                h_lbl.setWordWrap(False)
                h_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #1C3125;")
                b_lbl = label("")
                b_lbl.setStyleSheet("font-size: 15px; color: #3D5245;")
                f_lbl = label("", "secondary")
                f_lbl.setWordWrap(False)
                f_lbl.setStyleSheet("font-size: 15px; font-weight: 600; color: #2D4336;")
                outer.addWidget(h_lbl, 0)
                d1 = QFrame()
                d1.setFrameShape(QFrame.Shape.VLine)
                d1.setFixedHeight(18)
                d1.setStyleSheet("color: #DDD4C4;")
                outer.addWidget(d1)
                outer.addWidget(b_lbl, 1)
                d2 = QFrame()
                d2.setFrameShape(QFrame.Shape.VLine)
                d2.setFixedHeight(18)
                d2.setStyleSheet("color: #DDD4C4;")
                outer.addWidget(d2)
                outer.addWidget(f_lbl, 0)
            else:
                mid = QVBoxLayout()
                mid.setSpacing(3)
                h_lbl = label("")
                h_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #1C3125;")
                b_lbl = label("")
                b_lbl.setStyleSheet("font-size: 15px; color: #3D5245;")
                f_lbl = label("", "caption")
                mid.addWidget(h_lbl)
                mid.addWidget(b_lbl)
                mid.addWidget(f_lbl)
                outer.addLayout(mid, 1)

            badge_lbl = label("", "caption")
            badge_lbl.setWordWrap(False)
            badge_lbl.setProperty("pill", True)
            badge_lbl.hide()
            outer.addWidget(badge_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

            self.layout.addWidget(card)
            self._pool.append((card, bar, ico_lbl, h_lbl, b_lbl, f_lbl, badge_lbl))

        for idx, (title, body, foot, tone, badge, ico) in enumerate(normalized):
            card, bar, ico_lbl, h_lbl, b_lbl, f_lbl, badge_lbl = self._pool[idx]
            stripe = STRIPE_COLORS.get(tone, "#38915E")
            bar.setStyleSheet(f"background: {stripe}; border-radius: 4.5px;")
            if ico and not self._inline_rows:
                px = asset_pixmap(ico, 30)
                if not px.isNull():
                    ico_lbl.setPixmap(px)
                    ico_lbl.show()
                else:
                    ico_lbl.hide()
            else:
                ico_lbl.hide()
            h_lbl.setText(title)
            b_lbl.setText(body)
            f_lbl.setText(foot)
            f_lbl.setVisible(bool(foot))
            if badge:
                badge_lbl.setText(badge)
                pill_tone = "normal" if badge == "记录完整" else ("cold" if tone == "cleared" else tone)
                badge_lbl.setProperty("tone", pill_tone)
                repolish(badge_lbl)
                badge_lbl.show()
            else:
                badge_lbl.hide()
            card.show()
        for idx in range(len(normalized), len(self._pool)):
            self._pool[idx][0].hide()


class Pager(QWidget):
    def __init__(self, *, compact: bool = False):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0 if compact else 6, 0, 0)
        layout.setSpacing(8)
        self.previous = button("‹ 上一页", role="utilPill")
        self.next = button("下一页 ›", role="utilPill")
        self.info = label("每页最多100条", "caption")
        self.info.setWordWrap(False)
        self.info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if compact:
            self.previous.setMinimumHeight(38)
            self.next.setMinimumHeight(38)
            self.info.hide()
            layout.addWidget(self.previous)
            layout.addWidget(self.next)
        else:
            layout.addWidget(self.previous)
            layout.addWidget(self.info, 1)
            layout.addWidget(self.next)
        self.previous.setEnabled(False)
        self.next.setEnabled(False)
