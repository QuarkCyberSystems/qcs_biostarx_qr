from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from qcs_biostarx_qr.biostarx.client import BioStarXUnavailable, BioStarXUserNotFound
from qcs_biostarx_qr.biostarx.codegen import generate_code
from qcs_biostarx_qr.biostarx.service import InvalidRequest, assign_code


def make_client(cards=(), registered=None):
	client = MagicMock()
	client.get_user.return_value = {"user_id": "1001", "cards": [{"id": c} for c in cards]}
	client.find_card.return_value = registered
	client.create_card.return_value = "501"
	return client


class TestBioStarXQR(IntegrationTestCase):
	def setUp(self):
		settings = frappe.get_doc("BioStarX QR Settings")
		settings.update(
			{
				"enabled": 1,
				"server_url": "https://biostar.example.com",
				"login_id": "admin",
				"password": "secret",
				"default_code_type": "ASCII",
				"ascii_length": 12,
				"numeric_length": 10,
				"code_prefix": "",
				"ascii_charset": "ABCDEFGHJKLMNPQRSTUVWXYZ23456789",
			}
		)
		settings.save(ignore_permissions=True)
		frappe.db.delete("BioStarX QR Log")

	def test_generators(self):
		settings = frappe.get_cached_doc("BioStarX QR Settings")
		ascii_code = generate_code("ASCII", settings)
		self.assertEqual(len(ascii_code), 12)
		self.assertTrue(set(ascii_code) <= set(settings.ascii_charset))
		numeric = generate_code("Numeric", settings)
		self.assertEqual(len(numeric), 10)
		self.assertTrue(numeric.isdigit() and numeric[0] != "0")

	def test_numeric_ignores_non_numeric_prefix(self):
		settings = frappe.get_doc("BioStarX QR Settings")
		settings.code_prefix = "VIS"
		numeric = generate_code("Numeric", settings)
		self.assertTrue(numeric.isdigit() and numeric[0] != "0")
		self.assertEqual(len(numeric), 10)
		settings.code_prefix = "77"
		self.assertTrue(generate_code("Numeric", settings).startswith("77"))

	def test_active_row_has_no_error(self):
		result = assign_code("1001", client=make_client())
		row = frappe.db.get_value(
			"BioStarX QR Log", {"code": result["code"]}, ["status", "error"], as_dict=True
		)
		self.assertEqual(row.status, "Active")
		self.assertFalse(row.error)

	def test_commits_inside_the_lock(self):
		events = []

		@contextmanager
		def fake_lock(*args, **kwargs):
			events.append("acquire")
			yield
			events.append("release")

		with (
			patch("qcs_biostarx_qr.biostarx.service.filelock", fake_lock),
			patch.object(frappe.db, "commit", side_effect=lambda: events.append("commit")),
		):
			assign_code("1001", client=make_client())
		self.assertEqual(events[:2], ["acquire", "commit"])
		self.assertEqual(events[-2:], ["commit", "release"])

	def test_prefix_is_applied(self):
		settings = frappe.get_doc("BioStarX QR Settings")
		settings.code_prefix = "VIS"
		self.assertEqual(len(generate_code("ASCII", settings)), 12)
		self.assertTrue(generate_code("ASCII", settings).startswith("VIS"))

	def test_default_ascii_goes_to_qr_card(self):
		client = make_client()
		result = assign_code("1001", client=client)
		self.assertEqual(result["code_type"], "ASCII")
		self.assertTrue(result["created"])
		client.create_card.assert_called_once()
		self.assertEqual(client.create_card.call_args.args[1]["id"], "6")
		client.set_user_cards.assert_called_once_with("1001", ["501"])

	def test_numeric_goes_to_csn_card(self):
		client = make_client()
		result = assign_code("1001", code_type="numeric", client=client)
		self.assertTrue(result["code"].isdigit())
		self.assertEqual(client.create_card.call_args.args[1]["id"], "0")

	def test_existing_cards_are_preserved(self):
		client = make_client(cards=["7"])
		assign_code("1001", client=client)
		client.set_user_cards.assert_called_once_with("1001", ["501", "7"])

	def test_retry_returns_same_code(self):
		client = make_client()
		first = assign_code("1001", client=client)
		client.get_user.return_value = {"user_id": "1001", "cards": [{"id": "501"}]}
		again = assign_code("1001", client=client)
		self.assertEqual(again["code"], first["code"])
		self.assertFalse(again["created"])
		client.create_card.assert_called_once()

	def test_replace_detaches_old_card(self):
		client = make_client()
		first = assign_code("1001", client=client)
		client.get_user.return_value = {"user_id": "1001", "cards": [{"id": "501"}, {"id": "7"}]}
		client.create_card.return_value = "502"
		second = assign_code("1001", replace=True, client=client)
		self.assertNotEqual(first["code"], second["code"])
		client.set_user_cards.assert_called_with("1001", ["502", "7"])
		statuses = frappe.get_all("BioStarX QR Log", fields=["code", "status"])
		self.assertEqual({s.code: s.status for s in statuses}[first["code"]], "Replaced")

	def test_code_removed_in_biostar_is_regenerated(self):
		client = make_client()
		assign_code("1001", client=client)
		client.get_user.return_value = {"user_id": "1001", "cards": []}
		client.create_card.return_value = "503"
		again = assign_code("1001", client=client)
		self.assertTrue(again["created"])

	def test_collision_in_biostar_is_skipped(self):
		client = make_client()
		client.find_card.side_effect = [{"id": "9"}, None]
		assign_code("1001", client=client)
		self.assertEqual(client.find_card.call_count, 2)

	def test_validation(self):
		for bad in ("", None, "a b", "x" * 60, "1;drop"):
			with self.assertRaises(InvalidRequest):
				assign_code(bad, client=make_client())
		with self.assertRaises(InvalidRequest):
			assign_code("1001", code_type="hex", client=make_client())

	def test_unknown_user_and_unavailable(self):
		client = make_client()
		client.get_user.side_effect = BioStarXUserNotFound("nope")
		with self.assertRaises(BioStarXUserNotFound):
			assign_code("1001", client=client)
		client.get_user.side_effect = BioStarXUnavailable("timeout")
		with self.assertRaises(BioStarXUnavailable):
			assign_code("1001", client=client)

	def test_failed_assignment_is_logged(self):
		client = make_client()
		client.set_user_cards.side_effect = BioStarXUnavailable("down")
		with self.assertRaises(BioStarXUnavailable):
			assign_code("1001", client=client)
		self.assertEqual(frappe.db.count("BioStarX QR Log", {"status": "Failed"}), 1)
