"""Make a 30-second vertical Reel from a day's carousel slides.

Usage: python generator/reel.py posts/2026-12-20 [--stories 4] [--no-music]

Reads   posts/<date>/slides/01.jpg (cover) ... and posts/<date>/post.json
Writes  posts/<date>/reel/reel.mp4, reel/cover.jpg and reel/caption.txt
Keeps   state/reel.json: the next transition to use and the music already published

Each slide (1080x1350) sits on a navy 1080x1920 frame, so nothing important falls under
Instagram's Reel buttons. Slides change with the next effects from TRANSITIONS, and the
next Reel carries on from there. Music: an instrumental CC0 / CC BY track from Openverse,
credited in the caption; if that fails, a file from assets/music/, else silence.
"""
import argparse, json, os, random, re, shutil, subprocess, sys, tempfile, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1920
NAVY, AMBER, WHITE = (14, 26, 51), (245, 165, 36), (255, 255, 255)
HANDLE = "@theduniyadaily"
STATE = os.path.join(ROOT, "state", "reel.json")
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


def load_state():
    try:
        return json.load(open(STATE, encoding="utf-8"))
    except FileNotFoundError:
        return {"next_transition": 0, "music_used": []}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=1)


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


def frame(slide_path, top, out):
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
            if t["id"] in used or not t.get("url") or dur and dur < 35:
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


def local_track():
    d = os.path.join(ROOT, "assets", "music")
    files = [f for f in os.listdir(d) if f.lower().endswith((".mp3", ".m4a", ".wav"))] if os.path.isdir(d) else []
    if not files:
        return None
    f = random.choice(files)
    print(f"[music] using local file {f}")
    return os.path.join(d, f), "", None


def build(folder, stories=4, music=True, seconds=30.0, tdur=0.8):
    post = json.load(open(os.path.join(folder, "post.json"), encoding="utf-8"))
    slides_dir = os.path.join(folder, "slides")
    slides = sorted(f for f in os.listdir(slides_dir) if f.endswith(".jpg"))
    picks = [slides[0]] + slides[1:1 + stories]
    out_dir = os.path.join(folder, "reel")
    os.makedirs(out_dir, exist_ok=True)
    state = load_state()
    n = len(picks)
    per = (seconds + tdur * (n - 1)) / n  # each slide's time, so the Reel is exactly `seconds` long

    tmp = tempfile.mkdtemp()
    try:
        frames = []
        for i, s in enumerate(picks):
            top = "TODAY'S TOP STORIES" if i == 0 else f"STORY {i} OF {len(picks) - 1}"
            p = os.path.join(tmp, f"f{i}.jpg")
            frame(os.path.join(slides_dir, s), top, p)
            frames.append(p)
        shutil.copy(frames[0], os.path.join(out_dir, "cover.jpg"))

        # Pick the next transitions this FFmpeg supports.
        effects, idx, tried = [], state.get("next_transition", 0), 0
        while len(effects) < len(frames) - 1 and tried < len(TRANSITIONS):
            e = TRANSITIONS[idx % len(TRANSITIONS)]
            idx += 1; tried += 1
            if ffmpeg_has(e):
                effects.append(e)
        while len(effects) < len(frames) - 1:
            effects.append("fade")
        total = seconds

        track = None
        if music:
            track = openverse_track(set(state.get("music_used", [])), tmp) or local_track()

        cmd = ["ffmpeg", "-y", "-v", "error"]
        for f in frames:
            cmd += ["-loop", "1", "-t", f"{per}", "-framerate", "30", "-i", f]
        if track:
            cmd += ["-ss", "5", "-i", track[0]]
        else:
            cmd += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=44100:cl=stereo"]
        fc, prev = [], "[0:v]"
        for i in range(len(frames)):
            # Slow zoom so the still slides feel alive.
            fc.append(f"[{i}:v]scale={W}:{H},zoompan=z='min(zoom+0.0004,1.04)':d={int(per * 30)}:"
                      f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,setsar=1,format=yuv420p[v{i}]")
        prev = "[v0]"
        for i, e in enumerate(effects, start=1):
            off = per * i - tdur * i
            fc.append(f"{prev}[v{i}]xfade=transition={e}:duration={tdur}:offset={off:.2f}[x{i}]")
            prev = f"[x{i}]"
        a = len(frames)
        fc.append(f"[{a}:a]atrim=0:{total:.2f},asetpts=N/SR/TB,loudnorm=I=-16:TP=-1.5:LRA=11,"
                  f"afade=t=in:d=1,afade=t=out:st={total - 2:.2f}:d=2[aout]")
        cmd += ["-filter_complex", ";".join(fc), "-map", prev, "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "26", "-pix_fmt", "yuv420p",
                "-profile:v", "high", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-movflags", "+faststart", "-t", f"{total:.2f}", os.path.join(out_dir, "reel.mp4")]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Caption: hook + the chosen stories + credit + hashtags (max 5).
    lines = [f"Today's top {stories} stories in 30 seconds 🌍⚡", ""]
    nums = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]
    for n, st in enumerate(post["stories"][:stories]):
        headline = st["headline"].replace("[", "").replace("]", "")
        lines.append(f"{nums[n]} {headline}")
    lines += ["", f"All {len(post['stories'])} stories are in today's carousel on our profile.",
              f"➕ Follow {HANDLE} for the day's top tech, AI, India and markets news every evening at 8 PM.",
              "Photos: Pexels (free licence). Made with AI assistance and checked by a human."]
    if track and track[1]:
        lines += ["", track[1]]
    tags = [t for t in re.findall(r"#\w+", post.get("caption", "")) if t != "#DuniyaDaily"][:4]
    lines += ["", " ".join(tags + ["#DuniyaDaily"])]
    with open(os.path.join(out_dir, "caption.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines).strip() + "\n")

    state["next_transition"] = idx % len(TRANSITIONS)
    if track and track[2]:
        state["music_used"] = (state.get("music_used", []) + [track[2]])[-500:]
    save_state(state)
    print(f"Reel: {out_dir}/reel.mp4 ({total:.1f}s, {', '.join(effects)})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--stories", type=int, default=int(os.environ.get("REEL_STORY_COUNT", 4)))
    ap.add_argument("--no-music", action="store_true")
    a = ap.parse_args()
    build(a.folder, a.stories, music=not a.no_music)
