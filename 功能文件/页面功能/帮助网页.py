"""帮助网页服务入口。

装配页面、按依赖顺序热重载业务模块，管理监听与后台任务生命周期。
"""

from __future__ import annotations

import asyncio
import importlib
import logging
import sys
from typing import Any

from aiohttp import web

try:
    from astrbot.api import logger
except Exception:
    logger = logging.getLogger(__name__)

_载入前已有页面模块 = set(sys.modules)

from . import QQ阅读开放接口, 知乎账号后台
from .控制台 import 知乎账号页面, 起点账号页面
from . import 帮助网页后端 as 后端
from .公共样式 import 新版外观样式
from .控制台 import (
    工作台框架,
    工作台样式,
    帮助网页样式,
    帮助网页脚本,
    总览外观,
    消息记录皮肤,
)
from .控制台 import 帮助网页页面 as 页面
from .控制台.业务管理 import 业务工作台, 业务工作台样式, 业务工作台脚本
from .控制台.系统运维 import 系统工作台, 系统工作台样式, 系统工作台脚本
from .登录认证 import 控制台密码, 登录页面, 登录页面样式, 登录页面脚本

# 先刷新主题和片段，再重载缓存完整 HTML 的页面模板。
for _页面模块 in (
    知乎账号页面,
    起点账号页面,
    业务工作台,
    业务工作台样式,
    业务工作台脚本,
    工作台框架,
    工作台样式,
    新版外观样式,
    总览外观,
    消息记录皮肤,
    系统工作台,
    系统工作台样式,
    系统工作台脚本,
    帮助网页样式,
    帮助网页脚本,
    登录页面样式,
    登录页面脚本,
    页面,
    登录页面,
    后端,
    QQ阅读开放接口,
    知乎账号后台,
    控制台密码,
):
    if _页面模块.__name__ in _载入前已有页面模块:
        importlib.reload(_页面模块)

from .后端 import (
    传输, 任务调度, 附件交接, 配置管理, 工作台, 媒体服务, 消息查询, 消息操作,
    群聊管理, 网盘管理, 平台账号, QQ阅读账号, 起点账号, 晋江账号,
)

for _模块 in (
    传输, 任务调度, 附件交接, 配置管理, 工作台, 媒体服务, 消息查询, 消息操作,
    群聊管理, 网盘管理, 平台账号, QQ阅读账号, 起点账号, 晋江账号,
):
    if _模块.__name__ in _载入前已有页面模块:
        importlib.reload(_模块)

# 最后绑定路由，确保热重载后没有处理器仍指向上一代函数。
from .后端 import 路由

if 路由.__name__ in _载入前已有页面模块:
    importlib.reload(路由)

帮助网页服务 = 后端.帮助网页服务
保存密码路由 = 路由.保存密码路由
分发内部查询 = 路由.分发内部查询


def 获取帮助网页地址(配置: Any = None) -> str:
    """返回帮助菜单使用的网页地址。"""

    return 后端.获取帮助网页地址(配置)


def _注册路由(app: web.Application) -> None:
    QQ阅读开放接口.注册路由(app, lambda: 后端.当前帮助网页配置)
    知乎账号后台.注册路由(app, 后端)
    路由.注册(app)


@web.middleware
async def _限制保存密码请求(request: web.Request, handler: Any) -> web.StreamResponse:
    if request.path != 保存密码路由:
        return await handler(request)
    if request.method != "POST":
        return web.json_response(
            {"ok": False, "error": "只允许 POST 请求"},
            status=405, headers={"Allow": "POST", "Cache-Control": "private, no-store"},
        )
    try:
        响应 = await handler(request.clone(client_max_size=控制台密码.密码显示请求上限))
    except web.HTTPRequestEntityTooLarge:
        响应 = web.json_response({"ok": False, "error": "密码查看请求过大"}, status=413)
    响应.headers["Cache-Control"] = "private, no-store"
    return 响应


