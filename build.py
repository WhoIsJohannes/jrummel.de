#!/usr/bin/env python3
"""Build the redirect pages from links.json: {"sterne/spirale": "https://www.youtube.com/watch?v=..."}.
Each key becomes <key>/index.html that forwards to its target. A printed QR code only ever points at jrummel.de/<key>,
so a video can be replaced by changing its target here, without reprinting the book."""
import json, html, pathlib
root = pathlib.Path(__file__).resolve().parent
links = json.loads((root / "links.json").read_text(encoding="utf-8"))
for key, url in sorted(links.items()):
    assert key and not key.startswith("/") and ".." not in key and url.startswith("https://"), (key, url)
    u = html.escape(url, quote=True)
    page = (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Weiterleitung</title>'
            f'<meta http-equiv="refresh" content="0; url={u}"><link rel="canonical" href="{u}">'
            f'<meta name="robots" content="noindex"></head><body><p>Weiter zu <a href="{u}">{u}</a></p>'
            f'<script>location.replace({json.dumps(url)})</script></body></html>\n')
    out = root / key / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(key, "->", url)
