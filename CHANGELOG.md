# Changelog

All notable changes to QCS BiostarX QR (`qcs_biostarx_qr`) are documented in this file.

## Versioning

`__version__` in `qcs_biostarx_qr/__init__.py` follows `16.MAJOR.MINOR`: the leading `16` is the Frappe/ERPNext line the app targets. Releases are tagged `v16.MAJOR.MINOR`.

- **Major** (`16.1.x` → `16.2.0`): a significant batch of features or a behaviour change users must be told about; reset MINOR to 0. The first release on this scheme is `16.1.0`.
- **Minor** (`16.1.0` → `16.1.1` → `16.1.2` …): the default bump for each release — fixes, small additions and patches.
- The leading `16` changes only when the app is ported to a new Frappe line.

### Release process

Branches: `develop` (ongoing work), `version-16-hotfix` (quick bug fixes against what is released) and `version-16` (released code). All three are updated only by pull request; GitHub rulesets block direct pushes, and PRs into version-16 from any other branch fail the *Branch Policy* check.

1. **Regular release:** work lands on `develop` by PR. On `develop`, bump `__version__` and add the version's section below, then open a PR **from `develop` into `version-16`**.
2. **Hotfix:** branch off `version-16-hotfix`, PR the fix into it, bump the minor number and add the changelog section there, then open a PR **from `version-16-hotfix` into `version-16`**.
3. Merging into `version-16` is the release. The *Release* workflow reads `__version__`, and when no release for that version exists it creates the `v16.MAJOR.MINOR` tag on the merge commit and publishes a GitHub Release with that version's section of this file as the notes. There is no manual tagging. It fails, and publishes nothing, if the version is not newer than the latest tag or this file has no matching `## [x.y.z]` section. Pushing a tag by hand still works: `git tag -a v16.1.1 -m v16.1.1 origin/version-16 && git push origin v16.1.1`.
4. Every push to `version-16` makes the *Sync Branches* workflow open and merge a PR from `version-16` into `version-16-hotfix` and into `develop`, but only into a branch that is missing files `version-16` has. A regular release therefore syncs the hotfix branch only, and a hotfix release syncs both, which is how a hotfix reaches `develop`. If a sync PR is left open (conflict), merge it with a merge commit, not squash.
5. **Do not merge `version-16` back into `develop` by hand after a regular release.** It adds nothing and starts a ping-pong, since each merge commit leaves the other branch one commit behind.

<!--
Note for Claude / other agents working in this repo:
When asked to "bump the version" or "update the changelog":
1. Find the commits since the last release: `git log -p -- qcs_biostarx_qr/__init__.py` shows the
   commit that set the current version; summarise `<that sha>..HEAD`.
2. Commit messages are often vague ("fixes", "Bug fix") — read the diffs, not just the
   subjects, and describe the user-visible behaviour, mechanism (hook/patch/override/property
   setter) and reason, citing dated reports or document names the code comments mention.
3. Default to a minor bump (16.1.0 -> 16.1.1) unless told otherwise; update `__version__` in
   `qcs_biostarx_qr/__init__.py` and add a new `## [x.y.z] - YYYY-MM-DD` section at the top of the
   list below, with Added / Changed / Fixed / Removed subsections (omit empty ones).
4. Make the bump on develop (or version-16-hotfix for a hotfix) and follow the release
   process above; merging into version-16 tags and releases it automatically, so the
   version bump and the `## [x.y.z]` section must both be in the PR.
-->



## [16.1.8] - 2026-12-22

### Fixed
- **Docker image: live updates on the admin pages were refused (403) behind an HTTPS proxy.** nginx ignored the proxy's `X-Forwarded-Proto` header and took the site for plain HTTP, which did not match the browser's `https` address. The image now trusts that header by default (`TRUST_UPSTREAM_FORWARDED_PROTO=on` in `docker/Dockerfile`). The API was not affected.
- **Publish image:** the smoke test makes the live-update connection as behind an HTTPS proxy too.
- **Docker install guide:** the headers the proxy must send.

