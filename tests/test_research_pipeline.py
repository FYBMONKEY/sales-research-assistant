from __future__ import annotations

from app.config import AppSettings
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitiveAnalysis,
    CompetitorSearchPlan,
    CompetitorSelection,
    EvidenceItem,
    SalesScript,
)
from app.services import research_service as module


class FakeTavily:
    def __init__(self, _settings):
        self.counter = 0

    def search(self, query, max_results=5):
        self.counter += 1
        return [{
            "title": f"来源 {self.counter}",
            "url": f"https://example.com/{self.counter}",
            "content": f"{query} 的公开资料",
            "score": 0.9,
            "query": query,
        }]

    def extract(self, urls):
        return {url: f"{url} 的完整正文" for url in urls}


class FakeDeepSeek:
    def __init__(self, _settings):
        pass

    def complete_json(self, _system, _user, schema):
        if schema is CompanyFacts:
            return CompanyFacts(
                company_name="临时公司",
                industry=EvidenceItem(fact="制造业", source_ids=["S001"], confidence=0.9),
                one_sentence_business=EvidenceItem(fact="工业设备制造商", source_ids=["S001"], confidence=0.8),
            )
        if schema is BusinessAnalysis:
            return BusinessAnalysis(
                current_stage_summary=EvidenceItem(fact="处于市场拓展阶段", source_ids=["S001"], confidence=0.7)
            )
        if schema is CompetitorSearchPlan:
            return CompetitorSearchPlan(keywords=["工业设备 厂商"])
        if schema is CompetitorSelection:
            return CompetitorSelection(competitors=[])
        if schema is CompetitiveAnalysis:
            return CompetitiveAnalysis()
        if schema is SalesScript:
            return SalesScript(opening_30s="您好，想和您交流一下业务拓展。")
        raise AssertionError(schema)


def test_full_pipeline_with_mocked_external_apis(monkeypatch, tmp_path):
    monkeypatch.setattr(module, "TavilyService", FakeTavily)
    monkeypatch.setattr(module, "DeepSeekService", FakeDeepSeek)
    settings = AppSettings(
        tavily_api_key="test",
        deepseek_api_key="test",
        output_dir=str(tmp_path),
    )
    outcome = module.ResearchService(
        settings,
        checkpoint_path=tmp_path / "langgraph_checkpoints.sqlite",
    ).research_company("测试设备有限公司", "张总")
    assert outcome.company_name == "测试设备有限公司"
    assert (tmp_path / "测试设备有限公司_张总.html").exists()
    assert (tmp_path / "测试设备有限公司_张总.json").exists()
    debug_files = {path.name for path in (tmp_path / "_debug").rglob("*.json")}
    assert {"company_facts.json", "analysis.json", "sales_script.json", "report.json"} <= debug_files
