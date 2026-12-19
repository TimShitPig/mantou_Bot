"""QQ 官方 HTTP 实际发送的共享额度；不读取票据、不重放请求。"""
from __future__ import annotations

import asyncio
import hashlib
import inspect
import math
import re
import sys
import threading
import time
from collections import deque
from email.utils import parsedate_to_datetime
from functools import wraps

import aiohttp


# 数值逐项来自 bot.q.qq.com 的对应 API 页，单位为滚动秒。
# 未公布数值的素材、Token、gateway/bot 等只遵守真实响应冷却，不套用其他接口。
_接口规则 = {
    ("GET", "/users/@me"): (50, 1),
    ("GET", "/channels/{id}"): (50, 1),
    ("GET", "/guilds/{id}"): (50, 1),
    ("PUT", "/interactions/{id}"): (50, 1),
    ("POST", "/v2/generate_url_link"): (50, 1),
    ("POST", "/v2/groups/{id}/messages"): (100, 1),
    ("POST", "/v2/users/{id}/messages"): (100, 1),
    ("DELETE", "/v2/groups/{id}/messages/{message_id}"): (10, 1),
    ("DELETE", "/v2/users/{id}/messages/{message_id}"): (10, 1),
    ("POST", "/v2/groups/{id}/files"): (50, 1),
    ("POST", "/v2/users/{id}/files"): (50, 1),
    ("POST", "/v2/groups/{id}/upload_prepare"): (10, 1),
    ("POST", "/v2/users/{id}/upload_prepare"): (10, 1),
    ("POST", "/v2/groups/{id}/upload_part_finish"): (10, 1),
    ("POST", "/v2/users/{id}/upload_part_finish"): (10, 1),
    ("GET", "/v2/groups/{id}/info"): (30, 1),
    ("GET", "/v2/groups/{id}/announces"): (30, 1),
    ("GET", "/v2/users/{id}/info"): (10, 1),
    ("GET", "/v2/groups/{id}/bot_state"): (30, 60),
    ("GET", "/v2/groups/join_approval_strategy"): (60, 60),
    ("POST", "/v2/groups/join_approval_strategy"): (60, 60),
    ("PATCH", "/v2/groups/join_approval_strategy/{id}"): (60, 60),
    ("POST", "/v2/groups/join_approval_strategy/{id}/whitelist_users"): (60, 60),
    ("GET", "/v2/groups/{id}/members"): (60, 60),
    ("GET", "/v2/groups/{id}/members/{member_id}"): (30, 60),
    ("POST", "/v2/groups/{id}/batch_remove_members"): (30, 60),
    ("GET", "/v2/groups/{id}/member_blacklist"): (30, 60),
    ("POST", "/v2/groups/{id}/member_blacklist"): (60, 60),
    ("GET", "/v2/groups/{id}/restrict_chat_setting"): (30, 60),
    ("POST", "/v2/groups/{id}/restrict_chat_setting"): (60, 60),
}
_无数值端点 = {
    ("POST", "/v2/media-images/prepare"), ("POST", "/v2/media-images/complete"),
    ("POST", "/app/getAppAccessToken"), ("GET", "/gateway/bot"),
    ("POST", "/channels/{id}/messages"), ("POST", "/dms/{id}/messages"),
}
_主机 = frozenset({
    "api.sgroup.qq.com", "sandbox.api.sgroup.qq.com", "api.bot.qq.com", "bots.qq.com",
})
_槽位规则 = r"[^/]{1,8192}"
_路径规则 = tuple(
    (method, template, re.compile(
        re.escape(template).replace(r"\{id\}", _槽位规则)
        .replace(r"\{message_id\}", _槽位规则).replace(r"\{member_id\}", _槽位规则) + r"\Z",
    ))
    for method, template in (*_接口规则, *_无数值端点)
)
_状态 = globals().get("_状态")
if not isinstance(_状态, dict):
    _状态 = {"buckets": {}, "cooldowns": {}, "lock": threading.RLock()}
_安装句柄 = globals().get("_安装句柄")
# 热升级时此前核心请求没有完整计数，先保留一个旧资料窗口。
_旧窗口截止 = globals().get("_旧窗口截止", time.monotonic() + 60 if
    "功能文件.管理功能.基础功能.消息管理.消息记录" in sys.modules else 0.0)
_桶上限 = 8192


class QQ官方限流错误(RuntimeError):
    """请求尚未发送的本地拒绝；只携带固定文字和数字状态。"""
    status = 429
    http_status = 429
    reason = "rate_limited"
    request_submitted = False

    def __init__(self):
        super().__init__("QQ 官方接口请求较多，请稍后重试")


def _取规则(method, path):
    for verb, template, pattern in _路径规则:
        if method == verb and pattern.fullmatch(path):
            return template, _接口规则.get((verb, template))
    return "unpublished", None


