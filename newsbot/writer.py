"""Write an image post's text from the full article with a free AI model (Groq), or from the feed.

Returns {"kicker", "headline", "sub", "body", "photo_query", "tags", "ai"}.

* GROQ_API_KEY set: the article page is read and the model writes the text in its own words.
  ANTHROPIC_API_KEY can be used instead (paid). GROQ_MODEL picks the model (default openai/gpt-oss-120b).
* Any number in the AI's text that isn't in the article or feed is a red flag: the answer is
  rejected and the model is asked once more; if that fails too, the feed text is used.
* Without a key, or if the AI fails, the feed's own title and excerpt are used.
"""
import html, json, os, re, time, urllib.error, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; DuniyaDaily/1.0; +https://github.com/Ritesh30588/duniya-daily)"}
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
CATEGORY_KICKER = {"tech": "TECH NEWS", "ai": "AI UPDATE", "india": "INDIA NEWS", "markets": "MARKET WATCH"}
CATEGORY_TAG = {"tech": "TECH", "ai": "AI", "india": "INDIA", "markets": "MARKETS"}
CATEGORY_PHOTO = {"tech": "technology office", "ai": "artificial intelligence computer",
                  "india": "india city", "markets": "stock market screen"}
CATEGORY_TAGS = {"tech": "#TechNews #Technology #BigTech #Innovation",
                 "ai": "#AINews #ArtificialIntelligence #GenAI #FutureOfWork",
                 "india": "#IndiaNews #India #Bharat #NewsUpdate",
                 "markets": "#StockMarket #Sensex #Nifty #Economy"}

PROMPT = """You write one Instagram news post for Duniya Daily, an account for Indian readers about tech, AI, India and global markets.
Use ONLY facts in the article below. Neutral wording, no opinion, no investment advice, no emojis.
Every number you write must appear in the article. If unsure about a number, leave it out.

Return JSON with these keys:
"kicker": 2-5 words, UPPERCASE, a catchy label (e.g. "AI PRICE WAR").
"headline": 9-14 words, Title Case. Put the key number or name in [square brackets] (shown in orange), at most 2 bracketed parts.
"sub": one sentence, at most 18 words: context or why it matters for India.
"body": 3-5 short plain-text paragraphs (max 900 characters total) telling the full story for the caption.
"photo_query": 2-4 words for a generic stock photo (a place, object or scene; never a person's name, never a logo).
"tags": exactly 4 hashtags in one string, e.g. "#AI #OpenAI #Tech #India".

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


def check(out, source):
    for k in ("kicker", "headline", "sub", "body", "photo_query", "tags"):
        if not isinstance(out.get(k), str) or not out[k].strip():
            return f"missing {k}"
    allowed = numbers(source)
    bad = numbers(" ".join(out[k] for k in ("kicker", "headline", "sub", "body"))) - allowed
    # Years and small counts (often written as words in the article) are fine.
    bad = {n for n in bad if not (len(n) == 4 and n.startswith("20")) and not (n.isdigit() and int(n) <= 10)}
    if bad:
        return f"numbers not in the article: {', '.join(sorted(bad))}"
    if out["headline"].count("[") > 2:
        return "more than 2 bracketed parts"
    return None


def shorten_words(text, n):
    w = text.split()
    return text if len(w) <= n else " ".join(w[:n]).rstrip(",;:") + "…"


def from_feed(story):
    cat = story["category"]
    first = re.split(r"(?<=[.!?])\s", story["summary"] or story["title"])[0]
    return {"kicker": CATEGORY_KICKER.get(cat, "TOP STORY"), "headline": shorten_words(story["title"], 16),
            "sub": shorten_words(first, 18) if first != story["title"] else "",
            "body": story["summary"][:900] or story["title"], "photo_query": CATEGORY_PHOTO.get(cat, "city skyline"),
            "tags": CATEGORY_TAGS.get(cat, "#News #India #World #Update"), "ai": False}


def write(story):
    article = article_text(story["url"])
    source = f"{story['title']}\n{story['summary']}\n{article}"
    if len(article) < 600:
        article = f"{story['summary']}"
    if not (os.environ.get("GROQ_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")) or len(article) < 150:
        return from_feed(story)
    prompt = PROMPT.format(outlet=story["outlet"], title=story["title"], article=article)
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
            out["headline"] = shorten_words(out["headline"], 16)
            out["sub"] = shorten_words(out["sub"], 20)
            out["kicker"] = shorten_words(out["kicker"].upper(), 5)
            out["body"] = out["body"].strip()[:1200]
            out["tags"] = " ".join(re.findall(r"#\w+", out["tags"])[:4])
            out["ai"] = True
            return out
        print(f"[writer] answer {attempt} rejected: {problem}")
        prompt += f"\n\nYour last answer was rejected ({problem}). Use only numbers that are in the article."
    print("[writer] using the feed text")
    return from_feed(story)
