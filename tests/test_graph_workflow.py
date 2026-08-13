from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import pytest
from langgraph.graph import END, START

from app.config import AppSettings
from app.graph.runtime import ResearchCallbacks, ResearchCancelled, STEPS
from app.graph.workflow import MAIN_GRAPH_NODES, compile_research_graph
from app.models.schemas import (
    BusinessAnalysis,
    ComparisonRow,
    CompanyFacts,
    CompetitiveAnalysis,
    CompetitorQualification,
    CompetitorScopeConfig,
    CompetitorSearchPlan,
    CompetitorSelection,
    EvidenceItem,
    ResearchOutcome,
    SalesScript,
)
from app.services import research_service as research_module
from app.services.competitor_service import CompetitorService
from app.services.playbook_service import PlaybookService
from app.services.report_service import ReportService


class FakeTavily:
    instances: list["FakeTavily"] = []

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.search_calls: list[tuple[str, int]] = []
        self.extract_calls: list[list[str]] = []
        FakeTavily.instances.append(self)

    def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        self.search_calls.append((query, max_results))
        index = len(self.search_calls)
        return [
            {
                "title": f"公开来源 {index}",
                "url": f"https://example.com/source-{index}",
                "content": f"{query} 的公开资料",
                "score": 0.9,
                "query": query,
            }
        ]

    def extract(self, urls: list[str]) -> dict[str, str]:
        self.extract_calls.append(list(urls))
        return {url: f"{url} 的完整正文" for url in urls}


class FakeDeepSeek:
    instances: list["FakeDeepSeek"] = []

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.calls: list[type[Any]] = []
        FakeDeepSeek.instances.append(self)

    def complete_json(self, _system: str, _user: str, schema: type[Any]) -> Any:
        self.calls.append(schema)
        if schema is CompanyFacts:
            return CompanyFacts(
                company_name="待节点覆盖",
                industry=EvidenceItem(
                    fact="制造业", source_ids=["S001"], confidence=0.9
                ),
                one_sentence_business=EvidenceItem(
                    fact="工业设备制造商", source_ids=["S001"], confidence=0.85
                ),
                products=[
                    EvidenceItem(
                        fact="智能测试设备", source_ids=["S001"], confidence=0.8
                    )
                ],
            )
        if schema is BusinessAnalysis:
            return BusinessAnalysis(
                current_stage_summary=EvidenceItem(
                    fact="处于市场扩张阶段", source_ids=["S001"], confidence=0.75
                )
            )
        if schema is CompetitorSearchPlan:
            return CompetitorSearchPlan(keywords=["工业设备 厂商"])
        if schema is CompetitorSelection:
            return CompetitorSelection(
                competitors=[
                    CompetitorQualification(
                        name="竞品甲科技有限公司",
                        reason="公开资料显示产品与客户重合",
                        confidence=0.8,
                        source_ids=["S001"],
                    )
                ]
            )
        if schema is CompetitiveAnalysis:
            return CompetitiveAnalysis(
                comparison_rows=[
                    ComparisonRow(
                        dimension="产品",
                        target="智能测试设备",
                        competitors={"竞品甲科技有限公司": "同类测试设备"},
                        source_ids=["S001"],
                    )
                ]
            )
        if schema is SalesScript:
            return SalesScript(
                opening_30s="张总您好，想和您交流一下业务增长。",
                discovery_questions=["目前重点拓展哪些客户？"],
            )
        raise AssertionError(f"未配置的模型响应：{schema!r}")


@pytest.fixture(autouse=True)
def _reset_fake_instances():
    FakeTavily.instances.clear()
    FakeDeepSeek.instances.clear()


def _settings(output_root: Path) -> AppSettings:
    return AppSettings(
        tavily_api_key="fake-tavily-key",
        deepseek_api_key="fake-deepseek-key",
        output_dir=str(output_root),
    )


