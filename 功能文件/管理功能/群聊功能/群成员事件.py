from __future__ import annotations

import asyncio
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import Future
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import aiohttp

from 功能文件.管理功能.基础功能.基础指令 import 帮助功能
from 功能文件.管理功能.基础功能.插件运行 import 权限工具
from 功能文件.管理功能.基础功能.QQ官方 import QQ官方频率限制
from 功能文件.管理功能.基础功能.QQ官方.QQ官方资料通道 import 事件客户端匹配, 获取QQ认证通道
from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import (
    获取QQ官方错误码, 获取QQ官方异常说明, 提取QQ官方错误字段,
)
from 功能文件.管理功能.群聊功能 import 群管功能

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)


群成员加入事件标记 = "mantou_group_member_add"
欢迎回调前缀 = "欢迎回调:"
欢迎回调标签 = {
    "教程": "使用教程",
}
欢迎回调按钮ID = {
    "教程": "welcome_tutorial",
}
def _读取字段(对象: Any, 字段名: str, 默认值: Any = None) -> Any:
    if isinstance(对象, dict):
        return 对象.get(字段名, 默认值)
    return getattr(对象, 字段名, 默认值)


def _固定发送身份(event: Any):
    """准备菜单、素材或好友链接期间，继续绑定同一接收客户端和会话。"""
    bot = _读取字段(event, "bot")
    http = 获取QQ认证通道(bot)
    token = _读取字段(http, "_token")
    appid = str(_读取字段(token, "app_id") or "")
    if not 事件客户端匹配(event, bot) or not re.fullmatch(r"[0-9]{4,32}", appid):
        return None
    群号 = 帮助功能.获取群openid同步(event)
    用户 = 帮助功能.获取用户openid同步(event)
    消息 = _读取字段(event, "message_obj")
    事件编号 = _读取字段(消息, "mantou_callback_event_id")

    def 仍匹配() -> bool:
        return (
            事件客户端匹配(event, bot) and 获取QQ认证通道(bot) is http
            and _读取字段(http, "_token") is token and str(_读取字段(token, "app_id")) == appid
            and _读取字段(event, "message_obj") is 消息
            and _读取字段(消息, "mantou_callback_event_id") == 事件编号
            and 帮助功能.获取群openid同步(event) == 群号 and 帮助功能.获取用户openid同步(event) == 用户
        )

    return http, appid, 仍匹配


def _提取群成员加入数据(event: Any) -> dict[str, Any] | None:
    候选对象 = (
        event,
        _读取字段(event, "message_obj"),
        _读取字段(event, "message"),
    )
    for 候选对象项 in 候选对象:
        原始消息 = _读取字段(候选对象项, "raw_message")
        原始数据 = _读取字段(原始消息, "raw_data")
        if not isinstance(原始数据, dict):
            continue
        if 原始数据.get(群成员加入事件标记) is not True:
            continue
        事件数据 = 原始数据.get("group_member_add")
        return dict(事件数据) if isinstance(事件数据, dict) else {}
    return None


def _生成欢迎回调按钮(标识: str, 标签: str) -> dict[str, Any]:
    数据 = 欢迎回调前缀 + 标识
    return {
        "id": 欢迎回调按钮ID[标识],
        "render_data": {"label": 标签, "visited_label": "已查看"},
        "action": {
            "type": 1,
            "permission": {"type": 2},
            "data": 数据,
            "unsupport_tips": "当前客户端暂不支持该操作",
        },
    }


def 获取欢迎键盘(好友邀请链接: str = "", *, 公开菜单: bool = False) -> dict[str, Any]:
    标签表 = {"教程": "如何下载"} if 公开菜单 else 欢迎回调标签
    按钮 = [_生成欢迎回调按钮(标识, 标签) for 标识, 标签 in 标签表.items()]
    if 好友邀请链接:
        按钮.append({
            "id": "welcome_add_robot",
            "render_data": {"label": "添加机器人", "visited_label": "添加机器人"},
            "action": {
                "type": 0,
                "permission": {"type": 2},
                "data": 好友邀请链接,
                "unsupport_tips": "当前客户端暂不支持该操作",
            },
        })
    return {
        "rows": [{"buttons": 按钮[偏移 : 偏移 + 2]} for 偏移 in range(0, len(按钮), 2)],
    }


