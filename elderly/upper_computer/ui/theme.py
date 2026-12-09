"""CareBloom V4.0 Luminous Pastel Aurora Theme — strictly adopting 汤圆十里 8-slide HEX palettes & 西瓜同学🍉 high-clarity glass.

Palette mapping (exact HEX from 汤圆十里 note 7701265358732836027):
- 03 Spring Green -> Blue Gray:  #CFFFBD -> #B9DFFF  (Hero 1 Wellness / Normal)
- 05 Aqua -> Rose Dust:          #ACFFF1 -> #FFDCDC  (Hero 3 Watering Guard / Active Step)
- 02 Blush Nude -> Sky Blue:     #FFEAE1 -> #B6FAFF  (Hero 2 Temperature / Sunrise Comfort)
- 06 Cream Buff -> Blue Gray:    #FFFFD0 -> #D8EFFF  (Aurora Canvas Top / Cold Protection)
- 01 Lime Zest -> Lilac Gray:    #DDFFC2 -> #EEE1FF  (Sidebar Active Pill / Completed Steps)
- 10 Cream -> Lavender:          #FFFFD0 -> #D2CDFF  (Bluetooth Remote Tile & Drawer Sheen)
- 04 Light Blue -> Blush Pink:   #DBDDFF -> #FFD0D0  (High-Temp / Fault / Retry Alert)
- 07 Mint Cyan -> Light Pink:    #B8F8EF -> #FFC5CE  (Reminder Coral Accents)
"""

COLORS = {
    "cream_buff": "#FFFFD0",
    "lime_zest": "#DDFFC2",
    "spring_green": "#CFFFBD",
    "blue_gray": "#B9DFFF",
    "sky_mist": "#D8EFFF",
    "aqua": "#ACFFF1",
    "sky_blue": "#B6FAFF",
    "blush_nude": "#FFEAE1",
    "rose_dust": "#FFDCDC",
    "blush_pink": "#FFD0D0",
    "light_pink": "#FFC5CE",
    "lilac_gray": "#EEE1FF",
    "lavender": "#D2CDFF",
    "light_blue": "#DBDDFF",
    # High-contrast senior-friendly ink tokens (>= 8:1 on frosted white glass)
    "ink": "#0F2B23",
    "ink_deep": "#0A221B",
    "secondary": "#435E56",
    "caption": "#5D766F",
    "emerald": "#0FA968",
    "emerald_dark": "#0B8050",
    "aqua_ink": "#0C7680",
    "coral": "#E55A52",
    "coral_ink": "#A82C33",
    "cold_ink": "#195A96",
    "hot_ink": "#A65314",
}

