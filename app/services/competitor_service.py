from __future__ import annotations

from app.models.schemas import (
    CompanyFacts,
    CompetitorSearchPlan,
    CompetitorSelection,
    Source,
)
from app.prompts.research_prompts import (
    COMPETITOR_SYSTEM,
    competitor_keywords_prompt,
    competitor_selection_prompt,
)
from app.services.deepseek_service import DeepSeekService


class CompetitorService:
    def __init__(self, deepseek: DeepSeekService):
        self.deepseek = deepseek

    def build_search_plan(self, company_name: str, facts: CompanyFacts) -> CompetitorSearchPlan:
        plan = self.deepseek.complete_json(
            COMPETITOR_SYSTEM,
            competitor_keywords_prompt(company_name, facts.model_dump(mode="json")),
            CompetitorSearchPlan,
        )
        plan.keywords = [keyword.strip() for keyword in plan.keywords if keyword.strip()][:5]
        return plan

    def select(
        self, company_name: str, facts: CompanyFacts, candidate_sources: list[Source]
    ) -> CompetitorSelection:
        selection = self.deepseek.complete_json(
            COMPETITOR_SYSTEM,
            competitor_selection_prompt(
                company_name,
                facts.model_dump(mode="json"),
                [source.model_dump(mode="json") for source in candidate_sources],
            ),
            CompetitorSelection,
        )
        seen: set[str] = set()
        filtered = []
        for competitor in selection.competitors:
            key = competitor.name.strip().lower()
            if not key or key in seen or key in company_name.lower() or company_name.lower() in key:
                continue
            seen.add(key)
            filtered.append(competitor)
        selection.competitors = filtered[:3]
        return selection

