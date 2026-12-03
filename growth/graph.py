"""LangGraph wiring for the weekly Reels → Shopify sales loop."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from . import nodes
from .state import GrowthState


def build_graph(checkpointer=None):
    g = StateGraph(GrowthState)

    g.add_node("fetch_store_data", nodes.fetch_store_data)
    g.add_node("analyze_performance", nodes.analyze_performance)
    g.add_node("select_products", nodes.select_products)
    g.add_node("plan_content", nodes.plan_content)
    g.add_node("render_videos", nodes.render_videos)
    g.add_node("human_review", nodes.human_review)
    g.add_node("publish_instagram", nodes.publish_instagram)
    g.add_node("publish_youtube", nodes.publish_youtube)
    g.add_node("report", nodes.report)

    g.add_edge(START, "fetch_store_data")
    g.add_edge("fetch_store_data", "analyze_performance")
    g.add_edge("analyze_performance", "select_products")
    g.add_edge("select_products", "plan_content")
    g.add_edge("plan_content", "render_videos")
    g.add_edge("render_videos", "human_review")
    # Fan out to both platforms in parallel, or skip straight to the report.
    g.add_conditional_edges("human_review", nodes.route_after_review,
                            ["publish_instagram", "publish_youtube", "report"])
    g.add_edge("publish_instagram", "report")
    g.add_edge("publish_youtube", "report")
    g.add_edge("report", END)

    return g.compile(checkpointer=checkpointer)
