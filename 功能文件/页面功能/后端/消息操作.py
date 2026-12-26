"""消息布局、收发、已读、置顶、清理及实时订阅。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import secrets
import time
from pathlib import Path
from typing import Any

from aiohttp import web

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import (
    获取当前机器人AppID,
)

from .. import 帮助网页后端 as 核心
from . import 任务调度, 消息查询, 附件交接
from .传输 import JSON结果

消息布局命名空间 = "msg_console_layout"
消息布局默认值 = {
    "list_width": 273,
    "composer_height": 173,
    "list_collapsed": False,
    "composer_collapsed": False,
}


def _清理聊天确认令牌() -> None:
    现在 = time.monotonic()
    for 令牌, 项 in list(核心._聊天清理确认会话.items()):
        if 项["expires"] <= 现在 or 项["auth"] != 核心.控制台会话认证指纹:
            核心._聊天清理确认会话.pop(令牌, None)


async def _读取聊天清理请求(request: web.Request) -> tuple[dict[str, Any] | None, JSON结果 | None]:
    if not 核心._请求已授权(request):
        return None, 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return None, 核心._控制台错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
    appid = 获取当前机器人AppID()
    if not isinstance(数据, dict) or not appid or 数据.get("appid") != appid:
        return None, 核心._控制台错误(400, "机器人参数无效")
    return 数据, None


async def _处理聊天清理预览(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取聊天清理请求(request)
    if 错误 is not None:
        return 错误
    范围 = 数据.get("scope")
    if (
        not isinstance(范围, str)
        or 范围 not in {"chat", "bot"}
        or (
            范围 == "chat"
            and (
                not isinstance(数据.get("chat_type"), str)
                or 数据.get("chat_type") not in {"group", "user"}
                or not isinstance(数据.get("chat_id"), str)
                or not 0 < len(数据["chat_id"].strip()) <= 128
                or any(ord(字) < 32 or ord(字) == 127 for 字 in 数据["chat_id"])
            )
        )
    ):
        return 核心._控制台错误(400, "请选择要清理的聊天记录")
    appid, 认证 = 获取当前机器人AppID(), 核心.控制台会话认证指纹
    所有者 = hashlib.sha256(核心._取得请求会话(request).encode()).hexdigest()
    # 切换范围会取消浏览器请求，但旧的数据库查询仍可能晚于新预览返回。
    标识, 本次 = (所有者, appid), object()
    核心._聊天清理在途预览[标识] = 本次
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        结果 = await 消息记录.准备清理聊天记录(
            appid,
            数据.get("chat_type", "") if 范围 == "chat" else "",
            数据.get("chat_id", "").strip() if 范围 == "chat" else "",
            范围,
        )
        if not 核心._请求已授权(request) or 认证 != 核心.控制台会话认证指纹:
            return 核心._控制台错误(401, "登录状态已更新，请重新登录")
        if 核心._聊天清理在途预览.get(标识) is not 本次:
            return 核心._控制台错误(409, "统计范围已变更，请重新统计")
        if not 结果.get("ok"):
            return 核心._控制台错误(409, "读取聊天记录失败，请稍后重试")
        _清理聊天确认令牌()
        for 键, 项 in list(核心._聊天清理确认会话.items()):
            if 项["owner"] == 所有者 and 项["appid"] == appid:
                核心._聊天清理确认会话.pop(键, None)
        while len(核心._聊天清理确认会话) >= 128:
            核心._聊天清理确认会话.pop(next(iter(核心._聊天清理确认会话)))
        令牌 = secrets.token_urlsafe(32)
        核心._聊天清理确认会话[令牌] = {
            "owner": 所有者,
            "appid": appid,
            "auth": 认证,
            "expires": time.monotonic() + 120,
            "preview": 结果,
        }
        签发时间 = time.time()
        return JSON结果(
            {
                "ok": True,
                "clear_token": 令牌,
                "issued_at": 签发时间,
                "expires_at": 签发时间 + 120,
                "matched_count": int(结果["count"]),
                **{名: 结果[名] for 名 in ("appid", "scope", "chat_id", "chat_type")},
                "boundary": {名: 结果["boundary"][名] for 名 in ("cutoff_id", "origin", "cutoff_order")},
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台聊天清理预览失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "读取聊天记录失败，请稍后重试")
    finally:
        if 核心._聊天清理在途预览.get(标识) is 本次:
            核心._聊天清理在途预览.pop(标识, None)


async def _完成聊天记录清理(预览: dict[str, Any]) -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    结果 = await 消息记录.执行清理聊天记录(预览)
    if 结果.get("ok"):
        消息查询.失效当前机器人列表()
    return 结果


def _聊天清理执行结束(任务: asyncio.Task[Any]) -> None:
    核心._聊天清理执行任务.discard(任务)
    if not 任务.cancelled() and 任务.exception() is not None:
        核心.logger.warning("帮助控制台聊天清理后台失败：错误类型=%s", type(任务.exception()).__name__)


async def _处理聊天记录清理(request: web.Request) -> JSON结果:
    数据, 错误 = await _读取聊天清理请求(request)
    if 错误 is not None:
        return 错误
    _清理聊天确认令牌()
    令牌 = 数据.get("clear_token")
    if not isinstance(令牌, str) or len(令牌) > 128:
        return 核心._控制台错误(400, "清理确认已失效，请重新操作")
    项 = 核心._聊天清理确认会话.get(令牌)
    所有者 = hashlib.sha256(核心._取得请求会话(request).encode()).hexdigest()
    if not 项 or 项["owner"] != 所有者 or 项["appid"] != 获取当前机器人AppID():
        return 核心._控制台错误(409, "清理确认已失效，请重新操作")
    # 先消费再提交，断线或重复请求不得重放删除；业务任务完成事务及内存同步后退出。
    核心._聊天清理确认会话.pop(令牌, None)
    任务 = asyncio.create_task(_完成聊天记录清理(项["preview"]))
    核心._聊天清理执行任务.add(任务)
    任务.add_done_callback(_聊天清理执行结束)
    try:
        结果 = await asyncio.shield(任务)
        if not 结果.get("ok"):
            return 核心._控制台错误(409, "清理未完成，请刷新后重试")
        return JSON结果(
            {
                名: 结果[名]
                for 名 in (
                    "ok",
                    "appid",
                    "scope",
                    "chat_type",
                    "chat_id",
                    "deleted_count",
                    "database_deleted_count",
                    "memory_deleted_count",
                    "remaining_count",
                    "cutoff_id",
                    "origin",
                    "cutoff_order",
                )
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台聊天清理失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "清理未完成，请刷新后重试")


def _解析表单对象(数据: dict[str, Any]) -> None:
    for 名称 in ("card", "ark_fields"):
        值 = 数据.get(名称)
        if isinstance(值, str) and 值.strip().startswith(("{", "[")):
            try:
                数据[名称] = json.loads(值)
            except (TypeError, ValueError, json.JSONDecodeError):
                pass


async def _读取消息发送请求(request: web.Request) -> tuple[dict[str, Any] | None, Path | None]:
    """插件页领取已上传的文件。其他客户端仍可按原协议提交 multipart。"""
    if not str(request.content_type or "").lower().startswith("multipart/"):
        数据 = await 核心._读取请求JSON(request)
        编号 = request.headers.get(附件交接.请求头)
        if not 编号:
            return 数据, None
        if not 数据 or 数据.get("image") or 数据.get("media"):
            return None, None
        _解析表单对象(数据)
        路径 = 附件交接.领取(编号, 核心._取得请求会话(request), 数据)
        return (数据, 路径) if 路径 else (None, None)
    数据: dict[str, Any] = {}
    临时路径: Path | None = None
    文本字节数 = 0
    try:
        读取器 = await request.multipart()
        async for 部分 in 读取器:
            名称 = str(部分.name or "").strip()
            if not 名称:
                continue
            if 名称 in {"image", "media"}:
                raise ValueError("不接受客户端指定的本地路径")
            文件名 = str(部分.filename or "").strip()
            if 文件名:
                if 临时路径 is not None:
                    while await 部分.read_chunk(size=1024 * 1024):
                        pass
                    continue
                后缀 = re.sub(r"[^A-Za-z0-9.]", "", Path(文件名).suffix.lower())[:12]
                from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
                from 功能文件.管理功能.基础功能.消息管理 import 消息记录

                临时路径 = 文件缓存.创建临时缓存文件("mantou-web-", 后缀)
                try:
                    with 临时路径.open("wb") as 文件句柄:
                        while True:
                            数据块 = await 部分.read_chunk(size=1024 * 1024)
                            if not 数据块:
                                break
                            await 消息记录._等待媒体文件线程(文件句柄.write, 数据块)
                except (Exception, asyncio.CancelledError):
                    临时路径.unlink(missing_ok=True)
                    临时路径 = None
                    raise
                if 名称 == "image_file":
                    数据["image"] = str(临时路径)
                    数据["image_name"] = 文件名[:160]
                else:
                    数据["media"] = str(临时路径)
                    数据["media_name"] = 文件名[:160]
                continue
            文本 = bytearray()
            while 数据块 := await 部分.read_chunk(size=64 * 1024):
                文本字节数 += len(数据块)
                if 文本字节数 > 64 * 1024:
                    raise ValueError("消息文字参数过长")
                文本.extend(数据块)
            数据[名称] = 文本.decode(部分.get_charset(default="utf-8"))
        _解析表单对象(数据)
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
        输入高度 = int(来源.get("composer_height", 消息布局默认值["composer_height"]))
    except (TypeError, ValueError):
        输入高度 = int(消息布局默认值["composer_height"])
    return {
        "list_width": max(220, min(680, 列表宽度)),
        "composer_height": max(96, min(420, 输入高度)),
        "list_collapsed": _解析消息布局布尔值(来源.get("list_collapsed"), bool(消息布局默认值["list_collapsed"])),
        "composer_collapsed": _解析消息布局布尔值(
            来源.get("composer_collapsed"),
            bool(消息布局默认值["composer_collapsed"]),
        ),
    }


def _读取消息布局() -> dict[str, Any]:
    默认布局 = _规范化消息布局(消息布局默认值)
    if not 核心._数据库会话可用():
        return 默认布局
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
            读取运行状态命名空间,
        )

        状态 = 读取运行状态命名空间(核心._当前作用域配置(), 消息布局命名空间)
        return _规范化消息布局({**默认布局, **状态})
    except Exception as exc:
        核心.logger.debug("帮助控制台消息布局读取失败：错误类型=%s", type(exc).__name__)
        return 默认布局


async def _处理消息布局(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if request.method.upper() == "GET":
        return JSON结果(
            {
                "ok": True,
                "layout": await 任务调度._控制台线程执行(_读取消息布局),
                "persisted": 核心._数据库会话可用(),
            },
            headers={"Cache-Control": "no-store"},
        )
    数据 = await 核心._读取请求JSON(request)
    if not isinstance(数据, dict):
        return 核心._控制台错误(400, "布局参数无效")
    允许字段 = {
        "list_width",
        "composer_height",
        "list_collapsed",
        "composer_collapsed",
    }
    更新 = {键: 数据[键] for 键 in 允许字段 if 键 in 数据}
    if not 更新:
        return 核心._控制台错误(400, "布局参数无效")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，布局无法保存")

    def _写入布局() -> dict[str, Any]:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
            批量写入运行状态值,
        )

        规范值 = _规范化消息布局(更新)
        批量写入运行状态值(
            核心._当前作用域配置(),
            消息布局命名空间,
            {键: 规范值[键] for 键 in 更新},
        )
        return _读取消息布局()

    try:
        布局 = await 任务调度._控制台线程执行(_写入布局)
        return JSON结果(
            {"ok": True, "layout": 布局, "persisted": True},
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台消息布局保存失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "布局保存失败，请稍后重试")


async def _处理消息事件(request: web.Request) -> web.StreamResponse:
    """向消息记录页推送实时事件，避免等待固定轮询周期。"""
    if not 核心._请求已授权(request):
        return web.Response(status=401, text="Unauthorized")
    当前任务: asyncio.Task[Any] | None = None
    队列 = None
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        appid = 获取当前机器人AppID()
        会话 = 核心._取得请求会话(request)
        指纹 = 核心.控制台会话认证指纹
        队列 = 消息记录.订阅消息事件(appid)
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
            核心.实时连接任务.add(当前任务)
        await 响应.prepare(request)
        await 响应.write(b'data: {"type":"ready","data":{}}\n\n')
        try:
            while True:
                try:
                    事件 = await asyncio.wait_for(队列.get(), timeout=25.0)
                except asyncio.TimeoutError:
                    事件 = None
                if (
                    核心.控制台会话.get(会话, 0) <= time.time()
                    or 核心.控制台会话认证指纹 != 指纹
                    or not 核心.网页服务启动状态
                    or not 消息记录.订阅仍在当前库(队列, appid)
                ):
                    break
                if 事件 is None:
                    if appid not in 消息记录.获取已配置机器人AppID列表():
                        break
                    await 响应.write(b": keepalive\n\n")
                    continue
                if not _实时事件属于机器人(事件, appid):
                    continue
                文本 = json.dumps(事件, ensure_ascii=False, separators=(",", ":"), default=str)
                await 响应.write(f"data: {文本}\n\n".encode("utf-8"))
        except asyncio.CancelledError:
            raise
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as exc:
            核心.logger.debug("帮助控制台消息事件连接结束：错误类型=%s", type(exc).__name__)
        return 响应
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        核心.logger.debug("帮助控制台消息事件启动失败：错误类型=%s", type(exc).__name__)
        return web.Response(status=503, text="Event stream unavailable")
    finally:
        # 切走页面也可能发生在发送首个 ready 之前。始终注销队列，避免后续广播继续写入。
        if 队列 is not None:
            消息记录.取消消息事件订阅(队列)
        if 当前任务 is not None:
            核心.实时连接任务.discard(当前任务)


def _实时事件属于机器人(事件: Any, appid: str) -> bool:
    数据 = 事件.get("data") if isinstance(事件, dict) else None
    return bool(appid) and isinstance(数据, dict) and str(数据.get("appid") or "").strip() == appid


async def _处理消息发送(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    临时媒体路径: Path | None = None
    发送处理已调用 = False
    try:
        数据, 临时媒体路径 = await _读取消息发送请求(request)
        if not 数据:
            return 核心._控制台错误(400, "请求参数无效")
        会话标识 = str(数据.get("chat_id") or "").strip()
        会话类型 = str(数据.get("chat_type") or "")
        消息类型 = str(数据.get("msg_type") or "text")
        内容 = str(数据.get("content") or "")
        if not 会话标识 or len(会话标识) > 200:
            return 核心._控制台错误(400, "会话参数无效")
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请先登录控制台")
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
            return JSON结果(
                {
                    "ok": False,
                    "error": str(结果.get("message") or "发送失败"),
                    "outcome_unknown": bool(结果.get("outcome_unknown")),
                    **({"qq_receipt": True} if 结果.get("qq_receipt") is True else {}),
                },
                status=409,
            )
        消息查询.失效当前机器人列表()
        return JSON结果({"ok": True, **结果})
    except Exception as exc:
        核心.logger.warning("帮助控制台消息发送失败：错误类型=%s", type(exc).__name__)
        return JSON结果(
            {
                "ok": False,
                "error": "发送结果暂不明确，请刷新确认，勿重复发送"
                if 发送处理已调用
                else "发送失败，请检查消息后重试",
                "outcome_unknown": 发送处理已调用,
            },
            status=409,
        )
    finally:
        if 临时媒体路径 is not None:
            try:
                临时媒体路径.unlink(missing_ok=True)
            except OSError:
                核心.logger.debug("帮助控制台临时媒体清理失败：错误类型=OSError")


async def _处理消息撤回(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return 核心._控制台错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    消息ID = str((数据 or {}).get("message_id") or "").strip()
    if not 会话标识 or not 消息ID:
        return 核心._控制台错误(400, "参数无效")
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
                return 核心._控制台错误(502, "撤回结果未确认，请核对 QQ 消息，避免重复操作")
            return 核心._控制台错误(409, str(结果.get("message") or "撤回失败"))
        消息查询.失效当前机器人列表()
        return JSON结果({"ok": True, "message": "撤回成功"})
    except Exception as exc:
        核心.logger.warning("帮助控制台消息撤回失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "撤回失败，请稍后再试")


async def _处理消息置顶(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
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
        return 核心._控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        if not await 任务调度._控制台线程执行(消息记录.设置会话置顶, 会话标识, 置顶, 类型, appid):
            return 核心._控制台错误(409, "数据库未保存，会话置顶未生效")
        消息查询.失效当前机器人列表()
        return JSON结果({"ok": True, "pinned": 置顶, "message": "已置顶" if 置顶 else "已取消置顶"})
    except Exception as exc:
        核心.logger.warning("帮助控制台会话置顶失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "置顶操作失败，请稍后再试")


async def _处理消息已读(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    会话标识 = str((数据 or {}).get("chat_id") or "").strip()
    类型 = str((数据 or {}).get("chat_type") or "group").strip()
    appid = str((数据 or {}).get("appid") or "").strip()
    if not 会话标识 or 类型 not in {"group", "user"} or (appid and not re.fullmatch(r"[0-9]{4,32}", appid)):
        return 核心._控制台错误(400, "参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        消息记录.设置会话已读(会话标识, 类型, appid)
        # 已读值已进入消息记录后台队列；不要让浏览器等待 MySQL 提交，
        # 否则每次打开群聊都会被数据库往返阻塞数百毫秒。
        消息查询.失效当前机器人列表(仅保留行摘要=True)
        return JSON结果({"ok": True})
    except Exception as exc:
        核心.logger.warning("帮助控制台会话已读失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "操作失败，请稍后再试")
