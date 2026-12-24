"""Make one post and publish it straight to Instagram. Nothing is saved anywhere.

  python scripts/run.py post --slot 1000    # image post (slots 1000, 1130, 1300, 1430, 1600, 1800)
  python scripts/run.py carousel            # the 8 PM carousel (9 stories)
  python scripts/run.py reel                # 30-second Reel from today's carousel (by hand only, not in the schedule)
  python scripts/run.py stories             # yesterday's image posts as Stories
  add --dry-run to make the files without posting, --out DIR to keep them there

Each run works in a temporary folder. To publish, the images get a temporary public link
(newsbot/hosting.py) that is deleted right after. "Already posted" and "yesterday's posts"
are read from the Instagram account itself, so no history is kept.
Posting needs PUBLISH_ENABLED=true; otherwise every run is a dry run.
"""
import argparse, datetime as dt, io, json, os, re, shutil, sys, tempfile, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "generator"))
from newsbot import news, writer, photos, single, carousel, ig  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
HANDLE = "@theduniyadaily"
SLOTS = {"1000": "markets", "1130": "tech", "1300": "wonder", "1430": "ai", "1600": "people",
         "1800": "india"}   # preferred news per slot
NO_SHORT = ("1130", "1430")  # no YouTube Short for these, to stay inside YouTube's daily upload limit
AT = {"1000": "10:00", "1130": "11:30", "1300": "13:00", "1430": "14:30", "1600": "16:00", "1800": "18:00",
      "carousel": "20:00", "reel": "21:30", "stories": "10:00"}
LABEL = {"tech": "TECH", "ai": "AI", "india": "INDIA", "markets": "MARKETS", "world": "WORLD",
         "people": "PEOPLE", "wonder": "WONDER"}
# The YouTube Shorts workflow only knows the older categories.
SHORT_CATEGORY = {"people": "india", "wonder": "world"}
LATE_LIMIT = 90 * 60


def now():
    return dt.datetime.now(IST)


def wait_for(hhmm, waiting):
    """Sleep until the slot time today; return False if we are more than 90 minutes late."""
    if not waiting:
        return True
    h, m = map(int, hhmm.split(":"))
    target = now().replace(hour=h, minute=m, second=0, microsecond=0)
    delta = (target - now()).total_seconds()
    if delta > 0:
        print(f"Waiting {int(delta)}s for {hhmm} IST")
        time.sleep(delta)
    elif -delta > LATE_LIMIT:
        print(f"More than 90 minutes late for {hhmm}; skipping this slot.")
        return False
    return True


def posted_recent(days=3):
    if not ig.enabled():
        print("[ig] no token: can't check what's already posted")
        return []
    return ig.recent(days)


def fit(text, limit=2200):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind(".\n"))
    return cut[:end + 1] if end > limit * 0.6 else cut[:limit - 1] + "…"


def publish(kind, files, do, *args):
    """Host the images for a few minutes, publish, delete the hosted copies."""
    if not do:
        print(f"Dry run: {kind} not posted. Caption:\n{args[-1] if args else ''}")
        return
    from newsbot.hosting import TempHost
    with TempHost([f for f in files if f.endswith(".jpg")]) as host:
        if kind == "image":
            ig.image(host.url(files[0]), *args)
        elif kind == "carousel":
            ig.carousel([host.url(f) for f in files], *args)
        elif kind == "reel":
            ig.reel(args[0], host.url(files[0]), args[1])
        elif kind == "stories":
            import stories
            for f in files:
                try:
                    ig.story(host.url(f), mention=(HANDLE[1:], *stories.BUTTON))
                except SystemExit as e:
                    print(f"Story {os.path.basename(f)} failed: {e}")


YT_REPO = os.environ.get("YT_SHORTS_REPO") or "Ritesh30588/duniya-daily-youtube"


def trigger_short(story_url, source, title, category):
    """Start the YouTube Shorts workflow for this story after it goes live on Instagram."""
    token = os.environ.get("YT_DISPATCH_TOKEN", "").strip()
    if not token:
        print("[shorts] YT_DISPATCH_TOKEN not set; skipping Short trigger"); return
    if not story_url or not story_url.startswith("http"):
        print("[shorts] no article URL; skipping Short trigger"); return
    payload = json.dumps({"ref": "main", "inputs": {
        "story_url": story_url, "story_title": title or "", "story_source": source or "",
        "story_category": category or "",
    }}).encode()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{YT_REPO}/actions/workflows/youtube.yml/dispatches",
        data=payload, method="POST",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "duniya-daily"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"[shorts] YouTube Short started for {source or 'story'}: {story_url} (HTTP {r.status})")
    except Exception as e:
        print(f"[shorts] trigger failed (Instagram post is unaffected): {e}")


