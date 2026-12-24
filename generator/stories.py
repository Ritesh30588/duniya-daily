"""Draw a Story (1080x1920) from a post image: the post on a navy background with a soft
shadow, like a post shared to a Story, with a line above and a "full story on our profile" button below."""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1920
NAVY, AMBER, WHITE = (14, 26, 51), (245, 165, 36), (255, 255, 255)
HANDLE = "@theduniyadaily"
BUTTON = (0.5, 0.849)  # centre of the button (share of width and height): the account mention goes here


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
    # The API can't add a link, so the button names the profile, where the post is.
    line, f2 = "Full story on " + HANDLE, font(36)
    tw, cy = d.textlength(line, font=f2), round(BUTTON[1] * H)
    d.rounded_rectangle(((W - tw) / 2 - 44, cy - 42, (W + tw) / 2 + 44, cy + 42), 42, fill=WHITE)
    d.text((W / 2, cy), line, font=f2, fill=NAVY, anchor="mm")
    bg.save(out, "JPEG", quality=93)
