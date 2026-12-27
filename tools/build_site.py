"""Generate the site's pages from tools/content.py.

Run from the repo root:  python tools/build_site.py
Then:                    python -m unittest discover tests

All links are relative (the site is served by GitHub Pages at the address in CNAME),
except 404.html, which GitHub serves at any depth and so uses absolute paths.
"""
import html
import json
import os
import re
import sys
from datetime import date
from urllib.parse import quote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content as c  # noqa: E402
import set_downloads as sd  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = urlparse(c.SITE).path
YEAR = 2026


def e(text):
    return html.escape(str(text), quote=True)


def size(name):
    """Pixel size of an image in assets/img, so every <img> reserves its space."""
    from PIL import Image
    with Image.open(os.path.join(ROOT, "assets", "img", name)) as im:
        return im.size


SHOT_SIZES = "(max-width: 900px) 100vw, 60vw"


def srcset(src, root, sizes=SHOT_SIZES, attr="srcset"):
    """srcset/sizes for a screenshot that has small copies (tools/build_images.py --variants), else ""."""
    base = src.rsplit(".", 1)[0]
    parts = [f"{root}assets/img/{base}-{w}w.webp {w}w" for w in (480, 800)
             if os.path.exists(os.path.join(ROOT, "assets", "img", f"{base}-{w}w.webp"))]
    if not parts:
        return ""
    parts.append(f"{root}assets/img/{src} {size(src)[0]}w")
    return f' {attr}="{", ".join(parts)}" sizes="{sizes}"'


def domain(url):
    return urlparse(url).netloc


# ---------------------------------------------------------------- the logo, as SVG

# Traced from the logo artwork (sources/logo-trace.svg): a green ribbon and an ink ribbon
# crossing into an S. Each half is its own path so CSS can fold them in separately.
LOGO_BOX = "0 0 720 455"
LOGO_GREEN = "M294 100 354 48 359 283 300 308 132 400 360 402 360 406 0 452 0 425 299 300Z"
LOGO_INK = "M360 172 585 55 367 55 360 48 720 0 720 22 419 150 422 352 361 406Z"


def logo(label=None, cls="logo"):
    """The whole logo in one SVG. Decorative unless a label is given."""
    a11y = f'role="img" aria-label="{e(label)}"' if label else 'aria-hidden="true"'
    return (f'<svg class="{cls}" viewBox="{LOGO_BOX}" {a11y} focusable="false">'
            f'<path class="logo-green" fill="#0FA34C" d="{LOGO_GREEN}"/>'
            f'<path class="logo-ink" fill="#231F20" d="{LOGO_INK}"/></svg>')


def fold(cls="", label=None):
    """The logo as two stacked halves, for the crisscross fold animation."""
    a11y = f' role="img" aria-label="{e(label)}"' if label else ""
    halves = "".join(
        f'<svg class="logo fold-{half}" viewBox="{LOGO_BOX}" aria-hidden="true" focusable="false">'
        f'<path class="logo-{half}" fill="{fill}" d="{d}"/></svg>'
        for half, fill, d in (("ink", "#231F20", LOGO_INK), ("green", "#0FA34C", LOGO_GREEN)))
    return f'<div class="fold {cls}"{a11y}>{halves}</div>'


# ---------------------------------------------------------------- icons & covers

WA_ICON = ('<svg class="wa-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor"><path d="M17.47 14.38c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.16-.17.2-.35.22-.64.08-.3-.15-1.26-.47-2.39-1.48-.88-.79-1.48-1.76-1.65-2.06-.17-.3-.02-.46.13-.6.13-.14.3-.35.45-.52.15-.18.2-.3.3-.5.1-.2.05-.37-.03-.52-.07-.15-.67-1.61-.92-2.2-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.8.37-.27.3-1.04 1.02-1.04 2.48 0 1.46 1.07 2.88 1.21 3.07.15.2 2.1 3.2 5.08 4.49.71.3 1.26.49 1.7.63.71.22 1.36.19 1.87.12.57-.09 1.76-.72 2-1.42.25-.69.25-1.29.18-1.41-.08-.13-.28-.2-.57-.35m-5.42 7.4h-.01a9.87 9.87 0 0 1-5.03-1.38l-.36-.21-3.74.98 1-3.65-.24-.37a9.86 9.86 0 0 1-1.51-5.26c0-5.45 4.44-9.88 9.89-9.88 2.64 0 5.12 1.03 6.99 2.9a9.82 9.82 0 0 1 2.89 6.99c0 5.45-4.44 9.89-9.88 9.89m8.41-18.3A11.82 11.82 0 0 0 12.05 0C5.5 0 .16 5.34.16 11.89c0 2.1.55 4.14 1.59 5.95L.06 24l6.3-1.65a11.88 11.88 0 0 0 5.68 1.45h.01c6.55 0 11.89-5.34 11.89-11.89a11.82 11.82 0 0 0-3.48-8.41z"/></svg>')

HOMEGYM_ICON = (
    '<svg class="app-icon" viewBox="0 0 108 108" width="96" height="96" role="img" aria-label="Home Gym icon">'
    '<rect width="108" height="108" rx="24" fill="#E8541E"/>'
    '<g transform="translate(17 16) scale(0.74)" fill="none" stroke="#FFFFFF" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M24 47 50 24 76 47" stroke-width="8"/><path d="M31 66H69" stroke-width="6"/>'
    '<path d="M23 58V74M77 58V74" stroke-width="8"/><path d="M30 61V71M70 61V71" stroke-width="5"/></g></svg>'
)

CRAFT_ICON = (
    '<svg class="app-icon" viewBox="0 0 64 64" width="96" height="96" role="img" aria-label="Craft Worship icon">'
    '<rect width="64" height="64" rx="14" fill="#161827"/>'
    '<g transform="translate(3 3) scale(0.9)">'
    '<path d="M50 12H14a6 6 0 0 0-6 6v22a6 6 0 0 0 6 6h36" fill="none" stroke="#f5a524" stroke-width="4.5" stroke-linecap="round"/>'
    '<path d="M44 19H18a3 3 0 0 0-3 3v14a3 3 0 0 0 3 3h26" fill="none" stroke="#7c8cff" stroke-width="3" stroke-linecap="round"/>'
    '<rect x="29" y="22" width="3" height="14" rx="1" fill="#fff"/><rect x="25" y="26" width="11" height="3" rx="1" fill="#fff"/>'
    '<circle cx="51" cy="29" r="3.2" fill="#e5484d"/>'
    '<path d="M22 54h20" stroke="#f5a524" stroke-width="4.5" stroke-linecap="round"/></g></svg>'
)


