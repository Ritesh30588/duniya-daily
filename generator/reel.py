"""Make a 30-second vertical Reel from a carousel's cover and first story slides.

Each slide (1080x1350) sits on a navy 1080x1920 frame, so nothing important falls under
Instagram's Reel buttons. Slides change with effects from TRANSITIONS, starting at a
different place each day so all of them come round. Music: an instrumental CC0 / CC BY track from Openverse or Wikimedia Commons,
credited in the caption; if that fails, a file from assets/music/, else silence.
"""
import datetime as dt, json, os, random, re, shutil, subprocess, tempfile, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1920
NAVY, AMBER, WHITE = (14, 26, 51), (245, 165, 36), (255, 255, 255)
HANDLE = "@theduniyadaily"
UA = {"User-Agent": "DuniyaDailyReel/1.0 (+https://github.com/Ritesh30588/duniya-daily)"}

# FFmpeg xfade effects, used in turn across Reels. Remove a name to stop using it.
TRANSITIONS = [
    "fade", "wipeleft", "wiperight", "wipeup", "wipedown", "slideleft", "slideright", "slideup",
    "slidedown", "circlecrop", "rectcrop", "distance", "fadeblack", "fadewhite", "radial",
    "smoothleft", "smoothright", "smoothup", "smoothdown", "circleopen", "circleclose",
    "vertopen", "vertclose", "horzopen", "horzclose", "dissolve", "pixelize", "diagtl",
    "diagtr", "diagbl", "diagbr", "hlslice", "hrslice", "vuslice", "vdslice", "hblur",
    "fadegrays", "wipetl", "wipetr", "wipebl", "wipebr",
]


def ffmpeg_has(effect):
    """True if the installed FFmpeg knows this xfade transition."""
    cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=16x16:d=1", "-f", "lavfi",
           "-i", "color=c=white:s=16x16:d=1", "-filter_complex",
           f"[0][1]xfade=transition={effect}:duration=0.5:offset=0.2", "-f", "null", "-"]
    return subprocess.run(cmd, capture_output=True).returncode == 0


def font(size, bold=True):
    names = ["Montserrat-VariableFont.ttf"] if bold else ["Inter-Regular.otf"]
    for n in names:
        p = os.path.join(ROOT, "fonts", n)
        if os.path.exists(p):
            f = ImageFont.truetype(p, size)
            if bold:
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    pass
            return f
    return ImageFont.load_default()


def frame(slide_path, top, out):  # noqa: D401
    im = Image.new("RGB", (W, H), NAVY)
    s = Image.open(slide_path).convert("RGB").resize((1080, 1350), Image.LANCZOS)
    y = (H - 1350) // 2
    im.paste(s, (0, y))
    d = ImageDraw.Draw(im)
    f = font(46)
    tw = d.textlength(top, font=f)
    d.text(((W - tw) / 2, y - 110), top, font=f, fill=AMBER)
    f2 = font(34, bold=False)
    b = f"Full stories in the caption  ·  {HANDLE}"
    d.text(((W - d.textlength(b, font=f2)) / 2, y + 1350 + 50), b, font=f2, fill=WHITE)
    im.save(out, "JPEG", quality=94)


def openverse_track(used, tmp):
    """Download an instrumental CC0 / CC BY track not used before. Returns (path, credit) or None."""
    if os.environ.get("MUSIC_FETCH", "true").lower() == "false":
        return None
    queries = ["instrumental", "lofi", "ambient", "upbeat instrumental", "corporate", "news background",
               "electronic instrumental", "piano instrumental"]
    random.shuffle(queries)
    for q in queries[:4]:
        params = urllib.parse.urlencode({"q": q, "license": "cc0,by", "page_size": 40,
                                         "extension": "mp3", "mature": "false"})
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    f"https://api.openverse.org/v1/audio/?{params}", headers=UA), timeout=30) as r:
                results = json.load(r).get("results", [])
        except Exception as e:
            print(f"[music] Openverse search '{q}' failed: {e}")
            continue
        random.shuffle(results)
        for t in results:
            dur = (t.get("duration") or 0) / 1000
            if any(x in used for x in (t["id"], t.get("foreign_landing_url"), t.get("url"))) \
                    or not t.get("url") or dur and dur < 35:
                continue
            title = (t.get("title") or "").lower()
            if re.search(r"vocal|voice|speech|sing|podcast|sermon|lyrics", title):
                continue
            dest = os.path.join(tmp, "music.mp3")
            try:
                with urllib.request.urlopen(urllib.request.Request(t["url"], headers=UA), timeout=60) as r:
                    data = r.read()
                if len(data) < 50_000:
                    continue
                open(dest, "wb").write(data)
            except Exception as e:
                print(f"[music] download failed for {t['id']}: {e}")
                continue
            lic = (t.get("license") or "").upper()
            lic = "CC0" if lic == "CC0" else f"CC {lic} {t.get('license_version') or ''}".strip()
            credit = f"🎵 \"{t.get('title') or 'Untitled'}\" by {t.get('creator') or 'unknown'} ({lic}): {t.get('foreign_landing_url') or t['url']}"
            print(f"[music] {credit}")
            return dest, credit, t["id"]
    return None


