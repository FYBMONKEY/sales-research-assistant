from __future__ import annotations

import json
from datetime import datetime

from app.models.schemas import Source
from app.services.source_service import SourceRepository
from app.utils.files import report_stem, safe_filename
from app.utils.parsers import parse_customer_file, parse_customer_text


def test_safe_filename_removes_windows_illegal_characters():
    assert safe_filename('深圳<A>/B:*?"公司') == "深圳_A_B_公司"
    assert safe_filename("CON") == "_CON"
    assert report_stem("甲公司", "张总") == "甲公司_张总"


def test_parse_customer_text_supports_pipe_and_json():
    rows = parse_customer_text("公司名称 | 负责人\n甲公司 | 张总\n乙公司|")
    assert rows == [
        {"company_name": "甲公司", "contact_name": "张总"},
        {"company_name": "乙公司", "contact_name": ""},
    ]
    payload = json.dumps([{"company_name": "丙公司", "contact_name": "王总"}], ensure_ascii=False)
    assert parse_customer_text(payload)[0]["company_name"] == "丙公司"


def test_parse_gb18030_csv(tmp_path):
    path = tmp_path / "customers.csv"
    path.write_bytes("公司名称,负责人\n甲公司,张总\n".encode("gb18030"))
    assert parse_customer_file(path) == [{"company_name": "甲公司", "contact_name": "张总"}]


def test_source_repository_deduplicates_tracking_urls():
    repo = SourceRepository()
    repo.add_results(
        [
            {"url": "https://example.com/a?utm_source=x", "title": "A", "content": "short"},
            {"url": "https://example.com/a", "title": "A2", "content": "longer content"},
        ],
        "示例公司",
    )
    assert len(repo.sources) == 1
    assert repo.sources[0].source_id == "S001"
    assert repo.sources[0].content == "longer content"


def test_source_repository_restores_serialized_sources_without_changing_fields():
    original = [
        Source(
            source_id="S001",
            title="First source",
            url="https://example.com/a?utm_source=snapshot",
            domain="example.com",
            source_type="official",
            query="first query",
            retrieved_at=datetime(2025, 1, 2, 3, 4, 5),
            content="first content",
            score=0.9,
            supports=["fact one", "fact two"],
        ),
        Source(
            source_id="S002",
            title="Second source",
            url="https://example.org/b",
            domain="example.org",
            source_type="news",
            query="second query",
            retrieved_at=datetime(2025, 2, 3, 4, 5, 6),
            content="second content",
            score=0.8,
            supports=["fact three"],
        ),
    ]
    serialized = [source.model_dump(mode="json") for source in original]

    restored = SourceRepository.from_sources(serialized)

    assert [source.model_dump(mode="json") for source in restored.sources] == serialized
    assert restored.add_results([{"url": "https://EXAMPLE.com/a", "title": "duplicate"}]) == [
        restored.sources[0]
    ]
    added = restored.add_results([{"url": "https://example.net/c", "title": "new"}])
    assert added[0].source_id == "S003"
    assert [source.source_id for source in restored.sources] == ["S001", "S002", "S003"]
