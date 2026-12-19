"""Build the 8 PM carousel: news feeds + free AI (Groq) + free-licence photos. No Claude needed.

Picks 9 stories from the last 24 hours: 2 tech, 2 AI, 2 India, 2 global markets and 1 world
(a category short of news is filled from the best of the rest). Stories carried by 2 or more
outlets rank first; a story from one outlet is used only when there aren't enough.
Works in a temporary folder: post.json, img/<key>.jpg and slides/ (rendered by generator/render.py).
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from newsbot import news, writer, photos  # noqa: E402

QUOTA = [("tech", 2), ("ai", 2), ("india", 2), ("markets", 2), ("world", 1)]
TAG = {"tech": "TECH", "ai": "AI", "india": "INDIA", "markets": "MARKETS", "world": "WORLD"}
DAY_TAGS = {"tech": "#TechNews", "ai": "#AINews", "india": "#IndiaNews", "markets": "#StockMarket", "world": "#WorldNews"}
NUMS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]


def choose(pool):
    multi = [s for s in pool if s.get("coverage", 0) >= 1]
    single = [s for s in pool if s.get("coverage", 0) < 1]
    chosen = []

    def take(cands, cat, n):
        for s in cands:
            if n <= 0:
                return n
            if (cat is None or s["category"] == cat) and s not in chosen \
                    and not any(news.similar(s["title"], c["title"], 0.45) for c in chosen):
                chosen.append(s); n -= 1
        return n

    for cat, n in QUOTA:
        n = take(multi, cat, n)
        take(single, cat, n)
    take(multi, None, 9 - len(chosen))
    take(single, None, 9 - len(chosen))
    order = {c: i for i, (c, _) in enumerate(QUOTA)}
    # The biggest story leads (it becomes the cover); the rest follow by category.
    lead = max(chosen, key=lambda s: s["score"]) if chosen else None
    rest = sorted([s for s in chosen if s is not lead], key=lambda s: (order.get(s["category"], 9), -s["score"]))
    return ([lead] if lead else []) + rest


def placeholder(dest, label):
    """A navy picture with a globe, when no photo was found."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1600, 1000), (14, 26, 51)); d = ImageDraw.Draw(im)
    for r in range(80, 900, 70):
        d.ellipse((800 - r, 500 - r, 800 + r, 500 + r), outline=(30, 44, 74), width=3)
    d.ellipse((620, 320, 980, 680), outline=(245, 165, 36), width=18)
    d.ellipse((730, 320, 870, 680), outline=(245, 165, 36), width=14)
    d.line((620, 500, 980, 500), fill=(245, 165, 36), width=14)
    im.save(dest, "JPEG", quality=90)


def key_for(story, used):
    words = [w for w in re.findall(r"[a-z]+", story["title"].lower()) if w not in news.STOP and len(w) > 3]
    base = (words[0] if words else story["category"])[:12]
    k, i = base, 2
    while k in used:
        k = f"{base}{i}"; i += 1
    used.add(k)
    return k