OUTLET_FEEDS = {"NDTV": ["https://feeds.feedburner.com/ndtvnews-india-news",
                         "https://feeds.feedburner.com/ndtvnews-top-stories",
                         "https://feeds.feedburner.com/ndtvnews-latest"]}


def story_from_url(url, category, posted):
    """Rebuild a story from a link, e.g. to post it again. Text comes from our earlier post if there is one."""
    key = url.split("?")[0].split("#")[0].rstrip("/")
    title, summary = "", ""
    for m in posted:
        cap = m.get("caption") or ""
        if key in cap:
            parts = [p.strip() for p in cap.split("\n\n")]
            title = parts[0].replace("📰", "").strip()
            summary = parts[1] if len(parts) > 1 else ""
            print(f"[repost] text from our post {m.get('permalink')}")
            break
    # The story's picture from the outlet's RSS feed (works even when the article page blocks GitHub).
    image = ""
    feeds = [(c, f) for c, f in news.read_feeds() if news.outlet(f) == news.outlet(key)] + \
        [("india", f) for f in OUTLET_FEEDS.get(news.outlet(key), [])]
    for it in news.fetch(feeds):
        if it["url"].split("?")[0].split("#")[0].rstrip("/") == key:
            image, title, summary = it["image"], title or it["title"], summary or it["summary"]
            print(f"[repost] found in feed; image: {image[:100]}")
            break
    if not title:
        title = key.rsplit("/", 1)[-1].replace("-", " ").strip()
    return {"category": category or "india", "title": title, "url": key, "summary": summary,
            "outlet": news.outlet(key), "image": image, "time": now()}


def next_theme(posted):
    """The opposite of the newest tile on the profile, so the grid stays a checkerboard whatever was posted last.

    Reads the bottom-left corner of that tile: cream or white is "light", navy is "dark"."""
    if not posted:
        return "light"
    last = max(posted, key=lambda m: m["time"])
    if last.get("media_product_type") == "REELS" or last.get("media_type") == "VIDEO":
        return "light"  # Reel covers are navy
    url = ((last.get("children", {}).get("data") or [{}])[0].get("media_url")) or last.get("media_url")
    try:
        from PIL import Image
        with urllib.request.urlopen(url, timeout=60) as r:
            im = Image.open(io.BytesIO(r.read())).convert("L")
        light = im.getpixel((8, im.height - 8)) > 127
    except Exception as e:
        print(f"[theme] could not read the last tile: {e}")
        today = now().date()
        light = sum(1 for m in posted if m["time"].astimezone(IST).date() == today) % 2 == 1
    print(f"[theme] last tile is {'light' if light else 'dark'}")
    return "dark" if light else "light"


def choose_story(slot, posted):
    """The best story for the slot whose finished text doesn't repeat a recent post: (story, text)."""
    used, thin = news.used_titles(posted), None
    for story in news.candidates(SLOTS[slot], posted=posted)[:5]:
        print(f"[pick] {story['category']} | {story['outlet']} | {story['title']}")
        text = writer.write(story)
        headline = text["headline"].replace("[", "").replace("]", "")
        if any(news.similar(headline, u, 0.6) for u in used):
            print("[repeat] already posted in the last 3 days; trying the next story")
            continue
        if not text["ai"] and len(text["body"]) < 200:  # e.g. a paywalled page with a one-line feed summary
            print("[thin] too little text for a post; trying the next story")
            thin = thin or (story, text)
            continue
        return story, text
    return thin or (None, None)


def make_post(slot, work, do, waiting, url=None, category=None):
    posted = posted_recent()
    if url:
        story = story_from_url(url, category, posted)
        print(f"[pick] {story['category']} | {story['outlet']} | {story['title']}")
        text = writer.write(story)
    else:
        story, text = choose_story(slot, posted)
    if not story:
        print("Not enough fresh news; skipping this slot."); return
    got = photos.for_story(story, text["photo_query"], os.path.join(work, "photo.jpg"),
                           writer.CATEGORY_PHOTO.get(story["category"]))
    theme = next_theme(posted)
    print(f"[card] {text['kicker']} | {text['headline']} | {text['sub']}")
    body, sub = text["body"].strip(), text["sub"].strip()
    card = {"kicker": text["kicker"], "tag": LABEL.get(story["category"], "NEWS"), "headline": text["headline"],
            "sub": sub, "source": story["outlet"], "read_more": len(body) > len(sub) + 120,
            "photo_credit": got[1] if got else ""}
    out = os.path.join(work, "post.jpg")
    single.draw(card, got[0] if got else None, out, theme)
    headline = text["headline"].replace("[", "").replace("]", "")
    # Like the big news pages: a hook first, the story, a question for the comments, a keyword line for
    # Instagram search, and a few specific hashtags last. The article link stays (small, near the end):
    # "already posted" checks read it back from Instagram.
    question = text.get("question") or "What are your thoughts on this?"
    keywords = text.get("keywords") or ""
    hook = text.get("hook") or f"📰 {headline}"
    tail = "\n\n".join(p for p in [
        f"💬 {question.rstrip()} 🤔",
        f"Source: {story['outlet']} · {story['url']}",
        (got[3] + ". " if got and got[3] else "") + ("Written with AI assistance from the source article." if text["ai"]
                                         else "Text from the outlet's summary."),
        f"➕ Follow {HANDLE} for daily tech, AI, India and world stories.",
        f"[{keywords}]" if keywords else "",
        text["tags"]] if p)
    # Trim the story, never the tags at the end.
    caption = f"{hook}\n\n{fit(body, 2200 - len(hook) - len(tail) - 4)}\n\n{tail}"
    open(os.path.join(work, "caption.txt"), "w", encoding="utf-8").write(caption + "\n")
    if url or wait_for(AT[slot], waiting):
        publish("image", [out], do, caption)
        if do and not url and slot not in NO_SHORT:  # a repost already had its Short
            trigger_short(story["url"], story["outlet"], headline,
                          SHORT_CATEGORY.get(story["category"], story["category"]))


