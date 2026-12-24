"""Write an image post's text from the full article with a free AI model (Groq), or from the feed.

Returns {"kicker", "headline", "sub", "body", "photo_query", "tags", "hook", "question", "keywords", "ai"}.

Hashtags: big news pages use few, story-specific tags (names, companies, places, events), so "tags" holds
up to 3 of those plus #DuniyaDaily; generic tags such as #News, #India or #StockMarket are dropped.
"keywords" is a plain keyword line for Instagram search, "hook" the caption's first line and
"question" the line that asks readers to comment.

* GROQ_API_KEY set: the article page is read and the model writes the text in its own words.
  ANTHROPIC_API_KEY can be used instead (paid). GROQ_MODEL picks the model (default openai/gpt-oss-120b).
* Any number in the AI's text that isn't in the article or feed is a red flag: the answer is
  rejected and the model is asked once more; if that fails too, the feed text is used.
* Without a key, or if the AI fails, the feed's own title and excerpt are used.
"""
import datetime as dt, html, json, os, re, time, urllib.error, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; DuniyaDaily/1.0; +https://github.com/Ritesh30588/duniya-daily)"}
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
CATEGORY_KICKER = {"tech": "TECH NEWS", "ai": "AI UPDATE", "india": "INDIA NEWS", "markets": "MARKET WATCH",
                   "people": "REAL INDIA", "wonder": "WORLD OF WONDER"}
CATEGORY_TAG = {"tech": "TECH", "ai": "AI", "india": "INDIA", "markets": "MARKETS",
                "people": "PEOPLE", "wonder": "WONDER"}
CATEGORY_PHOTO = {"tech": "technology office", "ai": "artificial intelligence computer",
                  "india": "india city", "markets": "stock market screen",
                  "people": "india street people", "wonder": "nature landscape"}
# One mid-size tag per category, used only when the story gives fewer than 3 specific tags.
CATEGORY_HASHTAG = {"tech": "#TechNews", "ai": "#AINews", "india": "#IndiaNews", "markets": "#MarketNews",
                    "world": "#WorldNews", "people": "#IndianStories", "wonder": "#NatureAndScience"}
# Tags so big that a post is buried in them at once.
GENERIC_TAGS = {"news", "india", "bharat", "world", "tech", "technology", "ai", "health", "update", "newsupdate",
                "breakingnews", "latestnews", "trending", "viral", "explore", "stockmarket", "economy", "business",
                "innovation", "bigtech", "artificialintelligence", "genai", "futureofwork", "sensex", "nifty",
                "finance", "science", "politics", "duniyadaily"}
STOP_TITLE = {"The", "A", "An", "And", "Of", "In", "On", "For", "To", "With", "After", "As", "At", "By", "From",
              "Is", "Are", "Its", "New", "Says", "Why", "How", "What", "Who", "Will", "Can", "Over", "Into", "Amid"}

PROMPT = """You write one Instagram news post for Duniya Daily, an account for Indian readers about tech, AI, India, people, nature and global markets.
Use ONLY facts in the article below. Neutral wording, no opinion, no investment advice, no emojis (except in "hook").
Every number you write must appear in the article. If unsure about a number, leave it out.
Today is {today}. Write a year only if the article itself gives that year for that date; if the article says just "10 July", write just "10 July". Never guess a year.
Never invent feelings, motives or details. If the article says something is claimed or alleged, say so.
If the story is about what a named person said, name that person in the headline. Use quotation marks only around words copied exactly from the article.

Return JSON with these keys:
"kicker": 3-5 words, UPPERCASE, a short hook that makes a reader feel something or get curious, true to the article (e.g. "FARMER REFUSES TO SELL", "41 ELEPHANTS FOUND DEAD", "AI PRICE WAR BEGINS"). Not a dull label like "TRADE UPDATE", no insult, nothing against a religion or community.
"headline": 9-14 words, Title Case, a complete statement (never cut off, never ending with a bare year). Put the key number or name in [square brackets] (shown in orange), at most 2 bracketed parts.
"sub": one sentence, at most 18 words: the most interesting extra fact from the article. Mention India only if the article does.
"body": 3-5 short plain-text paragraphs (max 900 characters total) telling the full story for the caption.
"photo_query": 2-4 words for a generic stock photo (a place, object or scene; never a person's name, never a logo).
"hook": the caption's first line, at most 14 words, starting with 1 or 2 fitting emojis, written to make a reader stop scrolling (e.g. "🤖⚡ OpenAI just made its fastest model free for everyone"). Factual, no clickbait, no question.
"question": one simple question with two clear sides that anyone can answer from their own life, at most 12 words (e.g. "Right decision or too harsh?", "Would you take this job: yes or no?"). Neutral, never about a religion or community, not about industry impact.
"keywords": 4-6 search keywords separated by commas: the people, companies, places and topic of the story (e.g. "OpenAI, GPT-6, AI model launch, ChatGPT").
"tags": exactly 3 specific hashtags in one string: the company, person, product, place or event of THIS story, e.g. "#OpenAI #SamAltman #ChatGPT". Never generic tags like #News #India #Tech #AI #Health #StockMarket #Trending.

Outlet: {outlet}
Title: {title}
Article:
{article}"""