def cover_svg(kind, label):
    """Illustrated covers for work that has no public screenshot. Colours come from CSS."""
    a = f'class="cover" viewBox="0 0 1200 750" role="img" aria-label="{e(label)}" preserveAspectRatio="xMidYMid slice"'
    if kind == "confidential":
        rows = "".join(
            f'<rect class="c-line" x="{330 + (i % 3) * 8}" y="{250 + i * 52}" width="{560 - (i * 47) % 220}" height="18" rx="9"/>'
            for i in range(8))
        cards = "".join(f'<rect class="c-soft" x="{330 + i * 190}" y="120" width="170" height="96" rx="14"/>' for i in range(4))
        return (f'<svg {a}><rect class="c-bg" width="1200" height="750"/>'
                '<rect class="c-panel" x="60" y="60" width="220" height="630" rx="18"/>'
                + "".join(f'<rect class="c-line" x="92" y="{120 + i * 56}" width="{150 - (i * 23) % 60}" height="16" rx="8"/>' for i in range(9))
                + cards + rows
                + '<g class="c-stamp" transform="rotate(-14 600 380)"><rect x="330" y="300" width="540" height="150" rx="16"/>'
                '<text x="600" y="368" text-anchor="middle">Confidential</text>'
                '<text class="c-stamp-sub" x="600" y="414" text-anchor="middle">Client system, shown by scope only</text></g></svg>')
    if kind == "map":
        streets = "".join(f'<path class="c-road" d="M{-50 + i * 170} 0 L{150 + i * 150} 750"/>' for i in range(9))
        streets += "".join(f'<path class="c-road" d="M0 {60 + i * 130} L1200 {i * 118}"/>' for i in range(7))
        return (f'<svg {a}><rect class="c-bg" width="1200" height="750"/>{streets}'
                '<path class="c-route" d="M250 590 C 380 520, 420 420, 560 400 S 820 300, 930 170"/>'
                '<g class="c-pin"><circle cx="250" cy="590" r="26"/><circle class="c-pin-dot" cx="250" cy="590" r="9"/></g>'
                '<g class="c-pin c-pin-end"><path d="M930 105c-30 0-52 22-52 50 0 38 52 86 52 86s52-48 52-86c0-28-22-50-52-50z"/>'
                '<circle class="c-pin-dot" cx="930" cy="153" r="16"/></g>'
                '<g class="c-parcel" transform="translate(540 360)"><rect width="64" height="56" rx="8"/><path d="M0 18H64M32 0V18"/></g></svg>')
    if kind == "pitch":
        return (f'<svg {a}><rect class="c-bg" width="1200" height="750"/>'
                + "".join(f'<rect class="c-stripe" x="{i * 150}" y="0" width="75" height="750"/>' for i in range(8))
                + '<g class="c-lines"><rect x="90" y="70" width="1020" height="610"/><path d="M600 70V680"/>'
                '<circle cx="600" cy="375" r="92"/><rect x="90" y="215" width="160" height="320"/><rect x="950" y="215" width="160" height="320"/>'
                '<rect x="90" y="300" width="60" height="150"/><rect x="1050" y="300" width="60" height="150"/></g>'
                + "".join(f'<circle class="c-player{" c-alt" if i % 2 else ""}" cx="{cx}" cy="{cy}" r="16"/>'
                          for i, (cx, cy) in enumerate([(330, 220), (420, 470), (520, 330), (700, 260), (760, 520), (870, 380), (300, 560), (640, 610)]))
                + '</svg>')
    if kind == "rooms":
        cells = []
        for r in range(4):
            for col in range(7):
                free = (r * 7 + col) % 5 in (1, 3)
                cells.append(f'<rect class="{"c-free" if free else "c-taken"}" x="{150 + col * 132}" y="{150 + r * 120}" width="112" height="96" rx="12"/>')
        return (f'<svg {a}><rect class="c-bg" width="1200" height="750"/>'
                '<path class="c-roof" d="M110 130 600 40 1090 130"/>' + "".join(cells)
                + '<rect class="c-free" x="150" y="660" width="28" height="28" rx="6"/><text class="c-key" x="192" y="684">Free tonight</text>'
                '<rect class="c-taken" x="400" y="660" width="28" height="28" rx="6"/><text class="c-key" x="442" y="684">Taken</text></svg>')
    raise ValueError(kind)


def visual(case, root, frame=True, eager=False):
    """Screenshot in a browser frame, or an illustrated cover."""
    url = case.get("url")
    bar = e(domain(url)) if url else ("private" if case["status"] == "private" else "not public yet")
    if case.get("shot"):
        src, alt = case["shot"]
        w, h = size(src)
        body = (f'<img src="{root}assets/img/{src}"{srcset(src, root)} width="{w}" height="{h}" alt="{e(alt)}"'
                f'{"" if eager else " loading=\"lazy\""} decoding="async">')
    else:
        kind = "confidential" if case.get("confidential") else case["cover"]
        body = cover_svg(kind, f"Illustration for {case['name']}")
    if not frame:
        return body
    return (f'<div class="frame"><div class="frame-bar" aria-hidden="true"><i></i><i></i><i></i>'
            f'<span>{bar}</span></div>{body}</div>')


def live_window(case, picture):
    """The screenshot, with a button that swaps it for the real site. Without JavaScript the button is a plain link."""
    if not (case.get("embed") and case["status"] == "live"):
        return picture
    name, url = e(case["name"]), case["url"]
    return (f'<div class="live" data-live="{url}" data-name="{name}">'
            f'<p class="live-start"><a class="btn" href="{url}" data-live-open>Try it here</a>'
            f'<span>Use {name} without leaving this page.</span></p>{picture}</div>')


def status(key):
    label, cls = c.STATUS[key]
    return f'<span class="pill pill-{cls}">{e(label)}</span>'


def dl_button(key, platform):
    # set_downloads.apply_downloads turns this into a real link once downloads.json has one
    return (f'<a class="btn dl" data-dl="{key}" data-label="Download for {platform}" '
            f'aria-disabled="true">{platform} coming soon</a>')


# ---------------------------------------------------------------- page shell

NAV = [("work/", "Work"), ("tiktok-requests/", "TikTok"), ("apps/", "Apps"), ("research/", "Research"), ("about/", "About"), ("contact/", "Contact")]


def head(*, title, desc, path, root, jsonld, noindex=False):
    assert 120 <= len(desc) <= 160, (len(desc), desc)
    url = c.SITE + path
    img = c.SITE + "assets/img/og-card.png"
    robots = '<meta name="robots" content="noindex">' if noindex else f'<link rel="canonical" href="{url}">'
    return f"""<!DOCTYPE html>
<html lang="en" data-root="{root}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{robots}
<meta name="author" content="Fidelis Gekonge">
<meta name="theme-color" content="#F3F6F2" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1C1A1B" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Fidelis Gekonge">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Fidelis Gekonge's logo with the words Founder and full-stack developer">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@profgekonge1">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{img}">
<link rel="icon" href="{root}assets/img/favicon.ico" sizes="48x48">
<link rel="icon" href="{root}assets/img/favicon-64.png" type="image/png">
<link rel="apple-touch-icon" href="{root}assets/img/apple-touch-icon.png">
<link rel="preload" href="{root}assets/fonts/bricolage-grotesque-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{root}assets/fonts/instrument-sans-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}assets/css/site.css">
<script>(function(d){{d.classList.add("js");try{{var t=localStorage.getItem("theme");if(t==="light"||t==="dark")d.setAttribute("data-theme",t);}}catch(e){{}}}})(document.documentElement)</script>
<script src="{root}assets/js/site.js" defer></script>
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": jsonld}, ensure_ascii=False)}</script>
</head>
<body>
"""


def header(root, current=None):
    home = root or "./"
    links = []
    for href, label in NAV:
        cur = ' aria-current="page"' if label == current else ""
        links.append(f'<li><a href="{root}{href}"{cur}>{label}</a></li>')
    return f"""<div class="loader" aria-hidden="true">
  {fold("loader-mark")}
  <span class="loader-bar"></span>
</div>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <div class="wrap top-row">
    <a class="brand" href="{home}" aria-label="Fidelis Gekonge, home">
      {logo()}
      <span>Fidelis Gekonge</span>
    </a>
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="nav">Menu</button>
    <nav id="nav" aria-label="Main">
      <ul>{"".join(links)}</ul>
      <button class="theme-btn" type="button" aria-label="Switch between light and dark theme">
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9 7 7 0 0 1-9-9z"/></svg>
      </button>
    </nav>
  </div>
</header>
<main id="main">
"""


# ------------------------------------------------------------------ coffee cups
# Drawn cups for the checkout. Each fills with coffee when picked: the coffee is a block
# clipped to the cup's body that slides up (CSS), so an empty cup is the resting state.
DRINKS = [  # (KES, name, cup)
    (100, "Espresso", "espresso"),
    (250, "Cappuccino", "cappuccino"),
    (500, "Large latte", "latte"),
    (1000, "Coffee for the team", "team"),
]
_SMALL = "h12v4a6 6 0 0 1-6 6h0a6 6 0 0 1-6-6z"
CUPS = {  # body path, top of the coffee, extra strokes, foam on top
    "espresso": ("M15 23h18v5a9 9 0 0 1-9 9h0a9 9 0 0 1-9-9z", 23,
                 '<path class="cup-line" d="M33 26h2.2a3.2 3.2 0 0 1 0 6.4H32.5"/><path class="cup-line" d="M10 41h28"/>', False),
    "cappuccino": ("M9 15h28v9a14 14 0 0 1-14 14h0A14 14 0 0 1 9 24z", 15,
                   '<path class="cup-line" d="M37 19h2.5a5.5 5.5 0 0 1 0 11H36"/><path class="cup-line" d="M5 43h36"/>', True),
    "latte": ("M14 4h20l-2.6 38H16.6z", 4, "", True),
    "team": ("".join(f"M{x} {y}{_SMALL}" for x, y in ((6, 11), (27, 11), (6, 29), (27, 29))), 11, "", False),
}


def cup(kind):
    body, top, extra, foam = CUPS[kind]
    froth = f'<rect class="foam" x="0" y="{top}" width="48" height="4"/>' if foam else ""
    return (f'<svg class="cup-art" viewBox="0 0 48 48" aria-hidden="true" focusable="false">'
            f'<defs><clipPath id="cup-{kind}"><path d="{body}"/></clipPath></defs>'
            f'<g clip-path="url(#cup-{kind})"><g class="brew"><rect class="coffee" x="0" y="{top}" width="48" height="{48 - top}"/>{froth}</g></g>'
            f'<path class="cup-line" d="{body}"/>{extra}</svg>')


