COLORS = {
    "background": "#F7F3E9",
    "paper": "#FFFDF6",
    "ink": "#24392E",
    "primary": "#356349",
    "secondary": "#56675A",
    "normal": "#E5EFDF",
    "cold": "#E3EBF5",
    "hot": "#FBECD3",
    "fault_bg": "#F8E5E0",
    "fault": "#A94D36",
    "offline": "#E8E8E4",
    "line": "#D2D9CA",
}

STYLESHEET = """
QWidget { color:#24392E; font-family:'Microsoft YaHei UI','Microsoft YaHei'; font-size:20px; }
QMainWindow, QWidget#shell { background:#F7F3E9; }
QWidget#canvas, QStackedWidget { background:transparent; }
QLabel { background:transparent; }
QLabel[role='secondary'] { color:#56675A; font-size:16px; }
QLabel[role='heading'] { font-size:26px; font-weight:600; }
QLabel[role='brand'] { font-size:30px; font-weight:700; }
QLabel[role='stateTitle'] { font-size:32px; font-weight:600; }
QLabel[role='temperature'] { font-size:48px; font-weight:600; }
QLabel[role='soil'] { font-size:34px; font-weight:600; }
QLabel[role='demo'] { color:#24392E; background:#FBECD3; padding:8px 14px; border-radius:6px; font-weight:600; border:1px solid #D9B077; }
QFrame[role='panel'] { background:#FFFDF6; border:1px solid #D2D9CA; border-radius:8px; }
QFrame[role='status'] { border:1px solid #D2D9CA; border-radius:12px; background:#E8E8E4; }
QFrame[role='status'][tone='normal'] { background:#E5EFDF; border:1px solid #B7D1B2; }
QFrame[role='status'][tone='cold'] { background:#E3EBF5; border:1px solid #ADC4DF; }
QFrame[role='status'][tone='hot'] { background:#FBECD3; border:1px solid #DFB982; }
QFrame[role='status'][tone='fault'] { background:#F8E5E0; border:2px solid #A94D36; }
QFrame[role='step'] { border:1px solid #D2D9CA; border-radius:6px; background:#FFFDF6; }
QFrame[role='step'][current='true'] { background:#E5EFDF; border:2px solid #356349; }
QFrame[role='step'][paused='true'] { background:#F0EFEA; border:1px dashed #8B9387; color:#56675A; }
QPushButton, QToolButton { min-height:48px; border:1px solid #356349; border-radius:6px;
 padding:0 18px; background:#FFFDF6; color:#356349; font-weight:600; }
QPushButton[role='primary'], QPushButton:checked { background:#356349; color:#FFFDF6; border:3px solid #1C3A29; }
QPushButton:hover, QToolButton:hover { background:#E5EFDF; }
QPushButton[role='primary']:hover, QPushButton:checked:hover { background:#294F3A; color:#FFFDF6; }
QPushButton:pressed, QToolButton:pressed { background:#D5E5CE; color:#24392E; }
QPushButton:focus, QToolButton:focus { border:3px solid #24392E; }
QPushButton:disabled { color:#56675A; border-color:#D2D9CA; background:#E8E8E4; }
QLineEdit, QComboBox, QDateTimeEdit, QSpinBox { min-height:44px; border:1px solid #56675A;
 border-radius:6px; background:#FFFDF6; padding:2px 10px; selection-background-color:#356349; selection-color:#FFFDF6; }
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus { border:3px solid #24392E; }
QLineEdit { placeholder-text-color:#56675A; }
QComboBox QAbstractItemView { background:#FFFDF6; selection-background-color:#E5EFDF; selection-color:#24392E; }
QScrollArea { border:0; background:transparent; }
QScrollBar:vertical { background:#E8E8E4; width:16px; margin:0; }
QScrollBar::handle:vertical { background:#71816C; border-radius:6px; min-height:48px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QCheckBox { spacing:10px; min-height:44px; padding:2px 4px; border-radius:4px; }
QCheckBox:focus { border:3px solid #24392E; }
QCheckBox::indicator { width:24px; height:24px; }
QToolTip { background:#FFFDF6; color:#24392E; border:1px solid #356349; font-size:18px; padding:8px; }
QDialog { background:#F7F3E9; }
"""


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
