from __future__ import annotations

import re

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

try:
    from app.data.china_regions import ALL_PROVINCE_CITIES, CHINA_PROVINCE_CITIES
except Exception:  # pragma: no cover - exercised in a fresh subprocess test
    ALL_PROVINCE_CITIES = "全省"
    CHINA_PROVINCE_CITIES = {}

from app.models.schemas import CompetitorScopeConfig


SCOPE_MODES: tuple[tuple[str, str], ...] = (
    ("全国（中国市场，默认）", "china"),
    ("全球", "global"),
    ("指定省/市", "province_city"),
    ("自定义区域", "custom"),
)


class CompetitorScopeWidget(QFrame):
    """Shared editor for one task's competitor geographic scope."""

    scope_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("competitorScope")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        self.title_label = QLabel("竞争对手范围")
        self.title_label.setObjectName("fieldLabel")
        hint = QLabel("默认全国；范围越大，调研耗时与调用量越高")
        hint.setObjectName("helperText")
        title_row.addWidget(self.title_label)
        title_row.addWidget(hint)
        title_row.addStretch()
        layout.addLayout(title_row)

        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(0, 0, 0, 0)
        mode_row.setSpacing(0)

        self.mode_combo = QComboBox()
        self.mode_combo.setObjectName("scopeMode")
        self.mode_combo.setMinimumWidth(196)
        for label, value in SCOPE_MODES:
            self.mode_combo.addItem(label, value)
        mode_row.addWidget(self.mode_combo)
        mode_row.addStretch()
        layout.addLayout(mode_row)

        self.scope_fields_row = QWidget()
        fields_layout = QHBoxLayout(self.scope_fields_row)
        fields_layout.setContentsMargins(0, 0, 0, 0)
        fields_layout.setSpacing(10)

        self.region_widget = QWidget()
        region_layout = QHBoxLayout(self.region_widget)
        region_layout.setContentsMargins(0, 0, 0, 0)
        region_layout.setSpacing(8)
        self.province_combo = QComboBox()
        self.province_combo.setObjectName("scopeProvince")
        self.province_combo.setMinimumWidth(150)
        self._regions_available = bool(CHINA_PROVINCE_CITIES)
        for province in CHINA_PROVINCE_CITIES:
            self.province_combo.addItem(province, province)
        if not self._regions_available:
            self.province_combo.addItem("省市数据暂不可用", "")
        self.city_combo = QComboBox()
        self.city_combo.setObjectName("scopeCity")
        self.city_combo.setMinimumWidth(170)
        region_layout.addWidget(self.province_combo)
        region_layout.addWidget(self.city_combo)
        fields_layout.addWidget(self.region_widget)

        self.custom_input = QLineEdit()
        self.custom_input.setObjectName("scopeCustomRegions")
        self.custom_input.setPlaceholderText(
            "多个区域用逗号分隔，例如：上海、苏州、新加坡"
        )
        self.custom_input.setMinimumWidth(320)
        fields_layout.addWidget(self.custom_input, 1)
        fields_layout.addStretch()
        layout.addWidget(self.scope_fields_row)

        self.expand_row = QWidget()
        expand_layout = QHBoxLayout(self.expand_row)
        expand_layout.setContentsMargins(0, 0, 0, 0)
        expand_layout.setSpacing(0)
        self.expand_checkbox = QCheckBox("证据不足时扩大范围")
        self.expand_checkbox.setObjectName("scopeExpand")
        self.expand_checkbox.setChecked(True)
        self.expand_checkbox.setToolTip(
            "当前范围内找不到足够可靠竞对时，允许逐步扩大搜索范围"
        )
        expand_layout.addWidget(self.expand_checkbox)
        expand_layout.addStretch()
        layout.addWidget(self.expand_row)

        self.global_warning = QLabel(
            "全球模式将增加英文检索，调研时间和 API 消耗可能上升。"
        )
        self.global_warning.setObjectName("scopeWarning")
        self.global_warning.setWordWrap(True)
        layout.addWidget(self.global_warning)

        self.mode_combo.currentIndexChanged.connect(self._update_mode)
        self.mode_combo.currentIndexChanged.connect(self._emit_scope_changed)
        self.province_combo.currentIndexChanged.connect(self._populate_cities)
        self.province_combo.currentIndexChanged.connect(self._emit_scope_changed)
        self.city_combo.currentTextChanged.connect(self._emit_scope_changed)
        self.custom_input.textChanged.connect(self._emit_scope_changed)
        self.expand_checkbox.toggled.connect(self._emit_scope_changed)

        self._populate_cities()
        self._update_mode()

    @property
    def mode(self) -> str:
        return str(self.mode_combo.currentData())

    def _emit_scope_changed(self, _value: object = None) -> None:
        self.scope_changed.emit()

    def _populate_cities(self, _index: int | None = None) -> None:
        province = str(self.province_combo.currentData() or "")
        previous = self.city_combo.currentData()
        self.city_combo.blockSignals(True)
        self.city_combo.clear()
        whole_label = "全市" if province.endswith("市") else ALL_PROVINCE_CITIES
        self.city_combo.addItem(whole_label, ALL_PROVINCE_CITIES)
        for city in CHINA_PROVINCE_CITIES.get(province, ()):
            # A municipality's province-wide option already represents the city.
            if city != province:
                self.city_combo.addItem(city, city)
        if previous:
            index = self.city_combo.findData(previous)
            if index >= 0:
                self.city_combo.setCurrentIndex(index)
        self.city_combo.blockSignals(False)

    def _update_mode(self, _index: int | None = None) -> None:
        mode = self.mode
        self.region_widget.setVisible(mode == "province_city")
        self.custom_input.setVisible(mode == "custom")
        expandable = mode in {"province_city", "custom"}
        self.scope_fields_row.setVisible(expandable)
        self.expand_row.setVisible(expandable)
        self.expand_checkbox.setVisible(expandable)
        self.global_warning.setVisible(mode == "global")

    def custom_regions(self) -> list[str]:
        values = re.split(r"[\n,，、;；]+", self.custom_input.text())
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))

    def validation_message(self) -> str:
        if self.mode == "province_city" and not self._regions_available:
            return "本地省市数据暂不可用，请先选择全国、全球或自定义区域。"
        if self.mode == "custom" and not self.custom_regions():
            return "请至少填写一个自定义竞对搜索区域。"
        try:
            self.scope_config()
        except ValueError as exc:
            errors = getattr(exc, "errors", lambda: [])()
            if errors:
                return str(errors[0].get("msg") or exc).removeprefix("Value error, ")
            return str(exc)
        return ""

    def scope_config(self) -> CompetitorScopeConfig:
        mode = self.mode
        province = ""
        city = ""
        custom_regions: list[str] = []
        if mode == "province_city":
            province = str(self.province_combo.currentData() or "")
            city_data = self.city_combo.currentData()
            city = str(
                city_data if city_data is not None else self.city_combo.currentText()
            ).strip()
        elif mode == "custom":
            custom_regions = self.custom_regions()
        return CompetitorScopeConfig(
            mode=mode,
            province=province,
            city=city,
            custom_regions=custom_regions,
            expand_if_insufficient=self.expand_checkbox.isChecked(),
        )

    def set_scope_config(self, config: CompetitorScopeConfig) -> None:
        mode_index = self.mode_combo.findData(config.mode)
        self.mode_combo.setCurrentIndex(max(mode_index, 0))
        if config.province:
            province_index = self.province_combo.findData(config.province)
            if province_index >= 0:
                self.province_combo.setCurrentIndex(province_index)
        if config.city:
            city_index = self.city_combo.findData(config.city)
            if city_index >= 0:
                self.city_combo.setCurrentIndex(city_index)
        self.custom_input.setText("、".join(config.custom_regions))
        self.expand_checkbox.setChecked(config.expand_if_insufficient)
        self._update_mode()

    def set_controls_enabled(self, enabled: bool) -> None:
        self.setEnabled(enabled)


__all__ = ["CompetitorScopeWidget", "SCOPE_MODES"]