def _recording_callbacks() -> tuple[
    ResearchCallbacks,
    list[tuple[str, str]],
    list[tuple[str, str]],
    list[tuple[str, str, str]],
    list[str],
    list[str],
]:
    started: list[tuple[str, str]] = []
    completed: list[tuple[str, str]] = []
    stage_events: list[tuple[str, str, str]] = []
    logs: list[str] = []
    errors: list[str] = []

    def on_started(key: str, label: str) -> None:
        started.append((key, label))
        stage_events.append(("started", key, label))

    def on_completed(key: str, label: str) -> None:
        completed.append((key, label))
        stage_events.append(("completed", key, label))

    callbacks = ResearchCallbacks(
        on_step_started=on_started,
        on_step_completed=on_completed,
        on_log=logs.append,
        on_error=errors.append,
    )
    return callbacks, started, completed, stage_events, logs, errors


def _patch_external_clients(monkeypatch: pytest.MonkeyPatch, tavily: type[Any]) -> None:
    monkeypatch.setattr(research_module, "TavilyService", tavily)
    monkeypatch.setattr(research_module, "DeepSeekService", FakeDeepSeek)


def test_main_graph_compiles_with_exact_nodes_and_linear_topology():
    compiled = compile_research_graph()
    drawable = compiled.get_graph()

    expected_node_ids = {START, *MAIN_GRAPH_NODES, END}
    expected_edges = {
        (START, MAIN_GRAPH_NODES[0]),
        *zip(MAIN_GRAPH_NODES, MAIN_GRAPH_NODES[1:]),
        (MAIN_GRAPH_NODES[-1], END),
    }

    assert compiled.name == "sales_research_workflow"
    assert MAIN_GRAPH_NODES == (
        "identity",
        "business_research",
        "recent_activity",
        "competitor_discovery",
        "competitor_research",
        "competitive_analysis",
        "playbook_match",
        "sales_script",
        "report",
    )
    assert set(drawable.nodes) == expected_node_ids
    assert {(edge.source, edge.target) for edge in drawable.edges} == expected_edges
    assert all(not edge.conditional for edge in drawable.edges)


def test_facade_runs_all_nine_stages_with_mocked_network_and_keeps_v1_outputs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    _patch_external_clients(monkeypatch, FakeTavily)
    output_root = tmp_path / "outputs"
    checkpoint_path = tmp_path / "checkpoints" / "workflow.sqlite"
    callbacks, started, completed, stage_events, logs, errors = (
        _recording_callbacks()
    )
    service = research_module.ResearchService(
        _settings(output_root),
        callbacks=callbacks,
        checkpoint_path=checkpoint_path,
    )

    outcome = service.research_company("测试设备有限公司", "张总")

    expected_stages = list(STEPS)
    assert started == expected_stages
    assert completed == expected_stages
    assert stage_events == [
        event
        for key, label in expected_stages
        for event in (("started", key, label), ("completed", key, label))
    ]
    assert [message for message in logs if message.startswith("开始：")] == [
        f"开始：{label}" for _, label in expected_stages
    ]
    assert sum(message.startswith("搜索：") for message in logs) == 17
    assert any(message.startswith("报告已生成：") for message in logs)
    assert errors == []

    assert isinstance(outcome, ResearchOutcome)
    assert outcome.company_name == "测试设备有限公司"
    assert outcome.contact_name == "张总"
    assert set(outcome.model_dump()) == {
        "company_name",
        "contact_name",
        "report_path",
        "report_json_path",
        "debug_dir",
    }
    report_path = Path(outcome.report_path)
    report_json_path = Path(outcome.report_json_path)
    debug_dir = Path(outcome.debug_dir)
    assert report_path.exists()
    assert report_path.suffix == ".html"
    assert report_json_path.exists()
    assert debug_dir.is_dir()
    assert checkpoint_path.exists()
    assert service.last_thread_id

    report_payload = json.loads(report_json_path.read_text(encoding="utf-8"))
    assert report_payload["company_name"] == "测试设备有限公司"
    assert report_payload["contact_name"] == "张总"
    assert len(report_payload["sources"]) == 17
    assert report_payload["competitors"][0]["qualification"]["name"] == (
        "竞品甲科技有限公司"
    )
    assert "测试设备有限公司" in report_path.read_text(encoding="utf-8")
    assert "https://example.com/source-1" in report_path.read_text(encoding="utf-8")

    debug_files = {path.name for path in debug_dir.glob("*.json")}
    assert {
        "raw_search_results.json",
        "clean_sources.json",
        "company_facts.json",
        "analysis.json",
        "competitor_candidates.json",
        "competitor_facts.json",
        "competitive_analysis.json",
        "sales_script.json",
        "report.json",
    } <= debug_files

    assert isinstance(service.competitors, CompetitorService)
    assert isinstance(service.playbooks, PlaybookService)
    assert isinstance(service.reports, ReportService)
    fake_tavily = FakeTavily.instances[0]
    fake_deepseek = FakeDeepSeek.instances[0]
    assert fake_tavily.settings is service.settings
    assert fake_deepseek.settings is service.settings
    assert len(fake_tavily.search_calls) == 17
    assert len(fake_tavily.extract_calls) == 4
    assert fake_deepseek.calls == [
        CompanyFacts,
        BusinessAnalysis,
        CompetitorSearchPlan,
        CompetitorSelection,
        CompanyFacts,
        BusinessAnalysis,
        CompetitiveAnalysis,
        SalesScript,
    ]


