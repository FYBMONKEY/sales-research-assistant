from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import pytest
from langgraph.graph import END, START, StateGraph

from app.graph.checkpoint import new_thread_id, open_sqlite_checkpointer
from app.graph.competitor_subgraph import compile_competitor_subgraph
from app.graph.nodes import competitor_discovery_node
from app.graph.runtime import ResearchCallbacks, ResearchCancelled, ResearchRuntime
from app.graph.state import ResearchState
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitorQualification,
    CompetitorScopeConfig,
    CompetitorSearchPlan,
    CompetitorSelection,
    EvidenceItem,
    Source,
)
from app.services.competitor_service import (
    MAX_DISCOVERY_QUERIES,
    CompetitorService,
)
from app.services.competitor_scope_service import scope_display_label
from app.services.source_service import SourceRepository


class _FakeTavily:
    def __init__(self) -> None:
        self.search_calls: list[tuple[str, int]] = []

    def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        self.search_calls.append((query, max_results))
        return []

    def extract(self, urls: list[str]) -> dict[str, str]:
        return {}


class _TierSourceTavily(_FakeTavily):
    def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        self.search_calls.append((query, max_results))
        tier = "city" if "深圳市" in query else "province"
        return [
            {
                "title": f"{tier} candidate",
                "url": f"https://example.com/{tier}",
                "content": f"evidence from {tier} tier",
                "query": query,
            }
        ]


class _FakeCompetitors:
    def __init__(self, selections: list[CompetitorSelection]) -> None:
        self._queue = list(selections)
        self.plan_calls: list[dict[str, Any]] = []
        self.select_calls: list[tuple[str, list[str], int]] = []

    def build_search_plan(
        self,
        company_name: str,
        facts: CompanyFacts,
        scope_context: dict[str, Any] | None = None,
    ) -> CompetitorSearchPlan:
        self.plan_calls.append(dict(scope_context or {}))
        return CompetitorSearchPlan(keywords=["关键词"])

    def build_discovery_queries(
        self,
        company_name: str,
        plan: CompetitorSearchPlan,
        scope_context: dict[str, Any] | None = None,
    ) -> list[str]:
        label = (scope_context or {}).get("label", "全国（中国市场）")
        return [f'"{company_name}" {label} 查询']

    def select(
        self,
        company_name: str,
        facts: CompanyFacts,
        candidate_sources: list[Any],
        scope_context: dict[str, Any] | None = None,
        excluded_competitors: list[str] | None = None,
        limit: int = 3,
    ) -> CompetitorSelection:
        label = (scope_context or {}).get("label", "全国（中国市场）")
        self.select_calls.append((label, list(excluded_competitors or []), limit))
        return self._queue.pop(0) if self._queue else CompetitorSelection()


class _TierSourceProbeCompetitors(_FakeCompetitors):
    def __init__(self) -> None:
        super().__init__([CompetitorSelection(), CompetitorSelection()])
        self.candidate_titles: list[list[str]] = []

    def select(
        self,
        company_name: str,
        facts: CompanyFacts,
        candidate_sources: list[Source],
        scope_context: dict[str, Any] | None = None,
        excluded_competitors: list[str] | None = None,
        limit: int = 3,
    ) -> CompetitorSelection:
        self.candidate_titles.append([source.title for source in candidate_sources])
        return super().select(
            company_name,
            facts,
            candidate_sources,
            scope_context,
            excluded_competitors,
            limit,
        )


def _runtime(
    tmp_path: Path, competitors: Any, tavily: _FakeTavily | None = None
) -> tuple[ResearchRuntime, list[str]]:
    logs: list[str] = []
    debug_dir = tmp_path / "debug"
    output_root = tmp_path / "output"
    debug_dir.mkdir(parents=True)
    output_root.mkdir(parents=True)
    runtime = ResearchRuntime(
        tavily=tavily or _FakeTavily(),
        deepseek=object(),  # type: ignore[arg-type]
        competitors=competitors,
        playbooks=object(),  # type: ignore[arg-type]
        reports=object(),  # type: ignore[arg-type]
        sources=SourceRepository(),
        callbacks=ResearchCallbacks(on_log=logs.append),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )
    return runtime, logs


