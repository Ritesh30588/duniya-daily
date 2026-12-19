"""Post today's approved Duniya Daily carousel to Instagram.

Rules (all times IST):
  * A post is approved when its folder posts/<date>/ is on the main branch
    (that happens when the daily pull request is merged).
  * Approved before 8:00 PM  -> posted at 8:00 PM.
  * Approved 8:00-9:00 PM    -> posted at the next run (within about 15 minutes).
  * Not approved by 9:00 PM  -> nothing is posted that day.

Needs repository secrets IG_ACCESS_TOKEN and IG_USER_ID. Works with a Unified Login system-user token
(graph.facebook.com, default) or an Instagram Login token (set the IG_API_HOST variable to graph.instagram.com).
(Instagram API with Instagram Login, instagram_business_content_publish permission).
"""
import datetime as dt, json, os, subprocess, sys, time, urllib.parse, urllib.request

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
# Unified Login (system-user token) uses graph.facebook.com; Instagram Login uses graph.instagram.com.
API = f"https://{os.environ.get('IG_API_HOST') or 'graph.facebook.com'}/{os.environ.get('IG_API_VERSION') or 'v25.0'}"
START, END = dt.time(20, 0), dt.time(21, 0)
GRACE_MIN = 30  # a late scheduled run may still post an approval that landed before 9 PM


def api(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace").replace(os.environ["IG_ACCESS_TOKEN"], "***")
        raise SystemExit(f"Instagram API error on {path}: {e.code} {body}")


def wait_ready(container_id):
    for _ in range(10):
        status = api("GET", container_id, fields="status_code").get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Container {container_id} failed with status {status}")
        time.sleep(30)
    raise SystemExit(f"Container {container_id} was not ready after 5 minutes")


def main():
    now = dt.datetime.now(IST)
    if os.environ.get("FORCE_DATE"):
        date = os.environ["FORCE_DATE"]
    else:
        date = now.date().isoformat()
    folder = f"posts/{date}"
    slides_dir = f"{folder}/slides"
    if not os.path.isdir(slides_dir):
        print(f"No approved post for {date} on main. Nothing to do.")
        return
    if os.path.exists(f"{folder}/published.json"):
        print(f"{date} is already published.")
        return

    forced = os.environ.get("FORCE_POST") == "true"
    if not forced:
        approved_ts = int(subprocess.check_output(["git", "log", "-1", "--format=%ct", "--", folder]).decode().strip())
        approved = dt.datetime.fromtimestamp(approved_ts, IST)
        start = dt.datetime.combine(now.date(), START, IST)
        end = dt.datetime.combine(now.date(), END, IST)
        if now < start:
            wait = (start - now).total_seconds()
            if wait > 75 * 60:
                print(f"Approved at {approved:%H:%M}; too early ({now:%H:%M}). The 8 PM run will post it.")
                return
            print(f"Approved at {approved:%H:%M}; waiting {int(wait)}s until 8:00 PM IST.")
            time.sleep(wait)
        elif now >= end:
            if approved >= end or now >= end + dt.timedelta(minutes=GRACE_MIN):
                print(f"Approved at {approved:%H:%M}, after the 9 PM cut-off or too late to post. Skipping {date}.")
                return

    slides = sorted(f for f in os.listdir(slides_dir) if f.endswith(".jpg"))
    if not 2 <= len(slides) <= 10:
        raise SystemExit(f"{len(slides)} slides; a carousel needs 2 to 10.")
    caption = open(f"{folder}/caption.txt", encoding="utf-8").read().strip()
    if caption.count("#") > 5:
        raise SystemExit("The caption has more than 5 hashtags; Instagram allows 5.")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    repo = os.environ["GITHUB_REPOSITORY"]
    user = os.environ.get("IG_USER_ID")
    if not user:
        raise SystemExit("Add the IG_USER_ID secret (the Instagram account ID); run the 'Check Instagram token' workflow to find it.")

    children = []
    for f in slides:
        url = f"https://raw.githubusercontent.com/{repo}/{sha}/{slides_dir}/{f}"
        cid = api("POST", f"{user}/media", image_url=url, is_carousel_item="true")["id"]
        children.append(cid)
        print(f"Uploaded {f} -> container {cid}")
    for cid in children:
        wait_ready(cid)
    carousel = api("POST", f"{user}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
    wait_ready(carousel)
    media_id = api("POST", f"{user}/media_publish", creation_id=carousel)["id"]
    permalink = api("GET", media_id, fields="permalink").get("permalink", "")
    record = {"date": date, "media_id": media_id, "permalink": permalink,
              "published_at": dt.datetime.now(IST).isoformat(timespec="seconds"), "slides": len(slides)}
    with open(f"{folder}/published.json", "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
    print(f"Published {date}: {permalink}")


if __name__ == "__main__":
    main()
