from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.styles import CONTENT_MAX_WIDTH, PAGE_PADDING, SECTION_GAP


def scroll_page(parent: QWidget) -> QVBoxLayout:
    """Create a vertically scrolling, width-constrained page canvas."""
    outer = QVBoxLayout(parent)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)

    scroll = QScrollArea(parent)
    scroll.setObjectName("pageScroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    scroll_contents = QWidget()
    scroll_contents.setObjectName("scrollContents")
    wrapper = QGridLayout(scroll_contents)
    wrapper.setContentsMargins(0, 0, 0, 0)
    wrapper.setSpacing(0)

    canvas = QWidget()
    canvas.setObjectName("pageCanvas")
    canvas.setMaximumWidth(CONTENT_MAX_WIDTH)
    canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    page_layout = QVBoxLayout(canvas)
    page_layout.setContentsMargins(PAGE_PADDING, 28, PAGE_PADDING, PAGE_PADDING)
    page_layout.setSpacing(SECTION_GAP)

    wrapper.addWidget(canvas, 0, 1)
    wrapper.setColumnStretch(0, 1)
    wrapper.setColumnStretch(1, 100)
    wrapper.setColumnStretch(2, 1)
    wrapper.setRowStretch(0, 1)
    scroll.setWidget(scroll_contents)
    outer.addWidget(scroll)
    return page_layout


def page_header(title: str, subtitle: str) -> QWidget:
    widget = QWidget()
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(5)
    title_label = QLabel(title)
    title_label.setObjectName("pageTitle")
    subtitle_label = QLabel(subtitle)
    subtitle_label.setObjectName("pageSubtitle")
    subtitle_label.setWordWrap(True)
    subtitle_label.setMinimumWidth(0)
    subtitle_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    layout.addWidget(title_label)
    layout.addWidget(subtitle_label)
    return widget


def panel(surface: bool = True) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("surfacePanel" if surface else "sectionPanel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18 if surface else 0, 16 if surface else 0, 18 if surface else 0, 16 if surface else 0)
    layout.setSpacing(12)
    return frame, layout


def section_header(title: str, meta: str = "") -> QWidget:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(9)
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    title_label = QLabel(title)
    title_label.setObjectName("sectionTitle")
    row.addWidget(title_label)
    row.addStretch()
    if meta:
        meta_label = QLabel(meta)
        meta_label.setObjectName("sectionMeta")
        row.addWidget(meta_label)
    divider = QFrame()
    divider.setObjectName("divider")
    layout.addLayout(row)
    layout.addWidget(divider)
    return widget


def field_group(label: str, control: QWidget, required: bool = False, helper: str = "") -> QWidget:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    label_text = f"{label} <span style='color:#A04A42'>*</span>" if required else label
    label_widget = QLabel(label_text)
    label_widget.setObjectName("fieldLabel")
    layout.addWidget(label_widget)
    layout.addWidget(control)
    if helper:
        helper_widget = QLabel(helper)
        helper_widget.setObjectName("helperText")
        helper_widget.setWordWrap(True)
        layout.addWidget(helper_widget)
    return widget


def metric(label: str, value: str = "0") -> tuple[QWidget, QLabel]:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 28, 0)
    layout.setSpacing(1)
    value_label = QLabel(value)
    value_label.setObjectName("metricValue")
    name_label = QLabel(label)
    name_label.setObjectName("metricLabel")
    layout.addWidget(value_label)
    layout.addWidget(name_label)
    return widget, value_label