def _discovery_state(scope: CompetitorScopeConfig) -> dict[str, Any]:
    return {
        "company_name": "目标公司",
        "contact_name": "张总",
        "current_year": 2026,
        "sources": [],
        "raw_search_results": [],
        "company_facts": CompanyFacts(company_name="目标公司").model_dump(mode="json"),
        "competitor_scope": scope.model_dump(mode="json"),
        "requested_scope": scope_display_label(scope),
        "effective_scope": scope_display_label(scope),
        "scope_expansion_path": [],
        "scope_expanded": False,
        "competitor_discovery_rounds": [],
        "competitor_candidate_sources": [],
        "competitor_candidate_source_ids": [],
        "competitor_selection": {"competitors": []},
        "competitors": [],
    }


def _invoke_discovery(state: dict[str, Any], runtime: ResearchRuntime) -> dict[str, Any]:
    graph = StateGraph(ResearchState, context_schema=ResearchRuntime)
    graph.add_node("discovery", competitor_discovery_node)
    graph.add_edge(START, "discovery")
    graph.add_edge("discovery", END)
    return graph.compile().invoke(state, context=runtime)


# --- Query derivation -------------------------------------------------------


def test_china_discovery_queries_keep_plain_base_without_region():
    service = CompetitorService(deepseek=object())  # type: ignore[arg-type]
    plan = CompetitorSearchPlan(keywords=["工业设备 厂商"])

    queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {"level": "china", "label": "全国（中国市场）", "regions": ["中国市场"]},
    )

    assert queries == ["工业设备 厂商", '"目标公司" 同行业', '"目标公司" 竞争对手']


def test_city_and_province_discovery_queries_include_region():
    service = CompetitorService(deepseek=object())  # type: ignore[arg-type]
    plan = CompetitorSearchPlan(keywords=["测试设备 厂商"])

    city_queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {"level": "city", "label": "广东省 · 深圳市", "regions": ["深圳市"]},
    )
    province_queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {"level": "province", "label": "广东省（全省）", "regions": ["广东省"]},
    )

    assert '"目标公司" 深圳市 竞争对手' in city_queries
    assert '"目标公司" 深圳市 同行业' in city_queries
    assert '"目标公司" 广东省 竞争对手' in province_queries
    assert '"目标公司" 广东省 同行业' in province_queries


def test_custom_discovery_queries_include_every_region_in_stable_order():
    service = CompetitorService(deepseek=object())  # type: ignore[arg-type]
    plan = CompetitorSearchPlan(keywords=[f"模型关键词{i}" for i in range(5)])
    regions = [f"自定义区域{i}" for i in range(10)]

    queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {
            "level": "custom",
            "label": "自定义：" + "、".join(regions),
            "regions": regions,
        },
    )

    assert all(any(region in query for query in queries) for region in regions)
    assert [
        min(i for i, query in enumerate(queries) if region in query)
        for region in regions
    ] == list(range(len(regions)))
    assert all("模型关键词" in query for query in queries)
    assert len(queries) <= MAX_DISCOVERY_QUERIES


def test_global_discovery_queries_are_bilingual_and_bounded():
    service = CompetitorService(deepseek=object())  # type: ignore[arg-type]
    plan = CompetitorSearchPlan(
        keywords=["设备 厂商"],
        english_keywords=["equipment vendors", "industrial equipment competitors"],
    )

    queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {"level": "global", "label": "全球", "regions": ["全球"]},
    )

    assert '"目标公司" 竞争对手' in queries
    assert '"目标公司" 同行业' in queries
    assert "equipment vendors" in queries
    assert '"目标公司" competitors' in queries
    assert '"目标公司" customers case study' in queries
    assert len(queries) <= MAX_DISCOVERY_QUERIES
    # Chinese and English queries are both present, not just a mechanical suffix.
    assert any("\u4e00" <= char <= "\u9fff" for char in "".join(queries))
    assert any(query.isascii() for query in queries)


def test_global_full_plan_reserves_fixed_english_fallback_in_exact_order():
    service = CompetitorService(deepseek=object())  # type: ignore[arg-type]
    plan = CompetitorSearchPlan(
        keywords=[f"中文关键词{i}" for i in range(5)],
        english_keywords=[f"model english keyword {i}" for i in range(3)],
    )

    queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {"level": "global", "label": "全球", "regions": ["全球"]},
    )

    expected_queries = [
        "中文关键词0",
        "中文关键词1",
        "中文关键词2",
        '"目标公司" 竞争对手',
        '"目标公司" 同行业',
        "model english keyword 0",
        "model english keyword 1",
        '"目标公司" competitors',
        '"目标公司" market competitors',
        '"目标公司" customers case study',
    ]
    assert len(queries) == MAX_DISCOVERY_QUERIES
    assert queries == expected_queries


