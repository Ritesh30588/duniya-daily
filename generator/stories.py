"""Turn a published carousel into Instagram Stories (1080x1920), one per slide.

Usage: python generator/stories.py posts/2026-12-19 [--slides 1,2,3]

Reads   posts/<date>/slides/*.jpg
Writes  posts/<date>/stories/NN.jpg

Each slide sits on a navy background with a soft shadow, like a post shared to a Story,
with "New post every day at 8 PM" above and the handle below.
STORY_SLIDES picks which slides to share (default: all), for example "1,2,3,4,5".
"""
import argparse, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1920
NAVY, AMBER, WHITE = (14, 26, 51), (245, 165, 36), (255, 255, 255)
HANDLE = "@theduniyadaily"


def font(size, bold=True):
    p = os.path.join(ROOT, "fonts", "Montserrat-VariableFont.ttf" if bold else "Inter-Regular.otf")
    f = ImageFont.truetype(p, size)
    if bold:
        try:
            f.set_variation_by_name("Bold")
        except Exception:
            pass
    return f


def story(slide, out, top):
    bg = Image.new("RGB", (W, H), NAVY)
    sw, sh = 900, 1125  # the 1080x1350 slide at 83%
    s = Image.open(slide).convert("RGB").resize((sw, sh), Image.LANCZOS)
    x, y = (W - sw) // 2, (H - sh) // 2 + 20
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((x + 10, y + 18, x + sw + 10, y + sh + 18), 28, fill=170)
    bg.paste((0, 0, 0), (0, 0), shadow.filter(ImageFilter.GaussianBlur(24)))
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sw, sh), 28, fill=255)
    bg.paste(s, (x, y), mask)
    d = ImageDraw.Draw(bg)
    f = font(44)
    d.text(((W - d.textlength(top, font=f)) / 2, y - 120), top, font=f, fill=AMBER)
    f2 = font(36, bold=False)
    d.text(((W - d.textlength(HANDLE, font=f2)) / 2, y + sh + 60), HANDLE, font=f2, fill=WHITE)
    bg.save(out, "JPEG", quality=93)


def main(folder, picks=None):
    slides_dir = os.path.join(folder, "slides")
    slides = sorted(f for f in os.listdir(slides_dir) if f.endswith(".jpg"))
    if picks:
        slides = [s for i, s in enumerate(slides, start=1) if i in picks]
    out_dir = os.path.join(folder, "stories")
    os.makedirs(out_dir, exist_ok=True)
    for i, s in enumerate(slides, start=1):
        top = "YESTERDAY'S TOP STORIES" if i == 1 else "NEW POST EVERY DAY AT 8 PM"
        story(os.path.join(slides_dir, s), os.path.join(out_dir, s), top)
    print(f"{len(slides)} Stories in {out_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--slides", default=os.environ.get("STORY_SLIDES", ""))
    a = ap.parse_args()
    main(a.folder, {int(x) for x in a.slides.split(",") if x.strip()} or None)
