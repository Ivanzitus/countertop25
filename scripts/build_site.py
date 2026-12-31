#!/usr/bin/env python3
"""Static site generator for Countertop25 (Python 3 stdlib only).

Compiles:
  config/affiliates.json + data/catalog.json + data/generated_content.json
Into:
  dist/
    index.html
    404.html
    .nojekyll
    robots.txt
    sitemap.xml
    assets/styles.css
    assets/app.js
    assets/catalog-runtime.json
    assets/pins/<slug>.svg
    picks/<slug>/index.html
    go/<slug>/index.html
    studio/index.html
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import textwrap
import urllib.parse
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "affiliates.json"
CATALOG_PATH = ROOT / "data" / "catalog.json"
GENERATED_PATH = ROOT / "data" / "generated_content.json"
DIST_DIR = ROOT / "dist"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def normalize_base_path(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw or raw == "/":
        return ""
    if not raw.startswith("/"):
        raw = "/" + raw
    return raw.rstrip("/")


def href_for(base_path: str, route: str) -> str:
    """Build portable internal href with exact base_path prefix."""
    clean = route.lstrip("/")
    if not clean:
        return f"{base_path}/" if base_path else "/"
    return f"{base_path}/{clean}"


def build_affiliate_urls(
    product: dict[str, Any], config: dict[str, Any]
) -> dict[str, dict[str, str]]:
    """Resolve outbound affiliate URLs dynamically from config + env vars."""
    tag = (
        os.environ.get("AMAZON_US_TAG", "").strip()
        or config.get("amazon_us_tag", "YOURTAG-20").strip()
        or "YOURTAG-20"
    )
    networks = config.get("networks", {})
    amazon_cfg = networks.get("amazon", {})
    asin = (product.get("asin") or "").strip()
    query = urllib.parse.quote_plus(product.get("search_query") or product["name"])

    if asin and len(asin) == 10 and asin != "B000000000":
        amazon_url = amazon_cfg.get(
            "url_template", "https://www.amazon.com/dp/{asin}?tag={amazon_us_tag}"
        ).format(asin=asin, amazon_us_tag=urllib.parse.quote_plus(tag))
    else:
        amazon_url = amazon_cfg.get(
            "search_template", "https://www.amazon.com/s?k={query}&tag={amazon_us_tag}"
        ).format(query=query, amazon_us_tag=urllib.parse.quote_plus(tag))

    offers: dict[str, dict[str, str]] = {
        "amazon": {
            "label": amazon_cfg.get("label", "Amazon US"),
            "cta": amazon_cfg.get("cta", "Check Live Price on Amazon"),
            "url": amazon_url,
        }
    }

    temu_base = os.environ.get("TEMU_AFFILIATE_BASE", "").strip()
    impact_base = os.environ.get("IMPACT_PARTNER_BASE", "").strip()

    for sec in product.get("secondary_offers", []):
        net = sec.get("network", "").strip().lower()
        explicit_url = (sec.get("url") or "").strip()
        label = sec.get("label") or networks.get(net, {}).get("cta", "Compare Retailer")
        resolved_url = ""
        if explicit_url:
            resolved_url = explicit_url
        elif net == "temu" and temu_base:
            sep = "&" if "?" in temu_base else "?"
            resolved_url = f"{temu_base}{sep}q={query}"
        elif net == "impact" and impact_base:
            sep = "&" if "?" in impact_base else "?"
            resolved_url = f"{impact_base}{sep}product={urllib.parse.quote_plus(product['slug'])}"
        if resolved_url:
            offers[net] = {
                "label": networks.get(net, {}).get("label", net.title()),
                "cta": label,
                "url": resolved_url,
            }

    return offers


def product_icon_svg(icon: str, accent: str, size: int = 88) -> str:
    """Bespoke minimalist geometric line-art SVG per kitchen tool."""
    stroke = esc(accent)
    shapes = {
        "frother": (
            f'<line x1="48" y1="16" x2="48" y2="56" stroke="{stroke}" stroke-width="3.5" stroke-linecap="round"/>'
            f'<rect x="42" y="14" width="12" height="24" rx="6" fill="{stroke}" fill-opacity="0.16" stroke="{stroke}" stroke-width="2.5"/>'
            f'<ellipse cx="48" cy="68" rx="14" ry="5" fill="none" stroke="{stroke}" stroke-width="2.5"/>'
            f'<ellipse cx="48" cy="62" rx="11" ry="4" fill="none" stroke="{stroke}" stroke-width="2"/>'
            f'<path d="M26 78 C36 84, 60 84, 70 78" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" opacity="0.5"/>'
        ),
        "scale": (
            f'<rect x="16" y="34" width="64" height="44" rx="10" fill="{stroke}" fill-opacity="0.12" stroke="{stroke}" stroke-width="2.8"/>'
            f'<circle cx="48" cy="52" r="14" fill="none" stroke="{stroke}" stroke-width="2.2" stroke-dasharray="4 3"/>'
            f'<rect x="34" y="65" width="28" height="7" rx="3" fill="{stroke}" fill-opacity="0.28"/>'
            f'<line x1="28" y1="26" x2="68" y2="26" stroke="{stroke}" stroke-width="3.5" stroke-linecap="round"/>'
            f'<line x1="48" y1="26" x2="48" y2="34" stroke="{stroke}" stroke-width="2.8"/>'
        ),
        "thermometer": (
            f'<rect x="34" y="16" width="28" height="40" rx="14" fill="{stroke}" fill-opacity="0.14" stroke="{stroke}" stroke-width="2.8"/>'
            f'<rect x="40" y="25" width="16" height="10" rx="3" fill="{stroke}" fill-opacity="0.32"/>'
            f'<circle cx="48" cy="45" r="4" fill="{stroke}"/>'
            f'<path d="M48 56 L48 80" stroke="{stroke}" stroke-width="3" stroke-linecap="round"/>'
            f'<circle cx="48" cy="80" r="2.2" fill="{stroke}"/>'
        ),
        "strainer": (
            f'<path d="M18 40 C18 68, 78 68, 78 40 Z" fill="{stroke}" fill-opacity="0.14" stroke="{stroke}" stroke-width="2.8" stroke-linejoin="round"/>'
            f'<rect x="14" y="32" width="10" height="12" rx="4" fill="{stroke}"/>'
            f'<rect x="72" y="32" width="10" height="12" rx="4" fill="{stroke}"/>'
            f'<circle cx="36" cy="52" r="2.5" fill="{stroke}"/>'
            f'<circle cx="48" cy="56" r="2.5" fill="{stroke}"/>'
            f'<circle cx="60" cy="52" r="2.5" fill="{stroke}"/>'
            f'<path d="M36 72 L36 80 M48 74 L48 82 M60 72 L60 80" stroke="{stroke}" stroke-width="2" stroke-linecap="round" opacity="0.55"/>'
        ),
        "chopper": (
            f'<rect x="20" y="42" width="56" height="36" rx="8" fill="{stroke}" fill-opacity="0.12" stroke="{stroke}" stroke-width="2.8"/>'
            f'<path d="M18 42 L78 24" stroke="{stroke}" stroke-width="4" stroke-linecap="round"/>'
            f'<line x1="34" y1="44" x2="34" y2="76" stroke="{stroke}" stroke-width="1.8" opacity="0.5"/>'
            f'<line x1="48" y1="44" x2="48" y2="76" stroke="{stroke}" stroke-width="1.8" opacity="0.5"/>'
            f'<line x1="62" y1="44" x2="62" y2="76" stroke="{stroke}" stroke-width="1.8" opacity="0.5"/>'
            f'<line x1="22" y1="58" x2="74" y2="58" stroke="{stroke}" stroke-width="1.8" opacity="0.5"/>'
        ),
        "peeler": (
            f'<rect x="39" y="44" width="18" height="36" rx="9" fill="{stroke}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2.8"/>'
            f'<path d="M44 44 L44 18 L52 18 L52 44" fill="none" stroke="{stroke}" stroke-width="2.8" stroke-linejoin="round"/>'
            f'<line x1="48" y1="22" x2="48" y2="38" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<circle cx="48" cy="70" r="3" fill="{stroke}"/>'
        ),
        "v60": (
            f'<path d="M22 24 L74 24 L54 62 L42 62 Z" fill="{stroke}" fill-opacity="0.14" stroke="{stroke}" stroke-width="2.8" stroke-linejoin="round"/>'
            f'<path d="M32 34 C42 39, 54 39, 64 34" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" opacity="0.6"/>'
            f'<path d="M38 46 C44 50, 52 50, 58 46" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" opacity="0.6"/>'
            f'<rect x="28" y="62" width="40" height="6" rx="3" fill="{stroke}"/>'
            f'<path d="M48 70 L48 80" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round"/>'
            f'<circle cx="48" cy="83" r="2.2" fill="{stroke}"/>'
        ),
        "waffle": (
            f'<circle cx="48" cy="50" r="28" fill="{stroke}" fill-opacity="0.14" stroke="{stroke}" stroke-width="2.8"/>'
            f'<line x1="32" y1="40" x2="64" y2="40" stroke="{stroke}" stroke-width="2.2"/>'
            f'<line x1="30" y1="50" x2="66" y2="50" stroke="{stroke}" stroke-width="2.2"/>'
            f'<line x1="32" y1="60" x2="64" y2="60" stroke="{stroke}" stroke-width="2.2"/>'
            f'<line x1="38" y1="34" x2="38" y2="66" stroke="{stroke}" stroke-width="2.2"/>'
            f'<line x1="48" y1="32" x2="48" y2="68" stroke="{stroke}" stroke-width="2.2"/>'
            f'<line x1="58" y1="34" x2="58" y2="66" stroke="{stroke}" stroke-width="2.2"/>'
            f'<rect x="42" y="16" width="12" height="7" rx="3" fill="{stroke}"/>'
        ),
        "zester": (
            f'<path d="M22 70 L66 26 C70 22, 76 28, 72 32 L28 76 Z" fill="{stroke}" fill-opacity="0.14" stroke="{stroke}" stroke-width="2.6" stroke-linejoin="round"/>'
            f'<circle cx="44" cy="50" r="1.8" fill="{stroke}"/>'
            f'<circle cx="52" cy="42" r="1.8" fill="{stroke}"/>'
            f'<circle cx="60" cy="34" r="1.8" fill="{stroke}"/>'
            f'<circle cx="38" cy="58" r="1.8" fill="{stroke}"/>'
            f'<path d="M22 70 L16 76 C14 78, 18 82, 20 80 L28 76" fill="{stroke}" fill-opacity="0.35" stroke="{stroke}" stroke-width="2.4" stroke-linejoin="round"/>'
        ),
        "french-press": (
            f'<rect x="28" y="30" width="40" height="48" rx="6" fill="{stroke}" fill-opacity="0.13" stroke="{stroke}" stroke-width="2.8"/>'
            f'<line x1="48" y1="16" x2="48" y2="62" stroke="{stroke}" stroke-width="2.6"/>'
            f'<circle cx="48" cy="15" r="4" fill="{stroke}"/>'
            f'<line x1="30" y1="62" x2="66" y2="62" stroke="{stroke}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M68 40 C80 40, 80 62, 68 62" fill="none" stroke="{stroke}" stroke-width="2.8" stroke-linecap="round"/>'
            f'<line x1="26" y1="30" x2="70" y2="30" stroke="{stroke}" stroke-width="3.5" stroke-linecap="round"/>'
        ),
        "egg-cooker": (
            f'<path d="M20 58 C20 34, 76 34, 76 58 Z" fill="{stroke}" fill-opacity="0.14" stroke="{stroke}" stroke-width="2.8"/>'
            f'<rect x="20" y="58" width="56" height="18" rx="6" fill="{stroke}" fill-opacity="0.22" stroke="{stroke}" stroke-width="2.8"/>'
            f'<ellipse cx="48" cy="50" rx="7" ry="9" fill="none" stroke="{stroke}" stroke-width="2.2"/>'
            f'<circle cx="48" cy="67" r="3" fill="{stroke}"/>'
            f'<line x1="48" y1="24" x2="48" y2="34" stroke="{stroke}" stroke-width="2.8" stroke-linecap="round"/>'
        ),
        "handle": (
            f'<rect x="18" y="38" width="60" height="20" rx="10" fill="{stroke}" fill-opacity="0.18" stroke="{stroke}" stroke-width="2.8"/>'
            f'<line x1="34" y1="38" x2="34" y2="58" stroke="{stroke}" stroke-width="2" opacity="0.55"/>'
            f'<line x1="48" y1="38" x2="48" y2="58" stroke="{stroke}" stroke-width="2" opacity="0.55"/>'
            f'<line x1="62" y1="38" x2="62" y2="58" stroke="{stroke}" stroke-width="2" opacity="0.55"/>'
            f'<circle cx="26" cy="48" r="3" fill="{stroke}"/>'
        ),
    }
    body = shapes.get(icon, shapes["frother"])
    return (
        f'<svg class="product-art-svg" viewBox="0 0 96 96" width="{size}" height="{size}" '
        f'fill="none" aria-hidden="true">{body}</svg>'
    )


def generate_pin_svg(
    product: dict[str, Any], gen: dict[str, Any], category_label: str
) -> str:
    """Create a 1000x1500 (2:3 ratio) Pinterest-ready editorial SVG pin card."""
    pin = gen["pinterest_pin"]
    accent = esc(product["palette"]["accent"])
    surface = esc(product["palette"]["surface"])
    hook_lines = textwrap.wrap(pin.get("overlay_hook", product["price_tier"]), width=18)[:3]
    name_lines = textwrap.wrap(product["name"], width=28)[:2]
    pro_line = textwrap.wrap(product["pros"][0], width=38)[:2]

    hook_tspans = "".join(
        f'<tspan x="90" dy="{0 if i == 0 else 108}">{esc(line)}</tspan>'
        for i, line in enumerate(hook_lines)
    )
    name_tspans = "".join(
        f'<tspan x="90" dy="{0 if i == 0 else 56}">{esc(line)}</tspan>'
        for i, line in enumerate(name_lines)
    )
    pro_tspans = "".join(
        f'<tspan x="90" dy="{0 if i == 0 else 44}">{esc(line)}</tspan>'
        for i, line in enumerate(pro_line)
    )

    art = product_icon_svg(product["icon"], product["palette"]["accent"], size=420)
    # Strip outer <svg ...> to nest cleanly inside <g transform=...>
    inner_art = art.split(">", 1)[1].rsplit("</svg>", 1)[0]

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1500" width="1000" height="1500" role="img" aria-label="{esc(product['name'])} Pinterest Pin">
  <rect width="1000" height="1500" fill="#FAF7F2"/>
  <rect x="44" y="44" width="912" height="1412" rx="44" fill="#FFFFFF" stroke="#E7DFD3" stroke-width="4"/>
  <rect x="90" y="96" width="820" height="580" rx="34" fill="{surface}"/>
  <g transform="translate(290, 176) scale(4.35)">
    {inner_art}
  </g>
  <rect x="90" y="726" width="290" height="56" rx="28" fill="{accent}"/>
  <text x="235" y="763" text-anchor="middle" font-family="system-ui, -apple-system, sans-serif" font-size="24" font-weight="700" fill="#FFFFFF" letter-spacing="1.2">{esc(product['price_tier'].upper())}</text>
  <text x="910" y="763" text-anchor="end" font-family="system-ui, -apple-system, sans-serif" font-size="24" font-weight="600" fill="#5B524B">{esc(category_label.upper())}</text>
  <text x="90" y="886" font-family="Georgia, 'Times New Roman', serif" font-size="86" font-weight="700" fill="#1F1A17">{hook_tspans}</text>
  <text x="90" y="1148" font-family="system-ui, -apple-system, sans-serif" font-size="40" font-weight="700" fill="{accent}">{name_tspans}</text>
  <line x1="90" y1="1238" x2="910" y2="1238" stroke="#E7DFD3" stroke-width="3"/>
  <text x="90" y="1294" font-family="system-ui, -apple-system, sans-serif" font-size="31" font-weight="500" fill="#463E38">{pro_tspans}</text>
  <text x="90" y="1406" font-family="Georgia, serif" font-size="28" font-weight="700" fill="#1F1A17">Countertop25</text>
  <text x="910" y="1406" text-anchor="end" font-family="system-ui, -apple-system, sans-serif" font-size="22" font-weight="600" fill="#70665E">Full Pros &amp; Cons Review · Affiliate Link</text>
</svg>
'''


def render_styles() -> str:
    return """/* Countertop25 Editorial Design System */