def commons_track(used, tmp):
    """Fallback: an instrumental CC0 / CC BY / CC BY-SA / public-domain track from Wikimedia Commons."""
    if os.environ.get("MUSIC_FETCH", "true").lower() == "false":
        return None
    for q in random.sample(["instrumental music", "piano music", "ambient music", "electronic music",
                            "orchestral music", "guitar instrumental"], 3):
        try:
            url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 40,
                 "gsrsearch": f"{q} filetype:audio", "prop": "imageinfo", "iiprop": "url|size|extmetadata"})
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                pages = list((json.load(r).get("query", {}).get("pages") or {}).values())
        except Exception as e:
            print(f"[music] Commons search '{q}' failed: {e}")
            continue
        random.shuffle(pages)
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata") or {}
            lic = re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip()
            title = p.get("title", "")
            if ii.get("descriptionurl") in used or (ii.get("duration") or 0) < 40 or "nc" in lic.lower() \
                    or not re.match(r"(?i)(cc0|public domain|pd|cc by(-sa)? [\d.]+)", lic) \
                    or re.search(r"(?i)speech|spoken|voice|vocal|song|lecture|interview|pronunciation", title):
                continue
            dest = os.path.join(tmp, "music" + os.path.splitext(ii["url"])[1])
            try:
                with urllib.request.urlopen(urllib.request.Request(ii["url"], headers=UA), timeout=60) as r:
                    open(dest, "wb").write(r.read())
            except Exception as e:
                print(f"[music] download failed: {e}")
                continue
            artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:60] or "unknown"
            name = re.sub(r"^File:|\.\w+$", "", title)
            credit = f"🎵 \"{name}\" by {artist} ({lic}, Wikimedia Commons): {ii.get('descriptionurl')}"
            print(f"[music] {credit}")
            return dest, credit, ii.get("descriptionurl")
    return None


def local_track():
    d = os.path.join(ROOT, "assets", "music")
    files = [f for f in os.listdir(d) if f.lower().endswith((".mp3", ".m4a", ".wav"))] if os.path.isdir(d) else []
    if not files:
        return None
    f = random.choice(files)
    print(f"[music] using local file {f}")
    return os.path.join(d, f), "", None


def build(slides, headlines, total_stories, tags, out_dir, music=True, used_music=(), seconds=30.0, tdur=0.8):
    """slides: cover + story slide images. Returns (video path, cover path, caption)."""
    os.makedirs(out_dir, exist_ok=True)
    n = len(slides)
    per = (seconds + tdur * (n - 1)) / n  # each slide's time, so the Reel is exactly `seconds` long
    tmp = tempfile.mkdtemp()
    try:
        frames = []
        for i, s in enumerate(slides):
            top = "TODAY'S TOP STORIES" if i == 0 else f"STORY {i} OF {n - 1}"
            p = os.path.join(tmp, f"f{i}.jpg")
            frame(s, top, p)
            frames.append(p)
        cover = os.path.join(out_dir, "cover.jpg")
        shutil.copy(frames[0], cover)

        # Next effects in turn: the day of the year picks where to start, so all 41 come round.
        idx = (dt.date.today().timetuple().tm_yday * (n - 1)) % len(TRANSITIONS)
        effects, tried = [], 0
        while len(effects) < n - 1 and tried < len(TRANSITIONS):
            e = TRANSITIONS[idx % len(TRANSITIONS)]
            idx += 1; tried += 1
            if ffmpeg_has(e):
                effects.append(e)
        effects += ["fade"] * (n - 1 - len(effects))

        track = (openverse_track(set(used_music), tmp) or commons_track(set(used_music), tmp)
                 or local_track()) if music else None
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for f in frames:
            cmd += ["-loop", "1", "-t", f"{per}", "-framerate", "30", "-i", f]
        if track:
            cmd += ["-ss", "5", "-i", track[0]]
        else:
            cmd += ["-f", "lavfi", "-t", f"{seconds}", "-i", "anullsrc=r=44100:cl=stereo"]
        fc = []
        for i in range(n):
            # Slow zoom so the still slides feel alive.
            fc.append(f"[{i}:v]scale={W}:{H},zoompan=z='min(zoom+0.0004,1.04)':d={int(per * 30)}:"
                      f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,setsar=1,format=yuv420p[v{i}]")
        prev = "[v0]"
        for i, e in enumerate(effects, start=1):
            fc.append(f"{prev}[v{i}]xfade=transition={e}:duration={tdur}:offset={per * i - tdur * i:.2f}[x{i}]")
            prev = f"[x{i}]"
        fc.append(f"[{n}:a]atrim=0:{seconds:.2f},asetpts=N/SR/TB,loudnorm=I=-16:TP=-1.5:LRA=11,"
                  f"afade=t=in:d=1,afade=t=out:st={seconds - 2:.2f}:d=2[aout]")
        video = os.path.join(out_dir, "reel.mp4")
        cmd += ["-filter_complex", ";".join(fc), "-map", prev, "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "26", "-pix_fmt", "yuv420p",
                "-profile:v", "high", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-movflags", "+faststart", "-t", f"{seconds:.2f}", video]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    lines = [f"Today's top {n - 1} stories in 30 seconds 🌍⚡", ""]
    nums = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]
    for i, h in enumerate(headlines[:n - 1]):
        lines.append(f"{nums[i]} {h}")
    lines += ["", f"All {total_stories} stories are in today's carousel on our profile.",
              f"➕ Follow {HANDLE} for the day's top tech, AI, India and markets news every evening at 8 PM.",
              "Photos: free licence (Pixabay / Wikimedia Commons). Made with AI assistance."]
    if track and track[1]:
        lines += ["", track[1]]
    lines += ["", " ".join([t for t in tags if t != "#DuniyaDaily"][:4] + ["#DuniyaDaily"])]
    print(f"Reel: {video} ({seconds:.0f}s, {', '.join(effects)})")
    return video, cover, "\n".join(lines).strip()