def 解析欢迎回调命令(文本: str) -> str | None:
    数据 = str(文本 or "").strip()
    if not 数据.startswith(欢迎回调前缀):
        return None
    标识 = 数据[len(欢迎回调前缀) :].strip()
    if 标识 == "如何下载":
        return "教程"
    return 标识 if 标识 in 欢迎回调标签 else None


教程图片规格 = (
    ("share-link.jpg", 1080, 1102),
    ("search-command.png", 1080, 528),
    ("select-result.png", 1080, 1007),
    ("open-book.jpg", 1080, 1475),
)


教程图片地址 = {
    "share-link.jpg": "https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514788714_share-link.jpg",
    "search-command.png": "https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514811013_search-command.png",
    "select-result.png": "https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514819945_select-result.png",
    "open-book.jpg": "https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514829399_open-book.jpg",
}


def _获取使用教程内容(配置: Any = None, 图片地址表: dict[str, str] | None = None) -> str:
    from 功能文件.页面功能 import 帮助网页后端

    宽度值 = 帮助网页后端._读取帮助网页字段(配置, "welcome_tutorial_image_width")
    try:
        图片宽度 = max(160, min(1080, int(宽度值))) if not isinstance(宽度值, bool) else 480
    except (TypeError, ValueError, OverflowError):
        图片宽度 = 480
    步骤 = (
        "**1. 直接下载**：把小说的分享链接直接发送到群里即可。",
        "**2. 找书**：发送 `找xx`，xx 可以是书名或作者。**一定要加“找”，不加不会进行找书。**",
        "**3. 选择小说**：直接发送找书结果里的编号即可下载，也可以点击书名或作者后发送。",
        "**4. 打开小说**：下载完成后点击“打开”（图中“点击打开”）即可查看小说。",
    )
    内容 = ["## 使用教程"]
    for 序号, (说明, (文件名, 原宽, 原高)) in enumerate(zip(步骤, 教程图片规格), 1):
        内容.append(说明)
        图片地址 = 图片地址表[文件名] if 图片地址表 is not None else "/tutorial-images/" + 文件名
        图片高度 = round(原高 * 图片宽度 / 原宽)
        内容.append(f"![步骤{序号}示例 #{图片宽度}px #{图片高度}px]({图片地址})")
    return "\n\n".join(内容)


