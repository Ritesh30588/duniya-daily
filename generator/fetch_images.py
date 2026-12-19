"""Download the free-licence photos listed in posts/<date>/post.json into posts/<date>/img/.

post.json has "photos": {"<key>": "<Pexels photo page or image URL>"}.
Only pexels.com / images.pexels.com and pixabay.com / cdn.pixabay.com are allowed,
so no news-agency or copyrighted photo can slip in.
"""
import json, os, re, sys, time, urllib.request

ALLOWED = ("images.pexels.com", "www.pexels.com", "pexels.com", "cdn.pixabay.com", "pixabay.com")
UA = {"User-Agent": "Mozilla/5.0 (DuniyaDaily image fetch; github.com/Ritesh30588/duniya-daily)"}


def pexels_image_url(url):
    m = re.search(r"pexels\.com/(?:photo/[^/]*?-?|photos/)(\d+)", url)
    if not m:
        return url
    pid = m.group(1)
    return f"https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w=1600"


def main(folder):
    post = json.load(open(os.path.join(folder, "post.json"), encoding="utf-8"))
    img_dir = os.path.join(folder, "img")
    os.makedirs(img_dir, exist_ok=True)
    for key, url in post["photos"].items():
        if os.path.exists(os.path.join(img_dir, f"{key}.jpg")):
            continue  # already downloaded (or drawn by the automatic carousel builder)
        host = re.sub(r"^https?://([^/]+).*", r"\1", url)
        if host not in ALLOWED:
            raise SystemExit(f"Photo '{key}' is from {host}; only Pexels or Pixabay photos are allowed.")
        dest = os.path.join(img_dir, f"{key}.jpg")
        if os.path.exists(dest):
            continue
        src = pexels_image_url(url) if "pexels.com" in host else url
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(src, headers=UA), timeout=60) as r:
                    data = r.read()
                break
            except Exception as e:
                if attempt == 2:
                    raise SystemExit(f"Could not download photo '{key}' from {src}: {e}")
                time.sleep(5)
        with open(dest, "wb") as fh:
            fh.write(data)
        print(f"{key}: {len(data) // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1])