def _官方地址(url):
    try:
        return (url.scheme == "https" and url.host in _主机 and url.port == 443
                and url.user is None and url.password is None and not url.fragment)
    except (ValueError, TypeError, AttributeError):
        return False


def _消息属性(kwargs):
    """只投影是否被动/是否直接发送，不保存正文或 FormData。"""
    body = kwargs.get("json")
    if not isinstance(body, dict):
        body = kwargs.get("data")
        if isinstance(body, aiohttp.FormData):
            body = {field[0].get("name"): field[2] for field in body._fields
                    if field[0].get("name") in {"msg_id", "event_id", "srv_send_msg"}}
    if not isinstance(body, dict):
        return False, True
    passive = any(isinstance(body.get(key), str) and bool(body[key].strip())
                  for key in ("msg_id", "event_id"))
    return passive, body.get("srv_send_msg", False) is not False


def _额度列表(method, template, path, passive, direct):
    rules = []
    base = _接口规则.get((method, template))
    if base:
        rules.append((method + " " + template, "", *base))
    parts = path.split("/")
    relation = hashlib.sha256((parts[3] if len(parts) > 3 else "").encode("utf-8")).hexdigest()
    group = template.startswith("/v2/groups/")
    user = template.startswith("/v2/users/")
    sends = method == "POST" and (template.endswith("/messages") or
                                  (template.endswith("/files") and direct))
    if (group or user) and sends and (template.endswith("/files") or not passive):
        kind = "group_active" if group else "user_active"
        # SDK 没有可信认证等级字段；使用官方未认证档，不猜已认证较高额度。
        rules.append((kind, "", 30, 60))
        if user:
            rules.append((kind + "_qps", "", 5, 1))
        rules.extend(((kind + "_relation", relation, 20, 60),
                      (kind + "_daily", relation, 1000, 86400)))
    if method == "POST" and template == "/channels/{id}/messages":
        channel = hashlib.sha256(parts[2].encode("utf-8")).hexdigest()
        rules.append(("channel_messages", channel, 5, 1))
        # 主动日额度可由频道管理员配置，不能从默认值推断当前实际配置。
    return rules


def _清理(now):
    buckets, cooldowns = _状态["buckets"], _状态["cooldowns"]
    for key, state in list(buckets.items()):
        events, window = state
        while events and events[0] <= now - window:
            events.popleft()
        if not events:
            buckets.pop(key, None)
    for key, until in list(cooldowns.items()):
        if until <= now:
            cooldowns.pop(key, None)


def _尝试领取(scope, endpoint, rules):
    """跨事件循环锁内只做检查和记账；所有限制一次取得，避免部分扣额。"""
    now = time.monotonic()
    with _状态["lock"]:
        buckets, cooldowns = _状态["buckets"], _状态["cooldowns"]
        wait = max(0.0, cooldowns.get((*scope, endpoint), 0.0) - now)
        if rules:
            wait = max(wait, _旧窗口截止 - now)
        wait = max(wait, _状态.get("overflow_until", 0.0) - now)
        needed = []
        for label, relation, limit, window in rules:
            key = (*scope, label, relation)
            state = buckets.get(key)
            if state is not None:
                events = state[0]
                while events and events[0] <= now - window:
                    events.popleft()
                if len(events) >= limit:
                    wait = max(wait, events[-limit] + window - now)
            needed.append((key, window))
        if wait > 0:
            return wait
        if len(buckets) + sum(key not in buckets for key, _ in needed) > _桶上限:
            _清理(now)
            if len(buckets) + sum(key not in buckets for key, _ in needed) > _桶上限:
                raise QQ官方限流错误()
        for key, window in needed:
            buckets.setdefault(key, (deque(), window))[0].append(now)
        return 0.0


def _冷却秒数(headers):
    raw = headers.get("Retry-After", "")
    if isinstance(raw, str) and len(raw) <= 128:
        try:
            seconds = float(raw)
            if math.isfinite(seconds) and seconds >= 0:
                return max(0.01, seconds)
        except ValueError:
            try:
                date = parsedate_to_datetime(raw)
                if date.tzinfo is not None:
                    return max(0.01, date.timestamp() - time.time())
            except (TypeError, ValueError, OverflowError):
                pass
    # 无有效官方等待头时采用本地一分钟保护；这不是宣称官方静态额度。
    return 60.0


def _记录冷却(scope, endpoint, headers):
    until = time.monotonic() + _冷却秒数(headers)
    with _状态["lock"]:
        _清理(time.monotonic())
        key = (*scope, endpoint)
        if key not in _状态["cooldowns"] and len(_状态["cooldowns"]) >= _桶上限:
            _状态["overflow_until"] = max(until, _状态.get("overflow_until", 0.0))
        else:
            _状态["cooldowns"][key] = max(until, _状态["cooldowns"].get(key, 0.0))


