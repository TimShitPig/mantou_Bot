"""群聊管理、群状态快照与资料更新。"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Callable
from typing import Any

from aiohttp import web

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import (
    获取当前机器人AppID,
)

from .. import 帮助网页后端 as 核心
from . import 任务调度, 消息查询
from .传输 import JSON结果


async def _处理消息禁言(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return 核心._控制台错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    成员标识 = str((数据 or {}).get("member_openid") or "").strip()
    try:
        分钟数 = int((数据 or {}).get("minutes") or 30)
    except (TypeError, ValueError):
        分钟数 = 30
    if not 会话标识 or not 成员标识:
        return 核心._控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        结果 = await 消息记录.禁言群成员(会话标识, 成员标识, 分钟数, str((数据 or {}).get("appid") or ""))
        if not 结果.get("ok"):
            return 核心._控制台错误(409, str(结果.get("message") or "禁言失败"))
        return JSON结果({"ok": True, "message": "禁言成功"})
    except Exception as exc:
        核心.logger.warning("帮助控制台消息禁言失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "禁言失败，请稍后再试")


def _读取网页群状态快照(
    类型: str,
    会话标识: str,
    appid: str = "",
    强制: bool = False,
) -> dict[str, Any]:
    """状态读取不等待官方接口。停用或未连接时只返回快照，不触发补查。"""
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    会话标识, appid = 消息记录._网页群状态作用域(会话标识, appid)
    允许查询 = 消息记录.群会话允许查询资料(会话标识, appid)
    通道可用 = 允许查询 and 消息记录.群资料通道可用(appid)
    if not 通道可用:
        for 清理键 in (("roles", appid, 会话标识), ("mutes", appid, 会话标识)):
            旧任务 = 核心.群状态刷新任务.pop(清理键, None)
            if 旧任务 is not None and not 旧任务.done():
                旧任务.cancel()
            if not 允许查询:
                核心.群状态刷新失败冷却.pop(清理键, None)
    if not 允许查询:
        状态 = {
            "chat_id": 会话标识,
            "chat_type": "group",
            "appid": appid,
            "available": False,
            "has_data": False,
            "cached": False,
            "pending": False,
            "stale": False,
            "refreshing": False,
            "status": "unavailable",
            "next_refresh_at": 0,
            "retry_after_ms": 1000,
        }
        if 类型 == "mutes":
            return {**消息记录._复制群禁言状态(None), **状态}
        return {
            "roles": {},
            "bot_is_admin": None,
            "bot_in_group": None,
            "bot_role": "",
            "membership_status": "unknown",
            "membership_checked_at": 0,
            "membership_revision": 0,
            "allow_proactive_msg": None,
            "recv_msg_setting": "",
            **状态,
        }

    读取 = 消息记录.获取网页群禁言快照 if 类型 == "mutes" else 消息记录.获取网页群角色快照
    状态, 需要刷新 = 读取(会话标识, appid)
    键 = (类型, str(状态["appid"]), str(状态["chat_id"]))
    现有任务 = 核心.群状态刷新任务.get(键)
    if 现有任务 is not None and 现有任务.done():
        核心.群状态刷新任务.pop(键, None)
        现有任务 = None
    当前时间 = time.monotonic()
    for 冷却键, 截止 in tuple(核心.群状态刷新失败冷却.items()):
        if 截止 <= 当前时间:
            核心.群状态刷新失败冷却.pop(冷却键, None)
    冷却中 = 核心.群状态刷新失败冷却.get(键, 0.0) > 当前时间
    if 通道可用 and (需要刷新 or 强制) and 现有任务 is None and (强制 or not 冷却中):
        if 核心._群状态刷新并发 is None:
            核心._群状态刷新并发 = asyncio.Semaphore(2)
        并发 = 核心._群状态刷新并发

        async def 刷新() -> None:
            def 仍可刷新() -> bool:
                return (
                    核心.群状态刷新任务.get(键) is asyncio.current_task()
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
                            核心.群状态刷新失败冷却[键] = time.monotonic() + 30
                        else:
                            核心.群状态刷新失败冷却.pop(键, None)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if not 仍可刷新():
                    return
                核心.群状态刷新失败冷却[键] = time.monotonic() + 30
                核心.logger.debug("帮助控制台群状态后台刷新失败：类型=%s，错误类型=%s", 类型, type(exc).__name__)

        现有任务 = asyncio.create_task(刷新(), name="控制台群状态刷新")
        核心.群状态刷新任务[键] = 现有任务
        核心.控制台后台任务.add(现有任务)

        def 结束(任务: asyncio.Task[Any]) -> None:
            if 核心.群状态刷新任务.get(键) is 任务:
                核心.群状态刷新任务.pop(键, None)
            核心.控制台后台任务.discard(任务)
            if not 任务.cancelled():
                任务.exception()

        现有任务.add_done_callback(结束)
    状态["refreshing"] = 现有任务 is not None and not 现有任务.done()
    冷却剩余 = max(0.0, 核心.群状态刷新失败冷却.get(键, 0.0) - time.monotonic())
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
        for 字段 in (
            "chat_id",
            "chat_type",
            "appid",
            "available",
            "has_data",
            "pending",
            "stale",
            "refreshing",
            "status",
            "retry_after_ms",
        ):
            if 字段 in 状态:
                归一化[字段] = 状态[字段]
        return 归一化
    return 状态


async def _处理消息禁言状态(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "group").strip().lower()
    appid = str((数据 or {}).get("appid") or "").strip()
    强制 = (数据 or {}).get("force") is True
    if not 会话标识 or len(会话标识) > 200 or 类型 != "group":
        return 核心._控制台错误(400, "群聊参数无效")
    try:
        状态 = _读取网页群状态快照("mutes", 会话标识, appid, 强制)
        return JSON结果({"ok": True, **状态}, headers={"Cache-Control": "no-store"})
    except ValueError:
        return 核心._控制台错误(400, "群聊与机器人不匹配，请刷新资料")
    except Exception as exc:
        核心.logger.warning("帮助控制台群禁言快照读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(503, "群状态暂时不可用，请稍后重试")


async def _处理消息解除禁言(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return 核心._控制台错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    成员标识 = str((数据 or {}).get("member_openid") or "").strip()
    appid = str((数据 or {}).get("appid") or "").strip()
    if not 会话标识 or not 成员标识:
        return 核心._控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        结果 = await 消息记录.解除群成员禁言(会话标识, 成员标识, appid)
        if not 结果.get("ok"):
            return 核心._控制台错误(409, str(结果.get("message") or "解除禁言失败"))
        return JSON结果({"ok": True, "message": "解除禁言成功"})
    except Exception as exc:
        核心.logger.warning("帮助控制台解除禁言失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "解除禁言失败，请稍后重试")


async def _处理群角色(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    if not 会话标识 or len(会话标识) > 200:
        return 核心._控制台错误(400, "会话参数无效")
    try:
        状态 = _读取网页群状态快照("roles", 会话标识, str((数据 or {}).get("appid") or "").strip())
        return JSON结果({"ok": True, **状态}, headers={"Cache-Control": "no-store"})
    except ValueError:
        return 核心._控制台错误(400, "群聊与机器人不匹配，请刷新资料")
    except Exception as exc:
        核心.logger.warning("帮助控制台群角色快照读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(503, "群角色暂时不可用，请稍后重试")


def _群设置响应(结果: dict[str, Any], 状态码: int = 200) -> JSON结果:
    return JSON结果(结果, status=状态码, headers={"Cache-Control": "no-store"})


def _群设置错误(状态码: int, 文本: str) -> JSON结果:
    return _群设置响应({"ok": False, "error": 文本}, 状态码)


def _群设置请求范围(数据: dict[str, Any]) -> dict[str, str]:
    return {"chat_id": 数据["chat_id"], "chat_type": "group", "appid": 数据["appid"]}


_群设置标识格式 = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_群设置AppID格式 = re.compile(r"[0-9]{4,32}\Z")


async def _读取群设置请求(
    request: web.Request,
    要求已知: bool = False,
) -> tuple[dict[str, Any] | None, JSON结果 | None]:
    """所有群设置入口共享鉴权、同源和显式群作用域校验。"""
    if not 核心._请求已授权(request):
        return None, _群设置错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return None, _群设置错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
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
        核心.logger.warning("帮助控制台群设置范围检查失败：错误类型=%s", type(exc).__name__)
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


async def _调用群设置业务(数据: dict[str, Any], 函数名: str, 失败提示: str, **参数: Any) -> JSON结果:
    try:
        from 功能文件.管理功能.群聊功能 import 群聊设置

        结果 = await getattr(群聊设置, 函数名)(数据["chat_id"], appid=数据["appid"], **参数)
        if not isinstance(结果, dict):
            return _群设置响应({"ok": False, "error": 失败提示, **_群设置请求范围(数据)}, 502)
        if 函数名 == "批量移除群成员" and (结果.get("ok") is True or 结果.get("partial") is True):
            消息查询.失效当前机器人列表()
        if 结果.get("ok") is not True:
            原始状态 = 结果.get("http_status")
            状态码 = 原始状态 if type(原始状态) is int and 400 <= 原始状态 <= 599 else 409
            原因 = 结果.get("reason")
            受控提示 = (
                {
                    "platform_missing": "QQ 官方机器人尚未加载，请检查 AstrBot 的平台状态",
                    "http_missing": "QQ 官方机器人尚未连接，请在 AstrBot 启用并连接后再刷新",
                    "appid_mismatch": "群聊与机器人身份不匹配，请重新选择机器人",
                    "sandbox": "请使用正式环境的 QQ 官方机器人",
                    "stale_read": "群资料或机器人连接已变更，请刷新重试",
                    "api_permission": "机器人尚未开通此群管理接口",
                    "group_permission": "请群主为机器人开启本群「移除群成员」权限",
                    "auth_expired": "机器人登录状态暂时失效，请稍后重试",
                    "auth_cooldown": "机器人认证暂时不可用，请稍后再试",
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
                }.get(原因, 失败提示)
                if isinstance(原因, str)
                else 失败提示
            )
            错误码 = 结果.get("code")
            if 函数名 == "获取群成员信息" and isinstance(结果.get("diagnostics"), dict):
                受控提示 = 群聊设置.群成员资料失败提示(结果["diagnostics"])
            elif 函数名 == "批量移除群成员" and 原因 == "remove_unconfirmed":
                受控提示 = "成员移除结果未确认，请先核对群成员，勿重复提交"
            elif 函数名 == "批量移除群成员" and 结果.get("qq_http_status") == 403 and type(错误码) is not int:
                受控提示 = "QQ 移除接口返回 HTTP 403，未提供业务码，请核对机器人管理端开关和群主授权"
            elif type(错误码) is int:
                from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import (
                    获取QQ官方错误说明,
                )

                阶段 = {
                    "获取群公告列表": "group_announces",
                    "获取群成员列表": "group_members",
                    "获取群成员信息": "group_member",
                    "批量移除群成员": "group_remove",
                    "获取群黑名单": "group_blacklist_get",
                    "批量添加群黑名单": "group_blacklist_set",
                    "批量移除群黑名单": "group_blacklist_set",
                }.get(函数名, "")
                受控提示 = 获取QQ官方错误说明(错误码, 阶段)
            if 函数名 == "批量移除群成员":
                # 单行区分发前拦截、QQ 明确响应和结果未知。绝不记录成员、凭据或响应原文。
                发前原因 = (
                    "target_protected",
                    "scope_mismatch",
                    "invalid_batch",
                    "invalid_anchor",
                    "invalid_scope",
                    "appid_missing",
                    "appid_mismatch",
                    "platform_missing",
                    "http_missing",
                    "sandbox",
                    "auth_expired",
                    "rate_limited",
                )
                请求 = 结果.get("remove_request")
                if 请求 not in ("responded", "unknown"):
                    请求 = "not_sent" if 原因 in 发前原因 else "unknown"
                记录原因 = (
                    原因
                    if 原因
                    in (*发前原因, "remove_unconfirmed", "group_permission", "api_permission", "upstream_error")
                    else "unknown"
                )
                上游状态 = 结果.get("qq_http_status")
                核心.logger.warning(
                    "帮助控制台群设置操作失败：阶段=批量移除群成员，插件版本=%s，remove_request=%s，"
                    "reason=%s，本地HTTP状态=%s，QQ_HTTP=%s，业务码=%s，appid=%s，群标识=%s",
                    核心.控制台版本 or "unknown",
                    请求,
                    记录原因,
                    状态码,
                    上游状态 if type(上游状态) is int else "none",
                    错误码 if type(错误码) is int else "none",
                    数据["appid"],
                    数据["chat_id"],
                )
            elif 原因 != "auth_cooldown":
                记录原因 = 原因 if 原因 in (
                    "platform_missing", "http_missing", "appid_mismatch", "sandbox", "stale_read",
                    "auth_mismatch", "api_permission", "auth_expired", "rate_limited",
                    "invalid_response", "upstream_error", "scope_mismatch",
                ) else "unknown"
                核心.logger.warning(
                    "帮助控制台群设置操作失败：阶段=%s，群标识=%s，appid=%s，本地HTTP状态=%s，业务码=%s，reason=%s",
                    函数名,
                    数据["chat_id"],
                    数据["appid"],
                    状态码,
                    错误码 if type(错误码) is int else "none",
                    记录原因,
                )
            return _群设置响应(
                {**结果, "ok": False, "error": 受控提示, "message": 受控提示, **_群设置请求范围(数据)},
                状态码,
            )
        return _群设置响应({**结果, **_群设置请求范围(数据)})
    except Exception as exc:
        核心.logger.warning(
            "帮助控制台群设置操作失败：阶段=%s，群标识=%s，appid=%s，错误类型=%s",
            函数名,
            数据["chat_id"],
            数据["appid"],
            type(exc).__name__,
        )
        return _群设置响应({"ok": False, "error": 失败提示, **_群设置请求范围(数据)}, 502)


async def _处理群设置(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    return await _调用群设置业务(数据, "获取群设置", "群设置读取失败，请稍后再试")


async def _处理群公告列表(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    游标, 条数, 强制刷新 = 数据.get("cursor", ""), 数据.get("limit", 10), 数据.get("force", False)
    if (
        not isinstance(游标, str)
        or len(游标) > 2048
        or type(条数) is not int
        or not 1 <= 条数 <= 50
        or type(强制刷新) is not bool
    ):
        return _群设置错误(400, "群公告分页参数无效")
    return await _调用群设置业务(
        数据,
        "获取群公告列表",
        "群公告读取失败，请稍后再试",
        cursor=游标,
        limit=条数,
        force=强制刷新,
    )


async def _处理群审批策略(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    操作 = request.path.rsplit("/", 1)[-1]
    if 操作 == "group-approval":
        return await _调用群设置业务(数据, "获取群审批策略", "审批策略读取失败，请稍后再试")
    字段 = {
        "create": {"remark"},
        "update": {"strategy_id", "is_enable"},
        "whitelist": {"strategy_id", "op", "whitelist_users"},
    }.get(操作)
    if not 字段 or 数据.keys() - 字段 - {"chat_id", "chat_type", "appid"}:
        return _群设置错误(400, "审批策略操作参数无效")

    def 校验授权():
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        已知 = 消息记录._读取作用域会话缓存(数据["chat_id"], "group", 数据["appid"])
        return (
            isinstance(已知, dict)
            and 已知.get("chat_type") == "group"
            and 已知.get("appid") == 数据["appid"] == 获取当前机器人AppID()
            and 数据["appid"] in 消息记录.获取已配置机器人AppID列表()
            and 核心._请求已授权(request)
        )

    return await _调用群设置业务(
        数据,
        "写入群审批策略",
        "审批操作失败，请刷新策略后核对",
        操作=操作,
        参数={键: 数据[键] for 键 in 字段 if 键 in 数据},
        校验授权=校验授权,
    )


async def _处理群成员列表(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    游标 = 数据.get("cursor", "")
    强制刷新 = 数据.get("force", False)
    if not isinstance(游标, str) or len(游标) > 2048 or not isinstance(强制刷新, bool):
        return _群设置错误(400, "成员分页参数无效")
    return await _调用群设置业务(
        数据,
        "获取群成员列表",
        "群成员列表读取失败，请稍后再试",
        cursor=游标,
        force=强制刷新,
    )


async def _处理群成员信息(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    成员标识 = 数据.get("member_openid")
    强制刷新 = 数据.get("force", False)
    if not _群设置成员参数有效(成员标识) or not isinstance(强制刷新, bool):
        return _群设置错误(400, "成员参数无效")
    return await _调用群设置业务(
        数据,
        "获取群成员信息",
        "群成员信息读取失败，请稍后再试",
        member_openid=成员标识.strip(),
        force=强制刷新,
    )


async def _处理群成员批量移除(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    成员列表 = 数据.get("member_openids")
    同时拉黑 = 数据.get("add_to_member_blacklist", False)
    if not _群设置批量成员有效(成员列表) or not isinstance(同时拉黑, bool):
        return _群设置错误(400, "成员移除参数无效，单次最多选择 20 人")
    if 数据.keys() - {
        "chat_id",
        "chat_type",
        "appid",
        "member_openids",
        "add_to_member_blacklist",
        "anchor_message_id",
    }:
        return _群设置错误(400, "成员移除参数无效")
    # 显式空值不能退回无锚点的最近消息模式。撤回列表仅由服务端查询生成。
    if "anchor_message_id" in 数据 and 数据["anchor_message_id"] is None:
        return _群设置错误(400, "移除关联的消息无效，请重新选择群消息")
    return await _调用群设置业务(
        数据,
        "批量移除群成员",
        "群成员移除失败，请稍后再试",
        member_openids=[成员.strip() for 成员 in 成员列表],
        add_to_member_blacklist=同时拉黑,
        anchor_message_id=数据.get("anchor_message_id"),
    )


async def _处理群黑名单查询(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    游标 = 数据.get("cursor", "")
    条数 = 数据.get("limit", 20)
    强制刷新 = 数据.get("force", False)
    if (
        not isinstance(游标, str)
        or len(游标) > 2048
        or type(条数) is not int
        or not 1 <= 条数 <= 100
        or not isinstance(强制刷新, bool)
    ):
        return _群设置错误(400, "黑名单分页参数无效")
    return await _调用群设置业务(
        数据,
        "获取群黑名单",
        "群黑名单读取失败，请稍后再试",
        cursor=游标,
        limit=条数,
        force=强制刷新,
    )


async def _处理群黑名单操作(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取群设置请求(request)
    if 错误 is not None:
        return 错误
    成员列表 = 数据.get("member_openids")
    操作 = 数据.get("op")
    if not _群设置批量成员有效(成员列表) or not isinstance(操作, str) or 操作 not in {"add", "del"}:
        return _群设置错误(400, "黑名单操作参数无效，单次最多选择 20 人")
    return await _调用群设置业务(
        数据,
        "操作群黑名单",
        "群黑名单操作失败，请稍后再试",
        member_openids=[成员.strip() for 成员 in 成员列表],
        op=操作,
    )


async def _处理群备注(request: web.Request) -> JSON结果:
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
            if not await 任务调度._控制台线程执行(消息记录.删除群备注, 会话标识, 数据["appid"]):
                return _群设置错误(409, "备注删除失败")
            消息查询.失效当前机器人列表()
            return _群设置响应({"ok": True, "message": "备注已删除", **_群设置请求范围(数据)})
        备注 = 数据.get("remark", "").strip()
        群QQ = 数据.get("group_qq", "").strip()
        if not await 任务调度._控制台线程执行(消息记录.保存群备注, 会话标识, 备注, 群QQ, 数据["appid"]):
            return _群设置错误(409, "备注保存失败")
        消息查询.失效当前机器人列表()
        return _群设置响应({"ok": True, "message": "备注已保存", **_群设置请求范围(数据)})
    except Exception as exc:
        核心.logger.warning("帮助控制台群备注保存失败：错误类型=%s", type(exc).__name__)
        return _群设置错误(409, "备注保存失败")


async def _处理私聊资料刷新(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return 核心._控制台错误(403, "请从当前控制台页面刷新私聊资料")
    数据 = await 核心._读取请求JSON(request)
    标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "user").strip()
    if not 标识 or len(标识) > 128 or 类型 != "user":
        return 核心._控制台错误(400, "私聊参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        仅补缺名 = (数据 or {}).get("only_missing") is True
        结果 = await 消息记录.刷新私聊资料(标识, request["机器人AppID"], 仅补缺名=仅补缺名)
        if not 仅补缺名 or 结果["nickname_found"]:
            消息查询.失效当前机器人列表()
        return JSON结果({"ok": True, **结果}, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        核心.logger.warning("帮助控制台私聊资料刷新失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "私聊资料刷新失败")


async def _处理群信息刷新(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    if not 会话标识:
        return 核心._控制台错误(400, "会话参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        appid = 消息记录._获取群信息appid(会话标识, str((数据 or {}).get("appid") or ""))
        结果 = await 消息记录.刷新群信息(会话标识, appid, 强制=True)
        if 结果 is None:
            if appid and not 消息记录.群资料通道可用(appid):
                return 核心._控制台错误(409, "机器人已停用或尚未连接，请在 AstrBot 启用并连接后再刷新")
            return 核心._控制台错误(409, "群信息刷新失败")
        消息查询.失效当前机器人列表()
        return JSON结果({"ok": True, **结果})
    except Exception as exc:
        核心.logger.warning("帮助控制台群信息刷新失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "群信息刷新失败")


async def _处理群广告开关(request: web.Request) -> JSON结果:
    from 功能文件.管理功能.群聊功能 import 群管功能

    return await _处理本地群开关(request, "广告", 群管功能.读取群广告开关, 群管功能.写入群广告开关)


async def _处理进群欢迎开关(request: web.Request) -> JSON结果:
    from 功能文件.管理功能.群聊功能 import 群管功能

    return await _处理本地群开关(request, "进群欢迎", 群管功能.读取进群欢迎开关, 群管功能.写入进群欢迎开关)


async def _处理本地群开关(
    request: web.Request,
    名称: str,
    读取: Callable,
    写入: Callable,
) -> JSON结果:
    """本地群开关不依赖 QQ 在线群管权限，必须核验当前机器人下的已知群聊。"""
    from 功能文件.管理功能.群聊功能 import 群管功能

    数据, 错误 = await _读取群设置请求(request, 要求已知=True)
    if 错误 is not None:
        return 错误
    if 数据["appid"] != 获取当前机器人AppID():
        return _群设置错误(400, "群聊与机器人不匹配")
    操作 = 数据.get("action", "get")
    if not isinstance(操作, str) or 操作 not in {"get", "set"}:
        return _群设置错误(400, f"{名称}开关操作参数无效")
    try:
        配置 = 核心._当前作用域配置()
        可保存 = 群管功能.群开关可持久化(配置)
        if 操作 == "get":
            开启 = await 任务调度._控制台线程执行(读取, 配置, 数据["chat_id"])
        else:
            开启 = 数据.get("enabled")
            if not isinstance(开启, bool):
                return _群设置错误(400, f"{名称}开关参数无效")
            if not 可保存:
                return _群设置错误(409, f"数据库未配置，{名称}开关无法保存")
            if not await 任务调度._控制台线程执行(写入, 配置, 数据["chat_id"], 开启):
                return _群设置错误(409, f"{名称}开关保存未确认，请核对当前状态")
        return _群设置响应(
            {
                "ok": True,
                "enabled": 开启,
                "editable": 可保存,
                "platform": "qq_official",
                **_群设置请求范围(数据),
            }
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台%s开关失败：错误类型=%s", 名称, type(exc).__name__)
        return _群设置错误(409, f"{名称}开关暂时不可用")
