# taobao-product-finder

`taobao-product-finder` is a Codex skill and CLI helper for turning a shopping
request into structured Taobao/Tmall product candidates.

It is designed for low-volume, user-authorized product research. The default
provider order is:

1. Just One API, when `JUSTONEAPI_TOKEN` is configured.
2. Taobao Open Platform, when official credentials are configured.
3. Browser-assist fallback, which only returns a manual search URL when API
   credentials are unavailable.

The project does not bypass login, CAPTCHA, rate limits, robot rules, or any
platform access restriction.

## Install

Clone the repository, then install the skill into Codex:

```powershell
cd taobao-product-finder
python .\taobao-product-finder\scripts\install_skill.py --force
```

The default install target is:

```text
%USERPROFILE%\.codex\skills\taobao-product-finder
```

## Configure

Copy the example environment file and fill in your own credentials:

```powershell
Copy-Item .\taobao-product-finder\.env.example .\taobao-product-finder\.env
```

For Just One API:

```powershell
[Environment]::SetEnvironmentVariable("JUSTONEAPI_TOKEN", "your_token_here", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_PRODUCT_PROVIDER", "justoneapi", "User")
```

For Taobao Open Platform:

```powershell
[Environment]::SetEnvironmentVariable("TAOBAO_APP_KEY", "your_app_key", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_APP_SECRET", "your_app_secret", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_ADZONE_ID", "your_adzone_id", "User")
```

Restart Codex or your terminal after changing user-level environment variables.

## CLI Usage

Run from the repository root:

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V to 5V 3A power module under 20 RMB, prefer free shipping" `
  --provider thirdparty `
  --top-n 10 `
  --format md
```

Common options:

```text
--query              Shopping requirement, item URL, or item ID.
--provider           auto | official | thirdparty | justoneapi | browser_assist.
--top-n              Number of candidates to keep.
--format             md | json | csv.
--out                Optional output file path.
--min-price          Minimum price filter.
--max-price          Maximum price filter.
--tmall-only         Prefer or require Tmall candidates.
--need-free-shipment Prefer or require free shipping candidates.
--sort               relevance | sales | price_asc | price_desc.
```

## Use In Codex

After installation, ask Codex naturally, for example:

```text
Use taobao-product-finder to find JST PH2.0 2P connector cables, top 10, prefer low price.
```

The skill should return a comparison table, product links, provider warnings,
and manual confirmation notes when fields are missing.

## Tests

```powershell
python -m py_compile `
  .\taobao-product-finder\scripts\taobao_product_finder.py `
  .\taobao-product-finder\scripts\install_skill.py

python -m unittest discover -s .\taobao-product-finder\tests
```

If you have the Codex skill validator installed:

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  ".\taobao-product-finder"
```

## Security

Never commit `.env`, API tokens, app secrets, cookies, LocalStorage,
SessionStorage, browser profiles, raw API payloads, large exports, or account
data. Use your own credentials and rotate them immediately if they are exposed.

## Trademarks

This project is not affiliated with, endorsed by, or sponsored by Taobao, Tmall,
Alibaba, or Just One API. Product and service names are used only to describe
compatible data sources and configuration. Users are responsible for complying
with API terms, platform rules, and applicable laws.
