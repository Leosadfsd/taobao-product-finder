# Testing and Release

## Release Goal

Deliver a usable `taobao-product-finder` skill that can safely compare
Taobao/Tmall product candidates from natural-language shopping requirements.

Release levels:

- Offline release: parsing, ranking, formatters, install flow, and
  browser-assist fallback pass without API credentials.
- Third-party API release: Just One API returns product candidates for a
  low-volume smoke query run with the user's own token.
- Official API release: Taobao Open Platform credentials are available and the
  official provider passes a smoke query.

## Required Local Checks

Run from the repository root:

```powershell
python -m py_compile `
  .\taobao-product-finder\scripts\taobao_product_finder.py `
  .\taobao-product-finder\scripts\install_skill.py

python -m unittest discover -s .\taobao-product-finder\tests
```

Validate the repo-managed source skill if the Codex skill validator is
installed:

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  ".\taobao-product-finder"
```

Validate an installed copy:

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  "%USERPROFILE%\.codex\skills\taobao-product-finder"
```

## Offline Acceptance

Markdown fallback:

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V to 5V 3A power module under 20 RMB" `
  --provider browser_assist `
  --top-n 3 `
  --format md
```

Item URL fallback:

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "https://item.taobao.com/item.htm?id=EXAMPLE_ITEM_ID" `
  --provider browser_assist `
  --format json
```

Pass criteria:

- CLI exits with code 0.
- No credentials are printed.
- No fake product data is generated.
- Keyword queries produce a `s.taobao.com/search` fallback URL.
- Item URLs produce an `item.taobao.com/item.htm?id=...` fallback URL.

## Just One API Smoke Test

Prerequisites:

- `JUSTONEAPI_TOKEN` is set in your own environment.
- `TAOBAO_PRODUCT_PROVIDER=justoneapi` is optional.
- `JUSTONEAPI_BASE_URL=https://api.justoneapi.com` is optional.

Run one low-volume query:

```powershell
python .\taobao-product-finder\scripts\taobao_product_finder.py `
  --query "12V to 5V 3A power module under 20 RMB" `
  --provider thirdparty `
  --top-n 3 `
  --format json `
  --timeout 60
```

Pass criteria:

- Query returns at least one normalized candidate or a clear provider business
  error.
- Successful candidates include title and item URL.
- Price, shop, image URL, and volume are preserved when the provider returns
  them.
- Credentials are not printed or saved.
- Raw provider payloads are not included unless `--include-raw` is explicitly
  used.

## Install Acceptance

```powershell
python .\taobao-product-finder\scripts\install_skill.py --dry-run
python .\taobao-product-finder\scripts\install_skill.py --force
```

Pass criteria:

- Dry-run works even when the installed target already exists.
- Installed copy excludes `tests/`, caches, generated exports, and local
  secrets.
- Installed copy passes skill validation.

## Safety Checks

```powershell
rg -n "JUSTONEAPI_TOKEN|TAOBAO_APP_SECRET|ONEBOUND_KEY|Cookie|LocalStorage|SessionStorage|DUMMY_TEST_TOKEN" .\taobao-product-finder
git status --short --ignored
```

Allowed matches:

- Environment variable names in docs and code.
- Placeholder values in `.env.example`.
- Test-only dummy tokens such as `DUMMY_TEST_TOKEN`.
- Safety-rule documentation.

Not allowed:

- Real tokens or API secrets.
- Cookies, browser profiles, LocalStorage, SessionStorage, or raw exports.
- Cache files staged for commit.
