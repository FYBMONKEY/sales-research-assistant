from __future__ import annotations

import json
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import AppSettings
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitiveAnalysis,
    CompetitorProfile,
    ReportData,
    ResearchOutcome,
    SalesScript,
)
from app.prompts.research_prompts import (
    ANALYST_SYSTEM,
    FACT_SYSTEM,
    SCRIPT_SYSTEM,
    analysis_prompt,
    company_facts_prompt,
    competitive_analysis_prompt,
    sales_script_prompt,
)
from app.services.competitor_service import CompetitorService
from app.services.deepseek_service import DeepSeekService
from app.services.playbook_service import PlaybookService
from app.services.report_service import ReportService
from app.services.source_service import SourceRepository
from app.services.tavily_service import TavilyService
from app.utils.files import make_task_dir, report_stem, unique_path, write_json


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


class ResearchService:
    def __init__(
        self,
        settings: AppSettings,
        callbacks: ResearchCallbacks | None = None,
        cancel_event: threading.Event | None = None,
    ):
        self.settings = settings
        self.callbacks = callbacks or ResearchCallbacks()
        self.cancel_event = cancel_event or threading.Event()
        self.tavily = TavilyService(settings)
        self.deepseek = DeepSeekService(settings)
        self.competitors = CompetitorService(self.deepseek)
        self.playbooks = PlaybookService()
        self.reports = ReportService()

    def research_company(
        self,
        company_name: str,
        contact_name: str = "",
        output_root: Path | None = None,
    ) -> ResearchOutcome:
        company_name = company_name.strip()
        contact_name = contact_name.strip()
        if not company_name:
            raise ValueError("公司名称不能为空")
        output_root = (output_root or self.settings.resolved_output_dir).resolve()
        output_root.mkdir(parents=True, exist_ok=True)
        debug_dir = make_task_dir(output_root, company_name, contact_name)
        sources = SourceRepository()
        raw_results: list[dict[str, Any]] = []

        self._start("identity")
        self._search_queries(
            [f'"{company_name}" 官网', f'"{company_name}" 公司介绍'],
            sources,
            raw_results,
            company_name,
        )
        self._extract_priority_sources(sources, 4)
        self._dump(debug_dir, "raw_search_results.json", raw_results)
        self._dump(debug_dir, "clean_sources.json", sources.sources)
        self._complete("identity")

        self._start("business")
        self._search_queries(
            [
                f'"{company_name}" 主营业务 核心产品',
                f'"{company_name}" 解决方案 客户行业',
                f'"{company_name}" 客户案例 合作',
                f'"{company_name}" 市场 区域 业务',
            ],
            sources,
            raw_results,
            company_name,
        )
        self._extract_priority_sources(sources, 7)
        self._complete("business")

        self._start("recent")
        current_year = datetime.now().year
        self._search_queries(
            [
                f'"{company_name}" {current_year} {current_year - 1} 新产品 新方案',
                f'"{company_name}" {current_year} {current_year - 1} 合作 展会',
                f'"{company_name}" 出海 海外 市场拓展',
                f'"{company_name}" 招聘 扩产 融资',
            ],
            sources,
            raw_results,
            company_name,
        )
        self._extract_priority_sources(sources, 9)
        self._dump(debug_dir, "raw_search_results.json", raw_results)
        self._dump(debug_dir, "clean_sources.json", sources.sources)
        self._check_cancelled()
        facts = self.deepseek.complete_json(
            FACT_SYSTEM,
            company_facts_prompt(company_name, [s.model_dump(mode="json") for s in sources.sources]),
            CompanyFacts,
        )
        facts.company_name = company_name
        self._dump(debug_dir, "company_facts.json", facts)
        analysis = self.deepseek.complete_json(
            ANALYST_SYSTEM, analysis_prompt(facts.model_dump(mode="json")), BusinessAnalysis
        )
        self._dump(debug_dir, "analysis.json", analysis)
        self._complete("recent")

        self._start("competitor_discovery")
        plan = self.competitors.build_search_plan(company_name, facts)
        queries = plan.keywords + [f'"{company_name}" 同行业', f'"{company_name}" 竞争对手']
        self._search_queries(queries[:7], sources, raw_results, company_name, max_results=6)
        candidate_sources = sources.sources
        selection = self.competitors.select(company_name, facts, candidate_sources)
        self._dump(
            debug_dir,
            "competitor_candidates.json",
            {"search_plan": plan.model_dump(mode="json"), "selection": selection.model_dump(mode="json")},
        )
        self.callbacks.on_log(f"筛选出 {len(selection.competitors)} 家有证据支持的主要竞争对手")
        self._complete("competitor_discovery")

        self._start("competitor_research")
        competitor_profiles: list[CompetitorProfile] = []
        for index, qualification in enumerate(selection.competitors, start=1):
            self._check_cancelled()
            self.callbacks.on_log(f"正在研究竞对 {index}/{len(selection.competitors)}：{qualification.name}")
            before = len(sources.sources)
            self._search_queries(
                [
                    f'"{qualification.name}" 主营业务 产品 解决方案',
                    f'"{qualification.name}" 客户行业 客户案例',
                    f'"{qualification.name}" {current_year} {current_year - 1} 新产品 合作 展会',
                    f'"{qualification.name}" 海外 市场拓展',
                ],
                sources,
                raw_results,
                qualification.name,
            )
            new_sources = sources.sources[before:]
            self._extract_priority_sources(sources, 7, new_sources)
            relevant_sources = list(new_sources)
            competitor_name_lower = qualification.name.lower()
            for source in candidate_sources:
                if competitor_name_lower in f"{source.title} {source.content}".lower() and source not in relevant_sources:
                    relevant_sources.append(source)
            try:
                competitor_facts = self.deepseek.complete_json(
                    FACT_SYSTEM,
                    company_facts_prompt(qualification.name, [s.model_dump(mode="json") for s in relevant_sources]),
                    CompanyFacts,
                )
                competitor_facts.company_name = qualification.name
                competitor_analysis = self.deepseek.complete_json(
                    ANALYST_SYSTEM,
                    analysis_prompt(competitor_facts.model_dump(mode="json")),
                    BusinessAnalysis,
                )
                competitor_profiles.append(
                    CompetitorProfile(
                        qualification=qualification,
                        facts=competitor_facts,
                        analysis=competitor_analysis,
                    )
                )
            except Exception as exc:
                self.callbacks.on_log(f"竞对 {qualification.name} 的深入研究失败，已保留资格判断：{exc}")
        self._dump(debug_dir, "competitor_facts.json", competitor_profiles)
        self._complete("competitor_research")

        self._start("comparison")
        if competitor_profiles:
            competitive_analysis = self.deepseek.complete_json(
                ANALYST_SYSTEM,
                competitive_analysis_prompt(
                    {"facts": facts.model_dump(mode="json"), "analysis": analysis.model_dump(mode="json")},
                    [item.model_dump(mode="json") for item in competitor_profiles],
                ),
                CompetitiveAnalysis,
            )
        else:
            competitive_analysis = CompetitiveAnalysis()
            self.callbacks.on_log("公开证据不足，未形成可靠竞对对比；报告将明确标注证据不足")
        self._dump(debug_dir, "competitive_analysis.json", competitive_analysis)
        self._complete("comparison")

        self._start("playbook")
        industry = facts.industry.fact or ""
        facts_text = json.dumps(facts.model_dump(mode="json"), ensure_ascii=False)
        playbook = self.playbooks.match(industry, facts_text)
        self.callbacks.on_log(f"已匹配行业话术模板：{playbook.display_name}")
        self._complete("playbook")

        self._start("script")
        script = self.deepseek.complete_json(
            SCRIPT_SYSTEM,
            sales_script_prompt(
                contact_name,
                playbook.model_dump(mode="json"),
                {
                    "company_facts": facts.model_dump(mode="json"),
                    "company_analysis": analysis.model_dump(mode="json"),
                    "competitors": [item.model_dump(mode="json") for item in competitor_profiles],
                    "competitive_analysis": competitive_analysis.model_dump(mode="json"),
                },
            ),
            SalesScript,
        )
        self._dump(debug_dir, "sales_script.json", script)
        self._complete("script")

        self._start("report")
        report = ReportData(
            company_name=company_name,
            contact_name=contact_name,
            industry=facts.industry.fact or "暂未确认",
            facts=facts,
            analysis=analysis,
            competitors=competitor_profiles,
            competitive_analysis=competitive_analysis,
            sales_script=script,
            sources=sources.sources,
            playbook_name=playbook.name,
        )
        sources.annotate_supports(report.model_dump(mode="json"))
        report.sources = sources.sources
        self._dump(debug_dir, "report.json", report)
        stem = report_stem(company_name, contact_name)
        html_path = unique_path(output_root / f"{stem}.html")
        json_path = html_path.with_suffix(".json")
        write_json(json_path, report)
        self.reports.render(report, html_path)
        self._complete("report")
        self.callbacks.on_log(f"报告已生成：{html_path}")
        return ResearchOutcome(
            company_name=company_name,
            contact_name=contact_name,
            report_path=str(html_path),
            report_json_path=str(json_path),
            debug_dir=str(debug_dir),
        )

    def _search_queries(
        self,
        queries: list[str],
        sources: SourceRepository,
        raw_results: list[dict[str, Any]],
        company_name: str,
        max_results: int = 5,
    ) -> None:
        successes = 0
        for query in queries:
            self._check_cancelled()
            self.callbacks.on_log(f"搜索：{query}")
            try:
                results = self.tavily.search(query, max_results=max_results)
                raw_results.extend(results)
                sources.add_results(results, company_name)
                successes += 1
            except Exception as exc:
                self.callbacks.on_log(f"该查询失败，继续执行其余查询：{exc}")
        if queries and successes == 0:
            raise RuntimeError("本阶段所有 Tavily 搜索均失败，请检查网络与 API 配置")

    def _extract_priority_sources(
        self,
        repository: SourceRepository,
        limit: int,
        candidates: list | None = None,
    ) -> None:
        self._check_cancelled()
        ranked = sorted(
            candidates or repository.sources,
            key=lambda s: ((1 if s.source_type == "企业官方" else 0), s.score),
            reverse=True,
        )
        urls = [source.url for source in ranked if source.url][:limit]
        if not urls:
            return
        self.callbacks.on_log(f"提取 {len(urls)} 个高相关页面的正文片段")
        repository.apply_extracts(self.tavily.extract(urls))

    def _start(self, key: str) -> None:
        self._check_cancelled()
        label = dict(STEPS)[key]
        self.callbacks.on_step_started(key, label)
        self.callbacks.on_log(f"开始：{label}")

    def _complete(self, key: str) -> None:
        label = dict(STEPS)[key]
        self.callbacks.on_step_completed(key, label)

    def _check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            raise ResearchCancelled("任务已由用户取消")

    @staticmethod
    def _dump(directory: Path, filename: str, data: Any) -> None:
        write_json(directory / filename, data)


def research_company(
    company_name: str,
    contact_name: str = "",
    settings: AppSettings | None = None,
    callbacks: ResearchCallbacks | None = None,
    output_root: Path | None = None,
) -> ResearchOutcome:
    """Single public entry point reused by both single and batch modes."""
    if settings is None:
        from app.config import SettingsStore

        settings = SettingsStore().load()
    return ResearchService(settings, callbacks=callbacks).research_company(
        company_name, contact_name, output_root
    )
