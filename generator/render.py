"""Render a Duniya Daily carousel from posts/<date>/post.json.

Usage: python generator/render.py posts/2026-12-20

Reads   posts/<date>/post.json  and  posts/<date>/img/<key>.jpg
Writes  posts/<date>/slides/01.jpg (cover) ... NN.jpg (one per story, no closing slide)  (1080x1350, JPEG, Instagram API needs JPEG)
"""
import io, json, math, os, re, sys
import cairocffi as cairo
from PIL import Image

W, H = 1080, 1350
NAVY = (14/255, 26/255, 51/255)
AMBER = (245/255, 165/255, 36/255)
ORANGE = (217/255, 72/255, 15/255)
INK = (0.07, 0.07, 0.09)
GREY = (0.33, 0.35, 0.40)
WHITE = (1, 1, 1)
HANDLE = "@theduniyadaily"
POST_TIME = "8 PM IST"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def font(c, size, bold=True, face="Montserrat"):
    c.select_font_face(face, cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def cover_surface(path, w, h):
    im = Image.open(path).convert("RGB")
    r = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * r) + 1, round(im.height * r) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h))
    b = io.BytesIO(); im.save(b, "PNG"); b.seek(0)
    return cairo.ImageSurface.create_from_png(b)


def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()


def globe(c, cx, cy, r, col=AMBER):
    c.set_source_rgb(*col); c.set_line_width(r * 0.13)
    c.arc(cx, cy, r, 0, 2 * math.pi); c.stroke()
    c.move_to(cx - r, cy); c.line_to(cx + r, cy); c.stroke()
    c.save(); c.translate(cx, cy); c.scale(0.42, 1); c.arc(0, 0, r, 0, 2 * math.pi); c.restore(); c.stroke()
    c.move_to(cx, cy - r); c.line_to(cx, cy + r); c.stroke()
    for dy in (-0.5, 0.5):
        hw = r * math.sqrt(1 - dy * dy)
        c.move_to(cx - hw, cy + dy * r); c.line_to(cx + hw, cy + dy * r); c.stroke()


def rich_lines(c, text, width):
    toks = []
    for part in re.split(r"(\[[^\]]+\])", text):
        if not part:
            continue
        hl = part.startswith("[")
        for w in part.strip("[]").split():
            toks.append((w, hl))
    lines, cur = [], []
    sp = c.text_extents(" ")[4]

    def wid(ws):
        return sum(c.text_extents(w)[4] for w, _ in ws) + sp * max(0, len(ws) - 1)

    for t in toks:
        if cur and wid(cur + [t]) > width:
            lines.append(cur); cur = [t]
        else:
            cur.append(t)
    if cur:
        lines.append(cur)
    return lines, wid


def draw_rich(c, text, y, size, width, lh=1.18):
    font(c, size)
    lines, wid = rich_lines(c, text, width)
    sp = c.text_extents(" ")[4]
    for ln in lines:
        x = (W - wid(ln)) / 2
        for w, h in ln:
            c.set_source_rgb(*(ORANGE if h else INK)); c.move_to(x, y); c.show_text(w)
            x += c.text_extents(w)[4] + sp
        y += size * lh
    return y


def plain(c, text, y, size, width, col, bold=False, face="Inter", lh=1.35):
    font(c, size, bold, face)
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if c.text_extents(t)[4] <= width:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    c.set_source_rgb(*col)
    for ln in lines:
        c.move_to((W - c.text_extents(ln)[4]) / 2, y); c.show_text(ln); y += size * lh
    return y


def header(c):
    c.set_source_rgb(*NAVY); c.rectangle(0, 0, W, 96); c.fill()
    font(c, 34); t = "DUNIYA DAILY"; tw = c.text_extents(t)[4]
    x0 = (W - tw - 70) / 2
    globe(c, x0 + 24, 48, 20)
    c.set_source_rgb(*WHITE); c.move_to(x0 + 70, 62); c.show_text(t)


def pill(c, text, x, y, size=26):
    font(c, size); w = c.text_extents(text)[4]
    c.set_source_rgb(*NAVY); rrect(c, x, y, w + 40, size + 24, (size + 24) / 2); c.fill()
    c.set_source_rgb(*AMBER); c.move_to(x + 20, y + size + 5); c.show_text(text)


