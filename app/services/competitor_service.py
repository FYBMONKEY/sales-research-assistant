from __future__ import annotations

from typing import Any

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

MAX_DISCOVERY_KEYWORDS = 5
MAX_ENGLISH_KEYWORDS = 3
MAX_DISCOVERY_QUERIES = 10


class CompetitorService:
    def __init__(self, deepseek: DeepSeekService):
        self.deepseek = deepseek

    def build_search_plan(
        self,
        company_name: str,
        facts: CompanyFacts,
        scope_context: dict[str, Any] | None = None,
    ) -> CompetitorSearchPlan:
        plan = self.deepseek.complete_json(
            COMPETITOR_SYSTEM,
            competitor_keywords_prompt(
                company_name,
                facts.model_dump(mode="json"),
                scope_context,
            ),
            CompetitorSearchPlan,
        )
        plan.keywords = [
            keyword.strip() for keyword in plan.keywords if keyword.strip()
        ][:MAX_DISCOVERY_KEYWORDS]
        plan.english_keywords = [
            keyword.strip() for keyword in plan.english_keywords if keyword.strip()
        ][:MAX_ENGLISH_KEYWORDS]
        return plan

    def build_discovery_queries(
        self,
        company_name: str,
        plan: CompetitorSearchPlan,
        scope_context: dict[str, Any] | None = None,
    ) -> list[str]:
        """Derive bounded, deduplicated Tavily queries for one discovery tier.

        The region never leaks into non-competitor stages; it only changes how
        competitor discovery queries are phrased. Global mode adds a controlled
        set of English queries instead of mechanically appending a region word.
        """

        scope_context = scope_context or {}
        level = scope_context.get("level", "china")
        regions = list(scope_context.get("regions") or [])

        queries = list(plan.keywords)
        if level == "global":
            queries.extend([f'"{company_name}" 竞争对手', f'"{company_name}" 同行业'])
            queries.extend(plan.english_keywords)
            queries.extend(
                [
                    f'"{company_name}" competitors',
                    f'"{company_name}" market competitors',
                    f'"{company_name}" customers case study',
                ]
            )
        elif level == "china":
            queries.extend([f'"{company_name}" 同行业', f'"{company_name}" 竞争对手'])
        elif regions:
            region = str(regions[0]).strip()
            queries.extend(
                [
                    f'"{company_name}" {region} 竞争对手',
                    f'"{company_name}" {region} 同行业',
                ]
            )
        else:
            queries.extend([f'"{company_name}" 同行业', f'"{company_name}" 竞争对手'])

        seen: set[str] = set()
        deduped: list[str] = []
        for query in queries:
            query = str(query).strip()
            key = query.casefold()
            if query and key not in seen:
                seen.add(key)
                deduped.append(query)
        return deduped[:MAX_DISCOVERY_QUERIES]

    def select(
        self,
        company_name: str,
        facts: CompanyFacts,
        candidate_sources: list[Source],
        scope_context: dict[str, Any] | None = None,
        excluded_competitors: list[str] | None = None,
        limit: int = 3,
    ) -> CompetitorSelection:
        selection = self.deepseek.complete_json(
            COMPETITOR_SYSTEM,
            competitor_selection_prompt(
                company_name,
                facts.model_dump(mode="json"),
                [source.model_dump(mode="json") for source in candidate_sources],
                scope_context=scope_context,
                excluded_competitors=excluded_competitors,
                limit=limit,
            ),
            CompetitorSelection,
        )
        seen = {name.strip().lower() for name in (excluded_competitors or [])}
        filtered: list[Any] = []
        for competitor in selection.competitors:
            key = competitor.name.strip().lower()
            if not key or key in seen:
                continue
            if key in company_name.lower() or company_name.lower() in key:
                continue
            seen.add(key)
            filtered.append(competitor)
        selection.competitors = filtered[: max(0, min(limit, 3))]
        return selection


__all__ = [
    "CompetitorService",
    "MAX_DISCOVERY_KEYWORDS",
    "MAX_DISCOVERY_QUERIES",
    "MAX_ENGLISH_KEYWORDS",
]
