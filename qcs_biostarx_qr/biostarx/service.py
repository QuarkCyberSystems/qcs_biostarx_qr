"""Business logic: generate a static visitor code and push it to the BioStar X user."""

import re

import frappe
from frappe.utils.synchronization import filelock

from qcs_biostarx_qr.biostarx.client import (
	CARD_TYPE_CSN,
	CARD_TYPE_QR,
	BioStarXClient,
	BioStarXError,
)
from qcs_biostarx_qr.biostarx.codegen import CODE_ASCII, CODE_NUMERIC, CODE_TYPES, generate_code

USER_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,48}$")
CARD_TYPES = {CODE_ASCII: CARD_TYPE_QR, CODE_NUMERIC: CARD_TYPE_CSN}
MAX_GENERATION_ATTEMPTS = 5
LOG = "BioStarX QR Log"


class InvalidRequest(ValueError):
	pass


def normalize_code_type(code_type, default):
	if not code_type:
		return default
	for known in CODE_TYPES:
		if str(code_type).strip().lower() == known.lower():
			return known
	raise InvalidRequest(f"code_type must be one of: {', '.join(CODE_TYPES)}")


def assign_code(user_id, code_type=None, replace=False, client=None):
	"""Make sure the BioStar X user has an active static code of the requested type.

	Returns {user_id, code, code_type, created}. Without `replace`, an existing active code is
	returned as is (so Salesforce retries are safe). With `replace`, a new code is generated and the
	old card is detached from the user.

	Raises InvalidRequest, BioStarXUserNotFound, BioStarXUnavailable or BioStarXError.
	"""
	user_id = str(user_id or "").strip()
	if not USER_ID_RE.match(user_id):
		raise InvalidRequest("user_id is missing or has invalid characters.")

	settings = frappe.get_cached_doc("BioStarX QR Settings")
	code_type = normalize_code_type(code_type, settings.default_code_type or CODE_ASCII)
	client = client or BioStarXClient.from_settings()

	with filelock(f"bxqr_user_{user_id}", timeout=30):
		# Under REPEATABLE READ this request's snapshot predates the lock, so it would not see a code
		# that a parallel request committed while we waited. Start a fresh snapshot here, and commit
		# before the lock is released (below), so requests for the same user are fully serialised.
		frappe.db.commit()  # nosemgrep
		user = client.get_user(user_id)  # also proves the user exists
		assigned = {str(c.get("id")) for c in (user.get("cards") or []) if c.get("id")}

		existing = _active_log(user_id, code_type)
		if existing and existing.biostar_card_id in assigned and not replace:
			return _result(user_id, existing.code, code_type, created=False)

		log = _new_log(user_id, code_type, settings, client)
		try:
			card_id = client.create_card(log.code, CARD_TYPES[code_type])
			log.biostar_card_id = card_id
			keep = assigned - ({existing.biostar_card_id} if existing else set())
			client.set_user_cards(user_id, sorted(keep | {card_id}))
		except BioStarXError as e:
			log.status = "Failed"
			log.error = str(e)[:500]
			log.save(ignore_permissions=True)
			frappe.db.commit()  # nosemgrep
			raise

		log.status = "Active"
		log.error = None
		log.save(ignore_permissions=True)
		if existing:
			frappe.db.set_value(LOG, existing.name, "status", "Replaced")
		frappe.db.commit()  # nosemgrep
		return _result(user_id, log.code, code_type, created=True)


def _active_log(user_id, code_type):
	name = frappe.db.get_value(
		LOG,
		{"biostar_user_id": user_id, "code_type": code_type, "status": "Active"},
		"name",
		order_by="creation desc",
	)
	return frappe.get_doc(LOG, name) if name else None


def _new_log(user_id, code_type, settings, client):
	"""Generate a code unused in our log and in BioStar X, and reserve it with a Failed log row."""
	for _ in range(MAX_GENERATION_ATTEMPTS):
		code = generate_code(code_type, settings)
		if frappe.db.exists(LOG, {"code": code}):
			continue
		if client.find_card(code):
			continue
		log = frappe.get_doc(
			{
				"doctype": LOG,
				"biostar_user_id": user_id,
				"code_type": code_type,
				"code": code,
				"status": "Failed",
				"error": "Not completed",
			}
		)
		log.insert(ignore_permissions=True)
		return log
	raise BioStarXError("Could not generate a unique code, please retry.")


def _result(user_id, code, code_type, created):
	return {"user_id": user_id, "code": code, "code_type": code_type, "created": created}
