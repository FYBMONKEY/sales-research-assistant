from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from app.models.schemas import ReportData


class ReportService:
    def __init__(self, template_dir: Path | None = None):
        template_dir = template_dir or Path(__file__).resolve().parent.parent / "reports"
        self.environment = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.environment.filters["evidence"] = self._evidence
        self.environment.filters["citations"] = self._citations

    def render(self, report: ReportData, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = report.model_dump(mode="json")
        source_map = {source.source_id: source.model_dump(mode="json") for source in report.sources}
        template = self.environment.get_template("report.html.j2")
        html = template.render(report=payload, source_map=source_map)
        destination.write_text(html, encoding="utf-8")
        return destination

    @staticmethod
    def _evidence(item: Any, fallback: str = "暂未发现明确公开证据") -> str:
        if isinstance(item, dict):
            return str(item.get("fact") or fallback)
        return str(item or fallback)

    @staticmethod
    def _citations(item: Any, source_map: dict[str, dict[str, Any]]) -> Markup:
        if not isinstance(item, dict):
            return Markup("")
        links = []
        for source_id in item.get("source_ids", []):
            source = source_map.get(source_id)
            if not source:
                continue
            number = source_id.lstrip("S0") or source_id
            links.append(
                f'<a class="cite" href="{escape(source["url"])}" target="_blank" rel="noopener noreferrer" title="{escape(source["title"])}">[{escape(number)}]</a>'
            )
        return Markup("".join(links))

