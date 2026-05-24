# Public Release Test Report

Date: 2026-05-24

Branch: `codex/taobao-product-finder-public`

## Verdict

`taobao-product-finder` is ready for a public source-code share.

The public version keeps the runnable skill, CLI, tests, installer, extension
points, and example configuration. It removes private smoke-test details such as
real product IDs, shop names, prices, account balances, quota counts, local user
paths, and raw provider outputs.

## What This Version Can Do

- Parse a natural-language shopping request.
- Select Just One API when `JUSTONEAPI_TOKEN` is configured.
- Fall back safely to browser-assist URLs when API credentials are missing.
- Normalize candidate fields into title, price, volume, shop, location, item
  URL, image URL, score, recommendation text, and warnings when the provider
  returns those fields.
- Install into `%USERPROFILE%\.codex\skills\taobao-product-finder`.

## Required Tests

Run from the repository root:

```powershell
python -m py_compile `
  .\taobao-product-finder\scripts\taobao_product_finder.py `
  .\taobao-product-finder\scripts\install_skill.py

python -m unittest discover -s .\taobao-product-finder\tests
```

Optional Codex skill validation:

```powershell
python "%USERPROFILE%\.codex\skills\.system\skill-creator\scripts\quick_validate.py" `
  ".\taobao-product-finder"
```

## Latest Local Validation

Completed on 2026-05-24:

- `py_compile`: passed.
- Unit tests: 17 passed.
- Source skill validation: passed.
- Install dry-run: passed.
- Real configured Just One API token matches in public files: 0.

## Live API Smoke Guidance

Live smoke tests must be run by each user with their own provider account and
credentials. A minimal smoke test should use one low-frequency query, request
only the first page, and confirm that:

- The provider returns at least one normalized candidate or a clear business
  error.
- The CLI output never prints credentials.
- Raw provider payloads are not saved unless the user explicitly opts in.
- No cookies, browser state, account screenshots, or quota reports are added to
  Git.

## Public Safety Result

This public branch should contain:

- No real API tokens.
- No committed `.env` file.
- No account balance or quota values.
- No real live smoke-test product rows.
- No personal contact information.
- No browser profile, cookies, LocalStorage, or SessionStorage.