def test_discovery_queries_are_deduplicated_and_capped():
    service = CompetitorService(deepseek=object())  # type: ignore[arg-type]
    plan = CompetitorSearchPlan(keywords=[f"词{i}" for i in range(20)])

    queries = service.build_discovery_queries(
        "目标公司",
        plan,
        {"level": "china", "label": "全国（中国市场）", "regions": ["中国市场"]},
    )

    assert len(queries) == len(set(queries))
    assert len(queries) <= MAX_DISCOVERY_QUERIES


# --- Selection prompt -------------------------------------------------------


class _PromptDeepSeek:
    def __init__(self, selection: CompetitorSelection) -> None:
        self.selection = selection
        self.user_prompt: str | None = None

    def complete_json(self, system: str, user: str, schema: type[Any]) -> Any:
        self.user_prompt = user
        return self.selection


def test_select_prompt_contains_scope_exclusion_and_keeps_region_evidence():
    qualification = CompetitorQualification(
        name="竞品甲",
        reason="产品重叠",
        confidence=0.85,
        source_ids=["S001"],
        scope_match_type="customer_case",
        matched_region="深圳市",
        scope_match_reason="服务深圳当地客户",
        scope_source_ids=["S001"],
    )
    deepseek = _PromptDeepSeek(CompetitorSelection(competitors=[qualification]))
    service = CompetitorService(deepseek)  # type: ignore[arg-type]

    result = service.select(
        "目标公司",
        CompanyFacts(company_name="目标公司"),
        [
            Source(
                source_id="S001",
                title="深圳客户案例",
                url="https://example.com/shenzhen-customer-case",
                content="公开案例显示竞品甲服务深圳当地客户。",
            )
        ],
        scope_context={
            "level": "city",
            "label": "广东省 · 深圳市",
            "regions": ["深圳市"],
            "requested_scope": "广东省 · 深圳市",
            "from_expansion": False,
        },
        excluded_competitors=["已确认竞对"],
        limit=2,
    )

    assert deepseek.user_prompt is not None
    assert "广东省 · 深圳市" in deepseek.user_prompt
    assert "深圳市" in deepseek.user_prompt
    assert "已确认竞对" in deepseek.user_prompt
    assert "最多 2 家" in deepseek.user_prompt
    assert result.competitors[0].scope_source_ids == ["S001"]
    assert result.competitors[0].scope_match_type == "customer_case"


def test_select_caps_at_three_and_excludes_target_and_duplicates():
    many = CompetitorSelection(
        competitors=[
            CompetitorQualification(name="甲", reason="产品重叠"),
            CompetitorQualification(name="乙", reason="产品重叠"),
            CompetitorQualification(name="丙", reason="产品重叠"),
            CompetitorQualification(name="丁", reason="产品重叠"),
            CompetitorQualification(name="目标公司", reason="产品重叠"),
            CompetitorQualification(name="甲", reason="产品重叠"),
        ]
    )
    service = CompetitorService(_PromptDeepSeek(many))  # type: ignore[arg-type]

    result = service.select("目标公司", CompanyFacts(company_name="目标公司"), [])

    assert [item.name for item in result.competitors] == ["甲", "乙", "丙"]
    assert len(result.competitors) <= 3


