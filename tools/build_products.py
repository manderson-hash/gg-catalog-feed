"""Turn the routine's raw Shopify pages into data/products.tsv, with NO stock quantities.

The routine saves each page of its Shopify query, exactly as returned, outside the repo
(e.g. /tmp/gg/page1.json, page2.json, ...). This script:
  - checks every page parses, the last page says hasNextPage=false, and there are enough rows
  - works out the US sold-out flag from DROPPTX01 stock (<= buffer), here, in memory
  - writes only: variant_id, price, compare_at, image_url, us_sold_out (0/1)
Quantities never reach the repo, the feed or the logs.

Usage: python tools/build_products.py /tmp/gg/page*.json --out data/products.tsv
"""
import argparse
import csv
import json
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


def us_units(inv):
    """Units at the US warehouse for one inventory item; None = untracked (never flagged)."""
    inv = inv or {}
    if not inv.get("tracked"):
        return None
    lvl = inv.get("inventoryLevel")
    if lvl is None:
        return 0  # tracked but no Fort Worth record: the US can't ship it
    q = lvl.get("quantities") or []
    return q[0]["quantity"] if q else None


def sold_out(v):
    """1 = the US can't ship it (at or under the buffer).
    Bundles (requiresComponents) are judged by their parts: how many full bundles
    the Fort Worth stock of the parts can make. Untracked items (gift cards, ebooks) are never flagged."""
    comps = ((v.get("productVariantComponents") or {}).get("nodes")) or []
    if v.get("requiresComponents") and comps:
        can_make = None
        for c in comps:
            u = us_units((c.get("productVariant") or {}).get("inventoryItem"))
            if u is None:
                continue
            n = u // max(1, int(c.get("quantity") or 1))
            can_make = n if can_make is None else min(can_make, n)
        return 0 if can_make is None else int(can_make <= CFG["buffer"])
    u = us_units(v.get("inventoryItem"))
    return 0 if u is None else int(u <= CFG["buffer"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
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
        w = csv.writer(f, delimiter="\t")
        w.writerow(["variant_id", "price", "compare_at", "image_url", "us_sold_out"])
        w.writerows(rows)
    print(f"{len(rows)} variants, {flagged} flagged us_sold_out -> {a.out}")


if __name__ == "__main__":
    main()
