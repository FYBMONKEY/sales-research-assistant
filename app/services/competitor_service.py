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
MAX_ENGLISH_KEYWORDS = 2
MAX_DISCOVERY_QUERIES = 10
LOCAL_SCOPE_LEVELS = {"city", "province", "custom"}
UNKNOWN_REGION_VALUES = {"", "未知", "unknown", "none", "null"}
ALL_PROVINCE_CITIES = "全省"


def _canonical_region_helpers():
    try:
        from app.data.china_regions import (
            canonical_city_name,
            canonical_province_name,
        )
    except Exception:
        return None, None
    return canonical_province_name, canonical_city_name


def _region_key(value: Any) -> str:
    """Normalize a user/model region label for conservative text comparison."""

    return "".join(char for char in str(value or "").casefold() if char.isalnum())


def _region_keys(value: Any) -> set[str]:
    key = _region_key(value)
    keys = {key} if key else set()
    for suffix in ("特别行政区", "自治区", "自治州", "地区", "区域", "省", "市"):
        suffix_key = _region_key(suffix)
        if key.endswith(suffix_key) and len(key) - len(suffix_key) >= 2:
            keys.add(key[: -len(suffix_key)])
            break
    return keys


def _matches_requested_region(
    matched_region: str,
    scope_context: dict[str, Any],
) -> bool:
    """Reject local-scope claims that do not name the requested geography.

    Source IDs prove that the cited page exists in the current search tier; this
    additional check prevents a model response about a different city/region
    from being accepted merely because it cited a valid page.
    """

    level = str(scope_context.get("level") or "china")
    regions = [str(region).strip() for region in scope_context.get("regions") or []]
    regions = [region for region in regions if region]
    if not regions:
        return False

    if level == "city":
        province = str(scope_context.get("province") or "").strip()
        requested_city = str(scope_context.get("city") or regions[0]).strip()
        _canonical_province, canonical_city_name = _canonical_region_helpers()
        if province and canonical_city_name is not None:
            canonical_match = canonical_city_name(province, matched_region)
            if canonical_match == requested_city:
                return True
        return _region_key(matched_region) == _region_key(requested_city)

    if level == "province":
        requested_province = str(scope_context.get("province") or regions[0]).strip()
        canonical_province_name, canonical_city_name = _canonical_region_helpers()
        canonical_requested = (
            canonical_province_name(requested_province)
            if canonical_province_name is not None
            else None
        )
        if canonical_requested and canonical_city_name is not None:
            if canonical_province_name(matched_region) == canonical_requested:
                return True
            canonical_city = canonical_city_name(canonical_requested, matched_region)
            if canonical_city not in {None, ALL_PROVINCE_CITIES}:
                return True
        return _region_key(matched_region) == _region_key(requested_province)

    if level == "custom":
        evidence_text = _region_key(matched_region)
        return any(
            region_key and region_key in evidence_text
            for region in regions
            for region_key in _region_keys(region)
        )

    return True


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

        queries: list[str]
        if level == "global":
            # Reserve room for deterministic Chinese and English fallbacks.
            # Model output can improve recall, but may never crowd out the
            # bounded international queries that make global mode reliable.
            queries = list(plan.keywords[:3])
            queries.extend([f'"{company_name}" 竞争对手', f'"{company_name}" 同行业'])
            queries.extend(plan.english_keywords[:2])
            queries.extend([
                f'"{company_name}" competitors',
                f'"{company_name}" market competitors',
                f'"{company_name}" customers case study',
            ])
        elif level == "china":
            queries = list(plan.keywords)
            queries.extend([f'"{company_name}" 同行业', f'"{company_name}" 竞争对手'])
        elif level == "custom" and regions:
            # Every configured custom region gets a deterministic query. The
            # planned industry terms are distributed across those queries so
            # even a full 10-region request remains business-specific.
            clean_regions = [
                str(region).strip() for region in regions if str(region).strip()
            ]
            queries = []
            for index, region in enumerate(clean_regions):
                planned = (
                    plan.keywords[index % len(plan.keywords)]
                    if plan.keywords
                    else ""
                )
                query = f'"{company_name}" {region} 竞争对手'
                if planned:
                    query = f"{query} {planned}"
                queries.append(query)
            unused_planned = plan.keywords[
                min(len(clean_regions), len(plan.keywords)) :
            ]
            queries.extend(
                unused_planned[: max(0, MAX_DISCOVERY_QUERIES - len(queries))]
            )
        elif regions:
            region = str(regions[0]).strip()
            queries = list(plan.keywords[:3])
            queries.extend(
                [
                    f'"{company_name}" {region} 竞争对手',
                    f'"{company_name}" {region} 同行业',
                ]
            )
        else:
            queries = list(plan.keywords)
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
        scope_context = scope_context or {}
        level = str(scope_context.get("level") or "china")
        valid_source_ids = {source.source_id for source in candidate_sources}
        seen = {name.strip().lower() for name in (excluded_competitors or [])}
        filtered: list[Any] = []
        for competitor in selection.competitors:
            key = competitor.name.strip().lower()
            if not key or key in seen:
                continue
            if key in company_name.lower() or company_name.lower() in key:
                continue
            competitor.source_ids = [
                source_id
                for source_id in competitor.source_ids
                if source_id in valid_source_ids
            ]
            competitor.scope_source_ids = [
                source_id
                for source_id in competitor.scope_source_ids
                if source_id in valid_source_ids
            ]
            if level in LOCAL_SCOPE_LEVELS:
                matched_region = competitor.matched_region.strip().casefold()
                if (
                    competitor.scope_match_type == "unknown"
                    or matched_region in UNKNOWN_REGION_VALUES
                    or not competitor.scope_source_ids
                    or not _matches_requested_region(
                        competitor.matched_region,
                        scope_context,
                    )
                ):
                    continue
            elif not competitor.scope_source_ids:
                # Never expose an unresolvable location claim in the report.
                competitor.matched_region = "未知"
                competitor.scope_match_type = "unknown"
                competitor.scope_match_reason = "暂未发现明确的地区匹配证据"
            seen.add(key)
            filtered.append(competitor)
        selection.competitors = filtered[: max(0, min(limit, 3))]
        return selection


__all__ = [
    "CompetitorService",
    "MAX_DISCOVERY_KEYWORDS",
    "MAX_DISCOVERY_QUERIES",
    "MAX_ENGLISH_KEYWORDS",
    "LOCAL_SCOPE_LEVELS",
    "UNKNOWN_REGION_VALUES",
]
