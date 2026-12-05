# profgekonge1

Portfolio of Fidelis Gekonge (Prof. Gekonge): https://profgekonge.github.io/profgekonge1/

The pages are generated. Edit `tools/content.py` (projects, apps, timeline) or
`tools/build_site.py` (layout), never the HTML directly.

```
python tools/build_site.py          # writes every page, 404.html and sitemap.xml
python -m unittest discover tests   # SEO, links, contrast, privacy rules
```

## App downloads

Paste Google Drive share links (or any https link) into `tools/downloads.json`,
then run `python tools/build_site.py`. An empty link shows "<Platform> coming soon".

## Images

`python tools/build_images.py <projects_dir> <sources_dir>` rebuilds `assets/img`
(logo layers, favicons, OG card, screenshots). Needs Pillow.
