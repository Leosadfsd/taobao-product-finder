# Installed Skill Validation

Date: 2026-05-24

Installed path:

```text
%USERPROFILE%\.codex\skills\taobao-product-finder
```

## Results To Check

- `install_skill.py --dry-run`: passes.
- `install_skill.py --force`: passes.
- Installed skill validation: passes.
- Installed CLI browser-assist smoke test: passes without credentials.

## Installed Files

The installed copy should include runtime skill files:

- `SKILL.md`
- `.env.example`
- `agents/openai.yaml`
- `assets/logo-200.png`
- `assets/logo-200-small.png`
- `references/api-providers.md`
- `references/extension-points.md`
- `references/justoneapi-smoke.md`
- `references/testing-and-release.md`
- `scripts/install_skill.py`
- `scripts/taobao_product_finder.py`

The installed copy intentionally excludes tests, Python caches, exports,
reports, `.env`, cookies, browser state, and raw generated data.
