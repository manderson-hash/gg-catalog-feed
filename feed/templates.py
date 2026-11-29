"""Golden Grip catalog image templates, modeled on Marpipe's published templates.

GG's own look: Tomorrow (headings, uppercase), Rubik (body), gold #caaa51, black, square corners.
No brand logo on any image (Matt's rule). All text comes from feed/Shopify fields.

Each style: fn(img, p, w, h, cfg) -> PIL image, or None when its condition isn't met
(then the feed falls back to the plain image for that tag).
p fields: title, price, compare_at, currency, rating, reviews, summary, bullets,
review_quote, review_author, stock (stock for the market the tag serves), extra_images (optional).
cfg: event ("BLACK FRIDAY"), sale_end (date), today (date), low_stock (int).
"""
import math
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent.parent / "fonts"
H8, H7 = str(FONTS / "Tomorrow-800.ttf"), str(FONTS / "Tomorrow-700.ttf")
B7, B5 = str(FONTS / "Rubik-700.ttf"), str(FONTS / "Rubik-500.ttf")
GOLD, BLACK, WHITE, GREY = (202, 170, 81), (0, 0, 2), (255, 255, 255), (150, 150, 150)
SYM = {"EUR": "€", "USD": "$", "AUD": "A$", "GBP": "£", "CAD": "C$"}


def F(path, size):
    return ImageFont.truetype(path, size)


def tsize(d, txt, f):
    l, t, r, b = d.textbbox((0, 0), txt, font=f)
    return r - l, b - t, l, t


def put(d, xy, txt, f, fill):
    w, h, ox, oy = tsize(d, txt, f)
    d.text((xy[0] - ox, xy[1] - oy), txt, font=f, fill=fill)
    return w, h


def fit(d, txt, path, size, maxw, minsize=18):
    while size > minsize and tsize(d, txt, F(path, size))[0] > maxw:
        size -= 2
    return F(path, size)


def wrap(d, txt, f, maxw):
    lines, cur = [], ""
    for word in txt.split():
        t = (cur + " " + word).strip()
        if tsize(d, t, f)[0] <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def cover(img, w, h, bias=0.45):
    s = max(w / img.width, h / img.height)
    im = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * bias)
    return im.crop((x, y, x + w, y + h))


def pct(p):
    pr, was = float(p["price"]), float(p.get("compare_at") or 0)
    return round((was - pr) / was * 100) if was > pr else 0


def money(p, v):
    v = float(v)
    s = f"{v:.0f}" if abs(v - round(v)) < 0.005 else f"{v:.2f}"
    return f"{SYM.get(p.get('currency', 'EUR'), '')}{s}"


def stars(d, x, y, size, rating, on=GOLD, off=(90, 90, 90)):
    """Draw 5 stars (polygons, so no font glyph needed); partial fill by rating."""
    for i in range(5):
        cx, cy, r = x + i * size * 1.1 + size / 2, y + size / 2, size / 2
        pts = []
        for k in range(10):
            a = -math.pi / 2 + k * math.pi / 5
            rr = r if k % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=off)
        frac = max(0.0, min(1.0, rating - i))
        if frac > 0:
            mask = Image.new("L", d.im.size, 0)
            md = ImageDraw.Draw(mask)
            md.polygon(pts, fill=255)
            clip = Image.new("L", d.im.size, 0)
            ImageDraw.Draw(clip).rectangle((cx - r, cy - r, cx - r + 2 * r * frac, cy + r), fill=255)
            from PIL import ImageChops
            m = ImageChops.multiply(mask, clip)
            d._image.paste(on, (0, 0), m)
    return int(5 * size * 1.1)


def dominant(img):
    """Most common mid-tone colour of the photo (for Ridge-style dynamic colour)."""
    small = img.resize((60, 60)).convert("RGB").quantize(8).convert("RGB")
    cols = [c for c, _ in Counter(small.getdata()).most_common(8)]
    for c in cols:
        if 40 < sum(c) / 3 < 215:
            return c
    return cols[0]


def ink(bg):
    return BLACK if (0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]) > 150 else WHITE


# ---------------------------------------------------------------- styles

