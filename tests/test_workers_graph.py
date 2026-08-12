from __future__ import annotations

from typing import Any

import pytest

from app.config import AppSettings
from app.workers import research_worker as worker_module


def _settings(tmp_path) -> AppSettings:
    return AppSettings(
        tavily_api_key="not-used",
        deepseek_api_key="not-used",
        output_dir=str(tmp_path),
    )


def _record_signals(worker, *names: str) -> dict[str, list[tuple[Any, ...]]]:
    records: dict[str, list[tuple[Any, ...]]] = {name: [] for name in names}
    for name in names:
        signal = getattr(worker, name)
        signal.connect(
            lambda *args, signal_name=name: records[signal_name].append(args)
        )
    return records


def _assert_one_terminal(records: dict[str, list[tuple[Any, ...]]], expected: str) -> None:
    assert sum(len(records[name]) for name in ("finished", "cancelled", "error")) == 1
    assert len(records[expected]) == 1


@pytest.mark.parametrize("mode", ["success", "cancelled", "error"])
def test_research_worker_terminal_signals_are_mutually_exclusive(
    monkeypatch, tmp_path, mode
):
    outcome = {"company": "Acme", "status": "done"}

    class FakeResearchService:
        instances: list[FakeResearchService] = []

        def __init__(self, settings, callbacks=None, cancel_event=None):
            self.settings = settings
            self.callbacks = callbacks
            self.cancel_event = cancel_event
            self.calls: list[tuple[str, str]] = []
            self.instances.append(self)

        def research_company(self, company_name, contact_name):
            self.calls.append((company_name, contact_name))
            self.callbacks.on_step_started("identity", "Identity")
            self.callbacks.on_step_completed("identity", "Identity")
            self.callbacks.on_log("fake progress")
            if mode == "cancelled":
                raise worker_module.ResearchCancelled("cancelled by test")
            if mode == "error":
                raise RuntimeError("ordinary failure")
            return outcome

    monkeypatch.setattr(worker_module, "ResearchService", FakeResearchService)
    settings = _settings(tmp_path)
    worker = worker_module.ResearchWorker(settings, "Acme", "Ada")
    terminal = _record_signals(worker, "finished", "cancelled", "error")
    progress = _record_signals(worker, "step_started", "step_completed", "log")

    worker.run()

    assert len(FakeResearchService.instances) == 1
    facade = FakeResearchService.instances[0]
    assert facade.settings is settings
    assert facade.cancel_event is worker.cancel_event
    assert facade.calls == [("Acme", "Ada")]
    assert progress == {
        "step_started": [("identity", "Identity")],
        "step_completed": [("identity", "Identity")],
        "log": [("fake progress",)],
    }

    _assert_one_terminal(terminal, mode if mode != "success" else "finished")
    if mode == "success":
        assert terminal["finished"] == [(outcome,)]
    elif mode == "cancelled":
        assert terminal["cancelled"] == [()]
    else:
        assert terminal["error"] == [("ordinary failure",)]


