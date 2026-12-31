"""Automated validation & compliance test suite for Countertop25."""

from __future__ import annotations

import csv
import html
import json
import os
import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ai_pipeline  # noqa: E402
import build_site  # noqa: E402

CATALOG_PATH = ROOT / "data" / "catalog.json"
CONFIG_PATH = ROOT / "config" / "affiliates.json"
GENERATED_PATH = ROOT / "data" / "generated_content.json"
DIST_DIR = ROOT / "dist"
PINTEREST_CSV = ROOT / "content" / "pinterest_bulk.csv"
DIGEST_MD = ROOT / "content" / "weekly_digest.md"

DISCLOSURE_PHRASE = "As an Amazon Associate I earn from qualifying purchases"
ASIN_RE = re.compile(r"^[A-Z0-9]{10}$")
FORBIDDEN_PRICE_RE = re.compile(r"(?i)(?<!under\s)\$\d+(?:\.\d{1,2})?")
SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
TAG_RE = re.compile(r"<[^>]+>")
HREF_RE = re.compile(r'(?:href|src)="([^"]+)"')


def visible_text(raw_html: str) -> str:
    stripped = SCRIPT_STYLE_RE.sub(" ", raw_html)
    stripped = TAG_RE.sub(" ", stripped)
    return html.unescape(stripped)


class TestCatalogIntegrity(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    def test_twelve_products_with_unique_slugs_and_valid_asins(self) -> None:
        products = self.catalog["products"]
        self.assertGreaterEqual(len(products), 12)
        slugs = [p["slug"] for p in products]
        self.assertEqual(len(slugs), len(set(slugs)), "Duplicate product slugs found")
        cat_ids = {c["id"] for c in self.catalog["categories"]}
        slug_set = set(slugs)

        for p in products:
            self.assertRegex(p["asin"], ASIN_RE, f"Invalid ASIN for {p['slug']}: {p['asin']}")
            self.assertIn(p["category"], cat_ids, f"Invalid category for {p['slug']}")
            self.assertIn(p["alternative_slug"], slug_set, f"Missing alternative_slug for {p['slug']}")
            self.assertGreaterEqual(len(p["pros"]), 2)
            self.assertGreaterEqual(len(p["cons"]), 2)


class TestAIPipeline(unittest.TestCase):
    def test_demand_score_bounds(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        for p in catalog["products"]:
            score = ai_pipeline.compute_demand_score(p)
            self.assertIsInstance(score, int)
            self.assertGreaterEqual(score, 0)
            self.assertLessEqual(score, 100)

    def test_compliance_sanitizer_strips_hardcoded_prices(self) -> None:
        raw = "Great pick for $12.99 or even $19, staying Under $25 total."
        cleaned = ai_pipeline.enforce_compliance_text(raw)
        self.assertNotIn("$12.99", cleaned)
        self.assertNotIn("$19", cleaned)
        self.assertIn("Under $25", cleaned)

    def test_generated_exports_exist_and_complete(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        generated = json.loads(GENERATED_PATH.read_text(encoding="utf-8"))
        self.assertEqual(generated["total_products"], len(catalog["products"]))
        for p in catalog["products"]:
            slug = p["slug"]
            self.assertIn(slug, generated["items"])
            item = generated["items"][slug]
            self.assertIn("pinterest_pin", item)
            self.assertIn("short_video_script", item)
            self.assertIn("seo_meta_description", item)
            self.assertIn("demand_score", item)
            self.assertIn("priority_rank", item)

        self.assertTrue(PINTEREST_CSV.exists(), "pinterest_bulk.csv missing")
        with PINTEREST_CSV.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), len(catalog["products"]))
        self.assertTrue(DIGEST_MD.exists(), "weekly_digest.md missing")


class TestBuildAndCompliance(unittest.TestCase):
    def _assert_dist_valid(self, base_path: str) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        tag = os.environ.get("AMAZON_US_TAG", "").strip() or config["amazon_us_tag"]

        # Core artifacts
        for rel in [
            "index.html",
            "404.html",
            ".nojekyll",
            "robots.txt",
            "sitemap.xml",
            "studio/index.html",
            "assets/styles.css",
            "assets/app.js",
            "assets/catalog-runtime.json",
        ]:
            self.assertTrue((DIST_DIR / rel).exists(), f"Missing artifact: {rel}")

        html_files = list(DIST_DIR.rglob("*.html"))
        self.assertGreaterEqual(len(html_files), 2 + 2 * len(catalog["products"]))

        # Check compliance on every HTML page
        for html_file in html_files:
            content = html_file.read_text(encoding="utf-8")
            text = visible_text(content)
            # Zero hardcoded specific prices anywhere in visible text
            bad_prices = FORBIDDEN_PRICE_RE.findall(text)
            self.assertEqual(
                bad_prices,
                [],
                f"Hardcoded price(s) {bad_prices} found in {html_file.relative_to(DIST_DIR)}",
            )

            # Disclosure required on home, all pick pages, and all go pages
            rel_str = str(html_file.relative_to(DIST_DIR))
            if rel_str == "index.html" or rel_str.startswith(("picks/", "go/")):
                self.assertIn(
                    DISCLOSURE_PHRASE,
                    text,
                    f"Missing Amazon/FTC disclosure in {rel_str}",
                )

            # Validate internal absolute-path links exist inside dist/
            for match in HREF_RE.findall(content):
                if match.startswith(("http://", "https://", "mailto:", "tel:", "data:", "#")):
                    continue
                if "{{" in match or "${" in match:
                    continue
                parsed = urlparse(match)
                path = parsed.path
                if not path:
                    continue
                if base_path:
                    self.assertTrue(
                        path.startswith(base_path),
                        f"Internal link '{match}' in {rel_str} missing base_path '{base_path}'",
                    )
                    rel_path = path[len(base_path):].lstrip("/")
                else:
                    rel_path = path.lstrip("/")
                if not rel_path:
                    target = DIST_DIR / "index.html"
                elif rel_path.endswith("/"):
                    target = DIST_DIR / rel_path / "index.html"
                else:
                    target = DIST_DIR / rel_path
                self.assertTrue(
                    target.exists(),
                    f"Broken internal link '{match}' (resolved {target}) in {rel_str}",
                )

        # Check every product's routes, pin SVG, and affiliate tag
        for p in catalog["products"]:
            slug = p["slug"]
            self.assertTrue((DIST_DIR / "picks" / slug / "index.html").exists())
            go_file = DIST_DIR / "go" / slug / "index.html"
            self.assertTrue(go_file.exists())
            go_html = go_file.read_text(encoding="utf-8")
            self.assertIn('rel="sponsored noopener noreferrer"', go_html)
            self.assertIn(f"tag={tag}", go_html)

            pin_file = DIST_DIR / "assets" / "pins" / f"{slug}.svg"
            self.assertTrue(pin_file.exists())
            pin_text = pin_file.read_text(encoding="utf-8")
            self.assertEqual(FORBIDDEN_PRICE_RE.findall(pin_text), [], f"Hardcoded price in {pin_file.name}")

    def test_build_root_base_path(self) -> None:
        build_site.build_site(base_path_override="")
        self._assert_dist_valid("")

    def test_build_github_pages_subpath(self) -> None:
        build_site.build_site(base_path_override="/countertop25")
        self._assert_dist_valid("/countertop25")


if __name__ == "__main__":
    unittest.main()