:root {
  --bg: #faf7f2;
  --surface: #ffffff;
  --surface-warm: #f3ede4;
  --border: #e7dfd3;
  --border-strong: #d4c8b8;
  --ink: #1f1a17;
  --ink-muted: #5b524b;
  --ink-soft: #756b62;
  --accent: #b84a27;
  --accent-hover: #96391b;
  --accent-soft: #f7eae3;
  --sage: #2f5d46;
  --sage-soft: #e6efe9;
  --radius-sm: 10px;
  --radius-md: 16px;
  --radius-lg: 24px;
  --shadow-sm: 0 1px 2px rgba(31, 26, 23, 0.05);
  --shadow-md: 0 10px 28px rgba(31, 26, 23, 0.07);
  --font-display: "Fraunces", Georgia, "Times New Roman", serif;
  --font-body: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --container: 1180px;
}

*, *::before, *::after {
  box-sizing: border-box;
}

html {
  scroll-behavior: smooth;
  -webkit-text-size-adjust: 100%;
}

body {
  margin: 0;
  font-family: var(--font-body);
  background: var(--bg);
  color: var(--ink);
  line-height: 1.6;
  font-size: 16px;
  overflow-x: hidden;
}

a {
  color: inherit;
  text-decoration: none;
}

img, svg {
  display: block;
  max-width: 100%;
}

button, input, select, textarea {
  font: inherit;
  color: inherit;
}

.container {
  width: min(100% - 2rem, var(--container));
  margin-inline: auto;
}

/* Disclosure top strip */
.disclosure-strip {
  background: var(--surface-warm);
  border-bottom: 1px solid var(--border);
  font-size: 0.78rem;
  color: var(--ink-muted);
  padding: 0.45rem 0;
  text-align: center;
}

.disclosure-strip a {
  text-decoration: underline;
  text-underline-offset: 2px;
}

/* Header */
.site-header {
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(250, 247, 242, 0.94);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
}

.header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  min-height: 68px;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  font-family: var(--font-display);
  font-size: 1.32rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--accent);
  color: #fff;
  display: inline-grid;
  place-items: center;
  font-family: var(--font-body);
  font-size: 0.78rem;
  font-weight: 800;
}

.site-nav {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  font-size: 0.93rem;
  font-weight: 500;
  color: var(--ink-muted);
}

.site-nav a:hover, .site-nav a:focus-visible {
  color: var(--ink);
}

.nav-toggle {
  display: none;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  border-radius: var(--radius-sm);
  padding: 0.45rem 0.7rem;
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
}

/* Buttons */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  border-radius: 999px;
  padding: 0.72rem 1.35rem;
  font-size: 0.93rem;
  font-weight: 650;
  border: 1px solid transparent;
  cursor: pointer;
  transition: background-color 140ms ease, border-color 140ms ease, transform 140ms ease;
  text-align: center;
}

.btn:focus-visible {
  outline: 2px solid var(--ink);
  outline-offset: 2px;
}

.btn-primary {
  background: var(--accent);
  color: #ffffff;
}

.btn-primary:hover {
  background: var(--accent-hover);
}

.btn-secondary {
  background: var(--surface);
  border-color: var(--border-strong);
  color: var(--ink);
}

.btn-secondary:hover {
  background: var(--surface-warm);
}

.btn-sage {
  background: var(--sage);
  color: #ffffff;
}

.btn-sage:hover {
  opacity: 0.92;
}

