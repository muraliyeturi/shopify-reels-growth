"""Graph state and the structured output schema the LLM fills in."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from pydantic import BaseModel, Field


class ReelPlan(BaseModel):
    """One short-form video plan, produced by Claude for a single product."""

    product_id: str
    angle: str = Field(description="One of the allowed content angles")
    hook: str = Field(description="On-screen hook for the first 2 seconds, max 8 words")
    beats: list[str] = Field(description="3-4 on-screen text beats, max 10 words each", min_length=2, max_length=5)
    cta: str = Field(description="Single call to action for the final frame, max 6 words")
    voiceover: str = Field(description="Spoken script, 25-40 words, matching the beats")
    ig_caption: str = Field(description="Instagram caption: hook line, 2-3 benefit lines, CTA. No links.")
    hashtags: list[str] = Field(description="3-5 specific hashtags without the # sign", max_length=6)
    yt_title: str = Field(description="YouTube Shorts title, max 70 chars, ends with #Shorts")
    yt_description: str = Field(description="YouTube description, 2-3 lines; product link is appended automatically")
    rationale: str = Field(description="One sentence: why this angle for this product given the performance data")


class GrowthState(TypedDict, total=False):
    run_id: str                         # e.g. 2026-12-03-a1b2
    products: list[dict]                # Shopify products enriched with 30-day sales
    orders: list[dict]                  # recent orders with UTM journey data
    insights: dict                      # angle/product performance learned from the ledger
    selected: list[dict]                # products chosen for this run
    plans: list[dict]                   # ReelPlan dicts
    videos: list[dict]                  # {product_id, path}
    approved: list[str]                 # product_ids approved by a human
    publish_results: Annotated[list[dict], operator.add]   # merged from parallel branches
    errors: Annotated[list[str], operator.add]
    report_path: str
