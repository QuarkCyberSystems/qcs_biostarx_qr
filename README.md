# QCS BiostarX QR

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](license.txt)
[![Frappe v16](https://img.shields.io/badge/Frappe-v16-blue.svg)](https://github.com/frappe/frappe)

QR Code Generator for BioStar X by Quark Cyber Systems. Receives an API call from Salesforce, creates a static visitor code and pushes it to the user in BioStar X.

> **Scope:** the Salesforce-facing API and BioStar X credential handling only. Access groups, validity periods and user limits are managed inside BioStar X.

## Features

- **Salesforce API** — `POST /api/method/qcs_biostarx_qr.api.assign_code` generates a static visitor QR code for a BioStar X user, enrolls it and returns it as `token`. Requires the **BioStarX QR API** role and a Frappe API key/secret (`Authorization: token key:secret`).
- **Two code types** — ASCII (default) is enrolled as a QR/Barcode card, Numeric as a CSN card. The default, prefix, length and character set are configurable.
- **Safe retries** — repeating a call returns the same code; `replace=1` issues a new one and detaches the old card.
- **Clear failures** — 503 "please try again later" when BioStar X does not respond (503 `not_configured` when the settings are disabled or incomplete), 404 for an unknown user, 400 for invalid input, 502 when BioStar X rejects the request.
- **Audit log** of every generated code.

Request: `{"user_id": "1001", "code_type": "ASCII", "replace": 0}` (`code_type` and `replace` optional).
Success: `{"status": "success", "user_id": "1001", "token": "<code>", "code_type": "ASCII", "created": true, "qr_image": {"content_type": "image/png", "base64": "<png>", "data_uri": "data:image/png;base64,<png>"}}`. The PNG is generated with [segno](https://pypi.org/project/segno/) and encodes the token; pass `include_image=0` to leave it out.

## DocTypes

- **BioStarX QR Settings** (single) — BioStar X private cloud URL and login, SSL and timeout, code generation defaults, *Test Connection*.
- **BioStarX QR Log** — one row per generated code (user, type, code, status, BioStar card id, error), series `BXQ.YY.MM.DD.#####`.

## Architecture

```
qcs_biostarx_qr/
  api.py                      whitelisted endpoint for Salesforce
  install.py                  creates the "BioStarX QR API" role
  biostarx/
    client.py                 BioStar X REST client (login, cards, users)
    codegen.py                ASCII / Numeric code generation
    service.py                assign / replace logic and logging
  qcs_biostarx_qr/
    doctype/                  BioStarX QR Settings, BioStarX QR Log
    workspace/, sidebar/      QCS BiostarX QR workspace
  tests/                      client, service and API tests (BioStar X mocked)
```

## Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app https://github.com/QuarkCyberSystems/qcs_biostarx_qr --branch version-16
bench --site <site> install-app qcs_biostarx_qr
```

## Development

```bash
bench get-app https://github.com/QuarkCyberSystems/qcs_biostarx_qr --branch develop
bench --site <site> install-app qcs_biostarx_qr
bench --site <site> migrate
bench --site <site> run-tests --app qcs_biostarx_qr
bench build --app qcs_biostarx_qr
bench --site <site> clear-cache
```

### Branches and releases

`develop` is ongoing work, `version-16` is released code, and `version-16-hotfix` is for quick fixes against what is released. Releases are automatic: merging a PR that bumps `__version__` into `version-16` tags `v16.MAJOR.MINOR` and publishes the GitHub Release from that version's `CHANGELOG.md` section. See [CHANGELOG.md § Versioning](./CHANGELOG.md#versioning) for the full process.

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/qcs_biostarx_qr
pre-commit install
```

### CI

GitHub Actions workflows:

- *Release*: when `version-16` gets a new `__version__`, tags `vX.Y.Z` and publishes the GitHub Release from that version's `CHANGELOG.md` section.
- *Sync Branches*: after every push to `version-16`, opens and merges PRs into `version-16-hotfix` and `develop` where they lack files, so nothing is merged back by hand.
- *Branch Policy*: fails pull requests into `version-16` that do not come from `develop` or `version-16-hotfix`.

### License

This project is licensed under the [MIT License](license.txt).

## Changelog

See [CHANGELOG.md](./CHANGELOG.md).

---

<p align="center">
  <strong>Quark Cyber Systems FZC</strong><br>
  <a href="mailto:support@quarkcs.com">support@quarkcs.com</a><br>
  <sub>&copy; 2026 Quark Cyber Systems FZC. All rights reserved.</sub>
</p>