.btn-sm {
  padding: 0.5rem 0.95rem;
  font-size: 0.85rem;
}

/* Hero */
.hero {
  padding: clamp(3rem, 6vw, 5.2rem) 0 clamp(2.5rem, 4vw, 3.8rem);
}

.hero-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(280px, 0.9fr);
  gap: clamp(2rem, 4vw, 4rem);
  align-items: center;
}

.hero-kicker {
  display: inline-block;
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--sage);
  background: var(--sage-soft);
  padding: 0.28rem 0.75rem;
  border-radius: 999px;
  margin-bottom: 1.15rem;
}

.hero h1 {
  font-family: var(--font-display);
  font-size: clamp(2.25rem, 4.7vw, 3.85rem);
  line-height: 1.07;
  letter-spacing: -0.025em;
  margin: 0 0 1.2rem;
  max-width: 15ch;
}

.hero-lead {
  font-size: clamp(1.02rem, 1.4vw, 1.18rem);
  color: var(--ink-muted);
  max-width: 52ch;
  margin: 0 0 1.8rem;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.8rem;
  align-items: center;
}

.hero-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 1.5rem 2.2rem;
  margin-top: 2.1rem;
  padding-top: 1.5rem;
  border-top: 1px solid var(--border);
}

.metric strong {
  display: block;
  font-family: var(--font-display);
  font-size: 1.45rem;
  line-height: 1.15;
}

.metric span {
  font-size: 0.83rem;
  color: var(--ink-soft);
}

.spotlight-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 1.5rem;
  box-shadow: var(--shadow-md);
}

.spotlight-visual {
  border-radius: var(--radius-md);
  min-height: 210px;
  display: grid;
  place-items: center;
  margin-bottom: 1.15rem;
  padding: 1.2rem;
}

.spotlight-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.8rem;
  color: var(--ink-soft);
  margin-bottom: 0.4rem;
}

.spotlight-card h2 {
  font-family: var(--font-display);
  font-size: 1.4rem;
  line-height: 1.2;
  margin: 0 0 0.5rem;
}

.spotlight-card p {
  font-size: 0.93rem;
  color: var(--ink-muted);
  margin: 0 0 1.15rem;
}

/* Sections */
.section {
  padding: clamp(2.8rem, 5vw, 4.4rem) 0;
}

.section-alt {
  background: var(--surface);
  border-block: 1px solid var(--border);
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: end;
  gap: 1rem;
  margin-bottom: 1.8rem;
}

.section-head h2 {
  font-family: var(--font-display);
  font-size: clamp(1.7rem, 3vw, 2.35rem);
  line-height: 1.15;
  letter-spacing: -0.02em;
  margin: 0 0 0.4rem;
}

.section-head p {
  margin: 0;
  color: var(--ink-muted);
  max-width: 56ch;
}

/* AI Kitchen Finder */
.finder-shell {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: clamp(1.3rem, 3vw, 2.2rem);
}

.finder-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1.2rem;
  margin-bottom: 1.6rem;
}

.finder-group label {
  display: block;
  font-size: 0.86rem;
  font-weight: 700;
  margin-bottom: 0.55rem;
}

.choice-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.choice-btn {
  border: 1px solid var(--border-strong);
  background: var(--surface);
  border-radius: 999px;
  padding: 0.42rem 0.85rem;
  font-size: 0.84rem;
  font-weight: 550;
  cursor: pointer;
  transition: all 140ms ease;
}

.choice-btn:hover {
  border-color: var(--ink);
}

.choice-btn.is-active {
  background: var(--ink);
  border-color: var(--ink);
  color: #fff;
}

.finder-results {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
  padding-top: 1.3rem;
  border-top: 1px solid var(--border);
}

.finder-rec {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.1rem;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

.finder-rec-top {
  display: flex;
  justify-content: space-between;
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--sage);
}

.finder-rec h3 {
  font-family: var(--font-display);
  font-size: 1.08rem;
  line-height: 1.25;
  margin: 0;
}

.finder-rec p {
  font-size: 0.86rem;
  color: var(--ink-muted);
  margin: 0;
  flex: 1;
}

/* Catalog toolbar & cards */
.catalog-controls {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.9rem;
  align-items: center;
  margin-bottom: 1.6rem;
}

.filter-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.pill {
  border: 1px solid var(--border-strong);
  background: var(--surface);
  border-radius: 999px;
  padding: 0.46rem 0.95rem;
  font-size: 0.86rem;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
}

.pill:hover {
  color: var(--ink);
}

.pill.is-active {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

.search-sort {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  align-items: center;
}

.input, .select {
  border: 1px solid var(--border-strong);
  background: var(--surface);
  border-radius: var(--radius-sm);
  padding: 0.52rem 0.8rem;
  font-size: 0.89rem;
}

.input {
  min-width: 210px;
}

.catalog-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1.35rem;
}

.product-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-sm);
  transition: transform 150ms ease, box-shadow 150ms ease;
}

.product-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.card-art {
  position: relative;
  min-height: 158px;
  display: grid;
  place-items: center;
  padding: 1.2rem;
}

.card-rank {
  position: absolute;
  top: 0.8rem;
  left: 0.85rem;
  font-size: 0.76rem;
  font-weight: 700;
  color: var(--ink);
  background: rgba(255, 255, 255, 0.88);
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
}

.card-score {
  position: absolute;
  top: 0.8rem;
  right: 0.85rem;
  font-size: 0.76rem;
  font-weight: 700;
  color: var(--sage);
  background: rgba(255, 255, 255, 0.92);
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
}

.card-body {
  padding: 1.2rem;
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 0.6rem;
}

.card-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--ink-soft);
}

.card-body h3 {
  font-family: var(--font-display);
  font-size: 1.2rem;
  line-height: 1.22;
  margin: 0;
}

.card-body h3 a:hover {
  color: var(--accent);
}

.card-problem {
  font-size: 0.89rem;
  color: var(--ink-muted);
  margin: 0;
  flex: 1;
}

.card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.5rem;
  padding-top: 0.85rem;
  border-top: 1px solid var(--border);
}

.card-actions .btn-primary {
  flex: 1;
}

.empty-state {
  grid-column: 1 / -1;
  padding: 2.5rem;
  text-align: center;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-md);
  color: var(--ink-muted);
}

/* Problem -> Fix guides */
.guides-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1.25rem;
}

.guide-card {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.guide-card h3 {
  font-family: var(--font-display);
  font-size: 1.28rem;
  margin: 0;
  line-height: 1.22;
}

.guide-card p {
  font-size: 0.92rem;
  color: var(--ink-muted);
  margin: 0;
}

.guide-links {
  list-style: none;
  padding: 0.7rem 0 0;
  margin: auto 0 0;
  border-top: 1px solid var(--border);
  display: grid;
  gap: 0.45rem;
  font-size: 0.9rem;
  font-weight: 600;
}

.guide-links a {
  color: var(--accent);
}

.guide-links a:hover {
  text-decoration: underline;
}

/* Methodology */
.method-grid {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 2.4rem;
  align-items: start;
}

.weight-list {
  display: grid;
  gap: 0.85rem;
}

.weight-row {
  display: grid;
  gap: 0.3rem;
}

.weight-label {
  display: flex;
  justify-content: space-between;
  font-size: 0.88rem;
  font-weight: 600;
}

.weight-track {
  height: 8px;
  border-radius: 999px;
  background: var(--surface-warm);
  overflow: hidden;
}

.weight-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--sage);
}

/* Detail pick page */
.breadcrumbs {
  font-size: 0.84rem;
  color: var(--ink-soft);
  margin: 1.6rem 0 1.2rem;
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  align-items: center;
}

.breadcrumbs a:hover {
  color: var(--ink);
  text-decoration: underline;
}

.pick-hero {
  display: grid;
  grid-template-columns: minmax(260px, 0.82fr) minmax(0, 1.18fr);
  gap: clamp(1.8rem, 4vw, 3.2rem);
  align-items: start;
  margin-bottom: 2.6rem;
}

.pick-art-panel {
  border-radius: var(--radius-lg);
  padding: clamp(2rem, 4vw, 3rem);
  display: grid;
  place-items: center;
  border: 1px solid var(--border);
}

.pick-info h1 {
  font-family: var(--font-display);
  font-size: clamp(1.9rem, 3.6vw, 2.9rem);
  line-height: 1.12;
  letter-spacing: -0.02em;
  margin: 0.4rem 0 0.7rem;
}

.pick-subtitle {
  font-size: 1.1rem;
  font-weight: 600;
  color: var(--accent);
  margin: 0 0 0.9rem;
}

.pick-summary {
  font-size: 1.02rem;
  color: var(--ink-muted);
  margin: 0 0 1.4rem;
}

.pick-cta-box {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.15rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.pick-cta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
  align-items: center;
}

.pick-disclosure-note {
  font-size: 0.78rem;
  color: var(--ink-soft);
  margin: 0;
}

.pros-cons-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.25rem;
  margin: 1.8rem 0;
}

.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.35rem;
}

.panel h2, .panel h3 {
  font-family: var(--font-display);
  margin: 0 0 0.75rem;
  font-size: 1.25rem;
}

.check-list {
  margin: 0;
  padding-left: 1.2rem;
  display: grid;
  gap: 0.5rem;
  font-size: 0.94rem;
  color: var(--ink-muted);
}

.fit-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.25rem;
  margin-bottom: 2.2rem;
}

/* Redirect /go/ page */
.go-wrap {
  min-height: 70vh;
  display: grid;
  place-items: center;
  padding: 2rem 0;
}

.go-card {
  max-width: 560px;
  width: 100%;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 2.2rem;
  text-align: center;
  box-shadow: var(--shadow-md);
}

.go-card h1 {
  font-family: var(--font-display);
  font-size: 1.65rem;
  margin: 0.6rem 0 0.75rem;
}

.go-card p {
  color: var(--ink-muted);
  font-size: 0.94rem;
}

