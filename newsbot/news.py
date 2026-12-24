"""Read the feeds in feeds.txt, drop filler, rank the rest and pick a fresh story.

A story is skipped if it is older than MAX_AGE_HOURS (default 18), is a deal, gift guide,
review, how-to, question, opinion or live blog, or is already in a post of the last 3 days.
"Already used" is read from the account's own recent captions on Instagram, so no history is stored.
Ranking: freshness, how many outlets carry the same story, the slot's preferred category,
and topics such as launches, AI, results, deals, regulation, security and markets.
The people (4 PM) and wonder (1 PM) categories are used only in their own slots.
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
    r"why (?:we|i|tech|your|this|it)|made us|year in review|of the year|news wrap|morning wrap|evening wrap|news digest|top headlines|sponsored|partner content|photos:|in pictures|watch:|video:)\b|\?$", re.I)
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
CATEGORY_WORDS["people"] = re.compile(
    r"\b(man|woman|men|women|boy|girl|student|students|teacher|farmer|farmers|mother|father|son|daughter|couple|"
    r"family|families|village|villagers|villager|driver|worker|workers|vendor|doctor|nurse|soldier|jawan|constable|"
    r"passenger|passengers|commuter|commuters|resident|residents|neighbours|techie|engineer|labourer|widow|orphan|"
    r"he|she|his|her|parents|kids|girls|boys|children|school|schools|grandmother|grandfather|"
    r"\d+-year-old|rescued|rescues|saves|saved|helps|honest|viral|topper|upsc|neet|jee|traffic|pothole|potholes)\b", re.I)
CATEGORY_WORDS["wonder"] = re.compile(
    r"\b(animal|animals|wildlife|elephant|elephants|tiger|tigers|lion|lions|leopard|cheetah|cheetahs|bear|bears|"
    r"whale|whales|shark|dolphin|bird|birds|snake|dog|dogs|cat|cats|species|dinosaur|dinosaurs|fossil|fossils|"
    r"skeleton|skeletons|ancient|archaeologist|archaeologists|archaeological|tomb|excavation|\d[\d,]*-year-old|"
    r"discover|discovers|discovered|discovery|scientists|astronomers|space|nasa|isro|moon|mars|planet|asteroid|comet|"
    r"telescope|galaxy|ocean|sea|volcano|glacier|forest|river|earth|climate|rare|mystery|mysterious)\b", re.I)
# Everyday-people and nature/history/science stories fill two slots a day. They come only from
# their own feeds, and never include unverified viral claims, sexual violence, suicide or religious conflict.
SPECIAL = ("people", "wonder")
SPECIAL_MAX_AGE_HOURS = 48
NOT_SPECIAL = re.compile(
    r"\b(rape|raped|gang-?rape|molest\w*|sexual\w*|porn\w*|suicide|hangs? (?:self|himself|herself)|communal|riots?|"
    r"lynch\w*|behead\w*|hindus?|muslims?|christians?|sikhs?|islam\w*|sanatan\w*|conversion|love jihad|mosque|masjid|"
    r"mandir|blasphemy|caste|dalit|terror\w*|unverified|unconfirmed|rumou?rs?|claims? viral|bjp|congress|aap|tmc|polls?|"
    r"election|elections)\b", re.I)
# Heart-warming, surprising or brave stories beat routine city notices in the people slot.
MOVING = re.compile(
    r"\b(rescue[sd]?|saves?|saved|helps?|helped|honest|returns?|returned|built|builds|turns?|turned|walks?|walked|"
    r"quits?|refuses|refused|dream|dreams|changing|lives|losing|lost|gives?|gave|earns?|earning|first|youngest|oldest|"
    r"alone|bravery|brave|kindness|surprises?|reunited?|reunites|teaching|teaches|inspir\w*)\b", re.I)
ROUTINE = re.compile(
    r"\b(association|hc|high court|supreme court|court|minister|imprisonment|jail|arrested|accused|held|booked|police|"
    r"murder|killed|kills|dies|dead|protest\w*|demands?|scheme|govt|government|collector|collectorate|inadequate|"
    r"wrap|fir|probe|petition)\b", re.I)
# A named person's statement: these start conversations, so they rank a little higher.
STATEMENT = re.compile(r"\b(says|said|warns|calls|urges|vows|slams|responds|reacts|admits|reveals|tells)\b|[A-Z]\w+: ['‘\"“]")
WORD = re.compile(r"[a-z0-9]+")
STOP = set("a an the of to in on for and or with by from at as is are was were be has have its it this that new "
           "says said after over into up out amid than more will can could may about".split())


def tokens(text):
    return {w for w in WORD.findall(text.lower()) if w not in STOP and len(w) > 2}


def similar(a, b, cut=0.5):
    ta, tb = tokens(a), tokens(b)
    return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= cut


def same_story(a, b):
    """True if two picked stories are the same event, even when the outlets word it differently.

    a, b: lists of headlines for each story (the outlet's title and the headline we wrote)."""
    return any(similar(x, y, 0.4) for x in a for y in b if x and y)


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
             "thequint.com": "The Quint", "trak.in": "Trak.in",
             "thebetterindia.com": "The Better India", "livescience.com": "Live Science",
             "smithsonianmag.com": "Smithsonian Magazine", "sciencedaily.com": "ScienceDaily"}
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
        special = it["category"] in SPECIAL
        if special and it["category"] != prefer:
            continue  # only for their own slot
        limit = max(max_age, SPECIAL_MAX_AGE_HOURS) if special else max_age
        if not it["date"] or (now - it["date"]).total_seconds() > limit * 3600:
            why = "old or undated"
        elif FILLER_TITLE.search(it["title"]):
            why = "filler"
        elif special and NOT_SPECIAL.search(it["title"] + " " + it["summary"][:300]):
            why = "sensitive or unverified"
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
                       + (1 if len(it["summary"]) > 200 else 0)
                       + (2 if STATEMENT.search(it["title"]) else 0))
        if it["category"] == "people":
            it["score"] += (4 if MOVING.search(it["title"]) else 0) - (6 if ROUTINE.search(it["title"]) else 0)
    # In their own slot, a people or wonder story always comes before the usual news.
    pool.sort(key=lambda x: (prefer in SPECIAL and x["category"] != prefer, -x["score"]))
    for it in pool[:5]:
        log(f"[rank] {it['score']:.1f} {it['category']:7} {it['outlet']}: {it['title'][:80]}")
    return pool


def candidates(prefer, max_age_hours=None, log=print, items=None, posted=None):
    """Fresh stories for an image post, best first, preferring category `prefer`."""
    return [s for s in rank(prefer, max_age_hours, log, items, posted)
            if s["category"] != "world"]  # world news is only for the 8 PM carousel