def photo_credit(c, text, bottom):
    """Small credit at the bottom right of a photo, e.g. "Photo: Reuters"."""
    font(c, 20, False, "Inter"); tw = c.text_extents(text)[4]
    c.set_source_rgba(0, 0, 0, 0.45); rrect(c, W - 40 - tw - 24, bottom - 52, tw + 24, 34, 17); c.fill()
    c.set_source_rgba(1, 1, 1, 0.92); c.move_to(W - 40 - tw - 12, bottom - 29); c.show_text(text)


def save(surface, path):
    b = io.BytesIO(); surface.write_to_png(b); b.seek(0)
    Image.open(b).convert("RGB").save(path, "JPEG", quality=93)


def story_slide(st, n, total, img_dir, out):
    last = n == total
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    c.set_source_rgb(*WHITE); c.paint(); header(c)
    kicker = st["kicker"].upper()
    font(c, 50); kw = c.text_extents(kicker)[4]
    font(c, 50 if kw < W - 100 else 50 * (W - 100) / kw); kw = c.text_extents(kicker)[4]
    c.set_source_rgb(*ORANGE); c.move_to((W - kw) / 2, 170); c.show_text(kicker)
    iy, ih = 200, 620
    c.set_source_surface(cover_surface(f"{img_dir}/{st['key']}.jpg", W, ih), 0, iy); c.paint()
    g = cairo.LinearGradient(0, iy + ih - 160, 0, iy + ih)
    g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.45)
    c.set_source(g); c.rectangle(0, iy + ih - 160, W, 160); c.fill()
    pill(c, st["tag"].upper(), 40, iy + ih - 74)
    if st.get("photo_credit"):
        photo_credit(c, st["photo_credit"], iy + ih)
    font(c, 30); t = f"{n:02d}/{total:02d}"; tw = c.text_extents(t)[4]
    c.set_source_rgba(0, 0, 0, 0.55); rrect(c, W - 40 - tw - 36, iy + 24, tw + 36, 52, 26); c.fill()
    c.set_source_rgb(*WHITE); c.move_to(W - 40 - tw - 18, iy + 60); c.show_text(t)
    c.set_source_rgb(*ORANGE); c.rectangle(0, iy + ih, W, 8); c.fill()
    # shrink the headline until everything fits above the footer
    for size in (54, 50, 46, 42):
        c.save()
        c.set_source_rgb(*WHITE); c.rectangle(0, iy + ih + 8, W, H - iy - ih - 8); c.fill()
        y = draw_rich(c, st["headline"], iy + ih + 90, size, W - 100)
        y = plain(c, st["sub"], y + 16, 32 if size >= 50 else 30, W - 140, GREY)
        if st.get("tags"):
            y = plain(c, st["tags"], y + 10, 24, W - 140, ORANGE, bold=True)
        c.restore()
        if y < H - 80:
            break
    else:
        raise SystemExit(f"Story {n} ({st['key']}) is too long for the slide; shorten the headline or sub.")
    font(c, 24, False, "Inter"); c.set_source_rgb(*GREY)
    c.move_to(60, H - 48); c.show_text("Source: " + st["sources"])
    font(c, 26); sw = HANDLE if last else "SWIPE \u00bb"
    c.set_source_rgb(*(NAVY if last else ORANGE)); c.move_to(W - 60 - c.text_extents(sw)[4], H - 48); c.show_text(sw)
    save(s, out)


# circle slots on the cover: (cx, cy, r)
CIRCLES = [(200, 235, 120), (860, 265, 150), (185, 515, 112), (870, 640, 135), (215, 790, 115), (590, 765, 92)]


