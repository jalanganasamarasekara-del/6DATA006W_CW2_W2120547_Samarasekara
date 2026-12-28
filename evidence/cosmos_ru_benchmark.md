RU benchmark (SDK-reported x-ms-request-charge, 20 repeats, 1000 docs)

| operation | items_returned | mean_RU | min_RU | max_RU |
|---|---|---|---|---|
| (a) point read: read_item(id, partition_key) | 1 | 1.0 | 1.0 | 1.0 |
| (b) projected single-partition query | 1 | 2.82 | 2.82 | 2.82 |
| (c) cross-partition query filtering secondary_metric | 400 | 12.89 | 12.89 | 12.89 |