def test_non_default_scope_runs_facade_to_report_with_strict_region_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    class ScopedFakeDeepSeek(FakeDeepSeek):
        def complete_json(self, system: str, user: str, schema: type[Any]) -> Any:
            if schema is CompetitorSelection:
                self.calls.append(schema)
                return CompetitorSelection(
                    competitors=[
                        CompetitorQualification(
                            name="深圳竞品科技有限公司",
                            reason="产品与客户群重叠",
                            confidence=0.86,
                            source_ids=["S011"],
                            requested_scope="广东省 · 深圳市",
                            matched_region="深圳市",
                            scope_match_type="customer_case",
                            scope_match_reason="公开案例显示其服务深圳本地客户",
                            scope_source_ids=["S011"],
                        )
                    ]
                )
            return super().complete_json(system, user, schema)

    monkeypatch.setattr(research_module, "TavilyService", FakeTavily)
    monkeypatch.setattr(research_module, "DeepSeekService", ScopedFakeDeepSeek)
    scope = CompetitorScopeConfig(
        mode="province_city",
        province="广东省",
        city="深圳市",
        expand_if_insufficient=False,
    )
    service = research_module.ResearchService(
        _settings(tmp_path / "outputs"),
        checkpoint_path=tmp_path / "checkpoints" / "scoped.sqlite",
    )

    outcome = service.research_company(
        "测试设备有限公司",
        "张总",
        scope_config=scope,
    )

    report_payload = json.loads(
        Path(outcome.report_json_path).read_text(encoding="utf-8")
    )
    qualification = report_payload["competitors"][0]["qualification"]
    assert report_payload["competitor_scope"] == scope.model_dump(mode="json")
    assert report_payload["requested_scope"] == "广东省 · 深圳市"
    assert report_payload["effective_scope"] == "广东省 · 深圳市"
    assert report_payload["scope_expansion_path"] == ["广东省 · 深圳市"]
    assert report_payload["scope_expanded"] is False
    assert qualification["name"] == "深圳竞品科技有限公司"
    assert qualification["matched_region"] == "深圳市"
    assert qualification["scope_source_ids"] == ["S011"]
    html = Path(outcome.report_path).read_text(encoding="utf-8")
    assert "匹配地区：" in html
    assert "深圳市" in html
    assert "https://example.com/source-11" in html


