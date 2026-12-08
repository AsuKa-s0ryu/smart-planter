"""Office V2.0 Precision Engineering Workstation Theme (Braun x Apple Home x Linear density)."""
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

COLORS = {
    'background': '#f5f4ee',
    'surface': '#fffef9',
    'surface_alt': '#f1f3eb',
    'forest': '#173d32',
    'forest_accent': '#1f513f',
    'text': '#1e352b',
    'secondary': '#556b60',
    'line': '#d7e0d5',
    'sage': '#dfebdf',
    'amber': '#9a5b0a',
    'red': '#b63b35',
}

STYLESHEET = '''
QWidget { color:#1e352b; font-family:"Microsoft YaHei UI","Segoe UI"; font-size:13px; }
QMainWindow, #workspace { background:#f5f4ee; }
QFrame#sidebar { background:#173d32; border-right:1px solid #102b23; }
#sidebar QLabel { color:#d7e8dc; background:transparent; }
QLabel#brand { color:#fffef9; font-size:21px; font-weight:700; letter-spacing:0.4px; }
QLabel#brandSub { color:#a8c8b5; font-size:11px; }
QFrame#railCard { background:#1f4c3f; border:1px solid #2b5e4f; border-radius:9px; }

QPushButton { background:#fffef9; border:1px solid #c5d1c4; border-radius:7px; padding:6px 13px; min-height:22px; color:#1e352b; }
QPushButton:hover { background:#ebf1e6; border-color:#84a18c; }
QPushButton:pressed { background:#dce8d9; }
QPushButton:focus, QComboBox:focus, QDateTimeEdit:focus, QCheckBox:focus, QLineEdit:focus { border:2px solid #2f6c52; }
QPushButton:disabled { color:#808e84; background:#eceee7; border-color:#dce2d9; }

QPushButton#primary { background:#1f513f; color:#fffef9; border:1px solid #1f513f; font-weight:600; }
QPushButton#primary:hover { background:#2a6550; border-color:#2a6550; }
QPushButton#primary:pressed { background:#163d2f; }
QPushButton#primary:disabled { color:#808e84; background:#eceee7; border-color:#dce2d9; }

QPushButton#subtleBtn { background:#f1f3eb; border:1px solid #d5ded3; border-radius:6px; padding:4px 10px; min-height:20px; font-size:12px; color:#2b473b; }
QPushButton#subtleBtn:hover { background:#e3ebe0; border-color:#98b09d; }

QPushButton#nav { background:transparent; color:#bdd4c6; border:2px solid transparent; text-align:left; padding:10px 14px; border-radius:8px; font-size:13px; }
QPushButton#nav:hover { background:#235243; color:#ffffff; }
QPushButton#nav:checked { background:#dfebdf; color:#173d32; font-weight:700; border-left:4px solid #75b38d; }
QPushButton#nav:focus { border:2px solid #dfebdf; }

QPushButton#railToggle { background:#1f4c3f; color:#d7e8dc; border:1px solid #306454; border-radius:7px; padding:6px 10px; font-size:12px; text-align:left; }
QPushButton#railToggle:hover { background:#275d4d; color:#ffffff; }
QPushButton#railToggle:checked { background:#dfebdf; color:#173d32; border-color:#dfebdf; font-weight:600; }

QFrame#connection { background:#fffef9; border-bottom:1px solid #d7e0d5; }
QFrame#panel, QFrame#metric { background:#fffef9; border:1px solid #d7e0d5; border-radius:12px; }
QFrame#paramCard { background:#fffef9; border:1px solid #d7e0d5; border-radius:11px; }
QFrame#subTile { background:#f5f7f0; border:1px solid #e1e8dd; border-radius:8px; }

QLabel#title { font-size:23px; font-weight:700; color:#182e24; }
QLabel#subtitle, QLabel#muted { color:#556b60; font-size:12px; }
QLabel#section { font-size:14px; font-weight:700; color:#1e352b; }
QLabel#metricValue { font-family:"Segoe UI","Microsoft YaHei UI"; font-size:29px; font-weight:700; color:#162d23; }
QLabel#metricDetail { color:#556b60; font-size:11px; }
QLabel#chartReadout { background:#f1f3eb; color:#223c31; border:1px solid #dce4d8; border-radius:6px; padding:5px 10px; font-size:12px; }

QLabel#banner { background:#e4efe2; color:#194735; border:1px solid #c6dcc4; padding:7px 12px; border-radius:8px; font-weight:500; }
QLabel#banner[warning="true"] { background:#fbf0d9; color:#804c08; border:1px solid #e5c68a; }

QLabel[severity="ok"] { color:#216b46; font-weight:600; }
QLabel[severity="warn"] { color:#9a5b0a; font-weight:600; }
QLabel[severity="error"] { color:#b63b35; font-weight:600; }
QLabel[pill="true"] { background:#eef3eb; color:#204e3d; border:1px solid #d2dfd0; border-radius:10px; padding:2px 9px; font-size:11px; font-weight:600; }
QLabel[pill="true"][severity="ok"] { background:#e3f1e7; color:#1e633f; border-color:#bcdac5; }
QLabel[pill="true"][severity="warn"] { background:#fbf0d9; color:#8c5209; border-color:#e5c68a; }
QLabel[pill="true"][severity="error"] { background:#fceae8; color:#a4322c; border-color:#e8bbb6; }

QComboBox, QDateTimeEdit, QLineEdit { background:#fffef9; border:1px solid #c5d1c4; border-radius:6px; padding:5px 9px; min-height:22px; }
QComboBox QAbstractItemView { background:#fffef9; selection-background-color:#dfebdf; selection-color:#173d32; }

QTableWidget { background:#fffef9; alternate-background-color:#f6f7f1; border:0; gridline-color:#e4e9df; selection-background-color:#dfebdf; selection-color:#173d32; }
QHeaderView::section { background:#edf1e7; color:#455d4f; border:0; border-bottom:1px solid #d7e0d5; padding:7px 8px; font-size:12px; font-weight:600; }

QTabWidget::pane { border:0; }
QTabBar::tab { background:transparent; padding:7px 14px; color:#556b60; border-bottom:2px solid transparent; font-weight:500; }
QTabBar::tab:selected { color:#173d32; border-bottom:2px solid #1f513f; font-weight:700; }

QProgressBar#pumpBar { background:#e7ece4; border:0; border-radius:4px; max-height:7px; text-align:center; }
QProgressBar#pumpBar::chunk { background:#237a65; border-radius:4px; }

QScrollArea { border:0; background:transparent; }
QScrollBar:vertical { background:#edf1e7; width:9px; border-radius:4px; }
QScrollBar::handle:vertical { background:#9fb6a1; min-height:28px; border-radius:4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QToolTip { background:#173d32; color:#fffef9; border:1px solid #2c6652; border-radius:4px; padding:6px 8px; }
QCheckBox { spacing:7px; }
'''


def icon(name: str, color: str = '#d7e8dc', size: int = 20) -> QIcon:
    shapes = {
        'overview': '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><path d="M14 20v-6h7"/>',
        'trend': '<path d="M3 3v18h18M6 15l4-5 4 3 7-8"/>',
        'water': '<path d="M12 3C9 8 5 12 5 16a7 7 0 0014 0c0-4-4-8-7-13zM8.5 16a3.5 3.5 0 003.5 3.5"/>',
        'params': '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
        'diagnostics': '<path d="M2 12h5l3-8 4 16 3-8h5"/>',
        'leaf': '<path d="M20 3C8 2 3 7 4 14c1 6 7 8 12 3 3-3 3-8 4-14zM4 21l11-11"/>',
    }
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{shapes[name]}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(QColor('transparent'))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)
