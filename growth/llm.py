"""LangChain chain that turns a product + performance insights into a ReelPlan."""
from __future__ import annotations

import json
import os

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .config import settings
from .state import ReelPlan

SYSTEM = """You are a senior short-form video strategist for a Shopify brand.
You write Instagram Reels / YouTube Shorts plans that sell products, not just entertain.

Rules:
- The hook must land in the first 2 seconds: a pattern break, a bold payoff, or a relatable pain.
- Viewers watch muted: every key point must work as on-screen text.
- One CTA only. Instagram captions cannot contain clickable links, so use CTAs like
  "Comment SHOP for the link", "Tap the product tag", or "Link in bio".
- Never invent reviews, ratings, certifications, discounts or claims not in the product data.
- Brand voice: {brand_voice}
- Allowed angles: {angles}

{format_instructions}
Return only the JSON object."""

HUMAN = """Product data:
{product}

Performance insights from previous posts (favour angles that drove orders and saves;
avoid repeating the exact angle last used for this product):
{insights}

Write the plan for product_id "{product_id}"."""

_parser = PydanticOutputParser(pydantic_object=ReelPlan)
_prompt = ChatPromptTemplate.from_messages([("system", SYSTEM), ("human", HUMAN)]).partial(
    format_instructions=_parser.get_format_instructions(),
    brand_voice=settings.brand_voice,
    angles=", ".join(settings.angles),
)


def _model():
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    from langchain_anthropic import ChatAnthropic

    kwargs: dict = {"model": settings.anthropic_model, "max_tokens": 4000, "max_retries": 2}
    if settings.anthropic_fallbacks:
        # Server-side refusal fallback for Claude Opus 5.5 (set ANTHROPIC_FALLBACKS= to disable).
        kwargs["betas"] = ["server-side-fallback-2026-07-01"]
        kwargs["model_kwargs"] = {"fallbacks": settings.anthropic_fallbacks}
    return ChatAnthropic(**kwargs)


def plan_reel(product: dict, insights: dict) -> ReelPlan:
    """Generate a ReelPlan. Falls back to a template when no API key is configured."""
    llm = _model()
    if llm is None:
        return _template_plan(product, insights)

    messages = _prompt.format_messages(
        product=json.dumps({k: product.get(k) for k in
                            ("title", "description", "price", "currency", "inventory",
                             "units_sold_30d", "revenue_30d")}, indent=2),
        insights=json.dumps(insights, indent=2)[:4000],
        product_id=product["id"],
    )
    last_err: Exception | None = None
    for _ in range(2):  # one repair attempt on malformed JSON
        msg = llm.invoke(messages)
        if msg.response_metadata.get("stop_reason") == "refusal":
            raise RuntimeError(f"Model declined to plan {product['title']}")
        try:
            plan = _parser.parse(msg.text if isinstance(msg.text, str) else msg.text())
            plan.product_id = product["id"]
            if plan.angle not in settings.angles:
                plan.angle = "demo"
            return plan
        except Exception as e:  # OutputParserException
            last_err = e
            messages = messages + [msg, ("human", f"That was not valid JSON for the schema ({e}). Return only the corrected JSON object.")]
    raise RuntimeError(f"Could not parse plan for {product['title']}: {last_err}")


def _template_plan(product: dict, insights: dict) -> ReelPlan:
    """Deterministic plan used in dry runs without an API key."""
    best = (insights.get("best_angles") or ["problem_solution"])[0]
    title = product["title"]
    first_line = product.get("description", "").split(".")[0]
    return ReelPlan(
        product_id=product["id"],
        angle=best,
        hook=f"You need this {title.split()[-1].lower()}",
        beats=[first_line[:60] or title, "Made to last, built for every day", f"Only {product.get('currency', '')} {product['price']}".strip()],
        cta="Comment SHOP for the link",
        voiceover=f"Meet the {title}. {first_line}. Comment shop and we'll send you the link.",
        ig_caption=f"{title} — the upgrade you'll use daily.\n{first_line}.\n\nComment SHOP and we'll DM you the link 🛍️",
        hashtags=["shopsmall", title.lower().replace(" ", "")[:20], "giftideas"],
        yt_title=f"{title} in 15 seconds #Shorts"[:70],
        yt_description=f"{first_line}.",
        rationale="Template plan (no ANTHROPIC_API_KEY set).",
    )