# The big mug beside "your own amount". JS sets --level (0 to 1) from the amount and adds
# is-overflow for big gifts, which shows the foam crest, drips and a puddle.
OWN_CUP = (
    '<svg class="own-cup" viewBox="0 0 64 64" aria-hidden="true" focusable="false">'
    '<defs><clipPath id="cup-own"><path d="M12 14h34v26a14 14 0 0 1-14 14h-6A14 14 0 0 1 12 40z"/></clipPath></defs>'
    '<ellipse class="spill puddle" cx="29" cy="60" rx="22" ry="2.6"/>'
    '<g clip-path="url(#cup-own)"><g class="brew"><rect class="coffee" x="0" y="14" width="64" height="40"/>'
    '<rect class="foam" x="0" y="14" width="64" height="3"/></g></g>'
    '<path class="spill crest" d="M11 15c1-5 7-6 10-3c3-5 10-5 13-1c3-4 10-3 12 3z"/>'
    '<path class="spill drip d1" d="M12.5 15v10"/><path class="spill drip d2" d="M45.5 15v16"/>'
    '<circle class="spill splash s1" cx="18" cy="6" r="1.7"/><circle class="spill splash s2" cx="30" cy="3" r="1.3"/>'
    '<circle class="spill splash s3" cx="41" cy="6.5" r="1.5"/>'
    '<path class="cup-line" d="M12 14h34v26a14 14 0 0 1-14 14h-6A14 14 0 0 1 12 40z"/>'
    '<path class="cup-line" d="M46 22h3.5a8 8 0 0 1 0 16H46"/></svg>'
)

# The waiting state: a phone with the M-Pesa PIN prompt sliding in.
PHONE = (
    '<div class="phone" aria-hidden="true"><div class="phone-screen">'
    '<div class="stk"><p class="stk-title">M-PESA</p>'
    '<p class="stk-text">Pay <b data-stk-amount>KES 250</b> to Paystack for Prof Gekonge1?</p>'
    '<p class="stk-text">Enter M-PESA PIN:</p><p class="stk-pin"><i></i><i></i><i></i><i></i></p>'
    '<p class="stk-btns"><span>Cancel</span><span>Send</span></p></div>'
    '</div></div>'
)


# Small line icons for the coffee dialog (24 x 24, drawn with currentColor)
PAY_ICONS = {
    "cup": '<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><path d="M17 11h1.5a2.5 2.5 0 0 1 0 5H17"/><path d="M8 3c-1 1.5 1 2.5 0 4M12 3c-1 1.5 1 2.5 0 4"/>',
    "pour": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    "wallet": '<rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M3 10h18M16 14.5h2"/>',
    "mobile": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "card": '<rect x="3" y="5.5" width="18" height="13" rx="2.5"/><path d="M3 9.5h18M7 15h4"/>',
    "phone": '<path d="M5 4h3l1.5 4-2 1.5a11 11 0 0 0 7 7l1.5-2 4 1.5v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m4 7 8 6 8-6"/>',
    "check": '<path d="m6 12.5 4 4 8-9"/>',
    "shield": '<path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6z"/><path d="m9 12 2 2 4-4"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
    "retry": '<path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v4.5h4.5"/>',
    "back": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
}


def ico(name, cls="pay-ico"):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{PAY_ICONS[name]}</svg>'


def footer(root, cta=True):
    # data-nosnippet: Google was showing the footer as the page description. It only works on div, span and section.
    band = ""
    if cta:
        band = f"""<section class="cta-band" aria-labelledby="cta-h">
  <div class="wrap cta-row">
    <h2 id="cta-h">Have something you want built?</h2>
    <p>Tell me what it should do. I reply with questions, a rough plan and a price range.</p>
    <a class="btn btn-light" href="{root}contact/">Send me a brief</a>
  </div>
</section>
"""
    return f"""</main>
{band}<footer class="foot">
  <div class="wrap foot-grid" data-nosnippet>
    <div class="foot-brand">
      {logo("Fidelis Gekonge's logo")}
      <p>Fidelis Gekonge, founder of Vumakua.<br>Based in Vihiga, Kenya. Working with clients in any country.</p>
      <p>Asked for a website on TikTok? <a href="{root}tiktok-requests/#claim">Claim it and have it redesigned</a>.</p>
    </div>
    <ul class="foot-links" aria-label="Elsewhere">
      {"".join(f'<li><a href="mailto:{m}">{m}</a></li>' for m in c.VUMAKUA_EMAILS)}
      <li><a href="https://wa.me/{c.WHATSAPP}">WhatsApp {c.PHONE}</a></li>
      <li><a href="{c.LINKEDIN}">LinkedIn</a></li>
      <li><a href="{c.X}">X</a></li>
      <li><a href="{c.GITHUB}">GitHub</a></li>
    </ul>
    <div class="foot-coffee">
      <p>Like a free app? You can buy me a coffee by M-Pesa or card.</p>
      <button class="btn btn-ghost" type="button" data-open="coffee">Buy me a coffee</button>
    </div>
  </div>
  <p class="wrap foot-copy">© {YEAR} Fidelis Gekonge</p>
</footer>
<div class="wa-float" data-nosnippet>
  <div class="wa-panel" id="wa-panel" role="dialog" aria-labelledby="wa-h" hidden>
    <div class="wa-panel-head">
      {logo()}
      <div><p class="wa-h" id="wa-h">Fidelis Gekonge</p><p class="wa-sub">Usually replies within a day</p></div>
    </div>
    <p class="wa-bubble">Hello! Tell me what you want built, or just ask a question.</p>
    <a class="wa-start" href="https://wa.me/{c.WHATSAPP}?text={quote("Hello Fidelis, I found you through your portfolio.")}">{WA_ICON}Chat on WhatsApp</a>
    <p class="wa-other"><a href="tel:+{c.WHATSAPP}">Call {c.PHONE}</a> or <a href="mailto:{c.EMAIL}">email me</a></p>
  </div>
  <button class="wa-fab" type="button" aria-expanded="false" aria-controls="wa-panel" aria-label="Contact me on WhatsApp">{WA_ICON}</button>
</div>
<button class="coffee-fab" type="button" data-open="coffee" aria-label="Buy me a coffee">
  <svg class="coffee-cup" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
    <path class="steam s1" d="M17 17c-2.5-3 2.5-5 0-9"/><path class="steam s2" d="M23 17c-2.5-3 2.5-5 0-9"/><path class="steam s3" d="M29 17c-2.5-3 2.5-5 0-9"/>
    <path class="cup" d="M10 21h26v8a11 11 0 0 1-11 11h-4A11 11 0 0 1 10 29z"/>
    <path class="cup-handle" d="M36 24h2.5a5 5 0 0 1 0 10H35"/>
    <path class="cup-saucer" d="M7 43.5h32"/>
  </svg>
  <span class="coffee-fab-label" aria-hidden="true">Buy me a coffee</span>
</button>
<dialog id="coffee" class="pay" aria-labelledby="coffee-h" data-anon-email="{c.EMAIL.replace("@", "+coffee@")}">
  <form method="dialog" novalidate>
    <div class="pay-head">
      {fold("pay-mark")}
      <div class="pay-title"><h2 id="coffee-h">Buy me a coffee</h2><p>Thank you for keeping the free apps free.</p></div>
    </div>
    <div class="pay-scroll">
      <div class="pay-body">
        <fieldset class="pay-amounts">
          <legend>{ico("cup")}Pick a coffee</legend>
          <div class="pay-tiles">{"".join(f'<label class="pay-tile"><input type="radio" name="pay-amount" value="{a}" data-drink="{name}"{" checked" if a == 250 else ""}><span>{ico("check", "pay-tick")}{cup(kind)}<b>{name}</b><small>KES {a:,}</small></span></label>' for a, name, kind in DRINKS)}</div>
          <div class="pay-own">
            <label for="coffee-custom">{ico("pour")}Or pour your own amount</label>
            <div class="pay-kes">{OWN_CUP}<span aria-hidden="true">KES</span><input id="coffee-custom" type="number" inputmode="numeric" min="10" max="150000" step="1" placeholder="300" aria-describedby="amount-hint"></div>
            <p class="pay-amount-hint" id="amount-hint">Any amount from KES 10 to KES 150,000.</p>
          </div>
        </fieldset>
        <fieldset class="pay-methods">
          <legend>{ico("wallet")}Pay with</legend>
          <div class="pay-switch">
            <label><input type="radio" name="pay-method" value="mpesa" checked><span>{ico("mobile")}M-Pesa{ico("check", "pay-tick")}</span></label>
            <label><input type="radio" name="pay-method" value="card"><span>{ico("card")}Card{ico("check", "pay-tick")}</span></label>
          </div>
        </fieldset>
        <div class="pay-panel" data-panel="mpesa">
          <label for="coffee-phone">{ico("phone")}M-Pesa phone number</label>
          <input id="coffee-phone" type="tel" inputmode="tel" autocomplete="tel" placeholder="0712 345 678" aria-describedby="phone-hint">
          <p class="pay-hint" id="phone-hint">The PIN prompt comes to this phone.</p>
        </div>
        <div class="pay-panel" data-panel="card" hidden>
          <p class="pay-hint">You type your card on Paystack's secure page, then come straight back here.</p>
        </div>
        <div class="pay-receipt">
          <div class="pay-email">
            <label for="coffee-email">{ico("mail")}Email for your receipt</label>
            <input id="coffee-email" type="email" autocomplete="email" placeholder="you@example.com" required>
          </div>
          <label class="pay-anon"><input id="coffee-anon" type="checkbox"><span>Give anonymously, with no email or receipt</span></label>
        </div>
        <p class="coffee-error" role="alert" hidden></p>
      </div>
      <div class="pay-wait" hidden>
        {PHONE}
        <h3>Check your phone</h3>
        <p class="pay-wait-text" aria-live="polite">Enter your M-Pesa PIN on the prompt to finish paying.</p>
        <div class="pay-clock"><span class="pay-clock-bar"></span></div>
        <p class="pay-clock-text"><span data-countdown>2:00</span> left to enter your PIN</p>
      </div>
      <div class="pay-done" hidden>
        <div class="done-cup" aria-hidden="true">
          <svg class="done-steam" viewBox="0 0 120 60" focusable="false"><path class="steam s1" d="M38 56c-8-10 8-16 0-28s8-18 0-26"/><path class="steam s2" d="M60 56c-8-10 8-16 0-28s8-18 0-26"/><path class="steam s3" d="M82 56c-8-10 8-16 0-28s8-18 0-26"/></svg>
          <div class="done-mug">{fold("done-mark")}</div>
        </div>
        <h3>Thank you</h3>
        <p class="pay-done-text" aria-live="polite">Payment confirmed. Printing your receipt.</p>
      </div>
      <div class="pay-fail" hidden>
        <svg class="fail-cup" viewBox="0 0 160 90" aria-hidden="true" focusable="false">
          <path class="fail-spill" d="M80 58c8 3 12 9 24 11 14 2 34 0 42 5 6 4-4 8-18 8H70c-8 0-10-4-4-6 6-2 8-6 14-18z"/>
          <circle class="fail-spill" cx="138" cy="64" r="2.6"/><circle class="fail-spill" cx="148" cy="70" r="1.7"/>
          <path class="fail-line" d="M84 24 40 36a11 11 0 0 0 0 22l44 12"/>
          <ellipse class="fail-line" cx="84" cy="47" rx="6.5" ry="23"/>
          <path class="fail-line" d="M50 33.5c-2-9 12-13 16-5.5"/>
          <path class="fail-line" d="M22 82h40"/>
        </svg>
        <h3 data-fail-title>Payment not completed</h3>
        <p class="pay-fail-text" aria-live="assertive">M-Pesa didn't complete the payment.</p>
        <p class="pay-fail-actions">
          <button class="btn pay-go" type="button" data-retry>{ico("retry")}Try again</button>
          <button class="btn btn-ghost" type="button" data-restart>{ico("back")}Start over</button>
        </p>
      </div>
    </div>
    <div class="pay-foot">
      <div class="dialog-actions">
        <button class="btn btn-ghost" type="button" value="cancel" data-close>{ico("close")}Cancel</button>
        <button class="btn pay-go" id="coffee-pay" type="submit" value="pay">{ico("shield")}<span data-pay-label>Pay KES 250</span>{ico("arrow")}</button>
      </div>
      <p class="pay-secure">{ico("lock")}Payments are processed by <b>Paystack</b></p>
    </div>
  </form>
</dialog>
</body>
</html>
"""


