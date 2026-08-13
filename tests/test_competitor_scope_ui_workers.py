from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QScrollArea

from app.config import AppSettings
from app.models.schemas import CompetitorScopeConfig
from app.ui import batch_page as batch_page_module
from app.ui import single_page as single_page_module
from app.ui.competitor_scope_widget import CompetitorScopeWidget
from app.ui.main_window import MainWindow
from app.ui.styles import APP_STYLESHEET
from app.workers import research_worker as worker_module


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    application = QApplication.instance() or QApplication([])
    return application


def _settings(tmp_path: Path) -> AppSettings:
    return AppSettings(
        tavily_api_key="fake-tavily",
        deepseek_api_key="fake-deepseek",
        output_dir=str(tmp_path),
    )


def _select_data(combo, value: str) -> None:
    index = combo.findData(value)
    assert index >= 0, value
    combo.setCurrentIndex(index)


def test_scope_widget_builds_all_four_modes_and_links_province_city(qapp):
    widget = CompetitorScopeWidget()

    assert widget.title_label.text() == "竞争对手范围"
    assert [widget.mode_combo.itemText(index) for index in range(4)] == [
        "全国（中国市场，默认）",
        "全球",
        "指定省/市",
        "自定义区域",
    ]
    assert widget.scope_config() == CompetitorScopeConfig(
        mode="china",
        expand_if_insufficient=True,
    )
    assert widget.region_widget.isHidden()
    assert widget.custom_input.isHidden()
    assert widget.expand_checkbox.isHidden()
    assert widget.global_warning.isHidden()

    _select_data(widget.mode_combo, "global")
    assert widget.scope_config().mode == "global"
    assert widget.global_warning.text() == (
        "全球模式将增加英文检索，调研时间和 API 消耗可能上升。"
    )
    assert not widget.global_warning.isHidden()
    assert widget.region_widget.isHidden()
    assert widget.expand_checkbox.isHidden()

    _select_data(widget.mode_combo, "province_city")
    _select_data(widget.province_combo, "广东省")
    assert widget.city_combo.findData("深圳市") >= 0
    _select_data(widget.city_combo, "深圳市")
    province_city = widget.scope_config()
    assert province_city.mode == "province_city"
    assert province_city.province == "广东省"
    assert province_city.city == "深圳市"
    assert not widget.region_widget.isHidden()
    assert not widget.expand_checkbox.isHidden()

    _select_data(widget.province_combo, "浙江省")
    assert widget.city_combo.findData("深圳市") == -1
    assert widget.city_combo.currentData() == "全省"

    _select_data(widget.mode_combo, "custom")
    widget.custom_input.setText("上海、苏州, 新加坡\n上海")
    widget.expand_checkbox.setChecked(False)
    custom = widget.scope_config()
    assert custom.mode == "custom"
    assert custom.custom_regions == ["上海", "苏州", "新加坡"]
    assert custom.expand_if_insufficient is False
    assert not widget.custom_input.isHidden()
    assert not widget.expand_checkbox.isHidden()
    assert widget.validation_message() == ""

    widget.custom_input.clear()
    assert "至少填写一个" in widget.validation_message()


def test_scope_controls_fit_inside_the_minimum_main_window(qapp):
    qapp.setStyleSheet(APP_STYLESHEET)
    window = MainWindow()
    window.resize(860, 600)
    window.show()

    try:
        qapp.processEvents()
        assert window.width() == 860
        for page_index, page in (
            (0, window.single_page),
            (1, window.batch_page),
        ):
            window.navigate(page_index)
            scroll = page.findChild(QScrollArea, "pageScroll")
            assert scroll is not None
            viewport = scroll.viewport()

            for mode, controls in (
                (
                    "province_city",
                    (
                        page.scope_widget.mode_combo,
                        page.scope_widget.province_combo,
                        page.scope_widget.city_combo,
                        page.scope_widget.expand_checkbox,
                    ),
                ),
                (
                    "custom",
                    (
                        page.scope_widget.mode_combo,
                        page.scope_widget.custom_input,
                        page.scope_widget.expand_checkbox,
                    ),
                ),
            ):
                _select_data(page.scope_widget.mode_combo, mode)
                qapp.processEvents()
                for control in controls:
                    assert control.isVisible()
                    left = control.mapTo(viewport, QPoint(0, 0)).x()
                    assert left >= 0
                    assert left + control.width() <= viewport.width()
    finally:
        window.close()
        qapp.processEvents()


