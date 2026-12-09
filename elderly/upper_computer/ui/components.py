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
    "chevrons_left": '<polyline points="32,16 16,32 32,48" stroke-width="5"/><polyline points="48,16 32,32 48,48" stroke-width="5"/>',
    "chevrons_right": '<polyline points="16,16 32,32 16,48" stroke-width="5"/><polyline points="32,16 48,32 32,48" stroke-width="5"/>',
    "refresh": '<path d="M50 32a18 18 0 1 1-5.3-12.7L50 24M50 12v12H38" stroke-width="4.5"/>',
    "download": '<path d="M32 12v30M20 30l12 12 12-12M14 52h36" stroke-width="4.8"/>',
    "check_filled": '<circle cx="32" cy="32" r="26" fill="currentColor" stroke="none"/><path d="m20 33 8 8 16-18" stroke="#FFFFFF" stroke-width="5.5"/>',
    "check_outline": '<path d="m15 33 11 11 23-24" stroke-width="5.5"/>',
    "monitor": '<rect x="8" y="12" width="48" height="32" rx="5" stroke-width="4.2"/><line x1="22" y1="54" x2="42" y2="54" stroke-width="4.5"/><line x1="32" y1="44" x2="32" y2="54" stroke-width="4.5"/>',
    "wifi": '<path d="M10 25a32 32 0 0 1 44 0M18 35a20 20 0 0 1 28 0M26 45a9 9 0 0 1 12 0" stroke-width="4.8"/><circle cx="32" cy="53" r="3.5" fill="currentColor" stroke="none"/>',
    "bluetooth": '<path d="m20 20 24 24-12 12V8l12 12-24 24" stroke-width="4.5"/>',
    "home_line": '<path d="M10 30 32 11l22 19v22a4 4 0 0 1-4 4H14a4 4 0 0 1-4-4Z" stroke-width="4.2"/><path d="M25 56V38h14v18" stroke-width="4.2"/>',
    "calendar_line": '<rect x="10" y="14" width="44" height="40" rx="6" stroke-width="4.2"/><line x1="10" y1="26" x2="54" y2="26" stroke-width="4"/><line x1="22" y1="8" x2="22" y2="18" stroke-width="4.2"/><line x1="42" y1="8" x2="42" y2="18" stroke-width="4.2"/><path d="m24 40 5 5 11-11" stroke-width="4.2"/>',
    "bell_line": '<path d="M18 26a14 14 0 0 1 28 0c0 12 5 16 5 16H13s5-4 5-16Z" stroke-width="4.2"/><path d="M26 48a6 6 0 0 0 12 0" stroke-width="4.2"/>',
    "help_line": '<circle cx="32" cy="32" r="24" stroke-width="4.2"/><path d="M24 24a8 8 0 0 1 15 3c0 5-7 6-7 11" stroke-width="4.2"/><circle cx="32" cy="46" r="2.2" fill="currentColor" stroke="none"/>',
    "wind": '<path d="M8 24h30a7 7 0 1 0-7-7M8 34h40a7 7 0 1 1-7 7M8 44h22a6 6 0 1 1-6 6" stroke-width="4.2"/>',
    "activity": '<polyline points="6,34 18,34 25,14 35,50 42,28 58,28" stroke-width="4.5"/>',
    "trend": '<polyline points="8,44 22,30 34,38 54,18" stroke-width="4.5"/><polyline points="42,18 54,18 54,30" stroke-width="4.5"/>',
    "thermo_line": '<path d="M38 35V14a6 6 0 0 0-12 0v21a12 12 0 1 0 12 0Z" stroke-width="4.2"/><circle cx="32" cy="44" r="4.5" fill="currentColor" stroke="none"/>',
    "chip_line": '<rect x="18" y="18" width="28" height="28" rx="4" stroke-width="4"/><path d="M24 8v10M32 8v10M40 8v10M24 46v10M32 46v10M40 46v10M8 24h10M8 32h10M8 40h10M46 24h10M46 32h10M46 40h10" stroke-width="3.6"/>',
    "volume_on": '<path d="M12 25h10l14-11v36L22 39H12Z" stroke-width="4.2"/><path d="M44 23a12 12 0 0 1 0 18M50 17a20 20 0 0 1 0 30" stroke-width="4"/>',
    "volume_mute": '<path d="M12 25h10l14-11v36L22 39H12Z" stroke-width="4.2"/><line x1="44" y1="24" x2="56" y2="40" stroke-width="4.2"/><line x1="56" y1="24" x2="44" y2="40" stroke-width="4.2"/>',
    "list_doc": '<rect x="12" y="10" width="40" height="44" rx="6" stroke-width="4"/><line x1="22" y1="23" x2="42" y2="23" stroke-width="4"/><line x1="22" y1="33" x2="42" y2="33" stroke-width="4"/><line x1="22" y1="43" x2="34" y2="43" stroke-width="4"/>',
    "gear": '<circle cx="32" cy="32" r="9" stroke-width="4.2"/><path d="M32 8v7M32 49v7M8 32h7M49 32h7M15 15l5 5M44 44l5 5M49 15l-5 5M20 44l-5 5" stroke-width="4.4"/>',
    "search_zoom": '<circle cx="28" cy="28" r="16" stroke-width="4.5"/><line x1="40" y1="40" x2="54" y2="54" stroke-width="5"/>',
    "back_arrow": '<path d="M22 18 10 30l12 12" stroke-width="4.8"/><path d="M12 30h28a14 14 0 0 1 0 28h-6" stroke-width="4.5"/>',
    "sparkle": '<path d="M32 8l5 16 16 5-16 5-5 16-5-16-16-5 16-5Z" fill="currentColor" stroke="none"/>',
    "info_circle": '<circle cx="32" cy="32" r="24" stroke-width="4"/><line x1="32" y1="28" x2="32" y2="44" stroke-width="4.5"/><circle cx="32" cy="20" r="2.5" fill="currentColor" stroke="none"/>',
    "unlink": '<path d="M26 38 18 46a8 8 0 0 1-11-11l8-8M38 26l8-8a8 8 0 0 1 11 11l-8 8" stroke-width="4.4"/><line x1="22" y1="22" x2="42" y2="42" stroke-width="4.2"/>',
}

