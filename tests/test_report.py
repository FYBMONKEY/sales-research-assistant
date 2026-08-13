from __future__ import annotations

from app.models.competitor_scope import CompetitorScopeConfig
from app.models.schemas import (
    BusinessAnalysis,
    CompanyFacts,
    CompetitorProfile,
    CompetitorQualification,
    EvidenceItem,
    ReportData,
    SalesScript,
    Source,
)
from app.services.report_service import ReportService


def test_render_standalone_html_with_clickable_source_and_copy_button(tmp_path):
    source = Source(source_id="S001", title="示例官网", url="https://example.com", domain="example.com")
    second_source = Source(source_id="S002", title="备用官网", url="https://example.org", domain="example.org")
    report = ReportData(
        company_name="示例公司",
        contact_name="张总",
        industry="制造业",
        facts=CompanyFacts(
            company_name="示例公司",
            one_sentence_business=EvidenceItem(fact="生产测试设备", source_ids=["S001"], confidence=0.9),
            products=[EvidenceItem(fact="多源产品", source_ids=["S001", "S002"], confidence=0.8)],
        ),
        sales_script=SalesScript(opening_30s="张总您好。"),
        sources=[source, second_source],
    )
    destination = tmp_path / "report.html"
    ReportService().render(report, destination)
    html = destination.read_text(encoding="utf-8")
    assert "示例公司" in html
    assert "企业画像" in html
    assert 'id="summary"' in html
    assert 'target="_blank" rel="noopener noreferrer"' in html
    assert 'class="copy-button"' in html
    assert '<a class="evidence-link" href="https://example.com"' in html
    assert '>生产测试设备</a>' in html
    assert '生产测试设备</a> <span class="source-cites"' not in html
    assert '多源产品</a> <span class="source-cites"' in html
    assert html.count('class="source-cites"') == 1
    assert "https://example.com" in html


def test_render_escapes_untrusted_values_in_plain_template_interpolations(tmp_path):
    company_name = "公司<script>company_payload</script>"
    contact_name = "联系人<script>contact_payload</script>"
    opening_30s = "开场<script>script_payload</script>"
    source_title = "信源<script>source_payload</script>"
    report = ReportData(
        company_name=company_name,
        contact_name=contact_name,
        facts=CompanyFacts(company_name=company_name),
        sales_script=SalesScript(opening_30s=opening_30s),
        sources=[
            Source(
                source_id="S001",
                title=source_title,
                url="https://example.com",
                domain="example.com",
            )
        ],
    )

    destination = tmp_path / "escaped-report.html"
    ReportService().render(report, destination)
    html = destination.read_text(encoding="utf-8")

    expected_escaped_values = [
        "公司&lt;script&gt;company_payload&lt;/script&gt;",
        "联系人&lt;script&gt;contact_payload&lt;/script&gt;",
        "开场&lt;script&gt;script_payload&lt;/script&gt;",
        "信源&lt;script&gt;source_payload&lt;/script&gt;",
    ]
    for escaped_value in expected_escaped_values:
        assert escaped_value in html

    for raw_value in (company_name, contact_name, opening_30s, source_title):
        assert raw_value not in html


def test_render_scope_expansion_and_competitor_location_evidence(tmp_path):
    scope_source = Source(
        source_id="S001",
        title="竞对当地客户案例",
        url="https://example.com/guangdong-case",
        domain="example.com",
    )
    report = ReportData(
        company_name="示例公司",
        facts=CompanyFacts(company_name="示例公司"),
        competitors=[
            CompetitorProfile(
                qualification=CompetitorQualification(
                    name="竞对甲",
                    reason="产品与客户群存在直接重叠",
                    confidence=0.85,
                    source_ids=["S001"],
                    requested_scope="广东省 · 深圳市",
                    matched_region="广东省",
                    scope_match_type="customer_case",
                    scope_match_reason="公开案例显示其服务广东当地客户",
                    scope_source_ids=["S001"],
                    from_expansion=True,
                ),
                facts=CompanyFacts(company_name="竞对甲"),
                analysis=BusinessAnalysis(),
            )
        ],
        sources=[scope_source],
        competitor_scope=CompetitorScopeConfig(
            mode="province_city",
            province="广东省",
            city="深圳市",
            expand_if_insufficient=True,
        ),
        requested_scope="广东省 · 深圳市",
        effective_scope="全国（中国市场）",
        scope_expansion_path=[
            "广东省 · 深圳市",
            "广东省（全省）",
            "全国（中国市场）",
        ],
        scope_expanded=True,
    )

    destination = tmp_path / "scope-report.html"
    ReportService().render(report, destination)
    html = destination.read_text(encoding="utf-8")

    assert "请求：广东省 · 深圳市" in html
    assert "最终：全国（中国市场）" in html
    assert "扩圈：是" in html
    assert "广东省 · 深圳市 → 广东省（全省） → 全国（中国市场）" in html
    assert "匹配地区：" in html
    assert ">广东省</a>" in html
    assert "匹配类型：当地客户案例" in html
    assert "customer_case" not in html
    assert ">公开案例显示其服务广东当地客户</a>" in html
    assert 'href="https://example.com/guangdong-case"' in html
    assert "来源：扩圈补充" in html