_好友链接端点 = "POST /v2/generate_url_link"


def 好友链接冷却中(appid: str) -> bool:
    """正式环境生成链接前只读现有冷却，不提前扣额。发送时仍由中间件检查。"""
    with _状态["lock"]:
        return _状态["cooldowns"].get(("production", appid, _好友链接端点), 0.0) > time.monotonic()


def _记录响应(scope, endpoint, response):
    # 分享链接的 HTTP400 也是已确认拒绝；暂缓后续显式生成，不重放本次 POST。
    # 这是本地防连发保护，不推断未公开业务码或官方恢复时间，也不提前读取响应。
    if response.status == 429 or (
            response.status == 400 and endpoint == _好友链接端点):
        _记录冷却(scope, endpoint, response.headers)
    if endpoint != "POST /app/getAppAccessToken" or not callable(getattr(response, "json", None)):
        return
    # Token 的100001也可能由HTTP200返回。等SDK自己调用json时只观察数字码，
    # 不提前读取/复制票据或响应体，不修改SDK的解码与鉴权逻辑。
    original_json = response.json
    observed = False

    @wraps(original_json)
    async def read_json(*args, **kwargs):
        nonlocal observed
        result = await original_json(*args, **kwargs)
        if not observed:
            observed = True
            code = result.get("code") if isinstance(result, dict) else None
            if ((type(code) is int and code == 100001) or
                    (type(code) is str and code == "100001")):
                _记录冷却(scope, endpoint, response.headers)
        return result

    response.json = read_json


def 当前限流句柄():
    return _安装句柄


def 限流句柄有效(句柄):
    """旧请求在退避或续期期间遇到停止、重载时不再发出。"""
    return 句柄 is _安装句柄 and (句柄 is None or 句柄["active"])


def 安装QQ官方限流():
    """覆盖已创建和未来会话；不改 AstrBot/SDK 文件，也不新建重试任务。"""
    global _安装句柄
    current = aiohttp.ClientSession._request
    if _安装句柄 and _安装句柄["active"] and current is _安装句柄["wrapper"]:
        return _安装句柄
    if "middlewares" not in inspect.signature(aiohttp.ClientSession.__init__).parameters:
        raise RuntimeError("QQ 官方共享限流需要支持请求中间件的 aiohttp")
    handle = {"active": True, "original": current, "wrapper": None}

    @wraps(current)
    async def request(session, method, str_or_url, **kwargs):
        if not handle["active"]:
            return await current(session, method, str_or_url, **kwargs)
        url = session._build_url(str_or_url)
        if not _官方地址(url):
            return await current(session, method, str_or_url, **kwargs)
        passive, direct = _消息属性(kwargs)
        token_body = kwargs.get("json")
        token_appid = token_body.get("appId") if isinstance(token_body, dict) else None

        async def limiter(req, send):
            if not _官方地址(req.url):
                return await send(req)
            appid = req.headers.get("X-Union-Appid")
            if (req.url.host in {"bots.qq.com", "api.bot.qq.com"} and
                    req.url.raw_path == "/app/getAppAccessToken"):
                appid = token_appid
            # 缺失身份不借用首机器人；共用未知身份保护桶。
            appid = appid if isinstance(appid, str) and re.fullmatch(r"[0-9]{4,32}", appid) else "unidentified"
            scope = ("sandbox" if req.url.host == "sandbox.api.sgroup.qq.com" else "production", appid)
            template, _ = _取规则(req.method, req.url.raw_path)
            endpoint = req.method + " " + template
            rules = _额度列表(req.method, template, req.url.raw_path, passive, direct)
            while True:
                if not handle["active"]:
                    raise QQ官方限流错误()
                wait = _尝试领取(scope, endpoint, rules)
                if wait <= 0:
                    break
                # 写操作不排队，避免等待后沿用过期身份/消息时限，也不重放未知结果。
                if req.method not in {"GET", "HEAD"} or wait > 60:
                    raise QQ官方限流错误()
                # 在原 aiohttp total timeout 内等待；停止后至多250ms唤醒。
                await asyncio.sleep(min(wait + 0.001, 0.25))
            response = await send(req)
            _记录响应(scope, endpoint, response)
            return response

        effective = kwargs.get("middlewares")
        if effective is None:
            effective = getattr(session, "_middlewares", ())
        kwargs["middlewares"] = (*effective, limiter)
        return await current(session, method, str_or_url, **kwargs)

    handle["wrapper"] = request
    aiohttp.ClientSession._request = request
    _安装句柄 = handle
    return handle


def 停止QQ官方限流(handle):
    """旧句柄只能停止自己；保留额度供同进程热重载继续使用。"""
    if not isinstance(handle, dict):
        return
    handle["active"] = False
    if aiohttp.ClientSession._request is handle.get("wrapper"):
        aiohttp.ClientSession._request = handle["original"]
