from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from app.config import AppSettings
from app.services.research_service import STEPS
from app.ui.competitor_scope_widget import CompetitorScopeWidget
from app.ui.styles import COLORS, TABLE_ROW_HEIGHT
from app.ui.widgets import field_group, page_header, panel, scroll_page, section_header
from app.workers.research_worker import ResearchWorker


class SingleResearchPage(QWidget):
    settings_requested = Signal()
    report_created = Signal()

    def __init__(self, settings_provider: Callable[[], AppSettings]):
        super().__init__()
        self.settings_provider = settings_provider
        self.thread: QThread | None = None
        self.worker: ResearchWorker | None = None
        self.report_path: Path | None = None
        self._step_rows = {key: index for index, (key, _) in enumerate(STEPS)}
        self._build_ui()

    def _build_ui(self) -> None:
        root = scroll_page(self)
        root.addWidget(page_header("单客户调研", "输入企业全称，后台完成身份核验、业务与竞对研究，并生成可追溯信源的电话作战报告。"))

        form_panel, form_box = panel()
        self.company_input = QLineEdit()
        self.company_input.setPlaceholderText("例如：深圳市某某自动化科技有限公司")
        self.contact_input = QLineEdit()
        self.contact_input.setPlaceholderText("选填，例如：张总")
        fields = QHBoxLayout()
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(16)
        fields.addWidget(field_group("公司名称", self.company_input, required=True), 2)
        fields.addWidget(field_group("负责人", self.contact_input), 1)
        form_box.addLayout(fields)
        self.scope_widget = CompetitorScopeWidget()
        form_box.addWidget(self.scope_widget)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.start_button = QPushButton("开始调研")
        self.start_button.setObjectName("primary")
        self.cancel_button = QPushButton("取消任务")
        self.cancel_button.setObjectName("danger")
        self.cancel_button.setEnabled(False)
        self.open_button = QPushButton("打开 HTML 报告")
        self.folder_button = QPushButton("打开所在文件夹")
        self.open_button.setEnabled(False)
        self.folder_button.setEnabled(False)
        actions.addWidget(self.start_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        actions.addWidget(self.open_button)
        actions.addWidget(self.folder_button)
        form_box.addLayout(actions)
        root.addWidget(form_panel)

        body = QHBoxLayout()
        body.setSpacing(24)
        progress_panel, progress_box = panel(surface=False)
        progress_box.addWidget(section_header("执行进度", "9 个阶段"))
        self.progress = QProgressBar()
        self.progress.setRange(0, len(STEPS))
        self.progress.setTextVisible(False)
        progress_box.addWidget(self.progress)
        self.steps_table = QTableWidget(len(STEPS), 2)
        self.steps_table.setObjectName("statusTable")
        self.steps_table.setHorizontalHeaderLabels(["阶段", "状态"])
        self.steps_table.verticalHeader().setVisible(False)
        self.steps_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.steps_table.setShowGrid(False)
        self.steps_table.setAlternatingRowColors(False)
        self.steps_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.steps_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        header = self.steps_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.steps_table.setColumnWidth(1, 86)
        self.steps_table.verticalHeader().setDefaultSectionSize(TABLE_ROW_HEIGHT)
        for row, (_, label) in enumerate(STEPS):
            self.steps_table.setItem(row, 0, QTableWidgetItem(label))
            self.steps_table.setItem(row, 1, QTableWidgetItem())
            self._set_step_status(row, "等待")
        progress_box.addWidget(self.steps_table)
        body.addWidget(progress_panel, 9)

        log_panel, log_box = panel(surface=False)
        log_box.addWidget(section_header("实时日志", "自动滚动"))
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText("任务开始后将在这里显示搜索与分析进度。")
        log_box.addWidget(self.log_view)
        body.addWidget(log_panel, 11)
        root.addLayout(body, 1)

        self.start_button.clicked.connect(self.start_research)
        self.cancel_button.clicked.connect(self.cancel_research)
        self.open_button.clicked.connect(self.open_report)
        self.folder_button.clicked.connect(self.open_folder)

    def start_research(self) -> None:
        company = self.company_input.text().strip()
        if not company:
            QMessageBox.warning(self, "缺少公司名称", "请输入需要调研的公司全称。")
            return
        settings = self.settings_provider()
        missing = settings.validate_for_research()
        if missing:
            QMessageBox.information(self, "请先完成设置", "缺少：" + "、".join(missing) + "。即将打开设置页。")
            self.settings_requested.emit()
            return
        scope_error = self.scope_widget.validation_message()
        if scope_error:
            QMessageBox.warning(self, "竞对范围不完整", scope_error)
            return
        scope_config = self.scope_widget.scope_config()
        self._reset_progress()
        self._set_running(True)
        self.report_path = None
        self.thread = QThread(self)
        self.worker = ResearchWorker(
            settings,
            company,
            self.contact_input.text().strip(),
            scope_config=scope_config,
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.step_started.connect(self._on_step_started)
        self.worker.step_completed.connect(self._on_step_completed)
        self.worker.log.connect(self._log)
        self.worker.error.connect(self._on_error)
        self.worker.finished.connect(self._on_finished)
        self.worker.cancelled.connect(self._on_cancelled)
        self.thread.finished.connect(self._thread_finished)
        self.thread.start()

    def cancel_research(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.cancel_button.setEnabled(False)

    def _on_step_started(self, key: str, _label: str) -> None:
        row = self._step_rows[key]
        self._set_step_status(row, "进行中")
        self.steps_table.selectRow(row)

    def _on_step_completed(self, key: str, _label: str) -> None:
        row = self._step_rows[key]
        self._set_step_status(row, "完成")
        self.progress.setValue(sum(self.steps_table.item(i, 1).text() == "完成" for i in range(len(STEPS))))

    def _on_finished(self, outcome) -> None:
        self.report_path = Path(outcome.report_path)
        self.open_button.setEnabled(True)
        self.folder_button.setEnabled(True)
        self._log("全部阶段完成，报告可以打开。")
        self.report_created.emit()
        QMessageBox.information(self, "调研完成", f"报告已生成：\n{self.report_path}")
        self._finish_thread()

    def _on_error(self, message: str) -> None:
        for row in range(len(STEPS)):
            if self.steps_table.item(row, 1).text() == "进行中":
                self._set_step_status(row, "失败")
        self._log("失败：" + message)
        QMessageBox.critical(self, "调研失败", message)
        self._finish_thread()

    def _on_cancelled(self) -> None:
        for row in range(len(STEPS)):
            if self.steps_table.item(row, 1).text() == "进行中":
                self._set_step_status(row, "已取消")
        self._log("任务已取消。")
        self._finish_thread()

    def _finish_thread(self) -> None:
        self._set_running(False)
        if self.thread and self.thread.isRunning():
            self.thread.quit()

    def _thread_finished(self) -> None:
        self._set_running(False)
        if self.worker:
            self.worker.deleteLater()
        if self.thread:
            self.thread.deleteLater()
        self.worker = None
        self.thread = None

    def _set_running(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.company_input.setEnabled(not running)
        self.contact_input.setEnabled(not running)
        self.scope_widget.set_controls_enabled(not running)
        self.cancel_button.setEnabled(running)

    def _reset_progress(self) -> None:
        self.progress.setValue(0)
        self.log_view.clear()
        self.open_button.setEnabled(False)
        self.folder_button.setEnabled(False)
        for row in range(len(STEPS)):
            self._set_step_status(row, "等待")

    def _set_step_status(self, row: int, status: str) -> None:
        item = self.steps_table.item(row, 1)
        item.setText(status)
        color_name = {
            "等待": "text_tertiary",
            "进行中": "accent",
            "完成": "accent",
            "失败": "danger",
            "已取消": "text_secondary",
        }.get(status, "text_secondary")
        item.setForeground(QBrush(QColor(COLORS[color_name])))
        item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

    def _log(self, message: str) -> None:
        self.log_view.appendPlainText(f"{datetime.now():%H:%M:%S}  {message}")

    def open_report(self) -> None:
        if self.report_path and self.report_path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report_path)))

    def open_folder(self) -> None:
        if self.report_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report_path.parent)))
