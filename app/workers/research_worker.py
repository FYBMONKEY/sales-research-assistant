from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from app.config import AppSettings
from app.models.schemas import CompetitorScopeConfig
from app.services.research_service import (
    ResearchCallbacks,
    ResearchCancelled,
    ResearchService,
)


class ResearchWorker(QObject):
    step_started = Signal(str, str)
    step_completed = Signal(str, str)
    log = Signal(str)
    error = Signal(str)
    finished = Signal(object)
    cancelled = Signal()

    def __init__(
        self,
        settings: AppSettings,
        company_name: str,
        contact_name: str,
        scope_config: CompetitorScopeConfig | None = None,
    ):
        super().__init__()
        self.settings = settings
        self.company_name = company_name
        self.contact_name = contact_name
        self.scope_config = scope_config
        self.cancel_event = threading.Event()

    @Slot()
    def run(self) -> None:
        callbacks = ResearchCallbacks(
            on_step_started=self.step_started.emit,
            on_step_completed=self.step_completed.emit,
            on_log=self.log.emit,
            on_error=self.error.emit,
        )
        try:
            service = ResearchService(
                self.settings, callbacks=callbacks, cancel_event=self.cancel_event
            )
            if self.scope_config is None:
                # Preserve compatibility with V1 callers and test doubles that
                # still expose the original two-argument facade method.
                outcome = service.research_company(self.company_name, self.contact_name)
            else:
                outcome = service.research_company(
                    self.company_name,
                    self.contact_name,
                    scope_config=self.scope_config,
                )
        except ResearchCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.error.emit(str(exc))
        else:
            self.finished.emit(outcome)

    def cancel(self) -> None:
        self.cancel_event.set()
        self.log.emit("收到取消请求，将在当前网络请求结束后停止")


class BatchResearchWorker(QObject):
    company_started = Signal(int, str)
    company_step = Signal(int, str, str)
    company_finished = Signal(int, object)
    company_error = Signal(int, str)
    error = Signal(str)
    log = Signal(str)
    finished = Signal(str)
    cancelled = Signal()

    def __init__(
        self,
        settings: AppSettings,
        customers: list[dict[str, str]],
        scope_config: CompetitorScopeConfig | None = None,
    ):
        super().__init__()
        self.settings = settings
        self.customers = customers
        self.scope_config = scope_config
        self.cancel_event = threading.Event()

    @Slot()
    def run(self) -> None:
        try:
            self._run_batch()
        except Exception as exc:
            self.error.emit(str(exc))

    def _run_batch(self) -> None:
        batch_dir = self.settings.resolved_output_dir / f"{datetime.now():%Y-%m-%d}_客户调研"
        batch_dir.mkdir(parents=True, exist_ok=True)
        for index, customer in enumerate(self.customers):
            if self.cancel_event.is_set():
                self.cancelled.emit()
                return
            company = customer["company_name"]
            self.company_started.emit(index, company)
            callbacks = ResearchCallbacks(
                on_step_started=lambda key, label, i=index: self.company_step.emit(i, key, label),
                on_step_completed=lambda key, label: None,
                on_log=lambda message, c=company: self.log.emit(f"[{c}] {message}"),
            )
            try:
                service = ResearchService(
                    self.settings, callbacks=callbacks, cancel_event=self.cancel_event
                )
                if self.scope_config is None:
                    outcome = service.research_company(
                        company,
                        customer.get("contact_name", ""),
                        batch_dir,
                    )
                else:
                    outcome = service.research_company(
                        company,
                        customer.get("contact_name", ""),
                        batch_dir,
                        scope_config=self.scope_config,
                    )
            except ResearchCancelled:
                self.cancelled.emit()
                return
            except Exception as exc:
                self.company_error.emit(index, str(exc))
                self.log.emit(f"[{company}] 失败：{exc}")
            else:
                self.company_finished.emit(index, outcome)
        self.finished.emit(str(batch_dir))

    def cancel(self) -> None:
        self.cancel_event.set()
        self.log.emit("收到取消请求，将在当前网络请求结束后停止批次")


class ConnectionTestWorker(QObject):
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, settings: AppSettings, service_name: str):
        super().__init__()
        self.settings = settings
        self.service_name = service_name

    @Slot()
    def run(self) -> None:
        try:
            if self.service_name == "tavily":
                from app.services.tavily_service import TavilyService

                message = TavilyService(self.settings).test_connection()
            else:
                from app.services.deepseek_service import DeepSeekService

                message = DeepSeekService(self.settings).test_connection()
        except Exception as exc:
            self.error.emit(str(exc))
        else:
            self.finished.emit(message)
