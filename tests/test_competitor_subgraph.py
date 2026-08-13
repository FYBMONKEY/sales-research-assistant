from __future__ import annotations

import json
import re
import threading
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest

from app.graph.competitor_subgraph import compile_competitor_subgraph
from app.graph.runtime import ResearchCallbacks, ResearchRuntime
from app.graph.runtime import ResearchCancelled
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitorProfile,
    EvidenceItem,
    Source,
)
from app.services.source_service import SourceRepository


class _CallbackProbe:
    def __init__(self) -> None:
        self.started: list[str] = []
        self.completed: list[str] = []
        self.logs: list[str] = []

    def callbacks(self) -> ResearchCallbacks:
        return ResearchCallbacks(
            on_step_started=lambda key, _label: self.started.append(key),
            on_step_completed=lambda key, _label: self.completed.append(key),
            on_log=self.logs.append,
        )


class _FakeTavily:
    def __init__(self, events: list[tuple[str, str]]) -> None:
        self.events = events
        self.search_counts: defaultdict[str, int] = defaultdict(int)
        self.url_owners: dict[str, str] = {}
        self.extract_calls: list[list[str]] = []

    @staticmethod
    def _company_from_query(query: str) -> str:
        match = re.search(r'"([^"]+)"', query)
        assert match is not None, f"unexpected competitor query: {query}"
        return match.group(1)

    def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        assert max_results == 5
        company_name = self._company_from_query(query)
        self.search_counts[company_name] += 1
        call_number = self.search_counts[company_name]
        self.events.append(("search", company_name))
        url = f"https://research.example/{quote(company_name)}/{call_number}"
        self.url_owners[url] = company_name
        return [
            {
                "title": f"{company_name} source {call_number}",
                "url": url,
                "content": f"search snippet for {company_name} #{call_number}",
                "score": 0.9,
                "query": query,
            }
        ]

    def extract(self, urls: list[str]) -> dict[str, str]:
        self.extract_calls.append(list(urls))
        owners = {self.url_owners[url] for url in urls}
        assert len(owners) == 1, "one competitor must finish extraction before the next starts"
        company_name = owners.pop()
        self.events.append(("extract", company_name))
        return {
            url: f"full extracted text for {self.url_owners[url]}"
            for url in urls
        }


class _FakeDeepSeek:
    def __init__(
        self,
        events: list[tuple[str, str]],
        failures: dict[str, str] | None = None,
    ) -> None:
        self.events = events
        self.failures = failures or {}
        self.fact_prompts: dict[str, str] = {}

    @staticmethod
    def _facts_company(user_prompt: str) -> str:
        match = re.search(r"目标企业：([^\r\n]+)", user_prompt)
        assert match is not None
        return match.group(1).strip()

    @staticmethod
    def _analysis_company(user_prompt: str) -> str:
        match = re.search(r'"company_name"\s*:\s*"([^"]+)"', user_prompt)
        assert match is not None
        return match.group(1)

    def complete_json(
        self,
        _system_prompt: str,
        user_prompt: str,
        schema: type[CompanyFacts] | type[BusinessAnalysis],
    ) -> CompanyFacts | BusinessAnalysis:
        if schema is CompanyFacts:
            company_name = self._facts_company(user_prompt)
            self.fact_prompts[company_name] = user_prompt
            self.events.append(("facts", company_name))
            if self.failures.get(company_name) == "facts":
                raise RuntimeError(f"facts failure sentinel for {company_name}")
            return CompanyFacts(
                # The node must normalize this back to the selected competitor name.
                company_name=f"model-returned-{company_name}",
                industry=EvidenceItem(
                    fact=f"industry for {company_name}",
                    source_ids=["S001"],
                    confidence=0.8,
                ),
            )
        if schema is BusinessAnalysis:
            company_name = self._analysis_company(user_prompt)
            self.events.append(("analysis", company_name))
            if self.failures.get(company_name) == "analysis":
                raise RuntimeError(f"analysis failure sentinel for {company_name}")
            return BusinessAnalysis(
                current_stage_summary=EvidenceItem(
                    fact=f"analysis for {company_name}",
                    source_ids=["S001"],
                    confidence=0.7,
                )
            )
        raise AssertionError(f"unexpected schema: {schema}")


