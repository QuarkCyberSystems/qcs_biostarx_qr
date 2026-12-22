# syntax=docker/dockerfile:1
# One image with everything the app needs: Frappe, qcs_biostarx_qr, MariaDB, Redis, nginx and the
# workers, started by supervisord. Built from the official frappe/build and frappe/base images, so the
# Python version (3.14 or newer) and Node come from Frappe. See INSTALL.md.

ARG FRAPPE_BRANCH=version-16

FROM frappe/build:${FRAPPE_BRANCH} AS builder

ARG FRAPPE_BRANCH=version-16
ARG APP_URL=https://github.com/QuarkCyberSystems/qcs_biostarx_qr
ARG APP_REF

COPY --chmod=755 prune-node.sh /opt/prune-node.sh

USER frappe
RUN test -n "${APP_REF}" || { echo "APP_REF (a tag such as v16.1.5) is required"; exit 1; } \
	&& printf '[{"url":"%s","branch":"%s"}]' "${APP_URL}" "${APP_REF}" > /tmp/apps.json \
	&& bench init \
		--apps_path=/tmp/apps.json \
		--frappe-branch=${FRAPPE_BRANCH} \
		--frappe-path=https://github.com/frappe/frappe \
		--no-procfile --no-backups --skip-redis-config-generation \
		/home/frappe/frappe-bench \
	&& cd /home/frappe/frappe-bench \
	&& /opt/prune-node.sh \
	&& echo "{}" > sites/common_site_config.json \
	&& find apps -mindepth 1 -path "*/.git" | xargs rm -fr \
	&& chmod -R g=u /home/frappe/frappe-bench

FROM frappe/base:${FRAPPE_BRANCH}

ARG IMAGE_VERSION=dev
USER root

RUN apt-get update \
	&& DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y \
		mariadb-server redis-server supervisor procps \
	&& rm -rf /var/lib/apt/lists/* \
	&& rm -rf /var/lib/mysql

# Only node itself is needed at run time: remove npm, yarn and corepack.
RUN cd /home/frappe/.nvm/versions/node/* \
	&& rm -rf lib/node_modules \
	&& find bin -type l -delete \
	&& node --version

COPY --from=builder --chown=frappe:0 /home/frappe/frappe-bench /home/frappe/frappe-bench

# The sites folder lives on the data volume. Keep the pristine one as a skeleton, and the built assets
# (which belong to the image, not to the data) next to the bench.
RUN cd /home/frappe/frappe-bench \
	&& mv sites/assets assets \
	&& mv sites /opt/sites-skeleton \
	&& ln -s /data/sites sites \
	&& ls -1 apps > /opt/sites-skeleton/apps.txt \
	&& echo "${IMAGE_VERSION}" > /opt/image-version \
	&& chmod -R g=u /opt/sites-skeleton

COPY mariadb-frappe.cnf /etc/mysql/mariadb.conf.d/99-frappe.cnf
COPY supervisord.conf /opt/supervisord.conf
COPY entrypoint.sh first_boot.py /opt/
RUN chmod 755 /opt/entrypoint.sh

# The proxy in front ends HTTPS and says so in X-Forwarded-Proto. Without trusting it, nginx takes the site for
# plain HTTP and refuses live updates (403), because the browser's origin is https.
ENV SITE_NAME="" \
	TRUST_UPSTREAM_FORWARDED_PROTO=on \
	NGINX_LISTEN_PORT=8080

VOLUME ["/data"]
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=240s --retries=3 \
	CMD curl -fsS http://127.0.0.1:8080/api/method/ping || exit 1

# Stop gracefully: supervisord stops MariaDB last, so the database is shut down cleanly.
STOPSIGNAL SIGTERM
ENTRYPOINT ["/opt/entrypoint.sh"]
