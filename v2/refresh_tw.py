"""Write stock_us.tsv from a Triple Whale answer: python v2/refresh_tw.py answer.json limits.json

answer.json is the answer to SQL below (python v2/refresh_tw.py --sql prints it), saved outside this repository.
limits.json holds one day of US sales per product: {"default": 5, "limits": {"<product id>": n}}. It stays outside too.
in_stock = 1 only when the product is active and US stock, minus US units sold since Triple Whale's last sync, is above that limit.
Triple Whale can't tell whether a page is live on the website: check the pages of the products first and name the ones
that are missing with --not-live <product id>. Prices are kept as they are in stock_us.tsv; refresh.py is the one that reads them.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_AGE = timedelta(hours=36)  # older syncs are refused
SQL = """WITH stock AS (SELECT product_id, product_status, inventory_synced_at, v.variant_id AS variant_id, arraySum(x -> if(tupleElement(x, 'location_id') IN ('118247391574', '109155713366'), coalesce(tupleElement(x, 'quantity'), 0), 0), v.inventory_by_location) AS us_stock FROM products_table ARRAY JOIN variants AS v WHERE product_id IN (%s)), synced AS (SELECT toDateTime(toString(toTimeZone(max(inventory_synced_at), 'Europe/Amsterdam'))) AS local_sync FROM stock), sold AS (SELECT p.variant_id AS variant_id, sum(p.product_name_quantity_sold) AS units FROM orders_table ARRAY JOIN products_info AS p WHERE event_date >= today() - 3 AND created_at > (SELECT local_sync FROM synced) AND shipping_country_code = 'US' AND cancelled_at IS NULL GROUP BY variant_id) SELECT stock.product_id AS product_id, stock.variant_id AS variant_id, stock.product_status AS status, stock.inventory_synced_at AS synced_utc, stock.us_stock AS us_stock, coalesce(sold.units, 0) AS sold_since, stock.us_stock - coalesce(sold.units, 0) AS us_left FROM stock LEFT JOIN sold ON stock.variant_id = sold.variant_id ORDER BY product_id, variant_id"""


def main():
    products = json.loads((HERE / "creative.json").read_text())["products"]
    if sys.argv[1] == "--sql":
        print(SQL % ", ".join(f"'{p['id']}'" for p in products))
        return
    answer = json.loads(Path(sys.argv[1]).read_text())
    rule = json.loads(Path(sys.argv[2]).read_text())
    not_live = set(sys.argv[4:]) if sys.argv[3:4] == ["--not-live"] else set()
    got = {r["variant_id"]: r for r in (dict(zip(answer["columns"], row)) for row in answer["rows"])}
    path = HERE / "stock_us.tsv"
    old = [line.split("\t") for line in path.read_text().splitlines()]
    prices = {r[0]: r[1:3] for r in old[1:]}
    flags = {r[0]: r[3] for r in old[1:]}
    rows, changed = ["\t".join(old[0])], []
    for p in products:
        for v in p["variants"]:
            r = got.get(v["id"])
            if not r or v["id"] not in prices:
                sys.exit(f"variant {v['id']} missing; nothing written")
            synced = datetime.fromisoformat(r["synced_utc"]).replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - synced > MAX_AGE:
                sys.exit("Triple Whale's stock is too old; nothing written")
            limit = rule["limits"].get(p["id"], rule["default"])
            flag = str(int(r["status"] == "active" and p["id"] not in not_live and float(r["us_left"]) > limit))
            if flag != flags[v["id"]]:
                changed.append(f"{p['title']} {v['id']}: {'in' if flag == '1' else 'out of'} stock")
            rows.append("\t".join((v["id"], *prices[v["id"]], flag)))
    path.write_text("\n".join(rows) + "\n")
    print(len(rows) - 1, "items,", sum(r.endswith("\t1") for r in rows), "in stock;", "; ".join(changed) or "no change")


if __name__ == "__main__":
    main()
