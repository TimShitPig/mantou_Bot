"""会话列表、历史窗口、快照和并发查询合并。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any, TypeVar

from aiohttp import web

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取当前机器人AppID

from .. import 帮助网页后端 as 核心
from . import 任务调度
from .传输 import JSON结果, 消息正文

消息列表缓存秒数 = 3.0
消息列表缓存最大条目 = 64
消息列表缓存字节上限 = 16 * 1024 * 1024
_列表键 = tuple[str, str, str, int, int, str]  # 认证及数据库指纹、筛选、搜索、页码、每页、真实 AppID
_查询类型 = TypeVar("_查询类型")


@dataclass(frozen=True)
class _列表快照:
    时间: float
    正文: 消息正文 | None
    标识: str
    行摘要: bytes = b""
    对照标识: str = ""
    增量: 消息正文 | None = None

    @property
    def 字节数(self) -> int:
        return (self.正文.字节数 if self.正文 else 0) + len(self.行摘要) + (self.增量.字节数 if self.增量 else 0)


# 热重载丢弃旧快照。标识仅覆盖本次已编码的会话列表，不能作为消息历史的缓存版本。
消息列表缓存: dict[_列表键, _列表快照] = {}
消息查询任务: dict[tuple[Any, ...], asyncio.Task[Any]] = {}


_统计 = {"shared_queries": 0, "busy": 0, "snapshot_hits": 0, "snapshot_misses": 0}
_服务版本 = object()
_机器人版本: dict[str, object] = {}


def 读取查询统计() -> dict[str, int]:
    return {
        **_统计,
        "in_flight": len(消息查询任务),
        "snapshots": len(消息列表缓存),
        "snapshot_bytes": sum(快照.字节数 for 快照 in 消息列表缓存.values()),
        "max_snapshot_bytes": 消息列表缓存字节上限,
    }


def _查询版本(appid: str) -> object:
    return _机器人版本.get(appid, _服务版本)


def 释放空闲快照() -> None:
    截止 = time.monotonic() - 90
    for 键, 快照 in tuple(消息列表缓存.items()):
        if 快照.时间 < 截止:
            消息列表缓存.pop(键, None)


def 失效当前机器人列表(*, 仅保留行摘要: bool = False) -> None:
    清理消息列表缓存(appid=获取当前机器人AppID(), 仅保留行摘要=仅保留行摘要)


def 清理消息列表缓存(*, appid: str = "", 仅保留行摘要: bool = False) -> None:
    """已读、发送等操作只使本机器人的查询失效。清库或认证切换时丢弃整个缓存。"""
    global _服务版本
    if not appid or len(_机器人版本) >= 消息列表缓存最大条目:
        _服务版本 = object()
        _机器人版本.clear()
    if appid:
        _机器人版本[appid] = object()
    for 键, 快照 in tuple(消息列表缓存.items()):
        if appid and 键[-1] != appid:
            continue
        if 仅保留行摘要 and 快照.行摘要:
            消息列表缓存[键] = _列表快照(0, None, 快照.标识, 快照.行摘要)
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


def _消息响应(正文: 消息正文, 标识: str = "") -> JSON结果:
    响应 = JSON结果(正文)
    if 标识:
        响应.headers["X-Mantou-Snapshot"] = 标识
    return 响应


class _查询繁忙(Exception):
    pass


def _合并消息查询(
    键: tuple[Any, ...],
    查询: Callable[[], Coroutine[Any, Any, _查询类型]],
) -> asyncio.Task[_查询类型]:
    """只合并同一代、同一作用域的在途查询；取消单个请求不影响其他等待者。"""
    任务 = 消息查询任务.get(键)
    if 任务 is not None and not 任务.done():
        _统计["shared_queries"] += 1
        return 任务
    # 同一请求的等待者仍可复用。限制不同游标和搜索词在慢库时滞留的任务数。
    if len(消息查询任务) >= 96:
        _统计["busy"] += 1
        raise _查询繁忙
    任务 = asyncio.create_task(查询(), name="控制台消息查询")
    消息查询任务[键] = 任务
    核心.控制台后台任务.add(任务)

    def 查询结束(已完成: asyncio.Task[Any]) -> None:
        if 消息查询任务.get(键) is 已完成:
            消息查询任务.pop(键, None)
        核心.控制台后台任务.discard(已完成)
        if not 已完成.cancelled() and (错误 := 已完成.exception()) is not None:
            核心.logger.debug("控制台消息查询失败：错误类型=%s", type(错误).__name__)

    任务.add_done_callback(查询结束)
    return 任务


def _生成列表快照(结果: dict[str, Any], 键: _列表键, 旧快照: _列表快照 | None) -> _列表快照:
    """整表按原逻辑校准。只有同一机器人的上一份完整列表可用作传输对照。"""
    appid = 键[-1]
    原文 = _编码消息响应(结果, appid)
    if 键[1:5] != ("snapshot", "", 1, 0):
        return _列表快照(time.monotonic(), 消息正文.创建(appid, 原文), "")
    标识 = hashlib.sha256(原文).hexdigest()
    if 旧快照 and 旧快照.标识 == 标识:
        正文 = 旧快照.正文 or 消息正文.创建(appid, 原文)
        return _列表快照(time.monotonic(), 正文, 标识, 旧快照.行摘要, 旧快照.对照标识, 旧快照.增量)
    正文 = 消息正文.创建(appid, 原文)
    会话 = 结果.get("chats") or []
    if (
        not 128 * 1024 <= len(原文) <= 消息列表缓存字节上限
        or 结果.get("has_more")
        or 结果.get("total") != len(会话)
    ):
        return _列表快照(time.monotonic(), 正文, 标识)

    # 摘要覆盖每一行的所有字段，不能只比较末条 ID。备注、未读和成员数也会独立变化。
    编码 = json.JSONEncoder(separators=(",", ":")).encode
    摘要 = [hashlib.sha256(编码(项).encode("ascii")).digest() for 项 in 会话]
    行摘要 = b"".join(摘要)
    if not 旧快照 or not 旧快照.行摘要:
        return _列表快照(time.monotonic(), 正文, 标识, 行摘要)
    旧值 = 旧快照.行摘要
    序号 = {旧值[i : i + 32]: i // 32 for i in range(0, len(旧值), 32)}
    # 结果始终按本次真实顺序给出，删除的会话不占位，新增/变更的会话携带完整对象。
    行 = [序号.get(指纹, 项) for 指纹, 项 in zip(摘要, 会话)]
    头 = {k: v for k, v in 结果.items() if k != "chats"}
    增量 = _编码消息响应({**头, "base_tag": 旧快照.标识, "chat_delta": 行}, 键[-1])
    if len(增量) >= len(原文) // 2:
        return _列表快照(time.monotonic(), 正文, 标识, 行摘要)
    return _列表快照(time.monotonic(), 正文, 标识, 行摘要, 旧快照.标识, 消息正文.创建(appid, 增量))


async def _刷新消息列表(键: _列表键, 版本: object) -> _列表快照:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    旧快照 = 消息列表缓存.get(键)

    def 查询() -> _列表快照:
        return _生成列表快照(消息记录.获取聊天列表(*键[1:]), 键, 旧快照)

    快照 = await 任务调度._执行消息查询("会话列表", 查询, 首屏=键[3] == 1 and 0 < 键[4] <= 50)
    if 版本 is not _查询版本(键[-1]) or 核心.控制台会话认证指纹 != 键[0] or len(键[1]) + len(键[2]) > 1024:
        return 快照
    # 按写入顺序淘汰。超大列表仍完整返回，但不挤掉其他机器人的缓存。
    消息列表缓存.pop(键, None)
    if 快照.字节数 <= 消息列表缓存字节上限:
        总大小 = 快照.字节数 + sum(项.字节数 for 项 in 消息列表缓存.values())
        while 消息列表缓存 and (len(消息列表缓存) >= 消息列表缓存最大条目 or 总大小 > 消息列表缓存字节上限):
            总大小 -= 消息列表缓存.pop(next(iter(消息列表缓存))).字节数
        消息列表缓存[键] = 快照
    return 快照


async def _处理消息聊天列表(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    if 核心.网页服务启动状态 is False:
        return 核心._控制台错误(503, "控制台服务暂不可用")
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
        return 核心._控制台错误(400, "会话参数无效")
    缓存键 = (核心.控制台会话认证指纹, 过滤, 搜索, max(1, 页码), 每页, appid)
    已有标识 = (数据 or {}).get("snapshot_tag")
    if not isinstance(已有标识, str) or not re.fullmatch(r"[0-9a-f]{64}", 已有标识):
        已有标识 = ""
    快照 = 消息列表缓存.get(缓存键)
    try:
        if 快照 is None or not 快照.正文 or time.monotonic() - 快照.时间 >= 消息列表缓存秒数:
            _统计["snapshot_misses"] += 1
            版本 = _查询版本(appid)
            任务 = _合并消息查询(("列表", 版本, 缓存键), lambda: _刷新消息列表(缓存键, 版本))
            # 首屏可沿用缓存并后台校准。已有列表的条件查询必须等新快照，不能凭过期结果判定未变化。
            if 快照 is None or not 快照.正文 or 已有标识 or time.monotonic() - 快照.时间 > 15:
                快照 = await asyncio.shield(任务)
        else:
            _统计["snapshot_hits"] += 1
        if 快照.标识 and 快照.标识 == 已有标识:
            return JSON结果({"ok": True, "appid": appid, "unchanged": True})
        用增量 = (数据 or {}).get("accept_delta") is True and 已有标识 and 已有标识 == 快照.对照标识
        正文 = 快照.增量 if 用增量 and 快照.增量 else 快照.正文
        if 正文 is None:
            raise ValueError("缺少列表正文")
        return _消息响应(正文, 快照.标识)
    except _查询繁忙:
        return 核心._控制台错误(503, "会话查询繁忙，请稍后重试")
    except Exception as exc:
        核心.logger.warning("帮助控制台消息列表读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "消息列表暂时不可用")


async def _合并查询消息历史(
    会话标识: str,
    类型: str,
    before_date: str,
    limit: int,
    before_id: int,
    appid: str = "",
    引用标识: str = "",
    after_id: int = 0,
    历史窗口: bool = False,
    *,
    before_message_id: str = "",
    after_message_id: str = "",
    仅撤回: bool = False,
    before_origin: str = "",
    before_order: int = 0,
) -> 消息正文 | None:
    """查询、媒体脱敏及编码只做一次；完成后不缓存历史。"""
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    键 = (
        "历史",
        核心.控制台会话认证指纹,
        _查询版本(appid),
        会话标识,
        类型,
        before_date,
        limit,
        before_id,
        appid,
        引用标识,
        after_id,
        历史窗口,
        before_message_id,
        after_message_id,
        仅撤回,
        before_origin,
        before_order,
    )

    def 查询() -> 消息正文 | None:
        if 历史窗口 or 仅撤回:
            结果 = 消息记录.获取引用定位历史(
                会话标识,
                类型,
                appid,
                limit,
                引用标识,
                before_id,
                after_id,
                before_message_id,
                after_message_id,
                **({"仅撤回": True} if 仅撤回 else {}),
            )
        else:
            结果 = 消息记录.获取消息历史(
                会话标识,
                类型,
                before_date,
                limit,
                before_id,
                appid,
                before_origin=before_origin,
                before_order=before_order,
            )
        if 结果 is None:
            return None
        for 消息项 in 结果.get("messages") or []:
            if isinstance(消息项, dict) and isinstance(消息项.get("media"), dict):
                from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档

                媒体 = 图床媒体归档.构造网页媒体字段(消息项["media"])
                消息项["media"] = 消息记录.清理网页媒体内部字段(媒体)
        return 消息正文.创建(appid, _编码消息响应(结果, appid))

    首屏 = not (历史窗口 or 仅撤回 or before_date or before_id or before_origin) and limit <= 16
    任务 = _合并消息查询(键, lambda: 任务调度._执行消息查询("聊天历史", 查询, 首屏=首屏))
    return await asyncio.shield(任务)


async def _处理消息历史(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    if 核心.网页服务启动状态 is False:
        return 核心._控制台错误(503, "控制台服务暂不可用")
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
            not appid
            or 历史窗口
            or 内存游标
            or before_date
            or 数据.get("before_id", 0) != 0
            or 数据.get("after_id", 0) != 0
            or not isinstance(before_origin, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", before_origin)
            or type(before_order) is not int
            or not 0 < before_order < 2**63
        ):
            return 核心._控制台错误(400, "会话参数无效")
    if 内存游标:
        if (not 明确请求窗口 and not 仅撤回) or not appid or len(内存游标) != 1 or before_date:
            return 核心._控制台错误(400, "会话参数无效")
        游标 = (数据 or {})[next(iter(内存游标))]
        if (
            not isinstance(游标, str)
            or not 1 <= len(游标) <= 512
            or not 游标.strip()
            or any(ord(字符) < 32 or 127 <= ord(字符) <= 159 or 0xD800 <= ord(字符) <= 0xDFFF for 字符 in 游标)
        ):
            return 核心._控制台错误(400, "会话参数无效")
    try:
        before_id = max(0, int((数据 or {}).get("before_id") or 0))
    except (TypeError, ValueError):
        before_id = 0
    try:
        after_id = max(0, int((数据 or {}).get("after_id") or 0))
    except (TypeError, ValueError):
        return 核心._控制台错误(400, "会话参数无效")
    try:
        limit = max(1, min(100, int((数据 or {}).get("limit") or 100)))
    except (TypeError, ValueError):
        limit = 100
    if (
        not 会话标识
        or len(会话标识) > 200
        or 类型 not in {"group", "user"}
        or (appid and not re.fullmatch(r"[0-9]{4,32}", appid))
    ):
        return 核心._控制台错误(400, "会话参数无效")
    游标个数 = sum(map(bool, (引用标识, before_id, after_id, before_message_id, after_message_id)))
    if (
        (仅撤回 and (not appid or 引用标识 or before_date or 游标个数 > 1))
        or (
            not 仅撤回
            and 历史窗口
            and (
                类型 not in {"group", "user"}
                or len(appid) > 64
                or len(引用标识) > 512
                or any(ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 引用标识)
                or 游标个数 != 1
            )
        )
        or (after_id and not 历史窗口)
    ):
        return 核心._控制台错误(400, "会话参数无效")
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        正文 = await _合并查询消息历史(
            会话标识,
            类型,
            before_date,
            limit,
            before_id,
            appid,
            引用标识,
            after_id,
            历史窗口,
            before_message_id=before_message_id,
            after_message_id=after_message_id,
            仅撤回=仅撤回,
            before_origin=before_origin,
            before_order=before_order,
        )
        if 正文 is None:
            return 核心._控制台错误(404, "原消息未保存或已删除")
        try:
            消息记录.安排待处理群信息刷新()
        except Exception:
            pass
        return _消息响应(正文)
    except _查询繁忙:
        return 核心._控制台错误(503, "历史查询繁忙，请稍后重试")
    except Exception as exc:
        核心.logger.warning("帮助控制台消息历史读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "消息历史暂时不可用")