def make_carousel(work, do, waiting):
    posted = posted_recent()
    if do and any(m.get("media_type") == "CAROUSEL_ALBUM" and m["time"].astimezone(IST).date() == now().date() for m in posted):
        print("Today's carousel is already posted."); return
    slides, caption, stories = carousel.build(work, now().date().isoformat(), posted=posted,
                                              theme=next_theme(posted))
    if wait_for(AT["carousel"], waiting):
        publish("carousel", slides, do, caption)
        if do:
            # Lead story of the carousel, skipping ones that already got a Short from an image post.
            used_text = " ".join((m.get("caption") or "") for m in posted_recent())
            lead = next((s for s in stories if (s.get("source_urls") or [""])[0]
                         and s["source_urls"][0] not in used_text), None)
            if lead:
                trigger_short(lead["source_urls"][0], lead["sources"].split(",")[0].strip(),
                              lead["headline"].replace("[", "").replace("]", ""), lead["tag"].lower())


def todays_carousel(posted, day):
    for m in posted:
        if m.get("media_type") == "CAROUSEL_ALBUM" and m["time"].astimezone(IST).date() == day:
            return m
    return None


def download(url, dest):
    with urllib.request.urlopen(url, timeout=60) as r:
        open(dest, "wb").write(r.read())
    return dest


def make_reel(work, do, waiting, music=True):
    import reel
    posted = posted_recent(30)
    if any(m.get("media_product_type") == "REELS" and m["time"].astimezone(IST).date() == now().date() for m in posted):
        print("Today's Reel is already posted."); return
    car = todays_carousel(posted, now().date())
    if not car:
        print("Today's carousel isn't on Instagram, so there is no Reel today."); return
    kids = [c["media_url"] for c in car.get("children", {}).get("data", []) if c.get("media_type") == "IMAGE"]
    n = int(os.environ.get("REEL_STORY_COUNT") or 4)
    slides = [download(u, os.path.join(work, f"slide{i:02d}.jpg")) for i, u in enumerate(kids[:n + 1])]
    lines = (car.get("caption") or "").splitlines()
    heads = [re.sub(r"^\S+\s", "", l).strip() for l in lines if re.match(r"^\d\ufe0f\u20e3", l)]
    tags = re.findall(r"#\w+", car.get("caption") or "")
    used = {u for m in posted if m.get("media_product_type") == "REELS"
            for u in re.findall(r"https?://\S+", m.get("caption") or "")}
    video, cover, caption = reel.build(slides, heads, len(kids) - 1, tags, work, music=music, used_music=used)
    if wait_for(AT["reel"], waiting):
        publish("reel", [cover], do, video, caption)


def make_stories(work, do, waiting):
    import stories
    if not ig.enabled():
        print("Stories need the Instagram token to find yesterday's posts."); return
    posted = posted_recent(2)
    y = now().date() - dt.timedelta(days=1)
    srcs = []
    for m in sorted(posted, key=lambda m: m["time"]):
        if m["time"].astimezone(IST).date() != y:
            continue
        if m.get("media_type") == "IMAGE":  # the carousel's Story is shared by hand in the app
            srcs.append((m["media_url"], "IN CASE YOU MISSED IT"))
    if not srcs:
        print("Nothing was posted yesterday; no Stories."); return
    files = []
    for i, (url, top) in enumerate(srcs, 1):
        src = download(url, os.path.join(work, f"src{i}.jpg"))
        out = os.path.join(work, f"story{i}.jpg")
        stories.story(src, out, top)
        files.append(out)
    print(f"{len(files)} Stories made")
    if wait_for(AT["stories"], waiting):
        publish("stories", files, do)


