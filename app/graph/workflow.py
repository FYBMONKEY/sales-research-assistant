from __future__ import annotations

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.graph.competitor_subgraph import compile_competitor_subgraph
from app.graph.nodes import (
    business_research_node,
    competitive_analysis_node,
    competitor_discovery_node,
    identity_node,
    playbook_match_node,
    recent_activity_node,
    report_node,
    sales_script_node,
)
from app.graph.runtime import ResearchRuntime
from app.graph.state import ResearchState


MAIN_GRAPH_NODES = (
    "identity",
    "business_research",
    "recent_activity",
    "competitor_discovery",
    "competitor_research",
    "competitive_analysis",
    "playbook_match",
    "sales_script",
    "report",
)


def build_research_graph() -> StateGraph:
    """Build the deterministic V1-compatible research workflow."""

    graph = StateGraph(ResearchState, context_schema=ResearchRuntime)
    graph.add_node("identity", identity_node)
    graph.add_node("business_research", business_research_node)
    graph.add_node("recent_activity", recent_activity_node)
    graph.add_node("competitor_discovery", competitor_discovery_node)
    graph.add_node("competitor_research", compile_competitor_subgraph())
    graph.add_node("competitive_analysis", competitive_analysis_node)
    graph.add_node("playbook_match", playbook_match_node)
    graph.add_node("sales_script", sales_script_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "identity")
    for current, following in zip(MAIN_GRAPH_NODES, MAIN_GRAPH_NODES[1:]):
        graph.add_edge(current, following)
    graph.add_edge("report", END)
    return graph


def compile_research_graph(checkpointer: BaseCheckpointSaver | None = None):
    return build_research_graph().compile(
        checkpointer=checkpointer,
        name="sales_research_workflow",
    )


__all__ = [
    "MAIN_GRAPH_NODES",
    "build_research_graph",
    "compile_research_graph",
]
