#!/bin/bash
# Run in the build stage, from the bench folder, after the web files are built. Removes the Node build
# tools (over 1 GB, and most of what a vulnerability scan reports) and keeps what the running site needs.
set -euo pipefail
cd apps/frappe

# The live-update server (socketio.js), at the versions in Frappe's yarn.lock. ws is raised everywhere
# because socket.io-adapter pins an old, vulnerable one.
SERVER='["@redis/client", "cookie", "socket.io"]'
# Files the admin pages load straight from /assets/frappe/node_modules.
BROWSER="ace-builds frappe-gantt html5-qrcode js-sha256 photoswipe qz-tray"

work=$(mktemp -d)
cp yarn.lock "$work/"
node -e '
	const all = require("./package.json").dependencies, dependencies = {};
	for (const name of JSON.parse(process.argv[1])) dependencies[name] = all[name];
	console.log(JSON.stringify({ private: true, dependencies, resolutions: { ws: "^8.23.0" } }));
' "$SERVER" > "$work/package.json"
(cd "$work" && yarn install --production --non-interactive --ignore-scripts)
for name in $BROWSER; do mv "node_modules/$name" "$work/node_modules/$name"; done

find . -name node_modules -type d -prune -exec rm -rf {} +
mv "$work/node_modules" node_modules
rm -rf "$work"

# Stop the build if a new Frappe version loads a file that is no longer here.
grep -rhoE 'assets/frappe/node_modules/[A-Za-z0-9@._/-]+' frappe/public/dist --include='*.js' | sort -u |
	while read -r path; do
		[ -e "${path#assets/frappe/}" ] || { echo "Missing $path: add its package to prune-node.sh"; exit 1; }
	done
