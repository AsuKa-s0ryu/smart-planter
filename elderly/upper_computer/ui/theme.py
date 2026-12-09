"""CareBloom V3.0 Morning Tea Courtyard Theme (Oriental warm celadon wellness, WCAG AA/AAA elder clarity)."""

COLORS = {
    "background": "#FBF7EF",
    "background_end": "#F3EBDC",
    "paper": "#FFFDF9",
    "paper_soft": "#FAF5EA",
    "ink": "#233329",
    "primary": "#2E6B52",
    "primary_light": "#3E8668",
    "secondary": "#5D6E62",
    "amber": "#D98A3C",
    "aqua": "#3E8A9C",
    "normal": "#EAF4E7",
    "cold": "#E5EFF8",
    "cold_ink": "#235480",
    "hot": "#FDF1DC",
    "hot_ink": "#8E4F0E",
    "fault_bg": "#FCEBE6",
    "fault": "#B4442E",
    "offline": "#EFECE5",
    "line": "#E5DCCD",
}

STYLESHEET = """
QWidget {
    color: #233329;
    font-family: 'Microsoft YaHei UI', 'Microsoft YaHei', 'Segoe UI';
    font-size: 18px;
}
QMainWindow, QWidget#shell {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #FBF7EF, stop:0.55 #F7F1E5, stop:1 #F2E9D9);
}
QWidget#canvas, QStackedWidget { background: transparent; }
QLabel { background: transparent; }
QLabel[role='secondary'] { color: #5D6E62; font-size: 15px; }
QLabel[role='caption'] { color: #6B7B70; font-size: 13px; }
QLabel[role='heading'] { font-size: 22px; font-weight: 700; color: #1E3126; }
QLabel[role='brand'] { font-size: 25px; font-weight: 700; color: #1E3628; }
QLabel[role='brandSub'] { font-size: 12px; font-weight: 600; color: #6B7B70; }
QLabel[role='stateTitle'] { font-size: 31px; font-weight: 700; color: #1E3227; }
QLabel[role='temperature'] { font-size: 46px; font-weight: 700; color: #1D3327; }
QLabel[role='soil'] { font-size: 32px; font-weight: 700; color: #1D3327; }
QLabel[role='metricNum'] { font-size: 26px; font-weight: 700; color: #20372A; }
QLabel[role='cardTitle'] { font-size: 17px; font-weight: 700; color: #1E3227; }

QLabel[role='demo'] {
    color: #7D460D;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FEF4E2, stop:1 #FBEBD0);
    padding: 7px 14px;
    border-radius: 14px;
    font-size: 15px;
    font-weight: 600;
    border: 1px solid #E5C28B;
}

QLabel[role='actionStrip'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F2F7EA, stop:1 #F8F6E8);
    color: #1D3628;
    border: 1px solid #C8DBBE;
    border-left: 6px solid #2E6B52;
    border-radius: 14px;
    border-top-left-radius: 5px;
    border-bottom-left-radius: 5px;
    padding: 12px 16px;
    font-size: 18px;
    font-weight: 600;
}
QLabel[role='actionStrip'][tone='cold'] {
    background: #EDF4FB; border-color: #B4CCE4; border-left: 6px solid #2B6291; color: #1B4266;
}
QLabel[role='actionStrip'][tone='hot'] {
    background: #FDF4E3; border-color: #E5C48E; border-left: 6px solid #C77624; color: #7C440C;
}
QLabel[role='actionStrip'][tone='fault'] {
    background: #FDF0EC; border-color: #E2AA9D; border-left: 6px solid #B4442E; color: #8A2C1B;
}
QLabel[role='actionStrip'][tone='offline'] {
    background: #F3F0E9; border-color: #D2CEC4; border-left: 6px solid #6B786F; color: #36453C;
}

QLabel[pill='true'] {
    background: #E8F3E5; color: #22543B; border: 1px solid #BDD7B7;
    border-radius: 14px; padding: 4px 12px; font-size: 14px; font-weight: 600;
}
QLabel[pill='true'][compactPill='true'] {
    border-radius: 10px; padding: 2px 9px; font-size: 12px; font-weight: 600;
}
QLabel[pill='true'][tone='cold'] { background: #E5EFF8; color: #215380; border-color: #B2CCE4; }
QLabel[pill='true'][tone='hot'] { background: #FDF1DC; color: #8E4F0E; border-color: #E5C38A; }
QLabel[pill='true'][tone='fault'] { background: #FCEBE6; color: #A83A26; border-color: #E2A99C; }
QLabel[pill='true'][tone='offline'] { background: #EFECE5; color: #4A5A50; border-color: #D2CEC4; }
QLabel[pill='true'][tone='aqua'] { background: #E2F4F7; color: #1E6373; border-color: #A9D9E2; }
QLabel[pill='true'][tone='activeTag'] { background: #2E6B52; color: #FFFDF9; border: none; border-radius: 10px; font-size: 12px; padding: 2px 9px; }

QFrame[role='panel'] {
    background: #FFFDF9;
    border: 1px solid #E6DDD0;
    border-radius: 20px;
}
QFrame[role='softTile'] {
    background: #FAF6ED;
    border: 1px solid #E8DFCF;
    border-radius: 16px;
}
QFrame[role='keyDetail'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F2F7EC, stop:1 #F8F5EA);
    border: 1px solid #CBE0C5;
    border-radius: 16px;
}
QFrame[role='status'] {
    border: 1px solid #E2D9C9;
    border-radius: 22px;
    background: #FFFDF9;
}
QFrame[role='status'][tone='normal'] { background: #FFFDF9; border: 1px solid #D1E1CB; }
QFrame[role='status'][tone='cold'] { background: #F7FAFD; border: 1px solid #B7CEE4; }
QFrame[role='status'][tone='hot'] { background: #FFFBF2; border: 1px solid #E7C893; }
QFrame[role='status'][tone='fault'] { background: #FFF9F7; border: 2px solid #C4533B; }

QFrame[role='pausedBanner'] {
    background: #FDF3E2;
    border: 1px solid #E2C08C;
    border-left: 6px solid #C67422;
    border-radius: 14px;
    border-top-left-radius: 5px;
    border-bottom-left-radius: 5px;
}

QFrame[role='step'] {
    border: 1px solid #E6DDD0;
    border-radius: 18px;
    background: #FFFDF9;
}
QFrame[role='step'][done='true'] {
    background: #F2F8EE;
    border: 1px solid #C7DFBF;
}
QFrame[role='step'][current='true'] {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F2FBF9, stop:1 #E8F8F5);
    border: 2.5px solid #35A6A8;
}
QFrame[role='step'][paused='true'] {
    background: #F3F1EC;
    border: 1px dashed #B5B1A6;
    color: #5D6E62;
}

QFrame[role='timelineCard'] {
    background: #FFFDF9;
    border: 1px solid #E7DFD2;
    border-left: 6px solid #2E6B52;
    border-radius: 16px;
    border-top-left-radius: 6px;
    border-bottom-left-radius: 6px;
}
QFrame[role='timelineCard'][tone='cold'] { border-left: 6px solid #3B78A8; }
QFrame[role='timelineCard'][tone='hot'] { border-left: 6px solid #D98A3C; }
QFrame[role='timelineCard'][tone='fault'] { border-left: 6px solid #C4533B; }
QFrame[role='timelineCard'][tone='offline'] { border-left: 6px solid #8A948D; }
QFrame[role='timelineCard'][tone='cleared'] { border-left: 6px solid #6BA37F; }

QFrame[role='remoteDrawer'] {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF9, stop:1 #FAF4E8);
    border: 1px solid #E4D9C7;
    border-radius: 22px;
}
QFrame[role='remoteLcd'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #EEF6EA, stop:1 #E7F3E5);
    border: 1px solid #C7DEC0;
    border-radius: 16px;
}

/* Pill Navigation Buttons (navbar.gallery aesthetic) */
QPushButton[role='navPill'] {
    min-height: 46px;
    border: 1px solid #E5DCCD;
    border-radius: 23px;
    padding: 0 18px;
    background: #FFFDF9;
    color: #263B2F;
    font-size: 16px;
    font-weight: 600;
}
QPushButton[role='navPill']:hover {
    background: #F4F8F0;
    border-color: #B4CEB5;
}
QPushButton[role='navPill']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2B674E, stop:1 #3A8062);
    color: #FFFDF9;
    border: 2px solid #1E4D39;
}
QPushButton[role='navPill']:checked:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #235842, stop:1 #317055);
}

/* Header subtle utility pills */
QPushButton[role='utilPill'] {
    min-height: 42px;
    border: 1px solid #E3D9C8;
    border-radius: 21px;
    padding: 0 14px;
    background: #FFFDF9;
    color: #2A4033;
    font-size: 14px;
    font-weight: 600;
}
QPushButton[role='utilPill']:hover {
    background: #F2F7EE;
    border-color: #A9C9AF;
}
QPushButton[role='utilPill']:checked {
    background: #E6F3E6;
    color: #1F573D;
    border: 2px solid #2E6B52;
}

/* Quick range chips */
QPushButton[role='chipPill'] {
    min-height: 38px;
    border: 1px solid #E5DCCD;
    border-radius: 19px;
    padding: 0 16px;
    background: #FFFDF9;
    color: #364B3F;
    font-size: 15px;
    font-weight: 600;
}
QPushButton[role='chipPill']:hover { background: #F4F7EE; border-color: #B9D1B7; }
QPushButton[role='chipPill']:checked {
    background: #2E6B52; color: #FFFDF9; border: 2px solid #1F4E3B;
}

/* Small circular icon controls */
QPushButton[role='iconCircle'] {
    min-height: 36px; min-width: 36px; max-height: 36px; max-width: 36px;
    border: 1px solid #E2D9C9; border-radius: 18px;
    padding: 0; background: #FFFDF9; color: #2A4336; font-size: 14px; font-weight: 700;
}
QPushButton[role='iconCircle']:hover { background: #EEF5EB; border-color: #9EC3A4; }
QPushButton[role='iconCircle']:checked { background: #2E6B52; color: #FFFDF9; border-color: #1E4D39; }

/* Standard & Primary CTA Buttons (cta.gallery tactile warmth) */
QPushButton, QToolButton {
    min-height: 48px;
    border: 1px solid #C9D4C5;
    border-radius: 16px;
    padding: 0 18px;
    background: #FFFDF9;
    color: #244734;
    font-size: 16px;
    font-weight: 600;
}
QPushButton:hover, QToolButton:hover {
    background: #F1F7EE;
    border-color: #88B397;
}
QPushButton:pressed, QToolButton:pressed {
    background: #E2EFE0;
    color: #1B3828;
}
QPushButton[role='primary'], QPushButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2B674E, stop:1 #3A8062);
    color: #FFFDF9;
    border: 2px solid #1D4B38;
}
QPushButton[role='primary']:hover, QPushButton:checked:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #235842, stop:1 #317055);
    color: #FFFDF9;
}

/* Ceramic Big Keycaps (Help S1-S4 & Bluetooth Remote 2x3) */
QPushButton[role='keycap'] {
    min-height: 68px;
    border: 1.5px solid #DFD5C3;
    border-radius: 18px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF9, stop:1 #F7F1E5);
    color: #233329;
    font-size: 17px;
    font-weight: 700;
    padding: 10px 14px;
}
QPushButton[role='keycap']:hover {
    background: #F1F8EE;
    border-color: #6CA582;
}
QPushButton[role='keycap']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2B6B51, stop:1 #408E6D);
    color: #FFFDF9;
    border: 2.5px solid #1D4E3A;
}

QPushButton[role='remoteKey'] {
    min-height: 58px;
    border: 1.5px solid #E3D9C8;
    border-radius: 16px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF9, stop:1 #F8F2E6);
    color: #233329;
    font-size: 15px;
    font-weight: 700;
    padding: 6px 12px;
    text-align: left;
}
QPushButton[role='remoteKey']:hover {
    background: #F0F7EC;
    border-color: #7BB08E;
}
QPushButton[role='remoteKey'][accent='jade'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #EDF8EE, stop:1 #E3F3E4);
    border: 2px solid #59A372;
    color: #1D4B34;
}
QPushButton[role='remoteKey'][accent='jade']:hover {
    background: #DCF0DE;
    border-color: #2E6B52;
}
QPushButton[role='remoteKey'][accent='amber'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FEF7E8, stop:1 #FCEFD4);
    border: 1.5px solid #E2B46E;
    color: #7D480D;
}
QPushButton[role='remoteKey'][accent='amber']:hover {
    background: #FBE6BE;
    border-color: #C77A26;
}
QPushButton[role='remoteKey']:disabled {
    color: #8A968D;
    border-color: #E7E1D6;
    background: #F5F2EB;
}

QPushButton:focus, QToolButton:focus { border: 3px solid #1C3D2C; }
QPushButton:disabled { color: #8A968D; border-color: #E4DEC8; background: #F3EFE7; }

/* Accordion FAQ headers */
QPushButton[role='faqToggle'] {
    min-height: 46px;
    border: 1px solid #E7DFD1;
    border-radius: 14px;
    background: #FAF6ED;
    color: #23382C;
    font-size: 16px;
    font-weight: 700;
    text-align: left;
    padding: 0 16px;
}
QPushButton[role='faqToggle']:hover { background: #F2F7EC; border-color: #BCD5BA; }
QPushButton[role='faqToggle']:checked { background: #EDF5E9; border-color: #7FB08E; color: #1E4F38; }

QProgressBar#cooldownBar {
    background: #EBE4D6;
    border: 0;
    border-radius: 6px;
}
QProgressBar#cooldownBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #35896B, stop:1 #58B899);
    border-radius: 6px;
}

QLineEdit, QComboBox, QDateTimeEdit, QSpinBox {
    min-height: 42px;
    border: 1px solid #D4CBB9;
    border-radius: 12px;
    background: #FFFDF9;
    padding: 2px 12px;
    font-size: 15px;
    selection-background-color: #2E6B52;
    selection-color: #FFFDF9;
}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus { border: 2.5px solid #2E6B52; }
QLineEdit { placeholder-text-color: #56675A; }
QComboBox QAbstractItemView {
    background: #FFFDF9;
    border: 1px solid #DCD3C3;
    selection-background-color: #EAF3E6;
    selection-color: #233329;
}

QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 2px; }
QScrollBar::handle:vertical { background: #C8BFA9; border-radius: 5px; min-height: 44px; }
QScrollBar::handle:vertical:hover { background: #9FB5A4; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QCheckBox { spacing: 10px; min-height: 42px; padding: 2px 4px; border-radius: 8px; font-size: 16px; }
QCheckBox:focus { border: 2.5px solid #2E6B52; }
QCheckBox::indicator { width: 22px; height: 22px; }

QToolTip {
    background: #FFFDF9; color: #233329;
    border: 1px solid #C8D8C2; border-radius: 10px;
    font-size: 15px; padding: 8px 10px;
}
QDialog {
    background: #FBF7EF;
}
"""


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