.spinner {
  width: 28px;
  height: 28px;
  border-radius: 999px;
  border: 3px solid var(--border);
  border-top-color: var(--accent);
  margin: 0 auto 0.8rem;
  animation: spin 0.75s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Studio page */
.setup-alert {
  background: #fff4ec;
  border: 1px solid #e7b89c;
  border-radius: var(--radius-md);
  padding: 1.15rem 1.35rem;
  margin-bottom: 1.8rem;
  font-size: 0.92rem;
}

.setup-alert strong {
  color: var(--accent);
}

.studio-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem;
  margin-bottom: 1.8rem;
}

.stat-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.1rem;
}

.stat-card strong {
  display: block;
  font-family: var(--font-display);
  font-size: 1.75rem;
  line-height: 1.1;
}

.stat-card span {
  font-size: 0.82rem;
  color: var(--ink-soft);
}

.table-wrap {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  overflow-x: auto;
  margin-bottom: 2.2rem;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.89rem;
}

th, td {
  padding: 0.78rem 0.95rem;
  text-align: left;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}

th {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--ink-soft);
  background: var(--surface-warm);
}

tr:last-child td {
  border-bottom: none;
}

.kit-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.35rem;
  margin-bottom: 2.4rem;
}

.kit-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: 1.25rem;
  display: grid;
  grid-template-columns: 150px minmax(0, 1fr);
  gap: 1.15rem;
  align-items: start;
}

.kit-pin-preview {
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  width: 100%;
  height: auto;
}

.kit-card h3 {
  font-family: var(--font-display);
  font-size: 1.12rem;
  margin: 0 0 0.35rem;
}

.kit-box {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 0.65rem 0.75rem;
  font-size: 0.82rem;
  color: var(--ink-muted);
  margin: 0.55rem 0;
  white-space: pre-wrap;
}

.checklist {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 0.65rem;
}

.checklist label {
  display: flex;
  gap: 0.65rem;
  align-items: start;
  cursor: pointer;
  font-size: 0.94rem;
}

.checklist input[type="checkbox"] {
  margin-top: 0.25rem;
  width: 17px;
  height: 17px;
  accent-color: var(--sage);
}

/* Footer */
.site-footer {
  border-top: 1px solid var(--border);
  background: var(--surface-warm);
  padding: 2.4rem 0 3rem;
  margin-top: 3rem;
  font-size: 0.87rem;
  color: var(--ink-muted);
}

.footer-grid {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 2rem;
  align-items: start;
}

.footer-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0.9rem 1.4rem;
  justify-content: flex-end;
  font-weight: 550;
}

.footer-links a:hover {
  color: var(--ink);
  text-decoration: underline;
}

/* Toast */
.toast {
  position: fixed;
  bottom: 1.25rem;
  right: 1.25rem;
  background: var(--ink);
  color: #fff;
  padding: 0.65rem 1.05rem;
  border-radius: 999px;
  font-size: 0.86rem;
  font-weight: 600;
  opacity: 0;
  transform: translateY(10px);
  pointer-events: none;
  transition: opacity 160ms ease, transform 160ms ease;
  z-index: 90;
}

.toast.is-visible {
  opacity: 1;
  transform: translateY(0);
}

/* Responsive */
@media (max-width: 960px) {
  .hero-grid,
  .method-grid,
  .pick-hero,
  .footer-grid {
    grid-template-columns: 1fr;
  }

  .finder-grid,
  .finder-results,
  .catalog-grid,
  .guides-grid,
  .kit-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .studio-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .footer-links {
    justify-content: flex-start;
  }
}

@media (max-width: 680px) {
  .site-nav {
    display: none;
    position: absolute;
    left: 0;
    right: 0;
    top: 100%;
    background: var(--bg);
    border-bottom: 1px solid var(--border);
    padding: 0.9rem 1.2rem;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.85rem;
  }

  .site-nav.is-open {
    display: flex;
  }

  .nav-toggle {
    display: inline-flex;
  }

  .finder-grid,
  .finder-results,
  .catalog-grid,
  .guides-grid,
  .pros-cons-grid,
  .fit-grid,
  .kit-grid,
  .studio-stats {
    grid-template-columns: 1fr;
  }

  .kit-card {
    grid-template-columns: 1fr;
  }

  .kit-pin-preview {
    max-width: 210px;
  }

  .input {
    min-width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  html {
    scroll-behavior: auto;
  }
  .product-card, .btn, .toast {
    transition: none;
  }
  .spinner {
    animation: none;
  }
}
"""


def render_app_js() -> str:
    return """/* Countertop25 client-side interactivity: finder, catalog filter, click stats & studio helpers */
(function () {
  const BASE = window.__C25_BASE__ || "";
  const CLICK_STORE_KEY = "c25_clicks_v1";
  const CHECKLIST_KEY = "c25_checklist_v1";

  function showToast(msg) {
    let el = document.getElementById("c25-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "c25-toast";
      el.className = "toast";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add("is-visible");
    window.clearTimeout(el._t);
    el._t = window.setTimeout(() => el.classList.remove("is-visible"), 2200);
  }

  function copyText(text, okMsg) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => showToast(okMsg || "Copied!"));
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      showToast(okMsg || "Copied!");
    }
  }

  function readClicks() {
    try {
      return JSON.parse(localStorage.getItem(CLICK_STORE_KEY) || "{}");
    } catch {
      return {};
    }
  }

  // Mobile nav toggle
  const navToggle = document.querySelector("[data-nav-toggle]");
  const navMenu = document.querySelector("[data-nav-menu]");
  if (navToggle && navMenu) {
    navToggle.addEventListener("click", () => {
      const open = navMenu.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(open));
    });
  }

  // Home catalog filtering & search
  const grid = document.getElementById("catalog-grid");
  if (grid) {
    const cards = Array.from(grid.querySelectorAll(".product-card"));
    const pills = Array.from(document.querySelectorAll("[data-filter]"));
    const searchInput = document.getElementById("catalog-search");
    const sortSelect = document.getElementById("catalog-sort");
    const countEl = document.getElementById("catalog-count");
    let activeCat = "all";

    function applyFilter() {
      const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
      const sortMode = sortSelect ? sortSelect.value : "score";

      const visible = cards.filter((card) => {
        const matchCat = activeCat === "all" || card.dataset.category === activeCat;
        const hay = (card.dataset.search || "").toLowerCase();
        const matchQ = !q || hay.includes(q);
        return matchCat && matchQ;
      });

      visible.sort((a, b) => {
        if (sortMode === "tier") {
          const ta = a.dataset.tier === "Under $15 Tier" ? 0 : 1;
          const tb = b.dataset.tier === "Under $15 Tier" ? 0 : 1;
          if (ta !== tb) return ta - tb;
          return Number(b.dataset.score) - Number(a.dataset.score);
        }
        if (sortMode === "name") {
          return a.dataset.name.localeCompare(b.dataset.name);
        }
        return Number(b.dataset.score) - Number(a.dataset.score);
      });

      cards.forEach((c) => (c.hidden = true));
      visible.forEach((c) => {
        c.hidden = false;
        grid.appendChild(c);
      });

      let empty = grid.querySelector(".empty-state");
      if (visible.length === 0) {
        if (!empty) {
          empty = document.createElement("div");
          empty.className = "empty-state";
          empty.textContent = "No kitchen upgrades matched that filter. Clear search or choose All.";
          grid.appendChild(empty);
        }
      } else if (empty) {
        empty.remove();
      }

      if (countEl) {
        countEl.textContent = `Showing ${visible.length} of ${cards.length} finds`;
      }
    }

    pills.forEach((pill) => {
      pill.addEventListener("click", () => {
        activeCat = pill.dataset.filter || "all";
        pills.forEach((p) => {
          const active = p === pill;
          p.classList.toggle("is-active", active);
          p.setAttribute("aria-pressed", String(active));
        });
        applyFilter();
      });
    });
    if (searchInput) searchInput.addEventListener("input", applyFilter);
    if (sortSelect) sortSelect.addEventListener("change", applyFilter);
    applyFilter();
  }

  // Interactive AI Kitchen Finder
  const finderEl = document.getElementById("ai-finder");
  if (finderEl && Array.isArray(window.__C25_PRODUCTS__)) {
    const products = window.__C25_PRODUCTS__;
    const resultsEl = document.getElementById("finder-results");
    const state = { focus: "coffee", space: "tiny-kitchen", habit: "daily-ritual" };

    function renderFinder() {
      const scored = products
        .map((p) => {
          let match = p.demand_score * 0.4;
          const tags = p.finder_tags || [];
          const matchedReasons = [];
          if (p.category === state.focus || tags.includes(state.focus)) {
            match += 34;
            matchedReasons.push(`Matches your ${state.focus.replace("-", " ")} goal`);
          }
          if (tags.includes(state.space)) {
            match += 16;
            matchedReasons.push(state.space === "tiny-kitchen" ? "Fits tight drawers & cabinets" : "Built for full batch prep");
          }
          if (tags.includes(state.habit)) {
            match += 12;
            matchedReasons.push(state.habit === "gift" ? "Strong under-budget gift appeal" : "Built for repeatable daily habits");
          }
          return { p, match: Math.min(99, Math.round(match)), reason: matchedReasons.slice(0, 2).join(" · ") || "Top overall utility score" };
        })
        .sort((a, b) => b.match - a.match)
        .slice(0, 3);

      resultsEl.innerHTML = scored
        .map(
          ({ p, match, reason }) => `
        <article class="finder-rec">
          <div class="finder-rec-top">
            <span>${match}% match</span>
            <span>${p.price_tier}</span>
          </div>
          <h3><a href="${BASE}/picks/${p.slug}/">${p.name}</a></h3>
          <p>${reason}. ${p.problem_solved}</p>
          <div class="card-actions">
            <a class="btn btn-primary btn-sm" href="${BASE}/go/${p.slug}/?src=finder" rel="sponsored noopener noreferrer">Check Live Price</a>
            <a class="btn btn-secondary btn-sm" href="${BASE}/picks/${p.slug}/">Review</a>
          </div>
        </article>`
        )
        .join("");
    }

    finderEl.querySelectorAll("[data-finder-key]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.finderKey;
        const val = btn.dataset.finderVal;
        state[key] = val;
        finderEl.querySelectorAll(`[data-finder-key="${key}"]`).forEach((b) => {
          const on = b === btn;
          b.classList.toggle("is-active", on);
          b.setAttribute("aria-pressed", String(on));
        });
        renderFinder();
      });
    });
    renderFinder();
  }

  // Growth Studio interactions
  const studioEl = document.getElementById("studio-root");
  if (studioEl) {
    const clicks = readClicks();
    let totalClicks = 0;
    const bySlug = {};
    Object.entries(clicks).forEach(([slug, entry]) => {
      const count = typeof entry === "number" ? entry : (entry && entry.count) || 0;
      bySlug[slug] = count;
      totalClicks += count;
    });

    const totalEl = document.getElementById("studio-total-clicks");
    if (totalEl) totalEl.textContent = String(totalClicks);

    document.querySelectorAll("[data-click-count]").forEach((cell) => {
      const slug = cell.dataset.clickCount;
      cell.textContent = String(bySlug[slug] || 0);
    });

    const resetBtn = document.getElementById("studio-reset-clicks");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        localStorage.removeItem(CLICK_STORE_KEY);
        document.querySelectorAll("[data-click-count]").forEach((c) => (c.textContent = "0"));
        if (totalEl) totalEl.textContent = "0";
        showToast("Local test click counters reset.");
      });
    }

    document.querySelectorAll("[data-copy-text]").forEach((btn) => {
      btn.addEventListener("click", () => {
        copyText(btn.dataset.copyText || "", btn.dataset.copyLabel || "Copied!");
      });
    });

    const channelSelect = document.getElementById("studio-utm-channel");
    document.querySelectorAll("[data-utm-copy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.dataset.utmCopy;
        const siteUrl = (studioEl.dataset.siteUrl || "").replace(/\\/$/, "");
        const src = channelSelect ? channelSelect.value : "pinterest";
        const url = `${siteUrl}/go/${slug}/?src=${encodeURIComponent(src)}&utm_campaign=validation`;
        copyText(url, `Copied ${src} link!`);
      });
    });

    // Checklist persistence
    let savedChecks = {};
    try {
      savedChecks = JSON.parse(localStorage.getItem(CHECKLIST_KEY) || "{}");
    } catch {
      savedChecks = {};
    }
    document.querySelectorAll("[data-check-id]").forEach((box) => {
      const id = box.dataset.checkId;
      box.checked = Boolean(savedChecks[id]);
      box.addEventListener("change", () => {
        savedChecks[id] = box.checked;
        localStorage.setItem(CHECKLIST_KEY, JSON.stringify(savedChecks));
      });
    });
  }
})();
"""


def page_shell(
    *,
    title: str,
    description: str,
    base_path: str,
    site_url: str,
    canonical_route: str,
    config: dict[str, Any],
    body_html: str,
    noindex: bool = False,
    json_ld: dict[str, Any] | None = None,
    inline_script: str = "",
) -> str:
    canonical_url = f"{site_url.rstrip('/')}/{canonical_route.lstrip('/')}"
    robots_meta = '<meta name="robots" content="noindex, nofollow">' if noindex else '<meta name="robots" content="index, follow">'
    ld_tag = (
        f'<script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>'
        if json_ld
        else ""
    )
    script_tag = f"<script>{inline_script}</script>" if inline_script else ""

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  {robots_meta}
  <link rel="canonical" href="{esc(canonical_url)}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{esc(canonical_url)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{esc(href_for(base_path, 'assets/styles.css'))}">
  {ld_tag}
</head>
<body>
  <div class="disclosure-strip">
    <div class="container">
      {esc(config['disclosure_short'])} <a href="{esc(href_for(base_path, '#disclosure'))}">How we earn</a>
    </div>
  </div>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{esc(href_for(base_path, ''))}">
        <span class="brand-mark" aria-hidden="true">25</span>
        <span>{esc(config['site_name'])}</span>
      </a>
      <button class="nav-toggle" type="button" data-nav-toggle aria-expanded="false" aria-controls="primary-nav">Menu</button>
      <nav id="primary-nav" class="site-nav" data-nav-menu aria-label="Main navigation">
        <a href="{esc(href_for(base_path, '#finder'))}">Finder</a>
        <a href="{esc(href_for(base_path, '#picks'))}">Top Picks</a>
        <a href="{esc(href_for(base_path, '#guides'))}">Guides</a>
        <a href="{esc(href_for(base_path, '#method'))}">Method</a>
      </nav>
    </div>
  </header>
  <main>
    {body_html}
  </main>
  <footer id="disclosure" class="site-footer">
    <div class="container footer-grid">
      <div>
        <strong style="color: var(--ink); font-family: var(--font-display); font-size: 1.05rem;">{esc(config['site_name'])}</strong>
        <p style="margin: 0.45rem 0 0;">{esc(config['disclosure_full'])}</p>
      </div>
      <div class="footer-links">
        <a href="{esc(href_for(base_path, '#finder'))}">AI Kitchen Finder</a>
        <a href="{esc(href_for(base_path, '#picks'))}">All Picks</a>
        <a href="{esc(href_for(base_path, '#guides'))}">Problem Guides</a>
        <a href="{esc(href_for(base_path, 'studio/'))}">Growth Studio</a>
      </div>
    </div>
  </footer>
  <script>window.__C25_BASE__ = {json.dumps(base_path)};</script>
  {script_tag}
  <script src="{esc(href_for(base_path, 'assets/app.js'))}" defer></script>
</body>
</html>
"""


