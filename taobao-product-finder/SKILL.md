---
name: taobao-product-finder
description: Find and compare Taobao/Tmall products from natural-language shopping requirements. Use when the user asks to search Taobao or Tmall, compare candidate products, collect product titles/prices/shops/images/links/SKU-visible details, evaluate buying options, or turn item URLs/IDs into structured product information. Prefer official APIs, allow configured third-party API providers, and use browser assistance only for user-authorized manual confirmation; never bypass login, CAPTCHA, anti-bot controls, rate limits, robots rules, or access restrictions.
---

# Taobao Product Finder

## Overview

Use this skill to turn a shopping requirement into structured Taobao/Tmall
product candidates and a concise comparison. The default flow uses configured
API providers when credentials are available. For fast setup, prefer Just One
API as the third-party provider, then fall back to safe browser-assisted manual
confirmation when API access is missing or insufficient.

## Safety Rules

- Never bypass login, CAPTCHA, risk controls, device fingerprinting, rate
  limits, robots rules, or account restrictions.
- Never save or commit real API keys, cookies, LocalStorage, SessionStorage,
  browser profiles, raw large-scale exports, or scraped account data.
- Prefer official APIs and low-frequency requests. If API fields are missing,
  mark them as missing instead of guessing.
- Use browser assistance only for pages the user can access manually, and only
  extract visible product information needed for the task.
- Do not download product images by default; keep image URLs only.

## Quick Start

Run the CLI from the repository or installed skill directory:

```powershell
python .\scripts\taobao_product_finder.py `
  --query "12V to 5V 3A power module under 20 RMB, prefer free shipping" `
  --top-n 10 `
  --format md
```

For API-backed search, read credentials from environment variables:

```powershell
$env:TAOBAO_APP_KEY="..."
$env:TAOBAO_APP_SECRET="..."
$env:TAOBAO_ADZONE_ID="..."
```

Fast third-party setup:

```powershell
[Environment]::SetEnvironmentVariable("JUSTONEAPI_TOKEN", "...", "User")
[Environment]::SetEnvironmentVariable("TAOBAO_PRODUCT_PROVIDER", "justoneapi", "User")
```

Optional third-party provider variables are documented in
`references/api-providers.md`.

## Workflow

1. Parse the user's natural-language requirement into keywords, price filters,
   platform preferences, and item IDs.
2. Choose the provider:
   - `justoneapi` when `JUSTONEAPI_TOKEN` is configured or
     `TAOBAO_PRODUCT_PROVIDER=justoneapi`.
   - `official` when Taobao Open Platform credentials are configured.
   - `onebound` only when account-specific docs are available.
   - `browser_assist` when API access is missing or the user asks for manual
     browser confirmation.
3. Fetch candidates, normalize fields, and preserve the source provider for
   traceability.
4. Score candidates by parameter match, price fit, sales/volume signal, shop
   signal, and information completeness.
5. Output Markdown by default; use JSON or CSV when the user asks for
   machine-readable results.

## Common Commands

Generate Markdown comparison:

```powershell
python .\scripts\taobao_product_finder.py `
  --query "Type-C input 5V 2A boost module under 15 RMB" `
  --top-n 8 `
  --format md
```

Export CSV:

```powershell
python .\scripts\taobao_product_finder.py `
  --query "buck converter 12V 5V 3A" `
  --format csv `
  --out ".\outputs\power-modules.csv"
```

Force browser-assist fallback:

```powershell
python .\scripts\taobao_product_finder.py `
  --query "power module 12V 5V 3A" `
  --provider browser_assist
```

Force third-party search:

```powershell
python .\scripts\taobao_product_finder.py `
  --query "power module 12V 5V 3A" `
  --provider thirdparty
```

Install or refresh the discoverable copy:

```powershell
python .\scripts\install_skill.py --force
```

## Output Expectations

Markdown output should include:

- Requirement summary and provider used.
- Fallback browser URL when API access is unavailable.
- Candidate table with title, price, volume, shop, location, score, and link.
- Short recommendation notes and missing-field warnings.

JSON/CSV output should keep the same normalized product fields so later price
monitoring, HTML reports, or spreadsheet analysis can reuse the data.

## References

- Read `references/api-providers.md` before changing provider behavior or
  credentials.
- Read `references/extension-points.md` before adding new providers, ranking
  logic, formatters, price history, or cross-platform support.
