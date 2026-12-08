"""Centralized dark navy/cyan/violet glassmorphism theme for FRIDAY."""

APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #040814;
    color: #E8F1FF;
    font-family: 'Segoe UI', 'Inter', sans-serif;
    font-size: 13px;
}

QLabel {
    background-color: transparent;
}

QStatusBar {
    background-color: #060C1D;
    color: #93B4E0;
    border-top: 1px solid rgba(56, 189, 248, 0.16);
    padding: 4px 12px;
}

QFrame#sidebar {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 0, y2: 1,
        stop: 0 #070E23,
        stop: 1 #050918
    );
    border-right: 1px solid rgba(56, 189, 248, 0.22);
}

QFrame#glassPanel {
    background-color: rgba(11, 21, 46, 0.78);
    border: 1px solid rgba(56, 189, 248, 0.24);
    border-radius: 16px;
}

QFrame#heroStage {
    background: qradialgradient(
        cx: 0.5, cy: 0.45, radius: 0.75,
        stop: 0 rgba(16, 42, 84, 0.65),
        stop: 0.6 rgba(8, 17, 40, 0.88),
        stop: 1 rgba(4, 9, 22, 0.96)
    );
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 20px;
}

QFrame#subCard {
    background-color: rgba(14, 27, 58, 0.72);
    border: 1px solid rgba(99, 102, 241, 0.24);
    border-radius: 12px;
}

QLabel#brandTitle {
    font-size: 26px;
    font-weight: 700;
    color: #7DD3FC;
    letter-spacing: 4px;
    background: transparent;
}

QLabel#brandSubtitle {
    font-size: 10px;
    font-weight: 600;
    color: #7D98C4;
    letter-spacing: 2px;
    background: transparent;
}

QLabel#pageHeading {
    font-size: 24px;
    font-weight: 700;
    color: #F0F6FF;
    background: transparent;
}

QLabel#pageSubtitle {
    font-size: 12px;
    color: #8BA6D1;
    background: transparent;
}

QLabel#sectionTitle {
    font-size: 11px;
    font-weight: 700;
    color: #7DD3FC;
    letter-spacing: 1.5px;
    background: transparent;
}

QLabel#metricValue {
    font-size: 22px;
    font-weight: 700;
    color: #38BDF8;
    background: transparent;
}

QLabel#statusOnline {
    color: #34D399;
    font-weight: 700;
    font-size: 12px;
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(52, 211, 153, 0.35);
    border-radius: 10px;
    padding: 4px 10px;
}

QLabel#statusOffline {
    color: #FBBF24;
    font-weight: 700;
    font-size: 12px;
    background: rgba(245, 158, 11, 0.12);
    border: 1px solid rgba(251, 191, 36, 0.35);
    border-radius: 10px;
    padding: 4px 10px;
}

QPushButton {
    background-color: rgba(16, 31, 66, 0.85);
    color: #DCEBFF;
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 10px;
    padding: 9px 14px;
    text-align: left;
}

QPushButton:hover {
    background-color: rgba(25, 50, 102, 0.92);
    border-color: #38BDF8;
}

QPushButton:pressed {
    background-color: rgba(34, 66, 128, 0.95);
}

QPushButton:checked {
    background-color: rgba(56, 189, 248, 0.18);
    border: 1px solid #38BDF8;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton:disabled {
    background-color: rgba(15, 23, 42, 0.55);
    color: #5C6F91;
    border-color: rgba(56, 189, 248, 0.1);
}

QPushButton#activeNav {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 rgba(56, 189, 248, 0.25),
        stop: 1 rgba(139, 92, 246, 0.25)
    );
    border: 1px solid #38BDF8;
    color: #FFFFFF;
    font-weight: 700;
}

QPushButton#primary {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #0284C7,
        stop: 1 #6D28D9
    );
    border: 1px solid rgba(125, 211, 252, 0.55);
    color: #FFFFFF;
    font-weight: 700;
    padding: 10px 18px;
    text-align: center;
}

QPushButton#primary:hover {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #0EA5E9,
        stop: 1 #7C3AED
    );
    border-color: #7DD3FC;
}

