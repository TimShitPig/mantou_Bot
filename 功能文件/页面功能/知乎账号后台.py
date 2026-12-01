"""知乎账号后台：管理员、机器人、数据库和登录操作代次共同保护。"""
from __future__ import annotations

import asyncio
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


def _摘要(data: Any, editable: bool) -> dict:
    data = data if isinstance(data, dict) else {}
    result = {'ok': True, 'editable': editable, 'logged_in': data.get('logged_in') is True}
    for key in ('uid', 'user_id', 'username'):
        value = data.get(key)
        result[key] = str(value)[:256] if type(value) in (str, int) else ''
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
        state['owner'] = hashlib.sha256(state['session'].encode('utf-8')).hexdigest()
        def valid():
            return not self.stopped and backend._晋江操作仍有效(state)
        return state, valid

    def _错误(self, error: BaseException):
        reason = getattr(error, 'category', None) or getattr(error, 'reason', None)
        if isinstance(error, PermissionError):
            if error.args == ('session_required',):
                return _JSON({'ok': False, 'error': '请先登录控制台'}, 401)
            return _JSON({'ok': False, 'error': '登录或机器人状态已变化，请重新操作'}, 409)
        if isinstance(error, (ValueError, TypeError)) and not reason:
            return _JSON({'ok': False, 'error': '账号或操作参数无效，请检查后重试'}, 400)
        if reason in {'database_required', 'database_unavailable'}:
            message = '数据库不可用，知乎账号未保存'
        elif reason in {'captcha_required', 'verification_required', 'access_denied'}:
            message = '请先在官方知乎 App 完成安全验证后重试'
        elif reason in {'login_required', 'access_token_expired', 'credential_invalid'}:
            message = '知乎登录已失效，请重新登录'
        elif reason in {'sms_cooldown', 'rate_limited'}:
            message = '请求较多，请稍后重试'
        else:
            message = '知乎账号操作未完成，请检查账号后重试'
        self.backend.logger.warning('知乎账号后台失败：error_type=%s', type(error).__name__)
        return _JSON({'ok': False, 'error': message}, 409)

    async def summary(self, request):
        try:
            state, valid = self._环境(request)
            from 功能文件.管理功能.小说功能.小说 import 知乎账号
            data = await 知乎账号.获取知乎账号摘要(state['config'])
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
            from 功能文件.管理功能.小说功能.小说 import 知乎账号
            _清理操作()
            operation = data.get('operation_id', '')
            scope = (state['owner'], state['appid'])
            original_valid = valid
            if action in {'sms', 'login', 'cancel'}:
                if not isinstance(operation, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}', operation):
                    raise ValueError()
                token_key = (*scope, operation)
                if action == 'cancel':
                    _取消墓碑[token_key] = {'expires': time.monotonic() + 300}
                    if _登录操作.get(scope, {}).get('operation') == operation:
                        _登录操作.pop(scope, None)
                    attempt = data.get('attempt_id', '')
                    if not isinstance(attempt, str) or len(attempt) > 128:
                        raise ValueError()
                    await 知乎账号.取消知乎登录(state['config'], 所有者=state['owner'], 尝试ID=attempt, 授权校验=original_valid)
                    return _JSON({'ok': True})
                if token_key in _取消墓碑:
                    raise PermissionError()
                marker = {'operation': operation, 'expires': time.monotonic() + 300}
                _登录操作[scope] = marker
                valid = lambda: original_valid() and marker['expires'] > time.monotonic() and _登录操作.get(scope) is marker and token_key not in _取消墓碑
            if not valid():
                raise PermissionError()
            if action == 'sms':
                if set(data) - {'appid', 'phone', 'operation_id'}:
                    raise ValueError()
                phone = data.get('phone')
                if not isinstance(phone, str) or not re.fullmatch(r'[0-9]{11}', phone):
                    raise ValueError()
                result = await 知乎账号.发送知乎验证码(state['config'], phone, 所有者=state['owner'], 授权校验=valid)
                if not valid():
                    raise PermissionError()
                attempt = result.get('attempt_id') if isinstance(result, dict) else None
                if not isinstance(attempt, str) or not 1 <= len(attempt) <= 128:
                    raise ValueError()
                return _JSON({'ok': True, 'attempt_id': attempt, 'expires_in': 300})
            if action == 'login':
                if set(data) - {'appid', 'method', 'username', 'password', 'code', 'attempt_id', 'operation_id'}:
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
                result = await 知乎账号.登录知乎账号(state['config'], method, username, 密码=password, 验证码=code, 尝试ID=attempt, 所有者=state['owner'], 授权校验=valid)
            elif action == 'refresh':
                if set(data) - {'appid'}:
                    raise ValueError()
                result = await 知乎账号.刷新知乎账号(state['config'], 授权校验=valid)
            elif action == 'delete':
                if set(data) - {'appid'}:
                    raise ValueError()
                result = await 知乎账号.删除知乎账号(state['config'], 授权校验=valid)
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
            return self._错误(error)

    async def close(self, app):
        self.stopped = True


def 注册路由(app: web.Application, backend) -> None:
    handler = 知乎账号后台(backend)
    app.router.add_get('/api/zhihu-auth', handler.summary)
    async def sms(request): return await handler.mutation(request, 'sms')
    async def login(request): return await handler.mutation(request, 'login')
    async def cancel(request): return await handler.mutation(request, 'cancel')
    async def refresh(request): return await handler.mutation(request, 'refresh')
    async def delete(request): return await handler.mutation(request, 'delete')
    app.router.add_post('/api/zhihu-auth/sms', sms)
    app.router.add_post('/api/zhihu-auth/login', login)
    app.router.add_delete('/api/zhihu-auth/login', cancel)
    app.router.add_post('/api/zhihu-auth/refresh', refresh)
    app.router.add_delete('/api/zhihu-auth', delete)
    app.on_shutdown.append(handler.close)
