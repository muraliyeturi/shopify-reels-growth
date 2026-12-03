# Playbook: Grow Shopify Sales with Instagram Reels, Meta Business Suite and YouTube Shorts

This playbook has two halves:

1. **The strategy:** what to post, why, how to set up Meta Business Suite, and how to turn views into orders.
2. **The machine:** a LangChain + LangGraph workflow in this repo that runs the weekly loop. It pulls Shopify data, picks products, writes Reel scripts with Claude, renders vertical videos, waits for your approval, publishes to Instagram Reels and YouTube Shorts, and links the sales back to each post.

---

## Part 1: The growth model

```
 Shopify data ──► pick products ──► Reels/Shorts ──► views & saves ──► store visits ──► orders
      ▲                                                                               │
      └──────────────── UTM attribution + post insights (weekly loop) ◄───────────────┘
                                      │
                                      └──► winners get paid budget in Meta Ads (you approve it)
```

**Main idea:** organic Reels are a cheap way to test creative. Post often. Measure which products and *angles* lead to orders, not just views. Then put ad money only behind posts that already work.

### The three levers

| Lever | What moves it | Where it lives |
|---|---|---|
| **Reach** | Hooks, posting volume, original content, posting to Shorts as well | Instagram, YouTube |
| **Click-through** | A clear CTA, product tags, a link-in-bio landing page, comment-to-DM automation | IG profile, Meta Business Suite inbox |
| **Conversion** | A product page that matches the video, social proof, offer, fast mobile checkout | Shopify |

If views are high but sales are low, the leak is click-through or conversion, not content. The weekly report from the workflow shows you which one.

---

## Part 2: One-time setup (week 0)

### 2.1 Shopify
- [ ] Install the **Facebook & Instagram** sales channel app (by Meta). It syncs your catalog to Commerce Manager, installs the Meta Pixel, and turns on the **Conversions API** (set data sharing to *Maximum*).
- [ ] Install the **Google & YouTube** app to enable YouTube Shopping product tagging (if your channel is eligible).
- [ ] Create a collection called `as-seen-on-reels` and use it as the link-in-bio landing page. Put the products you are currently featuring at the top.
- [ ] Create a custom app (Settings → Apps → Develop apps) with the Admin API scopes `read_products`, `read_orders` (and `read_all_orders` if you want data older than 60 days). Copy the Admin API access token into `.env`.
- [ ] Check that the mobile product pages load fast, show reviews above the fold, and have a sticky Add to Cart button.

### 2.2 Meta Business Suite
- [ ] Switch Instagram to a **Professional (Business)** account and link it to your Facebook Page in Business Suite.
- [ ] **Commerce Manager:** confirm the catalog synced from Shopify, set up the Shop, and turn on **product tagging** on Instagram.
- [ ] **Inbox → Automations:** set up FAQ replies and keyword replies (for example a comment or DM with "SHOP" gets the product link). Captions on Instagram can't hold clickable links, so this matters.
- [ ] **Events Manager:** confirm the Pixel and Conversions API both receive `ViewContent`, `AddToCart` and `Purchase`, with a good event-match quality score.
- [ ] **Audiences (Ads Manager):** create retargeting audiences: IG engagers (30 days), people who watched 50% of a video (30 days), site visitors (30 days), and purchasers (180 days, to exclude).
- [ ] Create a System User in Business Settings and give it a long-lived token with `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights` and `pages_read_engagement`. Put the token and the IG user ID in `.env`.

> **Note:** Meta Business Suite is a web interface. It has no API of its own. The workflow uses the **Instagram Graph API**, which runs underneath it. Every Reel the workflow posts shows up in Business Suite's Content and Insights tabs, so you still plan, reply and boost from there.

