from __future__ import annotations

from app.models.schemas import CompanyFacts, EvidenceItem, ReportData, SalesScript, Source
from app.services.report_service import ReportService


def test_render_standalone_html_with_clickable_source_and_copy_button(tmp_path):
    source = Source(source_id="S001", title="示例官网", url="https://example.com", domain="example.com")
    report = ReportData(
        company_name="示例公司",
        contact_name="张总",
        industry="制造业",
        facts=CompanyFacts(
            company_name="示例公司",
            one_sentence_business=EvidenceItem(fact="生产测试设备", source_ids=["S001"], confidence=0.9),
        ),
        sales_script=SalesScript(opening_30s="张总您好。"),
        sources=[source],
    )
    destination = tmp_path / "report.html"
    ReportService().render(report, destination)
    html = destination.read_text(encoding="utf-8")
    assert "示例公司" in html
    assert "客户是做什么的" in html
    assert 'target="_blank" rel="noopener noreferrer"' in html
    assert "button.copy" in html
    assert "https://example.com" in html

