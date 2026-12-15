"""Public API for Salesforce.

POST /api/method/qcs_biostarx_qr.api.assign_code
Authorization: token <api_key>:<api_secret>   (a user with the "BioStarX QR API" role)
Body (JSON or form): user_id (required), code_type ("ASCII" | "Numeric", optional), replace (0/1, optional),
include_image (0/1, default 1: add the QR code as a PNG, "qr_image", to the response)
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from qcs_biostarx_qr.biostarx.client import (
	BioStarXError,
	BioStarXNotConfigured,
	BioStarXUnavailable,
	BioStarXUserNotFound,
)
from qcs_biostarx_qr.biostarx.qrimage import qr_image
from qcs_biostarx_qr.biostarx.service import InvalidRequest
from qcs_biostarx_qr.biostarx.service import assign_code as _assign_code

API_ROLES = ["BioStarX QR API", "System Manager"]


def _respond(payload, http_status):
	frappe.local.response["http_status_code"] = http_status
	return payload


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=120, seconds=60)
def assign_code(user_id=None, code_type=None, replace=0, include_image=1):
	"""Create (or return) the static QR code for a BioStar X user and push it to BioStar X."""
	frappe.only_for(API_ROLES)

	try:
		result = _assign_code(user_id, code_type=code_type, replace=frappe.utils.cint(replace))
	except InvalidRequest as e:
		return _respond({"status": "error", "message": str(e)}, 400)
	except BioStarXUserNotFound:
		return _respond({"status": "error", "message": _("User not found in BioStar X.")}, 404)
	except BioStarXNotConfigured:
		frappe.log_error(title="BioStar X not configured")
		return _respond(
			{
				"status": "not_configured",
				"message": _("The BioStar X connection is not configured. Please contact the administrator."),
			},
			503,
		)
	except BioStarXUnavailable:
		frappe.log_error(title="BioStar X unavailable")
		return _respond(
			{"status": "unavailable", "message": _("BioStar X is not responding. Please try again later.")},
			503,
		)
	except BioStarXError:
		frappe.log_error(title="BioStar X rejected request")
		return _respond(
			{
				"status": "error",
				"message": _("BioStar X could not process the request. Please try again later."),
			},
			502,
		)

	response = {
		"status": "success",
		"user_id": result["user_id"],
		"token": result["code"],
		"code_type": result["code_type"],
		"created": result["created"],
	}
	if frappe.utils.cint(include_image):
		response["qr_image"] = qr_image(result["code"])
	return response
