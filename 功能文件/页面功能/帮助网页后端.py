"""控制台公共配置、会话鉴权和跨重载资源。HTTP 与插件页共享同一套身份校验。"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import hmac
import inspect
import ipaddress
import json
import logging
from pathlib import Path
import secrets
import socket
import threading
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import (
    获取机器人配置, 获取当前机器人AppID, 绑定机器人作用域,
    规范化机器人AppID,
)

from aiohttp import ClientSession, web


try:
    from astrbot.api import logger
except Exception:
    logger = logging.getLogger(__name__)

from .后端 import 任务调度, 传输


默认监听地址 = "0.0.0.0"
默认监听端口 = 8090
# 由已加载插件的生命周期在网页监听前注入，不单独维护版本常量。
控制台版本 = ""
默认控制台用户名 = "admin"
默认控制台密码 = ""
控制台会话Cookie名 = "mantou_console_session"
控制台会话有效期 = 30 * 24 * 60 * 60
控制台会话命名空间 = "console_session"
媒体代理失败缓存: dict[str, float] = globals().get("媒体代理失败缓存") or {}
媒体代理失败缓存锁 = globals().get("媒体代理失败缓存锁") or threading.Lock()


@dataclass
class 帮助网页服务:
    runner: web.AppRunner
    public_url: str
    host: str
    port: int
    事件循环: asyncio.AbstractEventLoop = field(default_factory=asyncio.get_running_loop, repr=False)
    内部请求: set[asyncio.Task[Any]] = field(default_factory=set, repr=False)
    停止任务: asyncio.Task[None] | None = field(default=None, repr=False)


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
# 只接管升级前已存在的资源。正常运行没有第二套线程池或列表缓存。
def 释放旧查询资源() -> None:
    for 名 in ("_控制台执行器", "_消息首屏执行器"):
        执行器 = globals().pop(名, None)
        if 执行器 is not None:
            执行器.shutdown(wait=False, cancel_futures=True)
    for 名 in ("消息列表缓存", "消息查询任务"):
        缓存 = globals().pop(名, None)
        if 缓存 is not None:
            缓存.clear()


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
实时连接任务: set[asyncio.Task[Any]] = globals().get("实时连接任务") or set()
_媒体代理会话: ClientSession | None = globals().get("_媒体代理会话")
群状态刷新任务: dict[tuple[str, str, str], asyncio.Task[Any]] = globals().get("群状态刷新任务") or {}
群状态刷新失败冷却: dict[tuple[str, str, str], float] = globals().get("群状态刷新失败冷却") or {}
_群状态刷新并发: asyncio.Semaphore | None = None


async def _控制台线程执行(函数: Any, *参数: Any, **关键字参数: Any) -> Any:
    return await 任务调度._控制台线程执行(函数, *参数, **关键字参数)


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
    """HTTP 处理大小限制、流式传输和 Cookie。控制台 JSON 在这里做唯一一次编码。"""
    路径 = request.path
    if not 路径.startswith("/api/"):
        with 绑定机器人作用域(""):
            return await handler(request)
    if 路径 == "/api/novel-order" or 路径.startswith(("/api/qq-reader-auth/app-login", "/api/zhihu-auth")):
        request = request.clone(client_max_size=8192)
    elif 路径 in {"/api/zlibrary-accounts/manage", "/api/zlibrary-accounts/import"}:
        request = request.clone(client_max_size=128 * 1024)
    elif 路径 == "/api/message/send" and request.content_type.startswith("multipart/"):
        request = request.clone(client_max_size=0)
    if 网页服务启动状态 is False:
        return _控制台错误(503, "服务正在更新，请稍后重试").转HTTP(request)
    响应 = await 执行控制台请求(request, handler)
    if isinstance(响应, 传输.JSON结果):
        return 响应.转HTTP(request)
    return 响应


async def 执行控制台请求(request: web.Request | 传输.内部查询, handler: Any) -> Any:
    """两种入口共用会话、机器人和正文校验，不能让迟到响应继承下一次请求的身份。"""
    路径 = request.path
    内部 = isinstance(request, 传输.内部查询)
    if 路径 in {"/api/login", "/api/logout", "/api/bot-profile"}:
        with 绑定机器人作用域(""):
            return await handler(request)
    if not _请求已授权(request):
        return _控制台错误(401, "请先登录控制台")
    if 路径 == "/api/plugin-view/media-token":
        with 绑定机器人作用域(""):
            return await handler(request)
    媒体读取 = 路径 == "/api/message/media" or 路径.startswith("/api/message/local-media/")
    appid = 规范化机器人AppID(request.query.get("appid"))
    if not appid:
        if 媒体读取 and not request.query.get("appid"):
            with 绑定机器人作用域(""):
                return await handler(request)
        return _控制台错误(400, "请先选择机器人")
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    if appid not in 消息记录.获取已配置机器人AppID列表():
        return _控制台错误(409, "机器人配置已变更，请重新选择")
    数据 = None
    if 内部:
        数据 = request.数据
    elif (not 路径.startswith(("/api/qq-reader-auth/app-login", "/api/zhihu-auth"))
          and request.content_type == "application/json" and request.can_read_body):
        try:
            数据 = await request.json()
        except (ValueError, UnicodeDecodeError):
            return _控制台错误(400, "请求参数无效")
        request["控制台JSON"] = 数据
    if isinstance(数据, dict) and "appid" in 数据 and str(数据["appid"] or "").strip() != appid:
        return _控制台错误(400, "机器人参数不一致")
    if not 内部:
        request["机器人AppID"] = appid
    with 绑定机器人作用域(appid):
        响应 = await handler(request)
    if isinstance(响应, 传输.JSON结果):
        return 响应.绑定(appid)
    # 独立的凭据查看与知乎接口仍由自己的路由控制响应头。
    if isinstance(响应, web.Response) and 响应.content_type == "application/json" and 响应.body:
        try:
            内容 = json.loads(响应.body)
            if isinstance(内容, dict):
                内容.setdefault("appid", appid)
                响应.body = json.dumps(内容, ensure_ascii=False).encode("utf-8")
        except (ValueError, UnicodeDecodeError):
            pass
    return 响应


async def 停止实时连接() -> None:
    """在插件重载前主动关闭 SSE 和后台任务，避免清理监听器时等待长连接。"""
    from .后端 import 消息查询

    消息查询.清理消息列表缓存()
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
        _ = parsed.port  # 访问属性会校验格式和端口范围。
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
        "__mantou_legacy_appids__": 来源.get("__mantou_legacy_appids__", ()) if isinstance(来源, dict) else (),
    }


def 获取控制台认证指纹(配置: Any) -> str:
    快照 = 获取控制台会话配置快照(配置)
    快照.pop("__mantou_bot_appid__", None)
    快照.pop("__mantou_legacy_appids__", None)
    文本 = json.dumps(快照, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(文本.encode("utf-8")).hexdigest()


async def _关闭旧登录操作(旧操作: list[tuple[Any, tuple[str, ...]]]) -> None:
    for 移除, 参数 in 旧操作:
        try:
            await 移除(*参数)
        except Exception as exc:
            logger.warning("控制台旧登录清理失败：错误类型=%s", type(exc).__name__)


def 同步控制台会话认证(配置: Any) -> bool:
    """仅相同凭据及数据库的热重载保留登录；签名从不返回网页或日志。"""
    from .后端 import QQ阅读账号, 晋江账号, 消息查询, 起点账号, 网盘管理

    global 控制台会话认证指纹, QQ阅读App登录服务代次
    新指纹 = 获取控制台认证指纹(配置)
    一致 = bool(控制台会话认证指纹) and hmac.compare_digest(控制台会话认证指纹, 新指纹)
    if not 一致:
        消息查询.清理消息列表缓存()
        _聊天清理确认会话.clear()
        夸克扫码启动代次.clear()
        QQ阅读扫码启动代次.clear()
        起点扫码启动代次.clear()
        QQ阅读App登录代次.clear()
        晋江扫码启动代次.clear()
        # 先使在途操作失效。异步关闭只针对旧标识，不能清掉紧接着发起的新扫码。
        QQ阅读App登录服务代次 += 1
        旧操作 = [
            (移除, (编号,))
            for 会话表, 移除 in (
                (夸克网页扫码会话, 网盘管理._移除夸克网页扫码会话),
                (QQ阅读网页扫码会话, QQ阅读账号._移除QQ阅读网页扫码会话),
                (起点扫码会话, 起点账号._移除起点扫码会话),
                (晋江网页扫码会话, 晋江账号._移除晋江网页扫码会话),
            )
            for 编号 in 会话表
        ]
        旧操作.extend(
            (QQ阅读账号._移除QQ阅读App登录会话, (所有者, 状态["operation_id"]))
            for 所有者, 状态 in QQ阅读App登录会话.items()
        )
        if 旧操作:
            try:
                循环 = asyncio.get_running_loop()
            except RuntimeError:
                pass
            else:
                任务 = 循环.create_task(_关闭旧登录操作(旧操作), name="控制台旧登录清理")
                控制台后台任务.add(任务)
                任务.add_done_callback(控制台后台任务.discard)
        控制台会话.clear()
        控制台会话身份.clear()
        控制台会话最后持久化.clear()
        控制台会话恢复排除.clear()
        _待过期退出标记.clear()
        扫码所有者会话.clear()
        插件视图媒体令牌.clear()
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
            if (会话值 in 控制台会话恢复排除 or 控制台会话.get(会话值, 0) <= time.time()
                    or not hmac.compare_digest(指纹, 控制台会话认证指纹)):
                return
            写入运行状态值(
                配置, 控制台会话命名空间, 会话值,
                json.dumps({"version": 2, "expires_at": 到期时间, "username": 用户名, "auth": 指纹},
                           ensure_ascii=False, separators=(",", ":")),
            )
    except Exception as exc:
        logger.debug("帮助控制台写入持久会话失败：错误类型=%s", type(exc).__name__)


def _删除持久化控制台会话(会话值: str, 配置: Any) -> bool:
    if not 会话值 or not _数据库会话可用(配置):
        return True
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 删除运行状态值
        with _控制台会话存储锁:
            删除运行状态值(配置, 控制台会话命名空间, 会话值)
        return True
    except Exception as exc:
        logger.debug("帮助控制台删除持久会话失败：错误类型=%s", type(exc).__name__)
        return False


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


_上次会话清理 = 0.0
_待过期退出标记: dict[str, float] = globals().get("_待过期退出标记", {})


def _清理控制台会话(目标: str = "") -> None:
    global _上次会话清理
    截止时间 = time.time()
    # 每次鉴权仍精确校验当前会话到期时间；只合并对全部会话和扫码状态的巡检。
    if time.monotonic() - _上次会话清理 < 15 and (
        not 目标 or 目标 not in 控制台会话 or 控制台会话[目标] > 截止时间
    ):
        return
    _上次会话清理 = time.monotonic()
    for 令牌, (会话, 到期) in tuple(插件视图媒体令牌.items()):
        if 到期 <= 截止时间 or 控制台会话.get(会话, 0) <= 截止时间:
            插件视图媒体令牌.pop(令牌, None)
    from .后端 import 消息操作, 消息查询

    消息操作._清理聊天确认令牌()
    消息查询.释放空闲快照()
    for 已退出, 原到期时间 in tuple(_待过期退出标记.items()):
        if 原到期时间 <= 截止时间:
            _释放会话排除(已退出)
    for 会话表, 代次表 in (
        (夸克网页扫码会话, 夸克扫码启动代次), (QQ阅读网页扫码会话, QQ阅读扫码启动代次),
        (起点扫码会话, 起点扫码启动代次), (晋江网页扫码会话, 晋江扫码启动代次),
    ):
        for scan_id, 状态 in tuple(会话表.items()):
            if 状态.get("status") not in {"success", "expired", "cancelled", "error", "relogin_rejected"}:
                continue
            任务 = 状态.get("task")
            if (任务 and not 任务.done()) or 截止时间 - float(状态.get("updated_at") or 0) <= 300:
                continue
            会话表.pop(scan_id, None)
            所有者 = 状态.get("owner")
            if 代次表.get(所有者) == 状态.get("generation"):
                代次表.pop(所有者, None)
    到期列表 = []
    for 会话值, 到期时间 in tuple(控制台会话.items()):
        if 到期时间 <= 截止时间:
            控制台会话恢复排除.add(会话值)
            控制台会话.pop(会话值, None)
            控制台会话身份.pop(会话值, None)
            控制台会话最后持久化.pop(会话值, None)
            到期列表.append(会话值)
    if 到期列表:
        # 即使尚未开始就被停机流程取消，待清理的会话也不能永久占用内存。
        def 回收完成(任务: asyncio.Task[Any]) -> None:
            控制台后台任务.discard(任务)
            for 剩余 in 到期列表:
                _释放会话排除(剩余)
                _清理会话资源(剩余)

        任务 = asyncio.create_task(_清理过期会话资源(到期列表, 获取控制台会话配置快照()), name="控制台过期会话回收")
        控制台后台任务.add(任务)
        任务.add_done_callback(回收完成)


def _释放会话排除(会话值: str) -> None:
    # 如果后台恢复还持有旧快照，须等它完成合并后才释放本次退出标记。
    _待过期退出标记.pop(会话值, None)
    任务 = 控制台会话恢复任务
    if 任务 is not None and not 任务.done():
        任务.add_done_callback(lambda _: 控制台会话恢复排除.discard(会话值))
    else:
        控制台会话恢复排除.discard(会话值)


def _清理会话资源(会话值: str) -> None:
    摘要 = hashlib.sha256(会话值.encode()).hexdigest()
    for 令牌, 项 in tuple(_聊天清理确认会话.items()):
        if 项.get("owner") == 摘要:
            _聊天清理确认会话.pop(令牌, None)
    for 所有者, 会话 in tuple(扫码所有者会话.items()):
        if 会话 == 会话值:
            扫码所有者会话.pop(所有者, None)
    for 令牌, (会话, _) in tuple(插件视图媒体令牌.items()):
        if 会话 == 会话值:
            插件视图媒体令牌.pop(令牌, None)


async def _清理过期会话资源(会话列表: list[str], 配置快照: dict[str, Any]) -> None:
    # 一批会话只创建一个清理任务。已过有效期的记录即使删除失败也不能被恢复。
    while 会话列表:
        会话值 = 会话列表.pop()
        try:
            await _终止会话扫码(会话值)
            await _控制台线程执行(_删除持久化控制台会话, 会话值, 配置快照)
        except Exception as exc:
            logger.debug("控制台过期会话回收失败：错误类型=%s", type(exc).__name__)
        finally:
            _释放会话排除(会话值)
            _清理会话资源(会话值)


async def _终止会话扫码(会话值: str) -> None:
    from .后端 import QQ阅读账号, 晋江账号, 网盘管理, 起点账号

    with 绑定机器人作用域(""):
        for 终止 in (
            网盘管理._取消夸克网页扫码所有者, QQ阅读账号._取消QQ阅读网页扫码所有者,
            起点账号._取消起点扫码所有者, QQ阅读账号._取消QQ阅读App登录所有者, 晋江账号._取消晋江网页扫码所有者,
        ):
            try:
                await 终止(会话值)
            except Exception as exc:
                logger.warning("控制台扫码清理失败：错误类型=%s", type(exc).__name__)


def _安排控制台后台任务(函数: Any, *参数: Any) -> None:
    """把会话清理/续期写入移出请求事件循环，不让数据库连接阻塞网页响应。"""
    try:
        任务 = asyncio.create_task(_控制台线程执行(函数, *参数))
    except RuntimeError:
        return
    控制台后台任务.add(任务)
    任务.add_done_callback(控制台后台任务.discard)


def _取得请求会话(request: web.Request | 传输.内部查询) -> str:
    if isinstance(request, 传输.内部查询):
        会话值 = request.会话
    else:
        会话值 = str(request.cookies.get(控制台会话Cookie名) or "").strip()
    _清理控制台会话(会话值)
    return 会话值


def 创建插件视图媒体令牌(request: web.Request) -> str:
    """为原生插件页生成短期媒体能力令牌，不授予控制台 API 权限。"""
    会话值 = _取得请求会话(request)
    到期时间 = 控制台会话.get(会话值)
    if not 会话值 or 到期时间 is None or 到期时间 <= time.time():
        return ""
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
    if isinstance(request, 传输.内部查询):
        # 内部请求没有 HTTP Origin。只有明确登记的只读控制器能从宿主会话进入这里。
        return True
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


def _控制台错误(状态码: int, 文本: str) -> 传输.JSON结果:
    return 传输.JSON结果({"ok": False, "error": 文本}, status=状态码)


async def _读取请求JSON(request: web.Request | 传输.内部查询) -> dict[str, Any] | None:
    if isinstance(request, 传输.内部查询):
        数据 = request.数据
        appid = 获取当前机器人AppID()
    else:
        try:
            数据 = request["控制台JSON"] if "控制台JSON" in request else await request.json()
        except Exception:
            return None
        appid = str(request.get("机器人AppID") or "")
    if not isinstance(数据, dict):
        return None
    if appid:
        if "appid" in 数据 and str(数据["appid"] or "").strip() != appid:
            raise web.HTTPBadRequest(text="机器人参数不一致")
        数据 = {**数据, "appid": appid}
    return 数据


async def _处理控制台登录(request: web.Request) -> web.Response | 传输.JSON结果:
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
    到期时间 = 控制台会话.pop(会话值, None)
    if 到期时间 is not None:
        配置快照 = 获取控制台会话配置快照()
        控制台会话恢复排除.add(会话值)
        _待过期退出标记[会话值] = 到期时间
        控制台会话身份.pop(会话值, None)
        控制台会话最后持久化.pop(会话值, None)
        try:
            await _终止会话扫码(会话值)
            if await _控制台线程执行(_删除持久化控制台会话, 会话值, 配置快照):
                _释放会话排除(会话值)
        finally:
            _清理会话资源(会话值)
    响应 = web.json_response({"ok": True})
    响应.del_cookie(控制台会话Cookie名, path="/")
    return 响应


def _账号JSON(数据: dict[str, Any]) -> 传输.JSON结果:
    return 传输.JSON结果(数据, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


# 起点扫码登录会话：scan_id → 状态。与 QQ阅读 同一套「所有者 + 代次」隔离，
# 只保留一个进行中的扫码，切换机器人或重复点击时旧会话会被取消。
起点扫码会话: dict[str, dict[str, Any]] = globals().get("起点扫码会话") or {}
起点扫码启动代次: dict[str, str] = globals().get("起点扫码启动代次") or {}


QQ阅读App登录会话: dict[str, dict[str, Any]] = globals().get("QQ阅读App登录会话") or {}
QQ阅读App登录代次: dict[str, str] = globals().get("QQ阅读App登录代次") or {}
QQ阅读App登录取消墓碑: dict[str, float] = globals().get("QQ阅读App登录取消墓碑") or {}
QQ阅读App登录服务代次: int = int(globals().get("QQ阅读App登录服务代次", 0))
QQ阅读App登录取消屏障: float = float(globals().get("QQ阅读App登录取消屏障", 0))


def _账号操作上下文(request: web.Request) -> dict[str, Any]:
    return {
        "session": _取得请求会话(request), "auth": 控制台会话认证指纹,
        "appid": 获取当前机器人AppID(), "config": 获取控制台会话配置快照(),
    }


def _账号操作仍有效(状态: dict[str, Any]) -> bool:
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
