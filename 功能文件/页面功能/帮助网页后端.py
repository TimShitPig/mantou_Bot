from __future__ import annotations

import asyncio
import base64
import copy
import contextvars
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import hashlib
import hmac
import inspect
import ipaddress
import mimetypes
import json
import logging
from pathlib import Path
import re
import secrets
import socket
import threading
import time
from dataclasses import dataclass
from typing import Any, TypeVar
from urllib.parse import quote, unquote, urlsplit, urlunsplit

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import (
    获取机器人配置, 获取当前机器人AppID, 绑定机器人作用域,
    规范化机器人AppID, 机器人独立配置分类, 机器人独立帮助字段,
)

from aiohttp import ClientError, ClientSession, ClientTimeout, TCPConnector, web

try:
    from astrbot.api import logger
except Exception:
    logger = logging.getLogger(__name__)

默认监听地址 = "0.0.0.0"
默认监听端口 = 8090
# 由已加载插件的生命周期在网页监听前注入，不单独维护版本常量。
控制台版本 = ""
默认控制台用户名 = "admin"
默认控制台密码 = ""
控制台会话Cookie名 = "mantou_console_session"
控制台会话有效期 = 30 * 24 * 60 * 60
控制台会话命名空间 = "console_session"
消息布局命名空间 = "msg_console_layout"
消息布局默认值 = {
    "list_width": 273,
    "composer_height": 173,
    "list_collapsed": False,
    "composer_collapsed": False,
}
媒体代理超时秒 = 30
媒体代理连接超时秒 = 10
媒体代理读取超时秒 = 60
媒体代理主机后缀 = (
    "multimedia.nt.qq.com.cn",
    "qqbot.ugcimg.cn",
    "gchat.qpic.cn",
    "qpic.cn",
    "qlogo.cn",
    "qq.com.cn",
    "qq.com",
)
媒体代理失败缓存有效期秒 = 5 * 60
媒体代理失败缓存上限 = 4096
媒体代理失败缓存: dict[str, float] = globals().get("媒体代理失败缓存") or {}
媒体代理失败缓存锁 = globals().get("媒体代理失败缓存锁") or threading.Lock()
@dataclass
class 帮助网页服务:
    runner: web.AppRunner
    public_url: str
    host: str
    port: int


# importlib.reload 会复用原模块字典；保留旧引用，确保重载时可以清理旧端口和会话。
当前帮助网页服务: 帮助网页服务 | None = globals().get("当前帮助网页服务")
自动公开地址缓存: str | None = globals().get("自动公开地址缓存")
网页服务启动状态: bool | None = globals().get("网页服务启动状态")
当前帮助网页配置: Any = globals().get("当前帮助网页配置")
控制台会话: dict[str, float] = globals().get("控制台会话") or {}
控制台会话身份: dict[str, str] = globals().get("控制台会话身份") or {}
控制台会话最后持久化: dict[str, float] = globals().get("控制台会话最后持久化") or {}
控制台会话恢复排除: set[str] = globals().get("控制台会话恢复排除") or set()
插件视图媒体令牌: dict[str, tuple[str, float]] = globals().get("插件视图媒体令牌") or {}
控制台会话恢复任务: asyncio.Task[Any] | None = globals().get("控制台会话恢复任务")
控制台会话认证指纹: str = globals().get("控制台会话认证指纹", "")
_控制台会话存储锁 = globals().get("_控制台会话存储锁") or threading.RLock()
_机器人配置请求锁: dict[tuple[int, str], dict[str, Any]] = globals().get("_机器人配置请求锁") or {}
_少年梦登录请求代次: dict[tuple[int, str], object] = globals().get("_少年梦登录请求代次") or {}
_聊天清理确认会话: dict[str, dict[str, Any]] = globals().get("_聊天清理确认会话") or {}
_聊天清理在途预览: dict[tuple[str, str], object] = {}
_聊天清理执行任务: set[asyncio.Task[Any]] = globals().get("_聊天清理执行任务") or set()
控制台后台任务: set[asyncio.Task[Any]] = globals().get("控制台后台任务") or set()
夸克网页扫码会话: dict[str, dict[str, Any]] = globals().get("夸克网页扫码会话") or {}
夸克扫码启动代次: dict[str, str] = globals().get("夸克扫码启动代次") or {}
扫码所有者会话: dict[str, str] = globals().get("扫码所有者会话") or {}
QQ阅读网页扫码会话: dict[str, dict[str, Any]] = globals().get("QQ阅读网页扫码会话") or {}
QQ阅读扫码启动代次: dict[str, str] = globals().get("QQ阅读扫码启动代次") or {}
晋江网页扫码会话: dict[str, dict[str, Any]] = globals().get("晋江网页扫码会话") or {}
晋江扫码启动代次: dict[str, str] = globals().get("晋江扫码启动代次") or {}
_控制台执行器: ThreadPoolExecutor | None = globals().get("_控制台执行器")
_消息首屏执行器: ThreadPoolExecutor | None = globals().get("_消息首屏执行器")
_控制台执行器锁 = globals().get("_控制台执行器锁") or threading.Lock()
控制台执行器最大并发数 = 4
消息列表缓存秒数 = 3.0
消息列表缓存最大条目 = 64
消息列表缓存字节上限 = 16 * 1024 * 1024
_列表键 = tuple[str, str, int, int, str]
_查询类型 = TypeVar("_查询类型")


@dataclass(frozen=True)
class _列表快照:
    时间: float
    正文: bytes
    标识: str
    行摘要: bytes = b""
    对照标识: str = ""
    增量: bytes = b""

    @property
    def 字节数(self) -> int:
        return len(self.正文) + len(self.行摘要) + len(self.增量)


# 热重载丢弃旧快照。标识仅覆盖本次已编码的会话列表，不能作为消息历史的缓存版本。
消息列表缓存: dict[_列表键, _列表快照] = {}
消息查询任务: dict[tuple[Any, ...], asyncio.Task[Any]] = {}


def _清理旧消息列表昵称任务() -> None:
    """停用旧版补名任务，等旧协程及完成回调退出后移除兼容引用。"""
    模块状态 = globals()
    旧任务表 = 模块状态.get("消息列表昵称回填任务")
    if not isinstance(旧任务表, dict):
        return
    旧任务 = [任务 for 任务 in 旧任务表.values() if isinstance(任务, asyncio.Task)]
    旧任务表.clear()

    def 移除旧引用() -> None:
        if any(not 任务.done() for 任务 in 旧任务):
            return
        if 模块状态.get("消息列表昵称回填任务") is 旧任务表:
            模块状态.pop("消息列表昵称回填任务", None)
        模块状态.pop("_后台回填消息列表昵称", None)
        模块状态.pop("_安排消息列表昵称回填", None)

    def 已结束(任务: asyncio.Task[Any]) -> None:
        # 旧回调仍按全局名称访问任务表；让它们先完成，下一轮再删引用。
        循环 = 任务.get_loop()
        if not 循环.is_closed():
            循环.call_soon(移除旧引用)

    if not 旧任务:
        移除旧引用()
        return
    for 任务 in 旧任务:
        控制台后台任务.add(任务)
        任务.add_done_callback(控制台后台任务.discard)
        if 任务.done():
            已结束(任务)
        else:
            任务.add_done_callback(已结束)
            任务.cancel()


_清理旧消息列表昵称任务()
消息列表缓存版本 = int(globals().get("消息列表缓存版本", 0) or 0) + 1
实时连接任务: set[asyncio.Task[Any]] = globals().get("实时连接任务") or set()
_媒体代理会话: ClientSession | None = globals().get("_媒体代理会话")
群状态刷新任务: dict[tuple[str, str, str], asyncio.Task[Any]] = globals().get("群状态刷新任务") or {}
群状态刷新失败冷却: dict[tuple[str, str, str], float] = globals().get("群状态刷新失败冷却") or {}
_群状态刷新并发: asyncio.Semaphore | None = None



def _当前作用域配置() -> Any:
    return 获取机器人配置(当前帮助网页配置)


def _扫码所有者(会话值: str) -> str:
    所有者 = hashlib.sha256((会话值 + "\x1f" + 获取当前机器人AppID()).encode("utf-8")).hexdigest()
    扫码所有者会话[所有者] = 会话值
    return 所有者


def _待取消扫码所有者(会话值: str) -> set[str]:
    if 获取当前机器人AppID():
        return {_扫码所有者(会话值)}
    return {键 for 键, 值 in 扫码所有者会话.items() if 值 == 会话值}


@web.middleware
async def 机器人作用域中间件(request: web.Request, handler: Any) -> web.StreamResponse:
    """每次请求固定机器人身份，选择页面及登录不继承其他页面的身份。"""
    路径 = request.path
    if 路径.startswith(("/api/qq-reader-auth/app-login", "/api/zhihu-auth")):
        request = request.clone(client_max_size=8192)
    if 路径 in {"/api/zlibrary-accounts/manage", "/api/zlibrary-accounts/import"}:
        request = request.clone(client_max_size=128 * 1024)
    if not 路径.startswith("/api/") or 路径 in {"/api/login", "/api/logout", "/api/bot-profile"}:
        with 绑定机器人作用域(""):
            return await handler(request)
    if 路径 == "/api/plugin-view/media-token":
        if not _请求已授权(request):
            return _控制台错误(401, "请先登录控制台")
        with 绑定机器人作用域(""):
            return await handler(request)
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    媒体读取 = 路径 in {"/api/message/media"} or 路径.startswith("/api/message/local-media/")
    appid = 规范化机器人AppID(request.query.get("appid"))
    if not appid:
        if 媒体读取 and not request.query.get("appid"):
            with 绑定机器人作用域(""):
                return await handler(request)
        return _控制台错误(400, "请先选择机器人")
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    if appid not in 消息记录.获取已配置机器人AppID列表():
        return _控制台错误(409, "机器人配置已变更，请重新选择")
    if 路径 == "/api/message/send" and request.content_type.startswith("multipart/"):
        # 仅文件流不设总量上限；JSON 等结构化消息保留应用的读取预算。
        request = request.clone(client_max_size=0)
    if (not 路径.startswith(("/api/qq-reader-auth/app-login", "/api/zhihu-auth"))
            and request.content_type == "application/json" and request.can_read_body):
        try:
            数据 = await request.json()
        except (ValueError, UnicodeDecodeError):
            return _控制台错误(400, "请求参数无效")
        if isinstance(数据, dict) and "appid" in 数据 and str(数据["appid"] or "").strip() != appid:
            return _控制台错误(400, "机器人参数不一致")
    request["机器人AppID"] = appid
    with 绑定机器人作用域(appid):
        响应 = await handler(request)
    # 仅跳过已在工作线程核对作用域并编码的成功响应；错误及其他接口照常补 AppID。
    if isinstance(响应, web.Response) and 响应.get("_消息响应AppID") == appid:
        return 响应
    if isinstance(响应, web.Response) and 响应.content_type == "application/json" and 响应.body:
        try:
            内容 = json.loads(响应.body)
            if isinstance(内容, dict):
                内容.setdefault("appid", appid)
                响应.body = json.dumps(内容, ensure_ascii=False).encode("utf-8")
        except (ValueError, UnicodeDecodeError):
            pass
    return 响应


def _获取控制台执行器() -> ThreadPoolExecutor:
    """为网页数据库读写提供独立线程池，避免下载任务占满默认执行器。"""
    global _控制台执行器
    with _控制台执行器锁:
        if _控制台执行器 is None or getattr(_控制台执行器, "_shutdown", False):
            _控制台执行器 = ThreadPoolExecutor(
                max_workers=控制台执行器最大并发数,
                thread_name_prefix="mantou-console",
            )
        return _控制台执行器


async def _控制台线程执行(函数: Any, *参数: Any, **关键字参数: Any) -> Any:
    """把可能阻塞的控制台操作移出事件循环和下载默认线程池。"""
    loop = asyncio.get_running_loop()
    调用 = partial(contextvars.copy_context().run, 函数, *参数, **关键字参数)
    return await loop.run_in_executor(_获取控制台执行器(), 调用)


async def _执行消息查询(类型: str, 查询: Callable[[], _查询类型], *, 首屏: bool) -> _查询类型:
    """首屏与后台全量列表、历史翻页和其他控制台操作分开排队。"""
    global _消息首屏执行器
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

    排队 = time.monotonic()

    def 读取() -> _查询类型:
        开始 = time.monotonic()
        with 运行状态数据库.消息查询批次():
            结果 = 查询()
        完成 = time.monotonic()
        if 完成 - 排队 >= 1:
            logger.info("控制台%s较慢：排队=%dms，读取及编码=%dms", 类型,
                        round((开始 - 排队) * 1000), round((完成 - 开始) * 1000))
        return 结果

    if not 首屏:
        return await _控制台线程执行(读取)
    with _控制台执行器锁:
        if _消息首屏执行器 is None or getattr(_消息首屏执行器, "_shutdown", False):
            _消息首屏执行器 = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mantou-message-open")
        执行器 = _消息首屏执行器
    return await asyncio.get_running_loop().run_in_executor(执行器, contextvars.copy_context().run, 读取)


def 关闭控制台执行器() -> None:
    """停止网页服务时释放独立执行器，重载后重新建立。"""
    global _控制台执行器, _消息首屏执行器
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

    清理消息列表缓存()
    with _控制台执行器锁:
        执行器列表 = (_控制台执行器, _消息首屏执行器)
        _控制台执行器 = _消息首屏执行器 = None
    for 执行器 in 执行器列表:
        if 执行器 is not None:
            执行器.shutdown(wait=False, cancel_futures=True)
    运行状态数据库.关闭消息查询连接()


async def 获取媒体代理会话() -> ClientSession:
    """复用媒体代理连接，避免每张图片重复建立 TCP/TLS 会话。"""
    global _媒体代理会话
    if _媒体代理会话 is None or _媒体代理会话.closed:
        _媒体代理会话 = ClientSession(
            connector=TCPConnector(
                limit=0,
                limit_per_host=0,
                ttl_dns_cache=300,
                enable_cleanup_closed=True,
            ),
            trust_env=True,
        )
    if hasattr(_媒体代理会话, "_retry_connection"):
        _媒体代理会话._retry_connection = False
    return _媒体代理会话


async def 关闭媒体代理会话() -> None:
    global _媒体代理会话
    会话 = _媒体代理会话
    _媒体代理会话 = None
    if 会话 is not None and not 会话.closed:
        await 会话.close()


async def 停止实时连接() -> None:
    """在插件重载前主动关闭 SSE/WebSocket，避免 runner.cleanup 等待长连接超时。"""
    清理消息列表缓存()
    当前任务 = asyncio.current_task()
    待取消 = [
        任务
        for 任务 in list(实时连接任务)
        if 任务 is not 当前任务 and not 任务.done()
    ]
    for 任务 in 待取消:
        任务.cancel()
    if 待取消:
        await asyncio.gather(*待取消, return_exceptions=True)
        for 任务 in 待取消:
            实时连接任务.discard(任务)
    待取消后台 = [
        任务
        for 任务 in list(控制台后台任务)
        if 任务 is not 当前任务 and not 任务.done()
    ]
    for 任务 in 待取消后台:
        任务.cancel()
    if 待取消后台:
        await asyncio.gather(*待取消后台, return_exceptions=True)
        for 任务 in 待取消后台:
            控制台后台任务.discard(任务)


def 清理消息列表缓存(*, 仅保留行摘要: bool = False) -> None:
    """写操作后必须重新查库。频繁的已读通知可保留单向摘要作传输对照，不保留旧正文。"""
    global 消息列表缓存版本
    消息列表缓存版本 += 1
    if not 仅保留行摘要:
        消息列表缓存.clear()
        return
    for 键, 快照 in list(消息列表缓存.items()):
        if 快照.行摘要:
            消息列表缓存[键] = _列表快照(0, b"", 快照.标识, 快照.行摘要)
        else:
            消息列表缓存.pop(键, None)


def _编码消息响应(结果: dict[str, Any], appid: str) -> bytes:
    if not appid or 结果.get("appid") != appid:
        raise ValueError("消息查询作用域不一致")
    内容 = {"ok": True, **结果}
    try:
        return json.dumps(内容, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except UnicodeEncodeError:
        # 兼容历史预览中的孤立代理字符，沿用 JSON 转义，不丢弃字符。
        return json.dumps(内容, separators=(",", ":")).encode("ascii")


def _消息响应(正文: bytes, appid: str) -> web.Response:
    # 共享不可变正文，不共享请求头、压缩状态和连接。
    响应 = web.Response(
        body=正文, content_type="application/json", charset="utf-8",
        headers={"Cache-Control": "no-store"},
        zlib_executor_size=256 * 1024, zlib_executor=_获取控制台执行器(),
    )
    响应["_消息响应AppID"] = appid
    return 响应


def _合并消息查询(
    键: tuple[Any, ...], 查询: Callable[[], Coroutine[Any, Any, _查询类型]],
) -> asyncio.Task[_查询类型]:
    """只合并同一代、同一作用域的在途查询；取消单个请求不影响其他等待者。"""
    任务 = 消息查询任务.get(键)
    if 任务 is not None and not 任务.done():
        return 任务
    任务 = asyncio.create_task(查询(), name="控制台消息查询")
    消息查询任务[键] = 任务
    控制台后台任务.add(任务)

    def 查询结束(已完成: asyncio.Task[Any]) -> None:
        if 消息查询任务.get(键) is 已完成:
            消息查询任务.pop(键, None)
        控制台后台任务.discard(已完成)
        if not 已完成.cancelled() and (错误 := 已完成.exception()) is not None:
            logger.debug("控制台消息查询失败：错误类型=%s", type(错误).__name__)

    任务.add_done_callback(查询结束)
    return 任务


def _生成列表快照(结果: dict[str, Any], 键: _列表键, 旧快照: _列表快照 | None) -> _列表快照:
    """整表按原逻辑校准。只有同一机器人的上一份完整列表可用作传输对照。"""
    正文 = _编码消息响应(结果, 键[-1])
    if 键[:4] != ("snapshot", "", 1, 0):
        return _列表快照(time.monotonic(), 正文, "")
    标识 = hashlib.sha256(正文).hexdigest()
    if 旧快照 and 旧快照.标识 == 标识:
        return _列表快照(time.monotonic(), 正文, 标识, 旧快照.行摘要, 旧快照.对照标识, 旧快照.增量)
    会话 = 结果.get("chats") or []
    if not 128 * 1024 <= len(正文) <= 消息列表缓存字节上限 or 结果.get("has_more") or 结果.get("total") != len(会话):
        return _列表快照(time.monotonic(), 正文, 标识)

    # 摘要覆盖每一行的所有字段，不能只比较末条 ID。备注、未读和成员数也会独立变化。
    摘要 = [hashlib.sha256(json.dumps(项, separators=(",", ":")).encode("ascii")).digest() for 项 in 会话]
    行摘要 = b"".join(摘要)
    if not 旧快照 or not 旧快照.行摘要:
        return _列表快照(time.monotonic(), 正文, 标识, 行摘要)
    旧值 = 旧快照.行摘要
    序号 = {旧值[i:i + 32]: i // 32 for i in range(0, len(旧值), 32)}
    # 结果始终按本次真实顺序给出，删除的会话不占位，新增/变更的会话携带完整对象。
    行 = [序号.get(指纹, 项) for 指纹, 项 in zip(摘要, 会话)]
    头 = {k: v for k, v in 结果.items() if k != "chats"}
    增量 = _编码消息响应({**头, "base_tag": 旧快照.标识, "chat_delta": 行}, 键[-1])
    if len(增量) >= len(正文) // 2:
        return _列表快照(time.monotonic(), 正文, 标识, 行摘要)
    return _列表快照(time.monotonic(), 正文, 标识, 行摘要, 旧快照.标识, 增量)


async def _刷新消息列表(键: _列表键, 版本: int) -> _列表快照:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    旧快照 = 消息列表缓存.get(键)

    def 查询() -> _列表快照:
        return _生成列表快照(消息记录.获取聊天列表(*键), 键, 旧快照)

    快照 = await _执行消息查询("会话列表", 查询, 首屏=键[2] == 1 and 0 < 键[3] <= 50)
    if 版本 != 消息列表缓存版本:
        return 快照
    # 按写入顺序淘汰。超大列表仍完整返回，但不挤掉其他机器人的缓存。
    消息列表缓存.pop(键, None)
    if 快照.字节数 <= 消息列表缓存字节上限:
        总大小 = 快照.字节数 + sum(项.字节数 for 项 in 消息列表缓存.values())
        while 消息列表缓存 and (
            len(消息列表缓存) >= 消息列表缓存最大条目 or 总大小 > 消息列表缓存字节上限
        ):
            总大小 -= 消息列表缓存.pop(next(iter(消息列表缓存))).字节数
        消息列表缓存[键] = 快照
    return 快照


插件配置字段定义: dict[str, dict[str, Any]] = {
    "image_host_token": {
        "category": "basic_settings",
        "label": "自建图床 API Token",
        "kind": "secret",
        "secret": True,
        "hint": "填写图床生成的 imgbed_ 开头 Token；只写入、不回显，留空保留原值。",
    },
    "group_file_cleanup_admin_qq": {
        "category": "basic_settings",
        "label": "插件管理员白名单",
        "kind": "admin_list",
        "secret": False,
    },
    "legado_enabled": {
        "category": "legado_settings", "label": "启用公开阅读书源",
        "kind": "boolean", "secret": False, "default": False,
    },
    "legado_base_url": {
        "category": "legado_settings", "label": "书源公网地址",
        "kind": "text", "secret": False, "default": "",
    },
    "qq_reader_api_enabled": {
        "category": "qq_reader_api_settings", "label": "开启 QQ 阅读开放接口",
        "kind": "boolean", "secret": False, "default": False,
        "hint": "服务共用，复用帮助网页端口；只需 API Key，无需 AppID。",
    },
    "qq_reader_api_keys": {
        "category": "qq_reader_api_settings", "label": "QQ 阅读 API Keys",
        "kind": "api_keys", "secret": True,
        "hint": "每行一个 Key。填写后保存将替换全部 Key；留空不修改。可随机生成并追加，或单独撤销。",
    },
    "welcome_tutorial_image_width": {
        "category": "help_web_settings",
        "label": "使用教程图片宽度（像素）",
        "kind": "number",
        "secret": False,
        "default": 480,
    },
    "help_web_domain": {
        "category": "help_web_settings",
        "label": "公开资源/API地址",
        "kind": "text",
        "secret": False,
    },
    "help_web_host": {
        "category": "help_web_settings",
        "label": "API 服务监听地址",
        "kind": "text",
        "secret": False,
    },
    "help_web_port": {
        "category": "help_web_settings",
        "label": "API 服务端口",
        "kind": "number",
        "secret": False,
    },
    "help_web_admin_username": {
        "category": "help_web_settings",
        "label": "馒头控制台登录账号",
        "kind": "text",
        "secret": False,
    },
    "help_web_admin_password": {
        "category": "help_web_settings",
        "label": "馒头控制台登录密码",
        "kind": "secret",
        "secret": True,
    },
    "zlibrary_mail_api_key": {
        "category": "zlibrary_account_settings",
        "label": "ZLibrary 邮箱 API Key",
        "kind": "secret",
        "secret": True,
        "placeholder": "输入 AC- 开头的邮箱 API Key",
        "hint": "只写入、不回显；留空保持原值。保存后可发送“测试账号”，已有账号继续复用。",
    },
    "zlibrary_registration_rx": {
        "category": "zlibrary_account_settings",
        "label": "ZLibrary 注册表单 rx",
        "kind": "text", "secret": False, "default": "215",
        "hint": "默认 215，仅在远端注册表单变更时调整。",
    },
    "shaoniandream_session": {
        "category": "shaoniandream_settings",
        "label": "少年梦登录会话 JSON",
        "kind": "secret",
        "secret": True,
        "hint": "可用手机号和密码登录；也兼容粘贴已有登录结果或会话 JSON。只保存用户 ID 和 logintoken，密码不保存；按机器人隔离，只写入、不回显，留空保留，自动获取已有草稿作品 ID。",
    },
    "uc_pan_upload_dir": {
        "category": "uc_pan_settings",
        "label": "UC 上传目录",
        "kind": "text",
        "secret": False,
    },
    "quark_pan_upload_dir": {
        "category": "quark_pan_settings",
        "label": "夸克上传目录",
        "kind": "text",
        "secret": False,
    },
    "baidu_pan_upload_dir": {
        "category": "baidu_pan_settings",
        "label": "百度上传目录",
        "kind": "text",
        "secret": False,
    },
    "database_host": {
        "category": "database_settings",
        "label": "数据库地址",
        "kind": "text",
        "secret": False,
        "hint": "支持 IP、域名或带端口的 MySQL 地址。修改后重载插件生效。",
    },
    "database_port": {
        "category": "database_settings",
        "label": "数据库端口",
        "kind": "number",
        "secret": False,
        "default": "3306",
        "hint": "留空使用地址内端口，地址未带端口时使用 3306；有效范围 1 至 65535。",
    },
    "database_user": {
        "category": "database_settings",
        "label": "数据库用户名",
        "kind": "text",
        "secret": False,
        "hint": "MySQL 登录用户名。",
    },
    "database_name": {
        "category": "database_settings",
        "label": "数据库名",
        "kind": "text",
        "secret": False,
        "hint": "留空时使用数据库用户名作为数据库名。",
        "placeholder": "留空时与用户名相同",
    },
    "database_password": {
        "category": "database_settings",
        "label": "数据库密码",
        "kind": "secret",
        "secret": True,
        "hint": "密码仅写入、不回显；已配置时留空表示不修改。",
    },
    "database_ssl_mode": {
        "category": "database_settings", "label": "数据库加密连接", "kind": "select",
        "secret": False, "default": "preferred",
        "options": [
            {"value": "preferred", "label": "自动协商"},
            {"value": "required", "label": "必须加密"},
            {"value": "verify_identity", "label": "验证证书与主机名"},
            {"value": "disabled", "label": "关闭 TLS"},
        ],
        "hint": "公网数据库可选择必须加密；验证证书时地址须与证书匹配。",
    },
    "database_ssl_ca": {
        "category": "database_settings", "label": "数据库 CA 证书", "kind": "text",
        "secret": False, "default": "",
        "hint": "可选，填写 AstrBot 所在服务器可读取的 CA 证书文件；留空使用系统证书。",
    },
    "database_connect_timeout": {
        "category": "database_settings", "label": "数据库连接超时（秒）", "kind": "number",
        "secret": False, "default": "10", "hint": "有效范围 1 至 60 秒。",
    },
}

配置字段分类显示名 = {
    "legado_settings": "阅读书源",
    "qq_reader_api_settings": "QQ 阅读开放接口",
    "zlibrary_account_settings": "ZLibrary 账号注册",
    "shaoniandream_settings": "少年梦账号",
    "basic_settings": "权限设置",
    "help_web_settings": "帮助网页",
    "uc_pan_settings": "UC 网盘",
    "quark_pan_settings": "夸克网盘",
    "baidu_pan_settings": "百度网盘",
    "database_settings": "数据库连接",
}


def _读取帮助网页字段(配置: Any, 字段名: str) -> Any:
    if 配置 is None:
        return None
    if isinstance(配置, dict):
        if 字段名 in 配置:
            return 配置.get(字段名)
        分类 = 配置.get("help_web_settings") or 配置.get("帮助网页设置")
        if isinstance(分类, dict) and 字段名 in 分类:
            return 分类.get(字段名)
        for 包装字段 in ("data", "obj"):
            数据 = 配置.get(包装字段)
            if isinstance(数据, dict) and 数据 is not 配置:
                值 = _读取帮助网页字段(数据, 字段名)
                if 值 is not None:
                    return 值
        return None
    for 属性名 in ("data", "obj"):
        数据 = getattr(配置, 属性名, None)
        if isinstance(数据, dict) and 数据 is not 配置:
            值 = _读取帮助网页字段(数据, 字段名)
            if 值 is not None:
                return 值
    获取配置方法 = getattr(配置, "get_config", None)
    if callable(获取配置方法):
        try:
            值 = _读取帮助网页字段(获取配置方法(), 字段名)
            if 值 is not None:
                return 值
        except Exception:
            pass
    获取方法 = getattr(配置, "get", None)
    if callable(获取方法):
        try:
            值 = 获取方法(字段名)
            if 值 is not None:
                return 值
            分类 = 获取方法("help_web_settings")
            if isinstance(分类, dict):
                return 分类.get(字段名)
        except Exception:
            pass
    值 = getattr(配置, 字段名, None)
    if 值 is not None:
        return 值
    分类 = getattr(配置, "help_web_settings", None)
    return getattr(分类, 字段名, None) if 分类 is not None else None


def _读取插件配置字典(配置: Any) -> dict[str, Any] | None:
    if isinstance(配置, dict):
        return 配置
    for 属性名 in ("data", "obj"):
        数据 = getattr(配置, 属性名, None)
        if isinstance(数据, dict):
            return 数据
    获取配置方法 = getattr(配置, "get_config", None)
    if callable(获取配置方法):
        try:
            数据 = 获取配置方法()
            if isinstance(数据, dict):
                return 数据
        except Exception:
            pass
    return None


def _复制插件配置值(值: Any) -> Any:
    """只复制插件配置支持的 JSON 值，避开 AstrBot 配置对象内部锁。"""
    if isinstance(值, dict):
        return {键: _复制插件配置值(项目) for 键, 项目 in 值.items()}
    if isinstance(值, list):
        return [_复制插件配置值(项目) for 项目 in 值]
    if isinstance(值, tuple):
        return tuple(_复制插件配置值(项目) for 项目 in 值)
    if isinstance(值, set):
        return {_复制插件配置值(项目) for 项目 in 值}
    if 值 is None or isinstance(值, (str, int, float, bool)):
        return 值
    try:
        return copy.deepcopy(值)
    except (TypeError, ValueError):
        return str(值)


def _读取插件配置值(配置: Any, 分类名: str, 字段名: str, 默认值: Any = None) -> Any:
    数据 = _读取插件配置字典(配置)
    if isinstance(数据, dict):
        分类 = 数据.get(分类名)
        if isinstance(分类, dict) and 字段名 in 分类:
            return 分类.get(字段名)
        if 字段名 in 数据:
            return 数据.get(字段名)
    值 = getattr(配置, 字段名, None)
    return 默认值 if 值 is None else 值


def _设置插件配置值(配置: Any, 分类名: str, 字段名: str, 值: Any) -> None:
    设置作用域字段 = getattr(配置, "设置配置字段", None)
    if callable(设置作用域字段):
        设置作用域字段(分类名, 字段名, 值)
        return
    数据 = _读取插件配置字典(配置)
    if not isinstance(数据, dict):
        raise RuntimeError("插件配置对象不可写入")
    分类 = 数据.get(分类名)
    if not isinstance(分类, dict):
        分类 = {}
        数据[分类名] = 分类
    分类[字段名] = 值


def _插件配置可持久化(配置: Any) -> bool:
    return callable(getattr(配置, "save_config_async", None)) or callable(
        getattr(配置, "save_config", None)
    )


async def _持久化插件配置(配置: Any = None) -> None:
    配置 = 配置 if 配置 is not None else _当前作用域配置()
    异步保存方法 = getattr(配置, "save_config_async", None)
    if callable(异步保存方法):
        结果 = 异步保存方法()
        if inspect.isawaitable(结果):
            await 结果
        return
    保存方法 = getattr(配置, "save_config", None)
    if not callable(保存方法):
        raise RuntimeError("插件配置没有持久化接口")
    try:
        签名 = inspect.signature(保存方法)
        必填参数 = [
            参数
            for 参数名, 参数 in 签名.parameters.items()
            if 参数名 != "self"
            and 参数.kind
            in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            and 参数.default is inspect.Parameter.empty
        ]
    except (TypeError, ValueError):
        必填参数 = []
    if 必填参数:
        配置字典 = _读取插件配置字典(配置)
        结果 = 保存方法(dict(配置字典 or {}))
    else:
        结果 = 保存方法()
    if inspect.isawaitable(结果):
        await 结果


def _读取插件配置摘要() -> dict[str, Any]:
    配置 = _当前作用域配置()
    try:
        from 功能文件.管理功能.基础功能.插件运行 import 权限工具

        权限工具.同步管理员白名单(配置)
    except Exception as exc:
        logger.debug("帮助控制台管理员白名单同步失败：错误类型=%s", type(exc).__name__)
    字段列表: list[dict[str, Any]] = []
    for 字段名, 定义 in 插件配置字段定义.items():
        原值 = _读取插件配置值(
            配置,
            str(定义["category"]),
            字段名,
            定义.get("default", [] if 定义["kind"] == "admin_list" else ""),
        )
        if 字段名 == "shaoniandream_session" and not 获取当前机器人AppID(配置):
            原值 = ""
        项目: dict[str, Any] = {
            "key": 字段名,
            "category": 定义["category"],
            "category_name": 配置字段分类显示名.get(
                str(定义["category"]), str(定义["category"])
            ),
            "label": 定义["label"],
            "kind": 定义["kind"],
            "secret": bool(定义.get("secret")),
            "configured": bool(原值),
            "scope": "bot" if (定义["category"] in 机器人独立配置分类 or (定义["category"] == "help_web_settings" and 字段名 in 机器人独立帮助字段)) else "shared",
        }
        if 定义.get("hint"):
            项目["hint"] = str(定义["hint"])
        if 定义.get("placeholder"):
            项目["placeholder"] = str(定义["placeholder"])
        if 定义.get("options"):
            项目["options"] = list(定义["options"])
        if 字段名 == "legado_base_url":
            from . import 阅读书源
            项目["sources"] = 阅读书源.书源名称
            项目["catalogOnly"] = sorted(阅读书源.书源检索.仅书目平台)
        if 定义["kind"] == "api_keys":
            from 功能文件.页面功能 import QQ阅读开放接口
            项目["keys"] = QQ阅读开放接口.读取接口密钥摘要(配置)
            项目["count"] = len(项目["keys"])
            项目["configured"] = bool(项目["keys"])
        elif 定义["kind"] == "admin_list":
            值列表 = 原值 if isinstance(原值, list) else str(原值 or "").split(",")
            值列表 = [str(值).strip() for 值 in 值列表 if str(值).strip()]
            项目["count"] = len(值列表)
            # 管理员标识不是密钥，网页需要能编辑它；其它敏感字段仍只返回摘要。
            项目["value"] = 值列表
        elif 定义["kind"] == "boolean":
            文本值 = str(原值 or "").strip().lower()
            项目["value"] = (
                原值
                if isinstance(原值, bool)
                else 文本值 in {"1", "true", "yes", "on", "enabled", "开启", "开"}
            )
        elif not 定义.get("secret"):
            项目["value"] = (
                list(原值) if isinstance(原值, list) else str(原值 or "")
            )
        else:
            # 敏感值只返回是否已配置。Cookie、密码、数据库凭据和密钥
            # 即使脱敏后也不应进入网页响应。
            项目["configured"] = bool(原值)
        字段列表.append(项目)
    return {
        "editable": _插件配置可持久化(配置) or isinstance(配置, dict),
        "restart_required": True,
        "fields": 字段列表,
        "appid": 获取当前机器人AppID(配置),
    }


def _校验插件配置字段(字段名: str, 值: Any) -> Any:
    定义 = 插件配置字段定义.get(字段名)
    if not 定义:
        raise ValueError("配置字段不支持")
    kind = 定义["kind"]
    if kind == "api_keys":
        from 功能文件.页面功能 import QQ阅读开放接口
        return QQ阅读开放接口.规范接口密钥列表(值)
    if kind == "select":
        文本 = str(值 or "").strip()
        允许值 = {str(项.get("value")) if isinstance(项, dict) else str(项) for 项 in 定义.get("options", [])}
        if 文本 not in 允许值:
            raise ValueError("配置选项无效")
        return 文本
    if kind == "boolean":
        if isinstance(值, bool):
            return 值
        文本 = str(值 or "").strip().lower()
        if 文本 in {"1", "true", "yes", "on", "enabled", "开启", "开"}:
            return True
        if 文本 in {"0", "false", "no", "off", "disabled", "关闭", "关"}:
            return False
        raise ValueError("布尔配置值无效")
    if 定义.get("secret"):
        if 字段名 == "shaoniandream_session":
            if not isinstance(值, str) or not 值.strip() or len(值) > 20000:
                raise ValueError("少年梦登录会话 JSON 格式无效")
            try:
                会话 = json.loads(值)
            except (json.JSONDecodeError, RecursionError):
                raise ValueError("少年梦登录会话 JSON 格式无效") from None
            if isinstance(会话, dict) and "response" in 会话:
                会话 = 会话["response"]
            if isinstance(会话, dict) and "data" in 会话:
                if type(会话.get("status")) is not int or 会话["status"] != 1:
                    raise ValueError("少年梦登录结果未成功")
                会话 = 会话["data"]
            if not isinstance(会话, dict):
                raise ValueError("少年梦登录会话 JSON 格式无效")
            用户编号, 令牌 = 会话.get("id"), 会话.get("logintoken")
            if type(用户编号) is not int or 用户编号 <= 0:
                raise ValueError("少年梦用户 ID 格式无效")
            if not isinstance(令牌, str) or not 令牌.strip() or len(令牌) > 4096 or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 令牌):
                raise ValueError("少年梦登录令牌格式无效")
            return json.dumps({"id": 用户编号, "logintoken": 令牌}, ensure_ascii=False, separators=(",", ":"))
        if 字段名 == "image_host_token":
            if not isinstance(值, str) or not re.fullmatch(r"imgbed_[A-Za-z0-9_-]{16,256}", 值):
                raise ValueError("图床 Token 格式无效")
            return 值
        文本 = str(值 or "").strip()
        if not 文本 and not 定义.get("allow_empty"):
            raise ValueError("敏感字段不能为空")
        if len(文本) > 20000:
            raise ValueError("配置值过长")
        if 字段名 == "zlibrary_mail_api_key" and not re.fullmatch(r"AC-[A-Za-z0-9_-]{1,256}", 文本):
            raise ValueError("邮箱 API Key 格式无效")
        return 文本
    if kind == "admin_list":
        原列表 = 值 if isinstance(值, list) else re.split(r"[,，\n\r\s]+", str(值 or ""))
        结果 = []
        for 项 in 原列表:
            文本 = str(项 or "").strip()
            if 文本 and 文本 not in 结果:
                if len(文本) > 128:
                    raise ValueError("管理员标识过长")
                结果.append(文本)
        if len(结果) > 200:
            raise ValueError("管理员白名单过多")
        return 结果
    文本 = str(值 or "").strip()
    if len(文本) > 500:
        raise ValueError("配置值过长")
    if 字段名 == "welcome_tutorial_image_width":
        if not 文本.isdigit() or not 160 <= int(文本) <= 1080:
            raise ValueError("教程图片宽度应为 160 至 1080 像素")
        return int(文本)
    if 字段名 == "database_port":
        if not 文本:
            return ""
        if not 文本.isdigit() or not 1 <= int(文本) <= 65535:
            raise ValueError("数据库端口无效")
        return 文本
    if 字段名 == "database_connect_timeout":
        if not 文本.isdigit() or not 1 <= int(文本) <= 60:
            raise ValueError("数据库连接超时应为 1 至 60 秒")
        return int(文本)
    if 字段名 == "database_ssl_ca" and any(ord(字符) < 32 for 字符 in 文本):
        raise ValueError("数据库证书路径无效")
    if 字段名 == "database_name":
        if len(文本) > 64 or any(ord(字符) < 32 or ord(字符) == 127 or 字符 in "`\\" for 字符 in 文本):
            raise ValueError("数据库名无效")
        return 文本
    if 字段名 == "help_web_port":
        if not 文本.isdigit() or not 1 <= int(文本) <= 65535:
            raise ValueError("帮助网页端口无效")
        return 文本
    if 字段名 == "legado_base_url":
        from . import 阅读书源
        return 阅读书源.规范公网地址(文本)
    if 字段名 == "help_web_domain":
        if not 文本:
            return ""
        地址 = _规范化公开地址(文本)
        if not 地址:
            raise ValueError("帮助网页地址无效")
        return 地址
    if 字段名.endswith("_upload_dir") and 文本 and not 文本.startswith("/"):
        raise ValueError("上传目录必须以 / 开头")
    return 文本


def _规范化公开地址(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    candidate = raw if "://" in raw else f"http://{raw}"
    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return ""
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        return ""
    try:
        if not parsed.hostname:
            return ""
        parsed.port
    except ValueError:
        return ""
    hostname = str(parsed.hostname).strip().lower().rstrip(".")
    if hostname != "localhost" and "." not in hostname:
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            return ""
    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.lower(), parsed.netloc, path, "", ""))


