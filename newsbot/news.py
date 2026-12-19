"""Read the feeds in feeds.txt, drop filler, rank the rest and pick a fresh story.

A story is skipped if it is older than MAX_AGE_HOURS (default 18), is a deal, gift guide,
review, how-to, question, opinion or live blog, or was already used: by an earlier image post
(state/history.json) or by the 8 PM carousel of the last 3 days (posts/*/post.json).
Ranking: freshness, how many outlets carry the same story, the slot's preferred category,
and topics such as launches, AI, results, deals, regulation, security and markets.
"""
import datetime as dt, email.utils, glob, html, json, os, re, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "Mozilla/5.0 (DuniyaDaily news reader; +https://github.com/Ritesh30588/duniya-daily)"}
HISTORY = os.path.join(ROOT, "state", "history.json")

FILLER_TITLE = re.compile(
    r"\b(deal|deals|discount|% off|sale|coupon|gift guide|gifts? for|best \w+ (?:to buy|for)|review|hands[- ]on|"
    r"how to|how-to|guide to|tips|explained:|what is|what are|why you should|should you|quiz|podcast|newsletter|"
    r"live updates|live blog|liveblog|as it happened|opinion|column|editorial|horoscope|wordle|crossword|"
    r"stocks to buy|stocks to watch|buy or sell|target price|multibagger|i tried|i used|my \w+|we tested|"
    r"sponsored|partner content|photos:|in pictures|watch:|video:)\b|\?$", re.I)
NEWS_TOPICS = re.compile(
    r"\b(launch|launches|unveil|announce|ai|artificial intelligence|openai|anthropic|gemini|nvidia|microsoft|"
    r"salesforce|google|apple|meta|amazon|chip|semiconductor|acquire|acquisition|merger|funding|raises|ipo|"
    r"results|profit|revenue|earnings|layoff|ban|regulat|court|fine|lawsuit|hack|breach|security|"
    r"sensex|nifty|rbi|fed|rate|inflation|gdp|crude|oil|gold|rupee|dollar|tariff|trade|market|shares|stocks)\b", re.I)
WORD = re.compile(r"[a-z0-9]+")
STOP = set("a an the of to in on for and or with by from at as is are was were be has have its it this that new "
           "says said after over into up out amid than more will can could may about".split())


def tokens(text):
    return {w for w in WORD.findall(text.lower()) if w not in STOP and len(w) > 2}


def similar(a, b, cut=0.5):
    ta, tb = tokens(a), tokens(b)
    return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= cut


def clean(text):
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_date(s):
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def read_feeds(path=os.path.join(ROOT, "feeds.txt")):
    feeds = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            cat, url = line.split(None, 1)
            feeds.append((cat.lower(), url.strip()))
    return feeds


def outlet(url):
    host = re.sub(r"^https?://(www\.|feeds\.)?([^/]+).*", r"\2", url)
    names = {"techcrunch.com": "TechCrunch", "theverge.com": "The Verge", "arstechnica.com": "Ars Technica",
             "cnbc.com": "CNBC", "bbci.co.uk": "BBC", "bbc.co.uk": "BBC", "bbc.com": "BBC",
             "economictimes.indiatimes.com": "Economic Times", "analyticsindiamag.com": "Analytics India Mag",
             "venturebeat.com": "VentureBeat", "thehindu.com": "The Hindu", "indianexpress.com": "Indian Express",
             "livemint.com": "Mint", "business-standard.com": "Business Standard"}
    for k, v in names.items():
        if host.endswith(k):
            return v
    return host


