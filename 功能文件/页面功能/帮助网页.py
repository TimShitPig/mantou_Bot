"""帮助网页服务入口。

该模块只负责网页服务生命周期、路由注册和模板选择；配置读取、鉴权与
API 处理在 :mod:`帮助网页后端`，页面资源在独立的页面模块中维护。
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

帮助网页服务 = 后端.帮助网页服务
保存密码路由 = "/api/config/saved-password"


def 获取帮助网页地址(配置: Any = None) -> str:
    """返回帮助菜单使用的网页地址。"""

    return 后端.获取帮助网页地址(配置)


async def _处理插件视图媒体令牌(request: web.Request) -> web.Response:
    if not 后端._请求已授权(request):
        return 后端._控制台错误(401, "请先登录控制台")
    token = 后端.创建插件视图媒体令牌(request)
    if not token:
        return 后端._控制台错误(401, "请先登录控制台")
    结果: dict[str, Any] = {"ok": True, "view_token": token}
    if request.query.get("bot_summary") == "1":
        try:
            结果["bot_summary"] = {
                "profiles": await 后端._读取控制台机器人列表(仅缓存=True),
                "version": 后端.控制台版本,
            }
        except Exception as exc:
            # 没有快照时由浏览器走原列表接口，不能把读取失败当作空列表。
            logger.debug("插件页机器人列表预读失败：错误类型=%s", type(exc).__name__)
    return web.json_response(结果, headers={"Cache-Control": "private, no-store"})


def _注册路由(app: web.Application) -> None:
    QQ阅读开放接口.注册路由(app, lambda: 后端.当前帮助网页配置)
    知乎账号后台.注册路由(app, 后端)
    路由 = (
        ("get", "/tutorial-images/{filename}", 后端._处理教程图片),
        ("get", "/api/plugin-view/media-token", _处理插件视图媒体令牌),
        ("post", "/api/login", 后端._处理控制台登录),
        ("post", "/api/logout", 后端._处理控制台退出),
        ("get", "/api/dashboard", 后端._处理控制台数据),
        ("get", "/api/runtime", 后端._处理运行状态),
        ("get", "/api/bot-profile", 后端._处理机器人资料),
        ("post", "/api/novel-switch", 后端._处理小说开关),
        ("post", "/api/pan-switch", 后端._处理网盘切换),
        ("post", "/api/pan-enable", 后端._处理网盘开关),
        ("get", "/api/config", 后端._处理插件配置数据),
        ("post", "/api/config", 后端._处理插件配置写入),
        ("post", "/api/shaoniandream/login", 后端._处理少年梦账号登录),
        ("post", "/api/qq-reader-api/keys", 后端._处理QQ阅读API密钥),
        ("post", 保存密码路由, 控制台密码.处理保存密码),
        ("post", "/api/database/test", 后端._处理数据库连接测试),
        ("get", "/api/pan-accounts/{platform}", 后端._处理网盘账号列表),
        ("post", "/api/pan-accounts/{platform}", 后端._处理网盘账号新增),
        ("post", "/api/pan-accounts/{platform}/scan", 后端._处理夸克网页扫码开始),
        ("delete", "/api/pan-accounts/{platform}/scan", 后端._处理夸克网页扫码取消),
        ("get", "/api/pan-accounts/{platform}/scan/{scan_id}", 后端._处理夸克网页扫码状态),
        ("delete", "/api/pan-accounts/{platform}/scan/{scan_id}", 后端._处理夸克网页扫码取消),
        ("delete", "/api/pan-accounts/{platform}", 后端._处理网盘账号删除),
        ("post", "/api/pan-accounts/{platform}/enable", 后端._处理网盘账号开关),
        ("post", "/api/pan-accounts/{platform}/default", 后端._处理网盘账号默认),
        ("post", "/api/pan-account-selection", 后端._处理网盘账号选择),
        ("get", "/api/qq-reader-auth", 后端._处理QQ阅读登录态),
        ("get", "/api/qidian-auth", 后端._处理起点账号),
        ("post", "/api/qidian-auth", 后端._处理起点账号保存),
        ("post", "/api/qidian-auth/device", 后端._处理起点设备保存),
        ("delete", "/api/qidian-auth", 后端._处理起点账号删除),
        ("post", "/api/qidian-auth/refresh", 后端._处理起点账号刷新),
        ("post", "/api/qidian-auth/scan", 后端._处理起点扫码开始),
        ("get", "/api/qidian-auth/scan", 后端._处理起点扫码状态),
        ("delete", "/api/qidian-auth/scan", 后端._处理起点扫码取消),
        ("post", "/api/zlibrary-accounts/manage", 后端._处理ZLibrary账号管理),
        ("post", "/api/zlibrary-accounts/import", 后端._处理ZLibrary账号管理),
        ("get", "/api/zlibrary-accounts", 后端._处理ZLibrary账号资料),
        ("get", "/api/zlibrary-account", 后端._处理ZLibrary账号资料),
        ("post", "/api/zlibrary-account/refresh", 后端._处理ZLibrary账号资料),
        ("post", "/api/qq-reader-auth", 后端._处理QQ阅读登录态保存),
        ("delete", "/api/qq-reader-auth", 后端._处理QQ阅读登录态删除),
        ("post", "/api/qq-reader-auth/select", 后端._处理QQ阅读账号选择),
        ("post", "/api/qq-reader-auth/enable", 后端._处理QQ阅读账号启用),
        ("post", "/api/qq-reader-auth/refresh", 后端._处理QQ阅读账号刷新),
        ("post", "/api/qq-reader-auth/credential", 后端._处理QQ阅读账号凭据),
        ("post", "/api/qq-reader-auth/scan", 后端._处理QQ阅读网页扫码开始),
        ("get", "/api/qq-reader-auth/scan", 后端._处理QQ阅读网页扫码状态),
        ("delete", "/api/qq-reader-auth/scan", 后端._处理QQ阅读网页扫码取消),
        ("post", "/api/qq-reader-auth/app-login/send-code", 后端._处理QQ阅读App发送验证码),
        ("post", "/api/qq-reader-auth/app-login/phone", 后端._处理QQ阅读App手机登录),
        ("post", "/api/qq-reader-auth/app-login/password", 后端._处理QQ阅读App密码登录),
        ("post", "/api/qq-reader-auth/app-login/challenge", 后端._处理QQ阅读App安全验证),
        ("delete", "/api/qq-reader-auth/app-login", 后端._处理QQ阅读App登录取消),
        ("get", "/api/jinjiang-auth", 后端._处理晋江登录态),
        ("post", "/api/jinjiang-auth", 后端._处理晋江登录态保存),
        ("delete", "/api/jinjiang-auth", 后端._处理晋江登录态删除),
        ("post", "/api/jinjiang-auth/select", 后端._处理晋江账号选择),
        ("post", "/api/jinjiang-auth/enable", 后端._处理晋江账号启用),
        ("post", "/api/jinjiang-auth/refresh", 后端._处理晋江账号刷新),
        ("post", "/api/jinjiang-auth/scan", 后端._处理晋江网页扫码开始),
        ("get", "/api/jinjiang-auth/scan", 后端._处理晋江网页扫码状态),
        ("delete", "/api/jinjiang-auth/scan", 后端._处理晋江网页扫码取消),
        ("get", "/api/stv-auth", 后端._处理STV账号),
        ("post", "/api/stv-auth", 后端._处理STV账号登录),
        ("delete", "/api/stv-auth", 后端._处理STV账号删除),
        ("post", "/api/stv-auth/action", 后端._处理STV账号操作),
        ("post", "/api/message/chats", 后端._处理消息聊天列表),
        ("post", "/api/message/history", 后端._处理消息历史),
        ("post", "/api/message/clear/preview", 后端._处理聊天清理预览),
        ("post", "/api/message/clear", 后端._处理聊天记录清理),
        ("post", "/api/message/user-profile/refresh", 后端._处理私聊资料刷新),
        ("get", "/api/message/media", 后端._处理消息媒体),
        ("get", "/api/message/local-media/{filename}", 后端._处理本地发送媒体),
        ("get", "/api/message/layout", 后端._处理消息布局),
        ("post", "/api/message/layout", 后端._处理消息布局),
        ("get", "/api/message/events", 后端._处理消息事件),
        ("post", "/api/message/send", 后端._处理消息发送),
        ("post", "/api/message/recall", 后端._处理消息撤回),
        ("post", "/api/message/group-member/mute", 后端._处理消息禁言),
        ("post", "/api/message/group-member/unmute", 后端._处理消息解除禁言),
        ("post", "/api/message/group-member/mutes", 后端._处理消息禁言状态),
        ("post", "/api/message/group-roles", 后端._处理群角色),
        ("post", "/api/message/pin", 后端._处理消息置顶),
        ("post", "/api/message/read", 后端._处理消息已读),
        ("post", "/api/message/remarks", 后端._处理群备注),
        ("post", "/api/message/group-info/refresh", 后端._处理群信息刷新),
        ("post", "/api/message/group-settings", 后端._处理群设置),
        ("post", "/api/message/group-announces", 后端._处理群公告列表),
        ("post", "/api/message/group-approval", 后端._处理群审批策略),
        ("post", "/api/message/group-approval/create", 后端._处理群审批策略),
        ("post", "/api/message/group-approval/update", 后端._处理群审批策略),
        ("post", "/api/message/group-approval/whitelist", 后端._处理群审批策略),
        ("post", "/api/message/group-members", 后端._处理群成员列表),
        ("post", "/api/message/group-member/info", 后端._处理群成员信息),
        ("post", "/api/message/group-members/remove", 后端._处理群成员批量移除),
        ("post", "/api/message/group-blacklist", 后端._处理群黑名单查询),
        ("post", "/api/message/group-blacklist/update", 后端._处理群黑名单操作),
        ("post", "/api/message/group-ad", 后端._处理群广告开关),
        ("post", "/api/message/group-welcome", 后端._处理进群欢迎开关),
        ("post", "/api/message/group-pan", 后端._处理群网盘选择),
    )
    for 方法, 路径, 处理器 in 路由:
        getattr(app.router, f"add_{方法}")(路径, 处理器)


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
    """压缩控制台 HTML/JSON，实时事件流和 WebSocket 保持原样。"""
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
    try:
        响应.enable_compression()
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


async def 启动帮助网页服务(配置: Any = None, *, 插件版本: str = "") -> 帮助网页服务 | None:
    """先启动监听；数据库会话和公网地址在后台恢复。"""
    await 停止帮助网页服务(后端.当前帮助网页服务, 保留会话=True)
    后端.当前帮助网页服务 = None
    后端.控制台版本 = str(插件版本 or "").strip().removeprefix("v")
    后端.网页服务启动状态 = False
    后端.当前帮助网页配置 = 配置
    后端.同步控制台会话认证(配置)
    基础地址 = 后端._计算帮助网页启动地址(配置)
    public_url = 后端._构造控制台访问地址(基础地址, 配置)
    host, port = 后端._读取监听配置(配置)
    app = web.Application(
        client_max_size=300 * 1024 * 1024,
        middlewares=[_等待控制台会话恢复, _限制保存密码请求, 后端.机器人作用域中间件, _压缩控制台响应, _媒体代理跨域],
    )
    _注册路由(app)
    runner = web.AppRunner(app, access_log=None, shutdown_timeout=2.0)
    try:
        await runner.setup()
        await web.TCPSite(runner, host, port).start()
    except Exception as exc:
        await runner.cleanup()
        logger.warning("帮助控制台启动失败：错误类型=%s", type(exc).__name__)
        return None
    服务 = 后端.当前帮助网页服务 = 帮助网页服务(runner, public_url, host, port)
    后端.网页服务启动状态 = True
    后端._安排控制台后台任务(后端._清理本地发送媒体同步)
    后端.控制台会话恢复任务 = asyncio.create_task(_恢复控制台会话(服务, 配置), name="控制台会话恢复")
    for 任务 in (后端.控制台会话恢复任务, asyncio.create_task(_刷新公开地址(服务, 配置), name="控制台公开地址")):
        后端.控制台后台任务.add(任务)
        任务.add_done_callback(后端.控制台后台任务.discard)
    logger.info("帮助控制台已启动：监听地址=%s, 监听端口=%s, 访问地址=%s", host, port, 基础地址)
    return 服务


async def 停止帮助网页服务(服务: 帮助网页服务 | None, *, 保留会话: bool = False) -> None:
    if 后端.当前帮助网页服务 is 服务:
        后端.网页服务启动状态 = False
    try:
        await QQ阅读开放接口.停止接口服务(保留任务=保留会话)
        await 后端._取消全部夸克网页扫码()
        await 后端._取消全部QQ阅读网页扫码()
        await 后端._取消全部起点扫码()
        await 后端._取消全部QQ阅读App登录()
        await 后端._取消全部晋江网页扫码()
        await 后端.停止实时连接()
        if 服务 is not None:
            await 服务.runner.cleanup()
    except Exception as exc:
        logger.warning("帮助控制台停止失败：错误类型=%s", type(exc).__name__)
    finally:
        try:
            await 后端.关闭媒体代理会话()
        except Exception as exc:
            logger.debug("帮助控制台媒体代理会话关闭失败：错误类型=%s", type(exc).__name__)
        后端.关闭控制台执行器()
        后端.控制台会话恢复任务 = None
        if 后端.当前帮助网页服务 is 服务:
            后端.当前帮助网页服务 = None
            后端.网页服务启动状态 = None
            后端.当前帮助网页配置 = None
            if not 保留会话:
                后端.控制台会话.clear()
                后端.控制台会话身份.clear()
                后端.控制台会话最后持久化.clear()


__all__ = ["获取帮助网页地址", "启动帮助网页服务", "停止帮助网页服务"]
