from __future__ import annotations

import csv
import io
import json
from pathlib import Path


def parse_customer_text(text: str) -> list[dict[str, str]]:
    text = text.strip().lstrip("\ufeff")
    if not text:
        return []
    if text.startswith("[") or text.startswith("{"):
        payload = json.loads(text)
        if isinstance(payload, dict):
            payload = payload.get("customers", [payload])
        return _normalize_rows(payload)

    rows: list[dict[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        delimiter = "|" if "|" in line else ("\t" if "\t" in line else ",")
        parts = [part.strip() for part in line.split(delimiter, 1)]
        if parts[0].lower() in {"company_name", "company", "公司", "公司名称"}:
            continue
        if parts[0]:
            rows.append({"company_name": parts[0], "contact_name": parts[1] if len(parts) > 1 else ""})
    return rows


def parse_customer_file(path: str | Path) -> list[dict[str, str]]:
    file_path = Path(path)
    raw = file_path.read_bytes()
    text = _decode(raw)
    if file_path.suffix.lower() == ".csv":
        return _parse_csv(text)
    return parse_customer_text(text)


def _parse_csv(text: str) -> list[dict[str, str]]:
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if reader.fieldnames:
        normalized = {name.strip().lower(): name for name in reader.fieldnames if name}
        company_key = next((normalized[k] for k in ("company_name", "company", "公司名称", "公司") if k in normalized), None)
        contact_key = next((normalized[k] for k in ("contact_name", "contact", "负责人", "联系人") if k in normalized), None)
        if company_key:
            return [
                {"company_name": (row.get(company_key) or "").strip(), "contact_name": (row.get(contact_key) or "").strip() if contact_key else ""}
                for row in reader
                if (row.get(company_key) or "").strip()
            ]
    return parse_customer_text(text)


def _normalize_rows(payload: object) -> list[dict[str, str]]:
    if not isinstance(payload, list):
        raise ValueError("JSON 顶层必须是客户数组或包含 customers 数组")
    rows: list[dict[str, str]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        company = str(item.get("company_name") or item.get("公司名称") or item.get("公司") or "").strip()
        contact = str(item.get("contact_name") or item.get("负责人") or item.get("联系人") or "").strip()
        if company:
            rows.append({"company_name": company, "contact_name": contact})
    return rows


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")

