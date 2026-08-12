from __future__ import annotations

import json
from typing import get_type_hints

from app.graph.state import ResearchState, initial_research_state


EXPECTED_STATE_FIELDS = {
    "company_name",
    "contact_name",
    "current_year",
    "sources",
    "raw_search_results",
    "company_facts",
    "business_analysis",
    "competitor_search_plan",
    "competitor_scope",
    "requested_scope",
    "effective_scope",
    "scope_expansion_path",
    "scope_expanded",
    "competitor_discovery_rounds",
    "competitor_candidate_sources",
    "competitor_candidate_source_ids",
    "competitor_selection",
    "competitors",
    "competitor_profiles",
    "competitive_analysis",
    "matched_playbook",
    "sales_script",
    "report_data",
    "report_path",
    "report_json_path",
    "current_step",
    "errors",
}


def _assert_json_value(value: object) -> None:
    if value is None or isinstance(value, (str, int, float, bool)):
        return
    if isinstance(value, list):
        for item in value:
            _assert_json_value(item)
        return
    if isinstance(value, dict):
        assert all(isinstance(key, str) for key in value)
        for item in value.values():
            _assert_json_value(item)
        return
    raise AssertionError(f"ResearchState 包含非 JSON 值：{type(value)!r}")


def test_research_state_contract_contains_only_checkpoint_safe_business_fields():
    annotations = get_type_hints(ResearchState)

    assert set(annotations) == EXPECTED_STATE_FIELDS
    forbidden_fragments = {
        "settings",
        "api",
        "key",
        "runtime",
        "callback",
        "event",
        "service",
    }
    declared_contract = " ".join(
        [*annotations, *(str(annotation) for annotation in annotations.values())]
    ).lower()
    assert not {
        fragment for fragment in forbidden_fragments if fragment in declared_contract
    }


def test_fully_populated_research_state_round_trips_through_standard_json():
    state: ResearchState = {
        "company_name": "示例设备有限公司",
        "contact_name": "张总",
        "current_year": 2026,
        "sources": [
            {
                "source_id": "S001",
                "title": "示例官网",
                "url": "https://example.com/",
                "score": 0.95,
                "supports": ["主营工业设备"],
            }
        ],
        "raw_search_results": [
            {
                "title": "搜索结果",
                "url": "https://example.com/",
                "score": 0.95,
                "available": True,
                "optional": None,
            }
        ],
        "company_facts": {"company_name": "示例设备有限公司"},
        "business_analysis": {"current_stage_summary": {"fact": "扩张期"}},
        "competitor_search_plan": {"keywords": ["工业设备厂商"]},
        "competitor_scope": {"mode": "china"},
        "requested_scope": "全国（中国市场）",
        "effective_scope": "全国（中国市场）",
        "scope_expansion_path": ["全国（中国市场）"],
        "scope_expanded": False,
        "competitor_discovery_rounds": [
            {"tier": "全国（中国市场）", "query_count": 3}
        ],
        "competitor_candidate_sources": [{"source_id": "S001"}],
        "competitor_candidate_source_ids": ["S001"],
        "competitor_selection": {
            "competitors": [{"name": "竞品甲", "confidence": 0.8}]
        },
        "competitors": [{"name": "竞品甲", "confidence": 0.8}],
        "competitor_profiles": [{"qualification": {"name": "竞品甲"}}],
        "competitive_analysis": {"comparison_rows": []},
        "matched_playbook": {"name": "manufacturing"},
        "sales_script": {"opening_30s": "张总您好。"},
        "report_data": {"company_name": "示例设备有限公司"},
        "report_path": "C:/tmp/reports/report.html",
        "report_json_path": "C:/tmp/reports/report.json",
        "current_step": "report",
        "errors": [],
    }

    assert set(state) == EXPECTED_STATE_FIELDS
    _assert_json_value(state)
    assert json.loads(json.dumps(state, ensure_ascii=False)) == state


def test_initial_research_state_is_trimmed_and_standard_json_serializable():
    state = initial_research_state("  示例设备有限公司  ", "  张总  ")

    assert state["company_name"] == "示例设备有限公司"
    assert state["contact_name"] == "张总"
    assert isinstance(state["current_year"], int)
    assert state["sources"] == []
    assert state["raw_search_results"] == []
    assert state["current_step"] == ""
    assert state["errors"] == []
    _assert_json_value(state)
    assert json.loads(json.dumps(state, ensure_ascii=False)) == state