@pytest.mark.parametrize(
    "scope_context",
    [
        {
            "level": "city",
            "label": "广东省 · 深圳市",
            "regions": ["深圳市"],
            "requested_scope": "广东省 · 深圳市",
        },
        {
            "level": "province",
            "label": "广东省（全省）",
            "regions": ["广东省"],
            "requested_scope": "广东省（全省）",
        },
        {
            "level": "custom",
            "label": "自定义：长三角",
            "regions": ["长三角"],
            "requested_scope": "自定义：长三角",
        },
    ],
)
def test_strict_local_scope_rejects_unknown_or_unresolvable_region_evidence(
    scope_context: dict[str, Any],
):
    source = Source(
        source_id="S001",
        title="有效地区证据",
        url="https://example.com/local-evidence",
        content="公开资料显示该企业在请求地区持续服务当地客户。",
    )
    selection = CompetitorSelection(
        competitors=[
            CompetitorQualification(
                name="地区未知企业",
                reason="产品重叠",
                scope_match_type="unknown",
                matched_region="未知",
                scope_source_ids=["S001"],
            ),
            CompetitorQualification(
                name="缺少证据企业",
                reason="产品重叠",
                scope_match_type="branch",
                matched_region=str(scope_context["regions"][0]),
                scope_match_reason="声称存在当地分支",
                scope_source_ids=[],
            ),
            CompetitorQualification(
                name="伪造证据企业",
                reason="产品重叠",
                scope_match_type="branch",
                matched_region=str(scope_context["regions"][0]),
                scope_match_reason="声称存在当地分支",
                scope_source_ids=["S404"],
            ),
            CompetitorQualification(
                name="范围外企业",
                reason="产品重叠",
                scope_match_type="customer_case",
                matched_region="范围外地区",
                scope_match_reason="公开案例只证明其服务另一个地区",
                scope_source_ids=["S001"],
            ),
            CompetitorQualification(
                name="有效地区企业",
                reason="产品与客户群重叠",
                source_ids=["S001"],
                scope_match_type="customer_case",
                matched_region=str(scope_context["regions"][0]),
                scope_match_reason="公开案例显示其服务当地客户",
                scope_source_ids=["S001"],
            ),
        ]
    )
    service = CompetitorService(_PromptDeepSeek(selection))  # type: ignore[arg-type]

    result = service.select(
        "目标公司",
        CompanyFacts(company_name="目标公司"),
        [source],
        scope_context=scope_context,
        limit=3,
    )

    assert [item.name for item in result.competitors] == ["有效地区企业"]
    assert result.competitors[0].scope_source_ids == ["S001"]


# --- Node-level expansion ---------------------------------------------------


def test_city_discovery_expands_to_province_then_china_preserving_narrow(tmp_path: Path):
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
        expand_if_insufficient=True,
    )
    competitors = _FakeCompetitors(
        [
            CompetitorSelection(competitors=[CompetitorQualification(name="甲", reason="产品重叠")]),
            CompetitorSelection(competitors=[CompetitorQualification(name="乙", reason="产品重叠")]),
            CompetitorSelection(competitors=[CompetitorQualification(name="丙", reason="产品重叠")]),
        ]
    )
    runtime, logs = _runtime(tmp_path, competitors)

    result = _invoke_discovery(_discovery_state(scope), runtime)

    assert [item["name"] for item in result["competitors"]] == ["甲", "乙", "丙"]
    assert result["scope_expansion_path"] == [
        "广东省 · 深圳市",
        "广东省（全省）",
        "全国（中国市场）",
    ]
    assert result["scope_expanded"] is True
    assert result["effective_scope"] == "全国（中国市场）"
    assert [call[0] for call in competitors.select_calls] == [
        "广东省 · 深圳市",
        "广东省（全省）",
        "全国（中国市场）",
    ]
    assert [call[1] for call in competitors.select_calls] == [[], ["甲"], ["甲", "乙"]]
    assert [call[2] for call in competitors.select_calls] == [3, 2, 1]
    assert "最终竞对范围：广东省 · 深圳市 → 广东省（全省） → 全国（中国市场）" in logs


def test_expansion_selection_only_receives_sources_from_its_current_tier(
    tmp_path: Path,
):
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
        expand_if_insufficient=True,
    )
    competitors = _TierSourceProbeCompetitors()
    tavily = _TierSourceTavily()
    runtime, _logs = _runtime(tmp_path, competitors, tavily)

    _invoke_discovery(_discovery_state(scope), runtime)

    assert competitors.candidate_titles[:2] == [
        ["city candidate"],
        ["province candidate"],
    ]


def test_china_discovery_is_terminal_and_caps_competitors_at_three(tmp_path: Path):
    scope = CompetitorScopeConfig(mode="china", expand_if_insufficient=True)
    competitors = _FakeCompetitors(
        [
            CompetitorSelection(
                competitors=[
                    CompetitorQualification(name="甲", reason="产品重叠"),
                    CompetitorQualification(name="乙", reason="产品重叠"),
                    CompetitorQualification(name="丙", reason="产品重叠"),
                    CompetitorQualification(name="丁", reason="产品重叠"),
                ]
            )
        ]
    )
    runtime, logs = _runtime(tmp_path, competitors)

    result = _invoke_discovery(_discovery_state(scope), runtime)

    assert len(result["competitors"]) == 3
    assert result["scope_expansion_path"] == ["全国（中国市场）"]
    assert result["scope_expanded"] is False
    assert len(competitors.select_calls) == 1
    assert any("竞对范围：全国（中国市场）" in message for message in logs)


