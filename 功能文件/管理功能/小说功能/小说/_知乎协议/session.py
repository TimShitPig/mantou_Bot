"""In-memory anonymous bootstrap, using only explicit transport and app constants.

No session file, Cookie database, environment variable, device, hardware SDK or
external process is read. Requests are prepared locally and sent only through
the provided four-argument transport callback. No tokens/cookies are printed,
persisted, included in repr, or added to public diagnostic metadata.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from .app_protocol import normalize_header_values, prepare_request
from .app_profile import reference_headers, software_build_code, raw_timezone_offset_seconds
from .bangcle_crypto import encrypt as _encrypt
from .guest_bootstrap import ENDPOINTS, minimal_device_info, prepare_bootstrap_request


# Public application identifiers recovered from the saved APK's Keys class;
# these are not a user account token or a device identity.
APP_CLIENT_ID = "8d5227e0aaaa4797a763ac64e0c3b8"
CLOUD_APP_ID = "1355"
CLOUD_SECURE_KEY = "dd49a835-56e7-4a0f-95b5-efd51ea5397f"
GUEST_TOKEN_URL = "https://api.zhihu.com/api/account/prod/guests/token"
_MAX_RESPONSE_BYTES = 1024 * 1024
Transport = Callable[[str, bytes, dict[str, str], float], tuple[int, str | bytes]]


class SessionBootstrapError(RuntimeError):
    """A bounded bootstrap stage failed; diagnostics exclude session secrets."""

    def __init__(self, stage, reason, *, http_status=None, error_code=None,
                 business_status=None, message=None, metadata=None):
        self.stage = stage
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code
        self.business_status = business_status
        self.message = message
        self.metadata = dict(metadata or {})
        parts = ["匿名会话初始化失败", stage, reason]
        if http_status is not None:
            parts.append(f"HTTP {http_status}")
        if message:
            parts.append(message)
        super().__init__("；".join(parts))


def _set_header(headers, name, value):
    for key in list(headers):
        if key.lower() == name.lower():
            del headers[key]
    if value is not None:
        headers[name] = value


def _header(headers, name):
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return None


def _safe_header(value, *, allow_empty=False):
    return isinstance(value, str) and (allow_empty or bool(value)) and not any(char in value for char in "\r\n\x00")


def _refusal_reason(status, *codes):
    for value in codes:
        if isinstance(value, str) and len(value) <= 12 and value.isascii() and value.isdigit():
            value = int(value)
        if isinstance(value, int) and not isinstance(value, bool):
            reason = {401: "illegal_request", 403: "access_denied",
                      429: "rate_limited", 451: "access_denied",
                      50002: "interface_forbidden", 40362: "risk_control",
                      50004: "login_required"}.get(value)
            if reason:
                return reason
    return {401: "login_required", 403: "access_denied", 429: "rate_limited",
            451: "access_denied"}.get(status)


def _base_headers(explicit):
    result = reference_headers()
    result["Authorization"] = "oauth " + APP_CLIENT_ID
    if explicit is not None:
        if not isinstance(explicit, Mapping):
            raise TypeError("headers must be a string mapping")
        for name, value in explicit.items():
            if not isinstance(name, str) or not _safe_header(value, allow_empty=True) or \
                    any(char in name for char in "\r\n\x00:"):
                raise ValueError("headers contain an invalid name or value")
            _set_header(result, name, value)
    return normalize_header_values(result)


def _object(payload):
    if not isinstance(payload, dict):
        return {}
    data = payload.get("data")
    return data if isinstance(data, dict) else payload


@dataclass(repr=False)
class AnonymousSession:
    _udid: str = field(default="", repr=False)
    _access_token: str = field(default="", repr=False)
    _cookies: dict[str, str] = field(default_factory=dict, repr=False)
    token_type: str | None = None
    split_udid_guest_api: bool | None = None
    after_privacy_agreed: bool | None = None
    guest_require_msid: bool | None = None
    attempts: list[dict] = field(default_factory=list)

    @property
    def udid(self):
        return self._udid

    @property
    def access_token(self):
        return self._access_token

    @property
    def ok(self):
        return bool(self._udid and self._access_token)

    def __repr__(self):
        return f"AnonymousSession(ok={self.ok}, stages={len(self.attempts)})"

    def metadata(self):
        return {
            "ok": self.ok,
            "split_udid_guest_api": self.split_udid_guest_api,
            "after_privacy_agreed": self.after_privacy_agreed,
            "guest_require_msid": self.guest_require_msid,
            "attempts": [dict(attempt) for attempt in self.attempts],
        }

    def headers(self):
        """Return a fresh credential mapping deliberately, never via repr/logs.

        PassportConfigs uses literal Bearer, irrespective of token_type.
        Cookie's confirmed server fields are q_c0/z_c0; no d_c0 is synthesized.
        """
        result = {}
        if self._access_token:
            result["Authorization"] = "Bearer " + self._access_token
        if self._udid:
            result["x-udid"] = self._udid
        if self._cookies:
            result["Cookie"] = "; ".join(name + "=" + self._cookies[name]
                                           for name in ("q_c0", "z_c0") if name in self._cookies)
        return result

    def _fail(self, stage, reason, **kwargs):
        message = kwargs.get("message")
        if isinstance(message, str):
            for secret in (self._udid, self._access_token, *self._cookies.values()):
                if secret:
                    message = message.replace(secret, "[redacted]")
            kwargs["message"] = message[:500]
        raise SessionBootstrapError(stage, reason, metadata=self.metadata(), **kwargs)

    def _request(self, stage, url, prepared, transport, timeout):
        try:
            raw = transport(url, prepared.body, dict(prepared.headers), timeout)
        except Exception as exc:
            self.attempts.append({"stage": stage, "ok": False, "reason": "network_error"})
            self._fail(stage, "network_error", message=type(exc).__name__)
        if not isinstance(raw, tuple) or len(raw) != 2:
            self._fail(stage, "invalid_transport_response")
        status, body = raw
        if isinstance(status, bool) or not isinstance(status, int) or not isinstance(body, (str, bytes)):
            self._fail(stage, "invalid_transport_response")
        if isinstance(body, bytes):
            if len(body) > _MAX_RESPONSE_BYTES:
                self._fail(stage, "response_too_large", http_status=status)
            text = body.decode("utf-8", "replace")
        else:
            if len(body.encode("utf-8")) > _MAX_RESPONSE_BYTES:
                self._fail(stage, "response_too_large", http_status=status)
            text = body
        try:
            payload = json.loads(text)
        except (ValueError, TypeError):
            payload = None
        obj = payload if isinstance(payload, dict) else {}
        error = obj.get("error")
        error = error if isinstance(error, dict) else {}
        code = obj.get("code")
        if code is None:
            code = error.get("code")
        business = obj.get("status_code", obj.get("statusCode"))
        message = obj.get("message") or error.get("message")
        diagnostic = {"stage": stage, "http_status": status,
                      "error_code": code if isinstance(code, (int, str)) else None,
                      "business_status": business if isinstance(business, (int, str)) else None}
        refusal = _refusal_reason(status, code, error.get("code"), business)
        failed = (refusal is not None or status != 200 or payload is None or not isinstance(payload, dict)
                  or bool(error) or business not in (None, 0, 200, "0", "200"))
        diagnostic["ok"] = not failed
        self.attempts.append(diagnostic)
        if failed:
            reason = refusal or ("network_error" if status < 0 else
                      "redirect_not_allowed" if 300 <= status < 400 else
                      "http_error" if status != 200 else
                      "bad_json" if payload is None else "server_error")
            self._fail(stage, reason, http_status=status,
                       error_code=diagnostic["error_code"], business_status=diagnostic["business_status"],
                       message=message if isinstance(message, str) else None)
        return payload

    def _collect_udid(self, payload):
        obj = _object(payload)
        udid = obj.get("udid") or obj.get("device_id")
        if udid is not None:
            if not _safe_header(udid):
                self._fail("session_fields", "invalid_udid")
            self._udid = udid
        msid_flag = obj.get("guest_require_msid")
        if isinstance(msid_flag, bool):
            self.guest_require_msid = msid_flag

    def _collect_guest(self, payload, *, direct=False):
        obj = _object(payload)
        guest = obj if direct else obj.get("guest")
        if not isinstance(guest, dict):
            return
        access_token = guest.get("access_token")
        if not access_token:
            return
        if not _safe_header(access_token):
            self._fail("session_fields", "invalid_access_token")
        self._access_token = access_token
        token_type = guest.get("token_type")
        self.token_type = token_type if isinstance(token_type, str) else None
        cookies = guest.get("cookie")
        if isinstance(cookies, dict):
            for name in ("q_c0", "z_c0"):
                value = cookies.get(name)
                if value:
                    if not _safe_header(value) or ";" in value:
                        self._fail("session_fields", "invalid_cookie")
                    self._cookies[name] = value

    @classmethod
    def bootstrap(
        cls, transport: Transport, *, headers: Mapping[str, str] | None = None,
        device_info: Mapping[str, str | int | float | None] | None = None,
        timeout: float = 15, clock: Callable[[], float] | None = None,
    ):
        """Acquire a fresh anonymous session in memory through bounded stages.

        after_privacy_agreed is retained as server metadata; this function does
        not fabricate privacy consent or any MS-ID/UDID/device identifier. If
        the split flow explicitly requires MS-ID and none was supplied in
        headers, initialization stops with msid_required.
        """
        if not callable(transport):
            raise TypeError("transport must be callable")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or \
                not math.isfinite(timeout) or timeout <= 0 or timeout > 300:
            raise ValueError("timeout must be a finite number between 0 and 300 seconds")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable or None")
        session = cls()
        base = _base_headers(headers)
        # Keep default software metadata and known raw timezone coherent.
        # Explicit caller device_info remains authoritative and is not merged.
        bootstrap_info = device_info
        if bootstrap_info is None:
            bootstrap_info = minimal_device_info()
            bootstrap_info["tz_of"] = raw_timezone_offset_seconds()
            bootstrap_info["app_build"] = software_build_code(base)
            for field_name, header_name in (("app_version", "x-app-version"),
                                            ("bundle_id", "x-app-bundleid")):
                value = _header(base, header_name)
                if value is not None:
                    bootstrap_info[field_name] = value
        current_time = clock if clock is not None else time.time

        def cloud_request(stage):
            request_headers = dict(base)
            for name, value in session.headers().items():
                _set_header(request_headers, name, value)
            prepared = prepare_bootstrap_request(
                stage, bootstrap_info, app_id=CLOUD_APP_ID, secure_key=CLOUD_SECURE_KEY,
                timestamp=int(current_time()), udid=session._udid, headers=request_headers,
            )
            return session._request(stage, ENDPOINTS[stage], prepared, transport, float(timeout))

        try:
            checked = _object(cloud_request("new_flow_check"))
        except SessionBootstrapError as exc:
            # The APK falls back to the combined endpoint on a failed check
            # response. Explicit refusal and transport/size/protocol failures
            # stop initialization instead of trying another endpoint.
            if exc.reason not in ("http_error", "server_error", "bad_json"):
                raise
            checked = {}
        for name in ("split_udid_guest_api", "after_privacy_agreed", "guest_require_msid"):
            value = checked.get(name)
            if isinstance(value, bool):
                setattr(session, name, value)
        if session.split_udid_guest_api:
            initialized = cloud_request("udid")
        else:
            initialized = cloud_request("udid_guest")
        session._collect_udid(initialized)
        session._collect_guest(initialized)
        if not session._udid:
            session._fail("session_fields", "missing_udid")
        if not session._access_token:
            if session.guest_require_msid and not _header(base, "X-MS-ID"):
                session._fail("guest_token", "msid_required")
            request_headers = dict(base)
            _set_header(request_headers, "Content-Type", "application/x-www-form-urlencoded")
            _set_header(request_headers, "Content-Length", None)
            _set_header(request_headers, "x-udid", session._udid)
            prepared = prepare_request(GUEST_TOKEN_URL, b"source=com.zhihu.android",
                                       request_headers, encrypt=_encrypt)
            guest = session._request("guest_token", GUEST_TOKEN_URL, prepared, transport, float(timeout))
            session._collect_guest(guest, direct=True)
        if not session._access_token:
            session._fail("session_fields", "missing_access_token")
        return session


__all__ = ["AnonymousSession", "SessionBootstrapError"]