## [16.1.7] - 2026-12-22

### Fixed
- **Docker image: live updates on the admin pages failed when the container could not reach the site's public address** ("Unauthorized: fetch failed"). The live-update server checked the login at that address; it now calls the site inside the container (`webserver_host` in `docker/entrypoint.sh`). An upgrade applies this too. The API was not affected.
- **Publish image:** the smoke test makes a signed-in live-update connection.

## [16.1.6] - 2026-12-22

### Added
- **`docker/SECURITY.md`:** what a vulnerability scan of the image reports, which findings have no fix yet, and why they are accepted for now.
- **Docker install guide:** a proxy example that lets only the API address through from the internet.

### Changed
- **Docker image: the Node build tools are gone.** `docker/prune-node.sh` removes npm, yarn, esbuild and Frappe's build-time packages after the web files are built, and keeps the live-update server and the files the admin pages load. They made up most of the fixable findings in the vulnerability scan of 16.1.5. Web files, custom Website Themes and Studio apps can no longer be built inside the container.
- **Docker image: the live-update server uses a current `ws`** in place of the vulnerable 8.11.0 that `socket.io-adapter` pins.
- **Publish image:** the smoke test also checks live updates, the browser files and `bench migrate`.

## [16.1.5] - 2026-12-22

### Added
- **Docker image: `TIME_ZONE` setting** (default `Asia/Dubai`), applied on the first start. The skipped setup wizard left it unset, so the site used Indian time. An unknown name stops the start before anything is created.
- **Docker install guide:** the commands to restore a backup, the order of steps for a rollback, and what happens to codes issued after the backup (`docker/INSTALL.md`).

### Changed
- **Docker: port 8080 now answers only on the server itself.** `HTTP_BIND_ADDRESS` in `.env` (default `127.0.0.1`) sets the address; when the reverse proxy is another machine, set it to the server's private IP address. Docker opens published ports past host firewalls such as `ufw`, so listening on every interface could expose plain HTTP.

### Fixed
- **Docker image: the scheduler was off after a fresh install,** so background jobs such as log clean-up never ran. The first start now turns it on (`docker/first_boot.py`).
- **The client files named image versions that were never published.** `docker/.env.example` now carries the released version, and the *Publish image* workflow refuses to build when it does not match. The workflow also checks the scheduler and time zone.

## [16.1.4] - 2026-12-21

### Fixed
- **Docker image: the site did not come up in the first test of 16.1.3 (Redis on port 11000 refused connections).** MariaDB and Redis were started with the bench folder as their working directory, which the `mysql` and `redis` users cannot enter. They now start in `/` (`docker/supervisord.conf`).
- **Docker image: nginx could not open its logs.** nginx runs as `frappe` and cannot reopen `/dev/stdout`, so its logs now go to `/data/logs`. The bench `logs` folder is now the data volume's, and the entrypoint's umask is 0022.
- **Publish image:** when the smoke test fails, the workflow prints the start-up lines and errors, not just the last log lines.

## [16.1.3] - 2026-12-21

### Added
- **All-in-one Docker image.** `docker/` builds one image holding Frappe, this app, MariaDB, Redis, nginx and the workers under supervisord. The first start creates the database and the site, installs the app, creates the Salesforce API user with the BioStarX QR API role and writes its key and secret to `/data/secrets/credentials.txt`; optional `BIOSTAR_*` settings fill in BioStarX QR Settings. A later start with a new image version takes a backup and migrates. `docker/INSTALL.md` is the client install guide.
- **Publish image workflow.** `.github/workflows/publish.yml` (run by hand on `version-16`) builds the image for a released version, starts it, checks the API answers, and pushes it to the QCS registry. Published tags are immutable.

## [16.1.2] - 2026-12-20

