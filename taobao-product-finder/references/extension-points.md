# Extension Points

## Provider Interface

Providers should expose a `search(criteria, limit)` method and return normalized `ProductCandidate` objects.

Add providers when a data source has a stable contract:

- Implement credential checks with environment variables.
- Normalize source-specific fields into the shared product model.
- Preserve the provider name and item URL for traceability.
- Raise a provider-unavailable error with missing configuration instead of failing with a raw stack trace.

Current providers:

- `official`: Taobao Open Platform.
- `justoneapi`: optional third-party search/detail provider.
- `onebound`: reserved placeholder.
- `browser_assist`: manual URL fallback.

## Pipeline Stages

Keep these stages separate:

1. `parse_requirement`: natural language to `QueryCriteria`.
2. `provider.search`: fetch candidates.
3. `normalize`: convert provider payloads to `ProductCandidate`.
4. `rank_products`: score and order candidates.
5. `format_report`: Markdown, JSON, or CSV.

Future features should slot into one stage instead of mixing concerns.

## Ranking

The default score combines:

- parameter/title match
- price fit
- sales or volume signal
- shop signal
- information completeness

When adding domain-specific ranking, make it additive. For example, electronics can add voltage/current/spec matchers without replacing the generic scorer.

## Formatters

Markdown, JSON, and CSV are intentionally independent. Add HTML reports or spreadsheet exports as new formatter functions.

Formatter rules:

- Do not include API secrets or cookies.
- Keep missing fields explicit.
- Include source provider and retrieval warnings.
- Preserve item URLs so the user can inspect the product manually.

## Planned Future Features

Safe extension candidates:

- price history cache stored outside Git
- scheduled price monitor
- HTML comparison report
- 1688 provider
- SKU-focused detail view
- electronics-specific spec parser

Avoid:

- anti-detection browser automation
- credential or cookie persistence
- large-scale scraping modes
- unverified field fabrication
