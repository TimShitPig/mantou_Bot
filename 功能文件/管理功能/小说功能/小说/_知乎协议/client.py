"""只传分享链接即可发起匿名请求的纯 Python 客户端，仅依赖标准库与本包源码。

运行时不读取 Cookie 文件、数据库或环境变量，不使用模拟器/ADB/APK/设备日志。
默认传输禁用环境代理和 HTTP 重定向，最多读取 1 MiB 响应。默认自动申请并在内存
复用匿名会话与 SDK 注册结果，无需用户账号。Cookie/headers 或 transport 为可选的
显式注入；不自动寻找已有用户会话，不提供设备兜底。

换票成功时从本次服务端返回的路由读取书籍 ID。服务端拒绝时保留状态、错误码和消息。
"""

from __future__ import annotations

import http.client
import json
import math
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Callable, Mapping
from urllib.parse import urlencode, urlsplit

from .app_protocol import PreparedRequest, encrypt_wire_request, normalize_header_values
from .app_profile import reference_headers
from .content import (PUBLIC_REFERENCE_WINDOW_WIDTH, ReaderQueryContext, StoryContent, StoryContentError,
                      read_public_content, resolve_reader_window_width)
from .offline import decode as decode_offline
from .parser import parse
from .session import AnonymousSession, SessionBootstrapError
from .fingerprint import FingerprintSession, FingerprintBootstrapError
from .share_exchange import RESTORE_OK_STATUS, build_restore_request
from .http_session import HttpSession, ResponseTooLarge as _ResponseTooLarge, _NoRedirect


MAX_RESPONSE_BYTES = 1024 * 1024
_RESTORE_REFUSALS = {
    401: "illegal_request", 403: "access_denied", 429: "rate_limited",
    451: "access_denied", 50002: "interface_forbidden", 40362: "risk_control",
    40353: "access_denied", 50004: "login_required",
}
Transport = Callable[[str, bytes | None, dict[str, str], float], tuple[int, str | bytes]]


def _reject_nonfinite_json(value):
    raise ValueError("non-finite JSON number")


class _AccountHeaderMap(dict):
    def __init__(self, values, cookies):
        super().__init__(values)
        self.account_cookies = dict(cookies)


@dataclass
class BookIdResult:
    url: str
    ok: bool = False
    book_id: str | None = None
    section_id: str | None = None
    chapter_id: str | None = None
    source: str | None = None
    reason: str | None = None
    detail: str | None = None
    http_status: int | None = None
    business_status: int | str | None = None
    error_code: int | str | None = None
    message: str | None = None
    router: str | None = None
    ticket_type: str | None = None
    notes: list[str] = field(default_factory=list)
    resource_type: str | None = None
    resource_id: str | None = None
    answer_id: str | None = None
    request_attempts: int = 0

    @property
    def bookid(self) -> str | None:
        return self.book_id

    def to_dict(self) -> dict:
        result = asdict(self)
        result["bookid"] = self.book_id
        return result


class BookIdResolutionError(RuntimeError):
    """get_bookid 未取得本次书籍 ID；result 保留结构化失败信息。"""

    def __init__(self, result: BookIdResult):
        self.result = result
        self.reason = result.reason
        self.http_status = result.http_status
        self.business_status = result.business_status
        self.error_code = result.error_code
        self.message = result.message
        parts = ["未获取到 bookid", result.reason or "unknown_error"]
        if result.http_status is not None:
            parts.append(f"HTTP {result.http_status}")
        if result.message:
            parts.append(result.message)
        super().__init__("；".join(parts))


def _read_limited(response) -> bytes:
    length = response.headers.get("Content-Length") if response.headers else None
    try:
        declared_length = int(length) if length is not None else None
    except (TypeError, ValueError):
        declared_length = None
    if declared_length is not None and declared_length > MAX_RESPONSE_BYTES:
        raise _ResponseTooLarge("响应超出大小限制")
    body = response.read(MAX_RESPONSE_BYTES + 1)
    if len(body) > MAX_RESPONSE_BYTES:
        raise _ResponseTooLarge("响应超出大小限制")
    return body


def _urllib_transport(
    url: str, data: bytes | None, headers: dict[str, str], timeout: float,
) -> tuple[int, bytes]:
    # 显式空代理表阻止 urllib 自动读取 http_proxy/https_proxy 等环境配置。
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    request = urllib.request.Request(url, data=data, headers=headers,
                                     method="GET" if data is None else "POST")
    try:
        response = opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        status = response.getcode()
        try:
            body = _read_limited(response)
        except _ResponseTooLarge as exc:
            exc.http_status = status
            raise
        return status, body


def _merge_headers(cookie: str | None, headers: Mapping[str, str] | None) -> dict[str, str]:
    result = reference_headers()
    result["Content-Type"] = "application/json; charset=UTF-8"
    if cookie is not None:
        if not isinstance(cookie, str):
            raise TypeError("cookie 必须是字符串或 None")
        if any(char in cookie for char in "\r\n\x00"):
            raise ValueError("cookie 不能包含换行或空字符")
        if cookie:
            result["Cookie"] = cookie
    if headers is not None:
        if not isinstance(headers, Mapping):
            raise TypeError("headers 必须是字符串映射或 None")
        for name, value in headers.items():
            if not isinstance(name, str) or not isinstance(value, str):
                raise TypeError("请求头名称和值必须为字符串")
            if not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
                raise ValueError("请求头名称不合法")
            if any(char in value for char in "\r\n\x00"):
                raise ValueError("请求头值不能包含换行或空字符")
            # 显式 headers 覆盖 cookie 参数及默认头，不产生大小写重复项。
            for existing in list(result):
                if existing.lower() == name.lower():
                    del result[existing]
            result[name] = value
    return normalize_header_values(result)


