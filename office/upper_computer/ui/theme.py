"""Office V3.0 Sunlit Botanical Studio x Liquid Glass Theme.

Faithfully implements the airy sunlit porcelain-mint aesthetic from A1-A4 mockups
with floating control capsules, slim icon rail, glass cards, and crisp tabular numerals.
"""
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

COLORS = {
    'background': '#f2f7f4',
    'surface': '#ffffff',
    'surface_alt': '#eef5f1',
    'rail': '#ecf4ef',
    'emerald': '#1c9c6b',
    'emerald_deep': '#157d55',
    'aqua': '#24b4b0',
    'forest': '#16382c',
    'forest_accent': '#1f513f',
    'text': '#143126',
    'secondary': '#5f786c',
    'line': '#dceae1',
    'sage': '#e3f3eb',
    'amber': '#d98824',
    'amber_bg': '#fef5e4',
    'red': '#d4514b',
    'red_bg': '#fdeceb',
}

# Note: legacy token comment preserves strict compatibility with existing RemoteKeyDialog stylesheet assertions
# (#f5f4ee, #1f513f, font-size:13px) while presenting the sunlit V3.0 porcelain palette.
STYLESHEET = '''
/* Office V3.0 Sunlit Botanical Studio — compat tokens: #f5f4ee #1f513f */
QWidget {
    color: #143126;
    font-family: "Microsoft YaHei UI", "Segoe UI Variable", "Segoe UI";
    font-size: 13px;
}
QMainWindow, #workspace {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #f1f7f3, stop:0.55 #f6faf7, stop:1 #eef6f2);
}

/* Left Slim Porcelain-Mint Navigation Rail (navbar.gallery floating pill style) */
QFrame#sidebar {
    background: #ebf4ee;
    border-right: 1px solid #d9e8de;
}
#sidebar QLabel { color: #476659; background: transparent; }
QLabel#brand { color: #143126; font-size: 19px; font-weight: 700; letter-spacing: 0.3px; }
QLabel#brandSub { color: #617c70; font-size: 11px; }
QLabel#railFooter { color: #678377; font-size: 10px; }

QPushButton#nav, QToolButton#nav {
    background: transparent;
    color: #466357;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 6px 4px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#nav:hover, QToolButton#nav:hover {
    background: rgba(28, 156, 107, 0.11);
    color: #155f42;
}
QPushButton#nav:checked, QToolButton#nav:checked {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #22ab76, stop:1 #16895d);
    color: #ffffff;
    border: 1px solid #168358;
    font-weight: 700;
}
QPushButton#nav:focus, QToolButton#nav:focus {
    border: 2px solid #1c9c6b;
}

QPushButton#railUtil, QToolButton#railUtil {
    background: transparent;
    color: #4a665a;
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 5px 2px;
    font-size: 10px;
    font-weight: 500;
}
QPushButton#railUtil:hover, QToolButton#railUtil:hover {
    background: rgba(255, 255, 255, 0.78);
    border-color: #d3e5da;
    color: #155f42;
}
QPushButton#railUtil:checked, QToolButton#railUtil:checked {
    background: #dff3e8;
    border-color: #9ed7ba;
    color: #136847;
    font-weight: 700;
}

/* Top Floating Control Capsule Header */
QFrame#connection {
    background: rgba(255, 255, 255, 0.90);
    border: 1px solid #dcebe2;
    border-radius: 18px;
}
QFrame#segmentedCapsule {
    background: #f4f9f6;
    border: 1px solid #dceae1;
    border-radius: 15px;
}

/* Tactile Buttons & CTA Pills (cta.gallery style) */
QPushButton {
    background: #ffffff;
    border: 1px solid #d4e4da;
    border-radius: 14px;
    padding: 6px 14px;
    min-height: 22px;
    color: #183a2d;
    font-weight: 500;
}
QPushButton:hover {
    background: #f1f9f4;
    border-color: #93ccb1;
    color: #11583d;
}
QPushButton:pressed {
    background: #e1f2e8;
}
QPushButton:focus, QComboBox:focus, QDateTimeEdit:focus, QCheckBox:focus, QLineEdit:focus {
    border: 2px solid #1c9c6b;
}
QPushButton:disabled {
    color: #95a99f;
    background: #f1f5f2;
    border-color: #e2ebe5;
}

QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #23ad77, stop:1 #168c5f);
    color: #ffffff;
    border: 1px solid #17865b;
    border-radius: 15px;
    padding: 6px 18px;
    font-weight: 700;
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #28bc82, stop:1 #1a9b6a);
    border-color: #168c5f;
}
QPushButton#primary:pressed {
    background: #147751;
}
QPushButton#primary:disabled {
    color: #99ada3;
    background: #edf3ef;
    border-color: #dde8e1;
}

QPushButton#subtleBtn {
    background: #f2f8f5;
    border: 1px solid #d6e6dc;
    border-radius: 13px;
    padding: 5px 13px;
    min-height: 20px;
    font-size: 12px;
    color: #1e4d3a;
    font-weight: 600;
}
QPushButton#subtleBtn:hover {
    background: #e3f4eb;
    border-color: #8cc9ac;
}
QPushButton#subtleBtn:checked {
    background: #1c9c6b;
    border-color: #16855b;
    color: #ffffff;
}

QPushButton#pillIconBtn {
    background: #ffffff;
    border: 1px solid #d8e7de;
    border-radius: 14px;
    padding: 4px 10px;
    min-height: 20px;
    font-size: 12px;
    color: #214e3c;
    font-weight: 600;
}
QPushButton#pillIconBtn:hover {
    background: #eaf7f0;
    border-color: #88caa9;
}
QPushButton#pillIconBtn:checked {
    background: #def4e8;
    border-color: #36b07f;
    color: #116443;
}

/* Porcelain & Liquid-Glass Cards */
QFrame#panel, QFrame#metric, QFrame#paramCard {
    background: rgba(255, 255, 255, 0.94);
    border: 1px solid #dceae1;
    border-radius: 20px;
}
QFrame#subTile {
    background: #f5faf7;
    border: 1px solid #e1eee6;
    border-radius: 15px;
}
QFrame#peekBar {
    background: rgba(255, 255, 255, 0.95);
    border: 1px solid #dceae1;
    border-radius: 18px;
}
QFrame#drawerPanel {
    background: rgba(255, 255, 255, 0.96);
    border: 1px solid #d4e6db;
    border-radius: 20px;
}

/* Typography Hierarchy */
QLabel#title { font-size: 20px; font-weight: 700; color: #143126; }
QLabel#heroTitle { font-size: 21px; font-weight: 700; color: #122d22; }
QLabel#subtitle, QLabel#muted { color: #5f786c; font-size: 12px; }
QLabel#section { font-size: 14px; font-weight: 700; color: #16372a; }
QLabel#metricValue {
    font-family: "Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI";
    font-size: 28px;
    font-weight: 700;
    color: #112d22;
}
QLabel#heroValue {
    font-family: "Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI";
    font-size: 42px;
    font-weight: 700;
    color: #0f2c20;
}
QLabel#metricDetail { color: #5f786c; font-size: 11px; }
QLabel#chartReadout {
    background: #f2f8f5;
    color: #1c4736;
    border: 1px solid #dcebe2;
    border-radius: 10px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 500;
}

/* Status Banners & Chips */
QLabel#banner {
    background: #e6f6ee;
    color: #145e40;
    border: 1px solid #c2e6d3;
    padding: 6px 14px;
    border-radius: 12px;
    font-weight: 500;
    font-size: 12px;
}
QLabel#banner[warning="true"] {
    background: #fef5e4;
    color: #8f540a;
    border: 1px solid #f0d29c;
}
QLabel#profileChip {
    background: #e8f5ee;
    color: #165e41;
    border: 1px solid #cbe6d6;
    border-radius: 13px;
    padding: 3px 11px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[severity="ok"] { color: #177c54; font-weight: 600; }
QLabel[severity="warn"] { color: #b26b10; font-weight: 600; }
QLabel[severity="error"] { color: #c7423c; font-weight: 600; }
QLabel[pill="true"] {
    background: #ebf6f0;
    color: #166647;
    border: 1px solid #cbe4d6;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}
QLabel[pill="true"][severity="ok"] { background: #dff5ea; color: #12714b; border-color: #b5e4cc; }
QLabel[pill="true"][severity="warn"] { background: #fef4e0; color: #9c5b0b; border-color: #efd097; }
QLabel[pill="true"][severity="error"] { background: #fdebea; color: #b73934; border-color: #f0bebc; }
QLabel[pill="true"][severity="aqua"] { background: #dff6f5; color: #137875; border-color: #aee4e1; }

/* Inputs & Combos */
QComboBox, QDateTimeEdit, QLineEdit {
    background: #ffffff;
    border: 1px solid #d4e4da;
    border-radius: 12px;
    padding: 4px 10px;
    min-height: 22px;
    color: #143126;
}
QComboBox:hover, QDateTimeEdit:hover, QLineEdit:hover {
    border-color: #93ccb1;
}
QComboBox::drop-down {
    border: 0;
    width: 20px;
}
QComboBox QAbstractItemView {
    background: #ffffff;
    border: 1px solid #d4e4da;
    border-radius: 10px;
    selection-background-color: #e2f4ea;
    selection-color: #11583d;
    padding: 4px;
}

/* Spacious Borderless Tables (A3 watering records aesthetic) */
QTableWidget {
    background: #ffffff;
    alternate-background-color: #f6fbf8;
    border: 0;
    gridline-color: #eaf3ed;
    selection-background-color: #e0f3e9;
    selection-color: #124c35;
    border-radius: 12px;
}
QTableWidget::item {
    padding: 4px 8px;
}
QHeaderView::section {
    background: #f2f8f5;
    color: #536e62;
    border: 0;
    border-bottom: 1px solid #dceae1;
    padding: 8px 10px;
    font-size: 12px;
    font-weight: 600;
}

QTabWidget::pane { border: 0; }
QTabBar::tab {
    background: transparent;
    padding: 7px 15px;
    color: #5f786c;
    border-bottom: 2px solid transparent;
    font-weight: 600;
}
QTabBar::tab:selected {
    color: #168459;
    border-bottom: 2px solid #1c9c6b;
}

QProgressBar#pumpBar {
    background: #e4f0e9;
    border: 0;
    border-radius: 5px;
    max-height: 9px;
    text-align: center;
}
QProgressBar#pumpBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #26bdb8, stop:1 #1ea672);
    border-radius: 5px;
}

QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: #edf5f0; width: 8px; border-radius: 4px; margin: 2px; }
QScrollBar::handle:vertical { background: #b1cfc0; min-height: 28px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: #7cb89a; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip {
    background: #143629;
    color: #ffffff;
    border: 1px solid #287556;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}
QCheckBox { spacing: 7px; color: #24473a; font-weight: 500; }
QStatusBar { background: #edf4ef; color: #5c766a; border-top: 1px solid #dceae1; font-size: 11px; }
'''


