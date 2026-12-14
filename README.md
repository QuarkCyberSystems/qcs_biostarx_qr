### QCS BiostarX QR

QR Code Generator for Biostar X by QCS

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch develop
bench install-app qcs_biostarx_qr
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/qcs_biostarx_qr
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit

### Salesforce API

Configure the BioStar X private cloud in **BioStarX QR Settings** (use *Test Connection*), then create an API user
with the **BioStarX QR API** role and generate its API key/secret.

```
POST /api/method/qcs_biostarx_qr.api.assign_code
Authorization: token <api_key>:<api_secret>

{"user_id": "1001", "code_type": "ASCII", "replace": 0}
```

- `user_id` is the BioStar X user ID. `code_type` is optional (`ASCII` or `Numeric`, default from settings).
  ASCII codes are enrolled as a QR/Barcode credential, Numeric codes as a CSN card.
- Success (200): `{"status": "success", "user_id": "1001", "token": "<code>", "code_type": "ASCII", "created": true}`.
  Repeating the call returns the same code (`created: false`) unless `replace` is 1.
- 400 invalid request, 404 user not found in BioStar X, 503 BioStar X not reachable ("please try again later"),
  502 BioStar X rejected the request.

Every generated code is recorded in **BioStarX QR Log**.