def cover_slide(post, img_dir, out):
    cv = post["cover"]
    dark = cv.get("theme") == "dark"  # alternates with the tile before it on the profile grid
    bg, title, accent, muted = (NAVY, WHITE, AMBER, (0.72, 0.75, 0.82)) if dark else (WHITE, NAVY, ORANGE, GREY)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    c.set_source_rgb(*bg); c.paint(); header(c)
    iy, ih = 96, 830
    c.set_source_surface(cover_surface(f"{img_dir}/{cv['background']}.jpg", W, ih), 0, iy); c.paint()
    g = cairo.LinearGradient(0, iy, 0, iy + ih)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.25); g.add_color_stop_rgba(0.5, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    c.set_source(g); c.rectangle(0, iy, W, ih); c.fill()
    for key, (cx, cy, r) in zip(cv["circles"], CIRCLES):
        surf = cover_surface(f"{img_dir}/{key}.jpg", 2 * r, 2 * r)
        c.save(); c.arc(cx, cy, r, 0, 2 * math.pi); c.clip(); c.set_source_surface(surf, cx - r, cy - r); c.paint(); c.restore()
        c.set_source_rgb(*WHITE); c.set_line_width(9); c.arc(cx, cy, r, 0, 2 * math.pi); c.stroke()
        c.set_source_rgb(*AMBER); c.set_line_width(4); c.arc(cx, cy, r + 7, 0, 2 * math.pi); c.stroke()
    c.set_source_rgb(*ORANGE); c.rectangle(0, iy + ih, W, 8); c.fill()
    y0 = iy + ih + 70
    yy, mm, dd = post["date"].split("-")
    k = f"{int(dd)} {MONTHS[int(mm) - 1]} {yy}  \u00b7  {len(post['stories'])} STORIES  \u00b7  TECH \u00b7 AI \u00b7 INDIA \u00b7 MARKETS"
    font(c, 26); c.set_source_rgb(*muted); c.move_to((W - c.text_extents(k)[4]) / 2, y0); c.show_text(k)
    font(c, 80); t1 = "WHAT'S HAPPENING"; f = min(1, (W - 110) / c.text_extents(t1)[4]); font(c, 80 * f)
    c.set_source_rgb(*title); c.move_to((W - c.text_extents(t1)[4]) / 2, y0 + 96); c.show_text(t1)
    t2 = "IN THE WORLD"
    c.set_source_rgb(*accent); c.move_to((W - c.text_extents(t2)[4]) / 2, y0 + 96 + 88 * f); c.show_text(t2)
    font(c, 22, False, "Inter"); t = "AI-assisted \u00b7 photo credits on each slide"
    c.set_source_rgb(*muted); c.move_to((W - c.text_extents(t)[4]) / 2, H - 92); c.show_text(t)
    font(c, 24); c.set_source_rgb(*title); c.move_to(50, H - 40); c.show_text(HANDLE)
    sw = "SWIPE \u00bb"; c.set_source_rgb(*accent); c.move_to(W - 50 - c.text_extents(sw)[4], H - 40); c.show_text(sw)
    save(s, out)


def close_slide(post, out):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    c.set_source_rgb(*NAVY); c.paint()
    globe(c, W / 2, 400, 120)
    font(c, 70); t = "That's today's"; c.set_source_rgb(*WHITE); c.move_to((W - c.text_extents(t)[4]) / 2, 680); c.show_text(t)
    font(c, 96); t = "Duniya Daily."; c.set_source_rgb(*AMBER); c.move_to((W - c.text_extents(t)[4]) / 2, 800); c.show_text(t)
    y = plain(c, f"Follow {HANDLE} for the top stories in tech, AI, India and markets, every evening at {POST_TIME}.",
              900, 38, W - 160, (0.85, 0.88, 0.94))
    plain(c, post.get("question", "Which story surprised you most? Comment below."), y + 30, 38, W - 160, WHITE, bold=True)
    font(c, 24, False, "Inter"); t = "Photo credits on each slide \u00b7 AI-assisted"
    c.set_source_rgb(0.6, 0.65, 0.75); c.move_to((W - c.text_extents(t)[4]) / 2, H - 50); c.show_text(t)
    save(s, out)


def main(folder):
    post = json.load(open(os.path.join(folder, "post.json"), encoding="utf-8"))
    img_dir = os.path.join(folder, "img")
    out_dir = os.path.join(folder, "slides")
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        os.remove(os.path.join(out_dir, f))
    stories = post["stories"]
    total = len(stories)
    if total + 1 > 10:
        raise SystemExit(f"{total} stories + cover = {total + 1} slides; the Instagram API allows 10.")
    if len(post["cover"]["circles"]) > len(CIRCLES):
        raise SystemExit("The cover has room for 6 circles at most.")
    cover_slide(post, img_dir, os.path.join(out_dir, "01.jpg"))
    for i, st in enumerate(stories, 1):
        story_slide(st, i, total, img_dir, os.path.join(out_dir, f"{i + 1:02d}.jpg"))
    with open(os.path.join(folder, "caption.txt"), "w", encoding="utf-8") as fh:
        fh.write(post["caption"].strip() + "\n")
    print(f"Rendered {total + 1} slides into {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1])
