"""Find the photo for a post or slide.

for_story() first uses the news story's own picture (the article page's og:image, or the image in
the feed), credited on the image as "Photo: <outlet>". Turn that off with ARTICLE_PHOTOS=false.
Note: these pictures belong to the publisher or its photo agency; reusing them can bring copyright
claims or takedowns on Instagram.

If there is no article picture, find() looks for a free one. It tries, in order:

1. Pixabay (PIXABAY_API_KEY, free and instant at pixabay.com/api/docs): Pixabay Content License,
   free for commercial use, no credit required. Best results.
2. Pexels (PEXELS_API_KEY, only if you already have one).
3. Wikimedia Commons (no key needed): public-domain, CC0, CC BY and CC BY-SA photos, with the
   author and licence credited in the caption.

Photos that look like they show people are avoided, and one run never uses a photo twice.
Returns (path, credit, page URL) or None. The credit is "" when none is required.
"""
import json, os, random, re, urllib.parse, urllib.request

USED = set()
UA = {"User-Agent": "DuniyaDaily/1.0 (+https://github.com/Ritesh30588/duniya-daily)"}
PEOPLE = re.compile(r"\b(man|men|woman|women|person|people|portrait|boy|girl|crowd|face|selfie|model|lady|guy)\b", re.I)


def _get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=30) as r:
        return json.load(r)


def _download(src, dest):
    with urllib.request.urlopen(urllib.request.Request(src, headers=UA), timeout=60) as r:
        data = r.read()
    if len(data) < 20_000:
        raise ValueError("image too small")
    open(dest, "wb").write(data)


def pixabay(q):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    d = _get("https://pixabay.com/api/?" + urllib.parse.urlencode(
        {"key": key, "q": q[:100], "image_type": "photo", "orientation": "horizontal", "safesearch": "true",
         "per_page": 30, "min_width": 1200}))
    return [{"id": f"pb{h['id']}", "src": h.get("largeImageURL") or h["webformatURL"], "page": h["pageURL"],
             "text": h.get("tags", ""), "credit": ""} for h in d.get("hits", [])]


def commons(q):
    d = _get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 30,
         "gsrsearch": f"{q} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata",
         "iiurlwidth": 1600}))
    out = []
    for p in (d.get("query", {}).get("pages") or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip()
        if (ii.get("width") or 0) < 1200 or ii.get("width", 0) < ii.get("height", 1) or \
                not re.match(r"(?i)(cc0|public domain|pd|cc by(-sa)? [\d.]+)", lic) or "nc" in lic.lower():
            continue
        artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:60] or "unknown"
        credit = "" if re.match(r"(?i)(cc0|public domain|pd)", lic) else f"Photo: {artist}, {lic}, via Wikimedia Commons"
        out.append({"id": f"wc{p.get('pageid')}", "src": ii.get("thumburl") or ii["url"],
                    "page": ii.get("descriptionurl") or ii["url"], "text": p.get("title", ""), "credit": credit})
    return out


def pexels(q):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    d = _get("https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": q, "orientation": "landscape", "per_page": 30, "size": "large"}), {"Authorization": key})
    return [{"id": f"px{p['id']}", "src": p["src"].get("large2x") or p["src"]["original"], "page": p["url"],
             "text": p.get("alt") or "", "credit": f"Photo: {p.get('photographer', 'Pexels')} / Pexels"}
            for p in d.get("photos", [])]


def article_photo(story, dest):
    if os.environ.get("ARTICLE_PHOTOS", "true").lower() == "false":
        return None
    from newsbot.writer import PAGE_IMAGE
    from PIL import Image
    for src in (PAGE_IMAGE.get(story["url"]), story.get("image")):
        if not src or src in USED or re.search(r"(?i)logo|placeholder|default|icon|avatar|sprite", src):
            continue
        try:
            _download(src, dest)
            with Image.open(dest) as im:
                w, h = im.size
                if w < 700 or w < h * 0.9:
                    raise ValueError(f"too small or not landscape ({w}x{h})")
                if im.mode != "RGB":
                    im.convert("RGB").save(dest, "JPEG", quality=92)
        except Exception as e:
            print(f"[photo] article picture not usable: {e}")
            continue
        USED.add(src)
        print(f"[photo] article picture from {story['outlet']}: {src[:100]}")
        return dest, f"Photo: {story['outlet']}", src, f"Photo: {story['outlet']}"
    return None


def for_story(story, query, dest, fallback_query=None):
    """The story's own picture if possible, else a free photo.

    Returns (path, short credit for the image, source URL, credit for the caption or "") or None."""
    got = article_photo(story, dest)
    if got:
        return got
    got = find(query, dest, fallback_query)
    if got:
        src = "Pixabay" if "pixabay" in got[2] else "Pexels" if "pexels" in got[2] else "Wikimedia Commons"
        return got[0], f"Photo: {src}", got[2], got[1]
    return None


def find(query, dest, fallback_query=None):
    for q in [query, fallback_query]:
        if not q:
            continue
        for source in (pixabay, pexels, commons):
            try:
                cands = source(q)
            except Exception as e:
                print(f"[photo] {source.__name__} '{q}' failed: {e}")
                continue
            fresh = [c for c in cands if c["id"] not in USED]
            good = [c for c in fresh if not PEOPLE.search(c["text"])] or fresh
            random.shuffle(top := good[:8])
            for c in top:
                try:
                    _download(c["src"], dest)
                except Exception as e:
                    print(f"[photo] download failed ({source.__name__}): {e}")
                    continue
                USED.add(c["id"])
                print(f"[photo] {source.__name__} '{q}': {c['page']}")
                return dest, c["credit"], c["page"]
    print("[photo] no photo found; drawing a graphic instead")
    return None