# What runs when (IST), how early a run may start preparing, and how late it may still post.
PLAN = [  # (kind, slot, time, minutes early, minutes late)
    # A late post stops before the next slot's preparation starts. Stories follow the 10:00 post.
    ("post", "1000", "10:00", 25, 60), ("stories", None, "10:00", 0, 240), ("post", "1130", "11:30", 25, 60),
    ("post", "1300", "13:00", 25, 60), ("post", "1430", "14:30", 25, 60), ("post", "1600", "16:00", 25, 85),
    ("post", "1800", "18:00", 25, 85), ("carousel", None, "20:00", 30, 120),
]


def at_today(hhmm):
    h, m = map(int, hhmm.split(":"))
    return now().replace(hour=h, minute=m, second=0, microsecond=0)


def already_done(kind, hhmm, posted, stories_live):
    t = at_today(hhmm)
    today = [m for m in posted if m["time"].astimezone(IST).date() == t.date()]
    if kind == "post":
        nxt = [at_today(p[2]) for p in PLAN if p[0] == "post" and at_today(p[2]) > t]
        end = min(nxt) if nxt else t + dt.timedelta(hours=6)
        lo = t - dt.timedelta(minutes=30)
        return any(m.get("media_type") == "IMAGE" and lo <= m["time"].astimezone(IST) < end - dt.timedelta(minutes=30)
                   for m in today)
    if kind == "carousel":
        return any(m.get("media_type") == "CAROUSEL_ALBUM" for m in today)
    if kind == "reel":
        return any(m.get("media_product_type") == "REELS" for m in today)
    if kind == "stories":
        return stories_live
    return False


def due():
    """GitHub often starts scheduled runs late or not at all, so the workflow runs every 15 minutes
    and this decides what is due: the job whose time window we are in and that isn't on Instagram yet."""
    posted = posted_recent(1)
    try:
        # Only Stories from this morning's slot count: one shared by hand last evening is still live at 10:00.
        since = at_today("09:55")
        stories_live = any(dt.datetime.strptime(s["timestamp"], "%Y-%m-%dT%H:%M:%S%z") >= since for s in
                           ig.api("GET", f"{ig.user()}/stories", fields="id,timestamp").get("data", []))
    except SystemExit:
        stories_live = False
    for kind, slot, hhmm, early, late in PLAN:
        t = at_today(hhmm)
        if t - dt.timedelta(minutes=early) <= now() <= t + dt.timedelta(minutes=late):
            if already_done(kind, hhmm, posted, stories_live):
                print(f"{kind} {hhmm}: already on Instagram")
                continue
            return kind, slot, hhmm
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["due", "post", "carousel", "reel", "stories"])
    ap.add_argument("--slot", choices=sorted(SLOTS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-wait", action="store_true", help="publish now instead of waiting for the slot time")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--out", help="keep the files in this folder (for review)")
    ap.add_argument("--url", help="post: make the post about this article (e.g. to post a story again)")
    ap.add_argument("--category", choices=["tech", "ai", "india", "markets", "world", "people", "wonder"])
    a = ap.parse_args()
    late_ok = False
    if a.kind == "due":
        if not ig.enabled():
            raise SystemExit("The Instagram token is needed to see what's due.")
        job = due()
        if not job:
            print("Nothing is due right now."); sys.exit(0)
        a.kind, a.slot, hhmm = job
        late_ok = True
        print(f"Due: {a.kind} {hhmm}")
    do = not a.dry_run and os.environ.get("PUBLISH_ENABLED", "").lower() == "true" and not os.path.exists(
        os.path.join(ROOT, "PAUSED"))
    for k, var in (("post", "PUBLISH_POST"), ("carousel", "PUBLISH_CAROUSEL"), ("reel", "PUBLISH_REEL"),
                   ("stories", "PUBLISH_STORY")):
        if a.kind == k and os.environ.get(var, "").lower() == "false":
            print(f"{var}=false: dry run."); do = False
    print("Publishing is ON." if do else "Dry run: nothing will be posted.")
    work = a.out or tempfile.mkdtemp()
    os.makedirs(work, exist_ok=True)
    waiting = do and not a.no_wait
    if late_ok:
        LATE_LIMIT = 120 * 60 if a.kind != "stories" else 240 * 60
    try:
        if a.kind == "post":
            if not a.slot:
                m = now().hour * 60 + now().minute
                a.slot = min(SLOTS, key=lambda s: abs(m - int(s[:2]) * 60 - int(s[2:])))
            make_post(a.slot, work, do, waiting, a.url, a.category)
        elif a.kind == "carousel":
            make_carousel(work, do, waiting)
        elif a.kind == "reel":
            make_reel(work, do, waiting, not a.no_music)
        else:
            make_stories(work, do, waiting)
    finally:
        if not a.out:
            shutil.rmtree(work, ignore_errors=True)
