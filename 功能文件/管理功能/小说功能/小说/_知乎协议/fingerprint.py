"""In-memory fingerprint bootstrap for the recovered public Android protocol.

The service's configuration chooses the /s or /d branch. Only public App
metadata, the current raw timezone offset, and the SDK's own UUIDv4 rule are
used; no Android hardware or privacy/consent values are invented or collected.
Opaque responses stay in memory and are deliberately absent from diagnostics.
The collector follows the Android-provider-unavailable branch: True uses the
SDK UUID, while False omits guid. Android hardware collection is not emulated.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from .app_protocol import normalize_header_values, sign_wire_request
from .app_profile import (APP_ID, APP_VERSION, APP_VERSION_CODE, API_VERSION, PLATFORM_ID,
                          software_build_code, raw_timezone_offset_seconds)
from .bangcle_crypto import encrypt as _encrypt
from .bangcle_decrypt import decrypt_fingerprint_config
from .fingerprint_protocol import prepare_registration


_CONFIG_URL = "https://api.zhihu.com/zst/events/p"
_REGISTER_URLS = {
    True: "https://api.zhihu.com/zst/events/s",
    False: "https://api.zhihu.com/zst/events/d",
}
_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_OPAQUE_CHARACTERS = 16384
_MAX_ATTEMPTS = 64
_UPDATE_ACTIONS = frozenset({"ZST_AROUSE"})
Transport = Callable[[str, bytes | None, dict[str, str], float], tuple[int, str | bytes]]


class FingerprintBootstrapError(RuntimeError):
    """A bounded stage failed; diagnostics contain no opaque session values."""

    def __init__(self, stage, reason, *, http_status=None, error_code=None,
                 business_status=None, metadata=None):
        self.stage = stage
        self.reason = reason
        self.http_status = http_status
        self.error_code = error_code
        self.business_status = business_status
        self.metadata = dict(metadata or {})
        parts = ["指纹会话初始化失败", stage, reason]
        if http_status is not None:
            parts.append(f"HTTP {http_status}")
        if error_code is not None:
            parts.append(f"code {error_code}")
        super().__init__("；".join(parts))


def _header(headers, name):
    result = None
    for key, value in headers.items():
        if key.lower() == name.lower():
            result = value
    return result


def _set_header(headers, name, value):
    for key in list(headers):
        if key.lower() == name.lower():
            del headers[key]
    if value is not None:
        headers[name] = value


def _safe_value(value, *, allow_empty=False):
    return (isinstance(value, str) and (allow_empty or bool(value))
            and not any(char in value for char in "\r\n\x00"))


def _opaque_header(value):
    return _safe_value(value) and len(value) <= _MAX_OPAQUE_CHARACTERS


def _base_headers(headers):
    if not isinstance(headers, Mapping):
        raise TypeError("headers must be an explicit string mapping")
    result = {"x-app-version": APP_VERSION, "x-api-version": API_VERSION}
    for name, value in headers.items():
        if (not isinstance(name, str) or not name
                or any(char in name for char in "\r\n\x00:") or not _safe_value(value, allow_empty=True)):
            raise ValueError("headers contain an invalid name or value")
        _set_header(result, name, value)
    result = normalize_header_values(result)
    if not _header(result, "Authorization") or not _header(result, "x-udid"):
        raise ValueError("fingerprint bootstrap requires anonymous Authorization and x-udid headers")
    # This bootstrap obtains fresh values rather than borrowing a previous
    # fingerprint session or carrying an unrelated endpoint's SDK signature.
    for name in ("X-ZST-81", "X-ZST-82", "X-APP-ID", "X-PLATFORM-ID",
                 "X-REQ-TS", "X-REQ-SIGNATURE", "Content-Type", "Content-Length"):
        _set_header(result, name, None)
    return result


def _metadata_app_build(headers):
    """Use an explicit numeric VersionCode, otherwise the known package build.

    x-app-build is a build type such as 'release', not the numeric SDK build.
    No mapping is inferred from an arbitrary x-app-version string.
    """
    return software_build_code(headers)


def _safe_code(value):
    if isinstance(value, int) and not isinstance(value, bool):
        return value if abs(value) < 10 ** 12 else None
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,12}", value):
        return value
    return None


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


def _response_object(raw):
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError, UnicodeError):
        return None
    return payload if isinstance(payload, dict) else None


@dataclass(repr=False)
class FingerprintSession:
    _tfraud_enabled: bool | None = field(default=None, repr=False)
    _ruid: str = field(default="", repr=False)
    _sdk_data: str = field(default="", repr=False)
    _anonymous_guid: str = field(default="", repr=False)
    _attempts: list[dict] = field(default_factory=list, repr=False)
    _update_lock: object = field(default_factory=threading.Lock, repr=False)
    _state_lock: object = field(default_factory=threading.RLock, repr=False)

    @property
    def tfraud_enabled(self):
        return self._tfraud_enabled

    @property
    def ok(self):
        return bool(self._ruid and (not self._tfraud_enabled or self._sdk_data))

    def __repr__(self):
        return f"FingerprintSession(ok={self.ok}, tfraud_enabled={self._tfraud_enabled}, stages={len(self._attempts)})"

    def metadata(self):
        with self._state_lock:
            return {"ok": self.ok, "tfraud_enabled": self._tfraud_enabled,
                    "attempts": [dict(attempt) for attempt in self._attempts]}

    def headers(self):
        """Deliberately expose a fresh header mapping only to the caller."""
        with self._state_lock:
            result = {}
            if self._ruid:
                result["X-ZST-82"] = self._ruid
            if self._tfraud_enabled and self._sdk_data:
                result["X-ZST-81"] = self._sdk_data
            return result

    def _record_attempt(self, diagnostic):
        with self._state_lock:
            self._attempts.append(diagnostic)
            del self._attempts[:-_MAX_ATTEMPTS]

    def _fail(self, stage, reason, *, http_status=None, error_code=None, business_status=None):
        if self._attempts and self._attempts[-1]["stage"] == stage:
            diagnostic = self._attempts[-1]
        else:
            diagnostic = {"stage": stage}
            self._record_attempt(diagnostic)
        diagnostic.update(ok=False, reason=reason)
        if http_status is None:
            http_status = diagnostic.get("http_status")
        else:
            diagnostic["http_status"] = http_status
        if error_code is not None:
            diagnostic["error_code"] = _safe_code(error_code)
        if business_status is not None:
            diagnostic["business_status"] = _safe_code(business_status)
        raise FingerprintBootstrapError(
            stage, reason, http_status=http_status,
            error_code=_safe_code(error_code), business_status=_safe_code(business_status),
            metadata=self.metadata(),
        ) from None

    def _request(self, stage, url, body, headers, transport, timeout):
        failed = False
        try:
            response = transport(url, body, dict(headers), timeout)
        except Exception:
            failed = True
        if failed:
            self._fail(stage, "network_error")
        if not isinstance(response, tuple) or len(response) != 2:
            self._fail(stage, "invalid_transport_response")
        status, raw = response
        if (isinstance(status, bool) or not isinstance(status, int)
                or not isinstance(raw, (str, bytes))):
            self._fail(stage, "invalid_transport_response")
        raw = raw.encode("utf-8") if isinstance(raw, str) else raw
        if len(raw) > _MAX_RESPONSE_BYTES:
            self._fail(stage, "response_too_large", http_status=status)
        payload = _response_object(raw)
        error = payload.get("error") if payload else None
        error = error if isinstance(error, dict) else {}
        code = payload.get("code") if payload else None
        if code is None:
            code = error.get("code")
        business = payload.get("status_code", payload.get("statusCode")) if payload else None
        diagnostic = {"stage": stage, "http_status": status, "ok": status == 200}
        self._record_attempt(diagnostic)
        refusal = _refusal_reason(status, code, error.get("code"), business)
        if refusal is not None or status != 200 or error or business not in (None, 0, 200, "0", "200"):
            reason = refusal or ("network_error" if status < 0 else
                      "redirect_not_allowed" if 300 <= status < 400 else
                      "http_error" if status != 200 else "server_error")
            self._fail(stage, reason, http_status=status,
                       error_code=code, business_status=business)
        return raw, payload

    def _decode(self, stage, raw, decoder):
        failed = False
        try:
            clear = decoder(raw)
        except Exception:
            failed = True
        if failed or not isinstance(clear, str) or len(clear) > _MAX_RESPONSE_BYTES:
            self._fail(stage, "invalid_encrypted_response")
        return clear

    @classmethod
    def bootstrap(cls, transport: Transport, *, headers: Mapping[str, str],
                  timeout: float = 15, decoder: Callable[[bytes], str] | None = None,
                  clock: Callable[[], float] | None = None):
        """Acquire fresh SDK headers in two bounded, explicit requests.

        ``transport(url, data, headers, timeout)`` must use GET when data is
        None and POST when data is bytes, and must not follow redirects. The
        ordinary App signature is calculated over the original SDK wire body;
        that body must not be encrypted again by the common request envelope.
        Config/decryption failures stop rather than silently changing True to
        False. Decoder/clock injection exists for deterministic offline tests.
        """
        if not callable(transport):
            raise TypeError("transport must be callable")
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or not math.isfinite(timeout) or not 0 < timeout <= 300):
            raise ValueError("timeout must be a finite number between 0 and 300 seconds")
        if decoder is not None and not callable(decoder):
            raise TypeError("decoder must be callable or None")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable or None")
        base = _base_headers(headers)
        decode = decoder if decoder is not None else decrypt_fingerprint_config
        current_time = clock if clock is not None else time.time
        session = cls()
        config = sign_wire_request(_CONFIG_URL, b"", base, encrypt=_encrypt)
        raw, _ = session._request("fingerprint_config", _CONFIG_URL, None, config.headers,
                                  transport, float(timeout))
        policy = session._decode("fingerprint_config", raw, decode).split("|", 1)[0]
        if policy not in ("True", "False"):
            session._fail("fingerprint_config", "invalid_policy")
        session._tfraud_enabled = policy == "True"
        # Minimal collector with no Android provider: App v() supplies its own
        # UUID only for True; w(False) omits guid when the provider is absent.
        # Never substitute a random UUID for an unavailable Android ID.
        if session._tfraud_enabled:
            session._anonymous_guid = uuid.uuid4().hex
        session._register("ZST_LAUNCH", transport, base=base, timeout=float(timeout),
                          decoder=decode, clock=current_time, stage="fingerprint_register")
        return session

    @staticmethod
    def validate_update_action(action):
        """Accept only the explicitly recovered lifecycle event.

        This validates an event selected by the caller; it does not emulate
        Android foreground, privacy or remote-configuration gates.
        """
        if not isinstance(action, str) or action not in _UPDATE_ACTIONS:
            raise ValueError("action must be the explicit recovered event ZST_AROUSE")
        return action

    def update(self, action, transport: Transport, *, headers: Mapping[str, str],
               timeout: float = 15, clock: Callable[[], float] | None = None):
        """Send one explicit event while retaining this session's identity.

        Reuse the policy, SDK UUID, previous ru and this object's server-sd
        cache. No timer, retry, new guest identity or automatic fallback runs.
        The low-level caller must keep Authorization/UDID in ``headers`` tied
        to the same guest identity; ZhihuClient supplies its own session.
        A refused/malformed response leaves current ru/sd unchanged. Another
        in-flight update fails immediately instead of queuing another event.
        """
        self.validate_update_action(action)
        if not callable(transport):
            raise TypeError("transport must be callable")
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or not math.isfinite(timeout) or not 0 < timeout <= 300):
            raise ValueError("timeout must be a finite number between 0 and 300 seconds")
        if clock is not None and not callable(clock):
            raise TypeError("clock must be callable or None")
        base = _base_headers(headers)
        if not self.ok or not isinstance(self._tfraud_enabled, bool):
            raise FingerprintBootstrapError("fingerprint_update", "not_initialized")
        if not self._update_lock.acquire(blocking=False):
            raise FingerprintBootstrapError("fingerprint_update", "update_in_progress")
        try:
            self._register(action, transport, base=base, timeout=float(timeout),
                           decoder=decrypt_fingerprint_config,
                           clock=clock if clock is not None else time.time,
                           stage="fingerprint_update")
            return self.metadata()
        finally:
            self._update_lock.release()

    def _register(self, action, transport, *, base, timeout, decoder, clock, stage):
        with self._state_lock:
            policy, guid = self._tfraud_enabled, self._anonymous_guid
            previous_ru, cached_sd = self._ruid, self._sdk_data
        metadata = {}
        if policy:
            metadata["guid"] = guid
        metadata.update({
            "app_id": APP_ID,
            "app_version": _header(base, "x-app-version"),
            "app_build": _metadata_app_build(base),
            "api_version": _header(base, "x-api-version"), "platform_id": PLATFORM_ID,
            "action": action, "timezone": str(raw_timezone_offset_seconds()), "icid": "0",
        })
        invalid_clock = False
        try:
            now = clock()
            invalid_clock = (isinstance(now, bool) or not isinstance(now, (int, float))
                             or not math.isfinite(now) or now < 0)
        except Exception:
            invalid_clock = True
        if invalid_clock:
            self._fail(stage, "invalid_clock")
        prepared = prepare_registration(
            json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
            app_id=APP_ID, platform_id=PLATFORM_ID, timestamp_ms=int(now * 1000),
            udid=_header(base, "x-udid"), st_ruid=previous_ru,
        )
        request_headers = dict(base)
        # q.m/q.x read xc.a.O(): the SDK cache written from successful server
        # sd. Arbitrary caller X-ZST-81 was removed by _base_headers above.
        if policy and cached_sd:
            _set_header(request_headers, "X-ZST-81", cached_sd)
        for name, value in prepared.headers.items():
            _set_header(request_headers, name, value)
        url = _REGISTER_URLS[policy]
        request = sign_wire_request(url, prepared.body, request_headers, encrypt=_encrypt)
        raw, payload = self._request(stage, url, request.body, request.headers,
                                     transport, timeout)
        if payload is None:
            self._fail(stage, "bad_json")
        st_ruid = payload.get("st_ruid")
        if (not isinstance(st_ruid, str) or not st_ruid
                or len(st_ruid) > _MAX_OPAQUE_CHARACTERS):
            self._fail(stage, "missing_or_invalid_st_ruid")
        if policy:
            # Android Base64 flags zero accepts whitespace; only validated
            # decoded ru/sd are committed to the in-memory manager/cache.
            parts = self._decode(stage, st_ruid.encode("utf-8"), decoder).split("|")
            if len(parts) != 2 or not all(_opaque_header(value) for value in parts):
                self._fail(stage, "invalid_tfraud_response")
            next_ru, next_sd = parts
        else:
            if not _opaque_header(st_ruid):
                self._fail(stage, "missing_or_invalid_st_ruid")
            next_ru, next_sd = st_ruid, ""
        with self._state_lock:
            self._ruid, self._sdk_data = next_ru, next_sd


__all__ = ["FingerprintSession", "FingerprintBootstrapError"]