ESPENENZA = "https://espenenza.com"
SPAWN = "https://spawndeveloper.espenenza.com"


def routes(brief_href):
    """Three ways to work together: hire me, book the studio, or book the developers."""
    items = [
        ("Hire me", "For a role on your team, or a project I design and build myself. Send a short brief by email or WhatsApp.",
         brief_href, "Send me a brief", "btn"),
        ("Book a project with Espenenza", "A software studio for websites, business systems and mobile apps. Start a project on their site.",
         ESPENENZA, "Book on espenenza.com", "btn btn-ghost"),
        ("Meet my developers", "Spawn Developers, the developers I work with, build software products, websites and automation for startups and growing companies.",
         SPAWN, "Meet Spawn Developers", "btn btn-ghost"),
    ]
    return '<ul class="routes">' + "".join(
        f'<li class="route reveal" style="--d:{i}"><h3>{e(t)}</h3><p>{e(d)}</p><a class="{cls}" href="{href}">{e(label)}</a></li>'
        for i, (t, d, href, label, cls) in enumerate(items)) + "</ul>"


def person(root_url=c.SITE):
    return {
        "@type": "Person", "@id": c.SITE + "#me", "name": "Fidelis Gekonge", "alternateName": ["Prof Gekonge1", "Prof. Gekonge", "Prof Gekonge"],
        "url": c.SITE, "image": c.SITE + "assets/img/logo.png", "email": "mailto:" + c.EMAIL,
        "jobTitle": "Founder and full-stack developer",
        "address": {"@type": "PostalAddress", "addressLocality": "Vihiga", "addressCountry": "KE"},
        "sameAs": [c.GITHUB, c.LINKEDIN, c.X],
        "worksFor": [{"@type": "Organization", "name": "Vumakua", "url": "https://vumakua.com"}],
        "knowsAbout": ["Django", "PostgreSQL", "Kotlin", "Jetpack Compose", "C++", "Qt", "TypeScript", "M-Pesa Daraja", "MikroTik"],
    }


