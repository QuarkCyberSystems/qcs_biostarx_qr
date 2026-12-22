"""First start only: finish the site, create the Salesforce API user and, optionally, fill in the settings.

Run by entrypoint.sh as the frappe user, after bench new-site. Reads SITE_NAME, ADMIN_PASSWORD,
ADMIN_GENERATED and the optional BIOSTAR_URL, BIOSTAR_LOGIN, BIOSTAR_PASSWORD (or BIOSTAR_PASSWORD_FILE),
BIOSTAR_VERIFY_SSL, API_USER_EMAIL and TIME_ZONE. Writes the generated credentials to
/data/secrets/credentials.txt.
"""

import os

import frappe

SITE = os.environ["SITE_NAME"]
CREDENTIALS = "/data/secrets/credentials.txt"
ROLE = "BioStarX QR API"


def main():
	frappe.init(site=SITE, sites_path="/home/frappe/frappe-bench/sites")
	frappe.connect()
	frappe.set_user("Administrator")
	lines = [f"site: https://{SITE}", "administrator: Administrator"]

	if os.environ.get("ADMIN_GENERATED") == "1":
		lines.append(f"administrator_password: {os.environ['ADMIN_PASSWORD']}")
	else:
		lines.append("administrator_password: (the one you set in ADMIN_PASSWORD)")

	mark_setup_complete()
	set_system_defaults()
	email, key, secret = create_api_user()
	lines += [f"api_user: {email}", f"api_key: {key}", f"api_secret: {secret}"]
	lines.append("test_connection: " + configure_biostar())

	frappe.db.commit()
	fd = os.open(CREDENTIALS, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
	with os.fdopen(fd, "w") as f:
		f.write("\n".join(lines) + "\n")
	print(
		f"[first-boot] Credentials written to {CREDENTIALS}. Read them with: docker exec <container> cat {CREDENTIALS}"
	)


def mark_setup_complete():
	"""A Frappe-only site has no company to set up, so skip the setup wizard."""
	try:
		frappe.db.set_value("Installed Application", {"app_name": "frappe"}, "is_setup_complete", 1)
		frappe.db.set_single_value("System Settings", "setup_complete", 1)
	except Exception as e:
		print(f"[first-boot] Could not mark the setup as complete: {e}")


def set_system_defaults():
	"""The skipped setup wizard would have set these: else no job is scheduled and dates are in Indian time."""
	frappe.db.set_single_value("System Settings", "time_zone", os.environ.get("TIME_ZONE") or "Asia/Dubai")
	frappe.db.set_single_value("System Settings", "enable_scheduler", 1)
	frappe.clear_cache()


def create_api_user():
	email = os.environ.get("API_USER_EMAIL") or f"salesforce-api@{SITE}"
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Salesforce",
				"last_name": "API",
				"send_welcome_email": 0,
				"user_type": "System User",
				"roles": [{"role": ROLE}],
			}
		).insert(ignore_permissions=True)
	from frappe.core.doctype.user.user import generate_keys

	secret = generate_keys(email)["api_secret"]
	key = frappe.db.get_value("User", email, "api_key")
	return email, key, secret


def configure_biostar():
	url = os.environ.get("BIOSTAR_URL", "").strip()
	if not url:
		return "skipped (BioStar X is not configured: open BioStarX QR Settings)"
	password = os.environ.get("BIOSTAR_PASSWORD", "")
	password_file = os.environ.get("BIOSTAR_PASSWORD_FILE")
	if not password and password_file and os.path.exists(password_file):
		password = open(password_file).read().strip()

	settings = frappe.get_doc("BioStarX QR Settings")
	settings.server_url = url
	settings.login_id = os.environ.get("BIOSTAR_LOGIN", "admin")
	settings.password = password
	settings.verify_ssl = 0 if os.environ.get("BIOSTAR_VERIFY_SSL", "1") in ("0", "false", "no") else 1
	settings.enabled = 1
	settings.save(ignore_permissions=True)
	frappe.db.commit()
	try:
		from qcs_biostarx_qr.qcs_biostarx_qr.doctype.biostarx_qr_settings.biostarx_qr_settings import (
			test_connection,
		)

		result = test_connection()
		return ("ok: " if result.get("ok") else "failed: ") + str(result.get("message"))
	except Exception as e:
		return f"failed: {e}"


main()
