"""Shopify Admin GraphQL API: products, 30-day sales and UTM journey data for attribution."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import httpx

from ..config import ROOT, settings

PRODUCTS_QUERY = """
query Products($cursor: String) {
  products(first: 100, after: $cursor, query: "status:active") {
    pageInfo { hasNextPage endCursor }
    nodes {
      id handle title
      description(truncateAt: 600)
      totalInventory
      priceRangeV2 { minVariantPrice { amount currencyCode } }
      media(first: 5) { nodes { ... on MediaImage { image { url } } } }
    }
  }
}"""

ORDERS_QUERY = """
query Orders($cursor: String, $q: String) {
  orders(first: 100, after: $cursor, query: $q, sortKey: CREATED_AT, reverse: true) {
    pageInfo { hasNextPage endCursor }
    nodes {
      id name createdAt
      totalPriceSet { shopMoney { amount } }
      customerJourneySummary {
        firstVisit { utmParameters { source medium campaign content } }
        lastVisit  { utmParameters { source medium campaign content } }
      }
      lineItems(first: 50) {
        nodes { quantity product { id } originalTotalSet { shopMoney { amount } } }
      }
    }
  }
}"""


def _gql(query: str, variables: dict) -> dict:
    url = f"https://{settings.shopify_store}/admin/api/{settings.shopify_api_version}/graphql.json"
    r = httpx.post(url, json={"query": query, "variables": variables},
                   headers={"X-Shopify-Access-Token": settings.shopify_token}, timeout=60)
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(f"Shopify GraphQL error: {body['errors']}")
    return body["data"]


def _paginate(query: str, root: str, variables: dict | None = None, limit_pages: int = 20):
    cursor = None
    for _ in range(limit_pages):
        data = _gql(query, {**(variables or {}), "cursor": cursor})[root]
        yield from data["nodes"]
        if not data["pageInfo"]["hasNextPage"]:
            break
        cursor = data["pageInfo"]["endCursor"]


def fetch_products_and_orders(days: int = 30) -> tuple[list[dict], list[dict]]:
    if settings.dry_run or not settings.shopify_token:
        products = json.loads((ROOT / "sample_data" / "products.json").read_text())
        # fake a little sales history so selection has something to rank
        for i, p in enumerate(products):
            p["units_sold_30d"] = [42, 17, 30, 5][i % 4]
            p["revenue_30d"] = round(p["units_sold_30d"] * float(p["price"]), 2)
        return products, []

    products = []
    for n in _paginate(PRODUCTS_QUERY, "products"):
        price = n["priceRangeV2"]["minVariantPrice"]
        products.append({
            "id": n["id"], "handle": n["handle"], "title": n["title"],
            "description": n.get("description") or "",
            "price": price["amount"], "currency": price["currencyCode"],
            "inventory": n.get("totalInventory") or 0,
            "image_urls": [m["image"]["url"] for m in n["media"]["nodes"] if m.get("image")],
        })

    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    orders = list(_paginate(ORDERS_QUERY, "orders", {"q": f"created_at:>={since}"}))

    units, revenue = defaultdict(int), defaultdict(float)
    for o in orders:
        for li in o["lineItems"]["nodes"]:
            if li.get("product"):
                pid = li["product"]["id"]
                units[pid] += li["quantity"]
                revenue[pid] += float(li["originalTotalSet"]["shopMoney"]["amount"])
    for p in products:
        p["units_sold_30d"] = units.get(p["id"], 0)
        p["revenue_30d"] = round(revenue.get(p["id"], 0.0), 2)
    return products, orders


def attribute_orders(orders: list[dict]) -> dict[tuple[str, str, str], dict]:
    """Map (source, campaign, content/handle) -> {orders, revenue} using first/last-visit UTMs."""
    out: dict[tuple[str, str, str], dict] = defaultdict(lambda: {"orders": 0, "revenue": 0.0})
    for o in orders:
        cjs = o.get("customerJourneySummary") or {}
        seen = set()
        for visit in ("lastVisit", "firstVisit"):
            utm = ((cjs.get(visit) or {}).get("utmParameters")) or {}
            src = (utm.get("source") or "").lower()
            if src in {"instagram", "youtube"} and utm.get("content"):
                key = (src, utm.get("campaign") or "", utm["content"])
                if key not in seen:
                    seen.add(key)
                    out[key]["orders"] += 1
                    out[key]["revenue"] += float(o["totalPriceSet"]["shopMoney"]["amount"])
    return dict(out)