def crumbs(*items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": c.SITE + p} for i, (n, p) in enumerate(items)]}


def webpage(path, name):
    return {"@type": "WebPage", "@id": c.SITE + path, "url": c.SITE + path, "name": name,
            "isPartOf": {"@id": c.SITE + "#site"}, "about": {"@id": c.SITE + "#me"}}


# ---------------------------------------------------------------- pages

FEATURED = ["carpet-car-wash-system", "vumakua-isp", "dr-drive", "shopkit", "witness-homes", "school-erp"]
HERO_SLIDES = ["vumakua-isp", "carpet-car-wash-system", "dr-drive", "shopkit", "witness-homes", "vumakua-assessments", "vumakua-labs"]


def case_by(slug):
    return next(x for x in c.CASES if x["slug"] == slug)


def page_home():
    root = ""
    live = [x for x in c.CASES if x["status"] == "live"]
    def ticker(hidden=False):
        tab = ' tabindex="-1"' if hidden else ""
        items = "".join(
            f'<li><a href="{x["url"]}"{tab}><span class="dot" aria-hidden="true"></span><b>{e(x["name"])}</b> {e(domain(x["url"]))}</a></li>'
            for x in live)
        return f'<ul class="ticker"{" aria-hidden=\"true\"" if hidden else ""}>{items}</ul>'
    slides, dots = [], []
    for n, slug in enumerate(HERO_SLIDES):
        x = case_by(slug)
        src, alt = x["shot"]
        w, h = size(src)
        # Only the first slide loads with the page. The hidden ones carry data-src and site.js
        # swaps it in once the page has loaded (or as soon as a slide is shown), so they never
        # compete with the first paint. loading="lazy" would not help: stacked slides are all in view.
        if n == 0:
            img_src = f'src="assets/img/{src}"{srcset(src, root, "100vw")} fetchpriority="high"'
        else:
            img_src = f'data-src="assets/img/{src}"{srcset(src, root, "100vw", "data-srcset")}'
        active = " is-active" if n == 0 else ""
        slides.append(f'<img class="hero-slide{active}" {img_src} width="{w}" height="{h}" alt="{e(alt)}"'
                      f' data-name="{e(x["name"])}" data-href="work/{slug}/" decoding="async">')
        dots.append(f'<button type="button" data-slide="{n}" aria-label="Show {e(x["name"])}"'
                    f'{" aria-current=\"true\"" if n == 0 else ""}></button>')
    first = case_by(HERO_SLIDES[0])
    slabs = []
    for i, slug in enumerate(FEATURED):
        x = case_by(slug)
        slabs.append(f"""<article class="slab reveal{' slab-flip' if i % 2 else ''}">
  <a class="slab-visual" href="work/{slug}/" tabindex="-1" aria-hidden="true">{visual(x, root)}</a>
  <div class="slab-text">
    {status(x['status'])}
    <h3><a href="work/{slug}/">{e(x['name'])}</a></h3>
    <p>{e(x['line'])}</p>
    <p class="stack">{e(', '.join(x['stack'][:4]))}</p>
    <a class="more" href="work/{slug}/">Read the case study<span class="visually-hidden">: {e(x['name'])}</span></a>
  </div>
</article>""")
    apps = []
    for a in c.APPS:
        icon = (f'<img class="app-icon" src="assets/img/{a["icon"]}" width="96" height="96" alt="{e(a["name"])} icon" loading="lazy">'
                if a["icon"] else (HOMEGYM_ICON if a["slug"] == "home-gym" else CRAFT_ICON))
        apps.append(f'<li class="reveal" style="--d:{len(apps)}"><a href="apps/#app-{a["slug"]}">{icon}<b>{e(a["name"])}</b><span>{e(" and ".join(p for _, p in a["downloads"]) or "Source code")}</span></a></li>')
    services = "".join(f'<li class="reveal" style="--d:{i}"><h3>{e(t)}</h3><p>{e(d)}</p></li>' for i, (t, d) in enumerate(c.SERVICES))
    desc = ("Fidelis Gekonge (Prof Gekonge1), founder of Vumakua. Full-stack developer building web platforms, "
            "payments, Android and Windows apps for clients anywhere.")
    jsonld = [person(), {"@type": "WebSite", "@id": c.SITE + "#site", "url": c.SITE, "name": "Fidelis Gekonge",
                         "publisher": {"@id": c.SITE + "#me"}}]
    out = head(title="Fidelis Gekonge (Prof Gekonge1) · Full-Stack Developer",
               desc=desc, path="", root=root, jsonld=jsonld)
    out += header(root)
    out += f"""<section class="hero" aria-labelledby="hero-h" data-carousel>
  <div class="hero-stage">{"".join(slides)}
    <div class="hero-mark" aria-hidden="true">{fold()}</div>
  </div>
  <div class="hero-shade" aria-hidden="true"></div>
  <div class="wrap hero-grid">
    <div class="hero-text">
      <p class="hello rise" style="--d:1">Fidelis Gekonge, known online as Prof Gekonge1</p>
      <h1 id="hero-h" class="lines"><span><span style="--d:2">I build the software</span></span> <span><span style="--d:3">businesses run on.</span></span></h1>
      <p class="lede rise" style="--d:5">I lead Vumakua. From Vihiga, Kenya, I design, build and run web platforms, payment systems, Android apps and Windows apps for clients in any country, from the first sketch to the server they live on.</p>
      <div class="hero-actions rise" style="--d:6">
        <a class="btn" href="work/">See my work</a>
        <a class="btn btn-ghost" href="contact/">Start a project</a>
      </div>
      <p class="open rise" style="--d:7">Open to freelance projects and full-time roles, remote or on site.</p>
    </div>
  </div>
  <div class="wrap hero-controls">
    <a class="slide-link" data-slide-link href="work/{first['slug']}/"><span>On screen:</span> <b>{e(first['name'])}</b></a>
    <div class="slide-dots">{"".join(dots)}</div>
    <button class="slide-toggle" type="button" data-carousel-toggle aria-pressed="false">Pause slideshow</button>
  </div>
</section>
<section class="ribbon" aria-labelledby="live-h">
  <div class="wrap">
    <h2 id="live-h">Live right now</h2>
  </div>
  <div class="marquee"><div class="marquee-track">{ticker()}{ticker(hidden=True)}</div></div>
</section>
<section class="section" aria-labelledby="work-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="work-h">Selected work</h2>
      <p>Products I run, and systems I built for clients. <a href="work/">All {len(c.CASES) + len(c.APPS) + len(c.MORE)} projects</a></p>
    </div>
    {"".join(slabs)}
  </div>
</section>
<section class="section section-soft" aria-labelledby="apps-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="apps-h">Free apps</h2>
      <p>Small tools I made because I needed them. <a href="apps/">Download them</a></p>
    </div>
    <ul class="app-shelf">{"".join(apps)}</ul>
  </div>
</section>
<section class="section" aria-labelledby="hire-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="hire-h">Three ways to work with me</h2>
      <p>Pick the one that fits the job, wherever you are.</p>
    </div>
    {routes("contact/")}
  </div>
</section>
<section class="section" aria-labelledby="services-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="services-h">What I can build for you</h2>
      <p>One person from design to deployment, and a team of developers when the job is bigger.</p>
    </div>
    <ul class="services">{services}</ul>
  </div>
</section>
"""
    out += footer(root)
    return "index.html", out


def case_row(x, root, base=""):
    """One project in a list, linking to its case page. base is the way from the page to work/."""
    return f"""<li class="row reveal" data-groups="{' '.join(x['groups'])}">
  <a href="{base}{x['slug']}/">
    <span class="row-thumb">{visual(x, root, frame=False)}</span>
    <span class="row-body"><b>{e(x['name'])}</b><span>{e(x['line'])}</span></span>
    <span class="row-meta">{status(x['status'])}<span class="year">{x['year']}</span></span>
  </a>
</li>"""


def item_list(cases):
    return {"@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "url": f"{c.SITE}work/{x['slug']}/", "name": x["name"]}
        for i, x in enumerate(cases)]}


def page_work():
    root = "../"
    rows = [case_row(x, root) for x in c.CASES]
    for a in c.APPS:
        icon = (f'<img src="{root}assets/img/{a["icon"]}" width="96" height="96" alt="" loading="lazy">'
                if a["icon"] else (HOMEGYM_ICON if a["slug"] == "home-gym" else CRAFT_ICON).replace('role="img"', 'aria-hidden="true"'))
        rows.append(f"""<li class="row row-app reveal" data-groups="app">
  <a href="{root}apps/#app-{a['slug']}">
    <span class="row-thumb row-icon">{icon}</span>
    <span class="row-body"><b>{e(a['name'])}</b><span>{e(a['line'].split('. ')[0].rstrip('.'))}.</span></span>
    <span class="row-meta">{status(a['status'])}<span class="year">2026</span></span>
  </a>
</li>""")
    chips = '<button type="button" data-filter="all" aria-pressed="true">Everything</button>' + "".join(
        f'<button type="button" data-filter="{g}" aria-pressed="false">{e(label)}</button>' for g, label in c.GROUPS)
    more = "".join(f'<li><b>{e(n)}</b><span>{e(d)}</span><span class="stack">{e(s)}</span></li>' for n, d, s, _y in c.MORE)
    sheet_apps = "".join(
        f'<li class="reveal" style="--d:{i}"><time datetime="{a["year"]}">{a["year"]}</time>'
        f'<span class="kind">{e(a["kind"])}</span><h3>{e(a["name"])}</h3><p>{e(a["line"])}</p>'
        f'<span class="stack">{e(a["stack"])}</span></li>'
        for i, a in enumerate(c.APPSHEET))
    desc = ("Projects by Fidelis Gekonge: ISP billing, online exams, point of sale, a school ERP, real-estate and delivery "
            "apps, plus free Windows and Android apps.")
    jsonld = [webpage("work/", "Work"), crumbs(("Home", ""), ("Work", "work/")), item_list(c.CASES)]
    out = head(title="Work: platforms, client systems and apps | Fidelis Gekonge", desc=desc,
               path="work/", root=root, jsonld=jsonld)
    out += header(root, "Work")
    out += f"""<section class="page-head">
  <div class="wrap">
    <h1>Work</h1>
    <p class="lede">Products I run, systems I built for clients, and apps anyone can download. Pick one to see the problem, what I built and how.</p>
  </div>
</section>
<section class="section section-tight" aria-label="Projects">
  <div class="wrap">
    <div class="chips" role="group" aria-label="Show">{chips}</div>
    <p class="filter-count" aria-live="polite"></p>
    <ul class="rows">{"".join(rows)}</ul>
  </div>
</section>
<section class="section" id="appsheet" aria-labelledby="appsheet-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="appsheet-h">Built on AppSheet</h2>
      <p>Before I wrote my own platforms, I built business apps on Google AppSheet with Google Sheets as the database. They are private to the teams that use them.</p>
    </div>
    <ol class="sheet-apps">{sheet_apps}</ol>
  </div>
</section>
<section class="section section-soft" aria-labelledby="more-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="more-h">More I have built</h2>
      <p>Smaller products, tools and experiments. Most are private; ask me about any of them.</p>
    </div>
    <ul class="index">{more}</ul>
  </div>
</section>
"""
    out += footer(root)
    return "work/index.html", out