def s_banner(img, p, w, h, cfg):
    """A: bottom black banner, event + % off block (approved Nov 28)."""
    if not pct(p):
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c)
    band = int(h * (0.17 if w == h else 0.15)); y0 = h - band
    d.rectangle((0, y0, w, h), fill=BLACK); d.rectangle((0, y0, w, y0 + 6), fill=GOLD)
    sv = f"{pct(p)}% OFF"; fs = F(H8, int(band * 0.36)); sw, sh, _, _ = tsize(d, sv, fs)
    bw = sw + int(band * 0.6)
    d.rectangle((w - bw, y0 + 6, w, h), fill=GOLD)
    put(d, (w - bw + (bw - sw) / 2, y0 + 6 + (band - 6 - sh) / 2), sv, fs, BLACK)
    fh = fit(d, cfg["event"], H8, int(band * 0.5), w - bw - int(band * 0.5))
    eh = tsize(d, cfg["event"], fh)[1]
    put(d, (int(band * 0.25), y0 + 6 + (band - 6 - eh) / 2), cfg["event"], fh, WHITE)
    return c


def s_frame(img, p, w, h, cfg):
    """B: gold inset frame, event tag top-left, % off badge top-right (approved Nov 28)."""
    if not pct(p):
        return None
    c = Image.new("RGB", (w, h), BLACK); m = 22
    c.paste(cover(img, w - 2 * m, h - 2 * m), (m, m)); d = ImageDraw.Draw(c)
    d.rectangle((m, m, w - m - 1, h - m - 1), outline=GOLD, width=6)
    pad = 52; ft = F(H8, 54); tw, th, _, _ = tsize(d, cfg["event"], ft)
    d.rectangle((pad, pad, pad + tw + 52, pad + th + 40), fill=BLACK)
    d.rectangle((pad, pad + th + 40, pad + tw + 52, pad + th + 46), fill=GOLD)
    put(d, (pad + 26, pad + 20), cfg["event"], ft, GOLD)
    sv = f"{pct(p)}% OFF"; fs = F(H8, 50); sw, sh, _, _ = tsize(d, sv, fs)
    d.rectangle((w - pad - sw - 52, pad, w - pad, pad + sh + 40), fill=GOLD)
    put(d, (w - pad - sw - 26, pad + 20), sv, fs, BLACK)
    return c


def s_color_border(img, p, w, h, cfg):
    """Marpipe 'Dynamic Color' border (Ridge case study): thick border in the photo's own colour."""
    col = dominant(img); b = int(w * 0.06)
    c = Image.new("RGB", (w, h), col); c.paste(cover(img, w - 2 * b, h - 2 * b), (b, b))
    return c


def s_color_panel(img, p, w, h, cfg):
    """Marpipe 'Dynamic Color background': colour taken from the photo, text on it
    (title, rating, price). GG photos aren't cut-outs, so the photo sits on top and the
    colour fills a bottom panel."""
    col = dominant(img); fg = ink(col)
    ph = int(h * 0.70); c = Image.new("RGB", (w, h), col); c.paste(cover(img, w, ph), (0, 0))
    d = ImageDraw.Draw(c); pad = 48; y = ph + 34
    ft = fit(d, p["title"].upper(), H8, 74, int(w * 0.62)); _, th = put(d, (pad, y), p["title"].upper(), ft, fg)
    y += th + 26
    if p.get("rating"):
        sw = stars(d, pad, y, 46, float(p["rating"]), on=fg, off=(col[0] // 2, col[1] // 2, col[2] // 2))
        put(d, (pad + sw + 16, y + 6), f"{float(p['rating']):.1f} ({p['reviews']} reviews)", F(B7, 40), fg)
    pr = F(H8, 72); txt = money(p, p["price"]); pw, _, _, _ = tsize(d, txt, pr)
    put(d, (w - pad - pw, ph + 34 + th + 14), txt, pr, fg)
    return c


def s_pct_circle(img, p, w, h, cfg):
    """Marpipe '% Off' badge: circle in a top corner, number first. Shown when discount >= 10%."""
    if pct(p) < 10:
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); r = int(w * 0.13); cx, cy = w - r - 40, r + 40
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=GOLD)
    f1, f2 = F(H8, int(r * 0.62)), F(H8, int(r * 0.34))
    a = f"{pct(p)}%"; aw, ah, _, _ = tsize(d, a, f1); bw, bh, _, _ = tsize(d, "OFF", f2)
    put(d, (cx - aw / 2, cy - (ah + bh + 8) / 2), a, f1, BLACK)
    put(d, (cx - bw / 2, cy - (ah + bh + 8) / 2 + ah + 8), "OFF", f2, BLACK)
    return c


