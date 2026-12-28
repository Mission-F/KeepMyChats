#!/usr/bin/env python3
"""Crea il sito in dist/ da src/. Nel testo, {{inglese||italiano}}. Uso: python3 build.py [indirizzo del sito]"""
import hashlib
import html
import json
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
css = re.sub(r"\s*\n\s*", "", re.sub(r"/\*.*?\*/", "", (src / "style.css").read_text(), flags=re.S))
values = {"@SITE@": site, "@ZIP@": "https://github.com/Mission-F/KeepMyChats/releases/latest/download/KeepMyChats.zip",
          "@V@": hashlib.sha1(b"".join(f.read_bytes() for f in sorted(src.rglob("*.*")))).hexdigest()[:8]}
script = dist / "app.js"
code = re.sub(r"\.(jpg`|avif )", lambda m: f".{m[1][:-1]}?{values['@V@']}{m[1][-1]}", script.read_text())
script.unlink()
values["@JS@"] = f"app.{hashlib.sha1(code.encode()).hexdigest()[:10]}.js"  # nome diverso a ogni versione: resta in memoria nei browser
(dist / values["@JS@"]).write_text(code)
version = re.search(r"ShortVersionString</key><string>([\d.]+)", (here.parent / "build.sh").read_text())[1]


def facts(text, lang):
    """Dati per i motori di ricerca: l'app e le domande, presi dalla pagina stessa."""
    plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))
    page = f"{site}/{'it/' if lang == 'it' else ''}"
    app = {"@type": "SoftwareApplication", "name": "KeepMyChats", "url": page, "inLanguage": lang, "softwareVersion": version,
           "description": plain(re.search(r'name="description" content="(.*?)"', text)[1]),
           "applicationCategory": "UtilitiesApplication", "operatingSystem": "macOS 13", "downloadUrl": values["@ZIP@"],
           "image": f"{site}/img/icon.png", "screenshot": f"{site}/img/home-{lang}.jpg",
           "license": "https://github.com/Mission-F/KeepMyChats/blob/main/LICENSE", "isAccessibleForFree": True,
           "sameAs": "https://github.com/Mission-F/KeepMyChats", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"}}
    faq = {"@type": "FAQPage", "url": page, "inLanguage": lang, "mainEntity": [
        {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}}
        for q, a in re.findall(r"<details><summary>(.*?)</summary><p>(.*?)</p>", text, flags=re.S)]}
    return json.dumps({"@context": "https://schema.org", "@graph": [app, faq]}, ensure_ascii=False).replace("<", "\\u003c")


for n, folder in enumerate((dist, dist / "it")):
    folder.mkdir(exist_ok=True)
    text = re.sub(r"\{\{(.*?)\|\|(.*?)\}\}", lambda m: m[n + 1], page, flags=re.S)
    for key, value in values.items():
        text = text.replace(key, value)
    text = text.replace("@LD@", facts(text, ("en", "it")[n]))
    assert "{{" not in text and "||" not in text and "@SITE" not in text
    text = re.sub(r"(/img/[\w-]+\.(?:png|jpg|avif))", rf"\1?{values['@V@']}", text)  # niente copie vecchie nei browser
    (folder / "index.html").write_text(text.replace("@CSS@", css))  # lo stile viaggia con la pagina: si vede subito
(dist / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site}/sitemap.xml\n")
(dist / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
                                  + "".join(f"<url><loc>{site}/{p}</loc>" + "".join(
                                      f'<xhtml:link rel="alternate" hreflang="{h}" href="{site}/{u}"/>'
                                      for h, u in (("en", ""), ("it", "it/"), ("x-default", ""))) + "</url>" for p in ("", "it/")) + "</urlset>\n")
(dist / "_headers").write_text("""/*
  Content-Security-Policy: default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), microphone=(), geolocation=()
/img/*
  Cache-Control: public, max-age=2592000
/app.*
  Cache-Control: public, max-age=31536000, immutable
""")
print("Creato", dist)
