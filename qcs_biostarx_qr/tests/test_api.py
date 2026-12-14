from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from qcs_biostarx_qr.api import assign_code
from qcs_biostarx_qr.biostarx.client import BioStarXError, BioStarXUnavailable, BioStarXUserNotFound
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

	def test_error_mapping(self):
		cases = [
			(InvalidRequest("bad"), 400),
			(BioStarXUserNotFound("x"), 404),
			(BioStarXUnavailable("down"), 503),
			(BioStarXError("rejected"), 502),
		]
		for exc, expected in cases:
			with self.subTest(exc=type(exc).__name__), patch(SERVICE, side_effect=exc):
				payload, status = self.call(user_id="1")
				self.assertEqual(status, expected)
				self.assertNotEqual(payload["status"], "success")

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