def test_scope_widget_round_trips_config_and_disables_every_control(qapp):
    widget = CompetitorScopeWidget()
    config = CompetitorScopeConfig(
        mode="province_city",
        province="江苏省",
        city="苏州市",
        expand_if_insufficient=False,
    )

    widget.set_scope_config(config)
    assert widget.scope_config() == config

    widget.set_controls_enabled(False)
    assert not widget.isEnabled()
    for control in (
        widget.mode_combo,
        widget.province_combo,
        widget.city_combo,
        widget.custom_input,
        widget.expand_checkbox,
    ):
        assert not control.isEnabled()

    widget.set_controls_enabled(True)
    assert widget.isEnabled()
    assert widget.mode_combo.isEnabled()


def test_main_window_starts_when_local_region_data_import_fails():
    script = r'''
import importlib.abc
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"

class BlockRegionData(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "app.data" or fullname.startswith("app.data."):
            raise ImportError("region data failure sentinel")
        return None

sys.meta_path.insert(0, BlockRegionData())

from PySide6.QtWidgets import QApplication
from app.ui.main_window import MainWindow

app = QApplication([])
window = MainWindow()
widget = window.single_page.scope_widget
index = widget.mode_combo.findData("province_city")
widget.mode_combo.setCurrentIndex(index)
assert window is not None
assert widget.province_combo.currentText() == "省市数据暂不可用"
assert widget.validation_message() == "本地省市数据暂不可用，请先选择全国、全球或自定义区域。"
window.close()
'''
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"

    completed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr


class _Signal:
    def __init__(self) -> None:
        self._callbacks: list[Any] = []

    def connect(self, callback) -> None:
        self._callbacks.append(callback)

    def emit(self, *args) -> None:
        for callback in list(self._callbacks):
            callback(*args)


class _FakeThread:
    def __init__(self, _parent=None) -> None:
        self.started = _Signal()
        self.finished = _Signal()
        self._running = False

    def start(self) -> None:
        self._running = True
        self.started.emit()

    def isRunning(self) -> bool:  # noqa: N802 - Qt compatibility
        return self._running

    def quit(self) -> None:
        self._running = False
        self.finished.emit()

    def deleteLater(self) -> None:  # noqa: N802 - Qt compatibility
        pass


class _FakeResearchWorker:
    instances: list["_FakeResearchWorker"] = []

    def __init__(self, settings, company, contact, scope_config=None) -> None:
        self.settings = settings
        self.company = company
        self.contact = contact
        self.scope_config = scope_config
        self.step_started = _Signal()
        self.step_completed = _Signal()
        self.log = _Signal()
        self.error = _Signal()
        self.finished = _Signal()
        self.cancelled = _Signal()
        self.instances.append(self)

    def moveToThread(self, _thread) -> None:  # noqa: N802 - Qt compatibility
        pass

    def run(self) -> None:
        pass

    def cancel(self) -> None:
        self.cancelled.emit()

    def deleteLater(self) -> None:  # noqa: N802 - Qt compatibility
        pass


class _FakeBatchWorker:
    instances: list["_FakeBatchWorker"] = []

    def __init__(self, settings, customers, scope_config=None) -> None:
        self.settings = settings
        self.customers = customers
        self.scope_config = scope_config
        self.company_started = _Signal()
        self.company_step = _Signal()
        self.company_finished = _Signal()
        self.company_error = _Signal()
        self.error = _Signal()
        self.log = _Signal()
        self.finished = _Signal()
        self.cancelled = _Signal()
        self.instances.append(self)

    def moveToThread(self, _thread) -> None:  # noqa: N802 - Qt compatibility
        pass

    def run(self) -> None:
        pass

    def cancel(self) -> None:
        self.cancelled.emit()

    def deleteLater(self) -> None:  # noqa: N802 - Qt compatibility
        pass


