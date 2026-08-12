from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.data.china_regions import ALL_PROVINCE_CITIES
from app.models.competitor_scope import CompetitorScopeConfig, CompetitorScopeTier


ScopeConfigInput = CompetitorScopeConfig | Mapping[str, Any] | None


def validate_scope_config(value: ScopeConfigInput = None) -> CompetitorScopeConfig:
    """Return a validated, detached scope config; ``None`` means historical China scope."""

    if value is None:
        return CompetitorScopeConfig()
    if isinstance(value, CompetitorScopeConfig):
        # model_copy(update=...) does not re-run validation in Pydantic. Round-trip
        # through model_validate so callers cannot bypass local region checks.
        value = value.model_dump(mode="python")
    return CompetitorScopeConfig.model_validate(value)


def scope_display_label(value: ScopeConfigInput = None) -> str:
    """Build the stable user-facing label for one configured search scope."""

    config = validate_scope_config(value)
    if config.mode == "china":
        return "全国（中国市场）"
    if config.mode == "global":
        return "全球"
    if config.mode == "custom":
        return "自定义：" + "、".join(config.custom_regions)
    if config.city == ALL_PROVINCE_CITIES:
        return f"{config.province}（全省）"
    return f"{config.province} · {config.city}"


def _tier_from_config(
    config: CompetitorScopeConfig,
    *,
    from_expansion: bool,
) -> CompetitorScopeTier:
    if config.mode == "china":
        return CompetitorScopeTier(
            level="china",
            label="全国（中国市场）",
            regions=["中国市场"],
            from_expansion=from_expansion,
        )
    if config.mode == "global":
        return CompetitorScopeTier(
            level="global",
            label="全球",
            regions=["全球"],
            from_expansion=from_expansion,
        )
    if config.mode == "custom":
        return CompetitorScopeTier(
            level="custom",
            label=scope_display_label(config),
            regions=list(config.custom_regions),
            from_expansion=from_expansion,
        )
    if config.city == ALL_PROVINCE_CITIES:
        return CompetitorScopeTier(
            level="province",
            label=scope_display_label(config),
            province=config.province,
            city=ALL_PROVINCE_CITIES,
            regions=[config.province],
            from_expansion=from_expansion,
        )
    return CompetitorScopeTier(
        level="city",
        label=scope_display_label(config),
        province=config.province,
        city=config.city,
        regions=[config.city],
        from_expansion=from_expansion,
    )


def build_scope_tiers(value: ScopeConfigInput = None) -> list[CompetitorScopeTier]:
    """Route a scope into deterministic narrow-to-wide search tiers.

    Expansion is opt-in. City scopes widen to province and then China, province
    and custom scopes widen to China, while China and global scopes are already
    terminal and never add another tier.
    """

    config = validate_scope_config(value)
    tiers = [_tier_from_config(config, from_expansion=False)]
    if not config.expand_if_insufficient or config.mode in {"china", "global"}:
        return tiers

    if config.mode == "province_city" and config.city != ALL_PROVINCE_CITIES:
        province = CompetitorScopeConfig(
            mode="province_city",
            province=config.province,
            city=ALL_PROVINCE_CITIES,
        )
        tiers.append(_tier_from_config(province, from_expansion=True))

    china = CompetitorScopeConfig(mode="china")
    tiers.append(_tier_from_config(china, from_expansion=True))
    return tiers


__all__ = [
    "ScopeConfigInput",
    "build_scope_tiers",
    "scope_display_label",
    "validate_scope_config",
]
