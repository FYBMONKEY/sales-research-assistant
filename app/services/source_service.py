from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.models.schemas import Source


class SourceRepository:
    def __init__(self):
        self._by_url: dict[str, Source] = {}

    @property
    def sources(self) -> list[Source]:
        return list(self._by_url.values())

    def replace_sources(self, sources: list[Source | dict[str, Any]]) -> None:
        """Replace repository contents with previously serialized sources."""
        restored: dict[str, Source] = {}
        for item in sources:
            source = item if isinstance(item, Source) else Source.model_validate(item)
            restored[self.canonical_url(source.url)] = source
        self._by_url = restored

    @classmethod
    def from_sources(cls, sources: list[Source | dict[str, Any]]) -> SourceRepository:
        repository = cls()
        repository.replace_sources(sources)
        return repository

    def add_results(self, results: list[dict[str, Any]], company_name: str = "") -> list[Source]:
        added: list[Source] = []
        for item in results:
            url = self.canonical_url(str(item.get("url") or ""))
            if not url or not url.startswith(("http://", "https://")):
                continue
            existing = self._by_url.get(url)
            if existing:
                if len(str(item.get("content") or "")) > len(existing.content):
                    existing.content = str(item.get("content") or "")[:20_000]
                if item.get("query") and item["query"] not in existing.query:
                    existing.query = f"{existing.query}；{item['query']}".strip("；")
                added.append(existing)
                continue
            parts = urlsplit(url)
            source = Source(
                source_id=f"S{len(self._by_url) + 1:03d}",
                title=str(item.get("title") or "未命名来源").strip(),
                url=url,
                domain=parts.netloc.lower().removeprefix("www."),
                source_type=self.classify(url, str(item.get("title") or ""), company_name),
                query=str(item.get("query") or ""),
                retrieved_at=datetime.now(),
                content=str(item.get("content") or "")[:20_000],
                score=float(item.get("score") or 0.0),
            )
            self._by_url[url] = source
            added.append(source)
        return added

    def apply_extracts(self, extracts: dict[str, str]) -> None:
        canonical_extracts = {self.canonical_url(url): content for url, content in extracts.items()}
        for url, source in self._by_url.items():
            if canonical_extracts.get(url):
                source.content = canonical_extracts[url][:20_000]

    def annotate_supports(self, payload: Any) -> None:
        source_map = {source.source_id: source for source in self.sources}

        def walk(value: Any, label: str = "研究结论") -> None:
            if isinstance(value, dict):
                ids = value.get("source_ids")
                fact = value.get("fact")
                if isinstance(ids, list):
                    support = str(fact or label)[:120]
                    for source_id in ids:
                        source = source_map.get(source_id)
                        if source and support not in source.supports:
                            source.supports.append(support)
                for key, child in value.items():
                    if key != "source_ids":
                        walk(child, key)
            elif isinstance(value, list):
                for child in value:
                    walk(child, label)

        walk(payload)

    @staticmethod
    def canonical_url(url: str) -> str:
        url = url.strip()
        if not url:
            return ""
        parts = urlsplit(url)
        query = urlencode(
            [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in {"spm", "from", "source"}]
        )
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/") or "/", query, ""))

    @staticmethod
    def classify(url: str, title: str, company_name: str) -> str:
        text = f"{url} {title}"
        short_name = re.sub(r"(股份)?有限公司|有限责任公司|集团|公司", "", company_name)
        if short_name and len(short_name) >= 3 and short_name.lower() in text.lower():
            return "企业官方"
        if any(word in text for word in ("新闻", "资讯", "报道", "news")):
            return "新闻媒体"
        if any(word in text for word in ("案例", "case", "客户")):
            return "案例资料"
        if any(word in text for word in ("招聘", "job", "career")):
            return "招聘信息"
        return "公开网页"
