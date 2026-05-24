# Security Policy

## Secrets

Do not commit:

- `.env` files or local shell profiles containing credentials.
- API tokens, app keys, app secrets, or adzone IDs.
- Cookies, LocalStorage, SessionStorage, browser profiles, or storage state.
- Raw provider payloads, large exports, account balance screenshots, or quota
  reports.

Use `.env.example` for variable names only. If a credential is exposed, rotate
it in the provider console before continuing development.

## Responsible Use

This project is intended for low-volume, user-authorized product comparison
through configured APIs or manual browser confirmation. It must not be extended
to bypass login, CAPTCHA, anti-bot controls, rate limits, robots rules, or
platform access restrictions.

## Reporting

Report security issues privately to the repository owner. Avoid opening public
issues that include credentials, raw API responses, or account-specific data.

