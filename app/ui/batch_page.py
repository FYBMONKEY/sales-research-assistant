from __future__ import annotations

from datetime import datetime
from typing import Callable

from PySide6.QtCore import QThread, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import AppSettings
from app.ui.competitor_scope_widget import CompetitorScopeWidget
from app.ui.styles import COLORS, TABLE_ROW_HEIGHT
from app.ui.widgets import metric, page_header, panel, scroll_page, section_header
from app.utils.parsers import parse_customer_file, parse_customer_text
from app.workers.research_worker import BatchResearchWorker


class PasteDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("粘贴客户列表")
        self.resize(620, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)
        hint = QLabel("每行一位客户，格式：公司名 | 负责人。也支持 CSV 或 JSON 文本。")
        hint.setObjectName("pageSubtitle")
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("深圳某某科技有限公司 | 张总\n广州某某设备有限公司 | 李总")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(hint)
        layout.addWidget(self.editor)
        layout.addWidget(buttons)


class BatchResearchPage(QWidget):
    settings_requested = Signal()
    reports_created = Signal()

    def __init__(self, settings_provider: Callable[[], AppSettings]):
        super().__init__()
        self.settings_provider = settings_provider
        self.customers: list[dict[str, str]] = []
        self.thread: QThread | None = None
        self.worker: BatchResearchWorker | None = None
        self.completed = 0
        self.failed = 0
        self._build_ui()

    def _build_ui(self) -> None:
        root = scroll_page(self)
        root.addWidget(page_header("批量调研", "导入 TXT、CSV、JSON，或直接粘贴客户列表。批次逐家执行，单家公司失败不会中断其余任务。"))

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.import_button = QPushButton("导入列表")
        self.paste_button = QPushButton("粘贴列表")
        self.clear_button = QPushButton("清空")
        self.start_button = QPushButton("开始批量调研")
        self.start_button.setObjectName("primary")
        self.cancel_button = QPushButton("取消批次")
        self.cancel_button.setObjectName("danger")
        self.cancel_button.setEnabled(False)
        toolbar.addWidget(self.import_button)
        toolbar.addWidget(self.paste_button)
        toolbar.addWidget(self.clear_button)
        toolbar.addStretch()
        toolbar.addWidget(self.start_button)
        toolbar.addWidget(self.cancel_button)
        root.addLayout(toolbar)

        self.scope_widget = CompetitorScopeWidget()
        root.addWidget(self.scope_widget)

        stats_panel, stats = panel()
        stats_panel.setObjectName("metricsStrip")
        stats_row = QHBoxLayout()
        stats_row.setSpacing(8)
        total_widget, self.total_value = metric("总任务数")
        done_widget, self.done_value = metric("已完成")
        failed_widget, self.failed_value = metric("失败")
        stats_row.addWidget(total_widget)
        stats_row.addWidget(done_widget)
        stats_row.addWidget(failed_widget)
        stats_row.addStretch()
        stats.addLayout(stats_row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setTextVisible(False)
        stats.addWidget(self.progress)
        root.addWidget(stats_panel)

        table_panel, table_box = panel(surface=False)
        table_box.addWidget(section_header("客户列表", "TXT / CSV / JSON"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["公司", "负责人", "状态", "当前步骤", "操作"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setDefaultSectionSize(TABLE_ROW_HEIGHT)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 96)
        table_box.addWidget(self.table)
        root.addWidget(table_panel, 1)

        log_panel, log_box = panel(surface=False)
        log_box.addWidget(section_header("批次日志", "最近执行记录"))
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(104)
        self.log_view.setMaximumHeight(144)
        self.log_view.setPlaceholderText("批量任务日志")
        log_box.addWidget(self.log_view)
        root.addWidget(log_panel)

        self.import_button.clicked.connect(self.import_file)
        self.paste_button.clicked.connect(self.paste_list)
        self.clear_button.clicked.connect(self.clear_list)
        self.start_button.clicked.connect(self.start_batch)
        self.cancel_button.clicked.connect(self.cancel_batch)

    def import_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入客户列表", "", "客户列表 (*.txt *.csv *.json);;所有文件 (*)")
        if not path:
            return
        try:
            customers = parse_customer_file(path)
        except Exception as exc:
            QMessageBox.critical(self, "导入失败", str(exc))
            return
        self._set_customers(customers)

    def paste_list(self) -> None:
        dialog = PasteDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            customers = parse_customer_text(dialog.editor.toPlainText())
        except Exception as exc:
            QMessageBox.critical(self, "解析失败", str(exc))
            return
        self._set_customers(customers)

    def clear_list(self) -> None:
        if self.thread and self.thread.isRunning():
            return
        self.customers = []
        self.table.setRowCount(0)
        self._update_stats()

    def _set_customers(self, customers: list[dict[str, str]]) -> None:
        if not customers:
            QMessageBox.warning(self, "没有有效客户", "列表中没有解析到有效的公司名称。")
            return
        self.customers = customers
        self.table.setRowCount(len(customers))
        for row, customer in enumerate(customers):
            self.table.setItem(row, 0, QTableWidgetItem(customer["company_name"]))
            self.table.setItem(row, 1, QTableWidgetItem(customer.get("contact_name", "")))
            self.table.setItem(row, 2, QTableWidgetItem())
            self._set_table_status(row, "等待")
            self.table.setItem(row, 3, QTableWidgetItem("—"))
            button = QPushButton("打开报告")
            button.setObjectName("tableAction")
            button.setEnabled(False)
            self.table.setCellWidget(row, 4, button)
        self.completed = self.failed = 0
        self._update_stats()

    def start_batch(self) -> None:
        if not self.customers:
            QMessageBox.warning(self, "客户列表为空", "请先导入或粘贴客户列表。")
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
        self.completed = self.failed = 0
        self.log_view.clear()
        for row in range(self.table.rowCount()):
            self._set_table_status(row, "等待")
            self.table.item(row, 3).setText("—")
            self.table.cellWidget(row, 4).setEnabled(False)
        self._update_stats()
        self._set_running(True)
        self.thread = QThread(self)
        self.worker = BatchResearchWorker(
            settings,
            list(self.customers),
            scope_config=scope_config,
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.company_started.connect(self._company_started)
        self.worker.company_step.connect(self._company_step)
        self.worker.company_finished.connect(self._company_finished)
        self.worker.company_error.connect(self._company_error)
        self.worker.error.connect(self._batch_error)
        self.worker.log.connect(self._log)
        self.worker.finished.connect(self._batch_finished)
        self.worker.cancelled.connect(self._batch_cancelled)
        self.thread.finished.connect(self._thread_finished)
        self.thread.start()

    def cancel_batch(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.cancel_button.setEnabled(False)

    def _company_started(self, row: int, _company: str) -> None:
        self._set_table_status(row, "正在调研")
        self.table.item(row, 3).setText("准备")
        self.table.selectRow(row)

    def _company_step(self, row: int, _key: str, label: str) -> None:
        self.table.item(row, 3).setText(label)

    def _company_finished(self, row: int, outcome) -> None:
        self.completed += 1
        self._set_table_status(row, "已完成")
        self.table.item(row, 3).setText("HTML 报告")
        button = self.table.cellWidget(row, 4)
        report_path = str(outcome.report_path)
        button.clicked.connect(lambda _checked=False, path=report_path: QDesktopServices.openUrl(QUrl.fromLocalFile(path)))
        button.setEnabled(True)
        self._update_stats()
        self.reports_created.emit()

    def _company_error(self, row: int, message: str) -> None:
        self.failed += 1
        self._set_table_status(row, "失败")
        self.table.item(row, 3).setText(message[:80])
        self._update_stats()

    def _batch_finished(self, folder: str) -> None:
        self._log(f"批次处理完成：{folder}")
        QMessageBox.information(self, "批量调研完成", f"已完成 {self.completed} 家，失败 {self.failed} 家。\n输出目录：{folder}")
        self._finish_thread()

    def _batch_cancelled(self) -> None:
        self._log("批次已取消。")
        self._finish_thread()

    def _batch_error(self, message: str) -> None:
        self._log("批次任务失败：" + message)
        QMessageBox.critical(self, "批量调研失败", message)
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
        for widget in (self.import_button, self.paste_button, self.clear_button, self.start_button):
            widget.setEnabled(not running)
        self.scope_widget.set_controls_enabled(not running)
        self.cancel_button.setEnabled(running)

    def _update_stats(self) -> None:
        total = len(self.customers)
        self.total_value.setText(str(total))
        self.done_value.setText(str(self.completed))
        self.failed_value.setText(str(self.failed))
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(self.completed + self.failed)

    def _set_table_status(self, row: int, status: str) -> None:
        item = self.table.item(row, 2)
        item.setText(status)
        color_name = {
            "等待": "text_tertiary",
            "正在调研": "accent",
            "已完成": "accent",
            "失败": "danger",
        }.get(status, "text_secondary")
        item.setForeground(QBrush(QColor(COLORS[color_name])))

    def _log(self, message: str) -> None:
        self.log_view.appendPlainText(f"{datetime.now():%H:%M:%S}  {message}")