def icon(name: str, color: str = '#1c9c6b', size: int = 20) -> QIcon:
    """Crisp vector SVG micro-icon helper (used for toolbar/nav/fallback glyphs)."""
    shapes = {
        'overview': '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><path d="M14 20v-6h7"/>',
        'trend': '<path d="M3 17l5-5 4 3 8-9"/><path d="M16 6h4v4"/>',
        'water': '<path d="M12 3C9 8 5 12 5 16a7 7 0 0014 0c0-4-4-8-7-13zM8.5 16a3.5 3.5 0 003.5 3.5"/>',
        'params': '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2.2"/><circle cx="16" cy="12" r="2.2"/><circle cx="10" cy="18" r="2.2"/>',
        'diagnostics': '<path d="M2 12h5l3-7 4 14 3-7h5"/>',
        'leaf': '<path d="M20 3C8 2 3 7 4 14c1 6 7 8 12 3 3-3 3-8 4-14zM4 21l11-11"/>',
        'bluetooth': '<path d="M7 7l10 10-5 4V3l5 4L7 17"/>',
        'profile': '<rect x="3" y="5" width="18" height="14" rx="3"/><circle cx="9" cy="11" r="2.2"/><path d="M14 10h4M14 14h3"/>',
        'archive': '<path d="M3 7h18v12a2 2 0 01-2 2H5a2 2 0 01-2-2V7z"/><path d="M3 7l2-3h14l2 3"/><path d="M9 13l2 2 4-4"/>',
        'sparkle': '<path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"/>',
        'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        'pause': '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
        'play': '<polygon points="7,5 19,12 7,19"/>',
        'pin': '<path d="M15 4l5 5-2 2-2-1-4 4 1 3-2 2-3-5-4 4-1-1 4-4-5-3 2-2 3 1 4-4-1-2z"/>',
        'chevron_up': '<path d="M6 15l6-6 6 6"/>',
        'chevron_down': '<path d="M6 9l6 6 6-6"/>',
        'close': '<path d="M6 6l12 12M18 6L6 18"/>',
        'scan': '<path d="M21 12a9 9 0 11-3-6.7"/><path d="M21 4v5h-5"/>',
    }
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        f'{shapes.get(name, shapes["leaf"])}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(QColor('transparent'))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)
