"""QQ 官方群设置：按 AppID/群隔离，分页读取和一次性批量写入。"""

import asyncio
import copy
import json
import math
import re
import time
from datetime import datetime

import aiohttp
from astrbot.api import logger
from 功能文件.管理功能.基础功能.消息管理 import 消息记录
from 功能文件.管理功能.基础功能.消息管理.消息工具 import 是本地系统消息
from 功能文件.管理功能.基础功能.QQ官方.QQ官方资料通道 import 事件客户端匹配, Route, 群资料路由, 获取QQ认证通道
from 功能文件.管理功能.基础功能.QQ官方.QQ官方频率限制 import QQ官方限流错误
from 功能文件.管理功能.群聊功能 import 群管功能


_标识格式 = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_AppID格式 = re.compile(r"[0-9]{4,32}\Z")
_读取缓存 = globals().get("_读取缓存", {})
_群写入锁 = globals().get("_群写入锁", {})
_读取锁 = globals().get("_读取锁", {})
_缓存代次 = globals().get("_缓存代次", {})
_缓存上限 = 1024
_踢人事件记录 = globals().get("_踢人事件记录", {})
_踢人事件有效期秒 = 600
_踢人事件记录上限 = 4096


def _错误(reason, message, status=409, code=None):
    结果 = {"ok": False, "reason": reason, "error": message, "message": message, "http_status": status}
    if type(code) is int:
        结果["code"] = code
    return 结果


def _标识有效(值):
    return isinstance(值, str) and bool(_标识格式.fullmatch(值))


def _批量有效(值):
    return isinstance(值, list) and 1 <= len(值) <= 20 and all(_标识有效(x) for x in 值) and len(set(值)) == len(值)


def _游标有效(值):
    return (isinstance(值, str) and len(值) <= 2048
            and not any(ord(x) < 32 or 127 <= ord(x) <= 159 for x in 值))


def _回收读取锁():
    if len(_读取锁) > _缓存上限 * 2:
        for 锁键, 锁 in list(_读取锁.items()):
            # release() 到等待方恢复之间锁暂时未上锁，不能移走仍有等待方的锁。
            if not 锁.locked() and not getattr(锁, "_waiters", None):
                _读取锁.pop(锁键, None)


def _取字段(对象, 字段):
    return 对象.get(字段) if isinstance(对象, dict) else getattr(对象, 字段, None)


def _检查群作用域(chat_id, appid):
    if not _标识有效(chat_id) or not isinstance(appid, str):
        return _错误("invalid_scope", "群标识或机器人参数无效", 400)
    if not _AppID格式.fullmatch(appid):
        return _错误("appid_missing", "请刷新群资料后重试", 400)
    已知会话 = 消息记录._读取作用域会话缓存(chat_id, "group", appid) or {}
    已知 = 已知会话.get("appid")
    if 已知 and str(已知) != appid:
        return _错误("appid_mismatch", "群聊与机器人不匹配", 400)
    return None


def _通道(chat_id, appid, 上下文=None):
    错误 = _检查群作用域(chat_id, appid)
    if 错误:
        return None, 错误
    平台 = 消息记录.获取QQ官方平台(上下文=上下文, appid=appid)
    if 平台 is None or not 消息记录._是QQ官方平台(平台):
        return None, _错误("platform_missing", "QQ 官方机器人尚未就绪")
    http = 消息记录._可用群资料通道表(上下文).get(appid)
    if http is None:
        return None, _错误("http_missing", "QQ 官方机器人尚未就绪")
    # 同一个 AppID 可能有多条平台配置，不能混用两个实例的会话和客户端。
    bot = _取字段(平台, "client")
    token = getattr(http, "_token", None)
    if str(getattr(token, "app_id", "")) != appid or 获取QQ认证通道(bot) is not http:
        return None, _错误("appid_mismatch", "群聊与机器人不匹配", 400)
    if getattr(http, "is_sandbox", False):
        return None, _错误("sandbox", "请使用正式环境的 QQ 官方机器人")
    return (appid, http, bot), None


def _事件通道(event):
    """群指令直接使用收到该事件的官方认证通道，不借用其它平台 Token。"""
    if not 群管功能.是QQ官方机器人(event):
        return None, _错误("platform_missing", "QQ 官方机器人尚未就绪")
    chat_id = 群管功能.获取群号(event)
    if not _标识有效(chat_id):
        return None, _错误("invalid_scope", "群标识无效", 400)
    消息对象 = getattr(event, "message_obj", None)
    原始消息 = _取字段(消息对象, "raw_message")
    for 对象 in (event, 消息对象, 原始消息, _取字段(原始消息, "raw_data")):
        for 字段 in ("group_openid", "group_id"):
            标识 = _取字段(对象, 字段)
            if isinstance(标识, str) and 标识 and 标识 != chat_id:
                return None, _错误("invalid_scope", "群聊目标不匹配", 400)
    bot = getattr(event, "bot", None)
    if not 事件客户端匹配(event, bot):
        return None, _错误("scope_mismatch", "群聊与机器人身份不匹配", 409)
    http = 获取QQ认证通道(bot)
    if http is None:
        return None, _错误("http_missing", "QQ 官方机器人尚未就绪")
    appid = str(getattr(getattr(http, "_token", None), "app_id", ""))
    if not _AppID格式.fullmatch(appid):
        return None, _错误("appid_missing", "机器人认证状态不完整", 400)
    if getattr(http, "is_sandbox", False):
        return None, _错误("sandbox", "请使用正式环境的 QQ 官方机器人")
    return (chat_id, appid, http), None


def _受控失败(chat_id, appid, stage, status=None, code=None, error_type="response"):
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方错误说明, 获取QQ官方HTTP说明
    if code == 11253 or (stage == "remove" and code == 40103011):
        原因, 状态 = "api_permission", 403
    elif stage == "remove" and code == 40103012:
        原因, 状态 = "group_permission", 403
    elif code == 11243 or status == 401:
        原因, 状态 = "auth_expired", 502
    elif status == 429:
        原因, 状态 = "rate_limited", 429
    else:
        原因, 状态 = "upstream_error", 502
    阶段 = {"announces": "group_announces", "members": "group_members", "member": "group_member", "remove": "group_remove",
            "blacklist": "group_blacklist_get", "blacklist_op": "group_blacklist_set"}.get(stage, stage if stage.startswith("group_approval_") else "")
    文案 = 获取QQ官方错误说明(code, 阶段) if code is not None else 获取QQ官方HTTP说明(status)
    结果 = _错误(原因, 文案, 状态, code)
    logger.warning("QQ官方群设置请求失败：stage=%s, group_id=%s, appid=%s, http_status=%s, code=%s, error_type=%s, reason=%s", stage, chat_id, appid, status or "none", code if code is not None else "none", error_type, 原因)
    return 结果


def _整数错误码(响应):
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方错误码
    for 字段 in ("err_code", "code"):
        值 = 响应.get(字段)
        if 值 in (None, ""):
            continue
        码 = 获取QQ官方错误码(值)
        if 码 is None:
            raise ValueError("invalid_business_code")
        if 码 != "0":
            return int(码)
    return None