def test_province_discovery_expands_directly_to_china(tmp_path: Path):
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="浙江省",
        city="全省",
        expand_if_insufficient=True,
    )
    competitors = _FakeCompetitors(
        [
            CompetitorSelection(competitors=[CompetitorQualification(name="甲", reason="产品重叠")]),
            CompetitorSelection(competitors=[CompetitorQualification(name="乙", reason="产品重叠")]),
        ]
    )
    runtime, _logs = _runtime(tmp_path, competitors)

    result = _invoke_discovery(_discovery_state(scope), runtime)

    assert [item["name"] for item in result["competitors"]] == ["甲", "乙"]
    assert result["scope_expansion_path"] == ["浙江省（全省）", "全国（中国市场）"]
    assert result["scope_expanded"] is True
    assert [call[0] for call in competitors.select_calls] == [
        "浙江省（全省）",
        "全国（中国市场）",
    ]


def test_strict_scope_does_not_expand_and_allows_fewer_than_three(tmp_path: Path):
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
        expand_if_insufficient=False,
    )
    competitors = _FakeCompetitors(
        [CompetitorSelection(competitors=[CompetitorQualification(name="甲", reason="产品重叠")])]
    )
    runtime, _logs = _runtime(tmp_path, competitors)

    result = _invoke_discovery(_discovery_state(scope), runtime)

    assert [item["name"] for item in result["competitors"]] == ["甲"]
    assert result["scope_expansion_path"] == ["广东省 · 深圳市"]
    assert result["scope_expanded"] is False
    assert len(competitors.select_calls) == 1


def test_custom_discovery_expands_to_china_and_preserves_narrow_results(
    tmp_path: Path,
):
    scope = CompetitorScopeConfig(
        mode="custom",
        custom_regions=["长三角", "珠三角"],
        expand_if_insufficient=True,
    )
    competitors = _FakeCompetitors(
        [
            CompetitorSelection(
                competitors=[CompetitorQualification(name="窄范围甲", reason="产品重叠")]
            ),
            CompetitorSelection(
                competitors=[CompetitorQualification(name="全国补充乙", reason="产品重叠")]
            ),
        ]
    )
    runtime, logs = _runtime(tmp_path, competitors)

    result = _invoke_discovery(_discovery_state(scope), runtime)

    assert [item["name"] for item in result["competitors"]] == [
        "窄范围甲",
        "全国补充乙",
    ]
    assert result["scope_expansion_path"] == [
        "自定义：长三角、珠三角",
        "全国（中国市场）",
    ]
    assert result["effective_scope"] == "全国（中国市场）"
    assert result["scope_expanded"] is True
    assert competitors.select_calls == [
        ("自定义：长三角、珠三角", [], 3),
        ("全国（中国市场）", ["窄范围甲"], 2),
    ]
    assert "最终竞对范围：自定义：长三角、珠三角 → 全国（中国市场）" in logs


def test_cancellation_between_custom_scope_tiers_stops_before_expansion(
    tmp_path: Path,
):
    scope = CompetitorScopeConfig(
        mode="custom",
        custom_regions=["长三角"],
        expand_if_insufficient=True,
    )
    competitors = _FakeCompetitors(
        [
            CompetitorSelection(
                competitors=[CompetitorQualification(name="窄范围甲", reason="产品重叠")]
            ),
            CompetitorSelection(
                competitors=[CompetitorQualification(name="不应执行", reason="产品重叠")]
            ),
        ]
    )
    runtime, logs = _runtime(tmp_path, competitors)
    original_on_log = runtime.callbacks.on_log

    def cancel_after_first_tier(message: str) -> None:
        original_on_log(message)
        if message == "自定义：长三角范围确认 1 家可靠竞对":
            runtime.cancel_event.set()

    runtime.callbacks.on_log = cancel_after_first_tier

    with pytest.raises(ResearchCancelled, match="任务已由用户取消"):
        _invoke_discovery(_discovery_state(scope), runtime)

    assert len(competitors.select_calls) == 1
    assert competitors.select_calls[0][0] == "自定义：长三角"
    assert not any("已扩大到全国" in message for message in logs)


