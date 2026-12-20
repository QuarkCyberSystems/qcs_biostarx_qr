"""Thin client for the BioStar X REST API (private cloud instance).

Endpoints used, from the official BioStar X API reference / Postman collection:

- POST /api/login                       -> session id in the bs-session-id response header
- GET  /api/users/{id}                  -> user details (includes assigned cards)
- GET  /api/v2/cards/registered?card_id -> is a card id already in use
- POST /api/cards                       -> enroll a card (CSN = type 0, QR/Barcode = type 6)
- PUT  /api/users/{id}                  -> assign cards to the user

Every BioStar response carries Response.code ("0" = success); "10"/"11" mean login required/expired.
"""

import frappe
import requests

SESSION_HEADER = "bs-session-id"
SESSION_CACHE_KEY = "qcs_biostarx_qr:session"
SESSION_TTL = 20 * 60  # seconds; BioStar X sessions expire on inactivity, we re-login once on 10/11

SUCCESS_CODE = "0"
LOGIN_REQUIRED_CODES = {"10", "11"}

CARD_TYPE_CSN = {"id": "0", "type": "1"}
CARD_TYPE_QR = {"id": "6", "type": "6"}


class BioStarXError(Exception):
	"""BioStar X answered, but with an error."""

	def __init__(self, message, code=None, http_status=None):
		super().__init__(message)
		self.code = code
		self.http_status = http_status


class BioStarXUnavailable(BioStarXError):
	"""BioStar X could not be reached or failed with a server-side error. Safe to retry later."""


class BioStarXUserNotFound(BioStarXError):
	pass


class BioStarXLoginFailed(BioStarXError):
	"""BioStar X refused the login (wrong credentials or not a BioStar X server)."""


class BioStarXNotConfigured(BioStarXError):
	"""BioStarX QR Settings is disabled or incomplete. Needs an administrator, not a retry."""


class BioStarXClient:
	def __init__(self, base_url, login_id, password, verify_ssl=True, timeout=15):
		self.base_url = base_url.rstrip("/")
		self.login_id = login_id
		self.password = password
		self.verify_ssl = bool(verify_ssl)
		self.timeout = timeout
		self._session_id = None

	@classmethod
	def from_settings(cls):
		settings = frappe.get_cached_doc("BioStarX QR Settings")
		if not settings.enabled:
			raise BioStarXNotConfigured("BioStar X integration is disabled in BioStarX QR Settings.")
		if not (settings.server_url and settings.login_id):
			raise BioStarXNotConfigured("BioStarX QR Settings is not configured.")
		return cls(
			settings.server_url,
			settings.login_id,
			settings.get_password("password"),
			verify_ssl=settings.verify_ssl,
			timeout=settings.timeout or 15,
		)

	# -- session -------------------------------------------------------------------------------

	def login(self):
		response = self._send(
			"POST",
			"/api/login",
			json={"User": {"login_id": self.login_id, "password": self.password}},
			auth=False,
		)
		session_id = response.headers.get(SESSION_HEADER)
		body = self._parse(response)
		if not session_id:
			raise BioStarXLoginFailed(
				"BioStar X login did not return a session id.", self._code(body), response.status_code
			)
		self._session_id = session_id
		frappe.cache.set_value(self._cache_key(), session_id, expires_in_sec=SESSION_TTL)
		return session_id

	def _cache_key(self):
		return f"{SESSION_CACHE_KEY}:{self.base_url}:{self.login_id}"

	def _ensure_session(self):
		if not self._session_id:
			self._session_id = frappe.cache.get_value(self._cache_key())
		if not self._session_id:
			self.login()

	def _drop_session(self):
		self._session_id = None
		frappe.cache.delete_value(self._cache_key())

	# -- transport -----------------------------------------------------------------------------

	def _send(self, method, path, auth=True, **kwargs):
		headers = {}
		if auth:
			headers[SESSION_HEADER] = self._session_id
		try:
			return requests.request(
				method,
				self.base_url + path,
				headers=headers,
				timeout=self.timeout,
				verify=self.verify_ssl,
				**kwargs,
			)
		except requests.exceptions.RequestException as e:
			raise BioStarXUnavailable(f"{type(e).__name__}: {e}") from e

	@staticmethod
	def _parse(response):
		try:
			return response.json()
		except ValueError:
			return {}

	@staticmethod
	def _code(body):
		return str((body.get("Response") or {}).get("code", ""))

	def request(self, method, path, **kwargs):
		"""Call an authenticated endpoint, re-logging in once if the session is gone."""
		self._ensure_session()
		for attempt in (1, 2):
			response = self._send(method, path, **kwargs)
			body = self._parse(response)
			code = self._code(body)

			session_gone = response.status_code == 401 or code in LOGIN_REQUIRED_CODES
			if session_gone and attempt == 1:
				self._drop_session()
				self.login()
				continue

			if response.status_code >= 500:
				raise BioStarXUnavailable(f"HTTP {response.status_code}", code, response.status_code)
			if response.status_code == 404:
				raise BioStarXUserNotFound("Not found", code, 404)
			if response.status_code >= 400 or (code and code != SUCCESS_CODE):
				message = (body.get("Response") or {}).get("message") or f"HTTP {response.status_code}"
				raise BioStarXError(message, code, response.status_code)
			return body

	# -- operations ----------------------------------------------------------------------------

	def get_user(self, user_id):
		"""Return the User dict, or raise BioStarXUserNotFound."""
		try:
			body = self.request("GET", f"/api/users/{user_id}")
		except BioStarXError as e:
			if isinstance(e, BioStarXUnavailable | BioStarXUserNotFound | BioStarXLoginFailed):
				raise
			# BioStar X reports an unknown user id as a non-zero Response.code, not a 404.
			raise BioStarXUserNotFound(str(e), e.code, e.http_status) from e
		user = body.get("User")
		if not user:
			raise BioStarXUserNotFound("User not found in BioStar X.", self._code(body))
		return user

	def find_card(self, card_id):
		"""Return the existing card dict if card_id is already registered, else None."""
		body = self.request("GET", "/api/v2/cards/registered", params={"card_id": card_id})
		return body.get("Card") or None

	def create_card(self, card_id, card_type):
		"""Enroll a card and return its internal BioStar card id."""
		body = self.request(
			"POST",
			"/api/cards",
			json={"CardCollection": {"rows": [{"card_id": card_id, "card_type": dict(card_type)}]}},
		)
		rows = (body.get("CardCollection") or {}).get("rows") or []
		internal_id = rows[0].get("id") if rows else None
		if not internal_id:
			# Response shape differs between versions: look the card up instead.
			card = self.find_card(card_id)
			internal_id = card.get("id") if card else None
		if not internal_id:
			raise BioStarXError("BioStar X created the card but did not return its id.")
		return str(internal_id)

	def set_user_cards(self, user_id, card_ids):
		"""Replace the user's assigned cards with card_ids (internal BioStar card ids)."""
		self.request(
			"PUT",
			f"/api/users/{user_id}",
			json={"User": {"cards": [{"id": str(c)} for c in card_ids]}},
		)