TONE_ICON_COLORS = {
    "normal": "#0FA968",
    "cold": "#1F74BA",
    "hot": "#DF7A28",
    "fault": "#D94A4A",
    "offline": "#627A73",
}

STRIPE_COLORS = {
    "normal": "#0FCF66",
    "cold": "#45A5E8",
    "hot": "#F58652",
    "fault": "#EE5D59",
    "offline": "#8EA59F",
    "cleared": "#3EC2A8",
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
    for key in ("v4_plant_bloom", "plant_calm"):
        px = raw_pixmap(key)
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
        self._empty_label.setStyleSheet("padding: 12px 6px; color: #4A6A62; font-size: 14px;")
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
            outer.setContentsMargins(14, 9 if self._inline_rows else 12, 14, 9 if self._inline_rows else 12)
            outer.setSpacing(12)

            # Standalone thick rounded vertical pill bar (matches V4-2!)
            bar = QFrame()
            bar.setFixedSize(8, 26 if self._inline_rows else 40)
            bar.setStyleSheet("background: #0FCF66; border-radius: 4px;")
            outer.addWidget(bar, 0, Qt.AlignmentFlag.AlignVCenter)

            ico_lbl = QLabel()
            ico_lbl.setFixedSize(26 if self._inline_rows else 32, 26 if self._inline_rows else 32)
            ico_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ico_lbl.hide()
            outer.addWidget(ico_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

            if self._inline_rows:
                # V4-2 single-line translucent strip: Time·Source | Duration·Reason | Temp·ADC | ✔ 记录完整
                h_lbl = label("")
                h_lbl.setWordWrap(False)
                h_lbl.setStyleSheet("font-size: 15px; font-weight: 800; color: #0F2B23;")
                b_lbl = label("")
                b_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #36574E;")
                f_lbl = label("", "secondary")
                f_lbl.setWordWrap(False)
                f_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #124B3B;")
                outer.addWidget(h_lbl, 0)
                d1 = QFrame()
                d1.setFrameShape(QFrame.Shape.VLine)
                d1.setFixedHeight(16)
                d1.setStyleSheet("color: rgba(150, 195, 185, 160);")
                outer.addWidget(d1)
                outer.addWidget(b_lbl, 1)
                d2 = QFrame()
                d2.setFrameShape(QFrame.Shape.VLine)
                d2.setFixedHeight(16)
                d2.setStyleSheet("color: rgba(150, 195, 185, 160);")
                outer.addWidget(d2)
                outer.addWidget(f_lbl, 0)
            else:
                mid = QVBoxLayout()
                mid.setSpacing(3)
                h_lbl = label("")
                h_lbl.setStyleSheet("font-size: 16px; font-weight: 800; color: #0F2B23;")
                b_lbl = label("")
                b_lbl.setStyleSheet("font-size: 14px; color: #36574E;")
                f_lbl = label("", "caption")
                mid.addWidget(h_lbl)
                mid.addWidget(b_lbl)
                mid.addWidget(f_lbl)
                outer.addLayout(mid, 1)

            badge_wrap = QFrame()
            badge_wrap.setProperty("pill", True)
            bw_l = QHBoxLayout(badge_wrap)
            bw_l.setContentsMargins(9, 3, 11, 3)
            bw_l.setSpacing(5)
            badge_ico = QLabel()
            badge_ico.setFixedSize(15, 15)
            badge_ico.setPixmap(icon_pixmap("check_filled", color="#12B86A", size=15))
            badge_ico.hide()
            badge_lbl = label("", "caption")
            badge_lbl.setWordWrap(False)
            badge_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #0E5C3E; background: transparent;")
            bw_l.addWidget(badge_ico)
            bw_l.addWidget(badge_lbl)
            badge_wrap.hide()
            outer.addWidget(badge_wrap, 0, Qt.AlignmentFlag.AlignVCenter)

            self.layout.addWidget(card)
            self._pool.append((card, bar, ico_lbl, h_lbl, b_lbl, f_lbl, badge_wrap, badge_ico, badge_lbl))

        for idx, (title, body, foot, tone, badge, ico) in enumerate(normalized):
            card, bar, ico_lbl, h_lbl, b_lbl, f_lbl, badge_wrap, badge_ico, badge_lbl = self._pool[idx]
            stripe = STRIPE_COLORS.get(tone, "#0FCF66")
            bar.setStyleSheet(f"background: {stripe}; border-radius: 4px;")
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
                is_complete = badge == "记录完整"
                badge_ico.setVisible(is_complete)
                badge_lbl.setText(badge)
                pill_tone = "normal" if is_complete else ("cold" if tone == "cleared" else tone)
                fg_map = {
                    "normal": "#0E5C3E",
                    "aqua": "#0A5D68",
                    "cold": "#164F84",
                    "hot": "#9E4315",
                    "fault": "#A62830",
                    "offline": "#4A615A",
                }
                badge_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {fg_map.get(pill_tone, '#0E5C3E')}; background: transparent;")
                badge_wrap.setProperty("tone", pill_tone)
                repolish(badge_wrap)
                badge_wrap.show()
            else:
                badge_wrap.hide()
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
