from __future__ import annotations

import json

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