@pytest.mark.parametrize("terminal", ["finished", "error", "cancelled"])
def test_single_page_passes_scope_disables_it_while_running_and_restores_on_terminal(
    monkeypatch,
    tmp_path,
    qapp,
    terminal,
):
    _FakeResearchWorker.instances.clear()
    monkeypatch.setattr(single_page_module, "QThread", _FakeThread)
    monkeypatch.setattr(single_page_module, "ResearchWorker", _FakeResearchWorker)
    monkeypatch.setattr(single_page_module.QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(single_page_module.QMessageBox, "critical", lambda *args: None)
    page = single_page_module.SingleResearchPage(lambda: _settings(tmp_path))
    page.company_input.setText("示例科技有限公司")
    _select_data(page.scope_widget.mode_combo, "custom")
    page.scope_widget.custom_input.setText("上海、苏州")

    page.start_research()

    worker = _FakeResearchWorker.instances[-1]
    assert worker.scope_config == CompetitorScopeConfig(
        mode="custom",
        custom_regions=["上海", "苏州"],
        expand_if_insufficient=True,
    )
    assert not page.scope_widget.isEnabled()
    if terminal == "finished":
        worker.finished.emit(SimpleNamespace(report_path=tmp_path / "report.html"))
    elif terminal == "error":
        worker.error.emit("failure")
    else:
        worker.cancelled.emit()

    assert page.scope_widget.isEnabled()
    assert page.thread is None


@pytest.mark.parametrize("terminal", ["finished", "error", "cancelled"])
def test_batch_page_passes_one_scope_and_restores_controls_on_terminal(
    monkeypatch,
    tmp_path,
    qapp,
    terminal,
):
    _FakeBatchWorker.instances.clear()
    monkeypatch.setattr(batch_page_module, "QThread", _FakeThread)
    monkeypatch.setattr(batch_page_module, "BatchResearchWorker", _FakeBatchWorker)
    monkeypatch.setattr(batch_page_module.QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(batch_page_module.QMessageBox, "critical", lambda *args: None)
    page = batch_page_module.BatchResearchPage(lambda: _settings(tmp_path))
    page._set_customers(
        [
            {"company_name": "Alpha", "contact_name": "Ann"},
            {"company_name": "Beta", "contact_name": "Bob"},
        ]
    )
    _select_data(page.scope_widget.mode_combo, "global")

    page.start_batch()

    worker = _FakeBatchWorker.instances[-1]
    assert worker.scope_config == CompetitorScopeConfig(
        mode="global",
        expand_if_insufficient=True,
    )
    assert not page.scope_widget.isEnabled()
    if terminal == "finished":
        worker.finished.emit(str(tmp_path))
    elif terminal == "error":
        worker.error.emit("failure")
    else:
        worker.cancelled.emit()

    assert page.scope_widget.isEnabled()
    assert page.thread is None


def test_research_worker_forwards_explicit_scope_to_facade(monkeypatch, tmp_path):
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    outcome = object()

    class FakeResearchService:
        def __init__(self, _settings, callbacks=None, cancel_event=None) -> None:
            self.callbacks = callbacks
            self.cancel_event = cancel_event

        def research_company(self, *args, **kwargs):
            calls.append((args, kwargs))
            return outcome

    monkeypatch.setattr(worker_module, "ResearchService", FakeResearchService)
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
    )
    worker = worker_module.ResearchWorker(
        _settings(tmp_path),
        "Acme",
        "Ada",
        scope_config=scope,
    )
    finished: list[object] = []
    errors: list[str] = []
    worker.finished.connect(finished.append)
    worker.error.connect(errors.append)

    worker.run()

    assert calls == [(('Acme', 'Ada'), {"scope_config": scope})]
    assert finished == [outcome]
    assert errors == []


def test_batch_worker_forwards_same_scope_to_every_company(monkeypatch, tmp_path):
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    class FakeResearchService:
        def __init__(self, _settings, callbacks=None, cancel_event=None) -> None:
            self.callbacks = callbacks
            self.cancel_event = cancel_event

        def research_company(self, *args, **kwargs):
            calls.append((args, kwargs))
            return {"company": args[0]}

    monkeypatch.setattr(worker_module, "ResearchService", FakeResearchService)
    scope = CompetitorScopeConfig(
        mode="custom",
        custom_regions=["新加坡", "马来西亚"],
        expand_if_insufficient=False,
    )
    worker = worker_module.BatchResearchWorker(
        _settings(tmp_path),
        [
            {"company_name": "Alpha", "contact_name": "Ann"},
            {"company_name": "Beta", "contact_name": "Bob"},
        ],
        scope_config=scope,
    )
    errors: list[str] = []
    worker.error.connect(errors.append)

    worker.run()

    assert [call[0][:2] for call in calls] == [("Alpha", "Ann"), ("Beta", "Bob")]
    assert all(call[1] == {"scope_config": scope} for call in calls)
    assert all(isinstance(call[0][2], Path) for call in calls)
    assert errors == []
