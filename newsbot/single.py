"""Draw one image post (1080x1350) in Duniya Daily style.

theme "light": cream tile, navy text. theme "dark": navy tile, white text.
They alternate on the profile grid, so the 3-wide grid forms a checkerboard.
With no photo, a large globe and the category fill the photo area.
"""
import math, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "generator"))
import cairocffi as cairo  # noqa: E402
from render import (W, H, NAVY, AMBER, ORANGE, INK, GREY, WHITE, HANDLE, font, cover_surface,  # noqa: E402
                    rrect, globe, rich_lines, plain, pill, save, photo_credit)

CREAM = (0.985, 0.968, 0.94)
DEEP = (9 / 255, 17 / 255, 36 / 255)
THEMES = {
    "light": {"bg": CREAM, "bar": NAVY, "text": INK, "muted": GREY, "accent": ORANGE, "kicker": ORANGE},
    "dark": {"bg": NAVY, "bar": DEEP, "text": WHITE, "muted": (0.72, 0.75, 0.82), "accent": AMBER, "kicker": AMBER},
}


def rich(c, text, y, size, width, col, acc, lh=1.18):
    text = re.sub(r"\]([,.;:!?])", r"\1]", text)  # keep "Name," together instead of "Name ,"
    font(c, size)
    lines, wid = rich_lines(c, text, width)
    sp = c.text_extents(" ")[4]
    for ln in lines:
        x = (W - wid(ln)) / 2
        for w, hl in ln:
            c.set_source_rgb(*(acc if hl else col)); c.move_to(x, y); c.show_text(w)
            x += c.text_extents(w)[4] + sp
        y += size * lh
    return y


def draw(post, photo, out, theme="light"):
    t = THEMES[theme]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    c.set_source_rgb(*t["bg"]); c.paint()
    # brand bar
    c.set_source_rgb(*t["bar"]); c.rectangle(0, 0, W, 96); c.fill()
    font(c, 34); name = "DUNIYA DAILY"; tw = c.text_extents(name)[4]; x0 = (W - tw - 70) / 2
    globe(c, x0 + 24, 48, 20); c.set_source_rgb(*WHITE); c.move_to(x0 + 70, 62); c.show_text(name)
    # kicker
    k = post["kicker"].upper()
    font(c, 50); kw = c.text_extents(k)[4]
    if kw > W - 100:
        font(c, 50 * (W - 100) / kw); kw = c.text_extents(k)[4]
    c.set_source_rgb(*t["kicker"]); c.move_to((W - kw) / 2, 170); c.show_text(k)
    # photo area
    iy, ih = 200, 600
    if photo:
        c.set_source_surface(cover_surface(photo, W, ih), 0, iy); c.paint()
        g = cairo.LinearGradient(0, iy + ih - 160, 0, iy + ih)
        g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.45)
        c.set_source(g); c.rectangle(0, iy + ih - 160, W, 160); c.fill()
    else:
        c.set_source_rgb(*(NAVY if theme == "light" else DEEP)); c.rectangle(0, iy, W, ih); c.fill()
        c.save(); c.set_source_rgba(1, 1, 1, 0.06); c.set_line_width(2)
        for r in range(80, 700, 70):
            c.arc(W / 2, iy + ih / 2, r, 0, 2 * math.pi); c.stroke()
        c.restore()
        globe(c, W / 2, iy + ih / 2 - 30, 150)
        font(c, 40); lbl = post["tag"].replace(" · ", "  ·  ")
        c.set_source_rgb(*WHITE); c.move_to((W - c.text_extents(lbl)[4]) / 2, iy + ih - 70); c.show_text(lbl)
    if photo:
        pill(c, post["tag"].upper(), 40, iy + ih - 74)
        if post.get("photo_credit"):
            photo_credit(c, post["photo_credit"], iy + ih)
    c.set_source_rgb(*ORANGE); c.rectangle(0, iy + ih, W, 8); c.fill()
    # text, shrinking until it fits above the footer
    more = post.get("read_more")
    for size in (58, 54, 50, 46, 42):
        c.save(); c.set_source_rgb(*t["bg"]); c.rectangle(0, iy + ih + 8, W, H - iy - ih - 8); c.fill(); c.restore()
        y = rich(c, post["headline"], iy + ih + 92, size, W - 100, t["text"], t["accent"])
        if post.get("sub"):
            y = plain(c, post["sub"], y + 16, 32 if size >= 50 else 30, W - 140, t["muted"])
        if more:
            y = plain(c, "Read more in the caption \u2193", y + 12, 26, W - 140, t["accent"], bold=True, face="Montserrat")
        if y < H - 85:
            break
    else:
        raise SystemExit("The headline and summary don't fit on the image.")
    font(c, 24, False, "Inter"); c.set_source_rgb(*t["muted"])
    c.move_to(60, H - 48); c.show_text("Source: " + post["source"])
    font(c, 26); c.set_source_rgb(*t["accent"]); c.move_to(W - 60 - c.text_extents(HANDLE)[4], H - 48); c.show_text(HANDLE)
    save(s, out)