def build_home_page(
    catalog: dict[str, Any],
    generated: dict[str, Any],
    config: dict[str, Any],
    base_path: str,
    site_url: str,
) -> str:
    items = generated["items"]
    cat_map = {c["id"]: c for c in catalog["categories"]}
    ordered = sorted(catalog["products"], key=lambda p: items[p["slug"]]["priority_rank"])
    top_pick = ordered[0]
    top_gen = items[top_pick["slug"]]

    filter_pills = ['<button class="pill is-active" type="button" data-filter="all" aria-pressed="true">All</button>']
    for cat in catalog["categories"]:
        filter_pills.append(
            f'<button class="pill" type="button" data-filter="{esc(cat["id"])}" aria-pressed="false">{esc(cat["label"])}</button>'
        )

    cards_html = []
    runtime_products = []
    for p in ordered:
        slug = p["slug"]
        g = items[slug]
        cat_label = cat_map[p["category"]]["short_label"]
        search_blob = f"{p['name']} {p['brand']} {cat_label} {p['problem_solved']} {p['summary']}"
        cards_html.append(
            f"""
        <article class="product-card" data-category="{esc(p['category'])}" data-score="{g['demand_score']}" data-tier="{esc(p['price_tier'])}" data-name="{esc(p['name'])}" data-search="{esc(search_blob)}">
          <a class="card-art" href="{esc(href_for(base_path, f'picks/{slug}/'))}" style="background: {esc(p['palette']['surface'])};" aria-label="Read review of {esc(p['name'])}">
            <span class="card-rank">#{g['priority_rank']}</span>
            <span class="card-score">Score {g['demand_score']}</span>
            {product_icon_svg(p['icon'], p['palette']['accent'], size=86)}
          </a>
          <div class="card-body">
            <div class="card-meta">
              <span>{esc(cat_label)}</span>
              <span>{esc(p['price_tier'])}</span>
            </div>
            <h3><a href="{esc(href_for(base_path, f'picks/{slug}/'))}">{esc(p['name'])}</a></h3>
            <p class="card-problem">{esc(p['problem_solved'])}</p>
            <div class="card-actions">
              <a class="btn btn-primary btn-sm" href="{esc(href_for(base_path, f'go/{slug}/?src=home'))}" rel="sponsored noopener noreferrer">Check Live Price</a>
              <a class="btn btn-secondary btn-sm" href="{esc(href_for(base_path, f'picks/{slug}/'))}">Pros &amp; Cons</a>
            </div>
          </div>
        </article>"""
        )
        runtime_products.append(
            {
                "slug": slug,
                "name": p["name"],
                "category": p["category"],
                "price_tier": p["price_tier"],
                "demand_score": g["demand_score"],
                "problem_solved": p["problem_solved"],
                "finder_tags": p.get("finder_tags", []),
            }
        )

    body = f"""
    <section class="hero">
      <div class="container hero-grid">
        <div>
          <span class="hero-kicker">Updated {esc(generated['generated_at'][:10])} · US Kitchen &amp; Coffee</span>
          <h1>Everyday kitchen upgrades under $25 that earn their drawer space.</h1>
          <p class="hero-lead">We rank twelve high-velocity coffee, meal-prep, and small-space tools for real utility—with honest tradeoffs, zero fluff, and direct live links to Amazon US.</p>
          <div class="hero-actions">
            <a class="btn btn-primary" href="#finder">Match With AI Finder</a>
            <a class="btn btn-secondary" href="#picks">Browse All 12 Picks</a>
          </div>
          <div class="hero-metrics">
            <div class="metric"><strong>12 picks</strong><span>Curated Under $25 tier</span></div>
            <div class="metric"><strong>5 signals</strong><span>Weighted utility scoring</span></div>
            <div class="metric"><strong>Zero</strong><span>Hardcoded store prices</span></div>
          </div>
        </div>
        <aside class="spotlight-card" aria-label="Top ranked pick">
          <div class="spotlight-visual" style="background: {esc(top_pick['palette']['surface'])};">
            {product_icon_svg(top_pick['icon'], top_pick['palette']['accent'], size=128)}
          </div>
          <div class="spotlight-meta">
            <span>#1 Utility Score · {top_gen['demand_score']}/100</span>
            <span>{esc(top_pick['price_tier'])}</span>
          </div>
          <h2>{esc(top_pick['name'])}</h2>
          <p>{esc(top_pick['summary'])}</p>
          <div class="card-actions" style="border-top: none; padding-top: 0; margin-top: 0;">
            <a class="btn btn-primary btn-sm" href="{esc(href_for(base_path, f"go/{top_pick['slug']}/?src=hero"))}" rel="sponsored noopener noreferrer">Check Live Price on Amazon</a>
            <a class="btn btn-secondary btn-sm" href="{esc(href_for(base_path, f"picks/{top_pick['slug']}/"))}">Read Review</a>
          </div>
        </aside>
      </div>
    </section>

    <section id="finder" class="section section-alt">
      <div class="container">
        <div class="section-head">
          <div>
            <h2>AI Kitchen Finder</h2>
            <p>Answer three quick preferences to narrow twelve picks down to your strongest everyday match.</p>
          </div>
        </div>
        <div id="ai-finder" class="finder-shell">
          <div class="finder-grid">
            <div class="finder-group">
              <label>1. Daily focus</label>
              <div class="choice-row">
                <button class="choice-btn is-active" type="button" data-finder-key="focus" data-finder-val="coffee" aria-pressed="true">Coffee</button>
                <button class="choice-btn" type="button" data-finder-key="focus" data-finder-val="meal-prep" aria-pressed="false">Meal Prep</button>
                <button class="choice-btn" type="button" data-finder-key="focus" data-finder-val="cooking" aria-pressed="false">Cooking</button>
                <button class="choice-btn" type="button" data-finder-key="focus" data-finder-val="space-savers" aria-pressed="false">Space</button>
              </div>
            </div>
            <div class="finder-group">
              <label>2. Kitchen setup</label>
              <div class="choice-row">
                <button class="choice-btn is-active" type="button" data-finder-key="space" data-finder-val="tiny-kitchen" aria-pressed="true">Small apartment</button>
                <button class="choice-btn" type="button" data-finder-key="space" data-finder-val="family" aria-pressed="false">Family / batch</button>
              </div>
            </div>
            <div class="finder-group">
              <label>3. Buying goal</label>
              <div class="choice-row">
                <button class="choice-btn is-active" type="button" data-finder-key="habit" data-finder-val="daily-ritual" aria-pressed="true">Daily habit</button>
                <button class="choice-btn" type="button" data-finder-key="habit" data-finder-val="quick-habit" aria-pressed="false">Faster mornings</button>
                <button class="choice-btn" type="button" data-finder-key="habit" data-finder-val="gift" aria-pressed="false">Gift idea</button>
              </div>
            </div>
          </div>
          <div id="finder-results" class="finder-results" aria-live="polite"></div>
        </div>
      </div>
    </section>

    <section id="picks" class="section">
      <div class="container">
        <div class="section-head">
          <div>
            <h2>All Twelve Ranked Picks</h2>
            <p id="catalog-count">Showing {len(ordered)} of {len(ordered)} finds</p>
          </div>
        </div>
        <div class="catalog-controls">
          <div class="filter-pills" role="group" aria-label="Filter by category">
            {"".join(filter_pills)}
          </div>
          <div class="search-sort">
            <input id="catalog-search" class="input" type="search" placeholder="Search coffee, scale, pasta..." aria-label="Search products">
            <select id="catalog-sort" class="select" aria-label="Sort products">
              <option value="score">Sort: Top Demand Score</option>
              <option value="tier">Sort: Under $15 Tier First</option>
              <option value="name">Sort: A–Z</option>
            </select>
          </div>
        </div>
        <div id="catalog-grid" class="catalog-grid">
          {"".join(cards_html)}
        </div>
      </div>
    </section>

    <section id="guides" class="section section-alt">
      <div class="container">
        <div class="section-head">
          <div>
            <h2>Problem → Fix Shortlists</h2>
            <p>Start with the routine that annoys you most and pair two small upgrades that actually work together.</p>
          </div>
        </div>
        <div class="guides-grid">
          <article class="guide-card">
            <h3>Coffeehouse at Home</h3>
            <p>Trade lukewarm drip pots and daily lines for brisk pour-over clarity, rich press coffee, and silky milk foam.</p>
            <ul class="guide-links">
              <li><a href="{esc(href_for(base_path, 'picks/zulay-milk-frother/'))}">Zulay Milk Frother →</a></li>
              <li><a href="{esc(href_for(base_path, 'picks/hario-v60-dripper/'))}">Hario V60 Plastic Dripper →</a></li>
              <li><a href="{esc(href_for(base_path, 'picks/bodum-brazil-french-press/'))}">Bodum Brazil French Press →</a></li>
            </ul>
          </article>
          <article class="guide-card">
            <h3>Weeknight Prep in Half the Time</h3>
            <p>Chop even dices, stop boiling eggs by guesswork, and hit juicy skillet temperatures before hunger wins.</p>
            <ul class="guide-links">
              <li><a href="{esc(href_for(base_path, 'picks/fullstar-vegetable-chopper/'))}">Fullstar 4-in-1 Chopper →</a></li>
              <li><a href="{esc(href_for(base_path, 'picks/etekcity-food-scale/'))}">Etekcity Digital Food Scale →</a></li>
              <li><a href="{esc(href_for(base_path, 'picks/thermopro-tp03-thermometer/'))}">ThermoPro TP03 Thermometer →</a></li>
            </ul>
          </article>
          <article class="guide-card">
            <h3>Tiny-Apartment Storage</h3>
            <p>Reclaim cabinet shelves by swapping bulky colanders and giant waffle irons for compact daily heroes.</p>
            <ul class="guide-links">
              <li><a href="{esc(href_for(base_path, 'picks/snap-n-strain-colander/'))}">Snap 'N Strain Clip-On Strainer →</a></li>
              <li><a href="{esc(href_for(base_path, 'picks/dash-mini-waffle-maker/'))}">Dash Mini Waffle Maker →</a></li>
              <li><a href="{esc(href_for(base_path, 'picks/lodge-silicone-handle-holder/'))}">Lodge Silicone Handle Holder →</a></li>
            </ul>
          </article>
        </div>
      </div>
    </section>

    <section id="method" class="section">
      <div class="container method-grid">
        <div>
          <h2 style="font-family: var(--font-display); font-size: clamp(1.7rem, 3vw, 2.25rem); margin: 0 0 0.7rem;">How We Pick &amp; Rank</h2>
          <p style="color: var(--ink-muted); max-width: 56ch;">Every recommendation on {esc(config['site_name'])} is scored against five practical buying criteria rather than hype. We never hardcode store prices because Amazon listings shift daily—every link opens the live product page so you confirm availability, reviews, and current pricing yourself.</p>
          <p style="color: var(--ink-muted); max-width: 56ch;">{esc(config['disclosure_full'])}</p>
        </div>
        <div class="panel">
          <h3>Scoring Weights</h3>
          <div class="weight-list">
            <div class="weight-row">
              <div class="weight-label"><span>Visual &amp; practical clarity</span><span>26%</span></div>
              <div class="weight-track"><div class="weight-fill" style="width: 88%;"></div></div>
            </div>
            <div class="weight-row">
              <div class="weight-label"><span>Everyday problem urgency</span><span>25%</span></div>
              <div class="weight-track"><div class="weight-fill" style="width: 84%;"></div></div>
            </div>
            <div class="weight-row">
              <div class="weight-label"><span>Repeat-use payoff</span><span>22%</span></div>
              <div class="weight-track"><div class="weight-fill" style="width: 75%;"></div></div>
            </div>
            <div class="weight-row">
              <div class="weight-label"><span>Giftability &amp; broad appeal</span><span>14%</span></div>
              <div class="weight-track"><div class="weight-fill" style="width: 52%;"></div></div>
            </div>
            <div class="weight-row">
              <div class="weight-label"><span>Compact drawer footprint</span><span>13%</span></div>
              <div class="weight-track"><div class="weight-fill" style="width: 48%;"></div></div>
            </div>
          </div>
        </div>
      </div>
    </section>
    """

    ld = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": f"{config['site_name']} — {config['site_tagline']}",
        "description": config["site_description"],
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": items[p["slug"]]["priority_rank"],
                "name": p["name"],
                "url": f"{site_url.rstrip('/')}/picks/{p['slug']}/",
            }
            for p in ordered
        ],
    }

    return page_shell(
        title=f"{config['site_name']} — {config['site_tagline']}",
        description=config["site_description"],
        base_path=base_path,
        site_url=site_url,
        canonical_route="",
        config=config,
        body_html=body,
        json_ld=ld,
        inline_script=f"window.__C25_PRODUCTS__ = {json.dumps(runtime_products, ensure_ascii=False)};",
    )


