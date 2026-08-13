from __future__ import annotations

import json
from typing import Any, TypeVar

from langgraph.runtime import Runtime
from pydantic import BaseModel

from app.graph.runtime import ResearchCancelled, ResearchRuntime
from app.graph.state import ResearchState
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitiveAnalysis,
    CompetitorQualification,
    CompetitorScopeConfig,
    CompetitorScopeTier,
    CompetitorSearchPlan,
    CompetitorSelection,
    ReportData,
    SalesScript,
    Source,
)
from app.services.competitor_scope_service import (
    build_scope_tiers,
    scope_display_label,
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
from app.utils.files import report_stem, unique_path, write_json


ModelT = TypeVar("ModelT", bound=BaseModel)


def _context(runtime: Runtime[ResearchRuntime]) -> ResearchRuntime:
    if runtime.context is None:  # pragma: no cover - graph is always invoked with context
        raise RuntimeError("ResearchRuntime 未配置")
    return runtime.context


def _restore_sources(context: ResearchRuntime, state: ResearchState) -> None:
    context.restore_sources(list(state.get("sources", [])))


def _serialize_sources(context: ResearchRuntime) -> list[dict[str, Any]]:
    return [source.model_dump(mode="json") for source in context.sources.sources]


def _complete_json(
    context: ResearchRuntime,
    system_prompt: str,
    user_prompt: str,
    schema: type[ModelT],
) -> ModelT:
    context.check_cancelled()
    result = context.deepseek.complete_json(system_prompt, user_prompt, schema)
    context.check_cancelled()
    return result


def search_queries(
    context: ResearchRuntime,
    queries: list[str],
    raw_results: list[dict[str, Any]],
    company_name: str,
    max_results: int = 5,
) -> list[Source]:
    """Run the existing serial Tavily search behavior for one graph stage."""

    successes = 0
    collected: list[Source] = []
    collected_ids: set[str] = set()
    for query in queries:
        context.check_cancelled()
        context.log(f"搜索：{query}")
        try:
            results = context.tavily.search(query, max_results=max_results)
            context.check_cancelled()
            raw_results.extend(results)
            for source in context.sources.add_results(results, company_name):
                if source.source_id not in collected_ids:
                    collected_ids.add(source.source_id)
                    collected.append(source)
            successes += 1
        except ResearchCancelled:
            raise
        except Exception as exc:
            context.log(f"该查询失败，继续执行其余查询：{exc}")
            continue
    if queries and successes == 0:
        raise RuntimeError("本阶段所有 Tavily 搜索均失败，请检查网络与 API 配置")
    return collected


def extract_priority_sources(
    context: ResearchRuntime,
    limit: int,
    candidates: list[Source] | None = None,
) -> None:
    """Extract source text with the same ranking and fallback rules as V1."""

    context.check_cancelled()
    ranked = sorted(
        candidates or context.sources.sources,
        key=lambda source: ((1 if source.source_type == "企业官方" else 0), source.score),
        reverse=True,
    )
    urls = [source.url for source in ranked if source.url][:limit]
    if not urls:
        return
    context.log(f"提取 {len(urls)} 个高相关页面的正文片段")
    extracts = context.tavily.extract(urls)
    context.check_cancelled()
    context.sources.apply_extracts(extracts)


def identity_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("identity")
    _restore_sources(context, state)
    raw_results = list(state.get("raw_search_results", []))
    company_name = state["company_name"]
    search_queries(
        context,
        [f'"{company_name}" 官网', f'"{company_name}" 公司介绍'],
        raw_results,
        company_name,
    )
    extract_priority_sources(context, 4)
    context.dump("raw_search_results.json", raw_results)
    context.dump("clean_sources.json", context.sources.sources)
    context.complete("identity")
    return {
        "raw_search_results": raw_results,
        "sources": _serialize_sources(context),
        "current_step": "identity",
    }


def business_research_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("business")
    _restore_sources(context, state)
    raw_results = list(state.get("raw_search_results", []))
    company_name = state["company_name"]
    search_queries(
        context,
        [
            f'"{company_name}" 主营业务 核心产品',
            f'"{company_name}" 解决方案 客户行业',
            f'"{company_name}" 客户案例 合作',
            f'"{company_name}" 市场 区域 业务',
        ],
        raw_results,
        company_name,
    )
    extract_priority_sources(context, 7)
    context.complete("business")
    return {
        "raw_search_results": raw_results,
        "sources": _serialize_sources(context),
        "current_step": "business",
    }


def recent_activity_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("recent")
    _restore_sources(context, state)
    raw_results = list(state.get("raw_search_results", []))
    company_name = state["company_name"]
    current_year = state["current_year"]
    search_queries(
        context,
        [
            f'"{company_name}" {current_year} {current_year - 1} 新产品 新方案',
            f'"{company_name}" {current_year} {current_year - 1} 合作 展会',
            f'"{company_name}" 出海 海外 市场拓展',
            f'"{company_name}" 招聘 扩产 融资',
        ],
        raw_results,
        company_name,
    )
    extract_priority_sources(context, 9)
    context.dump("raw_search_results.json", raw_results)
    context.dump("clean_sources.json", context.sources.sources)
    facts = _complete_json(
        context,
        FACT_SYSTEM,
        company_facts_prompt(company_name, _serialize_sources(context)),
        CompanyFacts,
    )
    facts.company_name = company_name
    context.dump("company_facts.json", facts)
    analysis = _complete_json(
        context,
        ANALYST_SYSTEM,
        analysis_prompt(facts.model_dump(mode="json")),
        BusinessAnalysis,
    )
    context.dump("analysis.json", analysis)
    context.complete("recent")
    return {
        "raw_search_results": raw_results,
        "sources": _serialize_sources(context),
        "company_facts": facts.model_dump(mode="json"),
        "business_analysis": analysis.model_dump(mode="json"),
        "current_step": "recent",
    }


def _scope_context(tier: CompetitorScopeTier, requested_scope: str) -> dict[str, Any]:
    context = tier.model_dump(mode="json")
    context["requested_scope"] = requested_scope
    return context


def competitor_discovery_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("competitor_discovery")
    _restore_sources(context, state)
    raw_results = list(state.get("raw_search_results", []))
    company_name = state["company_name"]
    facts = CompanyFacts.model_validate(state["company_facts"])

    scope_config = CompetitorScopeConfig.model_validate(state.get("competitor_scope") or {})
    requested_scope = state.get("requested_scope") or scope_display_label(scope_config)
    tiers = build_scope_tiers(scope_config)
    context.log(f"竞对范围：{scope_display_label(scope_config)}")

    confirmed: list[CompetitorQualification] = []
    rounds: list[dict[str, Any]] = []
    searched_tiers: list[CompetitorScopeTier] = []
    search_plan: CompetitorSearchPlan | None = None

    for tier in tiers:
        context.check_cancelled()
        if len(confirmed) >= 3:
            break
        searched_tiers.append(tier)
        if tier.from_expansion:
            context.log(f"{searched_tiers[-2].label}候选不足，已扩大到{tier.label}")
        context.log(f"正在按{tier.label}范围发现竞争对手")

        scope_context = _scope_context(tier, requested_scope)
        search_plan = context.competitors.build_search_plan(company_name, facts, scope_context)
        context.check_cancelled()
        queries = context.competitors.build_discovery_queries(
            company_name, search_plan, scope_context
        )
        tier_sources = search_queries(
            context, queries, raw_results, company_name, max_results=6
        )

        remaining = 3 - len(confirmed)
        selection = context.competitors.select(
            company_name,
            facts,
            tier_sources,
            scope_context=scope_context,
            excluded_competitors=[item.name for item in confirmed],
            limit=remaining,
        )
        context.check_cancelled()
        for qualification in selection.competitors:
            qualification.from_expansion = tier.from_expansion
            qualification.requested_scope = requested_scope
        confirmed.extend(selection.competitors)
        rounds.append(
            {
                "tier": tier.label,
                "level": tier.level,
                "from_expansion": tier.from_expansion,
                "query_count": len(queries),
                "candidate_count": len(selection.competitors),
                "confirmed": [item.name for item in selection.competitors],
            }
        )
        context.log(f"{tier.label}范围确认 {len(selection.competitors)} 家可靠竞对")

    confirmed = confirmed[:3]
    selection = CompetitorSelection(competitors=confirmed)
    candidate_sources = context.sources.sources
    serialized_candidates = [source.model_dump(mode="json") for source in candidate_sources]

    effective_scope = searched_tiers[-1].label if searched_tiers else requested_scope
    expansion_path = [tier.label for tier in searched_tiers]
    scope_expanded = len(expansion_path) > 1
    context.log(f"最终竞对范围：{' → '.join(expansion_path)}")

    context.dump(
        "competitor_candidates.json",
        {
            "search_plan": search_plan.model_dump(mode="json") if search_plan else {},
            "selection": selection.model_dump(mode="json"),
            "requested_scope": requested_scope,
            "effective_scope": effective_scope,
            "scope_expansion_path": expansion_path,
            "scope_expanded": scope_expanded,
            "discovery_rounds": rounds,
        },
    )
    context.log(f"筛选出 {len(confirmed)} 家有证据支持的主要竞争对手")
    context.complete("competitor_discovery")
    return {
        "raw_search_results": raw_results,
        "sources": _serialize_sources(context),
        "competitor_search_plan": search_plan.model_dump(mode="json") if search_plan else {},
        "competitor_candidate_sources": serialized_candidates,
        "competitor_candidate_source_ids": [source.source_id for source in candidate_sources],
        "competitor_selection": selection.model_dump(mode="json"),
        "competitors": [item.model_dump(mode="json") for item in confirmed],
        "competitor_discovery_rounds": rounds,
        "effective_scope": effective_scope,
        "scope_expansion_path": expansion_path,
        "scope_expanded": scope_expanded,
        "current_step": "competitor_discovery",
    }


def competitive_analysis_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("comparison")
    profiles = list(state.get("competitor_profiles", []))
    if profiles:
        competitive_analysis = _complete_json(
            context,
            ANALYST_SYSTEM,
            competitive_analysis_prompt(
                {
                    "facts": state["company_facts"],
                    "analysis": state["business_analysis"],
                },
                profiles,
                {
                    "requested_scope": state.get(
                        "requested_scope", "全国（中国市场）"
                    ),
                    "effective_scope": state.get(
                        "effective_scope", "全国（中国市场）"
                    ),
                    "scope_expansion_path": state.get("scope_expansion_path", []),
                    "scope_expanded": state.get("scope_expanded", False),
                },
            ),
            CompetitiveAnalysis,
        )
    else:
        competitive_analysis = CompetitiveAnalysis()
        context.log("公开证据不足，未形成可靠竞对对比；报告将明确标注证据不足")
    context.dump("competitive_analysis.json", competitive_analysis)
    context.complete("comparison")
    return {
        "competitive_analysis": competitive_analysis.model_dump(mode="json"),
        "current_step": "comparison",
    }


def playbook_match_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("playbook")
    facts = CompanyFacts.model_validate(state["company_facts"])
    industry = facts.industry.fact or ""
    facts_text = json.dumps(facts.model_dump(mode="json"), ensure_ascii=False)
    playbook = context.playbooks.match(industry, facts_text)
    context.log(f"已匹配行业话术模板：{playbook.display_name}")
    context.complete("playbook")
    return {
        "matched_playbook": playbook.model_dump(mode="json"),
        "current_step": "playbook",
    }


def sales_script_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("script")
    script = _complete_json(
        context,
        SCRIPT_SYSTEM,
        sales_script_prompt(
            state.get("contact_name", ""),
            state["matched_playbook"],
            {
                "company_facts": state["company_facts"],
                "company_analysis": state["business_analysis"],
                "competitors": list(state.get("competitor_profiles", [])),
                "competitive_analysis": state["competitive_analysis"],
            },
        ),
        SalesScript,
    )
    context.dump("sales_script.json", script)
    context.complete("script")
    return {
        "sales_script": script.model_dump(mode="json"),
        "current_step": "script",
    }


def report_node(
    state: ResearchState, runtime: Runtime[ResearchRuntime]
) -> ResearchState:
    context = _context(runtime)
    context.start("report")
    _restore_sources(context, state)
    facts = CompanyFacts.model_validate(state["company_facts"])
    report = ReportData(
        company_name=state["company_name"],
        contact_name=state.get("contact_name", ""),
        industry=facts.industry.fact or "暂未确认",
        facts=facts,
        analysis=BusinessAnalysis.model_validate(state["business_analysis"]),
        competitors=list(state.get("competitor_profiles", [])),
        competitive_analysis=CompetitiveAnalysis.model_validate(
            state["competitive_analysis"]
        ),
        sales_script=SalesScript.model_validate(state["sales_script"]),
        sources=context.sources.sources,
        playbook_name=str(state["matched_playbook"]["name"]),
        competitor_scope=CompetitorScopeConfig.model_validate(
            state.get("competitor_scope") or {}
        ),
        requested_scope=state.get("requested_scope", "全国（中国市场）"),
        effective_scope=state.get("effective_scope", "全国（中国市场）"),
        scope_expansion_path=state.get("scope_expansion_path") or ["全国（中国市场）"],
        scope_expanded=state.get("scope_expanded", False),
    )
    context.sources.annotate_supports(report.model_dump(mode="json"))
    report.sources = context.sources.sources
    context.dump("report.json", report)
    stem = report_stem(state["company_name"], state.get("contact_name", ""))
    html_path = unique_path(context.output_root / f"{stem}.html")
    json_path = html_path.with_suffix(".json")
    write_json(json_path, report)
    context.reports.render(report, html_path)
    context.complete("report")
    context.log(f"报告已生成：{html_path}")
    return {
        "sources": _serialize_sources(context),
        "report_data": report.model_dump(mode="json"),
        "report_path": str(html_path),
        "report_json_path": str(json_path),
        "current_step": "report",
    }


__all__ = [
    "business_research_node",
    "competitive_analysis_node",
    "competitor_discovery_node",
    "extract_priority_sources",
    "identity_node",
    "playbook_match_node",
    "recent_activity_node",
    "report_node",
    "sales_script_node",
    "search_queries",
]
