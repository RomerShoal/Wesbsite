#!/usr/bin/env python3
"""Submit only public, reachable canonical pages to IndexNow after deployment."""
import json
import urllib.request
import urllib.error
import time
import xml.etree.ElementTree as ET
import pathlib

root = pathlib.Path(__file__).resolve().parents[1]
host = "https://nese-tracker.vercel.app"
key = "6fd4bb3c6df0a1159816e3ef28afc994e"
headers = {"User-Agent": "NESEPublicResearchWatch/1.0"}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as r:
        if r.status != 200 or not r.geturl().startswith(host + "/"):
            raise RuntimeError("Not a publicly accessible production URL: " + url)
        return r.read(2_000_000)
urls = [x.text for x in ET.parse(root / "sitemap.xml").findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
for attempt in range(3):
    try:
        if get(host + "/" + key + ".txt").decode().strip() != key:
            raise RuntimeError("IndexNow key mismatch")
        for url in urls:
            page = get(url).decode("utf-8", errors="replace")
            if "NESE" not in page or "<h1>" not in page or f'href="{url}"' not in page:
                raise RuntimeError("Expected canonical page not found: " + url)
        break
    except Exception:
        if attempt == 2: raise
        time.sleep(10)
payload = json.dumps({"host":"nese-tracker.vercel.app","key":key,"keyLocation":host+"/"+key+".txt","urlList":urls}).encode()
request = urllib.request.Request("https://api.indexnow.org/indexnow", data=payload, headers={"Content-Type":"application/json","User-Agent":headers["User-Agent"]}, method="POST")
with urllib.request.urlopen(request, timeout=20) as response:
    print("IndexNow HTTP", response.status, "for", len(urls), "canonical URLs")
    if response.status not in (200, 202): raise RuntimeError("IndexNow submission not accepted")
