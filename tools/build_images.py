"""Dev-only: regenerate assets/img from local source images. Needs Pillow.

python tools/build_images.py <projects_dir> <sources_dir> [homegym_photo.webp]
python tools/build_images.py --variants    # only the 480w/800w copies of the screenshots

<sources_dir> holds mark-full.png (the logo on a transparent background) and
shots/*.png (1440x900 screenshots of the live or locally running projects).
"""
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "img")
FONTS = "C:/Windows/Fonts"
GREEN, INK, PAPER = (15, 163, 76), (35, 31, 32), (247, 245, 240)

# screenshot file -> (output name, rows to crop from the top)
SHOTS = {
    "isp.vumakua.com.png": ("shot-isp.webp", 0),
    "labs.vumakua.com.png": ("shot-labs.webp", 0),
    "shopkit.co.ke.png": ("shot-shopkit.webp", 0),
    "espenenza.com.png": ("shot-espenenza.webp", 0),
    "witness-local.png": ("shot-witness.webp", 0),
    "witness-list.png": ("shot-witness-list.webp", 0),
    "oexam-local.png": ("shot-assessments.webp", 32),  # drop the local "under development" bar
    "drdrive-play.png": ("shot-drdrive.webp", 0),
    "drdrive.vumakua.com.png": ("shot-drdrive-home.webp", 0),
}


def save_webp(im, name, quality=80):
    im.save(os.path.join(OUT, name), "WEBP", quality=quality, method=6)


def shot(src, name, crop_top=0, width=1200):
    im = Image.open(src).convert("RGB")
    if crop_top:
        im = im.crop((0, crop_top, im.width, im.height))
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    save_webp(im, name, 78)
    variants(name)


# smaller copies of every screenshot, so phones are not sent the 1200px original (see srcset in build_site)
VARIANT_WIDTHS = (480, 800)


def variants(name):
    im = Image.open(os.path.join(OUT, name)).convert("RGB")
    base = name.rsplit(".", 1)[0]
    for w in VARIANT_WIDTHS:
        if w < im.width:
            small = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            save_webp(small, f"{base}-{w}w.webp", 78)


def logo_layers(mark_path):
    """The mark cropped tight, plus its green and ink halves for the hero 'fold' animation."""
    mark = Image.open(mark_path).convert("RGBA")
    mark = mark.crop(mark.getbbox())
    w = 720
    mark = mark.resize((w, round(mark.height * w / mark.width)), Image.LANCZOS)
    green = Image.new("RGBA", mark.size, (0, 0, 0, 0))
    ink = Image.new("RGBA", mark.size, (0, 0, 0, 0))
    gp, ip, mp = green.load(), ink.load(), mark.load()
    for y in range(mark.height):
        for x in range(mark.width):
            r, g, b, a = mp[x, y]
            if a < 8:
                continue
            (gp if g > r + 40 else ip)[x, y] = (r, g, b, a)
    mark.save(os.path.join(OUT, "logo.png"), optimize=True)
    save_webp(mark, "logo.webp", 90)
    save_webp(green, "logo-green.webp", 90)
    save_webp(ink, "logo-ink.webp", 90)
    small = mark.copy()
    small.thumbnail((240, 240), Image.LANCZOS)
    save_webp(small, "logo-sm.webp", 90)
    return mark


def square_icon(mark, size, pad=0.14, bg=PAPER):
    tile = Image.new("RGBA", (size, size), bg + (255,))
    inner = round(size * (1 - 2 * pad))
    m = mark.copy()
    m.thumbnail((inner, inner), Image.LANCZOS)
    tile.paste(m, ((size - m.width) // 2, (size - m.height) // 2), m)
    return tile


def favicons(mark):
    square_icon(mark, 180).convert("RGB").save(os.path.join(OUT, "apple-touch-icon.png"), optimize=True)
    square_icon(mark, 192).save(os.path.join(OUT, "icon-192.png"), optimize=True)
    big = square_icon(mark, 256, pad=0.06, bg=(255, 255, 255))
    big.save(os.path.join(OUT, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
    square_icon(mark, 64, pad=0.06, bg=(255, 255, 255)).save(os.path.join(OUT, "favicon-64.png"), optimize=True)


def og_card(mark):
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    # the logo's slanted ribbon, echoed as a band across the card
    d.polygon([(900, 0), (1200, 0), (1200, 630), (770, 630)], fill=INK)
    d.polygon([(845, 0), (900, 0), (770, 630), (715, 630)], fill=GREEN)
    bold = ImageFont.truetype(f"{FONTS}/segoeuib.ttf", 72)
    reg = ImageFont.truetype(f"{FONTS}/segoeui.ttf", 34)
    small = ImageFont.truetype(f"{FONTS}/segoeuisl.ttf", 26)
    d.text((72, 170), "Fidelis", font=bold, fill=INK)
    d.text((72, 250), "Gekonge", font=bold, fill=INK)
    d.text((72, 350), "Founder · Full-stack developer", font=reg, fill=(10, 125, 58))
    d.text((72, 396), "Web platforms, Android & desktop apps", font=reg, fill=(70, 66, 66))
    d.text((72, 540), "profgekonge.github.io/profgekonge1", font=small, fill=(90, 86, 86))
    badge = square_icon(mark, 260, pad=0.12, bg=(255, 255, 255))
    mask = Image.new("L", badge.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 259, 259], radius=48, fill=255)
    im.paste(badge.convert("RGB"), (905, 185), mask)
    im.save(os.path.join(OUT, "og-card.png"), "PNG", optimize=True)


def app_icon(src, name, size=192, crop=0.0, radius=44):
    ic = Image.open(src).convert("RGBA")
    if crop:
        c = round(ic.width * crop)
        ic = ic.crop((c, c, ic.width - c, ic.height - c))
    ic = ic.resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(ic, (0, 0), mask)
    save_webp(out, name, 90)


def main(projects, sources, homegym=None):
    os.makedirs(OUT, exist_ok=True)
    for f in ("favicon.svg", "mydm-1.webp"):  # replaced by the logo and the MyDM icon
        p = os.path.join(OUT, f)
        if os.path.exists(p):
            os.remove(p)
    mark = logo_layers(os.path.join(sources, "mark-full.png"))
    favicons(mark)
    og_card(mark)
    for src, (name, top) in SHOTS.items():
        shot(os.path.join(sources, "shots", src), name, top)
    pharm = os.path.join(projects, "PharmXchange", "PharmXchange Healthcare Marketplace Landing Page.png")
    shot(pharm, "shot-pharmxchange.webp")
    app_icon(os.path.join(projects, "Dukto", "logo.png"), "icon-gekongebt.webp")
    app_icon(os.path.join(projects, "Side Project", "MyDM", "MyDM Download Manager Icon.png"),
             "icon-mydm.webp", crop=0.02)
    if homegym:
        hg = Image.open(homegym).convert("RGB")
        hg.thumbnail((720, 2000), Image.LANCZOS)
        save_webp(hg, "homegym-1.webp")
    for n in sorted(os.listdir(OUT)):
        print(f"{n}: {os.path.getsize(os.path.join(OUT, n)) // 1024} KB")


if __name__ == "__main__":
    if sys.argv[1:] == ["--variants"]:  # only remake the small copies from the screenshots already in assets/img
        for n in sorted(os.listdir(OUT)):
            if n.startswith("shot-") and n.endswith(".webp") and not re.search(r"-\d+w\.webp$", n):
                variants(n)
    else:
        main(*sys.argv[1:4])
