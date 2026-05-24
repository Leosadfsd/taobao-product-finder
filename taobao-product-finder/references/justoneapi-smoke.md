# Just One API Smoke Test Template

This file is a public template. It intentionally does not include real product
IDs, shop names, prices, account balance, quota values, or raw API payloads.

## Prerequisites

- `JUSTONEAPI_TOKEN` is set in your own environment.
- `TAOBAO_PRODUCT_PROVIDER=justoneapi` is optional but useful for auto mode.
- `JUSTONEAPI_BASE_URL` is optional and defaults to
  `https://api.justoneapi.com`.

## Search Smoke

Command shape:

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V to 5V 3A power module under 20 RMB" `
  --provider thirdparty `
  --top-n 3 `
  --format json `
  --timeout 60
```

Pass criteria:

- Provider selected: `justoneapi`.
- Output contains zero credentials.
- Output contains at least one normalized candidate, or a clear provider
  business error.
- Successful candidates preserve title and item URL.
- Price, volume, shop, location, and image URL are preserved when the provider
  returns them.

Example public row shape:

| Rank | Item ID | Title | Price | Volume | Shop | Location |
| ---: | --- | --- | ---: | ---: | --- | --- |
| 1 | `EXAMPLE_ITEM_ID` | Example product title | 0.00 | 0 | Example shop | Example location |

## Detail Smoke

Command shape:

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "https://item.taobao.com/item.htm?id=EXAMPLE_ITEM_ID" `
  --provider thirdparty `
  --top-n 1 `
  --format json `
  --timeout 60
```

Pass criteria:

- Detail lookup returns normalized item identity fields, or a clear provider
  business error.
- Missing fields are left empty and reported; they are not fabricated.
- The token is not printed or written to disk.

## Notes

Search results are usually the better source for comparison rows. Detail
lookups are useful for item URL confirmation and future SKU-oriented work.
