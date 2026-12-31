"""Everyday (no sale) catalog styles. fn(img, p, w, h) -> image, or None when the product lacks the data.
No logo, no price, no sale words. Quotes are customers' exact words from verified Judge.me reviews."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "feed"))
from templates import B5, B7, BLACK, F, GOLD, WHITE, cover, fit, stars, wrap  # noqa: E402

PAPER = (229, 229, 229)  # behind photos that have no background


def flat(img, color=PAPER):
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, color)
        bg.paste(img, mask=img.getchannel("A"))
        return bg
    return img.convert("RGB")


def dark_blur(img, w, h):
    small = cover(img, max(1, w // 8), max(1, h // 8)).filter(ImageFilter.GaussianBlur(5))
    return ImageEnhance.Brightness(small.resize((w, h), Image.LANCZOS)).enhance(.45)


def place(img, p, w, h):
    """Fill the area, or (fit="whole") show the whole photo on a dark blurred copy of itself."""
    if p.get("fit") != "whole":
        return cover(img, w, h, p.get("bias", .45))
    s = min(w / img.width, h / img.height)
    im = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    bg = dark_blur(img, w, h)
    bg.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return bg


def live(img, p, w, h):
    """Control: the photo as the live catalog shows it today, white bars added to make a square."""
    s = min(w / img.width, h / img.height)
    im = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    c = Image.new("RGB", (w, h), WHITE)
    c.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return c


def clean(img, p, w, h):
    return place(img, p, w, h)


def review(img, p, w, h):
    """Gold frame, five stars and one real five star review."""
    q = p.get("quote")
    if not q or p.get("reviews", 0) < p["min_reviews"]:
        return None
    m, px, q = 22, 44, "\u201c" + q + "\u201d"
    d0 = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    size = 56
    while True:
        f = F(B7, size)
        lines = wrap(d0, q, f, w - 2 * m - 2 * px)
        if len(lines) == 1 or (size <= 46 and len(lines) <= 2) or size <= 34:
            break
        size -= 2
    n, bw = len(lines), w - 2 * m - 2 * px  # even out the lines, so no word stands alone
    while n > 1 and len(wrap(d0, q, f, bw - 10)) == n:
        bw -= 10
    lines = wrap(d0, q, f, bw)
    lh = int(size * 1.2)
    y = h - m - (26 + 42 + 14 + lh * n + 24)
    c = Image.new("RGB", (w, h), BLACK)
    c.paste(place(img, p, w - 2 * m, y - m), (m, m))
    d = ImageDraw.Draw(c)
    stars(d, m + px, y + 26, 42, 5)
    d.text((w - m - px, y + 26), p["author"], font=F(B5, 36), fill=GOLD, anchor="ra")
    for i, line in enumerate(lines):
        d.text((m + px, y + 82 + i * lh), line, font=f, fill=WHITE, anchor="la")
    d.rectangle((m, m, w - m - 1, h - m - 1), outline=GOLD, width=6)
    d.rectangle((m, y - 3, w - m - 1, y + 2), fill=GOLD)
    return c


def benefits(img, p, w, h):
    """Three benefits from the product page, average rating and review count. No product name: the ad shows it below."""
    b = (p.get("bullets") or [])[:3]
    if len(b) < 3 or p.get("reviews", 0) < p["min_reviews"]:
        return None
    x, top = 44, h - 236
    c = Image.new("RGB", (w, h), BLACK)
    c.paste(place(img, p, w, top), (0, 0))
    d = ImageDraw.Draw(c)
    d.rectangle((0, top, w, top + 6), fill=GOLD)
    for i, t in enumerate(b):
        yy = top + 36 + i * 62
        d.ellipse((x, yy, x + 42, yy + 42), fill=GOLD)
        d.line([(x + 11, yy + 22), (x + 19, yy + 30), (x + 31, yy + 13)], fill=BLACK, width=6)
        d.text((x + 60, yy + 21), t, font=fit(d, t, B7, 42, w - 2 * x - 60 - (270 if i < 2 else 0)), fill=WHITE, anchor="lm")
    sw = stars(d, -2000, 0, 42, p["rating"])
    stars(d, w - x - sw, top + 36, 42, p["rating"])
    d.text((w - x, top + 36 + 62 + 21), f"{p['reviews']} reviews", font=F(B7, 36), fill=WHITE, anchor="rm")
    return c


STYLES = {"gg_clean": clean, "gg_live": live, "gg_review": review, "gg_benefits": benefits}


def render(style, raw, p, size):
    img = flat(raw, WHITE if style == "gg_live" else PAPER)
    if size == "1x1":
        return STYLES[style](img, p, 1080, 1080)
    if size == "4x5":
        return STYLES[style](img, p, 1080, 1350)
    card = STYLES[style](img, p, 1080, 1080)  # 9:16: the card sits where Stories and Reels leave room
    if card is None:
        return None
    c = dark_blur(img, 1080, 1920)
    c.paste(card, (0, 200))
    return c