def _runtime(
    tmp_path: Path,
    *,
    failures: dict[str, str] | None = None,
) -> tuple[
    ResearchRuntime,
    _CallbackProbe,
    _FakeTavily,
    _FakeDeepSeek,
    list[tuple[str, str]],
]:
    events: list[tuple[str, str]] = []
    probe = _CallbackProbe()
    tavily = _FakeTavily(events)
    deepseek = _FakeDeepSeek(events, failures)
    debug_dir = tmp_path / "debug"
    output_root = tmp_path / "output"
    debug_dir.mkdir(parents=True)
    output_root.mkdir(parents=True)
    runtime = ResearchRuntime(
        tavily=tavily,  # type: ignore[arg-type]
        deepseek=deepseek,  # type: ignore[arg-type]
        competitors=object(),  # type: ignore[arg-type]
        playbooks=object(),  # type: ignore[arg-type]
        reports=object(),  # type: ignore[arg-type]
        sources=SourceRepository(),
        callbacks=probe.callbacks(),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )
    return runtime, probe, tavily, deepseek, events


def _state(
    names: list[str],
    *,
    sources: list[dict[str, Any]] | None = None,
    candidate_source_ids: list[str] | None = None,
) -> dict[str, Any]:
    qualifications = [
        {
            "name": name,
            "reason": f"public evidence for {name}",
            "confidence": 0.9,
            "source_ids": list(candidate_source_ids or []),
        }
        for name in names
    ]
    return {
        "company_name": "Target Company",
        "contact_name": "Owner",
        "current_year": 2026,
        "sources": list(sources or []),
        "raw_search_results": [],
        "competitor_candidate_source_ids": list(candidate_source_ids or []),
        "competitor_candidate_sources": list(sources or []),
        "competitor_selection": {"competitors": qualifications},
        "competitors": qualifications,
        "competitor_profiles": [],
        "errors": [],
    }


@pytest.mark.parametrize("names", [[], ["Alpha"]])
def test_subgraph_compiles_and_handles_zero_or_one_competitor(
    tmp_path: Path,
    names: list[str],
) -> None:
    runtime, probe, tavily, _deepseek, _events = _runtime(
        tmp_path / f"case-{len(names)}"
    )

    graph = compile_competitor_subgraph()
    result = graph.invoke(_state(names), context=runtime)

    assert [item["qualification"]["name"] for item in result["competitor_profiles"]] == names
    assert len(result["raw_search_results"]) == 4 * len(names)
    assert len(result["sources"]) == 4 * len(names)
    assert sum(tavily.search_counts.values()) == 4 * len(names)
    assert result["current_step"] == "competitor_research"
    assert probe.started == ["competitor_research"]
    assert probe.completed == ["competitor_research"]


def test_two_competitors_are_researched_strictly_serially(
    tmp_path: Path,
) -> None:
    runtime, probe, _tavily, _deepseek, events = _runtime(tmp_path)

    result = compile_competitor_subgraph().invoke(
        _state(["Alpha", "Beta"]),
        context=runtime,
    )

    expected_one_competitor = ["search", "search", "search", "search", "extract", "facts", "analysis"]
    assert [operation for operation, name in events if name == "Alpha"] == expected_one_competitor
    assert [operation for operation, name in events if name == "Beta"] == expected_one_competitor
    alpha_positions = [index for index, (_operation, name) in enumerate(events) if name == "Alpha"]
    beta_positions = [index for index, (_operation, name) in enumerate(events) if name == "Beta"]
    assert max(alpha_positions) < min(beta_positions)
    assert [item["qualification"]["name"] for item in result["competitor_profiles"]] == [
        "Alpha",
        "Beta",
    ]
    assert probe.started == ["competitor_research"]
    assert probe.completed == ["competitor_research"]


def test_cancellation_after_competitor_network_call_stops_remaining_competitors(
    tmp_path: Path,
) -> None:
    runtime, probe, tavily, deepseek, events = _runtime(tmp_path)
    original_complete_json = deepseek.complete_json

    def complete_then_cancel(system_prompt, user_prompt, schema):
        result = original_complete_json(system_prompt, user_prompt, schema)
        if schema is BusinessAnalysis:
            runtime.cancel_event.set()
        return result

    deepseek.complete_json = complete_then_cancel  # type: ignore[method-assign]

    with pytest.raises(ResearchCancelled, match="任务已由用户取消"):
        compile_competitor_subgraph().invoke(
            _state(["Alpha", "Beta"]),
            context=runtime,
        )

    assert tavily.search_counts["Alpha"] == 4
    assert tavily.search_counts["Beta"] == 0
    assert ("analysis", "Alpha") in events
    assert probe.started == ["competitor_research"]
    assert probe.completed == []


