"""Write stock_us.tsv from a Shopify answer: python v2/refresh.py answer.json

answer.json is the answer to QUERY below with the product ids from creative.json (python v2/refresh.py --query prints both).
in_stock = 1 only when the product is live on the website and US stock is above one day of US sales (product metafield stock_rules.pull_us).
Without that number the item needs more than 5. Stock counts never reach the file: this repository is public.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
US = {"118247391574", "109155713366"}  # US warehouses
DEFAULT_PULL = 5
QUERY = """query($ids:[ID!]!){nodes(ids:$ids){... on Product{id status onlineStoreUrl pull:metafield(namespace:"stock_rules",key:"pull_us"){value}
variants(first:30){nodes{id contextualPricing(context:{country:US}){price{amount currencyCode} compareAtPrice{amount}}
inventoryItem{inventoryLevels(first:15){nodes{location{id} quantities(names:["available"]){quantity}}}}}}}}}"""


def num(gid):
    return gid.rsplit("/", 1)[-1]


def main():
    products = json.loads((HERE / "creative.json").read_text())["products"]
    if sys.argv[1] == "--query":
        print(QUERY, json.dumps({"ids": ["gid://shopify/Product/" + p["id"] for p in products]}), sep="\n")
        return
    data = json.loads(Path(sys.argv[1]).read_text())
    found = {}
    for p in (data.get("data") or data)["nodes"]:
        pull = int((p.get("pull") or {}).get("value") or DEFAULT_PULL)
        for v in p["variants"]["nodes"]:
            c = v["contextualPricing"]
            if c["price"]["currencyCode"] != "USD":
                sys.exit("price is not in USD; nothing written")
            n = sum(q["quantity"] for lv in v["inventoryItem"]["inventoryLevels"]["nodes"]
                    if num(lv["location"]["id"]) in US for q in lv["quantities"])
            ok = p["status"] == "ACTIVE" and bool(p.get("onlineStoreUrl")) and n > pull
            found[num(v["id"])] = (c["price"]["amount"], (c.get("compareAtPrice") or {}).get("amount", ""), int(ok))
    rows = ["variant_id\tprice\tcompare_at\tin_stock"]
    for p in products:
        for v in p["variants"]:
            if v["id"] not in found:
                sys.exit(f"variant {v['id']} missing from the answer; nothing written")
            rows.append("\t".join(map(str, (v["id"], *found[v["id"]]))))
    (HERE / "stock_us.tsv").write_text("\n".join(rows) + "\n")
    print(len(rows) - 1, "items,", sum(r.endswith("\t1") for r in rows), "in stock")


if __name__ == "__main__":
    main()