async def _读取移除响应(响应):
    原文 = bytearray()
    async for 片段 in 响应.content.iter_chunked(4096):
        if len(原文) + len(片段) > 16 * 1024:
            return None
        原文.extend(片段)
    return json.loads(原文)


# 保留未开放接口的协议定义和控制台路由，禁止发起请求。
_成员和黑名单接口开放 = False


def _尚未开放():
    return _错误("not_available", "QQ 暂未开放此接口", 501)


async def _请求(chat_id, appid, http, stage, method, path, *, params=None, body=None, 校验授权=None):
    if not _成员和黑名单接口开放 and stage in {"members", "member", "blacklist", "blacklist_op"}:
        return _尚未开放()
    # 核心、网页、身份核验及群管在实际发送处共用官方额度。
    请求已提交 = False
    审批操作 = stage.startswith("group_approval_")
    try:
        if stage == "announces" and method == "GET":
            if path != f"/v2/groups/{chat_id}/announces":
                return _错误("invalid_scope", "群公告目标不匹配", 400)
            路由 = 群资料路由(chat_id, "announces")
            分页 = (appid, params["cursor"], params["limit"])

            async def 读取公告():
                return await 消息记录._读取群资料官方响应(http, 路由, 公告分页=分页)

            # 分页锁已按 AppID、群、游标、条数合并，不能再按不含游标的 URL 合并。
            数据 = await 消息记录._请求群资料GET(http, 路由, 请求实现=读取公告, 校验通道=校验授权)
            return {"ok": True, "data": 数据}
        if stage == "member" and method == "GET":
            成员标识 = path.rsplit("/", 1)[-1]
            if path != "/v2/groups/%s/members/%s" % (chat_id, 成员标识) or not _标识有效(成员标识):
                return _错误("invalid_member", "成员参数无效", 400)
            # 网页查询与写操作前身份核验共用同 AppID/端点30 QPM。
            数据 = await 消息记录._请求群资料GET(http, Route("GET", "/v2/groups/{group_openid}/members/{member_openid}", group_openid=chat_id, member_openid=成员标识))
            return {"ok": True, "data": 数据}
        # 复用 SDK 的刷新认证与会话，但避开 request() 对 ConnectionReset 的 POST 重放。
        await http.check_session()
        请求头 = dict(getattr(http, "_headers", {}) or {})
        if (str(getattr(getattr(http, "_token", None), "app_id", "")) != appid
                or not str(请求头.get("Authorization", "")).startswith("QQBot ")):
            return _错误("auth_mismatch", "机器人认证状态不匹配", 409)
        if 审批操作:
            会话 = getattr(http, "_session", None)
            访问令牌 = getattr(getattr(http, "_token", None), "access_token", None)
            if (str(请求头.get("X-Union-Appid") or "") != appid
                    or not isinstance(访问令牌, str) or not 访问令牌.strip()
                    or 请求头.get("Authorization") != "QQBot " + 访问令牌
                    or getattr(http, "is_sandbox", False) or 会话 is None or getattr(会话, "closed", True)):
                return _错误("auth_mismatch", "机器人认证状态不匹配", 409)
        参数 = {"headers": 请求头, "timeout": aiohttp.ClientTimeout(total=20), "allow_redirects": False}
        if params:
            参数["params"] = params
        if body is not None:
            参数["json"] = body
        if 审批操作 and (校验授权 is None or not 校验授权()):
            return _错误("scope_mismatch", "群聊或机器人身份已变更，请重新打开设置", 403)
        请求已提交 = True
        async with http._session.request(method, "https://api.bot.qq.com" + path, **参数) as 响应:
            状态 = 响应.status
            if 审批操作 and 状态 == 429:
                return _受控失败(chat_id, appid, stage, 状态)
            数据 = await 响应.json(content_type=None)
        if 审批操作 and method == "GET" and not 校验授权():
            return _错误("stale_read", "机器人连接已变更，请刷新重试", 409)
        if not isinstance(数据, dict):
            结果 = _受控失败(chat_id, appid, stage, 状态, error_type="invalid_response")
            if 审批操作 and method != "GET" and 200 <= 状态 < 300:
                return _审批未确认()
            return 结果
        业务码 = _整数错误码(数据)
        if not 200 <= 状态 < 300 or 业务码 is not None:
            # 成员操作失败可能指向目标成员或权限。保留 QQ 的明确拒绝，不在这里推断机器人退群。
            return _受控失败(chat_id, appid, stage, 状态, 业务码)
        return {"ok": True, "data": 数据}
    except asyncio.CancelledError:
        raise
    except QQ官方限流错误:
        return _错误("rate_limited", "操作过于频繁，请稍后重试", 429)
    except 消息记录._群资料通道已变更:
        return _错误("stale_read", "机器人连接已变更，请刷新重试", 409)
    except 消息记录._群资料认证冷却中:
        return _错误("auth_cooldown", "机器人认证暂时不可用，请稍后再试", 502)
    except 群管功能.QQ官方群操作错误 as exc:
        return _错误(exc.reason, exc.message, 403)
    except Exception as exc:
        from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 提取QQ官方错误字段
        字段 = 提取QQ官方错误字段(exc)
        业务码 = (字段["err_code"], 字段["code"])
        码 = next((值 for 值 in 业务码 if 值 and 值 != "0"), None)
        if stage == "announces" and "11253" in 业务码:
            from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 选择QQ官方说明码

            # 群资源不存在等明确的业务码优先，未识别的子码仍可用 11253 提示核对白名单。
            说明码 = 选择QQ官方说明码(字段, "group_announces")
            码 = "11253" if 说明码 in ("11253", "40012010") else 说明码 or 码
        状态 = int(字段["http_status"]) if 字段["http_status"] else None
        结果 = _受控失败(chat_id, appid, stage, 状态, int(码) if 码 is not None else None, error_type=type(exc).__name__)
        if stage == "member" and method == "GET":
            诊断 = _群身份查询诊断(exc)
            结果["diagnostics"] = 诊断
            结果["message"] = 结果["error"] = 群成员资料失败提示(诊断)
        if 审批操作 and method != "GET" and 请求已提交:
            return _审批未确认()
        return 结果