def s_strike(img, p, w, h, cfg):
    """Marpipe 'Strikethrough pricing' (Latico, Cozy Earth): was-price struck in grey,
    sale price larger in gold, bottom-left block. Without a sale only the price shows."""
    c = cover(img, w, h); d = ImageDraw.Draw(c); pad = 40
    sale = money(p, p["price"]); fs = F(H8, 84); sw, sh, _, _ = tsize(d, sale, fs)
    was = money(p, p["compare_at"]) if pct(p) else ""
    fw = F(H7, 46); ww, wh, _, _ = tsize(d, was, fw) if was else (0, 0, 0, 0)
    bw = max(sw, ww) + 60; bh = sh + (wh + 18 if was else 0) + 56
    d.rectangle((pad, h - pad - bh, pad + bw, h - pad), fill=BLACK)
    y = h - pad - bh + 28
    if was:
        put(d, (pad + 30, y), was, fw, GREY)
        d.line((pad + 26, y + wh / 2 + 2, pad + 34 + ww, y + wh / 2 + 2), fill=GREY, width=5)
        y += wh + 18
    put(d, (pad + 30, y), sale, fs, GOLD)
    return c


def s_rating_bar(img, p, w, h, cfg):
    """Marpipe 'Realtime social proof': stars + rating + review count, bottom strip."""
    if not p.get("rating"):
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); band = int(h * 0.12); y0 = h - band
    d.rectangle((0, y0, w, h), fill=BLACK); d.rectangle((0, y0, w, y0 + 5), fill=GOLD)
    sz = int(band * 0.42); sw = stars(d, 40, y0 + (band - sz) / 2 + 2, sz, float(p["rating"]))
    txt = f"{float(p['rating']):.1f}  |  {p['reviews']} REVIEWS"
    put(d, (40 + sw + 24, y0 + (band - tsize(d, txt, F(H7, int(band * 0.34)))[1]) / 2 + 2), txt, F(H7, int(band * 0.34)), WHITE)
    return c


def s_review_badge(img, p, w, h, cfg):
    """Marpipe circular review badge (Twillory case study): 5 stars + one customer review in a circle."""
    if not p.get("review_quote"):
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); r = int(w * 0.21); cx, cy = 40 + r, h - 40 - r
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE, outline=GOLD, width=8)
    sz = int(r * 0.17); stars(d, cx - 5 * sz * 1.1 / 2, cy - r * 0.62, sz, p.get("review_stars", 5))
    q = f"“{p['review_quote']}”"
    for size in (40, 36, 32, 28, 24, 22):
        f = F(B5, size); lines = wrap(d, q, f, int(r * 1.5)); lh = tsize(d, "Ag", f)[1] + 8
        if len(lines) * lh < r * 0.95:
            break
    y = cy - r * 0.32
    for ln in lines:
        lw = tsize(d, ln, f)[0]; put(d, (cx - lw / 2, y), ln, f, BLACK); y += lh
    a = f"– {p['review_author']}"; fa = F(B7, max(20, size - 6)); aw = tsize(d, a, fa)[0]
    put(d, (cx - aw / 2, y + 6), a, fa, BLACK)
    return c


def s_benefits(img, p, w, h, cfg):
    """Marpipe claim / benefit callouts: product bullets as gold-check rows, left column."""
    bl = p.get("bullets") or []
    if not bl:
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); pad = 40; colw = int(w * 0.62)
    f = F(B7, 40); rows = []
    for b in bl[:3]:
        rows.append(wrap(d, b.upper(), f, colw - 110))
    lh = tsize(d, "AG", f)[1] + 10; y = pad
    for lines in rows:
        bh = len(lines) * lh + 36
        d.rectangle((pad, y, pad + colw, y + bh), fill=BLACK)
        d.rectangle((pad, y, pad + 10, y + bh), fill=GOLD)
        cx, cy = pad + 52, y + bh / 2
        d.ellipse((cx - 18, cy - 18, cx + 18, cy + 18), fill=GOLD)
        d.line((cx - 9, cy, cx - 2, cy + 8, cx + 10, cy - 8), fill=BLACK, width=5, joint="curve")
        ty = y + 18
        for ln in lines:
            put(d, (pad + 86, ty), ln, f, WHITE); ty += lh
        y += bh + 14
    return c


