"""Pure request preparation for the APK's CloudID anonymous bootstrap.

This module performs no I/O. Device properties and session values are never
read from the host, environment, files, Android, or SDKs. Unknown identity
fields stay absent; a random UUID/UDID/MS-ID is not invented. The minimal map
uses only Java Builder numeric defaults and this APK's public application
metadata. It has not been established that the server accepts that minimal
map. Callers must distinguish preparing a request from completing bootstrap.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping
from urllib.parse import quote_plus

from .app_protocol import PreparedRequest, prepare_request
from .app_profile import APP_VERSION, APP_VERSION_CODE, APP_BUNDLE_ID
from .bangcle_crypto import encrypt as _default_encrypt
from .cloudid_signature import sign as _cloudid_sign


_BASE = "https://api.zhihu.com/api/account/prod/init/"
ENDPOINTS = {
    "new_flow_check": _BASE + "new_flow_check",
    "udid": _BASE + "udid",
    "udid_guest": _BASE + "udid_guest",
}
SIGN_VERSION = "2"
_NUMERIC_DEFAULTS = {
    "tz_of": 0,
    "nt_st": 0,
    "cp_ct": 0,
    "tt_mem": 0,
    "fr_mem": 0,
    "tt_st": 0,
    "fr_st": 0,
    "bt_ck": 0,
    "latitude": 0.0,
    "longitude": 0.0,
    "zx_expired": 0,
    "app_install_time": 0,
}


def minimal_device_info() -> dict[str, str | int | float]:
    """Return Java primitive defaults plus known app metadata, not a device ID.

    Real app collection replaces several zero values with runtime data. These
    zeros mean no such data was supplied here; server acceptance is unproven.
    """
    return {
        **_NUMERIC_DEFAULTS,
        "app_version": APP_VERSION,
        "app_build": APP_VERSION_CODE,
        "bundle_id": APP_BUNDLE_ID,
    }


def _form_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and math.isfinite(value):
        return str(value)
    raise TypeError("DeviceInfo fields must be finite numbers, strings, booleans or None")


def build_bootstrap_form(
    device_info: Mapping[str, str | int | float | None] | None = None,
    *, source: str = "com.zhihu.android",
) -> bytes:
    """Build the sorted form used by all three bootstrap POSTs.

    An explicit mapping replaces the minimal map entirely. Add any known
    optional ExtraParams there. Java TreeMap uses String.compareTo; null and
    empty string values are skipped by FormBody creation, numeric zero is kept.
    """
    if not isinstance(source, str) or not source:
        raise ValueError("source must be a nonempty explicit package name")
    fields = minimal_device_info() if device_info is None else dict(device_info)
    fields["source"] = source
    if any(not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_]+", key) for key in fields):
        raise TypeError("DeviceInfo field names must be ASCII form identifiers")
    pairs = []
    for key in sorted(fields, key=lambda item: item.encode("utf-16-be")):
        value = fields[key]
        if value is None or value == "":
            continue
        text = _form_value(value)
        # OkHttp FormBody.Builder.add uses form encoding, including space='+'.
        # Java names here are ASCII field keys; encodedValue() is also the
        # exact byte representation included in the CloudID HMAC input.
        pairs.append(quote_plus(key, safe="*") + "=" + quote_plus(text, safe="*").replace("~", "%7E"))
    return "&".join(pairs).encode("ascii")


def cloudid_signature(
    form_body: bytes, *, app_id: str, secure_key: str, timestamp: int | str,
    udid: str = "", backup_udid: str = "",
) -> str:
    """CloudIDHelper.encrypt's confirmed seven-string normal branch.

    JNI args are sign_version, udid, backup_udid, form, app_id, req_ts, key.
    The native HMAC concatenates app_id+version+form+udid+req_ts; backup_udid is
    unused in that branch. Neither HTTP method nor URL belongs in the input.
    """
    if not isinstance(form_body, bytes):
        raise TypeError("form_body must be bytes")
    if not isinstance(app_id, str) or not app_id:
        raise ValueError("app_id must be explicit and nonempty")
    if not isinstance(secure_key, str) or not secure_key:
        raise ValueError("secure_key must be explicit and nonempty")
    if not isinstance(udid, str) or not isinstance(backup_udid, str):
        raise TypeError("udid and backup_udid must be strings")
    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, str)):
        raise TypeError("timestamp must be epoch seconds as an integer or string")
    ts = str(timestamp)
    if not ts.isascii() or not ts.isdigit():
        raise ValueError("timestamp must contain only epoch-second digits")
    text = form_body.decode("ascii")
    return _cloudid_sign(SIGN_VERSION, udid, backup_udid, text, app_id, ts, secure_key)


def _set_header(headers: dict[str, str], name: str, value: str | None) -> None:
    for key in list(headers):
        if key.lower() == name.lower():
            del headers[key]
    if value is not None:
        headers[name] = value


def prepare_bootstrap_request(
    endpoint: str,
    device_info: Mapping[str, str | int | float | None] | None = None,
    *, app_id: str, secure_key: str, timestamp: int | str,
    udid: str = "", backup_udid: str = "",
    headers: Mapping[str, str] | None = None,
    encrypt: Callable[[bytes], bytes] = _default_encrypt,
) -> PreparedRequest:
    """Prepare one POST, including CloudID HMAC and common API envelope.

    The caller manages the serial response-dependent new_flow_check / udid /
    udid_guest flow. This helper never sends a request or claims registration
    succeeded. Normal API headers/Authorization must be supplied explicitly.
    """
    if endpoint not in ENDPOINTS:
        raise ValueError("endpoint must be new_flow_check, udid or udid_guest")
    body = build_bootstrap_form(device_info)
    signature = cloudid_signature(
        body, app_id=app_id, secure_key=secure_key, timestamp=timestamp,
        udid=udid, backup_udid=backup_udid,
    )
    copied = dict(headers or {})
    for name, value in copied.items():
        if not isinstance(name, str) or not isinstance(value, str):
            raise TypeError("header names and values must be strings")
        if any(char in name + value for char in "\r\n\x00"):
            raise ValueError("headers must not contain newline or NUL characters")
    _set_header(copied, "Content-Type", "application/x-www-form-urlencoded")
    _set_header(copied, "Content-Length", None)
    _set_header(copied, "x-app-id", app_id)
    _set_header(copied, "x-sign-version", SIGN_VERSION)
    _set_header(copied, "x-req-ts", str(timestamp))
    _set_header(copied, "x-req-signature", signature)
    _set_header(copied, "x-udid", udid or backup_udid or None)
    return prepare_request(ENDPOINTS[endpoint], body, copied, encrypt=encrypt)


__all__ = [
    "ENDPOINTS", "SIGN_VERSION", "minimal_device_info", "build_bootstrap_form",
    "cloudid_signature", "prepare_bootstrap_request",
]