def page_tiktok():
    """Systems people asked for on TikTok. Projects appear here when "tiktok" is in their groups."""
    root = "../"
    cases = [x for x in c.CASES if "tiktok" in x["groups"]]
    mails = " or ".join(f'<a href="mailto:{m}?subject={quote("I want to claim a website")}">{m}</a>' for m in c.VUMAKUA_EMAILS)
    desc = ("Saw me on TikTok? Request a website, booking system or app from Fidelis Gekonge, and see the systems "
            "already built from TikTok requests.")
    path = "tiktok-requests/"
    out = head(title="TikTok requests: ask for a website or system | Fidelis Gekonge", desc=desc, path=path, root=root,
               jsonld=[webpage(path, "TikTok requests"), crumbs(("Home", ""), ("TikTok requests", path)), item_list(cases)])
    out += header(root, "TikTok")
    out += f"""<section class="page-head">
  <div class="wrap">
    <h1>TikTok requests</h1>
    <p class="lede">Need a website, a booking system or an app? People ask for them on TikTok, and I build them. Send me yours, or see what came from earlier requests.</p>
    <p class="hero-actions"><a class="btn" href="{root}contact/#brief">Request a system</a><a class="btn btn-ghost" href="#built">See what I built</a></p>
  </div>
</section>
<section class="section section-tight" id="built" aria-labelledby="built-h">
  <div class="wrap">
    <div class="section-head reveal">
      <h2 id="built-h">Built from TikTok requests</h2>
      <p>Pick one to see the problem, what I built and how.</p>
    </div>
    <ul class="rows">{"".join(case_row(x, root, root + "work/") for x in cases)}</ul>
  </div>
</section>
<section class="section section-soft" id="claim" aria-labelledby="claim-h">
  <div class="wrap"><div class="prose">
    <h2 id="claim-h">Is one of these for you? Claim it</h2>
    <p>You can claim these websites and have them redesigned for your business. When you visit one that is live, tick "I'd like to own this website" and leave your name and email.</p>
    <p>You can also write to {mails}.</p>
  </div></div>
</section>
"""
    out += footer(root)
    return "tiktok-requests/index.html", out


def page_case(i):
    x = c.CASES[i]
    prev_c, next_c = c.CASES[i - 1], c.CASES[(i + 1) % len(c.CASES)]
    root = "../../"
    facts = [("Status", status(x["status"])), ("Year", str(x["year"])), ("Role", e(x["role"])),
             ("Built with", "<ul>" + "".join(f"<li>{e(t)}</li>" for t in x["stack"]) + "</ul>")]
    if x["url"]:
        facts.append(("Visit", f'<a class="case-link" href="{x["url"]}">{e(domain(x["url"]))}</a>'))
    elif x.get("confidential"):
        facts.append(("Screens", "Confidential. The client's name and data stay private."))
    facts_html = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts)
    built = "".join(f"<li>{e(b)}</li>" for b in x["built"])
    extra = ""
    if x.get("shot2"):
        src, alt = x["shot2"]
        extra = (f'<figure class="case-second"><div class="frame"><div class="frame-bar" aria-hidden="true"><i></i><i></i><i></i>'
                 f'<span>{e(domain(x["url"])) if x["url"] else "not public yet"}</span></div><img src="{root}assets/img/{src}" width="{size(src)[0]}" height="{size(src)[1]}" alt="{e(alt)}" '
                 f'loading="lazy" decoding="async"></div></figure>')
    note = f'<figcaption>{e(x["shot_note"])}</figcaption>' if x.get("shot_note") else ""
    if x.get("confidential"):
        note = "<figcaption>Confidential client work. I describe the scope, not the screens.</figcaption>"
    path = f"work/{x['slug']}/"
    jsonld = [webpage(path, x["name"]), crumbs(("Home", ""), ("Work", "work/"), (x["name"], path)),
              {"@type": "CreativeWork", "name": x["name"], "description": x["desc"], "dateCreated": str(x["year"]),
               "creator": {"@id": c.SITE + "#me"}, **({"url": x["url"]} if x["url"] else {})}]
    out = head(title=x["title"], desc=x["desc"], path=path, root=root, jsonld=jsonld)
    out += header(root, None)
    out += f"""<article class="case">
  <header class="page-head case-head">
    <div class="wrap">
      <p class="crumb"><a href="../">Work</a></p>
      <h1>{e(x['name'])}</h1>
      <p class="lede">{e(x['line'])}</p>
    </div>
  </header>
  <div class="wrap case-grid">
    <figure class="case-visual">{live_window(x, visual(x, root, eager=True))}{note}</figure>
    <dl class="facts">{facts_html}</dl>
    <div class="case-body">
      <h2>The problem</h2>
      <p>{e(x['problem'])}</p>
      <h2>What I built</h2>
      <ul class="built">{built}</ul>
    </div>
    {extra}
  </div>
  <nav class="wrap pager" aria-label="More case studies">
    <a rel="prev" href="../{prev_c['slug']}/"><span>Previous</span>{e(prev_c['name'])}</a>
    <a rel="next" href="../{next_c['slug']}/"><span>Next</span>{e(next_c['name'])}</a>
  </nav>
</article>
"""
    out += footer(root)
    return f"work/{x['slug']}/index.html", out


def page_apps():
    root = "../"
    blocks, ld = [], []
    for a in c.APPS:
        icon = (f'<img class="app-icon" src="{root}assets/img/{a["icon"]}" width="96" height="96" alt="{e(a["name"])} icon">'
                if a["icon"] else (HOMEGYM_ICON if a["slug"] == "home-gym" else CRAFT_ICON))
        buttons = "".join(dl_button(k, p) for k, p in a["downloads"])
        if a["source"]:
            buttons += f'<a class="btn btn-ghost" href="{a["source"]}">Source on GitHub</a>'
        steps = ("<ol class=\"steps\">" + "".join(f"<li>{e(s)}</li>" for s in a["steps"]) + "</ol>") if a["steps"] else ""
        shots = "".join(
            f'<img src="{root}assets/img/{s}" width="{w}" height="{h}" alt="{e(alt)}" loading="lazy" decoding="async">'
            for s, w, h, alt in a["shots"])
        note = f'<p class="note">{e(a["note"])}</p>' if a["note"] else ""
        blocks.append(f"""<article class="app reveal" id="app-{a['slug']}" aria-labelledby="h-{a['slug']}">
  <div class="app-head">{icon}<div><h2 id="h-{a['slug']}">{e(a['name'])}</h2>{status(a['status'])}</div></div>
  <div class="app-main">
    <p>{e(a['line'])}</p>
    <p class="stack">{e(', '.join(a['stack']))}</p>
    <div class="dl-row">{buttons}</div>
    {note}
    {steps}
  </div>
  {f'<div class="app-shots">{shots}</div>' if shots else ''}
</article>""")
        os_name = ", ".join(p for _, p in a["downloads"]) or "Windows"
        ld.append({"@type": "SoftwareApplication", "name": a["name"], "operatingSystem": os_name,
                   "applicationCategory": "UtilitiesApplication" if a["slug"] != "home-gym" else "HealthApplication",
                   "description": a["line"], "author": {"@id": c.SITE + "#me"},
                   "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KES"},
                   "url": f"{c.SITE}apps/#app-{a['slug']}"})
    desc = ("Download free apps by Fidelis Gekonge: GekongeBT file sharing, the MyDM download manager, Home Gym "
            "workouts and Craft Worship for churches.")
    out = head(title="Free apps for Windows and Android | Fidelis Gekonge", desc=desc, path="apps/", root=root,
               jsonld=[webpage("apps/", "Apps"), crumbs(("Home", ""), ("Apps", "apps/"))] + ld)
    out += header(root, "Apps")
    out += f"""<section class="page-head">
  <div class="wrap">
    <h1>Apps</h1>
    <p class="lede">Free to install. Windows apps come as an installer and Android apps as an APK. Buttons marked "coming soon" go live as each build is uploaded.</p>
  </div>
</section>
<section class="section section-tight">
  <div class="wrap apps">{"".join(blocks)}</div>
</section>
"""
    out += footer(root)
    return "apps/index.html", out


