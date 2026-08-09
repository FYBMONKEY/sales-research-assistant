from __future__ import annotations

import json
import re
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.config import AppSettings

ModelT = TypeVar("ModelT", bound=BaseModel)


class DeepSeekService:
    def __init__(self, settings: AppSettings):
        if not settings.deepseek_api_key.strip():
            raise ValueError("尚未配置 DeepSeek API Key")
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("缺少 openai 依赖，请先安装 requirements.txt") from exc
        self.client = OpenAI(
            api_key=settings.deepseek_api_key.strip(),
            base_url=settings.deepseek_base_url.rstrip("/"),
            timeout=settings.request_timeout,
            max_retries=0,
        )
        self.model = settings.deepseek_model
        self.max_retries = settings.max_retries

    def test_connection(self) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": "只回复 OK"}],
            temperature=0,
            max_tokens=8,
        )
        content = response.choices[0].message.content or ""
        return f"DeepSeek 连接成功（{content.strip()[:20] or '已响应'}）"

    def complete_json(self, system_prompt: str, user_prompt: str, schema: type[ModelT]) -> ModelT:
        schema_text = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        full_system = (
            f"{system_prompt}\n\n你必须只返回一个可解析的 JSON 对象，不要使用 Markdown 代码块。"
            f"输出必须满足此 JSON Schema：{schema_text}"
        )
        messages = [
            {"role": "system", "content": full_system},
            {"role": "user", "content": user_prompt},
        ]
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.1,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or "{}"
                return schema.model_validate(self._parse_json(content))
            except (json.JSONDecodeError, ValidationError, KeyError, IndexError) as exc:
                last_error = exc
                messages.extend(
                    [
                        {"role": "assistant", "content": content if "content" in locals() else "{}"},
                        {"role": "user", "content": f"上一个 JSON 不符合 schema：{exc}。请修复并只返回完整 JSON。"},
                    ]
                )
            except Exception as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(1.2 * (2**attempt))
        raise RuntimeError(f"DeepSeek 结构化输出失败：{last_error}") from last_error

    @staticmethod
    def _parse_json(content: str) -> dict:
        content = content.strip()
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content)
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            start, end = content.find("{"), content.rfind("}")
            if start < 0 or end <= start:
                raise
            payload = json.loads(content[start : end + 1])
        if not isinstance(payload, dict):
            raise json.JSONDecodeError("JSON 顶层不是对象", content, 0)
        return payload

