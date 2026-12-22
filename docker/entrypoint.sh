#!/bin/bash
# First start: create the database and the site, install the app, create the Salesforce API user.
# Later starts: back up and migrate when the image version changed. Then run everything under supervisord.
set -euo pipefail
umask 0022

: "${SITE_NAME:?SITE_NAME is required: the host name Salesforce calls, for example biostarx-qr.example.com}"
BENCH=/home/frappe/frappe-bench
DATA=/data
SECRETS=$DATA/secrets
IMAGE_VERSION=$(cat /opt/image-version)
export TIME_ZONE="${TIME_ZONE:-Asia/Dubai}"
as_frappe() { runuser -u frappe -- env HOME=/home/frappe PATH="$PATH" "$@"; }
log() { echo "[qcs-biostarx-qr] $*"; }

# Checked before anything is created: a typo must not leave a half-made site behind.
$BENCH/env/bin/python -c "import sys, zoneinfo; zoneinfo.ZoneInfo(sys.argv[1])" "$TIME_ZONE" 2>/dev/null \
	|| { log "TIME_ZONE '$TIME_ZONE' is not a known time zone; use a name such as Asia/Dubai"; exit 1; }

mkdir -p $DATA/sites $DATA/mysql $DATA/redis $DATA/logs $SECRETS /run/mysqld
chown mysql:mysql $DATA/mysql /run/mysqld
chown redis:redis $DATA/redis
chown frappe:root $DATA/logs $SECRETS
chmod 700 $SECRETS

# The sites folder: a copy of the image's skeleton on the first start.
if [ ! -f $DATA/sites/common_site_config.json ]; then
	log "Preparing the data volume"
	cp -a /opt/sites-skeleton/. $DATA/sites/
fi
chown -R frappe:root $DATA/sites
ln -sfn $BENCH/assets $DATA/sites/assets
ls -1 $BENCH/apps > $DATA/sites/apps.txt
rm -rf $BENCH/logs && ln -s $DATA/logs $BENCH/logs

# nginx runs as frappe and cannot reopen /dev/stdout (a pipe owned by root), so its logs go to files.
rm -f /var/log/nginx/access.log /var/log/nginx/error.log
touch $DATA/logs/nginx-access.log $DATA/logs/nginx-error.log
chown frappe:root $DATA/logs/nginx-access.log $DATA/logs/nginx-error.log
ln -s $DATA/logs/nginx-access.log /var/log/nginx/access.log
ln -s $DATA/logs/nginx-error.log /var/log/nginx/error.log

python3 - <<'PY'
import json
path = "/data/sites/common_site_config.json"
config = json.load(open(path))
config.update(
	db_host="127.0.0.1",
	db_port=3306,
	redis_cache="redis://127.0.0.1:13000",
	redis_queue="redis://127.0.0.1:11000",
	redis_socketio="redis://127.0.0.1:11000",
	socketio_port=9000,
	webserver_port=8000,
	webserver_host="127.0.0.1",  # live updates check the login here, not at the public address
	chromium_path="/usr/lib/chromium/chromium-headless-shell",
)
json.dump(config, open(path, "w"), indent=1)
PY
chown frappe:root $DATA/sites/common_site_config.json

# Temporary MariaDB and Redis for the set-up steps; supervisord runs the real ones afterwards.
PIDS=()
start_infra() {
	runuser -u mysql -- /usr/sbin/mariadbd --datadir=$DATA/mysql --socket=/run/mysqld/mysqld.sock --bind-address=127.0.0.1 &
	PIDS+=($!)
	runuser -u redis -- /usr/bin/redis-server --port 13000 --bind 127.0.0.1 --save "" --appendonly no &
	PIDS+=($!)
	runuser -u redis -- /usr/bin/redis-server --port 11000 --bind 127.0.0.1 --dir $DATA/redis --save 60 1 &
	PIDS+=($!)
	for _ in $(seq 1 120); do
		mariadb-admin --socket=/run/mysqld/mysqld.sock ping >/dev/null 2>&1 && redis-cli -p 11000 ping >/dev/null 2>&1 && return 0
		sleep 1
	done
	log "The database did not start"; exit 1
}
stop_infra() {
	redis-cli -p 11000 shutdown nosave >/dev/null 2>&1 || true
	for pid in "${PIDS[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
	for pid in "${PIDS[@]}"; do wait "$pid" 2>/dev/null || true; done
	PIDS=()
}

NEW_DB=0
if [ ! -d $DATA/mysql/mysql ]; then
	NEW_DB=1
	log "Creating the database"
	runuser -u mysql -- mariadb-install-db --datadir=$DATA/mysql --auth-root-authentication-method=normal --skip-test-db >/dev/null
fi

start_infra

if [ "$NEW_DB" = 1 ]; then
	ROOT_PW=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))")
	mariadb --socket=/run/mysqld/mysqld.sock -uroot <<SQL
ALTER USER 'root'@'localhost' IDENTIFIED BY '$ROOT_PW';
CREATE USER IF NOT EXISTS 'root'@'127.0.0.1' IDENTIFIED BY '$ROOT_PW';
GRANT ALL PRIVILEGES ON *.* TO 'root'@'127.0.0.1' WITH GRANT OPTION;
FLUSH PRIVILEGES;
SQL
	echo "$ROOT_PW" > $SECRETS/db_root_password
	chmod 600 $SECRETS/db_root_password
fi
ROOT_PW=$(cat $SECRETS/db_root_password)

cd $BENCH
if [ ! -d "$DATA/sites/$SITE_NAME" ]; then
	log "Creating the site $SITE_NAME"
	ADMIN_GENERATED=0
	if [ -z "${ADMIN_PASSWORD:-}" ]; then
		ADMIN_PASSWORD=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")
		ADMIN_GENERATED=1
	fi
	as_frappe bench new-site "$SITE_NAME" \
		--db-root-username root --db-root-password "$ROOT_PW" \
		--admin-password "$ADMIN_PASSWORD" \
		--mariadb-user-host-login-scope='%' \
		--install-app qcs_biostarx_qr
	ADMIN_PASSWORD="$ADMIN_PASSWORD" ADMIN_GENERATED=$ADMIN_GENERATED as_frappe $BENCH/env/bin/python /opt/first_boot.py
else
	LAST=$(cat $DATA/.image-version 2>/dev/null || echo none)
	if [ "$LAST" != "$IMAGE_VERSION" ]; then
		log "Image version changed ($LAST -> $IMAGE_VERSION): backing up, then migrating"
		as_frappe bench --site "$SITE_NAME" backup --with-files
		as_frappe bench --site "$SITE_NAME" migrate
	fi
fi
echo "$IMAGE_VERSION" > $DATA/.image-version

stop_infra
unset ADMIN_PASSWORD BIOSTAR_PASSWORD ROOT_PW
log "Starting $SITE_NAME (image $IMAGE_VERSION)"
exec /usr/bin/supervisord -c /opt/supervisord.conf
