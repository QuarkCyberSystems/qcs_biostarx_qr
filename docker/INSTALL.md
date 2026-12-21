# Installing QCS BiostarX QR (Docker)

One container holds everything: the app, the database and the workers. All data lives in one volume.

## What you need

- A Linux server with Docker Engine and Compose v2 (2 vCPU, 4 GB RAM, 40 GB disk).
- A public host name for the site (the name Salesforce calls) and a TLS certificate from a public
  authority, on your reverse proxy or firewall. Salesforce rejects self-signed certificates.
- The proxy forwards `https://<site name>` to `http://<this server>:8080`. Keep that port closed to the
  internet: it serves plain HTTP for your proxy only.
- This server can reach BioStar X over HTTPS (port 8443 by default), and `cr.quarkcs.com` to pull the image
  (skip this for an offline install, below).

## Install

```bash
# 1. Log in to our registry with the account QCS gave you (skip for an offline install)
docker login cr.quarkcs.com

# 2. Configure
cp .env.example .env && chmod 600 .env && nano .env     # set IMAGE_TAG, SITE_NAME, and optionally BIOSTAR_*

# 3. Start. The first start creates the database and the site; allow 2 to 4 minutes.
docker compose up -d
docker compose logs -f           # wait for "Starting <site name>"

# 4. Read the generated credentials (administrator password, Salesforce API key and secret)
docker compose exec qcs-biostarx-qr cat /data/secrets/credentials.txt
```

Copy the credentials somewhere safe, then give the API key and secret to whoever configures Salesforce.
The file stays on the data volume; delete it from there if you prefer (`rm /data/secrets/credentials.txt`
inside the container).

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
sed -i 's/^IMAGE_TAG=.*/IMAGE_TAG=16.1.3/' .env
docker compose pull
docker compose up -d
```

On start the container notices the new version, takes a backup, and migrates the site. Backups are in
the data volume under `sites/<site name>/private/backups`. Copy them off the server on your usual schedule.

**Rollback:** set the previous tag and restore the backup taken before the upgrade. Changing the tag back is not
enough after a migrate.

## Offline install

QCS sends a file `qcs-biostarx-qr-<version>.tar`. Run `docker load -i qcs-biostarx-qr-<version>.tar`, then
continue from step 2 with the same `IMAGE_TAG`.

## Back up and restore

The volume `qcs-biostarx-qr-data` holds everything. Either copy the backups described above, or stop the
container and copy the volume. A restore onto another server needs the whole volume, because the BioStar X
password is encrypted with a key stored in the site's `site_config.json`.

## Troubleshooting

- `docker compose logs qcs-biostarx-qr` shows every process, including the first-start steps.
- `docker compose ps` shows `healthy` once the site answers.
- Never delete the volume to "start again": that deletes the site, the codes' log and the keys.
