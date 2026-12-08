"""CareBloom V2.0 Warm Botanical Companion Theme (WCAG AA >= 4.5:1, elder-friendly large typography)."""

COLORS = {
    "background": "#F7F3E9",
    "paper": "#FFFDF7",
    "ink": "#24392E",
    "primary": "#356349",
    "secondary": "#526458",
    "normal": "#E6F0E0",
    "cold": "#E3ECF6",
    "hot": "#FBEED7",
    "fault_bg": "#F9E6E1",
    "fault": "#A43E29",
    "offline": "#E9EAE5",
    "line": "#D2D9CA",
}

STYLESHEET = """
QWidget { color:#24392E; font-family:'Microsoft YaHei UI','Microsoft YaHei'; font-size:20px; }
QMainWindow, QWidget#shell { background:#F7F3E9; }
QWidget#canvas, QStackedWidget { background:transparent; }
QLabel { background:transparent; }
QLabel[role='secondary'] { color:#526458; font-size:16px; }
QLabel[role='heading'] { font-size:25px; font-weight:700; color:#1E3328; }
QLabel[role='brand'] { font-size:30px; font-weight:700; color:#1F3A2C; }
QLabel[role='stateTitle'] { font-size:30px; font-weight:700; color:#1D3227; }
QLabel[role='temperature'] { font-size:48px; font-weight:700; color:#1D3227; }
QLabel[role='soil'] { font-size:34px; font-weight:700; color:#1D3227; }
QLabel[role='demo'] { color:#24392E; background:#FBEED7; padding:8px 14px; border-radius:8px; font-weight:600; border:1px solid #DCBA83; }

QLabel[role='actionStrip'] {
    background:#FFFDF7; color:#1D3629; border:1px solid #BFCFB9; border-left:5px solid #356349;
    border-radius:8px; border-top-left-radius:3px; border-bottom-left-radius:3px;
    padding:10px 14px; font-weight:600;
}
QLabel[role='actionStrip'][tone='cold'] { border-color:#AFC7E0; border-left:5px solid #215380; }
QLabel[role='actionStrip'][tone='hot'] { border-color:#E0C08B; border-left:5px solid #8C4E0F; }
QLabel[role='actionStrip'][tone='fault'] { border-color:#DDA497; border-left:5px solid #A43E29; }
QLabel[role='actionStrip'][tone='offline'] { border-color:#C6CAC2; border-left:5px solid #526458; }

QLabel[pill='true'] {
    background:#E6F0E0; color:#244B36; border:1px solid #B8D0B2;
    border-radius:12px; padding:4px 12px; font-size:16px; font-weight:600;
}
QLabel[pill='true'][tone='cold'] { background:#E3ECF6; color:#215380; border-color:#ACC5E0; }
QLabel[pill='true'][tone='hot'] { background:#FBEED7; color:#8C4E0F; border-color:#DFBC84; }
QLabel[pill='true'][tone='fault'] { background:#F9E6E1; color:#A43E29; border-color:#DCA093; }
QLabel[pill='true'][tone='offline'] { background:#E9EAE5; color:#38493F; border-color:#C5C9C0; }

QFrame[role='panel'] { background:#FFFDF7; border:1px solid #D2D9CA; border-radius:12px; }
QFrame[role='keyDetail'] { background:#F4F7EF; border:1px solid #CBD6C4; border-radius:10px; }
QFrame[role='status'] { border:1px solid #CDD3C7; border-radius:16px; background:#E9EAE5; }
QFrame[role='status'][tone='normal'] { background:#E6F0E0; border:1px solid #B6CFAF; }
QFrame[role='status'][tone='cold'] { background:#E3ECF6; border:1px solid #AAC3DE; }
QFrame[role='status'][tone='hot'] { background:#FBEED7; border:1px solid #DFB980; }
QFrame[role='status'][tone='fault'] { background:#F9E6E1; border:2px solid #A43E29; }

QFrame[role='pausedBanner'] {
    background:#F5EFE4; border:1px solid #D8BA8E; border-left:5px solid #965715;
    border-radius:8px; border-top-left-radius:3px; border-bottom-left-radius:3px;
}
QFrame[role='step'] { border:1px solid #D2D9CA; border-radius:10px; background:#FFFDF7; }
QFrame[role='step'][current='true'] { background:#E3F0DD; border:2px solid #356349; }
QFrame[role='step'][paused='true'] { background:#F0EFEA; border:1px dashed #8B9387; color:#526458; }

QFrame[role='timelineCard'] {
    background:#FFFDF7; border:1px solid #D8DFD1; border-left:5px solid #356349;
    border-radius:10px; border-top-left-radius:3px; border-bottom-left-radius:3px;
}
QFrame[role='timelineCard'][tone='cold'] { border-left:5px solid #215380; }
QFrame[role='timelineCard'][tone='hot'] { border-left:5px solid #9A5B14; }
QFrame[role='timelineCard'][tone='fault'] { border-left:5px solid #A43E29; }
QFrame[role='timelineCard'][tone='offline'] { border-left:5px solid #6B7970; }
QFrame[role='timelineCard'][tone='cleared'] { border-left:5px solid #7CA186; }

QPushButton, QToolButton {
    min-height:50px; border:1px solid #356349; border-radius:10px;
    padding:0 18px; background:#FFFDF7; color:#2B543D; font-weight:600;
}
QPushButton[role='primary'], QPushButton:checked {
    background:#356349; color:#FFFDF7; border:3px solid #1C3A29;
}
QPushButton[role='keycap'] {
    min-height:66px; border:2px solid #B7C5B4; border-radius:12px;
    background:#FAF8F0; color:#24392E; font-size:18px; font-weight:700; padding:8px 12px;
}
QPushButton[role='keycap']:hover { background:#EAF2E5; border-color:#356349; }
QPushButton[role='keycap']:checked { background:#356349; color:#FFFDF7; border:3px solid #1C3A29; }
QPushButton:hover, QToolButton:hover { background:#E6F0E0; }
QPushButton[role='primary']:hover, QPushButton:checked:hover { background:#294F3A; color:#FFFDF7; }
QPushButton:pressed, QToolButton:pressed { background:#D4E5CD; color:#24392E; }
QPushButton:focus, QToolButton:focus { border:3px solid #1C3226; }
QPushButton:disabled { color:#526458; border-color:#D2D9CA; background:#E9EAE5; }

QProgressBar#cooldownBar { background:#E5EBE0; border:0; border-radius:5px; }
QProgressBar#cooldownBar::chunk { background:#356349; border-radius:5px; }

QLineEdit, QComboBox, QDateTimeEdit, QSpinBox {
    min-height:46px; border:1px solid #526458; border-radius:8px;
    background:#FFFDF7; padding:2px 10px; selection-background-color:#356349; selection-color:#FFFDF7;
}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus { border:3px solid #1C3226; }
QLineEdit { placeholder-text-color:#56675A; }
QComboBox QAbstractItemView { background:#FFFDF7; selection-background-color:#E6F0E0; selection-color:#24392E; }
QScrollArea { border:0; background:transparent; }
QScrollBar:vertical { background:#E9EAE5; width:16px; margin:0; }
QScrollBar::handle:vertical { background:#6D7F6B; border-radius:6px; min-height:48px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
QCheckBox { spacing:10px; min-height:46px; padding:2px 4px; border-radius:6px; }
QCheckBox:focus { border:3px solid #1C3226; }
QCheckBox::indicator { width:24px; height:24px; }
QToolTip { background:#FFFDF7; color:#24392E; border:1px solid #356349; font-size:18px; padding:8px; }
QDialog { background:#F7F3E9; }
"""


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
