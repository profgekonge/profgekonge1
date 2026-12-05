"""Checks for the portfolio site. Run from the repo root:  python -m unittest discover tests -v"""
import json
import os
import re
import struct
import sys
import unittest
from html.parser import HTMLParser
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import set_downloads as sd  # noqa: E402

SITE = "https://profgekonge.github.io/profgekonge1/"
IMG = os.path.join(ROOT, "assets", "img")
PENDING = '<a class="btn dl" data-dl="mydm-windows" data-label="Download for Windows" aria-disabled="true">Windows coming soon</a>'


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class Page:
    """Parsed HTML: tags, ids, head metadata, JSON-LD blocks."""

    def __init__(self, text):
        self.text = text
        self.tags, self.ids, self.meta, self.jsonld = [], set(), {}, []
        self.title = None
        page = self

        class P(HTMLParser):
            capture = None
            buf = ""

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                page.tags.append((tag, a))
                if "id" in a:
                    page.ids.add(a["id"])
                if tag == "meta":
                    page.meta[a.get("name") or a.get("property")] = a.get("content")
                if tag == "title" or (tag == "script" and a.get("type") == "application/ld+json"):
                    self.capture, self.buf = tag, ""

            def handle_data(self, data):
                if self.capture:
                    self.buf += data

            def handle_endtag(self, tag):
                if tag == self.capture:
                    if tag == "title":
                        page.title = self.buf.strip()
                    else:
                        page.jsonld.append(self.buf)
                    self.capture = None

        P(convert_charrefs=True).feed(text)

    def attr(self, tag, **match):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in match.items())]


class DriveLinkTests(unittest.TestCase):
    def test_drive_direct_view_link(self):
        self.assertEqual(sd.drive_direct("https://drive.google.com/file/d/ABC_123-x/view?usp=sharing"),
                         "https://drive.google.com/uc?export=download&id=ABC_123-x")

    def test_drive_direct_open_link(self):
        self.assertEqual(sd.drive_direct("https://drive.google.com/open?id=ABC"),
                         "https://drive.google.com/uc?export=download&id=ABC")

    def test_drive_direct_uc_link(self):
        self.assertEqual(sd.drive_direct("https://drive.google.com/uc?id=XYZ&export=download"),
                         "https://drive.google.com/uc?export=download&id=XYZ")

    def test_drive_direct_rejects_other(self):
        with self.assertRaises(ValueError):
            sd.drive_direct("https://example.com/x")

    def test_apply_sets_href(self):
        out = sd.apply_downloads(PENDING, {"mydm-windows": "https://drive.google.com/file/d/ID9/view"})
        self.assertIn('href="https://drive.google.com/uc?export=download&amp;id=ID9"', out)
        self.assertNotIn("aria-disabled", out)
        self.assertIn(">Download for Windows</a>", out)

    def test_apply_github_link_passes_through(self):
        url = "https://github.com/profgekonge/Home-Gym/raw/main/home-workout-no-equipment.apk"
        html = PENDING.replace("mydm-windows", "homegym-android")
        self.assertIn(f'href="{url}"', sd.apply_downloads(html, {"homegym-android": url}))

    def test_apply_empty_link_stays_pending(self):
        out = sd.apply_downloads(PENDING, {"mydm-windows": ""})
        self.assertIn('aria-disabled="true"', out)
        self.assertNotIn("href=", out)
        self.assertIn(">Windows coming soon</a>", out)

    def test_apply_is_idempotent_and_reversible(self):
        link = {"mydm-windows": "https://drive.google.com/open?id=Q"}
        once = sd.apply_downloads(PENDING, link)
        self.assertEqual(once, sd.apply_downloads(once, link))
        self.assertEqual(sd.apply_downloads(once, {"mydm-windows": ""}), PENDING)


