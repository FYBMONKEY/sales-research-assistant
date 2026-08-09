from __future__ import annotations

import json
from typing import Any


FACT_SYSTEM = """你是企业公开信息事实提取员。只能依据用户提供的信息源提取事实，禁止用常识补全具体企业信息。信息不足写 null 或空数组；不得把“未检索到”表述成“企业没有”。每一项事实都必须尽可能附 source_ids，并给出 0 到 1 的 confidence。"""

ANALYST_SYSTEM = """你是企业研究分析员。只分析已经结构化的事实，不重新臆测互联网信息。严格区分 confirmed_facts、analyst_inferences、insufficient_evidence。所有分析性判断都要附依据 source_ids，面向用户的推断采用审慎措辞。"""

COMPETITOR_SYSTEM = """你是 B2B 竞争研究员。竞争对手必须基于产品、客户群、行业、解决方案和市场区域的实质重叠，不得仅按知名度判断。只使用给定信息并保留 source_ids。"""

SCRIPT_SYSTEM = """你是资深 B2B 电销教练。依据行业话术模板、企业公开事实、阶段判断和竞争态势生成可直接开口的话术。不得编造企业事实，不做 GEO 诊断；只能从真实业务问题自然转入 GEO 服务。语气专业、具体、克制，不使用夸张营销话术。"""


def sources_payload(sources: list[dict[str, Any]]) -> str:
    compact = [
        {
            "source_id": item.get("source_id"),
            "title": item.get("title"),
            "url": item.get("url"),
            "source_type": item.get("source_type"),
            "query": item.get("query"),
            "content": str(item.get("content") or "")[:8000],
        }
        for item in sources
    ]
    return json.dumps(compact, ensure_ascii=False)


def company_facts_prompt(company_name: str, sources: list[dict[str, Any]]) -> str:
    return f"""目标企业：{company_name}
请提取 official_website、industry、sub_industry、one_sentence_business、main_business、products、solutions、customer_types、customer_industries、markets、regions、business_model、public_cases、recent_actions、recent_products、recent_market_moves、overseas_signals、marketing_signals。近期信息优先近两年。company_name 必须保持为“{company_name}”。
信息源：{sources_payload(sources)}"""


def analysis_prompt(facts: dict[str, Any]) -> str:
    return "请从业务成熟度、产品布局、客户拓展、行业覆盖、区域市场、海外市场、近期增长动作、市场活跃度分析企业当前做到哪里，并给出 current_stage_summary 和简短判断依据。事实：" + json.dumps(facts, ensure_ascii=False)


def competitor_keywords_prompt(company_name: str, facts: dict[str, Any]) -> str:
    return f"基于 {company_name} 的行业、核心产品、客户行业、解决方案和地区，生成 3-5 个用于发现真实竞争厂商的中文搜索关键词。不得直接断言竞争关系。企业事实：{json.dumps(facts, ensure_ascii=False)}"


def competitor_selection_prompt(company_name: str, facts: dict[str, Any], sources: list[dict[str, Any]]) -> str:
    return f"""从候选信息中筛选最多 3 家主要竞争对手。按产品重叠、客户群重叠、行业重叠、解决方案重叠、市场区域重叠判断。排除目标企业自身、媒体、平台、协会与客户。若证据不足可以少于 3 家。目标：{company_name}
目标事实：{json.dumps(facts, ensure_ascii=False)}
候选来源：{sources_payload(sources)}"""


def competitive_analysis_prompt(target: dict[str, Any], competitors: list[dict[str, Any]]) -> str:
    return """比较目标客户与各竞争对手。comparison_rows 至少包含：核心业务、产品布局、重点行业、客户案例、市场范围、海外动作、近期发展动作、公开营销动作。没有公开证据时写“暂未发现明确公开证据”，不能写成“没有”。同时总结目标相对领先、与同行接近、同行走得更快、近期值得关注的变化。所有结论附 source_ids。
目标：""" + json.dumps(target, ensure_ascii=False) + "\n竞争对手：" + json.dumps(competitors, ensure_ascii=False)


def sales_script_prompt(contact_name: str, playbook: dict[str, Any], report_context: dict[str, Any]) -> str:
    return f"""联系人：{contact_name or '负责人（姓名未知）'}
必须包含 recommended_topic、why_recommended、opening_30s、discovery_questions、deep_discovery_questions、competitor_transition、geo_transition、objection_handling、meeting_invitation。
objection_handling 必须覆盖：已经做百度/SEO、暂时没需求、没有预算、不了解GEO、现在很忙。
行业模板：{json.dumps(playbook, ensure_ascii=False)}
企业与竞争上下文：{json.dumps(report_context, ensure_ascii=False)}"""

