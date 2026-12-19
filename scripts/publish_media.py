"""Publish a day's Reel or Stories to Instagram.

Usage:
  python scripts/publish_media.py reel    posts/<date> <public base URL of the folder's files>
  python scripts/publish_media.py stories posts/<date>/stories <public base URL of the folder's files>
  python scripts/publish_media.py image   posts/<date>/singles/<slot> <public base URL of the folder's files>

The base URL is where Instagram can download the files, e.g.
https://raw.githubusercontent.com/<repo>/media/<date>  (the workflow pushes them to the `media` branch).

The Reel's video is uploaded straight to Instagram (resumable upload, Facebook-login tokens), because
GitHub serves .mp4 files without a video content type. Each kind writes published.json into its folder;
for Stories it lists each Story already shared, so a rerun only shares the ones that failed.
Needs IG_ACCESS_TOKEN and IG_USER_ID (and IG_API_HOST for Instagram Login tokens), like publish.py.
"""
import datetime as dt, json, os, sys, time, urllib.parse, urllib.request

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
API = f"https://{os.environ.get('IG_API_HOST') or 'graph.facebook.com'}/{os.environ.get('IG_API_VERSION') or 'v25.0'}"
DEFAULT_IG_USER_ID = "17841469230658306"  # @theduniyadaily (public account ID, not a secret)


def api(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    req = urllib.request.Request(f"{url}?{data.decode()}") if method == "GET" else \
        urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(os.environ["IG_ACCESS_TOKEN"], "***")
        raise SystemExit(f"Instagram API error on {path}: {e.code} {body}")


def wait_ready(cid, tries=40, pause=20):
    for _ in range(tries):
        st = api("GET", cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Container {cid} failed: {st}")
        time.sleep(pause)
    raise SystemExit(f"Container {cid} was not ready after {tries * pause // 60} minutes")


def now():
    return dt.datetime.now(IST).isoformat(timespec="seconds")


def caption_of(folder):
    caption = open(os.path.join(folder, "caption.txt"), encoding="utf-8").read().strip()
    if caption.count("#") > 5:
        raise SystemExit("The caption has more than 5 hashtags; Instagram allows 5.")
    return caption


def image(folder, base, user):
    out = os.path.join(folder, "published.json")
    if os.path.exists(out):
        print("Already published."); return
    cid = api("POST", f"{user}/media", image_url=f"{base}/post.jpg", caption=caption_of(folder))["id"]
    wait_ready(cid, tries=12, pause=10)
    mid = api("POST", f"{user}/media_publish", creation_id=cid)["id"]
    link = api("GET", mid, fields="permalink").get("permalink", "")
    json.dump({"media_id": mid, "permalink": link, "published_at": now()}, open(out, "w"), indent=2)
    print(f"Published image post: {link}")


def reel(folder, base, user):
    out = os.path.join(folder, "published.json")
    if os.path.exists(out):
        print("The Reel is already published.")
        return
    caption = caption_of(folder)
    video = os.path.join(folder, "reel.mp4")
    if "graph.facebook.com" in API:
        res = api("POST", f"{user}/media", media_type="REELS", upload_type="resumable",
                  cover_url=f"{base}/cover.jpg", caption=caption, share_to_feed="true")
        cid = res["id"]
        size = os.path.getsize(video)
        req = urllib.request.Request(res.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{API.rsplit('/', 1)[1]}/{cid}",
                                     data=open(video, "rb").read(), method="POST", headers={
                                         "Authorization": f"OAuth {os.environ['IG_ACCESS_TOKEN']}",
                                         "offset": "0", "file_size": str(size)})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                print(f"Uploaded the video ({size // 1024} KB): {r.read().decode()[:200]}")
        except urllib.error.HTTPError as e:
            raise SystemExit(f"Video upload failed: {e.code} {e.read().decode(errors='replace')[:500]}")
    else:
        cid = api("POST", f"{user}/media", media_type="REELS", video_url=f"{base}/reel.mp4",
                  cover_url=f"{base}/cover.jpg", caption=caption, share_to_feed="true")["id"]
    print(f"Reel container {cid}; waiting for Instagram to process the video")
    wait_ready(cid)
    mid = api("POST", f"{user}/media_publish", creation_id=cid)["id"]
    link = api("GET", mid, fields="permalink").get("permalink", "")
    json.dump({"media_id": mid, "permalink": link, "published_at": now()}, open(out, "w"), indent=2)
    print(f"Published Reel: {link}")


def stories(folder, base, user):
    sdir = folder
    rec_path = os.path.join(sdir, "published.json")
    rec = json.load(open(rec_path)) if os.path.exists(rec_path) else {}
    files = sorted(f for f in os.listdir(sdir) if f.endswith(".jpg"))
    failed = 0
    for f in files:
        if f in rec:
            continue
        try:
            cid = api("POST", f"{user}/media", media_type="STORIES", image_url=f"{base}/{f}")["id"]
            wait_ready(cid, tries=10, pause=10)
            rec[f] = {"media_id": api("POST", f"{user}/media_publish", creation_id=cid)["id"], "published_at": now()}
            print(f"Story {f} shared")
        except SystemExit as e:
            failed += 1
            print(f"Story {f} failed: {e}")
        json.dump(rec, open(rec_path, "w"), indent=2)
    if failed:
        raise SystemExit(f"{failed} Stories failed; a rerun shares only those.")


if __name__ == "__main__":
    kind, folder, base = sys.argv[1], sys.argv[2], sys.argv[3].rstrip("/")
    user = os.environ.get("IG_USER_ID") or DEFAULT_IG_USER_ID
    {"reel": reel, "stories": stories, "image": image}[kind](folder, base, user)
