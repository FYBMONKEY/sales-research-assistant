from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_filename(value: str, fallback: str = "未命名") -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", value).strip().rstrip(".")
    value = re.sub(r"\s+", " ", value)
    if not value:
        value = fallback
    if value.upper() in WINDOWS_RESERVED:
        value = f"_{value}"
    return value[:120]


def report_stem(company_name: str, contact_name: str = "") -> str:
    parts = [safe_filename(company_name)]
    if contact_name.strip():
        parts.append(safe_filename(contact_name))
    return "_".join(parts)


def make_task_dir(output_root: Path, company_name: str, contact_name: str = "") -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    task_dir = output_root / "_debug" / f"{timestamp}_{report_stem(company_name, contact_name)}"
    task_dir.mkdir(parents=True, exist_ok=True)
    return task_dir


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(data, "model_dump"):
        data = data.model_dump(mode="json")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(2, 10_000):
        candidate = path.with_name(f"{path.stem}_{index}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise OSError(f"无法为 {path.name} 生成唯一文件名")