QPushButton#micIdle {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #0EA5E9,
        stop: 1 #7C3AED
    );
    border: 2px solid #7DD3FC;
    border-radius: 23px;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 13px;
    padding: 8px 16px;
    text-align: center;
}

QPushButton#micActive {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #EF4444,
        stop: 1 #B91C1C
    );
    border: 2px solid #FCA5A5;
    border-radius: 23px;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 13px;
    padding: 8px 16px;
    text-align: center;
}

QPushButton#danger {
    background-color: rgba(127, 29, 29, 0.65);
    border: 1px solid rgba(248, 113, 113, 0.55);
    color: #FEE2E2;
    font-weight: 600;
    text-align: center;
}

QPushButton#danger:hover {
    background-color: rgba(185, 28, 28, 0.8);
}

QPushButton#chip {
    background-color: rgba(15, 28, 60, 0.8);
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 12px;
}

QPushButton#chip:hover {
    border-color: #38BDF8;
    background-color: rgba(28, 52, 102, 0.9);
}

QLineEdit, QComboBox, QTextEdit, QPlainTextEdit {
    background-color: rgba(8, 16, 36, 0.92);
    border: 1px solid rgba(56, 189, 248, 0.30);
    border-radius: 10px;
    padding: 8px 12px;
    color: #F0F6FF;
}

QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #38BDF8;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #0B1530;
    color: #F0F6FF;
    border: 1px solid #38BDF8;
    selection-background-color: #1D4ED8;
}

QTextBrowser {
    background-color: transparent;
    border: none;
    color: #E8F1FF;
}

QListWidget {
    background-color: rgba(8, 16, 36, 0.72);
    border: 1px solid rgba(56, 189, 248, 0.2);
    border-radius: 10px;
    padding: 4px;
    color: #E8F1FF;
    outline: none;
}

QListWidget::item {
    padding: 8px 10px;
    border-radius: 8px;
    margin-bottom: 2px;
}

QListWidget::item:selected {
    background-color: rgba(56, 189, 248, 0.22);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: #FFFFFF;
}

QListWidget::item:hover {
    background-color: rgba(30, 58, 118, 0.45);
}

QSlider::groove:horizontal {
    height: 6px;
    background: rgba(30, 58, 118, 0.6);
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #38BDF8;
    border: 2px solid #E0F2FE;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 9px;
}

QSlider::sub-page:horizontal {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #0EA5E9,
        stop: 1 #8B5CF6
    );
    border-radius: 3px;
}

QCheckBox {
    spacing: 8px;
    color: #DCEBFF;
    background: transparent;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid rgba(56, 189, 248, 0.45);
    background-color: rgba(8, 16, 36, 0.9);
}

QCheckBox::indicator:checked {
    background-color: #0EA5E9;
    border-color: #7DD3FC;
}

QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    background: rgba(8, 16, 36, 0.4);
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: rgba(56, 189, 248, 0.35);
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(56, 189, 248, 0.65);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QTableWidget {
    background-color: rgba(7, 13, 30, 0.85);
    alternate-background-color: rgba(12, 22, 48, 0.55);
    border: 1px solid rgba(56, 189, 248, 0.20);
    border-radius: 10px;
    gridline-color: rgba(56, 189, 248, 0.10);
    color: #E2ECFF;
    selection-background-color: rgba(56, 189, 248, 0.20);
    selection-color: #FFFFFF;
}

QTableWidget::item {
    padding: 5px 8px;
    border: none;
}

QHeaderView::section {
    background-color: rgba(12, 24, 52, 0.95);
    color: #7DD3FC;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
    border: none;
    border-bottom: 1px solid rgba(56, 189, 248, 0.25);
    border-right: 1px solid rgba(56, 189, 248, 0.10);
    padding: 6px 8px;
}

QPlainTextEdit#logConsole {
    background-color: #050914;
    border: 1px solid rgba(56, 189, 248, 0.22);
    border-radius: 10px;
    color: #B8D4F5;
    font-family: 'Cascadia Mono', 'Consolas', 'Courier New', monospace;
    font-size: 11.5px;
    padding: 8px;
}
"""
