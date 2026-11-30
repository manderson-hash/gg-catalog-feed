"""Turn the routine's raw Shopify pages into data/products.tsv, with NO stock quantities.

The routine saves each page of its Shopify query, exactly as returned, outside the repo
(e.g. /tmp/gg/page1.json, page2.json, ...). This script:
  - checks every page parses, the last page says hasNextPage=false, and there are enough rows
  - works out the US sold-out flag here, in memory: a variant is "US sold out" when its US stock
    (Fort Worth + Houston combined) is below cover_days of its own US sales, with a floor
    (feed_config.json: cover_days, floor, sales_window_days). Sales come from /tmp/gg/sales.json,
    the routine's ShopifyQL result (US units per variant over the last sales_window_days).
  - writes only: variant_id, price, compare_at, image_url, us_sold_out (0/1)
Quantities and sales never reach the repo, the feed or the logs.

Usage: python tools/build_products.py /tmp/gg/page*.json --sales /tmp/gg/sales.json --out data/products.tsv
"""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parent.parent / "feed_config.json").read_text())


def image_url(v):
    m = (v.get("media") or {}).get("nodes") or []
    if m and (m[0].get("preview") or {}).get("image"):
        return m[0]["preview"]["image"]["url"]
    fm = (v.get("product") or {}).get("featuredMedia") or {}
    return ((fm.get("preview") or {}).get("image") or {}).get("url") or ""


LEVEL_KEYS = ("fw", "hou", "inventoryLevel")  # query aliases: fw = DROPPTX01 Fort Worth, hou = NSS USTX Houston


def us_units(inv):
    """US units for one inventory item: Fort Worth + Houston added up. None = untracked (never flagged).
    A negative count at one location counts as 0 so it can't cancel stock at the other."""
    inv = inv or {}
    if not inv.get("tracked"):
        return None
    total = 0
    for k in LEVEL_KEYS:
        lvl = inv.get(k)
        if lvl is None:
            continue  # no record at this location
        q = lvl.get("quantities") or []
        if q and q[0].get("quantity") is not None:
            total += max(0, int(q[0]["quantity"]))
    return total  # tracked but no record anywhere in the US = 0, the US can't ship it


SALES = {}


def load_sales(path):
    """ShopifyQL result: {"columns":[...], "rows":[[variant_id, units], ...]}. Returns {variant_id: units}."""
    d = json.loads(Path(path).read_text())
    cols = [c["name"] for c in d["columns"]]
    vi, qi = cols.index("product_variant_id"), cols.index("quantity_ordered")
    out = {}
    for r in d["rows"]:
        if str(r[vi]).isdigit():
            out[str(r[vi])] = max(0, int(r[qi]))
    if len(out) < CFG["min_sales_rows"]:
        sys.exit(f"only {len(out)} variants with US sales in {path}; not writing")
    return out


def needed(vid):
    """US units a variant must have to stay advertised: cover_days of its US sales, at least floor."""
    daily = SALES.get(vid, 0) / CFG["sales_window_days"]
    return max(CFG["floor"], math.ceil(CFG["cover_days"] * daily))


def sold_out(v):
    """1 = the US can't keep up with it (stock below what it needs, see needed()).
    Bundles (requiresComponents) are judged by their parts: how many full bundles
    the US stock (Fort Worth + Houston) of the parts can make. Untracked items (gift cards, ebooks) are never flagged."""
    comps = ((v.get("productVariantComponents") or {}).get("nodes")) or []
    if v.get("requiresComponents") and comps:
        can_make = None
        for c in comps:
            u = us_units((c.get("productVariant") or {}).get("inventoryItem"))
            if u is None:
                continue
            n = u // max(1, int(c.get("quantity") or 1))
            can_make = n if can_make is None else min(can_make, n)
        return 0 if can_make is None else int(can_make < needed(str(v["legacyResourceId"])))
    u = us_units(v.get("inventoryItem"))
    return 0 if u is None else int(u < needed(str(v["legacyResourceId"])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--sales", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    SALES.update(load_sales(a.sales))
    pages = sorted(a.pages, key=lambda p: int(re.findall(r"\d+", Path(p).name)[-1]))
    rows, seen = [], set()
    for i, p in enumerate(pages):
        d = json.loads(Path(p).read_text())
        d = d.get("data", d)
        pv = d["productVariants"]
        last = i == len(pages) - 1
        if pv["pageInfo"]["hasNextPage"] == last:
            sys.exit(f"{p}: hasNextPage={pv['pageInfo']['hasNextPage']} but it is page {i+1} of {len(pages)}; a page is missing")
        for v in pv["nodes"]:
            vid = str(v["legacyResourceId"])
            if not vid.isdigit() or vid in seen:
                sys.exit(f"bad or duplicate variant id {vid!r}")
            seen.add(vid)
            rows.append([vid, v["price"], v.get("compareAtPrice") or "", image_url(v), sold_out(v)])
    if len(rows) < CFG["min_rows"]:
        sys.exit(f"only {len(rows)} variants; not writing")
    flagged = sum(r[4] for r in rows)
    if flagged > 0.9 * len(rows):
        sys.exit(f"{flagged} of {len(rows)} flagged sold out; looks wrong, not writing")
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["variant_id", "price", "compare_at", "image_url", "us_sold_out"])
        w.writerows(rows)
    print(f"{len(rows)} variants, {flagged} flagged us_sold_out -> {a.out}")


if __name__ == "__main__":
    main()
