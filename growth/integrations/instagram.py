"""Instagram Graph API (the API behind Meta Business Suite): publish Reels and read insights.

Publishing flow (resumable upload of a local file):
  1. POST /{ig-user-id}/media  media_type=REELS, upload_type=resumable  -> container id + upload uri
  2. POST rupload.facebook.com/ig-api-upload/{ver}/{container}  (binary body)
  3. GET  /{container}?fields=status_code   until FINISHED
  4. POST /{ig-user-id}/media_publish creation_id=container  -> media id
"""
from __future__ import annotations

import os
import time

import httpx

from ..config import settings

GRAPH = "https://graph.facebook.com"


def _base() -> str:
    return f"{GRAPH}/{settings.graph_version}"


def _check(r: httpx.Response) -> dict:
    body = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in body:
        raise RuntimeError(f"Instagram API error {r.status_code}: {body.get('error', body)}")
    return body


def publish_reel(video_path: str, caption: str, share_to_feed: bool = True) -> dict:
    if settings.dry_run:
        return {"id": f"dry-ig-{int(time.time())}", "permalink": "https://instagram.com/reel/DRY_RUN"}

    token, ig = settings.meta_token, settings.ig_user_id
    with httpx.Client(timeout=120) as c:
        container = _check(c.post(f"{_base()}/{ig}/media", data={
            "media_type": "REELS", "upload_type": "resumable", "caption": caption,
            "share_to_feed": str(share_to_feed).lower(), "access_token": token,
        }))
        cid = container["id"]
        upload_uri = container.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{settings.graph_version}/{cid}"

        size = os.path.getsize(video_path)
        with open(video_path, "rb") as f:
            _check(c.post(upload_uri, content=f.read(), timeout=600, headers={
                "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
            }))

        deadline = time.time() + 600
        while True:
            st = _check(c.get(f"{_base()}/{cid}", params={"fields": "status_code,status", "access_token": token}))
            if st.get("status_code") == "FINISHED":
                break
            if st.get("status_code") in {"ERROR", "EXPIRED"} or time.time() > deadline:
                raise RuntimeError(f"Reel container {cid} failed: {st}")
            time.sleep(5)

        media = _check(c.post(f"{_base()}/{ig}/media_publish", data={"creation_id": cid, "access_token": token}))
        info = _check(c.get(f"{_base()}/{media['id']}", params={"fields": "permalink", "access_token": token}))
        return {"id": media["id"], "permalink": info.get("permalink", "")}


def reel_insights(media_id: str) -> dict:
    """Return views/reach/saves/shares/likes/comments for a Reel (empty dict on failure)."""
    if settings.dry_run or media_id.startswith("dry-"):
        return {}
    metrics = ["views", "reach", "saved", "shares", "likes", "comments", "total_interactions"]
    r = httpx.get(f"{_base()}/{media_id}/insights",
                  params={"metric": ",".join(metrics), "access_token": settings.meta_token}, timeout=30)
    if r.status_code >= 400:
        return {}
    return {m["name"]: (m.get("values") or [{}])[0].get("value", 0) for m in r.json().get("data", [])}