@pytest.mark.parametrize("failed_stage", ["facts", "analysis"])
def test_one_deepseek_failure_is_isolated_and_the_next_competitor_continues(
    tmp_path: Path,
    failed_stage: str,
) -> None:
    runtime, probe, _tavily, _deepseek, events = _runtime(
        tmp_path / failed_stage,
        failures={"Broken": failed_stage},
    )

    result = compile_competitor_subgraph().invoke(
        _state(["Alpha", "Broken", "Gamma"]),
        context=runtime,
    )

    assert [item["qualification"]["name"] for item in result["competitor_profiles"]] == [
        "Alpha",
        "Gamma",
    ]
    assert ("facts", "Gamma") in events
    assert ("analysis", "Gamma") in events
    if failed_stage == "facts":
        assert ("analysis", "Broken") not in events
    else:
        assert ("analysis", "Broken") in events
    assert max(index for index, event in enumerate(events) if event[1] == "Broken") < min(
        index for index, event in enumerate(events) if event[1] == "Gamma"
    )
    assert any("Broken" in message and "failure sentinel" in message for message in probe.logs)
    assert probe.started == ["competitor_research"]
    assert probe.completed == ["competitor_research"]


def test_one_competitor_search_failure_is_isolated_and_next_competitor_continues(
    tmp_path: Path,
) -> None:
    runtime, probe, tavily, _deepseek, events = _runtime(tmp_path)
    original_search = tavily.search

    def fail_broken_search(query: str, max_results: int = 5):
        company_name = tavily._company_from_query(query)
        if company_name == "Broken":
            tavily.search_counts[company_name] += 1
            events.append(("search", company_name))
            raise RuntimeError("search failure sentinel for Broken")
        return original_search(query, max_results=max_results)

    tavily.search = fail_broken_search  # type: ignore[method-assign]

    result = compile_competitor_subgraph().invoke(
        _state(["Alpha", "Broken", "Gamma"]),
        context=runtime,
    )

    assert [item["qualification"]["name"] for item in result["competitor_profiles"]] == [
        "Alpha",
        "Gamma",
    ]
    assert tavily.search_counts["Broken"] == 4
    assert tavily.search_counts["Gamma"] == 4
    assert any(
        "Broken" in message and "本阶段所有 Tavily 搜索均失败" in message
        for message in probe.logs
    )
    assert probe.completed == ["competitor_research"]


def test_sources_and_profiles_round_trip_through_the_subgraph(tmp_path: Path) -> None:
    candidate = Source(
        source_id="S001",
        title="Alpha public comparison",
        url="https://candidates.example/alpha",
        domain="candidates.example",
        source_type="news",
        query="Target Company competitors",
        content="Alpha overlaps with the target market",
        score=0.95,
        supports=["candidate qualification"],
    ).model_dump(mode="json")
    runtime, probe, tavily, deepseek, _events = _runtime(tmp_path)

    result = compile_competitor_subgraph().invoke(
        _state(["Alpha"], sources=[candidate], candidate_source_ids=["S001"]),
        context=runtime,
    )

    assert len(result["raw_search_results"]) == 4
    assert [item["source_id"] for item in result["sources"]] == [
        "S001",
        "S002",
        "S003",
        "S004",
        "S005",
    ]
    assert result["sources"][0] == candidate
    assert all(
        item["content"] == "full extracted text for Alpha"
        for item in result["sources"][1:]
    )
    assert len(tavily.extract_calls) == 1
    assert len(tavily.extract_calls[0]) == 4
    assert candidate["url"] in deepseek.fact_prompts["Alpha"]

    profile = CompetitorProfile.model_validate(result["competitor_profiles"][0])
    assert profile.qualification.name == "Alpha"
    assert profile.qualification.source_ids == ["S001"]
    assert profile.facts.company_name == "Alpha"
    assert profile.facts.industry.source_ids == ["S001"]
    assert profile.analysis.current_stage_summary.fact == "analysis for Alpha"
    assert [source.model_dump(mode="json") for source in runtime.sources.sources] == result["sources"]
    json.dumps(result, ensure_ascii=False)

    dumped_profiles = json.loads(
        (runtime.debug_dir / "competitor_facts.json").read_text(encoding="utf-8")
    )
    # V1's debug helper stringifies Pydantic objects nested in a top-level list;
    # the persisted graph state above remains structured JSON.  Keep accepting
    # that debug-file compatibility while also allowing a future JSON-safe dump.
    assert len(dumped_profiles) == 1
    if isinstance(dumped_profiles[0], dict):
        assert dumped_profiles[0] == result["competitor_profiles"][0]
    else:
        assert "Alpha" in dumped_profiles[0]
    assert probe.started == ["competitor_research"]
    assert probe.completed == ["competitor_research"]
