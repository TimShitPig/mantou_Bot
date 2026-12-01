"""App restore-request envelope and signature, with an injected byte encryptor.

Recovered from Zhihu Android 11.13.0 EncryptInterceptor / SignInterceptor. This
module contains only the wire protocol. It does not implement or claim to
replace the native CryptoUtils byte encryption; callers must supply that part.

For share_restore, EncryptInterceptor wraps the JSON in raw Base64 ciphertext
and sets X-Zse-93. SignInterceptor skips signing when that version header and
an encrypted body are present and X-Zse-96 is absent.
Header value normalization is also checked against the exact 11.17 OkHttp DEX.
"""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit


DEFAULT_ENCRYPT_VERSION = "101_1_1.0"
SIGNATURE_PREFIX = "1.0_"
MAX_SIGNED_BODY_BYTES = 4096
_DECLARED_BODY_LENGTH_UNSET = object()
Encryptor = Callable[[bytes], bytes]


@dataclass(frozen=True)
class PreparedRequest:
    body: bytes
    headers: dict[str, str]


def _normalized_header_value(value):
    return value.strip(" \t") if isinstance(value, str) else value


def normalize_header_values(headers: Mapping[str, str]) -> dict[str, str]:
    """Copy values as OkHttp stores valid headers, preserving names and order.

    OkHttp's String.trim() can remove only SP/HTAB from a valid header value;
    its value validator rejects the other ASCII control characters. Validation
    remains the caller's responsibility. Non-ASCII whitespace is preserved.
    """
    return {name: _normalized_header_value(value) for name, value in headers.items()}


def _header(headers: Mapping[str, str], name: str) -> str | None:
    # OkHttp Headers.get() returns the last matching occurrence. A mapping
    # cannot represent identical duplicate keys, but may contain case variants.
    result = None
    for key, value in headers.items():
        if key.lower() == name.lower():
            result = value
    return _normalized_header_value(result)


def _encrypt(encrypt: Encryptor, data: bytes) -> bytes:
    result = encrypt(data)
    if not isinstance(result, bytes):
        raise TypeError("encrypt(data) must return bytes")
    return result


def build_signature_input(
    url: str,
    body: bytes,
    headers: Mapping[str, str],
    *,
    version: str = DEFAULT_ENCRYPT_VERSION,
    declared_body_length=_DECLARED_BODY_LENGTH_UNSET,
) -> bytes:
    """Build SignInterceptor's UTF-8 MD5 input from an already encoded body.

    ``url`` must already use the intended HTTP percent encoding, as the App uses
    OkHttp's encodedPath()/encodedQuery(), not a decoded or re-encoded query.
    Header absence and an explicitly empty header are different: only null is
    skipped by the recovered Java code. Cookie, method, host and UA are not
    included in this signature input.

    An omitted declared_body_length uses len(body), preserving the bytes API.
    An explicit value models RequestBody.contentLength(): a signed Java long,
    including -1 for unknown length. None is not a Java primitive long.
    """
    if not isinstance(body, bytes):
        raise TypeError("body must be bytes")
    declared_length = len(body) if declared_body_length is _DECLARED_BODY_LENGTH_UNSET else declared_body_length
    if type(declared_length) is not int:
        raise TypeError("declared_body_length must be a signed 64-bit int")
    if not -(2**63) <= declared_length < 2**63:
        raise ValueError("declared_body_length must be a signed 64-bit int")
    if not isinstance(version, str) or not version:
        raise ValueError("version must be a nonempty string")
    parsed = urlsplit(url)
    target = parsed.path or "/"
    # OkHttp distinguishes a missing query from an explicitly empty '?' query.
    if "?" in url.split("#", 1)[0]:
        target += "?" + parsed.query
    parts = [version, target]
    for name in ("x-app-version", "Authorization", "x-udid"):
        value = _header(headers, name)
        if value is not None:
            if not isinstance(value, str):
                raise TypeError(f"{name} must be a string")
            parts.append(value)
    if declared_length != 0 and declared_length <= MAX_SIGNED_BODY_BYTES and 0 < len(body) <= MAX_SIGNED_BODY_BYTES:
        # Android String(byte[]) uses UTF-8 on the platform. For restore requests
        # this is always ASCII because EncryptInterceptor has already base64'd it.
        parts.append(body.decode("utf-8", errors="replace"))
    return "+".join(parts).encode("utf-8")


