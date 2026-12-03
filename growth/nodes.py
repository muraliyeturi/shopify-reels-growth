"""LangGraph node functions. Each takes GrowthState and returns a partial state update."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from langgraph.types import interrupt

from .config import settings, utm_link
from .integrations import instagram, ledger, shopify, video, youtube
from .llm import plan_reel
from .state import GrowthState


def _products_by_id(state: GrowthState) -> dict[str, dict]:
    return {p["id"]: p for p in state.get("products", [])}


# 1 ─────────────────────────────────────────────────────────────────────────────
def fetch_store_data(state: GrowthState) -> dict:
    products, orders = shopify.fetch_products_and_orders(days=30)
    print(f"[fetch] {len(products)} active products, {len(orders)} orders in last 30 days")
    return {"products": products, "orders": orders}


# 2 ─────────────────────────────────────────────────────────────────────────────
def analyze_performance(state: GrowthState) -> dict:
    """Refresh metrics for past posts, attribute orders via UTMs, rank angles."""
    posts = ledger.recent_posts(days=60)
    attribution = shopify.attribute_orders(state.get("orders", []))
    yt_stats = youtube.video_stats([p["remote_id"] for p in posts if p["platform"] == "youtube"])

    for p in posts:
        metrics = (instagram.reel_insights(p["remote_id"]) if p["platform"] == "instagram"
                   else yt_stats.get(p["remote_id"], {}))
        if metrics:
            ledger.update_post(p["id"], metrics=metrics)
            p["metrics"] = metrics
        hit = attribution.get((p["platform"], p["utm_campaign"], p["handle"]))
        if hit:
            ledger.update_post(p["id"], orders=hit["orders"], revenue=hit["revenue"])
            p["attributed_orders"], p["attributed_revenue"] = hit["orders"], hit["revenue"]

    by_angle: dict[str, dict] = defaultdict(lambda: {"posts": 0, "views": 0, "saves_shares": 0, "orders": 0, "revenue": 0.0})
    last_angle: dict[str, str] = {}
    last_posted: dict[str, str] = {}
    for p in posts:
        a = by_angle[p["angle"]]
        m = p["metrics"]
        a["posts"] += 1
        a["views"] += int(m.get("views", 0))
        a["saves_shares"] += int(m.get("saved", 0)) + int(m.get("shares", 0))
        a["orders"] += p["attributed_orders"]
        a["revenue"] += p["attributed_revenue"]
        last_angle.setdefault(p["product_id"], p["angle"])
        last_posted.setdefault(p["product_id"], p["created_at"])

    ranked = sorted(by_angle.items(),
                    key=lambda kv: (kv[1]["orders"], kv[1]["saves_shares"] / max(kv[1]["views"], 1)),
                    reverse=True)
    insights = {
        "best_angles": [k for k, _ in ranked[:3]],
        "angle_stats": dict(by_angle),
        "last_angle_by_product": last_angle,
        "last_posted_by_product": last_posted,
        "top_posts": sorted(posts, key=lambda p: (p["attributed_orders"], p["metrics"].get("views", 0)), reverse=True)[:5],
    }
    print(f"[analyze] {len(posts)} past posts; best angles so far: {insights['best_angles'] or 'n/a (no history yet)'}")
    return {"insights": insights}


# 3 ─────────────────────────────────────────────────────────────────────────────
def select_products(state: GrowthState) -> dict:
    """Deterministic scoring: proven sellers with stock, not featured in the last 14 days."""
    insights = state.get("insights", {})
    recent_cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    max_rev = max((p.get("revenue_30d", 0) for p in state["products"]), default=0) or 1

    scored = []
    for p in state["products"]:
        if p.get("inventory", 0) < 10:          # don't drive traffic to items about to sell out
            continue
        score = 0.6 * (p.get("revenue_30d", 0) / max_rev)
        score += 0.2 * min(p.get("inventory", 0) / 100, 1)
        score += 0.2 if p.get("image_urls") else 0.1
        if insights.get("last_posted_by_product", {}).get(p["id"], "") > recent_cutoff:
            score -= 0.5                         # give other products a turn
        scored.append((score, p))
    selected = [p for _, p in sorted(scored, key=lambda t: t[0], reverse=True)[: settings.reels_per_run]]
    print(f"[select] {[p['title'] for p in selected]}")
    return {"selected": selected}


# 4 ─────────────────────────────────────────────────────────────────────────────
def plan_content(state: GrowthState) -> dict:
    insights = {k: v for k, v in state.get("insights", {}).items() if k != "top_posts"}
    plans, errors = [], []
    for p in state["selected"]:
        try:
            plans.append(plan_reel(p, insights).model_dump())
            print(f"[plan] {p['title']}: {plans[-1]['angle']} — \"{plans[-1]['hook']}\"")
        except Exception as e:
            errors.append(f"plan {p['title']}: {e}")
    return {"plans": plans, "errors": errors}


# 5 ─────────────────────────────────────────────────────────────────────────────
def render_videos(state: GrowthState) -> dict:
    products = _products_by_id(state)
    out_dir = settings.output_dir / state["run_id"]
    videos, errors = [], []
    for plan in state.get("plans", []):
        product = products[plan["product_id"]]
        try:
            path = video.render_reel(plan, product, out_dir, settings.voiceover)
            videos.append({"product_id": plan["product_id"], "path": str(path)})
            print(f"[render] {path}")
        except Exception as e:
            errors.append(f"render {product['title']}: {e}")
    return {"videos": videos, "errors": errors}


# 6 ─────────────────────────────────────────────────────────────────────────────
def human_review(state: GrowthState) -> dict:
    """Pause the graph until a human approves. Resume with Command(resume={...})."""
    rendered = {v["product_id"] for v in state.get("videos", [])}
    candidates = [p for p in state.get("plans", []) if p["product_id"] in rendered]
    if settings.auto_approve:
        return {"approved": [p["product_id"] for p in candidates]}

    decision = interrupt({
        "message": "Review each Reel before publishing.",
        "items": [{"product_id": p["product_id"], "angle": p["angle"], "hook": p["hook"],
                   "caption": p["ig_caption"], "yt_title": p["yt_title"],
                   "video": next(v["path"] for v in state["videos"] if v["product_id"] == p["product_id"])}
                  for p in candidates],
    })
    # decision = {"approved": [product_ids], "edits": {product_id: {field: new_value}}}
    edits = decision.get("edits", {}) or {}
    plans = [{**p, **edits.get(p["product_id"], {})} for p in state["plans"]]
    return {"approved": decision.get("approved", []), "plans": plans}


def route_after_review(state: GrowthState) -> list[str] | str:
    return ["publish_instagram", "publish_youtube"] if state.get("approved") else "report"


# 7a ────────────────────────────────────────────────────────────────────────────
def _approved_items(state: GrowthState):
    products = _products_by_id(state)
    videos = {v["product_id"]: v["path"] for v in state.get("videos", [])}
    for plan in state["plans"]:
        if plan["product_id"] in state.get("approved", []):
            yield plan, products[plan["product_id"]], videos[plan["product_id"]]


def publish_instagram(state: GrowthState) -> dict:
    results, errors = [], []
    for plan, product, path in _approved_items(state):
        caption = plan["ig_caption"] + "\n\n" + " ".join(f"#{h.lstrip('#')}" for h in plan["hashtags"])
        try:
            r = instagram.publish_reel(path, caption)
            ledger.record_post(state["run_id"], "instagram", plan, product["handle"], r["id"], r["permalink"])
            results.append({"platform": "instagram", "product": product["title"], **r})
            print(f"[instagram] published {product['title']} → {r['permalink']}")
        except Exception as e:
            errors.append(f"instagram {product['title']}: {e}")
    return {"publish_results": results, "errors": errors}


# 7b ────────────────────────────────────────────────────────────────────────────
def publish_youtube(state: GrowthState) -> dict:
    results, errors = [], []
    for plan, product, path in _approved_items(state):
        link = utm_link(product["handle"], "youtube", "short", state["run_id"])
        desc = f"{plan['yt_description']}\n\nShop {product['title']}: {link}"
        try:
            r = youtube.upload_short(path, plan["yt_title"], desc, plan["hashtags"])
            ledger.record_post(state["run_id"], "youtube", plan, product["handle"], r["id"], r["url"])
            results.append({"platform": "youtube", "product": product["title"], **r})
            print(f"[youtube] uploaded {product['title']} → {r['url']} ({settings.youtube_privacy})")
        except Exception as e:
            errors.append(f"youtube {product['title']}: {e}")
    return {"publish_results": results, "errors": errors}


# 8 ─────────────────────────────────────────────────────────────────────────────
def report(state: GrowthState) -> dict:
    ins = state.get("insights", {})
    products = _products_by_id(state)
    lines = [f"# Growth run {state['run_id']}", ""]
    if settings.dry_run:
        lines += ["> DRY RUN: sample data, nothing was actually published.", ""]

    lines += ["## Published this run", "", "| Platform | Product | Link |", "|---|---|---|"]
    lines += [f"| {r['platform']} | {r['product']} | {r.get('permalink') or r.get('url')} |"
              for r in state.get("publish_results", [])] or ["| – | nothing published | – |"]

    lines += ["", "## Instagram link-in-bio / DM links (UTM-tagged)", ""]
    for pid in state.get("approved", []):
        p = products[pid]
        lines.append(f"- {p['title']}: {utm_link(p['handle'], 'instagram', 'reel', state['run_id'])}")

    lines += ["", "## Angle performance (last 60 days)", "",
              "| Angle | Posts | Views | Saves+Shares | Orders | Revenue |", "|---|---|---|---|---|---|"]
    for angle, a in sorted(ins.get("angle_stats", {}).items(), key=lambda kv: -kv[1]["orders"]):
        lines.append(f"| {angle} | {a['posts']} | {a['views']} | {a['saves_shares']} | {a['orders']} | {a['revenue']:.2f} |")

    lines += ["", "## Boost candidates (decide in Meta Business Suite / Ads Manager)", ""]
    cands = [p for p in ins.get("top_posts", []) if p["platform"] == "instagram"
             and (p["attributed_orders"] > 0 or p["metrics"].get("saved", 0) + p["metrics"].get("shares", 0) > 0)]
    lines += [f"- {c['handle']} ({c['angle']}): {c['url']} · orders {c['attributed_orders']} · "
              f"saves {c['metrics'].get('saved', 0)} · shares {c['metrics'].get('shares', 0)}" for c in cands[:3]] \
        or ["- Not enough data yet. Keep posting; candidates appear once Reels have orders or saves/shares."]

    lines += ["", "## Manual follow-ups", "",
              "- Reshare each new Reel to Stories with a link sticker (Business Suite Planner or app).",
              "- Update the `as-seen-on-reels` collection with this run's products.",
              f"- YouTube uploads are **{settings.youtube_privacy}**; publish/schedule them in YouTube Studio if needed.",
              "- Reply to comments/DMs in Business Suite Inbox within 24h."]
    if state.get("errors"):
        lines += ["", "## Errors", ""] + [f"- {e}" for e in state["errors"]]

    path = settings.output_dir / f"report-{state['run_id']}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    print(f"[report] {path}")
    return {"report_path": str(path)}
