from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.graph.nodes import (
    _complete_json,
    _context,
    _restore_sources,
    _serialize_sources,
    extract_priority_sources,
    search_queries,
)
from app.graph.runtime import ResearchCancelled, ResearchRuntime
from app.graph.state import ResearchState
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitorProfile,
    CompetitorQualification,
    CompetitorScopeConfig,
    CompetitorSelection,
    Source,
)
from app.prompts.research_prompts import (
    ANALYST_SYSTEM,
    FACT_SYSTEM,
    analysis_prompt,
    company_facts_prompt,
)
from app.services.competitor_scope_service import build_scope_tiers


def prepare_competitor_research_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("competitor_research")
    _restore_sources(context, state)
    return {"competitor_profiles": [], "current_step": "competitor_research"}


def _candidate_sources(
    state: ResearchState, context: ResearchRuntime
) -> list[Source]:
    by_id = {source.source_id: source for source in context.sources.sources}
    candidate_sources = [
        by_id[source_id]
        for source_id in state.get("competitor_candidate_source_ids", [])
        if source_id in by_id
    ]
    if candidate_sources:
        return candidate_sources
    return [
        Source.model_validate(item)
        for item in state.get("competitor_candidate_sources", [])
    ]


def _competitor_queries(
    name: str,
    current_year: int,
    scope_config: CompetitorScopeConfig,
    qualification: CompetitorQualification | None = None,
) -> list[str]:
    if scope_config.mode == "global":
        return [
            f'"{name}" 主营业务 产品 解决方案',
            f'"{name}" 客户行业 客户案例',
            f'"{name}" products solutions customers',
            f'"{name}" case study market expansion',
        ]

    queries = [
        f'"{name}" 主营业务 产品 解决方案',
        f'"{name}" 客户行业 客户案例',
        f'"{name}" {current_year} {current_year - 1} 新产品 合作 展会',
    ]
    if scope_config.mode in {"province_city", "custom"}:
        requested_regions = build_scope_tiers(scope_config)[0].regions
        matched_region = (
            qualification.matched_region.strip()
            if qualification is not None
            else ""
        )
        regions = (
            [matched_region]
            if matched_region
            and matched_region.casefold()
            not in {"未知", "unknown", "none", "null"}
            else requested_regions
        )
        region_text = " ".join(regions)
        queries.append(
            f'"{name}" {region_text} 分公司 服务网点 客户案例 项目 渠道 招聘 市场覆盖'
        )
    else:
        queries.append(f'"{name}" 海外 市场拓展')
    return queries


def research_competitors_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    _restore_sources(context, state)
    raw_results: list[dict[str, Any]] = list(state.get("raw_search_results", []))
    selection = CompetitorSelection.model_validate(
        state.get("competitor_selection", {"competitors": state.get("competitors", [])})
    )
    candidate_sources = _candidate_sources(state, context)
    current_year = state["current_year"]
    scope_config = CompetitorScopeConfig.model_validate(
        state.get("competitor_scope") or {}
    )
    profiles: list[CompetitorProfile] = []

    for index, qualification in enumerate(selection.competitors, start=1):
        context.check_cancelled()
        context.log(
            f"正在研究竞对 {index}/{len(selection.competitors)}：{qualification.name}"
        )
        try:
            new_sources = search_queries(
                context,
                _competitor_queries(
                    qualification.name,
                    current_year,
                    scope_config,
                    qualification,
                ),
                raw_results,
                qualification.name,
            )
            extract_priority_sources(context, 7, new_sources)
            relevant_sources = list(new_sources)
            qualification_source_ids = {
                *qualification.source_ids,
                *qualification.scope_source_ids,
            }
            competitor_name_lower = qualification.name.lower()
            for source in candidate_sources:
                if (
                    source.source_id in qualification_source_ids
                    or competitor_name_lower
                    in f"{source.title} {source.content}".lower()
                ) and source not in relevant_sources:
                    relevant_sources.append(source)
            facts = _complete_json(
                context,
                FACT_SYSTEM,
                company_facts_prompt(
                    qualification.name,
                    [source.model_dump(mode="json") for source in relevant_sources],
                ),
                CompanyFacts,
            )
            facts.company_name = qualification.name
            analysis = _complete_json(
                context,
                ANALYST_SYSTEM,
                analysis_prompt(facts.model_dump(mode="json")),
                BusinessAnalysis,
            )
            profiles.append(
                CompetitorProfile(
                    qualification=qualification,
                    facts=facts,
                    analysis=analysis,
                )
            )
        except ResearchCancelled:
            raise
        except Exception as exc:
            context.log(
                f"竞对 {qualification.name} 的深入研究失败，已保留资格判断：{exc}"
            )

    return {
        "raw_search_results": raw_results,
        "sources": _serialize_sources(context),
        "competitor_profiles": [profile.model_dump(mode="json") for profile in profiles],
        "current_step": "competitor_research",
    }


def finish_competitor_research_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    profiles = [
        CompetitorProfile.model_validate(item)
        for item in state.get("competitor_profiles", [])
    ]
    context.dump("competitor_facts.json", profiles)
    context.complete("competitor_research")
    return {"current_step": "competitor_research"}


def build_competitor_subgraph() -> StateGraph:
    graph = StateGraph(ResearchState, context_schema=ResearchRuntime)
    graph.add_node("prepare", prepare_competitor_research_node)
    graph.add_node("research_competitors", research_competitors_node)
    graph.add_node("finish", finish_competitor_research_node)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "research_competitors")
    graph.add_edge("research_competitors", "finish")
    graph.add_edge("finish", END)
    return graph


def compile_competitor_subgraph():
    return build_competitor_subgraph().compile(name="competitor_research_subgraph")


__all__ = [
    "build_competitor_subgraph",
    "compile_competitor_subgraph",
    "finish_competitor_research_node",
    "prepare_competitor_research_node",
    "research_competitors_node",
]
