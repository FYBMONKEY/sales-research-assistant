from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.competitor_service import CompetitorService
from app.services.deepseek_service import DeepSeekService
from app.services.playbook_service import PlaybookService
from app.services.report_service import ReportService
from app.services.source_service import SourceRepository
from app.services.tavily_service import TavilyService
from app.utils.files import write_json


STEPS: list[tuple[str, str]] = [
    ("identity", "企业身份确认"),
    ("business", "客户业务研究"),
    ("recent", "客户近期动作"),
    ("competitor_discovery", "竞争对手识别"),
    ("competitor_research", "竞争对手研究"),
    ("comparison", "商业对比分析"),
    ("playbook", "行业话术匹配"),
    ("script", "话术生成"),
    ("report", "HTML 报告"),
]


class ResearchCancelled(RuntimeError):
    pass


class ResearchCallbacks:
    def __init__(
        self,
        on_step_started: Callable[[str, str], None] | None = None,
        on_step_completed: Callable[[str, str], None] | None = None,
        on_log: Callable[[str], None] | None = None,
        on_error: Callable[[str], None] | None = None,
    ):
        self.on_step_started = on_step_started or (lambda key, label: None)
        self.on_step_completed = on_step_completed or (lambda key, label: None)
        self.on_log = on_log or (lambda message: None)
        self.on_error = on_error or (lambda message: None)


@dataclass(slots=True)
class ResearchRuntime:
    """Non-persistent dependencies used while a research graph is running."""

    tavily: TavilyService
    deepseek: DeepSeekService
    competitors: CompetitorService
    playbooks: PlaybookService
    reports: ReportService
    sources: SourceRepository
    callbacks: ResearchCallbacks
    cancel_event: threading.Event
    output_root: Path
    debug_dir: Path

    def check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            raise ResearchCancelled("任务已由用户取消")

    def start(self, key: str) -> None:
        self.check_cancelled()
        label = dict(STEPS)[key]
        self.callbacks.on_step_started(key, label)
        self.callbacks.on_log(f"开始：{label}")

    def complete(self, key: str) -> None:
        self.check_cancelled()
        label = dict(STEPS)[key]
        self.callbacks.on_step_completed(key, label)

    def log(self, message: str) -> None:
        self.callbacks.on_log(message)

    def dump(self, filename: str, data: Any) -> None:
        write_json(self.debug_dir / filename, data)

    def restore_sources(self, serialized: list[dict[str, Any]]) -> None:
        self.sources.replace_sources(serialized)


__all__ = [
    "ResearchCallbacks",
    "ResearchCancelled",
    "ResearchRuntime",
    "STEPS",
]
