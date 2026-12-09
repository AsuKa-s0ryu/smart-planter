"""CareBloom V3.2 Morning Tea Courtyard Theme — 1:1 A1–A4 fidelity + 5-step layered glass & eye-comfort color harmony."""

COLORS = {
    "background": "#FDFBF3",
    "background_end": "#F2E8D6",
    "paper": "#FFFDF9",
    "paper_soft": "#FAF5EA",
    "ink": "#1B3124",
    "primary": "#2B7250",
    "primary_light": "#3E9269",
    "secondary": "#55685B",
    "amber": "#DF8D38",
    "aqua": "#35B0B4",
    "normal": "#EAF5E6",
    "cold": "#E5F0FA",
    "cold_ink": "#225582",
    "hot": "#FDF2DC",
    "hot_ink": "#91500E",
    "fault_bg": "#FCEBE6",
    "fault": "#B8452E",
    "offline": "#EFECE5",
    "line": "#EAE0CE",
}

STYLESHEET = """
QWidget {
    color: #1B3124;
    font-family: 'Microsoft YaHei UI', 'Microsoft YaHei', 'Segoe UI';
    font-size: 17px;
}
QMainWindow {
    background: #FDFBF3;
}
QWidget#shell {
    background: transparent;
}
QWidget#canvas, QStackedWidget { background: transparent; }
QLabel { background: transparent; }
QLabel[role='secondary'] { color: #54665A; font-size: 16px; }
QLabel[role='caption'] { color: #66776C; font-size: 13px; }
QLabel[role='heading'] { font-size: 22px; font-weight: 700; color: #1A3024; }
QLabel[role='brand'] { font-size: 24px; font-weight: 700; color: #1A3325; }
QLabel[role='brandSub'] { font-size: 12px; font-weight: 600; color: #67786C; }
QLabel[role='stateTitle'] { font-size: 36px; font-weight: 700; color: #1A3124; }
QLabel[role='temperature'] { font-size: 48px; font-weight: 700; color: #193124; }
QLabel[role='soil'] { font-size: 36px; font-weight: 700; color: #1A3124; }
QLabel[role='metricNum'] { font-size: 27px; font-weight: 700; color: #1C3527; }
QLabel[role='cardTitle'] { font-size: 18px; font-weight: 700; color: #1A3024; }

QLabel[role='demo'] {
    color: #7D460D;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FEF4E2, stop:1 #FBEBD0);
    padding: 6px 14px;
    border-radius: 14px;
    font-size: 14px;
    font-weight: 600;
    border: 1px solid #E5C28B;
}

/* Action Strip container (layered spring-olive glass box with standalone rounded vertical pill bar, matching A1!) */
QFrame[role='actionStripBox'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(240, 246, 224, 228), stop:1 rgba(246, 245, 226, 218));
    border: 1px solid #DCE2C2;
    border-radius: 16px;
}
QFrame[role='actionStripBox'][tone='cold'] { background: rgba(235, 245, 253, 232); border-color: #C2DAF0; }
QFrame[role='actionStripBox'][tone='hot'] { background: rgba(253, 243, 221, 232); border-color: #EBD09F; }
QFrame[role='actionStripBox'][tone='fault'] { background: rgba(253, 239, 233, 232); border-color: #E9B9AD; }
QFrame[role='actionStripBox'][tone='offline'] { background: rgba(242, 239, 231, 228); border-color: #DCD7CC; }

/* Unified A1 hero status capsule hosting inner icon + text cleanly */
QFrame[role='heroStatusPill'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(230, 245, 226, 238), stop:1 rgba(239, 247, 234, 228));
    border: 1px solid #C6DEC0;
    border-radius: 17px;
    min-height: 34px;
}
QFrame[role='heroStatusPill'][tone='aqua'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(221, 246, 250, 240), stop:1 rgba(212, 242, 248, 232));
    border-color: #9DD8E6;
}
QFrame[role='heroStatusPill'][tone='cold'] { background: rgba(227, 240, 251, 238); border-color: #B7D4EC; }
QFrame[role='heroStatusPill'][tone='hot'] { background: rgba(252, 239, 215, 238); border-color: #E8C991; }
QFrame[role='heroStatusPill'][tone='fault'] { background: rgba(251, 233, 227, 238); border-color: #E5AEA2; }
QFrame[role='heroStatusPill'][tone='offline'] { background: rgba(239, 236, 229, 236); border-color: #D6D1C6; }

QLabel[role='actionStrip'] {
    background: transparent;
    color: #1D3527;
    font-size: 19px;
    font-weight: 600;
}

QLabel[pill='true'] {
    background: #E8F4E5; color: #225A3E; border: 1px solid #CBE1C6;
    border-radius: 13px; min-height: 26px; padding: 2px 13px; font-size: 14px; font-weight: 700;
}
QLabel[pill='true'][heroPill='true'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #E6F4E2, stop:1 #EEF6E8);
    color: #215B3E; border: 1px solid #C8DFC2;
    border-radius: 16px; min-height: 32px; padding: 3px 16px; font-size: 16px; font-weight: 700;
}
QLabel[pill='true'][compactPill='true'] {
    border-radius: 10px; min-height: 20px; padding: 1px 9px; font-size: 12px; font-weight: 700;
}
QLabel[pill='true'][tone='cold'] { background: #E3F0FB; color: #225582; border-color: #B7D4EC; }
QLabel[pill='true'][tone='hot'] { background: #FCEFD7; color: #91500E; border-color: #E8C991; }
QLabel[pill='true'][tone='fault'] { background: #FBE9E3; color: #AE3B26; border-color: #E5AEA2; }
QLabel[pill='true'][tone='offline'] { background: #EFECE5; color: #4E5E53; border-color: #D6D1C6; }
QLabel[pill='true'][tone='aqua'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #DFF5FA, stop:1 #D2F0F8);
    color: #1A6272; border-color: #9FD9E6;
}
QLabel[pill='true'][tone='activeTag'] {
    background: #2E7351; color: #FFFDF9; border: none;
    border-radius: 10px; min-height: 20px; font-size: 12px; font-weight: 700; padding: 1px 9px;
}

QFrame[role='panel'] {
    background: rgba(255, 253, 249, 238);
    border: 1px solid #EAE0CE;
    border-radius: 20px;
}
QFrame[role='softTile'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(244, 249, 238, 234), stop:1 rgba(247, 246, 235, 224));
    border: 1px solid #E2E8D6;
    border-radius: 16px;
}
QFrame[role='paramTile'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(252, 250, 244, 238), stop:1 rgba(248, 244, 235, 226));
    border: 1px solid #E8E0D1;
    border-radius: 16px;
}
QFrame[role='keyDetail'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(238, 247, 231, 235), stop:1 rgba(244, 247, 235, 226));
    border: 1px solid #CFE1C6;
    border-radius: 18px;
}
QFrame[role='status'] {
    border: 1px solid #E8DEC9;
    border-radius: 24px;
    background: transparent;
}
QFrame[role='pausedBanner'] {
    background: rgba(253, 243, 225, 236);
    border: 1px solid #E5C48F;
    border-radius: 14px;
}

/* Timeline Row Cards (standalone inner rounded vertical bar, matching A3 & A4!) */
QFrame[role='timelineCard'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 253, 249, 238), stop:1 rgba(252, 249, 242, 228));
    border: 1px solid #EAE1D2;
    border-radius: 16px;
}

QFrame[role='remoteDrawer'] {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255, 253, 249, 236), stop:1 rgba(249, 242, 228, 228));
    border: 1px solid #EAE0CE;
    border-radius: 24px;
}
QFrame[role='remoteLcd'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(236, 247, 232, 236), stop:1 rgba(226, 243, 232, 228));
    border: 1px solid #C7DFC1;
    border-radius: 18px;
}
QFrame[role='carouselBar'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 253, 249, 234), stop:1 rgba(251, 246, 236, 224));
    border: 1px solid #EAE0D0;
    border-radius: 22px;
}

/* Floating Top Navbar Pill Tabs (layered frosted porcelain + lush bamboo jade active pill) */
QPushButton[role='navPill'] {
    min-height: 46px;
    border: 1px solid #E7DEC9;
    border-radius: 23px;
    padding: 0 20px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255, 253, 249, 242), stop:1 rgba(248, 242, 231, 228));
    color: #21372A;
    font-size: 16px;
    font-weight: 700;
}
QPushButton[role='navPill']:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F6FBF3, stop:1 #EBF6E8);
    border-color: #AACBAE;
}
QPushButton[role='navPill']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #296C4D, stop:1 #3C8C66);
    color: #FFFDF9;
    border: 1.5px solid #1F543B;
}
QPushButton[role='navPill']:checked:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #225B40, stop:1 #327B58);
}

/* Header Utility Pills */
QPushButton[role='utilPill'] {
    min-height: 42px;
    border: 1px solid #E6DCC9;
    border-radius: 21px;
    padding: 0 15px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(255, 253, 249, 242), stop:1 rgba(248, 243, 233, 228));
    color: #253C2E;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[role='utilPill']:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #F4FAF0, stop:1 #E8F4E4);
    border-color: #9EC6A2;
}
QPushButton[role='utilPill']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #E3F3DD, stop:1 #ECF7E6);
    color: #1B553A;
    border: 1.5px solid #4A9468;
}

/* Quick Time-Range Chips (A3 exact match) */
QPushButton[role='chipPill'] {
    min-height: 38px;
    border: 1px solid #EBE2D2;
    border-radius: 19px;
    padding: 0 18px;
    background: #FAF5EB;
    color: #384D40;
    font-size: 15px;
    font-weight: 600;
}
QPushButton[role='chipPill']:hover { background: #F0F7EA; border-color: #BDD6BB; }
QPushButton[role='chipPill']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2B6E4F, stop:1 #3B8864);
    color: #FFFDF9;
    border: 1.5px solid #21573D;
}

/* Circular Pause / Pin / Close Controls */
QPushButton[role='iconCircle'] {
    min-height: 36px; min-width: 36px; max-height: 36px; max-width: 36px;
    border: 1px solid #E8DFCE; border-radius: 18px;
    padding: 0; background: #FAF5EA; color: #294335; font-size: 14px; font-weight: 700;
}
QPushButton[role='iconCircle']:hover { background: #EEF6EA; border-color: #9EC4A3; }
QPushButton[role='iconCircle']:checked { background: #2E7351; color: #FFFDF9; border-color: #1F543A; }

/* Standard & Primary CTA Buttons */
QPushButton, QToolButton {
    min-height: 48px;
    border: 1px solid #DCD3C2;
    border-radius: 22px;
    padding: 0 20px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF9, stop:1 #F8F2E7);
    color: #234533;
    font-size: 16px;
    font-weight: 700;
}
QPushButton:hover, QToolButton:hover {
    background: #F1F8EE;
    border-color: #88B598;
}
QPushButton:pressed, QToolButton:pressed {
    background: #E2EFE0;
    color: #1B3828;
}
QPushButton[role='primary'], QPushButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2B6D4E, stop:1 #3B8964);
    color: #FFFDF9;
    border: 1.5px solid #1E533A;
}
QPushButton[role='primary']:hover, QPushButton:checked:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #235D42, stop:1 #317857);
    color: #FFFDF9;
}

/* A4 Sculpted Large Ceramic Keycaps (S1-S4 Guide) */
QPushButton[role='keycap'] {
    min-height: 92px;
    border: 1.5px solid #EAE0CE;
    border-radius: 20px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF9, stop:1 #F7EFE2);
    color: #203328;
    font-size: 18px;
    font-weight: 700;
    padding: 12px 14px;
}
QPushButton[role='keycap']:hover {
    background: #F1F8EE;
    border-color: #77B08C;
}
QPushButton[role='keycap']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #42A373, stop:0.5 #2F865C, stop:1 #246F4B);
    color: #FFFDF9;
    border: 2.5px solid #5BC995;
}

/* A2 Sculpted 2x3 Bluetooth Remote Keycaps */
QPushButton[role='remoteKey'] {
    min-height: 70px;
    border: 1.5px solid #EAE0CE;
    border-radius: 18px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFFDF9, stop:1 #F8F1E4);
    color: #203328;
    font-size: 15px;
    font-weight: 700;
    padding: 8px 13px;
    text-align: left;
}
QPushButton[role='remoteKey']:hover {
    background: #F0F8EC;
    border-color: #77B08C;
}
QPushButton[role='remoteKey'][accent='jade'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #EDF8EA, stop:1 #E3F4E2);
    border: 2px solid #58A470;
    color: #1C4B33;
}
QPushButton[role='remoteKey'][accent='jade']:hover {
    background: #DCF1DC;
    border-color: #2E7351;
}
QPushButton[role='remoteKey'][accent='amber'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FEF7E7, stop:1 #FCEFD2);
    border: 1.8px solid #E5B05A;
    color: #82490D;
}
QPushButton[role='remoteKey'][accent='amber']:hover {
    background: #FCE5B9;
    border-color: #CA7B23;
}
QPushButton[role='remoteKey']:disabled {
    color: #6B786F;
    border-color: #EAE1D2;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FBF9F4, stop:1 #F5EFE4);
}
QPushButton[role='remoteKey'][accent='jade']:disabled {
    color: #467259;
    border-color: #B4D7BE;
    background: #F2F9F0;
}
QPushButton[role='remoteKey'][accent='amber']:disabled {
    color: #99703E;
    border-color: #EAD0A2;
    background: #FDF7EB;
}

QPushButton:focus, QToolButton:focus { border: 3px solid #1E4D37; }
QPushButton:disabled { color: #8A968D; border-color: #E7E0D2; background: #F4EFE6; }

/* Accordion FAQ headers */
QPushButton[role='faqToggle'] {
    min-height: 50px;
    border: 1px solid #EBE2D2;
    border-radius: 16px;
    background: #FFFDF9;
    color: #203529;
    font-size: 16px;
    font-weight: 700;
    text-align: left;
    padding: 0 16px;
}
QPushButton[role='faqToggle']:hover { background: #F3F8EE; border-color: #BED6BC; }
QPushButton[role='faqToggle']:checked { background: #EEF6EA; border-color: #82B592; color: #1E5139; }

QProgressBar#cooldownBar {
    background: #EFE7D8;
    border: 0;
    border-radius: 7px;
}
QProgressBar#cooldownBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #35946F, stop:1 #65C49F);
    border-radius: 7px;
}

QLineEdit, QComboBox, QDateTimeEdit, QSpinBox {
    min-height: 44px;
    border: 1px solid #DDD4C3;
    border-radius: 14px;
    background: #FFFDF9;
    padding: 2px 12px;
    font-size: 15px;
    selection-background-color: #2E7351;
    selection-color: #FFFDF9;
}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus { border: 2.5px solid #2E7351; }
QLineEdit { placeholder-text-color: #56675A; }
QComboBox QAbstractItemView {
    background: #FFFDF9;
    border: 1px solid #DFD6C5;
    selection-background-color: #EAF4E6;
    selection-color: #203328;
}

QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 2px; }
QScrollBar::handle:vertical { background: #CFC6B2; border-radius: 5px; min-height: 44px; }
QScrollBar::handle:vertical:hover { background: #A2B8A6; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QCheckBox { spacing: 10px; min-height: 42px; padding: 2px 4px; border-radius: 8px; font-size: 16px; }
QCheckBox:focus { border: 2.5px solid #2E7351; }
QCheckBox::indicator { width: 22px; height: 22px; }

QToolTip {
    background: #FFFDF9; color: #203328;
    border: 1px solid #CADAC4; border-radius: 12px;
    font-size: 15px; padding: 8px 10px;
}
QDialog {
    background: #FDF9F0;
}
"""


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
