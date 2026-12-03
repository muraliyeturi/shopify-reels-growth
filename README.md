# Shopify Reels Growth Workflow

A LangChain + LangGraph workflow that turns your Shopify catalog into Instagram Reels and YouTube Shorts. A person approves each video before it's posted, and every post's sales are tracked back through UTM links.

**Read [PLAYBOOK.md](PLAYBOOK.md) first.** It covers the strategy, the Meta Business Suite setup, the content angles, when to boost a post, and the 30-day rollout. This README only covers how to run the code.

## Quick start (dry run, no accounts needed)

```bash
cd shopify-reels-growth
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # DRY_RUN=true by default
python run.py
```

A dry run uses `sample_data/products.json`. It renders real MP4s to `output/<run_id>/` and fakes the publishing step. Without `ANTHROPIC_API_KEY`, the scripts come from a template. Add a key to get Claude-written plans.

## Going live

1. Finish the setup checklist in PLAYBOOK.md §2.
2. Fill in `.env`: `ANTHROPIC_API_KEY`, `SHOPIFY_*`, `STORE_PUBLIC_URL`, `META_ACCESS_TOKEN`, `IG_USER_ID`, and put `client_secret.json` in this folder.
3. Set `DRY_RUN=false` and run `python run.py`. The first run opens a browser so you can sign in to YouTube.

## Commands

| Command | What it does |
|---|---|
| `python run.py` | Start a new run. It pauses for your approval in the terminal. |
| `python run.py --resume <run_id>` | Continue a paused run, for example after you closed the terminal. |
| `python run.py --graph` | Print the workflow as a Mermaid diagram. |

## Layout

```
growth/
  graph.py        LangGraph StateGraph: nodes, edges, parallel publishing
  nodes.py        node functions (fetch → analyze → select → plan → render → review → publish → report)
  llm.py          LangChain prompt + ChatAnthropic + Pydantic parser → ReelPlan
  state.py        GrowthState (with reducers) and the ReelPlan schema
  config.py       settings from .env, UTM link builder
  integrations/
    shopify.py    Admin GraphQL: products, orders, UTM attribution
    instagram.py  Graph API: resumable Reel upload, publish, insights
    youtube.py    Data API v3: Shorts upload (OAuth), stats
    video.py      Pillow + ffmpeg 1080×1920 renderer (optional macOS `say` voice-over)
    ledger.py     SQLite history of posts, metrics and attributed revenue
growth.db         ledger (created on first run)
checkpoints.db    LangGraph checkpoints (what makes pause and resume work)
```

## Notes and limits

- **Model:** `claude-opus-5-5` through `langchain-anthropic`, with Anthropic's server-side refusal fallback turned on (`ANTHROPIC_FALLBACKS=default`). Set it to empty to turn it off.
- **Instagram:** Reels are uploaded straight from the file on disk, so you don't need public hosting for the video. Meta limits how many posts an account can publish through the API in 24 hours.
- **YouTube:** API projects that Google hasn't audited can only upload **private** videos. Make them public in YouTube Studio, or apply for the audit.
- **Ads:** the workflow never spends money. Boosting is your decision, made in Ads Manager (see the report and PLAYBOOK.md §4).
- **Scheduling:** run it twice a week with cron or launchd. Put `AUTO_APPROVE=true` in a separate env file only if you trust unattended posting. Leaving the human approval step in place is the safer default.
- **Tuning:** to change the product scoring, edit `select_products` in `nodes.py`. To change the copy rules, edit `SYSTEM` in `llm.py`. To change the visual style, edit `video.py`.
