"""知乎账号后台：管理员、机器人、数据库和登录操作代次共同保护。"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
import time
from typing import Any

from aiohttp import web


_登录操作 = globals().get('_登录操作') or {}
_取消墓碑 = globals().get('_取消墓碑') or {}


def _JSON(data: dict, status: int = 200) -> web.Response:
    return web.json_response(data, status=status, headers={
        'Cache-Control': 'no-store', 'Pragma': 'no-cache', 'Referrer-Policy': 'no-referrer',
    })


def _头像地址(value: Any) -> str:
    # 后台响应边界再次限定头像来源，不将持久化展示字段当成任意媒体地址。
    if not isinstance(value, str) or len(value) > 1024 or not value.isascii():
        return ""
    pattern = (r"https://pic(?:[1-5]|x)\.zhimg\.com(?::443)?/"
               r"(?:[0-9]{1,4}/)?(?:da8e974dc|(?:v2-)?[0-9a-f]{16,64})(?:_[A-Za-z0-9]{1,24})?"
               r"\.(?:jpe?g|png|webp|gif)(?:\?source=[0-9a-f]{8})?")
    return value if re.fullmatch(pattern, value, flags=re.I) else ""


def _会员展示(data: Any, configured: bool) -> dict:
    data = data if isinstance(data, dict) else {}
    available = configured and data.get('available') is True
    text = data.get('vip_expires_text')
    if (type(text) is not str or not text.strip() or len(text) > 256
            or len(text.encode('utf-8', errors='replace')) > 1024
            or any(ord(char) < 32 or 127 <= ord(char) <= 159 or 0xD800 <= ord(char) <= 0xDFFF for char in text)):
        text = ''
    kind, stamp, code = data.get('vip_type'), data.get('checked_at'), data.get('vip_type_code')
    valid_stamp = type(stamp) is int and 0 < stamp <= 253402300799
    current = available and data.get('is_current') is True and valid_stamp
    return {
        'available': available, 'is_current': current, 'historical': available and not current,
        'avatar_url': _头像地址(data.get('avatar_url')) if available else '',
        'is_vip': data.get('is_vip') if available and type(data.get('is_vip')) is bool else None,
        'vip_type': kind if available and type(kind) is int and -(2 ** 31) <= kind < 2 ** 31 else None,
        'vip_type_code': code if available and type(code) is str and code in {'guest', 'instabook', 'svip', 'super_svip'} else '',
        'vip_expires_text': text if available else '',
        'checked_at': stamp if available and valid_stamp else 0,
    }


def _摘要(data: Any, editable: bool) -> dict:
    data = data if isinstance(data, dict) else {}
    result = {'ok': True, 'editable': editable, 'logged_in': data.get('logged_in') is True}
    result['configured'] = data.get('configured') is True or result['logged_in']
    result['enabled'] = result['configured'] and data.get('enabled', True) is True
    revision = data.get('revision')
    result['revision'] = revision if result['configured'] and isinstance(revision, str) and re.fullmatch(r'[0-9a-f]{64}', revision) else ''
    for key in ('uid', 'user_id', 'username'):
        value = data.get(key)
        result[key] = str(value)[:512 if key == 'uid' else 256] if type(value) in (str, int) else ''
    result['avatar_url'] = _头像地址(data.get('avatar_url')) if result['configured'] else ''
    result['profile_display'] = _会员展示(data.get('profile_display'), result['configured'])
    status = data.get('auth_status')
    result['auth_status'] = 'invalid' if status == 'expired' else status if status in {'valid', 'invalid', 'unknown'} else 'unknown'
    result['is_vip'] = data.get('is_vip') if type(data.get('is_vip')) is bool else None
    result['vip_status'] = 'vip' if result['is_vip'] is True else 'non_vip' if result['is_vip'] is False else 'unknown'
    for key in ('expires_at', 'updated_at'):
        value = data.get(key)
        result[key] = value if type(value) in (int, float) and 0 <= value <= 253402300799 else 0
    return result


async def _读取JSON(request: web.Request) -> dict:
    if request.content_length is not None and request.content_length > 8192:
        raise ValueError('request_too_large')
    raw = bytearray()
    async with asyncio.timeout(10):
        async for chunk in request.content.iter_chunked(1024):
            raw.extend(chunk)
            if len(raw) > 8192:
                raise ValueError('request_too_large')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate_field')
            result[key] = value
        return result
    data = json.loads(bytes(raw or b'{}').decode('utf-8'), object_pairs_hook=pairs)
    if not isinstance(data, dict):
        raise ValueError('invalid_json')
    return data


def _清理操作() -> None:
    now = time.monotonic()
    for mapping in (_登录操作, _取消墓碑):
        for key, value in list(mapping.items()):
            if value['expires'] <= now:
                mapping.pop(key, None)
        while len(mapping) > 512:
            mapping.pop(next(iter(mapping)))



_协议阶段 = frozenset({
    "account", "new_flow_check", "udid", "udid_guest", "guest_token", "session_fields",
    "fingerprint_config", "fingerprint_register", "auth_digits", "sms_digits", "sign_in",
    "captcha_check", "captcha_get", "captcha_verify", "identity_check",
})
_协议原因 = frozenset({
    "network_error", "invalid_transport_response", "response_too_large", "redirect_not_allowed",
    "http_error", "bad_json", "server_error", "illegal_request", "access_denied", "rate_limited",
    "interface_forbidden", "risk_control", "login_required", "invalid_udid", "invalid_access_token",
    "invalid_cookie", "missing_udid", "msid_required", "missing_access_token", "invalid_encrypted_response",
    "invalid_policy", "invalid_clock", "missing_or_invalid_st_ruid", "invalid_tfraud_response",
    "session_initialization_failed", "invalid_response", "service_rejected", "access_token_expired",
    "invalid_session_response", "api_error", "client_credentials_unavailable", "invalid_input",
    "invalid_form", "invalid_phone", "invalid_timestamp", "explicit_method_transport_required",
    "self_profile_http_error", "self_profile_api_error", "self_profile_network_error",
    "invalid_self_profile_response", "self_profile_response_too_large", "unexpected_error",
    "ticket_invalid", "ticket_lack", "ticket_needed", "captcha_invalid", "captcha_required",
    "captcha_unavailable", "captcha_response_invalid", "captcha_not_verified",
    "captcha_not_required", "verification_required", "identity_mismatch",
    "account_session_missing", "account_expired", "profile_invalid", "token_identity_invalid",
    "profile_identity_invalid", "string_identity_conflict", "numeric_identity_invalid",
    "numeric_identity_conflict", "refresh_identity_conflict",
})
_错误类型 = frozenset({
    "知乎账号错误", "LoginError", "SessionBootstrapError", "FingerprintBootstrapError", "PermissionError",
    "ValueError", "TypeError", "RuntimeError", "OSError", "TimeoutError", "KeyError", "AttributeError",
    "NameError", "ImportError", "ModuleNotFoundError",
})


def _数字诊断(value, *, http=False):
    if not http and isinstance(value, str):
        digits = value[1:] if value.startswith("-") else value
        value = int(value) if digits.isascii() and digits.isdecimal() and 1 <= len(digits) <= 12 else None
    if type(value) is not int:
        return None
    return value if (100 <= value <= 599 if http else abs(value) < 10 ** 12) else None


def _错误诊断(error):
    stage = getattr(error, "protocol_stage", "")
    cause = getattr(error, "protocol_reason", "")
    root = getattr(error, "source_error_type", "") or type(error).__name__
    return {
        "stage": stage if type(stage) is str and stage in _协议阶段 else "unknown",
        "cause": cause if type(cause) is str and cause in _协议原因 else "unknown",
        "http_status": _数字诊断(getattr(error, "http_status", None), http=True),
        "error_code": _数字诊断(getattr(error, "error_code", None)),
        "business_status": _数字诊断(getattr(error, "business_status", None)),
        "error_type": root if type(root) is str and root in _错误类型 else "Error",
    }


class _账号响应错误(RuntimeError):
    category = "invalid_response"
    protocol_stage = "account"
    protocol_reason = "invalid_response"

    def __init__(self):
        super().__init__("知乎账号响应未通过校验")


def _尝试编号(value, *, allow_empty=False):
    if (not isinstance(value, str) or len(value) > 128 or
            (not value and not allow_empty) or
            any(ord(char) < 33 or ord(char) > 126 for char in value)):
        raise ValueError("invalid_attempt")
    return value


def _验证图数据(value):
    if not isinstance(value, str) or len(value) > 1_400_000:
        raise _账号响应错误()
    if not value:
        return ""
    match = re.fullmatch(r"data:image/(png|jpeg|gif|webp);base64,([A-Za-z0-9+/]+={0,2})", value)
    if match is None:
        raise _账号响应错误()
    try:
        raw = base64.b64decode(match[2], validate=True)
    except ValueError:
        raise _账号响应错误() from None
    if not 1 <= len(raw) <= 1024 * 1024:
        raise _账号响应错误()
    kind = match[1]
    signatures = {
        "png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
        "jpeg": raw.startswith(b"\xff\xd8\xff"),
        "gif": raw.startswith((b"GIF87a", b"GIF89a")),
        "webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP",
    }
    if not signatures[kind]:
        raise _账号响应错误()
    return value


def _登录尝试结果(result, *, expected="", challenge=False, image_failed=False):
    if not isinstance(result, dict):
        raise _账号响应错误()
    attempt = result.get("attempt_id")
    try:
        _尝试编号(attempt)
    except ValueError:
        raise _账号响应错误() from None
    if expected and attempt != expected:
        raise _账号响应错误()
    expires = result.get("expires_in", 300)
    if type(expires) is not int or not 1 <= expires <= 300:
        raise _账号响应错误()
    required = result.get("captcha_required", False)
    if type(required) is not bool or (challenge and not required):
        raise _账号响应错误()
    public = {"ok": True, "attempt_id": attempt, "expires_in": expires}
    if required:
        image = _验证图数据(result.get("captcha_image", ""))
        if not image and not image_failed:
            raise _账号响应错误()
        public.update(captcha_required=True, captcha_image=image)
        if "sms_sent" in result:
            if type(result["sms_sent"]) is not bool:
                raise _账号响应错误()
            public["sms_sent"] = result["sms_sent"]
    else:
        if "sms_sent" in result and result["sms_sent"] is not True:
            raise _账号响应错误()
        public["sms_sent"] = True
    return public


class 知乎账号后台:
    def __init__(self, backend):
        self.backend = backend
        self.stopped = False

    def _环境(self, request: web.Request):
        backend = self.backend
        if not backend._请求已授权(request):
            raise PermissionError('session_required')
        state = backend._晋江操作上下文(request)
        if not state['appid'] or str(request.get('机器人AppID') or '') != state['appid']:
            raise ValueError('appid_required')
        state['owner'] = hashlib.sha256((state['session'] + "\x1f" + state['appid']).encode('utf-8')).hexdigest()
        def valid():
            return not self.stopped and backend._晋江操作仍有效(state)
        return state, valid

    def _错误(self, error: BaseException, action: str = "summary", *, challenge=None):
        reason = getattr(error, 'category', None) or getattr(error, 'reason', None)
        reason = reason if type(reason) is str else ''
        diagnostic = _错误诊断(error)
        if isinstance(error, PermissionError):
            if error.args == ('session_required',):
                return _JSON({'ok': False, 'reason': 'session_required', 'error': '请先登录控制台'}, 401)
            return _JSON({'ok': False, 'reason': 'stale_operation', 'error': '登录或机器人状态已变化，请重新操作'}, 409)
        if isinstance(error, (ValueError, TypeError)) and not reason:
            return _JSON({'ok': False, 'reason': 'invalid_input', 'error': '账号或操作参数无效，请检查后重试'}, 400)
        messages = {
            'database_required': '数据库不可用，知乎账号未保存',
            'database_unavailable': '数据库不可用，知乎账号未保存',
            'captcha_required': '本次登录需要图形验证，请在此窗口完成后手动重试',
            'verification_required': '本次登录需要安全验证，请完成同一登录会话要求的验证后重试',
            'ticket_invalid': '本次登录的图形验证票据无效，请刷新验证图并手动验证',
            'ticket_lack': '本次登录缺少图形验证票据，请获取验证图并手动验证',
            'ticket_needed': '本次登录需要图形验证，请获取验证图并手动验证',
            'captcha_invalid': '图形验证码错误或已过期，请刷新验证图后重试',
            'captcha_unavailable': '验证图暂未取得，请手动刷新验证图后重试',
            'captcha_response_invalid': '验证图返回格式异常，请手动刷新后重试',
            'captcha_not_verified': '请先完成本次登录的图形验证，再手动重试',
            'captcha_get_failed': '验证图片获取失败，请手动刷新图片后重试',
            'captcha_session_unavailable': '知乎拒绝了本次请求，且同一会话未提供文字验证图；请稍后重新发起操作',
            'invalid_response': '知乎返回格式异常，本次操作未完成',
            'login_required': '知乎登录已失效，请重新登录',
            'access_token_expired': '知乎登录已失效，请重新登录',
            'credential_invalid': '知乎登录已失效，请重新登录',
            'sms_cooldown': '验证码发送间隔至少60秒，请稍后重试',
            'rate_limited': '知乎请求较多，请稍后重试',
            'invalid_input': '账号或操作参数无效，请检查后重试',
            'stale_operation': '登录或机器人状态已变化，请重新操作',
            'save_conflict': '账号状态已更新，请刷新后重试',
            'attempt_expired': '验证码登录已过期，请重新发送',
            'not_logged_in': '请先登录知乎账号',
            'identity_mismatch': '账号身份未确认，请重新登录',
            'state_invalid': '账号状态无效，请重新登录',
        }
        public_reason = reason if type(reason) is str and reason in messages else 'operation_failed'
        cause = diagnostic['cause']
        if reason in {'sms_failed', 'login_failed', 'refresh_failed', 'captcha_get_failed', 'captcha_verify_failed'}:
            if getattr(error, 'login_reason', '') == 'session_initialization_failed':
                public_reason = 'session_initialization_failed'
            elif cause in {'rate_limited'}:
                public_reason = 'rate_limited'
            elif cause in {'ticket_invalid', 'ticket_lack', 'ticket_needed', 'captcha_invalid',
                           'captcha_unavailable', 'captcha_response_invalid', 'captcha_not_verified',
                           'captcha_not_required', 'verification_required'}:
                public_reason = cause
            elif cause in {'network_error', 'self_profile_network_error'}:
                public_reason = 'network_error'
            elif cause in {'service_rejected', 'http_error', 'access_denied', 'illegal_request',
                           'interface_forbidden', 'risk_control', 'login_required', 'self_profile_http_error', 'self_profile_api_error'}:
                public_reason = 'service_rejected'
            elif cause in {'invalid_response', 'invalid_transport_response', 'invalid_session_response',
                           'invalid_self_profile_response', 'response_too_large', 'self_profile_response_too_large', 'api_error'}:
                public_reason = 'invalid_response'
        ticket_stage = diagnostic['stage'] in {
            'auth_digits', 'sms_digits', 'sign_in', 'captcha_check', 'captcha_get', 'captcha_verify',
        } or (diagnostic['stage'] == 'account' and cause == 'service_rejected')
        initialization_failed = (
            reason == 'session_initialization_failed' or cause == 'session_initialization_failed' or
            getattr(error, 'login_reason', '') == 'session_initialization_failed'
        )
        if initialization_failed:
            public_reason = 'session_initialization_failed'
        if (action in {'sms', 'login', 'captcha', 'captcha_verify'} and ticket_stage
                and not initialization_failed and public_reason != 'captcha_session_unavailable'):
            public_reason = {
                120001: "ticket_invalid", 120002: "ticket_lack", 120005: "verification_required",
            }.get(diagnostic['error_code'], public_reason)
        messages.update({
            'session_initialization_failed': '登录初始化未完成，验证码尚未发送，请稍后重试' if action == 'sms' else '登录初始化未完成，请稍后重试',
            'network_error': '连接知乎失败，操作结果未确认，请稍后重试',
            'service_rejected': '知乎暂未接受本次请求，请稍后重试',
            'invalid_response': '知乎返回格式异常，本次操作未完成',
            'operation_failed': '知乎账号操作未完成，请稍后重试',
        })
        operation = action if type(action) is str and action in {'summary', 'sms', 'login', 'refresh', 'delete', 'enabled', 'captcha', 'captcha_verify'} else 'unknown'
        self.backend.logger.warning(
            '知乎账号后台失败：操作=%s，阶段=%s，原因=%s，底层分类=%s，HTTP状态=%s，业务码=%s，业务状态=%s，错误类型=%s',
            operation, diagnostic['stage'], public_reason, cause,
            diagnostic['http_status'] if diagnostic['http_status'] is not None else 'none',
            diagnostic['error_code'] if diagnostic['error_code'] is not None else 'none',
            diagnostic['business_status'] if diagnostic['business_status'] is not None else 'none',
            diagnostic['error_type'],
        )
        public = {'ok': False, 'reason': public_reason, 'error': messages[public_reason]}
        if challenge is not None:
            public.update({key: challenge[key] for key in (
                'attempt_id', 'expires_in', 'captcha_required', 'captcha_image', 'sms_sent',
            ) if key in challenge})
        return _JSON(public, 409)

    def _登录尝试响应(self, result, marker, *, action, expected="", challenge=False):
        from 功能文件.管理功能.小说功能.小说 import 知乎小说
        error = result.get('_captcha_error') if isinstance(result, dict) else None
        if error is not None and (
                not isinstance(error, 知乎小说.知乎账号错误)
                or error.category not in {'captcha_get_failed', 'captcha_response_invalid'}):
            raise _账号响应错误()
        public = _登录尝试结果(result, expected=expected, challenge=challenge, image_failed=error is not None)
        marker['attempt'] = public['attempt_id']
        marker['expires'] = min(marker['expires'], time.monotonic() + public['expires_in'])
        if error is not None:
            if public.get('captcha_required') is not True:
                raise _账号响应错误()
            return self._错误(error, action, challenge=public)
        return _JSON(public)

    async def summary(self, request):
        try:
            state, valid = self._环境(request)
            from 功能文件.管理功能.小说功能.小说 import 知乎小说
            data = await 知乎小说.获取知乎账号摘要(state['config'])
            if not valid():
                raise PermissionError()
            return _JSON(_摘要(data, self.backend._数据库会话可用(state['config'])))
        except Exception as error:
            return self._错误(error)

    async def mutation(self, request, action):
        state = None
        try:
            state, valid = self._环境(request)
            if not self.backend._请求来自同源(request):
                return _JSON({'ok': False, 'error': '请求来源无效'}, 403)
            if not self.backend._数据库会话可用(state['config']):
                return _JSON({'ok': False, 'error': '请先配置 MySQL，知乎账号未保存'}, 409)
            data = await _读取JSON(request)
            if 'appid' in data and data['appid'] != state['appid']:
                raise ValueError()
            allowed = {
                'sms': {'appid', 'phone', 'attempt_id', 'operation_id', 'relogin_uid'},
                'login': {'appid', 'method', 'username', 'password', 'code', 'attempt_id', 'operation_id', 'relogin_uid'},
                'captcha': {'appid', 'attempt_id', 'operation_id'},
                'captcha_verify': {'appid', 'attempt_id', 'operation_id', 'input_text'},
                'cancel': {'appid', 'attempt_id', 'operation_id'},
                'refresh': {'appid'}, 'delete': {'appid', 'revision'}, 'enabled': {'appid', 'enabled'},
            }.get(action)
            if allowed is None or set(data) - allowed:
                raise ValueError()
            relogin_uid = data.get('relogin_uid', '')
            if (type(relogin_uid) is not str or len(relogin_uid.encode('utf-8')) > 512
                    or (relogin_uid and not relogin_uid.strip())):
                raise ValueError()
            from 功能文件.管理功能.小说功能.小说 import 知乎小说
            _清理操作()
            operation = data.get('operation_id', '')
            scope = (state['owner'], state['appid'])
            original_valid = valid
            if action in {'sms', 'login', 'cancel', 'captcha', 'captcha_verify'}:
                if not isinstance(operation, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}', operation):
                    raise ValueError()
                attempt = _尝试编号(data.get('attempt_id', ''), allow_empty=action not in {'captcha', 'captcha_verify'})
                token_key = (*scope, operation)
                if action == 'cancel':
                    _取消墓碑[token_key] = {'expires': time.monotonic() + 300}
                    current = _登录操作.get(scope)
                    if current is not None and current.get('operation') != operation:
                        return _JSON({'ok': True})
                    if current is not None:
                        _登录操作.pop(scope, None)
                    await 知乎小说.取消知乎登录(state['config'], 所有者=state['owner'], 尝试ID=attempt, 授权校验=original_valid)
                    return _JSON({'ok': True})
                if token_key in _取消墓碑:
                    raise PermissionError()
                previous = _登录操作.get(scope)
                if attempt and (not isinstance(previous, dict) or previous.get('attempt') != attempt
                                or previous.get('operation') != operation):
                    raise PermissionError()
                marker = {'operation': operation, 'expires': time.monotonic() + 300}
                if action in {'sms', 'login'}:
                    if attempt and previous.get('relogin_uid', '') != relogin_uid:
                        raise PermissionError()
                    marker['relogin_uid'] = relogin_uid
                if attempt:
                    marker['attempt'] = attempt
                    marker['expires'] = min(marker['expires'], previous['expires'])
                    if action not in {'sms', 'login'}:
                        marker['relogin_uid'] = previous.get('relogin_uid', '')
                _登录操作[scope] = marker
                valid = lambda: original_valid() and marker['expires'] > time.monotonic() and _登录操作.get(scope) is marker and token_key not in _取消墓碑
            if not valid():
                raise PermissionError()
            if action == 'sms':
                phone = data.get('phone')
                if not isinstance(phone, str) or not re.fullmatch(r'[0-9]{11}', phone):
                    raise ValueError()
                result = await 知乎小说.发送知乎验证码(state['config'], phone, 尝试ID=attempt, 所有者=state['owner'], 授权校验=valid, 重登录UID=relogin_uid)
                if not valid():
                    raise PermissionError()
                return self._登录尝试响应(result, marker, action=action, expected=attempt)
            if action == 'captcha':
                result = await 知乎小说.获取知乎登录验证图(state['config'], attempt, 所有者=state['owner'], 授权校验=valid)
                if not valid():
                    raise PermissionError()
                return self._登录尝试响应(result, marker, action=action, expected=attempt, challenge=True)
            if action == 'captcha_verify':
                text = data.get('input_text')
                if not isinstance(text, str) or not 1 <= len(text) <= 128 or any(ord(char) < 32 or ord(char) == 127 for char in text):
                    raise ValueError()
                result = await 知乎小说.校验知乎登录验证图(state['config'], attempt, text, 所有者=state['owner'], 授权校验=valid)
                if not valid():
                    raise PermissionError()
                if (not isinstance(result, dict) or type(result.get('verified')) is not bool or
                        result.get('attempt_id') != attempt):
                    raise _账号响应错误()
                public = {'ok': True, 'verified': result['verified'], 'attempt_id': attempt}
                if not result['verified']:
                    public.update(reason='captcha_invalid', error='图形验证码错误或已过期，请刷新验证图后重试')
                return _JSON(public)
            if action == 'login':
                if set(data) - {'appid', 'method', 'username', 'password', 'code', 'attempt_id', 'operation_id', 'relogin_uid'}:
                    raise ValueError()
                method, username = data.get('method'), data.get('username')
                password, code, attempt = data.get('password', ''), data.get('code', ''), data.get('attempt_id', '')
                if (method not in {'sms', 'password'} or not isinstance(username, str) or not 0 < len(username) <= 128
                        or not isinstance(password, str) or len(password) > 4096 or not isinstance(code, str) or len(code) > 16
                        or not isinstance(attempt, str) or len(attempt) > 128):
                    raise ValueError()
                if method == 'sms' and (not re.fullmatch(r'[0-9]{11}', username) or not re.fullmatch(r'[0-9]{4,16}', code) or not attempt):
                    raise ValueError()
                if method == 'password' and not password:
                    raise ValueError()
                result = await 知乎小说.登录知乎账号(state['config'], method, username, 密码=password, 验证码=code, 尝试ID=attempt, 所有者=state['owner'], 授权校验=valid, 重登录UID=relogin_uid)
                if not valid():
                    raise PermissionError()
                if isinstance(result, dict) and result.get('captcha_required') is True:
                    return self._登录尝试响应(result, marker, action=action, expected=attempt, challenge=True)
                if (not isinstance(result, dict) or result.get('logged_in') is not True or
                        (result.get('captcha_required') is not None and result.get('captcha_required') is not False)):
                    raise _账号响应错误()
            elif action == 'refresh':
                if set(data) - {'appid'}:
                    raise ValueError()
                result = await 知乎小说.刷新知乎账号(state['config'], 授权校验=valid)
            elif action == 'delete':
                revision = data.get('revision')
                if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{64}', revision):
                    raise ValueError()
                result = await 知乎小说.删除知乎账号(state['config'], 期望版本=revision, 授权校验=valid)
            elif action == 'enabled':
                if type(data.get('enabled')) is not bool:
                    raise ValueError()
                result = await 知乎小说.设置知乎账号启用(state['config'], data['enabled'], 授权校验=valid)
            else:
                raise ValueError()
            if not valid():
                raise PermissionError()
            return _JSON(_摘要(result, True))
        except asyncio.CancelledError:
            if state is not None:
                state['cancelled'] = True
            raise
        except Exception as error:
            return self._错误(error, action)

    async def close(self, app):
        self.stopped = True


def 注册路由(app: web.Application, backend) -> None:
    handler = 知乎账号后台(backend)
    app.router.add_get('/api/zhihu-auth', handler.summary)
    async def sms(request): return await handler.mutation(request, 'sms')
    async def login(request): return await handler.mutation(request, 'login')
    async def cancel(request): return await handler.mutation(request, 'cancel')
    async def captcha(request): return await handler.mutation(request, 'captcha')
    async def captcha_verify(request): return await handler.mutation(request, 'captcha_verify')
    async def refresh(request): return await handler.mutation(request, 'refresh')
    async def delete(request): return await handler.mutation(request, 'delete')
    async def enabled(request): return await handler.mutation(request, 'enabled')
    app.router.add_post('/api/zhihu-auth/sms', sms)
    app.router.add_post('/api/zhihu-auth/login', login)
    app.router.add_delete('/api/zhihu-auth/login', cancel)
    app.router.add_post('/api/zhihu-auth/captcha', captcha)
    app.router.add_post('/api/zhihu-auth/captcha/verify', captcha_verify)
    app.router.add_post('/api/zhihu-auth/refresh', refresh)
    app.router.add_delete('/api/zhihu-auth', delete)
    app.router.add_patch('/api/zhihu-auth', enabled)
    app.on_shutdown.append(handler.close)
