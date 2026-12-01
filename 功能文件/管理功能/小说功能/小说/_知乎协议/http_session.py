"""In-memory HTTP cookies and a persistent, bounded urllib transport.

The default bridge behavior replaces a supplied Cookie header only when the
jar has matching cookies. ``prefer_explicit=True`` instead preserves an
explicit caller Cookie. Cookie is applied at the HTTP bridge, which callers
must use only after checking that their signature excludes that header.

The jar follows standard-library domain/path/secure/expiry policy. This does
not claim identical cookie ordering or device identity to the Android App.
No cookie file, environment proxy, retry, or identity refresh is used.
"""
from __future__ import annotations

from collections.abc import Mapping
from email.message import Message
import http.cookiejar
import ipaddress
from http.cookies import CookieError, SimpleCookie
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


MAX_RESPONSE_BYTES = 1024 * 1024


class _ResponseTooLarge(ValueError):
    def __init__(self, message="response exceeds byte limit", *, http_status=None):
        super().__init__(message)
        self.http_status = http_status


# Preserve the existing diagnostic class name while exposing a public import.
ResponseTooLarge = _ResponseTooLarge


def _cookie_names(values):
    names = set()
    for value in values:
        parsed = SimpleCookie()
        try:
            parsed.load(value)
        except CookieError:
            continue
        names.update(parsed)
    return tuple(sorted(names))


def _response_headers(response):
    info = getattr(response, "info", None)
    headers = info() if callable(info) else None
    if headers is None:
        headers = getattr(response, "headers", None)
    if hasattr(headers, "get_all"):
        return headers
    normalized = Message()
    if isinstance(headers, Mapping):
        for name, value in headers.items():
            values = value if isinstance(value, (list, tuple)) else (value,)
            for item in values:
                normalized.add_header(name, str(item))
    return normalized


class _CookieResponse:
    def __init__(self, headers):
        self._headers = headers

    def info(self):
        return self._headers


def _normalize_source_ip(source_ip):
    """Validate a specific local IPv4 bind address without reading host state."""
    if source_ip is None:
        return None
    if not isinstance(source_ip, str):
        raise ValueError("source_ip must be an explicit IPv4 address")
    try:
        address = ipaddress.IPv4Address(source_ip)
    except ipaddress.AddressValueError:
        raise ValueError("source_ip must be an explicit IPv4 address") from None
    if (str(address) != source_ip or address.is_unspecified or address.is_multicast
            or address.is_reserved):
        raise ValueError("source_ip must be a specific unicast IPv4 address")
    return str(address)


class _SourceIPHandlerMixin:
    def __init__(self, source_address, *args, **kwargs):
        self._source_address = source_address
        super().__init__(*args, **kwargs)

    def do_open(self, http_class, request, **http_conn_args):
        # Keep the original host and all HTTPS context/hostname arguments.
        # The stdlib still owns DNS, TLS, SNI and HTTP error handling.
        def bound_connection(host, **connection_args):
            connection_args["source_address"] = self._source_address
            connection = http_class(host, **connection_args)
            extras = getattr(request, "_extra_header_fields", ())
            ordered = getattr(request, "_ordered_header_fields", None)
            if ordered is not None:
                # urllib retains control of HTTP framing and connection fields.
                framing = {"host", "content-length", "transfer-encoding",
                           "connection", "proxy-connection", "proxy-authorization"}
                fields = tuple((name, value) for name, value in ordered
                               if name.lower() not in framing)
                names = {name.lower() for name, value in fields}
                original_putheader = connection.putheader
                original_endheaders = connection.endheaders

                def putheader(name, *values):
                    if name.lower() not in names:
                        original_putheader(name, *values)

                def endheaders(*args, **kwargs):
                    for name, value in fields:
                        original_putheader(name, value)
                    return original_endheaders(*args, **kwargs)

                connection.putheader = putheader
                connection.endheaders = endheaders
            elif extras:
                original_putheader = connection.putheader

                def putheader(name, *values):
                    original_putheader(name, *values)
                    for extra_name, extra_value in extras:
                        if name.lower() == extra_name.lower():
                            original_putheader(extra_name, extra_value)

                connection.putheader = putheader
            return connection
        return super().do_open(bound_connection, request, **http_conn_args)


class _SourceIPHTTPHandler(_SourceIPHandlerMixin, urllib.request.HTTPHandler):
    pass


