# GG catalog feed

Supplementary feed for Golden Grip's Meta catalog, refreshed twice a day.

- `custom_label_4 = us_sold_out` when the US warehouses (Fort Worth DROPPTX01 + Houston NSS USTX) have 10 or fewer units combined. A product set that filters this label out keeps US ads off sold-out products, with no product set edits.
- Tagged template images (`gg_plain`, `gg_a_banner`, `gg_b_frame`, plus `_4x5`). An ad picks one with `preferred_image_tags`.

How it runs:
1. A Claude routine (7 AM and 7 PM CT) reads Shopify through its connector, then runs `tools/build_products.py`. That writes `data/products.tsv` with variant id, price, compare-at price, image URL and a 0/1 sold-out flag. Stock counts are never written to this repo.
2. The push triggers the GitHub Action. It renders the images and publishes `supp_feed.csv` to GitHub Pages: `https://<owner>.github.io/gg-catalog-feed/supp_feed.csv`. `status.json` shows the last build.

Settings are in `feed_config.json`: buffer, live styles and event text. Both steps refuse to publish when the data looks wrong (too few rows, a missing page, or nearly everything flagged).

The fonts (Tomorrow, Rubik) are under the SIL Open Font License; see `fonts/OFL-*.txt`.
