"""Find a free stock photo for an image post on Pexels (needs PEXELS_API_KEY, free at pexels.com/api).

Only landscape photos without obvious people are preferred, and a photo used in the last
200 posts is not used again (state/photos.json). Returns (path, credit, Pexels page URL) or None.
"""
import json, os, random, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USED = os.path.join(ROOT, "state", "photos.json")
PEOPLE = ("man ", "woman", "person", "people", "portrait", "boy", "girl", "crowd", "face", "selfie")


def find(query, dest, fallback_query=None):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        print("[photo] no PEXELS_API_KEY; drawing the post without a photo")
        return None
    used = json.load(open(USED)) if os.path.exists(USED) else []
    for q in [query, fallback_query]:
        if not q:
            continue
        url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
            {"query": q, "orientation": "landscape", "per_page": 30, "size": "large"})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={
                    "Authorization": key, "User-Agent": "DuniyaDaily/1.0"}), timeout=30) as r:
                photos = json.load(r).get("photos", [])
        except Exception as e:
            print(f"[photo] Pexels search '{q}' failed: {e}")
            continue
        good = [p for p in photos if p["id"] not in used and not any(w in (p.get("alt") or "").lower() for w in PEOPLE)]
        good = good or [p for p in photos if p["id"] not in used]
        if not good:
            continue
        p = random.choice(good[:8])
        try:
            src = p["src"].get("large2x") or p["src"]["original"]
            with urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "DuniyaDaily/1.0"}), timeout=60) as r:
                open(dest, "wb").write(r.read())
        except Exception as e:
            print(f"[photo] download failed: {e}")
            continue
        os.makedirs(os.path.dirname(USED), exist_ok=True)
        json.dump((used + [p["id"]])[-200:], open(USED, "w"))
        print(f"[photo] '{q}': {p['url']}")
        return dest, f"Photo: {p.get('photographer', 'Pexels')} / Pexels", p["url"]
    return None
