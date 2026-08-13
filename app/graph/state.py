from __future__ import annotations

from datetime import datetime
from typing import TypeAlias, TypedDict


JsonScalar: TypeAlias = str | int | float | bool | None
JsonValue: TypeAlias = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject: TypeAlias = dict[str, JsonValue]


class ResearchState(TypedDict, total=False):
    """Checkpoint-safe business data passed between research graph nodes."""

    company_name: str
    contact_name: str
    current_year: int

    sources: list[JsonObject]
    raw_search_results: list[JsonObject]

    company_facts: JsonObject
    business_analysis: JsonObject

    competitor_search_plan: JsonObject
    competitor_scope: JsonObject
    requested_scope: str
    effective_scope: str
    scope_expansion_path: list[str]
    scope_expanded: bool
    competitor_discovery_rounds: list[JsonObject]
    competitor_candidate_sources: list[JsonObject]
    competitor_candidate_source_ids: list[str]
    competitor_selection: JsonObject
    competitors: list[JsonObject]
    competitor_profiles: list[JsonObject]
    competitive_analysis: JsonObject

    matched_playbook: JsonObject
    sales_script: JsonObject

    report_data: JsonObject
    report_path: str
    report_json_path: str

    current_step: str
    errors: list[str]


def initial_research_state(
    company_name: str,
    contact_name: str = "",
    competitor_scope: JsonObject | None = None,
) -> ResearchState:
    """Build a fresh, fully serializable state for one research task."""

    current_year = datetime.now().year
    from app.models.schemas import CompetitorScopeConfig
    from app.services.competitor_scope_service import scope_display_label

    scope = CompetitorScopeConfig.model_validate(competitor_scope or {})
    requested_scope = scope_display_label(scope)
    return ResearchState(
        company_name=company_name.strip(),
        contact_name=contact_name.strip(),
        current_year=current_year,
        sources=[],
        raw_search_results=[],
        competitor_candidate_sources=[],
        competitor_candidate_source_ids=[],
        competitor_scope=scope.model_dump(mode="json"),
        requested_scope=requested_scope,
        effective_scope=requested_scope,
        scope_expansion_path=[],
        scope_expanded=False,
        competitor_discovery_rounds=[],
        competitors=[],
        competitor_profiles=[],
        current_step="",
        errors=[],
    )


__all__ = [
    "JsonObject",
    "JsonScalar",
    "JsonValue",
    "ResearchState",
    "initial_research_state",
]
