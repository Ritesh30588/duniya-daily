"""Build the automatic posts: the 4 image posts, the 9:30 PM Reel and the 10 AM Stories.

  python scripts/auto.py post --slot 0800      # one image post (slots 0800, 1100, 1400, 1700)
  python scripts/auto.py reel                  # Reel from today's approved 8 PM carousel
  python scripts/auto.py stories               # yesterday's image posts + carousel cover as Stories

Each command writes its files into posts/<date>/ and prints the folder to publish on its last
line as `FOLDER=<path>` (also to $GITHUB_OUTPUT). Nothing here posts to Instagram: the
workflow does that with scripts/publish_media.py once PUBLISH_ENABLED is true.
"""
import argparse, datetime as dt, glob, json, os, re, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from newsbot import news, writer, photos, single  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
HANDLE = "@theduniyadaily"
# Which kind of news each slot prefers. Any category can still win if it's much bigger news.
SLOTS = {"0800": "markets", "1100": "tech", "1400": "ai", "1700": "india"}
LABEL = {"tech": "TECH", "ai": "AI", "india": "INDIA", "markets": "MARKETS"}


def today():
    return dt.datetime.now(IST).date()


def output(folder):
    print(f"FOLDER={folder}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"folder={folder}\n")


def fit_caption(text, limit=2200):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind(".\n"))
    return cut[:end + 1] if end > limit * 0.6 else cut[:limit - 1] + "…"


def cmd_post(slot, fixture=None):
    folder = os.path.join(ROOT, "posts", today().isoformat(), "singles", slot)
    if os.path.exists(os.path.join(folder, "published.json")):
        print(f"The {slot} post is already published."); return
    items = None
    if fixture:
        items = json.load(open(fixture, encoding="utf-8"))
        for it in items:
            it["date"] = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=it.pop("hours_ago", 1))
    story = news.pick(SLOTS[slot], items=items)
    if not story:
        print("Not enough fresh news; skipping this slot."); return
    print(f"[pick] {story['category']} | {story['outlet']} | {story['title']}")
    text = writer.write(story)
    os.makedirs(folder, exist_ok=True)
    got = photos.find(text["photo_query"], os.path.join(folder, "photo.jpg"), writer.CATEGORY_PHOTO.get(story["category"]))
    done_today = len(glob.glob(os.path.join(ROOT, "posts", today().isoformat(), "singles", "*", "published.json")))
    theme = "light" if done_today % 2 == 0 else "dark"
    body, sub = text["body"].strip(), text["sub"].strip()
    card = {"kicker": text["kicker"], "tag": LABEL.get(story["category"], "NEWS"), "headline": text["headline"],
            "sub": sub, "source": story["outlet"], "read_more": len(body) > len(sub) + 120}
    single.draw(card, got[0] if got else None, os.path.join(folder, "post.jpg"), theme)

    headline = text["headline"].replace("[", "").replace("]", "")
    tags = [t for t in re.findall(r"#\w+", text["tags"]) if t.lower() != "#duniyadaily"][:4] + ["#DuniyaDaily"]
    caption = "\n\n".join(p for p in [
        f"{headline} 📰", body,
        f"Source: {story['outlet']}. Original story: {story['url']}",
        (got[1] + ". " if got else "") + ("Written with AI assistance from the source article." if text["ai"]
                                         else "Text from the outlet's summary."),
        f"➕ Follow {HANDLE} for tech, AI, India and markets news all day, and the day's top 9 stories every evening at 8 PM.",
        " ".join(tags)] if p)
    caption = fit_caption(caption)
    open(os.path.join(folder, "caption.txt"), "w", encoding="utf-8").write(caption + "\n")
    json.dump({"slot": slot, "theme": theme, "story": {k: story[k] for k in ("category", "title", "url", "outlet")},
               "text": text, "photo": got[1] if got else None},
              open(os.path.join(folder, "meta.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    news.remember(story, slot)
    output(folder)


def cmd_reel(no_music=False):
    folder = os.path.join(ROOT, "posts", today().isoformat())
    if not os.path.exists(os.path.join(folder, "published.json")):
        print("Today's carousel isn't published, so there is no Reel today."); return
    if os.path.exists(os.path.join(folder, "reel", "published.json")):
        print("The Reel is already published."); return
    args = [sys.executable, os.path.join(ROOT, "generator", "reel.py"), folder]
    if no_music:
        args.append("--no-music")
    subprocess.run(args, check=True)
    output(os.path.join(folder, "reel"))


def ig_media_url(media_id):
    host = os.environ.get("IG_API_HOST") or "graph.facebook.com"
    q = urllib.parse.urlencode({"fields": "media_url", "access_token": os.environ["IG_ACCESS_TOKEN"]})
    with urllib.request.urlopen(f"https://{host}/v25.0/{media_id}?{q}", timeout=60) as r:
        return json.load(r)["media_url"]


def cmd_stories():
    sys.path.insert(0, os.path.join(ROOT, "generator"))
    import stories as st_mod
    day = today() - dt.timedelta(days=1)
    folder = os.path.join(ROOT, "posts", day.isoformat())
    out_dir = os.path.join(folder, "stories")
    os.makedirs(out_dir, exist_ok=True)
    sources = []  # (name, local image)
    for pub in sorted(glob.glob(os.path.join(folder, "singles", "*", "published.json"))):
        d = os.path.dirname(pub)
        local = os.path.join(d, "post.jpg")
        if not os.path.exists(local):
            if not os.environ.get("IG_ACCESS_TOKEN"):
                print(f"[stories] no token to download {d}; skipping it"); continue
            urllib.request.urlretrieve(ig_media_url(json.load(open(pub))["media_id"]), local)
        sources.append((f"{os.path.basename(d)}.jpg", local, "YESTERDAY'S NEWS"))
    if os.path.exists(os.path.join(folder, "published.json")):
        sources.append(("2000.jpg", os.path.join(folder, "slides", "01.jpg"), "YESTERDAY'S TOP 9 STORIES"))
    if not sources:
        print("Nothing was published yesterday; no Stories."); return
    for name, src, top in sources:
        st_mod.story(src, os.path.join(out_dir, name), top)
    print(f"{len(sources)} Stories in {out_dir}")
    output(out_dir)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["post", "reel", "stories"])
    ap.add_argument("--slot", choices=sorted(SLOTS))
    ap.add_argument("--fixture", help="JSON list of stories to use instead of the feeds (testing)")
    ap.add_argument("--no-music", action="store_true")
    a = ap.parse_args()
    if a.kind == "post":
        if not a.slot:
            now = dt.datetime.now(IST)
            a.slot = min(SLOTS, key=lambda s: abs((now.hour * 60 + now.minute) - (int(s[:2]) * 60)))
        cmd_post(a.slot, a.fixture)
    elif a.kind == "reel":
        cmd_reel(a.no_music)
    else:
        cmd_stories()