@web.middleware
async def _压缩控制台响应(request: web.Request, handler: Any) -> web.StreamResponse:
    """按客户端能力压缩尚未编码的响应，跳过实时流及凭据查看。"""
    响应 = await handler(request)
    if request.path == 保存密码路由 or not isinstance(响应, web.Response):
        return 响应
    if 响应.headers.get("Content-Encoding"):
        return 响应
    if 响应.content_type not in {"text/html", "application/json"}:
        return 响应
    正文 = getattr(响应, "body", None)
    if not 正文 or len(正文) < 1024:
        return 响应
    if "Accept-Encoding" not in 响应.headers.get("Vary", ""):
        响应.headers.add("Vary", "Accept-Encoding")
    编码 = 传输.首选编码(request)
    if not 编码 or not isinstance(正文, (bytes, bytearray)):
        return 响应
    try:
        if len(正文) >= 32 * 1024:
            压缩 = await 任务调度.执行编码(传输.压缩正文, 正文, 编码)
        else:
            压缩 = 传输.压缩正文(正文, 编码)
        响应.body = 压缩
        响应.headers.pop("Content-Length", None)
        响应.headers["Content-Encoding"] = 编码
    except Exception as exc:
        logger.debug("帮助控制台响应压缩跳过：错误类型=%s", type(exc).__name__)
    return 响应


@web.middleware
async def _媒体代理跨域(request: web.Request, handler: Any) -> web.StreamResponse:
    响应 = await handler(request)
    if request.path == "/api/message/media" or request.path.startswith(
        "/api/message/local-media/"
    ) or request.path.startswith("/tutorial-images/"):
        响应.headers.setdefault("Access-Control-Allow-Origin", "*")
        响应.headers.setdefault("Cross-Origin-Resource-Policy", "cross-origin")
    return 响应


async def _恢复控制台会话(服务: 帮助网页服务, 配置: Any) -> None:
    try:
        配置快照 = 后端.获取控制台会话配置快照(配置)
        快照 = await 后端._控制台线程执行(后端._读取持久化控制台会话, 配置快照)
        if 后端.当前帮助网页服务 is not 服务 or 后端.当前帮助网页配置 is not 配置:
            return
        if 后端.获取控制台认证指纹(配置快照) != 后端.获取控制台认证指纹(配置):
            return
        for 会话值, (到期时间, 用户名) in 快照.items():
            if 会话值 in 后端.控制台会话恢复排除:
                continue
            后端.控制台会话.setdefault(会话值, 到期时间)
            后端.控制台会话身份.setdefault(会话值, 用户名)
            后端.控制台会话最后持久化.setdefault(会话值, 0.0)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.debug("帮助控制台会话后台恢复失败：错误类型=%s", type(exc).__name__)


async def _刷新公开地址(服务: 帮助网页服务, 配置: Any) -> None:
    try:
        地址 = await 后端._控制台线程执行(后端._计算帮助网页地址, 配置)
        if 后端.当前帮助网页服务 is 服务 and 后端.当前帮助网页配置 is 配置 and 地址:
            服务.public_url = 后端._构造控制台访问地址(地址, 配置)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.debug("帮助控制台访问地址后台更新失败：错误类型=%s", type(exc).__name__)


@web.middleware
async def _等待控制台会话恢复(request: web.Request, handler: Any) -> web.StreamResponse:
    会话值 = str(request.cookies.get(后端.控制台会话Cookie名) or "").strip()
    任务 = 后端.控制台会话恢复任务
    if 会话值 and 会话值 not in 后端.控制台会话 and 任务 is not None and not 任务.done():
        await asyncio.shield(任务)
    return await handler(request)


async def _维护后台状态(app: web.Application):
    async def 定时清理() -> None:
        while True:
            await asyncio.sleep(60)
            if 后端.网页服务启动状态 is not True:
                continue
            try:
                后端._清理控制台会话()
            except Exception as exc:
                logger.warning("控制台临时状态清理失败：错误类型=%s", type(exc).__name__)

    任务 = asyncio.create_task(定时清理(), name="控制台空闲资源回收")
    try:
        yield
    finally:
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)


def 创建应用() -> web.Application:
    app = web.Application(
        client_max_size=300 * 1024 * 1024,
        middlewares=[_等待控制台会话恢复, _限制保存密码请求, _压缩控制台响应, 后端.机器人作用域中间件, _媒体代理跨域],
    )
    app.cleanup_ctx.append(_维护后台状态)
    _注册路由(app)
    return app


