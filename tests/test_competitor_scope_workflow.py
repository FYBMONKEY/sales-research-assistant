from __future__ import annotations

import json

from app.graph.state import initial_research_state
from app.models.schemas import CompetitorScopeConfig, ReportData
from app.prompts.research_prompts import competitive_analysis_prompt


def test_scope_enters_initial_state_as_json_safe_business_data():
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
        expand_if_insufficient=False,
    )

    state = initial_research_state(
        "目标公司",
        "张总",
        scope.model_dump(mode="json"),
    )

    assert state["competitor_scope"] == scope.model_dump(mode="json")
    assert state["requested_scope"] == "广东省 · 深圳市"
    assert state["effective_scope"] == "广东省 · 深圳市"
    assert state["scope_expansion_path"] == []
    assert state["scope_expanded"] is False
    assert state["competitor_discovery_rounds"] == []
    assert json.loads(json.dumps(state, ensure_ascii=False)) == state


def test_old_initial_state_call_defaults_to_china_without_global_expansion():
    state = initial_research_state("目标公司")

    assert state["competitor_scope"] == CompetitorScopeConfig().model_dump(mode="json")
    assert state["requested_scope"] == "全国（中国市场）"
    assert state["effective_scope"] == "全国（中国市场）"
    assert state["scope_expansion_path"] == []
    assert state["scope_expanded"] is False


def test_report_data_scope_metadata_round_trips_as_structured_json():
    scope = CompetitorScopeConfig(
        mode="custom",
        custom_regions=["长三角", "珠三角"],
        expand_if_insufficient=True,
    )
    report = ReportData.model_validate(
        {
            "company_name": "目标公司",
            "facts": {"company_name": "目标公司"},
            "competitor_scope": scope.model_dump(mode="json"),
            "requested_scope": "自定义：长三角、珠三角",
            "effective_scope": "全国（中国市场）",
            "scope_expansion_path": [
                "自定义：长三角、珠三角",
                "全国（中国市场）",
            ],
            "scope_expanded": True,
        }
    )

    payload = report.model_dump(mode="json")
    assert payload["competitor_scope"] == scope.model_dump(mode="json")
    assert payload["requested_scope"] == "自定义：长三角、珠三角"
    assert payload["effective_scope"] == "全国（中国市场）"
    assert payload["scope_expansion_path"] == [
        "自定义：长三角、珠三角",
        "全国（中国市场）",
    ]
    assert payload["scope_expanded"] is True
    assert json.loads(report.model_dump_json()) == payload


def test_competitive_analysis_prompt_receives_scope_boundary_without_changing_default():
    legacy_prompt = competitive_analysis_prompt({"facts": {}}, [])
    scoped_prompt = competitive_analysis_prompt(
        {"facts": {}},
        [],
        {
            "requested_scope": "广东省 · 深圳市",
            "effective_scope": "全国（中国市场）",
            "scope_expansion_path": ["广东省 · 深圳市", "广东省（全省）", "全国（中国市场）"],
            "scope_expanded": True,
        },
    )

    assert "本次竞对范围" not in legacy_prompt
    assert "广东省 · 深圳市" in scoped_prompt
    assert "全国（中国市场）" in scoped_prompt
    assert "不得把扩大范围后补充" in scoped_prompt
