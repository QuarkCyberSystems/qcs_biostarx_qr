# Copyright (c) 2026, Quark Cyber Systems FZC and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

MAX_ASCII_LENGTH = 32  # BioStar X limit for QR/Barcode card IDs
MIN_CODE_LENGTH = 6
MAX_NUMERIC_LENGTH = 19  # keeps the value inside a signed 64-bit integer


class BioStarXQRSettings(Document):
	def validate(self):
		self.server_url = (self.server_url or "").strip().rstrip("/")
		if self.server_url.lower().endswith("/api"):
			self.server_url = self.server_url[:-4]
		if not self.server_url.lower().startswith("https://"):
			frappe.throw(
				_("Server URL must start with https:// (BioStar X API requires a secure connection).")
			)

		if not 1 <= (self.timeout or 0) <= 120:
			frappe.throw(_("Request Timeout must be between 1 and 120 seconds."))

		prefix = (self.code_prefix or "").strip()
		self.code_prefix = prefix

		ascii_length = self.ascii_length or 0
		if not MIN_CODE_LENGTH <= ascii_length <= MAX_ASCII_LENGTH:
			frappe.throw(
				_("ASCII Code Length must be between {0} and {1}.").format(MIN_CODE_LENGTH, MAX_ASCII_LENGTH)
			)
		charset = self.ascii_charset or ""
		if len(set(charset)) < 10 or not charset.isascii() or not charset.isprintable() or " " in charset:
			frappe.throw(
				_("ASCII Character Set must hold at least 10 distinct printable ASCII characters, no spaces.")
			)
		self.ascii_charset = "".join(dict.fromkeys(charset))

		numeric_length = self.numeric_length or 0
		if not MIN_CODE_LENGTH <= numeric_length <= MAX_NUMERIC_LENGTH:
			frappe.throw(
				_("Numeric Code Length must be between {0} and {1}.").format(
					MIN_CODE_LENGTH, MAX_NUMERIC_LENGTH
				)
			)

		if self.default_code_type == "Numeric" and prefix and not prefix.isdigit():
			frappe.throw(_("Code Prefix must be digits only when the default type is Numeric."))
		if prefix:
			if not prefix.isascii() or not prefix.isprintable() or " " in prefix:
				frappe.throw(_("Code Prefix must be printable ASCII without spaces."))
			if len(prefix) > ascii_length - 4 or len(prefix) > numeric_length - 4:
				frappe.throw(_("Code Prefix is too long: leave at least 4 random characters in every code."))


@frappe.whitelist(methods=["POST"])
def test_connection():
	"""Log in to the configured BioStar X server to validate the settings."""
	frappe.only_for("System Manager")
	from qcs_biostarx_qr.biostarx.client import BioStarXClient, BioStarXError, BioStarXUnavailable

	try:
		BioStarXClient.from_settings().login()
	except BioStarXUnavailable as e:
		return {"ok": False, "message": _("BioStar X is not reachable: {0}").format(e)}
	except BioStarXError as e:
		return {"ok": False, "message": _("BioStar X rejected the login: {0}").format(e)}
	return {"ok": True, "message": _("Connected to BioStar X successfully.")}