async def 处理使用教程回调(event: Any, 文本: str, 配置: Any = None) -> bool:
    """四张本地原图转为 QQ 官方素材，在同一条 Markdown 中按原顺序发送。"""
    if 解析欢迎回调命令(文本) != "教程" or not 权限工具.是QQ官方机器人(event):
        return False
    from 功能文件.管理功能.基础功能.QQ官方 import QQ官方素材

    身份 = _固定发送身份(event)
    if 身份 is None:
        logger.warning("QQ使用教程发送失败：stage=identity_missing")
        return True
    http, appid, 仍匹配 = 身份
    原图目录 = Path(__file__).resolve().parents[2] / "页面功能" / "教程图片"

    def 读取原图() -> dict[str, bytes]:
        return {文件名: (原图目录 / 文件名).read_bytes() for 文件名, _, _ in 教程图片规格}

    读取任务 = asyncio.create_task(asyncio.to_thread(读取原图))
    try:
        原图 = await asyncio.shield(读取任务)
    except asyncio.CancelledError:
        while not 读取任务.done():
            try:
                await asyncio.shield(读取任务)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not 读取任务.cancelled():
            读取任务.exception()
        raise
    except OSError:
        logger.warning("QQ使用教程发送失败：stage=local_image")
        if 仍匹配():
            await 帮助功能.发送QQ官方提及Markdown(event, "教程图片暂时无法发送，请稍后重试")
        return True

    if not 仍匹配():
        return True
    任务 = [asyncio.create_task(QQ官方素材.获取Markdown图片(http, appid, 原图[文件名]))
          for 文件名, _, _ in 教程图片规格]
    try:
        # wait 不随外层取消上传等待者，避免把已提交的素材请求变成待重传任务。
        await asyncio.wait(任务)
        结果 = await asyncio.gather(*任务, return_exceptions=True)
        for 资料 in 结果:
            if isinstance(资料, BaseException):
                raise 资料
    except BaseException as 异常:
        while any(not 子任务.done() for 子任务 in 任务):
            try:
                await asyncio.wait(任务)
            except asyncio.CancelledError:
                continue
        await asyncio.gather(*任务, return_exceptions=True)
        if isinstance(异常, asyncio.CancelledError):
            raise
        if not isinstance(异常, Exception):
            raise
        logger.warning("QQ使用教程发送失败：stage=%s, http_status=%s, code=%s",
                       异常.stage if isinstance(异常, QQ官方素材.QQ素材错误) else "local_material",
                       异常.status if isinstance(异常, QQ官方素材.QQ素材错误) and 异常.status is not None else "none",
                       异常.code if isinstance(异常, QQ官方素材.QQ素材错误) and 异常.code is not None else "none")
        if 仍匹配():
            await 帮助功能.发送QQ官方提及Markdown(event, "教程图片暂时无法发送，请稍后重试")
        return True
    if not 仍匹配():
        logger.warning("QQ使用教程发送失败：stage=identity_changed")
        return True
    素材地址 = {规格[0]: 资料["url"] for 规格, 资料 in zip(教程图片规格, 结果)}
    await 帮助功能.发送Markdown键盘消息(event, _获取使用教程内容(配置, 素材地址), None,
                                   记录展示文本=_获取使用教程内容(配置))
    return True


def 获取欢迎回调内容(文本: str, 配置: Any = None) -> tuple[str, None] | None:
    标识 = 解析欢迎回调命令(文本)
    if 标识 is None:
        return None
    return _获取使用教程内容(配置), None


# 同一进程热重载沿用已校验链接和正在生成的请求。私聊没有 callback_data。
_好友链接上限 = 4096
_好友链接缓存 = globals().get("_好友链接缓存", OrderedDict())
_好友链接在途 = globals().get("_好友链接在途", {})
_好友链接锁 = globals().get("_好友链接锁", threading.Lock())


