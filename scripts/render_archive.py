#!/usr/bin/env python3
"""Publish archive entries as static HTML for readers and crawlers."""
import datetime as dt
import html
import json
import pathlib
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

root = pathlib.Path(__file__).resolve().parents[1]
data = json.loads((root / "data/daily.json").read_text())
def timestamp(raw):
    try: return parsedate_to_datetime(raw).timestamp()
    except Exception:
        try: return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).replace(tzinfo=dt.timezone.utc).timestamp()
        except Exception: return 0
def e(value): return html.escape(str(value or ""), quote=True)
entries = {}
for item in data.get("press_archive", []) + data.get("items", []):
    if item.get("kind") != "press-lead" or not re.match(r"https?://", item.get("url","")): continue
    if not item.get("title"): continue
    key = re.sub(r"[^a-z0-9]", "", item["title"].lower())
    if key not in entries or item.get("verification") == "editorial-reviewed": entries[key] = item
parts = []
for item in sorted(entries.values(), key=lambda x: timestamp(x.get("date","")), reverse=True):
    stamp = timestamp(item.get("date",""))
    date = dt.datetime.fromtimestamp(stamp, dt.timezone.utc).date().isoformat() if stamp else item.get("date","Undated")
    label = "Editorial selection" if item.get("verification") == "editorial-reviewed" else "Unverified lead"
    summary = "<p>"+e(item["summary"])+"</p>" if item.get("summary") else ""
    parts.append('<article class="press-item"><p class="date">'+e(date)+' · '+e(item.get("publisher") or "RSS discovery")+' · '+label+'</p><h3><a href="'+e(item["url"])+'" target="_blank" rel="noopener">'+e(item["title"])+'</a></h3>'+summary+'</article>')
index = root / "index.html"
before = index.read_text()
after, matches = re.subn(r'(<div id="press-list">)[\s\S]*?(</div><p class="muted">Target outlets)', lambda m: m[1]+"".join(parts)+m[2], before, count=1)
if matches != 1: raise RuntimeError("Could not locate archive container")
if before != after:
    index.write_text(after)
    sitemap = root / "sitemap.xml"
    text = sitemap.read_text()
    text = re.sub(r'(<loc>https://nese-tracker\.vercel\.app/</loc><lastmod>)[^<]+', lambda m:m[1]+dt.datetime.now(dt.timezone.utc).date().isoformat(), text, count=1)
    sitemap.write_text(text)
print(f"Static archive: {len(entries)} clippings")