def _prepare_request(url: str, data: bytes, headers: dict[str, str]) -> PreparedRequest:
    # SignInterceptor skips encrypted bodies that already carry X-Zse-93.
    from .bangcle_crypto import encrypt
    return encrypt_wire_request(data, headers, encrypt=encrypt)


def _status_number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and 1 <= len(value) <= 12 and value.isascii() and value.isdigit():
        return int(value)
    return None


def _retryable_restore_exception(exc: Exception) -> bool:
    """Retry only a typed transient transport failure, never an error string."""
    if isinstance(exc, urllib.error.URLError):
        exc = exc.reason
    return isinstance(exc, (TimeoutError, ConnectionError,
                            http.client.RemoteDisconnected, http.client.IncompleteRead))


def _retryable_restore_response(status: int, body: str | bytes) -> bool:
    """Gateway failures can recover; structured service errors take priority."""
    if status not in (502, 503, 504):
        return False
    try:
        payload = json.loads(body)
    except (TypeError, ValueError, UnicodeError):
        return True
    if not isinstance(payload, dict):
        return True
    # A business error is authoritative even when the gateway status is 503.
    # Inspect both spellings and both code locations, including a null top code.
    error = payload.get("error")
    if error is not None and not isinstance(error, dict):
        return False
    if error:
        return False
    code = payload.get("code")
    if code is not None and _status_number(code) not in (0, 200):
        return False
    for business in (payload.get("status_code"), payload.get("statusCode")):
        if business is not None and _status_number(business) != RESTORE_OK_STATUS:
            return False
    return True


def _first_restore_refusal(values):
    for value in values:
        if isinstance(value, str) and len(value) > 12:
            continue
        reason = _RESTORE_REFUSALS.get(_status_number(value))
        if reason:
            return value, reason
    return None, None


def _decode_response(result: BookIdResult, status: int, body: str | bytes) -> BookIdResult:
    result.http_status = status
    if status < 0:
        result.reason = "network_error"
        result.detail = "传输层未收到有效 HTTP 响应"
        return result
    if 300 <= status < 400:
        result.reason = "redirect_not_allowed"
        result.detail = "已拒绝 HTTP 跳转，显式认证信息不会转发到其它地址"
        return result
    text = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        result.reason = "bad_json" if status == 200 else "http_error"
        result.detail = "服务端响应不是合法 JSON"
        return result
    if not isinstance(payload, dict):
        result.reason = "invalid_response" if status == 200 else "http_error"
        result.detail = "服务端 JSON 顶层必须为对象"
        return result

    business_values = tuple(value for value in (payload.get("status_code"), payload.get("statusCode"))
                            if value is not None)
    business = next(iter(business_values), None)
    business_refusal, business_reason = _first_restore_refusal(business_values)
    if business_reason:
        business = business_refusal
    else:
        business = next((value for value in business_values
                         if _status_number(value) != RESTORE_OK_STATUS), business)
    result.business_status = business if _status_number(business) is not None else None
    raw_error = payload.get("error")
    error = raw_error if isinstance(raw_error, dict) else {}
    code_values = tuple(value for value in (payload.get("code"), error.get("code")) if value is not None)
    code = next(iter(code_values), None)
    code_refusal, code_reason = _first_restore_refusal(code_values)
    if code_reason:
        code = code_refusal
    else:
        code = next((value for value in code_values if _status_number(value) not in (0, 200)), code)
    result.error_code = code if _status_number(code) is not None else None
    message = payload.get("message") or error.get("message")
    result.message = message if isinstance(message, str) else None

    malformed_status = (any(_status_number(value) is None for value in (*business_values, *code_values))
                        or (raw_error is not None and not isinstance(raw_error, dict)))
    business_failure = (any(_status_number(value) != RESTORE_OK_STATUS for value in business_values)
                        or any(_status_number(value) not in (0, 200) for value in code_values)
                        or bool(error))

    if code_reason or business_reason:
        result.reason = code_reason or business_reason
    elif status == 401:
        result.reason = "login_required"
    elif status in (403, 429, 451):
        result.reason = _RESTORE_REFUSALS[status]
    elif malformed_status:
        result.reason = "invalid_response"
        result.detail = "服务端状态或错误字段格式不合法"
    elif business_failure:
        result.reason = "business_error"
    elif status != 200:
        result.reason = "http_error"
    elif not business_values:
        result.reason = "invalid_response"
        result.detail = "服务端未提供有效的业务状态码"
    if result.reason:
        result.detail = result.detail or result.message or "服务端未确认换票成功"
        return result

    data = payload.get("data")
    router = data.get("router") if isinstance(data, dict) else None
    if not isinstance(router, str) or not router:
        result.reason = "no_router"
        result.detail = "换票响应没有 data.router"
        return result
    result.router = router
    matches = parse(router).matches
    if (len(matches) != 1 or not matches[0].matched
            or matches[0].url != router or matches[0].raw_url != router
            or matches[0].source_form == "share_text"):
        result.reason = "invalid_router"
        result.detail = "data.router 必须是一条完整的知乎资源链接"
        return result
    landing = decode_offline(router)
    if not landing.ok or not landing.book_id:
        if len(matches) == 1:
            match = matches[0]
            if (match.matched and match.resource_type == "answer"
                    and match.url == router and match.raw_url == router
                    and match.source_form != "share_text"):
                route = urlsplit(router)
                path = ((route.netloc + route.path).lstrip("/")
                        if route.scheme.lower() == "zhihu" else route.path)
                pattern = (r"(?:answer|answers)/[0-9]+/?" if route.scheme.lower() == "zhihu"
                           else r"/(?:question/[0-9]+/)?answer/[0-9]+/?")
                if (route.username is None and route.password is None
                        and re.fullmatch(pattern, path)):
                    result.resource_type = "answer"
                    result.resource_id = result.answer_id = match.ids["answer_id"]
                    result.source = "direct"
                    result.reason = "non_book_resource"
                    result.detail = "换票成功，data.router 指向知乎回答；回答 ID 不能作为 bookid"
                    result.notes.append("回答 ID 来自本次传输返回的成功响应 data.router")
                    return result
        result.reason = "invalid_router"
        result.detail = "data.router 不是受支持的知乎书籍或回答链接"
        return result
    result.ok = True
    result.book_id = landing.book_id
    result.resource_type = "paid_content"
    result.resource_id = landing.book_id
    result.section_id = landing.section_id
    result.chapter_id = landing.chapter_id
    result.source = "direct"
    result.notes.append("书籍 ID 来自本次传输返回的成功响应 data.router")
    return result


