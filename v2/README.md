# Second catalog: everyday images by product

Feeds a separate Meta catalog. It never touches the live catalog, its product sets or the Shopify feed.

- `creative.json`: per product the photo and crop, one real five star review (exact words) and three benefits from the product page.
- `stock_us.tsv`: US price and a 0/1 in stock flag per variant. No stock counts, this repository is public.
- `refresh.py`: writes `stock_us.tsv` from a Shopify answer. In stock = live on the website and above one day of US sales. `python v2/refresh.py --query` prints the query.
- `refresh_tw.py`: the same file from a Triple Whale answer, for days when Shopify is on another store. `python v2/refresh_tw.py --sql` prints the query. Prices stay as they were.
- `styles.py`: the layouts. `build.py`: writes `site/v2/us_feed.csv` and the images.

Every item carries every style as a tagged image: `gg_clean`, `gg_live` (today's look, the control), `gg_review`, `gg_benefits`,
each also with `_4x5` and `_9x16`. An ad picks its style by tag, so one catalog and one product set serve a whole test.
Rules: a quote or benefits image needs 15 reviews, and benefits need three bullets; otherwise the clean photo is used.
`custom_label_0 = both_styles` marks the items that belong in a style test.

Another country: add `stock_<market>.tsv` and a line in `MARKETS` in `build.py`.
After a layout change raise `VERSION`, so Meta fetches the new images.