def _获取服务器IPv4() -> str:
    """先获取公网 IPv4，再回退到默认出站网卡地址。"""
    try:
        from urllib.request import Request, urlopen

        for 地址服务 in (
            "https://api.ipify.org",
            "https://ifconfig.me/ip",
            "https://ip.sb",
            "https://icanhazip.com",
        ):
            try:
                请求 = Request(地址服务, headers={"User-Agent": "mantou-console/1.0"})
                with urlopen(请求, timeout=2) as 响应:
                    文本 = 响应.read(64).decode("ascii", "ignore").strip()
                解析地址 = ipaddress.ip_address(文本)
                if (
                    解析地址.version == 4
                    and not 解析地址.is_loopback
                    and not 解析地址.is_unspecified
                    and not 解析地址.is_link_local
                ):
                    return 文本
            except (OSError, ValueError):
                continue
    except Exception:
        pass

    候选地址: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            候选地址.append(str(sock.getsockname()[0]))
    except OSError:
        pass

    for 主机名 in (socket.gethostname(), socket.getfqdn()):
        try:
            for 地址 in socket.gethostbyname_ex(主机名)[2]:
                候选地址.append(str(地址))
        except OSError:
            continue

    for 地址 in 候选地址:
        try:
            解析地址 = ipaddress.ip_address(地址)
        except ValueError:
            continue
        if 解析地址.version == 4 and not (
            解析地址.is_loopback
            or 解析地址.is_unspecified
            or 解析地址.is_link_local
        ):
            return 地址
    return "127.0.0.1"


def _读取监听配置(配置: Any) -> tuple[str, int]:
    host = str(_读取帮助网页字段(配置, "help_web_host") or 默认监听地址).strip()
    if not host:
        host = 默认监听地址
    try:
        port = int(_读取帮助网页字段(配置, "help_web_port") or 默认监听端口)
    except (TypeError, ValueError):
        port = 默认监听端口
    return host, max(1, min(65535, port))


def _获取自动公开地址(配置: Any = None) -> str:
    global 自动公开地址缓存
    主机, 端口 = _读取监听配置(配置)
    主机文本 = 主机.strip().lower().rstrip(".")
    if 主机文本 in {"localhost", "127.0.0.1"}:
        公开主机 = "127.0.0.1"
    elif 主机文本 not in {"", "0.0.0.0", "::"}:
        try:
            公开主机 = str(ipaddress.ip_address(主机文本))
        except ValueError:
            公开主机 = _获取服务器IPv4()
    else:
        if not 自动公开地址缓存:
            自动公开地址缓存 = _获取服务器IPv4()
        公开主机 = 自动公开地址缓存
    return _规范化公开地址(f"http://{公开主机}:{端口}")


def _计算帮助网页启动地址(配置: Any = None) -> str:
    """先使用已知地址启动监听，公网查询随后在后台完成。"""
    手动地址 = _规范化公开地址(_读取帮助网页字段(配置, "help_web_domain"))
    if 手动地址:
        return 手动地址
    主机, 端口 = _读取监听配置(配置)
    公开主机 = 主机
    if 主机 in {"", "0.0.0.0", "::"}:
        公开主机 = 自动公开地址缓存 or "127.0.0.1"
        if not 自动公开地址缓存:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                    sock.connect(("8.8.8.8", 80))
                    公开主机 = str(sock.getsockname()[0])
            except OSError:
                pass
    return _规范化公开地址(f"http://{公开主机}:{端口}")


def _计算帮助网页地址(配置: Any = None) -> str:
    手动地址 = _规范化公开地址(_读取帮助网页字段(配置, "help_web_domain"))
    return 手动地址 or _获取自动公开地址(配置)


def _读取控制台账号(配置: Any = None) -> tuple[str, str]:
    用户名 = str(
        _读取帮助网页字段(配置, "help_web_admin_username") or 默认控制台用户名
    ).strip()
    密码 = str(
        _读取帮助网页字段(配置, "help_web_admin_password") or 默认控制台密码
    )
    return 用户名, 密码


def _构造控制台访问地址(基础地址: str, 配置: Any = None) -> str:
    del 配置
    return 基础地址 or ""


def 获取帮助网页地址(配置: Any = None) -> str:
    """返回不携带登录凭据的控制台地址；登录在网页内完成。"""
    if 当前帮助网页服务 is not None:
        return 当前帮助网页服务.public_url
    if 网页服务启动状态 is False:
        return ""
    return _构造控制台访问地址(_计算帮助网页地址(配置), 配置)


async def _处理教程图片(request: web.Request) -> web.StreamResponse:
    """仅公开随插件发布的四张教程配图，不读取聊天媒体或缓存。"""
    from 功能文件.管理功能.群聊功能.群成员事件 import 教程图片规格

    文件名 = request.match_info.get("filename", "")
    if 文件名 not in {规格[0] for 规格 in 教程图片规格}:
        raise web.HTTPNotFound()
    目录 = Path(__file__).with_name("教程图片").resolve()
    路径 = (目录 / 文件名).resolve()
    if 路径.parent != 目录 or not 路径.is_file():
        raise web.HTTPNotFound()
    return web.FileResponse(路径, headers={
        "Cache-Control": "public, max-age=86400",
        "X-Content-Type-Options": "nosniff",
    })


def _数据库会话可用(配置: Any = None) -> bool:
    """_当前作用域配置()已配置运行状态数据库时才能持久化会话。"""
    数据库配置 = 配置 if 配置 is not None else _当前作用域配置()
    if 数据库配置 is None:
        return False
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 已配置运行状态数据库
        return bool(已配置运行状态数据库(数据库配置))
    except Exception:
        return False


def 获取控制台会话配置快照(配置: Any = None) -> dict[str, Any]:
    """在线程派发前固定认证及连接输入，不引用后续会变更的配置对象。"""
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 读取数据库配置值, 获取数据库配置

    来源 = 配置 if 配置 is not None else _当前作用域配置()
    用户名, 密码 = _读取控制台账号(来源)
    数据库配置 = {
        字段: 读取数据库配置值(来源, 字段, 旧字段)
        for 字段, 旧字段 in (
            ("database_host", "user_activation_database_host"),
            ("database_port", "user_activation_database_port"),
            ("database_user", "user_activation_database_user"),
            ("database_password", "user_activation_database_password"),
            ("database_name", "user_activation_database_name"),
            ("database_ssl_mode", ""),
            ("database_ssl_ca", ""),
            ("database_connect_timeout", ""),
        )
    }
    for 字段 in ("database_host", "database_user", "database_name"):
        数据库配置[字段] = str(数据库配置[字段] or "").strip()
    数据库配置["database_name"] = 数据库配置["database_name"] or 数据库配置["database_user"]
    数据库配置["database_password"] = str(数据库配置["database_password"] or "")
    数据库配置["database_ssl_mode"] = 数据库配置["database_ssl_mode"] or "preferred"
    数据库配置["database_ssl_ca"] = 数据库配置["database_ssl_ca"] or ""
    数据库配置["database_connect_timeout"] = 数据库配置["database_connect_timeout"] if 数据库配置["database_connect_timeout"] is not None else 10
    try:
        规范配置 = 获取数据库配置({"database_settings": 数据库配置})
        for 字段, 键 in (("database_host", "host"), ("database_port", "port"),
                         ("database_ssl_mode", "ssl_mode"), ("database_ssl_ca", "ssl_ca"),
                         ("database_connect_timeout", "connect_timeout")):
            数据库配置[字段] = 规范配置[键]
    except (ValueError, RuntimeError):
        # 配置尚未填写完整时仍须能登录并编辑；保留原值参与认证指纹。
        pass
    return {
        "help_web_settings": {"help_web_admin_username": 用户名, "help_web_admin_password": 密码},
        "database_settings": 数据库配置,
        "__mantou_bot_appid__": 获取当前机器人AppID(来源),
    }