async def 启动帮助网页服务(配置: Any = None, *, 插件版本: str = "") -> 帮助网页服务 | None:
    """先启动监听；数据库会话和公网地址在后台恢复。"""
    await 停止帮助网页服务(后端.当前帮助网页服务, 保留会话=True)
    任务调度.启动调度()
    后端.当前帮助网页服务 = None
    后端.控制台版本 = str(插件版本 or "").strip().removeprefix("v")
    后端.网页服务启动状态 = False
    后端.当前帮助网页配置 = 配置
    后端.同步控制台会话认证(配置)
    基础地址 = 后端._计算帮助网页启动地址(配置)
    public_url = 后端._构造控制台访问地址(基础地址, 配置)
    host, port = 后端._读取监听配置(配置)
    app = 创建应用()
    runner = web.AppRunner(app, access_log=None, shutdown_timeout=2.0)
    try:
        await runner.setup()
        await web.TCPSite(runner, host, port).start()
    except Exception as exc:
        await runner.cleanup()
        await 停止帮助网页服务(None, 保留会话=True)
        logger.warning("帮助控制台启动失败：错误类型=%s", type(exc).__name__)
        return None
    服务 = 后端.当前帮助网页服务 = 帮助网页服务(runner, public_url, host, port)
    后端.网页服务启动状态 = True
    后端._安排控制台后台任务(媒体服务._清理本地发送媒体同步)
    后端.控制台会话恢复任务 = asyncio.create_task(_恢复控制台会话(服务, 配置), name="控制台会话恢复")
    for 任务 in (后端.控制台会话恢复任务, asyncio.create_task(_刷新公开地址(服务, 配置), name="控制台公开地址")):
        后端.控制台后台任务.add(任务)
        任务.add_done_callback(后端.控制台后台任务.discard)
    logger.info("帮助控制台已启动：监听地址=%s, 监听端口=%s, 访问地址=%s", host, port, 基础地址)
    return 服务


async def 停止帮助网页服务(服务: 帮助网页服务 | None, *, 保留会话: bool = False) -> None:
    """只关闭正在交接的那一代服务，重复停止共用同一个清理任务。"""
    if 服务 is not 后端.当前帮助网页服务:
        return
    后端.网页服务启动状态 = False
    if 服务 is None:
        await _关闭服务资源(None, 保留会话)
        return
    任务 = getattr(服务, "停止任务", None)
    if 任务 is None:
        任务 = asyncio.create_task(_关闭服务资源(服务, 保留会话), name="控制台停止交接")
        服务.停止任务 = 任务
    await asyncio.shield(任务)


async def _关闭服务资源(服务: 帮助网页服务 | None, 保留会话: bool) -> None:
    async def 收尾(操作: Any, **参数: Any) -> None:
        try:
            await 操作(**参数)
        except Exception as exc:
            logger.warning("控制台资源收尾失败：阶段=%s，错误类型=%s", 操作.__name__, type(exc).__name__)

    # 停止接收后，先结束同进程查询和实时连接。即便一个登录通道失败也须释放其他通道。
    请求 = tuple(getattr(服务, "内部请求", ()))
    for 任务 in 请求:
        任务.cancel()
    if 请求:
        await asyncio.gather(*请求, return_exceptions=True)
    await 收尾(QQ阅读开放接口.停止接口服务, 保留任务=保留会话)
    for 操作 in (
        网盘管理._取消全部夸克网页扫码, QQ阅读账号._取消全部QQ阅读网页扫码,
        起点账号._取消全部起点扫码, QQ阅读账号._取消全部QQ阅读App登录,
        晋江账号._取消全部晋江网页扫码, 后端.停止实时连接,
    ):
        await 收尾(操作)
    if 服务 is not None:
        await 收尾(服务.runner.cleanup)
    # 已提交的清理事务不能在重载期间取消，也不能由新一代服务接管旧内存边界。
    if 后端._聊天清理执行任务:
        await asyncio.gather(*tuple(后端._聊天清理执行任务), return_exceptions=True)
    后端._聊天清理确认会话.clear()
    await 收尾(媒体服务.关闭媒体代理会话)
    await 收尾(任务调度.关闭控制台执行器)
    后端.释放旧查询资源()
    后端.控制台会话恢复任务 = None
    后端.扫码所有者会话.clear()
    后端.群状态刷新失败冷却.clear()
    后端._群状态刷新并发 = None
    if 后端.当前帮助网页服务 is 服务:
        后端.当前帮助网页服务 = None
        后端.网页服务启动状态 = None
        后端.当前帮助网页配置 = None
        if not 保留会话:
            后端.控制台会话.clear()
            后端.控制台会话身份.clear()
            后端.控制台会话最后持久化.clear()
            后端.插件视图媒体令牌.clear()


__all__ = ["获取帮助网页地址", "启动帮助网页服务", "停止帮助网页服务"]
