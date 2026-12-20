"""QR code image rendering (PNG) for the API response."""

import base64
import io

import segno

CONTENT_TYPE = "image/png"


def render_png(code, scale=8, border=2, error="M"):
	"""Return the PNG bytes of a QR code that encodes the given code.

	Always a full-size QR code: segno.make() picks Micro QR for short data, which phone cameras and
	most access-control readers cannot scan.
	"""
	qr = segno.make_qr(str(code), error=error)
	buffer = io.BytesIO()
	qr.save(buffer, kind="png", scale=scale, border=border)
	return buffer.getvalue()


def qr_image(code):
	"""Return {"content_type", "base64", "data_uri"} for the QR code of the given code."""
	encoded = base64.b64encode(render_png(code)).decode()
	return {
		"content_type": CONTENT_TYPE,
		"base64": encoded,
		"data_uri": f"data:{CONTENT_TYPE};base64,{encoded}",
	}