def build_pick_page(
    product: dict[str, Any],
    gen: dict[str, Any],
    catalog: dict[str, Any],
    config: dict[str, Any],
    offers: dict[str, dict[str, str]],
    base_path: str,
    site_url: str,
) -> str:
    slug = product["slug"]
    cat_map = {c["id"]: c for c in catalog["categories"]}
    cat = cat_map[product["category"]]
    alt = next((p for p in catalog["products"] if p["slug"] == product.get("alternative_slug")), None)

    secondary_ctas = []
    for net, offer in offers.items():
        if net == "amazon":
            continue
        secondary_ctas.append(
            f'<a class="btn btn-secondary" href="{esc(href_for(base_path, f"go/{slug}/?net={net}&src=review"))}" rel="sponsored noopener noreferrer">{esc(offer["cta"])}</a>'
        )

    pros_li = "".join(f"<li>{esc(item)}</li>" for item in product["pros"])
    cons_li = "".join(f"<li>{esc(item)}</li>" for item in product["cons"])

    alt_block = ""
    if alt:
        alt_block = f"""
        <section class="panel" style="margin-bottom: 2rem;">
          <h2>Prefer a Different Approach?</h2>
          <p style="margin: 0 0 0.85rem; color: var(--ink-muted);">Compare the {esc(product['name'])} against <strong>{esc(alt['name'])}</strong> — {esc(alt['problem_solved'])}</p>
          <a class="btn btn-secondary btn-sm" href="{esc(href_for(base_path, f"picks/{alt['slug']}/"))}">Compare With {esc(alt['brand'])} →</a>
        </section>"""

    body = f"""
    <div class="container">
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <a href="{esc(href_for(base_path, ''))}">Home</a>
        <span>/</span>
        <a href="{esc(href_for(base_path, '#picks'))}">{esc(cat['label'])}</a>
        <span>/</span>
        <span>{esc(product['name'])}</span>
      </nav>

      <article>
        <section class="pick-hero">
          <div class="pick-art-panel" style="background: {esc(product['palette']['surface'])};">
            {product_icon_svg(product['icon'], product['palette']['accent'], size=190)}
          </div>
          <div class="pick-info">
            <div class="card-meta" style="justify-content: flex-start; gap: 1rem;">
              <span>Rank #{gen['priority_rank']} of {len(catalog['products'])}</span>
              <span>Utility Score {gen['demand_score']}/100</span>
              <span>{esc(product['price_tier'])}</span>
            </div>
            <h1>{esc(product['name'])}</h1>
            <p class="pick-subtitle">{esc(product['headline'])}</p>
            <p class="pick-summary">{esc(product['summary'])}</p>
            <div class="pick-cta-box">
              <div class="pick-cta-row">
                <a class="btn btn-primary" href="{esc(href_for(base_path, f'go/{slug}/?src=review'))}" rel="sponsored noopener noreferrer">Check Live Price on Amazon</a>
                {"".join(secondary_ctas)}
              </div>
              <p class="pick-disclosure-note">{esc(config['disclosure_short'])} Live pricing and reviews open directly on the store page.</p>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-bottom: 1.5rem;">
          <h2>The Problem It Fixes</h2>
          <p style="margin: 0 0 0.7rem; color: var(--ink-muted);"><strong>Everyday friction:</strong> {esc(product['problem_solved'])}</p>
          <p style="margin: 0; color: var(--ink-muted);">{esc(product['why_it_works'])}</p>
        </section>

        <section class="pros-cons-grid">
          <div class="panel">
            <h2>What Stands Out</h2>
            <ul class="check-list">{pros_li}</ul>
          </div>
          <div class="panel">
            <h2>Honest Tradeoffs</h2>
            <ul class="check-list">{cons_li}</ul>
          </div>
        </section>

        <section class="fit-grid">
          <div class="panel" style="border-color: #c5d9cd;">
            <h3>Best For</h3>
            <p style="margin: 0; color: var(--ink-muted);">{esc(product['best_for'])}</p>
          </div>
          <div class="panel">
            <h3>Skip If</h3>
            <p style="margin: 0; color: var(--ink-muted);">{esc(product['skip_if'])}</p>
          </div>
        </section>

        {alt_block}

        <section class="panel" style="background: var(--surface-warm); text-align: center; padding: 2rem;">
          <h2 style="margin-bottom: 0.45rem;">Ready to Check Today's Listing?</h2>
          <p style="color: var(--ink-muted); max-width: 50ch; margin: 0 auto 1.2rem;">Verify current stock, color options, and customer ratings directly on Amazon US.</p>
          <a class="btn btn-primary" href="{esc(href_for(base_path, f'go/{slug}/?src=review_bottom'))}" rel="sponsored noopener noreferrer">Check Live Price on Amazon</a>
        </section>
      </article>
    </div>
    """

    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"{product['name']} — {product['headline']}",
        "description": gen["seo_meta_description"],
        "dateModified": gen["generated_at"],
        "author": {"@type": "Organization", "name": config["site_name"]},
        "mainEntityOfPage": f"{site_url.rstrip('/')}/picks/{slug}/",
    }

    return page_shell(
        title=f"{product['name']} Review ({product['price_tier']}) — {config['site_name']}",
        description=gen["seo_meta_description"],
        base_path=base_path,
        site_url=site_url,
        canonical_route=f"picks/{slug}/",
        config=config,
        body_html=body,
        json_ld=ld,
    )


