# API Providers

## Official Taobao Open Platform

Use this provider first when credentials are available.

- Search API: `taobao.tbk.dg.material.optional`
- Detail API: `taobao.item.detail.get`
- Endpoint: `https://eco.taobao.com/router/rest`
- Credentials:
  - `TAOBAO_APP_KEY`
  - `TAOBAO_APP_SECRET`
  - `TAOBAO_ADZONE_ID` for material search
- Useful search inputs:
  - `q`: keyword
  - `start_price`, `end_price`: price range
  - `is_tmall`: Tmall-only filter
  - `need_free_shipment`: free-shipping filter
  - `sort`: `total_sales_des`, `price_asc`, `price_des`, `match`
- Useful detail modules:
  - `item`
  - `price`
  - `delivery`
  - `skuBase`
  - `skuCore`
  - `trade`
  - `feature`
  - `props`

The official API still requires signed TOP requests. Do not log or persist the app secret.

## Just One API

Use this as the preferred third-party provider when official Taobao app creation is blocked or slow.

- Search API: `/api/taobao/search-item-list/v1`
- Detail API: `/api/taobao/get-item-detail/v4`
- Credentials:
  - `JUSTONEAPI_TOKEN`
  - Optional `JUSTONEAPI_BASE_URL`, default `https://api.justoneapi.com`
  - Optional `TAOBAO_PRODUCT_PROVIDER=justoneapi` to force this provider in auto mode
- Search inputs:
  - `keyword`
  - `sort`: `_sale`, `_bid`, `bid`, `_coefp`
  - `tmall`
  - `startPrice`
  - `endPrice`
  - `page`
  - China mainland base URL option: `http://47.117.133.51:30015`

Treat this as a paid/third-party data source. Respect quota, balance, permission, and rate-limit errors. Common business failures include invalid token, collection failure, rate limit, daily quota, permission shortage, and insufficient balance.

## Onebound

This provider is reserved for future implementation because deployments and endpoints vary by account.

- Credentials:
  - `ONEBOUND_KEY`
  - `ONEBOUND_ENDPOINT`
- Intended capabilities:
  - keyword search
  - item detail
  - SKU detail
  - shop item list

Do not guess endpoint paths. Add the implementation only after the exact account documentation is available.

## Browser Assist

Browser assist is a safe fallback, not an anti-bot scraper.

- Generate a Taobao search URL from the parsed query.
- Ask the user to complete login or verification manually when needed.
- Extract only visible product information needed for comparison.
- Do not save cookies, LocalStorage, SessionStorage, or browser profiles in this repo.