### 2.3 YouTube
- [ ] In Google Cloud Console, enable **YouTube Data API v3** and create an OAuth client ID of type "Desktop app". Download it as `client_secret.json`.
- [ ] **Important:** API projects that Google hasn't audited can only upload **private** videos. Until your project passes the YouTube API compliance audit, keep `YOUTUBE_PRIVACY=private` and make each video public in YouTube Studio. You can also schedule them there.
- [ ] Add your store link to the channel header and "Links" section. Links in Shorts descriptions are not clickable, so use product tags or a "related video" link to a longer video instead.

---

## Part 3: Content strategy

### 3.1 Content pillars (rotate them; the workflow tags each post with an `angle`)

| Angle | What it looks like | Best for |
|---|---|---|
| `problem_solution` | "Tired of X? This fixes it in 5 seconds." | Products that solve a clear problem |
| `demo` | The product doing its thing, close-up, with no talking | Products that look good in motion |
| `social_proof` | A real review on screen plus the product in use | Products with lots of reviews |
| `unboxing_asmr` | Packaging, texture, sound | Gifts, beauty, premium items |
| `comparison` | "Cheap version vs ours" | Higher-priced products |
| `behind_the_scenes` | Making, packing, founder story | Building trust in the brand |
| `offer` | Limited drop, bundle, free-shipping threshold | Turning warm viewers into buyers |

### 3.2 How each Reel is built (and what the LLM is asked to write)
1. **Hook (0–2s):** say the pattern break or the payoff right away. Don't start with your logo.
2. **Value (2–12s):** 3 or 4 quick beats with on-screen text. Assume viewers have the sound off.
3. **Proof (optional):** a review, a number, or a before-and-after.
4. **CTA (last 2s):** one action only: "Comment SHOP", "Tap the tag", or "Link in bio".
5. **Caption:** a one-line hook, 2 or 3 lines of benefits, the CTA, and 3–5 specific hashtags (no hashtag walls).

### 3.3 Cadence
- **Instagram Reels:** 4–7 per week. The workflow defaults to 3 per run, and you can run it twice a week.
- **YouTube Shorts:** the same videos, cross-posted. It costs almost nothing extra and reaches a different audience.
- **Stories:** reshare every Reel with a link sticker to the product. Do this by hand in the app or in the Business Suite Planner.
- **Long-form YouTube (optional, monthly):** a "Top 5 products this month" roundup that links to the Shorts.

### 3.4 Audio
API uploads can't attach Instagram's library of trending songs. The workflow uses a voice-over or silence, plus burned-in text. To use a trending sound, open the Reel in the Instagram app as a draft, or use your own licensed music. Never use copyrighted music you have no license for.

---

## Part 4: Paid amplification (always approved by a person)

The workflow **never spends money**. Each week its report suggests what to boost, and you decide.

**Rules for boosting a Reel:**
- It's in the top 20% of your recent Reels for **saves and shares per view**, *and*
- It has at least one attributed order, or clearly more product-page visits than your other Reels.

**How to boost:**
1. In Business Suite or Ads Manager, run it as a **Sales** campaign (Advantage+ Shopping or manual), using the existing post so its social proof carries over.
2. Start with a small daily budget per creative. Let it run for 3–5 days before you judge it.
3. Retarget video viewers and IG engagers with a catalog or collection ad.
4. Exclude people who bought in the last 180 days, unless you're selling a consumable.
5. Turn off creatives whose cost per purchase is above your target after enough spend to judge, and move the budget to winners.

**Working with creators:** send product to 5–10 micro-creators who fit your brand. Get permission to run **Partnership Ads** on their Reels. These usually beat brand-made creative on cold audiences.

---

## Part 5: Measurement

### 5.1 Attribution
Every post gets a link with UTM tags:
`?utm_source=instagram|youtube&utm_medium=reel|short&utm_campaign=<run-date>&utm_content=<product-handle>`

The workflow reads each Shopify order's `customerJourneySummary` (the UTM tags of the first and last visit) and connects orders back to posts. Meta's own attribution (Pixel + Conversions API) shows up separately in Ads Manager. Expect the two to disagree. Use both and look for trends.