def test_cancellation_before_graph_start_propagates_without_callbacks_or_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    _patch_external_clients(monkeypatch, FakeTavily)
    output_root = tmp_path / "outputs"
    cancel_event = threading.Event()
    cancel_event.set()
    callbacks, started, completed, stage_events, logs, errors = (
        _recording_callbacks()
    )
    service = research_module.ResearchService(
        _settings(output_root),
        callbacks=callbacks,
        cancel_event=cancel_event,
        checkpoint_path=tmp_path / "checkpoints" / "cancel-before.sqlite",
    )

    with pytest.raises(ResearchCancelled, match="任务已由用户取消"):
        service.research_company("测试设备有限公司", "张总")

    assert started == []
    assert completed == []
    assert stage_events == []
    assert logs == []
    assert errors == []
    assert FakeTavily.instances[0].search_calls == []
    assert FakeDeepSeek.instances[0].calls == []
    assert not list(output_root.rglob("*.html"))


def test_cancellation_immediately_after_network_return_stops_following_stages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    cancel_event = threading.Event()

    class CancelAfterFirstSearch(FakeTavily):
        def search(
            self, query: str, max_results: int = 5
        ) -> list[dict[str, Any]]:
            results = super().search(query, max_results=max_results)
            cancel_event.set()
            return results

    _patch_external_clients(monkeypatch, CancelAfterFirstSearch)
    output_root = tmp_path / "outputs"
    callbacks, started, completed, stage_events, logs, errors = (
        _recording_callbacks()
    )
    service = research_module.ResearchService(
        _settings(output_root),
        callbacks=callbacks,
        cancel_event=cancel_event,
        checkpoint_path=tmp_path / "checkpoints" / "cancel-after-network.sqlite",
    )

    with pytest.raises(ResearchCancelled, match="任务已由用户取消"):
        service.research_company("测试设备有限公司", "张总")

    first_stage = STEPS[0]
    assert started == [first_stage]
    assert completed == []
    assert stage_events == [("started", *first_stage)]
    assert [message for message in logs if message.startswith("开始：")] == [
        f"开始：{first_stage[1]}"
    ]
    assert sum(message.startswith("搜索：") for message in logs) == 1
    assert errors == []
    assert len(FakeTavily.instances[0].search_calls) == 1
    assert FakeDeepSeek.instances[0].calls == []
    assert not list(output_root.rglob("*.html"))


def test_malformed_search_result_is_logged_and_remaining_queries_continue(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    class MalformedFirstResult(FakeTavily):
        def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
            if not self.search_calls:
                self.search_calls.append((query, max_results))
                return [{"title": "bad", "url": "https://[bad", "query": query}]
            return super().search(query, max_results=max_results)

    _patch_external_clients(monkeypatch, MalformedFirstResult)
    callbacks, _started, _completed, _events, logs, errors = (
        _recording_callbacks()
    )
    service = research_module.ResearchService(
        _settings(tmp_path / "outputs"),
        callbacks=callbacks,
        checkpoint_path=tmp_path / "checkpoints" / "malformed.sqlite",
    )

    outcome = service.research_company("测试设备有限公司", "张总")

    assert Path(outcome.report_path).exists()
    assert any(
        message.startswith("该查询失败，继续执行其余查询：") for message in logs
    )
    assert len(MalformedFirstResult.instances[0].search_calls) == 17
    assert errors == []


def test_cancellation_during_report_render_does_not_complete_or_return_success(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    _patch_external_clients(monkeypatch, FakeTavily)
    output_root = tmp_path / "outputs"
    cancel_event = threading.Event()
    callbacks, started, completed, _stage_events, _logs, errors = (
        _recording_callbacks()
    )
    service = research_module.ResearchService(
        _settings(output_root),
        callbacks=callbacks,
        cancel_event=cancel_event,
        checkpoint_path=tmp_path / "checkpoints" / "cancel-report.sqlite",
    )
    original_render = service.reports.render

    def render_then_cancel(report, destination):
        result = original_render(report, destination)
        cancel_event.set()
        return result

    monkeypatch.setattr(service.reports, "render", render_then_cancel)

    with pytest.raises(ResearchCancelled, match="任务已由用户取消"):
        service.research_company("测试设备有限公司", "张总")

    assert started == list(STEPS)
    assert completed == list(STEPS[:-1])
    assert errors == []
