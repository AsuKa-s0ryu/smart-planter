from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import QByteArray

COLORS = {'background': '#f4f3ec', 'surface': '#fffef9', 'forest': '#204e3d',
          'text': '#283e34', 'secondary': '#5e7165', 'line': '#dce3d8',
          'sage': '#dfeadd', 'amber': '#9a610b', 'red': '#b23c37'}

STYLESHEET = '''
QWidget { color:#283e34; font-family:"Microsoft YaHei UI","Segoe UI"; font-size:13px; }
QMainWindow, #workspace { background:#f4f3ec; }
QFrame#sidebar { background:#204e3d; border:0; }
#sidebar QLabel { color:#d9e9dd; background:transparent; }
QLabel#brand { color:#fffef9; font-size:22px; font-weight:700; }
QLabel#brandSub { color:#c5dccd; font-size:12px; }
QPushButton { background:#fffef9; border:1px solid #c7d2c7; border-radius:7px; padding:7px 13px; min-height:20px; }
QPushButton:hover { background:#e9efe4; border-color:#8da792; }
QPushButton:pressed { background:#dae6d7; }
QPushButton:focus, QComboBox:focus, QDateTimeEdit:focus, QCheckBox:focus { border:2px solid #487d60; }
QPushButton:disabled { color:#7b887f; background:#ebece5; border-color:#dce3d8; }
QPushButton#primary { background:#204e3d; color:#fffef9; border-color:#204e3d; font-weight:600; }
QPushButton#primary:hover { background:#31634d; }
QPushButton#primary:disabled { color:#7b887f; background:#ebece5; border-color:#dce3d8; }
QPushButton#nav { background:transparent; color:#c5dccd; border:2px solid transparent; text-align:left; padding:10px 14px; border-radius:8px; }
QPushButton#nav:hover { background:#2e5f49; color:white; }
QPushButton#nav:checked { background:#dfeadd; color:#204e3d; font-weight:600; }
QPushButton#nav:focus { border:2px solid #dfeadd; }
QFrame#connection { background:#fffef9; border-bottom:1px solid #dce3d8; }
QFrame#panel, QFrame#metric { background:#fffef9; border:1px solid #dce3d8; border-radius:12px; }
QLabel#title { font-size:25px; font-weight:700; }
QLabel#subtitle, QLabel#muted { color:#5e7165; font-size:12px; }
QLabel#section { font-size:15px; font-weight:600; }
QLabel#metricValue { font-family:"Segoe UI","Microsoft YaHei UI"; font-size:31px; font-weight:600; }
QLabel#metricDetail { color:#5e7165; font-size:11px; }
QLabel#banner { background:#e4eddf; color:#204e3d; padding:7px 12px; border-radius:7px; }
QLabel#banner[warning="true"] { background:#f6e9cc; color:#80500b; }
QLabel[severity="ok"] { color:#286444; }
QLabel[severity="warn"] { color:#9a610b; }
QLabel[severity="error"] { color:#b23c37; }
QComboBox, QDateTimeEdit { background:#fffef9; border:1px solid #c7d2c7; border-radius:6px; padding:6px 9px; min-height:20px; }
QComboBox QAbstractItemView { background:#fffef9; selection-background-color:#dfeadd; }
QTableWidget { background:#fffef9; alternate-background-color:#f5f6ef; border:0; gridline-color:#e4e9df; selection-background-color:#dfeadd; selection-color:#204e3d; }
QHeaderView::section { background:#edf1e7; color:#49614f; border:0; border-bottom:1px solid #dce3d8; padding:7px; font-size:12px; }
QTabWidget::pane { border:0; }
QTabBar::tab { background:transparent; padding:7px 13px; color:#5e7165; border-bottom:2px solid transparent; }
QTabBar::tab:selected { color:#204e3d; border-bottom:2px solid #204e3d; font-weight:600; }
QScrollArea { border:0; background:transparent; }
QScrollBar:vertical { background:#edf1e7; width:9px; border-radius:4px; }
QScrollBar::handle:vertical { background:#a5baa6; min-height:25px; border-radius:4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QToolTip { background:#204e3d; color:#fffef9; border:0; padding:6px; }
QCheckBox { spacing:7px; }
'''


def icon(name: str, color: str = '#d9e9dd', size: int = 22) -> QIcon:
    shapes = {
        'overview': '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 20v-6h7"/>',
        'trend': '<path d="M3 3v18h18M6 15l4-5 4 3 7-8"/>',
        'water': '<path d="M12 3C9 8 5 12 5 16a7 7 0 0014 0c0-4-4-8-7-13zM8 16a4 4 0 004 4"/>',
        'params': '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
        'diagnostics': '<path d="M2 12h5l3-8 4 16 3-8h5"/>',
        'leaf': '<path d="M20 3C8 2 3 7 4 14c1 6 7 8 12 3 3-3 3-8 4-14zM4 21l11-11"/>',
    }
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{shapes[name]}</svg>'
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(QColor('transparent'))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return QIcon(pixmap)