### 5.2 KPIs (check them weekly; set your own targets from your first 4 weeks)

| Stage | Metric | Source |
|---|---|---|
| Reach | Views, reach, share of non-followers | IG insights / YouTube stats |
| Resonance | Saves + shares per 1,000 views, watch-through rate | IG insights |
| Intent | Profile visits, link taps, DM keyword triggers | Business Suite Insights / Inbox |
| Traffic | Sessions with `utm_source=instagram/youtube` | Shopify Analytics |
| Revenue | Attributed orders and revenue per post and per angle | Workflow report |
| Efficiency | Cost per purchase, ROAS on boosted posts | Ads Manager |

### 5.3 Test one thing at a time
Each week, change **one** variable across posts: the hook style, the angle, the video length, or the CTA. The ledger records the angle of every post, so the next run's planner knows which angles are working and favors them.

---

## Part 6: 30-day rollout

| Week | Focus | Actions |
|---|---|---|
| 0 | Setup | Part 2 checklist. Run the workflow with `DRY_RUN=true` and review the videos it renders. |
| 1 | Baseline | 2 runs × 3 Reels, all angles mixed. Cross-post to Shorts. No ad spend. |
| 2 | Learn | Read the report. Drop the 2 weakest angles and double the best one. Turn on DM automation. |
| 3 | Amplify | Boost the top 1–2 Reels (Part 4). Start the creator outreach. |
| 4 | Scale | Move budget to the creatives that win on cost per purchase. Use the top Shorts for a long-form roundup. Set next month's targets. |

### Weekly operating rhythm (about 30 minutes of your time)
- **Mon:** `python run.py` → review the scripts and videos in the terminal → approve → it posts.
- **Wed:** reply to comments and DMs in the Business Suite Inbox. Reshare the Reels to Stories.
- **Thu:** `python run.py` again (the second batch).
- **Fri:** read `output/report-*.md`. Make the boost decisions in Ads Manager.

---

## Part 7: How the workflow works (LangGraph design)

```
START
  │
  ▼
fetch_store_data ─── Shopify Admin GraphQL: active products and 30 days of orders (with UTM tags)
  │
  ▼
analyze_performance ─ updates IG/YouTube stats for past posts, links orders to posts,
  │                   ranks angles by orders, saves and views
  ▼
select_products ───── scores products on sales, stock and how recently they were featured
  │
  ▼
plan_content ──────── Claude via LangChain: hook, beats, voice-over, caption, YouTube title/description
  │                   (uses the angles that are winning)
  ▼
render_videos ─────── Pillow + ffmpeg → 1080×1920 MP4 (optional macOS voice-over)
  │
  ▼
human_review ──────── LangGraph interrupt(): approve, reject or edit each Reel
  │                   (state is saved in SQLite, so you can stop and resume later)
  ├──────────────┬──────────────── nothing approved ─────┐
  ▼              ▼                                       │
publish_instagram  publish_youtube     (run in parallel) │
  │              │                                       │
  └──────┬───────┘                                       │
         ▼                                               │
      report ◄───────────────────────────────────────────┘
         │   writes to the ledger, a markdown report, and boost suggestions
         ▼
        END
```

**Design choices:**
- **A deterministic graph, not a free-roaming agent.** Publishing is public and hard to undo, so the order of steps is fixed in code. The LLM only writes the copy.
- **A person must approve before anything is published.** `interrupt()` pauses the graph, and the SQLite checkpointer lets you resume it from another terminal session.
- **Parallel fan-out** to Instagram and YouTube, using reducer-merged state (`publish_results`).
- **A closed loop:** the ledger (`growth.db`) holds every post's angle, stats and attributed revenue, and the next run's planner reads it.
- **Dry-run first:** `DRY_RUN=true` uses sample products and fake publishing, so you can see the whole pipeline before connecting real accounts.

See [README.md](README.md) for setup and commands.