def page_about():
    root = "../"
    steps = "".join(f'<li class="reveal"><span class="when">{e(w)}</span><h3>{e(t)}</h3><p>{e(d)}</p></li>' for w, t, d in c.TIMELINE)
    desc = ("About Fidelis Gekonge, known online as Prof Gekonge1: founder of Vumakua, based in Vihiga, Kenya, and how "
            "his products and client work grew from 2023.")
    out = head(title="About Fidelis Gekonge, founder of Vumakua", desc=desc, path="about/", root=root,
               jsonld=[{"@type": "ProfilePage", "@id": c.SITE + "about/", "url": c.SITE + "about/",
                        "mainEntity": person()}, crumbs(("Home", ""), ("About", "about/"))])
    out += header(root, "About")
    out += f"""<div class="about-flow">
  <div class="about-float">{fold("about-mark fold-loop", "My logo: a green ribbon and a black ribbon crossing into an S")}</div>
<section class="page-head">
  <div class="wrap about-head">
    <div>
      <h1>About me</h1>
      <p class="lede">I'm Fidelis Gekonge, known online as Prof Gekonge1. I build software for businesses and organisations, and I am growing Vumakua into a company that does the same at a bigger scale.</p>
    </div>
  </div>
</section>
<section class="section section-tight">
  <div class="wrap"><div class="prose">
    <p><a href="https://vumakua.com">Vumakua</a> is where I build my own products: online assessments, ISP billing, physics labs, a driving test simulator and private AI. I am growing it into a solutions company that builds and runs software for organisations in Kenya and other countries.</p>
    <p>I work across the whole stack. Most of my systems run on Django and PostgreSQL in Docker behind Nginx, take payments through M-Pesa and Paystack, and come with Android apps in Kotlin or Windows apps in C++ and Qt. I deploy and look after what I build.</p>
    <p>I am open to freelance projects, partnerships and full-time roles where I can own a product from the first sketch to the server.</p>
  </div></div>
</section>
<section class="section section-soft" aria-labelledby="time-h">
  <div class="wrap">
    <div class="section-head section-head-left reveal"><h2 id="time-h">How it grew</h2><p>Dated from when each project started.</p></div>
    <ol class="timeline">{steps}</ol>
  </div>
</section>
</div><!-- /about-flow -->
"""
    out += footer(root)
    return "about/index.html", out


# Contact icons. Email and phone are drawn with strokes; LinkedIn, X and GitHub are their own marks.
ICONS = {
    "email": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/></svg>',
    "phone": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
    "linkedin": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor"><path d="M20.45 20.45h-3.55v-5.57c0-1.33-.03-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"/></svg>',
    "x": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor"><path d="M18.9 1.15h3.68l-8.04 9.19L24 22.85h-7.41l-5.8-7.58-6.64 7.58H.47l8.6-9.83L0 1.15h7.59l5.24 6.93zm-1.29 19.49h2.04L6.49 3.24H4.3z"/></svg>',
    "github": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor"><path d="M12 .3a12 12 0 0 0-3.8 23.38c.6.12.83-.26.83-.57l-.02-2.04c-3.34.72-4.04-1.61-4.04-1.61-.55-1.39-1.33-1.76-1.33-1.76-1.09-.74.08-.73.08-.73 1.2.09 1.84 1.24 1.84 1.24 1.07 1.83 2.81 1.3 3.5 1 .1-.78.42-1.31.76-1.61-2.67-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22-.14-.3-.54-1.52.1-3.18 0 0 1-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.28-1.55 3.29-1.23 3.29-1.23.64 1.66.24 2.88.12 3.18.77.84 1.23 1.91 1.23 3.22 0 4.61-2.8 5.62-5.48 5.92.43.37.82 1.1.82 2.22l-.01 3.29c0 .32.21.69.82.57A12 12 0 0 0 12 .3"/></svg>',
}

NEEDS = ["Website", "Web platform or SaaS", "Android app", "Windows app", "M-Pesa or Paystack payments",
         "ISP hotspot billing", "Something else"]
WHEN = ["As soon as possible", "Within a month", "In one to three months", "Just exploring"]
BUDGET = ["Not sure yet", "Under KES 50,000", "KES 50,000 to 150,000", "KES 150,000 to 500,000", "Above KES 500,000"]


def page_contact():
    root = "../"
    needs = "".join(f'<label class="tick"><input type="checkbox" name="need" value="{e(n)}"><span>{e(n)}</span></label>' for n in NEEDS)
    when = "".join(f"<option>{e(w)}</option>" for w in WHEN)
    budget = "".join(f"<option>{e(b)}</option>" for b in BUDGET)
    direct = [
        ("email", "Email", c.EMAIL, f"mailto:{c.EMAIL}"),
        ("phone", "Phone", c.PHONE, f"tel:+{c.WHATSAPP}"),
        ("linkedin", "LinkedIn", "Fidelis Gekonge", c.LINKEDIN),
        ("x", "X", "@profgekonge1", c.X),
        ("github", "GitHub", "profgekonge", c.GITHUB),
    ]
    cards = "".join(
        f'<li class="contact-card" data-icon="{k}"><a href="{href}"><span class="contact-icon">{ICONS[k]}</span>'
        f'<span class="contact-text"><span class="contact-label">{e(label)}</span><b>{e(handle)}</b></span></a>'
        + (f'<button class="copy-btn" type="button" data-copy="{c.EMAIL}">Copy email</button>' if k == "email" else "")
        + (f'<a class="wa-link" href="https://wa.me/{c.WHATSAPP}">WhatsApp</a>' if k == "phone" else "")
        + "</li>"
        for k, label, handle, href in direct)
    desc = ("Hire Fidelis Gekonge or start a project: build a short brief and send it by email or WhatsApp. "
            "Websites, web platforms, payments and apps.")
    out = head(title="Hire Fidelis Gekonge or start a project", desc=desc, path="contact/", root=root,
               jsonld=[{"@type": "ContactPage", "@id": c.SITE + "contact/", "url": c.SITE + "contact/",
                        "about": {"@id": c.SITE + "#me"}}, crumbs(("Home", ""), ("Contact", "contact/"))])
    out += header(root, "Contact")
    out += f"""<section class="page-head">
  <div class="wrap">
    <h1>Start a project</h1>
    <p class="lede">Hire me directly, book a project with Espenenza, or meet my developers. For a brief to me, answer a few questions below and send them by email or WhatsApp. Hiring for a role? Email me and I will send my CV.</p>
  </div>
</section>
<section class="section section-tight" aria-label="Ways to work with me">
  <div class="wrap">{routes("#brief")}</div>
</section>
<section class="section section-tight section-soft contact-band">
  <div class="wrap contact-grid">
    <form id="brief" class="brief" novalidate aria-labelledby="brief-h">
      <h2 id="brief-h">Send me a brief</h2>
      <p class="brief-intro">Three short steps. Your answers turn into a message you can send by email or WhatsApp.</p>
      <ol class="brief-progress" aria-label="Steps">
        <li data-for="1" aria-current="step"><span>1</span>What you need</li>
        <li data-for="2"><span>2</span>Timing, budget and details</li>
        <li data-for="3"><span>3</span>Check and send</li>
      </ol>
      <fieldset class="step" data-step="1">
        <legend tabindex="-1"><span class="step-n" aria-hidden="true">1</span>What do you need?</legend>
        <p class="step-hint">Pick as many as apply.</p>
        <div class="ticks">{needs}</div>
        <div class="step-nav"><button class="btn" type="button" data-next>Next: timing and budget</button></div>
      </fieldset>
      <fieldset class="step" data-step="2">
        <legend tabindex="-1"><span class="step-n" aria-hidden="true">2</span>When, roughly how much, and tell me about it</legend>
        <div class="two">
          <div><label for="b-when">When do you need it?</label><select id="b-when" name="when">{when}</select></div>
          <div><label for="b-budget">Budget</label><select id="b-budget" name="budget">{budget}</select></div>
        </div>
        <label for="b-about">Tell me about it: what should it do, and who is it for?</label>
        <textarea id="b-about" name="about" rows="5" placeholder="For example: a booking site for my salon, with M-Pesa deposits."></textarea>
        <label for="b-name">Your name</label>
        <input id="b-name" name="name" autocomplete="name">
        <div class="step-nav"><button class="btn btn-ghost" type="button" data-back>Back</button><button class="btn" type="button" data-next>Next: check your brief</button></div>
      </fieldset>
      <fieldset class="step" data-step="3">
        <legend tabindex="-1"><span class="step-n" aria-hidden="true">3</span>Check it and send</legend>
        <div class="brief-preview" aria-live="polite"><pre id="brief-text"></pre></div>
        <div class="brief-send">
          <a class="btn" data-send="email" href="mailto:{c.EMAIL}">Send by email</a>
          <a class="btn btn-ghost" data-send="whatsapp" href="https://wa.me/{c.WHATSAPP}">Send on WhatsApp</a>
        </div>
        <div class="step-nav"><button class="btn btn-ghost" type="button" data-back>Back</button></div>
      </fieldset>
    </form>
    <aside class="direct" aria-labelledby="direct-h">
      <h2 id="direct-h">Or reach me directly</h2>
      <p>I usually reply within a day.</p>
      <ul class="contact-cards">{cards}</ul>
      <p class="based">Based in Vihiga, Kenya. Working with clients in any country.</p>
    </aside>
  </div>
</section>
"""
    out += footer(root, cta=False)
    return "contact/index.html", out