class ImageTests(unittest.TestCase):
    EXPECTED = ["gekongebt-1.webp", "gekongebt-2.webp", "mydm-1.webp", "homegym-1.webp",
                "og-card.png", "favicon.svg", "favicon.ico"]

    def test_images_present(self):
        for name in self.EXPECTED:
            self.assertTrue(os.path.isfile(os.path.join(IMG, name)), name)

    def test_images_small(self):
        for name in os.listdir(IMG):
            self.assertLessEqual(os.path.getsize(os.path.join(IMG, name)), 250 * 1024, name)

    def test_og_card_size(self):
        with open(os.path.join(IMG, "og-card.png"), "rb") as f:
            head = f.read(24)
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", head[16:24]), (1200, 630))


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Page(read("index.html"))

    def test_seo_head(self):
        p = self.p
        self.assertEqual(p.title, "Fidelis Gekonge (Prof. Gekonge) · Founder & Full-Stack Developer, Kenya")
        desc = p.meta.get("description") or ""
        self.assertTrue(120 <= len(desc) <= 160, len(desc))
        self.assertFalse(desc.startswith("Mofi"))
        self.assertEqual(p.attr("link", rel="canonical")[0]["href"], SITE)
        self.assertEqual(p.meta["og:image"], SITE + "assets/img/og-card.png")
        self.assertEqual(p.meta["og:url"], SITE)
        self.assertEqual(p.meta["twitter:card"], "summary_large_image")
        self.assertEqual(p.attr("html")[0].get("lang"), "en")
        self.assertTrue(p.attr("meta", name="viewport"))

    def test_jsonld(self):
        items = []
        for block in self.p.jsonld:
            data = json.loads(block)
            items += data.get("@graph", [data])
        people = [i for i in items if i["@type"] == "Person"]
        self.assertEqual(len(people), 1)
        person = people[0]
        self.assertEqual(person["name"], "Fidelis Gekonge")
        self.assertEqual(person["alternateName"], "Prof. Gekonge")
        for url in ("https://github.com/profgekonge",
                    "https://www.linkedin.com/in/fidelis-gekonge-12126b310/",
                    "https://x.com/profgekonge1"):
            self.assertIn(url, person["sameAs"])
        apps = sorted(i["name"] for i in items if i["@type"] == "SoftwareApplication")
        self.assertEqual(apps, ["GekongeBT", "Home Gym", "MyDM"])

    def test_sections(self):
        for sid in ("apps", "products", "work", "services", "contact"):
            self.assertIn(sid, self.p.ids)
        hrefs = {a.get("href") for a in self.p.attr("a")}
        for url in ("https://isp.vumakua.com", "https://labs.vumakua.com", "https://vumakua.com",
                    "https://espenenza.com", "https://github.com/profgekonge/Craft-Worship",
                    "mailto:fidgek2@gmail.com"):
            self.assertIn(url, hrefs)

    def test_no_gsm_content(self):
        for word in ("gsm", "goat", "unlock", "frp"):
            self.assertIsNone(re.search(word, self.p.text, re.I), word)

    def test_images_have_alt(self):
        for img in self.p.attr("img"):
            self.assertTrue(img.get("alt"), img.get("src"))

    def test_local_refs_exist(self):
        for _tag, a in self.p.tags:
            for key in ("src", "href"):
                ref = a.get(key)
                if not ref or urlparse(ref).scheme or ref.startswith(("#", "//")):
                    continue
                path = ref.split("#")[0].split("?")[0]
                self.assertTrue(os.path.exists(os.path.join(ROOT, path)), ref)

    def test_pending_downloads_have_no_href(self):
        links = json.loads(read("tools/downloads.json"))
        buttons = [a for t, a in self.p.tags if t == "a" and "data-dl" in a]
        self.assertEqual(sorted(b["data-dl"] for b in buttons), sorted(links))
        for b in buttons:
            if links[b["data-dl"]]:
                self.assertTrue(b.get("href", "").startswith("https://"), b)
            else:
                self.assertNotIn("href", b)
                self.assertEqual(b.get("aria-disabled"), "true")

    def test_sitemap_and_robots(self):
        self.assertEqual(re.findall(r"<loc>([^<]+)</loc>", read("sitemap.xml")), [SITE])
        self.assertIn("Sitemap: " + SITE + "sitemap.xml", read("robots.txt"))
        self.assertFalse(os.path.exists(os.path.join(ROOT, "new.html")))


class AssetTests(unittest.TestCase):
    def test_assets_linked(self):
        p = Page(read("index.html"))
        self.assertTrue(p.attr("link", rel="stylesheet", href="assets/css/site.css"))
        self.assertTrue([a for a in p.attr("script", src="assets/js/site.js") if "defer" in a])
        self.assertNotIn("cdn.tailwindcss.com", p.text)

    def test_css_tokens_and_modes(self):
        css = read("assets/css/site.css")
        start = css.index(":root")
        root = css[start:css.index("}", start)]
        for token in ("--bg", "--fg", "--accent"):
            self.assertIn(token, root)
        self.assertIn("prefers-color-scheme: dark", css)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn('[data-theme="light"]', css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn(":focus-visible", css)

    def test_js_behaviours(self):
        js = read("assets/js/site.js")
        for needle in ("localStorage", "try", "data-theme", "aria-expanded", "PaystackPop",
                       "pk_live_8a364e85699350340d7651891a6d8afe5f922957", "success-page.html",
                       "navigator.clipboard"):
            self.assertIn(needle, js)


def _lum(hex_color):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def tokens(block):
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6})", block))


class ReviewFixTests(unittest.TestCase):
    """Regression tests for the final review's Important findings."""

    @classmethod
    def setUpClass(cls):
        css = read("assets/css/site.css")
        cls.css = css
        start = css.index(":root {")
        cls.light = tokens(css[start:css.index("}", start)])
        dstart = css.index(':root[data-theme="dark"] {')
        cls.dark = {**cls.light, **tokens(css[dstart:css.index("}", dstart)])}

    def test_enter_in_coffee_form_pays_not_cancels(self):
        p = Page(read("index.html"))
        form_buttons = [a for t, a in p.tags if t == "button" and a.get("value") in ("cancel", "pay")]
        cancel = [b for b in form_buttons if b["value"] == "cancel"][0]
        self.assertEqual(cancel.get("type"), "button")  # not a submit button, so Enter can't trigger it
        js = read("assets/js/site.js")
        self.assertNotIn("e.submitter", js)  # every submit means pay (also works on older Safari)
        self.assertIn('data-close', js)

    def test_focus_ring_visible_in_both_themes(self):
        self.assertIn("outline: 3px solid var(--focus)", self.css)
        self.assertGreaterEqual(contrast(self.light["--focus"], self.light["--bg"]), 3)
        self.assertGreaterEqual(contrast(self.light["--focus"], "#FFFFFF"), 3)
        self.assertGreaterEqual(contrast(self.dark["--focus"], self.dark["--bg"]), 3)
        self.assertGreaterEqual(contrast(self.dark["--focus"], self.dark["--surface"]), 3)

    def test_dialog_error_readable_in_both_themes(self):
        self.assertIn("color: var(--danger)", self.css)
        self.assertGreaterEqual(contrast(self.light["--danger"], self.light["--surface"]), 4.5)
        self.assertGreaterEqual(contrast(self.dark["--danger"], self.dark["--surface"]), 4.5)

    def test_no_build_junk_tracked(self):
        import subprocess
        tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout
        self.assertNotIn("__pycache__", tracked)
        self.assertIn("__pycache__/", read(".gitignore"))


if __name__ == "__main__":
    unittest.main()
