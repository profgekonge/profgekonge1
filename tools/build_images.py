"""Dev-only: regenerate assets/img from local source images. Needs Pillow.

python tools/build_images.py <projects_dir> <homegym_photo.webp>
"""
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "img")
# GekongeBT brand palette, same as the site
NAVY, ROYAL, FG, MUTED, GREEN = (2, 21, 104), (8, 54, 204), (238, 243, 255), (185, 198, 240), (32, 234, 134)
FONTS = "C:/Windows/Fonts"


def webp(src, name, width=1040, quality=80):
    im = Image.open(src).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(os.path.join(OUT, name), "WEBP", quality=quality, method=6)


def icon_tile(src, name, ratio=(1040, 680)):
    """App icon centred on a navy tile with the same aspect as the screenshots."""
    w, h = ratio
    tile = Image.new("RGB", (w, h), (3, 12, 56))
    d = ImageDraw.Draw(tile)
    for r in (300, 220, 150):
        d.ellipse([w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r], outline=(20, 80, 150), width=2)
    ic = Image.open(src).convert("RGB").resize((240, 240), Image.LANCZOS).crop((6, 6, 234, 234)).resize((240, 240))
    mask = Image.new("L", (240, 240), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 239, 239], radius=52, fill=255)
    tile.paste(ic, ((w - 240) // 2, (h - 240) // 2), mask)
    tile.save(os.path.join(OUT, name), "WEBP", quality=82, method=6)


def og_card():
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    for r in (420, 320, 220):
        d.ellipse([990 - r, 305 - r, 990 + r, 305 + r], outline=(20, 70, 170), width=2)
    bold = ImageFont.truetype(f"{FONTS}/segoeuib.ttf", 76)
    reg = ImageFont.truetype(f"{FONTS}/segoeui.ttf", 36)
    small = ImageFont.truetype(f"{FONTS}/segoeui.ttf", 28)
    d.text((80, 150), "Fidelis Gekonge", font=bold, fill=FG)
    d.text((80, 250), "Founder & CEO, full-stack developer", font=reg, fill=GREEN)
    d.text((80, 305), "Web platforms, Android and desktop apps", font=reg, fill=MUTED)
    d.text((80, 520), "profgekonge.github.io/profgekonge1", font=small, fill=MUTED)
    d.rounded_rectangle([870, 185, 1110, 425], radius=56, fill=ROYAL, outline=GREEN, width=8)
    mono = ImageFont.truetype(f"{FONTS}/segoeuib.ttf", 110)
    d.text((990, 305), "FG", font=mono, fill=(255, 255, 255), anchor="mm")
    im.save(os.path.join(OUT, "og-card.png"), "PNG", optimize=True)


FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#20EA86"/><text x="32" y="43" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="800" font-size="28" fill="#021568">FG</text></svg>
"""


def main(projects, homegym):
    os.makedirs(OUT, exist_ok=True)
    shots = os.path.join(projects, "Dukto", "docs", "screenshots")
    webp(os.path.join(shots, "nearby-dark.png"), "gekongebt-1.webp")
    webp(os.path.join(shots, "transfer-light.png"), "gekongebt-2.webp")
    icon_tile(os.path.join(projects, "Side Project", "MyDM", "MyDM Download Manager Icon.png"), "mydm-1.webp")
    webp(homegym, "homegym-1.webp", width=720)
    og_card()
    with open(os.path.join(OUT, "favicon.svg"), "w", encoding="utf-8") as f:
        f.write(FAVICON)
    shutil.copy(os.path.join(ROOT, "static", "img", "favicon.ico"), os.path.join(OUT, "favicon.ico"))
    for n in sorted(os.listdir(OUT)):
        print(f"{n}: {os.path.getsize(os.path.join(OUT, n)) // 1024} KB")


if __name__ == "__main__":
    main(*sys.argv[1:3])