STYLESHEET = """
QWidget {
    color: #0F2B23;
    font-family: 'Microsoft YaHei UI', 'Microsoft YaHei', 'Segoe UI';
    font-size: 16px;
}
QMainWindow {
    background: #F4FBF8;
}
QWidget#shell {
    background: transparent;
}
QWidget#canvas, QStackedWidget { background: transparent; }
QLabel { background: transparent; }

QLabel[role='secondary'] { color: #435E56; font-size: 15px; }
QLabel[role='caption'] { color: #5D766F; font-size: 13px; }
QLabel[role='heading'] { font-size: 20px; font-weight: 700; color: #0E2A22; }
QLabel[role='brand'] { font-size: 22px; font-weight: 800; color: #0F2B23; }
QLabel[role='brandSub'] { font-size: 13px; font-weight: 600; color: #3D5B52; }
QLabel[role='sectionGroup'] { font-size: 14px; font-weight: 700; color: #2B4C42; padding-left: 4px; }
QLabel[role='stateTitle'] { font-size: 26px; font-weight: 800; color: #0D2921; }
QLabel[role='temperature'] { font-size: 46px; font-weight: 800; color: #0F5E3C; }
QLabel[role='soil'] { font-size: 32px; font-weight: 800; color: #0D2921; }
QLabel[role='metricNum'] { font-size: 26px; font-weight: 800; color: #0D2921; }
QLabel[role='cardTitle'] { font-size: 17px; font-weight: 700; color: #0E2A22; }

QLabel[role='demo'] {
    color: #7D420B;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 255, 208, 232), stop:1 rgba(255, 234, 225, 232));
    padding: 6px 14px;
    border-radius: 14px;
    font-size: 14px;
    font-weight: 700;
    border: 1px solid rgba(255, 255, 255, 230);
}

/* Floating Hero Action Strip inside 3D Plant Hero Card (matches V4-1!) */
QFrame[role='actionStripBox'] {
    background: rgba(255, 255, 255, 212);
    border: 1.5px solid rgba(255, 255, 255, 245);
    border-radius: 18px;
}
QFrame[role='actionStripBox'][tone='cold'] { background: rgba(232, 246, 255, 225); border-color: rgba(185, 223, 255, 240); }
QFrame[role='actionStripBox'][tone='hot'] { background: rgba(255, 244, 234, 228); border-color: rgba(255, 208, 208, 235); }
QFrame[role='actionStripBox'][tone='fault'] { background: rgba(255, 234, 234, 235); border-color: rgba(255, 197, 206, 245); }
QFrame[role='actionStripBox'][tone='offline'] { background: rgba(245, 248, 247, 222); border-color: rgba(255, 255, 255, 235); }

QLabel[role='actionStrip'] {
    background: transparent;
    color: #0E2D24;
    font-size: 16px;
    font-weight: 700;
}

/* Unified Hero Status Capsule (V4-1 / V4-2 luminous mint pill) */
QFrame[role='heroStatusPill'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(207, 255, 189, 228), stop:1 rgba(172, 255, 241, 228));
    border: 1.4px solid rgba(255, 255, 255, 240);
    border-radius: 17px;
    min-height: 34px;
}
QFrame[role='heroStatusPill'][tone='aqua'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(172, 255, 241, 238), stop:1 rgba(182, 250, 255, 238));
    border-color: #FFFFFF;
}
QFrame[role='heroStatusPill'][tone='cold'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(216, 239, 255, 238), stop:1 rgba(185, 223, 255, 238));
    border-color: #FFFFFF;
}
QFrame[role='heroStatusPill'][tone='hot'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 255, 208, 238), stop:1 rgba(255, 234, 225, 238));
    border-color: #FFFFFF;
}
QFrame[role='heroStatusPill'][tone='fault'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 208, 208, 240), stop:1 rgba(255, 197, 206, 240));
    border-color: #FFFFFF;
}
QFrame[role='heroStatusPill'][tone='offline'] {
    background: rgba(242, 247, 246, 230);
    border-color: rgba(255, 255, 255, 235);
}

/* Crisp Luminous Mini & Standard Pills */
QLabel[pill='true'], QFrame[pill='true'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #CFFFBD, stop:1 #ACFFF1);
    color: #0D593C;
    border: 1px solid rgba(255, 255, 255, 225);
    border-radius: 13px;
    min-height: 24px;
    padding: 2px 12px;
    font-size: 13px;
    font-weight: 700;
}
QFrame[pill='true'] {
    padding: 0;
}
QLabel[pill='true'][compactPill='true'] {
    border-radius: 10px;
    min-height: 20px;
    padding: 1px 9px;
    font-size: 12px;
    font-weight: 700;
}
QLabel[pill='true'][tone='normal'], QFrame[pill='true'][tone='normal'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #D4FAD0, stop:1 #B6F7E8);
    color: #0E6040;
}
QLabel[pill='true'][tone='aqua'], QFrame[pill='true'][tone='aqua'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ACFFF1, stop:1 #B6FAFF);
    color: #0B5E69;
}
QLabel[pill='true'][tone='cold'], QFrame[pill='true'][tone='cold'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #D8EFFF, stop:1 #B9DFFF);
    color: #164F84;
}
QLabel[pill='true'][tone='hot'], QFrame[pill='true'][tone='hot'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FFEAE1, stop:1 #FFD5C4);
    color: #9E4315;
}
QLabel[pill='true'][tone='fault'], QFrame[pill='true'][tone='fault'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FFD0D0, stop:1 #FFC5CE);
    color: #A62830;
}
QLabel[pill='true'][tone='offline'], QFrame[pill='true'][tone='offline'] {
    background: rgba(235, 242, 240, 230);
    color: #4D655E;
}
QLabel[pill='true'][tone='activeTag'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10B070, stop:1 #16B8A8);
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    min-height: 20px;
    font-size: 12px;
    font-weight: 700;
    padding: 1px 9px;
}

/* Frosted Translucent Glass Panels */
QFrame[role='panel'] {
    background: rgba(255, 255, 255, 198);
    border: 1.4px solid rgba(255, 255, 255, 238);
    border-radius: 22px;
}
QFrame[role='softTile'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(255, 255, 255, 218), stop:1 rgba(236, 252, 247, 192));
    border: 1.3px solid rgba(255, 255, 255, 238);
    border-radius: 18px;
}
QFrame[role='paramTile'] {
    background: rgba(255, 255, 255, 210);
    border: 1.3px solid rgba(255, 255, 255, 238);
    border-radius: 18px;
}
QFrame[role='keyDetail'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(207, 255, 189, 178), stop:1 rgba(182, 250, 255, 178));
    border: 1.5px solid rgba(255, 255, 255, 238);
    border-radius: 20px;
}
QFrame[role='pausedBanner'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255, 234, 225, 236), stop:1 rgba(255, 208, 208, 232));
    border: 1.4px solid rgba(255, 255, 255, 235);
    border-radius: 16px;
}
QFrame[role='timelineCard'] {
    background: rgba(255, 255, 255, 208);
    border: 1.4px solid rgba(255, 255, 255, 240);
    border-radius: 18px;
}
QFrame[role='remoteLcd'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(207, 255, 189, 145), stop:1 rgba(172, 255, 241, 165));
    border: 1.4px solid rgba(255, 255, 255, 235);
    border-radius: 20px;
}

/* Segmented Toggle Container (曲线 | 日记, matches V4-1 / V4-2!) */
QFrame[role='segWrap'] {
    background: rgba(235, 244, 243, 215);
    border: 1.2px solid rgba(255, 255, 255, 235);
    border-radius: 16px;
}
QPushButton[role='segBtn'] {
    min-height: 30px;
    border: none;
    border-radius: 14px;
    padding: 0 14px;
    background: transparent;
    color: #3E5D55;
    font-size: 13px;
    font-weight: 700;
}
QPushButton[role='segBtn']:hover {
    color: #0F2B23;
    background: rgba(255, 255, 255, 110);
}
QPushButton[role='segBtn']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #11A86E, stop:1 #16B8A6);
    color: #FFFFFF;
}

/* Floating Sidebar Navigation Items (background drawn smoothly by Sliding Active Indicator!) */
QPushButton[role='sideNav'] {
    min-height: 48px;
    border: 1.2px solid transparent;
    border-radius: 16px;
    padding: 0 14px;
    background: transparent;
    color: #244038;
    font-size: 16px;
    font-weight: 700;
    text-align: left;
}
QPushButton[role='sideNav']:hover {
    background: rgba(255, 255, 255, 130);
    color: #0D2921;
}
QPushButton[role='sideNav']:checked {
    background: transparent;
    color: #092B20;
    border: 1.2px solid transparent;
}
QPushButton[role='sideNav']:focus {
    border: 2.5px solid #0FA968;
}

/* Sidebar Bottom Compact Utility Pills */
QPushButton[role='sideUtil'] {
    min-height: 36px;
    border: 1.2px solid rgba(255, 255, 255, 235);
    border-radius: 14px;
    padding: 0 10px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(221, 255, 194, 170), stop:1 rgba(216, 239, 255, 175));
    color: #164437;
    font-size: 13px;
    font-weight: 700;
}
QPushButton[role='sideUtil']:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(207, 255, 189, 235), stop:1 rgba(182, 250, 255, 235));
}
QPushButton[role='sideUtil']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10A86D, stop:1 #16B8A6);
    color: #FFFFFF;
    border-color: rgba(255, 255, 255, 220);
}

/* Header & Filter Utility Pills */
QPushButton[role='utilPill'] {
    min-height: 40px;
    border: 1.3px solid rgba(255, 255, 255, 240);
    border-radius: 20px;
    padding: 0 16px;
    background: rgba(255, 255, 255, 212);
    color: #17382F;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[role='utilPill']:hover {
    background: rgba(255, 255, 255, 245);
    border-color: #9EEBD9;
}
QPushButton[role='utilPill']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #CFFFBD, stop:1 #ACFFF1);
    color: #0B563A;
    border: 1.5px solid #35C496;
}

/* Quick Time-Range Chips */
QPushButton[role='chipPill'] {
    min-height: 36px;
    border: 1.2px solid rgba(255, 255, 255, 235);
    border-radius: 18px;
    padding: 0 16px;
    background: rgba(255, 255, 255, 195);
    color: #2B4840;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[role='chipPill']:hover {
    background: rgba(255, 255, 255, 240);
    border-color: #A2ECDA;
}
QPushButton[role='chipPill']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #11A86E, stop:1 #16B8A6);
    color: #FFFFFF;
    border-color: rgba(255, 255, 255, 210);
}

/* Circular Glass Icon Controls (Collapse « / » / Close × / Pause / Pin) */
QPushButton[role='iconCircle'] {
    min-height: 34px; min-width: 34px; max-height: 34px; max-width: 34px;
    border: 1.3px solid rgba(255, 255, 255, 240);
    border-radius: 17px;
    padding: 0;
    background: rgba(255, 255, 255, 205);
    color: #1F443A;
    font-size: 14px;
    font-weight: 700;
}
QPushButton[role='iconCircle']:hover {
    background: rgba(255, 255, 255, 248);
    border-color: #82E6CE;
}
QPushButton[role='iconCircle']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #11A86E, stop:1 #16B8A6);
    color: #FFFFFF;
}

/* Standard & Primary Luminous Buttons */
QPushButton, QToolButton {
    min-height: 48px;
    border: 1.4px solid rgba(255, 255, 255, 240);
    border-radius: 20px;
    padding: 0 20px;
    background: rgba(255, 255, 255, 214);
    color: #12362C;
    font-size: 15px;
    font-weight: 700;
}
QPushButton:hover, QToolButton:hover {
    background: rgba(255, 255, 255, 248);
    border-color: #8AE8D2;
}
QPushButton:pressed, QToolButton:pressed {
    background: #E2FAF2;
    color: #0B2D23;
}
QPushButton[role='primary'], QPushButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10A76C, stop:1 #16B8A8);
    color: #FFFFFF;
    border: 1.5px solid rgba(255, 255, 255, 210);
}
QPushButton[role='primary']:hover, QPushButton:checked:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0D915E, stop:1 #129F92);
    color: #FFFFFF;
}

/* HelpPage S1-S4 Large Luminous Ceramic Keycaps */
QPushButton[role='keycap'] {
    min-height: 88px;
    border: 1.6px solid rgba(255, 255, 255, 245);
    border-radius: 22px;
    background: rgba(255, 255, 255, 218);
    color: #0F2B23;
    font-size: 17px;
    font-weight: 700;
    padding: 12px 14px;
}
QPushButton[role='keycap']:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(221, 255, 194, 210), stop:1 rgba(182, 250, 255, 210));
    border-color: #FFFFFF;
}
QPushButton[role='keycap']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #14B574, stop:0.55 #16BBA2, stop:1 #24B8C4);
    color: #FFFFFF;
    border: 2px solid #FFFFFF;
}

/* V4-2 Luminous 2x3 Bluetooth Remote Glass Keycaps */
QPushButton[role='remoteKey'] {
    min-height: 70px;
    border: 1.5px solid rgba(255, 255, 255, 245);
    border-radius: 18px;
    background: rgba(255, 255, 255, 222);
    color: #0F2B23;
    font-size: 15px;
    font-weight: 700;
    padding: 8px 13px;
    text-align: left;
}
QPushButton[role='remoteKey']:hover {
    background: rgba(255, 255, 255, 252);
    border-color: #7EEAD4;
}
QPushButton[role='remoteKey'][accent='jade'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(207, 255, 189, 232), stop:1 rgba(172, 255, 241, 232));
    border: 2px solid #35D4B0;
    color: #0A3C2C;
}
QPushButton[role='remoteKey'][accent='jade']:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #BDFFAD, stop:1 #95FFF0);
    border-color: #14B584;
}
QPushButton[role='remoteKey'][accent='amber'] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(255, 234, 225, 238), stop:1 rgba(255, 208, 208, 235));
    border: 1.8px solid #F4A6A6;
    color: #8A2C2E;
}
QPushButton[role='remoteKey'][accent='amber']:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFDFD2, stop:1 #FFC2C6);
    border-color: #E3787C;
}
QPushButton[role='remoteKey']:disabled {
    color: #6B817A;
    border-color: rgba(255, 255, 255, 205);
    background: rgba(248, 251, 250, 188);
}
QPushButton[role='remoteKey'][accent='jade']:disabled {
    color: #3D7764;
    border-color: rgba(154, 232, 206, 200);
    background: rgba(226, 252, 242, 195);
}
QPushButton[role='remoteKey'][accent='amber']:disabled {
    color: #9A6466;
    border-color: rgba(245, 202, 202, 205);
    background: rgba(255, 240, 238, 195);
}

QPushButton:focus, QToolButton:focus { border: 2.5px solid #0FA968; }
QPushButton:disabled { color: #7F948D; border-color: rgba(255, 255, 255, 190); background: rgba(245, 248, 247, 180); }

/* Accordion FAQ headers */
QPushButton[role='faqToggle'] {
    min-height: 48px;
    border: 1.3px solid rgba(255, 255, 255, 240);
    border-radius: 16px;
    background: rgba(255, 255, 255, 212);
    color: #0F2B23;
    font-size: 15px;
    font-weight: 700;
    text-align: left;
    padding: 0 16px;
}
QPushButton[role='faqToggle']:hover { background: rgba(255, 255, 255, 245); border-color: #92EAD6; }
QPushButton[role='faqToggle']:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(207, 255, 189, 210), stop:1 rgba(182, 250, 255, 210));
    border-color: #FFFFFF;
    color: #0B4633;
}

QLineEdit, QComboBox, QDateTimeEdit, QSpinBox {
    min-height: 42px;
    border: 1.3px solid rgba(255, 255, 255, 240);
    border-radius: 14px;
    background: rgba(255, 255, 255, 224);
    padding: 2px 12px;
    font-size: 15px;
    selection-background-color: #10A76C;
    selection-color: #FFFFFF;
}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus, QSpinBox:focus { border: 2px solid #0FA968; }
QLineEdit { placeholder-text-color: #56675A; }
QComboBox QAbstractItemView {
    background: #FFFFFF;
    border: 1px solid #D2EBE5;
    selection-background-color: #DCFAEE;
    selection-color: #0F2B23;
}

QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 4px 2px; }
QScrollBar::handle:vertical { background: rgba(65, 128, 112, 110); border-radius: 4.5px; min-height: 44px; }
QScrollBar::handle:vertical:hover { background: rgba(16, 168, 108, 175); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QCheckBox { spacing: 10px; min-height: 42px; padding: 2px 4px; border-radius: 8px; font-size: 16px; }
QCheckBox:focus { border: 2px solid #0FA968; }
QCheckBox::indicator { width: 22px; height: 22px; }

QToolTip {
    background: rgba(255, 255, 255, 246);
    color: #0F2B23;
    border: 1.2px solid #9EEBD9;
    border-radius: 12px;
    font-size: 14px;
    padding: 8px 10px;
}
QDialog {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #F8FFF2, stop:0.5 #F2FAFF, stop:1 #FFF4F2);
}
"""


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