class ZhihuClient:
    """纯 Python 匿名客户端；无需传入账号、Cookie 或 headers。

    同一实例只在内存中复用自动申请的匿名会话。Cookie/headers 如提供，仅来自
    调用方显式配置，不读取本地用户会话。
    transport 如提供，应遵循 (url, data_bytes, headers, timeout) -> (HTTP状态, 响应体)。
    注入传输由调用方管理网络策略；默认传输禁用代理环境和所有重定向。
    最终换票的明确临时故障最多尝试三次，保留相同会话和请求；拒绝、
    初始化错误、协议错误与不明异常不会自动重试。restore_attempts=1 禁用恢复。
    """

    def __init__(
        self, cookie: str | None = None, headers: Mapping[str, str] | None = None,
        timeout: float = 15, transport: Transport | None = None,
        anonymous: bool = True, restore_attempts: int = 3, source_ip: str | None = None,
        api_context=None,
    ):
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or \
                not math.isfinite(timeout) or timeout <= 0 or timeout > 300:
            raise ValueError("timeout 必须是大于 0 且不超过 300 的有限秒数")
        if transport is not None and not callable(transport):
            raise TypeError("transport 必须是可调用对象或 None")
        if not isinstance(anonymous, bool):
            raise TypeError("anonymous 必须是 bool")
        if isinstance(restore_attempts, bool) or not isinstance(restore_attempts, int) or not 1 <= restore_attempts <= 3:
            raise ValueError("restore_attempts 必须是 1 至 3 的整数")
        if transport is not None and source_ip is not None:
            raise ValueError("source_ip 不能与自定义 transport 同时指定")
        from .api_headers import ApiRequestContext, SugerProvider, SugerState
        if api_context is not None and not isinstance(api_context, ApiRequestContext):
            raise TypeError("api_context must be ApiRequestContext or None")
        self._api_context = api_context if api_context is not None else ApiRequestContext()
        self._suger_provider = self._api_context.suger_provider if self._api_context.suger_provider is not None else SugerProvider(SugerState())
        self.timeout = float(timeout)
        self.restore_attempts = restore_attempts
        self._headers = _merge_headers(cookie, headers)
        source_options = {"source_ip": source_ip} if source_ip is not None else {}
        self._http_session = HttpSession(max_response_bytes=MAX_RESPONSE_BYTES,
                                         **source_options) if transport is None else None
        self._transport = transport if transport is not None else self._http_session.send
        self._public_transport = transport if transport is not None else self._http_session.send_without_cookies
        explicit_session = any(value for name, value in self._headers.items()
                               if name.lower() in ("authorization", "cookie"))
        self._anonymous = anonymous and not explicit_session
        self._session = None
        self._fingerprint = None
        self._session_lock = threading.Lock()
        self._account_session = None
        self._account_lock = threading.RLock()
        self._account_operation_lock = threading.RLock()
        self._fingerprint_update_lock = threading.Lock()


    @property
    def account_session(self):
        """Return the explicit in-memory token object; its repr hides secrets."""
        with self._account_lock:
            return self._account_session

    def login_status(self) -> dict:
        """Return account presence/expiry metadata, without tokens or phone."""
        with self._account_lock:
            if self._account_session is None:
                return {"authenticated": False, "expired": False,
                        "refresh_available": False, "cookie_names": []}
            return self._account_session.metadata()

    def _overlay_account_headers(self, headers, *, allow_expired=False):
        from .app_login import LoginError
        with self._account_lock:
            account = self._account_session
            if account is None:
                return headers
            if not allow_expired and account.is_expired():
                raise LoginError("access_token_expired")
            # Guest and previous-account q_c0/z_c0 must not accompany this token.
            result = {name: value for name, value in headers.items()
                      if name.lower() not in ("authorization", "cookie")}
            old_cookie = next((value for name, value in headers.items()
                               if name.lower() == "cookie"), "")
            other_cookies = [part.strip() for part in old_cookie.split(";")
                             if part.strip() and part.partition("=")[0].strip()
                             not in ("q_c0", "z_c0")]
            account_headers = account.headers()
            result["Authorization"] = account_headers["Authorization"]
            if account_headers.get("Cookie"):
                other_cookies.append(account_headers["Cookie"])
            if other_cookies:
                result["Cookie"] = "; ".join(other_cookies)
            return _AccountHeaderMap(result, account.cookies)

    def _account_transport_for(self, headers):
        cookies = getattr(headers, "account_cookies", None)
        if self._http_session is None or cookies is None:
            return self._transport
        def send(url, data, outgoing, timeout):
            return self._http_session.send_account(
                url, data, outgoing, timeout, account_cookies=cookies)
        return send

    def _send_account_request(self, request):
        from .app_login import LoginError
        from .app_protocol import intercept_wire_request, DEFAULT_ENCRYPT_VERSION
        from .api_headers import decorate_reader_headers
        from .app_profile import APP_ID
        from .bangcle_crypto import encrypt
        from .session import APP_CLIENT_ID
        import base64
        try:
            headers = self._request_headers(_allow_expired_account=True)
        except (SessionBootstrapError, FingerprintBootstrapError):
            raise LoginError("session_initialization_failed") from None
        transport = self._account_transport_for(headers)
        account_cookies = getattr(headers, "account_cookies", None)
        headers = {name: value for name, value in headers.items()
                   if name.lower() not in ("content-type", "content-length")}
        for name, value in request.headers.items():
            headers = {key: item for key, item in headers.items()
                       if key.lower() != name.lower()}
            headers[name] = value
        if not any(key.lower() == "authorization" and value
                   for key, value in headers.items()):
            headers["Authorization"] = "oauth " + APP_CLIENT_ID
        if not any(key.lower() == "x-app-id" and value
                   for key, value in headers.items()):
            headers["x-app-id"] = APP_ID
        cloud_id = (self._session.udid if isinstance(self._session, AnonymousSession)
                    and self._api_context.suger_provider is None else None)
        decorated = decorate_reader_headers(
            request.url, headers, self._api_context,
            default_suger_provider=self._suger_provider, default_cloud_id=cloud_id)
        fields = getattr(decorated, "wire_header_items", None)
        if fields is None:
            fields = tuple(decorated.items()) + getattr(decorated, "extra_header_fields", ())
        body = request.body
        if request.encrypt_body:
            # Original account POST matcher encrypts the complete form first.
            # Its X93-only marker makes the subsequent SignInterceptor skip X96.
            body = base64.b64encode(encrypt(body))
            fields = tuple((key, value) for key, value in fields
                           if key.lower() not in ("content-length", "x-zse-93", "x-zse-96"))
            fields += (("X-Zse-93", DEFAULT_ENCRYPT_VERSION),)
        signed = intercept_wire_request(request.url, body, fields, encrypt=encrypt)
        try:
            if request.method in ("GET", "POST"):
                status, raw = transport(request.url, signed.body, signed.headers, self.timeout)
            else:
                explicit = getattr(self._http_session or self._transport, "request", None)
                if not callable(explicit):
                    raise LoginError("explicit_method_transport_required")
                options = ({"account_cookies": account_cookies}
                           if self._http_session is not None else {})
                status, raw = explicit(request.method, request.url, signed.body,
                                       signed.headers, self.timeout, **options)
        except LoginError:
            raise
        except _ResponseTooLarge:
            raise LoginError("response_too_large") from None
        except Exception:
            raise LoginError("network_error") from None
        if type(status) is not int or not isinstance(raw, (bytes, str)):
            raise LoginError("invalid_response", http_status=status)
        try:
            raw_bytes = raw.encode("utf-8") if isinstance(raw, str) else raw
            if len(raw_bytes) > MAX_RESPONSE_BYTES:
                raise LoginError("response_too_large", http_status=status)
            payload = json.loads(raw_bytes.decode("utf-8", "strict"))
        except LoginError:
            raise
        except (ValueError, UnicodeError, RecursionError):
            raise LoginError("invalid_response", http_status=status) from None
        if not isinstance(payload, dict):
            raise LoginError("invalid_response", http_status=status)
        error = payload.get("error")
        error_code = error.get("code") if isinstance(error, dict) else None
        if isinstance(error_code, str):
            digits = error_code[1:] if error_code.startswith("-") else error_code
            error_code = (int(error_code) if digits.isascii() and digits.isdecimal()
                          and 1 <= len(digits) <= 12 else None)
        if type(error_code) is not int or abs(error_code) >= 10**12:
            error_code = None
        if not 200 <= status < 300 or error:
            reason = "rate_limited" if status == 429 else "service_rejected"
            raise LoginError(reason, http_status=status, error_code=error_code)
        return payload

    def _install_account_session(self, account):
        with self._account_lock:
            if self._http_session is not None:
                self._http_session.replace_account_cookies(account.cookies)
            self._account_session = account

    def install_account_session(self, account):
        """安装调用方显式提供的账号；不会读取凭据文件或触发登录。"""
        from .app_login import AccountSession
        if not isinstance(account, AccountSession):
            raise TypeError("account must be AccountSession")
        with self._account_operation_lock:
            with self._session_lock:
                self._install_account_session(account)
                self._anonymous = False
        return account.metadata()

    def get_self_profile(self) -> dict:
        """同一账号签名 GET 读取个人资料；单次请求、完整且至多 1 MiB JSON。"""
        from .app_login import LoginError
        limit = 1024 * 1024
        try:
            with self._account_operation_lock:
                with self._account_lock:
                    if self._account_session is None:
                        raise LoginError("account_session_required")
                transport = self._signed_reader_transport()
                response = transport("https://api.zhihu.com/people/self", None,
                                     {"Accept": "application/json"}, self.timeout)
            if not isinstance(response, tuple) or len(response) != 2:
                raise LoginError("invalid_self_profile_response")
            status, raw = response
            if type(status) is not int or status != 200:
                raise LoginError("self_profile_http_error",
                                 http_status=status if type(status) is int and 100 <= status <= 599 else None)
            if not isinstance(raw, (str, bytes)):
                raise LoginError("invalid_self_profile_response", http_status=200)
            encoded = raw.encode("utf-8") if isinstance(raw, str) else raw
            if len(encoded) > limit:
                raise LoginError("self_profile_response_too_large", http_status=200)
            payload = json.loads(encoded.decode("utf-8"), parse_constant=_reject_nonfinite_json)
            if not isinstance(payload, dict):
                raise LoginError("invalid_self_profile_response", http_status=200)
            if payload.get("error"):
                error = payload["error"]
                code = error.get("code") if isinstance(error, dict) else None
                raise LoginError("self_profile_api_error", http_status=200,
                                 error_code=code if type(code) is int else None)
            return payload
        except LoginError:
            raise
        except _ResponseTooLarge:
            raise LoginError("self_profile_response_too_large") from None
        except (ValueError, UnicodeError, TypeError, RecursionError):
            raise LoginError("invalid_self_profile_response") from None
        except Exception:
            raise LoginError("self_profile_network_error") from None

    def _perform_account_login(self, request):
        from .app_login import AccountSession
        with self._account_operation_lock:
            account = AccountSession.from_response(self._send_account_request(request))
            self._install_account_session(account)
            return account.metadata()

    def _read_signed_object(self, url: str, *, api_version: str | None = None) -> dict:
        """内部固定只读端点：同会话签名、一次 GET、完整 UTF-8 JSON 对象。"""
        from .app_login import LoginError
        headers = {"Accept": "application/json"}
        if api_version is not None:
            headers["x-api-version"] = api_version
        try:
            with self._account_operation_lock:
                transport = self._signed_reader_transport()
                response = transport(url, None, headers, self.timeout)
            if not isinstance(response, tuple) or len(response) != 2:
                raise StoryContentError("invalid_response", "知乎返回了无效资料")
            status, raw = response
            if type(status) is not int or status != 200:
                safe_status = status if type(status) is int and 100 <= status <= 599 else None
                raise StoryContentError("http_error", "知乎资料请求未成功", safe_status)
            if not isinstance(raw, (str, bytes)):
                raise StoryContentError("invalid_response", "知乎返回了无效资料", 200)
            encoded = raw.encode("utf-8") if isinstance(raw, str) else raw
            if len(encoded) > MAX_RESPONSE_BYTES:
                raise StoryContentError("response_too_large", "知乎资料响应超出大小限制", 200)
            payload = json.loads(encoded.decode("utf-8"), parse_constant=_reject_nonfinite_json)
            if not isinstance(payload, dict):
                raise StoryContentError("invalid_response", "知乎返回了无效资料", 200)
            if payload.get("error"):
                raise StoryContentError("api_error", "知乎拒绝了本次资料请求", 200)
            return payload
        except (LoginError, StoryContentError, SessionBootstrapError, FingerprintBootstrapError):
            raise
        except _ResponseTooLarge:
            raise StoryContentError("response_too_large", "知乎资料响应超出大小限制") from None
        except (ValueError, UnicodeError, TypeError, RecursionError):
            raise StoryContentError("invalid_response", "知乎返回了无效资料") from None
        except Exception:
            raise StoryContentError("network_error", "无法连接知乎资料接口") from None

    def get_book_detail(self, bookid: str) -> dict:
        """APK PaidColumn 详情路径；只返回已核对书号及标题的原始元数据。"""
        if type(bookid) is not str or not re.fullmatch(r"[0-9]{1,32}", bookid):
            raise StoryContentError("invalid_id", "书籍 ID 格式不正确")
        payload = self._read_signed_object(
            "https://api.zhihu.com/pluton/products/" + bookid + "/paid_column/detail")
        identity = payload.get("id")
        if type(identity) is int:
            identity = str(identity) if identity >= 0 else None
        if (type(identity) is not str or identity != bookid
                or type(payload.get("title")) is not str or not payload["title"].strip()):
            raise StoryContentError("invalid_response", "知乎返回的书籍资料不匹配", 200)
        return payload

    def search_novels(self, keyword: str, limit: int = 20) -> dict:
        """官方综合搜索原始结果；小说类别与同书身份由调用方逐条核对。"""
        if (type(keyword) is not str or not keyword.strip() or len(keyword) > 256
                or any(ord(char) < 0x20 or 0x7F <= ord(char) <= 0x9F for char in keyword)):
            raise StoryContentError("invalid_keyword", "搜索关键词格式不正确")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise StoryContentError("invalid_limit", "搜索数量格式不正确")
        query = urlencode((("correction", "1"), ("t", "general"), ("q", keyword),
                           ("offset", "0"), ("limit", str(limit))))
        payload = self._read_signed_object(
            "https://api.zhihu.com/search_v3?" + query, api_version="3.0.65")
        if not isinstance(payload.get("data"), list):
            raise StoryContentError("invalid_response", "知乎返回了无效搜索结果", 200)
        if "paging" in payload and not isinstance(payload["paging"], dict):
            raise StoryContentError("invalid_response", "知乎返回了无效搜索结果", 200)
        return payload

    def request_sms_code(self, phone_no: str, *, sms_type=None):
        """Send an SMS only when this method is explicitly called."""
        from .app_login import build_sms_request
        return self._send_account_request(build_sms_request(phone_no, sms_type=sms_type))

    def request_auth_digits(self, username: str, *, sms_type=None):
        from .app_login import build_auth_digits_request
        return self._send_account_request(
            build_auth_digits_request(username, sms_type=sms_type))

    def validate_sms_code(self, phone_no: str, digits: str):
        from .app_login import build_validate_digits
        return self._send_account_request(build_validate_digits(phone_no, digits))

    def login_sms(self, username: str, digits: str, *, app_scene=None):
        from .app_login import build_sms_login
        return self._perform_account_login(
            build_sms_login(username, digits, app_scene=app_scene))

    def login_password(self, username: str, password: str):
        from .app_login import build_password_login
        return self._perform_account_login(build_password_login(username, password))

    def refresh_login(self, *, direct=False):
        from .app_login import LoginError, build_refresh_login, AccountSession
        with self._account_operation_lock:
            with self._account_lock:
                current = self._account_session
                if current is None or not current.refresh_token:
                    raise LoginError("refresh_token_unavailable")
                refresh_token = current.refresh_token
            payload = self._send_account_request(
                build_refresh_login(refresh_token, direct=direct))
            # A rejected or incomplete reply never replaces the current account.
            account = AccountSession.from_response(payload)
            self._install_account_session(account)
            return account.metadata()

    def check_login_environment(self):
        from .app_login import LoginError, build_check_environment
        with self._account_lock:
            current = self._account_session
            if current is None or not current.refresh_token:
                raise LoginError("refresh_token_unavailable")
            refresh_token = current.refresh_token
        return self._send_account_request(build_check_environment(refresh_token))

    def check_login_captcha(self):
        from .app_login import build_captcha_request
        return self._send_account_request(build_captcha_request("check"))

    def get_login_captcha(self):
        from .app_login import build_captcha_request
        return self._send_account_request(build_captcha_request("get"))

    def verify_login_captcha(self, input_text: str):
        """Submit user-provided input; never recognize or solve the image."""
        from .app_login import build_captcha_request
        return self._send_account_request(
            build_captcha_request("verify", input_text=input_text))

    def clear_login(self):
        """Clear local account credentials without making a network request."""
        with self._account_operation_lock, self._account_lock:
            if self._http_session is not None:
                self._http_session.replace_account_cookies({})
            self._account_session = None
            for name in list(self._headers):
                if name.lower() == "authorization" and not self._headers[name].startswith("oauth "):
                    del self._headers[name]
                elif name.lower() == "cookie":
                    parts = [part.strip() for part in self._headers[name].split(";")
                             if part.strip() and part.partition("=")[0].strip()
                             not in ("q_c0", "z_c0")]
                    if parts:
                        self._headers[name] = "; ".join(parts)
                    else:
                        del self._headers[name]

    def logout(self, *, use_refresh_direct_sign=False):
        from .app_login import LoginError, build_logout_request
        with self._account_operation_lock:
            with self._account_lock:
                current = self._account_session
                if current is None:
                    raise LoginError("not_logged_in")
                access_token = current.access_token
            payload = self._send_account_request(
                build_logout_request(access_token, use_refresh_direct_sign=use_refresh_direct_sign))
            if payload.get("success") is False:
                raise LoginError("service_rejected")
            self.clear_login()
            return payload

    def record_msid_init_result(self, value: str | None, *, notify_cloud_id=None, report=None) -> dict:
        """Record a real SDK initialization callback; no implicit persistence."""
        from .api_headers import _msid_provider
        return _msid_provider(self._api_context).sdk_init_result(value, notify_cloud_id=notify_cloud_id, report=report)

    def record_msid_query_result(self, value: str | None, *, notify_cloud_id=None, report=None,
                                 persist=None, callback=None) -> dict:
        """Record a real SDK query callback; optional storage is caller-owned."""
        from .api_headers import _msid_provider
        return _msid_provider(self._api_context).sdk_query_result(value, notify_cloud_id=notify_cloud_id,
            report=report, persist=persist, callback=callback)

    def record_page_event(self, page_id: str | None, *, event_type: str = "Show", business_type: str = "Page") -> dict:
        """Record an explicit page-show event, not a book/section/request ID.

        The default provider is process-wide like Za. An explicit recent_pages
        queue in api_context isolates a separate event source. No UI lifecycle,
        UUID, static Reader-page value or event is inferred from get_content.
        """
        if not isinstance(event_type, str) or not isinstance(business_type, str):
            raise TypeError("page event and business types must be text")
        from .api_headers import PageContext, _recent_pages
        pages = _recent_pages(self._api_context)
        if event_type != "Show" or business_type != "Page":
            return {"updated": False, **pages.metadata()}
        return pages.add_page(PageContext(page_id))

    def record_dns_client_ip(self, client_ip: str | None, *, is_ipv6: bool = False) -> dict:
        """Record an actual DNS response's client_ip for the Reader decorator.

        This is an explicit provider event, not a DNS query or IP discovery.
        Local source_ip and host lookup results must not be substituted here.
        Default contexts share the process DNS cache, as in the App provider.
        """
        from .api_headers import _dns_cache
        return _dns_cache(self._api_context).record(client_ip, is_ipv6=is_ipv6)

    def session_metadata(self) -> dict | None:
        """匿名状态诊断，不返回令牌、Cookie 或 UDID。"""
        if self._session is None:
            return None
        result = self._session.metadata()
        if self._fingerprint is not None:
            result["fingerprint"] = self._fingerprint.metadata()
        if self._http_session is not None:
            result["http"] = self._http_session.metadata()
        return result

    def _request_headers(self, *, _allow_expired_account=False) -> dict[str, str]:
        result = dict(self._headers)
        if not self._anonymous:
            return self._overlay_account_headers(result, allow_expired=_allow_expired_account)
        # Empty explicit session fields use the App's provider path. Omit
        # them before the guest bootstrap validates its nonempty headers.
        result = {name: value for name, value in result.items()
                  if name.lower() not in ("authorization", "cookie") or value}
        with self._session_lock:
            if self._session is None:
                self._session = AnonymousSession.bootstrap(
                    self._transport, headers=result, timeout=self.timeout,
                )
            for name, value in self._session.headers().items():
                for existing in list(result):
                    if existing.lower() == name.lower():
                        del result[existing]
                result[name] = value
            if self._fingerprint is None:
                self._fingerprint = FingerprintSession.bootstrap(
                    self._transport, headers=result, timeout=self.timeout,
                )
            for name, value in self._fingerprint.headers().items():
                for existing in list(result):
                    if existing.lower() == name.lower():
                        del result[existing]
                result[name] = value
        return self._overlay_account_headers(result, allow_expired=_allow_expired_account)

    def update_fingerprint(self, action: str) -> dict:
        """Send a caller-selected SDK lifecycle event on an initialized client.

        Call only for an actual lifecycle event. This does not infer Android
        privacy/foreground gates or renew a guest identity after rejection.
        Values stay in memory; the returned diagnostic mapping is redacted.
        """
        FingerprintSession.validate_update_action(action)
        if not self._anonymous or self._session is None or self._fingerprint is None:
            raise FingerprintBootstrapError("fingerprint_update", "not_initialized")
        if not self._fingerprint_update_lock.acquire(blocking=False):
            raise FingerprintBootstrapError("fingerprint_update", "update_in_progress")
        try:
            # Read providers outside _session_lock: _request_headers owns it.
            # Existing initialized objects are retained; no bootstrap occurs.
            headers = self._request_headers()
            return self._fingerprint.update(action, self._account_transport_for(headers), headers=headers,
                                            timeout=self.timeout)
        finally:
            self._fingerprint_update_lock.release()

    def decode(self, text: str) -> BookIdResult:
        offline = decode_offline(text)
        result = BookIdResult(url=offline.url)
        if offline.ticket:
            result.ticket_type = offline.ticket["type"]
        if offline.ok and offline.book_id:
            result.ok = True
            result.book_id = offline.book_id
            result.resource_type = "paid_content"
            result.resource_id = offline.book_id
            result.section_id = offline.section_id
            result.chapter_id = offline.chapter_id
            result.source = "offline"
            result.notes.extend(offline.notes)
            return result
        if offline.ticket is None:
            result.reason = offline.blocked_reason or "invalid_input"
            result.detail = "；".join(offline.missing) or "没有可换取书籍 ID 的分享票据"
            return result

        request = build_restore_request(offline.url)
        data = json.dumps(request.body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            request_headers = self._request_headers()
        except SessionBootstrapError as exc:
            result.reason = "anonymous_bootstrap_failed"
            result.detail = str(exc)
            result.http_status = exc.http_status
            result.business_status = exc.business_status
            result.error_code = exc.error_code
            result.message = exc.message
            result.notes.append("匿名初始化阶段：" + exc.stage)
            return result
        except FingerprintBootstrapError as exc:
            result.reason = "fingerprint_bootstrap_failed"
            result.detail = str(exc)
            result.http_status = exc.http_status
            result.business_status = exc.business_status
            result.error_code = exc.error_code
            result.notes.append("指纹初始化阶段：" + exc.stage)
            return result
        try:
            prepared = _prepare_request(request.url, data, request_headers)
        except Exception as exc:
            result.reason = "protocol_error"
            result.detail = f"换票请求加密失败（{type(exc).__name__}）"
            return result
        # Only replay this final resource lookup, retaining the prepared wire
        # request and initialized providers. Bootstrap/SDK POSTs are not replayed.
        transport = self._account_transport_for(request_headers)
        for attempt in range(1, self.restore_attempts + 1):
            current = BookIdResult(url=result.url, ticket_type=result.ticket_type,
                                   request_attempts=attempt)
            try:
                raw = transport(request.url, prepared.body, dict(prepared.headers), self.timeout)
                if not isinstance(raw, tuple) or len(raw) != 2:
                    raise TypeError("transport 返回值必须是 (status, body)")
                status, body = raw
                if isinstance(status, bool) or not isinstance(status, int) or \
                        not isinstance(body, (str, bytes)):
                    raise TypeError("transport 响应类型不合法")
                current.http_status = status
                size = len(body) if isinstance(body, bytes) else len(body.encode("utf-8"))
                if size > MAX_RESPONSE_BYTES:
                    raise _ResponseTooLarge("响应超出大小限制")
            except _ResponseTooLarge as exc:
                observed_status = getattr(exc, "http_status", None)
                if observed_status is not None:
                    current.http_status = observed_status
                current.reason = "response_too_large"
                current.detail = f"响应超过 {MAX_RESPONSE_BYTES} 字节限制"
                return current
            except Exception as exc:
                # Exception strings may contain credentials; preserve only type.
                current.reason = "network_error"
                current.detail = f"网络传输失败（{type(exc).__name__}）"
                if attempt < self.restore_attempts and _retryable_restore_exception(exc):
                    time.sleep(0.5 * 2 ** (attempt - 1))
                    continue
                return current
            current = _decode_response(current, status, body)
            if attempt < self.restore_attempts and _retryable_restore_response(status, body):
                time.sleep(0.5 * 2 ** (attempt - 1))
                continue
            return current

    def get_bookid(self, text: str) -> str:
        result = self.decode(text)
        if not result.ok or not result.book_id:
            raise BookIdResolutionError(result)
        return result.book_id

    def _signed_reader_transport(self):
        # Preserve eager initialization/error reporting at the public entry.
        self._request_headers()

        def reader_transport(url, data, headers, timeout):
            from .app_protocol import SignedHeaderMap, _ordered_header_items, intercept_wire_request
            from .bangcle_crypto import encrypt
            # App providers are read on each request, including later pages.
            base_headers = self._request_headers()
            transport = self._account_transport_for(base_headers)
            merged = dict(base_headers)
            incoming = _ordered_header_items(headers)
            if incoming is None and getattr(headers, "extra_header_fields", ()):
                incoming = tuple(headers.items()) + tuple(headers.extra_header_fields)
            if incoming is not None:
                incoming = tuple(incoming)
                overridden = {name.lower() for name, value in incoming}
                merged = SignedHeaderMap(
                    tuple((name, value) for name, value in merged.items()
                          if name.lower() not in overridden) + incoming)
            for name, value in (() if incoming is not None else headers.items()):
                for existing in list(merged):
                    if existing.lower() == name.lower():
                        del merged[existing]
                merged[name] = value
            # Use only this client's actual CloudID session, never an arbitrary
            # caller x-udid/Cookie. Explicit provider state stays authoritative.
            cloud_id = (self._session.udid if self._api_context.suger_provider is None
                        and isinstance(self._session, AnonymousSession) else None)
            from .api_headers import decorate_reader_headers
            outgoing = decorate_reader_headers(url, merged, self._api_context,
                                               default_suger_provider=self._suger_provider,
                                               default_cloud_id=cloud_id)
            fields = getattr(outgoing, "wire_header_items", None)
            if fields is None:
                fields = tuple(outgoing.items()) + getattr(outgoing, "extra_header_fields", ())
            signed = intercept_wire_request(url, data, fields, encrypt=encrypt)
            return transport(url, signed.body, signed.headers, timeout)

        return reader_transport

    def get_content(self, text: str, *, window_width: int | None = PUBLIC_REFERENCE_WINDOW_WIDTH,
                    width_pixels: int | None = None, system_density: float | None = None,
                    extra_query: Mapping[str, str] | None = None,
                    reader_context: ReaderQueryContext | None = None) -> StoryContent:
        """Read with an explicit width, or supplied Android metrics in None mode.

        The omitted-width360 is the legacy public fixture, not device discovery.
        """
        resolved_width = resolve_reader_window_width(window_width, width_pixels=width_pixels,
                                                    system_density=system_density)
        result = self.decode(text)
        if not result.ok or not result.book_id:
            raise BookIdResolutionError(result)
        if not result.section_id:
            raise StoryContentError("missing_section_id", "请提供带章节的故事链接")
        try:
            transport = self._signed_reader_transport()
        except (SessionBootstrapError, FingerprintBootstrapError) as error:
            raise StoryContentError("content_session_failed", "正文请求的匿名会话初始化失败",
                                    getattr(error, "http_status", None)) from None
        return read_public_content(transport, result.book_id, result.section_id,
                                   self.timeout, MAX_RESPONSE_BYTES, window_width=resolved_width,
                                   extra_query=extra_query, reader_context=reader_context)

    def get_catalog(self, bookid: str, *, max_pages: int = 100, context: str = "client"):
        """Read catalog metadata with this client's App session and signing.

        The old public selector is accepted as an alias for the App context.
        A rejected or empty response is returned as incomplete, without retrying
        under a different context.
        """
        from .catalog import StoryCatalogError, read_catalog
        if not isinstance(bookid, str) or not re.fullmatch(r"[0-9]{1,32}", bookid):
            raise ValueError("bookid must contain 1..32 decimal digits")
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or not 1 <= max_pages <= 1000:
            raise ValueError("max_pages must be between 1 and 1000")
        if context not in ("public", "client"):
            raise ValueError("context must be 'public' or 'client'")
        try:
            transport = self._signed_reader_transport()
        except (SessionBootstrapError, FingerprintBootstrapError) as error:
            raise StoryCatalogError("catalog_session_failed", "目录请求的匿名会话初始化失败",
                                    getattr(error, "http_status", None)) from None
        return read_catalog(transport, bookid, self.timeout, MAX_RESPONSE_BYTES,
                            max_pages=max_pages)


def decode(
    text: str, *, cookie: str | None = None, headers: Mapping[str, str] | None = None,
    timeout: float = 15, transport: Transport | None = None,
    anonymous: bool = True, source_ip: str | None = None,
) -> BookIdResult:
    return ZhihuClient(cookie=cookie, headers=headers, timeout=timeout, transport=transport,
                       anonymous=anonymous, **({"source_ip": source_ip} if source_ip is not None else {})).decode(text)


def get_bookid(
    text: str, *, cookie: str | None = None, headers: Mapping[str, str] | None = None,
    timeout: float = 15, transport: Transport | None = None,
    anonymous: bool = True, source_ip: str | None = None,
) -> str:
    return ZhihuClient(cookie=cookie, headers=headers, timeout=timeout, transport=transport,
                       anonymous=anonymous, **({"source_ip": source_ip} if source_ip is not None else {})).get_bookid(text)


def get_content(text: str, *, timeout: float = 15, transport: Transport | None = None,
                cookie: str | None = None, headers: Mapping[str, str] | None = None,
                anonymous: bool = True, source_ip: str | None = None,
                window_width: int | None = PUBLIC_REFERENCE_WINDOW_WIDTH,
                width_pixels: int | None = None, system_density: float | None = None) -> StoryContent:
    """Read the public chapter text or the preview available without logging in."""
    return ZhihuClient(timeout=timeout, transport=transport, cookie=cookie, headers=headers,
                       anonymous=anonymous, **({"source_ip": source_ip} if source_ip is not None else {})).get_content(
                           text, window_width=window_width, width_pixels=width_pixels, system_density=system_density)


def get_catalog(bookid: str, *, max_pages: int = 100, timeout: float = 15,
                transport: Transport | None = None, cookie: str | None = None,
                headers: Mapping[str, str] | None = None, anonymous: bool = True,
                context: str = "client", source_ip: str | None = None):
    return ZhihuClient(timeout=timeout, transport=transport, cookie=cookie, headers=headers,
                       anonymous=anonymous, **({"source_ip": source_ip} if source_ip is not None else {})).get_catalog(
                           bookid, max_pages=max_pages, context=context)


__all__ = ["BookIdResult", "BookIdResolutionError", "ZhihuClient", "decode", "get_bookid", "get_content", "get_catalog"]
