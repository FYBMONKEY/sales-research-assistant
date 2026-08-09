from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, SettingsStore
from app.ui.batch_page import BatchResearchPage
from app.ui.history_page import HistoryPage
from app.ui.settings_page import SettingsPage
from app.ui.single_page import SingleResearchPage
from app.ui.styles import SIDEBAR_WIDTH


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.store = SettingsStore()
        self.setWindowTitle(APP_NAME)
        self.resize(1220, 820)
        self.setMinimumSize(860, 600)
        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(14, 22, 14, 16)
        nav.setSpacing(2)
        brand = QLabel("电销客户调研\n与话术助手")
        brand.setObjectName("brand")
        brand.setWordWrap(True)
        nav.addWidget(brand)
        research_label = QLabel("调研")
        research_label.setObjectName("navSection")
        nav.addWidget(research_label)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for index, text in enumerate(("单客户调研", "批量调研", "历史记录", "设置")):
            if index == 2:
                other = QLabel("工作区")
                other.setObjectName("navSection")
                nav.addWidget(other)
            button = QPushButton(text)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, page=index: self.navigate(page))
            self.nav_group.addButton(button, index)
            self.nav_buttons.append(button)
            nav.addWidget(button)
        nav.addStretch()
        version = QLabel("v0.1 · 本地桌面版")
        version.setObjectName("versionLabel")
        nav.addWidget(version)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        settings_provider = self.store.load
        self.single_page = SingleResearchPage(settings_provider)
        self.batch_page = BatchResearchPage(settings_provider)
        self.history_page = HistoryPage(settings_provider)
        self.settings_page = SettingsPage(self.store)
        self.stack.addWidget(self.single_page)
        self.stack.addWidget(self.batch_page)
        self.stack.addWidget(self.history_page)
        self.stack.addWidget(self.settings_page)
        root.addWidget(sidebar)
        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.single_page.settings_requested.connect(lambda: self.navigate(3))
        self.batch_page.settings_requested.connect(lambda: self.navigate(3))
        self.single_page.report_created.connect(self.history_page.refresh)
        self.batch_page.reports_created.connect(self.history_page.refresh)
        self.settings_page.settings_saved.connect(self.history_page.refresh)
        self.navigate(0)

    def navigate(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        if index == 2:
            self.history_page.refresh()

    def closeEvent(self, event) -> None:  # noqa: N802
        running = []
        if self.single_page.thread and self.single_page.thread.isRunning():
            running.append(self.single_page)
        if self.batch_page.thread and self.batch_page.thread.isRunning():
            running.append(self.batch_page)
        if self.settings_page._test_jobs:
            self.settings_page.status.setText("连接测试仍在进行，请等待测试结束后关闭")
            event.ignore()
            return
        if running:
            for page in running:
                if page.worker:
                    page.worker.cancel()
            event.ignore()
            return
        super().closeEvent(event)
