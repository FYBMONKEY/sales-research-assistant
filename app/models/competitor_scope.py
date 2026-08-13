from __future__ import annotations

from typing import Any, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CompetitorScopeMode: TypeAlias = Literal[
    "china",
    "global",
    "province_city",
    "custom",
]
CompetitorScopeTierLevel: TypeAlias = Literal[
    "city",
    "province",
    "china",
    "global",
    "custom",
]

MAX_CUSTOM_REGIONS = 10
MAX_CUSTOM_REGION_LENGTH = 30
ALL_PROVINCE_CITIES = "全省"


def _region_validators():
    """Load optional UI reference data only when province/city mode needs it."""

    try:
        from app.data.china_regions import (
            canonical_city_name,
            canonical_province_name,
        )
    except Exception as exc:
        raise ValueError(
            "本地省市数据暂不可用，请选择全国、全球或自定义区域"
        ) from exc
    return canonical_province_name, canonical_city_name


class CompetitorScopeConfig(BaseModel):
    """Serializable user intent for the geographic competitor scope.

    Constructing the model with no arguments preserves the historical behavior:
    competitor discovery runs across China. Runtime services and callbacks never
    belong in this model, so it is safe to put into a graph checkpoint.
    """

    model_config = ConfigDict(extra="ignore")

    mode: CompetitorScopeMode = "china"
    province: str = ""
    city: str = ""
    custom_regions: list[str] = Field(default_factory=list)
    expand_if_insufficient: bool = True

    @field_validator("mode", mode="before")
    @classmethod
    def normalize_mode(cls, value: Any) -> Any:
        return str(value or "china").strip().lower()

    @field_validator("province", "city", mode="before")
    @classmethod
    def strip_region_name(cls, value: Any) -> str:
        return str(value or "").strip()

    @field_validator("custom_regions", mode="before")
    @classmethod
    def normalize_custom_regions(cls, value: Any) -> list[str]:
        if value is None:
            return []
        values = [value] if isinstance(value, str) else list(value)
        if len(values) > MAX_CUSTOM_REGIONS:
            raise ValueError(f"自定义地区最多 {MAX_CUSTOM_REGIONS} 个")

        normalized: list[str] = []
        seen: set[str] = set()
        for item in values:
            region = str(item or "").strip()
            if not region:
                raise ValueError("自定义地区不能为空")
            if len(region) > MAX_CUSTOM_REGION_LENGTH:
                raise ValueError(
                    f"单个自定义地区最多 {MAX_CUSTOM_REGION_LENGTH} 个字符"
                )
            dedupe_key = region.casefold()
            if dedupe_key not in seen:
                seen.add(dedupe_key)
                normalized.append(region)
        return normalized

    @model_validator(mode="after")
    def validate_mode_specific_fields(self) -> CompetitorScopeConfig:
        if self.mode == "province_city":
            canonical_province_name, canonical_city_name = _region_validators()
            canonical_province = canonical_province_name(self.province)
            if canonical_province is None:
                if not self.province:
                    raise ValueError("省市范围必须选择省级地区")
                raise ValueError(f"未知省级地区：{self.province}")
            canonical_city = canonical_city_name(canonical_province, self.city)
            if canonical_city is None:
                raise ValueError(f"{self.city or '（空）'} 不属于{canonical_province}")
            self.province = canonical_province
            self.city = canonical_city
        elif self.mode == "custom" and not self.custom_regions:
            raise ValueError("自定义范围至少需要一个地区")
        return self

    @property
    def tier_level(self) -> CompetitorScopeTierLevel:
        if self.mode == "province_city":
            return "province" if self.city == ALL_PROVINCE_CITIES else "city"
        return self.mode


class CompetitorScopeTier(BaseModel):
    """One concrete search tier, including whether it is a widened fallback."""

    model_config = ConfigDict(extra="ignore")

    level: CompetitorScopeTierLevel
    label: str
    province: str = ""
    city: str = ""
    regions: list[str] = Field(min_length=1)
    from_expansion: bool = False


__all__ = [
    "CompetitorScopeConfig",
    "CompetitorScopeMode",
    "CompetitorScopeTier",
    "CompetitorScopeTierLevel",
    "MAX_CUSTOM_REGION_LENGTH",
    "MAX_CUSTOM_REGIONS",
]