def build_go_page(
    product: dict[str, Any],
    config: dict[str, Any],
    offers: dict[str, dict[str, str]],
    base_path: str,
    site_url: str,
) -> str:
    slug = product["slug"]
    default_offer = offers["amazon"]
    beacon_url = os.environ.get("ANALYTICS_BEACON_URL", "").strip() or config.get("analytics_beacon_url", "").strip()
    offers_json = json.dumps({k: v["url"] for k, v in offers.items()}, ensure_ascii=False)

    inline = f"""
    (function () {{
      const slug = {json.dumps(slug)};
      const offers = {offers_json};
      const beacon = {json.dumps(beacon_url)};
      const params = new URLSearchParams(window.location.search);
      const net = (params.get("net") || "amazon").toLowerCase();
      const src = params.get("src") || params.get("utm_source") || "direct";
      const campaign = params.get("utm_campaign") || "site";
      const target = offers[net] || offers.amazon;
      const link = document.getElementById("go-direct-link");
      if (link) link.href = target;

      try {{
        const key = "c25_clicks_v1";
        const data = JSON.parse(localStorage.getItem(key) || "{{}}");
        const prev = data[slug] && typeof data[slug] === "object" ? data[slug] : {{ count: Number(data[slug] || 0), sources: {{}} }};
        prev.count = (prev.count || 0) + 1;
        prev.last = new Date().toISOString();
        prev.sources = prev.sources || {{}};
        prev.sources[src] = (prev.sources[src] || 0) + 1;
        data[slug] = prev;
        localStorage.setItem(key, JSON.stringify(data));
      }} catch (_e) {{}}

      if (beacon && navigator.sendBeacon) {{
        try {{
          navigator.sendBeacon(beacon, JSON.stringify({{ slug, net, src, campaign, ts: Date.now() }}));
        }} catch (_e) {{}}
      }}

      window.setTimeout(function () {{
        window.location.replace(target);
      }}, 350);
    }})();
    """

    body = f"""
    <div class="container go-wrap">
      <div class="go-card">
        <div class="spinner" aria-hidden="true"></div>
        <p style="font-size: 0.82rem; font-weight: 700; color: var(--sage); margin: 0;">Opening live retailer page</p>
        <h1>{esc(product['name'])}</h1>
        <p>{esc(config['disclosure_short'])} You are being taken straight to check live availability and pricing.</p>
        <p style="margin-top: 1.3rem;">
          <a id="go-direct-link" class="btn btn-primary" href="{esc(default_offer['url'])}" rel="sponsored noopener noreferrer">Continue to Amazon US Now</a>
        </p>
        <p style="margin-top: 0.9rem; font-size: 0.83rem;">
          <a href="{esc(href_for(base_path, f'picks/{slug}/'))}" style="text-decoration: underline;">← Back to honest review</a>
        </p>
      </div>
    </div>
    """

    return page_shell(
        title=f"Redirecting to {product['name']} — {config['site_name']}",
        description=f"Outbound affiliate redirect for {product['name']}. {config['disclosure_short']}",
        base_path=base_path,
        site_url=site_url,
        canonical_route=f"go/{slug}/",
        config=config,
        body_html=body,
        noindex=True,
        inline_script=inline,
    )