def test_batch_worker_is_serial_reuses_context_and_isolates_company_failure(
    monkeypatch, tmp_path
):
    timeline: list[tuple[str, object]] = []

    class FakeResearchService:
        instances: list[FakeResearchService] = []

        def __init__(self, settings, callbacks=None, cancel_event=None):
            self.settings = settings
            self.callbacks = callbacks
            self.cancel_event = cancel_event
            self.output_root = None
            self.instances.append(self)
            timeline.append(("construct", len(self.instances) - 1))

        def research_company(self, company_name, contact_name, output_root):
            self.output_root = output_root
            timeline.append(("start", company_name))
            self.callbacks.on_step_started("identity", f"Identity {company_name}")
            self.callbacks.on_log("fake progress")
            if company_name == "Beta":
                timeline.append(("raise", company_name))
                raise RuntimeError("Beta failed")
            timeline.append(("end", company_name))
            return {"company": company_name, "contact": contact_name}

    monkeypatch.setattr(worker_module, "ResearchService", FakeResearchService)
    settings = _settings(tmp_path)
    customers = [
        {"company_name": "Alpha", "contact_name": "Ann"},
        {"company_name": "Beta", "contact_name": "Bob"},
        {"company_name": "Gamma", "contact_name": "Gia"},
    ]
    worker = worker_module.BatchResearchWorker(settings, customers)
    records = _record_signals(
        worker,
        "company_started",
        "company_step",
        "company_finished",
        "company_error",
        "log",
        "finished",
        "cancelled",
        "error",
    )

    worker.run()

    assert timeline == [
        ("construct", 0),
        ("start", "Alpha"),
        ("end", "Alpha"),
        ("construct", 1),
        ("start", "Beta"),
        ("raise", "Beta"),
        ("construct", 2),
        ("start", "Gamma"),
        ("end", "Gamma"),
    ]
    assert len(FakeResearchService.instances) == len(customers)
    assert all(type(instance) is FakeResearchService for instance in FakeResearchService.instances)
    assert all(
        instance.cancel_event is worker.cancel_event
        for instance in FakeResearchService.instances
    )

    output_roots = [instance.output_root for instance in FakeResearchService.instances]
    assert all(output_root is output_roots[0] for output_root in output_roots)
    batch_dir = output_roots[0]
    assert batch_dir.is_dir()
    assert batch_dir.parent == tmp_path.resolve()

    assert records["company_started"] == [
        (0, "Alpha"),
        (1, "Beta"),
        (2, "Gamma"),
    ]
    assert records["company_step"] == [
        (0, "identity", "Identity Alpha"),
        (1, "identity", "Identity Beta"),
        (2, "identity", "Identity Gamma"),
    ]
    assert records["company_finished"] == [
        (0, {"company": "Alpha", "contact": "Ann"}),
        (2, {"company": "Gamma", "contact": "Gia"}),
    ]
    assert records["company_error"] == [(1, "Beta failed")]
    assert records["finished"] == [(str(batch_dir),)]
    assert records["cancelled"] == []
    assert records["error"] == []
    assert any(message.startswith("[Beta]") for (message,) in records["log"])


def test_batch_worker_research_cancelled_stops_before_next_company(
    monkeypatch, tmp_path
):
    calls: list[str] = []

    class FakeResearchService:
        def __init__(self, settings, callbacks=None, cancel_event=None):
            self.cancel_event = cancel_event

        def research_company(self, company_name, contact_name, output_root):
            calls.append(company_name)
            self.cancel_event.set()
            raise worker_module.ResearchCancelled("cancelled by test")

    monkeypatch.setattr(worker_module, "ResearchService", FakeResearchService)
    worker = worker_module.BatchResearchWorker(
        _settings(tmp_path),
        [{"company_name": "Alpha"}, {"company_name": "Beta"}],
    )
    records = _record_signals(
        worker,
        "company_started",
        "company_finished",
        "company_error",
        "finished",
        "cancelled",
        "error",
    )

    worker.run()

    assert calls == ["Alpha"]
    assert records["company_started"] == [(0, "Alpha")]
    assert records["company_finished"] == []
    assert records["company_error"] == []
    _assert_one_terminal(records, "cancelled")
    assert records["cancelled"] == [()]


def test_batch_worker_pre_cancel_does_not_construct_facade(monkeypatch, tmp_path):
    class FacadeMustNotBeConstructed:
        def __init__(self, *args, **kwargs):
            raise AssertionError("facade was constructed after cancellation")

    monkeypatch.setattr(worker_module, "ResearchService", FacadeMustNotBeConstructed)
    worker = worker_module.BatchResearchWorker(
        _settings(tmp_path),
        [{"company_name": "Alpha"}],
    )
    records = _record_signals(
        worker, "company_started", "finished", "cancelled", "error"
    )

    worker.cancel()
    worker.run()

    assert records["company_started"] == []
    _assert_one_terminal(records, "cancelled")
    assert records["cancelled"] == [()]
