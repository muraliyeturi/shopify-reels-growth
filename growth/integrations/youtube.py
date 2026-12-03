"""YouTube Data API v3: upload Shorts to your channel and read their stats.

First real run opens a browser for OAuth consent and caches the token in YOUTUBE_TOKEN_FILE.
Note: API projects that haven't passed Google's compliance audit can only upload PRIVATE videos.
"""
from __future__ import annotations

import time

from ..config import settings

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def _service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if settings.youtube_token_file.exists():
        creds = Credentials.from_authorized_user_file(str(settings.youtube_token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(settings.youtube_client_secrets), SCOPES)
            creds = flow.run_local_server(port=0)
        settings.youtube_token_file.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def upload_short(video_path: str, title: str, description: str, tags: list[str]) -> dict:
    if settings.dry_run:
        return {"id": f"dry-yt-{int(time.time())}", "url": "https://youtube.com/shorts/DRY_RUN"}

    from googleapiclient.http import MediaFileUpload

    if "#shorts" not in (title + description).lower():
        description += "\n\n#Shorts"
    body = {
        "snippet": {"title": title[:100], "description": description[:5000],
                    "tags": tags[:15], "categoryId": "22"},
        "status": {"privacyStatus": settings.youtube_privacy, "selfDeclaredMadeForKids": False},
    }
    req = _service().videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(video_path, mimetype="video/mp4", chunksize=-1, resumable=True),
    )
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    return {"id": vid, "url": f"https://youtube.com/shorts/{vid}"}


def video_stats(video_ids: list[str]) -> dict[str, dict]:
    ids = [v for v in video_ids if not v.startswith("dry-")]
    if settings.dry_run or not ids:
        return {}
    out = {}
    yt = _service()
    for i in range(0, len(ids), 50):
        resp = yt.videos().list(part="statistics", id=",".join(ids[i:i + 50])).execute()
        for item in resp.get("items", []):
            s = item["statistics"]
            out[item["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                               "comments": int(s.get("commentCount", 0))}
    return out