def page_research():
    root = "../"
    topics = [
        ("Private AI on ordinary servers", "What it takes to run useful AI models on modest hardware, so an organisation's data never leaves its own building."),
        ("Learning by simulation", "What Vumakua Labs and Dr Drive teach me about learning physics and driving rules by doing, not memorising."),
        ("Payments for small businesses", "Lessons from wiring M-Pesa and Paystack into billing for internet providers and shops."),
    ]
    items = "".join(f'<li class="reveal" style="--d:{i}"><h2>{e(t)}</h2><p>{e(d)}</p><span class="pill pill-soon">Coming soon</span></li>'
                    for i, (t, d) in enumerate(topics))
    desc = ("Research by Fidelis Gekonge is coming soon: write-ups on private AI on ordinary servers, learning by "
            "simulation, and payments for small businesses.")
    out = head(title="Research by Fidelis Gekonge: coming soon", desc=desc, path="research/", root=root,
               jsonld=[webpage("research/", "Research"), crumbs(("Home", ""), ("Research", "research/"))])
    out += header(root, "Research")
    out += f"""<section class="page-head">
  <div class="wrap">
    <span class="pill pill-soon">Coming soon</span>
    <h1>Research</h1>
    <p class="lede">Write-ups of what I learn while building Vumakua's products. The first pieces are being written now.</p>
  </div>
</section>
<section class="section section-tight">
  <div class="wrap">
    <ul class="topics">{items}</ul>
    <p class="research-note">Want to read them first? <a href="mailto:{c.EMAIL}?subject=Tell%20me%20when%20the%20research%20is%20out">Email me</a> and I will send you the first one.</p>
  </div>
</section>
"""
    out += footer(root)
    return "research/index.html", out


def page_404():
    root = BASE
    desc = "This page does not exist on the portfolio of Fidelis Gekonge. Go back to the home page to see his work, apps and how to get in touch."
    out = head(title="Page not found | Fidelis Gekonge", desc=desc, path="404.html", root=root, jsonld=[], noindex=True)
    out += header(root)
    out += f"""<section class="page-head notfound">
  <div class="wrap">
    <h1>This page folded away</h1>
    <p class="lede">The link may be old or mistyped. Everything is still reachable from here:</p>
    <p class="hero-actions"><a class="btn" href="{root}">Home</a><a class="btn btn-ghost" href="{root}work/">Work</a><a class="btn btn-ghost" href="{root}apps/">Apps</a></p>
  </div>
</section>
"""
    out += footer(root, cta=False)
    return "404.html", out


def page_success():
    """Where payments land. The browser asks the payment Worker for Paystack's verified record."""
    root = ""
    desc = ("Thank you for buying Fidelis Gekonge a coffee. Your payment is checked with Paystack, and you can "
            "open a PDF receipt for it here.")
    out = head(title="Thank you for the coffee | Fidelis Gekonge", desc=desc, path="success-page.html", root=root,
               jsonld=[], noindex=True)
    out += header(root)
    out += f"""<section class="page-head thanks">
  <div class="wrap thanks-wrap">
    <div class="thanks-state" data-state="checking">
      {fold("loader-mark")}
      <h1>Checking your payment</h1>
      <p class="lede">Confirming it with Paystack. This takes a moment.</p>
    </div>
    <div class="thanks-state" data-state="paid" hidden>
      <div class="thanks-copy">
        <h1>Thank you for the coffee</h1>
        <p class="lede">Your payment went through. Here's your receipt, fresh from the till.</p>
        <p class="hero-actions"><a class="btn" data-receipt-link href="#" target="_blank" rel="noopener">Open receipt (PDF)</a><a class="btn btn-ghost" href="./">Back to the site</a></p>
      </div>
      <div class="till">
        <div class="till-slot" aria-hidden="true"></div>
        <div class="till-out">
          <article class="slip" id="receipt" aria-labelledby="receipt-h">
            <header class="slip-head">{logo()}<h2 id="receipt-h">Prof Gekonge1 Café</h2><p>Brewed in Vihiga, Kenya</p></header>
            <dl class="slip-rows">
              <div><dt>Ref</dt><dd data-r="reference"></dd></div>
              <div><dt>Date</dt><dd data-r="date"></dd></div>
            </dl>
            <p class="slip-item"><span data-r="item"></span><span data-r="amount"></span></p>
            <p class="slip-total"><span>Total</span><span data-r="amount"></span></p>
            <dl class="slip-rows">
              <div><dt>Paid with</dt><dd data-r="method"></dd></div>
              <div data-row="account"><dt>Account</dt><dd data-r="account"></dd></div>
              <div data-row="mpesa"><dt>M-Pesa code</dt><dd data-r="mpesa_receipt"></dd></div>
              <div><dt>Paid by</dt><dd data-r="paid_by"></dd></div>
            </dl>
            <p class="slip-stamp">{logo()}<b>Paid</b><small>thank you</small></p>
            <figure class="slip-qr">
              <svg viewBox="0 0 29 29" role="img" aria-label="QR code that opens this receipt" shape-rendering="crispEdges"><path data-qr d=""/></svg>
              <figcaption>Scan to check this receipt</figcaption>
            </figure>
            <p class="slip-barista">Barista: Fidelis</p>
            <p class="slip-thanks">Thank you for keeping the free apps free.</p>
          </article>
        </div>
      </div>
    </div>
    <div class="thanks-state" data-state="failed" hidden>
      <h1>Payment not completed</h1>
      <p class="lede">The card payment was cancelled, so nothing was charged. You can try again whenever you like.</p>
      <p class="hero-actions"><button class="btn" type="button" data-open="coffee">Try again</button><a class="btn btn-ghost" href="./">Back to the site</a></p>
    </div>
    <div class="thanks-state" data-state="unknown" hidden>
      <h1>We couldn't confirm this payment yet</h1>
      <p class="lede" data-r="why">Paystack has no completed payment with this reference yet. If you just paid, wait a minute and check again.</p>
      <p class="hero-actions"><button class="btn" type="button" data-receipt-retry>Check again</button><a class="btn btn-ghost" href="./">Back to the site</a></p>
    </div>
  </div>
</section>
"""
    out += footer(root, cta=False)
    return "success-page.html", out


def substance(text):
    """What a page says: its title, description and main content, without the shared header and footer."""
    return re.findall(r'<title>.*?</title>|<meta name="description"[^>]*>|<main.*?</main>', text, re.S)


def read_old(rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


def sitemap(dates):
    urls = "".join(f"  <url><loc>{c.SITE}{p}</loc><lastmod>{d}</lastmod></url>\n" for p, d in dates.items())
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'


def build():
    with open(os.path.join(ROOT, "tools", "downloads.json"), encoding="utf-8") as f:
        links = json.load(f)
    pages = [page_home(), page_work(), page_tiktok(), page_apps(), page_research(), page_about(), page_contact(), page_404(), page_success()]
    pages += [page_case(i) for i in range(len(c.CASES))]
    old_dates = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", read_old("sitemap.xml")))
    dates = {}
    for rel, text in pages:
        text = sd.apply_downloads(text, links)
        if rel not in ("404.html", "success-page.html"):
            # A page keeps its date until what it says changes, so Google can trust the dates
            page = rel[:-len("index.html")]
            same = substance(read_old(rel)) == substance(text)
            dates[page] = (same and old_dates.get(c.SITE + page)) or date.today().isoformat()
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sitemap(dates))
    print(f"built {len(pages)} pages")


if __name__ == "__main__":
    build()
