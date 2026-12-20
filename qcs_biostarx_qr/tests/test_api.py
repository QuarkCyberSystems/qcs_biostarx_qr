import base64
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from qcs_biostarx_qr.api import assign_code
from qcs_biostarx_qr.biostarx.client import (
	BioStarXError,
	BioStarXNotConfigured,
	BioStarXUnavailable,
	BioStarXUserNotFound,
)
from qcs_biostarx_qr.biostarx.service import InvalidRequest

SERVICE = "qcs_biostarx_qr.api._assign_code"


class TestAssignCodeAPI(IntegrationTestCase):
	def call(self, **kwargs):
		frappe.set_user("Administrator")
		frappe.local.response.pop("http_status_code", None)
		payload = assign_code(**kwargs)
		return payload, frappe.local.response.get("http_status_code")

	def test_success_returns_token(self):
		with patch(
			SERVICE, return_value={"user_id": "1", "code": "ABC123", "code_type": "ASCII", "created": True}
		):
			payload, status = self.call(user_id="1")
		self.assertEqual(payload["status"], "success")
		self.assertEqual(payload["token"], "ABC123")
		self.assertIn(status, (None, 200))

	def test_success_includes_png_image(self):
		with patch(
			SERVICE, return_value={"user_id": "1", "code": "ABC123", "code_type": "ASCII", "created": True}
		):
			payload, _ = self.call(user_id="1")
		image = payload["qr_image"]
		self.assertEqual(image["content_type"], "image/png")
		self.assertTrue(image["data_uri"].startswith("data:image/png;base64,"))
		self.assertEqual(base64.b64decode(image["base64"])[:8], b"\x89PNG\r\n\x1a\n")

	def test_image_is_full_size_qr_not_micro_qr(self):
		from qcs_biostarx_qr.biostarx.qrimage import render_png

		png = render_png("ABC123")
		width = int.from_bytes(png[16:20], "big")
		# Smallest full QR code is 21 modules; with border 2 and scale 8 that is 200 px. Micro QR is smaller.
		self.assertGreaterEqual(width, (21 + 2 * 2) * 8)

	def test_image_can_be_disabled(self):
		with patch(
			SERVICE, return_value={"user_id": "1", "code": "123456", "code_type": "Numeric", "created": True}
		):
			payload, _ = self.call(user_id="1", include_image=0)
		self.assertNotIn("qr_image", payload)
		self.assertEqual(payload["token"], "123456")

	def test_error_mapping(self):
		cases = [
			(InvalidRequest("bad"), 400),
			(BioStarXUserNotFound("x"), 404),
			(BioStarXUnavailable("down"), 503),
			(BioStarXNotConfigured("off"), 503),
			(BioStarXError("rejected"), 502),
		]
		for exc, expected in cases:
			with self.subTest(exc=type(exc).__name__), patch(SERVICE, side_effect=exc):
				payload, status = self.call(user_id="1")
				self.assertEqual(status, expected)
				self.assertNotEqual(payload["status"], "success")

	def test_not_configured_message(self):
		with patch(SERVICE, side_effect=BioStarXNotConfigured("off")):
			payload, status = self.call(user_id="1")
		self.assertEqual(status, 503)
		self.assertEqual(payload["status"], "not_configured")

	def test_unavailable_message(self):
		with patch(SERVICE, side_effect=BioStarXUnavailable("down")):
			payload, _ = self.call(user_id="1")
		self.assertEqual(payload["status"], "unavailable")
		self.assertIn("try again later", payload["message"])

	def test_requires_role(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			assign_code(user_id="1")
		frappe.set_user("Administrator")
