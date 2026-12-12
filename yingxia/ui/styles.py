"""Obsidian Glass x Neon Accent QSS theme for YingXia Windows Desktop."""

OBSIDIAN_QSS = """
QMainWindow, QDialog {
    background-color: #090C14;
    color: #F3F6FF;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #E7ECF8;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}

QFrame#HeaderBar {
    background-color: #0F1422;
    border: 1px solid #1E273D;
    border-radius: 16px;
}

QFrame#InputCard, QFrame#MediaCard, QFrame#QueueCard, QFrame#EmptyStateCard {
    background-color: #111626;
    border: 1px solid #1E2740;
    border-radius: 16px;
}

QFrame#MediaCard:hover {
    border: 1px solid #2D3B61;
}

QLabel#BrandTitle {
    font-size: 20px;
    font-weight: 700;
    color: #FFFFFF;
}

QLabel#BrandSub {
    font-size: 12px;
    color: #8C98B8;
}

QLabel#BadgePill {
    background-color: #16263A;
    color: #25F4EE;
    border: 1px solid #204A5E;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#ZeroResiduePill {
    background-color: #132A24;
    color: #34D399;
    border: 1px solid #1E5445;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#CardTitle {
    font-size: 15px;
    font-weight: 700;
    color: #FFFFFF;
}

QLabel#MetaText {
    font-size: 12px;
    color: #93A0C2;
}

QLabel#BestQualityTag {
    background-color: #2B1322;
    color: #FF5B7D;
    border: 1px solid #59203A;
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}

QPlainTextEdit, QLineEdit {
    background-color: #0A0E19;
    border: 1px solid #232D48;
    border-radius: 12px;
    padding: 10px 12px;
    color: #F4F7FF;
    selection-background-color: #25F4EE;
    selection-color: #090C14;
}

QPlainTextEdit:focus, QLineEdit:focus {
    border: 1px solid #25F4EE;
}

QPushButton {
    background-color: #1A2236;
    color: #E7ECF8;
    border: 1px solid #293554;
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #222D48;
    border-color: #3A4C78;
}

QPushButton:pressed {
    background-color: #151C2E;
}

QPushButton:disabled {
    background-color: #131826;
    color: #5C6784;
    border-color: #1C2336;
}

QPushButton#PrimaryBtn {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FE2C55, stop:1 #FF5E7E);
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 9px 20px;
    font-size: 13px;
    font-weight: 700;
}

QPushButton#PrimaryBtn:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FF3B63, stop:1 #FF708D);
}

QPushButton#CyanBtn {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00D2CB, stop:1 #25F4EE);
    color: #061218;
    border: none;
    border-radius: 10px;
    padding: 8px 16px;
    font-weight: 700;
}

QPushButton#CyanBtn:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1AE5DE, stop:1 #4FF9F4);
}

QPushButton#GhostBtn {
    background-color: transparent;
    border: 1px solid #26314E;
    color: #B4C0DE;
}

QPushButton#GhostBtn:hover {
    background-color: #182035;
    color: #FFFFFF;
}

QPushButton#WebActiveBtn {
    background-color: #122B28;
    border: 1px solid #25F4EE;
    color: #25F4EE;
}

QComboBox {
    background-color: #0C111E;
    border: 1px solid #263352;
    border-radius: 10px;
    padding: 7px 12px;
    color: #F3F6FF;
    min-height: 20px;
}

QComboBox:hover {
    border-color: #25F4EE;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #111626;
    border: 1px solid #2A385C;
    selection-background-color: #1E2C4D;
    selection-color: #25F4EE;
    color: #F3F6FF;
    outline: 0;
}

QProgressBar {
    background-color: #0A0E19;
    border: 1px solid #1E2740;
    border-radius: 6px;
    text-align: center;
    height: 12px;
    color: #FFFFFF;
    font-size: 10px;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #25F4EE, stop:1 #FE2C55);
    border-radius: 5px;
}

QScrollArea {
    background: transparent;
    border: none;
}

QScrollBar:vertical {
    background: #0A0E19;
    width: 8px;
    margin: 2px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #24304E;
    min-height: 30px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #364770;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QCheckBox {
    spacing: 8px;
    color: #CBD5F0;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #35456E;
    background-color: #0B101D;
}

QCheckBox::indicator:checked {
    background-color: #25F4EE;
    border-color: #25F4EE;
}
"""
