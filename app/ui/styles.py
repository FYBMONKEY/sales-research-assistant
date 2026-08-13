"""Central visual tokens and stylesheet for the desktop application."""

from pathlib import Path

COLORS = {
    "background": "#F7F7F5",
    "surface": "#FFFFFF",
    "surface_subtle": "#FAFAF8",
    "border": "#DFE2DE",
    "border_strong": "#CDD2CD",
    "text_primary": "#252A27",
    "text_secondary": "#69716C",
    "text_tertiary": "#929A95",
    "accent": "#356451",
    "accent_hover": "#2C5444",
    "accent_soft": "#EAF0EC",
    "danger": "#A04A42",
    "danger_soft": "#F8EFED",
    "sidebar": "#232927",
    "sidebar_hover": "#2D3531",
    "sidebar_active": "#323C37",
    "sidebar_text": "#D7DDD9",
    "sidebar_muted": "#87918B",
}

SIDEBAR_WIDTH = 224
CONTENT_MAX_WIDTH = 1180
PAGE_PADDING = 32
SECTION_GAP = 24
CONTROL_HEIGHT = 40
TABLE_ROW_HEIGHT = 34

_ICON_DIR = Path(__file__).resolve().parent / "icons"


_QSS = r"""
* {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: @text_primary;
    outline: none;
}
QMainWindow { background: @background; }
QWidget { background: transparent; }
QWidget#pageCanvas, QWidget#scrollContents { background: @background; }
QScrollArea#pageScroll { background: @background; border: none; }
QScrollArea#pageScroll > QWidget > QWidget { background: @background; }

QFrame#sidebar { background: @sidebar; border: none; }
QLabel#brand {
    background: transparent;
    color: #F2F4F1;
    font-size: 17px;
    font-weight: 600;
    line-height: 1.35;
    padding: 2px 8px 18px 8px;
}
QLabel#navSection {
    background: transparent;
    color: @sidebar_muted;
    font-size: 11px;
    font-weight: 500;
    padding: 18px 11px 6px 11px;
}
QPushButton#navButton {
    color: @sidebar_text;
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 3px;
    text-align: left;
    padding: 7px 10px;
    min-height: 22px;
    font-size: 14px;
    font-weight: 400;
}
QPushButton#navButton:hover { background: @sidebar_hover; color: #FFFFFF; }
QPushButton#navButton:checked {
    background: @sidebar_active;
    border-left: 3px solid @accent;
    color: #FFFFFF;
    font-weight: 500;
}
QLabel#versionLabel {
    background: transparent;
    color: @sidebar_muted;
    font-size: 11px;
    padding: 8px;
}

QLabel#pageTitle { font-size: 27px; font-weight: 600; color: @text_primary; }
QLabel#pageSubtitle { color: @text_secondary; font-size: 13px; }
QLabel#sectionTitle { font-size: 15px; font-weight: 600; color: @text_primary; }
QLabel#sectionMeta { color: @text_tertiary; font-size: 12px; }
QLabel#fieldLabel { color: @text_primary; font-size: 13px; font-weight: 500; }
QLabel#helperText { color: @text_secondary; font-size: 12px; }
QFrame#divider { background: @border; border: none; max-height: 1px; min-height: 1px; }

QFrame#surfacePanel {
    background: @surface;
    border: 1px solid @border;
    border-radius: 5px;
}
QFrame#sectionPanel { background: transparent; border: none; }
QFrame#metricsStrip {
    background: @surface;
    border: 1px solid @border;
    border-radius: 5px;
}
QFrame#competitorScope {
    background: @surface_subtle;
    border: 1px solid @border;
    border-radius: 5px;
}
QLabel#scopeWarning {
    color: @danger;
    background: @danger_soft;
    border: 1px solid #E6CBC7;
    border-radius: 4px;
    padding: 7px 9px;
    font-size: 12px;
}
QLabel#metricValue { font-size: 21px; font-weight: 600; color: @text_primary; }
QLabel#metricLabel { color: @text_secondary; font-size: 11px; }

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background: @surface;
    border: 1px solid @border_strong;
    border-radius: 5px;
    padding: 7px 10px;
    selection-background-color: @accent;
    selection-color: #FFFFFF;
}
QLineEdit, QComboBox, QSpinBox { min-height: 24px; max-height: 24px; }
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid @accent;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {
    color: @text_tertiary;
    background: #F0F1EF;
    border-color: @border;
}
QComboBox QAbstractItemView {
    background: @surface;
    color: @text_primary;
    border: 1px solid @border_strong;
    border-radius: 5px;
    selection-background-color: @accent_soft;
    selection-color: @text_primary;
}
QSpinBox { padding-right: 30px; }
QSpinBox::up-button, QSpinBox::down-button {
    subcontrol-origin: border;
    width: 26px;
    background: #F3F4F1;
    border-left: 1px solid @border_strong;
}
QSpinBox::up-button {
    subcontrol-position: top right;
    border-bottom: 1px solid @border;
    border-top-right-radius: 4px;
}
QSpinBox::down-button {
    subcontrol-position: bottom right;
    border-bottom-right-radius: 4px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover { background: @accent_soft; }
QSpinBox::up-button:pressed, QSpinBox::down-button:pressed { background: #DDE8E1; }
QSpinBox::up-arrow { image: url("@spin_up_icon"); width: 10px; height: 6px; }
QSpinBox::down-arrow { image: url("@spin_down_icon"); width: 10px; height: 6px; }

QCheckBox {
    spacing: 8px;
    color: @text_primary;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    background: @surface;
    border: 1px solid @border_strong;
    border-radius: 3px;
}
QCheckBox::indicator:hover {
    background: @surface_subtle;
    border-color: @accent;
}
QCheckBox::indicator:checked {
    background: @accent;
    border: 1px solid @accent;
    image: url("@check_icon");
}
QCheckBox::indicator:checked:hover {
    background: @accent_hover;
    border-color: @accent_hover;
}
QCheckBox:disabled {
    color: @text_tertiary;
}
QCheckBox::indicator:disabled {
    background: #F0F1EF;
    border-color: @border;
}
QCheckBox::indicator:checked:disabled {
    background: #AFC4B8;
    border-color: #AFC4B8;
    image: url("@check_icon");
}

QPushButton {
    background: @surface;
    border: 1px solid @border_strong;
    border-radius: 5px;
    padding: 6px 13px;
    min-height: 24px;
    font-weight: 500;
}
QPushButton:hover { background: @surface_subtle; border-color: #AEB6B0; }
QPushButton:pressed { background: #F0F2EF; }
QPushButton:disabled { color: @text_tertiary; background: #F0F1EF; border-color: @border; }
QPushButton#primary { background: @accent; border-color: @accent; color: #FFFFFF; font-weight: 600; }
QPushButton#primary:hover { background: @accent_hover; border-color: @accent_hover; }
QPushButton#danger { color: @danger; background: @surface; border-color: #D9C7C4; }
QPushButton#danger:hover { background: @danger_soft; border-color: #C9A7A2; }
QPushButton#tableAction { padding: 4px 10px; min-height: 20px; font-size: 12px; }
QToolButton#revealButton {
    background: @surface;
    border: 1px solid @border_strong;
    border-radius: 5px;
    padding: 7px 10px;
    min-width: 40px;
    min-height: 24px;
    color: @text_secondary;
    font-size: 12px;
    font-weight: 500;
}
QToolButton#revealButton:hover { background: @surface_subtle; border-color: #AEB6B0; color: @text_primary; }
QToolButton#revealButton:checked { background: @accent_soft; border-color: #AFC4B8; color: @accent; }

QTableWidget {
    background: @surface;
    alternate-background-color: @surface_subtle;
    border: 1px solid @border;
    border-radius: 4px;
    gridline-color: transparent;
    selection-background-color: @accent_soft;
    selection-color: @text_primary;
}
QTableWidget::item { border-bottom: 1px solid #ECEEEC; padding: 5px 8px; }
QTableWidget::item:selected { background: @accent_soft; color: @text_primary; }
QHeaderView::section {
    background: #F2F3F0;
    color: @text_secondary;
    border: none;
    border-bottom: 1px solid @border;
    padding: 7px 8px;
    font-size: 12px;
    font-weight: 600;
}
QTableCornerButton::section { background: #F2F3F0; border: none; border-bottom: 1px solid @border; }
QTableWidget#statusTable { border-left: none; border-right: none; border-bottom: none; border-radius: 0; }
QTableWidget#statusTable::item { background: transparent; }

QProgressBar {
    border: none;
    background: #E3E6E2;
    min-height: 7px;
    max-height: 7px;
    border-radius: 3px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk { background: @accent; border-radius: 3px; }

QPlainTextEdit#logView {
    background: @surface_subtle;
    border: 1px solid @border;
    border-radius: 4px;
    color: #3D4540;
    font-family: "Consolas", "Microsoft YaHei UI", monospace;
    font-size: 12px;
    padding: 9px 10px;
}

QScrollBar:vertical { width: 9px; margin: 1px; background: transparent; }
QScrollBar::handle:vertical { background: #C5CAC6; min-height: 32px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: #AEB5B0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { height: 9px; background: transparent; }
QScrollBar::handle:horizontal { background: #C5CAC6; min-width: 32px; border-radius: 4px; }
QToolTip { background: @sidebar; color: #FFFFFF; border: none; padding: 5px 7px; }
QMessageBox, QDialog { background: @background; }
"""

APP_STYLESHEET = _QSS
# Replace longer token names first. Several tokens share prefixes (for example
# ``sidebar`` / ``sidebar_text`` and ``accent`` / ``accent_hover``); replacing
# a short token first would corrupt the longer token into an invalid color.
for _name in sorted(COLORS, key=len, reverse=True):
    APP_STYLESHEET = APP_STYLESHEET.replace(f"@{_name}", COLORS[_name])
APP_STYLESHEET = APP_STYLESHEET.replace("@spin_up_icon", (_ICON_DIR / "spin-up.svg").as_posix())
APP_STYLESHEET = APP_STYLESHEET.replace("@spin_down_icon", (_ICON_DIR / "spin-down.svg").as_posix())
APP_STYLESHEET = APP_STYLESHEET.replace("@check_icon", (_ICON_DIR / "check.svg").as_posix())
