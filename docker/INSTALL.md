# Installing QCS BiostarX QR (Docker)

One container holds everything: the app, the database and the workers. All data lives in one volume.

## What you need

- A Linux server with Docker Engine and Compose v2 (2 vCPU, 4 GB RAM, 40 GB disk).
- A public host name for the site (the name Salesforce calls) and a TLS certificate from a public
  authority, on your reverse proxy or firewall. Salesforce rejects self-signed certificates.
- The proxy forwards `https://<site name>` to port 8080 on this server. By default the port answers only on
  the server itself (`127.0.0.1`). If the proxy is another machine, set `HTTP_BIND_ADDRESS` in `.env` to this
  server's private IP address. Keep the port closed to the internet: it serves plain HTTP, and Docker opens
  published ports past host firewalls such as `ufw`.
- The proxy must keep the `Host` header and send `X-Forwarded-Proto: https`. For the admin pages it must also allow
  WebSocket connections on `/socket.io`.
- This server can reach BioStar X over HTTPS (port 8443 by default), and `cr.quarkcs.com` to pull the image
  (skip this for an offline install, below).

## Install

```bash
# 1. Log in to our registry with the account QCS gave you (skip for an offline install)
docker login cr.quarkcs.com

# 2. Configure
cp .env.example .env && chmod 600 .env && nano .env     # set SITE_NAME, and HTTP_BIND_ADDRESS, TIME_ZONE, BIOSTAR_* if needed

# 3. Start. The first start creates the database and the site; allow 2 to 4 minutes.
docker compose up -d
docker compose logs -f           # wait for "Starting <site name>"

# 4. Read the generated credentials (administrator password, Salesforce API key and secret)
docker compose exec qcs-biostarx-qr cat /data/secrets/credentials.txt
```

Copy the credentials somewhere safe, then give the API key and secret to whoever configures Salesforce.
The file stays on the data volume; delete it from there if you prefer (`rm /data/secrets/credentials.txt`
inside the container). If you set `ADMIN_PASSWORD` or `BIOSTAR_PASSWORD` in `.env`, empty them now: they are only
read on the first start.

## Limit what the internet can reach

Salesforce needs one address. Let the proxy pass only that from the internet, and serve the login and admin pages
on your internal network or VPN only. In nginx, for example, for the public site:

```nginx
location = /api/method/qcs_biostarx_qr.api.assign_code {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
location / { return 404; }
```

What a vulnerability scan of the image reports, and why, is in [SECURITY.md](SECURITY.md).

## Configure BioStar X

If you did not set `BIOSTAR_URL` in `.env`, open `https://<site name>/app/biostarx-qr-settings`, log in as
Administrator and enter the BioStar X URL, login and password, tick **Enabled**, save and press **Test
Connection**. Untick *Verify SSL* only if BioStar X still has Suprema's factory self-signed certificate.

## Salesforce

```
POST https://<site name>/api/method/qcs_biostarx_qr.api.assign_code
Authorization: token <api_key>:<api_secret>
Content-Type: application/json

{"user_id": "<BioStar X user id>"}
```

The answer has `token` (the code) and `qr_image.base64` (a PNG of the QR code). Send `"include_image": 0`
to leave the image out.

## Check it works

One call for a test user returns 200 with a `token` and a `qr_image`; the card appears on the user in
BioStar X; a phone camera reads the image. A 503 with `not_configured` means the BioStar X settings are
missing or disabled.

## Upgrade

```bash
sed -i 's/^IMAGE_TAG=.*/IMAGE_TAG=<new version>/' .env
docker compose pull
docker compose up -d
```

On start the container notices the new version, takes a backup, and migrates the site. Backups are in
the data volume under `sites/<site name>/private/backups`. Copy them off the server on your usual schedule.

**Rollback:** changing the tag back is not enough after a migrate; the backup taken by the upgrade must be restored
too. Note that backup's file name first (see "Restore a backup"), because going back to the previous tag takes
another backup. Then set the previous `IMAGE_TAG`, run `docker compose up -d`, wait for `healthy`, and restore.

## Offline install

QCS sends a file `qcs-biostarx-qr-<version>.tar`. Run `docker load -i qcs-biostarx-qr-<version>.tar`, then
continue from step 2 with the same `IMAGE_TAG`.

## Back up and restore

The volume `qcs-biostarx-qr-data` holds everything. Either copy the backups described above, or stop the
container and copy the volume. A restore onto another server needs the whole volume, because the BioStar X
password is encrypted with a key stored in the site's `site_config.json`.

### Restore a backup

```bash
# List the backups, newest first
docker compose exec qcs-biostarx-qr bash -c 'ls -t /data/sites/$SITE_NAME/private/backups/*-database.sql.gz'

# Restore one of them (this replaces the site's current data)
docker compose exec -e BACKUP=<full path from the list> qcs-biostarx-qr bash -c '
  cd /home/frappe/frappe-bench && runuser -u frappe -- env HOME=/home/frappe \
  bench --site "$SITE_NAME" restore "$BACKUP" --force \
  --db-root-username root --db-root-password "$(cat /data/secrets/db_root_password)"'
```

Codes issued after the backup was taken are no longer in the log. The next call for such a user issues a new
code, and the earlier card stays on the user in BioStar X until you remove it there.

## Troubleshooting

- `docker compose logs qcs-biostarx-qr` shows every process, including the first-start steps.
- `docker compose ps` shows `healthy` once the site answers.
- Never delete the volume to "start again": that deletes the site, the codes' log and the keys.
