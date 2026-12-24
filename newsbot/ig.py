"""Instagram Graph API: read the account's recent posts and publish images, carousels, Reels and Stories.

Needs IG_ACCESS_TOKEN and IG_USER_ID (IG_API_HOST=graph.instagram.com for Instagram Login tokens;
default graph.facebook.com for the Unified Login system-user token).
"""
import datetime as dt, json, os, time, urllib.error, urllib.parse, urllib.request

HOST = os.environ.get("IG_API_HOST") or "graph.facebook.com"
VERSION = os.environ.get("IG_API_VERSION") or "v25.0"
API = f"https://{HOST}/{VERSION}"
DEFAULT_IG_USER_ID = "17841469230658306"  # @theduniyadaily (public account ID, not a secret)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def enabled():
    return bool(os.environ.get("IG_ACCESS_TOKEN"))


def user():
    return os.environ.get("IG_USER_ID") or DEFAULT_IG_USER_ID


def api(method, path, **params):
    token = os.environ["IG_ACCESS_TOKEN"]
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    url = path if path.startswith("http") else f"{API}/{path}"
    req = urllib.request.Request(f"{url}{'&' if '?' in url else '?'}{data.decode()}") if method == "GET" else \
        urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(token, "***")
        raise SystemExit(f"Instagram API error on {path.split('?')[0]}: {e.code} {body}")


def recent(days=3):
    """The account's posts from the last `days` days, newest first (caption, type, time, image links)."""
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    out, url = [], f"{user()}/media"
    params = {"fields": "id,caption,media_type,media_product_type,timestamp,permalink,media_url,"
                        "children{media_url,media_type}", "limit": 50}
    for _ in range(10):
        page = api("GET", url, **params)
        for m in page.get("data", []):
            m["time"] = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
            if m["time"] < since:
                return out
            out.append(m)
        nxt = page.get("paging", {}).get("next")
        if not nxt:
            break
        url, params = nxt.split("&access_token=")[0], {}
    return out


def wait_ready(cid, tries=40, pause=15):
    for _ in range(tries):
        st = api("GET", cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram could not process {cid}: {st}")
        time.sleep(pause)
    raise SystemExit(f"{cid} was not ready after {tries * pause // 60} minutes")


def _publish(cid):
    mid = api("POST", f"{user()}/media_publish", creation_id=cid)["id"]
    link = api("GET", mid, fields="permalink").get("permalink", "")
    print(f"Published: {link or mid}")
    return link


def check_caption(caption):
    """Instagram allows 5 hashtags: keep the last line's tags and turn any others into plain words."""
    import re
    lines = caption.rstrip().split("\n")
    body = re.sub(r"(?<![\w/])#(\w+)", r"\1", "\n".join(lines[:-1]))
    tags = re.findall(r"#\w+", lines[-1])[:5]
    last = " ".join(tags) if tags else re.sub(r"(?<![\w/])#(\w+)", r"\1", lines[-1])
    return (body + "\n" + last if body else last)[:2200]


def image(url, caption):
    cid = api("POST", f"{user()}/media", image_url=url, caption=check_caption(caption))["id"]
    wait_ready(cid, tries=12, pause=10)
    return _publish(cid)


def carousel(urls, caption):
    if not 2 <= len(urls) <= 10:
        raise SystemExit(f"{len(urls)} slides; a carousel needs 2 to 10.")
    kids = [api("POST", f"{user()}/media", image_url=u, is_carousel_item="true")["id"] for u in urls]
    for k in kids:
        wait_ready(k, tries=20, pause=10)
    cid = api("POST", f"{user()}/media", media_type="CAROUSEL", children=",".join(kids),
              caption=check_caption(caption))["id"]
    wait_ready(cid, tries=20, pause=10)
    return _publish(cid)


def reel(video_path, cover_url, caption):
    """Upload the video straight to Instagram (resumable upload; Facebook-login tokens)."""
    res = api("POST", f"{user()}/media", media_type="REELS", upload_type="resumable",
              cover_url=cover_url, caption=check_caption(caption), share_to_feed="true")
    cid, size = res["id"], os.path.getsize(video_path)
    up = res.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VERSION}/{cid}"
    req = urllib.request.Request(up, data=open(video_path, "rb").read(), method="POST", headers={
        "Authorization": f"OAuth {os.environ['IG_ACCESS_TOKEN']}", "offset": "0", "file_size": str(size)})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Video upload failed: {e.code} {e.read().decode(errors='replace')[:400]}")
    print(f"Uploaded the video ({size // 1024} KB); Instagram is processing it")
    wait_ready(cid, tries=60, pause=15)
    return _publish(cid)


def story(url, mention=None):
    """Publish a Story. Instagram's API has no link sticker, but it can mention an account.

    mention: (username, x, y), with x and y from 0 to 1. If Instagram refuses the mention, the Story goes without it."""
    if mention:
        name, x, y = mention
        try:
            cid = api("POST", f"{user()}/media", media_type="STORIES", image_url=url,
                      user_tags=json.dumps([{"username": name, "x": x, "y": y}]))["id"]
            wait_ready(cid, tries=12, pause=10)
        except SystemExit as e:
            print(f"[story] mention refused, posting without it: {e}")
        else:
            return _publish(cid)  # not retried: Instagram can report an error for a post that is live
    cid = api("POST", f"{user()}/media", media_type="STORIES", image_url=url)["id"]
    wait_ready(cid, tries=12, pause=10)
    return _publish(cid)
