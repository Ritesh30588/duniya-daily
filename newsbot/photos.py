"""Find a free photo for a post or slide. Tries, in order:

1. Pixabay (PIXABAY_API_KEY, free and instant at pixabay.com/api/docs): Pixabay Content License,
   free for commercial use, no credit required.
2. Openverse (no key needed): CC0 / public-domain photos first, then CC BY with the creator credited.
3. Pexels (PEXELS_API_KEY, only if you already have one).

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


def openverse(q):
    out = []
    for lic in ("cc0,pdm", "by"):
        try:
            d = _get("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(
                {"q": q, "license": lic, "category": "photograph", "aspect_ratio": "wide",
                 "size": "large", "mature": "false", "page_size": 30}))
        except Exception as e:
            print(f"[photo] Openverse '{q}' failed: {e}")
            continue
        for h in d.get("results", []):
            if (h.get("width") or 0) < 1000:
                continue
            credit = "" if lic != "by" else \
                f"Photo: \"{h.get('title') or 'Untitled'}\" by {h.get('creator') or 'unknown'}, CC BY {h.get('license_version') or ''}".strip()
            out.append({"id": f"ov{h['id']}", "src": h["url"], "page": h.get("foreign_landing_url") or h["url"],
                        "text": f"{h.get('title', '')} {' '.join(t.get('name', '') for t in h.get('tags') or [])}",
                        "credit": credit})
        if len(out) >= 5:
            break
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


def find(query, dest, fallback_query=None):
    for q in [query, fallback_query]:
        if not q:
            continue
        for source in (pixabay, openverse, pexels):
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