def build_studio_page(
    catalog: dict[str, Any],
    generated: dict[str, Any],
    config: dict[str, Any],
    base_path: str,
    site_url: str,
    active_tag: str,
) -> str:
    items = generated["items"]
    ordered = sorted(catalog["products"], key=lambda p: items[p["slug"]]["priority_rank"])
    avg_score = round(sum(items[p["slug"]]["demand_score"] for p in ordered) / max(1, len(ordered)))

    setup_banner = ""
    if active_tag == "YOURTAG-20":
        setup_banner = """
        <div class="setup-alert">
          <strong>Action needed to earn commissions:</strong> Your site is live with placeholder tag <code>YOURTAG-20</code>.
          After creating your Amazon Associates US account (CPF + W-8BEN), go to GitHub →
          <strong>Settings → Secrets and variables → Actions → Variables</strong>, add <code>AMAZON_US_TAG</code> with your store ID, and re-run <em>Deploy GitHub Pages</em>.
        </div>"""

    rows = []
    kits = []
    for p in ordered:
        slug = p["slug"]
        g = items[slug]
        pin = g["pinterest_pin"]
        script = g["short_video_script"]
        rows.append(
            f"""
          <tr>
            <td><strong>#{g['priority_rank']}</strong></td>
            <td><a href="{esc(href_for(base_path, f'picks/{slug}/'))}" style="font-weight: 600;">{esc(p['name'])}</a><br><span style="font-size:0.78rem;color:var(--ink-soft);">{esc(p['asin'])} · {esc(p['price_tier'])}</span></td>
            <td><strong>{g['demand_score']}</strong>/100</td>
            <td>{p['amazon_commission_pct']}%</td>
            <td data-click-count="{esc(slug)}">0</td>
            <td><button class="btn btn-secondary btn-sm" type="button" data-utm-copy="{esc(slug)}">Copy Link</button></td>
          </tr>"""
        )

        pin_copy = f"{pin['title']}\n\n{pin['description']}\n\n{' '.join(pin.get('hashtags', []))}"
        beats = "\n".join(script.get("demo_beats", []))
        video_copy = (
            f"HOOK: {script['hook_3s']}\n"
            f"{beats}\n"
            f"CTA: {script['cta']}\n\n"
            f"CAPTION: {script['caption']} {' '.join(script.get('hashtags', []))}"
        )

        kits.append(
            f"""
        <article class="kit-card">
          <div>
            <img class="kit-pin-preview" src="{esc(href_for(base_path, f'assets/pins/{slug}.svg'))}" alt="Pinterest Pin for {esc(p['name'])}" loading="lazy">
            <a class="btn btn-secondary btn-sm" style="width: 100%; margin-top: 0.6rem;" href="{esc(href_for(base_path, f'assets/pins/{slug}.svg'))}" download="{esc(slug)}-pin.svg">Download Pin SVG</a>
          </div>
          <div>
            <h3>#{g['priority_rank']} · {esc(p['name'])}</h3>
            <p style="margin: 0; font-size: 0.8rem; color: var(--ink-soft);">Board: {esc(pin['board'])} · Mode: {esc(g.get('generator_mode', 'deterministic'))}</p>
            <div class="kit-box">{esc(pin_copy)}</div>
            <button class="btn btn-primary btn-sm" type="button" data-copy-text="{esc(pin_copy)}" data-copy-label="Pinterest copy copied!">Copy Pinterest Copy</button>
            <div class="kit-box" style="margin-top: 0.8rem;">{esc(video_copy)}</div>
            <button class="btn btn-sage btn-sm" type="button" data-copy-text="{esc(video_copy)}" data-copy-label="20s video script copied!">Copy 20s Video Script</button>
          </div>
        </article>"""
        )

    checklist_items = [
        ("assoc", "Apply to Amazon Associates US from Brazil using your CPF and complete the W-8BEN tax interview."),
        ("tag", "Save your Amazon Store ID in GitHub Actions Variables as AMAZON_US_TAG and trigger Deploy Pages."),
        ("gemini", "Optional: add a free Google AI Studio key as GEMINI_API_KEY in GitHub Secrets for dynamic weekly rewrites."),
        ("pin1", "Publish your first 5 Pinterest Pins from the Distribution Kit below (link directly to /picks/<slug>/?src=pinterest)."),
        ("short1", "Post 3 short vertical demos (YouTube Shorts / Reels / TikTok) using the 20s scripts below with #ad disclosure."),
        ("sales3", "Hit your first 3 qualifying sales within 180 days to lock in your account and unlock Creators API/PA-API."),
        ("beacon", "Optional: connect a free Cloudflare Worker / GoatCounter endpoint in ANALYTICS_BEACON_URL for global click logs."),
    ]
    checklist_html = "".join(
        f'<li><label><input type="checkbox" data-check-id="{cid}"><span>{esc(text)}</span></label></li>'
        for cid, text in checklist_items
    )

    body = f"""
    <div id="studio-root" class="container section" data-site-url="{esc(site_url)}">
      <div class="section-head">
        <div>
          <span class="hero-kicker">Internal Operations · noindex</span>
          <h1 style="font-family: var(--font-display); font-size: clamp(1.9rem, 3.5vw, 2.7rem); margin: 0 0 0.4rem;">Growth &amp; Validation Studio</h1>
          <p>Track demand rankings, copy UTM links, download ready-to-post Pinterest Pins, and run your 7-day zero-cost validation sprint.</p>
        </div>
        <button id="studio-reset-clicks" class="btn btn-secondary btn-sm" type="button">Reset Local Test Clicks</button>
      </div>

      {setup_banner}

      <div class="studio-stats">
        <div class="stat-card"><strong>{len(ordered)}</strong><span>Active products</span></div>
        <div class="stat-card"><strong>{avg_score}</strong><span>Avg. demand score</span></div>
        <div class="stat-card"><strong id="studio-total-clicks">0</strong><span>Browser-logged clicks</span></div>
        <div class="stat-card"><strong>{esc(generated['pipeline_mode'])}</strong><span>Last AI pipeline mode</span></div>
      </div>

      <div class="section-head" style="margin-bottom: 0.9rem;">
        <div>
          <h2 style="font-size: 1.45rem;">Validation Scorecard &amp; UTM Links</h2>
        </div>
        <div class="search-sort">
          <label for="studio-utm-channel" style="font-size: 0.85rem; font-weight: 600;">UTM Channel:</label>
          <select id="studio-utm-channel" class="select">
            <option value="pinterest">pinterest</option>
            <option value="shorts">shorts</option>
            <option value="tiktok">tiktok</option>
            <option value="reddit">reddit</option>
            <option value="newsletter">newsletter</option>
          </select>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Rank</th>
              <th>Product</th>
              <th>Demand</th>
              <th>US Comm.</th>
              <th>Local Clicks</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {"".join(rows)}
          </tbody>
        </table>
      </div>

      <h2 style="font-family: var(--font-display); font-size: 1.55rem; margin: 0 0 1rem;">Automated Distribution Kit (12 Pins + Video Scripts)</h2>
      <div class="kit-grid">
        {"".join(kits)}
      </div>

      <section class="panel">
        <h2>7-Day Zero-Cost Validation Checklist</h2>
        <p style="margin: 0 0 1rem; color: var(--ink-muted); font-size: 0.92rem;">Progress saves automatically in this browser.</p>
        <ul class="checklist">{checklist_html}</ul>
      </section>
    </div>
    """

    return page_shell(
        title=f"Growth Studio — {config['site_name']}",
        description="Internal validation scorecard, Pinterest pins, and video scripts for Countertop25.",
        base_path=base_path,
        site_url=site_url,
        canonical_route="studio/",
        config=config,
        body_html=body,
        noindex=True,
    )


def build_404_page(config: dict[str, Any], base_path: str, site_url: str) -> str:
    body = f"""
    <div class="container go-wrap">
      <div class="go-card">
        <p style="font-size: 0.82rem; font-weight: 700; color: var(--accent); margin: 0;">404 — Page not found</p>
        <h1>That kitchen find moved.</h1>
        <p>Browse our twelve curated Under $25 kitchen and coffee upgrades back on the homepage.</p>
        <p style="margin-top: 1.3rem;">
          <a class="btn btn-primary" href="{esc(href_for(base_path, ''))}">Back to {esc(config['site_name'])}</a>
        </p>
      </div>
    </div>
    """
    return page_shell(
        title=f"Not Found — {config['site_name']}",
        description="Page not found.",
        base_path=base_path,
        site_url=site_url,
        canonical_route="404.html",
        config=config,
        body_html=body,
        noindex=True,
    )


def build_sitemap(catalog: dict[str, Any], generated: dict[str, Any], site_url: str) -> str:
    base = site_url.rstrip("/")
    lastmod = generated["generated_at"][:10]
    urls = [f"{base}/"]
    for p in catalog["products"]:
        urls.append(f"{base}/picks/{p['slug']}/")
    entries = "\n".join(
        f"  <url><loc>{esc(u)}</loc><lastmod>{lastmod}</lastmod></url>" for u in urls
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )


def build_robots(site_url: str) -> str:
    base = site_url.rstrip("/")
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /go/\n"
        "Disallow: /studio/\n"
        f"Sitemap: {base}/sitemap.xml\n"
    )


def build_site(base_path_override: str | None = None, site_url_override: str | None = None) -> None:
    config = load_json(CONFIG_PATH)
    catalog = load_json(CATALOG_PATH)
    generated = load_json(GENERATED_PATH)

    raw_base = base_path_override if base_path_override is not None else os.environ.get("SITE_BASE_PATH", config.get("base_path", ""))
    base_path = normalize_base_path(raw_base)
    site_url = (site_url_override or os.environ.get("SITE_URL") or config.get("site_url", "https://ivanzitus.github.io/countertop25")).rstrip("/")
    active_tag = os.environ.get("AMAZON_US_TAG", "").strip() or config.get("amazon_us_tag", "YOURTAG-20")

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    (DIST_DIR / "assets" / "pins").mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "picks").mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "go").mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "studio").mkdir(parents=True, exist_ok=True)

    # Static assets
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")
    (DIST_DIR / "assets" / "styles.css").write_text(render_styles(), encoding="utf-8")
    (DIST_DIR / "assets" / "app.js").write_text(render_app_js(), encoding="utf-8")

    # Home
    (DIST_DIR / "index.html").write_text(
        build_home_page(catalog, generated, config, base_path, site_url),
        encoding="utf-8",
    )

    cat_map = {c["id"]: c for c in catalog["categories"]}
    runtime_records = []

    for product in catalog["products"]:
        slug = product["slug"]
        gen = generated["items"][slug]
        offers = build_affiliate_urls(product, config)

        # Pick detail page
        pick_dir = DIST_DIR / "picks" / slug
        pick_dir.mkdir(parents=True, exist_ok=True)
        (pick_dir / "index.html").write_text(
            build_pick_page(product, gen, catalog, config, offers, base_path, site_url),
            encoding="utf-8",
        )

        # Redirector /go/<slug>/
        go_dir = DIST_DIR / "go" / slug
        go_dir.mkdir(parents=True, exist_ok=True)
        (go_dir / "index.html").write_text(
            build_go_page(product, config, offers, base_path, site_url),
            encoding="utf-8",
        )

        # Pinterest pin SVG
        pin_svg = generate_pin_svg(product, gen, cat_map[product["category"]]["short_label"])
        (DIST_DIR / "assets" / "pins" / f"{slug}.svg").write_text(pin_svg, encoding="utf-8")

        runtime_records.append(
            {
                "slug": slug,
                "name": product["name"],
                "asin": product["asin"],
                "category": product["category"],
                "price_tier": product["price_tier"],
                "demand_score": gen["demand_score"],
                "priority_rank": gen["priority_rank"],
                "amazon_url": offers["amazon"]["url"],
            }
        )

    (DIST_DIR / "assets" / "catalog-runtime.json").write_text(
        json.dumps(
            {
                "generated_at": generated["generated_at"],
                "amazon_us_tag_configured": active_tag != "YOURTAG-20",
                "products": runtime_records,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    # Studio, 404, SEO
    (DIST_DIR / "studio" / "index.html").write_text(
        build_studio_page(catalog, generated, config, base_path, site_url, active_tag),
        encoding="utf-8",
    )
    (DIST_DIR / "404.html").write_text(
        build_404_page(config, base_path, site_url),
        encoding="utf-8",
    )
    (DIST_DIR / "sitemap.xml").write_text(
        build_sitemap(catalog, generated, site_url),
        encoding="utf-8",
    )
    (DIST_DIR / "robots.txt").write_text(build_robots(site_url), encoding="utf-8")

    print(
        f"[build_site] Built {len(catalog['products'])} picks into {DIST_DIR} "
        f"(base_path='{base_path}', tag='{active_tag}')"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Countertop25 static affiliate site")
    parser.add_argument("--base-path", default=None, help="URL base path (e.g. '' or '/countertop25')")
    parser.add_argument("--site-url", default=None, help="Canonical public site URL")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    build_site(base_path_override=args.base_path, site_url_override=args.site_url)


if __name__ == "__main__":
    main()