def s_title(img, p, w, h, cfg):
    """Marpipe templated title line ('Title By' / title + description): black top bar with
    product name and the short summary from Shopify."""
    c = cover(img, w, h); d = ImageDraw.Draw(c); pad = 44
    ft = fit(d, p["title"].upper(), H8, 70, w - 2 * pad)
    fb = F(B5, 36); lines = wrap(d, p.get("summary", ""), fb, w - 2 * pad)[:2]
    th = tsize(d, "AG", ft)[1]; lh = tsize(d, "Ag", fb)[1] + 10
    bh = pad + th + 20 + len(lines) * lh + pad - 10
    d.rectangle((0, 0, w, bh), fill=BLACK); d.rectangle((0, bh, w, bh + 6), fill=GOLD)
    put(d, (pad, pad), p["title"].upper(), ft, GOLD); y = pad + th + 20
    for ln in lines:
        put(d, (pad, y), ln, fb, WHITE); y += lh
    return c


def s_low_stock(img, p, w, h, cfg):
    """Marpipe scarcity template: 'Only N left!' when stock is under the threshold.
    Stock must be the stock of the market the tag serves (e.g. a US-only tag)."""
    n = p.get("stock")
    if n is None or n <= 0 or n >= cfg.get("low_stock", 50):
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); band = int(h * 0.11)
    d.rectangle((0, h - band, w, h), fill=GOLD)
    txt = f"ONLY {n} LEFT!"; f = F(H8, int(band * 0.5)); tw, th, _, _ = tsize(d, txt, f)
    put(d, ((w - tw) / 2, h - band + (band - th) / 2), txt, f, BLACK)
    return c


def s_countdown(img, p, w, h, cfg):
    """Marpipe countdown template: 'N DAYS LEFT' strip, 'ENDS TODAY' on the last day.
    Driven by the sale end date in config, not the feed."""
    days = (cfg["sale_end"] - cfg["today"]).days
    if days < 0:
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); band = int(h * 0.13)
    d.rectangle((0, 0, w, band), fill=BLACK); d.rectangle((0, band, w, band + 6), fill=GOLD)
    left = "ENDS TODAY" if days == 0 else f"{days} DAY{'S' if days > 1 else ''} LEFT"
    f1 = F(H8, int(band * 0.42)); lw, lh, _, _ = tsize(d, left, f1)
    d.rectangle((w - lw - 80, 0, w, band), fill=GOLD)
    put(d, (w - lw - 40, (band - lh) / 2), left, f1, BLACK)
    fe = fit(d, cfg["event"], H8, int(band * 0.42), w - lw - 140)
    put(d, (40, (band - tsize(d, cfg["event"], fe)[1]) / 2), cfg["event"], fe, WHITE)
    return c


def s_promo_top(img, p, w, h, cfg):
    """Marpipe sitewide promo top banner ('Spring Splurge: 30% OFF'): event + this item's % off."""
    if not pct(p):
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); band = int(h * 0.16)
    d.rectangle((0, 0, w, band), fill=GOLD)
    txt = f"{cfg['event']}: {pct(p)}% OFF"; f = fit(d, txt, H8, int(band * 0.46), w - 80)
    tw, th, _, _ = tsize(d, txt, f); put(d, ((w - tw) / 2, (band - th) / 2), txt, f, BLACK)
    return c


def s_split(img, p, w, h, cfg):
    """Marpipe multi-image 50/50 split (OTAA, Rhoback): main photo + second photo.
    Needs extra_images; with only one image Marpipe falls back to the main image."""
    ex = p.get("extra_images") or []
    if not ex:
        return None
    c = Image.new("RGB", (w, h), BLACK)
    c.paste(cover(img, w // 2 - 3, h), (0, 0)); c.paste(cover(ex[0], w // 2 - 3, h), (w // 2 + 3, 0))
    return c


def s_inset(img, p, w, h, cfg):
    """Marpipe multi-image 'large shot + inset': second photo in a gold-framed corner inset."""
    ex = p.get("extra_images") or []
    if not ex:
        return None
    c = cover(img, w, h); d = ImageDraw.Draw(c); iw = int(w * 0.34)
    x, y = w - iw - 40, h - iw - 40
    d.rectangle((x - 8, y - 8, x + iw + 8, y + iw + 8), fill=GOLD); c.paste(cover(ex[0], iw, iw), (x, y))
    return c


STYLES = {
    "a_banner": s_banner, "b_frame": s_frame, "color_border": s_color_border,
    "color_panel": s_color_panel, "pct_circle": s_pct_circle, "strike_price": s_strike,
    "rating_bar": s_rating_bar, "review_badge": s_review_badge, "benefits": s_benefits,
    "title_line": s_title, "low_stock": s_low_stock, "countdown": s_countdown,
    "promo_top": s_promo_top, "split_5050": s_split, "inset": s_inset,
}
