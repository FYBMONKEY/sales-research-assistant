from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.competitor_scope import CompetitorScopeConfig, CompetitorScopeTier


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Source(StrictModel):
    source_id: str
    title: str = "未命名来源"
    url: str
    domain: str = ""
    source_type: str = "其他"
    query: str = ""
    retrieved_at: datetime = Field(default_factory=datetime.now)
    content: str = ""
    score: float = 0.0
    supports: list[str] = Field(default_factory=list)


class EvidenceItem(StrictModel):
    fact: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    @field_validator("fact", mode="before")
    @classmethod
    def normalize_unknown(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        if text.lower() in {"", "unknown", "null", "none", "未知"}:
            return None
        return text


class CompanyFacts(StrictModel):
    company_name: str
    official_website: EvidenceItem = Field(default_factory=EvidenceItem)
    industry: EvidenceItem = Field(default_factory=EvidenceItem)
    sub_industry: EvidenceItem = Field(default_factory=EvidenceItem)
    one_sentence_business: EvidenceItem = Field(default_factory=EvidenceItem)
    main_business: list[EvidenceItem] = Field(default_factory=list)
    products: list[EvidenceItem] = Field(default_factory=list)
    solutions: list[EvidenceItem] = Field(default_factory=list)
    customer_types: list[EvidenceItem] = Field(default_factory=list)
    customer_industries: list[EvidenceItem] = Field(default_factory=list)
    markets: list[EvidenceItem] = Field(default_factory=list)
    regions: list[EvidenceItem] = Field(default_factory=list)
    business_model: list[EvidenceItem] = Field(default_factory=list)
    public_cases: list[EvidenceItem] = Field(default_factory=list)
    recent_actions: list[EvidenceItem] = Field(default_factory=list)
    recent_products: list[EvidenceItem] = Field(default_factory=list)
    recent_market_moves: list[EvidenceItem] = Field(default_factory=list)
    overseas_signals: list[EvidenceItem] = Field(default_factory=list)
    marketing_signals: list[EvidenceItem] = Field(default_factory=list)


class BusinessAnalysis(StrictModel):
    business_maturity: EvidenceItem = Field(default_factory=EvidenceItem)
    product_portfolio: EvidenceItem = Field(default_factory=EvidenceItem)
    customer_expansion: EvidenceItem = Field(default_factory=EvidenceItem)
    industry_coverage: EvidenceItem = Field(default_factory=EvidenceItem)
    regional_market: EvidenceItem = Field(default_factory=EvidenceItem)
    overseas_market: EvidenceItem = Field(default_factory=EvidenceItem)
    recent_growth: EvidenceItem = Field(default_factory=EvidenceItem)
    market_activity: EvidenceItem = Field(default_factory=EvidenceItem)
    current_stage_summary: EvidenceItem = Field(default_factory=EvidenceItem)
    reasoning_evidence: list[EvidenceItem] = Field(default_factory=list)
    confirmed_facts: list[EvidenceItem] = Field(default_factory=list)
    analyst_inferences: list[EvidenceItem] = Field(default_factory=list)
    insufficient_evidence: list[str] = Field(default_factory=list)


class CompetitorQualification(StrictModel):
    name: str
    reason: str
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    source_ids: list[str] = Field(default_factory=list)
    requested_scope: str = "全国（中国市场）"
    matched_region: str = "未知"
    scope_match_type: Literal[
        "market_coverage",
        "headquarters",
        "branch",
        "customer_case",
        "project",
        "channel",
        "unknown",
    ] = "unknown"
    scope_match_reason: str = "暂未发现明确的地区匹配证据"
    scope_source_ids: list[str] = Field(default_factory=list)
    from_expansion: bool = False


class CompetitorSearchPlan(StrictModel):
    keywords: list[str] = Field(default_factory=list)
    english_keywords: list[str] = Field(default_factory=list)


class CompetitorSelection(StrictModel):
    competitors: list[CompetitorQualification] = Field(default_factory=list)


class CompetitorProfile(StrictModel):
    qualification: CompetitorQualification
    facts: CompanyFacts
    analysis: BusinessAnalysis


class ComparisonRow(StrictModel):
    dimension: str
    target: str = "暂未发现明确公开证据"
    competitors: dict[str, str] = Field(default_factory=dict)
    source_ids: list[str] = Field(default_factory=list)


class CompetitiveAnalysis(StrictModel):
    comparison_rows: list[ComparisonRow] = Field(default_factory=list)
    target_advantages: list[EvidenceItem] = Field(default_factory=list)
    similar_positions: list[EvidenceItem] = Field(default_factory=list)
    competitors_moving_faster: list[EvidenceItem] = Field(default_factory=list)
    recent_changes_to_watch: list[EvidenceItem] = Field(default_factory=list)


class SalesScript(StrictModel):
    recommended_topic: str = "围绕当前业务增长与获客效率进行交流"
    why_recommended: str = "结合公开业务信息进行针对性沟通"
    opening_30s: str = ""
    discovery_questions: list[str] = Field(default_factory=list)
    deep_discovery_questions: list[str] = Field(default_factory=list)
    competitor_transition: str = ""
    geo_transition: str = ""
    objection_handling: dict[str, str] = Field(default_factory=dict)
    meeting_invitation: str = ""


class ReportData(StrictModel):
    company_name: str
    contact_name: str = ""
    researched_at: datetime = Field(default_factory=datetime.now)
    industry: str = "暂未确认"
    facts: CompanyFacts
    analysis: BusinessAnalysis = Field(default_factory=BusinessAnalysis)
    competitors: list[CompetitorProfile] = Field(default_factory=list)
    competitive_analysis: CompetitiveAnalysis = Field(default_factory=CompetitiveAnalysis)
    sales_script: SalesScript = Field(default_factory=SalesScript)
    sources: list[Source] = Field(default_factory=list)
    playbook_name: str = "general"
    competitor_scope: CompetitorScopeConfig = Field(
        default_factory=CompetitorScopeConfig
    )
    requested_scope: str = "全国（中国市场）"
    effective_scope: str = "全国（中国市场）"
    scope_expansion_path: list[str] = Field(default_factory=lambda: ["全国（中国市场）"])
    scope_expanded: bool = False


class ResearchOutcome(StrictModel):
    company_name: str
    contact_name: str = ""
    report_path: str
    report_json_path: str
    debug_dir: str


class Playbook(StrictModel):
    name: str
    display_name: str
    match_keywords: list[str] = Field(default_factory=list)
    typical_business_model: list[str] = Field(default_factory=list)
    owner_concerns: list[str] = Field(default_factory=list)
    acquisition_channels: list[str] = Field(default_factory=list)
    common_sales_problems: list[str] = Field(default_factory=list)
    discovery_dimensions: list[str] = Field(default_factory=list)
    operating_pain_points: list[str] = Field(default_factory=list)
    geo_transition_logic: list[str] = Field(default_factory=list)
