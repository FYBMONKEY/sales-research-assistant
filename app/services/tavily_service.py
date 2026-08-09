from __future__ import annotations

import time
from typing import Any

from app.config import AppSettings


class TavilyService:
    def __init__(self, settings: AppSettings):
        if not settings.tavily_api_key.strip():
            raise ValueError("尚未配置 Tavily API Key")
        try:
            from tavily import TavilyClient
        except ImportError as exc:  # pragma: no cover - installation error
            raise RuntimeError("缺少 tavily-python 依赖，请先安装 requirements.txt") from exc
        self.client = TavilyClient(api_key=settings.tavily_api_key.strip())
        self.max_retries = settings.max_retries

    def test_connection(self) -> str:
        response = self._retry(
            lambda: self.client.search("Tavily API connection test", max_results=1, search_depth="basic")
        )
        count = len(response.get("results", [])) if isinstance(response, dict) else 0
        return f"Tavily 连接成功，返回 {count} 条测试结果"

    def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        response = self._retry(
            lambda: self.client.search(
                query=query,
                search_depth="advanced",
                max_results=max_results,
                include_answer=False,
                include_raw_content=False,
            )
        )
        results = response.get("results", []) if isinstance(response, dict) else []
        normalized: list[dict[str, Any]] = []
        for result in results:
            url = str(result.get("url") or "").strip()
            if not url:
                continue
            normalized.append(
                {
                    "title": str(result.get("title") or "未命名来源").strip(),
                    "url": url,
                    "content": str(result.get("content") or "").strip(),
                    "score": float(result.get("score") or 0.0),
                    "query": query,
                }
            )
        return normalized

    def extract(self, urls: list[str]) -> dict[str, str]:
        urls = list(dict.fromkeys(url for url in urls if url))[:10]
        if not urls:
            return {}
        try:
            response = self._retry(lambda: self.client.extract(urls=urls))
        except Exception:
            return {}
        results = response.get("results", []) if isinstance(response, dict) else []
        extracted: dict[str, str] = {}
        for item in results:
            url = str(item.get("url") or "")
            content = str(item.get("raw_content") or item.get("content") or "").strip()
            if url and content:
                extracted[url] = content[:20_000]
        return extracted

    def _retry(self, operation):
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return operation()
            except Exception as exc:  # SDK exposes multiple transport exception types
                last_error = exc
                if attempt >= self.max_retries:
                    break
                time.sleep(1.2 * (2**attempt))
        raise RuntimeError(f"Tavily 请求失败：{last_error}") from last_error

