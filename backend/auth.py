"""Password hashing and signed bearer-token helpers.

New passwords use PBKDF2-HMAC-SHA256. Legacy salted SHA-256 hashes are still
verified once and upgraded after a successful login.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from backend.config import SECRET_KEY, TOKEN_TTL_SECONDS

_PBKDF2_ITERATIONS = 310_000


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.b64decode(value + padding, altchars=b"-_", validate=True)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        _PBKDF2_ITERATIONS,
        _b64url_encode(salt),
        _b64url_encode(digest),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        if stored.startswith("pbkdf2_sha256$"):
            algorithm, iterations, salt_text, digest_text = stored.split("$", 3)
            if algorithm != "pbkdf2_sha256":
                return False
            iteration_count = int(iterations)
            if iteration_count < 100_000 or iteration_count > 2_000_000:
                return False
            salt = _b64url_decode(salt_text)
            expected = _b64url_decode(digest_text)
            actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iteration_count)
            return hmac.compare_digest(actual, expected)

        # Backward compatibility for the original application's salted SHA-256 format.
        salt, expected_hex = stored.split(":", 1)
        actual_hex = hashlib.sha256(f"{salt}{password}".encode("utf-8")).hexdigest()
        return hmac.compare_digest(actual_hex, expected_hex)
    except (ValueError, TypeError, UnicodeError):
        return False


def password_needs_rehash(stored: str) -> bool:
    return not stored.startswith("pbkdf2_sha256$")


def create_token(user_id: int, email: str) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": str(user_id), "email": email, "iat": now, "exp": now + TOKEN_TTL_SECONDS}
    head_part = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_part = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{head_part}.{payload_part}".encode("ascii")
    signature = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{head_part}.{payload_part}.{_b64url_encode(signature)}"


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header = json.loads(_b64url_decode(parts[0]))
        if not isinstance(header, dict) or header.get("alg") != "HS256" or header.get("typ") != "JWT":
            return None
        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
        supplied_signature = _b64url_decode(parts[2])
        expected_signature = hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(supplied_signature, expected_signature):
            return None
        payload = json.loads(_b64url_decode(parts[1]))
        if not isinstance(payload, dict):
            return None
        if int(payload.get("exp", 0)) <= int(time.time()):
            return None
        int(payload.get("sub"))
        return payload
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
        return None
