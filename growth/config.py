"""Central settings, loaded from environment / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent


def _bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "y"}


@dataclass(frozen=True)
class Settings:
    dry_run: bool = _bool("DRY_RUN", "true")
    auto_approve: bool = _bool("AUTO_APPROVE", "false")
    reels_per_run: int = int(os.getenv("REELS_PER_RUN", "3"))
    output_dir: Path = ROOT / os.getenv("OUTPUT_DIR", "output")
    ledger_db: Path = ROOT / "growth.db"
    checkpoint_db: Path = ROOT / "checkpoints.db"

    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
    anthropic_fallbacks: str = os.getenv("ANTHROPIC_FALLBACKS", "default").strip()
    brand_voice: str = os.getenv("BRAND_VOICE", "Warm, confident, concise.")

    shopify_store: str = os.getenv("SHOPIFY_STORE", "")
    shopify_token: str = os.getenv("SHOPIFY_ADMIN_TOKEN", "")
    shopify_api_version: str = os.getenv("SHOPIFY_API_VERSION", "2025-10")
    store_public_url: str = os.getenv("STORE_PUBLIC_URL", "https://example.com").rstrip("/")

    meta_token: str = os.getenv("META_ACCESS_TOKEN", "")
    ig_user_id: str = os.getenv("IG_USER_ID", "")
    graph_version: str = os.getenv("META_GRAPH_VERSION", "v23.0")

    youtube_client_secrets: Path = ROOT / os.getenv("YOUTUBE_CLIENT_SECRETS", "client_secret.json")
    youtube_token_file: Path = ROOT / os.getenv("YOUTUBE_TOKEN_FILE", "youtube_token.json")
    youtube_privacy: str = os.getenv("YOUTUBE_PRIVACY", "private")

    voiceover: str = os.getenv("VOICEOVER", "none")

    # Angles the planner can pick from (see PLAYBOOK.md §3.1)
    angles: tuple[str, ...] = (
        "problem_solution", "demo", "social_proof", "unboxing_asmr",
        "comparison", "behind_the_scenes", "offer",
    )


settings = Settings()


def utm_link(handle: str, source: str, medium: str, campaign: str) -> str:
    return (
        f"{settings.store_public_url}/products/{handle}"
        f"?utm_source={source}&utm_medium={medium}&utm_campaign={campaign}&utm_content={handle}"
    )
