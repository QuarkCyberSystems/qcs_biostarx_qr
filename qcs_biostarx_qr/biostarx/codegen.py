"""Static visitor code generation."""

import secrets

CODE_ASCII = "ASCII"
CODE_NUMERIC = "Numeric"
CODE_TYPES = (CODE_ASCII, CODE_NUMERIC)


def generate_code(code_type, settings):
	"""Return a random code of the given type, honouring prefix and length from settings."""
	prefix = settings.code_prefix or ""
	if code_type == CODE_NUMERIC:
		# A Numeric code is enrolled as a CSN card, which BioStar X rejects unless it is all digits, so
		# a non-numeric prefix (allowed when the default type is ASCII) only applies to ASCII codes.
		if not prefix.isdigit():
			prefix = ""
		length = settings.numeric_length
		remaining = length - len(prefix)
		# First random digit is never 0 so the value survives numeric parsing on the device side.
		digits = str(secrets.choice("123456789")) + "".join(
			secrets.choice("0123456789") for _ in range(remaining - 1)
		)
		return prefix + digits
	if code_type == CODE_ASCII:
		remaining = settings.ascii_length - len(prefix)
		return prefix + "".join(secrets.choice(settings.ascii_charset) for _ in range(remaining))
	raise ValueError(f"Unknown code type: {code_type}")
