#!/usr/bin/env python3
"""Low-trust discovery feed for independent NESE websites.

Not a regulatory completeness guarantee. Official-page changes and press RSS items
are discovery leads requiring human review. Never infer legal deadlines from this feed.
"""
import datetime as dt, hashlib, json, pathlib, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
OUT = DATA / "daily.json"
STATE = DATA / "source_state.json"
now = dt.datetime.now(dt.timezone.utc)
existing = json.loads(STATE.read_text()) if STATE.exists() else {}
sources = {
    "NJDEP NESE": "https://dep.nj.gov/nese/",
    "Williams NESE application": "https://www.williams.com/nese-njdep-application/",
    "NJDEP bulletin": "https://dep.nj.gov/bulletin/",
    "NYSDEC notices": "https://dec.ny.gov/news/environmental-notice-bulletin",
    "USACE NY District": "https://www.nan.usace.army.mil/Missions/Regulatory/Regulatory-Public-Notices/",
    "FERC eLibrary": "https://elibrary.ferc.gov/eLibrary/",
    "ACHP": "https://www.achp.gov/",
    "NJ HPO": "https://dep.nj.gov/hpo/",
    "NJ Historic Trust": "https://www.nj.gov/dca/njht/",
    "NY SHPO": "https://parks.ny.gov/shpo/",
}
req_headers = {"User-Agent": "NESEPublicResearchWatch/1.0 (public regulatory research)", "Accept": "text/html,application/rss+xml,*/*"}
def get(url):
    request = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(request, timeout=18) as response:
        return response.read(1_500_000).decode("utf-8", errors="replace")
items = []
availability = {}
for label, url in sources.items():
    try:
        content = get(url)
        text = re.sub(r"\s+", " ", re.sub(r"<script[^>]*>.*?</script>", "", content, flags=re.S|re.I))
        digest = hashlib.sha256(text.encode()).hexdigest()
        before = existing.get(url)
        if before and before != digest:
            items.append({"title": f"Official page content changed — {label}", "url":url, "date":now.date().isoformat(), "kind":"official-change","verification":"unverified"})
        existing[url] = digest
        availability[label] = "reachable"
    except Exception as e:
        availability[label] = "inaccessible: " + type(e).__name__

queries = ['"Northeast Supply Enhancement" OR "NESE pipeline" OR "Raritan Bay Loop"', '("Raritan Bay" OR "Lower New York Bay" OR "Staten Island") (pipeline OR Transco) (NESE OR Williams)', '("NESE pipeline" OR "Raritan Bay Loop") (site:nj.com OR site:app.com OR site:njspotlightnews.org OR site:tworivertimes.com OR site:northjersey.com OR site:patch.com OR site:newjerseymonitor.com OR site:silive.com)']
def relevant(title):
    return bool(re.search(r"\bNESE\b|Northeast Supply Enhancement|Raritan Bay|Lower New York Bay|underwater pipeline.*Staten Island", title, re.I))
for n, query in enumerate(queries):
    rss = "https://news.google.com/rss/search?q=" + urllib.parse.quote(query) + "&hl=en-US&gl=US&ceid=US:en"
    try:
        tree = ET.fromstring(get(rss))
        for item in tree.findall("./channel/item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            published = (item.findtext("pubDate") or "").strip()
            publisher = (item.findtext("source") or "").strip()
            if not title or not link or not relevant(title): continue
            items.append({"title":title[:250],"url":link,"date":published,"publisher":publisher,"kind":"press-lead","verification":"unverified"})
    except Exception as e:
        availability[f"press-rss-{n+1}"] = "inaccessible: " + type(e).__name__
    else:
        availability[f"press-rss-{n+1}"] = "reachable"

prior = json.loads(OUT.read_text()) if OUT.exists() else {}
def date_key(item):
    raw = item.get("date", "")
    try: return parsedate_to_datetime(raw).timestamp()
    except Exception:
        try: return dt.datetime.fromisoformat(raw).replace(tzinfo=dt.timezone.utc).timestamp()
        except Exception: return 0

archive = {}
def title_key(i): return re.sub(r"[^a-z0-9]", "", i.get("title","").lower())
for item in prior.get("press_archive", []) + prior.get("items", []) + items:
    if item.get("kind") != "press-lead": continue
    if item.get("verification") != "editorial-reviewed" and not relevant(item.get("title","")): continue
    key = title_key(item)
    if key not in archive or item.get("verification") == "editorial-reviewed": archive[key] = item
seen = set()
unique = []
for item in items:
    key = (item["kind"], item["url"], item["title"])
    if key in seen: continue
    seen.add(key)
    if item["kind"] == "official-change":
        item["discovered_at"] = now.isoformat()
    elif date_key(item) < now.timestamp() - 86400:
        continue
    unique.append(item)
# Keep recent official signals through successive checks; never refresh their discovery time.
for item in prior.get("items", []):
    if item.get("kind") != "official-change" or not item.get("discovered_at"): continue
    try: recent = dt.datetime.fromisoformat(item["discovered_at"]).timestamp() >= now.timestamp()-86400
    except Exception: recent = False
    key = (item["kind"],item["url"],item["title"])
    if recent and key not in seen: unique.append(item)
report = {"checked_at":now.strftime("%Y-%m-%d %H:%M UTC"),"items":unique,"press_archive":sorted(archive.values(),key=date_key,reverse=True),"editorial":prior.get("editorial"),"source_access":availability,"evidence_policy":"Discovery signals are unverified; confirm original filings and dates."}
OUT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
STATE.write_text(json.dumps(existing,indent=2)+"\n")
print(json.dumps({"checked_at":report["checked_at"],"new_candidates":len(unique),"archived_press":len(archive),"source_access":availability},indent=2))