def test_non_default_scope_and_expansion_metadata_are_checkpointed(
    tmp_path: Path,
):
    scope = CompetitorScopeConfig(
        mode="custom",
        custom_regions=["长三角", "珠三角"],
        expand_if_insufficient=True,
    )
    competitors = _FakeCompetitors([CompetitorSelection(), CompetitorSelection()])
    runtime, _logs = _runtime(tmp_path, competitors)
    state = _discovery_state(scope)
    database_path = tmp_path / "scope-checkpoints.sqlite"
    config = {"configurable": {"thread_id": new_thread_id()}}

    with open_sqlite_checkpointer(database_path) as checkpointer:
        graph = StateGraph(ResearchState, context_schema=ResearchRuntime)
        graph.add_node("discovery", competitor_discovery_node)
        graph.add_edge(START, "discovery")
        graph.add_edge("discovery", END)
        compiled = graph.compile(checkpointer=checkpointer)
        compiled.invoke(state, config=config, context=runtime)
        snapshot = compiled.get_state(config).values

    assert snapshot["competitor_scope"] == scope.model_dump(mode="json")
    assert snapshot["requested_scope"] == "自定义：长三角、珠三角"
    assert snapshot["effective_scope"] == "全国（中国市场）"
    assert snapshot["scope_expansion_path"] == [
        "自定义：长三角、珠三角",
        "全国（中国市场）",
    ]
    assert snapshot["scope_expanded"] is True
    assert [item["level"] for item in snapshot["competitor_discovery_rounds"]] == [
        "custom",
        "china",
    ]
    json_payload = {
        key: snapshot[key]
        for key in (
            "competitor_scope",
            "requested_scope",
            "effective_scope",
            "scope_expansion_path",
            "scope_expanded",
            "competitor_discovery_rounds",
        )
    }
    assert json.loads(json.dumps(json_payload, ensure_ascii=False)) == json_payload


# --- Global secondary research ---------------------------------------------


class _SubgraphDeepSeek:
    def complete_json(self, system: str, user: str, schema: type[Any]) -> Any:
        if schema is CompanyFacts:
            return CompanyFacts(
                company_name="Alpha",
                industry=EvidenceItem(fact="制造业", source_ids=["S001"]),
            )
        if schema is BusinessAnalysis:
            return BusinessAnalysis()
        raise AssertionError(f"unexpected schema: {schema}")


def _subgraph_state(scope: CompetitorScopeConfig) -> dict[str, Any]:
    qualification = {
        "name": "Alpha",
        "reason": "public evidence",
        "confidence": 0.9,
        "source_ids": [],
    }
    return {
        "company_name": "Target",
        "contact_name": "Owner",
        "current_year": 2026,
        "sources": [],
        "raw_search_results": [],
        "competitor_candidate_source_ids": [],
        "competitor_candidate_sources": [],
        "competitor_selection": {"competitors": [qualification]},
        "competitors": [qualification],
        "competitor_profiles": [],
        "competitor_scope": scope.model_dump(mode="json"),
        "errors": [],
    }


def _set_subgraph_match_region(state: dict[str, Any], region: str) -> None:
    state["competitor_selection"]["competitors"][0]["matched_region"] = region
    state["competitors"][0]["matched_region"] = region


def test_global_competitor_research_adds_english_sources(tmp_path: Path):
    scope = CompetitorScopeConfig(mode="global")
    tavily = _FakeTavily()
    debug_dir = tmp_path / "debug"
    output_root = tmp_path / "output"
    debug_dir.mkdir(parents=True)
    output_root.mkdir(parents=True)
    runtime = ResearchRuntime(
        tavily=tavily,
        deepseek=_SubgraphDeepSeek(),  # type: ignore[arg-type]
        competitors=object(),  # type: ignore[arg-type]
        playbooks=object(),  # type: ignore[arg-type]
        reports=object(),  # type: ignore[arg-type]
        sources=SourceRepository(),
        callbacks=ResearchCallbacks(),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )

    result = compile_competitor_subgraph().invoke(
        _subgraph_state(scope), context=runtime
    )

    assert len(result["competitor_profiles"]) == 1
    assert len(tavily.search_calls) == 4
    queries = [query for query, _max_results in tavily.search_calls]
    assert queries == [
        '"Alpha" 主营业务 产品 解决方案',
        '"Alpha" 客户行业 客户案例',
        '"Alpha" products solutions customers',
        '"Alpha" case study market expansion',
    ]


