"""单一控制台路由表。HTTP 提供全部接口，插件页内部分发只接受逐项声明的查询。"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from aiohttp import web
from multidict import MultiDict, MultiDictProxy

from .. import 帮助网页后端 as 后端
from ..登录认证 import 控制台密码
from . import (
    QQ阅读账号,
    传输,
    媒体服务,
    工作台,
    平台账号,
    晋江账号,
    消息操作,
    消息查询,
    网盘管理,
    群聊管理,
    起点账号,
    配置管理,
)

保存密码路由 = "/api/config/saved-password"


async def _处理插件视图媒体令牌(request: web.Request | 传输.内部查询) -> 传输.JSON结果:
    if not 后端._请求已授权(request):
        return 后端._控制台错误(401, "请先登录控制台")
    token = 后端.创建插件视图媒体令牌(request)
    if not token:
        return 后端._控制台错误(401, "请先登录控制台")
    结果: dict[str, Any] = {"ok": True, "view_token": token}
    if request.query.get("bot_summary") == "1":
        try:
            结果["bot_summary"] = {
                "profiles": await 工作台._读取控制台机器人列表(仅缓存=True),
                "version": 后端.控制台版本,
            }
        except Exception as exc:
            # 没有快照时由浏览器走原列表接口，不能把读取失败当作空列表。
            后端.logger.debug("插件页机器人列表预读失败：错误类型=%s", type(exc).__name__)
    return 传输.JSON结果(结果, headers={"Cache-Control": "private, no-store"})


控制台路由 = (
    ("get", "/tutorial-images/{filename}", 后端._处理教程图片),
    ("get", "/api/plugin-view/media-token", _处理插件视图媒体令牌),
    ("post", "/api/login", 后端._处理控制台登录),
    ("post", "/api/logout", 后端._处理控制台退出),
    ("get", "/api/dashboard", 工作台._处理控制台数据),
    ("get", "/api/runtime", 工作台._处理运行状态),
    ("get", "/api/bot-profile", 工作台._处理机器人资料),
    ("post", "/api/novel-switch", 配置管理._处理小说开关),
    ("post", "/api/novel-order", 配置管理._处理小说排序),
    ("post", "/api/pan-switch", 网盘管理._处理网盘切换),
    ("post", "/api/pan-enable", 网盘管理._处理网盘开关),
    ("get", "/api/config", 配置管理._处理插件配置数据),
    ("post", "/api/config", 配置管理._处理插件配置写入),
    ("post", "/api/shaoniandream/login", 配置管理._处理少年梦账号登录),
    ("post", "/api/qq-reader-api/keys", 配置管理._处理QQ阅读API密钥),
    ("post", 保存密码路由, 控制台密码.处理保存密码),
    ("post", "/api/database/test", 配置管理._处理数据库连接测试),
    ("get", "/api/pan-accounts/{platform}", 网盘管理._处理网盘账号列表),
    ("post", "/api/pan-accounts/{platform}", 网盘管理._处理网盘账号新增),
    ("post", "/api/pan-accounts/{platform}/scan", 网盘管理._处理夸克网页扫码开始),
    ("delete", "/api/pan-accounts/{platform}/scan", 网盘管理._处理夸克网页扫码取消),
    ("get", "/api/pan-accounts/{platform}/scan/{scan_id}", 网盘管理._处理夸克网页扫码状态),
    ("delete", "/api/pan-accounts/{platform}/scan/{scan_id}", 网盘管理._处理夸克网页扫码取消),
    ("delete", "/api/pan-accounts/{platform}", 网盘管理._处理网盘账号删除),
    ("post", "/api/pan-accounts/{platform}/enable", 网盘管理._处理网盘账号开关),
    ("post", "/api/pan-accounts/{platform}/default", 网盘管理._处理网盘账号默认),
    ("post", "/api/pan-account-selection", 网盘管理._处理网盘账号选择),
    ("get", "/api/qq-reader-auth", QQ阅读账号._处理QQ阅读登录态),
    ("get", "/api/qidian-auth", 起点账号._处理起点账号),
    ("post", "/api/qidian-auth", 起点账号._处理起点账号保存),
    ("post", "/api/qidian-auth/device", 起点账号._处理起点设备保存),
    ("delete", "/api/qidian-auth", 起点账号._处理起点账号删除),
    ("post", "/api/qidian-auth/refresh", 起点账号._处理起点账号刷新),
    ("post", "/api/qidian-auth/scan", 起点账号._处理起点扫码开始),
    ("get", "/api/qidian-auth/scan", 起点账号._处理起点扫码状态),
    ("delete", "/api/qidian-auth/scan", 起点账号._处理起点扫码取消),
    ("post", "/api/zlibrary-accounts/manage", 平台账号._处理ZLibrary账号管理),
    ("post", "/api/zlibrary-accounts/import", 平台账号._处理ZLibrary账号管理),
    ("get", "/api/zlibrary-accounts", 平台账号._处理ZLibrary账号资料),
    ("get", "/api/zlibrary-account", 平台账号._处理ZLibrary账号资料),
    ("post", "/api/zlibrary-account/refresh", 平台账号._处理ZLibrary账号资料),
    ("post", "/api/qq-reader-auth", QQ阅读账号._处理QQ阅读登录态保存),
    ("delete", "/api/qq-reader-auth", QQ阅读账号._处理QQ阅读登录态删除),
    ("post", "/api/qq-reader-auth/select", QQ阅读账号._处理QQ阅读账号选择),
    ("post", "/api/qq-reader-auth/enable", QQ阅读账号._处理QQ阅读账号启用),
    ("post", "/api/qq-reader-auth/refresh", QQ阅读账号._处理QQ阅读账号刷新),
    ("post", "/api/qq-reader-auth/credential", QQ阅读账号._处理QQ阅读账号凭据),
    ("post", "/api/qq-reader-auth/scan", QQ阅读账号._处理QQ阅读网页扫码开始),
    ("get", "/api/qq-reader-auth/scan", QQ阅读账号._处理QQ阅读网页扫码状态),
    ("delete", "/api/qq-reader-auth/scan", QQ阅读账号._处理QQ阅读网页扫码取消),
    ("post", "/api/qq-reader-auth/app-login/send-code", QQ阅读账号._处理QQ阅读App发送验证码),
    ("post", "/api/qq-reader-auth/app-login/phone", QQ阅读账号._处理QQ阅读App手机登录),
    ("post", "/api/qq-reader-auth/app-login/password", QQ阅读账号._处理QQ阅读App密码登录),
    ("post", "/api/qq-reader-auth/app-login/challenge", QQ阅读账号._处理QQ阅读App安全验证),
    ("delete", "/api/qq-reader-auth/app-login", QQ阅读账号._处理QQ阅读App登录取消),
    ("get", "/api/jinjiang-auth", 晋江账号._处理晋江登录态),
    ("post", "/api/jinjiang-auth", 晋江账号._处理晋江登录态保存),
    ("delete", "/api/jinjiang-auth", 晋江账号._处理晋江登录态删除),
    ("post", "/api/jinjiang-auth/select", 晋江账号._处理晋江账号选择),
    ("post", "/api/jinjiang-auth/enable", 晋江账号._处理晋江账号启用),
    ("post", "/api/jinjiang-auth/refresh", 晋江账号._处理晋江账号刷新),
    ("post", "/api/jinjiang-auth/scan", 晋江账号._处理晋江网页扫码开始),
    ("get", "/api/jinjiang-auth/scan", 晋江账号._处理晋江网页扫码状态),
    ("delete", "/api/jinjiang-auth/scan", 晋江账号._处理晋江网页扫码取消),
    ("get", "/api/stv-auth", 平台账号._处理STV账号),
    ("post", "/api/stv-auth", 平台账号._处理STV账号登录),
    ("delete", "/api/stv-auth", 平台账号._处理STV账号删除),
    ("post", "/api/stv-auth/action", 平台账号._处理STV账号操作),
    ("post", "/api/message/chats", 消息查询._处理消息聊天列表),
    ("post", "/api/message/history", 消息查询._处理消息历史),
    ("post", "/api/message/clear/preview", 消息操作._处理聊天清理预览),
    ("post", "/api/message/clear", 消息操作._处理聊天记录清理),
    ("post", "/api/message/user-profile/refresh", 群聊管理._处理私聊资料刷新),
    ("get", "/api/message/media", 媒体服务._处理消息媒体),
    ("get", "/api/message/local-media/{filename}", 媒体服务._处理本地发送媒体),
    ("get", "/api/message/layout", 消息操作._处理消息布局),
    ("post", "/api/message/layout", 消息操作._处理消息布局),
    ("get", "/api/message/events", 消息操作._处理消息事件),
    ("post", "/api/message/send", 消息操作._处理消息发送),
    ("post", "/api/message/recall", 消息操作._处理消息撤回),
    ("post", "/api/message/group-member/mute", 群聊管理._处理消息禁言),
    ("post", "/api/message/group-member/unmute", 群聊管理._处理消息解除禁言),
    ("post", "/api/message/group-member/mutes", 群聊管理._处理消息禁言状态),
    ("post", "/api/message/group-roles", 群聊管理._处理群角色),
    ("post", "/api/message/pin", 消息操作._处理消息置顶),
    ("post", "/api/message/read", 消息操作._处理消息已读),
    ("post", "/api/message/remarks", 群聊管理._处理群备注),
    ("post", "/api/message/group-info/refresh", 群聊管理._处理群信息刷新),
    ("post", "/api/message/group-settings", 群聊管理._处理群设置),
    ("post", "/api/message/group-announces", 群聊管理._处理群公告列表),
    ("post", "/api/message/group-approval", 群聊管理._处理群审批策略),
    ("post", "/api/message/group-approval/create", 群聊管理._处理群审批策略),
    ("post", "/api/message/group-approval/update", 群聊管理._处理群审批策略),
    ("post", "/api/message/group-approval/whitelist", 群聊管理._处理群审批策略),
    ("post", "/api/message/group-members", 群聊管理._处理群成员列表),
    ("post", "/api/message/group-member/info", 群聊管理._处理群成员信息),
    ("post", "/api/message/group-members/remove", 群聊管理._处理群成员批量移除),
    ("post", "/api/message/group-blacklist", 群聊管理._处理群黑名单查询),
    ("post", "/api/message/group-blacklist/update", 群聊管理._处理群黑名单操作),
    ("post", "/api/message/group-ad", 群聊管理._处理群广告开关),
    ("post", "/api/message/group-welcome", 群聊管理._处理进群欢迎开关),
    ("post", "/api/message/group-pan", 网盘管理._处理群网盘选择),
)

# 不按路径前缀开放。动态路由、密码、扫码、上传和业务写入全部保留原 HTTP 边界。
_读取 = {
    "get": frozenset(
        {
            "/api/dashboard",
            "/api/runtime",
            "/api/bot-profile",
            "/api/plugin-view/media-token",
            "/api/message/layout",
            "/api/config",
            "/api/qq-reader-auth",
            "/api/qidian-auth",
            "/api/jinjiang-auth",
            "/api/stv-auth",
            "/api/zlibrary-accounts",
            "/api/zlibrary-account",
        }
    ),
    "post": frozenset(
        {
            "/api/message/chats",
            "/api/message/history",
            "/api/message/group-settings",
            "/api/message/group-roles",
            "/api/message/group-member/mutes",
            "/api/message/group-announces",
        }
    ),
}
_混合操作 = frozenset(
    {
        "/api/message/group-ad",
        "/api/message/group-welcome",
        "/api/message/group-pan",
    }
)
_查询处理器 = {
    (方法.upper(), 路径): 处理器
    for 方法, 路径, 处理器 in 控制台路由
    if 路径 in _读取.get(方法, ()) or (方法 == "post" and 路径 in _混合操作)
}


def 注册(app: web.Application) -> None:
    for 方法, 路径, 处理器 in 控制台路由:
        getattr(app.router, f"add_{方法}")(路径, 处理器)


async def 分发内部查询(
    路径: str,
    方法: str,
    查询: list[tuple[str, str]],
    数据: Any,
    会话值: str,
    *,
    消息压缩: bool,
) -> dict[str, Any] | None:
    """None 只表示没有执行。已进入控制器的请求即使失败也不回退到 HTTP 重放。"""
    处理器 = _查询处理器.get((方法, 路径))
    服务 = 后端.当前帮助网页服务
    if 处理器 is None or 服务 is None or not hasattr(服务, "事件循环"):
        return None
    if 路径 in _混合操作 and (not isinstance(数据, dict) or 数据.get("action") != "get"):
        return None
    if 方法 == "POST" and not isinstance(数据, dict):
        return {"http_status": 400, "body": {"ok": False, "error": "请求参数无效"}}
    if not 服务.事件循环.is_running() or 后端.网页服务启动状态 is not True:
        return {"http_status": 503, "body": {"ok": False, "error": "控制台正在更新"}}
    调用 = _执行内部查询(服务, 处理器, 路径, 方法, 查询, 数据, 会话值, 消息压缩)
    if 服务.事件循环 is asyncio.get_running_loop():
        return await 调用
    # 宿主与插件监听在不同事件循环时，将整个调用移交给服务循环，不能跨循环操作锁与任务。
    try:
        结果 = asyncio.run_coroutine_threadsafe(调用, 服务.事件循环)
    except RuntimeError:
        调用.close()
        raise
    return await asyncio.wrap_future(结果)


async def _执行内部查询(
    服务: 后端.帮助网页服务,
    处理器: Any,
    路径: str,
    方法: str,
    查询: list[tuple[str, str]],
    数据: Any,
    会话值: str,
    消息压缩: bool,
) -> dict[str, Any]:
    if 后端.当前帮助网页服务 is not 服务 or 后端.网页服务启动状态 is not True:
        return {"http_status": 503, "body": {"ok": False, "error": "控制台正在更新"}}
    if len(服务.内部请求) >= 128:
        return {"http_status": 503, "body": {"ok": False, "error": "查询繁忙，请稍后重试"}}
    if not 会话值 or 后端.控制台会话.get(会话值, 0) <= time.time():
        return {"http_status": 401, "body": {"ok": False, "error": "请先登录控制台"}}
    请求 = 传输.内部查询(
        路径,
        方法,
        MultiDictProxy(MultiDict(查询)),
        会话值,
        dict(数据) if 方法 == "POST" else None,
    )

    # HTTP 服务和插件页可能在同一事件循环的不同任务中，不能继承调用者上一次的机器人。
    async def 查询并编码() -> dict[str, Any]:
        with 后端.绑定机器人作用域(""):
            结果 = await 后端.执行控制台请求(请求, 处理器)
        if not isinstance(结果, 传输.JSON结果):
            raise TypeError("控制台查询必须返回结构化结果")
        return await 结果.转插件页(消息压缩)

    任务 = asyncio.create_task(查询并编码(), name="控制台内部查询")
    服务.内部请求.add(任务)
    try:
        输出 = await 任务
    finally:
        服务.内部请求.discard(任务)
    if 服务 is not 后端.当前帮助网页服务 or 后端.网页服务启动状态 is False:
        return {"http_status": 503, "body": {"ok": False, "error": "服务已更新，请刷新页面"}}
    if 后端.控制台会话.get(会话值, 0) <= time.time():
        return {"http_status": 401, "body": {"ok": False, "error": "登录状态已更新，请重新登录"}}
    return 输出