def should_sign_request(
    url: str,
    body: bytes | None,
    headers: Mapping[str, str],
    *,
    version: str = DEFAULT_ENCRYPT_VERSION,
) -> bool:
    """Reproduce SignInterceptor's default eligibility, including its outer skip.

    A present empty body differs from a null body. Existing signatures with the
    current version are signed again; both headers with another version pass
    through. This decision does not mutate headers or invoke encryption.
    Robust runtime patches and OkHttp URL canonicalization are outside scope.
    """
    if body is not None and not isinstance(body, bytes):
        raise TypeError("body must be bytes or None")
    if not isinstance(version, str) or not version:
        raise ValueError("version must be a nonempty string")
    if "/lab/api/config" in (urlsplit(url).path or "/"):
        return False
    x93 = _header(headers, "x-zse-93")
    x96 = _header(headers, "x-zse-96")
    # OkHttp trims valid values before this lookup. TextUtils.isEmpty itself
    # checks null/length, not whitespace.
    if x93 and not x96 and body is not None:
        return False
    if x93 and x96:
        return x93 == version
    return True


def prepare_request(
    url: str,
    body: bytes,
    headers: Mapping[str, str],
    *,
    encrypt: Encryptor,
    version: str = DEFAULT_ENCRYPT_VERSION,
) -> PreparedRequest:
    """Encrypt and explicitly sign a body for callers that use both steps."""
    prepared = encrypt_wire_request(body, headers, encrypt=encrypt, version=version)
    return sign_wire_request(url, prepared.body, prepared.headers, encrypt=encrypt, version=version)


def encrypt_wire_request(
    body: bytes,
    headers: Mapping[str, str],
    *,
    encrypt: Encryptor,
    version: str = DEFAULT_ENCRYPT_VERSION,
) -> PreparedRequest:
    """Wrap an encrypted POST body and attach its version header for share_restore."""
    if not isinstance(body, bytes):
        raise TypeError("body must be bytes")
    if not isinstance(version, str) or not version:
        raise ValueError("version must be a nonempty string")
    wire_body = base64.b64encode(_encrypt(encrypt, body))
    copied = {key: value for key, value in headers.items()
              if key.lower() not in ("x-zse-93", "x-zse-96")}
    copied["X-Zse-93"] = version
    return PreparedRequest(body=wire_body, headers=normalize_header_values(copied))


def sign_wire_request(
    url: str,
    body: bytes,
    headers: Mapping[str, str],
    *,
    encrypt: Encryptor,
    version: str = DEFAULT_ENCRYPT_VERSION,
    declared_body_length=_DECLARED_BODY_LENGTH_UNSET,
) -> PreparedRequest:
    """Sign an already prepared body, including GET/SDK paths not encrypted here."""
    if not isinstance(body, bytes):
        raise TypeError("body must be bytes")
    copied = {
        key: value for key, value in headers.items()
        if key.lower() not in ("x-zse-93", "x-zse-96")
    }
    digest = hashlib.md5(
        build_signature_input(url, body, copied, version=version,
                              declared_body_length=declared_body_length)
    ).hexdigest().encode("ascii")
    signature = SIGNATURE_PREFIX + base64.b64encode(
        _encrypt(encrypt, digest)
    ).decode("ascii")
    copied["X-Zse-93"] = version
    copied["X-Zse-96"] = signature
    return PreparedRequest(body=body, headers=normalize_header_values(copied))


