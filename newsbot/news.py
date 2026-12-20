"""Read the feeds in feeds.txt, drop filler, rank the rest and pick a fresh story.

A story is skipped if it is older than MAX_AGE_HOURS (default 18), is a deal, gift guide,
review, how-to, question, opinion or live blog, or is already in a post of the last 3 days.
"Already used" is read from the account's own recent captions on Instagram, so no history is stored.
Ranking: freshness, how many outlets carry the same story, the slot's preferred category,
and topics such as launches, AI, results, deals, regulation, security and markets.
"""
import datetime as dt, email.utils, html, os, re, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "Mozilla/5.0 (DuniyaDaily news reader; +https://github.com/Ritesh30588/duniya-daily)"}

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
# A story must look like its feed's category, since general feeds carry other news too.
CATEGORY_WORDS = {
    "tech": re.compile(r"\b(tech|software|app|apps|chip|chips|semiconductor|smartphone|phone|iphone|android|"
                       r"microsoft|salesforce|google|apple|amazon|meta|nvidia|intel|samsung|tesla|cloud|cyber|"
                       r"hack|data|internet|startup|startups|it firm|tcs|infosys|wipro|5g|satellite|ev|electric vehicle|"
                       r"windows|chatgpt|openai|ai)\b", re.I),
    "ai": re.compile(r"\b(ai|artificial intelligence|openai|chatgpt|gpt|gemini|claude|anthropic|llm|model|"
                     r"machine learning|deepmind|copilot|nvidia|robot|robots|agent|agents|genai)\b", re.I),
    "markets": re.compile(r"\b(sensex|nifty|stock|stocks|shares|market|markets|index|indices|crude|oil|gold|"
                          r"rupee|dollar|bond|yields|fed|rbi|rate|rates|inflation|ipo|earnings|results|profit|"
                          r"economy|gdp|tariff|trade|wall street|nasdaq|dow|s&p|bitcoin|investors)\b", re.I),
}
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
             "livemint.com": "Mint", "business-standard.com": "Business Standard",
             "timesofindia.indiatimes.com": "Times of India", "the-decoder.com": "The Decoder",
             "aljazeera.com": "Al Jazeera", "ndtv.com": "NDTV", "moneycontrol.com": "Moneycontrol",
             "artificialintelligence-news.com": "AI News", "reuters.com": "Reuters",
             "thequint.com": "The Quint", "trak.in": "Trak.in"}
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
        ns = {"a": "http://www.w3.org/2005/Atom", "c": "http://purl.org/rss/1.0/modules/content/",
              "m": "http://search.yahoo.com/mrss/"}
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
            raw = t("c:encoded", "description", "a:content", "a:summary")
            summary = clean(raw)
            image = ""
            for tag in ("m:content", "m:thumbnail", "enclosure", "m:group/m:content"):
                x = e.find(tag, ns)
                if x is not None and x.get("url") and ("image" in (x.get("type") or x.get("medium") or "image")):
                    image = x.get("url"); break
            if not image:
                m = re.search(r'<img[^>]+src="(https?://[^"]+)"', html.unescape(raw or ""))
                image = m.group(1) if m else ""
            date = parse_date(t("pubDate", "a:published", "a:updated", "{http://purl.org/dc/elements/1.1/}date"))
            if title and link:
                items.append({"category": cat, "title": title, "url": link.strip(), "summary": summary, "image": html.unescape(image),
                              "date": date, "outlet": outlet(link or url)})
    return items


def used_titles(posted):
    """Headlines already on the account: each caption line of the recent posts (from Instagram)."""
    titles = []
    for m in posted or []:
        for line in (m.get("caption") or "").splitlines():
            line = re.sub(r"^\W+", "", line).strip()
            if len(line.split()) >= 5 and not line.startswith(("#", "Source", "Photo", "Follow")):
                titles.append(line)
    return titles


def rank(prefer=None, max_age_hours=None, log=print, items=None, posted=None, avoid=()):
    """Return fresh stories not yet posted, best first, preferring category `prefer`.

    posted: the account's recent posts (newsbot.ig.recent); avoid: more titles to skip.
    """
    max_age = float(max_age_hours or os.environ.get("MAX_AGE_HOURS") or 18)
    now = dt.datetime.now(dt.timezone.utc)
    items = items if items is not None else fetch(read_feeds())
    titles = used_titles(posted) + list(avoid)
    pool = []
    for it in items:
        why = None
        if not it["date"] or (now - it["date"]).total_seconds() > max_age * 3600:
            why = "old or undated"
        elif FILLER_TITLE.search(it["title"]):
            why = "filler"
        elif it["category"] in CATEGORY_WORDS and not CATEGORY_WORDS[it["category"]].search(it["title"]):
            why = f"not really {it['category']}"
        elif it["url"] in " ".join(m.get("caption") or "" for m in posted or []) or \
                any(similar(it["title"], u) for u in titles):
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
        it["score"] = (3 * it["coverage"] + (7 if it["category"] == prefer else 0)
                       + (2 if NEWS_TOPICS.search(it["title"]) else 0) + max(0, 6 - age_h / 3)
                       + (1 if len(it["summary"]) > 200 else 0))
    pool.sort(key=lambda x: -x["score"])
    for it in pool[:5]:
        log(f"[rank] {it['score']:.1f} {it['category']:7} {it['outlet']}: {it['title'][:80]}")
    return pool


def pick(prefer, max_age_hours=None, log=print, items=None, posted=None):
    """Return the best fresh story, preferring category `prefer`, or None."""
    pool = [s for s in rank(prefer, max_age_hours, log, items, posted) if s["category"] != "world"]
    return pool[0] if pool else None  # world news is only for the 8 PM carousel