PAGE_IMAGE = {}  # article URL -> its og:image, read while fetching the article


def og_image(page):
    for pat in (r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
                r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)'):
        m = re.search(pat, page, re.I)
        if m and m.group(1).startswith("http"):
            return html.unescape(m.group(1))
    return ""


def article_text(url, limit=6000):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            page = r.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"[writer] could not read the article: {e}")
        return ""
    PAGE_IMAGE[url] = og_image(page)
    if re.search(r'"isAccessibleForFree"\s*:\s*"?false', page):
        print("[writer] paywalled page; using the feed text")
        return ""
    page = re.sub(r"(?is)<(script|style|nav|header|footer|aside|form|noscript)[^>]*>.*?</\1>", " ", page)
    paras = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p))).strip()
             for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", page)]
    text = "\n".join(p for p in paras if len(p) > 60)
    return text[:limit]


def call_ai(prompt):
    if os.environ.get("GROQ_API_KEY"):
        url, key = "https://api.groq.com/openai/v1/chat/completions", os.environ["GROQ_API_KEY"]
        body = {"model": os.environ.get("GROQ_MODEL") or "openai/gpt-oss-120b", "temperature": 0.3,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json", **UA})
        # The free plan allows only a few thousand tokens a minute: wait and retry when it says so.
        for i in range(6):
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    return json.load(r)["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                if e.code != 429 or i == 5:
                    raise
                wait = min(90, float(e.headers.get("retry-after") or 20) + 2)
                print(f"[writer] Groq rate limit; waiting {wait:.0f}s")
                time.sleep(wait)
                req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
                    "Authorization": f"Bearer {key}", "Content-Type": "application/json", **UA})
    if os.environ.get("ANTHROPIC_API_KEY"):
        body = {"model": os.environ.get("ANTHROPIC_MODEL") or "claude-haiku-5-5", "max_tokens": 1500,
                "messages": [{"role": "user", "content": prompt + "\n\nReply with the JSON object only."}]}
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
            "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)["content"][0]["text"]
    return None


def numbers(text):
    out = set()
    for n in NUM.findall(text):
        n = n.replace(",", "").rstrip(".")
        out.update({n, n.split(".")[0]})  # "3,657.20" in the article also allows "3657"
    return out


MONTHS = "January February March April May June July August September October November December".split()
MONTH_YEAR = re.compile(r"\b(" + "|".join(m[:3] + (f"(?:{m[3:]})?" if m[3:] else "") for m in MONTHS)
                        + r")\.?,?\s+(?:\d{1,2}(?:st|nd|rd|th)?,?\s+)?((?:19|20)\d\d)\b", re.I)
YEAR = re.compile(r"\b(?:19|20)\d\d\b")
QUOTE = re.compile(r"[\"“]([^\"“”]{12,})[\"”]")


def month_years(text):
    return {(m.group(1)[:3].lower(), m.group(2)) for m in MONTH_YEAR.finditer(text)}


def plain_words(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower().replace("’", "'").replace("'", "")))


def check_dates(text, source):
    """A year the article doesn't give is a guess, e.g. "July 2026" for an article that says "10 July"."""
    bad = set(YEAR.findall(text)) - set(YEAR.findall(source))
    if bad:
        return f"years not in the article: {', '.join(sorted(bad))}; leave the year out"
    bad = month_years(text) - month_years(source)
    if bad:
        return "dates not in the article: " + ", ".join(f"{m.title()} {y}" for m, y in sorted(bad)) + "; leave the year out"
    return None


def check(out, source):
    for k in ("kicker", "headline", "sub", "body", "photo_query", "tags"):
        if not isinstance(out.get(k), str) or not out[k].strip():
            return f"missing {k}"
    allowed = numbers(source)
    bad = numbers(" ".join(str(out.get(k) or "") for k in ("kicker", "headline", "sub", "body", "hook"))) - allowed
    # Years and small counts (often written as words in the article) are fine.
    bad = {n for n in bad if not (len(n) == 4 and n.startswith("20")) and not (n.isdigit() and int(n) <= 10)}
    if bad:
        return f"numbers not in the article: {', '.join(sorted(bad))}"
    written = "\n".join(str(out.get(k) or "") for k in ("kicker", "headline", "sub", "body", "hook"))
    problem = check_dates(written.replace("[", "").replace("]", ""), source)
    if problem:
        return problem
    known = plain_words(source)
    for q in QUOTE.findall(written.replace("[", "").replace("]", "")):
        if plain_words(q) not in known:
            return f'quote not in the article: "{q[:60]}"'
    if out["headline"].count("[") > 2:
        return "more than 2 bracketed parts"
    return None