### Fixed
- **No more duplicate codes when the same user is requested in parallel.** Simultaneous calls for one user (a Salesforce retry after a timeout, say) each issued a new code, enrolled another card and left several `Active` log rows, because the per-user lock was released before the request's database transaction was committed and the waiting request read from a snapshot taken before the lock. `assign_code` (`biostarx/service.py`) now commits on entering the lock and before leaving it, on both the success and the failure path. Six parallel requests against a live BioStar X now yield one code and one card.
- **A rejected BioStar X login is no longer reported as an unknown user.** With a wrong password, or a server URL that is not BioStar X, `assign_code` answered 404 "User not found in BioStar X." because `get_user` treated every BioStar X error as a missing user. Login failures now raise the new `BioStarXLoginFailed` (`biostarx/client.py`) and return 502.
- **The QR image is a standard QR code.** `segno.make()` produced a Micro QR for short codes, which phone cameras and most readers cannot scan. `biostarx/qrimage.py` now uses `segno.make_qr()`.
- **Numeric codes no longer pick up a letter prefix.** With ASCII as the default type and a prefix such as `QCS`, a Numeric request generated `QCS1802997`, which BioStar X rejected as a CSN card ("Invalid Card ID", HTTP 502). Numeric codes now use the Code Prefix only when it is all digits (`biostarx/codegen.py`, field description updated).
- **Active log rows no longer show the error "Not completed"** left over from reserving the code.

### Notes
- Verified end to end against a live BioStar X instance: authentication and roles, input validation, code generation, card types, Settings validation, retries and replacement, concurrency, session re-login and the error mapping.

## [16.1.1] - 2026-12-15

### Added
- **QR code PNG in the `assign_code` response.** A successful call now returns `qr_image` (`content_type`, `base64` and `data_uri` of a PNG that encodes the token), so Salesforce can show or share the image without rendering it. Generated in memory with `segno` (new dependency, `biostarx/qrimage.py`). Send `include_image=0` to leave it out.

### Fixed
- **Unconfigured BioStar X is no longer reported as a BioStar X failure.** When BioStarX QR Settings is disabled or incomplete, `assign_code` returns HTTP 503 with status `not_configured` (new `BioStarXNotConfigured` error) instead of the generic 502.

## [16.1.0] - 2026-12-14

First release. Lets Salesforce ask for a static visitor QR code for a BioStar X user and have it pushed to BioStar X.

### Added

- **Salesforce API.** `POST /api/method/qcs_biostarx_qr.api.assign_code` takes a BioStar X `user_id` (optional `code_type`, `replace`), generates a code, enrolls it in BioStar X, assigns it to the user and returns `{"status": "success", "token": <code>}`. Callers need the new **BioStarX QR API** role (created on install and migrate). Errors map to 400 (invalid), 404 (user not in BioStar X), 503 ("please try again later" when BioStar X does not respond) and 502 (BioStar X rejected the request). The endpoint is rate limited.
- **ASCII and Numeric codes.** ASCII codes are enrolled as a QR/Barcode card (up to 32 characters); Numeric codes as a CSN card. Both are attached to the user's card list, keeping the cards the user already has. Codes come from `secrets`, honour a configurable prefix, length and character set, and are checked for uniqueness in the log and in BioStar X.
- **Idempotent retries and replacement.** A repeated call returns the user's existing active code of that type; `replace` issues a new one and detaches the old card.
- **BioStarX QR Settings** (single DocType) for the BioStar X private cloud: server URL (HTTPS only), login, SSL verification, timeout, default code type (ASCII), prefix, lengths and character set, plus a *Test Connection* button.
- **BioStarX QR Log** records every generated code with user, type, status (Active, Replaced, Failed), BioStar card id and error. Named from the series `BXQ.YY.MM.DD.#####`.
- **QCS BiostarX QR workspace** with a QR-code icon, sidebar and an Apps-screen logo.
- Unit tests for the client, service and API with BioStar X mocked.

### Notes

- The BioStar X calls follow Suprema's published BioStar X API collection but have not been exercised against a live instance yet.

