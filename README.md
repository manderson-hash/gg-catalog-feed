# GG catalog feed

Feeds for Golden Grip's Meta catalog, refreshed twice a day.

- `us_country_feed.csv` (live): a Meta country feed with `id`, `override = US` and `availability` for every variant. A variant is `out of stock` for the US when US stock (Fort Worth DROPPTX01 + Houston NSS USTX) is below 1.5 days of its own US sales over the last 7 days, with a floor of 5 units. Bundles count from their parts. Only US availability changes; other countries, prices, titles, images and product sets are untouched.
- `supp_feed.csv` (not connected): tagged template images (`gg_plain`, `gg_a_banner`, `gg_b_frame`, plus `_4x5`) for later image tests.

How it runs:
1. A Claude routine reads Shopify through its connector (stock pages plus a ShopifyQL query of US units sold per variant), then runs `tools/extract_pages.py` and `tools/build_products.py`. That writes `data/products.tsv` with variant id, price, compare-at price, image URL and a 0/1 US flag. Stock counts and sales are never written to this repo.
2. The push triggers the GitHub Action, which publishes the feeds to GitHub Pages: `https://<owner>.github.io/gg-catalog-feed/us_country_feed.csv`. `status.json` shows the last build.

Settings are in `feed_config.json`: cover_days, floor, sales_window_days, live styles and event text. Both steps refuse to publish when the data looks wrong (too few rows, a missing page, missing sales, or nearly everything flagged).

The fonts (Tomorrow, Rubik) are under the SIL Open Font License; see `fonts/OFL-*.txt`.
