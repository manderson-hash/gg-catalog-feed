"""Copy this run's Shopify query pages out of the Claude session log, byte-exact.

The routine fetches productVariants pages with the Shopify connector. Retyping that
JSON into files is slow and error-prone, so this script finds the tool results in the
newest session log under ~/.claude/projects and writes them as page1.json, page2.json...
It also saves the latest ShopifyQL US sales result (product_variant_id, quantity_ordered) as sales.json.
Usage: python3 tools/extract_pages.py --out /tmp/gg
"""
import argparse, glob, json, os, sys, time

def texts(o):
    if isinstance(o, dict):
        if o.get("type") == "tool_result":
            c = o.get("content")
            if isinstance(c, str):
                yield c
            elif isinstance(c, list):
                for x in c:
                    if isinstance(x, dict) and x.get("type") == "text":
                        yield x.get("text", "")
        for v in o.values():
            yield from texts(v)
    elif isinstance(o, list):
        for v in o:
            yield from texts(v)

def pages_in(path):
    found, sales = {}, None
    with open(path, errors="replace") as fh:
        for line in fh:
            if 'FROM sales' in line and 'product_variant_id' in line:
                try:
                    rec = json.loads(line)
                except Exception:
                    rec = None
                for t in texts(rec) if rec else []:
                    t = t.strip()
                    if t.startswith('{"query":"FROM sales'):
                        try:
                            d = json.loads(t)
                            if [c["name"] for c in d["columns"]] == ["product_variant_id", "quantity_ordered"]:
                                sales = d  # a later result wins
                        except Exception:
                            pass
            if '"productVariantComponents' not in line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            for t in texts(rec):
                t = t.strip()
                if not t.startswith('{"data":{"productVariants"'):
                    continue
                try:
                    d = json.loads(t)
                    nodes = d["data"]["productVariants"]["nodes"]
                except Exception:
                    continue
                if nodes and "legacyResourceId" in nodes[0] and "media" in nodes[0]:
                    found[nodes[0]["legacyResourceId"]] = d  # a later copy of the same page wins
    return found, sales

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    logs = sorted(glob.glob(os.path.expanduser("~/.claude/projects/**/*.jsonl"), recursive=True),
                  key=os.path.getmtime, reverse=True)
    logs = [p for p in logs if time.time() - os.path.getmtime(p) < 3 * 3600]
    for p in logs:
        found, sales = pages_in(p)
        if found:
            os.makedirs(a.out, exist_ok=True)
            if sales is None:
                sys.exit("query pages found but no US sales result in the same session log; run the sales query first")
            with open(os.path.join(a.out, "sales.json"), "w") as fh:
                json.dump(sales, fh)
            for i, k in enumerate(sorted(found, key=int), 1):
                with open(os.path.join(a.out, f"page{i}.json"), "w") as fh:
                    json.dump(found[k], fh)
            print(f"{len(found)} pages and sales.json written to {a.out}")
            return
    sys.exit("no query pages found in a recent session log; save them by hand instead")

if __name__ == "__main__":
    main()