def _ordered_header_items(headers):
    ordered = getattr(headers, "wire_header_items", None)
    if ordered is None:
        return None
    ordered = tuple(ordered)
    last_values = {name.lower(): value for name, value in ordered}
    from .api_headers import ApiHeaderMap
    if isinstance(headers, ApiHeaderMap):
        # Its split legacy view cannot express inter-name positions, but must
        # contain the same per-name occurrences as the complete sequence.
        occurrences, legacy_occurrences = {}, {}
        for name, value in ordered:
            occurrences.setdefault(name.lower(), []).append(value)
        for name, value in tuple(headers.items()) + headers.extra_header_fields:
            legacy_occurrences.setdefault(name.lower(), []).append(value)
        consistent = occurrences == legacy_occurrences
    else:
        consistent = last_values == {name.lower(): value for name, value in headers.items()}
    if not consistent:
        raise ValueError("ordered header fields differ from their mapping")
    return ordered


class SignedHeaderMap(dict):
    """Last-value mapping plus all ordered application-header occurrences.

    Consumers that need the HTTP fields use wire_header_items. A plain dict
    conversion intentionally exposes only the last case-insensitive value.
    """
    def __init__(self, fields):
        super().__init__()
        fields = tuple(fields)
        seen, extras = set(), []
        for name, value in fields:
            lowered = name.lower()
            if lowered in seen:
                extras.append((name, value))
            seen.add(lowered)
            for existing in tuple(self):
                if existing.lower() == lowered:
                    del self[existing]
            self[name] = value
        self.wire_header_items = fields
        self.extra_header_fields = tuple(extras)


@dataclass(frozen=True)
class InterceptedRequest:
    """An offline interceptor result retaining every ordered header occurrence.

    header_items is a sequence, because an ordinary dict loses repeated fields.
    This carrier is independent of the production HTTP transport.
    """

    body: bytes | None
    header_items: tuple[tuple[str, str], ...]
    signed: bool

    @property
    def headers(self):
        return SignedHeaderMap(self.header_items)


class _HeaderOccurrences:
    def __init__(self, fields):
        self.fields = fields

    def items(self):
        return self.fields


def intercept_wire_request(
    url: str,
    body: bytes | None,
    headers,
    *,
    encrypt: Encryptor,
    version: str = DEFAULT_ENCRYPT_VERSION,
    declared_body_length=_DECLARED_BODY_LENGTH_UNSET,
) -> InterceptedRequest:
    """Apply SignInterceptor's default decision and append, preserving duplicates.

    headers accepts a mapping or ordered (name, value) pairs. Pass every wire
    occurrence explicitly as pairs when the source contains repeated fields.
    Inputs must already be valid OkHttp headers and an encoded HTTP URL. Only
    SP/HTAB storage trimming is performed here; URL/header validation, streaming
    RequestBody behavior and Robust patches belong to the caller/runtime.

    As in k(), X-Zse-96 precedes the newly appended X-Zse-93. Existing headers
    remain in order, and signature inputs use their last case-insensitive values.
    A skipped request never calls encrypt. None and b"" remain distinct bodies.
    Existing explicit sign_wire_request/prepare_request APIs retain their meaning.
    declared_body_length is read only for a present body on the signing path;
    skipped requests and a Java null body do not query or validate that value.
    """
    if isinstance(headers, Mapping):
        fields = _ordered_header_items(headers)
        if fields is None:
            fields = tuple(headers.items()) + tuple(getattr(headers, "extra_header_fields", ()))
    else:
        fields = headers
    normalized = []
    for name, value in fields:
        if not isinstance(name, str) or not isinstance(value, str):
            raise TypeError("header names and values must be strings")
        normalized.append((name, _normalized_header_value(value)))
    items = tuple(normalized)
    occurrences = _HeaderOccurrences(items)
    if not should_sign_request(url, body, occurrences, version=version):
        return InterceptedRequest(body, items, False)
    digest = hashlib.md5(
        build_signature_input(url, b"" if body is None else body,
                              occurrences, version=version,
                              declared_body_length=(_DECLARED_BODY_LENGTH_UNSET if body is None
                                                    else declared_body_length))
    ).hexdigest().encode("ascii")
    signature = SIGNATURE_PREFIX + base64.b64encode(
        _encrypt(encrypt, digest)
    ).decode("ascii")
    # OkHttp Request.Builder.addHeader preserves old occurrences of both names.
    return InterceptedRequest(
        body, items + (("X-Zse-96", signature),
                       ("X-Zse-93", _normalized_header_value(version))), True
    )