def tidy_headline(text):
    """Drop a bare year stuck on the end ("... Abstract Reasoning 2026"), keep "... in 2026"."""
    m = re.search(r"\s(\w+)\s+\[?(?:19|20)\d\d\]?\W*$", text)
    if m and m.group(1).lower() not in ("in", "of", "by", "since", "for", "until", "till", "from", "to", "year"):
        text = text[:m.end(1)]
    return text


def shorten_words(text, n):
    w = text.split()
    return text if len(w) <= n else " ".join(w[:n]).rstrip(",;:") + "…"


def from_feed(story):
    cat = story["category"]
    first = re.split(r"(?<=[.!?])\s", story["summary"] or story["title"])[0]
    return {"kicker": CATEGORY_KICKER.get(cat, "TOP STORY"), "headline": shorten_words(story["title"], 16),
            "sub": shorten_words(first, 18) if first != story["title"] else "",
            "body": story["summary"][:900] or story["title"], "photo_query": CATEGORY_PHOTO.get(cat, "city skyline"),
            "tags": "", "hook": "", "question": "", "keywords": "", "ai": False}


def specific_tags(text):
    """The story's specific hashtags from the AI's answer, without generic ones."""
    out = []
    for t in re.findall(r"#(\w+)", text or ""):
        if t.lower() not in GENERIC_TAGS and t.lower() not in (o[1:].lower() for o in out):
            out.append("#" + t)
    return out


def title_names(title):
    """The names in a headline (runs of capitalised words), for the feed fallback."""
    words = re.findall(r"[A-Za-z][\w'-]*", title)
    if words and sum(w[0].isupper() for w in words) > 0.6 * len(words):
        return []  # Title Case: capitals don't mark names
    names = []
    for run in re.findall(r"(?:[A-Z][\w'-]*\s?){1,2}", title):
        name = " ".join(w.strip("'") for w in run.split() if w not in STOP_TITLE)
        if len(name) > 2 and not name.isdigit() and name not in names:
            names.append(name)
    return names


def title_tags(title):
    return specific_tags(" ".join("#" + re.sub(r"\W", "", n) for n in title_names(title)))


def clean_keywords(text):
    if isinstance(text, list):
        text = ", ".join(map(str, text))
    words = [w.strip(" .#[]") for w in str(text or "").replace("\n", ",").split(",")]
    return ", ".join(dict.fromkeys(w for w in words if w))[:200]


def hashtags(text, story):
    """At most 3 specific tags, filled with the category's tag, then #DuniyaDaily: 4 at most."""
    tags = (specific_tags(text["tags"]) or title_tags(story["title"]))[:3]
    if len(tags) < 3 and CATEGORY_HASHTAG.get(story["category"]):
        tags.append(CATEGORY_HASHTAG[story["category"]])
    return " ".join(tags + ["#DuniyaDaily"])


def write(story):
    out = _write(story)
    out["tags"] = hashtags(out, story)
    if not out.get("keywords"):
        out["keywords"] = clean_keywords(", ".join(title_names(story["title"])))
    return out


def _write(story):
    article = article_text(story["url"])
    source = f"{story['title']}\n{story['summary']}\n{article}"
    if len(article) < 600:
        article = f"{story['summary']}"
    if not (os.environ.get("GROQ_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")) or len(article) < 150:
        return from_feed(story)
    prompt = PROMPT.format(outlet=story["outlet"], title=story["title"], article=article,
                           today=f"{dt.date.today():%d %B %Y}")
    for attempt in (1, 2):
        try:
            raw = call_ai(prompt)
            m = re.search(r"\{.*\}", raw or "", re.S)
            out = json.loads(m.group(0)) if m else {}
        except Exception as e:
            print(f"[writer] AI call {attempt} failed: {e}")
            continue
        problem = check(out, source)
        if not problem:
            out["headline"] = tidy_headline(shorten_words(out["headline"], 16))
            out["sub"] = shorten_words(out["sub"], 20)
            out["kicker"] = shorten_words(out["kicker"].upper(), 5)
            out["body"] = out["body"].strip()[:1200]
            out["hook"] = shorten_words(str(out.get("hook") or "").strip().split("\n")[0], 16)
            out["question"] = shorten_words(str(out.get("question") or "").strip().split("\n")[0], 14)
            out["keywords"] = clean_keywords(out.get("keywords"))
            out["ai"] = True
            return out
        print(f"[writer] answer {attempt} rejected: {problem}")
        prompt += f"\n\nYour last answer was rejected ({problem}). Use only numbers, dates and quotes that are in the article."
    print("[writer] using the feed text")
    return from_feed(story)
