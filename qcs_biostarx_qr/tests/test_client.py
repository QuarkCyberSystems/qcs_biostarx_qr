from unittest.mock import MagicMock, patch

import requests
from frappe.tests import IntegrationTestCase

from qcs_biostarx_qr.biostarx.client import (
	BioStarXClient,
	BioStarXError,
	BioStarXLoginFailed,
	BioStarXUnavailable,
	BioStarXUserNotFound,
)

SEND = "qcs_biostarx_qr.biostarx.client.requests.request"


def resp(body=None, status=200, headers=None):
	r = MagicMock()
	r.status_code = status
	r.json.return_value = body if body is not None else {}
	r.headers = headers or {}
	return r


def ok(extra=None):
	return resp({**(extra or {}), "Response": {"code": "0"}})


class TestBioStarXClient(IntegrationTestCase):
	def setUp(self):
		self.client = BioStarXClient("https://bs.example.com/", "admin", "pw")
		self.client._session_id = "sess"

	def test_login_reads_session_header(self):
		with patch(SEND, return_value=resp({"User": {}}, headers={"bs-session-id": "abc"})) as send:
			self.assertEqual(self.client.login(), "abc")
		self.assertEqual(send.call_args.args[:2], ("POST", "https://bs.example.com/api/login"))

	def test_network_errors_are_unavailable(self):
		with (
			patch(SEND, side_effect=requests.exceptions.ConnectTimeout("t")),
			self.assertRaises(BioStarXUnavailable),
		):
			self.client.get_user("1")

	def test_server_error_is_unavailable(self):
		with patch(SEND, return_value=resp(status=502)), self.assertRaises(BioStarXUnavailable):
			self.client.get_user("1")

	def test_expired_session_relogs_once(self):
		responses = [
			resp({"Response": {"code": "11"}}),
			resp({}, headers={"bs-session-id": "new"}),
			ok({"User": {"user_id": "1"}}),
		]
		with patch(SEND, side_effect=responses) as send:
			self.assertEqual(self.client.get_user("1")["user_id"], "1")
		self.assertEqual(send.call_count, 3)

	def test_rejected_login_is_not_reported_as_unknown_user(self):
		self.client._session_id = None
		with (
			patch(
				SEND, return_value=resp({"Response": {"code": "1", "message": "bad password"}}, status=401)
			),
			patch("qcs_biostarx_qr.biostarx.client.frappe.cache.get_value", return_value=None),
			self.assertRaises(BioStarXLoginFailed),
		):
			self.client.get_user("1")

	def test_unknown_user(self):
		with (
			patch(SEND, return_value=resp({"Response": {"code": "400", "message": "no user"}})),
			self.assertRaises(BioStarXUserNotFound),
		):
			self.client.get_user("999")

	def test_find_card(self):
		with patch(SEND, return_value=ok()):
			self.assertIsNone(self.client.find_card("X"))
		with patch(SEND, return_value=ok({"Card": {"id": 19}})):
			self.assertEqual(self.client.find_card("X")["id"], 19)

	def test_create_card_falls_back_to_lookup(self):
		with patch(SEND, side_effect=[ok(), ok({"Card": {"id": 77}})]):
			self.assertEqual(self.client.create_card("X", {"id": "6", "type": "6"}), "77")

	def test_create_card_error(self):
		with (
			patch(SEND, return_value=resp({"Response": {"code": "5", "message": "dup"}})),
			self.assertRaises(BioStarXError),
		):
			self.client.create_card("X", {"id": "6", "type": "6"})

	def test_set_user_cards_payload(self):
		with patch(SEND, return_value=ok()) as send:
			self.client.set_user_cards("5", ["1", "2"])
		self.assertEqual(send.call_args.kwargs["json"], {"User": {"cards": [{"id": "1"}, {"id": "2"}]}})
