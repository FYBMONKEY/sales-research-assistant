APP_STYLESHEET = r"""
* { font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; font-size: 13px; color: #222825; }
QMainWindow, QWidget { background: #f6f6f3; }
QFrame#sidebar { background: #222825; border: none; }
QLabel#brand { color: #f5f4ef; font-size: 15px; font-weight: 600; padding: 6px 2px 18px 2px; }
QLabel#navSection { color: #8e9993; font-size: 11px; font-weight: 600; padding: 14px 10px 5px; }
QPushButton#navButton { color: #cbd1cd; background: transparent; border: none; text-align: left; padding: 9px 12px; border-radius: 3px; }
QPushButton#navButton:hover { background: #303733; color: white; }
QPushButton#navButton:checked { background: #3d4a43; color: white; font-weight: 600; }
QLabel#pageTitle { font-size: 22px; font-weight: 650; }
QLabel#pageSubtitle { color: #6a736e; }
QLabel#sectionTitle { font-size: 14px; font-weight: 600; }
QLabel#metricValue { font-size: 22px; font-weight: 650; color: #315f4e; }
QLabel#metricLabel { color: #717a75; font-size: 11px; }
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox { background: white; border: 1px solid #d4d7d3; border-radius: 3px; padding: 7px 9px; selection-background-color: #527a68; }
QLineEdit { min-height: 22px; }
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus { border-color: #527a68; }
QPushButton { background: #fdfdfb; border: 1px solid #c9cdc9; border-radius: 3px; padding: 7px 14px; min-height: 20px; }
QPushButton:hover { border-color: #6d8b7d; }
QPushButton:disabled { color: #9ba19e; background: #efefec; }
QPushButton#primary { background: #315f4e; border-color: #315f4e; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #284f40; }
QPushButton#danger { color: #8d3f35; }
QFrame#panel { background: white; border: 1px solid #dedfdb; border-radius: 4px; }
QTableWidget { background: white; alternate-background-color: #f8f8f5; border: 1px solid #dfe1dd; gridline-color: #e8e9e6; selection-background-color: #e5eee9; }
QHeaderView::section { background: #eeeeea; border: none; border-bottom: 1px solid #d3d6d2; padding: 8px; font-weight: 600; }
QProgressBar { border: none; background: #e2e4e0; height: 7px; border-radius: 3px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #487461; border-radius: 3px; }
QScrollBar:vertical { width: 10px; background: transparent; }
QScrollBar::handle:vertical { background: #c4c9c5; min-height: 30px; border-radius: 4px; }
QToolTip { background: #222825; color: white; border: none; padding: 5px; }
"""