def _日期(值):
    if not isinstance(值, str) or len(值) > 64:
        return ""
    try:
        datetime.fromisoformat(值.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return 值


def _公告页(列表, cursor, limit):
    """只投影公告展示字段。首页的入群须知可能不占普通公告名额。"""
    结果 = []
    for 序号, 项 in enumerate(列表):
        if not isinstance(项, dict) or 项.get("type") not in ("announcement", "instruction"):
            return None
        须知 = 项["type"] == "instruction"
        if (须知 and (cursor or 序号)) or not isinstance(项.get("content"), str):
            return None
        图片 = 项.get("images", [])
        if not isinstance(图片, list):
            return None
        安全图片 = [地址 for 地址 in 图片 if isinstance(地址, str) and len(地址) <= 4096
                and re.fullmatch(r"https://gdynamic[.]qpic[.]cn/[^\s\\#\x00-\x1f\x7f]+", 地址)]
        已读 = 项.get("read_count")
        结果.append({
            "type": 项["type"], "content": 项["content"], "images": 安全图片,
            "publish_time": _日期(项.get("publish_time")),
            "pinned": not 须知 and 项.get("pinned") is True,
            "publisher_name": 项["publisher_name"] if isinstance(项.get("publisher_name"), str) else "",
            "publisher_openid": 项["publisher_openid"] if _标识有效(项.get("publisher_openid")) else "",
            "read_count": 已读 if type(已读) is int and 已读 >= 0 else None,
        })
    if len(结果) > limit and 结果[0]["type"] != "instruction":
        return None
    return 结果


def _成员(数据, chat_id, appid, 黑名单=False):
    if not isinstance(数据, dict) or not _标识有效(数据.get("member_openid")):
        return None
    if 数据.get("username") is not None and not isinstance(数据.get("username"), str):
        return None
    if not 黑名单 and (not isinstance(数据.get("member_role"), str)
                     or 数据["member_role"] not in {"member", "owner", "admin"}
                     or type(数据.get("bot")) is not bool):
        return None
    标识 = 数据["member_openid"]
    昵称 = 消息记录._有效用户昵称(数据.get("username"), 标识)[:128]
    空白 = not 昵称 and 消息记录._明确空白昵称(数据.get("username"))
    # 列表 API 没有头像字段；只复用同 AppID 群资料及官方作用域头像地址。
    资料 = (消息记录.成员资料缓存.get(chat_id) or {}).get(标识) or {}
    头像 = 资料.get("avatar") if isinstance(资料, dict) and 资料.get("appid") == appid else ""
    if not isinstance(头像, str) or not re.match(r"https?://", 头像) or len(头像) > 2048:
        头像 = "https://q.qlogo.cn/qqapp/%s/%s/0" % (appid, 标识)
    结果 = {"member_openid": 标识, "username": 昵称, "nickname": 昵称,
            "nickname_blank": bool(空白), "bot": 数据.get("bot") is True,
            "union_openid": 数据.get("union_openid") if _标识有效(数据.get("union_openid")) else "", "avatar": 头像}
    if 黑名单:
        结果["banned_at"] = _日期(数据.get("banned_at"))
    else:
        结果.update(member_role=数据["member_role"], joined_at=_日期(数据.get("joined_at")))
    return 结果


def _清缓存(appid, chat_id):
    范围 = (appid, chat_id)
    _缓存代次[范围] = _缓存代次.get(范围, 0) + 1
    for key in list(_读取缓存):
        if key[:2] == (appid, chat_id):
            _读取缓存.pop(key, None)


async def _分页读取(chat_id, appid, stage, path, 字段, cursor, limit, force, 上下文):
    if not _游标有效(cursor) or type(force) is not bool:
        return _错误("invalid_page", "分页参数无效", 400)
    通道, 错误 = _通道(chat_id, appid, 上下文)
    if 错误:
        return 错误
    appid, http, _ = 通道
    key = (appid, chat_id, stage, cursor, limit)

    def 通道仍有效():
        return stage != "announces" or 消息记录._可用群资料通道表(上下文).get(appid) is http

    # 等锁时若同页已刷新，复用新结果，避免多个控制台依次重复请求。
    原缓存 = _读取缓存.get(key)
    async with _读取锁.setdefault(key, asyncio.Lock()):
        if not 通道仍有效():
            return _错误("stale_read", "机器人连接已变更，请刷新重试", 409)
        缓存 = _读取缓存.get(key)
        if 缓存 and (not force or 缓存 is not 原缓存) and time.monotonic() - 缓存[0] < (30 if 缓存[1].get("ok") else 15):
            return {**copy.deepcopy(缓存[1]), "cached": True}
        参数 = {"cursor": cursor} if cursor or stage == "announces" else {}
        if limit:
            参数["limit"] = limit
        代次 = _缓存代次.get((appid, chat_id), 0)
        结果 = await _请求(chat_id, appid, http, stage, "GET", path, params=参数, 校验授权=通道仍有效)
        if _缓存代次.get((appid, chat_id), 0) != 代次 or not 通道仍有效():
            return _错误("stale_read", "群资料已更新，请刷新重试", 409)
        if 结果["ok"]:
            数据 = 结果["data"]
            列表 = 数据.get(字段)
            下页 = 数据.get("next_cursor")
            上限 = 30 if stage == "members" else limit + (1 if stage == "announces" and not cursor else 0)
            if (not isinstance(列表, list) or len(列表) > 上限
                    or not _游标有效(下页) or (下页 and 下页 == cursor)):
                结果 = _错误("invalid_response", "群管理分页响应不完整", 502)
            elif stage == "announces":
                公告 = _公告页(列表, cursor, limit)
                if 公告 is None or ("group_openid" in 数据 and 数据["group_openid"] != chat_id):
                    结果 = _错误("invalid_response", "群公告响应不完整", 502)
                else:
                    结果 = {"ok": True, "announces": 公告, "next_cursor": 下页, "has_more": bool(下页), "cached": False}
            else:
                成员 = [_成员(x, chat_id, appid, stage == "blacklist") for x in 列表]
                if (any(x is None for x in 成员)
                        or len({x["member_openid"] for x in 成员 if x is not None}) != len(成员)):
                    结果 = _错误("invalid_response", "群管理成员响应不完整", 502)
                else:
                    结果 = {"ok": True, 字段: 成员, "next_cursor": 下页, "has_more": bool(下页), "cached": False}
        while len(_读取缓存) >= _缓存上限:
            _读取缓存.pop(next(iter(_读取缓存)))
        _读取缓存[key] = (time.monotonic(), copy.deepcopy(结果))
        _回收读取锁()
        return 结果


async def 获取群设置(chat_id, appid="", 上下文=None):
    错误 = _检查群作用域(chat_id, appid)
    if 错误:
        return 错误
    if appid not in 消息记录.获取已配置机器人AppID列表(上下文):
        return _错误("platform_missing", "QQ 官方机器人尚未就绪")
    # 基础资料只从本地读取，机器人断线时仍能查看已有群设置。
    http = 消息记录._可用群资料通道表(上下文).get(appid)
    在线 = http is not None and not getattr(http, "is_sandbox", False)

    def 读取本地():
        配置 = 消息记录.当前插件配置
        可保存 = 群管功能.群开关可持久化(配置)
        群信息 = 消息记录.获取缓存的群信息(chat_id, appid)
        if 群信息.get("appid") not in (None, "", appid):
            return _错误("appid_mismatch", "群聊与机器人不匹配", 400)
        群简介 = 群信息.get("group_finger_memo")
        群分类 = 群信息.get("group_class_text")
        群标签 = 群信息.get("group_tags")
        return {"ok": True, "can_manage": 在线, "available": 在线, "editable": 在线,
                "remark": 消息记录.获取群备注(chat_id, appid), "group_qq": 消息记录.获取群QQ号(chat_id, appid),
                "group_name": 消息记录._有效用户昵称(群信息.get("group_name") or 群信息.get("name")),
                "group_avatar": 消息记录._群资料头像(群信息),
                "group_finger_memo": 群简介 if isinstance(群简介, str) else "",
                "group_class_text": 群分类 if isinstance(群分类, str) else "",
                "group_tags": [标签 for 标签 in 群标签 if isinstance(标签, str)] if isinstance(群标签, list) else [],
                **{键: 群信息.get(键) for 键 in (
                    "owner_openid", "owner_union_openid", "bot_role", "bot_is_admin", "admin_permissions",
                    "allow_proactive_msg", "recv_msg_setting", "membership_status", "membership_revision", "updated_at",
                )},
                "member_num": 群信息.get("member_num", 0), "is_admin": 消息记录.群机器人是否管理员(chat_id, appid),
                "ad_enabled": 群管功能.读取群广告开关(配置, chat_id), "ad_editable": 可保存,
                "remark_editable": 可保存, "local_settings_editable": 可保存, "message": ""}
    return await asyncio.get_running_loop().run_in_executor(None, 读取本地)


async def 获取群公告列表(chat_id, appid="", cursor="", limit=10, force=False, 上下文=None):
    if type(limit) is not int or not 1 <= limit <= 50:
        return _错误("invalid_limit", "群公告分页参数无效", 400)
    return await _分页读取(chat_id, appid, "announces", "/v2/groups/%s/announces" % chat_id,
                        "announces", cursor, limit, force, 上下文)


_审批路径 = "/v2/groups/join_approval_strategy"


def _审批未确认():
    return _错误("approval_unconfirmed", "审批操作结果未确认，请刷新策略后核对", 502)


async def _读取群审批策略(chat_id, appid, http, 校验授权):
    # 官方返回整个机器人的策略。只投影本群匹配的展示字段，未知群号不作关联。
    策略列表, 已见标识, 已见游标 = [], set(), set()
    游标 = ""
    while True:
        已见游标.add(游标)
        结果 = await _请求(chat_id, appid, http, "group_approval_list", "GET", _审批路径,
                       params={"limit": 50, **({"cursor": 游标} if 游标 else {})}, 校验授权=校验授权)
        if not 结果["ok"]:
            return 结果
        数据 = 结果["data"]
        当页, 游标 = 数据.get("strategies"), 数据.get("next_cursor")
        # 每个机器人至多 20 条策略，限制异常游标造成的持续请求。
        if (not isinstance(当页, list) or len(当页) > 50 or not _游标有效(游标)
                or (游标 and (游标 in 已见游标 or len(已见游标) >= 20))):
            return _错误("invalid_response", "审批策略分页响应不完整", 502)
        for 项 in 当页:
            if not isinstance(项, dict) or not _标识有效(项.get("strategy_id")) or 项["strategy_id"] in 已见标识:
                return _错误("invalid_response", "审批策略标识无效或重复", 502)
            已见标识.add(项["strategy_id"])
            群列表, 群号 = 项.get("group_openids", []), 项.get("group_ids", [])
            if (not isinstance(群列表, list) or not all(_标识有效(x) for x in 群列表)
                    or not isinstance(群号, list)):
                return _错误("invalid_response", "审批策略关联群响应不完整", 502)
            if chat_id not in 群列表:
                continue
            if 项.get("is_enable") not in ("on", "off"):
                return _错误("invalid_response", "审批策略状态无效", 502)
            人数 = 项.get("whitelist_user_count")
            策略列表.append({
                "strategy_id": 项["strategy_id"], "is_enable": 项["is_enable"],
                "editable": 群列表 == [chat_id] and not 群号,
                "remark": 项["remark"][:255] if isinstance(项.get("remark"), str) else "",
                "whitelist_user_count": 人数 if type(人数) is int and 人数 >= 0 else None,
                **{字段: _日期(项.get(字段)) for 字段 in ("expire_at", "created_at", "updated_at")},
            })
        if not 游标:
            return {"ok": True, "strategies": 策略列表}


async def 获取群审批策略(chat_id, appid="", 上下文=None):
    通道, 错误 = _通道(chat_id, appid, 上下文)
    if 错误:
        return 错误
    http = 通道[1]
    return await _读取群审批策略(
        chat_id, appid, http, lambda: 消息记录._可用群资料通道表(上下文).get(appid) is http,
    )


async def 写入群审批策略(chat_id, appid="", *, 操作, 参数, 校验授权, 上下文=None):
    标识 = 参数.get("strategy_id")
    if 操作 == "create":
        备注 = 参数.get("remark", "")
        if not isinstance(备注, str) or len(备注) > 255:
            return _错误("invalid_approval", "审批策略备注不能超过 255 个字", 400)
        方法, 路径 = "POST", _审批路径
        请求体 = {"group_openids": [chat_id], "is_enable": "off"}
        if 备注.strip():
            请求体["remark"] = 备注.strip()
    elif 操作 == "update" and _标识有效(标识) and 参数.get("is_enable") in ("on", "off"):
        方法, 路径 = "PATCH", f"{_审批路径}/{标识}"
        请求体 = {"is_enable": 参数["is_enable"]}
    elif 操作 == "whitelist" and _标识有效(标识) and 参数.get("op") in ("add", "del"):
        号码 = 参数.get("whitelist_users")
        if (not isinstance(号码, list) or not 1 <= len(号码) <= 10000
                or not all(isinstance(x, str) and re.fullmatch(r"[1-9][0-9]{0,19}", x) for x in 号码)
                or len(set(号码)) != len(号码)):
            return _错误("invalid_whitelist", "请提交 1 至 10000 个不重复的 QQ 号码", 400)
        方法, 路径 = "POST", f"{_审批路径}/{标识}/whitelist_users"
        请求体 = {"op": 参数["op"], "whitelist_users": list(号码)}
    else:
        return _错误("invalid_approval", "审批策略参数无效", 400)
    通道, 错误 = _通道(chat_id, appid, 上下文)
    if 错误:
        return 错误
    http = 通道[1]

    def 授权仍有效():
        当前, _ = _通道(chat_id, appid, 上下文)
        return 当前 is not None and 当前[1] is http and 校验授权()

    async with _群写入锁.setdefault((appid, chat_id), asyncio.Lock()):
        if not 授权仍有效():
            return _错误("scope_mismatch", "群聊或机器人身份已变更，请重新打开设置", 403)
        if 操作 != "create":
            # 写入接口只接收策略 ID，不接受群范围，须重新从官方列表确认归属。
            读取 = await _读取群审批策略(chat_id, appid, http, 授权仍有效)
            if not 读取["ok"]:
                return 读取
            if not any(x["strategy_id"] == 标识 and x["editable"] for x in 读取["strategies"]):
                return _错误("approval_readonly", "策略已变更或不属于本群独占策略，请刷新后核对", 409)

        结果 = await _请求(chat_id, appid, http, "group_approval_" + 操作, 方法, 路径,
                       body=请求体, 校验授权=授权仍有效)
        if not 结果["ok"]:
            return 结果
        数据 = 结果["data"]
        if 操作 == "whitelist":
            人数 = 数据.get("whitelist_user_count")
            if 数据.get("strategy_id") != 标识 or type(人数) is not int or 人数 < 0:
                return _审批未确认()
            return {"ok": True, "strategy_id": 标识, "whitelist_user_count": 人数,
                    "updated_at": _日期(数据.get("updated_at"))}
        if 操作 == "create":
            标识 = 数据.get("strategy_id")
        if (not _标识有效(标识) or 数据.get("strategy_id", 标识) != 标识
                or 数据.get("is_enable") != 请求体["is_enable"]):
            return _审批未确认()
        return {"ok": True, "strategy_id": 标识, "is_enable": 数据["is_enable"],
                "expire_at": _日期(数据.get("expire_at"))}


async def 获取群成员列表(chat_id, appid="", cursor="", force=False, 上下文=None):
    if not _成员和黑名单接口开放:
        return _尚未开放()
    return await _分页读取(chat_id, appid, "members", "/v2/groups/%s/members" % chat_id, "members", cursor, 0, force, 上下文)


async def 获取群成员信息(chat_id, appid="", member_openid="", force=False, 上下文=None):
    if not _成员和黑名单接口开放:
        return _尚未开放()
    if not _标识有效(member_openid) or type(force) is not bool:
        return _错误("invalid_member", "成员参数无效", 400)
    通道, 错误 = _通道(chat_id, appid, 上下文)
    if 错误:
        return 错误
    appid, http, _ = 通道
    key = (appid, chat_id, "member", member_openid, 0)
    async with _读取锁.setdefault(key, asyncio.Lock()):
        缓存 = _读取缓存.get(key)
        if not force and 缓存 and time.monotonic() - 缓存[0] < (30 if 缓存[1].get("ok") else 15):
            return {**copy.deepcopy(缓存[1]), "cached": True}
        代次 = _缓存代次.get((appid, chat_id), 0)
        结果 = await _请求(chat_id, appid, http, "member", "GET", "/v2/groups/%s/members/%s" % (chat_id, member_openid))
        if _缓存代次.get((appid, chat_id), 0) != 代次:
            return _错误("stale_read", "群资料已更新，请刷新重试", 409)
        if 结果["ok"]:
            成员 = _成员(结果["data"], chat_id, appid)
            结果 = {"ok": True, "member": 成员, "cached": False} if 成员 and 成员["member_openid"] == member_openid else _错误("invalid_response", "群成员详情响应不完整", 502)
        elif 结果.get("diagnostics", {}).get("retry_after"):
            # 身份 GET 已按成员冷却。不能再缓存旧的倒计时或用 15 秒失败缓存延长短暂断线。
            _读取缓存.pop(key, None)
            _回收读取锁()
            return 结果
        while len(_读取缓存) >= _缓存上限:
            _读取缓存.pop(next(iter(_读取缓存)))
        _读取缓存[key] = (time.monotonic(), copy.deepcopy(结果))
        _回收读取锁()
        return 结果


async def 获取群黑名单(chat_id, appid="", cursor="", limit=20, force=False, 上下文=None):
    if not _成员和黑名单接口开放:
        return _尚未开放()
    if type(limit) is not int or not 1 <= limit <= 100:
        return _错误("invalid_limit", "黑名单分页参数无效", 400)
    return await _分页读取(chat_id, appid, "blacklist", "/v2/groups/%s/member_blacklist" % chat_id, "users", cursor, limit, force, 上下文)


def _失败成员(数据, 字段, 目标):
    列表 = 数据.get(字段)
    if not isinstance(列表, list) or any(not _标识有效(x) or x not in 目标 for x in 列表):
        return None
    return list(dict.fromkeys(列表))


async def 批量移除群成员(
    chat_id, appid="", member_openids=None, add_to_member_blacklist=False, 上下文=None, *, anchor_message_id=None,
):
    if not _批量有效(member_openids) or type(add_to_member_blacklist) is not bool:
        return _错误("invalid_batch", "单次请选择 1 至 20 个不同成员", 400)
    if anchor_message_id is not None and (
        len(member_openids) != 1 or add_to_member_blacklist or not isinstance(anchor_message_id, str)
        or not re.fullmatch(r"[!-~]{1,512}", anchor_message_id) or 是本地系统消息(anchor_message_id)
    ):
        return _错误("invalid_anchor", "移除关联的消息无效，请重新选择群消息", 400)
    通道, 错误 = _通道(chat_id, appid, 上下文)
    if 错误:
        return 错误
    appid, http, bot = 通道
    return await _执行批量移除(
        chat_id, appid, http, member_openids, add_to_member_blacklist, anchor_message_id=anchor_message_id,
        固定机器人=bot, 校验通道=lambda: 消息记录._可用群资料通道表(上下文).get(appid) is http,
    )


async def 批量移除事件群成员(event, member_openids=None):
    if not _批量有效(member_openids):
        return _错误("invalid_batch", "单次请选择 1 至 20 个不同成员", 400)
    通道, 错误 = _事件通道(event)
    if 错误:
        return 错误
    chat_id, appid, http = 通道
    消息编号 = 群管功能.获取当前消息编号(event)
    if (not isinstance(消息编号, str) or not 消息编号 or len(消息编号) > 2048
            or any(ord(x) < 32 or 127 <= ord(x) <= 159 for x in 消息编号)):
        return _错误("message_id_missing", "当前消息标识无效", 400)
    现在 = time.monotonic()
    for 键, 时间 in list(_踢人事件记录.items()):
        if 现在 - 时间 >= _踢人事件有效期秒:
            _踢人事件记录.pop(键, None)
    键 = (appid, chat_id, 消息编号)
    if 键 in _踢人事件记录:
        return _错误("duplicate_event", "此条指令已处理", 409)
    if len(_踢人事件记录) >= _踢人事件记录上限:
        return _错误("rate_limited", "操作过于频繁，请稍后重试", 429)
    # 在第一次 await 前领取；成功、超时与取消均保留，避免双事件重放 POST。
    _踢人事件记录[键] = 现在
    bot = getattr(event, "bot", None)

    def 同一事件():
        return (事件客户端匹配(event, bot) and 获取QQ认证通道(bot) is http
                and 群管功能.获取群号(event) == chat_id and 群管功能.获取当前消息编号(event) == 消息编号)

    return await _执行批量移除(chat_id, appid, http, member_openids, False, 固定机器人=bot, 校验通道=同一事件)


def _批量移除昵称快照(chat_id, appid, member_openids):
    目标 = set(member_openids)
    名单 = {}
    for key, (_, 结果) in reversed(list(_读取缓存.items())):
        if key[:2] != (appid, chat_id) or not 结果.get("ok"):
            continue
        if key[2] == "member":
            项目 = [结果.get("member")]
        elif key[2] == "members":
            项目 = 结果.get("members", [])
        else:
            continue
        for 成员 in 项目:
            if isinstance(成员, dict) and 成员.get("member_openid") in 目标 and 成员.get("username"):
                名单.setdefault(成员["member_openid"], 成员["username"])
    缺失 = 目标 - 名单.keys()
    if 缺失:
        名单.update(消息记录._批量读取群缓存昵称(chat_id, 缺失, appid, 扫描消息=False))
    return 名单


def _群身份查询诊断(异常):
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 提取QQ官方错误字段

    字段 = 提取QQ官方错误字段(异常)
    原因 = 消息记录._群身份失败原因(异常)
    if 字段["http_status"] == "429":
        原因 = "rate_limited"
    elif isinstance(异常, 消息记录._群资料认证冷却中):
        原因 = "auth_cooldown"
    elif isinstance(异常, 消息记录._群资料查询冷却中):
        原因 = "query_cooldown"
    到期 = getattr(异常, "冷却至", 0) or getattr(异常, "_mantou_group_retry_at", 0)
    剩余 = max(0, math.ceil(到期 - time.monotonic()))
    诊断 = {"reason": 原因, "retry_after": 剩余, **字段}
    if isinstance(异常, 消息记录._群资料查询冷却中) and getattr(异常, "上次字段", None):
        诊断["last_failure"] = {"reason": 异常.上次原因, **异常.上次字段}
    return 诊断


def 群成员资料失败提示(诊断, *, 查询机器人=False):
    """区分成员资料查询与撤回前的机器人状态查询，仅用于提示。"""
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方异常说明

    上次 = 诊断.get("last_failure") if 诊断.get("reason") == "query_cooldown" else None
    详情 = 上次 if isinstance(上次, dict) and 上次 else 诊断
    说明 = {
        "timeout": "查询超时", "network": "网络连接中断",
        "query_cooldown": "上次查询失败，正在冷却", "auth_cooldown": "机器人认证暂不可用",
        "rate_limited": "查询触发频率限制",
        "invalid_json": "返回数据不完整", "invalid_response": "返回的身份资料不完整",
        "response_too_large": "返回数据超出上限",
    }.get(详情.get("reason"))
    if not 说明:
        说明 = 获取QQ官方异常说明(详情, "group_bot_state" if 查询机器人 else "group_member")
    if 详情 is not 诊断:
        说明 = "上次查询失败，" + 说明
    剩余 = 诊断.get("retry_after")
    if type(剩余) is int and 0 < 剩余 <= 86400:
        小时, 余数 = divmod(剩余, 3600)
        分钟, 秒 = divmod(余数, 60)
        时长 = " ".join(f"{值} {单位}" for 值, 单位 in ((小时, "小时"), (分钟, "分"), (秒, "秒")) if 值)
        说明 += f"，{时长}后可重试"
    return ("机器人群内状态查询失败。" if 查询机器人 else "群成员资料读取失败。") + 说明


def _本地移除保护(chat_id, appid, 目标, 锚点):
    """仅拦截本群已知的受保护目标或消息身份冲突。缺少成员资料不触发补查。"""
    群状态 = 消息记录._读取群机器人状态(chat_id, appid)
    if (群状态.get("appid") == appid and 群状态.get("group_openid") == chat_id
            and (群状态.get("member_openid") in 目标 or 群状态.get("owner_openid") in 目标)):
        return "target_protected"

    def 保护(资料):
        return (资料.get("is_self") is True or 资料.get("is_bot") is True or 资料.get("bot") is True
                or 消息记录._规范QQ群成员角色(资料.get("member_role")) in {"admin", "owner"}
                or 消息记录._规范QQ群成员角色(资料.get("role")) in {"admin", "owner"})

    资料表 = 消息记录.成员资料缓存.get(chat_id) or {}
    for 成员 in 目标:
        资料 = 资料表.get(成员)
        if isinstance(资料, dict) and 资料.get("appid") == appid and 保护(资料):
            return "target_protected"
    现在 = time.monotonic()
    for 键, (时间, 页) in _读取缓存.items():
        if 键[:2] != (appid, chat_id) or 现在 - 时间 >= 30 or not 页.get("ok"):
            continue
        if 键[2] not in {"member", "members"}:
            continue
        列表 = [页.get("member")] if 键[2] == "member" else 页.get("members", [])
        if any(isinstance(项, dict) and 项.get("member_openid") in 目标 and 保护(项) for 项 in 列表):
            return "target_protected"
    if 锚点 is not None:
        会话 = 消息记录._读取作用域会话缓存(chat_id, "group", appid) or {}
        for 记录 in 会话.get("messages") or ():
            if not isinstance(记录, dict) or 记录.get("message_id") != 锚点:
                continue
            if (记录.get("appid") != appid or 记录.get("chat_type") != "group"
                    or (记录.get("_session") or chat_id) != chat_id or (记录.get("chat_id") or chat_id) != chat_id
                    or 记录.get("source") != "qq_official" or 记录.get("user_id") not in 目标):
                return "invalid_anchor"
            if 保护(记录):
                return "target_protected"
    return ""


def _移除未确认(状态=None):
    结果 = _错误("remove_unconfirmed", "成员移除结果未确认，请先核对群成员，勿重复提交", 502)
    结果.update(stage="remove", remove_request="responded" if 状态 is not None else "unknown", qq_http_status=状态)
    return 结果


async def _提交移除(chat_id, appid, http, 请求体):
    """只使用已校验的 SDK 会话发送一次官方 POST，绝不通过 SDK 自动重放写入。"""
    地址 = f"https://api.bot.qq.com/v2/groups/{chat_id}/batch_remove_members"
    状态 = None
    try:
        async with http._session.request(
            "POST", 地址, headers=dict(http._headers), json=请求体,
            timeout=aiohttp.ClientTimeout(total=20), allow_redirects=False,
        ) as 响应:
            状态 = 响应.status
            数据 = await _读取移除响应(响应)
        业务码 = _整数错误码(数据) if isinstance(数据, dict) else None
    except asyncio.CancelledError:
        raise
    except QQ官方限流错误:
        # 仅在官方发送中间件实际发出请求前抛出。
        return _错误("rate_limited", "操作过于频繁，请稍后重试", 429)
    except Exception as 异常:
        logger.warning("群移除响应未确认：stage=remove, http_status=%s, error_type=%s",
                       状态 or "unknown", type(异常).__name__)
        return _移除未确认(状态)
    if not 200 <= 状态 < 300 or 业务码 is not None:
        结果 = _受控失败(chat_id, appid, "remove", 状态, 业务码)
        结果.update(stage="remove", remove_request="responded", qq_http_status=状态)
        return 结果
    if not isinstance(数据, dict) or 数据.get("remove_members_result") != "success":
        return _移除未确认(状态)
    return {"ok": True, "data": 数据}


async def _执行批量移除(
    chat_id, appid, http, member_openids, add_to_member_blacklist, *, 固定机器人, 校验通道, anchor_message_id=None,
):
    固定数据库键 = 消息记录._群成员状态上下文()[1]
    固定令牌 = getattr(http, "_token", None)
    member_openids = list(member_openids)
    if add_to_member_blacklist and not _成员和黑名单接口开放:
        return _尚未开放()
    请求体 = {"member_openids": member_openids}
    if add_to_member_blacklist:
        请求体["add_to_member_blacklist"] = True

    def 范围有效():
        return (获取QQ认证通道(固定机器人) is http and 固定令牌 is not None and getattr(http, "_token", None) is 固定令牌
                and str(getattr(固定令牌, "app_id", "")) == appid and not getattr(http, "is_sandbox", False)
                and 消息记录._群成员状态上下文()[1] == 固定数据库键 and 校验通道())

    async with _群写入锁.setdefault((appid, chat_id), asyncio.Lock()):
        if not 范围有效():
            return _错误("scope_mismatch", "群聊与机器人身份不匹配，请刷新资料后重试", 409)
        try:
            # SDK 仅维护连接和认证。无需 bot_state、成员详情、成员列表或任何查询冷却。
            await http.check_session()
        except asyncio.CancelledError:
            raise
        except Exception:
            return _错误("auth_expired", "机器人认证暂不可用，未提交移除", 502)
        访问令牌 = getattr(固定令牌, "access_token", None)
        请求头 = getattr(http, "_headers", None) or {}
        if (not 范围有效() or not isinstance(访问令牌, str) or not 访问令牌.strip()
                or 请求头.get("Authorization") != "QQBot " + 访问令牌
                or str(请求头.get("X-Union-Appid") or "") != appid
                or getattr(getattr(http, "_session", None), "closed", True)):
            return _错误("scope_mismatch", "群聊与机器人身份不匹配，请刷新资料后重试", 409)
        保护 = _本地移除保护(chat_id, appid, set(member_openids), anchor_message_id)
        if 保护 == "invalid_anchor":
            return _错误(保护, "移除关联的消息与目标成员不一致", 400)
        if 保护:
            return _错误(保护, "不能移除群主、管理员或机器人", 403)
        名单 = _批量移除昵称快照(chat_id, appid, member_openids)
        固定会话 = http._session
        清理代次 = 消息记录.群消息清理代次(chat_id, appid)
        批次 = 消息记录.暂存批量群移除(chat_id, appid, member_openids, 名单)
        已确认 = False
        确认时间 = None
        try:
            结果 = await _提交移除(chat_id, appid, http, 请求体)
            已确认 = 结果["ok"] is True
            if 已确认:
                确认时间 = time.time()
        finally:
            # 超时或热重载取消后也失效旧列表，不重放操作或宣称成功。
            _清缓存(appid, chat_id)
            try:
                await 消息记录.完成批量群移除(chat_id, appid, 批次, 已确认)
            except Exception as 异常:
                logger.debug("群移除通知记录失败：错误类型=%s", type(异常).__name__)
        if not 结果["ok"]:
            return 结果
        数据 = 结果["data"]
        try:
            消息记录.标记群信息待刷新(chat_id, appid)
        except Exception as 异常:
            logger.warning("群移除后标记群资料刷新失败：错误类型=%s", type(异常).__name__)
        失败 = _失败成员(数据, "add_to_member_blacklist_fail_openids", member_openids) if add_to_member_blacklist else []
        黑名单未确认 = 失败 is None
        文案 = "成员已移除"
        if 黑名单未确认:
            文案 += "，加入黑名单结果未确认，请查看黑名单"
        elif 失败:
            文案 += "，部分成员加入黑名单失败"
        try:
            联动结果 = await _移除后撤回消息(
                chat_id, appid, http, member_openids, 确认时间, 固定数据库键,
                固定令牌=固定令牌, 固定会话=固定会话, 清理代次=清理代次, anchor_message_id=anchor_message_id,
                固定机器人=固定机器人, 校验通道=校验通道,
            )
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            # QQ 已确认移除。后续处理失败不能让客户端误以为需要重发移除。
            logger.warning("群移除联动处理失败：阶段=after_remove，错误类型=%s", type(异常).__name__)
            联动结果 = {"recall_incomplete": True, "recalled_message_ids": [], "member_state_persisted": False,
                    "recall_message": "消息撤回未完成，请刷新确认"}
        return {"ok": True, "partial": bool(失败) or 黑名单未确认,
                "member_openids": list(member_openids), "removed_openids": list(member_openids),
                "add_to_member_blacklist_fail_openids": 失败 or [], "blacklist_unconfirmed": 黑名单未确认,
                "message": 文案, **联动结果}


_联动撤回提示 = {
    "bot_not_admin": "机器人不是本群管理员，无法撤回成员消息",
    "recall_disabled": "群主未开启「撤回他人消息」权限",
    "bot_removed": "机器人已不在本群，无法撤回消息",
    "permission_denied": "QQ 拒绝撤回，请核对群管理员身份和「撤回他人消息」权限",
    "auth_expired": "机器人认证已失效，撤回未完成",
    "rate_limited": "QQ 撤回请求受限，撤回未完成",
    "scope_mismatch": "机器人或群会话已变化，已停止撤回",
    "history_changed": "聊天记录已清理，已停止撤回",
    "history_conflict": "消息归属不一致，已停止撤回",
}


def _联动撤回结果文案(汇总, 限制, 超时限数, 查询未完成, 有锚点):
    if not 汇总["selected"] and not 限制 and not 查询未完成:
        return "所点消息仅用于定位，前后没有可撤回的消息" if 有锚点 else "最近 40 条中没有可撤回的消息"
    提示 = [f"已撤回 {汇总['succeeded']} 条"] if 汇总["succeeded"] else []
    if 超时限数:
        提示.append(f"{超时限数} 条超过 QQ 的 2 分钟撤回时限")
    if 限制:
        提示.append(_联动撤回提示[限制])
    elif 汇总["failed"] > 超时限数 or 汇总["skipped"]:
        提示.append(f"{汇总['failed'] - 超时限数 + 汇总['skipped']} 条未能撤回")
    if 查询未完成:
        提示.append("未能定位消息或读取完整记录，撤回未完成")
    return "，".join(提示)


async def _移除后撤回消息(
    chat_id, appid, http, member_openids, 确认时间, 固定数据库键, *,
    固定机器人, 固定令牌, 固定会话, 清理代次, 校验通道, anchor_message_id=None,
):
    """仅在移除已确认后处理本群目标成员；撤回失败不撤销移除结果。"""
    汇总 = {"selected": 0, "succeeded": 0, "failed": 0, "skipped": 0}
    资料 = {}
    已撤回 = []
    待撤回 = {}
    标记完成 = True
    标记待持久化 = False
    标记保存失败 = False
    查询未完成 = False
    超时限数 = 0

    def 作用域仍有效():
        return 消息记录._群成员状态上下文()[1] == 固定数据库键

    def 撤回限制():
        if not 作用域仍有效() or not 校验通道() or http._token is not 固定令牌 or http._session is not 固定会话:
            return "scope_mismatch"
        if 消息记录.群消息清理代次(chat_id, appid) != 清理代次:
            return "history_changed"
        return 消息记录.联动撤回限制(chat_id, appid)

    for 成员 in member_openids:
        if not 作用域仍有效():
            标记完成 = False
            break
        try:
            标记 = await 消息记录.标记群成员已移除(chat_id, 成员, appid, 确认时间=确认时间, 等待持久化=False)
            if 标记.get("scope_current") is False:
                标记完成 = False
                break
            if 标记.get("member_profile"):
                资料[成员] = 标记["member_profile"]
            if 标记.get("persisted") is True:
                pass
            elif 标记.get("pending") is True:
                标记完成 = False
                标记待持久化 = True
            else:
                标记完成 = False
                标记保存失败 = 标记保存失败 or 标记.get("write_failed") is True
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            标记完成 = False
            标记保存失败 = True
            # 移除已由平台确认，写库失败也不能把结果改成未移除。
            if 作用域仍有效():
                资料[成员] = {
                    "appid": appid, "group_id": chat_id, "member_removed": True,
                    "member_removed_at": 确认时间,
                    "member_state_version": int(确认时间 * 1_000_000),
                }
            logger.warning("群移除联动处理失败：阶段=member_state，错误类型=%s", type(异常).__name__)
    # 资料接口可能没有白名单或正在冷却。只拦截明确拒绝，撤回授权由 QQ 对每条 DELETE 校验。
    限制 = 撤回限制()
    for 成员 in member_openids:
        if 限制:
            break
        try:
            编号列表 = await 消息记录.获取群成员最近可撤回消息编号(
                chat_id, 成员, appid=appid, 上限=40, 截至时间=确认时间, 锚点消息ID=anchor_message_id,
            )
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            查询未完成 = True
            logger.warning("群移除联动处理失败：阶段=recent_messages，错误类型=%s", type(异常).__name__)
            continue
        # 目标只来自服务端受限历史查询；额外去重，绝不从浏览器接受撤回编号。
        if not isinstance(编号列表, list) or any(not isinstance(编号, str) for 编号 in 编号列表):
            查询未完成 = True
            continue
        for 编号 in 编号列表[:40]:
            if 待撤回.setdefault(编号, 成员) != 成员:
                限制 = "history_conflict"
                break
        限制 = 限制 or 撤回限制()
    汇总["selected"] = len(待撤回)
    范围 = 群管功能.已核验群消息撤回范围(
        appid, chat_id, http, 固定令牌, 固定数据库键, 固定会话, 清理代次, frozenset(待撤回), time.monotonic(),
        校验通道=校验通道,
    )

    被拒成员 = set()
    标记任务 = []

    async def 撤回一个(编号):
        nonlocal 超时限数, 限制
        if 待撤回[编号] in 被拒成员:
            return
        try:
            成功 = await 群管功能.使用QQ官方消息撤回(固定机器人, 编号, chat_id, 权限上下文=范围)
        except asyncio.CancelledError:
            raise
        except 群管功能.QQ官方群操作错误 as 异常:
            限制 = 异常.reason if 异常.reason in _联动撤回提示 else "scope_mismatch"
            return
        except Exception as 异常:
            汇总["failed"] += 1
            错误码 = 群管功能.获取QQ官方撤回错误码(异常)
            状态 = getattr(异常, "http_status", "none")
            if 错误码 == "40064004":
                超时限数 += 1
                return
            if 错误码 == "40062003":
                # QQ 也会因目标成员身份拒绝该请求，不能据此判断其他成员的消息。
                被拒成员.add(待撤回[编号])
            elif 错误码 == "11253" or 状态 == 403:
                限制 = "permission_denied"
            elif 状态 == 429:
                限制 = "rate_limited"
            elif 状态 == 401 or 错误码 == "11243":
                限制 = "auth_expired"
            logger.warning(
                "群移除联动处理失败：阶段=recall，HTTP状态=%s，业务码=%s，错误类型=%s",
                状态 if type(状态) is int else "unknown", 错误码, type(异常).__name__,
            )
            return
        if 成功 is not True:
            汇总["failed"] += 1
            return
        汇总["succeeded"] += 1
        已撤回.append(编号)
        # 已确认的标记可能等待共享写锁，后续 DELETE 不能被本地排队耗尽撤回时限。
        标记任务.append(asyncio.create_task(保存撤回标记(编号), name="移除成员撤回标记"))

    async def 保存撤回标记(编号):
        nonlocal 标记完成
        if not 作用域仍有效() or 消息记录.群消息清理代次(chat_id, appid) != 清理代次:
            标记完成 = False
            return
        try:
            await 消息记录.异步标记群消息撤回(chat_id, 编号, appid)
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            标记完成 = False
            # DELETE 已确认；只记录本地保存失败，不再次提交撤回。
            logger.warning("群移除联动处理失败：阶段=recall_state，错误类型=%s", type(异常).__name__)

    # 第一条就是实际撤回。遇到明确拒绝不再对同一目标追加请求，其余消息共用原有 QPS 调度。
    编号迭代 = iter(待撤回)

    async def 消费():
        for 编号 in 编号迭代:
            if 限制:
                return
            await 撤回一个(编号)

    任务 = []
    try:
        if 待撤回 and not 限制:
            await 撤回一个(next(编号迭代))
        if not 限制 and len(待撤回) > 1:
            任务 = [asyncio.create_task(消费(), name="移除成员批量撤回") for _ in range(min(4, len(待撤回) - 1))]
            await asyncio.gather(*任务)
        if 标记任务:
            await asyncio.gather(*标记任务)
    finally:
        for 单项 in 任务 + 标记任务:
            if not 单项.done():
                单项.cancel()
        await asyncio.gather(*任务, *标记任务, return_exceptions=True)
    限制 = 限制 or ("permission_denied" if 被拒成员 else "")
    汇总["skipped"] = 汇总["selected"] - 汇总["succeeded"] - 汇总["failed"]
    未完成 = bool(限制 or 查询未完成 or 汇总["failed"] or 汇总["skipped"])
    if 未完成 or not 待撤回:
        logger.info(
            "群移除联动撤回：窗口=%s，选中=%s，成功=%s，失败=%s，跳过=%s，超时限(40064004)=%s，原因=%s",
            "around_message" if anchor_message_id else "recent", 汇总["selected"], 汇总["succeeded"],
            汇总["failed"], 汇总["skipped"], 超时限数, 限制 or ("history_unavailable" if 查询未完成 else "none"),
        )
    return {
        "member_profiles": 资料 if 作用域仍有效() else {}, "member_state_persisted": 标记完成,
        "member_state_pending": 标记待持久化, "member_state_write_failed": 标记保存失败,
        "member_scope_current": 作用域仍有效(),
        "recall_summary": 汇总, "recalled_message_ids": 已撤回, "recall_expired": 超时限数,
        "recall_incomplete": 未完成, "recall_reason": 限制,
        "recall_message": _联动撤回结果文案(汇总, 限制, 超时限数, 查询未完成, bool(anchor_message_id)),
    }


async def 操作群黑名单(chat_id, appid="", op="", member_openids=None, 上下文=None):
    if not _成员和黑名单接口开放:
        return _尚未开放()
    if not isinstance(op, str) or op not in {"add", "del"} or not _批量有效(member_openids):
        return _错误("invalid_operation", "黑名单操作参数无效，单次最多 20 人", 400)
    通道, 错误 = _通道(chat_id, appid, 上下文)
    if 错误:
        return 错误
    appid, http, _ = 通道
    async with _群写入锁.setdefault((appid, chat_id), asyncio.Lock()):
        try:
            结果 = await _请求(chat_id, appid, http, "blacklist_op", "POST", "/v2/groups/%s/member_blacklist" % chat_id,
                           body={"op": op, "member_openids": list(member_openids)})
        finally:
            _清缓存(appid, chat_id)
        if not 结果["ok"]:
            return 结果
        失败 = _失败成员(结果["data"], "fail_openids", member_openids)
        if 失败 is None:
            return _错误("operation_unconfirmed", "黑名单操作结果未确认，请刷新黑名单", 502)
        成功 = [x for x in member_openids if x not in 失败]
        return {"ok": bool(成功), "partial": bool(失败) and bool(成功), "op": op, "member_openids": list(member_openids),
                "success_openids": 成功, "fail_openids": 失败, "http_status": 409 if not 成功 else 200,
                "message": "黑名单已更新，部分成员操作失败" if 成功 and 失败 else "黑名单已更新" if 成功 else "黑名单操作失败",
                "error": "黑名单操作失败" if not 成功 else ""}
