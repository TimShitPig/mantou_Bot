"""Pure wire encoding for the fingerprint SDK's /zst/events/d or /s request.

This module does not collect/fabricate Android metadata, select the TFraud
branch, or contact the service. Pass metadata actually appropriate for the
server-selected mode. It never claims a locally constructed value is st_ruid.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass

from .aes_cbc import encrypt_cbc


# Public application constants recovered from the SDK, not account credentials.
DEFAULT_SIGN_KEY = "F1LiufZpstUlhDjSGu8PrgRQWyLd1d9E"
DEFAULT_AES_KEY = b"8pf7FMb1hwkFj9ue7kqwnm84azWd5rE6"
CONTENT_TYPE = "application/x-www-form-urlencoded"


@dataclass(frozen=True)
class FingerprintRequest:
    body: bytes
    headers: dict[str, str]


def android_base64_urlsafe(data: bytes) -> str:
    """Android Base64 flags=8: URL-safe, padding, LF at 76 columns and EOF.

    Flags=8 is deliberately different from flags=10 (URL_SAFE|NO_WRAP).
    """
    if not isinstance(data, bytes):
        raise TypeError("data must be bytes")
    return base64.encodebytes(data).translate(bytes.maketrans(b"+/", b"-_")).decode("ascii")


def encode_payload(metadata_json: str | bytes, *, aes_key: bytes = DEFAULT_AES_KEY) -> str:
    """Reproduce j.s.g(): URL-safe base64 -> '=' alignment -> AES -> base64.

    Input JSON formatting is kept exactly as provided. The first Base64's LF
    characters count toward the 16-byte alignment and must not be stripped.
    """
    if isinstance(metadata_json, str):
        data = metadata_json.encode("utf-8")
    elif isinstance(metadata_json, bytes):
        data = metadata_json
    else:
        raise TypeError("metadata_json must be a string or bytes")
    if not data:
        raise ValueError("metadata_json must not be empty")
    encoded = android_base64_urlsafe(data).encode("ascii")
    aligned = encoded + b"=" * (-len(encoded) % 16)
    encrypted = encrypt_cbc(aligned, aes_key, aes_key[:16])
    return android_base64_urlsafe(encrypted)


def signature_input(
    body: str,
    *,
    app_id: str,
    platform_id: str,
    timestamp_ms: int,
    udid: str | None = None,
    st_ruid: str | None = None,
) -> bytes:
    """Reproduce j.s.B/h's concatenation without any separators."""
    if not isinstance(body, str) or not isinstance(app_id, str) or not isinstance(platform_id, str):
        raise TypeError("body, app_id and platform_id must be strings")
    if isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, int):
        raise TypeError("timestamp_ms must be an integer")
    if udid is not None and not isinstance(udid, str):
        raise TypeError("udid must be a string or None")
    if st_ruid is not None and not isinstance(st_ruid, str):
        raise TypeError("st_ruid must be a string or None")
    return (app_id + platform_id + str(timestamp_ms) + body + (udid or "") + (st_ruid or "")).encode("utf-8")


def registration_headers(
    body: str,
    *,
    app_id: str,
    platform_id: str,
    timestamp_ms: int,
    udid: str | None = None,
    st_ruid: str | None = None,
    sign_key: str = DEFAULT_SIGN_KEY,
) -> dict[str, str]:
    """Build the SDK headers, preserving the encoded body's trailing LF.

    The apparent HmacSHA256 constant is transformed by j.m.d's exception path
    into HmacSHA1 ("HmacSHA" + str(256 >> 8)). The wire digest is 40 hex chars.
    """
    content = signature_input(body, app_id=app_id, platform_id=platform_id,
                              timestamp_ms=timestamp_ms, udid=udid, st_ruid=st_ruid)
    if not isinstance(sign_key, str):
        raise TypeError("sign_key must be a string")
    headers = {
        "X-APP-ID": app_id,
        "X-PLATFORM-ID": platform_id,
        "X-REQ-TS": str(timestamp_ms),
        "X-REQ-SIGNATURE": hmac.new(sign_key.encode("utf-8"), content, hashlib.sha1).hexdigest(),
    }
    if udid:
        headers["X-UDID"] = udid
    if st_ruid:
        headers["X-ZST-82"] = st_ruid
    for name, value in headers.items():
        if any(character in value for character in "\r\n\x00"):
            raise ValueError(f"invalid line break in {name}")
    return headers


def prepare_registration(
    metadata_json: str | bytes,
    *,
    app_id: str,
    platform_id: str,
    timestamp_ms: int,
    udid: str | None = None,
    st_ruid: str | None = None,
    aes_key: bytes = DEFAULT_AES_KEY,
    sign_key: str = DEFAULT_SIGN_KEY,
) -> FingerprintRequest:
    """Prepare raw body and headers; caller follows the real server P policy."""
    body = encode_payload(metadata_json, aes_key=aes_key)
    headers = registration_headers(body, app_id=app_id, platform_id=platform_id,
                                   timestamp_ms=timestamp_ms, udid=udid, st_ruid=st_ruid,
                                   sign_key=sign_key)
    headers["Content-Type"] = CONTENT_TYPE
    return FingerprintRequest(body=body.encode("ascii"), headers=headers)


def parse_st_ruid(response: str | bytes) -> str:
    """Read the server's top-level st_ruid; do not locally invent/decrypt it.

    The non-TFraud /d branch stores this value verbatim. A server-selected
    TFraud /s branch has extra SDK-specific response processing outside this
    function; callers must not silently substitute the non-TFraud flow.
    """
    payload = json.loads(response)
    value = payload.get("st_ruid") if isinstance(payload, dict) else None
    if not isinstance(value, str) or not value:
        raise ValueError("response does not contain a nonempty top-level st_ruid")
    return value
