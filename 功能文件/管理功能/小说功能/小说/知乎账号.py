"""按机器人与数据库隔离的知乎 App 账号，会员核验只接受官方自账号结果。"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import time
import threading
import uuid
from functools import wraps
from typing import Any, Callable

from 功能文件.管理功能.基础功能.运行状态数据库 import (
    已配置运行状态数据库, 获取数据库配置, 读取运行状态值, 比较并更新运行状态值,
)
from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用
from ._知乎协议 import ZhihuClient, AccountSession, format_login_phone

_平台同步调用 = 创建平台同步调用("ZHIHU", max_workers=1)
_命名空间, _状态键 = "zhihu_auth", "account"
_不存在 = "\x1e__zhihu_account_absent__\x1e"
_锁表 = globals().get("_锁表", {})
_客户端表 = globals().get("_客户端表", {})
_短会话 = globals().get("_短会话", {})
_操作代次 = globals().get("_操作代次", {})
_已知原值 = globals().get("_已知原值", {})
_发码冷却 = globals().get("_发码冷却", {})
_发码锁 = globals().get("_发码锁") or threading.Lock()
_会员缓存 = globals().get("_会员缓存", {})
_在途操作 = globals().get("_在途操作", set())
_服务运行 = globals().get("_服务运行", False)
_服务代次 = globals().get("_服务代次", object())
_停止句柄 = globals().get("_停止句柄")
_等待启动 = globals().get("_等待启动", False)


def 启动知乎账号服务() -> None:
    global _服务运行, _服务代次, _等待启动
    if _停止句柄 is not None and not _停止句柄.done():
        _等待启动 = True
        return
    if not _服务运行:
        _服务代次 = object()
    _服务运行 = True


def _账号操作(function):
    @wraps(function)
    async def run(*args, **kwargs):
        if not _服务运行:
            raise 知乎账号错误("stale_operation")
        task = asyncio.current_task()
        _在途操作.add(task)
        try:
            return await function(*args, **kwargs)
        finally:
            _在途操作.discard(task)
    return run


def _账号读取(function):
    @wraps(function)
    async def run(*args, **kwargs):
        if not _服务运行:
            return None
        task = asyncio.current_task()
        already = task in _在途操作
        _在途操作.add(task)
        try:
            return await function(*args, **kwargs)
        finally:
            if not already:
                _在途操作.discard(task)
    return run


class 知乎账号错误(ValueError):
    def __init__(self, category: str):
        self.category = category
        super().__init__({
            "invalid_scope": "请先选择机器人", "database_required": "请先配置数据库",
            "invalid_input": "账号参数无效", "stale_operation": "账号操作已结束，请重新操作",
            "state_invalid": "账号状态无效，请重新登录", "login_failed": "知乎登录未完成，请检查后重试",
            "sms_cooldown": "验证码发送过于频繁，请稍后重试", "sms_failed": "验证码发送未完成，请稍后重试", "refresh_failed": "账号刷新未完成，请稍后重试",
            "identity_mismatch": "账号身份未确认，请重新登录", "not_logged_in": "请先登录知乎账号",
            "save_conflict": "账号状态已更新，请刷新后重试", "attempt_expired": "验证码登录已过期，请重新发送",
        }.get(category, "知乎账号操作未完成，请稍后重试"))


def _作用域(配置: Any) -> dict[str, Any]:
    # 必须由调用方明确提供 AppID，不借用 ContextVar 或首个机器人。
    appid = 配置.get("__mantou_bot_appid__") if isinstance(配置, dict) else getattr(配置, "机器人AppID", None)
    if not isinstance(appid, str) or not re.fullmatch(r"[0-9]{4,32}", appid):
        raise 知乎账号错误("invalid_scope")
    if not 已配置运行状态数据库(配置):
        raise 知乎账号错误("database_required")
    db = 获取数据库配置(配置)
    fingerprint = hashlib.sha256(json.dumps(db, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    # 在线程开始前固定连接参数，配置切换不能把旧操作写进新数据库。
    names = {"host": "database_host", "port": "database_port", "user": "database_user",
             "password": "database_password", "database": "database_name", "ssl_mode": "database_ssl_mode",
             "ssl_ca": "database_ssl_ca", "connect_timeout": "database_connect_timeout"}
    fixed = {"__mantou_bot_appid__": appid, "database_settings": {names[k]: v for k, v in db.items() if k in names}}
    return {"appid": appid, "database_key": fingerprint, "key": (fingerprint, appid), "config": fixed}


def _同作用域(配置: Any, 绑定: dict) -> bool:
    try:
        return _作用域(配置)["key"] == 绑定["key"]
    except Exception:
        return False


def _锁(绑定: dict) -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    item = _锁表.get(绑定["key"])
    if item is None or item[0] is not loop:
        item = _锁表[绑定["key"]] = (loop, asyncio.Lock())
    return item[1]


def _校验授权(授权校验: Callable[[], bool] | None) -> None:
    if not _服务运行 or not callable(授权校验) or 授权校验() is not True:
        raise PermissionError("账号操作会话已结束")


def _所有者(值: str) -> str:
    if not isinstance(值, str) or not 0 < len(值) <= 2048:
        raise 知乎账号错误("invalid_input")
    return hashlib.sha256(值.encode()).hexdigest()


def _新操作(绑定: dict, owner: str = "") -> object:
    token = object()
    _操作代次[绑定["key"]] = (token, owner)
    return token


def _仍有效(配置: Any, 绑定: dict, token: object, 授权校验) -> bool:
    item = _操作代次.get(绑定["key"])
    return bool(_服务运行 and item and item[0] is token and _同作用域(配置, 绑定) and callable(授权校验) and 授权校验() is True)


def _要求有效(配置, 绑定, token, 授权校验):
    if not _仍有效(配置, 绑定, token, 授权校验):
        raise 知乎账号错误("stale_operation")


async def _收集调用(function, /, *args, **kwargs):
    try:
        return True, await _平台同步调用(function, *args, **kwargs)
    except BaseException as exc:
        return False, exc


async def _调用(function, /, *args, **kwargs):
    # 已发送的同步网络/数据库工作必须收尾，取消后不得再使用其结果。
    # 线程异常先收集为结果，避免取消的 shield 另行打印异常及上下文。
    task = asyncio.create_task(_收集调用(function, *args, **kwargs))
    try:
        ok, value = await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
        task.result()
        raise
    if not ok:
        raise value
    return value


def _读原值(绑定: dict) -> str | None:
    value = 读取运行状态值(绑定["config"], _命名空间, _状态键, _不存在)
    return None if value == _不存在 else value


def _解析状态(raw: str | None) -> dict:
    if raw is None:
        return {"version": 1, "generation": "", "account": None, "name": "", "updated_at": 0}
    try:
        state = json.loads(raw)
        if not isinstance(state, dict) or state.get("version") != 1 or not isinstance(state.get("generation"), str):
            raise ValueError()
        account = state.get("account")
        if account is not None:
            if not isinstance(account, dict):
                raise ValueError()
            _账号字段(AccountSession(**account))
        return state
    except Exception:
        raise 知乎账号错误("state_invalid") from None


async def _读状态(绑定: dict) -> tuple[str | None, dict]:
    raw = await _调用(_读原值, 绑定)
    state = _解析状态(raw)
    if not _服务运行:
        return raw, state
    if _已知原值.get(绑定["key"], _不存在) != raw:
        _会员缓存.pop(绑定["key"], None)
        _客户端表.pop(绑定["key"], None)
    _已知原值[绑定["key"]] = raw
    return raw, state


def _账号字段(account: AccountSession) -> dict:
    # 不保存密码、短信验证码、完整响应或设备指纹。
    values = {name: getattr(account, name) for name in (
        "access_token", "refresh_token", "expires_in", "received_at", "verification_present", "uid", "user_id")}
    values["cookies"] = dict(account.cookies)
    if not isinstance(values["uid"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", values["uid"]):
        raise 知乎账号错误("identity_mismatch")
    numeric = values["user_id"]
    if numeric is not None and (type(numeric) is not int or numeric <= 0):
        raise 知乎账号错误("identity_mismatch")
    return values


def _新客户端() -> ZhihuClient:
    return ZhihuClient(timeout=15, restore_attempts=1)


def _取得客户端(绑定: dict, raw: str | None, state: dict) -> ZhihuClient | None:
    account = state.get("account")
    if not isinstance(account, dict):
        return None
    item = _客户端表.get(绑定["key"])
    if item and item["raw"] == raw:
        return item["client"]
    client = _新客户端()
    client.install_account_session(AccountSession(**account))
    if len(_客户端表) >= 128:
        _客户端表.pop(next(iter(_客户端表)))
    _客户端表[绑定["key"]] = {"raw": raw, "client": client}
    return client


def _核验资料(client: ZhihuClient, profile: dict) -> dict:
    account = client.account_session
    if account is None or account.is_expired() is True or not isinstance(profile, dict):
        raise 知乎账号错误("identity_mismatch")
    fields = _账号字段(account)
    identity = profile.get("id")
    if not isinstance(identity, str) or fields["uid"].casefold() != identity.casefold():
        raise 知乎账号错误("identity_mismatch")
    numeric = profile.get("uid")
    if fields["user_id"] is not None and numeric is not None:
        if type(numeric) is not int or numeric != fields["user_id"]:
            raise 知乎账号错误("identity_mismatch")
    vip = profile.get("vip_info")
    confirmed = vip.get("is_vip") if isinstance(vip, dict) else None
    # 缺失/数字/字符串不能冒充已确认会员，也不借用 kvip_info。
    is_vip = confirmed if type(confirmed) is bool else None
    name = profile.get("name")
    return {"uid": fields["uid"], "user_id": fields["user_id"], "is_vip": is_vip,
            "name": name[:128] if isinstance(name, str) else ""}


async def _提交(配置, 绑定, token, 授权校验, old: str | None, state: dict) -> str:
    new = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(new.encode("utf-8")) > 60000:
        raise 知乎账号错误("state_invalid")
    def write():
        _要求有效(配置, 绑定, token, 授权校验)
        return 比较并更新运行状态值(绑定["config"], _命名空间, {_状态键: old}, {_状态键: new})
    task = asyncio.create_task(_收集调用(write))
    cancelled = False
    try:
        ok, result = await asyncio.shield(task)
        if not ok:
            raise result
    except asyncio.CancelledError:
        cancelled = True
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        ok, result = task.result()
        if not ok:
            result = False
    if result and (cancelled or not _仍有效(配置, 绑定, token, 授权校验)):
        # 取消可能发生在数据库提交中；只回滚本次仍匹配的新值，不能覆盖其他操作。
        def restore():
            return 比较并更新运行状态值(绑定["config"], _命名空间, {_状态键: new},
                                 {} if old is None else {_状态键: old}, 删除=[_状态键] if old is None else [])
        await _调用(restore)
        result = False
    if cancelled:
        raise asyncio.CancelledError()
    if not result:
        raise 知乎账号错误("save_conflict")
    _要求有效(配置, 绑定, token, 授权校验)
    _已知原值[绑定["key"]] = new
    _客户端表.pop(绑定["key"], None)
    _会员缓存.pop(绑定["key"], None)
    return new


def _清短会话(绑定: dict, owner: str | None = None, attempt: str = "") -> None:
    now = time.monotonic()
    for key, item in list(_短会话.items()):
        if item["expires"] <= now or (item["scope"] == 绑定["key"] and (owner is None or item["owner"] == owner) and (not attempt or key == attempt)):
            _短会话.pop(key, None)


def _缓存会员(绑定: dict, raw: str, state: dict, client, info: dict) -> dict:
    fingerprint = hashlib.sha256(json.dumps(_账号字段(client.account_session), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    lease = {**info, "raw": raw, "client": client, "generation": state["generation"], "account_fingerprint": fingerprint,
             "checked_at": time.monotonic(), "updated_at": int(time.time())}
    _会员缓存[绑定["key"]] = lease
    _客户端表[绑定["key"]] = {"raw": raw, "client": client}
    return lease


def _会员仍有效(绑定: dict, raw: str | None, client) -> bool:
    try:
        lease = _会员缓存.get(绑定["key"])
        account = client.account_session if client is not None else None
        fingerprint = hashlib.sha256(json.dumps(_账号字段(account), sort_keys=True, separators=(",", ":")).encode()).hexdigest() if account else ""
        return bool(_服务运行 and lease and lease["account_fingerprint"] == fingerprint and lease["raw"] == raw and lease["client"] is client and account is not None
                    and account.is_expired() is not True and 0 <= time.monotonic() - lease["checked_at"] < 60)
    except Exception:
        return False

def _摘要(绑定: dict | None, state: dict, raw: str | None) -> dict:
    fields = state.get("account")
    account = AccountSession(**fields) if isinstance(fields, dict) else None
    expired = account.is_expired() if account else False
    lease = _会员缓存.get(绑定["key"]) if 绑定 else None
    available = bool(lease and type(lease["is_vip"]) is bool and _会员仍有效(绑定, raw, lease["client"]))
    vip = lease["is_vip"] if available else None
    stamp = fields.get("received_at") if isinstance(fields, dict) else None
    lifetime = fields.get("expires_in") if isinstance(fields, dict) else None
    return {"configured": account is not None, "logged_in": account is not None and expired is not True,
            "user_id": account.user_id if account else None, "uid": account.uid if account else "",
            "name": state.get("name", ""), "username": state.get("name", ""),
            "vip_status": "vip" if vip is True else "non_vip" if vip is False else "unknown", "auth_status": "expired" if expired else "valid" if account else "empty",
            "vip": {"available": available, "is_vip": vip}, "is_vip": vip,
            "updated_at": state.get("updated_at", 0), "editable": 绑定 is not None,
            "expires_at": stamp + lifetime if stamp is not None and lifetime is not None else None}


async def 获取知乎账号摘要(配置: Any) -> dict:
    try:
        bound = _作用域(配置)
    except 知乎账号错误 as exc:
        if exc.category not in {"invalid_scope", "database_required"}:
            raise
        return _摘要(None, {"account": None}, None)
    raw, state = await _读状态(bound)
    if not _同作用域(配置, bound):
        raise 知乎账号错误("stale_operation")
    return _摘要(bound, state, raw)


@_账号操作
async def 发送知乎验证码(配置: Any, 手机号: str, 所有者: str = "", 授权校验=None) -> dict:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    if not isinstance(手机号, str) or not re.fullmatch(r"(?:1[3-9][0-9]{9}|\+[1-9][0-9]{6,18})", 手机号):
        raise 知乎账号错误("invalid_input")
    phone = format_login_phone(手机号); token = _新操作(bound, owner)
    async with _锁(bound):
        _要求有效(配置, bound, token, 授权校验)
        raw, _ = await _读状态(bound)
        client = _新客户端()
        def send():
            _要求有效(配置, bound, token, 授权校验)
            # 按管理员与机器人限流；发送结果未知或明确失败也不自动补发。
            with _发码锁:
                now = time.monotonic()
                cooldown_key = (owner, bound["appid"])
                if _发码冷却.get(cooldown_key, 0) > now:
                    raise 知乎账号错误("sms_cooldown")
                for key, deadline in list(_发码冷却.items()):
                    if deadline <= now:
                        _发码冷却.pop(key, None)
                if len(_发码冷却) >= 2048:
                    raise 知乎账号错误("sms_cooldown")
                _发码冷却[cooldown_key] = now + 60
            _要求有效(配置, bound, token, 授权校验)
            return client.request_auth_digits(phone)
        try:
            await _调用(send)
            _要求有效(配置, bound, token, 授权校验)
            if await _调用(_读原值, bound) != raw:
                raise 知乎账号错误("save_conflict")
            _要求有效(配置, bound, token, 授权校验)
            _清短会话(bound, owner)
            attempt = uuid.uuid4().hex
            if len(_短会话) >= 128:
                _短会话.pop(next(iter(_短会话)))
            _短会话[attempt] = {"scope": bound["key"], "owner": owner, "phone": phone,
                                "raw": raw, "client": client, "expires": time.monotonic() + 300}
            return {"attempt_id": attempt, "expires_in": 300}
        except asyncio.CancelledError:
            if _操作代次.get(bound["key"], (None,))[0] is token:
                _操作代次.pop(bound["key"], None)
            raise
        except 知乎账号错误:
            raise
        except Exception:
            raise 知乎账号错误("sms_failed") from None


@_账号操作
async def 登录知乎账号(配置: Any, 方法: str, 用户名: str, 密码: str = "", 验证码: str = "",
                   尝试ID: str = "", 所有者: str = "", 授权校验=None) -> dict:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    if 方法 not in {"sms", "password"} or not isinstance(用户名, str) or not 0 < len(用户名) <= 128:
        raise 知乎账号错误("invalid_input")
    if 方法 == "password" and (not isinstance(密码, str) or not 0 < len(密码) <= 4096):
        raise 知乎账号错误("invalid_input")
    if 方法 == "sms" and (not isinstance(验证码, str) or not re.fullmatch(r"[0-9]{4,8}", 验证码)):
        raise 知乎账号错误("invalid_input")
    token = _新操作(bound, owner)
    async with _锁(bound):
        _要求有效(配置, bound, token, 授权校验)
        raw, _ = await _读状态(bound)
        _清短会话(bound, attempt="__no_match__")
        if 方法 == "sms":
            attempt = _短会话.get(尝试ID)
            phone = format_login_phone(用户名)
            if not attempt or attempt["scope"] != bound["key"] or attempt["owner"] != owner or attempt["phone"] != phone or attempt["raw"] != raw:
                raise 知乎账号错误("attempt_expired")
            _短会话.pop(尝试ID, None)
            client = attempt["client"]
        else:
            client = _新客户端()
        def login():
            _要求有效(配置, bound, token, 授权校验)
            if 方法 == "sms":
                client.login_sms(phone, 验证码)
            else:
                client.login_password(用户名, 密码)
            _要求有效(配置, bound, token, 授权校验)
            return _核验资料(client, client.get_self_profile())
        try:
            info = await _调用(login)
            _要求有效(配置, bound, token, 授权校验)
            state = {"version": 1, "generation": uuid.uuid4().hex, "account": _账号字段(client.account_session),
                     "name": info["name"], "updated_at": int(time.time())}
            new = await _提交(配置, bound, token, 授权校验, raw, state)
            _缓存会员(bound, new, state, client, info)
            _清短会话(bound)
            return _摘要(bound, state, new)
        except asyncio.CancelledError:
            if _操作代次.get(bound["key"], (None,))[0] is token:
                _操作代次.pop(bound["key"], None)
            raise
        except 知乎账号错误:
            raise
        except Exception:
            raise 知乎账号错误("login_failed") from None


@_账号操作
async def 刷新知乎账号(配置: Any, 授权校验=None) -> dict:
    bound = _作用域(配置); _校验授权(授权校验); token = _新操作(bound)
    async with _锁(bound):
        _要求有效(配置, bound, token, 授权校验)
        raw, old = await _读状态(bound)
        if not old.get("account"):
            raise 知乎账号错误("not_logged_in")
        # 刷新使用独立客户端；失败、取消不能替换仍在使用的原 Token。
        client = _新客户端(); client.install_account_session(AccountSession(**old["account"]))
        def refresh():
            _要求有效(配置, bound, token, 授权校验)
            client.refresh_login()
            _要求有效(配置, bound, token, 授权校验)
            info = _核验资料(client, client.get_self_profile())
            if info["uid"].casefold() != old["account"]["uid"].casefold():
                raise 知乎账号错误("identity_mismatch")
            return info
        try:
            info = await _调用(refresh)
            _要求有效(配置, bound, token, 授权校验)
            state = {"version": 1, "generation": uuid.uuid4().hex, "account": _账号字段(client.account_session),
                     "name": info["name"], "updated_at": int(time.time())}
            new = await _提交(配置, bound, token, 授权校验, raw, state)
            _缓存会员(bound, new, state, client, info)
            _清短会话(bound)
            return _摘要(bound, state, new)
        except asyncio.CancelledError:
            raise
        except 知乎账号错误:
            raise
        except Exception:
            raise 知乎账号错误("refresh_failed") from None


@_账号操作
async def 删除知乎账号(配置: Any, 授权校验=None) -> dict:
    bound = _作用域(配置); _校验授权(授权校验); token = _新操作(bound)
    _清短会话(bound); _会员缓存.pop(bound["key"], None)
    async with _锁(bound):
        _要求有效(配置, bound, token, 授权校验)
        raw, _ = await _读状态(bound)
        state = {"version": 1, "generation": uuid.uuid4().hex, "account": None, "name": "", "updated_at": int(time.time())}
        new = await _提交(配置, bound, token, 授权校验, raw, state)
        return _摘要(bound, state, new)


async def 取消知乎登录(配置: Any, 所有者: str = "", 尝试ID: str = "", 授权校验=None) -> None:
    bound = _作用域(配置); owner = _所有者(所有者); _校验授权(授权校验)
    current = _操作代次.get(bound["key"])
    if current and current[1] == owner:
        _操作代次.pop(bound["key"], None)
    _清短会话(bound, owner, 尝试ID)
    # 等待已发送请求的受限收尾，旧结果的 guard 已先失效。
    async with _锁(bound):
        _校验授权(授权校验)
        if not _同作用域(配置, bound):
            raise 知乎账号错误("stale_operation")


@_账号读取
async def 获取知乎VIP登录态(配置: Any) -> dict | None:
    try:
        if not _服务运行:
            return None
        epoch = _服务代次
        bound = _作用域(配置)
        async with _锁(bound):
            raw, state = await _读状态(bound)
            if not _同作用域(配置, bound):
                return None
            client = _取得客户端(bound, raw, state)
            if client is None or client.account_session.is_expired() is True:
                _会员缓存.pop(bound["key"], None)
                return None
            if not _会员仍有效(bound, raw, client):
                try:
                    profile = await _调用(client.get_self_profile)
                    info = _核验资料(client, profile)
                except Exception:
                    _会员缓存.pop(bound["key"], None)
                    return None
                if not _同作用域(配置, bound) or await _调用(_读原值, bound) != raw:
                    _会员缓存.pop(bound["key"], None)
                    return None
                if not _服务运行 or _服务代次 is not epoch or not _同作用域(配置, bound):
                    return None
                _缓存会员(bound, raw, state, client, info)
            lease = _会员缓存[bound["key"]]
            if lease["is_vip"] is not True:
                return None
            identity = (bound["database_key"], bound["appid"], lease["uid"], lease["user_id"], state["generation"])
            def is_current():
                current = _会员缓存.get(bound["key"])
                return bool(_服务运行 and _服务代次 is epoch and _同作用域(配置, bound) and _已知原值.get(bound["key"]) == raw
                            and current and current["is_vip"] is True and current["generation"] == state["generation"]
                            and _会员仍有效(bound, raw, client))
            return {"client": client, "identity": identity, "is_vip": True, "is_current": is_current,
                    "appid": bound["appid"], "database_key": bound["database_key"], "uid": lease["uid"],
                    "user_id": lease["user_id"], "account_generation": state["generation"], "account_fingerprint": lease["account_fingerprint"]}
    except asyncio.CancelledError:
        raise
    except Exception:
        return None


async def 校验知乎VIP登录态(snapshot: dict, 配置: Any) -> bool:
    if not isinstance(snapshot, dict) or snapshot.get("is_vip") is not True:
        return False
    current = await 获取知乎VIP登录态(配置)
    return bool(current and current["identity"] == snapshot.get("identity") and current["client"] is snapshot.get("client")
                and callable(snapshot.get("is_current")) and snapshot["is_current"]())


async def 停止知乎账号服务() -> None:
    global _服务运行, _服务代次, _停止句柄, _等待启动
    current = asyncio.current_task()
    if _停止句柄 is not None and _停止句柄 is not current and not _停止句柄.done():
        pending = _停止句柄
        _等待启动 = False
        while not pending.done():
            try:
                await asyncio.shield(pending)
            except asyncio.CancelledError:
                continue
        return
    _停止句柄 = current
    _等待启动 = False
    _服务运行 = False
    _服务代次 = object()
    _操作代次.clear()
    _短会话.clear()
    _会员缓存.clear()
    tasks = [task for task in list(_在途操作) if task is not current and not task.done()]
    for task in tasks:
        task.cancel()
    if tasks:
        pending = asyncio.ensure_future(asyncio.gather(*tasks, return_exceptions=True))
        while not pending.done():
            try:
                await asyncio.shield(pending)
            except asyncio.CancelledError:
                continue
    _客户端表.clear()
    _已知原值.clear()
    _锁表.clear()
    _停止句柄 = None
    if _等待启动:
        _等待启动 = False
        _服务代次 = object()
        _服务运行 = True
