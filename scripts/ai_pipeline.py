#!/usr/bin/env python3
"""AI content & demand-scoring pipeline for Countertop25 (Python 3 stdlib only).

Supports:
- Gemini Interactions API (REST) with structured JSON schema when GEMINI_API_KEY is set.
- High-craft deterministic fallback per product so builds/CI never fail without a key.
- Strict Amazon Associates / FTC compliance sanitizer (removes accidental hardcoded prices).
- Exports:
  * data/generated_content.json
  * content/pinterest_bulk.csv
  * content/weekly_digest.md
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "catalog.json"
CONFIG_PATH = ROOT / "config" / "affiliates.json"
GENERATED_PATH = ROOT / "data" / "generated_content.json"
CONTENT_DIR = ROOT / "content"
PINTEREST_CSV_PATH = CONTENT_DIR / "pinterest_bulk.csv"
DIGEST_MD_PATH = CONTENT_DIR / "weekly_digest.md"

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_API_REVISION = "2026-05-20"

# Matches standalone currency amounts like $14.99, $12, $19.95 unless preceded by "Under " / "under ".
SPECIFIC_PRICE_RE = re.compile(r"(?i)(?<!under\s)\$\d+(?:\.\d{1,2})?(?!\s*(?:tier))")

BOARD_MAP = {
    "coffee": "Coffee Bar Upgrades Under $25",
    "meal-prep": "Meal Prep Kitchen Hacks Under $25",
    "cooking": "Everyday Cooking Tools Under $25",
    "space-savers": "Small Apartment Kitchen Finds",
}

CONTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "seo_meta_description": {"type": "string"},
        "editorial_angle": {"type": "string"},
        "pinterest_title": {"type": "string"},
        "pinterest_description": {"type": "string"},
        "pinterest_overlay_hook": {"type": "string"},
        "pinterest_hashtags": {
            "type": "array",
            "items": {"type": "string"},
        },
        "video_hook_3s": {"type": "string"},
        "video_demo_beats": {
            "type": "array",
            "items": {"type": "string"},
        },
        "video_cta": {"type": "string"},
        "video_caption": {"type": "string"},
        "video_hashtags": {
            "type": "array",
            "items": {"type": "string"},
        },
        "newsletter_blurb": {"type": "string"},
    },
    "required": [
        "seo_meta_description",
        "editorial_angle",
        "pinterest_title",
        "pinterest_description",
        "pinterest_overlay_hook",
        "pinterest_hashtags",
        "video_hook_3s",
        "video_demo_beats",
        "video_cta",
        "video_caption",
        "video_hashtags",
        "newsletter_blurb",
    ],
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def enforce_compliance_text(text: str) -> str:
    """Strip accidental hardcoded product prices while preserving 'Under $25' tier wording."""
    if not text:
        return ""
    cleaned = SPECIFIC_PRICE_RE.sub("Under $25", text)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def sanitize_structure(obj: Any) -> Any:
    if isinstance(obj, str):
        return enforce_compliance_text(obj)
    if isinstance(obj, list):
        return [sanitize_structure(item) for item in obj]
    if isinstance(obj, dict):
        return {k: sanitize_structure(v) for k, v in obj.items()}
    return obj


def compute_demand_score(product: dict[str, Any]) -> int:
    """Weighted 0-100 score combining impulse signals and commission leverage."""
    signals = product.get("impulse_signals", {})
    urgency = float(signals.get("problem_urgency", 5))
    visual = float(signals.get("visual_demo_score", 5))
    gift = float(signals.get("giftability", 5))
    repeat = float(signals.get("repeat_or_halo_score", 5))
    compact = float(signals.get("compactness", 5))
    comm = float(product.get("amazon_commission_pct", 3.0))

    # Normalize weighted signal score to 0..88
    weighted_signals = (
        urgency * 0.25
        + visual * 0.26
        + repeat * 0.22
        + gift * 0.14
        + compact * 0.13
    )
    signal_points = (weighted_signals / 10.0) * 88.0
    # Commission bonus scaled up to 12 pts (4.5% Amazon Kitchen gets ~10.8, 5% gets 12)
    commission_points = min(12.0, (comm / 5.0) * 12.0)

    return max(0, min(100, round(signal_points + commission_points)))


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "kitchen-find"


def generate_deterministic(product: dict[str, Any]) -> dict[str, Any]:
    """Create rich, specific, compliance-safe copy without requiring an external LLM key."""
    name = product["name"]
    brand = product["brand"]
    category = product["category"]
    tier = product["price_tier"]
    problem = product["problem_solved"].rstrip(".")
    headline = product["headline"]
    summary = product["summary"]
    pros = product.get("pros", [])
    cons = product.get("cons", [])
    best_for = product.get("best_for", "everyday home cooks")

    board = BOARD_MAP.get(category, "Smart Kitchen Finds Under $25")
    cat_tag = {
        "coffee": "#CoffeeHacks",
        "meal-prep": "#MealPrepIdeas",
        "cooking": "#CookingTools",
        "space-savers": "#SmallKitchenHacks",
    }.get(category, "#KitchenFinds")

    first_pro = pros[0] if pros else "Handles the job quickly with zero learning curve"
    second_pro = pros[1] if len(pros) > 1 else "Compact footprint that fits in tight kitchens"
    main_con = cons[0] if cons else "Best for everyday home use rather than commercial kitchens"

    overlay_hook = {
        "zulay-milk-frother": "Cafe Foam in 15 Seconds",
        "etekcity-food-scale": "Ditch 6 Measuring Cups",
        "thermopro-tp03-thermometer": "Zero Dry Chicken Nights",
        "snap-n-strain-colander": "Free Up a Whole Cabinet",
        "fullstar-vegetable-chopper": "Dice Onions in 10 Seconds",
        "oxo-swivel-peeler": "The Quiet Prep Upgrade",
        "hario-v60-dripper": "Why Baristas Love Plastic",
        "dash-mini-waffle-maker": "Single-Serve Brunch Hero",
        "microplane-classic-zester": "Instant Flavor Upgrade",
        "bodum-brazil-french-press": "Bold Coffee, Zero Pods",
        "dash-rapid-egg-cooker": "Easy-Peel Eggs Every Time",
        "lodge-silicone-handle-holder": "Save Your Hands From Cast Iron",
    }.get(product["slug"], f"{tier}: Daily Kitchen Upgrade")

    seo_meta = (
        f"{name} ({tier}): Honest breakdown of who should buy it, how it fixes "
        f"{problem.lower()}, real pros and cons, and live Amazon link."
    )
    if len(seo_meta) > 160:
        seo_meta = seo_meta[:157].rstrip(" ,.;") + "..."

    return sanitize_structure(
        {
            "seo_meta_description": seo_meta,
            "editorial_angle": f"Built to solve one stubborn habit: {problem}. Best matched for {best_for}",
            "pinterest_pin": {
                "title": f"{name} — {headline}",
                "description": (
                    f"Tired of {problem.lower()}? {summary} "
                    f"Highlights: {first_pro}. Honest catch: {main_con}. "
                    f"Browse our full pros/cons review and check the live listing in the Under $25 tier. "
                    f"As an Amazon Associate I earn from qualifying purchases."
                ),
                "overlay_hook": overlay_hook,
                "board": board,
                "hashtags": [
                    "#KitchenFindsUnder25",
                    "#AmazonKitchenFinds",
                    cat_tag,
                    "#SmartHomeKitchen",
                    "#Countertop25",
                ],
            },
            "short_video_script": {
                "hook_3s": f"Stop fighting {problem.lower()} — this {tier.lower()} upgrade fixes it fast.",
                "demo_beats": [
                    f"0-3s: Show the daily annoyance before reaching for the {brand} tool.",
                    f"3-10s: Close-up demo in action — highlight: {first_pro}.",
                    f"10-15s: Show storage/cleanup payoff — {second_pro}. Keep it honest: {main_con}.",
                    "15-20s: On-screen text: 'Under $25 Tier — link in bio to check live Amazon price.'",
                ],
                "cta": "Full honest review & live price link via Countertop25 in bio (affiliate link).",
                "caption": (
                    f"{headline}. We ranked the {name} for real daily payoff, small-space fit, "
                    f"and honest tradeoffs. #ad #AmazonFinds"
                ),
                "hashtags": [
                    "#KitchenGadgets",
                    "#AmazonFinds",
                    "#Under25Finds",
                    cat_tag,
                    "#KitchenUpgrade",
                ],
            },
            "newsletter_blurb": (
                f"**{name}** ({tier}) — {headline}. "
                f"{summary} *Keep in mind:* {main_con}."
            ),
            "generator_mode": "deterministic",
        }
    )


def generate_with_gemini(
    product: dict[str, Any], api_key: str, model: str
) -> dict[str, Any] | None:
    """Call Gemini Interactions API REST endpoint with structured JSON output."""
    prompt = (
        "You are an honest, concise US kitchen editorial writer for Countertop25. "
        "Generate SEO metadata, a Pinterest pin package, a 20-second vertical video script, "
        "and a one-paragraph newsletter blurb for this kitchen product.\n"
        "STRICT COMPLIANCE RULES:\n"
        "- NEVER invent or write any exact dollar price (no $9.99, no $14, no $19.95). "
        "Only refer to the price tier label such as 'Under $25 Tier' or 'Under $15 Tier'.\n"
        "- Keep copy grounded, specific, plain-spoken English (US audience). No hype clichés.\n"
        "- Include one honest tradeoff from the provided cons list.\n"
        "- Mention FTC/Amazon affiliate disclosure naturally in the Pinterest description.\n\n"
        f"Product JSON:\n{json.dumps(product, ensure_ascii=False)}"
    )

    payload = {
        "model": model,
        "input": prompt,
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": CONTENT_SCHEMA,
        },
    }

    req = urllib.request.Request(
        GEMINI_INTERACTIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": GEMINI_API_REVISION,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[ai_pipeline] Gemini fallback for {product['slug']}: {exc}", file=sys.stderr)
        return None

    # Extract text from Interactions API response (supports output_text or outputs[-1].text)
    raw_text = body.get("output_text")
    if not raw_text:
        outputs = body.get("outputs") or []
        if outputs and isinstance(outputs, list):
            last = outputs[-1]
            if isinstance(last, dict):
                raw_text = last.get("text")
                if not raw_text and isinstance(last.get("content"), list):
                    for part in last["content"]:
                        if isinstance(part, dict) and part.get("type") == "text":
                            raw_text = part.get("text")
                            break
    if not raw_text:
        print(f"[ai_pipeline] Empty Gemini output for {product['slug']}", file=sys.stderr)
        return None

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        print(f"[ai_pipeline] Invalid JSON from Gemini for {product['slug']}: {exc}", file=sys.stderr)
        return None

    board = BOARD_MAP.get(product["category"], "Smart Kitchen Finds Under $25")
    return sanitize_structure(
        {
            "seo_meta_description": str(parsed.get("seo_meta_description", ""))[:160],
            "editorial_angle": str(parsed.get("editorial_angle", "")),
            "pinterest_pin": {
                "title": str(parsed.get("pinterest_title", product["name"]))[:100],
                "description": str(parsed.get("pinterest_description", "")),
                "overlay_hook": str(parsed.get("pinterest_overlay_hook", product["price_tier"]))[:42],
                "board": board,
                "hashtags": list(parsed.get("pinterest_hashtags", []))[:6],
            },
            "short_video_script": {
                "hook_3s": str(parsed.get("video_hook_3s", "")),
                "demo_beats": list(parsed.get("video_demo_beats", []))[:4],
                "cta": str(parsed.get("video_cta", "")),
                "caption": str(parsed.get("video_caption", "")),
                "hashtags": list(parsed.get("video_hashtags", []))[:6],
            },
            "newsletter_blurb": str(parsed.get("newsletter_blurb", "")),
            "generator_mode": f"gemini:{model}",
        }
    )


def add_candidate_product(
    catalog: dict[str, Any], name: str, category: str, problem: str, asin: str
) -> dict[str, Any]:
    """Append a candidate product to catalog.json for rapid expansion."""
    valid_cats = {c["id"] for c in catalog["categories"]}
    if category not in valid_cats:
        raise ValueError(f"Invalid category '{category}'. Choose one of: {sorted(valid_cats)}")
    slug = slugify(name)
    existing_slugs = {p["slug"] for p in catalog["products"]}
    if slug in existing_slugs:
        print(f"[ai_pipeline] Product '{slug}' already exists in catalog.", file=sys.stderr)
        return catalog["products"][0]

    fallback_alt = next(
        (p["slug"] for p in catalog["products"] if p["category"] == category),
        catalog["products"][0]["slug"],
    )
    brand = name.split()[0]
    product = {
        "slug": slug,
        "name": name.strip(),
        "brand": brand,
        "asin": asin.strip().upper() if asin else "B000000000",
        "search_query": name.strip(),
        "category": category,
        "price_tier": "Under $25 Tier",
        "amazon_commission_pct": 4.5,
        "icon": "scale" if category == "meal-prep" else "frother",
        "impulse_signals": {
            "problem_urgency": 8,
            "visual_demo_score": 8,
            "giftability": 7,
            "repeat_or_halo_score": 8,
            "compactness": 8,
        },
        "problem_solved": problem.strip().rstrip(".") + ".",
        "headline": f"Practical Upgrade for {problem.strip().rstrip('.')}",
        "summary": enforce_compliance_text(
            f"A focused Under $25 tier pick aimed at solving {problem.strip().rstrip('.').lower()} with minimal clutter."
        ),
        "why_it_works": enforce_compliance_text(
            f"Removes friction from daily kitchen prep by tackling {problem.strip().rstrip('.').lower()} directly."
        ),
        "pros": [
            "Single-purpose simplicity that gets reached for every week",
            "Compact storage profile suited for crowded drawers",
            "Easy cleanup that lowers the barrier to home cooking",
        ],
        "cons": [
            "Verify exact dimensions and retailer ratings on the live listing before buying",
            "Built for everyday household use rather than commercial batch volume",
        ],
        "best_for": f"Home cooks looking for a simple fix for {problem.strip().rstrip('.').lower()}.",
        "skip_if": "You already own an equivalent multi-function countertop tool you love.",
        "alternative_slug": fallback_alt,
        "finder_tags": [category, "tiny-kitchen", "daily-ritual", "beginner"],
        "palette": {"accent": "#B84A27", "surface": "#F6ECE6"},
        "secondary_offers": [],
    }
    catalog["products"].append(product)
    save_json(CATALOG_PATH, catalog)
    print(f"[ai_pipeline] Added candidate '{slug}' to {CATALOG_PATH}")
    return product


def export_pinterest_csv(
    catalog: dict[str, Any], generated: dict[str, Any], site_url: str
) -> None:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    items = generated["items"]
    ordered_products = sorted(
        catalog["products"],
        key=lambda p: items[p["slug"]]["priority_rank"],
    )
    fieldnames = [
        "Title",
        "Media URL",
        "Pinterest board",
        "Description",
        "Link",
        "Publish date",
        "Keywords",
    ]
    start_date = dt.date.today() + dt.timedelta(days=1)
    with PINTEREST_CSV_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for idx, product in enumerate(ordered_products):
            slug = product["slug"]
            pin = items[slug]["pinterest_pin"]
            pub_date = (start_date + dt.timedelta(days=idx)).isoformat() + "T14:00:00"
            hashtags = " ".join(pin.get("hashtags", []))
            desc = f"{pin['description']} {hashtags}".strip()
            writer.writerow(
                {
                    "Title": pin["title"],
                    "Media URL": f"{site_url.rstrip('/')}/assets/pins/{slug}.svg",
                    "Pinterest board": pin["board"],
                    "Description": desc[:500],
                    "Link": f"{site_url.rstrip('/')}/picks/{slug}/?src=pinterest&utm_campaign=launch",
                    "Publish date": pub_date,
                    "Keywords": ", ".join(h.lstrip("#") for h in pin.get("hashtags", [])),
                }
            )


def export_weekly_digest(
    catalog: dict[str, Any], generated: dict[str, Any], site_url: str, disclosure: str
) -> None:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    items = generated["items"]
    ordered = sorted(
        catalog["products"],
        key=lambda p: items[p["slug"]]["priority_rank"],
    )
    top5 = ordered[:5]
    lines = [
        f"# Countertop25 Weekly Digest — {generated['generated_at'][:10]}",
        "",
        "Five everyday kitchen & coffee upgrades in the Under $25 tier, ranked by demand score.",
        "",
        f"> *{disclosure}*",
        "",
    ]
    for p in top5:
        entry = items[p["slug"]]
        link = f"{site_url.rstrip('/')}/go/{p['slug']}/?src=newsletter"
        review_link = f"{site_url.rstrip('/')}/picks/{p['slug']}/?src=newsletter"
        lines.extend(
            [
                f"## #{entry['priority_rank']} · {p['name']} (Demand Score: {entry['demand_score']}/100)",
                "",
                entry["newsletter_blurb"],
                "",
                f"- Honest review: {review_link}",
                f"- Check live listing: {link}",
                "",
            ]
        )
    lines.extend(
        [
            "---",
            f"Generated by Countertop25 AI Pipeline (`{generated['pipeline_mode']}`).",
        ]
    )
    DIGEST_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_pipeline(
    no_overwrite_fresh: bool = False,
    fresh_days: int = 7,
    force_deterministic: bool = False,
) -> dict[str, Any]:
    catalog = load_json(CATALOG_PATH)
    config = load_json(CONFIG_PATH)
    site_url = os.environ.get("SITE_URL") or config.get("site_url", "https://ivanzitus.github.io/countertop25")

    existing: dict[str, Any] = {}
    if GENERATED_PATH.exists():
        try:
            existing = load_json(GENERATED_PATH)
        except json.JSONDecodeError:
            existing = {}

    now = dt.datetime.now(dt.timezone.utc)
    now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    api_key = "" if force_deterministic else os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL

    existing_items = existing.get("items", {})
    items: dict[str, Any] = {}
    used_gemini = False

    for product in catalog["products"]:
        slug = product["slug"]
        score = compute_demand_score(product)
        prev = existing_items.get(slug)

        keep_existing = False
        if no_overwrite_fresh and prev and prev.get("generated_at"):
            try:
                ts = dt.datetime.fromisoformat(prev["generated_at"].replace("Z", "+00:00"))
                if (now - ts).days < fresh_days:
                    keep_existing = True
            except ValueError:
                keep_existing = False

        if keep_existing and prev:
            entry = dict(prev)
            entry["demand_score"] = score
        else:
            generated_entry = None
            if api_key:
                generated_entry = generate_with_gemini(product, api_key, model)
                if generated_entry:
                    used_gemini = True
            if not generated_entry:
                generated_entry = generate_deterministic(product)
            entry = {
                **generated_entry,
                "demand_score": score,
                "generated_at": now_iso,
            }
        items[slug] = entry

    ranked_slugs = sorted(
        items.keys(),
        key=lambda s: (-items[s]["demand_score"], s),
    )
    for rank, slug in enumerate(ranked_slugs, start=1):
        items[slug]["priority_rank"] = rank

    pipeline_mode = f"gemini:{model}" if used_gemini else "deterministic"
    output = {
        "schema_version": 1,
        "generated_at": now_iso,
        "pipeline_mode": pipeline_mode,
        "total_products": len(items),
        "ranking": ranked_slugs,
        "items": items,
    }

    save_json(GENERATED_PATH, output)
    export_pinterest_csv(catalog, output, site_url)
    export_weekly_digest(catalog, output, site_url, config["disclosure_full"])
    print(
        f"[ai_pipeline] Generated {len(items)} items (mode={pipeline_mode}) -> "
        f"{GENERATED_PATH.name}, {PINTEREST_CSV_PATH.name}, {DIGEST_MD_PATH.name}"
    )
    return output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Countertop25 AI content & scoring pipeline")
    parser.add_argument(
        "--no-overwrite-fresh",
        action="store_true",
        help="Keep items generated within the last --fresh-days days.",
    )
    parser.add_argument(
        "--fresh-days",
        type=int,
        default=7,
        help="Freshness window in days when --no-overwrite-fresh is set.",
    )
    parser.add_argument(
        "--deterministic",
        action="store_true",
        help="Skip Gemini API call and use local deterministic generator.",
    )
    parser.add_argument("--add-candidate", help="Name of a new product candidate to add.")
    parser.add_argument("--category", default="cooking", help="Category ID for --add-candidate.")
    parser.add_argument("--problem", default="", help="Core problem solved by --add-candidate.")
    parser.add_argument("--asin", default="", help="Optional 10-char Amazon ASIN.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.add_candidate:
        if not args.problem:
            raise SystemExit("--problem is required when using --add-candidate")
        catalog = load_json(CATALOG_PATH)
        add_candidate_product(catalog, args.add_candidate, args.category, args.problem, args.asin)
    run_pipeline(
        no_overwrite_fresh=args.no_overwrite_fresh,
        fresh_days=args.fresh_days,
        force_deterministic=args.deterministic,
    )


if __name__ == "__main__":
    main()