async def _获取好友邀请链接(event: Any, *, 公开菜单: bool = False) -> str:
    """按正式环境认证 AppID 和实际 callback_data 复用添加机器人链接。"""
    阶段 = "scope"
    appid = ""
    HTTP状态 = None

    def 记录失败(错误: Any = None) -> None:
        if (HTTP状态 is None and _读取字段(错误, "request_submitted") is False
                and _读取字段(错误, "reason") == "rate_limited"):
            # 本地发前拦截没有 HTTP 响应，不重复报告为 QQ 返回 429。
            return
        字段 = 提取QQ官方错误字段(错误)
        if 字段["code"] is None and isinstance(错误, dict):
            字段["code"] = 获取QQ官方错误码(错误.get("retcode"))
        if HTTP状态 is not None:
            字段["http_status"] = 获取QQ官方错误码(HTTP状态)
        分类 = "business_rejected" if 字段["http_status"] == "400" else "request_failed"
        logger.warning(
            "QQ好友链接生成失败：appid=%s, entry=%s, stage=%s, category=%s, http_status=%s, code=%s, err_code=%s, reason=%s",
            appid, "help" if 公开菜单 else "welcome", 阶段, 分类, 字段["http_status"], 字段["code"], 字段["err_code"],
            获取QQ官方异常说明(字段, "share_link"),
        )

    try:
        群号 = 帮助功能.获取群openid同步(event)
        if 群号:
            if not isinstance(群号, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", 群号):
                return ""
        elif not 帮助功能.获取用户openid同步(event):
            return ""
        for 对象 in (event, _读取字段(event, "message_obj"), _读取字段(event, "message")):
            原始数据 = _读取字段(_读取字段(对象, "raw_message"), "raw_data")
            for 资料 in (对象, 原始数据, _读取字段(原始数据, "group_member_add")):
                for 字段 in ("group_openid", "group_id"):
                    标识 = _读取字段(资料, 字段)
                    if 标识 not in (None, "") and 标识 != 群号:
                        return ""
        身份 = _固定发送身份(event)
        if 身份 is None:
            return ""
        http, appid, 仍匹配 = 身份
        if getattr(http, "is_sandbox", False):
            return ""

        def 身份一致() -> bool:
            return not getattr(http, "is_sandbox", False) and 仍匹配()

        async def 请求链接() -> str:
            nonlocal 阶段, HTTP状态
            阶段 = "auth"
            await http.check_session()
            请求头 = dict(getattr(http, "_headers", {}) or {})
            访问令牌 = getattr(getattr(http, "_token", None), "access_token", None)
            if (not 身份一致() or str(请求头.get("X-Union-Appid", "")) != appid
                    or not isinstance(访问令牌, str) or not 访问令牌.strip()
                    or 请求头.get("Authorization") != "QQBot " + 访问令牌):
                return ""
            阶段 = "generate_url_link"
            # SDK request() 会重放连接中断的 POST；底层会话只提交一次。
            async with http._session.request(
                "POST", "https://api.bot.qq.com/v2/generate_url_link",
                headers=请求头, json={"callback_data": 群号} if 群号 else {},
                allow_redirects=False, timeout=aiohttp.ClientTimeout(total=5),
            ) as 响应:
                HTTP状态 = 响应.status
                if not 200 <= 响应.status < 300:
                    # 失败响应只读取完整且有界的 JSON 数字字段，不保留远端原文。
                    错误数据 = bytearray()
                    async for 块 in 响应.content.iter_chunked(4096):
                        错误数据.extend(块)
                        if len(错误数据) > 16 * 1024:
                            记录失败()
                            return ""
                    记录失败(bytes(错误数据))
                    return ""
                数据 = await 响应.json(content_type=None)
            阶段 = "response"
            if not isinstance(数据, dict) or any(
                数据.get(字段) not in (None, "", 0, "0") for 字段 in ("code", "err_code", "retcode")
            ):
                记录失败(数据)
                return ""
            资料 = 数据.get("data")
            链接 = 资料.get("url") if isinstance(资料, dict) else None
            if (not isinstance(链接, str) or len(链接) > 4096
                    or any(字符.isspace() or ord(字符) < 32 or ord(字符) == 127 for 字符 in 链接)):
                return ""
            地址 = urlsplit(链接)
            if (地址.scheme != "https" or 地址.hostname not in ("qun.qq.com", "bot.q.qq.com")
                    or 地址.username is not None or 地址.password is not None
                    or 地址.port not in (None, 443)):
                return ""
            if 地址.hostname == "bot.q.qq.com" and (
                not re.fullmatch(r"/s/[A-Za-z0-9_-]{6,128}", 地址.path)
                or "?" in 链接 or "#" in 链接
            ):
                return ""
            返回AppID = parse_qs(地址.query, keep_blank_values=True).get("robot_appid")
            if 返回AppID is not None and 返回AppID != [appid]:
                return ""
            return 链接

        键 = (appid, 群号 or "")
        with _好友链接锁:
            缓存链接 = _好友链接缓存.get(键)
            if 缓存链接:
                _好友链接缓存.move_to_end(键)
                return 缓存链接
            结果 = _好友链接在途.get(键)
            首次 = 结果 is None
            if 首次:
                if len(_好友链接在途) >= _好友链接上限 or QQ官方频率限制.好友链接冷却中(appid):
                    return ""
                结果 = _好友链接在途[键] = Future()
        if not 首次:
            # 等待者取消不影响发起者或其他欢迎消息。
            try:
                链接 = await asyncio.wait_for(asyncio.shield(asyncio.wrap_future(结果)), timeout=5)
            except asyncio.TimeoutError:
                return ""
            return 链接 if 身份一致() else ""

        有效链接 = ""
        try:
            链接 = await asyncio.wait_for(请求链接(), timeout=5)
            if 链接 and 身份一致():
                有效链接 = 链接
            return 有效链接
        finally:
            with _好友链接锁:
                if 有效链接:
                    _好友链接缓存[键] = 有效链接
                    if len(_好友链接缓存) > _好友链接上限:
                        _好友链接缓存.popitem(last=False)
                _好友链接在途.pop(键, None)
            # 失败或发起者取消时释放全部等待者，仍可发送无链接菜单。
            结果.set_result(有效链接)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        记录失败(exc)
        return ""


# QQ 全量群消息和 @事件可能携带同一消息；按真实消息 ID 在首次 await 前占位。
_公开帮助已处理 = globals().get("_公开帮助已处理", {})


def _获取事件标识(event: Any, 方法名: str, 字段名: str) -> str:
    方法 = _读取字段(event, 方法名)
    if callable(方法):
        try:
            值 = 方法()
        except Exception:
            值 = None
        if isinstance(值, (str, int)) and not isinstance(值, bool) and 值:
            return str(值)
    for 对象 in (event, _读取字段(event, "message_obj")):
        值 = _读取字段(对象, 字段名)
        if isinstance(值, (str, int)) and not isinstance(值, bool) and 值:
            return str(值)
    return ""


def _是否仅提及机器人(event: Any) -> bool:
    # 私聊由适配器固定插入 At(qq_official)，不代表用户实际提及。
    if not 帮助功能.获取群openid同步(event):
        return False
    消息对象 = _读取字段(event, "message_obj")
    自身标识 = {"qq_official"}
    自身ID = _获取事件标识(event, "get_self_id", "self_id")
    if 自身ID:
        自身标识.add(自身ID)
    原始消息 = _读取字段(消息对象, "raw_message")
    原始数据 = _读取字段(原始消息, "raw_data")
    for 资料 in (原始消息, 原始数据):
        for 提及 in _读取字段(资料, "mentions", []) or []:
            if _读取字段(提及, "is_you") is not True:
                return False
            标识 = _读取字段(提及, "id")
            if isinstance(标识, str) and 标识:
                自身标识.add(标识)
        # botpy 即使无引用也创建 _MessageRef(None)，只按实际消息 ID 判断。
        if _读取字段(_读取字段(资料, "message_reference"), "message_id"):
            return False
        if any(_读取字段(资料, 字段) for 字段 in (
            "attachments", "ark", "ark_data", "msg_elements",
        )):
            return False
        正文 = _读取字段(资料, "content", "")
        if not isinstance(正文, str):
            return False
        for 标识 in 自身标识:
            编号 = re.escape(标识)
            正文 = re.sub(rf'<@!?{编号}>|<qqbot-at-user\s+id="{编号}"\s*/>', "", 正文)
        if 正文.strip():
            return False
    方法 = _读取字段(event, "get_messages")
    消息链 = 方法() if callable(方法) else _读取字段(消息对象, "message", [])
    if not isinstance(消息链, (list, tuple)) or not 0 < len(消息链) <= 32:
        return False
    已提及 = False
    for 组件 in 消息链:
        类型 = _读取字段(组件, "type")
        类型 = _读取字段(类型, "value", 类型)
        if not isinstance(类型, str):
            return False
        类型 = 类型.lower()
        数据 = _读取字段(组件, "data", 组件)
        if 类型 in ("plain", "text"):
            文本 = _读取字段(数据, "text", "")
            if not isinstance(文本, str) or 文本.strip():
                return False
        elif 类型 == "at":
            目标 = _读取字段(数据, "qq", _读取字段(数据, "id"))
            if not isinstance(目标, (str, int)) or str(目标) not in 自身标识:
                return False
            已提及 = True
        else:
            return False
    return 已提及


async def 处理公开帮助入口(event: Any, 命令文本: str, 配置: Any = None) -> bool:
    """普通用户帮助和群内单独提及使用公开菜单，管理帮助保持原权限。"""
    if 命令文本 not in ("", "帮助") or not 权限工具.是QQ官方机器人(event):
        return False
    if 命令文本 == "帮助":
        if 权限工具.是群文件清理管理员(event, 配置):
            return False
    elif not _是否仅提及机器人(event):
        return False
    身份 = _固定发送身份(event)
    if 身份 is None:
        return True
    _, appid, 仍匹配 = 身份
    消息ID = _获取事件标识(event, "get_message_id", "message_id")
    if 消息ID:
        群号 = 帮助功能.获取群openid同步(event)
        用户 = 帮助功能.获取用户openid同步(event)
        键 = (str(appid), "group" if 群号 else "private", 群号 or 用户, 用户, 消息ID)
        当前 = time.monotonic()
        for 旧键, 时间 in list(_公开帮助已处理.items()):
            if 当前 - 时间 >= 180:
                _公开帮助已处理.pop(旧键, None)
        if 键 in _公开帮助已处理:
            return True
        if len(_公开帮助已处理) >= 512:
            _公开帮助已处理.pop(next(iter(_公开帮助已处理)))
        _公开帮助已处理[键] = 当前
    好友邀请链接 = await _获取好友邀请链接(event, 公开菜单=True)
    if not 仍匹配():
        return True
    提示 = "点击下方按钮查看下载方法或添加机器人。" if 好友邀请链接 else "点击下方按钮查看下载方法。"
    await 帮助功能.发送Markdown键盘消息(
        event, 提示,
        获取欢迎键盘(好友邀请链接, 公开菜单=True),
    )
    return True


async def _发送欢迎消息(
    event: Any, 成员openid: str, *, 被动事件ID: str | None = None,
) -> bool:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    群号 = 帮助功能.获取群openid同步(event).strip()
    事件数据 = _提取群成员加入数据(event)
    if not 群号 or (事件数据 is not None and str(事件数据.get("group_openid") or "").strip() != 群号):
        return False
    身份 = _固定发送身份(event)
    if 身份 is None:
        return False
    _, _, 仍匹配 = 身份
    配置 = 消息记录.当前插件配置
    版本 = 群管功能.进群欢迎设置版本
    try:
        if not await asyncio.to_thread(群管功能.读取进群欢迎开关, 配置, 群号) or not 仍匹配():
            return False
        好友邀请链接 = await _获取好友邀请链接(event)
        # 等待 QQ 返回期间可能已关闭欢迎。只在设置变更时复核，避免每次都读两次库。
        if 版本 is not 群管功能.进群欢迎设置版本:
            if not await asyncio.to_thread(群管功能.读取进群欢迎开关, 配置, 群号):
                return False
    except Exception as exc:
        logger.warning("本次进群欢迎已跳过：错误类型=%s", type(exc).__name__)
        return False
    if 配置 is not 消息记录.当前插件配置 or not 仍匹配():
        return False
    文本 = "\n".join(
        [
            f"欢迎<@{成员openid}> 加入本群",
            "",
            "点击下方按钮查看使用教程。",
        ]
    )
    return await 帮助功能.发送Markdown键盘消息(
        event,
        文本,
        获取欢迎键盘(好友邀请链接),
        主动发送=被动事件ID is None,
        自动提及=False,
        被动事件ID=被动事件ID,
    )


async def 发送群成员加入欢迎(
    event: Any, 成员openid: str, *, 被动事件ID: str | None = None,
) -> bool:
    """发送入群欢迎消息，供 QQ 官方网关桥直接调用。"""
    成员 = str(成员openid or "").strip()
    if not 成员:
        return False
    return await _发送欢迎消息(event, 成员, 被动事件ID=被动事件ID)


async def 处理群成员加入事件(event: Any) -> bool:
    """消费 QQ 官方 GROUP_MEMBER_ADD 内部事件并发送欢迎消息。"""
    事件数据 = _提取群成员加入数据(event)
    if 事件数据 is None:
        return False

    群号 = str(事件数据.get("group_openid") or "").strip()
    成员 = str(事件数据.get("member_openid") or "").strip()
    if not 群号 or not 成员:
        logger.warning(
            "QQ官方群成员加入事件无效：has_group=%s, has_member=%s",
            bool(群号),
            bool(成员),
        )
        return True

    # 已关闭欢迎时仍消费入群事件。实际投递失败由 QQ 发送器记录。
    await _发送欢迎消息(event, 成员)
    return True
