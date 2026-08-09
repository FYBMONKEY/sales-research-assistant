from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QSizePolicy,
    QWidget,
)

from app.config import AppSettings
from app.ui.styles import TABLE_ROW_HEIGHT
from app.ui.widgets import page_header, panel, scroll_page, section_header


class HistoryPage(QWidget):
    def __init__(self, settings_provider: Callable[[], AppSettings]):
        super().__init__()
        self.settings_provider = settings_provider
        self._build_ui()

    def _build_ui(self) -> None:
        root = scroll_page(self)
        header_row = QHBoxLayout()
        header_row.setSpacing(16)
        header_row.addWidget(page_header("历史记录", "读取输出目录中已经生成的报告，可直接打开 HTML 或所在文件夹。"), 1)
        refresh_button = QPushButton("刷新")
        refresh_button.clicked.connect(self.refresh)
        header_row.addWidget(refresh_button)
        root.addLayout(header_row)
        table_panel, box = panel(surface=False)
        box.addWidget(section_header("报告列表"))
        self.summary = QLabel("")
        self.summary.setObjectName("pageSubtitle")
        self.summary.setWordWrap(True)
        self.summary.setMinimumWidth(0)
        self.summary.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        box.addWidget(self.summary)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["公司", "负责人", "行业", "调研时间", "报告位置"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setDefaultSectionSize(TABLE_ROW_HEIGHT)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(self.open_row)
        box.addWidget(self.table)
        actions = QHBoxLayout()
        open_button = QPushButton("打开选中报告")
        folder_button = QPushButton("打开所在文件夹")
        open_button.clicked.connect(lambda: self.open_row(self.table.currentRow(), 0))
        folder_button.clicked.connect(self.open_folder)
        actions.addWidget(open_button)
        actions.addWidget(folder_button)
        actions.addStretch()
        box.addLayout(actions)
        root.addWidget(table_panel, 1)

    def refresh(self) -> None:
        root = self.settings_provider().resolved_output_dir
        try:
            reports = sorted(
                (path for path in root.rglob("*.html") if "_debug" not in path.parts),
                key=lambda path: path.stat().st_mtime,
                reverse=True,
            ) if root.exists() else []
        except OSError:
            reports = []
        self.table.setRowCount(len(reports))
        for row, html_path in enumerate(reports):
            data = self._metadata(html_path)
            values = [
                data.get("company_name") or html_path.stem,
                data.get("contact_name") or "—",
                data.get("industry") or "暂未确认",
                str(data.get("researched_at") or "").replace("T", " ")[:16],
                str(html_path),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, str(html_path))
                self.table.setItem(row, column, item)
        self.summary.setText(f"共 {len(reports)} 份报告 · 输出目录：{root}")

    @staticmethod
    def _metadata(html_path: Path) -> dict:
        json_path = html_path.with_suffix(".json")
        if not json_path.exists():
            return {}
        try:
            return json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _selected_path(self) -> Path | None:
        row = self.table.currentRow()
        if row < 0 or not self.table.item(row, 0):
            return None
        return Path(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))

    def open_row(self, row: int, _column: int) -> None:
        if row < 0 or not self.table.item(row, 0):
            return
        path = Path(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        if path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_folder(self) -> None:
        path = self._selected_path()
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