def 获取控制台认证指纹(配置: Any) -> str:
    快照 = 获取控制台会话配置快照(配置)
    快照.pop("__mantou_bot_appid__", None)
    文本 = json.dumps(快照, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(文本.encode("utf-8")).hexdigest()


def 同步控制台会话认证(配置: Any) -> bool:
    """仅相同凭据及数据库的热重载保留登录；签名从不返回网页或日志。"""
    global 控制台会话认证指纹
    新指纹 = 获取控制台认证指纹(配置)
    一致 = bool(控制台会话认证指纹) and hmac.compare_digest(控制台会话认证指纹, 新指纹)
    if not 一致:
        清理消息列表缓存()
        QQ阅读扫码启动代次.clear()
        起点扫码启动代次.clear()
        QQ阅读App登录代次.clear()
        晋江扫码启动代次.clear()
        try:
            asyncio.get_running_loop().create_task(_取消全部QQ阅读网页扫码())
            for scan_id in list(起点扫码会话):
                asyncio.get_running_loop().create_task(_移除起点扫码会话(scan_id))
            asyncio.get_running_loop().create_task(_取消全部QQ阅读App登录())
            asyncio.get_running_loop().create_task(_取消全部晋江网页扫码())
        except RuntimeError:
            pass
        控制台会话.clear()
        控制台会话身份.clear()
        控制台会话最后持久化.clear()
        控制台会话恢复排除.clear()
    控制台会话认证指纹 = 新指纹
    return 一致


def _解析持久会话文本(文本: str) -> tuple[float | None, str, str]:
    """只恢复新格式签名会话，旧记录不在冷启动时自动沿用。"""
    try:
        值 = json.loads(文本)
        if not isinstance(值, dict) or 值.get("version") != 2:
            return None, "管理员", ""
        return float(值["expires_at"]), str(值["username"]), str(值["auth"])
    except (TypeError, ValueError, KeyError):
        return None, "管理员", ""


def _写入持久化控制台会话(会话值: str, 到期时间: float, 用户名: str, 配置: Any) -> None:
    if not 会话值 or not _数据库会话可用(配置):
        return
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 写入运行状态值
        指纹 = 获取控制台认证指纹(配置)
        with _控制台会话存储锁:
            if 会话值 in 控制台会话恢复排除 or not hmac.compare_digest(指纹, 控制台会话认证指纹):
                return
            写入运行状态值(
                配置, 控制台会话命名空间, 会话值,
                json.dumps({"version": 2, "expires_at": 到期时间, "username": 用户名, "auth": 指纹},
                           ensure_ascii=False, separators=(",", ":")),
            )
    except Exception as exc:
        logger.debug("帮助控制台写入持久会话失败：错误类型=%s", type(exc).__name__)


def _删除持久化控制台会话(会话值: str, 配置: Any) -> None:
    if not 会话值 or not _数据库会话可用(配置):
        return
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 删除运行状态值
        with _控制台会话存储锁:
            删除运行状态值(配置, 控制台会话命名空间, 会话值)
    except Exception as exc:
        logger.debug("帮助控制台删除持久会话失败：错误类型=%s", type(exc).__name__)


def _读取持久化控制台会话(配置: Any) -> dict[str, tuple[float, str]]:
    """线程中只读取快照，合并和退出排除在事件循环中执行。"""
    数据库配置 = 配置
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 读取运行状态命名空间, 已配置运行状态数据库
        if not 已配置运行状态数据库(数据库配置):
            return {}
        记录 = 读取运行状态命名空间(数据库配置, 控制台会话命名空间)
        预期指纹 = 获取控制台认证指纹(数据库配置)
        现在 = time.time()
        结果 = {}
        for 会话值, 文本 in 记录.items():
            到期时间, 用户名, 指纹 = _解析持久会话文本(文本)
            if 到期时间 is not None and 到期时间 > 现在 and hmac.compare_digest(指纹, 预期指纹):
                结果[会话值] = (到期时间, 用户名)
        return 结果
    except Exception as exc:
        logger.debug("帮助控制台加载持久会话失败：错误类型=%s", type(exc).__name__)
        return {}


def _清理控制台会话() -> None:
    截止时间 = time.time()
    for scan_id, 扫码状态 in list(夸克网页扫码会话.items()):
        if (
            扫码状态.get("status") in {"success", "expired", "cancelled", "error"}
            and 截止时间 - float(扫码状态.get("updated_at") or 0) > 300
        ):
            夸克网页扫码会话.pop(scan_id, None)
    for scan_id, 状态 in list(QQ阅读网页扫码会话.items()):
        if 状态.get("status") in {"success", "expired", "cancelled", "error", "relogin_rejected"} and 截止时间 - float(状态.get("updated_at") or 0) > 300:
            QQ阅读网页扫码会话.pop(scan_id, None)
    for scan_id, 状态 in list(起点扫码会话.items()):
        if 状态.get("status") in {"success", "expired", "cancelled", "error"} and 截止时间 - float(状态.get("updated_at") or 0) > 300:
            起点扫码会话.pop(scan_id, None)
            if 起点扫码启动代次.get(状态["owner"]) == 状态["generation"]:
                起点扫码启动代次.pop(状态["owner"], None)
    for scan_id, 状态 in list(晋江网页扫码会话.items()):
        if 状态.get("status") in {"success", "expired", "cancelled", "error"} and 截止时间 - float(状态.get("updated_at") or 0) > 300:
            晋江网页扫码会话.pop(scan_id, None)
    for 会话值, 到期时间 in list(控制台会话.items()):
        if 到期时间 <= 截止时间:
            控制台会话恢复排除.add(会话值)
            控制台会话.pop(会话值, None)
            控制台会话身份.pop(会话值, None)
            控制台会话最后持久化.pop(会话值, None)
            _安排控制台后台任务(_删除持久化控制台会话, 会话值, 获取控制台会话配置快照())
            try:
                asyncio.get_running_loop().create_task(
                    _取消夸克网页扫码所有者(会话值)
                )
                asyncio.get_running_loop().create_task(_取消QQ阅读网页扫码所有者(会话值))
                with 绑定机器人作用域(""):
                    asyncio.get_running_loop().create_task(_取消起点扫码所有者(会话值))
                asyncio.get_running_loop().create_task(_取消QQ阅读App登录所有者(会话值))
                asyncio.get_running_loop().create_task(_取消晋江网页扫码所有者(会话值))
            except RuntimeError:
                pass


def _安排控制台后台任务(函数: Any, *参数: Any) -> None:
    """把会话清理/续期写入移出请求事件循环，不让数据库连接阻塞网页响应。"""
    try:
        任务 = asyncio.create_task(_控制台线程执行(函数, *参数))
    except RuntimeError:
        return
    控制台后台任务.add(任务)
    任务.add_done_callback(控制台后台任务.discard)


def _取得请求会话(request: web.Request) -> str:
    _清理控制台会话()
    return str(request.cookies.get(控制台会话Cookie名) or "").strip()


def 创建插件视图媒体令牌(request: web.Request) -> str:
    """为原生插件页生成短期媒体能力令牌，不授予控制台 API 权限。"""
    会话值 = _取得请求会话(request)
    到期时间 = 控制台会话.get(会话值)
    if not 会话值 or 到期时间 is None or 到期时间 <= time.time():
        return ""
    for 令牌, (_, 令牌到期) in tuple(插件视图媒体令牌.items()):
        if 令牌到期 <= time.time():
            插件视图媒体令牌.pop(令牌, None)
    令牌 = secrets.token_urlsafe(32)
    插件视图媒体令牌[令牌] = (会话值, min(到期时间, time.time() + 8 * 60 * 60))
    return 令牌


def _取得插件视图媒体会话(request: web.Request) -> str:
    """媒体资源 URL 只凭绑定到有效控制台登录态的令牌授权。"""
    if request.method not in {"GET", "HEAD"}:
        return ""
    if request.path != "/api/message/media" and not request.path.startswith(
        "/api/message/local-media/"
    ):
        return ""
    令牌 = str(request.query.get("view_token") or "").strip()
    if not 令牌:
        return ""
    记录 = 插件视图媒体令牌.get(令牌)
    if not 记录:
        return ""
    会话值, 到期时间 = 记录
    现在 = time.time()
    if 到期时间 <= 现在 or 控制台会话.get(会话值, 0.0) <= 现在:
        插件视图媒体令牌.pop(令牌, None)
        return ""
    return 会话值


def _请求已授权(request: web.Request) -> bool:
    if not 控制台会话认证指纹 or not hmac.compare_digest(
        控制台会话认证指纹, 获取控制台认证指纹(_当前作用域配置())
    ):
        同步控制台会话认证(_当前作用域配置())
        return False
    会话值 = _取得请求会话(request) or _取得插件视图媒体会话(request)
    if not 会话值:
        return False
    到期时间 = 控制台会话.get(会话值)
    # 持久会话在服务启动阶段一次性恢复；请求路径不再同步访问 MySQL。
    # 这样消息列表和媒体请求不会被数据库连接/查询拖住事件循环。
    if 到期时间 is None or 到期时间 <= time.time():
        控制台会话.pop(会话值, None)
        控制台会话身份.pop(会话值, None)
        控制台会话最后持久化.pop(会话值, None)
        return False
    新到期时间 = time.time() + 控制台会话有效期
    控制台会话[会话值] = 新到期时间
    # 滑动续期仍保留，但最多每小时后台写一次，避免每个 API 请求都触发数据库写入。
    现在 = time.time()
    if 现在 - 控制台会话最后持久化.get(会话值, 0.0) >= 3600:
        控制台会话最后持久化[会话值] = 现在
        _安排控制台后台任务(
            _写入持久化控制台会话,
            会话值,
            新到期时间,
            控制台会话身份.get(会话值, "管理员"),
            获取控制台会话配置快照(),
        )
    return True


def _请求来自同源(request: web.Request) -> bool:
    """浏览器写操作和实时连接只接受当前控制台页面的同源请求。"""
    来源 = str(request.headers.get("Origin") or "").strip()
    主机头 = str(request.headers.get("Host") or "").strip()
    if not 来源 or not 主机头:
        return False
    try:
        来源地址 = urlsplit(来源)
        请求地址 = urlsplit(f"//{主机头}")
        代理协议 = str(request.headers.get("X-Forwarded-Proto") or "").split(",", 1)[0].strip().lower()
        请求协议 = 代理协议 or str(request.scheme or "http").lower()
        if 来源地址.scheme.lower() not in {"http", "https"} or 来源地址.scheme.lower() != 请求协议:
            return False
        if str(来源地址.hostname or "").rstrip(".").lower() != str(请求地址.hostname or "").rstrip(".").lower():
            return False
        来源端口 = 来源地址.port or (443 if 来源地址.scheme.lower() == "https" else 80)
        请求端口 = 请求地址.port or (443 if 请求协议 == "https" else 80)
        return 来源端口 == 请求端口
    except (TypeError, ValueError):
        return False


def _读取当前控制台身份(request: web.Request) -> str:
    """返回当前会话的登录账号；身份摘要可以展示，密码和会话值不出接口。"""
    return 控制台会话身份.get(_取得请求会话(request), "管理员") or "管理员"


def _控制台错误(状态码: int, 文本: str) -> web.Response:
    return web.json_response({"ok": False, "error": 文本}, status=状态码)


async def _处理数据库连接测试(request: web.Request) -> web.Response:
    """测试当前表单，不保存配置，也不创建数据库或表。"""
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return _控制台错误(403, "请求来源无效")
    数据 = await _读取请求JSON(request)
    字段 = (数据 or {}).get("fields")
    if not isinstance(字段, dict) or not 字段 or any(
        名 not in 插件配置字段定义 or 插件配置字段定义[名]["category"] != "database_settings"
        for 名 in 字段
    ):
        return _控制台错误(400, "数据库测试参数无效")
    快照 = 获取控制台会话配置快照()
    try:
        for 名, 值 in 字段.items():
            if 名 == "database_password" and (值 is None or 值 == ""):
                continue
            快照["database_settings"][名] = _校验插件配置字段(名, 值)
    except (ValueError, TypeError):
        return _控制台错误(400, "数据库测试参数无效")
    认证 = 控制台会话认证指纹
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 测试运行状态数据库连接
        结果 = await _控制台线程执行(测试运行状态数据库连接, 快照)
        if not _请求已授权(request) or 认证 != 控制台会话认证指纹:
            return _控制台错误(401, "登录状态已更新，请重新登录")
        return web.json_response({
            "ok": True, "connected": bool(结果["ok"]),
            **{名: 结果[名] for 名 in ("status", "reason", "message", "mysql_code", "version", "tls")},
        }, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        logger.warning("帮助控制台数据库测试失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(502, "数据库测试暂时未完成，请稍后重试")


def _清理聊天确认令牌() -> None:
    现在 = time.monotonic()
    for 令牌, 项 in list(_聊天清理确认会话.items()):
        if 项["expires"] <= 现在 or 项["auth"] != 控制台会话认证指纹:
            _聊天清理确认会话.pop(令牌, None)
    while len(_聊天清理确认会话) >= 128:
        _聊天清理确认会话.pop(next(iter(_聊天清理确认会话)))


async def _读取聊天清理请求(request: web.Request) -> tuple[dict[str, Any] | None, web.Response | None]:
    if not _请求已授权(request):
        return None, _控制台错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return None, _控制台错误(403, "请求来源无效")
    数据 = await _读取请求JSON(request)
    appid = 获取当前机器人AppID()
    if not isinstance(数据, dict) or not appid or 数据.get("appid") != appid:
        return None, _控制台错误(400, "机器人参数无效")
    return 数据, None


async def _处理聊天清理预览(request: web.Request) -> web.Response:
    数据, 错误 = await _读取聊天清理请求(request)
    if 错误 is not None:
        return 错误
    范围 = 数据.get("scope")
    if not isinstance(范围, str) or 范围 not in {"chat", "bot"} or (范围 == "chat" and (
        not isinstance(数据.get("chat_type"), str) or 数据.get("chat_type") not in {"group", "user"}
        or not isinstance(数据.get("chat_id"), str)
        or not 0 < len(数据["chat_id"].strip()) <= 128
        or any(ord(字) < 32 or ord(字) == 127 for 字 in 数据["chat_id"])
    )):
        return _控制台错误(400, "请选择要清理的聊天记录")
    appid, 认证 = 获取当前机器人AppID(), 控制台会话认证指纹
    所有者 = hashlib.sha256(_取得请求会话(request).encode()).hexdigest()
    # 切换范围会取消浏览器请求，但旧的数据库查询仍可能晚于新预览返回。
    标识, 本次 = (所有者, appid), object()
    _聊天清理在途预览[标识] = 本次
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录
        结果 = await 消息记录.准备清理聊天记录(
            appid, 数据.get("chat_type", "") if 范围 == "chat" else "",
            数据.get("chat_id", "").strip() if 范围 == "chat" else "", 范围,
        )
        if not _请求已授权(request) or 认证 != 控制台会话认证指纹:
            return _控制台错误(401, "登录状态已更新，请重新登录")
        if _聊天清理在途预览.get(标识) is not 本次:
            return _控制台错误(409, "统计范围已变更，请重新统计")
        if not 结果.get("ok"):
            return _控制台错误(409, "读取聊天记录失败，请稍后重试")
        _清理聊天确认令牌()
        for 键, 项 in list(_聊天清理确认会话.items()):
            if 项["owner"] == 所有者 and 项["appid"] == appid:
                _聊天清理确认会话.pop(键, None)
        令牌 = secrets.token_urlsafe(32)
        _聊天清理确认会话[令牌] = {"owner": 所有者, "appid": appid, "auth": 认证,
            "expires": time.monotonic() + 120, "preview": 结果}
        签发时间 = time.time()
        return web.json_response({"ok": True, "clear_token": 令牌, "issued_at": 签发时间, "expires_at": 签发时间 + 120,
            "matched_count": int(结果["count"]),
            **{名: 结果[名] for 名 in ("appid", "scope", "chat_id", "chat_type")},
            "boundary": {名: 结果["boundary"][名] for 名 in ("cutoff_id", "origin", "cutoff_order")},
        }, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        logger.warning("帮助控制台聊天清理预览失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "读取聊天记录失败，请稍后重试")
    finally:
        if _聊天清理在途预览.get(标识) is 本次:
            _聊天清理在途预览.pop(标识, None)


async def _完成聊天记录清理(预览: dict[str, Any]) -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    结果 = await 消息记录.执行清理聊天记录(预览)
    if 结果.get("ok"):
        清理消息列表缓存()
    return 结果


def _聊天清理执行结束(任务: asyncio.Task[Any]) -> None:
    _聊天清理执行任务.discard(任务)
    if not 任务.cancelled() and 任务.exception() is not None:
        logger.warning("帮助控制台聊天清理后台失败：错误类型=%s", type(任务.exception()).__name__)


async def _处理聊天记录清理(request: web.Request) -> web.Response:
    数据, 错误 = await _读取聊天清理请求(request)
    if 错误 is not None:
        return 错误
    _清理聊天确认令牌()
    令牌 = 数据.get("clear_token")
    if not isinstance(令牌, str) or len(令牌) > 128:
        return _控制台错误(400, "清理确认已失效，请重新操作")
    项 = _聊天清理确认会话.get(令牌)
    所有者 = hashlib.sha256(_取得请求会话(request).encode()).hexdigest()
    if not 项 or 项["owner"] != 所有者 or 项["appid"] != 获取当前机器人AppID():
        return _控制台错误(409, "清理确认已失效，请重新操作")
    # 先消费再提交，断线或重复请求不得重放删除；业务任务完成事务及内存同步后退出。
    _聊天清理确认会话.pop(令牌, None)
    任务 = asyncio.create_task(_完成聊天记录清理(项["preview"]))
    _聊天清理执行任务.add(任务)
    任务.add_done_callback(_聊天清理执行结束)
    try:
        结果 = await asyncio.shield(任务)
        if not 结果.get("ok"):
            return _控制台错误(409, "清理未完成，请刷新后重试")
        return web.json_response({名: 结果[名] for 名 in (
            "ok", "appid", "scope", "chat_type", "chat_id", "deleted_count", "database_deleted_count",
            "memory_deleted_count", "remaining_count", "cutoff_id", "origin", "cutoff_order",
        )}, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        logger.warning("帮助控制台聊天清理失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "清理未完成，请刷新后重试")


async def _读取请求JSON(request: web.Request) -> dict[str, Any] | None:
    try:
        数据 = await request.json()
    except Exception:
        return None
    if not isinstance(数据, dict):
        return None
    appid = str(request.get("机器人AppID") or "")
    if appid:
        if "appid" in 数据 and str(数据["appid"] or "").strip() != appid:
            raise web.HTTPBadRequest(text="机器人参数不一致")
        数据 = {**数据, "appid": appid}
    return 数据


async def _读取消息发送请求(request: web.Request) -> tuple[dict[str, Any] | None, Path | None]:
    """读取 JSON 或 multipart 消息请求；大文件落临时文件，避免 Base64 内存膨胀。"""
    if not str(request.content_type or '').lower().startswith('multipart/'):
        return await _读取请求JSON(request), None
    数据: dict[str, Any] = {}
    临时路径: Path | None = None
    文本字节数 = 0
    try:
        读取器 = await request.multipart()
        async for 部分 in 读取器:
            名称 = str(部分.name or '').strip()
            if not 名称:
                continue
            文件名 = str(部分.filename or '').strip()
            if 文件名:
                if 临时路径 is not None:
                    while await 部分.read_chunk(size=1024 * 1024):
                        pass
                    continue
                后缀 = re.sub(r'[^A-Za-z0-9.]', '', Path(文件名).suffix.lower())[:12]
                from 功能文件.管理功能.基础功能.数据存储 import 文件缓存

                临时路径 = 文件缓存.创建临时缓存文件("mantou-web-", 后缀)
                try:
                    with 临时路径.open('wb') as 文件句柄:
                        while True:
                            数据块 = await 部分.read_chunk(size=1024 * 1024)
                            if not 数据块:
                                break
                            文件句柄.write(数据块)
                except (Exception, asyncio.CancelledError):
                    临时路径.unlink(missing_ok=True)
                    临时路径 = None
                    raise
                if 名称 == 'image_file':
                    数据['image'] = str(临时路径)
                    数据['image_name'] = 文件名[:160]
                else:
                    数据['media'] = str(临时路径)
                    数据['media_name'] = 文件名[:160]
                continue
            文本 = bytearray()
            while 数据块 := await 部分.read_chunk(size=64 * 1024):
                文本字节数 += len(数据块)
                if 文本字节数 > 64 * 1024:
                    raise ValueError('消息文字参数过长')
                文本.extend(数据块)
            数据[名称] = 文本.decode(部分.get_charset(default='utf-8'))
        for 名称 in ('card', 'ark_fields'):
            值 = 数据.get(名称)
            if isinstance(值, str) and 值.strip().startswith(('{', '[')):
                try:
                    数据[名称] = json.loads(值)
                except (TypeError, ValueError, json.JSONDecodeError):
                    pass
        appid = str(request.get("机器人AppID") or "")
        if appid and "appid" in 数据 and str(数据["appid"] or "").strip() != appid:
            raise web.HTTPBadRequest(text="机器人参数不一致")
        if appid:
            数据["appid"] = appid
        return 数据, 临时路径
    except (Exception, asyncio.CancelledError):
        if 临时路径 is not None:
            临时路径.unlink(missing_ok=True)
        raise


def _允许媒体地址(地址: Any) -> bool:
    """只允许 QQ 媒体域名进入代理，避免把控制台变成开放 URL 转发器。"""
    try:
        from .图床媒体代理 import 是图床文件地址
        if 是图床文件地址(地址):
            return True
        解析 = urlsplit(str(地址 or "").strip())
        主机 = str(解析.hostname or "").rstrip(".").lower()
        if 解析.scheme.lower() not in {"http", "https"} or not 主机:
            return False
        if 解析.username or 解析.password:
            return False
        try:
            IP地址 = ipaddress.ip_address(主机)
            if not IP地址.is_global:
                return False
        except ValueError:
            pass
        return any(
            主机 == 后缀 or 主机.endswith("." + 后缀)
            for 后缀 in 媒体代理主机后缀
        )
    except (TypeError, ValueError):
        return False


def _媒体文件名(值: Any) -> str:
    """过滤响应头中的文件名，避免控制字符或路径穿透。"""
    文本 = unquote(str(值 or "").strip())
    文本 = re.sub(r"[\x00-\x1f\x7f\\/:*?\"<>|]+", "_", 文本).strip(" .")
    return 文本[:160] or "附件文件"


def _识别媒体类型(响应类型: Any, 前缀: bytes, 地址: str, 模式: str) -> str:
    """QQ 下载接口偶尔返回 octet-stream，按文件头补出浏览器需要的图片 MIME。"""
    类型 = str(响应类型 or "").split(";", 1)[0].strip().lower()
    if 类型 and 类型 != "application/octet-stream":
        return 类型
    if 前缀.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if 前缀.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if 前缀.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(前缀) >= 12 and 前缀[:4] == b"RIFF" and 前缀[8:12] == b"WEBP":
        return "image/webp"
    if 前缀.lstrip().startswith(b"<svg") or b"<svg" in 前缀[:512].lower():
        return "image/svg+xml"
    if 模式 in {"image", "avatar"}:
        类型 = mimetypes.guess_type(urlsplit(地址).path)[0] or ""
        if 类型.startswith("image/"):
            return 类型
    elif 模式 == "video":
        类型 = mimetypes.guess_type(urlsplit(地址).path)[0] or ""
        if 类型.startswith("video/"):
            return 类型
    return 类型 or "application/octet-stream"


def _媒体代理缓存键(地址: str) -> str:
    """只在内存中保存地址摘要，避免失败缓存长期保留带签名 URL。"""
    return hashlib.sha256(str(地址 or "").encode("utf-8", errors="ignore")).hexdigest()


def _媒体代理失败缓存命中(缓存键: str) -> bool:
    if not 缓存键:
        return False
    当前时间 = time.monotonic()
    with 媒体代理失败缓存锁:
        for 键, 截止时间 in list(媒体代理失败缓存.items()):
            if float(截止时间 or 0) <= 当前时间:
                媒体代理失败缓存.pop(键, None)
        return float(媒体代理失败缓存.get(缓存键) or 0) > 当前时间


def _记录媒体代理失败(缓存键: str) -> None:
    if not 缓存键:
        return
    当前时间 = time.monotonic()
    with 媒体代理失败缓存锁:
        媒体代理失败缓存[缓存键] = 当前时间 + 媒体代理失败缓存有效期秒
        if len(媒体代理失败缓存) > 媒体代理失败缓存上限:
            最旧键 = min(
                媒体代理失败缓存,
                key=lambda 键: float(媒体代理失败缓存.get(键) or 0),
            )
            媒体代理失败缓存.pop(最旧键, None)


def _清除媒体代理失败(缓存键: str) -> None:
    if not 缓存键:
        return
    with 媒体代理失败缓存锁:
        媒体代理失败缓存.pop(缓存键, None)


async def _媒体上游地址已过期(上游: Any) -> bool:
    """只从完整、有界的 JSON 响应确认 QQ 明确的附件签名过期码。"""
    async def 读取完整响应() -> bytes | None:
        内容 = bytearray()
        while True:
            块 = await 上游.content.read(min(4096, 16 * 1024 + 1 - len(内容)))
            if not 块:
                return bytes(内容)
            内容.extend(块)
            if len(内容) > 16 * 1024:
                return None

    try:
        if int(getattr(上游, "status", 0) or 0) != 400:
            return False
        内容 = await asyncio.wait_for(读取完整响应(), timeout=10)
        if 内容 is None:
            return False
        负载 = json.loads(内容.decode("utf-8"))
        if not isinstance(负载, dict):
            return False
        错误码 = 负载.get("retcode", 负载.get("code"))
        if type(错误码) is int:
            return 错误码 == -5503007
        return isinstance(错误码, str) and 错误码 == "-5503007"
    except asyncio.CancelledError:
        raise
    except (ClientError, asyncio.TimeoutError, TimeoutError, OSError, TypeError, ValueError, UnicodeError):
        return False


def _媒体代理失败响应(模式: str, *, 已过期: bool = False) -> web.Response:
    """保留真实失败状态，使网页可对临时代理失败执行一次直连回退。"""
    return web.Response(
        status=404 if 已过期 else 502,
        text="媒体已过期" if 已过期 else "媒体暂时不可用",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Mantou-Media-Error": "expired" if 已过期 else "temporary",
        },
    )


def _媒体代理请求超时(模式: str) -> ClientTimeout:
    if 模式 == "avatar":
        # 头像使用短预算，避免 CDN 无响应时长时间占用浏览器及上游连接。
        return ClientTimeout(total=5, connect=5, sock_connect=3, sock_read=3, ceil_threshold=6)
    return ClientTimeout(
        total=None if 模式 in {"file", "video"} else 媒体代理超时秒,
        # connect 包含连接池等待；实际新建连接仍单独限制为十秒。
        connect=媒体代理超时秒,
        sock_connect=媒体代理连接超时秒,
        sock_read=媒体代理读取超时秒,
    )


def _解析媒体代理范围(范围: str) -> tuple[int | None, int | None] | None:
    if not 范围:
        return None
    if len(范围) > 128:
        raise ValueError("range_invalid")
    匹配 = re.fullmatch(r"bytes=(\d*)-(\d*)", 范围.strip())
    if not 匹配 or not any(匹配.groups()):
        raise ValueError("range_invalid")
    首, 尾 = 匹配.groups()
    起点 = int(首) if 首 else None
    终点 = int(尾) if 尾 else None
    if (起点 is None and not 终点) or (起点 is not None and 终点 is not None and 终点 < 起点):
        raise ValueError("range_invalid")
    return 起点, 终点


async def _处理消息媒体(request: web.Request) -> web.StreamResponse:
    """在同源会话中转发 QQ 附件，解决签名 URL 的跨域和响应类型问题。"""
    if not _请求已授权(request):
        return web.Response(status=401, text="请先登录控制台")
    地址 = str(request.query.get("src") or "").strip()
    if len(地址) > 8192 or not _允许媒体地址(地址):
        return web.Response(status=400, text="媒体地址无效")
    模式 = str(request.query.get("mode") or "image").strip().lower()
    if 模式 not in {"image", "avatar", "video", "file"}:
        模式 = "file"
    显示图片 = 模式 in {"image", "avatar"}
    范围头 = str(request.headers.get("Range") or "").strip()
    范围列表 = request.headers.getall("Range", []) if hasattr(request.headers, "getall") else ([范围头] if 范围头 else [])
    try:
        范围 = _解析媒体代理范围(范围头)
        if len(范围列表) > 1:
            raise ValueError("range_invalid")
    except ValueError:
        return web.Response(status=416, text="媒体范围无效")
    缓存键 = _媒体代理缓存键(地址)
    if _媒体代理失败缓存命中(缓存键):
        return _媒体代理失败响应(模式, 已过期=True)
    文件名 = _媒体文件名(request.query.get("name"))
    from .图床媒体代理 import 是图床文件地址, 处理图床媒体
    if 是图床文件地址(地址):
        return await 处理图床媒体(request, 地址, 模式, 文件名)
    阶段 = "session"
    已发送 = 0
    上游状态: int | None = None
    响应: web.StreamResponse | None = None
    try:
        超时 = _媒体代理请求超时(模式)
        客户端 = await 获取媒体代理会话()
        阶段 = "upstream_request"
        请求头 = {"Accept": "image/*,application/octet-stream,*/*", "User-Agent": "MantouBot/console-media"}
        if 范围 is not None:
            请求头["Range"] = 范围头
        async with 客户端.get(
            地址,
            allow_redirects=True,
            max_redirects=3,
            timeout=超时,
            headers=请求头,
        ) as 上游:
                上游状态 = int(getattr(上游, "status", 0) or 0)
                最终地址 = str(getattr(上游, "url", 地址) or 地址)
                if not _允许媒体地址(最终地址):
                    return web.Response(status=502, text="媒体地址不可用")
                if 上游.status == 416:
                    响应头 = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
                    无效范围 = re.fullmatch(r"bytes \*/(\d+)", 上游.headers.get("Content-Range", ""))
                    if 无效范围:
                        响应头["Content-Range"] = 无效范围.group(0)
                    return web.Response(status=416, headers=响应头)
                预期范围长度 = None
                内容范围 = ""
                if 上游.status == 206:
                    匹配 = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", 上游.headers.get("Content-Range", ""))
                    if not 匹配:
                        return _媒体代理失败响应(模式)
                    首字节, 尾字节, 总量 = map(int, 匹配.groups())
                    if not 0 <= 首字节 <= 尾字节 < 总量:
                        return _媒体代理失败响应(模式)
                    if 范围 is not None:
                        首, 尾 = 范围
                        预期首 = max(0, 总量 - 尾) if 首 is None else 首
                        预期尾 = 总量 - 1 if 首 is None or 尾 is None else min(尾, 总量 - 1)
                        if (首字节, 尾字节) != (预期首, 预期尾):
                            return _媒体代理失败响应(模式)
                    内容范围 = 匹配.group(0)
                    预期范围长度 = 尾字节 - 首字节 + 1
                if 上游.status not in {200, 206}:
                    # QQ 附件仅在明确返回 -5503007 时才不可恢复；429、403 和
                    # CDN 短暂 4xx 都让前端立即尝试一次原地址，不能进入五分钟负缓存。
                    if await _媒体上游地址已过期(上游):
                        _记录媒体代理失败(缓存键)
                        return _媒体代理失败响应(模式, 已过期=True)
                    return _媒体代理失败响应(模式)
                _清除媒体代理失败(缓存键)
                try:
                    内容长度 = int(上游.headers.get("Content-Length") or 0)
                except (TypeError, ValueError):
                    内容长度 = 0
                if 预期范围长度 is not None:
                    if 上游.headers.get("Content-Length") is not None and 内容长度 != 预期范围长度:
                        return _媒体代理失败响应(模式)
                    内容长度 = 预期范围长度

                阶段 = "read_prefix"
                前缀 = await 上游.content.read(64 * 1024)
                if 预期范围长度 is not None and len(前缀) > 预期范围长度:
                    return _媒体代理失败响应(模式)
                类型 = _识别媒体类型(
                    上游.headers.get("Content-Type"), 前缀, 最终地址, 模式
                )
                if 显示图片 and not 类型.startswith("image/"):
                    return web.Response(status=415, text="不是可预览的图片")
                响应头 = {
                    # 只由登录用户自己的浏览器缓存；服务器不保存收到的图片字节。
                    # 保留已成功展示的 QQ 图片，避免同一带签名地址过期后再次请求变占位。
                    "Cache-Control": "private, max-age=86400, stale-if-error=604800",
                    "X-Content-Type-Options": "nosniff",
                    "Content-Type": 类型,
                }
                if 内容长度 > 0:
                    响应头["Content-Length"] = str(内容长度)
                if 内容范围:
                    响应头["Content-Range"] = 内容范围
                    响应头["Accept-Ranges"] = "bytes"
                elif 上游.headers.get("Accept-Ranges") in {"bytes", "none"}:
                    响应头["Accept-Ranges"] = 上游.headers["Accept-Ranges"]
                if 显示图片 or 模式 == "video":
                    响应头["Content-Disposition"] = "inline"
                else:
                    响应头["Content-Disposition"] = (
                        "attachment; filename*=UTF-8''" + quote(文件名, safe="")
                    )
                响应 = web.StreamResponse(status=上游.status, headers=响应头)
                阶段 = "prepare_response"
                await 响应.prepare(request)
                if 前缀:
                    阶段 = "response_write"
                    await 响应.write(前缀)
                    已发送 += len(前缀)
                阶段 = "upstream_read"
                async for 数据块 in 上游.content.iter_chunked(64 * 1024):
                    if 预期范围长度 is not None and 已发送 + len(数据块) > 预期范围长度:
                        raise ValueError("media_range_length_mismatch")
                    阶段 = "response_write"
                    await 响应.write(数据块)
                    已发送 += len(数据块)
                    阶段 = "upstream_read"
                if 预期范围长度 is not None and 已发送 != 预期范围长度:
                    raise ValueError("media_range_length_mismatch")
                阶段 = "response_eof"
                await 响应.write_eof()
                阶段 = "upstream_release"
                return 响应
    except asyncio.CancelledError:
        raise
    except (ClientError, asyncio.TimeoutError, TimeoutError, OSError, ValueError) as exc:
        # 异步读取与响应写入会抛出同类连接错误，必须在实际 I/O 边界区分方向。
        客户端断开 = 阶段 in {"prepare_response", "response_write", "response_eof"} and isinstance(exc, ConnectionError)
        if 客户端断开:
            logger.debug(
                "帮助控制台媒体请求被客户端中断：模式=%s，阶段=%s，错误类型=%s，上游状态=%s，已发送字节=%d",
                模式, 阶段, type(exc).__name__,
                上游状态 if 上游状态 is not None else "none", 已发送,
            )
        else:
            logger.warning(
                "帮助控制台媒体代理失败：模式=%s，阶段=%s，错误类型=%s，上游状态=%s，已发送字节=%d",
                模式, 阶段, type(exc).__name__,
                上游状态 if 上游状态 is not None else "none", 已发送,
            )
        if 响应 is not None and (响应.prepared or 客户端断开):
            响应.force_close()
            传输 = request.transport
            if 传输 is not None:
                传输.close()
            return 响应
        return _媒体代理失败响应(模式)


本地发送媒体有效期秒 = 3 * 24 * 60 * 60
本地发送媒体清理间隔秒 = 5 * 60
本地发送媒体上次清理时间 = float(globals().get("本地发送媒体上次清理时间", 0.0) or 0.0)
本地发送媒体扩展名 = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".mp4", ".silk", ".dat"})


def _默认本地发送媒体目录() -> Path:
    """返回统一文件缓存下的媒体分类目录。"""
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存

    return 文件缓存.媒体缓存目录


本地发送媒体目录 = _默认本地发送媒体目录()


def _本地发送媒体路径(文件名: Any) -> Path | None:
    名称 = str(文件名 or "").strip()
    if not re.fullmatch(r"[0-9a-f]{32}\.[A-Za-z0-9]{1,8}", 名称, re.IGNORECASE):
        return None
    路径 = (本地发送媒体目录 / 名称).resolve()
    根目录 = 本地发送媒体目录.resolve()
    if 路径.parent != 根目录:
        return None
    return 路径


def _清理本地发送媒体同步(现在: float | None = None) -> None:
    global 本地发送媒体上次清理时间
    是否强制 = 现在 is not None
    当前时间 = float(现在 if 现在 is not None else time.time())
    if not 是否强制 and 当前时间 - 本地发送媒体上次清理时间 < 本地发送媒体清理间隔秒:
        return
    本地发送媒体上次清理时间 = 当前时间
    截止时间 = 当前时间 - 本地发送媒体有效期秒
    try:
        if not 本地发送媒体目录.is_dir():
            return
        for 路径 in 本地发送媒体目录.iterdir():
            if not 路径.is_file() or 路径.suffix.lower() not in 本地发送媒体扩展名:
                continue
            try:
                if 路径.stat().st_mtime < 截止时间:
                    路径.unlink(missing_ok=True)
            except OSError:
                continue
    except OSError:
        return


async def _处理本地发送媒体(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return web.Response(status=401, text="请先登录控制台")
    路径 = _本地发送媒体路径(request.match_info.get("filename"))
    if 路径 is None or not 路径.is_file():
        return web.Response(status=404, text="媒体暂时不可用")
    try:
        # 清理只做后台维护；当前文件用 mtime 单点校验，避免 GET 等待目录扫描。
        _安排控制台后台任务(_清理本地发送媒体同步)
        if not 路径.is_file() or 路径.stat().st_mtime < time.time() - 本地发送媒体有效期秒:
            return web.Response(status=404, text="媒体暂时不可用")
        类型 = mimetypes.guess_type(路径.name)[0] or "application/octet-stream"
        return web.FileResponse(
            路径,
            headers={
                "Cache-Control": "private, max-age=120",
                "Content-Type": 类型,
                "X-Content-Type-Options": "nosniff",
            },
        )
    except OSError:
        return web.Response(status=404, text="媒体暂时不可用")


async def _处理控制台登录(request: web.Request) -> web.Response:
    数据 = await _读取请求JSON(request)
    用户名 = str((数据 or {}).get("username") or "").strip()
    密码 = str((数据 or {}).get("password") or "")
    配置快照 = 获取控制台会话配置快照()
    请求指纹 = 获取控制台认证指纹(配置快照)
    配置用户名, 配置密码 = _读取控制台账号(配置快照)
    if not 配置用户名 or not 配置密码:
        return _控制台错误(503, "登录服务尚未配置")
    # compare_digest 的字符串参数只接受 ASCII，中文账号和密码须按完整字节比较。
    try:
        匹配 = hmac.compare_digest(用户名.encode("utf-8"), 配置用户名.encode("utf-8")) and hmac.compare_digest(
            密码.encode("utf-8"), 配置密码.encode("utf-8")
        )
    except UnicodeEncodeError:
        匹配 = False
    if not 匹配:
        return _控制台错误(401, "账号或密码错误")

    # 登录不走 _请求已授权。配置发生切换时，先让旧凭据及旧数据库的会话失效，
    # 避免正确的首次登录一直拿新指纹和旧值比较。持久化期间再切换仍须拒绝。
    if not hmac.compare_digest(请求指纹, 控制台会话认证指纹):
        同步控制台会话认证(_当前作用域配置())
    _清理控制台会话()
    会话值 = secrets.token_urlsafe(32)
    到期时间 = time.time() + 控制台会话有效期
    控制台会话[会话值] = 到期时间
    控制台会话身份[会话值] = 配置用户名
    await _控制台线程执行(
        _写入持久化控制台会话,
        会话值,
        到期时间,
        配置用户名,
        配置快照,
    )
    if (会话值 in 控制台会话恢复排除 or 会话值 not in 控制台会话
            or not hmac.compare_digest(请求指纹, 控制台会话认证指纹)
            or not hmac.compare_digest(请求指纹, 获取控制台认证指纹(_当前作用域配置()))):
        控制台会话.pop(会话值, None)
        控制台会话身份.pop(会话值, None)
        控制台会话最后持久化.pop(会话值, None)
        return _控制台错误(409, "登录状态已更新，请重新登录")
    控制台会话最后持久化[会话值] = time.time()
    响应 = web.json_response({"ok": True})
    响应.set_cookie(
        控制台会话Cookie名,
        会话值,
        max_age=控制台会话有效期,
        httponly=True,
        samesite="Lax",
        secure=request.secure,
        path="/",
    )
    return 响应


async def _处理控制台退出(request: web.Request) -> web.Response:
    会话值 = _取得请求会话(request)
    配置快照 = 获取控制台会话配置快照()
    if 会话值:
        控制台会话恢复排除.add(会话值)
    控制台会话.pop(会话值, None)
    控制台会话身份.pop(会话值, None)
    控制台会话最后持久化.pop(会话值, None)
    await _取消夸克网页扫码所有者(会话值)
    await _取消QQ阅读网页扫码所有者(会话值)
    await _取消起点扫码所有者(会话值)
    await _取消QQ阅读App登录所有者(会话值)
    await _取消晋江网页扫码所有者(会话值)
    await _控制台线程执行(_删除持久化控制台会话, 会话值, 配置快照)
    响应 = web.json_response({"ok": True})
    响应.del_cookie(控制台会话Cookie名, path="/")
    return 响应


def _读取控制台数据(登录用户名: str = "") -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.基础指令 import 状态功能
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
        已配置运行状态数据库,
        检查运行状态数据库,
    )
    from 功能文件.管理功能.网盘功能 import (
        UC网盘,
        夸克网盘,
        百度网盘,
        网盘Cookie,
        网盘状态,
        小说网盘,
    )
    from 功能文件.管理功能.小说功能.功能 import 小说功能开关

    配置 = _当前作用域配置()
    数据库已配置 = 已配置运行状态数据库(配置)
    数据库状态 = 检查运行状态数据库(配置)
    数据库展示配置 = 获取控制台会话配置快照(配置)["database_settings"]
    QQ登录态摘要: dict[str, Any] = {"configured": False}
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        QQ登录态摘要 = {"editable": 数据库已配置, **QQ阅读.读取QQ阅读账号列表(配置)}
    except Exception as exc:
        logger.warning("帮助控制台 QQ阅读状态读取失败：错误类型=%s", type(exc).__name__)
    小说控制台状态 = 小说功能开关.读取小说功能控制台状态(配置)
    状态 = 小说控制台状态["platforms"]
    平台列表 = [
        {
            "key": 功能名,
            "name": 小说功能开关.功能显示名.get(功能名, 功能名),
            "enabled": bool(状态.get(功能名, True)),
        }
        for 功能名 in 小说功能开关.默认状态
    ]
    网盘定义 = (
        ("UC", "UC网盘", UC网盘.读取UC上传目录),
        ("夸克", "夸克网盘", 夸克网盘.读取夸克上传目录),
        ("百度", "百度网盘", 百度网盘.读取百度上传目录),
    )
    try:
        网盘账号摘要批量 = 网盘Cookie.获取网盘账号摘要批量(配置)
    except Exception as exc:
        logger.warning("帮助控制台网盘账号批量读取失败：错误类型=%s", type(exc).__name__)
        网盘账号摘要批量 = {}
    网盘列表 = []
    当前网盘 = 小说网盘.获取当前主网盘(配置)
    网盘启用状态 = 网盘状态.读取网盘开关批量(配置)
    for 标识, 名称, 读取目录 in 网盘定义:
        try:
            账号摘要 = list(网盘账号摘要批量.get(标识) or [])
            账号数量 = len(账号摘要)
            已配置 = bool(账号摘要)
            目录 = str(读取目录(配置) or "")
            默认账号 = 网盘Cookie.获取默认网盘账号序号(配置, 标识)
        except Exception:
            已配置, 账号数量, 账号摘要, 目录, 默认账号 = False, 0, [], "", 0
        网盘列表.append(
            {
                "key": 标识,
                "name": 名称,
                "configured": 已配置,
                "accounts": int(账号数量),
                "account_summary": 账号摘要,
                "directory": 目录,
                "enabled": bool(网盘启用状态.get(标识, True)),
                "active": 标识 == 当前网盘,
                "default_account": int(默认账号 or 0),
                "selected_account": int(默认账号 or 0),
            }
        )

    host, port = _读取监听配置(配置)
    配置摘要 = _读取插件配置摘要()
    管理员字段 = next(
        (
            字段
            for 字段 in 配置摘要.get("fields", [])
            if 字段.get("key") == "group_file_cleanup_admin_qq"
        ),
        {},
    )
    return {
        "ok": True,
        "version": 控制台版本,
        "updated_at": int(time.time()),
        "auth": {
            "username": str(登录用户名 or "管理员"),
            "role": "控制台管理员",
            "admin_count": int(管理员字段.get("count") or 0),
        },
        "database": {
            "configured": 数据库已配置,
            "status": 数据库状态,
            "address": str(数据库展示配置.get("database_host") or ""),
            "port": str(数据库展示配置.get("database_port") or ""),
            "username": str(数据库展示配置.get("database_user") or ""),
            "name": str(数据库展示配置.get("database_name") or ""),
            "password_configured": bool(数据库展示配置.get("database_password")),
        },
        "novels": {
            "global_enabled": bool(小说控制台状态["global_enabled"]),
            "test_mode": bool(小说控制台状态["test_mode"]),
            "editable": 数据库已配置,
            "platforms": 平台列表,
        },
        "pans": {
            "active": 当前网盘,
            "editable": 数据库已配置,
            "config_editable": bool(配置摘要.get("editable")),
            "items": 网盘列表,
        },
        "server": {
            "listen": f"{host}:{port}",
            "address": _计算帮助网页地址(配置),
            "runtime": 状态功能.格式化系统运行时间(),
            "cpu": 状态功能.格式化系统CPU(),
            "memory": 状态功能.格式化系统内存(),
            "disk": 状态功能.格式化磁盘信息(),
            "os": 状态功能.获取操作系统名称(),
        },
        "config": {
            "help_web_host": host,
            "help_web_port": port,
            "custom_domain": bool(_规范化公开地址(_读取帮助网页字段(配置, "help_web_domain"))),
            "auth_mode": "账号密码 + 会话 Cookie",
            **配置摘要,
        },
        "qq_reader": QQ登录态摘要,
    }


async def _处理控制台数据(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    try:
        数据 = await _控制台线程执行(
            _读取控制台数据, _读取当前控制台身份(request)
        )
        return web.json_response(数据, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        logger.warning("帮助控制台数据读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "控制台数据暂时不可用")


def _解析消息布局布尔值(值: Any, 默认值: bool = False) -> bool:
    if isinstance(值, bool):
        return 值
    if isinstance(值, (int, float)):
        return bool(值)
    文本 = str(值 or "").strip().lower()
    if 文本 in {"1", "true", "yes", "on", "开启"}:
        return True
    if 文本 in {"0", "false", "no", "off", "关闭"}:
        return False
    return 默认值


def _规范化消息布局(布局: Any = None) -> dict[str, Any]:
    来源 = 布局 if isinstance(布局, dict) else {}
    try:
        列表宽度 = int(来源.get("list_width", 消息布局默认值["list_width"]))
    except (TypeError, ValueError):
        列表宽度 = int(消息布局默认值["list_width"])
    try:
        输入高度 = int(
            来源.get("composer_height", 消息布局默认值["composer_height"])
        )
    except (TypeError, ValueError):
        输入高度 = int(消息布局默认值["composer_height"])
    return {
        "list_width": max(220, min(680, 列表宽度)),
        "composer_height": max(96, min(420, 输入高度)),
        "list_collapsed": _解析消息布局布尔值(
            来源.get("list_collapsed"), bool(消息布局默认值["list_collapsed"])
        ),
        "composer_collapsed": _解析消息布局布尔值(
            来源.get("composer_collapsed"),
            bool(消息布局默认值["composer_collapsed"]),
        ),
    }


def _读取消息布局() -> dict[str, Any]:
    默认布局 = _规范化消息布局(消息布局默认值)
    if not _数据库会话可用():
        return 默认布局
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 读取运行状态命名空间

        状态 = 读取运行状态命名空间(_当前作用域配置(), 消息布局命名空间)
        return _规范化消息布局({**默认布局, **状态})
    except Exception as exc:
        logger.debug("帮助控制台消息布局读取失败：错误类型=%s", type(exc).__name__)
        return 默认布局


async def _处理消息布局(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if request.method.upper() == "GET":
        return web.json_response(
            {
                "ok": True,
                "layout": await _控制台线程执行(_读取消息布局),
                "persisted": _数据库会话可用(),
            },
            headers={"Cache-Control": "no-store"},
        )
    数据 = await _读取请求JSON(request)
    if not isinstance(数据, dict):
        return _控制台错误(400, "布局参数无效")
    允许字段 = {
        "list_width",
        "composer_height",
        "list_collapsed",
        "composer_collapsed",
    }
    更新 = {键: 数据[键] for 键 in 允许字段 if 键 in 数据}
    if not 更新:
        return _控制台错误(400, "布局参数无效")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，布局无法保存")

    def _写入布局() -> dict[str, Any]:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 批量写入运行状态值

        当前布局 = _读取消息布局()
        合并布局 = _规范化消息布局({**当前布局, **更新})
        批量写入运行状态值(
            _当前作用域配置(),
            消息布局命名空间,
            {键: 合并布局[键] for 键 in 允许字段},
        )
        return 合并布局

    try:
        布局 = await _控制台线程执行(_写入布局)
        return web.json_response(
            {"ok": True, "layout": 布局, "persisted": True},
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        logger.warning("帮助控制台消息布局保存失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "布局保存失败，请稍后重试")


async def _读取控制台机器人列表(*, 仅缓存: bool, 分项: str = "") -> list[dict[str, Any]]:
    """供已授权的选择页和刷新接口共用，首屏不触发 QQ 请求或数据库查询。"""
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    # 统计只需要当前机器人集合，不能因某个 QQ 实例的网络超时而推迟。
    资料列表 = await 消息记录.获取机器人资料列表(仅缓存=仅缓存 or 分项 == "stats")
    字段 = ("appid",) if 分项 == "stats" else (
        "appid", "platform_id", "id", "username", "avatar", "status", "profile_status",
    )
    资料列表 = [
        {键: str(资料.get(键) or "") for 键 in 字段}
        for 资料 in 资料列表 if isinstance(资料, dict)
    ]
    if 分项 == "profiles":
        return 资料列表
    try:
        统计列表 = await 消息记录.获取机器人消息统计(
            [项["appid"] for 项 in 资料列表], 仅缓存=仅缓存,
        )
        if not isinstance(统计列表, dict):
            统计列表 = {}
    except Exception as 统计异常:
        logger.debug("帮助控制台机器人统计读取失败：错误类型=%s", type(统计异常).__name__)
        统计列表 = {}
    for 项 in 资料列表:
        项["stats"] = 统计列表.get(项["appid"], {
            "group_count": None, "user_count": None, "status": "unavailable",
        })
    return 资料列表


async def _处理机器人资料(request: web.Request) -> web.Response:
    """返回 QQ 官方机器人公开资料；首屏只取本地快照。"""
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    目标AppID = str(request.query.get("appid") or "").strip()
    if 目标AppID and not re.fullmatch(r"[0-9]{4,32}", 目标AppID):
        return _控制台错误(400, "机器人参数无效")
    仅缓存 = request.query.get("summary") == "1"
    try:
        分项 = "" if 仅缓存 else request.query.get("part", "")
        资料列表 = await _读取控制台机器人列表(仅缓存=仅缓存, 分项=分项)
        资料 = next((项 for 项 in 资料列表 if 项.get("appid") == 目标AppID), {}) if 目标AppID else next(iter(资料列表), {})
        return web.json_response(
            {"ok": True, "profile": 资料, "profiles": 资料列表,
             "version": 控制台版本, "auth": {"username": _读取当前控制台身份(request)}},
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        logger.debug("帮助控制台机器人资料读取失败：错误类型=%s", type(exc).__name__)
        if 仅缓存:
            return _控制台错误(500, "机器人列表暂时不可用")
        return web.json_response(
            {"ok": True, "profile": {}, "profiles": [], "version": 控制台版本},
            headers={"Cache-Control": "no-store"},
        )


async def _处理小说开关(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    if 数据 is None or not isinstance(数据.get("enabled"), bool):
        return _控制台错误(400, "请求参数无效")
    功能名 = str(数据.get("key") or "").strip()
    enabled = bool(数据["enabled"])

    def _写入() -> None:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 写入布尔运行状态值
        from 功能文件.管理功能.小说功能.功能 import 小说功能开关

        if 功能名 == "__global__":
            写入布尔运行状态值(
                _当前作用域配置(),
                小说功能开关.状态命名空间,
                小说功能开关.小说总开关状态键,
                enabled,
            )
        elif 功能名 == "__test__":
            写入布尔运行状态值(
                _当前作用域配置(),
                小说功能开关.状态命名空间,
                小说功能开关.管理员测试模式状态键,
                enabled,
            )
        elif 功能名 in 小说功能开关.默认状态:
            小说功能开关.写入小说功能状态(_当前作用域配置(), 功能名, enabled)
        else:
            raise ValueError("unknown feature")

    try:
        await _控制台线程执行(_写入)
        return web.json_response({"ok": True})
    except Exception as exc:
        logger.warning("帮助控制台小说开关写入失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "小说开关保存失败，请检查数据库配置")


async def _处理网盘切换(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，默认网盘不能保存")
    数据 = await _读取请求JSON(request)
    网盘名 = str((数据 or {}).get("key") or "").strip()
    if 网盘名 not in {"UC", "夸克", "百度"}:
        return _控制台错误(400, "网盘参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie, 网盘状态

        网盘已开启 = await _控制台线程执行(
            网盘状态.网盘开关是否开启,
            _当前作用域配置(),
            网盘名,
        )
        if not 网盘已开启:
            return _控制台错误(409, "该网盘已关闭，请先开启")
        可用账号 = await _控制台线程执行(
            网盘Cookie.获取启用网盘账号列表,
            _当前作用域配置(),
            网盘名,
        )
        if not 可用账号:
            return _控制台错误(409, "该网盘没有启用的账号")
    except Exception as exc:
        logger.warning(
            "帮助控制台主网盘开关读取失败：平台=%s，错误类型=%s",
            网盘名,
            type(exc).__name__,
        )
        return _控制台错误(409, "网盘状态暂时不可用")

    def _写入() -> None:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 写入运行状态值

        写入运行状态值(_当前作用域配置(), "novel_share_pan", "active", 网盘名)

    try:
        await _控制台线程执行(_写入)
        return web.json_response({"ok": True})
    except Exception as exc:
        logger.warning("帮助控制台主网盘切换失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "主网盘保存失败，请检查数据库配置")


async def _处理网盘开关(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    if 数据 is None or not isinstance(数据.get("enabled"), bool):
        return _控制台错误(400, "请求参数无效")
    网盘名 = str(数据.get("key") or "").strip()
    if 网盘名 not in {"UC", "夸克", "百度"}:
        return _控制台错误(400, "网盘参数无效")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，网盘开关不能保存")
    启用 = bool(数据["enabled"])
    try:
        from 功能文件.管理功能.网盘功能 import 网盘状态

        await _控制台线程执行(
            网盘状态.写入网盘开关,
            _当前作用域配置(),
            网盘名,
            启用,
        )
        return web.json_response(
            {"ok": True, "enabled": 启用, "message": "网盘开关已更新"}
        )
    except Exception as exc:
        logger.warning("帮助控制台网盘开关写入失败：平台=%s，错误类型=%s", 网盘名, type(exc).__name__)
        return _控制台错误(409, "网盘开关保存失败，请检查数据库配置")


def _规范化网盘平台(平台: Any) -> str:
    文本 = str(平台 or "").strip()
    return {"uc": "UC", "UC": "UC", "夸": "夸克", "夸克": "夸克", "百度": "百度"}.get(
        文本, ""
    )


async def _处理插件配置数据(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    return web.json_response(
        {"ok": True, **_读取插件配置摘要()},
        headers={"Cache-Control": "no-store"},
    )


async def _串行写入插件配置(request: web.Request, 处理函数: Any) -> web.Response:
    配置 = _当前作用域配置()
    # API Keys 为服务共用；所有控制台配置写入共享同一锁，跨机器人也不能丢更新。
    键 = (id(getattr(配置, "基础配置", 配置)), "shared_config")
    项 = _机器人配置请求锁.setdefault(键, {"lock": asyncio.Lock(), "users": 0})
    项["users"] += 1
    try:
        async with 项["lock"]:
            return await 处理函数(request)
    finally:
        项["users"] -= 1
        if 项["users"] == 0 and _机器人配置请求锁.get(键) is 项:
            _机器人配置请求锁.pop(键, None)


async def _处理插件配置写入(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    return await _串行写入插件配置(request, _处理当前机器人配置写入)


def _少年梦账号作用域键(配置: Any) -> tuple[int, str]:
    基础 = getattr(配置, "基础配置", None)
    return id(配置 if 基础 is None else 基础), 获取当前机器人AppID(配置)


def _少年梦登录JSON(数据: dict[str, Any], 状态码: int = 200) -> web.Response:
    return web.json_response(数据, status=状态码, headers={
        "Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer",
    })


async def _等待少年梦配置保存(任务: asyncio.Task[Any]) -> None:
    # 已开始的保存必须收尾；反复取消也不能让写入越过回滚和配置锁。
    while not 任务.done():
        try:
            await asyncio.shield(任务)
        except asyncio.CancelledError:
            continue
        except Exception:
            break
    任务.result()


async def _处理少年梦账号登录(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _少年梦登录JSON({"ok": False, "error": "请先登录控制台"}, 401)
    if not _请求来自同源(request):
        return _少年梦登录JSON({"ok": False, "error": "请求来源无效"}, 403)
    数据 = await _读取请求JSON(request)
    手机号 = 数据.get("phone") if isinstance(数据, dict) else None
    密码 = 数据.get("password") if isinstance(数据, dict) else None
    if (not isinstance(手机号, str) or not re.fullmatch(r"[0-9]{11}", 手机号)
            or not isinstance(密码, str) or not 0 < len(密码) <= 1024):
        return _少年梦登录JSON({"ok": False, "error": "请输入有效的手机号和密码"}, 400)
    配置 = _当前作用域配置()
    appid = 获取当前机器人AppID(配置)
    if not appid or not isinstance(_读取插件配置字典(配置), dict):
        return _少年梦登录JSON({"ok": False, "error": "请先选择机器人"}, 400)
    if not _请求已授权(request):
        return _少年梦登录JSON({"ok": False, "error": "登录状态已更新，请重新登录控制台"}, 401)
    会话值, 认证 = _取得请求会话(request), 控制台会话认证指纹
    键, 代次 = _少年梦账号作用域键(配置), object()
    _少年梦登录请求代次[键] = 代次
    原会话 = _读取插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", "")

    def 仍有效() -> bool:
        return (
            _少年梦登录请求代次.get(键) is 代次
            and _当前作用域配置() is 配置 and 获取当前机器人AppID(配置) == appid
            and _取得请求会话(request) == 会话值 and 控制台会话.get(会话值, 0) > time.time()
            and hmac.compare_digest(认证, 控制台会话认证指纹)
            and hmac.compare_digest(认证, 获取控制台认证指纹(配置))
        )

    async def 保存登录结果(_: web.Request) -> web.Response:
        if not 仍有效() or _读取插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", "") != 原会话:
            return _少年梦登录JSON({"ok": False, "error": "账号设置已更新，请重新登录"}, 409)
        字典 = _读取插件配置字典(配置)
        旧分类 = _复制插件配置值(字典.get("shaoniandream_settings"))
        保存任务 = None
        try:
            _设置插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", 新会话)
            if _插件配置可持久化(配置):
                保存任务 = asyncio.create_task(_持久化插件配置(配置))
                await asyncio.shield(保存任务)
            elif not isinstance(配置, dict):
                raise RuntimeError("config_unavailable")
            if not 仍有效():
                raise PermissionError("session_changed")
        except BaseException as exc:
            if 保存任务 is not None:
                try:
                    await _等待少年梦配置保存(保存任务)
                except BaseException:
                    pass
            if 旧分类 is None:
                字典.pop("shaoniandream_settings", None)
            else:
                字典["shaoniandream_settings"] = 旧分类
            清除 = getattr(配置, "清除待保存字段", None)
            if callable(清除):
                清除()
            if _插件配置可持久化(配置):
                回滚任务 = asyncio.create_task(_持久化插件配置(配置))
                try:
                    await _等待少年梦配置保存(回滚任务)
                except BaseException as 回滚异常:
                    logger.warning("少年梦登录状态保存失败：stage=rollback, error_type=%s", type(回滚异常).__name__)
            if not isinstance(exc, Exception):
                raise
            logger.warning("少年梦登录状态保存失败：stage=save, error_type=%s", type(exc).__name__)
            return _少年梦登录JSON({"ok": False, "error": "少年梦登录状态保存失败，请稍后重试"}, 409)
        return _少年梦登录JSON({"ok": True, "configured": True, "message": "少年梦账号已登录"})

    try:
        from 功能文件.管理功能.小说功能.小说 import 少年梦小说

        if not 仍有效():
            return _少年梦登录JSON({"ok": False, "error": "登录状态已更新，请重新登录控制台"}, 401)
        新会话 = _校验插件配置字段("shaoniandream_session", await 少年梦小说.登录少年梦账号(手机号, 密码))
        return await _串行写入插件配置(request, 保存登录结果)
    except Exception as exc:
        logger.warning("少年梦账号登录失败：stage=login, error_type=%s", type(exc).__name__)
        return _少年梦登录JSON({"ok": False, "error": "少年梦登录失败，请检查账号后重试"}, 502)
    finally:
        if _少年梦登录请求代次.get(键) is 代次:
            _少年梦登录请求代次.pop(键, None)


async def _处理QQ阅读API密钥(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    return await _串行写入插件配置(request, _修改QQ阅读API密钥)


async def _修改QQ阅读API密钥(request: web.Request) -> web.Response:
    from 功能文件.页面功能 import QQ阅读开放接口
    数据 = await _读取请求JSON(request)
    if not isinstance(数据, dict) or 数据.get("action") not in ("generate", "delete"):
        return _控制台错误(400, "密钥操作无效")
    配置 = _当前作用域配置()
    if 配置 is None:
        return _控制台错误(503, "插件配置不可用")
    分类名 = "qq_reader_api_settings"
    字典 = _读取插件配置字典(配置)
    if not isinstance(字典, dict):
        return _控制台错误(503, "插件配置不可用")
    旧分类 = copy.deepcopy(字典.get(分类名))
    keys = QQ阅读开放接口.读取接口密钥(配置)
    新密钥 = ""
    if 数据["action"] == "generate":
        新密钥 = secrets.token_urlsafe(32)
        while 新密钥 in keys:
            新密钥 = secrets.token_urlsafe(32)
        keys.append(新密钥)
    else:
        标识 = 数据.get("id")
        if not isinstance(标识, str) or not re.fullmatch(r"[a-f0-9]{16}", 标识):
            return _控制台错误(400, "密钥标识无效")
        摘要 = QQ阅读开放接口.读取接口密钥摘要(配置)
        匹配 = [key for key, 项 in zip(keys, 摘要) if hmac.compare_digest(项["id"], 标识)]
        if len(匹配) != 1:
            return _控制台错误(404, "密钥不存在")
        keys.remove(匹配[0])
    try:
        _设置插件配置值(配置, 分类名, "qq_reader_api_keys", keys)
        _设置插件配置值(配置, 分类名, "qq_reader_api_key", "")
        if _插件配置可持久化(配置):
            await _持久化插件配置()
        elif not isinstance(配置, dict):
            raise RuntimeError("插件配置不可保存")
    except BaseException as exc:
        if 旧分类 is None:
            字典.pop(分类名, None)
        else:
            字典[分类名] = 旧分类
        清除 = getattr(配置, "清除待保存字段", None)
        if callable(清除):
            清除()
        if isinstance(exc, asyncio.CancelledError):
            raise
        if not isinstance(exc, Exception):
            raise
        logger.warning("QQ阅读API密钥保存失败：error_type=%s", type(exc).__name__)
        return _控制台错误(409, "密钥保存失败，请稍后重试")
    响应 = {"ok": True, "keys": QQ阅读开放接口.读取接口密钥摘要(配置),
            "message": "新 Key 已添加，请立即复制保存，仅显示本次" if 新密钥 else "Key 已撤销"}
    if 新密钥:
        响应["key"] = 新密钥
    return web.json_response(响应, headers={"Cache-Control": "no-store"})


_书源保存前配置: dict[int, dict[str, Any]] = {}


def 已保存的书源配置() -> Any:
    # 机器人配置会在异步落盘前先修改内存。保存失败或取消时，不能短暂开放公网读取。
    return _书源保存前配置.get(id(当前帮助网页配置), 当前帮助网页配置)


async def _处理当前机器人配置写入(request: web.Request) -> web.Response:
    数据 = await _读取请求JSON(request)
    字段数据 = (数据 or {}).get("fields")
    if not isinstance(字段数据, dict) or not 字段数据:
        return _控制台错误(400, "配置参数无效")
    if _当前作用域配置() is None:
        return _控制台错误(503, "插件配置不可用")
    配置字典: dict[str, Any] | None = None
    原配置快照: dict[str, Any] | None = None
    书源保存键 = None
    阶段 = "读取配置"
    try:
        配置字典 = _读取插件配置字典(_当前作用域配置())
        原认证指纹 = 获取控制台认证指纹(_当前作用域配置())
        阶段 = "创建配置快照"
        原配置快照 = (
            _复制插件配置值(配置字典)
            if isinstance(配置字典, dict)
            else None
        )
        待更新: list[tuple[str, dict[str, Any], Any]] = []
        阶段 = "校验配置"
        for 字段名, 原值 in 字段数据.items():
            字段名 = str(字段名 or "").strip()
            定义 = 插件配置字段定义.get(字段名)
            if not 定义:
                raise ValueError("配置字段不支持")
            if 字段名 == "shaoniandream_session" and not 获取当前机器人AppID(_当前作用域配置()):
                raise ValueError("请先选择机器人")
            if 定义.get("secret") and (
                原值 is None or isinstance(原值, str) and (
                    原值 == "" if 字段名 == "image_host_token" else not 原值.strip()
                )
            ):
                continue
            try:
                值 = _校验插件配置字段(字段名, 原值)
            except ValueError as exc:
                if 字段名 == "legado_base_url":
                    return _控制台错误(400, str(exc))
                raise
            待更新.append((字段名, 定义, 值))
        书源字段 = {k: v for k, d, v in 待更新 if d["category"] == "legado_settings"}
        if 书源字段:
            def 书源设置(key):
                return 书源字段.get(key, _读取插件配置值(配置字典, "legado_settings", key))
            if 书源设置("legado_enabled") and not 书源设置("legado_base_url"):
                return _控制台错误(400, "请先填写书源公网地址")
            书源保存键 = id(当前帮助网页配置)
            _书源保存前配置[书源保存键] = {"legado_settings": {
                key: _读取插件配置值(当前帮助网页配置, "legado_settings", key)
                for key in ("legado_enabled", "legado_base_url")
            }}
        已更新 = []
        阶段 = "写入配置"
        # 先完整校验，再一次性写入，避免同一请求中后续字段失败时留下半套配置。
        for 字段名, 定义, 值 in 待更新:
            if 字段名 == "shaoniandream_session":
                _少年梦登录请求代次.pop(_少年梦账号作用域键(_当前作用域配置()), None)
            _设置插件配置值(
                _当前作用域配置(),
                str(定义["category"]),
                字段名,
                值,
            )
            if 字段名 == "qq_reader_api_keys":
                _设置插件配置值(_当前作用域配置(), "qq_reader_api_settings", "qq_reader_api_key", "")
            已更新.append(字段名)
        阶段 = "持久化配置"
        if 已更新 and _插件配置可持久化(_当前作用域配置()):
            await _持久化插件配置()
        elif 已更新 and not isinstance(_当前作用域配置(), dict):
            raise RuntimeError("插件配置没有持久化接口")
        if "group_file_cleanup_admin_qq" in 已更新:
            阶段 = "同步管理员白名单"
            from 功能文件.管理功能.基础功能.插件运行 import 权限工具

            权限工具.同步管理员白名单(_当前作用域配置(), 强制=True)
        return web.json_response(
            {
                "ok": True,
                "updated": 已更新,
                "restart_required": any(
                    键 not in 书源字段
                    and 插件配置字段定义[键]["category"] not in 机器人独立配置分类
                    and not (插件配置字段定义[键]["category"] == "help_web_settings" and 键 in 机器人独立帮助字段)
                    for 键 in 已更新
                ),
                "auth_changed": not hmac.compare_digest(
                    原认证指纹,
                    获取控制台认证指纹(_当前作用域配置()),
                ),
                "message": ("阅读书源设置已保存" if 书源字段 and len(书源字段) == len(已更新)
                            else "配置已保存；共用数据库连接、监听地址和登录账号等变更需重载插件生效"),
            }
        )
    except ValueError:
        return _控制台错误(400, "配置参数无效")
    except asyncio.CancelledError:
        if isinstance(配置字典, dict) and isinstance(原配置快照, dict):
            配置字典.clear()
            配置字典.update(原配置快照)
        清除 = getattr(配置字典, "清除待保存字段", None)
        if callable(清除):
            清除()
        raise
    except Exception as exc:
        if isinstance(配置字典, dict) and isinstance(原配置快照, dict):
            配置字典.clear()
            配置字典.update(原配置快照)
        清除 = getattr(配置字典, "清除待保存字段", None)
        if callable(清除):
            清除()
        logger.warning(
            "帮助控制台插件配置保存失败：阶段=%s，错误类型=%s",
            阶段,
            type(exc).__name__,
        )
        return _控制台错误(409, "配置保存失败，请稍后重试")
    finally:
        if 书源保存键 is not None:
            _书源保存前配置.pop(书源保存键, None)


async def _处理网盘账号列表(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    if not 平台:
        return _控制台错误(400, "网盘参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        if 平台 == "夸克":
            await 网盘Cookie._刷新夸克账号资料(
                _当前作用域配置(),
                强制=request.query.get("refresh") == "1",
            )
        摘要 = await _控制台线程执行(
            网盘Cookie.获取网盘账号摘要, _当前作用域配置(), 平台
        )
        当前序号 = await _控制台线程执行(
            网盘Cookie.获取当前网盘账号序号, _当前作用域配置(), 平台
        )
        return web.json_response(
            {
                "ok": True,
                "platform": 平台,
                "selected_account": 当前序号,
                "default_account": 当前序号,
                "accounts": 摘要,
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        logger.warning("帮助控制台网盘账号读取失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return _控制台错误(500, "网盘账号读取失败")


async def _处理网盘账号新增(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await _读取请求JSON(request)
    Cookie文本 = str((数据 or {}).get("cookie") or "").strip()
    if not 平台 or not Cookie文本:
        return _控制台错误(400, "网盘账号参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        解析结果 = 网盘Cookie.解析网盘Cookie(f"{平台} Cookie: {Cookie文本}")
        if not 解析结果 or 解析结果[0] != 平台 or not 解析结果[1]:
            return _控制台错误(400, "网盘账号格式无效")
        资料保存参数: dict[str, Any] = {}
        if 平台 == "夸克":
            账号资料 = await 网盘Cookie._获取夸克账号资料(
                解析结果[1]
            )
            资料保存参数 = 网盘Cookie._夸克账号资料保存参数(账号资料)
        序号 = await _控制台线程执行(
            网盘Cookie._保存网盘Cookie,
            状态["config"],
            平台,
            解析结果[1],
            **资料保存参数,
        )
        return web.json_response(
            {"ok": True, "index": 序号, "message": f"{平台}账号已保存"}
        )
    except Exception as exc:
        logger.warning("帮助控制台网盘账号保存失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return _控制台错误(409, "网盘账号保存失败，请检查数据库配置")


def _夸克网页扫码状态文案(状态: str) -> str:
    return {
        "waiting": "请使用夸克 App 扫描二维码，二维码有效期为 5 分钟。",
        "saving": "扫码成功，正在读取账号资料并保存。",
        "success": "夸克账号已添加。",
        "expired": "二维码已过期，请重新获取。",
        "cancelled": "扫码已取消。",
        "error": "扫码失败，请重新获取二维码。",
    }.get(状态, "扫码状态暂不可用。")


def _夸克扫码仍有效(状态: dict[str, Any]) -> bool:
    return (
        夸克扫码启动代次.get(状态.get("owner")) == 状态.get("generation")
        and 控制台会话.get(状态.get("session"), 0) > time.time()
        and hmac.compare_digest(获取控制台认证指纹(状态.get("config")), 控制台会话认证指纹)
    )


def _保存夸克扫码账号(状态: dict[str, Any], Cookie: str, 资料: dict[str, Any]) -> int:
    if not _夸克扫码仍有效(状态):
        return 0
    from 功能文件.管理功能.网盘功能 import 网盘Cookie
    return 网盘Cookie._保存网盘Cookie(状态["config"], "夸克", Cookie, **资料)


async def _运行夸克网页扫码(scan_id: str) -> None:
    状态 = 夸克网页扫码会话.get(scan_id)
    if not 状态:
        return
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        Cookie = await 状态["client"].等待登录并获取Cookie(
            状态["token"], timeout=300, interval=2
        )
        if not _夸克扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "saving"
        状态["updated_at"] = time.time()
        账号资料 = await 网盘Cookie._获取夸克账号资料(Cookie)
        资料保存参数 = 网盘Cookie._夸克账号资料保存参数(账号资料)
        序号 = await _控制台线程执行(
            _保存夸克扫码账号,
            状态,
            Cookie,
            资料保存参数,
        )
        if not 序号:
            状态["status"] = "cancelled"
            return
        状态["status"] = "success"
        状态["index"] = int(序号)
        状态["updated_at"] = time.time()
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        状态["updated_at"] = time.time()
        raise
    except TimeoutError:
        状态["status"] = "expired"
        状态["updated_at"] = time.time()
    except Exception as exc:
        阶段 = str(getattr(exc, "阶段", "save" if 状态.get("status") == "saving" else "poll"))
        logger.warning(
            "帮助控制台夸克扫码失败：阶段=%s，错误类型=%s",
            阶段,
            type(exc).__name__,
        )
        状态["status"] = "error"
        状态["updated_at"] = time.time()
    finally:
        状态.pop("token", None)
        try:
            await 状态["client"].关闭()
        except Exception as exc:
            logger.debug("帮助控制台夸克扫码会话关闭失败：错误类型=%s", type(exc).__name__)


async def _移除夸克网页扫码会话(
    scan_id: str, 所有者: str | None = None
) -> bool:
    状态 = 夸克网页扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    if 夸克扫码启动代次.get(状态.get("owner")) == 状态.get("generation"):
        夸克扫码启动代次.pop(状态.get("owner"), None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception as exc:
        logger.debug("帮助控制台夸克扫码会话关闭失败：错误类型=%s", type(exc).__name__)
    夸克网页扫码会话.pop(scan_id, None)
    return True


async def _取消夸克网页扫码所有者(所有者: str) -> None:
    if not 所有者:
        return
    所有者摘要集合 = _待取消扫码所有者(所有者)
    for 摘要 in 所有者摘要集合:
        夸克扫码启动代次.pop(摘要, None)
    for scan_id, 状态 in list(夸克网页扫码会话.items()):
        if 状态.get("owner") in 所有者摘要集合:
            await _移除夸克网页扫码会话(scan_id, 状态.get("owner"))


async def _取消全部夸克网页扫码() -> None:
    夸克扫码启动代次.clear()
    for scan_id in list(夸克网页扫码会话):
        await _移除夸克网页扫码会话(scan_id)


async def _处理夸克网页扫码开始(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if _规范化网盘平台(request.match_info.get("platform")) != "夸克":
        return _控制台错误(400, "网盘参数无效")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，扫码账号不能保存")

    会话值 = _取得请求会话(request)
    await _取消夸克网页扫码所有者(会话值)
    所有者 = _扫码所有者(会话值)
    代次 = secrets.token_urlsafe(16)
    夸克扫码启动代次[所有者] = 代次
    from 功能文件.管理功能.网盘功能 import 网盘Cookie

    客户端 = 网盘Cookie.夸克扫码登录客户端()
    try:
        Token, 登录地址 = await 客户端.获取登录二维码()
        图片字节 = await asyncio.to_thread(
            网盘Cookie.生成夸克登录二维码, 登录地址
        )
    except Exception as exc:
        阶段 = str(getattr(exc, "阶段", "qr"))
        logger.warning(
            "帮助控制台夸克二维码获取失败：阶段=%s，错误类型=%s",
            阶段,
            type(exc).__name__,
        )
        try:
            await 客户端.关闭()
        except Exception as close_exc:
            logger.debug("帮助控制台夸克扫码会话关闭失败：错误类型=%s", type(close_exc).__name__)
        return _控制台错误(502, "夸克二维码获取失败，请稍后重试")

    if 夸克扫码启动代次.get(所有者) != 代次 or 控制台会话.get(会话值, 0) <= time.time():
        await 客户端.关闭()
        return _控制台错误(409, "扫码会话已结束")
    scan_id = secrets.token_urlsafe(24)
    状态: dict[str, Any] = {
        "owner": 所有者,
        "session": 会话值,
        "appid": 获取当前机器人AppID(),
        "config": 获取控制台会话配置快照(),
        "generation": 代次,
        "client": 客户端,
        "token": Token,
        "status": "waiting",
        "updated_at": time.time(),
        "index": 0,
    }
    夸克网页扫码会话[scan_id] = 状态
    状态["task"] = asyncio.create_task(_运行夸克网页扫码(scan_id))
    图片编码 = base64.b64encode(图片字节).decode("ascii")
    return web.json_response(
        {
            "ok": True,
            "scan_id": scan_id,
            "qr_image": f"data:image/png;base64,{图片编码}",
            "status": "waiting",
            "message": _夸克网页扫码状态文案("waiting"),
            "expires_in": 300,
        },
        headers={"Cache-Control": "no-store"},
    )


async def _处理夸克网页扫码状态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if _规范化网盘平台(request.match_info.get("platform")) != "夸克":
        return _控制台错误(400, "网盘参数无效")
    scan_id = str(request.match_info.get("scan_id") or "").strip()
    状态 = 夸克网页扫码会话.get(scan_id)
    所有者 = _扫码所有者(_取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    当前状态 = str(状态.get("status") or "error")
    if 当前状态 in {"success", "expired", "cancelled", "error"}:
        if time.time() - float(状态.get("updated_at") or 0) > 300:
            await _移除夸克网页扫码会话(scan_id, 状态.get("owner"))
            return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    return web.json_response(
        {
            "ok": True,
            "status": 当前状态,
            "message": _夸克网页扫码状态文案(当前状态),
            "index": int(状态.get("index") or 0),
        },
        headers={"Cache-Control": "no-store"},
    )


async def _处理夸克网页扫码取消(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if _规范化网盘平台(request.match_info.get("platform")) != "夸克":
        return _控制台错误(400, "网盘参数无效")
    scan_id = str(request.match_info.get("scan_id") or "").strip()
    if not scan_id:
        await _取消夸克网页扫码所有者(_取得请求会话(request))
        return web.json_response({"ok": True, "message": "扫码会话已结束"})
    所有者 = _扫码所有者(_取得请求会话(request))
    await _移除夸克网页扫码会话(scan_id, 所有者)
    return web.json_response({"ok": True, "message": "扫码会话已结束"})


async def _处理网盘账号删除(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await _读取请求JSON(request)
    序号 = (数据 or {}).get("index")
    凭据引用 = (数据 or {}).get("credential_ref")
    if not 平台 or type(序号) is not int or 序号 < 1:
        return _控制台错误(400, "账号序号无效")
    if not isinstance(凭据引用, str) or not re.fullmatch(r"[0-9a-f]{64}", 凭据引用):
        return _控制台错误(400, "请刷新页面后重新确认要删除的网盘账号")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, 原因 = await _账号受保护写入(
            网盘Cookie._删除网盘账号, _当前作用域配置(), 平台, 序号, 凭据引用=凭据引用
        )
        if not 成功:
            return _控制台错误(409, 原因)
        return web.json_response({"ok": True, "message": "账号已删除"})
    except Exception as exc:
        logger.warning("帮助控制台网盘账号删除失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return _控制台错误(409, "网盘账号删除失败")


async def _处理网盘账号开关(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await _读取请求JSON(request)
    try:
        序号 = int((数据 or {}).get("index"))
    except (TypeError, ValueError):
        序号 = 0
    启用 = (数据 or {}).get("enabled")
    if not 平台 or 序号 < 1 or not isinstance(启用, bool):
        return _控制台错误(400, "网盘账号参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, _ = await _控制台线程执行(
            网盘Cookie._设置网盘账号启用,
            _当前作用域配置(),
            平台,
            序号,
            启用,
        )
        if not 成功:
            return _控制台错误(409, "账号状态保存失败，请检查账号和数据库配置")
        return web.json_response(
            {
                "ok": True,
                "enabled": 启用,
                "message": f"{平台}账号{序号}{'已启用' if 启用 else '已停用'}",
            }
        )
    except Exception as exc:
        logger.warning(
            "帮助控制台网盘账号开关失败：平台=%s，错误类型=%s",
            平台,
            type(exc).__name__,
        )
        return _控制台错误(409, "账号状态保存失败，请检查数据库配置")


async def _处理网盘账号默认(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await _读取请求JSON(request)
    try:
        序号 = int((数据 or {}).get("index"))
    except (TypeError, ValueError):
        序号 = 0
    if not 平台 or 序号 < 1:
        return _控制台错误(400, "网盘账号参数无效")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，默认账号不能保存")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, _ = await _控制台线程执行(
            网盘Cookie.设置默认网盘账号序号,
            _当前作用域配置(),
            平台,
            序号,
        )
        if not 成功:
            return _控制台错误(409, "默认账号设置失败，请检查账号状态和数据库配置")
        return web.json_response(
            {
                "ok": True,
                "default_account": 序号,
                "message": f"{平台}默认账号已更新",
            }
        )
    except Exception as exc:
        logger.warning(
            "帮助控制台网盘默认账号写入失败：平台=%s，错误类型=%s",
            平台,
            type(exc).__name__,
        )
        return _控制台错误(409, "默认账号保存失败，请检查数据库配置")


async def _处理网盘账号选择(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    平台 = _规范化网盘平台((数据 or {}).get("platform"))
    群标识 = str((数据 or {}).get("group_id") or "").strip()
    try:
        序号 = int((数据 or {}).get("index"))
    except (TypeError, ValueError):
        序号 = 0
    if not 平台 or not 群标识 or len(群标识) > 128 or 序号 < 1:
        return _控制台错误(400, "群账号参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, _ = await _控制台线程执行(
            网盘Cookie.设置网盘账号序号按群标识,
            _当前作用域配置(),
            平台,
            序号,
            群标识,
        )
        if not 成功:
            return _控制台错误(409, "群账号选择失败，请检查账号和数据库配置")
        return web.json_response({"ok": True, "message": "群账号选择已保存"})
    except Exception as exc:
        logger.warning("帮助控制台群账号选择失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return _控制台错误(409, "群账号选择失败")


def _构建群网盘选择数据(配置: Any, 群标识: str) -> dict[str, Any]:
    from 功能文件.管理功能.网盘功能 import 网盘Cookie

    return {"ok": True, "editable": _数据库会话可用(), **网盘Cookie.获取群网盘选择摘要(配置, 群标识)}


async def _处理群网盘选择(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    群标识 = str((数据 or {}).get("chat_id") or "").strip()
    操作 = str((数据 or {}).get("action") or "get").strip().lower()
    if not 群标识 or len(群标识) > 128:
        return _控制台错误(400, "群标识无效")
    if 操作 == "get":
        try:
            结果 = await _控制台线程执行(
                _构建群网盘选择数据,
                _当前作用域配置(),
                群标识,
            )
            return web.json_response(结果, headers={"Cache-Control": "no-store"})
        except Exception as exc:
            logger.warning(
                "帮助控制台群网盘选择读取失败：错误类型=%s",
                type(exc).__name__,
            )
            return _控制台错误(500, "群网盘选择读取失败")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，群网盘选择不能保存")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        if 操作 == "reset":
            成功, _ = await _控制台线程执行(
                网盘Cookie.清除群网盘账号选择,
                _当前作用域配置(),
                群标识,
            )
            if not 成功:
                return _控制台错误(409, "群网盘选择清除失败")
            return web.json_response({"ok": True, "message": "已恢复全局默认网盘"})
        if 操作 == "file":
            成功, _ = await _控制台线程执行(网盘Cookie.设置群小说文件直发, _当前作用域配置(), 群标识)
            if not 成功:
                return _控制台错误(409, "群文件直发设置失败")
            return web.json_response({"ok": True, "message": "本群已关闭网盘，小说将直接发送文件"})
        if 操作 != "set":
            return _控制台错误(400, "群网盘操作无效")
        平台 = _规范化网盘平台((数据 or {}).get("platform"))
        try:
            序号 = int((数据 or {}).get("index"))
        except (TypeError, ValueError):
            序号 = 0
        if not 平台 or 序号 < 1:
            return _控制台错误(400, "群网盘账号参数无效")
        成功, _ = await _控制台线程执行(
            网盘Cookie.设置群网盘账号选择,
            _当前作用域配置(),
            平台,
            序号,
            群标识,
        )
        if not 成功:
            return _控制台错误(409, "群网盘选择失败，请检查账号状态")
        return web.json_response({"ok": True, "message": "本群网盘账号已更新"})
    except Exception as exc:
        logger.warning(
            "帮助控制台群网盘选择写入失败：错误类型=%s",
            type(exc).__name__,
        )
        return _控制台错误(409, "群网盘选择保存失败")


async def _处理ZLibrary账号资料(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    try:
        import importlib

        模块 = importlib.import_module("功能文件.管理功能.小说功能.小说.Z-Library小说")
        if request.path == "/api/zlibrary-accounts":
            摘要 = await 模块.获取ZLibrary账号列表(_当前作用域配置())
        else:
            摘要 = await 模块.获取ZLibrary账号摘要(_当前作用域配置(), 刷新=request.method == "POST", 账号标识=request.query.get("account_id", ""))
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        return web.json_response({"ok": True, **摘要}, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})
    except Exception as exc:
        logger.warning("帮助控制台 ZLibrary账号资料读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(502, "账号资料暂不可用，请稍后刷新")


async def _处理ZLibrary账号管理(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，账号未保存")
    数据 = await _读取请求JSON(request)
    if not 数据:
        return _控制台错误(400, "账号参数无效")
    try:
        import importlib
        模块 = importlib.import_module("功能文件.管理功能.小说功能.小说.Z-Library小说")
        函数 = 模块.导入ZLibrary账号 if request.path.endswith("/import") else 模块.管理ZLibrary账号
        摘要 = await 函数(获取控制台会话配置快照(), 数据, lambda: _请求已授权(request))
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        return web.json_response({"ok": True, **摘要}, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})
    except PermissionError:
        return _控制台错误(401, "请重新登录控制台")
    except ValueError as exc:
        # 此业务层 ValueError 只含固定短提示，不含上游响应或凭据。
        允许 = {"账号操作参数无效", "请选择一个账号", "分组或备注过长", "账号已变化或尚未完成注册，请刷新", "请先启用账号", "账号额度未确认或已耗尽，暂不能切换", "账号已变化，请刷新后重试", "每次导入 1～50 个账号", "账号格式无效", "邮箱或密码格式无效", "导入内容包含重复邮箱"}
        return _控制台错误(409, str(exc) if str(exc) in 允许 else "账号参数无效")
    except Exception as exc:
        logger.warning("帮助控制台 ZLibrary账号操作失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(502, "账号操作失败，请刷新列表确认后重试")


def _QQ阅读JSON(数据: dict[str, Any]) -> web.Response:
    return web.json_response(数据, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


async def _处理起点账号(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    配置 = _当前作用域配置()
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        摘要 = await _控制台线程执行(起点小说.读取起点账号摘要, 配置)
        # 已配置账号时顺带刷新一次官方资料（昵称/头像/会员/余额）。
        # 内部有 10 分钟缓存，重复打开页签不会反复请求。
        if 摘要.get("configured") and not (摘要.get("account") or {}).get("profile_updated_at"):
            try:
                摘要 = await asyncio.wait_for(
                    起点小说.异步刷新起点账号资料(配置), timeout=12)
            except Exception as exc:
                logger.debug("帮助控制台 起点资料刷新失败：错误类型=%s",
                             type(exc).__name__)
                # 补查期间账号可能已经更换或清除，避免返回旧卡片。
                摘要 = await _控制台线程执行(起点小说.读取起点账号摘要, 配置)
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        return _QQ阅读JSON({"ok": True, "editable": _数据库会话可用(配置), **摘要})
    except Exception as exc:
        logger.warning("帮助控制台 起点账号读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "起点账号读取失败")


async def _处理起点账号刷新(request: web.Request) -> web.Response:
    """强制刷新起点账号资料（昵称/头像/会员/余额）。"""
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    配置 = _当前作用域配置()
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        摘要 = await asyncio.wait_for(
            起点小说.异步刷新起点账号资料(配置), timeout=20)
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        if not 摘要.get("configured"):
            return _控制台错误(409, "起点账号已变化，请刷新列表")
        if not (摘要.get("account") or {}).get("profile_updated_at"):
            return _控制台错误(502, "起点资料暂不可用，请稍后重试")
        return _QQ阅读JSON({"ok": True, "editable": _数据库会话可用(配置),
                           "message": "起点资料已刷新", **摘要})
    except asyncio.TimeoutError:
        return _控制台错误(504, "起点资料刷新超时，请稍后重试")
    except Exception as exc:
        logger.warning("帮助控制台 起点资料刷新失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(502, "起点资料刷新失败，请稍后重试")


async def _处理起点账号保存(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    配置 = 获取控制台会话配置快照()
    if not _数据库会话可用(配置):
        return _控制台错误(409, "数据库未配置，账号未保存")
    数据 = await _读取请求JSON(request)
    if not isinstance(数据, dict):
        return _控制台错误(400, "账号参数无效")
    cookie = 数据.get("cookie")
    if not isinstance(cookie, str) or not cookie.strip() or len(cookie) > 8192:
        return _控制台错误(400, "请粘贴起点完整 Cookie")
    设备 = 数据.get("device", "")
    if not isinstance(设备, str) or len(设备) > 64:
        return _控制台错误(400, "设备标识应为 16～64 位十六进制字符")
    版本 = 数据.get("revision", "")
    if not isinstance(版本, str) or (版本 and not re.fullmatch(r"[a-f0-9]{64}", 版本)):
        return _控制台错误(400, "请刷新页面后重试")
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        await _取消起点扫码所有者(_取得请求会话(request))
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        摘要 = await _账号受保护写入(起点小说.保存起点账号, 配置, cookie, 版本, 设备)
        return _QQ阅读JSON({"ok": True, "editable": True, "message": "起点账号已保存", **摘要})
    except ValueError as exc:
        if isinstance(exc, 起点小说.起点账号已变化):
            return _控制台错误(409, "起点账号已变化，请刷新列表后重试")
        if str(exc) == "起点设备标识无效":
            return _控制台错误(400, "设备标识应为 16～64 位十六进制字符")
        return _控制台错误(400, "Cookie 里解析不出账号 UID，请确认复制完整")
    except Exception as exc:
        logger.warning("帮助控制台 起点账号保存失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "起点账号保存失败")


async def _处理起点设备保存(request: web.Request) -> web.Response:
    """只修改当前起点账号的设备标识，保留已保存的账号凭据。"""
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    配置 = 获取控制台会话配置快照()
    if not _数据库会话可用(配置):
        return _控制台错误(409, "数据库未配置，设备未保存")
    数据 = await _读取请求JSON(request)
    if not isinstance(数据, dict):
        return _控制台错误(400, "设备参数无效")
    设备 = 数据.get("device")
    if not isinstance(设备, str) or len(设备) > 64:
        return _控制台错误(400, "设备标识应为 16～64 位十六进制字符")
    版本 = 数据.get("revision")
    if not isinstance(版本, str) or not re.fullmatch(r"[a-f0-9]{64}", 版本):
        return _控制台错误(400, "请刷新页面后重试")
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        await _取消起点扫码所有者(_取得请求会话(request))
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        摘要 = await _账号受保护写入(起点小说.保存起点设备, 配置, 设备, 版本)
        return _QQ阅读JSON({"ok": True, "editable": True, "message": "起点设备已保存", **摘要})
    except ValueError as exc:
        if isinstance(exc, 起点小说.起点账号已变化):
            return _控制台错误(409, "起点账号已变化，请刷新列表后重试")
        if str(exc) == "起点设备标识无效":
            return _控制台错误(400, "设备标识应为 16～64 位十六进制字符")
        return _控制台错误(409, "起点账号不存在或已变化，请刷新列表后重试")
    except Exception as exc:
        logger.warning("帮助控制台 起点设备保存失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "起点设备保存失败")


async def _处理起点账号删除(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    配置 = 获取控制台会话配置快照()
    if not _数据库会话可用(配置):
        return _控制台错误(409, "数据库未配置，账号未保存")
    数据 = await _读取请求JSON(request)
    版本 = (数据 or {}).get("revision")
    if not isinstance(版本, str) or not re.fullmatch(r"[a-f0-9]{64}", 版本):
        return _控制台错误(400, "请刷新页面后重新确认要清除的起点账号")
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        await _取消起点扫码所有者(_取得请求会话(request))
        if not _请求已授权(request):
            return _控制台错误(401, "请重新登录控制台")
        摘要 = await _账号受保护写入(起点小说.删除起点账号, 配置, 版本)
        return _QQ阅读JSON({"ok": True, "editable": True, "message": "起点账号已清除", **摘要})
    except ValueError:
        return _控制台错误(409, "起点账号已变化，请刷新列表后重新确认")
    except Exception as exc:
        logger.warning("帮助控制台 起点账号删除失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "起点账号清除失败")


# 起点扫码登录会话：scan_id → 状态。与 QQ阅读 同一套「所有者 + 代次」隔离，
# 只保留一个进行中的扫码，切换机器人或重复点击时旧会话会被取消。
起点扫码会话: dict[str, dict[str, Any]] = globals().get("起点扫码会话") or {}
起点扫码启动代次: dict[str, str] = globals().get("起点扫码启动代次") or {}


def _起点扫码仍有效(状态: dict[str, Any]) -> bool:
    return (
        not 状态.get("cancelled") and 网页服务启动状态 is True
        and bool(状态.get("appid"))
        and 状态["appid"] == 获取当前机器人AppID() == 获取当前机器人AppID(状态["config"])
        and 控制台会话.get(状态["session"], 0) > time.time()
        and hmac.compare_digest(状态["auth"], 控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 获取控制台认证指纹(_当前作用域配置()))
        and 起点扫码启动代次.get(状态["owner"]) == 状态["generation"]
    )


def _起点扫码文案(状态: str) -> str:
    return {
        "waiting": "请打开起点 App，用右上角「扫一扫」扫描二维码并确认登录。",
        "scanned": "二维码已扫描，请在手机上点击确认登录。",
        "saving": "登录成功，正在读取账号信息。",
        "success": "起点账号已通过扫码登录。",
        "expired": "二维码已过期，请重新获取。",
        "cancelled": "扫码已取消。",
        "error": "扫码登录失败，请重新获取二维码。",
    }.get(状态, "请重新获取二维码。")


def _起点扫码响应(scan_id: str, 状态: dict[str, Any]) -> dict[str, Any]:
    当前 = str(状态.get("status") or "waiting")
    if 当前 == "waiting" and getattr(状态["client"], "status", "") == "scanned":
        当前 = "scanned"
    return {
        "ok": True, "scan_id": scan_id, "status": 当前,
        "expires_in": max(0, int(float(状态.get("expires_at") or 0) - time.time())),
        "message": _起点扫码文案(当前),
    }


async def _移除起点扫码会话(scan_id: str, 所有者: str | None = None) -> bool:
    状态 = 起点扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    状态["cancelled"] = True
    if 起点扫码启动代次.get(状态["owner"]) == 状态["generation"]:
        起点扫码启动代次.pop(状态["owner"], None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception:
        pass
    if 起点扫码会话.get(scan_id) is 状态:
        起点扫码会话.pop(scan_id, None)
    return True


async def _取消起点扫码所有者(会话值: str, *, 取消启动: bool = True) -> None:
    if not 会话值:
        return
    所有者集合 = _待取消扫码所有者(会话值)
    if 取消启动:
        for 所有者 in 所有者集合:
            起点扫码启动代次.pop(所有者, None)
    for scan_id, 状态 in list(起点扫码会话.items()):
        if 状态.get("owner") in 所有者集合:
            await _移除起点扫码会话(scan_id, 状态.get("owner"))


async def _取消全部起点扫码() -> None:
    起点扫码启动代次.clear()
    for scan_id in list(起点扫码会话):
        await _移除起点扫码会话(scan_id)


async def _运行起点扫码(scan_id: str) -> None:
    """后台等待扫码确认，成功后解析真实 UID 并保存账号。"""
    状态 = 起点扫码会话[scan_id]
    阶段 = "wait_login"
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        凭据 = await 状态["client"].等待登录并获取凭据(timeout=300, interval=2)
        if not _起点扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "saving"
        状态["updated_at"] = time.time()
        阶段 = "save_account"
        记录 = await asyncio.wait_for(
            起点小说.异步解析扫码账号(凭据["yw_guid"], 凭据["yw_key"],
                                     状态.get("device")), timeout=25)
        if not _起点扫码仍有效(状态):
            状态["status"] = "cancelled"
            return

        def 保存账号() -> dict[str, Any] | None:
            if not _起点扫码仍有效(状态):
                return None
            return 起点小说.保存起点账号记录(状态["config"], 记录, 状态["account_revision"])

        摘要 = await _账号受保护写入(保存账号)
        if 摘要 is None or not _起点扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "success"
        状态["摘要"] = 摘要
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        raise
    except Exception as exc:
        if 阶段 == "wait_login" and (
            getattr(状态["client"], "status", "") == "expired" or time.time() >= 状态["expires_at"]
        ):
            状态["status"] = "expired"
            return
        状态["status"] = "error"
        logger.warning("帮助控制台 起点扫码失败：阶段=%s，错误类型=%s", 阶段, type(exc).__name__)
    finally:
        状态["updated_at"] = time.time()
        try:
            await 状态["client"].关闭()
        except Exception:
            pass


async def _处理起点扫码开始(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，扫码账号无法保存")
    from 功能文件.管理功能.小说功能.小说 import 起点小说

    数据 = await _读取请求JSON(request)
    设备 = (数据 or {}).get("device", "")
    if not isinstance(设备, str) or len(设备) > 64:
        return _控制台错误(400, "设备标识应为 16～64 位十六进制字符")
    会话值 = _取得请求会话(request)
    所有者 = _扫码所有者(会话值)
    代次 = secrets.token_urlsafe(16)
    状态: dict[str, Any] = {
        "owner": 所有者, "session": 会话值, "appid": 获取当前机器人AppID(), "generation": 代次,
        "auth": 控制台会话认证指纹, "config": 获取控制台会话配置快照(), "status": "waiting",
    }
    起点扫码启动代次[所有者] = 代次
    scan_id = ""
    客户端 = None
    已登记 = False
    try:
        await _取消起点扫码所有者(会话值, 取消启动=False)
        if not _起点扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        # 其他控制台若在扫码期间换号或清除，旧二维码不得覆盖新状态。
        状态["account_revision"] = await _控制台线程执行(起点小说.读取起点账号版本, 状态["config"])
        if not _起点扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        设备标识 = 起点小说.规范化起点设备(设备)
        if 设备标识 is None:
            return _控制台错误(400, "设备标识应为 16～64 位十六进制字符")
        客户端 = 起点小说.起点扫码登录客户端(设备=设备标识)
        图片 = await 客户端.获取登录二维码()
        if not _起点扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        状态.update(client=客户端, device=设备标识, updated_at=time.time(), expires_at=time.time() + 300)
        scan_id = secrets.token_urlsafe(24)
        响应 = _QQ阅读JSON({
            **_起点扫码响应(scan_id, 状态),
            "qr_image": "data:image/png;base64," + base64.b64encode(图片).decode("ascii"),
        })
        起点扫码会话[scan_id] = 状态
        状态["task"] = asyncio.create_task(_运行起点扫码(scan_id))
        已登记 = True
        return 响应
    except Exception as exc:
        logger.warning("帮助控制台 起点二维码获取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(502, "起点二维码获取失败，请稍后重试")
    finally:
        if not 已登记:
            if 起点扫码会话.get(scan_id) is 状态:
                起点扫码会话.pop(scan_id, None)
            if 起点扫码启动代次.get(所有者) == 代次:
                起点扫码启动代次.pop(所有者, None)
            if 客户端 is not None:
                try:
                    await 客户端.关闭()
                except Exception:
                    pass


async def _处理起点扫码状态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    scan_id = str(request.query.get("scan_id") or "")
    状态 = 起点扫码会话.get(scan_id)
    所有者 = _扫码所有者(_取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    if not _起点扫码仍有效(状态):
        await _移除起点扫码会话(scan_id, 所有者)
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    响应 = _起点扫码响应(scan_id, 状态)
    if 状态.get("status") == "success" and isinstance(状态.get("摘要"), dict):
        响应["account"] = 状态["摘要"].get("account")
    return _QQ阅读JSON(响应)


async def _处理起点扫码取消(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    scan_id = str((数据 or {}).get("scan_id") or "")
    会话值 = _取得请求会话(request)
    所有者 = _扫码所有者(会话值)
    if not scan_id:
        await _取消起点扫码所有者(会话值)
    else:
        await _移除起点扫码会话(scan_id, 所有者)
    return _QQ阅读JSON({"ok": True, "message": "扫码会话已结束"})


async def _处理QQ阅读登录态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        摘要 = await _控制台线程执行(QQ阅读.读取QQ阅读账号列表, _当前作用域配置())
        return _QQ阅读JSON({"ok": True, "editable": _数据库会话可用(), **摘要})
    except Exception as exc:
        logger.warning("帮助控制台 QQ阅读账号读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "QQ阅读账号读取失败")


QQ阅读重登失败文案 = "重新登录失败，请使用原QQ阅读账号"


def _QQ阅读重登账号ID(数据: dict[str, Any] | None) -> str:
    账号ID = (数据 or {}).get("account_id", "")
    if not isinstance(账号ID, str) or (账号ID and not re.fullmatch(r"qr_[a-f0-9]{20}", 账号ID)):
        raise ValueError("QQ阅读账号参数无效")
    return 账号ID


async def _处理QQ阅读登录态保存(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，账号未保存")
    数据 = await _读取请求JSON(request)
    if not 数据:
        return _控制台错误(400, "账号参数无效")
    文本 = str(数据.get("cookie") or "").strip()
    if not 文本:
        文本 = json.dumps({"ywguid": 数据.get("ywguid"), "ywkey": 数据.get("ywkey")})
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        账号ID = _QQ阅读重登账号ID(数据)
        登录态 = QQ阅读.解析QQ阅读Cookie(文本)
        if not 登录态:
            return _控制台错误(400, "QQ阅读登录态格式无效")
        配置 = 获取控制台会话配置快照()
        try:
            摘要 = await _控制台线程执行(QQ阅读.保存QQ阅读账号, 配置, 登录态, 账号ID)
        except QQ阅读.QQ阅读重登账号错误:
            return _控制台错误(409, QQ阅读重登失败文案)
        try:
            摘要 = await asyncio.wait_for(QQ阅读.刷新QQ阅读账号资料(配置, 账号ID or 摘要["selected_id"]), timeout=20)
        except Exception as exc:
            logger.debug("QQ阅读新账号资料暂未更新：错误类型=%s", type(exc).__name__)
        文案 = "账号已重新登录" if 账号ID else "QQ阅读账号已保存并设为当前账号"
        return _QQ阅读JSON({"ok": True, "message": 文案, **摘要})
    except ValueError:
        return _控制台错误(400, "账号格式或账号身份无效")
    except Exception as exc:
        logger.warning("帮助控制台 QQ阅读账号保存失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "QQ阅读账号保存失败")


async def _QQ阅读账号操作(request: web.Request, 操作: str) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，账号操作未保存")
    数据 = await _读取请求JSON(request)
    账号ID = str((数据 or {}).get("account_id") or "").strip()
    if not 账号ID or len(账号ID) > 80:
        return _控制台错误(400, "请选择QQ阅读账号")
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        配置 = 获取控制台会话配置快照()
        if 操作 == "credential":
            凭据 = await _控制台线程执行(QQ阅读.读取QQ阅读账号凭据, 配置, 账号ID)
            if not 凭据:
                return _控制台错误(404, "QQ阅读账号不存在")
            return _QQ阅读JSON({"ok": True, "ywguid": 凭据["ywguid"], "ywkey": 凭据["ywkey"]})
        if 操作 == "refresh":
            摘要 = await asyncio.wait_for(QQ阅读.刷新QQ阅读账号资料(配置, 账号ID), timeout=25)
        elif 操作 == "enable":
            if not isinstance(数据.get("enabled"), bool):
                return _控制台错误(400, "账号开关参数无效")
            摘要 = await _控制台线程执行(QQ阅读.设置QQ阅读账号启用, 配置, 账号ID, 数据["enabled"])
        else:
            函数 = QQ阅读.删除QQ阅读账号 if 操作 == "delete" else QQ阅读.切换QQ阅读账号
            摘要 = await _控制台线程执行(函数, 配置, 账号ID)
        return _QQ阅读JSON({"ok": True, **摘要})
    except ValueError:
        return _控制台错误(409, "QQ阅读账号状态已变化或资料暂未获取，请刷新后重试")
    except Exception as exc:
        logger.warning("帮助控制台 QQ阅读账号操作失败：阶段=%s，错误类型=%s", 操作, type(exc).__name__)
        return _控制台错误(502 if 操作 == "refresh" else 409, "QQ阅读账号操作失败，请稍后重试")


async def _处理QQ阅读登录态删除(request: web.Request) -> web.Response:
    return await _QQ阅读账号操作(request, "delete")


async def _处理QQ阅读账号选择(request: web.Request) -> web.Response:
    return await _QQ阅读账号操作(request, "select")


async def _处理QQ阅读账号启用(request: web.Request) -> web.Response:
    return await _QQ阅读账号操作(request, "enable")


async def _处理QQ阅读账号刷新(request: web.Request) -> web.Response:
    return await _QQ阅读账号操作(request, "refresh")


async def _处理QQ阅读账号凭据(request: web.Request) -> web.Response:
    return await _QQ阅读账号操作(request, "credential")


async def _移除QQ阅读网页扫码会话(scan_id: str, 所有者: str | None = None) -> bool:
    状态 = QQ阅读网页扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    状态["cancelled"] = True
    if QQ阅读扫码启动代次.get(状态["owner"]) == 状态["generation"]:
        QQ阅读扫码启动代次.pop(状态["owner"], None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception as exc:
        logger.debug("QQ阅读扫码会话关闭失败：错误类型=%s", type(exc).__name__)
    QQ阅读网页扫码会话.pop(scan_id, None)
    return True


async def _取消QQ阅读网页扫码所有者(会话值: str, *, 取消启动: bool = True) -> None:
    if not 会话值:
        return
    所有者集合 = _待取消扫码所有者(会话值)
    if 取消启动:
        for 所有者 in 所有者集合:
            QQ阅读扫码启动代次.pop(所有者, None)
    for scan_id, 状态 in list(QQ阅读网页扫码会话.items()):
        if 状态.get("owner") in 所有者集合:
            await _移除QQ阅读网页扫码会话(scan_id, 状态.get("owner"))


async def _取消全部QQ阅读网页扫码() -> None:
    QQ阅读扫码启动代次.clear()
    for scan_id in list(QQ阅读网页扫码会话):
        await _移除QQ阅读网页扫码会话(scan_id)


def _QQ阅读扫码仍有效(状态: dict[str, Any]) -> bool:
    return (
        not 状态.get("cancelled")
        and 控制台会话.get(状态["session"], 0) > time.time()
        and hmac.compare_digest(状态["auth"], 控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 获取控制台认证指纹(_当前作用域配置()))
        and QQ阅读扫码启动代次.get(状态["owner"]) == 状态["generation"]
    )


def _QQ阅读扫码响应(scan_id: str, 状态: dict[str, Any]) -> dict[str, Any]:
    当前状态 = str(状态.get("status") or "waiting")
    if 当前状态 == "waiting" and getattr(状态["client"], "status", "") == "scanned":
        当前状态 = "scanned"
    文案 = {
        "waiting": "请使用QQ、微信或QQ阅读扫码并确认登录。",
        "scanned": "二维码已扫描，请在扫码的应用中确认登录。",
        "saving": "登录成功，正在保存账号。",
        "success": "账号已重新登录" if 状态.get("target_account_id") else "QQ阅读账号已添加并设为当前账号。",
        "relogin_rejected": QQ阅读重登失败文案,
        "expired": "二维码已过期，请重新获取。",
        "cancelled": "扫码已取消。",
        "error": "扫码登录失败，请重新获取二维码。",
    }
    return {"ok": True, "scan_id": scan_id, "status": 当前状态,
            "account_id": str(状态.get("account_id") or ""),
            "expires_in": max(0, int(状态["expires_at"] - time.time())),
            "message": 文案.get(当前状态, "请重新获取二维码。")}


def _记录QQ阅读扫码失败(客户端: Any, exc: BaseException, 阶段: str) -> None:
    """只记录固定阶段、已知错误标识和数字状态，不输出异常或远端原文。"""
    允许原因 = {
        "qqreader_qr_closed", "qqreader_qr_response_large", "qqreader_qr_http_error",
        "qqreader_qr_session_started", "qqreader_qr_image_invalid",
        "qqreader_qr_reader_credentials_missing", "qqreader_qr_not_started",
        "qqreader_qr_endpoint_invalid", "qqreader_qr_json_invalid",
        "qqreader_qr_request_rejected", "qqreader_qr_data_invalid",
        "qqreader_qr_session_missing",
    }
    原因 = "unexpected_error"
    if isinstance(exc, RuntimeError) and len(exc.args) == 1:
        候选原因 = exc.args[0]
        if type(候选原因) is str and 候选原因 in 允许原因:
            原因 = 候选原因
    if 阶段 not in {"qr_start", "wait_login", "save_account", "refresh_profile"}:
        阶段 = "unknown"
    客户端阶段 = getattr(客户端, "诊断阶段", "unknown")
    if type(客户端阶段) is not str or 客户端阶段 not in {
        "created", "qr_image", "poll", "credentials", "confirmed",
    }:
        客户端阶段 = "unknown"
    HTTP状态 = getattr(客户端, "HTTP状态", None)
    if type(HTTP状态) is not int or not 100 <= HTTP状态 <= 599:
        HTTP状态 = "none"
    状态码 = []
    for 字段 in ("轮询状态", "业务码"):
        值 = getattr(客户端, 字段, None)
        if type(值) is int and -10**12 < 值 < 10**12:
            值 = str(值)
        状态码.append(值 if type(值) is str and re.fullmatch(r"-?[0-9]{1,12}", 值) else "none")
    日志 = logger.debug if 阶段 == "refresh_profile" else logger.warning
    日志(
        "帮助控制台 QQ阅读扫码失败：阶段=%s，客户端阶段=%s，原因=%s，HTTP状态=%s，轮询码=%s，业务码=%s，错误类型=%s",
        阶段, 客户端阶段, 原因, HTTP状态, *状态码, type(exc).__name__,
    )


def _保存QQ阅读扫码账号(状态: dict[str, Any], 登录态: dict[str, Any]) -> dict[str, Any] | None:
    if not _QQ阅读扫码仍有效(状态):
        return None
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    return QQ阅读.保存QQ阅读账号(状态["config"], 登录态, 状态.get("target_account_id", ""))


async def _运行QQ阅读网页扫码(scan_id: str) -> None:
    状态 = QQ阅读网页扫码会话[scan_id]
    阶段 = "wait_login"
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        登录态 = await 状态["client"].等待登录并获取登录态(timeout=300, interval=2)
        if not _QQ阅读扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "saving"
        状态["updated_at"] = time.time()
        阶段 = "save_account"
        try:
            摘要 = await _控制台线程执行(_保存QQ阅读扫码账号, 状态, 登录态)
        except QQ阅读.QQ阅读重登账号错误:
            状态["status"] = "relogin_rejected"
            return
        if 摘要 is None:
            状态["status"] = "cancelled"
            return
        状态["account_id"] = 状态.get("target_account_id") or 摘要["selected_id"]
        阶段 = "refresh_profile"
        try:
            await asyncio.wait_for(QQ阅读.刷新QQ阅读账号资料(状态["config"], 状态["account_id"]), timeout=20)
        except Exception as exc:
            _记录QQ阅读扫码失败(状态["client"], exc, 阶段)
        状态["status"] = "success"
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        raise
    except TimeoutError:
        状态["status"] = "expired"
    except Exception as exc:
        状态["status"] = "error"
        _记录QQ阅读扫码失败(状态["client"], exc, 阶段)
    finally:
        状态["updated_at"] = time.time()
        try:
            await 状态["client"].关闭()
        except Exception as exc:
            logger.debug("QQ阅读扫码会话关闭失败：错误类型=%s", type(exc).__name__)


async def _处理QQ阅读网页扫码开始(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，扫码账号未保存")
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    try:
        账号ID = _QQ阅读重登账号ID(await _读取请求JSON(request))
    except ValueError:
        return _控制台错误(400, "QQ阅读账号参数无效")
    会话值 = _取得请求会话(request)
    所有者 = _扫码所有者(会话值)
    代次 = secrets.token_urlsafe(16)
    QQ阅读扫码启动代次[所有者] = 代次
    await _取消QQ阅读网页扫码所有者(会话值, 取消启动=False)
    状态: dict[str, Any] = {
        "owner": 所有者, "session": 会话值, "appid": 获取当前机器人AppID(), "generation": 代次,
        "auth": 控制台会话认证指纹, "config": 获取控制台会话配置快照(),
        "client": QQ阅读.QQ阅读扫码登录客户端(), "status": "waiting", "target_account_id": 账号ID,
        "updated_at": time.time(), "expires_at": time.time() + 300,
    }
    客户端 = 状态["client"]
    已登记 = False
    try:
        if not _QQ阅读扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        图片 = await 客户端.获取登录二维码()
        if not _QQ阅读扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        scan_id = secrets.token_urlsafe(24)
        QQ阅读网页扫码会话[scan_id] = 状态
        状态["task"] = asyncio.create_task(_运行QQ阅读网页扫码(scan_id))
        已登记 = True
        return _QQ阅读JSON({**_QQ阅读扫码响应(scan_id, 状态),
            "qr_image": "data:image/png;base64," + base64.b64encode(图片).decode("ascii")})
    except Exception as exc:
        _记录QQ阅读扫码失败(客户端, exc, "qr_start")
        return _控制台错误(502, "QQ阅读二维码获取失败，请稍后重试")
    finally:
        if not 已登记:
            try:
                await 客户端.关闭()
            except Exception:
                pass


async def _处理QQ阅读网页扫码状态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    scan_id = str(request.query.get("scan_id") or "")
    状态 = QQ阅读网页扫码会话.get(scan_id)
    所有者 = _扫码所有者(_取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    if not _QQ阅读扫码仍有效(状态):
        await _移除QQ阅读网页扫码会话(scan_id, 所有者)
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    return _QQ阅读JSON(_QQ阅读扫码响应(scan_id, 状态))


async def _处理QQ阅读网页扫码取消(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    scan_id = str((数据 or {}).get("scan_id") or "")
    会话值 = _取得请求会话(request)
    所有者 = _扫码所有者(会话值)
    if not scan_id:
        await _取消QQ阅读网页扫码所有者(会话值)
    else:
        await _移除QQ阅读网页扫码会话(scan_id, 所有者)
    return _QQ阅读JSON({"ok": True, "message": "扫码会话已结束"})


QQ阅读App登录会话: dict[str, dict[str, Any]] = globals().get("QQ阅读App登录会话") or {}
QQ阅读App登录代次: dict[str, str] = globals().get("QQ阅读App登录代次") or {}
QQ阅读App登录取消墓碑: dict[str, float] = globals().get("QQ阅读App登录取消墓碑") or {}
QQ阅读App登录服务代次: int = int(globals().get("QQ阅读App登录服务代次", 0))
QQ阅读App登录取消屏障: float = float(globals().get("QQ阅读App登录取消屏障", 0))


def _QQ阅读AppJSON(数据: dict[str, Any], 状态码: int = 200) -> web.Response:
    return web.json_response(数据, status=状态码, headers={
        "Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer",
    })


def _QQ阅读App所有者(会话值: str) -> str:
    return hashlib.sha256((会话值 + "\x1f" + 获取当前机器人AppID()).encode("utf-8")).hexdigest()


def _QQ阅读App操作ID(值: Any, *, 校验时间: bool = True) -> str:
    if type(值) is not str or not re.fullmatch(r"[0-9]{13}_[a-f0-9]{32}", 值):
        raise ValueError("app_operation_invalid")
    if 校验时间 and not -30 <= time.time() - int(值[:13]) / 1000 <= 300:
        raise ValueError("app_operation_expired")
    return 值


def _清理QQ阅读App取消墓碑() -> None:
    现在 = time.time()
    for 键, 到期 in list(QQ阅读App登录取消墓碑.items()):
        if 到期 <= 现在:
            QQ阅读App登录取消墓碑.pop(键, None)


def _标记QQ阅读App取消(所有者: str, 操作ID: str) -> None:
    global QQ阅读App登录取消屏障
    _清理QQ阅读App取消墓碑()
    到期 = int(操作ID[:13]) / 1000 + 330
    if 到期 <= time.time():
        return
    键 = 所有者 + ":" + 操作ID
    if 键 not in QQ阅读App登录取消墓碑 and len(QQ阅读App登录取消墓碑) >= 1024:
        # 容量满时短暂拒绝新尝试，不丢弃尚有效的取消记录而让迟到请求复活。
        QQ阅读App登录取消屏障 = max(QQ阅读App登录取消屏障, time.time() + 330)
        return
    QQ阅读App登录取消墓碑[键] = 到期


def _QQ阅读App仍有效(状态: dict[str, Any]) -> bool:
    return (
        not 状态.get("cancelled")
        and 网页服务启动状态 is True
        and time.time() < 状态["expires_at"]
        and 状态["service_generation"] == QQ阅读App登录服务代次
        and 控制台会话.get(状态["session"], 0) > time.time()
        and 获取当前机器人AppID() == 状态["appid"]
        and hmac.compare_digest(状态["auth"], 控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 获取控制台认证指纹(_当前作用域配置()))
        and QQ阅读App登录代次.get(状态["owner"]) == 状态["operation_id"]
        and QQ阅读App登录会话.get(状态["owner"]) is 状态
        and 状态["owner"] + ":" + 状态["operation_id"] not in QQ阅读App登录取消墓碑
    )


async def _移除QQ阅读App登录会话(所有者: str, 操作ID: str = "") -> bool:
    状态 = QQ阅读App登录会话.get(所有者)
    if 操作ID:
        _标记QQ阅读App取消(所有者, 操作ID)
    if not 状态 or (操作ID and 状态["operation_id"] != 操作ID):
        return False
    状态["cancelled"] = True
    QQ阅读App登录会话.pop(所有者, None)
    _标记QQ阅读App取消(所有者, 状态["operation_id"])
    if QQ阅读App登录代次.get(所有者) == 状态["operation_id"]:
        QQ阅读App登录代次.pop(所有者, None)
    当前任务 = asyncio.current_task()
    待结束 = []
    for 字段 in ("task", "expiry_task"):
        任务 = 状态.pop(字段, None)
        if isinstance(任务, asyncio.Task) and 任务 is not 当前任务 and not 任务.done():
            任务.cancel()
            待结束.append(任务)
    if 待结束:
        await asyncio.gather(*待结束, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception as exc:
        logger.debug("QQ阅读App登录关闭失败：错误类型=%s", type(exc).__name__)
    return True


async def _取消QQ阅读App登录所有者(会话值: str) -> None:
    if not 会话值:
        return
    当前AppID = 获取当前机器人AppID()
    for 所有者, 状态 in list(QQ阅读App登录会话.items()):
        if 状态["session"] == 会话值 and (not 当前AppID or 状态["appid"] == 当前AppID):
            await _移除QQ阅读App登录会话(所有者, 状态["operation_id"])


async def _取消全部QQ阅读App登录() -> None:
    global QQ阅读App登录服务代次
    QQ阅读App登录服务代次 += 1
    QQ阅读App登录代次.clear()
    for 所有者, 状态 in list(QQ阅读App登录会话.items()):
        await _移除QQ阅读App登录会话(所有者, 状态["operation_id"])
    _清理QQ阅读App取消墓碑()


async def _QQ阅读App登录到期(所有者: str, 操作ID: str, 到期: float) -> None:
    await asyncio.sleep(max(0, 到期 - time.time()))
    await _移除QQ阅读App登录会话(所有者, 操作ID)


async def _读取QQ阅读App请求(request: web.Request, 允许字段: set[str]) -> dict[str, Any]:
    """不缓存请求正文；登录小包严格限长，密码仅交给客户端首次等待前加密。"""
    if request.content_type != "application/json":
        raise ValueError("app_json_invalid")

    def 无重复字段(项目: list[tuple[str, Any]]) -> dict[str, Any]:
        结果: dict[str, Any] = {}
        for 键, 值 in 项目:
            if 键 in 结果:
                raise ValueError("app_json_invalid")
            结果[键] = 值
        return 结果

    async def 读取() -> dict[str, Any]:
        缓冲 = bytearray()
        async for 块 in request.content.iter_chunked(2048):
            缓冲.extend(块)
            if len(缓冲) > 8192:
                raise ValueError("app_json_large")
        数据 = json.loads(缓冲.decode("utf-8"), object_pairs_hook=无重复字段)
        缓冲.clear()
        if not isinstance(数据, dict) or set(数据) - (允许字段 | {"operation_id", "appid"}):
            raise ValueError("app_json_invalid")
        if "appid" in 数据 and 数据.pop("appid") != 获取当前机器人AppID():
            raise ValueError("app_scope_invalid")
        return 数据

    return await asyncio.wait_for(读取(), timeout=10)


def _QQ阅读App字符串(数据: dict[str, Any], 字段: str, 上限: int, *, 去空白: bool = True) -> str:
    值 = 数据.get(字段)
    if type(值) is not str or not 值 or len(值) > 上限:
        raise ValueError("app_parameter_invalid")
    return 值.strip() if 去空白 else 值


def _保存QQ阅读App账号(状态: dict[str, Any], 登录态: dict[str, Any]) -> dict[str, Any] | None:
    if not _QQ阅读App仍有效(状态):
        return None
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    return QQ阅读.保存QQ阅读账号(
        状态["config"], 登录态, 状态["target_account_id"],
        保存校验=lambda: _QQ阅读App仍有效(状态),
    )


async def _处理QQ阅读App登录(request: web.Request, 操作: str) -> web.Response:
    if 网页服务启动状态 is not True:
        return _QQ阅读AppJSON({"ok": False, "error": "服务正在停止，请稍后重试"}, 409)
    if not _请求已授权(request):
        return _QQ阅读AppJSON({"ok": False, "error": "请先登录控制台"}, 401)
    if not _数据库会话可用():
        return _QQ阅读AppJSON({"ok": False, "error": "数据库未配置，账号未保存"}, 409)
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    服务代次 = QQ阅读App登录服务代次
    认证 = 控制台会话认证指纹
    数据: dict[str, Any] = {}
    状态 = None
    结束 = False
    允许字段 = {"send-code": {"phone", "account_id"}, "phone": {"code"},
                "password": {"account", "password", "account_id"}, "challenge": {"ticket", "randstr"}}
    try:
        数据 = await _读取QQ阅读App请求(request, 允许字段[操作])
        操作ID = _QQ阅读App操作ID(数据.get("operation_id"))
        会话值 = _取得请求会话(request)
        所有者 = _QQ阅读App所有者(会话值)
        _清理QQ阅读App取消墓碑()
        if (服务代次 != QQ阅读App登录服务代次 or not hmac.compare_digest(认证, 控制台会话认证指纹)
                or 控制台会话.get(会话值, 0) <= time.time()
                or not hmac.compare_digest(认证, 获取控制台认证指纹(_当前作用域配置()))
                or 所有者 + ":" + 操作ID in QQ阅读App登录取消墓碑):
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        状态 = QQ阅读App登录会话.get(所有者)
        if 操作 in {"send-code", "password"}:
            if 状态 or len(QQ阅读App登录会话) >= 128 or time.time() < QQ阅读App登录取消屏障:
                return _QQ阅读AppJSON({"ok": False, "error": "已有登录过程，请取消后再试"}, 409)
            账号ID = _QQ阅读重登账号ID(数据)
            if 操作 == "send-code":
                手机号 = _QQ阅读App字符串(数据, "phone", 11)
                if not re.fullmatch(r"1[0-9]{10}", 手机号):
                    raise ValueError("app_phone_invalid")
            else:
                _QQ阅读App字符串(数据, "account", 128)
                _QQ阅读App字符串(数据, "password", 1024, 去空白=False)
            状态 = {
                "owner": 所有者, "session": 会话值, "appid": 获取当前机器人AppID(),
                "operation_id": 操作ID, "service_generation": 服务代次, "auth": 认证,
                "config": 获取控制台会话配置快照(), "target_account_id": 账号ID,
                "client": QQ阅读.QQ阅读App登录客户端(), "status": "created",
                "method": "phone" if 操作 == "send-code" else "password",
                "expires_at": min(time.time() + 300, int(操作ID[:13]) / 1000 + 300),
            }
            QQ阅读App登录代次[所有者] = 操作ID
            QQ阅读App登录会话[所有者] = 状态
            状态["expiry_task"] = asyncio.create_task(_QQ阅读App登录到期(所有者, 操作ID, 状态["expires_at"]))
        elif not 状态 or 状态["operation_id"] != 操作ID:
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        if not _QQ阅读App仍有效(状态):
            结束 = True
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        if 状态.get("task") is not None:
            return _QQ阅读AppJSON({"ok": False, "error": "请求正在处理，请稍候"}, 409)
        if (操作 == "phone" and (状态["status"] != "sent" or 状态["method"] != "phone")) or (操作 == "challenge" and 状态["status"] != "challenge"):
            return _QQ阅读AppJSON({"ok": False, "error": "当前验证步骤已更新，请重新开始"}, 409)
        客户端 = 状态["client"]
        状态["task"] = asyncio.current_task()
        if 操作 == "send-code":
            调用 = 客户端.发送手机验证码(手机号)
        elif 操作 == "phone":
            验证码 = _QQ阅读App字符串(数据, "code", 16)
            调用 = 客户端.手机号验证码登录(验证码)
        elif 操作 == "password":
            账号 = _QQ阅读App字符串(数据, "account", 128)
            密码 = _QQ阅读App字符串(数据, "password", 1024, 去空白=False)
            调用 = 客户端.账号密码登录(账号, 密码)
            账号 = 密码 = ""
        else:
            ticket = _QQ阅读App字符串(数据, "ticket", 4096)
            randstr = _QQ阅读App字符串(数据, "randstr", 256)
            调用 = 客户端.提交安全验证(ticket, randstr)
            ticket = randstr = ""
        数据.clear()
        # 密码方法在其首次 await 前完成 App RSA 加密，不跨网络等待保存明文。
        结果 = await 调用
        if not _QQ阅读App仍有效(状态):
            结束 = True
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        if not isinstance(结果, dict):
            raise RuntimeError("qqreader_app_result_invalid")
        当前状态 = 结果.get("status")
        if 当前状态 == "success":
            结束 = True
            登录态 = 结果.pop("login", None)
            if not isinstance(登录态, dict):
                raise RuntimeError("qqreader_app_result_invalid")
            try:
                摘要 = await _控制台线程执行(_保存QQ阅读App账号, 状态, 登录态)
            finally:
                登录态.clear()
                结果.clear()
            if 摘要 is None:
                return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
            return _QQ阅读AppJSON({"ok": True, "status": "success", "operation_id": 操作ID,
                "account_id": str(状态["target_account_id"] or 摘要.get("selected_id") or ""),
                "message": "账号已重新登录" if 状态["target_account_id"] else "QQ阅读账号已添加并设为当前账号"})
        if 当前状态 == "challenge" and 结果.get("captcha_app_id") == "1600000770":
            状态["status"] = "challenge"
            return _QQ阅读AppJSON({"ok": True, "status": "challenge", "operation_id": 操作ID,
                "captcha_app_id": "1600000770", "expires_in": max(0, int(状态["expires_at"] - time.time()))})
        if 当前状态 == "sent":
            状态["status"] = "sent"
            return _QQ阅读AppJSON({"ok": True, "status": "sent", "operation_id": 操作ID,
                "retry_after": 60, "expires_in": max(0, int(状态["expires_at"] - time.time()))})
        raise RuntimeError("qqreader_app_result_invalid")
    except asyncio.CancelledError:
        结束 = True
        raise
    except QQ阅读.QQ阅读重登账号错误:
        结束 = True
        return _QQ阅读AppJSON({"ok": False, "error": QQ阅读重登失败文案}, 409)
    except (ValueError, UnicodeError, TimeoutError):
        结束 = True
        return _QQ阅读AppJSON({"ok": False, "error": "登录参数无效或已过期，请检查后重新开始"}, 400)
    except Exception as exc:
        结束 = True
        原因 = exc.args[0] if isinstance(exc, RuntimeError) and len(exc.args) == 1 and type(exc.args[0]) is str else ""
        提示 = {
            "qqreader_app_action_required": "请先在官方QQ阅读App完成额外验证，再重新登录",
            "qqreader_app_credentials_invalid": "账号、密码或验证码不正确，请检查后重试",
            "qqreader_app_rejected": "登录请求未通过，请在官方QQ阅读App确认后重试",
            "qqreader_app_cooldown": "操作频繁，请稍后再试",
            "qqreader_app_session_expired": "登录过程已过期，请重新开始",
        }.get(原因, "QQ阅读App登录失败，请稍后重新开始")
        logger.warning("帮助控制台 QQ阅读App登录失败：阶段=%s，错误类型=%s", 操作, type(exc).__name__)
        return _QQ阅读AppJSON({"ok": False, "error": 提示}, 409)
    finally:
        数据.clear()
        if 状态 is not None and 状态.get("task") is asyncio.current_task():
            状态.pop("task", None)
        if 结束 and 状态 is not None:
            await _移除QQ阅读App登录会话(状态["owner"], 状态["operation_id"])


async def _处理QQ阅读App发送验证码(request: web.Request) -> web.Response:
    return await _处理QQ阅读App登录(request, "send-code")


async def _处理QQ阅读App手机登录(request: web.Request) -> web.Response:
    return await _处理QQ阅读App登录(request, "phone")


async def _处理QQ阅读App密码登录(request: web.Request) -> web.Response:
    return await _处理QQ阅读App登录(request, "password")


async def _处理QQ阅读App安全验证(request: web.Request) -> web.Response:
    return await _处理QQ阅读App登录(request, "challenge")


async def _处理QQ阅读App登录取消(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _QQ阅读AppJSON({"ok": False, "error": "请先登录控制台"}, 401)
    try:
        数据 = await _读取QQ阅读App请求(request, set())
        操作ID = _QQ阅读App操作ID(数据.get("operation_id"), 校验时间=False)
    except (ValueError, UnicodeError, TimeoutError):
        return _QQ阅读AppJSON({"ok": False, "error": "登录参数无效"}, 400)
    await _移除QQ阅读App登录会话(_QQ阅读App所有者(_取得请求会话(request)), 操作ID)
    return _QQ阅读AppJSON({"ok": True, "message": "登录过程已结束"})



def _STVJSON(数据: dict[str, Any], 状态码: int = 200) -> web.Response:
    return web.json_response(数据, status=状态码, headers={
        "Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer",
    })


def _STV操作错误(异常: Exception, 操作: str) -> web.Response:
    """只返回固定分类提示，不把服务端原文或账号凭据带到浏览器。"""
    分类 = getattr(异常, "category", "")
    if 分类 == "account_changed":
        return _STVJSON({"ok": False, "error": "STV 账号已变化，请刷新列表后重新确认"}, 409)
    if 分类 == "breakthrough_unavailable":
        return _STVJSON({"ok": False, "error": "当前境界未提供可用突破入口，未提交突破；请先查询修为"}, 409)
    logger.warning("帮助控制台 STV账号操作失败：阶段=%s，错误类型=%s", 操作, type(异常).__name__)
    if isinstance(异常, PermissionError):
        return _STVJSON({"ok": False, "error": "登录状态已更新，请重新登录控制台"}, 401)
    if isinstance(异常, ValueError):
        return _STVJSON({"ok": False, "error": "账号或操作参数无效，请检查后重试"}, 400)
    if 分类 in {"operation_unconfirmed", "reward_unconfirmed", "result_unknown"}:
        提示 = "操作结果未确认，请先查询修为或背包，勿重复提交"
    elif 分类 in {"credential_invalid", "account_required", "not_logged_in"}:
        提示 = "账号登录态无效，请重新登录或在官方 App 完成验证"
    elif 分类 in {"database_unavailable", "database_required"}:
        提示 = "数据库暂时不可用，账号设置未保存"
    elif 分类 == "timeout":
        提示 = "STV 查询超时，请稍后重试"
    elif 分类 == "network_error":
        提示 = "STV 网络连接暂时异常，请稍后重试"
    else:
        提示 = "STV 账号操作未完成，请稍后查询状态"
    return _STVJSON({"ok": False, "error": 提示}, 409)


async def _处理STV账号(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _STVJSON({"ok": False, "error": "请先登录控制台"}, 401)
    状态 = _晋江操作上下文(request)
    try:
        from 功能文件.管理功能.小说功能.小说 import STV小说

        摘要 = await STV小说.读取STV账号摘要(状态["config"])
        if not _晋江操作仍有效(状态):
            raise PermissionError()
        return _STVJSON({"ok": True, "editable": _数据库会话可用(状态["config"]), **摘要})
    except Exception as exc:
        return _STV操作错误(exc, "summary")


async def _STV修改请求(request: web.Request, 操作: str) -> web.Response:
    if not _请求已授权(request):
        return _STVJSON({"ok": False, "error": "请先登录控制台"}, 401)
    if not _请求来自同源(request):
        return _STVJSON({"ok": False, "error": "请求来源无效"}, 403)
    if not _数据库会话可用():
        return _STVJSON({"ok": False, "error": "数据库未配置，账号设置未保存"}, 409)
    数据 = await _读取请求JSON(request)
    if not isinstance(数据, dict):
        return _STVJSON({"ok": False, "error": "请求参数无效"}, 400)
    状态 = _晋江操作上下文(request)
    仍有效 = lambda: _晋江操作仍有效(状态)
    try:
        from 功能文件.管理功能.小说功能.小说 import STV小说

        if not 仍有效():
            raise PermissionError()
        if 操作 == "auth":
            动作 = 数据.get("action")
            用户名, 密码, 重复密码 = 数据.get("username"), 数据.get("password"), 数据.get("repeat_password", "")
            if (动作 not in {"login", "register"} or not isinstance(用户名, str)
                    or not 0 < len(用户名.strip()) <= 128 or not isinstance(密码, str)
                    or not 0 < len(密码) <= 4096 or not isinstance(重复密码, str)
                    or len(重复密码) > 4096 or (动作 == "register" and 密码 != 重复密码)):
                raise ValueError()
            摘要 = await STV小说.登录STV账号(
                状态["config"], 用户名, 密码, 注册=动作 == "register", 重复密码=重复密码,
                提交前校验=仍有效,
            )
            响应 = {"ok": True, "editable": True, **摘要}
        elif 操作 == "delete":
            版本 = 数据.get("revision")
            if (数据.get("action") != "delete" or set(数据) - {"action", "revision", "appid"}
                    or not isinstance(版本, str) or not re.fullmatch(r"[a-f0-9]{64}", 版本)):
                return _STVJSON({"ok": False, "error": "请刷新页面后重新确认要删除的 STV 账号"}, 400)
            摘要 = await STV小说.删除STV账号(状态["config"], 预期版本=版本, 提交前校验=仍有效)
            响应 = {"ok": True, "editable": True, **摘要}
        else:
            动作 = 数据.get("action")
            if 动作 in {"online", "rewards"}:
                if not isinstance(数据.get("enabled"), bool):
                    raise ValueError()
                摘要 = await STV小说.设置STV开关(
                    状态["config"], 名称=动作, 启用=数据["enabled"], 提交前校验=仍有效,
                )
                响应 = {"ok": True, "editable": True, **摘要}
            elif 动作 in {"refresh", "cultivation", "breakthrough", "inventory", "item", "use"}:
                物品ID = 数据.get("item_id", "")
                if not isinstance(物品ID, str) or len(物品ID) > 128 or (动作 in {"item", "use"} and not 物品ID.strip()):
                    raise ValueError()
                操作结果 = await STV小说.执行STV账号操作(
                    状态["config"], 操作=动作, 物品ID=物品ID, 提交前校验=仍有效, 附带摘要=True,
                )
                响应 = {"ok": True, "editable": True, **操作结果["summary"], "result": 操作结果["result"]}
            else:
                raise ValueError()
        if not 仍有效():
            raise PermissionError()
        return _STVJSON(响应)
    except Exception as exc:
        return _STV操作错误(exc, 操作)


async def _处理STV账号登录(request: web.Request) -> web.Response:
    return await _STV修改请求(request, "auth")


async def _处理STV账号删除(request: web.Request) -> web.Response:
    return await _STV修改请求(request, "delete")


async def _处理STV账号操作(request: web.Request) -> web.Response:
    return await _STV修改请求(request, "action")


def _晋江JSON(数据: dict[str, Any]) -> web.Response:
    return web.json_response(数据, headers={
        "Cache-Control": "no-store", "Pragma": "no-cache", "Referrer-Policy": "no-referrer",
    })


def _晋江操作上下文(request: web.Request) -> dict[str, Any]:
    return {
        "session": _取得请求会话(request), "auth": 控制台会话认证指纹,
        "appid": 获取当前机器人AppID(), "config": 获取控制台会话配置快照(),
    }


def _晋江操作仍有效(状态: dict[str, Any]) -> bool:
    return (
        bool(状态.get("appid")) and not 状态.get("cancelled")
        and 控制台会话.get(状态["session"], 0) > time.time()
        and 状态["appid"] == 获取当前机器人AppID(状态["config"])
        and hmac.compare_digest(状态["auth"], 控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 获取控制台认证指纹(_当前作用域配置()))
    )


async def _账号受保护写入(函数: Any, *参数: Any, **关键字参数: Any) -> Any:
    """取消时等待已接受的写库结束，避免旧任务覆盖随后提交的新账号。"""
    async def 执行写入() -> tuple[bool, Any]:
        try:
            return True, await _控制台线程执行(函数, *参数, **关键字参数)
        except Exception as exc:
            # 被取消的 shield 在部分 Python 版本会打印内部异常；统一由请求层受控处理。
            return False, exc

    任务 = asyncio.create_task(执行写入())
    try:
        成功, 结果 = await asyncio.shield(任务)
    except asyncio.CancelledError:
        # 注销、替换扫码和停止服务可能同时取消同一个任务，重复取消也不得遗留写线程。
        while not 任务.done():
            try:
                await asyncio.shield(任务)
            except asyncio.CancelledError:
                continue
        raise
    if not 成功:
        raise 结果
    return 结果


async def _刷新晋江网页账号资料(状态: dict[str, Any], 账号ID: str) -> dict[str, Any]:
    from 功能文件.管理功能.小说功能.小说 import 晋江小说

    凭据 = await _控制台线程执行(晋江小说.读取晋江账号凭据, 状态["config"], 账号ID)
    if not 凭据 or not _晋江操作仍有效(状态):
        raise PermissionError("账号状态已变化")
    资料 = await asyncio.wait_for(晋江小说.查询晋江账号资料(凭据), timeout=25)
    if not _晋江操作仍有效(状态):
        raise PermissionError("会话已结束")
    await _账号受保护写入(
        晋江小说.合并晋江账号资料, 状态["config"], 凭据, 资料,
        提交前校验=lambda: _晋江操作仍有效(状态),
    )
    return await _控制台线程执行(晋江小说.读取晋江账号列表, 状态["config"])


async def _处理晋江登录态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    状态 = _晋江操作上下文(request)
    try:
        from 功能文件.管理功能.小说功能.小说 import 晋江小说

        摘要 = await _控制台线程执行(晋江小说.读取晋江账号列表, 状态["config"])
        if not _晋江操作仍有效(状态):
            return _控制台错误(401, "请重新登录控制台")
        return _晋江JSON({"ok": True, "editable": _数据库会话可用(状态["config"]), **摘要})
    except Exception as exc:
        logger.warning("帮助控制台 晋江账号读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "晋江账号读取失败")


async def _处理晋江登录态保存(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，账号未保存")
    数据 = await _读取请求JSON(request)
    if not 数据 or not isinstance(数据.get("select", True), bool):
        return _控制台错误(400, "账号参数无效")
    if not isinstance(数据.get("token"), str) or not isinstance(数据.get("readerId"), (str, int)) or isinstance(数据.get("readerId"), bool):
        return _控制台错误(400, "晋江登录态格式无效")
    状态 = _晋江操作上下文(request)
    try:
        from 功能文件.管理功能.小说功能.小说 import 晋江小说

        摘要 = await _账号受保护写入(
            晋江小说.保存晋江账号, 状态["config"],
            {"token": 数据["token"], "readerId": 数据["readerId"]},
            str(数据.get("account_id") or ""), 数据.get("select", True),
            提交前校验=lambda: _晋江操作仍有效(状态),
        )
        if not _晋江操作仍有效(状态):
            return _控制台错误(401, "请重新登录控制台")
        return _晋江JSON({"ok": True, "editable": True, "message": "晋江账号已保存", **摘要})
    except PermissionError:
        return _控制台错误(401, "请重新登录控制台")
    except ValueError:
        return _控制台错误(400, "晋江账号格式或身份无效")
    except Exception as exc:
        logger.warning("帮助控制台 晋江账号保存失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "晋江账号保存失败")


async def _晋江账号操作(request: web.Request, 操作: str) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，账号操作未保存")
    数据 = await _读取请求JSON(request)
    账号ID = str((数据 or {}).get("account_id") or "").strip()
    if not 账号ID or len(账号ID) > 80:
        return _控制台错误(400, "请选择晋江账号")
    状态 = _晋江操作上下文(request)
    try:
        from 功能文件.管理功能.小说功能.小说 import 晋江小说

        if 操作 == "refresh":
            摘要 = await _刷新晋江网页账号资料(状态, 账号ID)
        elif 操作 == "enable":
            if not isinstance(数据.get("enabled"), bool):
                return _控制台错误(400, "账号开关参数无效")
            摘要 = await _账号受保护写入(
                晋江小说.设置晋江账号启用, 状态["config"], 账号ID, 数据["enabled"],
                提交前校验=lambda: _晋江操作仍有效(状态),
            )
        else:
            函数 = 晋江小说.删除晋江账号 if 操作 == "delete" else 晋江小说.切换晋江账号
            摘要 = await _账号受保护写入(
                函数, 状态["config"], 账号ID, 提交前校验=lambda: _晋江操作仍有效(状态),
            )
        if not _晋江操作仍有效(状态):
            return _控制台错误(401, "请重新登录控制台")
        return _晋江JSON({"ok": True, "editable": True, **摘要})
    except PermissionError:
        return _控制台错误(401, "请重新登录控制台")
    except ValueError:
        return _控制台错误(409, "晋江账号状态已变化，请刷新后重试")
    except Exception as exc:
        logger.warning("帮助控制台 晋江账号操作失败：阶段=%s，错误类型=%s", 操作, type(exc).__name__)
        return _控制台错误(502 if 操作 == "refresh" else 409, "晋江账号操作失败，请稍后重试")


async def _处理晋江登录态删除(request: web.Request) -> web.Response:
    return await _晋江账号操作(request, "delete")


async def _处理晋江账号选择(request: web.Request) -> web.Response:
    return await _晋江账号操作(request, "select")


async def _处理晋江账号启用(request: web.Request) -> web.Response:
    return await _晋江账号操作(request, "enable")


async def _处理晋江账号刷新(request: web.Request) -> web.Response:
    return await _晋江账号操作(request, "refresh")


def _晋江扫码仍有效(状态: dict[str, Any]) -> bool:
    return _晋江操作仍有效(状态) and 晋江扫码启动代次.get(状态["owner"]) == 状态["generation"]


async def _移除晋江网页扫码会话(scan_id: str, 所有者: str | None = None) -> bool:
    状态 = 晋江网页扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    状态["cancelled"] = True
    if 晋江扫码启动代次.get(状态["owner"]) == 状态["generation"]:
        晋江扫码启动代次.pop(状态["owner"], None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].close()
    except Exception as exc:
        logger.debug("晋江扫码会话关闭失败：错误类型=%s", type(exc).__name__)
    if 晋江网页扫码会话.get(scan_id) is 状态:
        晋江网页扫码会话.pop(scan_id, None)
    return True


async def _取消晋江网页扫码所有者(会话值: str, *, 取消启动: bool = True) -> None:
    if not 会话值:
        return
    所有者集合 = _待取消扫码所有者(会话值)
    if 取消启动:
        for 所有者 in 所有者集合:
            晋江扫码启动代次.pop(所有者, None)
    for scan_id, 状态 in list(晋江网页扫码会话.items()):
        if 状态.get("owner") in 所有者集合:
            await _移除晋江网页扫码会话(scan_id, 状态.get("owner"))


async def _取消全部晋江网页扫码() -> None:
    晋江扫码启动代次.clear()
    for scan_id in list(晋江网页扫码会话):
        await _移除晋江网页扫码会话(scan_id)


def _晋江扫码响应(scan_id: str, 状态: dict[str, Any]) -> dict[str, Any]:
    当前状态 = str(状态.get("status") or "waiting")
    文案 = {
        "waiting": "请使用晋江小说阅读App扫码并确认登录。",
        "saving": "登录成功，正在保存账号。", "success": "晋江账号已添加并设为当前账号。",
        "expired": "二维码已过期，请重新获取。", "cancelled": "扫码已取消。",
        "error": "扫码登录失败，请重新获取二维码。",
    }
    return {
        "ok": True, "scan_id": scan_id, "status": 当前状态,
        "account_id": str(状态.get("account_id") or ""),
        "expires_at": 状态["expires_at"],
        "expires_in": max(0, int(状态["expires_at"] - time.time())),
        "message": 文案.get(当前状态, 文案["error"]),
    }


def _记录晋江扫码失败(exc: BaseException, 阶段: str) -> None:
    if 阶段 not in {"qr_start", "wait_login", "save_account", "refresh_profile"}:
        阶段 = "unknown"
    logger.warning("帮助控制台 晋江扫码失败：阶段=%s，错误类型=%s", 阶段, type(exc).__name__)


def _记录晋江扫码状态错误(结果: dict[str, Any]) -> None:
    允许原因 = {
        "timeout", "network_error", "http_error", "response_too_large", "invalid_encoding",
        "invalid_envelope", "invalid_envelope_json", "invalid_response", "decrypt_failed",
        "response_too_deep", "invalid_encrypt_fields", "unsupported_encryption",
        "missing_encrypt_field", "business_error", "unknown_login_state",
    }
    原因 = 结果.get("reason")
    if type(原因) is not str or 原因 not in 允许原因:
        原因 = "unknown_login_state"
    业务码 = 结果.get("code")
    if type(业务码) is int:
        业务码 = str(业务码)
    if type(业务码) is not str or not re.fullmatch(r"-?[0-9]{1,12}", 业务码):
        业务码 = "none"
    logger.warning("帮助控制台 晋江扫码失败：阶段=wait_login，原因=%s，业务码=%s", 原因, 业务码)


async def _运行晋江网页扫码(scan_id: str) -> None:
    状态 = 晋江网页扫码会话[scan_id]
    阶段 = "wait_login"
    try:
        from 功能文件.管理功能.小说功能.小说 import 晋江小说

        while _晋江扫码仍有效(状态):
            if 状态["expires_at"] <= time.time():
                状态["status"] = "expired"
                return
            结果 = await 状态["client"].poll()
            if not _晋江扫码仍有效(状态):
                状态["status"] = "cancelled"
                return
            当前状态 = 结果.get("status")
            if 当前状态 == "waiting":
                await asyncio.sleep(2)
                continue
            if 当前状态 != "success":
                状态["status"] = "expired" if 当前状态 == "expired" else "error"
                if 当前状态 != "expired":
                    _记录晋江扫码状态错误(结果)
                return
            登录态 = 结果.get("credentials")
            if not isinstance(登录态, dict):
                状态["status"] = "error"
                return
            状态["status"] = "saving"
            状态["updated_at"] = time.time()
            阶段 = "save_account"
            try:
                摘要 = await _账号受保护写入(
                    晋江小说.保存晋江账号, 状态["config"], 登录态,
                    提交前校验=lambda: _晋江扫码仍有效(状态),
                )
            finally:
                登录态.clear()
            if not _晋江扫码仍有效(状态):
                状态["status"] = "cancelled"
                return
            状态["account_id"] = str(摘要.get("selected_id") or "")
            状态["status"] = "success"
            return
        状态["status"] = "cancelled"
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        raise
    except PermissionError:
        状态["status"] = "cancelled"
    except TimeoutError:
        状态["status"] = "expired"
    except Exception as exc:
        状态["status"] = "error"
        _记录晋江扫码失败(exc, 阶段)
    finally:
        状态["updated_at"] = time.time()
        try:
            await 状态["client"].close()
        except Exception as exc:
            logger.debug("晋江扫码会话关闭失败：错误类型=%s", type(exc).__name__)


async def _处理晋江网页扫码开始(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _数据库会话可用():
        return _控制台错误(409, "数据库未配置，扫码账号未保存")
    from 功能文件.管理功能.小说功能.小说 import 晋江小说

    状态 = _晋江操作上下文(request)
    所有者 = _扫码所有者(状态["session"])
    代次 = secrets.token_urlsafe(16)
    晋江扫码启动代次[所有者] = 代次
    await _取消晋江网页扫码所有者(状态["session"], 取消启动=False)
    状态.update({
        "owner": 所有者, "generation": 代次, "client": 晋江小说.晋江扫码登录客户端(),
        "status": "waiting", "updated_at": time.time(), "expires_at": time.time() + 60,
    })
    已登记 = False
    try:
        if not _晋江扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        结果 = await asyncio.wait_for(状态["client"].start(), timeout=30)
        if not _晋江扫码仍有效(状态):
            return _控制台错误(409, "扫码会话已更新")
        图片 = 结果.get("qr_image")
        if not isinstance(图片, str) or not re.fullmatch(r"data:image/png;base64,[A-Za-z0-9+/=]{1,1048576}", 图片):
            return _控制台错误(502, "晋江二维码获取失败，请稍后重试")
        状态["expires_at"] = min(time.time() + 60, float(结果.get("expires_at") or time.time() + 60))
        scan_id = secrets.token_urlsafe(24)
        晋江网页扫码会话[scan_id] = 状态
        状态["task"] = asyncio.create_task(_运行晋江网页扫码(scan_id))
        已登记 = True
        return _晋江JSON({**_晋江扫码响应(scan_id, 状态), "qr_image": 图片})
    except Exception as exc:
        _记录晋江扫码失败(exc, "qr_start")
        return _控制台错误(502, "晋江二维码获取失败，请稍后重试")
    finally:
        if not 已登记:
            try:
                await 状态["client"].close()
            except Exception:
                pass


async def _处理晋江网页扫码状态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    scan_id = str(request.query.get("scan_id") or "")
    状态 = 晋江网页扫码会话.get(scan_id)
    所有者 = _扫码所有者(_取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    if not _晋江扫码仍有效(状态):
        await _移除晋江网页扫码会话(scan_id, 所有者)
        return _控制台错误(404, "扫码会话已结束，请重新获取二维码")
    return _晋江JSON(_晋江扫码响应(scan_id, 状态))


async def _处理晋江网页扫码取消(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    scan_id = str((数据 or {}).get("scan_id") or "")
    会话值 = _取得请求会话(request)
    所有者 = _扫码所有者(会话值)
    if scan_id:
        await _移除晋江网页扫码会话(scan_id, 所有者)
    else:
        await _取消晋江网页扫码所有者(会话值)
    return _晋江JSON({"ok": True, "message": "扫码会话已结束"})


async def _处理消息聊天列表(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    if 网页服务启动状态 is False:
        return _控制台错误(503, "控制台服务暂不可用")
    过滤 = str((数据 or {}).get("filter") or "all")
    搜索 = str((数据 or {}).get("search") or "")
    try:
        页码 = int((数据 or {}).get("page") or 1)
    except (TypeError, ValueError):
        页码 = 1
    try:
        原始每页 = int((数据 or {}).get("page_size", 50))
        每页 = 0 if 原始每页 <= 0 else min(100, 原始每页)
    except (TypeError, ValueError):
        每页 = 50
    appid = str((数据 or {}).get("appid") or "").strip()
    if not re.fullmatch(r"[0-9]{4,32}", appid):
        return _控制台错误(400, "会话参数无效")
    缓存键 = (过滤, 搜索, max(1, 页码), 每页, appid)
    已有标识 = (数据 or {}).get("snapshot_tag")
    if not isinstance(已有标识, str) or not re.fullmatch(r"[0-9a-f]{64}", 已有标识):
        已有标识 = ""
    快照 = 消息列表缓存.get(缓存键)
    try:
        if 快照 is None or not 快照.正文 or time.monotonic() - 快照.时间 >= 消息列表缓存秒数:
            版本 = 消息列表缓存版本
            任务 = _合并消息查询(("列表", 版本, 缓存键), lambda: _刷新消息列表(缓存键, 版本))
            # 首屏可沿用缓存并后台校准。已有列表的条件查询必须等新快照，不能凭过期结果判定未变化。
            if 快照 is None or not 快照.正文 or 已有标识:
                快照 = await asyncio.shield(任务)
        if 快照.标识 and 快照.标识 == 已有标识:
            return _消息响应(_编码消息响应({"appid": appid, "unchanged": True}, appid), appid)
        用增量 = (数据 or {}).get("accept_delta") is True and 已有标识 and 已有标识 == 快照.对照标识
        响应 = _消息响应(快照.增量 if 用增量 else 快照.正文, appid)
        if 快照.标识:
            响应.headers["X-Mantou-Snapshot"] = 快照.标识
        return 响应
    except Exception as exc:
        logger.warning("帮助控制台消息列表读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "消息列表暂时不可用")


async def _合并查询消息历史(
    会话标识: str, 类型: str, before_date: str, limit: int, before_id: int,
    appid: str = "", 引用标识: str = "", after_id: int = 0, 历史窗口: bool = False,
    *, before_message_id: str = "", after_message_id: str = "", 仅撤回: bool = False,
    before_origin: str = "", before_order: int = 0,
) -> bytes | None:
    """查询、媒体脱敏及编码只做一次；完成后不缓存历史。"""
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    键 = (
        "历史", 消息列表缓存版本, 会话标识, 类型, before_date, limit, before_id, appid,
        引用标识, after_id, 历史窗口, before_message_id, after_message_id, 仅撤回,
        before_origin, before_order,
    )

    def 查询() -> bytes | None:
        if 历史窗口 or 仅撤回:
            结果 = 消息记录.获取引用定位历史(
                会话标识, 类型, appid, limit, 引用标识, before_id, after_id,
                before_message_id, after_message_id, **({"仅撤回": True} if 仅撤回 else {}),
            )
        else:
            结果 = 消息记录.获取消息历史(
                会话标识, 类型, before_date, limit, before_id, appid,
                before_origin=before_origin, before_order=before_order,
            )
        if 结果 is None:
            return None
        for 消息项 in 结果.get("messages") or []:
            if isinstance(消息项, dict) and isinstance(消息项.get("media"), dict):
                from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档
                媒体 = 图床媒体归档.构造网页媒体字段(消息项["media"])
                消息项["media"] = 消息记录.清理网页媒体内部字段(媒体)
        return _编码消息响应(结果, appid)

    首屏 = not (历史窗口 or 仅撤回 or before_date or before_id or before_origin) and limit <= 16
    任务 = _合并消息查询(键, lambda: _执行消息查询("聊天历史", 查询, 首屏=首屏))
    return await asyncio.shield(任务)


async def _处理消息历史(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    if 网页服务启动状态 is False:
        return _控制台错误(503, "控制台服务暂不可用")
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "group")
    before_date = str((数据 or {}).get("before_date") or "")
    appid = str((数据 or {}).get("appid") or "").strip()
    引用标识 = str((数据 or {}).get("locate_reference_id") or "").strip()
    明确请求窗口 = (数据 or {}).get("history_window") is True
    仅撤回 = (数据 or {}).get("recalled_only") is True
    历史窗口 = bool(引用标识 or 明确请求窗口 or 仅撤回)
    内存游标 = (数据 or {}).keys() & {"before_message_id", "after_message_id"}
    before_message_id = (数据 or {}).get("before_message_id", "")
    after_message_id = (数据 or {}).get("after_message_id", "")
    before_origin = (数据 or {}).get("before_origin", "")
    before_order = (数据 or {}).get("before_order", 0)
    # 普通历史按接收标记翻页时，不能再用日期或数据库主键截断同一秒的消息。
    if 数据 and 数据.keys() & {"before_origin", "before_order"}:
        if (
            not appid or 历史窗口 or 内存游标 or before_date
            or 数据.get("before_id", 0) != 0 or 数据.get("after_id", 0) != 0
            or not isinstance(before_origin, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", before_origin)
            or type(before_order) is not int or not 0 < before_order < 2**63
        ):
            return _控制台错误(400, "会话参数无效")
    if 内存游标:
        if (not 明确请求窗口 and not 仅撤回) or not appid or len(内存游标) != 1 or before_date:
            return _控制台错误(400, "会话参数无效")
        游标 = (数据 or {})[next(iter(内存游标))]
        if (
            not isinstance(游标, str) or not 1 <= len(游标) <= 512 or not 游标.strip()
            or any(ord(字符) < 32 or 127 <= ord(字符) <= 159 or 0xD800 <= ord(字符) <= 0xDFFF for 字符 in 游标)
        ):
            return _控制台错误(400, "会话参数无效")
    try:
        before_id = max(0, int((数据 or {}).get("before_id") or 0))
    except (TypeError, ValueError):
        before_id = 0
    try:
        after_id = max(0, int((数据 or {}).get("after_id") or 0))
    except (TypeError, ValueError):
        return _控制台错误(400, "会话参数无效")
    try:
        limit = max(1, min(100, int((数据 or {}).get("limit") or 100)))
    except (TypeError, ValueError):
        limit = 100
    if not 会话标识 or len(会话标识) > 200 or 类型 not in {"group", "user"} or (appid and not re.fullmatch(r"[0-9]{4,32}", appid)):
        return _控制台错误(400, "会话参数无效")
    游标个数 = sum(map(bool, (引用标识, before_id, after_id, before_message_id, after_message_id)))
    if (
        (仅撤回 and (not appid or 引用标识 or before_date or 游标个数 > 1))
        or (not 仅撤回 and 历史窗口 and (
            类型 not in {"group", "user"} or len(appid) > 64 or len(引用标识) > 512
            or any(ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 引用标识)
            or 游标个数 != 1
        ))
        or (after_id and not 历史窗口)
    ):
        return _控制台错误(400, "会话参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        正文 = await _合并查询消息历史(
            会话标识, 类型, before_date, limit, before_id, appid, 引用标识, after_id, 历史窗口,
            before_message_id=before_message_id, after_message_id=after_message_id, 仅撤回=仅撤回,
            before_origin=before_origin, before_order=before_order,
        )
        if 正文 is None:
            return _控制台错误(404, "原消息未保存或已删除")
        try:
            消息记录.安排待处理群信息刷新()
        except Exception:
            pass
        return _消息响应(正文, appid)
    except Exception as exc:
        logger.warning("帮助控制台消息历史读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "消息历史暂时不可用")


async def _处理消息事件(request: web.Request) -> web.StreamResponse:
    """向消息记录页推送实时事件，避免等待固定轮询周期。"""
    if not _请求已授权(request):
        return web.Response(status=401, text="Unauthorized")
    当前任务: asyncio.Task[Any] | None = None
    队列 = None
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        队列 = 消息记录.订阅消息事件()
        if 队列 is None:
            return web.Response(status=503, text="Event stream unavailable")
        响应 = web.StreamResponse(
            status=200,
            headers={
                "Content-Type": "text/event-stream",
                "Cache-Control": "no-cache, no-store",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
        当前任务 = asyncio.current_task()
        if 当前任务 is not None:
            实时连接任务.add(当前任务)
        await 响应.prepare(request)
        await 响应.write(b'data: {"type":"ready","data":{}}\n\n')
        try:
            while True:
                try:
                    事件 = await asyncio.wait_for(队列.get(), timeout=25.0)
                except asyncio.TimeoutError:
                    await 响应.write(b": keepalive\n\n")
                    continue
                if not _实时事件属于机器人(事件, 获取当前机器人AppID()):
                    continue
                文本 = json.dumps(事件, ensure_ascii=False, separators=(",", ":"), default=str)
                await 响应.write(f"data: {文本}\n\n".encode("utf-8"))
        except asyncio.CancelledError:
            raise
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as exc:
            logger.debug("帮助控制台消息事件连接结束：错误类型=%s", type(exc).__name__)
        return 响应
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.debug("帮助控制台消息事件启动失败：错误类型=%s", type(exc).__name__)
        return web.Response(status=503, text="Event stream unavailable")
    finally:
        # 切走页面也可能发生在发送首个 ready 之前。始终注销队列，避免后续广播继续写入。
        if 队列 is not None:
            消息记录.取消消息事件订阅(队列)
        if 当前任务 is not None:
            实时连接任务.discard(当前任务)


def _实时事件属于机器人(事件: Any, appid: str) -> bool:
    数据 = 事件.get("data") if isinstance(事件, dict) else None
    return bool(appid) and isinstance(数据, dict) and str(数据.get("appid") or "").strip() == appid


async def _处理消息WebSocket(request: web.Request) -> web.StreamResponse:
    """消息记录实时主通道；浏览器断线时由前端降级到 SSE。"""
    if not _请求已授权(request):
        return web.Response(status=401, text="Unauthorized")
    if not _请求来自同源(request):
        return web.Response(status=403, text="Forbidden")
    当前任务: asyncio.Task[Any] | None = None
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        队列 = 消息记录.订阅消息事件()
        if 队列 is None:
            return web.Response(status=503, text="WebSocket unavailable")
        响应 = web.WebSocketResponse(heartbeat=30.0, compress=False)
        当前任务 = asyncio.current_task()
        if 当前任务 is not None:
            实时连接任务.add(当前任务)
        接收任务: asyncio.Task[Any] | None = None
        事件任务: asyncio.Task[Any] | None = None
        try:
            await 响应.prepare(request)
            await 响应.send_json({"type": "ready", "data": {}}, dumps=lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str))
            接收任务 = asyncio.create_task(响应.receive())
            事件任务 = asyncio.create_task(队列.get())
            while not 响应.closed:
                完成任务, _ = await asyncio.wait(
                    {接收任务, 事件任务},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if 接收任务 in 完成任务:
                    消息 = 接收任务.result()
                    if 消息.type in {web.WSMsgType.CLOSE, web.WSMsgType.CLOSED, web.WSMsgType.ERROR}:
                        break
                    接收任务 = asyncio.create_task(响应.receive())
                if 事件任务 in 完成任务:
                    事件 = 事件任务.result()
                    if _实时事件属于机器人(事件, 获取当前机器人AppID()):
                        await 响应.send_json(事件, dumps=lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str))
                    事件任务 = asyncio.create_task(队列.get())
        except asyncio.CancelledError:
            raise
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as exc:
            logger.debug("帮助控制台消息 WebSocket 连接结束：错误类型=%s", type(exc).__name__)
        finally:
            待取消任务 = []
            for 任务 in (接收任务, 事件任务):
                if 任务 is not None and not 任务.done():
                    任务.cancel()
                    待取消任务.append(任务)
            if 待取消任务:
                await asyncio.gather(*待取消任务, return_exceptions=True)
            消息记录.取消消息事件订阅(队列)
            if not 响应.closed:
                await 响应.close()
            if 当前任务 is not None:
                实时连接任务.discard(当前任务)
        return 响应
    except asyncio.CancelledError:
        if 当前任务 is not None:
            实时连接任务.discard(当前任务)
        raise
    except Exception as exc:
        if 当前任务 is not None:
            实时连接任务.discard(当前任务)
        logger.debug("帮助控制台消息 WebSocket 启动失败：错误类型=%s", type(exc).__name__)
        return web.Response(status=503, text="WebSocket unavailable")


async def _处理消息发送(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    临时媒体路径: Path | None = None
    发送处理已调用 = False
    try:
        数据, 临时媒体路径 = await _读取消息发送请求(request)
        if not 数据:
            return _控制台错误(400, "请求参数无效")
        会话标识 = str(数据.get("chat_id") or "").strip()
        会话类型 = str(数据.get("chat_type") or "")
        消息类型 = str(数据.get("msg_type") or "text")
        内容 = str(数据.get("content") or "")
        if not 会话标识 or len(会话标识) > 200:
            return _控制台错误(400, "会话参数无效")
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        发送处理已调用 = True
        结果 = await 消息记录.发送消息(
            会话标识,
            消息类型,
            内容,
            str(数据.get("appid") or ""),
            会话类型=会话类型,
            消息ID=str(数据.get("msg_id") or ""),
            发送方式=str(数据.get("send_mode") or "default"),
             自定义ID=str(数据.get("custom_id") or ""),
             引用消息ID=str(数据.get("quote_message_id") or 数据.get("message_reference_id") or ""),
             引用消息REFIDX=str(数据.get("quote_message_refidx") or ""),
             图片路径=str(数据.get("image") or ""),
             图片文件名=str(数据.get("image_name") or ""),
             图片数据=str(数据.get("image_data") or ""),
             图片URL=str(数据.get("image_url") or ""),
             图片前文本=str(数据.get("image_before") or ""),
             图片后文本=str(数据.get("image_after") or ""),
             图片占位标记=str(数据.get("image_marker") or "\ufffc"),
             媒体路径=str(数据.get("media") or ""),
             媒体URL=str(数据.get("media_url") or ""),
             媒体数据=str(数据.get("media_data") or ""),
             媒体文件名=str(数据.get("media_name") or ""),
             媒体内容类型=str(数据.get("media_mime") or ""),
             媒体文本=str(数据.get("media_text") or ""),
             媒体文件类型=int(数据.get("media_file_type") or 1),
             浏览器媒体键=str(数据.get("browser_media_key") or ""),
            ARK模板ID=str(数据.get("ark_template_id") or ""),
            ARK字段=数据.get("ark_fields") if isinstance(数据.get("ark_fields"), dict) else None,
            ARK列表=str(数据.get("ark_list") or ""),
            卡片字段=数据.get("card") if isinstance(数据.get("card"), dict) else None,
        )
        if not 结果.get("ok"):
            return web.json_response({
                "ok": False,
                "error": str(结果.get("message") or "发送失败"),
                "outcome_unknown": bool(结果.get("outcome_unknown")),
            }, status=409)
        清理消息列表缓存()
        return web.json_response({"ok": True, **结果})
    except Exception as exc:
        logger.warning("帮助控制台消息发送失败：错误类型=%s", type(exc).__name__)
        return web.json_response({
            "ok": False,
            "error": "发送结果暂不明确，请刷新确认，勿重复发送" if 发送处理已调用 else "发送失败，请检查消息后重试",
            "outcome_unknown": 发送处理已调用,
        }, status=409)
    finally:
        if 临时媒体路径 is not None:
            try:
                临时媒体路径.unlink(missing_ok=True)
            except OSError:
                logger.debug("帮助控制台临时媒体清理失败：错误类型=OSError")


async def _处理消息撤回(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return _控制台错误(403, "请求来源无效")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    消息ID = str((数据 or {}).get("message_id") or "").strip()
    if not 会话标识 or not 消息ID:
        return _控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        结果 = await 消息记录.撤回消息(
            会话标识,
            消息ID,
            str((数据 or {}).get("appid") or ""),
            str((数据 or {}).get("chat_type") or ""),
        )
        if 结果.get("ok") is not True:
            if 结果.get("outcome_unknown") is True:
                return _控制台错误(502, "撤回结果未确认，请核对 QQ 消息，避免重复操作")
            return _控制台错误(409, str(结果.get("message") or "撤回失败"))
        清理消息列表缓存()
        return web.json_response({"ok": True, "message": "撤回成功"})
    except Exception as exc:
        logger.warning("帮助控制台消息撤回失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "撤回失败，请稍后再试")


async def _处理消息禁言(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return _控制台错误(403, "请求来源无效")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    成员标识 = str((数据 or {}).get("member_openid") or "").strip()
    try:
        分钟数 = int((数据 or {}).get("minutes") or 30)
    except (TypeError, ValueError):
        分钟数 = 30
    if not 会话标识 or not 成员标识:
        return _控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        结果 = await 消息记录.禁言群成员(会话标识, 成员标识, 分钟数, str((数据 or {}).get("appid") or ""))
        if not 结果.get("ok"):
            return _控制台错误(409, str(结果.get("message") or "禁言失败"))
        return web.json_response({"ok": True, "message": "禁言成功"})
    except Exception as exc:
        logger.warning("帮助控制台消息禁言失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "禁言失败，请稍后再试")






def _读取网页群状态快照(
    类型: str, 会话标识: str, appid: str = "", 强制: bool = False,
) -> dict[str, Any]:
    """状态读取不等待官方接口。停用或未连接时只返回快照，不触发补查。"""
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    会话标识, appid = 消息记录._网页群状态作用域(会话标识, appid)
    允许查询 = 消息记录.群会话允许查询资料(会话标识, appid)
    通道可用 = 允许查询 and 消息记录.群资料通道可用(appid)
    if not 通道可用:
        for 清理键 in (("roles", appid, 会话标识), ("mutes", appid, 会话标识)):
            旧任务 = 群状态刷新任务.pop(清理键, None)
            if 旧任务 is not None and not 旧任务.done():
                旧任务.cancel()
            if not 允许查询:
                群状态刷新失败冷却.pop(清理键, None)
    if not 允许查询:
        状态 = {
            "chat_id": 会话标识, "chat_type": "group", "appid": appid,
            "available": False, "has_data": False, "cached": False,
            "pending": False, "stale": False, "refreshing": False,
            "status": "unavailable", "next_refresh_at": 0, "retry_after_ms": 1000,
        }
        if 类型 == "mutes":
            return {**消息记录._复制群禁言状态(None), **状态}
        return {
            "roles": {}, "bot_is_admin": None, "bot_in_group": None, "bot_role": "",
            "membership_status": "unknown", "membership_checked_at": 0,
            "membership_revision": 0, "allow_proactive_msg": None, "recv_msg_setting": "",
            **状态,
        }

    读取 = 消息记录.获取网页群禁言快照 if 类型 == "mutes" else 消息记录.获取网页群角色快照
    状态, 需要刷新 = 读取(会话标识, appid)
    键 = (类型, str(状态["appid"]), str(状态["chat_id"]))
    现有任务 = 群状态刷新任务.get(键)
    if 现有任务 is not None and 现有任务.done():
        群状态刷新任务.pop(键, None)
        现有任务 = None
    当前时间 = time.monotonic()
    for 冷却键, 截止 in tuple(群状态刷新失败冷却.items()):
        if 截止 <= 当前时间:
            群状态刷新失败冷却.pop(冷却键, None)
    冷却中 = 群状态刷新失败冷却.get(键, 0.0) > 当前时间
    if 通道可用 and (需要刷新 or 强制) and 现有任务 is None and (强制 or not 冷却中):
        global _群状态刷新并发
        if _群状态刷新并发 is None:
            _群状态刷新并发 = asyncio.Semaphore(2)
        并发 = _群状态刷新并发

        async def 刷新() -> None:
            def 仍可刷新() -> bool:
                return (
                    群状态刷新任务.get(键) is asyncio.current_task()
                    and 消息记录.群会话允许查询资料(键[2], 键[1])
                    and 消息记录.群资料通道可用(键[1])
                )

            try:
                async with 并发:
                    if not 仍可刷新():
                        return
                    async with asyncio.timeout(15):
                        if 类型 == "mutes":
                            刷新结果 = await 消息记录.查询群禁言状态(键[2], 键[1], 强制=强制)
                        else:
                            刷新结果 = await 消息记录.获取群角色(键[2], 键[1], 强制=True)
                        if not 仍可刷新():
                            return
                        # 角色层会保留旧资料并吞掉受控接口失败，不能只靠异常判断刷新成功。
                        # 禁言写入淘汰了较早 GET 时，应让下一次读取补查，不能进入失败冷却。
                        _, 仍需刷新 = 读取(键[2], 键[1])
                        已被写入淘汰 = isinstance(刷新结果, dict) and 刷新结果.get("invalidated") is True
                        if 仍需刷新 and not 已被写入淘汰:
                            群状态刷新失败冷却[键] = time.monotonic() + 30
                        else:
                            群状态刷新失败冷却.pop(键, None)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if not 仍可刷新():
                    return
                群状态刷新失败冷却[键] = time.monotonic() + 30
                logger.debug("帮助控制台群状态后台刷新失败：类型=%s，错误类型=%s", 类型, type(exc).__name__)

        现有任务 = asyncio.create_task(刷新(), name="控制台群状态刷新")
        群状态刷新任务[键] = 现有任务
        控制台后台任务.add(现有任务)

        def 结束(任务: asyncio.Task[Any]) -> None:
            if 群状态刷新任务.get(键) is 任务:
                群状态刷新任务.pop(键, None)
            控制台后台任务.discard(任务)
            if not 任务.cancelled():
                任务.exception()

        现有任务.add_done_callback(结束)
    状态["refreshing"] = 现有任务 is not None and not 现有任务.done()
    冷却剩余 = max(0.0, 群状态刷新失败冷却.get(键, 0.0) - time.monotonic())
    状态["retry_after_ms"] = 1000
    if not 通道可用:
        状态["pending"] = False
        状态["stale"] = bool(状态.get("has_data"))
        状态["status"] = "stale" if 状态["stale"] else "unavailable"
    elif 冷却剩余 and 需要刷新 and not 状态["refreshing"]:
        状态["pending"] = False
        状态["status"] = "stale" if 状态.get("has_data") else "unavailable"
        状态["next_refresh_at"] = time.time() + 冷却剩余
        状态["retry_after_ms"] = max(1000, int(冷却剩余 * 1000))
    if 类型 == "mutes":
        # 仅返回归一化后的规则、成员及快照元数据，不透传 SDK 或缓存中的额外字段。
        归一化 = 消息记录._复制群禁言状态(状态, cached=bool(状态.get("cached")))
        for 字段 in ("chat_id", "chat_type", "appid", "available", "has_data", "pending", "stale", "refreshing", "status", "retry_after_ms"):
            if 字段 in 状态:
                归一化[字段] = 状态[字段]
        return 归一化
    return 状态


async def _处理消息禁言状态(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "group").strip().lower()
    appid = str((数据 or {}).get("appid") or "").strip()
    强制 = (数据 or {}).get("force") is True
    if not 会话标识 or len(会话标识) > 200 or 类型 != "group":
        return _控制台错误(400, "群聊参数无效")
    try:
        状态 = _读取网页群状态快照("mutes", 会话标识, appid, 强制)
        return web.json_response({"ok": True, **状态}, headers={"Cache-Control": "no-store"})
    except ValueError:
        return _控制台错误(400, "群聊与机器人不匹配，请刷新资料")
    except Exception as exc:
        logger.warning("帮助控制台群禁言快照读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(503, "群状态暂时不可用，请稍后重试")


async def _处理消息解除禁言(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return _控制台错误(403, "请求来源无效")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    成员标识 = str((数据 or {}).get("member_openid") or "").strip()
    appid = str((数据 or {}).get("appid") or "").strip()
    if not 会话标识 or not 成员标识:
        return _控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        结果 = await 消息记录.解除群成员禁言(会话标识, 成员标识, appid)
        if not 结果.get("ok"):
            return _控制台错误(409, str(结果.get("message") or "解除禁言失败"))
        return web.json_response({"ok": True, "message": "解除禁言成功"})
    except Exception as exc:
        logger.warning("帮助控制台解除禁言失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "解除禁言失败，请稍后重试")


async def _处理消息置顶(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    原始置顶 = (数据 or {}).get("pinned")
    if isinstance(原始置顶, bool):
        置顶 = 原始置顶
    elif isinstance(原始置顶, (int, float)):
        置顶 = bool(原始置顶)
    else:
        置顶 = str(原始置顶 or "").strip().lower() in {"1", "true", "yes", "on", "置顶"}
    类型 = str((数据 or {}).get("chat_type") or "group").strip()
    appid = str((数据 or {}).get("appid") or "").strip()
    if not 会话标识 or 类型 not in {"group", "user"} or (appid and not re.fullmatch(r"[0-9]{4,32}", appid)):
        return _控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        if not await _控制台线程执行(消息记录.设置会话置顶, 会话标识, 置顶, 类型, appid):
            return _控制台错误(409, "数据库未保存，会话置顶未生效")
        清理消息列表缓存()
        return web.json_response(
            {"ok": True, "pinned": 置顶, "message": "已置顶" if 置顶 else "已取消置顶"}
        )
    except Exception as exc:
        logger.warning("帮助控制台会话置顶失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "置顶操作失败，请稍后再试")


async def _处理消息已读(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "group").strip()
    appid = str((数据 or {}).get("appid") or "").strip()
    if not 会话标识 or 类型 not in {"group", "user"} or (appid and not re.fullmatch(r"[0-9]{4,32}", appid)):
        return _控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        消息记录.设置会话已读(会话标识, 类型, appid)
        # 已读值已进入消息记录后台队列；不要让浏览器等待 MySQL 提交，
        # 否则每次打开群聊都会被数据库往返阻塞数百毫秒。
        清理消息列表缓存(仅保留行摘要=True)
        return web.json_response({"ok": True})
    except Exception as exc:
        logger.warning("帮助控制台会话已读失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(500, "操作失败，请稍后再试")


async def _处理群角色(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    if not 会话标识 or len(会话标识) > 200:
        return _控制台错误(400, "会话参数无效")
    try:
        状态 = _读取网页群状态快照("roles", 会话标识, str((数据 or {}).get("appid") or "").strip())
        return web.json_response({"ok": True, **状态}, headers={"Cache-Control": "no-store"})
    except ValueError:
        return _控制台错误(400, "群聊与机器人不匹配，请刷新资料")
    except Exception as exc:
        logger.warning("帮助控制台群角色快照读取失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(503, "群角色暂时不可用，请稍后重试")


def _群设置响应(结果: dict[str, Any], 状态码: int = 200) -> web.Response:
    return web.json_response(结果, status=状态码, headers={"Cache-Control": "no-store"})


def _群设置错误(状态码: int, 文本: str) -> web.Response:
    return _群设置响应({"ok": False, "error": 文本}, 状态码)


def _群设置请求范围(数据: dict[str, Any]) -> dict[str, str]:
    return {"chat_id": 数据["chat_id"], "chat_type": "group", "appid": 数据["appid"]}


_群设置标识格式 = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_群设置AppID格式 = re.compile(r"[0-9]{4,32}\Z")


async def _读取群设置请求(
    request: web.Request, 要求已知: bool = False,
) -> tuple[dict[str, Any] | None, web.Response | None]:
    """所有群设置入口共享鉴权、同源和显式群作用域校验。"""
    if not _请求已授权(request):
        return None, _群设置错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return None, _群设置错误(403, "请求来源无效")
    数据 = await _读取请求JSON(request)
    if 数据 is None:
        return None, _群设置错误(400, "请求参数无效")
    群标识 = 数据.get("chat_id")
    appid = 数据.get("appid", "")
    if (
        数据.get("chat_type") != "group"
        or not isinstance(群标识, str)
        or not _群设置标识格式.fullmatch(群标识)
        or not isinstance(appid, str)
        or (appid and not _群设置AppID格式.fullmatch(appid))
    ):
        return None, _群设置错误(400, "群聊参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        已知会话 = 消息记录._读取作用域会话缓存(群标识, "group", appid)
    except Exception as exc:
        logger.warning("帮助控制台群设置范围检查失败：错误类型=%s", type(exc).__name__)
        return None, _群设置错误(502, "群资料暂时不可用，请稍后重试")
    if 已知会话:
        if not isinstance(已知会话, dict) or 已知会话.get("chat_type") != "group":
            return None, _群设置错误(400, "只支持已知群聊")
        已知AppID = 已知会话.get("appid")
        if not isinstance(已知AppID, str) or not _群设置AppID格式.fullmatch(已知AppID):
            return None, _群设置错误(400, "请刷新群资料后重试")
        if appid and appid != 已知AppID:
            return None, _群设置错误(400, "群聊与机器人不匹配")
        appid = 已知AppID
    elif 要求已知 or not appid:
        return None, _群设置错误(400, "请先打开已有群聊并刷新资料")
    数据 = {**数据, "chat_id": 群标识, "appid": appid}
    return 数据, None


def _群设置成员参数有效(标识: Any) -> bool:
    return isinstance(标识, str) and bool(_群设置标识格式.fullmatch(标识))


def _群设置批量成员有效(成员列表: Any) -> bool:
    return (
        isinstance(成员列表, list)
        and 0 < len(成员列表) <= 20
        and all(_群设置成员参数有效(成员) for 成员 in 成员列表)
        and len(set(成员列表)) == len(成员列表)
    )


async def _调用群设置业务(
    数据: dict[str, Any], 函数名: str, 失败提示: str, **参数: Any
) -> web.Response:
    try:
        from 功能文件.管理功能.群聊功能 import 群聊设置

        结果 = await getattr(群聊设置, 函数名)(数据["chat_id"], appid=数据["appid"], **参数)
        if not isinstance(结果, dict):
            return _群设置响应({"ok": False, "error": 失败提示, **_群设置请求范围(数据)}, 502)
        if 函数名 == "批量移除群成员" and (结果.get("ok") is True or 结果.get("partial") is True):
            清理消息列表缓存()
        if 结果.get("ok") is not True:
            原始状态 = 结果.get("http_status")
            状态码 = 原始状态 if type(原始状态) is int and 400 <= 原始状态 <= 599 else 409
            原因 = 结果.get("reason")
            受控提示 = {
                "api_permission": "机器人尚未开通此群管理接口",
                "group_permission": "请群主为机器人开启本群「移除群成员」权限",
                "auth_expired": "机器人登录状态暂时失效，请稍后重试",
                "rate_limited": "操作过于频繁，请稍后重试",
                "invalid_response": "群管理响应不完整",
                "approval_unconfirmed": "审批操作结果未确认，请刷新策略后核对",
                "approval_readonly": "仅可修改本群独占的审批策略，请刷新后核对",
                "invalid_approval": "请核对审批策略参数及备注长度（最多 255 字）",
                "invalid_whitelist": "请提交 1 至 10000 个不重复的 QQ 号码",
                "invalid_anchor": "移除关联的消息无效，请重新选择群消息",
                "remove_unconfirmed": "成员移除结果未确认，请刷新成员列表",
                "operation_unconfirmed": "黑名单操作结果未确认，请刷新黑名单",
                "identity_unknown": "群成员身份未确认，请刷新资料后重试",
                "target_protected": "不能移除群主、管理员或机器人",
                "bot_not_admin": "机器人不是该群管理员，无法执行此操作",
                "scope_mismatch": "群聊与机器人身份不匹配，请刷新资料后重试",
            }.get(原因, 失败提示) if isinstance(原因, str) else 失败提示
            错误码 = 结果.get("code")
            if 函数名 == "获取群成员信息" and isinstance(结果.get("diagnostics"), dict):
                受控提示 = 群聊设置.群成员资料失败提示(结果["diagnostics"])
            elif 函数名 == "批量移除群成员" and 原因 == "remove_unconfirmed":
                受控提示 = "成员移除结果未确认，请先核对群成员，勿重复提交"
            elif (函数名 == "批量移除群成员" and 结果.get("qq_http_status") == 403
                    and type(错误码) is not int):
                受控提示 = "QQ 移除接口返回 HTTP 403，未提供业务码，请核对机器人管理端开关和群主授权"
            elif type(错误码) is int:
                from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方错误说明
                阶段 = {"获取群公告列表": "group_announces", "获取群成员列表": "group_members", "获取群成员信息": "group_member", "批量移除群成员": "group_remove", "获取群黑名单": "group_blacklist_get", "批量添加群黑名单": "group_blacklist_set", "批量移除群黑名单": "group_blacklist_set"}.get(函数名, "")
                受控提示 = 获取QQ官方错误说明(错误码, 阶段)
            if 函数名 == "批量移除群成员":
                # 单行区分发前拦截、QQ 明确响应和结果未知。绝不记录成员、凭据或响应原文。
                发前原因 = (
                    "target_protected", "scope_mismatch", "invalid_batch", "invalid_anchor", "invalid_scope",
                    "appid_missing", "appid_mismatch", "platform_missing", "http_missing", "sandbox",
                    "auth_expired", "rate_limited",
                )
                请求 = 结果.get("remove_request")
                if 请求 not in ("responded", "unknown"):
                    请求 = "not_sent" if 原因 in 发前原因 else "unknown"
                记录原因 = 原因 if 原因 in (*发前原因, "remove_unconfirmed", "group_permission",
                                         "api_permission", "upstream_error") else "unknown"
                上游状态 = 结果.get("qq_http_status")
                logger.warning(
                    "帮助控制台群设置操作失败：阶段=批量移除群成员，插件版本=%s，remove_request=%s，"
                    "reason=%s，本地HTTP状态=%s，QQ_HTTP=%s，业务码=%s，appid=%s，群标识=%s",
                    控制台版本 or "unknown", 请求, 记录原因,
                    状态码, 上游状态 if type(上游状态) is int else "none",
                    错误码 if type(错误码) is int else "none", 数据["appid"], 数据["chat_id"],
                )
            else:
                logger.warning(
                    "帮助控制台群设置操作失败：阶段=%s，群标识=%s，appid=%s，本地HTTP状态=%s，业务码=%s",
                    函数名, 数据["chat_id"], 数据["appid"], 状态码,
                    错误码 if type(错误码) is int else "none",
                )
            return _群设置响应(
                {**结果, "ok": False, "error": 受控提示, "message": 受控提示, **_群设置请求范围(数据)},
                状态码,
            )
        return _群设置响应({**结果, **_群设置请求范围(数据)})
    except Exception as exc:
        logger.warning(
            "帮助控制台群设置操作失败：阶段=%s，群标识=%s，appid=%s，错误类型=%s",
            函数名, 数据["chat_id"], 数据["appid"], type(exc).__name__,
        )
        return _群设置响应({"ok": False, "error": 失败提示, **_群设置请求范围(数据)}, 502)


async def _处理群设置(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    return await _调用群设置业务(数据, "获取群设置", "群设置读取失败，请稍后再试")


async def _处理群公告列表(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    游标, 条数, 强制刷新 = 数据.get("cursor", ""), 数据.get("limit", 10), 数据.get("force", False)
    if (not isinstance(游标, str) or len(游标) > 2048
            or type(条数) is not int or not 1 <= 条数 <= 50 or type(强制刷新) is not bool):
        return _群设置错误(400, "群公告分页参数无效")
    return await _调用群设置业务(
        数据, "获取群公告列表", "群公告读取失败，请稍后再试", cursor=游标, limit=条数, force=强制刷新,
    )


async def _处理群审批策略(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    操作 = request.path.rsplit("/", 1)[-1]
    if 操作 == "group-approval":
        return await _调用群设置业务(数据, "获取群审批策略", "审批策略读取失败，请稍后再试")
    字段 = {"create": {"remark"}, "update": {"strategy_id", "is_enable"},
          "whitelist": {"strategy_id", "op", "whitelist_users"}}.get(操作)
    if not 字段 or 数据.keys() - 字段 - {"chat_id", "chat_type", "appid"}:
        return _群设置错误(400, "审批策略操作参数无效")

    def 校验授权():
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录
        已知 = 消息记录._读取作用域会话缓存(数据["chat_id"], "group", 数据["appid"])
        return (isinstance(已知, dict) and 已知.get("chat_type") == "group"
                and 已知.get("appid") == 数据["appid"] == 获取当前机器人AppID()
                and 数据["appid"] in 消息记录.获取已配置机器人AppID列表() and _请求已授权(request))

    return await _调用群设置业务(
        数据, "写入群审批策略", "审批操作失败，请刷新策略后核对", 操作=操作,
        参数={键: 数据[键] for 键 in 字段 if 键 in 数据}, 校验授权=校验授权,
    )


async def _处理群成员列表(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    游标 = 数据.get("cursor", "")
    强制刷新 = 数据.get("force", False)
    if not isinstance(游标, str) or len(游标) > 2048 or not isinstance(强制刷新, bool):
        return _群设置错误(400, "成员分页参数无效")
    return await _调用群设置业务(
        数据, "获取群成员列表", "群成员列表读取失败，请稍后再试", cursor=游标, force=强制刷新,
    )


async def _处理群成员信息(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    成员标识 = 数据.get("member_openid")
    强制刷新 = 数据.get("force", False)
    if not _群设置成员参数有效(成员标识) or not isinstance(强制刷新, bool):
        return _群设置错误(400, "成员参数无效")
    return await _调用群设置业务(
        数据, "获取群成员信息", "群成员信息读取失败，请稍后再试", member_openid=成员标识.strip(), force=强制刷新,
    )


async def _处理群成员批量移除(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    成员列表 = 数据.get("member_openids")
    同时拉黑 = 数据.get("add_to_member_blacklist", False)
    if not _群设置批量成员有效(成员列表) or not isinstance(同时拉黑, bool):
        return _群设置错误(400, "成员移除参数无效，单次最多选择 20 人")
    if 数据.keys() - {"chat_id", "chat_type", "appid", "member_openids", "add_to_member_blacklist", "anchor_message_id"}:
        return _群设置错误(400, "成员移除参数无效")
    # 显式空值不能退回无锚点的最近消息模式。撤回列表仅由服务端查询生成。
    if "anchor_message_id" in 数据 and 数据["anchor_message_id"] is None:
        return _群设置错误(400, "移除关联的消息无效，请重新选择群消息")
    return await _调用群设置业务(
        数据, "批量移除群成员", "群成员移除失败，请稍后再试",
        member_openids=[成员.strip() for 成员 in 成员列表], add_to_member_blacklist=同时拉黑,
        anchor_message_id=数据.get("anchor_message_id"),
    )


async def _处理群黑名单查询(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    游标 = 数据.get("cursor", "")
    条数 = 数据.get("limit", 20)
    强制刷新 = 数据.get("force", False)
    if (
        not isinstance(游标, str) or len(游标) > 2048
        or type(条数) is not int or not 1 <= 条数 <= 100
        or not isinstance(强制刷新, bool)
    ):
        return _群设置错误(400, "黑名单分页参数无效")
    return await _调用群设置业务(
        数据, "获取群黑名单", "群黑名单读取失败，请稍后再试", cursor=游标, limit=条数, force=强制刷新,
    )


async def _处理群黑名单操作(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    成员列表 = 数据.get("member_openids")
    操作 = 数据.get("op")
    if not _群设置批量成员有效(成员列表) or not isinstance(操作, str) or 操作 not in {"add", "del"}:
        return _群设置错误(400, "黑名单操作参数无效，单次最多选择 20 人")
    return await _调用群设置业务(
        数据, "操作群黑名单", "群黑名单操作失败，请稍后再试",
        member_openids=[成员.strip() for 成员 in 成员列表], op=操作,
    )


async def _处理群备注(request: web.Request) -> web.Response:
    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    会话标识 = 数据["chat_id"]
    操作 = 数据.get("action", "set")
    if not isinstance(操作, str) or 操作 not in {"get", "set", "delete"}:
        return _群设置错误(400, "备注操作参数无效")
    if 操作 == "set" and (
        not isinstance(数据.get("remark", ""), str)
        or len(数据.get("remark", "")) > 200
        or not isinstance(数据.get("group_qq", ""), str)
        or len(数据.get("group_qq", "")) > 32
    ):
        return _群设置错误(400, "备注参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        if 操作 == "get":
            结果 = {
                "remark": 消息记录.获取群备注(会话标识, 数据["appid"]),
                "group_qq": 消息记录.获取群QQ号(会话标识, 数据["appid"]),
            }
            return _群设置响应({"ok": True, **结果, **_群设置请求范围(数据)})
        if 操作 == "delete":
            if not await _控制台线程执行(消息记录.删除群备注, 会话标识, 数据["appid"]):
                return _群设置错误(409, "备注删除失败")
            清理消息列表缓存()
            return _群设置响应({"ok": True, "message": "备注已删除", **_群设置请求范围(数据)})
        备注 = 数据.get("remark", "").strip()
        群QQ = 数据.get("group_qq", "").strip()
        if not await _控制台线程执行(消息记录.保存群备注, 会话标识, 备注, 群QQ, 数据["appid"]):
            return _群设置错误(409, "备注保存失败")
        清理消息列表缓存()
        return _群设置响应({"ok": True, "message": "备注已保存", **_群设置请求范围(数据)})
    except Exception as exc:
        logger.warning("帮助控制台群备注保存失败：错误类型=%s", type(exc).__name__)
        return _群设置错误(409, "备注保存失败")


async def _处理私聊资料刷新(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if not _请求来自同源(request):
        return _控制台错误(403, "请从当前控制台页面刷新私聊资料")
    数据 = await _读取请求JSON(request)
    标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "user").strip()
    if not 标识 or len(标识) > 128 or 类型 != "user":
        return _控制台错误(400, "私聊参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        仅补缺名 = (数据 or {}).get("only_missing") is True
        结果 = await 消息记录.刷新私聊资料(标识, request["机器人AppID"], 仅补缺名=仅补缺名)
        if not 仅补缺名 or 结果["nickname_found"]:
            清理消息列表缓存()
        return web.json_response({"ok": True, **结果}, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        logger.warning("帮助控制台私聊资料刷新失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "私聊资料刷新失败")


async def _处理群信息刷新(request: web.Request) -> web.Response:
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    数据 = await _读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    if not 会话标识:
        return _控制台错误(400, "会话参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        appid = 消息记录._获取群信息appid(会话标识, str((数据 or {}).get("appid") or ""))
        结果 = await 消息记录.刷新群信息(会话标识, appid, 强制=True)
        if 结果 is None:
            if appid and not 消息记录.群资料通道可用(appid):
                return _控制台错误(409, "机器人已停用或尚未连接，请在 AstrBot 启用并连接后再刷新")
            return _控制台错误(409, "群信息刷新失败")
        清理消息列表缓存()
        return web.json_response({"ok": True, **结果})
    except Exception as exc:
        logger.warning("帮助控制台群信息刷新失败：错误类型=%s", type(exc).__name__)
        return _控制台错误(409, "群信息刷新失败")


async def _处理群广告开关(request: web.Request) -> web.Response:
    """读取或修改单个 QQ 官方群的广告拦截状态。"""
    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    会话标识 = 数据["chat_id"]
    操作 = 数据.get("action", "get")
    if not isinstance(操作, str) or 操作 not in {"get", "set"}:
        return _群设置错误(400, "广告开关操作参数无效")
    try:
        from 功能文件.管理功能.群聊功能 import 群管功能

        if 操作 == "get":
            开启 = await _控制台线程执行(
                群管功能.读取群广告开关,
                _当前作用域配置(),
                会话标识,
            )
            return web.json_response(
                {
                    "ok": True,
                    "enabled": bool(开启),
                    "editable": bool(群管功能.群广告开关可持久化(_当前作用域配置())),
                    "platform": "qq_official",
                    **_群设置请求范围(数据),
                },
                headers={"Cache-Control": "no-store"},
            )

        原始状态 = 数据.get("enabled")
        if not isinstance(原始状态, bool):
            return _群设置错误(400, "广告开关参数无效")
        if not 群管功能.群广告开关可持久化(_当前作用域配置()):
            return _群设置错误(409, "数据库未配置，广告开关保存失败")
        成功 = await _控制台线程执行(
            群管功能.写入群广告开关,
            _当前作用域配置(),
            会话标识,
            原始状态,
        )
        if not 成功:
            return _群设置错误(409, "广告开关保存失败，请稍后再试")
        return web.json_response(
            {
                "ok": True,
                "enabled": bool(原始状态),
                "editable": True,
                "platform": "qq_official",
                **_群设置请求范围(数据),
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        logger.warning("帮助控制台群广告开关失败：错误类型=%s", type(exc).__name__)
        return _群设置错误(409, "广告开关暂时不可用")
