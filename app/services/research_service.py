from __future__ import annotations

import threading
from pathlib import Path

from app.config import AppSettings
from app.graph.checkpoint import new_thread_id, open_sqlite_checkpointer
from app.graph.runtime import (
    ResearchCallbacks,
    ResearchCancelled,
    ResearchRuntime,
    STEPS,
)
from app.graph.state import initial_research_state
from app.graph.workflow import compile_research_graph
from app.models.schemas import CompetitorScopeConfig, ResearchOutcome
from app.services.competitor_service import CompetitorService
from app.services.deepseek_service import DeepSeekService
from app.services.playbook_service import PlaybookService
from app.services.report_service import ReportService
from app.services.source_service import SourceRepository
from app.services.tavily_service import TavilyService
from app.utils.files import make_task_dir


class ResearchService:
    """Application facade around the LangGraph research workflow."""

    def __init__(
        self,
        settings: AppSettings,
        callbacks: ResearchCallbacks | None = None,
        cancel_event: threading.Event | None = None,
        checkpoint_path: Path | None = None,
    ):
        self.settings = settings
        self.callbacks = callbacks or ResearchCallbacks()
        self.cancel_event = cancel_event or threading.Event()
        self.checkpoint_path = checkpoint_path

        # Keep V1's eager dependency construction and monkeypatch seams intact.
        self.tavily = TavilyService(settings)
        self.deepseek = DeepSeekService(settings)
        self.competitors = CompetitorService(self.deepseek)
        self.playbooks = PlaybookService()
        self.reports = ReportService()

        # Exposed only for diagnostics/tests; the identifier is not user-visible.
        self.last_thread_id: str | None = None

    def research_company(
        self,
        company_name: str,
        contact_name: str = "",
        output_root: Path | None = None,
        scope_config: CompetitorScopeConfig | None = None,
    ) -> ResearchOutcome:
        company_name = company_name.strip()
        contact_name = contact_name.strip()
        if not company_name:
            raise ValueError("公司名称不能为空")

        resolved_output_root = (
            output_root or self.settings.resolved_output_dir
        ).resolve()
        resolved_output_root.mkdir(parents=True, exist_ok=True)
        debug_dir = make_task_dir(
            resolved_output_root,
            company_name,
            contact_name,
        )

        runtime = ResearchRuntime(
            tavily=self.tavily,
            deepseek=self.deepseek,
            competitors=self.competitors,
            playbooks=self.playbooks,
            reports=self.reports,
            sources=SourceRepository(),
            callbacks=self.callbacks,
            cancel_event=self.cancel_event,
            output_root=resolved_output_root,
            debug_dir=debug_dir,
        )
        scope_config = CompetitorScopeConfig.model_validate(
            (scope_config or CompetitorScopeConfig()).model_dump(mode="json")
        )
        initial_state = initial_research_state(
            company_name,
            contact_name,
            scope_config.model_dump(mode="json"),
        )

        thread_id = new_thread_id()
        self.last_thread_id = thread_id
        config = {"configurable": {"thread_id": thread_id}}
        with open_sqlite_checkpointer(self.checkpoint_path) as checkpointer:
            graph = compile_research_graph(checkpointer)
            final_state = graph.invoke(
                initial_state,
                config=config,
                context=runtime,
            )

        return ResearchOutcome(
            company_name=company_name,
            contact_name=contact_name,
            report_path=final_state["report_path"],
            report_json_path=final_state["report_json_path"],
            debug_dir=str(debug_dir),
        )


def research_company(
    company_name: str,
    contact_name: str = "",
    settings: AppSettings | None = None,
    callbacks: ResearchCallbacks | None = None,
    output_root: Path | None = None,
    scope_config: CompetitorScopeConfig | None = None,
) -> ResearchOutcome:
    """Single public entry point reused by both single and batch modes."""

    if settings is None:
        from app.config import SettingsStore

        settings = SettingsStore().load()
    return ResearchService(settings, callbacks=callbacks).research_company(
        company_name,
        contact_name,
        output_root,
        scope_config,
    )


__all__ = [
    "ResearchCallbacks",
    "ResearchCancelled",
    "ResearchService",
    "STEPS",
    "research_company",
]
