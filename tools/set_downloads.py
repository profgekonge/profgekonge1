"""Write app download links into every page that has download buttons.

1. Paste Google Drive share links (or any https link) into tools/downloads.json.
2. Run from the repo root:  python tools/set_downloads.py
3. Commit and push.

Download buttons look like
  <a class="btn dl" data-dl="KEY" data-label="Download for Windows" aria-disabled="true">Windows coming soon</a>
An empty link keeps the button as "<Platform> coming soon"; a link turns it into a real download.
"""
import html
import json
import os
import re
import sys
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ID = r"[A-Za-z0-9_-]+"
_TAG = re.compile(r'<a\b(?P<attrs>[^>]*\bdata-dl="(?P<key>[^"]+)"[^>]*)>(?P<text>.*?)</a>', re.S)
_ATTR = re.compile(r'([\w-]+)="([^"]*)"')
DRIVE_HOSTS = ("drive.google.com", "docs.google.com")
SKIP_DIRS = {".git", ".superpowers", "Game Template", "tools", "tests", "static", "assets"}


def drive_direct(url: str) -> str:
    """Turn any Google Drive file link into a direct-download link."""
    u = urlparse(url.strip())
    if u.scheme.lower() != "https" or u.netloc.lower() not in DRIVE_HOSTS:
        raise ValueError(f"not a Google Drive link: {url}")
    m = re.match(rf"/file/d/({_ID})", u.path)
    file_id = m.group(1) if m else (parse_qs(u.query).get("id") or [None])[0]
    if not file_id or not re.fullmatch(_ID, file_id):
        raise ValueError(f"no file id in Drive link: {url}")
    return f"https://drive.google.com/uc?export=download&id={file_id}"


def _resolve(url: str) -> str:
    url = url.strip()
    if not url:
        return ""
    if urlparse(url).netloc.lower() in DRIVE_HOSTS:
        return drive_direct(url)
    if not url.startswith("https://"):
        raise ValueError(f"download links must be https: {url}")
    return url


def apply_downloads(page: str, links: dict) -> str:
    def repl(m):
        attrs = dict(_ATTR.findall(m.group("attrs")))
        key = attrs["data-dl"]
        if key not in links:
            return m.group(0)
        url = _resolve(links[key])
        label = attrs.get("data-label", "Download")
        head = f'<a class="{attrs.get("class", "btn dl")}" data-dl="{key}" data-label="{label}"'
        if url:
            return f'{head} href="{html.escape(url)}">{label}</a>'
        platform = label.replace("Download for ", "", 1)
        return f'{head} aria-disabled="true">{platform} coming soon</a>'

    return _TAG.sub(repl, page)


def page_files() -> list:
    """Repo-relative paths of the HTML pages that contain download buttons."""
    found = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith(".html"):
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as f:
                    if "data-dl=" in f.read():
                        found.append(os.path.relpath(path, ROOT).replace(os.sep, "/"))
    return found


def main() -> int:
    with open(os.path.join(ROOT, "tools", "downloads.json"), encoding="utf-8") as f:
        links = json.load(f)
    for rel in page_files():
        path = os.path.join(ROOT, rel)
        with open(path, encoding="utf-8") as f:
            page = f.read()
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(apply_downloads(page, links))
    live = sorted(k for k, v in links.items() if v.strip())
    print(f"live: {', '.join(live) or 'none'}; coming soon: {', '.join(sorted(set(links) - set(live))) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
