"""Pure preparation of the inspected Android 11.17 account protocol.

Builders perform no network or account-store access. A caller explicitly sends
the returned request through the App-compatible transport. Login signatures use
HMAC-SHA1 separately from the transport's X-Zse-96 signature.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
import hashlib
import hmac
import math
from types import MappingProxyType
import time
import unicodedata


API_ORIGIN = "https://api.zhihu.com"
ACCOUNT_BASE = API_ORIGIN + "/api/account/prod"
# Public application configuration, independently bound to original 11.17
# account.config.c -> gf0.b.i/j and the original protected-key/IV decoder.
# These are application constants; they are not an account's credentials.
DEFAULT_CLIENT_ID = "8d5227e0aaaa4797a763ac64e0c3b8"
DEFAULT_CLIENT_SECRET = "ecbefbf6b17e47ecb9035107866380"


class LoginError(ValueError):
    """A fixed diagnostic that never includes a request or server message."""

    def __init__(self, reason: str, *, http_status: int | None = None,
                 error_code: int | None = None):
        super().__init__("App login protocol request or response was rejected")
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code


def _string(value, *, allow_empty: bool = False, reason: str = "invalid_input") -> str:
    if not isinstance(value, str) or (not allow_empty and not value):
        raise LoginError(reason)
    return value


def _java_utf8(value: str) -> bytes:
    """Java UTF-8 output, joining surrogate pairs and replacing broken units."""
    result = bytearray()
    position = 0
    while position < len(value):
        code = ord(value[position])
        position += 1
        if 0xD800 <= code <= 0xDBFF:
            if position < len(value) and 0xDC00 <= ord(value[position]) <= 0xDFFF:
                code = 0x10000 + ((code - 0xD800) << 10) + ord(value[position]) - 0xDC00
                position += 1
            else:
                code = ord("?")
        elif 0xDC00 <= code <= 0xDFFF:
            code = ord("?")
        result.extend(chr(code).encode("utf-8"))
    return bytes(result)


def _quote_form(value: str) -> str:
    allowed = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789*-._"
    return "".join(chr(byte) if byte in allowed else f"%{byte:02X}"
                   for byte in _java_utf8(value))


def encode_form(fields: Mapping[str, str | None] |
                Iterable[tuple[str, str | None]]) -> bytes:
    """Preserve supplied field order and omit null Retrofit Field values."""
    pairs = fields.items() if isinstance(fields, Mapping) else fields
    encoded = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise LoginError("invalid_form")
        name, value = pair
        _string(name, reason="invalid_form")
        if value is None:
            continue
        _string(value, allow_empty=True, reason="invalid_form")
        encoded.append(_quote_form(name) + "=" + _quote_form(value))
    return "&".join(encoded).encode("ascii")


@dataclass(frozen=True)
class LoginRequest:
    method: str
    url: str
    body: bytes | None = field(repr=False)
    encrypt_body: bool = False

    @property
    def headers(self) -> dict[str, str]:
        result = {"Accept": "application/json"}
        if self.method == "POST":
            result["Content-Type"] = "application/x-www-form-urlencoded"
        return result


def _request(path: str, fields=(), *, method: str = "POST",
             encrypt: bool = True) -> LoginRequest:
    body = None if method == "GET" else encode_form(fields)
    return LoginRequest(method, API_ORIGIN + path, body, encrypt)


def _timestamp(value: int | str | None) -> str:
    if value is None:
        return str(time.time_ns() // 1_000_000_000)
    if type(value) is int and value >= 0:
        return str(value)
    if isinstance(value, str) and value and value.isascii() and value.isdecimal():
        return value
    raise LoginError("invalid_timestamp")


def calculate_login_signature(grant_type: str, client_id: str,
                              source: str, timestamp: int | str,
                              client_secret: str) -> str:
    """Official lowercase HMAC-SHA1(grant+client+package+seconds)."""
    values = [_string(value) for value in (grant_type, client_id, source, client_secret)]
    grant_type, client_id, source, client_secret = values
    stamp = _timestamp(timestamp)
    return hmac.new(_java_utf8(client_secret),
                    _java_utf8(grant_type + client_id + source + stamp),
                    hashlib.sha1).hexdigest()


def authorisation_fields(
    grant_type: str, *, username: str | None = None,
    password: str | None = None, digits: str | None = None,
    refresh_token: str | None = None, app_scene: str | None = None,
    timestamp: int | str | None = None,
    client_id: str | None = DEFAULT_CLIENT_ID,
    client_secret: str | None = DEFAULT_CLIENT_SECRET,
    source: str = "com.zhihu.android",
) -> dict[str, str]:
    if grant_type not in ("password", "digits", "refresh_token", "refresh_token_direct"):
        raise LoginError("unsupported_grant")
    _string(client_id, reason="client_credentials_unavailable")
    _string(client_secret, reason="client_credentials_unavailable")
    _string(source)
    stamp = _timestamp(timestamp)
    fields = {
        "client_id": client_id,
        "source": source,
        "signature": calculate_login_signature(grant_type, client_id, source, stamp, client_secret),
        "timestamp": stamp,
        "grant_type": grant_type,
    }
    if grant_type in ("password", "digits"):
        fields["username"] = _string(username)
        if grant_type == "password":
            fields["password"] = _string(password)
        else:
            fields["digits"] = _string(digits)
            if app_scene is not None:
                fields["app_scene"] = _string(app_scene, allow_empty=True)
    else:
        fields["refresh_token"] = _string(refresh_token)
    # Replayed original DTO -> Jackson -> java8 Collectors.toMap -> FormBody
    # order, including the app_scene="" case; do not use Python insertion
    # order of the DTO construction as a substitute for the original Map.
    if grant_type == "digits":
        order = ("app_scene", "grant_type", "signature", "digits", "source",
                 "client_id", "timestamp", "username")
    elif grant_type == "password":
        order = ("password", "grant_type", "signature", "source",
                 "client_id", "timestamp", "username")
    else:
        order = ("refresh_token", "grant_type", "signature", "source",
                 "client_id", "timestamp")
    return {key: fields[key] for key in order if key in fields}


def format_login_phone(number: str, country_code: str = "+86") -> str:
    """Match the UI region+number join; preserve an already complete number."""
    _string(number)
    _string(country_code)
    if (not country_code.startswith("+") or
            not country_code[1:].isascii() or not country_code[1:].isdecimal()):
        raise LoginError("invalid_phone")
    if number.startswith("+"):
        if not number[1:].isascii() or not number[1:].isdecimal():
            raise LoginError("invalid_phone")
        return number
    if not number.isascii() or not number.isdecimal():
        raise LoginError("invalid_phone")
    return country_code + number


def build_sms_request(phone_no: str, *, sms_type: str | None = None) -> LoginRequest:
    return _request("/api/account/prod/sms/digits",
                    (("phone_no", _string(phone_no)), ("sms_type", sms_type)))


def build_auth_digits_request(username: str, *, sms_type: str | None = None,
                              client_id: str | None = DEFAULT_CLIENT_ID) -> LoginRequest:
    _string(client_id, reason="client_credentials_unavailable")
    return _request("/api/account/prod/auth/digits",
                    (("username", _string(username)), ("sms_type", sms_type),
                     ("client_id", client_id)))


def build_validate_digits(phone_no: str, digits: str) -> LoginRequest:
    return _request("/api/account/prod/validate/digits",
                    (("phone_no", _string(phone_no)), ("digits", _string(digits))))


def build_password_login(username: str, password: str, *,
                         timestamp: int | str | None = None,
                         client_id: str | None = DEFAULT_CLIENT_ID,
                         client_secret: str | None = DEFAULT_CLIENT_SECRET,
                         source: str = "com.zhihu.android") -> LoginRequest:
    fields = authorisation_fields(
        "password", username=username, password=password, timestamp=timestamp,
        client_id=client_id, client_secret=client_secret, source=source)
    return _request("/api/account/prod/sign_in", fields)


def build_sms_login(username: str, digits: str, *, app_scene: str | None = None,
                    timestamp: int | str | None = None,
                    client_id: str | None = DEFAULT_CLIENT_ID,
                    client_secret: str | None = DEFAULT_CLIENT_SECRET,
                    source: str = "com.zhihu.android") -> LoginRequest:
    fields = authorisation_fields(
        "digits", username=username, digits=digits, app_scene=app_scene,
        timestamp=timestamp, client_id=client_id, client_secret=client_secret, source=source)
    return _request("/api/account/prod/sign_in", fields)


def build_refresh_login(refresh_token: str, *, direct: bool = False,
                        timestamp: int | str | None = None,
                        client_id: str | None = DEFAULT_CLIENT_ID,
                        client_secret: str | None = DEFAULT_CLIENT_SECRET,
                        source: str = "com.zhihu.android") -> LoginRequest:
    if type(direct) is not bool:
        raise LoginError("invalid_input")
    fields = authorisation_fields(
        "refresh_token_direct" if direct else "refresh_token", refresh_token=refresh_token,
        timestamp=timestamp, client_id=client_id, client_secret=client_secret, source=source)
    return _request("/api/account/prod/sign_in", fields)


def build_logout_request(access_token: str, *,
                         use_refresh_direct_sign: bool = False) -> LoginRequest:
    if type(use_refresh_direct_sign) is not bool:
        raise LoginError("invalid_input")
    return _request("/api/account/prod/client_logout",
                    (("token", _string(access_token)),
                     ("use_refresh_direct_sign", "1" if use_refresh_direct_sign else "0")))


def build_check_environment(refresh_token: str) -> LoginRequest:
    return _request("/api/account/prod/sign_in/environment",
                    (("refresh_token", _string(refresh_token)),))


def build_captcha_request(operation: str, input_text: str | None = None) -> LoginRequest:
    if operation == "check":
        return _request("/captcha", method="GET", encrypt=False)
    if operation == "get":
        return _request("/captcha", method="PUT", encrypt=False)
    if operation == "verify":
        return _request("/captcha", (("input_text", _string(input_text)),), encrypt=False)
    raise LoginError("unsupported_captcha_operation")


def _now(value: int | float | None) -> float:
    if value is None:
        return time.time()
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise LoginError("invalid_time")
    return float(value)


def _header_value(value, *, cookie: bool = False) -> str:
    _string(value, reason="invalid_session_response")
    if any(ord(char) <= 0x20 or ord(char) >= 0x7F for char in value):
        raise LoginError("invalid_session_response")
    if cookie and any(char in value for char in (';', ',', '"', "\\")):
        raise LoginError("invalid_session_response")
    return value


def _optional_account_uid(value) -> str | None:
    """Token.uid 对应 People.id 原始字符串；不数字化或跨字段填充。"""
    if type(value) is not str or not value.strip() or len(value) > 512:
        return None
    try:
        if len(value.encode("utf-8")) > 512:
            return None
    except UnicodeError:
        return None
    if any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in value):
        return None
    return value


def _optional_account_user_id(value) -> int | None:
    """Token.user_id 是正 long；不接受布尔、字符串、浮点或其他映射。"""
    return value if type(value) is int and 0 < value < (1 << 63) else None


@dataclass(frozen=True)
class AccountSession:
    access_token: str = field(repr=False)
    refresh_token: str | None = field(default=None, repr=False)
    cookies: Mapping[str, str] = field(default_factory=dict, repr=False)
    expires_in: int | None = None
    received_at: float = field(default_factory=time.time)
    verification_present: bool = False
    uid: str = field(default="", repr=False)
    user_id: int | None = field(default=None, repr=False)

    def __post_init__(self):
        _header_value(self.access_token)
        if self.refresh_token is not None:
            _header_value(self.refresh_token)
        if self.expires_in is not None and (type(self.expires_in) is not int or self.expires_in < 0):
            raise LoginError("invalid_session_response")
        _now(self.received_at)
        if type(self.verification_present) is not bool or not isinstance(self.cookies, Mapping):
            raise LoginError("invalid_session_response")
        copied = {}
        for name, value in self.cookies.items():
            if name not in ("q_c0", "z_c0"):
                raise LoginError("invalid_session_response")
            copied[name] = _header_value(value, cookie=True)
        object.__setattr__(self, "cookies", MappingProxyType(copied))
        if self.uid != "" and _optional_account_uid(self.uid) is None:
            raise LoginError("invalid_session_response")
        if self.user_id is not None and _optional_account_user_id(self.user_id) is None:
            raise LoginError("invalid_session_response")

    @classmethod
    def from_response(cls, payload: Mapping, *,
                      now: int | float | None = None) -> "AccountSession":
        if not isinstance(payload, Mapping):
            raise LoginError("invalid_session_response")
        if payload.get("error"):
            error = payload["error"]
            code = error.get("code") if isinstance(error, Mapping) else None
            raise LoginError("api_error", error_code=code if type(code) is int else None)
        access_token = _header_value(payload.get("access_token"))
        refresh_token = payload.get("refresh_token")
        if refresh_token is not None:
            _header_value(refresh_token)
        token_type = payload.get("token_type")
        if token_type is not None and not isinstance(token_type, str):
            raise LoginError("invalid_session_response")
        lifetime = payload.get("expires_in")
        if lifetime is not None and (type(lifetime) is not int or lifetime < 0):
            raise LoginError("invalid_session_response")
        cookie_object = payload.get("cookie")
        cookies = {}
        if cookie_object is not None:
            if not isinstance(cookie_object, Mapping):
                raise LoginError("invalid_session_response")
            for name in ("q_c0", "z_c0"):
                value = cookie_object.get(name)
                if value is not None:
                    cookies[name] = _header_value(value, cookie=True)
        verification = payload.get("verification")
        if verification is not None and not isinstance(verification, Mapping):
            raise LoginError("invalid_session_response")
        uid = payload.get("uid", "")
        user_id = payload.get("user_id")
        if "uid" in payload and _optional_account_uid(uid) is None:
            raise LoginError("invalid_session_response")
        if "user_id" in payload and _optional_account_user_id(user_id) is None:
            raise LoginError("invalid_session_response")
        return cls(access_token, refresh_token, cookies, lifetime, _now(now),
                   verification is not None, uid, user_id)

    def headers(self) -> dict[str, str]:
        result = {"Authorization": "Bearer " + self.access_token}
        if self.cookies:
            result["Cookie"] = "; ".join(name + "=" + self.cookies[name]
                                         for name in ("z_c0", "q_c0") if name in self.cookies)
        return result

    def is_expired(self, *, now: int | float | None = None) -> bool | None:
        if self.expires_in is None:
            return None
        return _now(now) >= self.received_at + self.expires_in

    def metadata(self, *, now: int | float | None = None) -> dict:
        expired = self.is_expired(now=now)
        return {
            "authenticated": expired is not True,
            "expired": expired,
            "refresh_available": self.refresh_token is not None,
            "received_at": self.received_at,
            "expires_in": self.expires_in,
            "expiry_known": self.expires_in is not None,
            "cookie_names": tuple(sorted(self.cookies)),
            "verification_present": self.verification_present,
        }
