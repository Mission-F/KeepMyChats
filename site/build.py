#!/usr/bin/env python3
"""Crea il sito in dist/ da src/. Nel testo, {{inglese||italiano}}. Uso: python3 build.py [indirizzo del sito]"""
import hashlib
import re
import shutil
import sys
from pathlib import Path

here = Path(__file__).parent
src, dist = here / "src", here / "dist"
site = (sys.argv[1] if len(sys.argv) > 1 else "https://keepmychats.pages.dev").rstrip("/")
shutil.rmtree(dist, ignore_errors=True)
shutil.copytree(src, dist)
page = (src / "index.html").read_text()
values = {"@SITE@": site, "@ZIP@": "https://github.com/Mission-F/KeepMyChats/releases/latest/download/KeepMyChats.zip",
          "@V@": hashlib.sha1(b"".join(f.read_bytes() for f in sorted(src.rglob("*.*")))).hexdigest()[:8]}
for n, folder in enumerate((dist, dist / "it")):
    folder.mkdir(exist_ok=True)
    text = re.sub(r"\{\{(.*?)\|\|(.*?)\}\}", lambda m: m[n + 1], page, flags=re.S)
    for key, value in values.items():
        text = text.replace(key, value)
    assert "{{" not in text and "||" not in text and "@SITE" not in text
    text = re.sub(r"(/img/[\w-]+\.(?:png|jpg))", rf"\1?{values['@V@']}", text)  # niente copie vecchie nei browser
    (folder / "index.html").write_text(text)
script = dist / "app.js"
script.write_text(script.read_text().replace(".jpg`", f".jpg?{values['@V@']}`"))
(dist / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site}/sitemap.xml\n")
(dist / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                  f"<url><loc>{site}/</loc></url><url><loc>{site}/it/</loc></url></urlset>\n")
(dist / "_headers").write_text("""/*
  Content-Security-Policy: default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=()
/img/*
  Cache-Control: public, max-age=86400
""")
print("Creato", dist)