def build(folder, date, items=None, posted=None):
    """Returns (slide paths, caption, stories)."""
    img_dir = os.path.join(folder, "img")
    os.makedirs(img_dir, exist_ok=True)
    # Only the last 3 days' carousels count as "used": the day's image posts may be in the top 9.
    carousels = [m for m in posted or [] if m.get("media_type") == "CAROUSEL_ALBUM"]
    pool = news.rank(None, max_age_hours=os.environ.get("CAROUSEL_MAX_AGE_HOURS", 24), items=items, posted=carousels)
    picked = choose(pool)
    if len(picked) < 8:
        raise SystemExit(f"Only {len(picked)} usable stories; no carousel today.")
    stories, photos_map, keys, credits = [], {}, set(), []
    for st in picked:
        print(f"[story] {st['category']:7} cov={st.get('coverage', 0)} {st['outlet']}: {st['title'][:80]}")
        text = writer.write(st)
        key = key_for(st, keys)
        got = photos.find(text["photo_query"], os.path.join(img_dir, f"{key}.jpg"),
                          writer.CATEGORY_PHOTO.get(st["category"], "city skyline"))
        if got:
            photos_map[key] = got[2]
            if got[1]:
                credits.append(got[1].replace("Photo: ", ""))
        else:
            placeholder(os.path.join(img_dir, f"{key}.jpg"), st["category"])
            photos_map[key] = "generated"
        others = st.get("others", [])
        outlets = [st["outlet"]] + [o["outlet"] for o in others if o["outlet"] != st["outlet"]]
        outlets = list(dict.fromkeys(outlets))[:2]
        stories.append({"key": key, "kicker": text["kicker"], "tag": TAG.get(st["category"], "NEWS"),
                        "headline": text["headline"], "sub": text["sub"] or "",
                        "sources": ", ".join(outlets), "source_urls": [st["url"]] + [o["url"] for o in others[:1]],
                        "tags": text["tags"], "line": text.get("line") or text["sub"] or text["headline"],
                        "category": st["category"], "ai": text["ai"]})
    lead = stories[0]
    cats = [s["category"] for s in stories]
    tags = list(dict.fromkeys(DAY_TAGS[c] for c in sorted(set(cats), key=lambda c: -cats.count(c)) if c in DAY_TAGS))[:4]
    kickers = list(dict.fromkeys(s["kicker"].capitalize() for s in stories[:3] if s["ai"]))
    hook = ", ".join(kickers) if len(kickers) == 3 else writer.shorten_words(
        lead["headline"].replace("[", "").replace("]", ""), 10).rstrip("…")
    lines = [f"{hook} 👀 Here are today's {len(stories)} biggest stories 🌍👇", ""]
    for n, s in enumerate(stories):
        lines.append(f"{NUMS[n]} {s['headline'].replace('[', '').replace(']', '')}.")
    outlets = list(dict.fromkeys(o.strip() for s in stories for o in s["sources"].split(",")))
    lines += ["", "💬 Which story surprised you most? Tell us in the comments.",
              "🔖 Save this so you're up to date, and share it with a friend who never reads the news.",
              "➕ Follow @theduniyadaily for the day's top tech, AI, India and markets news every evening at 8 PM.", "",
              f"Sources: {', '.join(outlets[:8])}{' and others' if len(outlets) > 8 else ''} (named on each slide).",
              ("Photos: free licence (Pixabay / Wikimedia Commons). " if any(v != "generated" for v in photos_map.values()) else "")
              + "Made with AI assistance.", ""] + ([f"Photo credits: {'; '.join(credits)}.", ""] if credits else []) + [
              " ".join(tags + ["#DuniyaDaily"])]
    post = {"date": date, "built_by": "github-actions", "photos": photos_map,
            "cover": {"background": lead["key"], "circles": [s["key"] for s in stories[1:7]]},
            "stories": [{k: v for k, v in s.items() if k not in ("line", "category", "ai")} for s in stories],
            "caption": "\n".join(lines)}
    path = os.path.join(folder, "post.json")
    json.dump(post, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    render(folder, post)
    slides = sorted(os.path.join(folder, "slides", f) for f in os.listdir(os.path.join(folder, "slides")))
    print(f"Carousel ready: {len(slides)} slides")
    return slides, post["caption"], post["stories"]


def render(folder, post):
    """Render; if a story is too long, shorten its sub, then its headline, and try again."""
    for _ in range(12):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "generator", "render.py"), folder],
                           capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode == 0:
            return
        m = re.search(r"\((\w+)\) is too long", r.stderr + r.stdout)
        if not m:
            raise SystemExit(r.stderr)
        st = next(s for s in post["stories"] if s["key"] == m.group(1))
        if len(st["sub"].split()) > 8:
            st["sub"] = writer.shorten_words(st["sub"].rstrip("…"), len(st["sub"].split()) - 4)
        else:
            st["headline"] = writer.shorten_words(st["headline"].rstrip("…"), len(st["headline"].split()) - 2)
        json.dump(post, open(os.path.join(folder, "post.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    raise SystemExit("Could not fit the slides.")
