"""Build the second Meta catalog's feeds: site/v2/<market>_feed.csv and site/v2/img/*.jpg.

creative.json holds quotes, benefits and photos. stock_<market>.tsv holds variant_id, price, compare_at and a
0/1 in_stock flag for that market only (never stock counts); refresh.py writes it from Shopify.
Each item gets every style as a tagged image, so an ad picks its style by tag from one catalog.
A style whose data is missing gets the clean photo under its tag. custom_label_0 = both_styles marks the test items.
"""
import csv
import datetime as dt
import hashlib
import html
import io
import json
import os
import sys
import urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import styles as S  # noqa: E402

ROOT = HERE.parent
VERSION = 1  # raise after a layout change, so images get new names and Meta fetches them again
MARKETS = {"us": ("US", "USD")}
SIZES = {"1x1": "", "4x5": "_4x5", "9x16": "_9x16"}


def fetch(url, cache):
    f = cache / (hashlib.sha1(url.encode()).hexdigest() + ".img")
    if not f.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "gg-catalog-feed"})
        with urllib.request.urlopen(req, timeout=90) as r:
            f.write_bytes(r.read())
    im = Image.open(f)
    im.thumbnail((2400, 2400))
    return im


def main():
    out, cache = ROOT / "site" / "v2", ROOT / ".cache" / "src_v2"
    imgs = out / "img"
    imgs.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    base = os.environ["PAGES_BASE_URL"].rstrip("/") + "/v2/img/"
    C = json.loads((HERE / "creative.json").read_text())
    made, keep, status = {}, set(), {}

    def image(style, size, p, url):
        """Public address of one image; the same inputs always give the same name."""
        data = {k: p.get(k) for k in ("bias", "fit")}
        if style == "gg_review":
            data |= {k: p.get(k) for k in ("quote", "author")}
        if style == "gg_benefits":
            data |= {k: p.get(k) for k in ("bullets", "rating", "reviews")}
        key = hashlib.sha1(json.dumps([VERSION, style, size, url, data], sort_keys=True).encode()).hexdigest()[:14]
        if key in made:
            return made[key]
        name = f"{p['handle']}_{style}_{size}_{key}.jpg"
        if not (imgs / name).exists():
            im = S.render(style, fetch(url, cache), p, size)
            if im is None:
                made[key] = None
                return None
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=90)
            (imgs / name).write_bytes(buf.getvalue())
        keep.add(name)
        made[key] = base + name
        return made[key]

    for market, (country, cur) in MARKETS.items():
        with open(HERE / f"stock_{market}.tsv", newline="") as f:
            stock = {r["variant_id"]: r for r in csv.DictReader(f, delimiter="\t")}
        rows = []
        for prod in C["products"]:
            for v in prod["variants"]:
                p = {"min_reviews": C["min_reviews"], **prod, **{k: x for k, x in v.items() if k != "id"}}
                s = stock[v["id"]]  # a missing variant stops the build; the last good site stays up
                if s["in_stock"] not in ("0", "1") or float(s["price"]) <= 0:
                    sys.exit(f"bad stock row for {v['id']}")
                price, was = float(s["price"]), float(s["compare_at"] or 0)
                row = {"id": v["id"], "item_group_id": prod["id"],
                       "title": prod["title"] + (f", {v['name']}" if v.get("name") else ""),
                       "description": (". ".join(prod["bullets"]) or prod["title"]) + ".",
                       "availability": "in stock" if s["in_stock"] == "1" else "out of stock", "condition": "new",
                       "price": f"{was if was > price else price:.2f} {cur}",
                       "sale_price": f"{price:.2f} {cur}" if was > price else "",
                       "link": f"{C['store']}{prod['handle']}?variant={v['id']}&country={country}",
                       "brand": "Golden Grip", "google_product_category": "990"}
                url, i, real = C["img_base"] + v["img"], 0, set()
                for style in S.STYLES:
                    for size, suffix in SIZES.items():
                        a = image(style, size, p, url)
                        if a:
                            real.add(style)
                        row[f"image[{i}].url"] = a or image("gg_clean", size, p, url)
                        row[f"image[{i}].tag[0]"] = style + suffix
                        i += 1
                row["custom_label_0"] = "both_styles" if {"gg_review", "gg_benefits"} <= real else "photo_only"
                rows.append(row)
        with open(out / f"{market}_feed.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        status[market] = {"items": len(rows), "in_stock": sum(r["availability"] == "in stock" for r in rows),
                          "both_styles": sum(r["custom_label_0"] == "both_styles" for r in rows)}

    cells = []  # one row per distinct photo, to look over every square image at once
    for r in rows:
        urls = [r[f"image[{i}].url"] for i in range(0, len(S.STYLES) * len(SIZES), len(SIZES))]
        if urls not in [c[1] for c in cells]:
            cells.append((r["title"], urls))
    (out / "preview.html").write_text("<meta name=robots content=noindex><body style='background:#333;margin:8px'>" + "".join(
        "<div>" + "".join(f"<img src='{html.escape(u)}' alt='{html.escape(t)}' width=240 style='margin:3px'>" for u in us) + "</div>"
        for t, us in cells))

    for f in imgs.iterdir():
        if f.name not in keep:
            f.unlink()
    (out / "status.json").write_text(json.dumps(
        {"built_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "images": len(keep), **status}))
    print(status, len(keep), "images")


if __name__ == "__main__":
    main()