class _SourceIPHTTPSHandler(_SourceIPHandlerMixin, urllib.request.HTTPSHandler):
    pass


class _RepeatedHTTPSHandler(_SourceIPHTTPSHandler):
    def __init__(self):
        # Let the standard HTTPSConnection create its verified default context
        # only when a connection is needed. Merely preparing the extra-header
        # opener must not read TLS environment settings or create a context.
        self._source_address = None
        self._context = None
        urllib.request.AbstractHTTPHandler.__init__(self)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _SecureKeyCookieJar(http.cookiejar.CookieJar):
    """Keep plain/Secure variants distinct without changing Cookie.name.

    The App's stored-cookie key includes Secure. Domain, path, sending policy
    and cookie parsing otherwise remain the standard-library implementation.
    This private jar uses the existing Netscape policy, not RFC2965 storage.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._deleting_secure = None

    def set_cookie(self, cookie):
        with self._cookies_lock:
            cookies = self._cookies.setdefault(cookie.domain, {}).setdefault(cookie.path, {})
            cookies[(cookie.name, bool(cookie.secure))] = cookie

    def _cookie_from_cookie_tuple(self, tup, request):
        # The original parser calls self.clear() for Max-Age=0/past Expires.
        # Hold the jar's RLock so this per-cookie scope cannot reach another
        # thread's clear(), even when make_cookies() is called directly.
        with self._cookies_lock:
            previous = self._deleting_secure
            self._deleting_secure = bool(tup[2].get("secure", False))
            try:
                return super()._cookie_from_cookie_tuple(tup, request)
            finally:
                self._deleting_secure = previous

    def clear(self, domain=None, path=None, name=None):
        with self._cookies_lock:
            if name is None or domain is None or path is None:
                return super().clear(domain, path, name)
            if self._deleting_secure is not None:
                return super().clear(domain, path, (name, self._deleting_secure))
            cookies = self._cookies[domain][path]
            keys = [(name, secure) for secure in (False, True) if (name, secure) in cookies]
            if not keys:
                raise KeyError(name)
            for key in keys:
                super().clear(domain, path, key)

    def _clear_exact(self, cookie):
        super().clear(cookie.domain, cookie.path, (cookie.name, bool(cookie.secure)))

    def clear_session_cookies(self):
        with self._cookies_lock:
            for cookie in self:
                if cookie.discard:
                    self._clear_exact(cookie)

    def clear_expired_cookies(self):
        with self._cookies_lock:
            now = time.time()
            for cookie in self:
                if cookie.is_expired(now):
                    self._clear_exact(cookie)


class HttpSession:
    """Own one memory-only CookieJar and lazily reuse one HTTP opener."""

    def __init__(self, *, prefer_explicit: bool = False,
                 max_response_bytes: int = MAX_RESPONSE_BYTES, source_ip: str | None = None):
        if not isinstance(prefer_explicit, bool):
            raise TypeError("prefer_explicit must be bool")
        if (isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int)
                or not 1 <= max_response_bytes <= MAX_RESPONSE_BYTES):
            raise ValueError("response limit must be between 1 and 1048576 bytes")
        selected_source = _normalize_source_ip(source_ip)
        self._source_address = (selected_source, 0) if selected_source is not None else None
        self.prefer_explicit = prefer_explicit
        self._limit = max_response_bytes
        self._jar = _SecureKeyCookieJar(policy=http.cookiejar.DefaultCookiePolicy(
            strict_ns_domain=http.cookiejar.DefaultCookiePolicy.DomainStrictNonDomain,
            strict_ns_set_path=True))
        self._opener = None
        self._repeated_opener = None
        self._lock = threading.RLock()
        self._request_count = 0
        self._last_http_status = None
        self._last_request_cookie_names = ()
        self._last_response_cookie_names = ()

    def __repr__(self):
        return f"HttpSession(prefer_explicit={self.prefer_explicit})"

    def metadata(self):
        """Return names/counts/status only, without any cookie values."""
        with self._lock:
            return {"request_count": self._request_count,
                    "last_http_status": self._last_http_status,
                    "last_request_cookie_names": list(self._last_request_cookie_names),
                    "last_response_cookie_names": list(self._last_response_cookie_names),
                    "stored_cookie_count": len(self._jar),
                    "stored_cookie_names": sorted({cookie.name for cookie in self._jar})}

    def _get_opener(self):
        if self._opener is None:
            # No HTTPCookieProcessor: cookie use is explicit, so a public
            # metadata request can neither read nor write this session's jar.
            handlers = [urllib.request.ProxyHandler({}), _NoRedirect()]
            if self._source_address is not None:
                handlers.extend((_SourceIPHTTPHandler(self._source_address),
                                 _SourceIPHTTPSHandler(self._source_address)))
            self._opener = urllib.request.build_opener(*handlers)
        return self._opener

    def _bridge_headers(self, url, headers):
        """Return headers and whether the jar selected the outgoing Cookie."""
        copied = dict(headers)
        explicit = any(name.lower() == "cookie" for name in copied)
        if self.prefer_explicit and explicit:
            return copied, False
        probe = urllib.request.Request(url, headers={
            name: value for name, value in copied.items() if name.lower() != "cookie"})
        self._jar.add_cookie_header(probe)
        cookie = probe.get_header("Cookie")
        if cookie:
            copied = {name: value for name, value in copied.items() if name.lower() != "cookie"}
            copied["Cookie"] = cookie
        return copied, bool(cookie)

    def _get_repeated_opener(self):
        if self._source_address is not None:
            return self._get_opener()
        if self._repeated_opener is None:
            self._repeated_opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}), _NoRedirect(),
                _SourceIPHTTPHandler(None), _RepeatedHTTPSHandler())
        return self._repeated_opener

    def _read_limited(self, response, headers):
        value = headers.get("Content-Length")
        try:
            declared = int(value) if value is not None else None
        except (TypeError, ValueError):
            declared = None
        if declared is not None and declared > self._limit:
            raise _ResponseTooLarge("response exceeds byte limit")
        body = response.read(self._limit + 1)
        if len(body) > self._limit:
            raise _ResponseTooLarge("response exceeds byte limit")
        return body

    def _send(self, url, data, headers, timeout, *, use_cookies, method=None,
              account_cookies=None):
        if method is None:
            method = "GET" if data is None else "POST"
        elif not isinstance(method, str):
            raise TypeError("method must be a string")
        elif method not in ("GET", "POST", "PUT"):
            raise ValueError("method must be GET, POST or PUT")
        if data is not None and not isinstance(data, bytes):
            raise TypeError("request body must be bytes or None")
        if not isinstance(headers, Mapping):
            raise TypeError("headers must be a string mapping")
        extra_fields = getattr(headers, "extra_header_fields", ())
        from .app_protocol import _ordered_header_items, SignedHeaderMap
        ordered = _ordered_header_items(headers)
        header_view = SignedHeaderMap(ordered) if ordered is not None else headers
        with self._lock:
            if use_cookies:
                outgoing, jar_cookie_selected = self._bridge_headers(url, header_view)
                if account_cookies is not None:
                    parsed = urllib.parse.urlsplit(url)
                    if (parsed.scheme != "https" or parsed.hostname != "api.zhihu.com"
                            or parsed.port not in (None, 443)):
                        raise ValueError("account cookies require the API origin")
                    if not isinstance(account_cookies, Mapping) or any(
                            name not in ("q_c0", "z_c0")
                            or not isinstance(value, str) or not value
                            or any(ord(char) < 33 or ord(char) > 126 or char in ";,"
                                   for char in value)
                            for name, value in account_cookies.items()):
                        raise ValueError("invalid account cookies")
                    # Bind this request's cookies to its captured account token.
                    # A rejected response or concurrent login may have changed
                    # the jar after the request's headers were prepared.
                    cookie = next((value for name, value in outgoing.items()
                                   if name.lower() == "cookie"), "")
                    parts = [part.strip() for part in cookie.split(";")
                             if part.strip() and part.partition("=")[0].strip()
                             not in ("q_c0", "z_c0")]
                    parts.extend(name + "=" + account_cookies[name]
                                 for name in ("q_c0", "z_c0") if name in account_cookies)
                    outgoing = {name: value for name, value in outgoing.items()
                                if name.lower() != "cookie"}
                    if parts:
                        outgoing["Cookie"] = "; ".join(parts)
                    jar_cookie_selected = True
            else:
                outgoing = {name: value for name, value in header_view.items() if name.lower() != "cookie"}
                jar_cookie_selected = False
            request_data = data
            if (method == "PUT" and data == b"" and
                    not any(name.lower() == "content-type" for name in outgoing)):
                # Both representations send zero bytes and Content-Length: 0.
                # None prevents urllib adding a form media type to the original
                # Retrofit empty PUT, whose RequestBody has no media type.
                request_data = None
            request = urllib.request.Request(url, data=request_data, headers=outgoing,
                                             method=method)
            wire_fields = ordered
            if wire_fields is not None:
                new_cookie = next((value for name, value in outgoing.items()
                                   if name.lower() == "cookie"), None)
                if not use_cookies or jar_cookie_selected:
                    wire_fields = tuple((name, value) for name, value in wire_fields
                                        if name.lower() != "cookie")
                    if use_cookies and new_cookie is not None:
                        wire_fields += (("Cookie", new_cookie),)
            request._extra_header_fields = extra_fields
            request._ordered_header_fields = wire_fields
            self._request_count += 1
            self._last_http_status = None
            cookie_values = ((value for name, value in wire_fields if name.lower() == "cookie")
                             if wire_fields is not None else (request.get_header("Cookie", ""),))
            self._last_request_cookie_names = _cookie_names(cookie_values)
            self._last_response_cookie_names = ()
            try:
                opener = (self._get_repeated_opener() if extra_fields or wire_fields is not None
                          else self._get_opener())
                response = opener.open(request, timeout=timeout)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                response_headers = _response_headers(response)
                self._last_http_status = status
                self._last_response_cookie_names = _cookie_names(
                    response_headers.get_all("Set-Cookie", []))
                if use_cookies:
                    self._jar.extract_cookies(_CookieResponse(response_headers), request)
                try:
                    body = self._read_limited(response, response_headers)
                except _ResponseTooLarge as error:
                    error.http_status = status
                    raise
                return status, body

    def send(self, url, data, headers, timeout):
        """Four-argument transport; apply and update this session's cookies."""
        return self._send(url, data, headers, timeout, use_cookies=True)

    __call__ = send

    def send_account(self, url, data, headers, timeout, *, account_cookies):
        """Send using q_c0/z_c0 captured together with this request's Bearer."""
        return self._send(url, data, headers, timeout, use_cookies=True,
                          account_cookies=account_cookies)

    def request(self, method, url, data, headers, timeout, *, account_cookies=None):
        """Send an explicit GET, POST or PUT through this same memory session."""
        if not isinstance(method, str):
            raise TypeError("method must be a string")
        return self._send(url, data, headers, timeout, use_cookies=True, method=method,
                          account_cookies=account_cookies)

    def replace_account_cookies(self, values):
        """Replace server token q_c0/z_c0 without retaining a previous account.

        JSON Token.cookie has no domain/path attributes. This client uses secure
        api.zhihu.com cookies at / as an explicit local transport policy; it
        does not infer Android's original CookieJar attributes from that JSON.
        Other cookies and ordinary Set-Cookie processing remain in this jar.
        """
        if not isinstance(values, Mapping):
            raise TypeError("account cookies must be a mapping")
        copied = dict(values)
        if any(name not in ("q_c0", "z_c0") for name in copied):
            raise ValueError("unsupported account cookie name")
        if any(not isinstance(value, str) or not value or
               any(ord(char) < 33 or ord(char) > 126 or char in ";," for char in value)
               for value in copied.values()):
            raise ValueError("invalid account cookie value")
        host = "api.zhihu.com"
        with self._lock:
            for cookie in list(self._jar):
                domain = cookie.domain.lstrip(".")
                if cookie.name in ("q_c0", "z_c0") and (
                        host == domain or host.endswith("." + domain)):
                    self._jar.clear(cookie.domain, cookie.path, cookie.name)
            for name, value in copied.items():
                self._jar.set_cookie(http.cookiejar.Cookie(
                    version=0, name=name, value=value,
                    port=None, port_specified=False, domain=host,
                    domain_specified=False, domain_initial_dot=False,
                    path="/", path_specified=True, secure=True, expires=None,
                    discard=True, comment=None, comment_url=None,
                    rest={}, rfc2109=False))

    def send_without_cookies(self, url, data, headers, timeout):
        """Send public metadata without any Cookie header or jar access."""
        return self._send(url, data, headers, timeout, use_cookies=False)


__all__ = ["HttpSession", "ResponseTooLarge"]