@pytest.mark.parametrize(
    "scope, expected_regions",
    [
        (
            CompetitorScopeConfig(
                mode="province_city",
                province="广东省",
                city="深圳市",
                expand_if_insufficient=False,
            ),
            ["深圳市"],
        ),
        (
            CompetitorScopeConfig(
                mode="province_city",
                province="广东省",
                city="全省",
                expand_if_insufficient=False,
            ),
            ["广东省"],
        ),
        (
            CompetitorScopeConfig(
                mode="custom",
                custom_regions=["长三角", "珠三角"],
                expand_if_insufficient=False,
            ),
            ["长三角", "珠三角"],
        ),
    ],
)
def test_local_competitor_research_has_one_bounded_region_verification_query(
    tmp_path: Path,
    scope: CompetitorScopeConfig,
    expected_regions: list[str],
):
    tavily = _FakeTavily()
    debug_dir = tmp_path / f"debug-{scope.tier_level}"
    output_root = tmp_path / f"output-{scope.tier_level}"
    debug_dir.mkdir(parents=True)
    output_root.mkdir(parents=True)
    runtime = ResearchRuntime(
        tavily=tavily,
        deepseek=_SubgraphDeepSeek(),  # type: ignore[arg-type]
        competitors=object(),  # type: ignore[arg-type]
        playbooks=object(),  # type: ignore[arg-type]
        reports=object(),  # type: ignore[arg-type]
        sources=SourceRepository(),
        callbacks=ResearchCallbacks(),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )

    state = _subgraph_state(scope)
    _set_subgraph_match_region(state, expected_regions[0])
    result = compile_competitor_subgraph().invoke(state, context=runtime)

    assert len(result["competitor_profiles"]) == 1
    assert len(tavily.search_calls) == 4
    queries = [query for query, _max_results in tavily.search_calls]
    verification_regions = (
        expected_regions[:1] if scope.mode == "custom" else expected_regions
    )
    assert queries == [
        '"Alpha" 主营业务 产品 解决方案',
        '"Alpha" 客户行业 客户案例',
        '"Alpha" 2026 2025 新产品 合作 展会',
        (
            '"Alpha" '
            + " ".join(verification_regions)
            + " 分公司 服务网点 客户案例 项目 渠道 招聘 市场覆盖"
        ),
    ]


def test_expanded_competitor_research_uses_its_actual_matched_region(tmp_path: Path):
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
        expand_if_insufficient=True,
    )
    tavily = _FakeTavily()
    debug_dir = tmp_path / "debug-expanded"
    output_root = tmp_path / "output-expanded"
    debug_dir.mkdir(parents=True)
    output_root.mkdir(parents=True)
    runtime = ResearchRuntime(
        tavily=tavily,
        deepseek=_SubgraphDeepSeek(),  # type: ignore[arg-type]
        competitors=object(),  # type: ignore[arg-type]
        playbooks=object(),  # type: ignore[arg-type]
        reports=object(),  # type: ignore[arg-type]
        sources=SourceRepository(),
        callbacks=ResearchCallbacks(),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )
    state = _subgraph_state(scope)
    _set_subgraph_match_region(state, "广东省")
    state["competitor_selection"]["competitors"][0]["from_expansion"] = True
    state["competitors"][0]["from_expansion"] = True

    compile_competitor_subgraph().invoke(state, context=runtime)

    verification_query = tavily.search_calls[3][0]
    assert "广东省" in verification_query
    assert "深圳市" not in verification_query


def test_china_competitor_research_keeps_exactly_four_chinese_queries(tmp_path: Path):
    scope = CompetitorScopeConfig(mode="china")
    tavily = _FakeTavily()
    debug_dir = tmp_path / "debug"
    output_root = tmp_path / "output"
    debug_dir.mkdir(parents=True)
    output_root.mkdir(parents=True)
    runtime = ResearchRuntime(
        tavily=tavily,
        deepseek=_SubgraphDeepSeek(),  # type: ignore[arg-type]
        competitors=object(),  # type: ignore[arg-type]
        playbooks=object(),  # type: ignore[arg-type]
        reports=object(),  # type: ignore[arg-type]
        sources=SourceRepository(),
        callbacks=ResearchCallbacks(),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )

    result = compile_competitor_subgraph().invoke(
        _subgraph_state(scope), context=runtime
    )

    assert len(result["competitor_profiles"]) == 1
    assert len(tavily.search_calls) == 4
