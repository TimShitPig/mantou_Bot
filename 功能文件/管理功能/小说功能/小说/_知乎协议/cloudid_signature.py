"""CloudID request signature translated from this APK's small native libraries.

The Android Java caller normalizes null strings to "" before the seven-string
native call. Its normal non-null udid branch concatenates app_id, version,
the already encoded form body, udid, and timestamp, without separators. The
third (backup_udid) argument is not used in that branch. No hardware/device property,
APK, native code, or stored session is accessed by this implementation.
"""
from __future__ import annotations

import hashlib
import hmac


def _jni_utf8(value: str) -> bytes:
    """JNI GetStringUTFChars uses modified UTF-8, including NUL/surrogates."""
    if not isinstance(value, str):
        raise TypeError("CloudID signature arguments must be strings")
    units = value.encode("utf-16-be", "surrogatepass")
    output = bytearray()
    for index in range(0, len(units), 2):
        unit = units[index] << 8 | units[index + 1]
        if 0 < unit < 0x80:
            output.append(unit)
        elif unit < 0x800:
            output.extend((0xC0 | unit >> 6, 0x80 | unit & 0x3F))
        else:
            output.extend((0xE0 | unit >> 12, 0x80 | unit >> 6 & 0x3F, 0x80 | unit & 0x3F))
    return bytes(output)


def sign(sign_version: str, udid: str, backup_udid: str, form_body: str,
         app_id: str, request_timestamp: str, secure_key: str) -> str:
    """Reproduce CloudIDHelper.encrypt's Java-normalized seven-string call.

    form_body must be exactly the OkHttp-encoded form text sent over the wire,
    including its original order. secure_key is supplied by the caller; this
    function does not obtain, invent, persist, or log a device/session key.
    """
    # Validate the ignored backup_udid too, keeping the API faithful to seven
    # explicit string arguments rather than accidentally accepting raw NULL.
    for value in (sign_version, udid, backup_udid, form_body, app_id, request_timestamp, secure_key):
        if not isinstance(value, str):
            raise TypeError("CloudID signature arguments must be strings")
    data = _jni_utf8(app_id + sign_version + form_body + udid + request_timestamp)
    return hmac.new(_jni_utf8(secure_key), data, hashlib.sha1).hexdigest()
