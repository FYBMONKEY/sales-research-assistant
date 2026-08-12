from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.data.china_regions import (
    ALL_PROVINCE_CITIES,
    CHINA_PROVINCE_CITIES,
    canonical_city_name,
    canonical_province_name,
    list_cities,
    list_provinces,
)
from app.models import CompetitorScopeConfig
from app.models.schemas import CompetitorScopeTier
from app.services.competitor_scope_service import (
    build_scope_tiers,
    scope_display_label,
    validate_scope_config,
)


def test_default_scope_preserves_historical_china_behavior_and_ignores_extras():
    config = CompetitorScopeConfig.model_validate(
        {"legacy_unrelated_field": "ignored"}
    )

    assert config == CompetitorScopeConfig(mode="china")
    assert config.mode == "china"
    assert config.province == ""
    assert config.city == ""
    assert config.custom_regions == []
    assert config.expand_if_insufficient is True
    assert validate_scope_config(None) == config


@pytest.mark.parametrize(
    "config",
    [
        CompetitorScopeConfig(),
        CompetitorScopeConfig(mode="global", expand_if_insufficient=True),
        CompetitorScopeConfig(
            mode="province_city",
            province="广东省",
            city="深圳市",
            expand_if_insufficient=True,
        ),
        CompetitorScopeConfig(
            mode="custom",
            custom_regions=["长三角", "东南亚"],
            expand_if_insufficient=True,
        ),
    ],
)
def test_scope_config_round_trips_through_pydantic_and_standard_json(config):
    restored = CompetitorScopeConfig.model_validate_json(config.model_dump_json())

    assert restored == config
    assert json.loads(config.model_dump_json()) == config.model_dump(mode="json")


def test_custom_regions_are_stripped_and_deduplicated_in_stable_order():
    config = CompetitorScopeConfig(
        mode="custom",
        custom_regions=["  长三角 ", "东南亚", "长三角", " ASEAN ", "asean"],
    )

    assert config.custom_regions == ["长三角", "东南亚", "ASEAN"]
    assert config.tier_level == "custom"


@pytest.mark.parametrize(
    "regions, message",
    [
        ([], "至少需要一个地区"),
        (["华东", "  "], "不能为空"),
        (["地区" * 16], "最多 30 个字符"),
        ([f"地区{i}" for i in range(11)], "最多 10 个"),
    ],
)
def test_custom_regions_reject_empty_or_oversized_input(regions, message):
    with pytest.raises(ValidationError, match=message):
        CompetitorScopeConfig(mode="custom", custom_regions=regions)


def test_local_region_data_exposes_provinces_cities_and_all_province_choice():
    provinces = list_provinces()

    assert len(provinces) == 34
    assert provinces == tuple(CHINA_PROVINCE_CITIES)
    assert "广东省" in provinces
    assert "香港特别行政区" in provinces
    assert list_cities("广东")[:3] == (ALL_PROVINCE_CITIES, "广州市", "韶关市")
    assert "深圳市" in list_cities("广东省", include_all=False)
    assert canonical_province_name("  广西  ") == "广西壮族自治区"
    assert canonical_city_name("广东", " 深圳 ") == "深圳市"
    assert canonical_city_name("广东", "全部") == ALL_PROVINCE_CITIES


def test_province_city_scope_is_canonicalized_and_locally_validated():
    config = CompetitorScopeConfig(
        mode="province_city", province=" 广东 ", city=" 深圳 "
    )
    whole_province = CompetitorScopeConfig(
        mode="province_city", province="浙江", city=""
    )

    assert (config.province, config.city, config.tier_level) == (
        "广东省",
        "深圳市",
        "city",
    )
    assert (whole_province.province, whole_province.city) == (
        "浙江省",
        ALL_PROVINCE_CITIES,
    )
    assert whole_province.tier_level == "province"

    with pytest.raises(ValidationError, match="未知省级地区"):
        CompetitorScopeConfig(mode="province_city", province="不存在省", city="甲市")
    with pytest.raises(ValidationError, match="不属于广东省"):
        CompetitorScopeConfig(mode="province_city", province="广东", city="杭州市")
    with pytest.raises(ValueError, match="未知省级地区"):
        list_cities("不存在省")


def test_city_tiers_expand_to_province_then_china_only_when_enabled():
    base = {
        "mode": "province_city",
        "province": "广东",
        "city": "深圳",
    }

    narrow_only = build_scope_tiers({**base, "expand_if_insufficient": False})
    expanded = build_scope_tiers({**base, "expand_if_insufficient": True})

    assert [tier.level for tier in narrow_only] == ["city"]
    assert [tier.level for tier in expanded] == ["city", "province", "china"]
    assert [tier.from_expansion for tier in expanded] == [False, True, True]
    assert expanded[0].model_dump() == CompetitorScopeTier(
        level="city",
        label="广东省 · 深圳市",
        province="广东省",
        city="深圳市",
        regions=["深圳市"],
        from_expansion=False,
    ).model_dump()
    assert expanded[1].regions == ["广东省"]
    assert expanded[2].regions == ["中国市场"]


def test_province_and_custom_scopes_expand_directly_to_china():
    province_tiers = build_scope_tiers(
        CompetitorScopeConfig(
            mode="province_city",
            province="浙江省",
            city=ALL_PROVINCE_CITIES,
            expand_if_insufficient=True,
        )
    )
    custom_tiers = build_scope_tiers(
        CompetitorScopeConfig(
            mode="custom",
            custom_regions=["长三角", "珠三角"],
            expand_if_insufficient=True,
        )
    )

    assert [tier.level for tier in province_tiers] == ["province", "china"]
    assert [tier.level for tier in custom_tiers] == ["custom", "china"]
    assert custom_tiers[0].regions == ["长三角", "珠三角"]
    assert custom_tiers[0].from_expansion is False
    assert custom_tiers[1].from_expansion is True


@pytest.mark.parametrize("mode, level", [("china", "china"), ("global", "global")])
def test_china_and_global_are_terminal_even_if_expansion_is_enabled(mode, level):
    tiers = build_scope_tiers(
        CompetitorScopeConfig(mode=mode, expand_if_insufficient=True)
    )

    assert [tier.level for tier in tiers] == [level]
    assert tiers[0].from_expansion is False


def test_scope_display_labels_are_stable_and_pure():
    city = CompetitorScopeConfig(
        mode="province_city", province="广东省", city="深圳市"
    )
    province = CompetitorScopeConfig(
        mode="province_city", province="广东省", city=ALL_PROVINCE_CITIES
    )
    custom = CompetitorScopeConfig(mode="custom", custom_regions=["长三角"])

    assert scope_display_label() == "全国（中国市场）"
    assert scope_display_label({"mode": "global"}) == "全球"
    assert scope_display_label(city) == "广东省 · 深圳市"
    assert scope_display_label(province) == "广东省（全省）"
    assert scope_display_label(custom) == "自定义：长三角"
    assert city.model_dump()["city"] == "深圳市"