def fetch(feeds):
    items = []
    for cat, url in feeds:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                root = ET.fromstring(r.read())
        except Exception as e:
            print(f"[feed] {url}: {e}")
            continue
        ns = {"a": "http://www.w3.org/2005/Atom", "c": "http://purl.org/rss/1.0/modules/content/"}
        entries = root.findall(".//item") or root.findall(".//a:entry", ns)
        for e in entries:
            def t(*names):
                for n in names:
                    x = e.find(n, ns)
                    if x is not None:
                        return x.text or x.get("href") or ""
                return ""
            link = t("link", "a:link")
            if not link:
                x = e.find("a:link", ns)
                link = x.get("href") if x is not None else ""
            title = clean(t("title", "a:title"))
            summary = clean(t("c:encoded", "description", "a:content", "a:summary"))
            date = parse_date(t("pubDate", "a:published", "a:updated", "{http://purl.org/dc/elements/1.1/}date"))
            if title and link:
                items.append({"category": cat, "title": title, "url": link.strip(), "summary": summary,
                              "date": date, "outlet": outlet(link or url)})
    return items


def used_titles(days=3, include_history=True):
    titles, urls = [], set()
    cutoff = dt.date.today() - dt.timedelta(days=days)
    for p in glob.glob(os.path.join(ROOT, "posts", "*", "post.json")):
        try:
            if dt.date.fromisoformat(os.path.basename(os.path.dirname(p))) < cutoff:
                continue
            for st in json.load(open(p, encoding="utf-8")).get("stories", []):
                titles.append(st.get("headline", "").replace("[", "").replace("]", ""))
                urls.update(st.get("source_urls", []))
        except (ValueError, OSError, json.JSONDecodeError):
            pass
    hist = json.load(open(HISTORY, encoding="utf-8")) if os.path.exists(HISTORY) and include_history else []
    for h in hist:
        titles.append(h["title"]); urls.add(h["url"])
    return titles, urls


def rank(prefer=None, max_age_hours=None, log=print, items=None, include_history=True):
    """Return fresh, unused stories, best first, preferring category `prefer`."""
    max_age = float(max_age_hours or os.environ.get("MAX_AGE_HOURS", 18))
    now = dt.datetime.now(dt.timezone.utc)
    items = items if items is not None else fetch(read_feeds())
    titles, urls = used_titles(include_history=include_history)
    pool = []
    for it in items:
        why = None
        if not it["date"] or (now - it["date"]).total_seconds() > max_age * 3600:
            why = "old or undated"
        elif FILLER_TITLE.search(it["title"]):
            why = "filler"
        elif it["url"] in urls or any(similar(it["title"], u) for u in titles):
            why = "already used"
        if why:
            log(f"[skip] {why}: {it['title'][:90]}")
            continue
        pool.append(it)
    for it in pool:
        others = {o["outlet"] for o in items if o is not it and similar(it["title"], o["title"], 0.45)}
        it["coverage"] = len(others - {it["outlet"]})
        it["others"] = [o for o in items if o is not it and o["outlet"] != it["outlet"]
                        and similar(it["title"], o["title"], 0.45)]
        age_h = (now - it["date"]).total_seconds() / 3600
        it["score"] = (3 * it["coverage"] + (4 if it["category"] == prefer else 0)
                       + (2 if NEWS_TOPICS.search(it["title"]) else 0) + max(0, 6 - age_h / 3)
                       + (1 if len(it["summary"]) > 200 else 0))
    pool.sort(key=lambda x: -x["score"])
    for it in pool[:5]:
        log(f"[rank] {it['score']:.1f} {it['category']:7} {it['outlet']}: {it['title'][:80]}")
    return pool


def pick(prefer, max_age_hours=None, log=print, items=None):
    """Return the best fresh story, preferring category `prefer`, or None."""
    pool = rank(prefer, max_age_hours, log, items)
    return pool[0] if pool else None


def remember(story, slot):
    hist = json.load(open(HISTORY, encoding="utf-8")) if os.path.exists(HISTORY) and include_history else []
    hist.append({"title": story["title"], "url": story["url"], "slot": slot,
                 "date": dt.date.today().isoformat()})
    os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
    json.dump(hist[-400:], open(HISTORY, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
