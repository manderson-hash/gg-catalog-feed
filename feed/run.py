"""Build Golden Grip's supplementary feed for the Meta catalog from data/products.tsv.

data/products.tsv is written twice a day by a Claude routine (see tools/build_products.py).
It holds variant_id, price, compare_at, image_url and a 0/1 US sold-out flag. No stock counts.

Writes site/us_country_feed.csv (the live feed: id, override=US, availability for every variant),
plus site/supp_feed.csv and site/img/*.jpg (tagged images, not connected yet), published by GitHub Pages.
Per row (id = Shopify variant id = Meta retailer_id):
  custom_label_4 = us_sold_out when US stock is below 1.5 days of US sales (see tools/build_products.py)
  image[0]       = plain Shopify image, tag gg_plain
  image[1..]     = templated images, tags gg_<style> and gg_<style>_4x5
A style whose rule isn't met (e.g. no sale price) gets the plain image under its tag,
so every ad always finds its tag.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import os
import sys
import urllib.request
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import templates as T  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "feed_config.json").read_text())
LABEL = "us_sold_out"
SIZES = {"1x1": (1080, 1080), "4x5": (1080, 1350)}


def fetch_image(url, cache):
    f = cache / (hashlib.sha1(url.encode()).hexdigest() + ".img")
    if not f.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "gg-catalog-feed"})
        with urllib.request.urlopen(req, timeout=60) as r:
            f.write_bytes(r.read())
    return Image.open(f).convert("RGB")


def main():
    out = ROOT / "site"
    img_dir, cache = out / "img", ROOT / ".cache" / "src"
    img_dir.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    base_url = os.environ["PAGES_BASE_URL"].rstrip("/") + "/img/"
    cfg = {"event": CFG["event"], "today": dt.date.today(), "low_stock": CFG.get("low_stock", 50),
           "sale_end": dt.date.fromisoformat(CFG["sale_end"]) if CFG.get("sale_end") else dt.date.min}

    with open(ROOT / "data" / "products.tsv", newline="") as f:
        items = list(csv.DictReader(f, delimiter="\t"))
    if len(items) < CFG["min_rows"]:
        sys.exit(f"only {len(items)} rows in products.tsv; not publishing")
    if any(i["us_sold_out"] not in ("0", "1") or not i["variant_id"].isdigit() for i in items):
        sys.exit("products.tsv has a bad row; not publishing")

    # US country feed: Meta overrides only US availability; every other field and country is untouched.
    with open(out / "us_country_feed.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "override", "availability"])
        for it in items:
            w.writerow([it["variant_id"], "US", "out of stock" if it["us_sold_out"] == "1" else "in stock"])

    tags = [(st, sz) for st in CFG["styles"] for sz in SIZES]
    rows, labelled, rendered, failed = [], 0, 0, 0
    for it in items:
        src = it["image_url"]
        if not src:
            continue
        lab = LABEL if it["us_sold_out"] == "1" else ""
        labelled += bool(lab)
        row = {"id": it["variant_id"], "custom_label_4": lab, "image[0].url": src, "image[0].tag[0]": "gg_plain"}
        p = {"price": it["price"], "compare_at": it["compare_at"] or None, "currency": CFG.get("currency", "EUR"),
             "title": ""}
        img = None
        for i, (style, size) in enumerate(tags, start=1):
            w, h = SIZES[size]
            tag = f"gg_{style}" + ("" if size == "1x1" else "_4x5")
            # name from the inputs: an unchanged image keeps its URL, so Meta doesn't refetch it
            key = hashlib.sha1(json.dumps([style, size, src, p, cfg["event"], str(cfg["sale_end"]),
                                           CFG.get("template_version", 1)]).encode()).hexdigest()[:12]
            name = f"{it['variant_id']}_{style}_{size}_{key}.jpg"
            url = base_url + name
            if not (img_dir / name).exists():
                res = None
                try:
                    if img is None:
                        img = fetch_image(src, cache)
                    res = T.STYLES[style](img, p, w, h, cfg)
                except Exception as e:  # one bad image never stops the feed
                    failed += 1
                    print(f"image failed for {it['variant_id']}: {e}")
                if res is None:
                    url = src  # rule not met or render failed: plain image under this tag
                else:
                    buf = io.BytesIO(); res.save(buf, "JPEG", quality=88)
                    (img_dir / name).write_bytes(buf.getvalue()); rendered += 1
            row[f"image[{i}].url"], row[f"image[{i}].tag[0]"] = url, tag
        rows.append(row)

    keep = {Path(r[k]).name for r in rows for k in r if k.endswith(".url")}
    for f in img_dir.iterdir():
        if f.name not in keep:
            f.unlink()
    with open(out / "supp_feed.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    (out / "status.json").write_text(json.dumps({
        "built_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "rows": len(rows), "us_sold_out": labelled,
        "us_country_feed_rows": len(items), "us_out_of_stock": sum(i["us_sold_out"] == "1" for i in items), "rendered_this_run": rendered,
        "image_failures": failed, "styles": CFG["styles"]}))
    (out / ".nojekyll").write_text("")
    print(f"{len(rows)} rows, {labelled} labelled {LABEL}, {rendered} rendered, {failed} failed")


if __name__ == "__main__":
    main()
