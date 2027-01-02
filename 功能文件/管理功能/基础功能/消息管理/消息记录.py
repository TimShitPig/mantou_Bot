from __future__ import annotations

import asyncio
import ast
import base64
import copy
import contextvars
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from functools import partial
import hashlib
import html
import json
import os
import random
import re
import secrets
import threading
import time
import unicodedata
from datetime import datetime as _日期类
from datetime import timedelta as _时间差
from datetime import timezone as _时区类
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote as _网址编码
from urllib.parse import urlsplit as _解析网址

from 功能文件.管理功能.基础功能.消息管理 import 实时事件
from 功能文件.管理功能.基础功能.消息管理.消息状态缓存 import 接管状态表

try:
    import aiohttp
    from aiohttp import ClientSession, ClientTimeout
except Exception:
    aiohttp = None
    ClientSession = None
    ClientTimeout = None

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)

try:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录存储

    _消息存储 = 消息记录存储
except Exception as 导入异常:
    _消息存储 = None
    logger.warning("消息记录存储模块加载失败：错误类型=%s", type(导入异常).__name__)

from 功能文件.管理功能.基础功能.消息管理.消息工具 import 是本地系统消息
from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import (
    QQ官方重试策略, 获取QQ官方异常说明, 获取QQ已受理消息说明, 提取QQ官方错误字段,
)
from 功能文件.管理功能.基础功能.QQ官方 import QQ官方频率限制
from 功能文件.管理功能.基础功能.QQ官方.QQ官方资料通道 import Route, 群资料路由, 获取QQ认证通道
from 功能文件.管理功能.基础功能.QQ官方.QQ官方频率限制 import QQ官方限流错误
from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取QQ客户端认证AppID

from 功能文件.管理功能.基础功能.QQ官方.QQ官方消息发送 import (
    主动消息权限被拒绝, 被动回复已过期, 被动回复ID无效, 获取QQ认证状态, QQ退避等待, QQ调用时限,
    提交QQ消息, 单次上传QQ媒体, QQ消息错误分类, QQ发送结果未知,
)

消息记录版本 = 1
# 以下仅限制内存热点缓存；MySQL 历史不按数量/时间自动删除。
缓存最大会话数 = 200
每会话缓存消息数 = 500
内存消息缓存上限 = 10000
# 后台按群串行更新。各端点的实际发送额度统一由 QQ官方频率限制 管理。
群信息刷新间隔秒 = 60 * 60
群信息限流冷却秒 = 30 * 60
群信息默认失败冷却秒 = 60 * 60
群信息认证失败冷却秒 = 60
群身份短暂失败冷却秒 = 3
群信息请求间隔秒 = 3.0
群信息人工最短间隔秒 = 60
群信息轮询检查间隔秒 = 60.0
群机器人状态命名空间 = "qq_group_membership"


def _群成员状态键(数据库键: str, 应用: str, 群: str, 成员: str) -> bytes:
    身份 = json.dumps((数据库键, 应用, 群, 成员), separators=(",", ":"))
    return hashlib.sha256(身份.encode()).digest()


def _压缩群成员状态(旧表: Any) -> Any:
    # 热升级一次性接管旧四元键，保留每个身份的版本，迟到的退群快照不能覆盖新活动。
    if not isinstance(旧表, dict) or not 旧表 or isinstance(next(iter(旧表)), bytes):
        return 旧表
    return {_群成员状态键(*键): 状态 if 状态["member_removed"] else 状态["member_state_version"]
            for 键, 状态 in 旧表.items()}


_群成员移除状态缓存 = 接管状态表(_压缩群成员状态(globals().get("_群成员移除状态缓存", {})), 16384)
_按类型撤回待同步: dict[str, dict[tuple[str, str, str, str], float]] = globals().get("_按类型撤回待同步") or {
    "group": globals().get("_群消息撤回待同步") or {}, "user": {},
}
群资源失效移除来源 = "resource_unavailable_11255_40011028"
群非成员移除来源 = "bot_not_member_11293_40011026"
# 实际发送额度统一由 QQ官方频率限制 统计，核心和插件不再各算一份。
_用户资料端点 = "/v2/users/{user_openid}/info"
_私聊官方资料缓存: dict[tuple[str, str], dict[str, Any]] = globals().get("_私聊官方资料缓存", {})
好友关系状态命名空间 = "qq_friend_membership"
好友关系缓存: dict[tuple[str, str], dict[str, Any]] = globals().get("好友关系缓存") or {}
_好友事件待恢复: list[tuple[Any, Any, str]] = globals().get("_好友事件待恢复") or []
_新好友资料任务: dict[tuple[str, str], asyncio.Task[None]] = globals().get("_新好友资料任务", {})
# 官方 bot_state 限制为 30 QPM；半小时复核一次，避免已退出群长期显示为正常。
群机器人状态缓存有效期秒 = 30 * 60
未读状态命名空间 = "msg_console_unread"
当前插件上下文: Any = globals().get("当前插件上下文")
当前插件配置: Any = globals().get("当前插件配置")
自己发送消息ID: dict[tuple[str, str], float] = globals().get("自己发送消息ID") or {}
消息缓存: dict[str, dict[str, Any]] = globals().get("消息缓存") or {}
作用域消息缓存: dict[tuple[str, str, str], dict[str, Any]] = globals().get("作用域消息缓存") or {}
群信息缓存: dict[str, dict[str, Any]] = globals().get("群信息缓存") or {}
群信息作用域缓存: dict[str, dict[str, Any]] = globals().get("群信息作用域缓存") or {}
群机器人状态缓存: dict[str, dict[str, Any]] = globals().get("群机器人状态缓存") or {}
群机器人状态代次: dict[str, int] = globals().get("群机器人状态代次") or {}
群信息查询代次: dict[str, int] = globals().get("群信息查询代次") or {}
# 手动删除会话只停止资料查询，不伪造 QQ 成员状态；热重载沿用删除边界。
_已删除群会话: set[tuple[str, str]] = globals().get("_已删除群会话") or set()
_群资料GET任务: set[asyncio.Task[Any]] = globals().get("_群资料GET任务") or set()
群禁言状态缓存: dict[tuple[str, str], dict[str, Any]] = globals().get("群禁言状态缓存") or {}
群禁言状态缓存有效期秒 = 30
群禁言状态失败冷却秒 = 60
_群禁言状态请求锁表: dict[tuple[str, str], dict[str, Any]] = globals().get("_群禁言状态请求锁表") or {}
_群禁言状态请求锁上限 = 512
_群禁言溢出请求锁 = globals().get("_群禁言溢出请求锁") or {"lock": asyncio.Lock(), "users": 0}
_群禁言状态代次: dict[tuple[str, str], int] = globals().get("_群禁言状态代次") or {}
_群禁言群代次: dict[str, int] = globals().get("_群禁言群代次") or {}
群成员人数事件锁 = globals().get("群成员人数事件锁") or threading.Lock()
群成员人数事件缓存: dict[str, float] = globals().get("群成员人数事件缓存") or {}
群成员人数事件缓存上限 = 4096
已撤回消息待同步: dict[tuple[str, str], float] = globals().get("已撤回消息待同步") or {}
群信息待刷新: set[str | tuple[str, str]] = globals().get("群信息待刷新") or set()
_群信息刷新锁 = globals().get("_群信息刷新锁") or asyncio.Lock()
_群信息刷新任务: asyncio.Task[Any] | None = globals().get("_群信息刷新任务")
_群信息轮询任务: asyncio.Task[Any] | None = globals().get("_群信息轮询任务")
_数据库写入锁 = globals().get("_数据库写入锁") or asyncio.Lock()
_元数据写入锁 = globals().get("_元数据写入锁") or threading.RLock()
_后台写入任务: set[asyncio.Task[Any]] = globals().get("_后台写入任务") or set()
_消息记录执行器: ThreadPoolExecutor | None = globals().get("_消息记录执行器")
_消息记录执行器锁 = threading.Lock()
_图床数据库执行器: ThreadPoolExecutor | None = globals().get("_图床数据库执行器")
_图床数据库执行器锁 = globals().get("_图床数据库执行器锁") or threading.Lock()
_未读待写 = 接管状态表(globals().get("_未读待写"), 4096, globals().get("_消息数据库恢复键", ""))
_消息持久化队列上限 = 50000
_消息持久化项目类型 = ("message", "user_profile", "member_link", "unread", "friend_state", "group_member_state")
_消息持久化批量大小 = 200
_消息持久化聚合秒数 = 0.05
_消息持久化最大重试次数 = 3
_消息持久化重试等待秒 = 0.5
_消息持久化队列: asyncio.Queue[tuple[str, Any]] = (
    globals().get("_消息持久化队列") or asyncio.Queue(maxsize=_消息持久化队列上限)
)
_消息持久化任务: asyncio.Task[Any] | None = globals().get("_消息持久化任务")
_消息持久化接收入队 = globals().get("_消息持久化接收入队", True)
_消息持久化溢出数 = int(globals().get("_消息持久化溢出数", 0) or 0)
_消息持久化失败批次: list[tuple[str, Any]] = list(
    globals().get("_消息持久化失败批次") or []
)
_消息持久化失败重试次数 = int(globals().get("_消息持久化失败重试次数", 0) or 0)
_消息持久化失败重试最大等待秒 = 30.0
机器人资料缓存: dict[str, tuple[float, dict[str, str]]] = (
    globals().get("机器人资料缓存") or {}
    if globals().get("机器人资料缓存版本") == 2 else {}
)
机器人资料缓存版本 = 2
_机器人消息统计缓存: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = globals().get("_机器人消息统计缓存") or {}
_机器人消息统计任务: dict[tuple[Any, ...], asyncio.Task[Any]] = globals().get("_机器人消息统计任务") or {}
机器人资料缓存秒数 = 6 * 60 * 60
机器人资料失败冷却: dict[str, float] = globals().get("机器人资料失败冷却") or {}
机器人资料请求锁: dict[str, asyncio.Lock] = globals().get("机器人资料请求锁") or {}
_机器人资料请求信号量 = globals().get("_机器人资料请求信号量") or asyncio.Semaphore(2)
_消息数据库维护任务: asyncio.Task[Any] | None = globals().get("_消息数据库维护任务")
_消息资料回填任务: asyncio.Task[Any] | None = globals().get("_消息资料回填任务")
_消息数据库恢复任务: asyncio.Task[Any] | None = globals().get("_消息数据库恢复任务")
_消息数据库恢复键 = str(globals().get("_消息数据库恢复键", ""))
_消息数据库恢复完成键 = str(globals().get("_消息数据库恢复完成键", ""))
_消息数据库恢复失败冷却 = float(globals().get("_消息数据库恢复失败冷却", 0.0))
_消息数据库恢复接收启动 = globals().get("_消息数据库恢复接收启动", True)
_消息缓存总数缓存 = int(globals().get("_消息缓存总数缓存", 0) or 0)
_消息缓存总数检查时间 = float(globals().get("_消息缓存总数检查时间", 0.0) or 0.0)
_消息缓存总数检查间隔 = 0.5
_消息数据库配置缓存: bool | None = globals().get("_消息数据库配置缓存")
_消息数据库配置缓存时间 = float(
    globals().get("_消息数据库配置缓存时间", 0.0) or 0.0
)
_消息数据库配置缓存间隔 = 2.0
_消息接收队列上限 = 4096
_消息接收队列: asyncio.Queue[tuple[Any, Any, str]] = (
    globals().get("_消息接收队列") or asyncio.Queue(maxsize=_消息接收队列上限)
)
_消息接收任务: asyncio.Task[Any] | None = globals().get("_消息接收任务")
_消息接收入队 = globals().get("_消息接收入队", True)
_消息接收溢出数 = int(globals().get("_消息接收溢出数", 0) or 0)
# 首次升级前的未分区订阅由旧 HTTP 服务停止流程注销，不再接收新事件。
globals().pop("_消息事件订阅", None)
成员资料缓存: dict[str, dict[str, dict[str, Any]]] = globals().get("成员资料缓存") or {}
成员资料每会话上限 = 2000
成员资料总上限 = 20000
发送序号 = globals().get("发送序号") or 0
_聊天记录接收来源 = globals().get("_聊天记录接收来源") or secrets.token_hex(16)
_聊天记录接收序号 = int(globals().get("_聊天记录接收序号") or 0)
_聊天记录清理代次: dict[tuple[str, str, str], int] = globals().get("_聊天记录清理代次") or {}
_聊天记录内存清理边界: dict[tuple[str, str, str], dict[str, Any]] = globals().get("_聊天记录内存清理边界") or {}
_聊天记录清理序号 = int(globals().get("_聊天记录清理序号") or 0)
_聊天记录清理锁 = globals().get("_聊天记录清理锁") or asyncio.Lock()
_挂钩已安装 = globals().get("_挂钩已安装", False)
_消息事件挂钩版本 = int(globals().get("_消息事件挂钩版本", 0) or 0)
_消息撤回事件挂钩版本 = int(globals().get("_消息撤回事件挂钩版本", 0) or 0)
_发送挂钩已安装 = globals().get("_发送挂钩已安装", False)
主动消息权限缓存: dict[tuple[str, str, str], tuple[str, float]] = (
    globals().get("主动消息权限缓存") or {}
    if globals().get("主动消息权限缓存版本") == 3 else {}
)
主动消息权限缓存版本 = 3
主动消息权限缓存有效期秒 = 30 * 60

_OPENID规则 = re.compile(r"^[A-Za-z0-9_-]{5,128}$")
_提及规则 = re.compile(r"<@!?([A-Za-z0-9_-]{5,128})>")
_媒体占位规则 = re.compile(
    r"\[(图片|语音|视频|文件|媒体|media)]\s*((?:https?:)?//[^\s<>]+)",
    re.IGNORECASE,
)

# QQ 官方消息链在图片组件前后可能写入 U+FFFC 和 OBJ:n 对象标记。
# 这些标记不是用户正文，必须在保存和展示前拆成图片两侧的文字。
_图片对象标记规则 = re.compile(r"\[?\s*OBJ\s*:\s*\d+\s*\]?", re.IGNORECASE)


def _拆分图片两侧文字(
    内容: Any,
    图片占位标记: Any = "\ufffc",
) -> tuple[str, str, bool]:
    """从消息文本中拆出图片前文、后文，并移除 QQ 对象标记。"""
    原文 = str(内容 or "")
    占位 = str(图片占位标记 or "\ufffc")
    if not 原文 or not 占位 or 占位 not in 原文:
        return 原文.strip(), "", False
    try:
        规则 = re.compile(
            re.escape(占位)
            + r"\s*(?:\[?\s*OBJ\s*:\s*\d+\s*\]?)?",
            re.IGNORECASE,
        )
        匹配 = 规则.search(原文)
    except (TypeError, re.error):
        匹配 = None
    if not 匹配:
        return 原文.strip(), "", False
    前文 = 原文[: 匹配.start()].strip()
    后文 = 原文[匹配.end() :].strip()
    # 兼容对象标记与占位符之间存在换行/括号的旧记录。
    后文 = _图片对象标记规则.sub("", 后文, count=1).strip()
    return 前文, 后文, True


def _媒体文字去占位(
    内容: Any,
    图片占位标记: Any = "\ufffc",
) -> str:
    """返回不含图片占位符和 OBJ 标记的正文，用于历史记录和引用。"""
    前文, 后文, 已拆分 = _拆分图片两侧文字(内容, 图片占位标记)
    if not 已拆分:
        return str(内容 or "").strip()
    return f"{前文}{后文}".strip()


def _补充媒体文字位置(
    媒体: dict[str, Any] | None,
    内容: Any,
    图片占位标记: Any = "\ufffc",
) -> dict[str, Any] | None:
    """把消息文本中的图片两侧文字并入媒体记录，兼容旧数据库行。"""
    if not isinstance(媒体, dict):
        return 媒体
    前文, 后文, 已拆分 = _拆分图片两侧文字(内容, 图片占位标记)
    if not 已拆分:
        return 媒体
    结果 = dict(媒体)
    结果["before_text"] = 前文
    结果["after_text"] = 后文
    结果["text"] = f"{前文}{后文}".strip()
    return 结果


_附件标签规则 = re.compile(
    r'<attachmentType\s*=\s*"(?P<type>[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+)"\s*,\s*'
    r'attachmentIndex\s*=\s*(?P<index>0|[1-9][0-9]{0,4})\s*,\s*'
    r'description\s*=\s*"[A-Za-z0-9+/=_-]{0,8192}"\s*>'
)


def _匹配附件标签(内容: str, 项目列表: list[dict[str, Any]]) -> list[tuple[Any, int]]:
    """标签必须指向现有同类型媒体；不猜附件、不解码 description 为正文。"""
    if not isinstance(内容, str) or "<attachmentType" not in 内容:
        return []
    类别 = {
        "图片": "image", "image": "image", "img": "image",
        "视频": "video", "video": "video",
        "语音": "audio", "音频": "audio", "audio": "audio", "voice": "audio", "record": "audio",
        "文件": "application", "file": "application",
    }
    结果: list[tuple[Any, int]] = []
    for 匹配 in _附件标签规则.finditer(内容):
        索引 = int(匹配.group("index"))
        if 索引 >= len(项目列表) or not isinstance(项目列表[索引], dict):
            continue
        项 = 项目列表[索引]
        标签类型 = 匹配.group("type").lower()
        内容类型 = str(项.get("content_type") or 项.get("mime_type") or "").split(";", 1)[0].strip().lower()
        媒体类别 = 类别.get(str(项.get("type") or 项.get("media_type") or "").lower())
        if "/" in 内容类型:
            类型匹配 = 内容类型 == 标签类型
        else:
            类型匹配 = bool(媒体类别 and 标签类型.split("/", 1)[0] == 媒体类别)
        if 类型匹配:
            结果.append((匹配, 索引))
    return 结果


def _附件标签项目列表(媒体: Any) -> list[dict[str, Any]]:
    if isinstance(媒体, dict) and isinstance(媒体.get("items"), list):
        if any(not isinstance(项, dict) for 项 in 媒体["items"]):
            # 不使用过滤后的列表猜原始 attachmentIndex。
            return []
    return _媒体项目列表(媒体)


def _清理附件标签文字(内容: str, 媒体: Any) -> str:
    结果 = 内容
    for 匹配, _ in reversed(_匹配附件标签(内容, _附件标签项目列表(媒体))):
        结果 = 结果[:匹配.start()] + 结果[匹配.end():]
    return 结果


def _清理媒体附件标签字段(媒体: dict[str, Any]) -> dict[str, Any]:
    """兼容正文已更新、派生文字仍是旧值的历史行；只复制变更的展示字段。"""
    结果 = 媒体
    for 字段 in ("text", "before_text", "after_text"):
        原值 = 媒体.get(字段)
        if not isinstance(原值, str):
            continue
        新值 = _清理附件标签文字(原值, 媒体)
        if 新值 != 原值:
            if 结果 is 媒体:
                结果 = dict(媒体)
            结果[字段] = 新值
    分段 = 媒体.get("text_segments")
    if isinstance(分段, list):
        新分段 = []
        for 段 in 分段:
            if isinstance(段, dict) and isinstance(段.get("text"), str):
                新文 = _清理附件标签文字(段["text"], 媒体)
                if 新文 != 段["text"]:
                    段 = {**段, "text": 新文}
            新分段.append(段)
        if 新分段 != 分段:
            if 结果 is 媒体:
                结果 = dict(媒体)
            结果["text_segments"] = 新分段
    return 结果


def _补充Markdown图片位置(媒体: dict[str, Any], 内容: str) -> dict[str, Any]:
    """按原媒体索引消费 Markdown 与官方附件位置标签，保留图文顺序。"""
    项目 = _媒体项目列表(媒体)
    可用: dict[str, list[int]] = {}
    for 索引, 图片 in enumerate(项目):
        类型 = str(图片.get("type") or 图片.get("media_type") or "").lower()
        if 类型 not in {"图片", "image", "img"} and not str(图片.get("content_type") or "").startswith("image/"):
            continue
        地址 = _清理媒体地址(图片.get("src") or 图片.get("url") or 图片.get("download_url"))
        if 地址:
            可用.setdefault(地址, []).append(索引)
    附件标签 = _匹配附件标签(内容, _附件标签项目列表(媒体))
    位置 = [(匹配.start(), 匹配.end(), 索引) for 匹配, 索引 in 附件标签]
    分段: list[dict[str, Any]] = []
    已用: set[int] = {索引 for _, 索引 in 附件标签}
    for 匹配 in re.finditer(r"!\[[^\]\n]*\]\((https?://[^\s)]+)\)", 内容, re.IGNORECASE):
        候选 = 可用.get(_清理媒体地址(匹配.group(1))) or []
        # 同一媒体标记重复出现可复用索引；重复附件有独立索引时依次对应。
        索引 = next((值 for 值 in 候选 if 值 not in 已用), 候选[0] if 候选 else None)
        if 索引 is None:
            continue
        位置.append((匹配.start(), 匹配.end(), 索引))
        已用.add(索引)
    if not 位置:
        return _清理媒体附件标签字段(媒体)
    起点 = 0
    for 开始, 结束, 索引 in sorted(位置):
        if 开始 < 起点:
            continue
        if 开始 > 起点:
            分段.append({"text": 内容[起点:开始]})
        分段.append({"media_index": 索引})
        起点 = 结束
    if 起点 < len(内容):
        分段.append({"text": 内容[起点:]})
    # 未嵌入正文的其它附件仍需显示，不因首图而遗漏。
    分段.extend({"media_index": 索引} for 索引 in range(len(项目)) if 索引 not in 已用)
    结果 = dict(媒体)
    结果["text_segments"] = 分段
    结果["text"] = "".join(项.get("text", "") for 项 in 分段).strip()
    return _清理媒体附件标签字段(结果)


def _归一化记录媒体文字(记录: dict[str, Any]) -> None:
    """为历史媒体补齐图片两侧文字，并清掉正文中的对象占位标记。"""
    if not isinstance(记录, dict) or not isinstance(记录.get("media"), dict):
        return
    内容 = str(记录.get("content") or "")
    媒体 = _补充Markdown图片位置(_补充媒体文字位置(记录["media"], 内容), 内容)
    if 媒体 is not 记录["media"]:
        记录["media"] = 媒体
    显示正文 = _清理附件标签文字(内容, 媒体)
    if _拆分图片两侧文字(显示正文)[2]:
        显示正文 = _媒体文字去占位(显示正文)
    if 显示正文 != 内容:
        记录["content"] = 显示正文.strip()
    _去除图片表情描述(记录)


_QQ图片域名片段 = (
    "multimedia.nt.qq.com.cn",
    "qqbot.ugcimg.cn",
    "gchat.qpic.cn",
)
_QQ图片域名 = re.compile(
    r'''(?:(?:https?:)?//)?(?:[A-Za-z0-9-]+\.)*(?:multimedia\.nt\.qq\.com\.cn|qqbot\.ugcimg\.cn|gchat\.qpic\.cn)(?:[/?#][^\s<>"']*)?''',
    re.IGNORECASE,
)
_显示时区 = _时区类(_时间差(hours=8))


def _读取字段(对象: Any, 字段名: str, 默认值: Any = None) -> Any:
    if isinstance(对象, dict):
        return 对象.get(字段名, 默认值)
    return getattr(对象, 字段名, 默认值)


def _提取作者机器人状态(消息: Any) -> bool | None:
    """只读当前消息作者的官方布尔标记，不读取提及、引用或昵称。"""
    if isinstance(消息, (str, bytes)):
        消息 = _解析消息结构(消息)
    if 消息 is None:
        return None
    原始 = _读取字段(消息, "raw_data")
    # SDK 对象可能给缺失的 bot 填默认值；其原始官方负载优先。
    首项 = (消息, 原始) if isinstance(消息, dict) else (原始, 消息)
    for 包装 in (
        *首项, _读取字段(原始, "d"), _读取字段(消息, "d"),
        _读取字段(消息, "data"), _读取字段(消息, "payload"), _读取字段(消息, "message"),
    ):
        值 = _读取字段(_读取字段(包装, "author"), "bot")
        if isinstance(值, bool):
            return 值
    return None


def _补充记录机器人状态(记录: dict[str, Any], 原始消息: Any = None) -> bool | None:
    """保留未知状态；本机器人可信发送来源与对方机器人身份分别处理。"""
    来源 = str(记录.get("source") or "")
    if 来源.startswith("bot_") or 来源 == "web_panel":
        状态 = True
    else:
        状态 = 记录.get("is_bot")
        if not isinstance(状态, bool):
            状态 = _提取作者机器人状态(
                原始消息 if 原始消息 is not None else 记录.get("raw_message")
            )
    记录["is_bot"] = 状态
    return 状态


def _主动消息权限键(
    会话标识: str, 会话类型: str = "", appid: str = ""
) -> tuple[str, str, str] | None:
    appid = str(appid or "").strip()
    会话标识 = str(会话标识 or "").strip()
    if not 会话标识 or not re.fullmatch(r"[0-9]{4,32}", appid):
        return None
    类型 = "user" if str(会话类型 or "").strip().lower() == "user" else "group"
    return appid, 类型, 会话标识


_下次消息标识清理 = 0.0


def _清理过期消息标识() -> None:
    """所有发送路径共用清理时钟，不依赖同一会话再次访问。"""
    global _下次消息标识清理
    当前 = time.monotonic()
    if 当前 < _下次消息标识清理:
        return
    _下次消息标识清理 = 当前 + 60
    现在 = time.time()
    for 键, 时间 in list(自己发送消息ID.items()):
        if 现在 - 时间 > 300 and 自己发送消息ID.get(键) == 时间:
            自己发送消息ID.pop(键, None)
    for 键, 项 in list(主动消息权限缓存.items()):
        if 现在 - 项[1] >= 主动消息权限缓存有效期秒 and 主动消息权限缓存.get(键) == 项:
            主动消息权限缓存.pop(键, None)


def _记录自己发送消息(会话标识: str, 类型: str, appid: str, 消息ID: str) -> None:
    _清理过期消息标识()
    自己发送消息ID[(_会话作用域键(会话标识, 类型, appid), str(消息ID))] = time.time()


def 记录主动消息权限(会话标识: str, 会话类型: str, 允许: bool, appid: str = "") -> None:
    """按认证 AppID 记录主动消息结果，不复用其他机器人的权限。"""
    键 = _主动消息权限键(会话标识, 会话类型, appid)
    if 键 is None:
        return
    _清理过期消息标识()
    主动消息权限缓存[键] = ("allowed" if 允许 else "denied", time.time())


def 主动消息是否允许(会话标识: str, 会话类型: str, appid: str = "") -> bool | None:
    """返回已知主动消息权限；未知时返回 None。

    已移除或明确禁止的群仍禁止发送；未过期的发送拒绝不能被复用的
    允许快照覆盖。新的明确允许只由实际群状态请求或发送成功发布。
    """
    键 = _主动消息权限键(会话标识, 会话类型, appid)
    if 键 is None:
        return None
    appid, 会话类型, 会话标识 = 键
    项 = 主动消息权限缓存.get(键)
    if 项 and time.time() - float(项[1] or 0) >= 主动消息权限缓存有效期秒:
        主动消息权限缓存.pop(键, None)
        项 = None
    if 会话类型 == "group":
        读取状态 = globals().get("_读取群机器人状态")
        if callable(读取状态):
            try:
                状态 = 读取状态(会话标识, appid)
            except Exception:
                状态 = {}
            if isinstance(状态, dict):
                if str(状态.get("status") or "").strip().lower() == "removed":
                    return False
                明确权限 = 状态.get("allow_proactive_msg")
                if 明确权限 is False:
                    return False
                if 明确权限 is True:
                    return not (项 and 项[0] == "denied")
    if not 项:
        return None
    return 项[0] == "allowed"


def 清除主动消息权限(会话标识: str, 会话类型: str = "", appid: str = "") -> None:
    """收到新消息后清除旧的拒绝结果，允许下一次重新探测。"""
    主动消息权限缓存.pop(_主动消息权限键(会话标识, 会话类型, appid), None)


def 主动消息无权限(异常: Any) -> bool:
    """仅明确的官方主动权限码可写入拒绝缓存，不按笼统失败文字猜测。"""
    return 主动消息权限被拒绝(异常)


def 被动消息ID已过期(异常: Any) -> bool:
    """内容违规、频控及事件编号错误不得触发主动重发。"""
    return 被动回复已过期(异常)


def _转数字时间戳(时间戳: Any) -> int | None:
    """把数字秒、ISO 字符串或 datetime 统一转成秒级数字时间戳。"""
    if 时间戳 is None or 时间戳 == "":
        return None
    if isinstance(时间戳, (int, float)):
        try:
            数值 = int(时间戳)
        except (TypeError, ValueError, OverflowError):
            return None
        if 数值 <= 0:
            return None
        if 数值 > 10**12:
            数值 //= 1000
        return 数值
    if hasattr(时间戳, "timestamp"):
        try:
            日期值 = 时间戳
            if getattr(日期值, "tzinfo", None) is None:
                日期值 = 日期值.replace(tzinfo=_显示时区)
            return int(日期值.timestamp())
        except Exception:
            return None
    文本 = str(时间戳).strip()
    if not 文本:
        return None
    try:
        if len(文本) >= 10 and 文本[4] == "-" and 文本[7] == "-":
            解析 = _日期类.fromisoformat(文本.replace("Z", "+00:00"))
            if 解析.tzinfo is None:
                # 数据库存储的无时区文本统一视为控制台显示时区，而不是服务器系统时区。
                解析 = 解析.replace(tzinfo=_显示时区)
            return int(解析.timestamp())
    except (ValueError, TypeError, OverflowError):
        pass
    try:
        数值 = int(float(文本))
        if 数值 > 0:
            return 数值
    except (TypeError, ValueError):
        pass
    return None


def _格式化时间戳(时间戳: Any) -> str:
    数值 = _转数字时间戳(时间戳)
    if 数值 is None:
        return ""
    try:
        return _日期类.fromtimestamp(数值, _显示时区).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError, OSError):
        return ""


def _提取发送响应字段(响应: Any, *字段名: str) -> Any:
    """兼容 qq-botpy 的对象、字典及嵌套 data 响应。"""
    候选 = [响应]
    if isinstance(响应, dict):
        候选.append(响应.get("data"))
    else:
        候选.append(getattr(响应, "data", None))
    for 对象 in 候选:
        if 对象 is None:
            continue
        for 名称 in 字段名:
            值 = 对象.get(名称) if isinstance(对象, dict) else getattr(对象, 名称, None)
            if 值 not in (None, ""):
                return 值
    return None


def _提取发送响应消息ID(响应: Any) -> str:
    return _规范消息ID(_提取发送响应字段(响应, "id", "message_id"))


def _提取发送响应时间(响应: Any) -> int | None:
    return _转数字时间戳(
        _提取发送响应字段(响应, "timestamp", "time", "created_at")
    )


def _提取发送响应REFIDX(响应: Any) -> str:
    """读取 QQ 官方发送响应中的 ext_info.ref_idx，用于引用机器人消息。"""
    扩展 = _提取发送响应字段(响应, "ext_info")
    return str(_读取字段(扩展, "ref_idx") or _读取字段(扩展, "refidx") or "").strip()


def _提取原始消息时间(原始消息: Any) -> Any:
    """从历史消息的 JSON/字典文本取出 QQ 官方原始 timestamp。"""
    数据 = 原始消息
    if isinstance(数据, str):
        文本 = 数据.strip()
        if not 文本:
            return None
        for 解析器 in (json.loads, ast.literal_eval):
            try:
                候选 = 解析器(文本)
                if isinstance(候选, dict):
                    数据 = 候选
                    break
            except Exception:
                continue
        # 会话列表只读取原始消息尾部摘要；摘要不是完整 JSON 时，
        # 直接从 timestamp/time/created_at 字段提取值，继续修正旧记录时区。
        if isinstance(数据, str):
            匹配 = re.search(
                r"(?:['\"])?(?:timestamp|time|created_at)(?:['\"])?\s*:\s*"
                r"(?:['\"]([^'\"]+)['\"]|([^,}\s]+))",
                文本,
                re.IGNORECASE,
            )
            if 匹配:
                return 匹配.group(1) or 匹配.group(2)
    if not isinstance(数据, dict):
        return None
    for 字段 in ("timestamp", "time", "created_at"):
        值 = 数据.get(字段)
        if 值 not in (None, ""):
            return 值
    return None


def _规范化历史消息(记录: dict[str, Any]) -> dict[str, Any]:
    """修复旧记录的时区和来源标记，保证历史排序与新消息一致。"""
    if isinstance(记录, dict):
        记录["message_id"] = _规范消息ID(记录.get("message_id"))
    来源 = str(记录.get("source") or "")
    if 来源.startswith("bot_") or 来源 == "web_panel":
        记录["is_self"] = True
        if not str(记录.get("nickname") or "").strip():
            记录["nickname"] = "机器人" if 来源.startswith("bot_") else "我"
    原始消息 = _解析消息结构(记录.get("raw_message"))
    键盘按钮 = 提取消息键盘按钮(记录.get("keyboard_buttons") or 原始消息)
    if 键盘按钮:
        记录["keyboard_buttons"] = 键盘按钮
    if str(记录.get("chat_type") or "group") == "group" and not _规范QQ群成员角色(记录.get("member_role")):
        角色 = _提取QQ群消息作者角色(原始消息)
        if 角色:
            记录["member_role"] = 角色
    _补充记录机器人状态(记录, 原始消息)
    _补充记录昵称状态(记录, 原始消息)
    _更新消息提及资料(记录, 原始消息 or 记录.get("raw_message"))
    _补充记录引用索引(记录, 原始消息)
    会话标识 = str(记录.get("_session") or "").strip()
    作者标识 = str(记录.get("user_id") or "").strip()
    作者昵称 = str(记录.get("nickname") or "").strip()
    作者头像 = str(记录.get("avatar") or "").strip() or _提取成员头像(原始消息 or 记录.get("raw_message"))
    if 作者头像:
        记录["avatar"] = 作者头像
    if (
        会话标识
        and 作者标识
        and (
            (作者昵称 and 作者昵称 not in {"未知用户", "未知"})
            or bool(作者头像)
            or isinstance(记录.get("is_bot"), bool)
        )
    ):
        _记录成员资料(
            会话标识,
            作者标识,
            作者昵称,
            记录.get("is_bot"),
            头像=作者头像,
            回填系统消息=False,
            appid=str(记录.get("appid") or ""),
        )
    原始时间 = _转数字时间戳(_提取原始消息时间(记录.get("raw_message")))
    try:
        记录时间 = int(记录.get("ts") or 0)
    except (TypeError, ValueError):
        记录时间 = 0
    标准时间 = 原始时间 or 记录时间 or _转数字时间戳(记录.get("timestamp"))
    if 标准时间:
        记录["ts"] = 标准时间
        记录["timestamp"] = _格式化时间戳(标准时间)
    _归一化记录媒体文字(记录)
    现有媒体 = 记录.get("media")
    现有地址 = (
        str(现有媒体.get("src") or "").strip()
        if isinstance(现有媒体, dict)
        else ""
    )
    需要补全媒体项目 = (
        isinstance(现有媒体, dict)
        and not isinstance(现有媒体.get("items"), list)
        and 原始消息 is not None
    )
    if not 现有地址 or 需要补全媒体项目:
        补充媒体 = _提取媒体字段(str(记录.get("content") or ""), 原始消息)
        if 补充媒体:
            if isinstance(现有媒体, dict):
                记录["media"] = _合并媒体记录(现有媒体, 补充媒体)
            else:
                记录["media"] = 补充媒体
            _归一化记录媒体文字(记录)
    return 记录


def _快速规范化历史消息(记录: dict[str, Any], *, 允许成员缓存: bool = True) -> dict[str, Any]:
    """在副本上整理历史行；仅在缺少必要资料时解析原始消息。"""
    if not isinstance(记录, dict):
        return {}
    # 展示层会补齐媒体、合并撤回状态并截断原文，不能修改接收缓存或待写记录。
    # deepcopy 共享不可变正文字符串，只复制字典和媒体等可变结构。
    记录 = copy.deepcopy(记录)
    记录["id"] = _历史数据库序号(记录)
    记录["message_id"] = _规范消息ID(记录.get("message_id"))
    来源 = str(记录.get("source") or "")
    if 来源.startswith("bot_") or 来源 == "web_panel":
        记录["is_self"] = True
        if not str(记录.get("nickname") or "").strip():
            记录["nickname"] = "机器人" if 来源.startswith("bot_") else "我"
    会话标识 = str(记录.get("_session") or "").strip()
    作者标识 = str(记录.get("user_id") or "").strip()
    作者昵称 = str(记录.get("nickname") or "").strip()
    作者头像 = str(记录.get("avatar") or "").strip()
    内容文本 = str(记录.get("content") or "")
    原文 = 记录.get("raw_message")
    已解析原文 = _解析消息结构(原文)
    if 来源 == "group_members_removed":
        记录["system_members"] = _群移除通知名单(记录, 已解析原文)
    # 键盘、作者和引用共用本条原文结构，保留原始载荷给网页查看。
    键盘按钮 = 提取消息键盘按钮(记录.get("keyboard_buttons") or 已解析原文)
    if 键盘按钮:
        记录["keyboard_buttons"] = 键盘按钮
    群消息 = str(记录.get("chat_type") or "group") == "group"
    现有媒体 = 记录.get("media")
    原始消息: Any = None
    媒体项目 = 现有媒体.get("items") if isinstance(现有媒体, dict) else None
    需要检查媒体原文 = isinstance(现有媒体, dict) and (
        not isinstance(媒体项目, list)
        or not 媒体项目
        or any(
            isinstance(项目, dict)
            and not any(_清理媒体地址(项目.get(字段)) for 字段 in ("src", "url", "download_url", "file_url", "voice_wav_url"))
            for 项目 in 媒体项目
        )
    )
    # 单项检查原文补充元数据；多项仅在缺少地址时补查，完整多项沿用快速路径。
    需要原始 = (
        (群消息 and not _规范QQ群成员角色(记录.get("member_role")))
        or not str(记录.get("refidx") or "").strip()
        or not _有效用户昵称(作者昵称, 作者标识)
        or not 作者头像
        or bool(_提及规则.search(内容文本))
        or 需要检查媒体原文
        or (
            not isinstance(现有媒体, dict)
            and (not 内容文本.strip() or bool(re.search(r"\[(图片|语音|视频|文件|媒体|media)]", 内容文本, re.IGNORECASE)))
        )
    )
    作者原文 = 已解析原文 if isinstance(原文, (str, bytes)) else 原文
    _补充记录机器人状态(记录, 作者原文)
    if 需要原始:
        原始消息 = 已解析原文
        if 原始消息:
            if 群消息 and not _规范QQ群成员角色(记录.get("member_role")):
                角色 = _提取QQ群消息作者角色(原始消息)
                if 角色:
                    记录["member_role"] = 角色
            if 允许成员缓存:
                _更新消息提及资料(记录, 原始消息)
            if not 作者头像:
                作者头像 = _提取成员头像(原始消息)
                if 作者头像:
                    记录["avatar"] = 作者头像
    _补充记录昵称状态(记录, 原始消息, 允许缓存=允许成员缓存)
    作者昵称 = str(记录.get("nickname") or "").strip()
    作者头像 = str(记录.get("avatar") or "").strip()
    if (
        允许成员缓存 and 会话标识
        and 作者标识
        and (
            (作者昵称 and 作者昵称 not in {"未知用户", "未知"})
            or bool(作者头像)
            or isinstance(记录.get("is_bot"), bool)
        )
    ):
        _记录成员资料(
            会话标识,
            作者标识,
            作者昵称,
            记录.get("is_bot"),
            头像=作者头像,
            回填系统消息=False,
            appid=str(记录.get("appid") or ""),
        )
    try:
        记录时间 = int(记录.get("ts") or 0)
    except (TypeError, ValueError):
        记录时间 = 0
    _补充记录引用索引(记录, 已解析原文)
    标准时间 = 记录时间 or _转数字时间戳(记录.get("timestamp"))
    if not 标准时间 and 原始消息 is not None:
        标准时间 = _转数字时间戳(_提取原始消息时间(原始消息))
    if 标准时间:
        记录["ts"] = 标准时间
        记录["timestamp"] = _格式化时间戳(标准时间)
    _归一化记录媒体文字(记录)
    现有媒体 = 记录.get("media")
    现有地址 = (
        str(现有媒体.get("src") or "").strip()
        if isinstance(现有媒体, dict)
        else ""
    )
    需要补全媒体项目 = 需要检查媒体原文 and 原始消息 is not None
    if not 现有地址 or 需要补全媒体项目:
        补充媒体 = _提取媒体字段(内容文本, 原始消息)
        if 补充媒体:
            if isinstance(现有媒体, dict):
                记录["media"] = _合并媒体记录(现有媒体, 补充媒体)
            else:
                记录["media"] = 补充媒体
            _归一化记录媒体文字(记录)
    return 记录


def _消息列表摘要(记录: dict[str, Any]) -> str:
    """正文为空时显示首项媒体类型，不读取媒体地址或下载内容。"""
    if str(记录.get("content") or "").strip() == "暂不能查看该消息内容":
        原始消息 = _解析消息结构(记录.get("raw_message"))
        for _ in range(4):
            if not isinstance(原始消息, dict):
                break
            if _读取字段(原始消息, "message_type") in (3, "3"):
                卡片 = _读取字段(原始消息, "ark_data")
                提示 = _读取字段(卡片, "prompt") if isinstance(卡片, dict) else ""
                if _读取字段(卡片, "ark_type") == "unknown" and isinstance(提示, str):
                    匹配 = re.fullmatch(r"\[群公告\]([^\r\n]{1,500})", 提示)
                    正文 = 匹配.group(1).strip() if 匹配 else ""
                    if 正文 and not any(ord(字符) < 32 and 字符 not in "\t" for 字符 in 正文):
                        return f"群公告：{正文}"
            原始消息 = next((
                _读取字段(原始消息, 字段)
                for 字段 in ("raw_data", "d", "data", "payload", "message")
                if isinstance(_读取字段(原始消息, 字段), dict)
            ), None)
    文本 = _清理附件标签文字(str(记录.get("content") or ""), 记录.get("media"))
    if 文本.strip():
        return 文本
    媒体 = 记录.get("media")
    if not isinstance(媒体, dict):
        return ""
    项目 = 媒体.get("items")
    首项 = 项目[0] if isinstance(项目, list) and 项目 and isinstance(项目[0], dict) else {}
    标签 = {
        "图片": "[图片]", "image": "[图片]", "img": "[图片]",
        "视频": "[视频]", "video": "[视频]",
        "语音": "[语音]", "音频": "[语音]", "audio": "[语音]", "voice": "[语音]", "record": "[语音]",
        "文件": "[文件]", "file": "[文件]",
    }
    return 标签.get(str(首项.get("type") or "").strip().lower()) or 标签.get(
        str(媒体.get("type") or "").strip().lower(), ""
    )


def _消息可更新会话摘要(会话: dict[str, Any], 记录: dict[str, Any]) -> bool:
    消息ID = _规范消息ID(记录.get("message_id"))
    if 消息ID and 消息ID == 会话.get("last_message_id"):
        return True
    顺序 = _历史消息排序键(记录)
    当前时间 = _整数时间戳(会话.get("last_ts"))
    if 顺序[0] != 当前时间:
        return 顺序[0] > 当前时间
    # 同秒迟到的旧回显可以补全原记录，不能把会话预览退回到该条。
    当前顺序 = 会话.get("_last_history_key")
    if not 当前顺序:
        消息 = 会话.get("messages") or []
        当前顺序 = _历史消息排序键(消息[-1]) if 消息 else (当前时间, False, 0)
    return 顺序 >= 当前顺序


def _更新会话摘要(会话: dict[str, Any], 记录: dict[str, Any]) -> None:
    if _消息可更新会话摘要(会话, 记录):
        会话["last_content"] = _消息列表摘要(记录)
        会话["last_nickname"] = str(记录.get("nickname") or "")
        会话["last_message_id"] = str(记录.get("message_id") or "")
        会话["_last_history_key"] = _历史消息排序键(记录)
        会话["_last_preview_identity"] = _消息预览身份(记录)
        会话["last_ts"] = max(_整数时间戳(会话.get("last_ts")), _整数时间戳(记录.get("ts")))


def _消息预览身份(记录: dict[str, Any]) -> dict[str, Any]:
    """仅返回预览来源的真实主键和完整接收标记。"""
    身份: dict[str, Any] = {}
    主键 = _历史数据库序号(记录)
    if 主键:
        身份["last_record_id"] = 主键
    标记 = _历史接收标记(记录.get("history_origin"), 记录.get("history_order"))
    if 标记:
        身份["history_origin"], 身份["history_order"] = 标记
    return 身份


def _会话列表预览(会话: dict[str, Any], 末条: dict[str, Any], 库记录: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """正文、身份必须来自同一条预览，旧回显和迟到的尾项不能冒用最后消息身份。"""
    if not 会话 or _整数时间戳(会话.get("last_ts")) < _整数时间戳(库记录.get("ts")):
        return 库记录, _消息预览身份(库记录)
    if 末条 and _消息可更新会话摘要(会话, 末条):
        预览 = 末条
        身份 = _消息预览身份(末条)
    else:
        预览 = {"content": 会话.get("last_content") or "", "nickname": 会话.get("last_nickname") or "",
                "message_id": 会话.get("last_message_id") or "", "ts": 会话.get("last_ts") or 0,
                "appid": 会话.get("appid") or "", "chat_type": 会话.get("chat_type") or "group"}
        身份 = dict(会话.get("_last_preview_identity") or {})
    if not 库记录:
        return 预览, 身份
    库身份 = _消息预览身份(库记录)
    库ID, 热ID = _规范消息ID(库记录.get("message_id")), _规范消息ID(预览.get("message_id"))
    同源 = bool(身份.get("history_origin")) and 身份.get("history_origin") == 库身份.get("history_origin")
    if _整数时间戳(预览.get("ts")) == _整数时间戳(库记录.get("ts")):
        if ((同源 and 库身份["history_order"] > 身份["history_order"])
                or (not 同源 and 0 < 身份.get("last_record_id", 0) < 库身份.get("last_record_id", 0))):
            return 库记录, 库身份
    if (not 库ID or not 热ID or 库ID == 热ID) and (
        (同源 and 库身份["history_order"] == 身份["history_order"])
        or (库ID and 库ID == 热ID and not (身份.get("history_origin") and 库身份.get("history_origin")))
    ):
        身份 = {**库身份, **身份}
    return 预览, 身份


def _规范化聊天摘要(记录: dict[str, Any]) -> dict[str, Any]:
    """只归一化会话列表摘要的时间和来源，不解析完整媒体/正文。"""
    if not isinstance(记录, dict):
        return {}
    来源 = str(记录.get("source") or "")
    if 来源.startswith("bot_") or 来源 == "web_panel":
        记录["is_self"] = True
        if not str(记录.get("nickname") or "").strip():
            记录["nickname"] = "机器人" if 来源.startswith("bot_") else "我"
    原文 = 记录.get("raw_message")
    原始消息 = _解析消息结构(原文)
    时间来源 = 原始消息 if isinstance(原文, str) and isinstance(原始消息, dict) else 原文
    # 首尾拼接的摘要可能不是完整 JSON，避免每个字段各自再尝试解析一次。
    if 原始消息 is None:
        原始消息 = {} if isinstance(原文, str) else 原文
    _补充记录机器人状态(记录, 原始消息)
    _补充记录昵称状态(记录, 原始消息)
    _更新消息提及资料(记录, 原始消息)
    # 列表与启动快照不展示引用；引用索引和预览仍在历史查询中生成。
    会话标识 = str(记录.get("_session") or "").strip()
    作者标识 = str(记录.get("user_id") or "").strip()
    作者昵称 = str(记录.get("nickname") or "").strip()
    作者头像 = str(记录.get("avatar") or "").strip() or _提取成员头像(原始消息)
    if 作者头像:
        记录["avatar"] = 作者头像
    if (
        会话标识
        and 作者标识
        and (
            (作者昵称 and 作者昵称 not in {"未知用户", "未知"})
            or bool(作者头像)
            or isinstance(记录.get("is_bot"), bool)
        )
    ):
        _记录成员资料(
            会话标识,
            作者标识,
            作者昵称,
            记录.get("is_bot"),
            头像=作者头像,
            回填系统消息=False,
            appid=str(记录.get("appid") or ""),
        )
    原始时间 = _转数字时间戳(_提取原始消息时间(时间来源))
    try:
        记录时间 = int(记录.get("ts") or 0)
    except (TypeError, ValueError):
        记录时间 = 0
    标准时间 = 原始时间 or 记录时间 or _转数字时间戳(记录.get("timestamp"))
    if 标准时间:
        记录["ts"] = 标准时间
        记录["timestamp"] = _格式化时间戳(标准时间)
    return 记录


def _历史数据库序号(记录: dict[str, Any]) -> int:
    # 新接收记录的 id 是本地发送序号。只有存储层读回的主键才能用作数字游标。
    if 记录.get("history_origin") == _聊天记录接收来源:
        return max(0, _整数时间戳(记录.get("_history_db_id")))
    return max(0, _整数时间戳(记录.get("_history_db_id") or 记录.get("id")))


def _历史消息排序键(记录: dict[str, Any]) -> tuple[int, bool, int]:
    # 同秒已落库和待写消息共用接收顺序。旧进程的主键在前，缺失顺序时保留原顺序。
    顺序 = _整数时间戳(记录.get("history_order")) if 记录.get("history_origin") == _聊天记录接收来源 else 0
    return _整数时间戳(记录.get("ts")), 顺序 > 0, 顺序 if 顺序 > 0 else _历史数据库序号(记录)


def _规范消息ID(值: Any) -> str:
    """消息 ID 只接受字符串或整数，不把消息对象和容器序列化为编号。"""
    if isinstance(值, bool) or not isinstance(值, (str, int)):
        return ""
    return str(值 or "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "").strip()


def _提取消息ID(消息: Any) -> str:
    """从官方消息对象及其原始负载读取同一条消息的 ID。"""
    待检查 = [消息]
    for 字段 in ("raw_data", "data", "payload"):
        值 = _读取字段(消息, 字段)
        if 值 not in (None, ""):
            待检查.append(值)
    for 对象 in 待检查:
        结构 = _解析消息结构(对象)
        if 结构 is not None:
            对象 = 结构
        for 字段 in ("id", "message_id", "messageId"):
            值 = _规范消息ID(_读取字段(对象, 字段))
            if 值:
                return 值
    return ""


def _提取官方消息序号键(记录: dict[str, Any]) -> tuple[str, ...]:
    """从 QQ 官方原始负载提取跨群消息回调稳定的 seq 身份。"""
    if str(记录.get("source") or "").strip().lower() != "qq_official":
        return ()
    会话标识 = str(记录.get("_session") or "").strip()
    if not 会话标识:
        return ()
    负载 = _解析消息结构(记录.get("raw_message"))
    待检查 = [负载] if isinstance(负载, dict) else []
    for 对象 in tuple(待检查):
        for 字段 in ("d", "data", "message", "payload"):
            嵌套 = 对象.get(字段)
            if isinstance(嵌套, dict):
                待检查.append(嵌套)
    用户标识 = _规范消息ID(记录.get("user_id"))
    前缀 = f"seq:{会话标识}:{用户标识}:"
    键: list[str] = []
    直接序号 = _规范消息ID(记录.get("msg_seq"))
    if 直接序号 and 直接序号 != "0":
        键.append(f"{前缀}msg_seq:{直接序号}")
    for 对象 in 待检查:
        for 字段 in ("seq_in_channel", "seq", "msg_seq"):
            序号 = _规范消息ID(对象.get(字段))
            if not 序号 or 序号 == "0":
                continue
            身份 = f"{前缀}{字段}:{序号}"
            if 身份 not in 键:
                键.append(身份)
    return tuple(键)


def _消息去重键(记录: dict[str, Any], *, 历史身份: bool = False) -> tuple[str, ...]:
    """按消息 ID、QQ 序号或官方原始事件身份去重。"""
    if not isinstance(记录, dict):
        return ()
    键: list[str] = []
    消息ID = _规范消息ID(记录.get("message_id"))
    if 消息ID:
        键.append(f"id:{消息ID}")
    if 历史身份:
        # 即使官方 ID 后到，仍可按接收标记或库主键找到同一行，不能按正文或时间合并。
        标记 = _历史接收标记(记录.get("history_origin"), 记录.get("history_order"))
        if 标记:
            键.append(f"history:{标记[0]}:{标记[1]}")
        主键 = _历史数据库序号(记录)
        if 主键:
            键.append(f"db:{主键}")
    键.extend(_提取官方消息序号键(记录))
    # 同一网关负载在全量/At 两条回调路径中可能携带不同的适配器字段，
    # 但 raw_message 完全一致；只对官方接收事件使用该高置信度键。
    if str(记录.get("source") or "").strip().lower() == "qq_official":
        会话标识 = str(记录.get("_session") or "").strip()
        用户标识 = _规范消息ID(记录.get("user_id"))
        原始 = str(记录.get("raw_message") or "").strip()
        if 原始 and 会话标识:
            try:
                摘要 = hashlib.sha1(原始.encode("utf-8", errors="ignore")).hexdigest()
            except Exception:
                摘要 = 原始[:512]
            键.append(f"raw:{会话标识}:{用户标识}:{摘要}")
    前缀 = _会话作用域键(str(记录.get("_session") or ""), str(记录.get("chat_type") or "group"), str(记录.get("appid") or ""))
    return tuple(f"{前缀}:{项}" for 项 in 键)


def _消息记录重复(已有记录: dict[str, Any], 新记录: dict[str, Any]) -> bool:
    旧ID, 新ID = _规范消息ID(已有记录.get("message_id")), _规范消息ID(新记录.get("message_id"))
    if 旧ID and 新ID:
        return 旧ID == 新ID and _引用作用域匹配(已有记录, str(新记录.get("_session") or ""),
            str(新记录.get("chat_type") or "group"), str(新记录.get("appid") or ""))
    if not _历史身份兼容(已有记录, 新记录):
        return False
    旧键 = set(_消息去重键(已有记录))
    新键 = set(_消息去重键(新记录))
    return (str(已有记录.get("appid") or "").strip() == str(新记录.get("appid") or "").strip()
            and str(已有记录.get("chat_type") or "group") == str(新记录.get("chat_type") or "group")
            and bool(旧键 and 新键 and 旧键.intersection(新键)))


def _整数时间戳(值: Any) -> int:
    """读取记录时间，异常值统一按 0 处理。"""
    try:
        return int(值 or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def _消息媒体指纹(媒体: Any) -> str:
    if not isinstance(媒体, dict) or not 媒体:
        return ""
    媒体 = 清理网页媒体内部字段(媒体)
    try:
        return json.dumps(媒体, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except Exception:
        return str(媒体)


def _查找机器人回显记录(
    会话: dict[str, Any],
    消息ID: str,
    内容: str,
    时间戳: Any,
) -> dict[str, Any] | None:
    """补齐发送响应缺少消息 ID 时的官方回显，避免再显示一条机器人消息。

    只有最近几秒内、内容完全相同且原记录确实来自机器人发送入口时才合并，
    普通成员消息不会因为文本相同而被吞掉。
    """
    if not str(内容 or "").strip():
        return None
    当前时间 = _整数时间戳(时间戳) or int(time.time())
    for 记录 in reversed(会话.get("messages") or []):
        if not isinstance(记录, dict) or not 记录.get("is_self"):
            continue
        来源 = str(记录.get("source") or "").strip().lower()
        if not (来源.startswith("bot_") or 来源 == "web_panel"):
            continue
        旧ID = _规范消息ID(记录.get("message_id"))
        if 消息ID and 旧ID and 消息ID != 旧ID:
            continue
        if str(记录.get("content") or "").strip() != str(内容 or "").strip():
            continue
        if abs(当前时间 - _整数时间戳(记录.get("ts"))) > 8:
            continue
        return 记录
    return None


def _查找重复机器人发送(
    会话: dict[str, Any],
    类型: str,
    内容: str,
    媒体: dict[str, Any] | None,
    时间戳: int,
    来源: str,
    消息ID: str = "",
) -> dict[str, Any] | None:
    """合并事件发送/会话发送挂钩的无 ID 重复记账。"""
    来源 = str(来源 or "").strip().lower()
    if not (来源.startswith("bot_") or 来源 == "web_panel"):
        return None
    新媒体指纹 = _消息媒体指纹(媒体)
    for 记录 in reversed(会话.get("messages") or []):
        if not isinstance(记录, dict) or not 记录.get("is_self"):
            continue
        旧来源 = str(记录.get("source") or "").strip().lower()
        if not (旧来源.startswith("bot_") or 旧来源 == "web_panel") or 旧来源 == 来源:
            continue
        旧ID = _规范消息ID(记录.get("message_id"))
        if 消息ID and 旧ID and 消息ID != 旧ID:
            continue
        if str(记录.get("chat_type") or 类型).strip().lower() != str(类型 or "").strip().lower():
            continue
        if str(记录.get("content") or "").strip() != str(内容 or "").strip():
            continue
        if _消息媒体指纹(记录.get("media")) != 新媒体指纹:
            continue
        if abs(int(时间戳 or 0) - _整数时间戳(记录.get("ts"))) > 5:
            continue
        return 记录
    return None


def _合并重复消息(已有记录: dict[str, Any], 新记录: dict[str, Any]) -> dict[str, Any]:
    """合并同一 message_id 的重复事件，保留较完整的消息资料。"""
    if not isinstance(已有记录, dict) or not isinstance(新记录, dict):
        return 已有记录
    新消息ID = _规范消息ID(新记录.get("message_id"))
    旧消息ID = _规范消息ID(已有记录.get("message_id"))
    if 旧消息ID:
        已有记录["message_id"] = 旧消息ID
    elif 新消息ID:
        已有记录["message_id"] = 新消息ID
    for 字段 in (
        "user_id", "nickname", "content", "timestamp", "source",
        "reference_id", "refidx", "avatar", "chat_type", "appid", "member_role", "msg_seq",
    ):
        新值 = 新记录.get(字段)
        if 字段 == "content" and str(新值 or "").strip():
            旧值 = str(已有记录.get(字段) or "")
            if len(str(新值)) > len(旧值):
                已有记录[字段] = 新值
        elif 字段 == "nickname":
            标识 = str(新记录.get("user_id") or 已有记录.get("user_id") or "")
            if _有效用户昵称(新值, 标识) and not _有效用户昵称(已有记录.get(字段), 标识):
                已有记录[字段] = 新值
        elif 新值 not in (None, "") and 已有记录.get(字段) in (None, ""):
            已有记录[字段] = 新值
    旧原始消息 = str(已有记录.get("raw_message") or "")
    新原始消息 = str(新记录.get("raw_message") or "")
    旧原始结构 = _解析消息结构(旧原始消息) if 旧原始消息 else None
    新原始结构 = 旧原始结构 if 新原始消息 == 旧原始消息 else (
        _解析消息结构(新原始消息) if 新原始消息 else None
    )
    同官方群作者 = (
        bool(新消息ID) and 新消息ID == 旧消息ID
        and 新记录.get("chat_type") == 已有记录.get("chat_type") == "group"
        and 新记录.get("source") == 已有记录.get("source") == "qq_official"
        and not 新记录.get("is_self") and not 已有记录.get("is_self")
        and 新记录.get("appid") == 已有记录.get("appid")
        and 新记录.get("_session") == 已有记录.get("_session")
        and 新记录.get("user_id") == 已有记录.get("user_id")
    )
    群作者补全 = False
    保留旧群作者 = False
    if 同官方群作者:
        成员标识 = str(已有记录.get("user_id") or "")
        群标识 = str(已有记录.get("_session") or "")
        新群资料 = _提取QQ群作者资料(新原始结构, 成员标识, 群标识)
        旧群资料 = _提取QQ群作者资料(旧原始结构, 成员标识, 群标识)
        for 字段, 新资料, 旧资料 in zip(("nickname", "avatar"), 新群资料, 旧群资料):
            if 新资料 and not 旧资料:
                已有记录[字段] = 新资料
                群作者补全 = True
            elif 旧资料 and not 新资料:
                保留旧群作者 = True
    同私聊作者 = (
        bool(新消息ID) and 新消息ID == 旧消息ID
        and 新记录.get("chat_type") == 已有记录.get("chat_type") == "user"
        and str(新记录.get("appid") or "").strip() == str(已有记录.get("appid") or "").strip()
        and bool(新记录.get("user_id"))
        and 新记录.get("user_id") == 已有记录.get("user_id") == 新记录.get("_session") == 已有记录.get("_session")
        and not 新记录.get("is_self") and not 已有记录.get("is_self")
        and 新记录.get("is_bot") is not True and _提取作者机器人状态(新原始结构) is not True
        and not str(新记录.get("source") or "").startswith("bot_") and 新记录.get("source") != "web_panel"
    )
    新作者昵称, 新作者空白 = _提取私聊作者昵称(新原始结构, str(新记录.get("user_id") or "")) if 同私聊作者 else ("", False)
    旧作者昵称, 旧作者空白 = _提取私聊作者昵称(旧原始结构, str(已有记录.get("user_id") or "")) if 同私聊作者 else ("", False)
    if 同私聊作者 and not 旧作者昵称 and not 旧作者空白:
        旧作者空白 = 已有记录.get("nickname_blank") is True
    作者不同 = (新作者昵称, 新作者空白) != (旧作者昵称, 旧作者空白)
    新昵称时间 = _整数时间戳(新记录.get("ts"))
    旧昵称时间 = _整数时间戳(已有记录.get("ts"))
    保留旧作者 = 同私聊作者 and bool(旧作者昵称 or 旧作者空白) and (
        not (新作者昵称 or 新作者空白)
        or (作者不同 and (新昵称时间 < 旧昵称时间
            or (新昵称时间 == 旧昵称时间 and 旧作者空白 and not 新作者空白)))
    )
    作者更新 = bool(新作者昵称 or 新作者空白) and 作者不同 and not 保留旧作者
    if 新原始消息 and not 保留旧作者 and not 保留旧群作者 and (
        作者更新 or 群作者补全
        or not 旧原始消息
        or (
            新原始结构 is not None
            and (旧原始结构 is None or len(新原始消息) > len(旧原始消息))
        )
    ):
        已有记录["raw_message"] = 新原始消息
    新键盘按钮 = 提取消息键盘按钮(新记录.get("keyboard_buttons") or 新原始结构)
    if 新键盘按钮 and 新键盘按钮 != 已有记录.get("keyboard_buttons"):
        已有记录["keyboard_buttons"] = 新键盘按钮
        已有记录["raw_message"] = _序列化原始消息含键盘(
            已有记录.get("raw_message"), 新键盘按钮
        )
    旧媒体 = 已有记录.get("media")
    新媒体 = 新记录.get("media")
    if isinstance(新媒体, dict) and 新媒体:
        旧地址 = str(旧媒体.get("src") or "").strip() if isinstance(旧媒体, dict) else ""
        新地址 = str(新媒体.get("src") or "").strip()
        if (
            isinstance(旧媒体, dict) and 旧地址 and 新地址
            and not isinstance(旧媒体.get("items"), list)
            and not isinstance(新媒体.get("items"), list)
        ):
            # 单项发送回显沿用本地/官方/Markdown 地址优先级，不制造同文件副本。
            def 地址优先级(地址: str) -> int:
                if 地址.startswith("/api/message/local-media/"):
                    return 3
                if 地址.startswith("/api/message/markdown-media/"):
                    return 0
                return 2 if 地址.startswith(("http://", "https://")) else 1

            当前媒体 = dict(新媒体 if 地址优先级(新地址) > 地址优先级(旧地址) else 旧媒体)
            for 字段 in ("text", "name", "content_type", "size", "width", "height", "before_text", "after_text", "text_segments"):
                if 新媒体.get(字段) not in (None, "") and not 当前媒体.get(字段):
                    当前媒体[字段] = 新媒体[字段]
            if isinstance(旧媒体.get("_lanzou_archive"), dict):
                当前媒体["_lanzou_archive"] = 旧媒体["_lanzou_archive"]
            for 归档字段 in ("_lanzou_archives", "_quark_archives", "_imgbed_archives"):
                新归档 = 新媒体.get(归档字段)
                旧归档 = 旧媒体.get(归档字段)
                归档列表 = {
                    **(新归档 if isinstance(新归档, dict) else {}),
                    **(旧归档 if isinstance(旧归档, dict) else {}),
                }
                if 归档列表:
                    当前媒体[归档字段] = 归档列表
            已有记录["media"] = 当前媒体
        else:
            已有记录["media"] = _合并媒体记录(旧媒体, 新媒体)
    新机器人状态 = _补充记录机器人状态(新记录, 新原始结构)
    if isinstance(新机器人状态, bool):
        已有记录["is_bot"] = 新机器人状态
    已有记录["is_self"] = bool(已有记录.get("is_self") or 新记录.get("is_self"))
    已有记录["recalled"] = bool(已有记录.get("recalled") or 新记录.get("recalled"))
    try:
        已有记录["ts"] = max(int(已有记录.get("ts") or 0), int(新记录.get("ts") or 0))
    except (TypeError, ValueError):
        pass
    if 新记录.get("nickname_blank") and not _有效用户昵称(已有记录.get("nickname"), str(已有记录.get("user_id") or "")):
        已有记录["nickname_blank"] = True
    _补充记录昵称状态(已有记录)
    return 已有记录


def _消息资料签名(记录: dict[str, Any]) -> tuple[Any, ...]:
    """标识会改善实时显示或历史记录的重复事件补全。"""
    return (
        _规范消息ID(记录.get("message_id")),
        str(记录.get("user_id") or ""),
        str(记录.get("nickname") or ""),
        bool(记录.get("nickname_blank")),
        str(记录.get("content") or ""),
        str(记录.get("member_role") or ""),
        str(记录.get("msg_seq") or ""),
        str(记录.get("avatar") or ""),
        str(记录.get("raw_message") or ""),
        str(记录.get("reference_id") or ""),
        str(记录.get("refidx") or ""),
        _消息媒体指纹(记录.get("media")),
        bool(记录.get("is_self")),
        记录.get("is_bot"),
        bool(记录.get("recalled")),
    )


def _历史接收标记(来源: Any, 顺序: Any) -> tuple[str, int] | None:
    if (isinstance(来源, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,32}", 来源)
            and type(顺序) is int and 0 < 顺序 < 2**63):
        return 来源, 顺序
    return None


def _历史身份兼容(已有: dict[str, Any], 新项: dict[str, Any]) -> bool:
    旧ID, 新ID = _规范消息ID(已有.get("message_id")), _规范消息ID(新项.get("message_id"))
    if 旧ID and 新ID:
        return 旧ID == 新ID
    旧库, 新库 = _历史数据库序号(已有), _历史数据库序号(新项)
    if 旧库 and 新库:
        return 旧库 == 新库
    旧标记 = _历史接收标记(已有.get("history_origin"), 已有.get("history_order"))
    新标记 = _历史接收标记(新项.get("history_origin"), 新项.get("history_order"))
    return not 旧标记 or not 新标记 or 旧标记 == 新标记


def _去重消息列表(消息列表: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """合并同作用域内可唯一定位的历史消息，冲突别名不跨消息 ID 合并。"""
    结果: list[dict[str, Any]] = []
    索引: dict[str, int] = {}
    for 消息 in 消息列表 or []:
        if not isinstance(消息, dict):
            continue
        键组 = _消息去重键(消息, 历史身份=True)
        消息ID = _规范消息ID(消息.get("message_id"))
        候选 = {索引[键] for 键 in 键组 if 索引.get(键, -1) >= 0}
        # 消息 ID 是首选身份。序号、原文等别名指向不同记录时，不用它们猜测。
        同ID = {位 for 位 in 候选 if 消息ID and _规范消息ID(结果[位].get("message_id")) == 消息ID}
        匹配 = 同ID or {位 for 位 in 候选 if _历史身份兼容(结果[位], 消息)}
        if len(匹配) == 1:
            位置 = next(iter(匹配))
            已有 = 结果[位置]
            主键 = _历史数据库序号(已有) or _历史数据库序号(消息)
            _合并重复消息(已有, 消息)
            if 主键:
                已有["_history_db_id"] = 已有["id"] = 主键
            if not _历史接收标记(已有.get("history_origin"), 已有.get("history_order")):
                标记 = _历史接收标记(消息.get("history_origin"), 消息.get("history_order"))
                if 标记:
                    已有["history_origin"], 已有["history_order"] = 标记
        else:
            位置 = len(结果)
            结果.append(消息)
        for 键 in 键组:
            if 索引.setdefault(键, 位置) != 位置:
                索引[键] = -1
    return 结果


def _规范会话标识(会话: str, 类型: str) -> str:
    """会话统一使用 openid 作为会话标识。"""
    return str(会话 or "").strip()


def _会话作用域键(会话标识: str, 类型: str, appid: str = "") -> str:
    # 与紧凑 JSON 数组保持逐字节一致，批量列表不必为每个身份重复构造 JSONEncoder。
    编码 = json.encoder.encode_basestring
    return f'[{编码(str(appid or "").strip())},{编码(str(类型 or "group").strip())},{编码(str(会话标识 or "").strip())}]'


def _读取作用域会话缓存(会话标识: str, 类型: str, appid: str = "") -> dict[str, Any]:
    """只读精确作用域；旧混合缓存按原记录身份投影，不猜空 AppID。"""
    会话标识, 类型, appid = str(会话标识 or "").strip(), str(类型 or "group").strip(), str(appid or "").strip()
    键 = (appid, 类型, 会话标识)
    已有 = 作用域消息缓存.get(键)
    if isinstance(已有, dict):
        return 已有
    旧 = 消息缓存.get(会话标识)
    if not isinstance(旧, dict) or str(旧.get("chat_type") or "group") != 类型:
        return {}
    匹配消息 = [项 for 项 in (旧.get("messages") or []) if isinstance(项, dict)
              and str(项.get("appid") or "").strip() == appid
              and str(项.get("chat_type") or 类型) == 类型]
    if str(旧.get("appid") or "").strip() != appid and not 匹配消息:
        return {}
    if len(匹配消息) == len(旧.get("messages") or []) and str(旧.get("appid") or "").strip() == appid:
        会话 = 旧
    else:
        会话 = {**旧, "messages": 匹配消息, "appid": appid, "chat_type": 类型,
              "msg_count": len(匹配消息), "unread": 0, "last_ts": 0,
              "last_content": "", "last_nickname": "", "last_message_id": "",
              "_last_history_key": None, "_last_preview_identity": {}}
        if str(旧.get("appid") or "").strip() != appid:
            会话.pop("private_author_nickname", None)
            会话.pop("private_author_nickname_blank", None)
            会话.pop("private_author_nickname_ts", None)
        if 匹配消息:
            最后 = max(匹配消息, key=_历史消息排序键)
            会话["_last_history_key"] = _历史消息排序键(最后)
            会话["_last_preview_identity"] = _消息预览身份(最后)
            会话.update(last_ts=int(最后.get("ts") or 0), last_content=_替换消息提及名称(_消息列表摘要(最后), 最后, 会话标识),
                      last_nickname=str(最后.get("nickname") or ""), last_message_id=str(最后.get("message_id") or ""))
    会话["chat_id"] = 会话标识
    return 作用域消息缓存.setdefault(键, 会话)


def _遍历作用域会话缓存() -> list[tuple[str, dict[str, Any]]]:
    for 标识, 旧 in list(消息缓存.items()):
        if not isinstance(旧, dict):
            continue
        类型 = str(旧.get("chat_type") or "group")
        应用 = str(旧.get("appid") or "").strip()
        # 正常收发的兼容入口与精确作用域共用对象，不必为枚举会话逐条扫描历史。
        if 作用域消息缓存.get((应用, 类型, 标识)) is 旧:
            continue
        应用列表 = {应用}
        应用列表.update(str(项.get("appid") or "").strip() for 项 in (旧.get("messages") or []) if isinstance(项, dict))
        for 应用 in 应用列表:
            _读取作用域会话缓存(标识, 类型, 应用)
    return [(键[2], 会话) for 键, 会话 in list(作用域消息缓存.items()) if isinstance(会话, dict)]


def _取得会话缓存(会话标识: str, 类型: str, appid: str = "") -> dict[str, Any]:
    会话标识, 类型, appid = _规范会话标识(会话标识, 类型), str(类型 or "group"), str(appid or "").strip()
    已有 = _读取作用域会话缓存(会话标识, 类型, appid)
    if 已有:
        return 已有
    if len(作用域消息缓存) >= 缓存最大会话数:
        最旧键 = min(作用域消息缓存, key=lambda 键: int(作用域消息缓存[键].get("last_ts") or 0))
        最旧 = 作用域消息缓存.pop(最旧键)
        if 消息缓存.get(最旧键[2]) is 最旧:
            消息缓存.pop(最旧键[2], None)
    会话 = {"chat_id": 会话标识, "chat_type": 类型, "appid": appid, "messages": [], "msg_count": 0,
          "last_ts": 0, "last_content": "", "last_nickname": "",
          "unread": max(0, int(_未读待写.get(_会话作用域键(会话标识, 类型, appid), 0) or 0))}
    会话 = 作用域消息缓存.setdefault((appid, 类型, 会话标识), 会话)
    # 仅兼容唯一旧入口；同一 OpenID 的其他机器人保存在独立作用域，绝不混写。
    消息缓存.setdefault(会话标识, 会话)
    return 会话


def _读取持久化未读数(会话标识: str) -> int:
    """从 MySQL 读取会话未读数，未配置数据库或异常时返回 0。"""
    if not 会话标识:
        return 0
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
            已配置运行状态数据库,
            读取运行状态值,
        )

        if not 已配置运行状态数据库(当前插件配置):
            return 0
        文本 = 读取运行状态值(
            当前插件配置, 未读状态命名空间, str(会话标识), "0"
        )
        return max(0, int(文本 or 0))
    except Exception as 异常:
        logger.debug("消息记录未读数读取失败：错误类型=%s", type(异常).__name__)
        return 0


def _读取全部持久化未读数(限定键: tuple[str, ...] | None = None, *, appid: str = "") -> dict[str, int]:
    """分页仅批量读取入选的键，全量刷新仍只查一次命名空间。"""
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
            已配置运行状态数据库,
            读取运行状态命名空间,
        )

        if not 已配置运行状态数据库(当前插件配置):
            return {}
        if 限定键 is not None:
            from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 批量读取运行状态值

            查询项 = tuple((未读状态命名空间, 键) for 键 in 限定键)
            记录 = 批量读取运行状态值(当前插件配置, 查询项)
            原始 = {键: 记录.get((未读状态命名空间, 键), "0") for 键 in 限定键}
        else:
            # 作用域键为紧凑 JSON 数组，完整第一段可直接限定机器人，避免加载其他账号全部未读。
            前缀 = "[" + json.encoder.encode_basestring(appid) + "," if appid else ""
            原始 = 读取运行状态命名空间(当前插件配置, 未读状态命名空间, 键前缀=前缀) or {}
        结果 = {
            str(会话): max(0, int(值 or 0))
            for 会话, 值 in 原始.items()
            if str(会话 or "").strip()
        }
        # 聚合会话时按作用域优先取 _未读待写，这里无需复制跨机器人的待写表。
        return 结果
    except Exception as 异常:
        logger.debug("消息记录未读数批量读取失败：错误类型=%s", type(异常).__name__)
        return {}


def _获取消息记录执行器() -> ThreadPoolExecutor:
    """为消息记录数据库操作提供独立线程池，避免占用小说下载线程。"""
    global _消息记录执行器
    with _消息记录执行器锁:
        if _消息记录执行器 is None or getattr(_消息记录执行器, "_shutdown", False):
            _消息记录执行器 = ThreadPoolExecutor(
                max_workers=max(2, min(4, (os.cpu_count() or 4) // 2 or 2)),
                thread_name_prefix="mantou-message-db",
            )
        return _消息记录执行器


def _获取图床数据库执行器() -> ThreadPoolExecutor:
    """图床状态单独排队，不占用默认 DNS 线程或普通消息 INSERT 线程。"""
    global _图床数据库执行器
    with _图床数据库执行器锁:
        if _图床数据库执行器 is None or getattr(_图床数据库执行器, "_shutdown", False):
            _图床数据库执行器 = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mantou-imgbed-db")
        return _图床数据库执行器


async def _异步执行消息记录同步(操作: Any, *参数: Any) -> Any:
    """在线程池执行可能阻塞的消息记录数据库操作。"""
    loop = asyncio.get_running_loop()
    调用 = partial(操作, *参数)
    if _消息存储 is not None and _消息数据库已配置():
        快照方法 = getattr(_消息存储, "获取数据库配置快照", None)
        执行方法 = getattr(_消息存储, "执行数据库配置快照操作", None)
        if callable(快照方法) and callable(执行方法):
            调用 = partial(执行方法, 快照方法(当前插件配置), 操作, *参数)
    return await loop.run_in_executor(_获取消息记录执行器(), 调用)


def 关闭消息记录执行器() -> None:
    """停止消息记录专用线程池，供插件重载时释放资源。"""
    global _消息记录执行器, _图床数据库执行器
    with _消息记录执行器锁:
        执行器 = _消息记录执行器
        _消息记录执行器 = None
    if 执行器 is not None:
        执行器.shutdown(wait=False, cancel_futures=True)
    with _图床数据库执行器锁:
        图床执行器 = _图床数据库执行器
        _图床数据库执行器 = None
    if 图床执行器 is not None:
        图床执行器.shutdown(wait=False, cancel_futures=True)


def _消息数据库已配置() -> bool:
    """只判断消息记录是否需要落库，未配置数据库时不启动持久化队列。"""
    global _消息数据库配置缓存, _消息数据库配置缓存时间
    if _消息存储 is None:
        return False
    当前时间 = time.monotonic()
    if (
        _消息数据库配置缓存 is not None
        and 当前时间 - _消息数据库配置缓存时间 < _消息数据库配置缓存间隔
    ):
        return _消息数据库配置缓存
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 已配置运行状态数据库

        _消息数据库配置缓存 = bool(已配置运行状态数据库(当前插件配置))
    except Exception:
        _消息数据库配置缓存 = False
    _消息数据库配置缓存时间 = 当前时间
    return _消息数据库配置缓存


def 消息数据库已配置() -> bool:
    return _消息数据库已配置()


def _后台执行同步(操作: Any, *参数: Any) -> asyncio.Task[Any] | None:
    """把可能阻塞的数据库操作移出 AstrBot 事件循环并登记，便于重载前等待。"""
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        try:
            操作(*参数)
        except Exception as 异常:
            logger.debug("消息记录后台数据库操作失败：错误类型=%s", type(异常).__name__)
        return None

    async def _执行() -> Any:
        try:
            if not await 等待消息记录恢复():
                return None
            # 所有后台写库共用一个锁，避免并发 INSERT 按完成先后乱序。
            async with _数据库写入锁:
                return await _异步执行消息记录同步(操作, *参数)
        except Exception as 异常:
            logger.debug("消息记录后台数据库操作失败：错误类型=%s", type(异常).__name__)
            return None

    任务 = 循环.create_task(_执行())
    _后台写入任务.add(任务)
    任务.add_done_callback(_后台写入任务.discard)
    return 任务


def _执行消息持久化批次(项目列表: list[tuple[str, Any]], 配置: Any = None) -> bool:
    """在线程中批量写入消息和用户资料；同一会话未读数只写本批最后值。"""
    配置 = 配置 if 配置 is not None else 当前插件配置
    消息列表: list[dict[str, Any]] = []
    用户资料列表: list[dict[str, Any]] = []
    群成员映射列表: list[dict[str, Any]] = []
    未读表: dict[str, int] = {}
    好友状态列表: list[dict[str, Any]] = []
    成员状态列表: list[dict[str, Any]] = []
    数据库键 = _消息存储.获取数据库初始化键(配置) if _消息存储 is not None else ""
    for 类型, 数据 in 项目列表:
        if 类型 == "message" and isinstance(数据, dict):
            # 升级前的排队副本属于当前进程的旧记录；新记录在创建时已有正序号。
            数据.setdefault("history_origin", _聊天记录接收来源)
            数据.setdefault("history_order", 0)
            if _聊天记录已清理(数据):
                continue
            撤回键 = (str(数据.get("_session") or ""), _规范消息ID(数据.get("message_id")))
            if 撤回键 in 已撤回消息待同步:
                数据 = {**数据, "recalled": True}
            作用域键 = (数据库键, str(数据.get("appid") or ""), *撤回键)
            if _撤回标记有效(数据.get("chat_type"), 作用域键):
                数据 = {**数据, "recalled": True}
            消息列表.append(数据)
        elif 类型 == "user_profile" and isinstance(数据, dict):
            用户资料列表.append(数据)
        elif 类型 == "member_link" and isinstance(数据, dict):
            群成员映射列表.append(数据)
        elif 类型 == "friend_state" and isinstance(数据, dict):
            好友状态列表.append(数据)
        elif 类型 == "group_member_state" and isinstance(数据, dict):
            成员状态列表.append(数据)
        elif 类型 == "unread" and isinstance(数据, tuple) and len(数据) == 2:
            会话标识, 未读数 = 数据
            未读表[str(会话标识)] = max(0, int(_未读待写.get(str(会话标识), 未读数, 数据库键=数据库键) or 0))

    成功 = True
    if 消息列表:
        if _消息存储 is None:
            成功 = False
        else:
            try:
                批量写入 = getattr(_消息存储, "批量写入消息", None)
                if callable(批量写入):
                    if 批量写入(消息列表) is False:
                        成功 = False
                else:
                    for 记录 in 消息列表:
                        if _消息存储.写入消息(记录) is False:
                            成功 = False
            except Exception as 异常:
                logger.debug("消息记录消息批量持久化失败：错误类型=%s", type(异常).__name__)
                成功 = False

    if 用户资料列表:
        if _消息存储 is None:
            成功 = False
        else:
            try:
                批量保存昵称 = getattr(_消息存储, "批量保存用户昵称", None)
                if not callable(批量保存昵称) or 批量保存昵称(用户资料列表) is False:
                    成功 = False
            except Exception as 异常:
                logger.debug("QQ用户昵称资料批量持久化失败：错误类型=%s", type(异常).__name__)
                成功 = False

    if 群成员映射列表:
        if _消息存储 is None:
            成功 = False
        else:
            try:
                批量保存映射 = getattr(_消息存储, "批量保存群成员映射", None)
                if not callable(批量保存映射) or 批量保存映射(群成员映射列表) is False:
                    成功 = False
            except Exception as 异常:
                logger.debug("QQ群成员映射批量持久化失败：错误类型=%s", type(异常).__name__)
                成功 = False

    if 好友状态列表:
        try:
            if _写入好友关系状态(好友状态列表, 配置) is False:
                成功 = False
        except Exception as 异常:
            logger.debug("QQ好友关系批量持久化失败：错误类型=%s", type(异常).__name__)
            成功 = False

    for 状态项目 in 成员状态列表:
        try:
            if _写入群成员状态项目(状态项目) is None:
                成功 = False
        except Exception as 异常:
            logger.debug("群成员移除状态持久化失败：错误类型=%s", type(异常).__name__)
            成功 = False

    if not 未读表:
        return 成功
    try:
        from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

        if not 运行状态数据库.已配置运行状态数据库(配置):
            return 成功
        批量写入 = getattr(运行状态数据库, "批量写入运行状态值", None)
        if callable(批量写入):
            批量写入(
                配置,
                未读状态命名空间,
                未读表,
            )
            return 成功
        写入运行状态值 = 运行状态数据库.写入运行状态值
        for 会话标识, 未读数 in 未读表.items():
            写入运行状态值(配置, 未读状态命名空间, 会话标识, 未读数)
    except Exception as 异常:
        logger.debug("消息记录未读数批量持久化失败：错误类型=%s", type(异常).__name__)
        成功 = False
    return 成功


def _准备消息持久化队列() -> asyncio.Queue[tuple[str, Any]]:
    """确保队列属于当前事件循环；仅在旧循环已结束且队列为空时重建。"""
    global _消息持久化队列
    try:
        当前循环 = asyncio.get_running_loop()
    except RuntimeError:
        return _消息持久化队列
    队列循环 = getattr(_消息持久化队列, "_loop", None)
    任务运行中 = _消息持久化任务 is not None and not _消息持久化任务.done()
    未完成项目数 = int(getattr(_消息持久化队列, "_unfinished_tasks", 0) or 0)
    可恢复项目数 = _消息持久化队列.qsize() + len(_消息持久化失败批次)
    if not 任务运行中 and 未完成项目数 != 可恢复项目数:
        # 旧版本可能取走映射后遗漏 task_done，只重建仍有数据的项目计数。
        # 不修改旧队列的私有计数，也不把已丢弃的项目宣称为恢复成功。
        新队列: asyncio.Queue[tuple[str, Any]] = asyncio.Queue(maxsize=_消息持久化队列上限)
        for 项目 in _消息持久化失败批次:
            新队列.put_nowait(项目)
            新队列.get_nowait()
        while not _消息持久化队列.empty():
            新队列.put_nowait(_消息持久化队列.get_nowait())
        _消息持久化队列 = 新队列
        logger.warning(
            "消息记录旧队列计数已重建：原未完成=%d，可恢复项目=%d",
            未完成项目数,
            可恢复项目数,
        )
        return _消息持久化队列
    if (
        队列循环 not in (None, 当前循环)
        and _消息持久化队列.empty()
        and not 任务运行中
        and not _消息持久化失败批次
        and 未完成项目数 <= 0
    ):
        _消息持久化队列 = asyncio.Queue(maxsize=_消息持久化队列上限)
    return _消息持久化队列


async def _写入消息持久化子批次(
    项目类型: str,
    子批次: list[tuple[str, Any]],
) -> tuple[bool, str]:
    """带有限重试地写入一种持久化项目，返回成功状态与最后错误分类。"""
    最后错误类型 = ""
    for 重试次数 in range(_消息持久化最大重试次数):
        try:
            if not await 等待消息记录恢复():
                return False, "数据库初始化未就绪"
            async with _数据库写入锁:
                快照 = _消息存储.获取数据库配置快照(当前插件配置) if _消息存储 is not None and _消息数据库已配置() else None
                if 快照 is not None:
                    结果 = await _异步执行消息记录同步(_消息存储.执行数据库配置快照操作, 快照, _执行消息持久化批次, 子批次, 快照)
                else:
                    结果 = await _异步执行消息记录同步(_执行消息持久化批次, 子批次, None)
            if 结果 is not False:
                if 项目类型 == "message" and 快照 is not None:
                    try:
                        from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档

                        图床媒体归档.通知消息已持久化([数据 for _, 数据 in 子批次 if isinstance(数据, dict)], 快照)
                    except Exception as 通知异常:
                        # 提交已经确认，通知失败只依赖归档短轮询补查，绝不能重放 INSERT。
                        logger.debug("图床消息落库通知延后补查：错误类型=%s", type(通知异常).__name__)
                return True, ""
            最后错误类型 = "写入返回失败"
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            最后错误类型 = type(异常).__name__
        if 重试次数 + 1 < _消息持久化最大重试次数:
            await asyncio.sleep(_消息持久化重试等待秒 * (重试次数 + 1))
    return False, 最后错误类型 or "写入返回失败"


async def _消息持久化工作() -> None:
    """固定单消费者批量落库；失败项保留在内存中直到成功写入。"""
    global _消息持久化任务, _消息持久化失败批次, _消息持久化失败重试次数
    队列 = _准备消息持久化队列()
    try:
        while True:
            if _消息持久化失败批次:
                批次 = list(_消息持久化失败批次)
            else:
                首项 = await 队列.get()
                批次 = [首项]
                # 聚合时取消也必须保留每个已取走的项目。
                _消息持久化失败批次 = 批次
                截止时间 = asyncio.get_running_loop().time() + _消息持久化聚合秒数
                while len(批次) < _消息持久化批量大小:
                    try:
                        批次.append(队列.get_nowait())
                        continue
                    except asyncio.QueueEmpty:
                        剩余时间 = 截止时间 - asyncio.get_running_loop().time()
                        if 剩余时间 <= 0:
                            break
                    try:
                        批次.append(await asyncio.wait_for(队列.get(), timeout=剩余时间))
                    except TimeoutError:
                        break
                # 正常项目写入成功、无效标识明确拒绝后才task_done；临时断库期间，
                # 失败批次仍会留在当前进程并优先于新消息继续重试。
                _消息持久化失败批次 = list(批次)

            待重试: list[tuple[str, Any]] = []
            失败详情: list[tuple[str, int, str]] = []
            # 消息和未读状态分开落库。未读写入失败时不重复已经成功的消息批次，
            # 同时让失败项继续持有队列的 unfinished_tasks 计数。
            for 项目类型 in _消息持久化项目类型:
                子批次 = [项目 for 项目 in 批次 if 项目[0] == 项目类型]
                if not 子批次:
                    continue
                if 项目类型 == "friend_state" and any(项[0] == "message" for 项 in 待重试):
                    待重试.extend(子批次)
                    失败详情.append((项目类型, len(子批次), "等待系统消息持久化"))
                    continue
                if 项目类型 == "message":
                    筛选 = getattr(_消息存储, "_筛选有效消息标识记录", None)
                    if callable(筛选):
                        有效消息 = 筛选([数据 for _, 数据 in 子批次 if isinstance(数据, dict)])
                        有效对象 = {id(数据) for 数据 in 有效消息}
                        拒绝项 = [项目 for 项目 in 子批次 if id(项目[1]) not in 有效对象]
                        if 拒绝项:
                            拒绝对象 = {id(项目) for 项目 in 拒绝项}
                            for _ in 拒绝项:
                                队列.task_done()
                            _消息持久化失败批次 = [
                                项目 for 项目 in _消息持久化失败批次 if id(项目) not in 拒绝对象
                            ]
                            子批次 = [项目 for 项目 in 子批次 if id(项目) not in 拒绝对象]
                            if not 子批次:
                                continue
                写入成功, 错误类型 = await _写入消息持久化子批次(项目类型, 子批次)
                if 写入成功:
                    for _ in 子批次:
                        队列.task_done()
                    # 下一类型写入期间取消，不得重试已经确认的项目。
                    _消息持久化失败批次 = [
                        项目 for 项目 in _消息持久化失败批次
                        if 项目[0] != 项目类型
                    ]
                else:
                    待重试.extend(子批次)
                    失败详情.append((项目类型, len(子批次), 错误类型))

            if not 待重试:
                _消息持久化失败批次 = []
                _消息持久化失败重试次数 = 0
                continue

            _消息持久化失败批次 = 待重试
            _消息持久化失败重试次数 += 1
            if _消息持久化失败重试次数 == 1 or _消息持久化失败重试次数 % 10 == 0:
                for 项目类型, 数量, 错误类型 in 失败详情:
                    logger.warning(
                        "消息记录后台批量写入延后重试：类型=%s，数量=%d，累计重试=%d，错误类型=%s",
                        项目类型,
                        数量,
                        _消息持久化失败重试次数,
                        错误类型,
                    )
            等待秒数 = min(
                _消息持久化失败重试最大等待秒,
                _消息持久化重试等待秒
                * max(1, 2 ** min(6, _消息持久化失败重试次数 - 1)),
            )
            await asyncio.sleep(max(_消息持久化重试等待秒, 等待秒数))
    except asyncio.CancelledError:
        raise
    finally:
        当前任务 = asyncio.current_task()
        if _消息持久化任务 is 当前任务:
            _消息持久化任务 = None


def _启动消息持久化任务() -> asyncio.Task[Any] | None:
    global _消息持久化任务
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if _消息持久化任务 is None or _消息持久化任务.done():
        _准备消息持久化队列()
        _消息持久化任务 = 循环.create_task(_消息持久化工作())
    return _消息持久化任务


def _排队消息持久化(类型: str, 数据: Any) -> bool:
    """非阻塞投递持久化项目；队列上限与 ElainaBot 日志队列一致。"""
    global _消息持久化溢出数
    if 类型 not in _消息持久化项目类型:
        logger.warning("消息记录持久化项目未入队：原因=unsupported_item_type")
        return False
    if not _消息持久化接收入队:
        return False
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        try:
            _执行消息持久化批次([(类型, 数据)])
            return True
        except Exception as 异常:
            logger.debug("消息记录同步持久化失败：错误类型=%s", type(异常).__name__)
            return False
    队列 = _准备消息持久化队列()
    try:
        队列.put_nowait((类型, 数据))
    except asyncio.QueueFull:
        _消息持久化溢出数 += 1
        if _消息持久化溢出数 == 1 or _消息持久化溢出数 % 1000 == 0:
            logger.warning(
                "消息记录持久化队列已满：上限=%d，累计未入队=%d",
                _消息持久化队列上限,
                _消息持久化溢出数,
            )
        return False
    _启动消息持久化任务()
    return True


async def 等待消息记录写入(超时: float = 10.0) -> bool:
    """等待当前已排队的消息/用户资料/未读/元数据写入，供网页操作和插件停机调用。"""
    截止时间 = asyncio.get_running_loop().time() + max(0.1, float(超时))
    队列 = _准备消息持久化队列()
    if _消息持久化失败批次 or not 队列.empty():
        _启动消息持久化任务()
    try:
        剩余时间 = max(0.01, 截止时间 - asyncio.get_running_loop().time())
        await asyncio.wait_for(队列.join(), timeout=剩余时间)
    except TimeoutError:
        logger.warning(
            "消息记录持久化队列未在限定时间内冲刷：排队=%d，未完成=%d",
            队列.qsize(),
            int(getattr(队列, "_unfinished_tasks", 0) or 0),
        )
        return False
    except Exception as 异常:
        logger.warning("消息记录持久化队列等待失败：错误类型=%s", type(异常).__name__)
        return False
    任务列表 = [任务 for 任务 in list(_后台写入任务) if not 任务.done()]
    if not 任务列表:
        return True
    try:
        剩余时间 = max(0.01, 截止时间 - asyncio.get_running_loop().time())
        _, 未完成 = await asyncio.wait(任务列表, timeout=剩余时间)
        if 未完成:
            logger.warning("消息记录后台写入未在限定时间内完成：剩余=%d", len(未完成))
            return False
        return True
    except Exception as 异常:
        logger.warning("消息记录后台写入等待失败：错误类型=%s", type(异常).__name__)
        return False


async def 停止消息记录(超时: float = 15.0) -> bool:
    """插件重载/退出前按接收、持久化顺序冲刷，避免最后消息丢失。"""
    global _消息接收入队, _消息持久化接收入队
    global _消息接收任务, _消息持久化任务, _群信息刷新任务
    global _群信息轮询任务, _消息数据库维护任务, _消息资料回填任务
    global _消息数据库恢复任务, _消息数据库恢复接收启动
    _消息数据库恢复接收启动 = False
    截止时间 = asyncio.get_running_loop().time() + max(0.01, float(超时))
    恢复任务 = _消息数据库恢复任务
    _消息数据库恢复任务 = None
    if 恢复任务 is not None and not 恢复任务.done():
        恢复任务.cancel()
        await asyncio.gather(恢复任务, return_exceptions=True)
    资料回填任务 = _消息资料回填任务
    _消息资料回填任务 = None
    if 资料回填任务 is not None and not 资料回填任务.done():
        资料回填任务.cancel()
        await asyncio.gather(资料回填任务, return_exceptions=True)
    数据库维护任务 = _消息数据库维护任务
    _消息数据库维护任务 = None
    if 数据库维护任务 is not None and not 数据库维护任务.done():
        数据库维护任务.cancel()
        await asyncio.gather(数据库维护任务, return_exceptions=True)
    群信息轮询任务 = _群信息轮询任务
    _群信息轮询任务 = None
    if 群信息轮询任务 is not None and not 群信息轮询任务.done():
        群信息轮询任务.cancel()
        await asyncio.gather(群信息轮询任务, return_exceptions=True)
    群信息任务 = _群信息刷新任务
    _群信息刷新任务 = None
    if 群信息任务 is not None and not 群信息任务.done():
        群信息任务.cancel()
        await asyncio.gather(群信息任务, return_exceptions=True)
    好友资料任务 = list(_新好友资料任务.values())
    _新好友资料任务.clear()
    for 任务 in 好友资料任务:
        任务.cancel()
    if 好友资料任务:
        await asyncio.gather(*好友资料任务, return_exceptions=True)
    群资料任务 = [任务 for 任务 in _群资料GET任务 if not 任务.done()]
    for 任务 in 群资料任务:
        任务.cancel()
    if 群资料任务:
        await asyncio.gather(*群资料任务, return_exceptions=True)
    _消息接收入队 = False
    接收队列 = _准备消息接收队列()
    接收冲刷 = True
    try:
        剩余 = max(0.01, 截止时间 - asyncio.get_running_loop().time())
        await asyncio.wait_for(接收队列.join(), timeout=剩余)
    except Exception as 异常:
        接收冲刷 = False
        logger.warning("消息记录接收队列未在限定时间内冲刷：错误类型=%s，剩余=%d", type(异常).__name__, 接收队列.qsize())
    接收任务 = _消息接收任务
    _消息接收任务 = None
    if 接收任务 is not None and not 接收任务.done():
        接收任务.cancel()
        await asyncio.gather(接收任务, return_exceptions=True)

    _消息持久化接收入队 = False
    剩余 = max(0.01, 截止时间 - asyncio.get_running_loop().time())
    持久化冲刷 = await 等待消息记录写入(剩余)
    已冲刷 = 接收冲刷 and 持久化冲刷 and not _好友事件待恢复
    任务 = _消息持久化任务
    if 任务 is not None and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    if _消息持久化任务 is 任务:
        _消息持久化任务 = None
    for 表 in (_群成员移除状态缓存, _未读待写):
        await 表.等待转存(截止时间 - asyncio.get_running_loop().time())
    关闭消息记录执行器()
    return 已冲刷


def _新聊天记录接收标记() -> dict[str, Any]:
    global _聊天记录接收序号
    _聊天记录接收序号 += 1
    return {"history_origin": _聊天记录接收来源, "history_order": _聊天记录接收序号}


def _清理作用域匹配(范围: dict[str, Any], 应用: str, 类型: str, 会话: str) -> bool:
    return (应用 == 范围.get("appid") and (范围.get("scope") == "bot" or
            (类型 == 范围.get("chat_type") and 会话 == 范围.get("chat_id"))))


def _记录位于清理边界(记录: dict[str, Any], 边界: dict[str, Any]) -> bool:
    来源 = str(记录.get("history_origin") or "")
    if 来源 == 边界.get("origin"):
        return int(记录.get("history_order") or 0) <= int(边界.get("cutoff_order") or 0)
    数据库ID = int(记录.get("_history_db_id") or 0)
    return not 来源 or bool(数据库ID and 数据库ID <= int(边界.get("cutoff_id") or 0))


def _聊天记录已清理(记录: dict[str, Any]) -> bool:
    应用, 类型, 会话 = (str(记录.get(字段) or "") for 字段 in ("appid", "chat_type", "_session"))
    return any(边界 and _记录位于清理边界(记录, 边界)
               for 键 in ((应用, "", ""), (应用, 类型, 会话))
               if (边界 := _聊天记录内存清理边界.get(键)))


def _恢复快照作用域已清理(应用: str, 类型: str, 会话: str, 基线: dict[str, Any]) -> bool:
    旧代次 = 基线.get("cleanup_generations") or {}
    return any(_聊天记录清理代次.get(键, 0) != 旧代次.get(键, 0)
               for 键 in ((应用, "", ""), (应用, 类型, 会话)))


async def 准备清理聊天记录(
    appid: str, chat_type: str = "", chat_id: str = "", scope: str = "chat",
) -> dict[str, Any]:
    """捕获确认时的边界；返回值只由服务端保管，后续新消息不属于此次清理。"""
    应用, 类型, 会话 = str(appid or "").strip(), str(chat_type or "").strip(), str(chat_id or "").strip()
    if (not re.fullmatch(r"[0-9]{4,32}", 应用) or scope not in {"chat", "bot"}
            or (scope == "chat" and (类型 not in {"group", "user"} or not 会话 or len(会话) > 128))):
        return {"ok": False, "reason": "invalid_scope", "error": "请选择要清理的聊天记录"}
    范围 = {"appid": 应用, "scope": scope, "chat_type": 类型 if scope == "chat" else "",
          "chat_id": 会话 if scope == "chat" else ""}
    数据库启用 = _消息数据库已配置()
    if 数据库启用 and not await 等待消息记录恢复():
        return {"ok": False, "reason": "database_unavailable", "error": "数据库暂未连接，请稍后重试"}
    async with _数据库写入锁:
        边界 = {**范围, "origin": _聊天记录接收来源, "cutoff_order": _聊天记录接收序号,
              "cutoff_id": 0, "database_key": ""}
        内存快照 = []
        for 标识, 项 in _遍历作用域会话缓存():
            if not _清理作用域匹配(范围, str(项.get("appid") or ""), str(项.get("chat_type") or "group"), 标识):
                continue
            内存快照.append({"chat_id": 标识, "chat_type": str(项.get("chat_type") or "group"),
                         "count": max(int(项.get("msg_count") or 0), len(项.get("messages") or [])),
                         "unread": max(0, int(项.get("unread") or 0)),
                         "unread_removed": int(项.get("_history_unread_removed") or 0)})
        数据库计数 = 0
        if 数据库启用:
            边界["database_key"] = _消息存储.获取数据库初始化键(当前插件配置)
            结果 = await _异步执行消息记录同步(_消息存储.预览聊天记录清理, 边界)
            if not isinstance(结果, dict):
                return {"ok": False, "reason": "database_unavailable", "error": "读取聊天记录失败，请稍后重试"}
            边界["cutoff_id"] = 结果["cutoff_id"]
            数据库计数 = 结果["database_count"]
        内存计数 = sum(项["count"] for 项 in 内存快照)
        return {"ok": True, **范围, "count": max(数据库计数, 内存计数),
                "database_count": 数据库计数, "memory_count": 内存计数, "boundary": 边界,
                "_memory_before": 内存快照, "_database_enabled": 数据库启用}


def _推送聊天记录清理事件(数据: dict[str, Any]) -> None:
    _投递网页消息事件({"type": "history_cleared", "data": 数据})


async def 执行清理聊天记录(准备结果: dict[str, Any]) -> dict[str, Any]:
    """先提交数据库事务，再同步内存；失败保留历史，接收任务始终继续运行。"""
    global _消息缓存总数缓存, _聊天记录清理序号
    if not isinstance(准备结果, dict) or not 准备结果.get("ok") or not isinstance(准备结果.get("boundary"), dict):
        return {"ok": False, "reason": "invalid_preview", "error": "清理确认已失效，请重新操作"}
    边界 = dict(准备结果["boundary"])
    数据库启用 = _消息数据库已配置()
    if (数据库启用 != bool(准备结果.get("_database_enabled")) or
            (数据库启用 and 边界.get("database_key") != _消息存储.获取数据库初始化键(当前插件配置)) or
            边界.get("origin") != _聊天记录接收来源):
        return {"ok": False, "reason": "configuration_changed", "error": "配置已更新，请重新确认清理"}
    已取消 = False
    async with _聊天记录清理锁, _数据库写入锁:
        if (数据库启用 != _消息数据库已配置() or
                (数据库启用 and 边界.get("database_key") != _消息存储.获取数据库初始化键(当前插件配置))):
            return {"ok": False, "reason": "configuration_changed", "error": "配置已更新，请重新确认清理"}
        数据库结果: dict[str, Any] = {"database_deleted_count": 0, "conversations": [], "remaining_count": 0}
        if 数据库启用:
            # 等锁期间配置可变；锁内重新核对后固定目标库，线程不再读取新配置。
            数据库快照 = _消息存储.获取数据库配置快照(当前插件配置)
            任务 = asyncio.get_running_loop().run_in_executor(
                _获取消息记录执行器(),
                partial(_消息存储.执行数据库配置快照操作, 数据库快照, _消息存储.执行聊天记录清理, 边界),
            )
            try:
                结果 = await asyncio.shield(任务)
            except asyncio.CancelledError:
                # 请求断开不撤销已提交事务，等待线程结果后完成内存同步。
                已取消 = True
                结果 = await 任务
            if not isinstance(结果, dict):
                return {"ok": False, "reason": "delete_failed", "error": "清理未完成，请刷新后重试"}
            数据库结果 = 结果
        _聊天记录清理序号 += 1
        清理键 = (边界["appid"], 边界.get("chat_type") or "", 边界.get("chat_id") or "")
        _聊天记录清理代次[清理键] = _聊天记录清理序号
        原边界 = _聊天记录内存清理边界.get(清理键) or {}
        _聊天记录内存清理边界[清理键] = {**边界,
            "cutoff_order": max(int(边界.get("cutoff_order") or 0), int(原边界.get("cutoff_order") or 0)),
            "cutoff_id": max(int(边界.get("cutoff_id") or 0), int(原边界.get("cutoff_id") or 0))}
        _机器人消息统计缓存.clear()
        预览内存 = {(项["chat_type"], 项["chat_id"]): 项 for 项 in 准备结果.get("_memory_before") or []}
        剩余数据库 = {(项["chat_type"], 项["chat_id"]): 项["count"] for 项 in 数据库结果.get("conversations") or []}
        # 先失效冷状态，再按清理边界回写活跃会话，避免并发转存将新未读误标成旧代次。
        _未读待写.清除历史未读(边界, 作用域消息缓存)
        删除内存数, 剩余内存数 = 0, 0
        for 标识, 会话 in _遍历作用域会话缓存():
            应用, 类型 = str(会话.get("appid") or ""), str(会话.get("chat_type") or "group")
            if not _清理作用域匹配(边界, 应用, 类型, 标识):
                continue
            原消息 = list(会话.get("messages") or [])
            新消息 = [项 for 项 in 原消息 if isinstance(项, dict) and not _记录位于清理边界(项, 边界)]
            删除内存数 += len(原消息) - len(新消息)
            旧快照 = 预览内存.get((类型, 标识)) or {}
            剩余计数 = max(剩余数据库.get((类型, 标识), 0), len(新消息),
                         int(会话.get("msg_count") or 0) - int(旧快照.get("count") or 0))
            未读 = max(0, int(会话.get("unread") or 0))
            if int(会话.get("_history_read_order") or 0) <= int(边界["cutoff_order"]):
                已移除未读 = max(0, int(会话.get("_history_unread_removed") or 0) - int(旧快照.get("unread_removed") or 0))
                本次移除未读 = min(未读, max(0, int(旧快照.get("unread") or 0) - 已移除未读))
                未读 -= 本次移除未读
                会话["_history_unread_removed"] = int(会话.get("_history_unread_removed") or 0) + 本次移除未读
            会话.update({"messages": 新消息, "msg_count": 剩余计数, "unread": 未读,
                        "last_content": "", "last_nickname": "", "last_message_id": "", "last_ts": 0,
                        "_last_history_key": None, "_last_preview_identity": {}})
            if 新消息:
                _更新会话摘要(会话, max(新消息, key=_历史消息排序键))
            作用域键 = _会话作用域键(标识, 类型, 应用)
            _未读待写[作用域键] = 未读
            _持久化未读数(作用域键, 未读)
            剩余内存数 += 剩余计数
        # 旧混合入口可能与作用域缓存不是同一字典，移除其对应行，防止热点淘汰后再次投影。
        活动字典 = {id(项) for 项 in 作用域消息缓存.values()}
        for 标识, 旧会话 in list(消息缓存.items()):
            if not isinstance(旧会话, dict) or id(旧会话) in 活动字典:
                continue
            原消息 = list(旧会话.get("messages") or [])
            新消息 = [项 for 项 in 原消息 if not (isinstance(项, dict) and
                _清理作用域匹配(边界, str(项.get("appid") or ""), str(项.get("chat_type") or "group"), 标识) and
                _记录位于清理边界(项, 边界))]
            if len(新消息) != len(原消息):
                旧会话.update({"messages": 新消息, "msg_count": len(新消息), "unread": 0,
                            "last_content": "", "last_nickname": "", "last_message_id": "", "last_ts": 0,
                            "_last_history_key": None, "_last_preview_identity": {}})
                if 新消息:
                    _更新会话摘要(旧会话, max(新消息, key=_历史消息排序键))
        _消息缓存总数缓存 = sum(len(项.get("messages") or []) for _, 项 in _遍历作用域会话缓存())
        结果 = {"ok": True, **{键: 边界[键] for 键 in ("appid", "scope", "chat_type", "chat_id", "cutoff_id", "origin", "cutoff_order")},
              "database_deleted_count": int(数据库结果["database_deleted_count"]),
              "memory_deleted_count": 删除内存数,
              "deleted_count": max(int(数据库结果["database_deleted_count"]), 删除内存数),
              "remaining_count": max(int(数据库结果.get("remaining_count") or 0), 剩余内存数)}
        结果["conversation_removed"] = 结果["scope"] == "chat" and 结果["remaining_count"] == 0
        if 结果["conversation_removed"] and 结果["chat_type"] == "group":
            _停止已删除群会话查询(结果["chat_id"], 结果["appid"])
        _推送聊天记录清理事件(结果)
    if 已取消:
        raise asyncio.CancelledError
    return 结果


def _持久化未读数(会话标识: str, 未读数: int) -> None:
    """异步写入未读数，避免 MySQL 往返阻塞消息事件循环。"""
    if not 会话标识 or not _消息数据库已配置():
        return
    会话标识 = str(会话标识)
    try:
        值 = max(0, int(未读数))
    except (TypeError, ValueError):
        值 = 0
    _未读待写[会话标识] = 值
    _排队消息持久化("unread", (会话标识, 值))


# 只有字段完整来自同一个普通字典时，才能凭当前分类确认连接输入没变。
# 出现旧根字段或中文兼容分类时，直接走原配置解析，不能借用其他来源的缓存。
_兼容数据库字段 = frozenset({
    "数据库配置", "database_host", "database_port", "database_name", "database_user",
    "database_password", "database_ssl_mode", "database_ssl_ca", "database_connect_timeout",
    "user_activation_database_host", "user_activation_database_port", "user_activation_database_name",
    "user_activation_database_user", "user_activation_database_password",
})
_实时库快照: tuple[dict[str, Any], str] | None = None


def _实时消息数据库键() -> str:
    global _实时库快照
    配置 = 当前插件配置
    if _消息存储 is None:
        return ""
    分类 = 配置.get("database_settings") if isinstance(配置, dict) else None
    快照 = None
    if type(分类) is dict and _兼容数据库字段.isdisjoint(配置):
        已有 = _实时库快照
        if (已有 is not None and 已有[0] == 分类
                and all(type(值) is type(已有[0][键]) for 键, 值 in 分类.items())):
            return 已有[1]
        快照 = 分类.copy()
        配置 = {"database_settings": 快照}

    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 已配置运行状态数据库

    标识 = _消息存储.获取数据库初始化键(配置) if 已配置运行状态数据库(配置) else ""
    if 快照 is not None and all(type(值) in (str, int, type(None)) for 值 in 快照.values()):
        _实时库快照 = 快照, 标识
    else:
        _实时库快照 = None
    return 标识


def 订阅仍在当前库(队列: 实时事件.订阅队列, appid: str) -> bool:
    return 队列.键 == (_实时消息数据库键(), appid)


def 订阅消息事件(appid: str) -> 实时事件.订阅队列 | None:
    return 实时事件.订阅(_实时消息数据库键(), appid)


def 取消消息事件订阅(队列: 实时事件.订阅队列 | None) -> None:
    # 热升级前建立的普通 asyncio.Queue 由旧连接清理，无需转入新订阅表。
    global _实时库快照
    if 队列 is not None and hasattr(队列, "键"):
        实时事件.取消订阅(队列)
        if not 实时事件.有订阅():
            _实时库快照 = None


def _规范QQ群成员角色(值: Any) -> str:
    if not isinstance(值, str):
        return ""
    角色 = 值.strip().lower()
    return {
        "owner": "owner", "群主": "owner",
        "admin": "admin", "管理员": "admin", "群管理员": "admin",
        "member": "member", "普通成员": "member", "群成员": "member",
    }.get(角色, "")


def _提取QQ群消息作者角色(消息: Any) -> str:
    """读取官方群消息 author.member_role，兼容 SDK 对象和原始负载。"""
    待检查: list[Any] = [消息]
    已检查: set[int] = set()
    while 待检查 and len(已检查) < 12:
        当前 = 待检查.pop(0)
        if isinstance(当前, (str, bytes)):
            当前 = _解析消息结构(当前)
        if 当前 is None or id(当前) in 已检查:
            continue
        已检查.add(id(当前))
        作者 = _读取字段(当前, "author")
        角色 = _规范QQ群成员角色(_读取字段(作者, "member_role"))
        if 角色:
            return 角色
        for 字段 in ("raw_data", "raw_message", "data", "message", "payload", "event", "d"):
            子项 = _读取字段(当前, 字段)
            if 子项 not in (None, ""):
                待检查.append(子项)
    return ""


def _群成员状态版本(时间: Any) -> int:
    """保留真实时间的小数精度；缺失时间不能拿收到时间冒充新活动。"""
    if isinstance(时间, bool) or 时间 is None or 时间 == "":
        return 0
    try:
        if isinstance(时间, str) and len(时间) >= 10 and 时间[4] == "-":
            日期 = _日期类.fromisoformat(时间.replace("Z", "+00:00"))
            if 日期.tzinfo is None:
                日期 = 日期.replace(tzinfo=_显示时区)
            秒 = 日期.timestamp()
        elif hasattr(时间, "timestamp"):
            秒 = 时间.timestamp()
        else:
            秒 = float(时间)
            if 秒 > 10**12:
                秒 /= 1000
        版本 = int(秒 * 1_000_000)
        return 版本 if 0 < 版本 < 2**53 else 0
    except (TypeError, ValueError, OverflowError):
        return 0


def _群成员状态上下文() -> tuple[Any, str]:
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 已配置运行状态数据库

    # 模块可导入不代表配置了 MySQL。操作前后直接比较最新配置，不能复用短时缓存跨库。
    if _消息存储 is None or not 已配置运行状态数据库(当前插件配置):
        return None, ""
    快照 = _消息存储.获取数据库配置快照(当前插件配置)
    return 快照, _消息存储.获取数据库初始化键(快照)


def _撤回标记有效(类型: str, 键: tuple[str, str, str, str]) -> bool:
    待同步 = _按类型撤回待同步.get(类型, {})
    时间 = 待同步.get(键)
    if 时间 is None:
        return False
    if time.time() - 时间 < 600:
        return True
    待同步.pop(键, None)
    return False


def _展开群成员状态(值: Any, 应用: str, 群: str, 成员: str) -> dict[str, Any]:
    if isinstance(值, (int, tuple)):
        移除 = isinstance(值, tuple)
        return {"appid": 应用, "group_id": 群, "member_id": 成员, "member_removed": 移除,
                "member_removed_at": 值[1] if 移除 else 0, "member_state_version": 值[0] if 移除 else 值}
    return 值 or {}


def _接受群成员移除状态(数据库键: str, 状态: Any) -> dict[str, Any]:
    if not isinstance(状态, dict):
        return {}
    应用, 群, 成员 = (str(状态.get(字段) or "").strip() for 字段 in ("appid", "group_id", "member_id"))
    版本 = 状态.get("member_state_version")
    if (not re.fullmatch(r"[0-9]{4,32}", 应用) or not 群 or not 成员
            or type(版本) is not int or not 0 < 版本 < 2**53 or type(状态.get("member_removed")) is not bool):
        return {}
    键 = _群成员状态键(数据库键, 应用, 群, 成员)
    现有 = _展开群成员状态(_群成员移除状态缓存.get(键), 应用, 群, 成员)
    原版本 = int(现有.get("member_state_version") or 0)
    if 版本 > 原版本 or (版本 == 原版本 and 状态["member_removed"] and not 现有.get("member_removed")):
        现有 = {字段: 状态[字段] for 字段 in ("appid", "group_id", "member_id", "member_removed", "member_removed_at", "member_state_version")}
        _群成员移除状态缓存[键] = 现有 if 现有["member_removed"] else 版本
    return copy.deepcopy(现有)


def _群成员状态资料(数据库键: str, 会话标识: str, 成员标识: str, appid: str) -> dict[str, Any]:
    键 = _群成员状态键(数据库键, appid, 会话标识, 成员标识)
    状态 = _展开群成员状态(_群成员移除状态缓存.get(键), appid, 会话标识, 成员标识)
    return {字段: 值 for 字段, 值 in 状态.items() if 字段 != "member_id"}


def _推送群成员状态(数据库键: str, 会话标识: str, 成员标识: str, appid: str) -> None:
    if not 实时事件.有订阅(appid) or _群成员状态上下文()[1] != 数据库键:
        return
    资料 = _群成员状态资料(数据库键, 会话标识, 成员标识, appid)
    if 资料:
        _投递网页消息事件({"type": "member_profiles", "data": {"chat_id": 会话标识, "chat_type": "group",
            "appid": appid, "member_profiles": {成员标识: 资料}}})


def _写入群成员状态项目(项目: dict[str, Any]) -> dict[str, Any] | None:
    if _消息存储 is None or not isinstance(项目.get("database_snapshot"), dict):
        return None
    return _消息存储.执行数据库配置快照操作(
        项目["database_snapshot"], partial(_消息存储.写入群成员移除状态, 项目["state"]),
    )


def _记录群成员新活动(会话标识: str, 成员标识: str, appid: str, 时间: Any) -> None:
    版本 = _群成员状态版本(时间)
    if not 版本 or not re.fullmatch(r"[0-9]{4,32}", str(appid or "")) or not 成员标识:
        return
    快照, 数据库键 = _群成员状态上下文()
    if not 会话标识:
        return
    键 = _群成员状态键(数据库键, appid, 会话标识, 成员标识)
    原值 = _群成员移除状态缓存.get(键)
    if not 数据库键 and 原值 is None:
        return
    原状态 = _展开群成员状态(原值, appid, 会话标识, 成员标识)
    原版本 = 原状态.get("member_state_version", 0)
    if 版本 <= 原版本:
        return
    _群成员移除状态缓存[键] = 版本
    if 原状态.get("member_removed"):
        状态 = _展开群成员状态(版本, appid, 会话标识, 成员标识)
        _推送群成员状态(数据库键, 会话标识, 成员标识, appid)
        if 数据库键 and isinstance(快照, dict):
            _排队消息持久化("group_member_state", {"database_snapshot": 快照, "state": 状态})


async def 标记群成员已移除(会话标识: str, 成员标识: str, appid: str, *, 确认时间: Any = None, 等待持久化: bool = True) -> dict[str, Any]:
    """仅供官方明确成功的踢出或退群事件使用；先更新展示，再等待持久化。"""
    会话标识, 成员标识, appid = (str(值 or "").strip() for 值 in (会话标识, 成员标识, appid))
    版本 = _群成员状态版本(time.time() if 确认时间 is None else 确认时间)
    if not 会话标识 or not 成员标识 or not re.fullmatch(r"[0-9]{4,32}", appid) or not 版本:
        return {"ok": False, "persisted": False, "member_removed": False}
    快照, 数据库键 = _群成员状态上下文()
    状态 = _接受群成员移除状态(数据库键, {"appid": appid, "group_id": 会话标识, "member_id": 成员标识,
        "member_removed": True, "member_removed_at": 版本 // 1_000_000, "member_state_version": 版本})
    _推送群成员状态(数据库键, 会话标识, 成员标识, appid)
    if not 数据库键 or not isinstance(快照, dict):
        资料 = _群成员状态资料(数据库键, 会话标识, 成员标识, appid)
        当前作用域 = _群成员状态上下文()[1] == 数据库键
        return {"ok": True, "persisted": False, "pending": False, "write_failed": False,
                "member_removed": 资料.get("member_removed") is True,
                "appid": appid, "chat_id": 会话标识, "scope_current": 当前作用域, "member_profile": 资料 if 当前作用域 else {}}
    项目 = {"database_snapshot": 快照, "state": 状态}
    已存 = None
    已排队 = False
    if not 等待持久化:
        已排队 = _排队消息持久化("group_member_state", 项目)
    else:
        try:
            async with _数据库写入锁:
                已存 = await _异步执行消息记录同步(_写入群成员状态项目, 项目)
            if isinstance(已存, dict):
                _接受群成员移除状态(数据库键, 已存)
                _推送群成员状态(数据库键, 会话标识, 成员标识, appid)
        except asyncio.CancelledError:
            _排队消息持久化("group_member_state", 项目)
            raise
        except Exception as 异常:
            logger.warning("已移除群成员状态保存失败：错误类型=%s", type(异常).__name__)
        if 已存 is None:
            已排队 = _排队消息持久化("group_member_state", 项目)
    资料 = _群成员状态资料(数据库键, 会话标识, 成员标识, appid)
    当前作用域 = _群成员状态上下文()[1] == 数据库键
    return {"ok": True, "persisted": 已存 is not None, "pending": 已排队, "write_failed": 已存 is None and not 已排队,
            "member_removed": 资料.get("member_removed") is True,
            "appid": appid, "chat_id": 会话标识, "scope_current": 当前作用域, "member_profile": 资料 if 当前作用域 else {}}


def _恢复群成员移除状态(快照: dict[str, Any]) -> None:
    数据库快照, 数据库键 = _群成员状态上下文()
    for 状态键, 原值 in (快照.get("member_states") or {}).items():
        try:
            状态 = json.loads(原值) if isinstance(原值, str) else 原值
            if not isinstance(状态, dict):
                continue
            身份 = [状态.get(字段) for 字段 in ("appid", "group_id", "member_id")]
            if 状态键 != hashlib.sha256(json.dumps(身份, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest():
                continue
            当前 = _接受群成员移除状态(数据库键, 状态)
            if 当前 and 当前.get("member_state_version", 0) > 状态.get("member_state_version", 0):
                _排队消息持久化("group_member_state", {"database_snapshot": 数据库快照, "state": 当前})
        except (TypeError, ValueError, KeyError):
            continue


def _批量补查群提及昵称(
    查询: list[tuple[str, str, str]],
) -> dict[tuple[str, str, str], str]:
    """仅供历史和列表工作线程调用。补查失败或数据库切换时保留原提及。"""
    if not 查询 or not _消息数据库已配置():
        return {}
    try:
        快照, 数据库键 = _群成员状态上下文()
        if not 数据库键 or _消息存储.获取数据库初始化键() != 数据库键:
            return {}
        昵称表 = _消息存储.执行数据库配置快照操作(
            快照, _消息存储.批量读取本群成员昵称, 查询,
        )
        return 昵称表 if _群成员状态上下文()[1] == 数据库键 else {}
    except Exception as 异常:
        logger.debug("群提及昵称补查失败：错误类型=%s", type(异常).__name__)
        return {}


def _获取消息相关成员资料(
    会话标识: str,
    消息列表: list[dict[str, Any]] | tuple[dict[str, Any], ...] | None,
    *, 补查群应用: str = "",
) -> dict[str, dict[str, Any]]:
    """只复制当前消息页涉及的成员资料，避免把整群资料推到浏览器。"""
    全部资料 = 成员资料缓存.get(str(会话标识 or "").strip()) or {}
    相关标识: set[str] = set()
    消息提及昵称: dict[str, tuple[str, str]] = {}
    本群提及: dict[str, None] = {}
    for 消息 in 消息列表 or ():
        if not isinstance(消息, dict):
            continue
        if str(消息.get("chat_type") or "group") == "group":
            角色 = _规范QQ群成员角色(消息.get("member_role"))
            if not 角色:
                角色 = _提取QQ群消息作者角色(消息.get("raw_message"))
            if 角色:
                消息["member_role"] = 角色
        作者标识 = str(消息.get("user_id") or "").strip()
        if 作者标识:
            相关标识.add(作者标识)
        正文提及 = list(dict.fromkeys(_提及规则.findall(str(消息.get("content") or ""))))
        相关标识.update(正文提及)
        if 正文提及:
            if 补查群应用 and _引用作用域匹配(消息, 会话标识, "group", 补查群应用):
                本群提及.update(dict.fromkeys(正文提及))
            原始消息 = _解析消息结构(消息.get("raw_message"))
            原始提及资料 = _提取消息提及资料(原始消息)
            应用 = str(消息.get("appid") or "").strip()
            for 成员标识 in 正文提及:
                昵称 = _有效用户昵称(原始提及资料.get(成员标识), 成员标识)
                if 昵称:
                    消息提及昵称[成员标识] = (昵称, 应用)
        预览 = 消息.get("reference_preview")
        if isinstance(预览, dict):
            引用作者 = str(预览.get("user_id") or "").strip()
            if 引用作者:
                相关标识.add(引用作者)
            相关标识.update(_提及规则.findall(str(预览.get("content") or "")))
    应用列表 = {str(项.get("appid") or "").strip() for 项 in (消息列表 or []) if isinstance(项, dict)}
    结果 = {
        标识: copy.deepcopy(全部资料[标识])
        for 标识 in 相关标识
        if isinstance(全部资料.get(标识), dict) and str(全部资料[标识].get("appid") or "").strip() in 应用列表
    }
    for 消息 in 消息列表 or ():
        if not isinstance(消息, dict):
            continue
        标识 = str(消息.get("user_id") or "").strip()
        if not 标识:
            continue
        资料 = 结果.setdefault(标识, {})
        for 字段 in ("nickname", "avatar", "member_role", "appid"):
            if 消息.get(字段) and not 资料.get(字段):
                资料[字段] = 消息[字段]
        if isinstance(消息.get("is_bot"), bool):
            结果.setdefault(标识, {})["is_bot"] = 消息["is_bot"]
        if 消息.get("nickname_blank") and not 消息.get("is_self"):
            资料 = 结果.setdefault(标识, {})
            if not _有效用户昵称(资料.get("nickname") or 资料.get("username"), 标识):
                资料["nickname_blank"] = True
    for 成员标识, (昵称, 应用) in 消息提及昵称.items():
        资料 = 结果.setdefault(成员标识, {})
        资料["nickname"] = 昵称
        资料["nickname_blank"] = False
        if 应用:
            资料["appid"] = 应用
    私聊应用 = {
        str(消息.get("appid") or "").strip()
        for 消息 in 消息列表 or ()
        if isinstance(消息, dict) and 消息.get("chat_type") == "user"
        and str(消息.get("_session") or "").strip() == str(会话标识 or "").strip()
    }
    对方标识 = str(会话标识 or "").strip()
    if len(私聊应用) == 1 and 对方标识 in 相关标识:
        应用 = next(iter(私聊应用))
        联系人 = _私聊联系人资料(对方标识, {
            "chat_type": "user", "appid": 应用, "messages": list(消息列表 or ()),
        })
        if 联系人["nickname"] or 联系人["nickname_blank"]:
            资料 = 结果.setdefault(对方标识, {})
            资料.update(nickname=联系人["nickname"], username=联系人["nickname"],
                      nickname_blank=联系人["nickname_blank"], nickname_ts=联系人["nickname_ts"],
                      nickname_source=联系人["nickname_source"], appid=应用)
            if 联系人["avatar"]:
                资料["avatar"] = 联系人["avatar"]
    群应用 = {str(消息.get("appid") or "").strip() for 消息 in 消息列表 or ()
             if isinstance(消息, dict) and str(消息.get("chat_type") or "group") == "group"}
    if len(群应用) == 1:
        应用 = next(iter(群应用))
        if 本群提及 and 应用 == 补查群应用 and not 私聊应用:
            待查 = []
            for 标识 in reversed(本群提及):
                资料 = 结果.get(标识) or {}
                if 资料.get("nickname_blank") or _有效用户昵称(资料.get("nickname") or 资料.get("username"), 标识):
                    continue
                待查.append((应用, 会话标识, 标识))
                if len(待查) >= 32:
                    break
            for (_, _, 标识), 昵称 in _批量补查群提及昵称(待查).items():
                结果.setdefault(标识, {}).update(nickname=昵称, appid=应用)
        _, 数据库键 = _群成员状态上下文()
        for 成员标识 in 相关标识:
            资料 = _群成员状态资料(数据库键, str(会话标识), 成员标识, 应用)
            if 资料:
                结果.setdefault(成员标识, {}).update(资料)
    return 结果


def _消息事件载荷(记录: dict[str, Any], 会话: dict[str, Any]) -> dict[str, Any]:
    """构造控制台实时事件，避免把内部会话键和未处理对象直接推到网页。"""
    字段 = (
        "id", "message_id", "user_id", "nickname", "content", "timestamp",
        "is_self", "is_bot", "source", "recalled", "media", "reference_id", "refidx",
        "avatar", "chat_type", "ts", "appid", "member_role", "msg_seq", "reference_preview", "reference_ids",
        "history_origin", "history_order", "keyboard_buttons",
    )
    消息 = {字段名: 记录.get(字段名) for 字段名 in 字段}
    消息["id"] = _历史数据库序号(记录)
    _补充记录机器人状态(消息, 记录.get("raw_message"))
    消息["_session"] = str(记录.get("_session") or "")
    消息["nickname_blank"] = bool(记录.get("nickname_blank"))
    _补充记录昵称状态(消息, 记录.get("raw_message"))
    消息.pop("_session", None)
    # 实时消息与历史页使用同一份受限原始预览，不把完整事件对象推给浏览器。
    _补充记录引用索引(消息, 记录.get("raw_message"))
    消息["raw_message"] = _序列化原始消息(记录.get("raw_message"), 3000)
    if 消息.get("source") == "group_members_removed":
        消息["system_members"] = _群移除通知名单(记录, _解析消息结构(记录.get("raw_message")))
    键盘按钮 = 提取消息键盘按钮(消息.get("keyboard_buttons") or 记录.get("raw_message"))
    if 键盘按钮:
        消息["keyboard_buttons"] = 键盘按钮
    会话标识 = str(记录.get("_session") or "")
    if isinstance(消息.get("media"), dict):
        消息["media"] = copy.deepcopy(消息["media"])
        _归一化记录媒体文字(消息)
        try:
            from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档

            消息["media"] = 图床媒体归档.构造网页媒体字段(消息["media"])
        except Exception as exc:
            logger.debug("消息实时图床媒体生成失败：错误类型=%s", type(exc).__name__)
        消息["media"] = 清理网页媒体内部字段(消息.get("media"))
    成员资料 = _获取消息相关成员资料(会话标识, [消息])
    return {
        "chat_id": 会话标识,
        "chat_type": str(记录.get("chat_type") or 会话.get("chat_type") or "group"),
        "appid": str(记录.get("appid") or 会话.get("appid") or ""),
        "msg_count": max(
            int(会话.get("msg_count") or 0),
            len(会话.get("messages") or []),
        ),
        "unread": max(0, int(会话.get("unread") or 0)),
        "last_content": _替换消息提及名称(会话.get("last_content") or "", 记录, 会话标识),
        "last_nickname": str(会话.get("last_nickname") or ""),
        "last_message_id": str(会话.get("last_message_id") or ""),
        **(会话.get("_last_preview_identity") or {}),
        "last_ts": int(会话.get("last_ts") or 0),
        **_聊天群成员状态(会话标识, str(记录.get("chat_type") or 会话.get("chat_type") or "group"), str(记录.get("appid") or 会话.get("appid") or "")),
        "member_profiles": 成员资料,
        "references": _构造引用映射(
            会话标识, str(记录.get("chat_type") or 会话.get("chat_type") or "group"),
            str(记录.get("appid") or 会话.get("appid") or ""), [消息], 允许数据库=False,
        ),
        "message": 消息,
    }


def _消息订阅目标(appid: str) -> tuple[实时事件.订阅队列, ...]:
    appid = str(appid or "").strip()
    if not 实时事件.有订阅(appid):
        return ()
    try:
        return 实时事件.取订阅(_实时消息数据库键(), appid)
    except Exception as exc:
        # 连接配置切换期间没有可核实的库身份，不能影响 QQ 收消息或发往旧订阅。
        logger.debug("本次实时消息跳过：错误类型=%s", type(exc).__name__)
        return ()


def _推送消息事件(记录: dict[str, Any], 会话: dict[str, Any]) -> None:
    """只在本库、本机器人有订阅时构造预览及媒体，禁止无关事件挤掉当前机器人消息。"""
    目标 = _消息订阅目标(记录.get("appid") or 会话.get("appid") or "")
    if 目标:
        实时事件.分发(目标, {"type": "message", "data": _消息事件载荷(记录, 会话)})


def _投递网页消息事件(载荷: dict[str, Any]) -> None:
    目标 = _消息订阅目标(载荷["data"].get("appid") or "")
    if 目标:
        实时事件.分发(目标, 载荷)


def _推送群状态事件(会话标识: str, 状态: str, appid: str = "") -> None:
    """把群成员状态变化实时推送到网页，避免等待下一次列表轮询。"""
    目标 = _消息订阅目标(appid)
    if not 目标:
        return
    记录 = _读取群机器人状态(会话标识, appid)
    载荷 = {
        "type": "group_status",
        "data": {
            "chat_id": str(会话标识 or "").strip(),
            "chat_type": "group",
            "appid": str(appid or "").strip(),
            "membership_status": str(状态 or "unknown").strip().lower(),
            "membership_checked_at": int(记录.get("checked_at") or 0),
            "membership_revision": int(记录.get("revision") or 0),
            "membership_source": str(记录.get("source") or ""),
            "membership_dismiss": 记录.get("dismiss"),
            **_群机器人展示字段(记录),
        },
    }

    实时事件.分发(目标, 载荷)


def _规范群成员人数(值: Any) -> int | None:
    """仅把已取得的正整数作为人数；旧缓存的默认零与无效值保持未知。"""
    if isinstance(值, bool):
        return None
    if isinstance(值, str):
        值 = 值.strip()
        if not re.fullmatch(r"[0-9]+", 值):
            return None
        try:
            值 = int(值)
        except ValueError:
            return None
    return 值 if isinstance(值, int) and 值 > 0 else None


def _推送群人数事件(会话标识: str, 成员数: int | None, appid: str = "") -> None:
    """把群人数变化实时推送到当前消息记录页面。"""
    if not 实时事件.有订阅():
        return
    appid = _获取群信息appid(会话标识, appid)
    目标 = _消息订阅目标(appid)
    if not 目标:
        return
    信息 = _读取群作用域信息(会话标识, appid)
    载荷 = {
        "type": "group_info",
        "data": {
            "chat_id": str(会话标识 or "").strip(),
            "chat_type": "group",
            "appid": appid,
            "member_num": _规范群成员人数(成员数),
            "group_name": str(信息.get("group_name") or ""),
            "group_avatar": _群资料头像(信息),
            "updated_at": int(信息.get("updated_at") or 0),
        },
    }

    实时事件.分发(目标, 载荷)


def _序列化原始消息(消息: Any, 最长: int = 0) -> str:
    """保存官方事件负载，而不是只保存 botpy 对象的精简 ``repr``。

    qq-botpy 的 ``GroupMessage.__repr__`` 不包含 ``author``，而头像等
    非标准扩展字段只存在于适配器保存的 ``raw_data`` 中。优先序列化
    结构化负载，历史分页才能继续解析头像和昵称。
    """
    负载 = 消息
    if not isinstance(负载, (dict, list, tuple)):
        for 字段 in ("raw_data", "data", "payload"):
            值 = _读取字段(消息, 字段)
            if isinstance(值, (dict, list, tuple)):
                负载 = 值
                break
    if isinstance(负载, (dict, list, tuple)):
        try:
            文本 = json.dumps(负载, ensure_ascii=False, separators=(",", ":"))
        except (TypeError, ValueError):
            try:
                文本 = str(负载 or "")
            except Exception:
                return ""
    else:
        文本 = ""
        for 方法名 in ("model_dump", "dict"):
            方法 = getattr(负载, 方法名, None)
            if not callable(方法):
                continue
            try:
                结构 = 方法()
                if isinstance(结构, (dict, list, tuple)):
                    文本 = json.dumps(
                        结构,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    break
            except Exception:
                continue
        if not 文本:
            try:
                文本 = str(负载 or "")
            except Exception:
                return ""
    if 最长 > 0 and len(文本) > 最长:
        return 文本[:最长] + "...[已截断]"
    return 文本


def _解析消息结构(对象: Any) -> Any:
    """把 QQ 原始消息、raw_data 或附件对象转为可读取的结构。"""
    if isinstance(对象, (dict, list, tuple)):
        return 对象
    if isinstance(对象, bytes):
        try:
            对象 = 对象.decode("utf-8", errors="ignore")
        except Exception:
            return None
    for 方法名 in ("model_dump", "dict"):
        方法 = getattr(对象, 方法名, None)
        if callable(方法):
            try:
                结果 = 方法()
                if isinstance(结果, (dict, list, tuple)):
                    return 结果
            except Exception:
                pass
    if not isinstance(对象, str):
        return None
    文本 = 对象.strip()
    if not 文本:
        return None
    for 解析器 in (json.loads, ast.literal_eval):
        try:
            结果 = 解析器(文本)
            if isinstance(结果, (dict, list, tuple)):
                return 结果
        except Exception:
            continue
    return None


def _安全键盘跳转地址(地址: Any) -> str:
    """只允许消息按钮展示 HTTP(S) 链接，不透出其它 action 数据。"""
    值 = str(地址 or "").strip()
    if not 值 or len(值) > 2048 or "\\" in 值 or any(ord(字符) <= 32 or ord(字符) == 127 for 字符 in 值):
        return ""
    try:
        解析 = _解析网址(值)
        if (
            解析.scheme.lower() not in {"http", "https"}
            or not 解析.hostname
            or 解析.username is not None
            or 解析.password is not None
        ):
            return ""
        _ = 解析.port  # 同时验证端口格式和取值范围。
    except (TypeError, ValueError):
        return ""
    return 值


def _规范化键盘按钮行(行列表: Any) -> list[list[dict[str, str]]]:
    if not isinstance(行列表, list):
        return []
    结果: list[list[dict[str, str]]] = []
    总数 = 0
    for 行 in 行列表[:5]:
        按钮列表 = 行.get("buttons") if isinstance(行, dict) else 行
        if not isinstance(按钮列表, list):
            continue
        当前行: list[dict[str, str]] = []
        for 按钮 in 按钮列表[:5]:
            if not isinstance(按钮, dict):
                continue
            标签 = str(按钮.get("label") or "").strip()
            if not 标签:
                渲染资料 = 按钮.get("render_data")
                标签 = str(渲染资料.get("label") or "").strip() if isinstance(渲染资料, dict) else ""
            if not 标签 or len(标签) > 120 or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 标签):
                continue
            类型 = str(按钮.get("kind") or "").strip().lower()
            if 类型 == "link":
                地址 = _安全键盘跳转地址(按钮.get("url"))
                if not 地址:
                    continue
                展示按钮 = {"label": 标签, "kind": "link", "url": 地址}
            elif 类型 == "preview":
                展示按钮 = {"label": 标签, "kind": "preview"}
            else:
                动作 = 按钮.get("action")
                if not isinstance(动作, dict):
                    continue
                try:
                    动作类型 = int(动作.get("type"))
                except (TypeError, ValueError):
                    continue
                if 动作类型 == 0:
                    地址 = _安全键盘跳转地址(动作.get("data"))
                    if not 地址:
                        continue
                    展示按钮 = {"label": 标签, "kind": "link", "url": 地址}
                elif 动作类型 in {1, 2}:
                    展示按钮 = {"label": 标签, "kind": "preview"}
                else:
                    continue
            当前行.append(展示按钮)
            总数 += 1
            if 总数 >= 25:
                break
        if 当前行:
            结果.append(当前行)
        if 总数 >= 25:
            break
    return 结果


def 提取消息键盘按钮(消息: Any) -> list[list[dict[str, str]]]:
    """从官方消息或已保存快照中提取受限的按钮标签与链接。"""
    根 = _解析消息结构(消息)
    if not isinstance(根, (dict, list, tuple)):
        return []
    待检查: list[tuple[Any, int]] = [(根, 0)]
    已检查: set[int] = set()
    while 待检查:
        当前, 深度 = 待检查.pop(0)
        if isinstance(当前, (dict, list, tuple)):
            身份 = id(当前)
            if 身份 in 已检查:
                continue
            已检查.add(身份)
        if isinstance(当前, dict):
            展示按钮 = _规范化键盘按钮行(当前.get("keyboard_buttons"))
            if 展示按钮:
                return 展示按钮
            键盘 = 当前.get("keyboard")
            if isinstance(键盘, dict):
                内容 = 键盘.get("content")
                结构 = 内容 if isinstance(内容, dict) else 键盘
                展示按钮 = _规范化键盘按钮行(结构.get("rows"))
                if 展示按钮:
                    return 展示按钮
            if 深度 < 3:
                for 字段 in ("data", "d", "raw_data", "payload", "message"):
                    子项 = 当前.get(字段)
                    if isinstance(子项, (dict, list, tuple)):
                        待检查.append((子项, 深度 + 1))
        elif isinstance(当前, (list, tuple)) and 深度 < 3:
            待检查.extend((子项, 深度 + 1) for 子项 in 当前 if isinstance(子项, (dict, list, tuple)))
    return []


def _移除原始键盘动作(值: Any, 深度: int = 0) -> Any:
    if 深度 >= 12:
        return 值
    if isinstance(值, dict):
        return {
            键: _移除原始键盘动作(子项, 深度 + 1)
            for 键, 子项 in 值.items()
            if str(键 or "").strip().lower() not in {"keyboard", "keyboard_buttons"}
        }
    if isinstance(值, (list, tuple)):
        return [_移除原始键盘动作(子项, 深度 + 1) for 子项 in 值]
    return 值


def _序列化原始消息含键盘(消息: Any, 按钮行: list[list[dict[str, str]]]) -> str:
    结构 = _解析消息结构(消息)
    if not isinstance(结构, (dict, list, tuple)):
        if 按钮行:
            return _序列化原始消息({"keyboard_buttons": 按钮行})
        return _序列化原始消息(消息)
    清理后 = _移除原始键盘动作(结构)
    if isinstance(清理后, dict):
        return _序列化原始消息({"keyboard_buttons": 按钮行, **清理后} if 按钮行 else 清理后)
    if 按钮行:
        return _序列化原始消息({"keyboard_buttons": 按钮行, "original": 清理后})
    return _序列化原始消息(清理后)


def _提取消息提及资料(消息: Any) -> dict[str, str]:
    """从 botpy 对象、字典和兼容消息段中提取被提及成员昵称。"""
    if 消息 is None:
        return {}
    结果: dict[str, str] = {}
    待检查: list[tuple[Any, str]] = [(消息, "")]
    已检查: set[int] = set()
    提及字段 = ("mentions", "mention", "at_users", "at_list")
    容器字段 = ("data", "message", "raw_data", "event", "payload")
    标识字段 = ("member_openid", "user_openid", "openid", "user_id", "id")
    名称字段 = ("username", "member_name", "nickname", "user_name", "name", "display_name")

    def 加入子项(值: Any, 标识提示: str = "") -> None:
        if 值 in (None, ""):
            return
        if isinstance(值, dict):
            if any(字段 in 值 for 字段 in (*标识字段, *名称字段)):
                待检查.append((值, 标识提示))
                return
            for 键, 子值 in 值.items():
                # 旧版事件包装可能同时含成员和操作者，操作人资料不是提及。
                if 键 == "operator":
                    continue
                键文本 = str(键 or "").strip()
                待检查.append((子值, 键文本 if _OPENID规则.fullmatch(键文本) else 标识提示))
            return
        if isinstance(值, (list, tuple, set)):
            待检查.extend((子值, 标识提示) for 子值 in 值)
            return
        待检查.append((值, 标识提示))

    while 待检查:
        当前, 标识提示 = 待检查.pop()
        结构 = _解析消息结构(当前)
        当前 = 结构 if 结构 is not None else 当前
        if isinstance(当前, (dict, list, tuple)):
            对象键 = id(当前)
            if 对象键 in 已检查:
                continue
            已检查.add(对象键)
        if isinstance(当前, (list, tuple, set)):
            待检查.extend((子项, 标识提示) for 子项 in 当前)
            continue
        标识 = 标识提示
        名称 = ""
        if isinstance(当前, dict):
            for 字段 in 标识字段:
                值 = 当前.get(字段)
                if 值 not in (None, ""):
                    标识 = str(值).strip()
                    break
            for 字段 in 名称字段:
                值 = 当前.get(字段)
                if 值 not in (None, ""):
                    名称 = str(值).strip()
                    break
            for 字段 in 提及字段:
                加入子项(当前.get(字段))
            for 字段 in 容器字段:
                if 字段 in 当前:
                    加入子项(当前.get(字段))
        elif not isinstance(当前, (str, bytes, int, float, bool)):
            for 字段 in 标识字段:
                值 = _读取字段(当前, 字段)
                if 值 not in (None, ""):
                    标识 = str(值).strip()
                    break
            for 字段 in 名称字段:
                值 = _读取字段(当前, 字段)
                if 值 not in (None, ""):
                    名称 = str(值).strip()
                    break
            for 字段 in 提及字段:
                加入子项(_读取字段(当前, 字段))
            for 字段 in 容器字段:
                值 = _读取字段(当前, 字段)
                if 值 not in (None, ""):
                    加入子项(值)
        elif 标识提示 and _OPENID规则.fullmatch(标识提示):
            名称 = str(当前).strip()
        if 标识 and _OPENID规则.fullmatch(标识) and 名称 and 名称 != 标识:
            结果[标识] = 名称
    return 结果


def _更新消息提及资料(
    记录: dict[str, Any], 消息: Any = None, *, 持久化: bool = False
) -> None:
    """缓存消息中的被提及成员资料；仅接收入口会持久化有效昵称。"""
    if not isinstance(记录, dict):
        return
    会话标识 = str(记录.get("_session") or "").strip()
    if not 会话标识:
        return
    原始 = 消息 if 消息 is not None else 记录.get("raw_message")
    资料 = _提取消息提及资料(原始)
    if not 资料:
        return
    appid = str(记录.get("appid") or "").strip()
    可持久化 = (
        持久化
        and bool(re.fullmatch(r"[0-9]{4,32}", appid))
        and _消息数据库已配置()
    )
    会话资料 = _取得成员资料表(会话标识)
    for 索引, (成员标识, 昵称) in enumerate(资料.items()):
        if 索引 >= 64:
            break
        if 成员标识 not in 会话资料:
            while len(会话资料) >= 成员资料每会话上限:
                try:
                    会话资料.pop(next(iter(会话资料)))
                except (StopIteration, RuntimeError):
                    break
        当前 = 会话资料.get(成员标识)
        if appid and isinstance(当前, dict) and str(当前.get("appid") or "").strip() != appid:
            当前 = 会话资料[成员标识] = {}
        if not isinstance(当前, dict):
            当前 = 会话资料[成员标识] = {}
        当前["nickname"] = 昵称
        if appid:
            当前["appid"] = appid
        当前.setdefault("is_bot", None)
        当前.setdefault("role", "")
        if 可持久化 and _有效用户昵称(昵称, 成员标识):
            _排队消息持久化(
                "user_profile",
                {"appid": appid, "user_id": 成员标识, "nickname": 昵称, "union_openid": ""},
            )

    _限制成员资料总量()


def _替换消息提及名称(文本: Any, 记录: dict[str, Any], 会话标识: str) -> str:
    """优先使用该条消息自身的 mentions，缓存回退仅接受同 AppID 资料。"""
    原文 = str(文本 or "")
    if "<@" not in 原文:
        return 原文
    原文 = re.sub(r"@+(?=<@(?:!?[A-Za-z0-9_-]{5,128}|all)>)", "", 原文, flags=re.IGNORECASE)
    原文 = re.sub(r"<@all>", "@全体成员", 原文, flags=re.IGNORECASE)
    if "<@" not in 原文:
        return 原文
    提及资料 = 记录.get("_preview_mentions") if isinstance(记录, dict) else None
    if not isinstance(提及资料, dict):
        原始消息 = _解析消息结构(记录.get("raw_message")) if isinstance(记录, dict) else None
        提及资料 = _提取消息提及资料(原始消息)
    appid = str(记录.get("appid") or "").strip() if isinstance(记录, dict) else ""
    会话资料 = 成员资料缓存.get(str(会话标识 or "").strip()) or {}

    def 取昵称(成员标识: str) -> str:
        昵称 = _有效用户昵称(提及资料.get(成员标识), 成员标识)
        if 昵称:
            return 昵称
        资料 = 会话资料.get(成员标识)
        if isinstance(资料, dict) and str(资料.get("appid") or "").strip() == appid:
            return _有效用户昵称(资料.get("nickname") or 资料.get("username"), 成员标识)
        return ""

    def 替换提及(匹配: re.Match[str]) -> str:
        昵称 = 取昵称(匹配.group(1))
        return "@" + 昵称 if 昵称 else 匹配.group(0)

    return _提及规则.sub(替换提及, 原文)


_表情标签规则 = re.compile(r'<faceType=\d+,faceId="([^"]*)"(?:,ext="([^"]*)")?>')
_表情JSON规则 = re.compile(r'"text"\s*:\s*"([^"]*)"')


def _解码表情文本(标签: str) -> str:
    """把 QQ 官方表情标签解码成可读文本，如 [？]。"""
    try:
        import base64
        import json as _json

        匹配 = _表情标签规则.search(标签)
        if not 匹配:
            return 标签
        表情ID = 匹配.group(1) or ""
        编码 = 匹配.group(2) or ""
        文本 = ""
        if 编码:
            try:
                原文 = base64.b64decode(编码).decode("utf-8", errors="ignore")
                try:
                    数据 = _json.loads(原文)
                    文本 = str(数据.get("text") or "")
                except Exception:
                    文本 = _表情JSON规则.search(原文).group(1) if _表情JSON规则.search(原文) else ""
            except Exception:
                pass
        if not 文本 or not 文本.strip():
            return f"[表情{表情ID}]" if 表情ID else "[表情]"
        return f"{文本}"
    except Exception:
        return 标签


def _提取消息文本(内容: Any) -> str:
    return _表情标签规则.sub(lambda 匹配: _解码表情文本(匹配.group(0)), str(内容 or "").strip())


def _去除图片表情描述(记录: dict[str, Any]) -> None:
    """图片表情已有原图时不重复展示 type=6 描述；普通文字和纯文本表情保留。"""
    媒体 = 记录.get("media")
    if not isinstance(媒体, dict):
        return
    项目 = 媒体.get("items") if isinstance(媒体.get("items"), list) else [媒体]
    if not any(
        isinstance(项, dict)
        and str(项.get("type") or "").lower() in {"图片", "image", "img"}
        for 项 in 项目
    ):
        return
    原始 = _解析消息结构(记录.get("raw_message"))
    if not isinstance(原始, dict):
        return
    原文 = str(原始.get("content") or "")
    if "<faceType=6," not in 原文:
        return
    内容 = str(记录.get("content") or "").strip()
    if 内容 not in {原文.strip(), _提取消息文本(原文)}:
        return
    显示内容 = _表情标签规则.sub(
        lambda 匹配: "" if 匹配.group(0).startswith("<faceType=6,") else _解码表情文本(匹配.group(0)),
        原文,
    ).strip()
    记录["content"] = 显示内容
    for 字段 in ("text", "before_text", "after_text"):
        if str(媒体.get(字段) or "").strip() == _提取消息文本(原文):
            媒体[字段] = 显示内容


def _引用负载候选(消息: Any) -> list[Any]:
    """读取官方负载及已知包装，不遍历任意对象或递归消息元素。"""
    候选: list[Any] = []
    待检查 = [消息]
    已见: set[int] = set()
    while 待检查 and len(候选) < 8:
        当前 = 待检查.pop(0)
        if 当前 is None or id(当前) in 已见:
            continue
        已见.add(id(当前))
        结构 = _解析消息结构(当前)
        当前 = 结构 if 结构 is not None else 当前
        候选.append(当前)
        for 字段 in ("raw_data", "d", "data", "payload", "message"):
            嵌套 = _读取字段(当前, 字段)
            if isinstance(嵌套, (dict, str)):
                待检查.append(嵌套)
    return 候选


def _提取消息场景索引(消息: Any, 字段: str) -> str:
    """区分消息自身 msg_idx 与被引用的 ref_msg_idx；保留索引中的加号。"""
    if 字段 not in {"msg_idx", "ref_msg_idx"}:
        return ""
    规则 = re.compile(r"(?:^|[?&])" + 字段 + r"=([^&]+)")
    for 当前 in _引用负载候选(消息):
        场景 = _读取字段(当前, "message_scene") or {}
        if isinstance(场景, str):
            场景 = _解析消息结构(场景) or {}
        扩展 = _读取字段(场景, "ext")
        if isinstance(扩展, str):
            扩展 = [扩展]
        if not isinstance(扩展, (list, tuple)):
            continue
        for 项 in 扩展[:32]:
            匹配 = 规则.search(项) if isinstance(项, str) else None
            if 匹配:
                from urllib.parse import unquote

                return _规范消息ID(unquote(匹配.group(1)))
    return ""


def _提取REFIDX(消息: Any) -> str:
    """从官方 message_scene.ext.msg_idx 提取消息自身的引用索引。"""
    # 扫描一整个会话的引用时，普通原文无需逐条解码；转义键仍走完整解析。
    if isinstance(消息, str) and "message_scene" not in 消息 and "\\" not in 消息:
        return ""
    return _提取消息场景索引(消息, "msg_idx")


def _提取内嵌引用预览(原始消息: Any) -> dict[str, Any] | None:
    """仅取首个官方引用元素的可见摘要；不将随附快照伪装成可定位原消息。"""
    def 文本(值: Any, 上限: int) -> str:
        if not isinstance(值, str):
            return ""
        return "".join(
            字符 for 字符 in 值[:上限]
            if 字符 in "\n\t" or not (ord(字符) < 32 or 127 <= ord(字符) <= 159)
        )

    for 当前 in _引用负载候选(原始消息):
        元素列表 = _读取字段(当前, "msg_elements")
        if not isinstance(元素列表, (list, tuple)) or not 元素列表:
            continue
        元素 = 元素列表[0]
        if not isinstance(元素, dict) and not isinstance(_解析消息结构(元素), dict):
            continue
        是引用 = (
            _读取字段(当前, "message_type") in (103, "103")
            or _读取字段(元素, "message_type") in (103, "103")
            or bool(_读取字段(_读取字段(当前, "message_reference"), "message_id"))
        )
        if not 是引用:
            continue
        正文 = 文本(_读取字段(元素, "content"), 4096)
        # 兼容适配器展开文本，只取第一层正文，不把关联消息树当作引用全文。
        if re.match(r"^\s*===\s*消息\s*\d+\s*===", 正文):
            匹配 = re.search(r"\[消息内容\][ \t]*(.*?)(?=\r?\n[ \t]*\[(?:消息类型|关联消息)\]|$)", 正文, re.DOTALL)
            正文 = 匹配.group(1) if 匹配 else ""
        正文 = _提取消息文本(正文)
        正文 = re.sub(r"!\[[^\]\n]*\]\((?:https?:)?//[^\s)]+\)", "[图片]", 正文, flags=re.IGNORECASE)
        正文 = _媒体占位规则.sub(lambda 匹配: f"[{匹配.group(1)}]", 正文)
        附件列表 = _读取字段(元素, "attachments")
        if isinstance(附件列表, (list, tuple)):
            正文 = _清理附件标签文字(正文, {"items": [
                {"content_type": _读取字段(附件, "content_type"), "type": _读取字段(附件, "type")}
                for 附件 in 附件列表[:8]
            ]})
            for 附件 in 附件列表[:8]:
                类型 = 文本(_读取字段(附件, "content_type") or _读取字段(附件, "type"), 80).lower()
                占位 = "[图片]" if 类型.startswith("image") or 类型 in {"img", "图片"} else (
                    "[视频]" if 类型.startswith("video") or 类型 == "视频" else (
                        "[语音]" if 类型.startswith("audio") or 类型 in {"voice", "语音", "音频"} else "[文件]"
                    )
                )
                if 占位 not in 正文:
                    正文 = (正文 + " " + 占位).strip()
        if not 正文.strip():
            continue
        作者 = _读取字段(元素, "author") or {}
        用户 = next((文本(_读取字段(作者, 字段), 128).strip() for 字段 in ("member_openid", "user_openid", "id") if 文本(_读取字段(作者, 字段), 128).strip()), "")
        原昵称 = next((_读取字段(作者, 字段) for 字段 in ("username", "nickname") if isinstance(_读取字段(作者, 字段), str) and _读取字段(作者, 字段)), "")
        昵称 = _有效用户昵称(文本(原昵称, 255), 用户)
        return {
            "preview_only": True, "message_id": "", "refidx": "",
            "user_id": 用户, "nickname": 昵称,
            "nickname_blank": bool(_明确空白昵称(原昵称)) and not bool(昵称),
            "is_self": False, "content": 文本(正文, 600).strip(), "timestamp": "",
        }
    return None


def _提取引用候选(原始消息: Any) -> list[str]:
    """只收集官方明确指向被引用消息的完整索引，不从正文或索引片段推断。"""
    结果: list[str] = []

    def 加入(值: Any) -> None:
        if not isinstance(值, str):
            return
        标识 = _规范消息ID(值)
        if 标识 and len(标识) <= 512 and not any(ord(字) < 32 or ord(字) == 127 for 字 in 标识) and 标识 not in 结果:
            结果.append(标识)

    for 当前 in _引用负载候选(原始消息):
        加入(_读取字段(_读取字段(当前, "message_reference"), "message_id"))
        加入(_提取消息场景索引(当前, "ref_msg_idx"))
        元素列表 = _读取字段(当前, "msg_elements")
        if isinstance(元素列表, (list, tuple)) and 元素列表:
            元素 = 元素列表[0]
            if (
                _读取字段(当前, "message_type") in (103, "103")
                or _读取字段(元素, "message_type") in (103, "103")
                or bool(_读取字段(_读取字段(当前, "message_reference"), "message_id"))
            ):
                加入(_读取字段(元素, "msg_idx"))
    return 结果[:8]


def _补充记录引用索引(记录: dict[str, Any], 原始消息: Any = None) -> None:
    """接收与旧历史共用，只补缺失字段，不把引用索引写成消息自身 ID。"""
    原始消息 = 原始消息 if 原始消息 is not None else 记录.get("raw_message")
    引用负载 = 记录.pop("_reference_payload", None)
    # 引用候选、自身索引和预览共用解析后的结构。
    if isinstance(原始消息, (str, bytes)):
        原始消息 = _解析消息结构(原始消息)
    if isinstance(引用负载, (str, bytes)):
        引用负载 = _解析消息结构(引用负载)
    候选 = _提取引用候选(原始消息) + _提取引用候选(引用负载)
    已有候选 = 记录.get("reference_ids")
    if isinstance(已有候选, list):
        候选.extend(值 for 值 in 已有候选[:8] if isinstance(值, str))
    引用ID = _规范消息ID(记录.get("reference_id"))
    候选 = list(dict.fromkeys(
        标识 for 值 in [引用ID, *候选]
        if isinstance(值, str) and (标识 := _规范消息ID(值)) and len(标识) <= 512
        and not any(ord(字) < 32 or ord(字) == 127 for 字 in 标识)
    ))[:8]
    记录["reference_id"] = 候选[0] if 候选 else ""
    if 候选:
        记录["reference_ids"] = 候选
    记录["refidx"] = _规范消息ID(记录.get("refidx")) or _提取REFIDX(原始消息)
    # SQL 历史投影保留有界首层引用，独立于已截断的原始预览。
    预览 = _提取内嵌引用预览(引用负载) or _提取内嵌引用预览(原始消息)
    if 预览:
        记录["reference_preview"] = 预览


def _引用作用域匹配(记录: dict[str, Any], 会话标识: str, 类型: str, appid: str) -> bool:
    return (
        isinstance(记录, dict)
        and str(记录.get("_session") or 会话标识).strip() == 会话标识
        and str(记录.get("chat_type") or 类型).strip() == 类型
        and str(记录.get("appid") or "").strip() == appid
    )


def _引用会话AppID(会话标识: str, 消息列表: list[dict[str, Any]]) -> str:
    缓存AppID = str((消息缓存.get(会话标识) or {}).get("appid") or "").strip()
    if 缓存AppID:
        return 缓存AppID
    应用列表 = {str(项.get("appid") or "").strip() for 项 in 消息列表 if isinstance(项, dict)}
    return next(iter(应用列表)) if len(应用列表) == 1 else ""


def _引用消息摘要(记录: dict[str, Any]) -> dict[str, Any]:
    """仅返回可显示文本和身份索引，不返回媒体 URL、归档、令牌或原始负载。"""
    用户标识 = str(记录.get("user_id") or "").strip()
    来源 = str(记录.get("source") or "").strip()
    自身消息 = bool(记录.get("is_self")) or 来源.startswith("bot_") or 来源 == "web_panel"
    昵称 = _有效用户昵称(记录.get("nickname"), 用户标识)
    if not 昵称 and 自身消息:
        昵称 = str(记录.get("nickname") or "").strip()
        if _明确空白昵称(昵称) or any(ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 昵称):
            昵称 = ""
    正文 = _提取消息文本(_媒体文字去占位(_消息列表摘要(记录)))
    正文 = _媒体占位规则.sub(lambda 匹配: f"[{匹配.group(1)}]", 正文)
    正文 = re.sub(r"!\[[^\]\n]*\]\((?:https?:)?//[^\s)]+\)", "[图片]", 正文, flags=re.IGNORECASE)
    return {
        "nickname": 昵称,
        "nickname_blank": bool(记录.get("nickname_blank") or _明确空白昵称(记录.get("nickname"))) and not bool(昵称),
        "user_id": 用户标识,
        "is_self": 自身消息,
        "content": 正文[:600],
        "timestamp": str(记录.get("timestamp") or ""),
        "message_id": _规范消息ID(记录.get("message_id")),
        "refidx": _规范消息ID(记录.get("refidx")),
    }


def _构造引用映射(
    会话标识: str, 类型: str, appid: str, 消息列表: list[dict[str, Any]], *,
    允许数据库: bool = True, 允许成员缓存: bool = True,
) -> dict[str, dict[str, Any]]:
    """当前会话按 message_id/refidx 双键查找；页外引用一次最多补查 100 项。"""
    会话标识 = str(会话标识 or "").strip()
    类型 = str(类型 or "group").strip()
    appid = str(appid or "").strip()
    if not 会话标识 or 类型 not in {"group", "user"}:
        return {}
    引用候选: dict[str, set[str]] = {}
    for 项 in 消息列表:
        if not _引用作用域匹配(项, 会话标识, 类型, appid):
            continue
        _补充记录引用索引(项)
        项["reference_conflict"] = False
        标识 = _规范消息ID(项.get("reference_id"))
        if 标识 and (标识 in 引用候选 or len(引用候选) < 100):
            引用候选.setdefault(标识, set()).update(项.get("reference_ids") or [标识])
    引用标识 = list(dict.fromkeys(值 for 候选 in 引用候选.values() for 值 in sorted(候选)))
    if not 引用标识:
        return {}
    目标标识 = set(引用标识)
    索引: dict[str, dict[str, Any]] = {}
    冲突: set[str] = set()

    def 加入(记录: dict[str, Any]) -> None:
        if not _引用作用域匹配(记录, 会话标识, 类型, appid):
            return
        消息ID = _规范消息ID(记录.get("message_id"))
        自身索引 = _规范消息ID(记录.get("refidx")) or _提取REFIDX(记录.get("raw_message"))
        别名列表 = [别名 for 别名 in (消息ID, 自身索引) if 别名 and 别名 in 目标标识]
        if not 别名列表:
            return
        # 命中的引用目标仅需自身索引和顶层昵称，完整消息始终只读。
        记录 = {**记录, "refidx": 自身索引}
        for 别名 in 别名列表:
            已有 = 索引.get(别名)
            if 已有 and (消息ID or 自身索引) != (_规范消息ID(已有.get("message_id")) or _规范消息ID(已有.get("refidx"))):
                冲突.add(别名)
            else:
                索引.setdefault(别名, 记录)

    for 项 in 消息列表:
        加入(项)
    缓存会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    for 项 in list(缓存会话.get("messages") or []):
        加入(项)
    缺失 = [标识 for 标识 in 引用标识 if 标识 not in 索引 and 标识 not in 冲突][:100]
    读取 = getattr(_消息存储, "批量读取引用消息", None) if 允许数据库 else None
    if 缺失 and callable(读取):
        try:
            for 项 in 读取(会话标识, 缺失, 类型, appid) or []:
                加入(项)
        except Exception as 异常:
            logger.debug("消息引用摘要读取失败：错误类型=%s", type(异常).__name__)
    结果: dict[str, dict[str, Any]] = {}
    for 标识, 候选 in 引用候选.items():
        目标表 = {
            _规范消息ID(索引[值].get("message_id")) or _规范消息ID(索引[值].get("refidx")): 索引[值]
            for 值 in 候选 if 值 in 索引
        }
        # 不同明确索引若命中不同原消息，保留快照，不以优先级掩盖冲突。
        if 候选 & 冲突 or len(目标表) > 1:
            for 项 in 消息列表:
                if _引用作用域匹配(项, 会话标识, 类型, appid) and 项.get("reference_id") == 标识:
                    项["reference_conflict"] = True
            continue
        if len(目标表) == 1:
            目标 = next(iter(目标表.values()))
            _补充记录昵称状态(目标, 允许缓存=允许成员缓存)
            结果[标识] = _引用消息摘要(目标)
    return 结果


def _附件内容类型(附件: Any, 地址: str = "") -> str:
    类型 = str(_读取附件字段(附件, "content_type", "mime_type", "type", "media_type") or "").strip().lower()
    if not 类型.startswith(("image", "video", "audio", "voice")):
        import mimetypes
        名称 = str(_读取附件字段(附件, "filename", "file_name", "name") or _解析网址(地址).path)
        后缀 = Path(名称).suffix.lower()
        推断类型 = {
            ".jfif": "image/jpeg", ".jpe": "image/jpeg", ".heic": "image/heic", ".heif": "image/heif",
            ".avif": "image/avif", ".jxl": "image/jxl", ".tif": "image/tiff", ".tiff": "image/tiff",
            ".silk": "audio/silk", ".amr": "audio/amr",
        }.get(后缀) or mimetypes.guess_type(名称)[0] or ""
        if 推断类型.startswith(("image/", "video/", "audio/")):
            类型 = 推断类型
    return 类型


def _附件身份字段(附件: Any) -> tuple[str, str, str, str]:
    """只取附件身份元数据，不读取消息场景中的认证信息。"""
    地址 = _清理媒体地址(_读取附件字段(附件, "src", "url", "download_url", "file_url", "voice_wav_url"))
    名称 = str(_读取附件字段(附件, "name", "filename", "file_name") or "").strip()
    类型 = _附件内容类型(附件, 地址)
    if 类型.startswith("image") or 类型 in {"图片", "img"}:
        类型 = "image"
    elif 类型.startswith("video") or 类型 == "视频":
        类型 = "video"
    elif 类型.startswith(("audio", "voice")) or 类型 in {"语音", "音频"}:
        类型 = "audio"
    elif 类型:
        类型 = "file"
    大小 = _读取附件字段(附件, "size")
    try:
        大小 = str(int(大小)) if 大小 is not None and int(大小) >= 0 else ""
    except (TypeError, ValueError, OverflowError):
        大小 = ""
    return 地址, 类型, 名称, 大小


def _QQ附件换签身份(地址: str) -> tuple[str, str, str, str] | None:
    """只识别官方同一下载地址的 rkey 换签，其余 URL 字节保持一致。"""
    if not 地址 or len(地址) > 8192 or re.search(r"[\x00-\x20\x7f]", 地址):
        return None
    try:
        解析 = _解析网址(地址)
        if (
            解析.scheme != "https"
            or 解析.hostname != "multimedia.nt.qq.com.cn"
            or 解析.path != "/download"
            or 解析.username is not None
            or 解析.password is not None
            or 解析.port not in (None, 443)
            or 解析.fragment
        ):
            return None
    except (TypeError, ValueError):
        return None
    字段: dict[str, list[str]] = {}
    稳定参数: list[str] = []
    for 参数 in 解析.query.split("&"):
        键, 等号, 值 = 参数.partition("=")
        # 不归一化编码、顺序或其它参数，也不接受编码后的重复 rkey 键。
        if not 等号 or not re.fullmatch(r"[A-Za-z0-9_]+", 键):
            return None
        字段.setdefault(键, []).append(值)
        稳定参数.append("rkey=" if 键 == "rkey" else 参数)
    if (
        len(字段.get("rkey", [])) != 1
        or not 字段["rkey"][0]
        or len(字段.get("appid", [])) != 1
        or not re.fullmatch(r"[0-9]+", 字段["appid"][0])
        or len(字段.get("fileid", [])) != 1
        or not 字段["fileid"][0]
        or ("spec" in 字段 and (len(字段["spec"]) != 1 or not 字段["spec"][0]))
    ):
        return None
    return 解析.scheme, 解析.netloc, 解析.path, "&".join(稳定参数)


def _附件匹配索引(已有: list[Any], 新项: list[Any]) -> dict[int, int]:
    """依次匹配确切地址、严格 QQ 换签及缺地址同名项；每个旧项只匹配一次。"""
    旧身份 = [_附件身份字段(项) for 项 in 已有]
    新身份 = [_附件身份字段(项) for 项 in 新项]
    旧换签身份 = [_QQ附件换签身份(项[0]) for 项 in 旧身份]
    新换签身份 = [_QQ附件换签身份(项[0]) for 项 in 新身份]
    结果: dict[int, int] = {}
    已使用: set[int] = set()
    for 阶段 in ("exact", "renewed", "missing"):
        for 新序号, (新地址, 新类型, 新名称, 新大小) in enumerate(新身份):
            if 新序号 in 结果:
                continue
            for 旧序号, (旧地址, 旧类型, 旧名称, 旧大小) in enumerate(旧身份):
                if 旧序号 in 已使用 or (旧类型 and 新类型 and 旧类型 != 新类型):
                    continue
                if 阶段 == "exact":
                    相同 = bool(新地址 and 新地址 == 旧地址)
                elif 阶段 == "renewed":
                    相同 = bool(
                        新地址 != 旧地址
                        and 新换签身份[新序号]
                        and 新换签身份[新序号] == 旧换签身份[旧序号]
                        and not (旧大小 and 新大小 and 旧大小 != 新大小)
                    )
                else:
                    相同 = (
                        not (旧地址 and 新地址)
                        and bool(新名称 and 新名称 == 旧名称)
                        and not (旧大小 and 新大小 and 旧大小 != 新大小)
                    )
                if 相同:
                    结果[新序号] = 旧序号
                    已使用.add(旧序号)
                    break
    return 结果


def 清理网页媒体内部字段(媒体: Any) -> Any:
    """递归移除历史归档身份、票据和直链缓存，不改原记录。"""
    if isinstance(媒体, dict):
        return {
            字段: 清理网页媒体内部字段(值)
            for 字段, 值 in 媒体.items()
            if 字段 not in {"_lanzou_archive", "_lanzou_archives", "_quark_archives", "_imgbed_archives"}
        }
    if isinstance(媒体, list):
        return [清理网页媒体内部字段(值) for 值 in 媒体]
    return 媒体


def _媒体项目列表(媒体: Any) -> list[dict[str, Any]]:
    if not isinstance(媒体, dict):
        return []
    项目列表 = 媒体.get("items")
    if isinstance(项目列表, list) and 项目列表:
        return [dict(项目) for 项目 in 项目列表 if isinstance(项目, dict)]
    项目 = {
        字段: 值
        for 字段, 值 in 媒体.items()
        if 字段 not in {"items", "_lanzou_archive", "_lanzou_archives", "_quark_archives", "_imgbed_archives"}
    }
    地址, _, 名称, _ = _附件身份字段(项目)
    return [项目] if 地址 or 名称 else []


def _合并媒体项目列表(*媒体列表: Any) -> list[dict[str, Any]]:
    合并结果: list[dict[str, Any]] = []
    for 媒体 in 媒体列表:
        新项目 = _媒体项目列表(媒体)
        匹配 = _附件匹配索引(合并结果, 新项目)
        for 序号, 项目 in enumerate(新项目):
            if 序号 in 匹配:
                已有项 = 合并结果[匹配[序号]]
                旧地址 = _附件身份字段(已有项)[0]
                换签身份 = _QQ附件换签身份(旧地址)
                地址字段 = ("src", "url", "download_url", "file_url", "voice_wav_url")
                新地址列表 = list(dict.fromkeys(
                    _清理媒体地址(项目[字段]) for 字段 in 地址字段 if 项目.get(字段)
                ))
                更新地址 = ""
                if 换签身份 and 新地址列表 and all(_QQ附件换签身份(值) == 换签身份 for 值 in 新地址列表):
                    不同地址 = [值 for 值 in 新地址列表 if 值 != 旧地址]
                    if 新地址列表[0] != 旧地址:
                        更新地址 = 新地址列表[0]
                    elif len(不同地址) == 1:
                        更新地址 = 不同地址[0]
                已有项.update({键: 值 for 键, 值 in 项目.items() if 值 not in (None, "")})
                if 更新地址:
                    # src 的读取优先级最高；同步同一资源别名，保留其它资源原地址。
                    for 字段 in 地址字段:
                        if 字段 == "src" or _QQ附件换签身份(_清理媒体地址(已有项.get(字段))) == 换签身份:
                            已有项[字段] = 更新地址
            else:
                合并结果.append(dict(项目))
    return 合并结果


def _同步媒体首项(媒体: dict[str, Any], 项目列表: list[dict[str, Any]]) -> None:
    if not 项目列表:
        return
    for 字段 in ("type", "media_type", "src", "url", "download_url", "name", "filename", "file_name", "content_type", "size", "width", "height"):
        媒体.pop(字段, None)
        if 字段 in 项目列表[0]:
            媒体[字段] = 项目列表[0][字段]


def _合并媒体记录(已有媒体: Any, 新媒体: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(已有媒体, dict):
        return dict(新媒体)
    合并媒体 = dict(已有媒体)
    for 字段, 值 in 新媒体.items():
        if 字段 not in {"items", "_lanzou_archive", "_lanzou_archives", "_quark_archives", "_imgbed_archives"} and 值 not in (None, ""):
            合并媒体[字段] = 值
    项目列表 = _合并媒体项目列表(已有媒体, 新媒体)
    新索引 = _附件匹配索引(项目列表, _媒体项目列表(新媒体))
    if len(项目列表) > 1 or isinstance(已有媒体.get("items"), list) or isinstance(新媒体.get("items"), list):
        合并媒体["items"] = 项目列表
    _同步媒体首项(合并媒体, 项目列表)
    if isinstance(新媒体.get("text_segments"), list):
        合并媒体["text_segments"] = [
            {**段, "media_index": 新索引[段["media_index"]]}
            if isinstance(段, dict) and isinstance(段.get("media_index"), int) and 段["media_index"] in 新索引
            else 段
            for 段 in 新媒体["text_segments"]
        ]
    for 归档字段 in ("_lanzou_archives", "_quark_archives", "_imgbed_archives"):
        已有归档 = 已有媒体.get(归档字段)
        新归档 = 新媒体.get(归档字段)
        归档列表 = dict(已有归档) if isinstance(已有归档, dict) else {}
        for 索引, 归档 in (新归档 if isinstance(新归档, dict) else {}).items():
            try:
                目标 = 新索引[int(索引)]
            except (ValueError, TypeError, KeyError):
                continue
            归档列表.setdefault(str(目标), 归档)
        if 归档字段 == "_lanzou_archives" and not isinstance(已有媒体.get("_lanzou_archive"), dict):
            if isinstance(新媒体.get("_lanzou_archive"), dict) and 0 in 新索引:
                归档列表.setdefault(str(新索引[0]), 新媒体["_lanzou_archive"])
        if 归档列表:
            合并媒体[归档字段] = 归档列表
    if isinstance(已有媒体.get("_lanzou_archive"), dict):
        合并媒体["_lanzou_archive"] = 已有媒体["_lanzou_archive"]
    return 合并媒体


def _打包媒体项目(项目列表: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not 项目列表:
        return None
    结果 = dict(项目列表[0])
    if len(项目列表) > 1:
        结果["items"] = [dict(项目) for 项目 in 项目列表]
    return 结果


def _提取附件列表(消息: Any) -> list[Any]:
    """读取官方附件及递归 msg_elements；合并包装镜像，但保留同源多次附件。"""
    节点上限, 附件上限, 深度上限 = 512, 256, 12
    已解析: dict[int, tuple[Any, list[Any]]] = {}
    活动节点: set[int] = set()
    节点数 = 0

    def 合并镜像(来源列表: list[list[Any]]) -> list[Any]:
        # 每个来源只匹配一次已有项，保留同源重复；缺地址附件也保留原始位置。
        结果: list[Any] = []
        for 来源 in 来源列表:
            有效附件 = []
            for 附件 in 来源[:附件上限]:
                项目 = _解析消息结构(附件)
                项目 = 项目 if 项目 is not None else 附件
                地址, _, 名称, _ = _附件身份字段(项目)
                if 地址 or 名称:
                    有效附件.append(项目)
            匹配 = _附件匹配索引(结果, 有效附件)
            for 序号, 附件 in enumerate(有效附件):
                if 序号 not in 匹配:
                    结果.append(附件)
                else:
                    旧地址 = _附件身份字段(结果[匹配[序号]])[0]
                    新地址 = _附件身份字段(附件)[0]
                    换签身份 = _QQ附件换签身份(旧地址)
                    if 新地址 and (
                        not 旧地址
                        or 新地址 != 旧地址 and 换签身份 and 换签身份 == _QQ附件换签身份(新地址)
                    ):
                        # 镜像中晚到的完整节点携带新 rkey，保留其元数据和原始结构。
                        结果[匹配[序号]] = 附件
                if len(结果) >= 附件上限:
                    return 结果
        return 结果

    def 遍历(当前: Any, 深度: int) -> list[Any]:
        nonlocal 节点数
        if 当前 is None or 深度 > 深度上限:
            return []
        标识 = id(当前)
        if 标识 in 活动节点:
            return []
        if 标识 in 已解析:
            return 已解析[标识][1]
        if 节点数 >= 节点上限:
            return []
        节点数 += 1
        活动节点.add(标识)
        try:
            结构 = _解析消息结构(当前)
            结构 = 结构 if 结构 is not None else 当前
            来源列表: list[list[Any]] = []
            for 字段 in ("attachments", "attachment", "files"):
                值 = _读取字段(结构, 字段)
                解析结果 = _解析消息结构(值)
                值 = 解析结果 if 解析结果 is not None else 值
                if isinstance(值, (list, tuple)):
                    项目 = list(值[:附件上限])
                elif isinstance(值, dict) and not any(
                    键 in 值 for 键 in ("url", "download_url", "file_url", "src", "content_type", "mime_type", "filename", "file_name", "name")
                ):
                    项目 = list(值.values())[:附件上限]
                else:
                    项目 = [值] if 值 is not None else []
                来源列表.append(项目)
            # 只遍历协议容器，不把头像、ARK 预览图或任意正文 URL 当作原附件。
            for 字段 in ("raw_data", "data", "payload", "event", "message", "d"):
                值 = _读取字段(结构, 字段)
                if 值 is not None and not isinstance(值, (int, float, bool)):
                    来源列表.append(遍历(值, 深度 + 1))
            元素 = _读取字段(结构, "msg_elements")
            解析元素 = _解析消息结构(元素)
            元素 = 解析元素 if 解析元素 is not None else 元素
            if isinstance(元素, (list, tuple)):
                子附件: list[Any] = []
                for 子元素 in 元素[:节点上限]:
                    子附件.extend(遍历(子元素, 深度 + 1))
                    if len(子附件) >= 附件上限:
                        break
                来源列表.append(子附件[:附件上限])
            结果 = 合并镜像(来源列表)
            已解析[标识] = (当前, 结果)
            return 结果
        finally:
            活动节点.discard(标识)

    return 遍历(消息, 0)


def _读取附件字段(附件: Any, *字段名: str) -> Any:
    for 字段 in 字段名:
        值 = _读取字段(附件, 字段)
        if 值 not in (None, ""):
            return 值
    return None


def _清理媒体地址(地址: Any) -> str:
    return html.unescape(str(地址 or "").strip()).strip("<>[](){}，。；;、")


def _提取附件媒体(消息: Any) -> dict[str, Any] | None:
    """从 QQ 官方消息 attachments 提取图片/语音/视频/文件及元数据。"""
    try:
        媒体项目: list[dict[str, Any]] = []
        for 原附件 in _提取附件列表(消息):
            附件 = _解析消息结构(原附件) or 原附件
            类型值 = _附件内容类型(附件)
            地址 = _清理媒体地址(
                _读取附件字段(附件, "url", "download_url", "file_url", "src")
                or (_读取附件字段(附件, "voice_wav_url") if "voice" in 类型值 else "")
            )
            if not 地址 and not _附件身份字段(附件)[2]:
                continue
            类型值 = _附件内容类型(附件, 地址)
            if 类型值.startswith("image") or 类型值 in ("img", "图片"):
                媒体类型 = "图片"
            elif 类型值.startswith("video") or 类型值 in ("视频",):
                媒体类型 = "视频"
            elif 类型值.startswith("audio") or 类型值.startswith("voice") or 类型值 in ("语音",):
                媒体类型 = "语音"
            else:
                媒体类型 = "文件"
            媒体: dict[str, Any] = {"type": 媒体类型, "src": 地址, "text": ""}
            名称 = _读取附件字段(附件, "filename", "file_name", "name")
            if 名称 not in (None, ""):
                媒体["name"] = str(名称).strip()
            内容类型 = 类型值 if 类型值.startswith(("image/", "video/", "audio/")) else _读取附件字段(附件, "content_type", "mime_type")
            if 内容类型 not in (None, ""):
                媒体["content_type"] = str(内容类型).strip()
            for 字段 in ("size", "width", "height"):
                值 = _读取附件字段(附件, 字段)
                if 值 not in (None, ""):
                    媒体[字段] = 值
            媒体项目.append(媒体)
        return _打包媒体项目(媒体项目)
    except Exception:
        pass
    return None


def _提取媒体字段(内容: str, 消息: Any = None) -> dict[str, Any] | None:
    """提取媒体信息：优先附件，其次带 URL 的消息占位或 QQ 富媒体链接。"""
    附件媒体 = _提取附件媒体(消息) if 消息 is not None else None
    if 附件媒体:
        if not any(_附件身份字段(项)[0] for 项 in _媒体项目列表(附件媒体)):
            正文媒体 = _提取媒体字段(内容)
            if 正文媒体:
                附件媒体 = _打包媒体项目(_合并媒体项目列表(附件媒体, 正文媒体))
        return _补充Markdown图片位置(_补充媒体文字位置(附件媒体, 内容), 内容)
    if not 内容:
        return None
    小写内容 = 内容.casefold()
    if "[" in 内容 and "]" in 内容 and ("http://" in 小写内容 or "https://" in 小写内容 or "//" in 内容):
        匹配列表 = list(_媒体占位规则.finditer(内容))
        if 匹配列表:
            媒体项目 = [
                {"type": 匹配.group(1), "src": _清理媒体地址(匹配.group(2)), "text": ""}
                for 匹配 in 匹配列表
                if _清理媒体地址(匹配.group(2))
            ]
            媒体 = _打包媒体项目(媒体项目)
            if 媒体:
                文本 = 内容
                for 匹配 in reversed(匹配列表):
                    文本 = 文本[: 匹配.start()] + 文本[匹配.end() :]
                媒体["text"] = 文本.strip()
                return _补充Markdown图片位置(_补充媒体文字位置(媒体, 内容), 内容)
    if not any(域名 in 小写内容 for 域名 in _QQ图片域名片段):
        return None
    图片标记 = list(re.finditer(r"!\[[^\]\n]*\]\((https?://[^\s)]+)\)", 内容, re.IGNORECASE))
    地址匹配 = [(匹配.start(), 匹配.group(1)) for 匹配 in 图片标记
                if any(域名 in 匹配.group(1).lower() for 域名 in _QQ图片域名片段)]
    匹配列表 = [匹配 for 匹配 in _QQ图片域名.finditer(内容)
                if not any(标记.start() <= 匹配.start() < 标记.end() for 标记 in 图片标记)]
    地址匹配.extend((匹配.start(), 匹配.group(0)) for 匹配 in 匹配列表)
    地址匹配.sort(key=lambda 项: 项[0])
    if 地址匹配:
        媒体项目 = [
            {"type": "图片", "src": _清理媒体地址(地址), "text": ""}
            for _, 地址 in 地址匹配
            if _清理媒体地址(地址)
        ]
        媒体 = _打包媒体项目(媒体项目)
        if 媒体:
            文本 = 内容
            for 匹配 in reversed(匹配列表):
                文本 = 文本[: 匹配.start()] + 文本[匹配.end() :]
            媒体["text"] = 文本.strip()
            return _补充Markdown图片位置(_补充媒体文字位置(媒体, 内容), 内容)
    return None


def _提取成员标识(消息: Any, 类型: str) -> str:
    """从 QQ 官方消息对象提取成员 openid。"""
    作者 = _读取字段(消息, "author")
    if 类型 == "user":
        标识 = _读取字段(作者, "user_openid") or _读取字段(作者, "id")
    else:
        标识 = _读取字段(作者, "member_openid") or _读取字段(作者, "id")
    return str(标识 or "").strip()


def _提取成员昵称(消息: Any) -> str:
    """从 QQ 官方消息提取昵称（botpy 修补后 author 已带 username）。"""
    作者 = _读取字段(消息, "author") or {}
    成员 = _读取字段(消息, "member")
    成员标识 = _提取成员标识(消息, "group") or _提取成员标识(消息, "user")
    for 来源, 字段列表 in (
        (作者, ("username", "member_name", "nickname", "user_name", "name")),
        (消息, ("username", "member_name", "nickname", "dear_remark", "user_name", "name")),
        (成员, ("nick", "nickname", "member_name", "username", "name")),
    ):
        for 字段 in 字段列表:
            昵称 = _有效用户昵称(_读取字段(来源, 字段), 成员标识)
            if 昵称:
                return 昵称
    return ""


def _提取QQ群作者资料(消息: Any, 成员标识: str, 群标识: str) -> tuple[str, str]:
    """只读当前官方群消息的 author，不从提及、引用或成员列表取资料。"""
    if not 成员标识 or not 群标识:
        return "", ""
    待查 = [(消息, 0)]
    已查: set[int] = set()
    昵称 = 头像 = ""
    while 待查 and len(已查) < 16:
        当前, 深度 = 待查.pop(0)
        当前 = _解析消息结构(当前) or 当前
        if 当前 is None or isinstance(当前, (str, bytes)) or id(当前) in 已查:
            continue
        已查.add(id(当前))
        当前群 = _读取字段(当前, "group_openid")
        if 当前群 and 当前群 != 群标识:
            continue
        if _提取成员标识(当前, "group") == 成员标识:
            作者 = _读取字段(当前, "author")
            群昵称 = _读取字段(作者, "member_nickname")
            原头像 = _读取字段(作者, "avatar")
            if not 昵称 and isinstance(群昵称, str):
                昵称 = _有效用户昵称(群昵称, 成员标识)
            if not 头像 and isinstance(原头像, str):
                头像 = _规范QQ群作者头像(原头像)
            if 昵称 and 头像:
                break
        if 深度 < 3:
            for 字段 in ("raw_data", "d", "data", "event", "payload"):
                子项 = _读取字段(当前, 字段)
                if 子项 is not None:
                    待查.append((子项, 深度 + 1))
    return 昵称, 头像


def _规范QQ群作者头像(值: str) -> str:
    地址 = 值.strip()
    if not 地址 or len(地址) > 1024 or any(c.isspace() or ord(c) < 32 for c in 地址):
        return ""
    if 地址.startswith("//"):
        地址 = "https:" + 地址
    try:
        解析地址 = _解析网址(地址)
        if 解析地址.scheme in {"https", "http"} and 解析地址.hostname and 解析地址.username is None and 解析地址.password is None:
            return 地址
    except ValueError:
        pass
    return ""


_群头像字段 = ("group_avatar", "group_avatar_url", "avatar", "avatar_url")


def _群资料头像(资料: dict[str, Any]) -> str:
    """仅从已校验的本群资料提取群图，不使用发言成员或机器人头像。"""
    for 字段 in _群头像字段:
        值 = 资料.get(字段)
        if isinstance(值, str) and (地址 := _规范QQ群作者头像(值)):
            return 地址
    return ""


def _提取成员头像(消息: Any) -> str:
    """读取官方事件扩展中的头像地址，不调用其他适配器接口。

    标准官方群事件不保证头像字段；新旧 AstrBot/botpy 版本可能把它
    放在 ``author``、``member``、``user`` 或 ``raw_data.d`` 中，且别名
    可能是 ``avatar_url``。限定遍历深度和字段，避免把整个消息对象
    转字符串，也避免误把正文中的 URL 当成头像。
    """
    待检查: list[tuple[Any, int]] = [(消息, 0)]
    已检查: set[int] = set()
    嵌套字段 = (
        "raw_data",
        "data",
        "payload",
        "event",
        "message",
        "d",
        "author",
        "member",
        "user",
        "profile",
    )
    头像字段 = ("avatar", "avatar_url", "avatarUrl", "icon")

    def 取地址(值: Any) -> str:
        if isinstance(值, dict):
            值 = (
                值.get("url")
                or 值.get("src")
                or 值.get("href")
                or 值.get("value")
            )
        return _规范QQ群作者头像(值) if isinstance(值, str) else ""

    while 待检查:
        当前, 深度 = 待检查.pop()
        if 当前 in (None, "") or 深度 > 5:
            continue
        if isinstance(当前, (dict, list, tuple, set)):
            对象键 = id(当前)
            if 对象键 in 已检查:
                continue
            已检查.add(对象键)
        for 字段 in 头像字段:
            地址 = 取地址(_读取字段(当前, 字段))
            if 地址:
                return 地址
        结构 = _解析消息结构(当前)
        if 结构 is not None and 结构 is not 当前:
            待检查.append((结构, 深度))
            continue
        if isinstance(当前, dict):
            for 字段 in 嵌套字段:
                值 = 当前.get(字段)
                if 值 not in (None, ""):
                    待检查.append((值, 深度 + 1))
        elif isinstance(当前, (list, tuple, set)):
            待检查.extend((值, 深度 + 1) for 值 in 当前)
        else:
            for 字段 in 嵌套字段:
                值 = _读取字段(当前, 字段)
                if 值 not in (None, ""):
                    待检查.append((值, 深度 + 1))
    return ""


def _记录成员资料(
    会话标识: str,
    成员标识: str,
    昵称: str,
    是机器人: bool | None = None,
    角色: str = "",
    头像: str = "",
    回填系统消息: bool = True,
    appid: str = "",
) -> None:
    if not 成员标识:
        return
    昵称 = _有效用户昵称(昵称, 成员标识)
    appid = str(appid or "").strip()
    会话资料 = _取得成员资料表(会话标识)
    旧资料 = 会话资料.get(成员标识)
    原昵称 = _有效用户昵称(旧资料.get("nickname"), 成员标识) if 回填系统消息 and isinstance(旧资料, dict) else ""
    if appid and 成员标识 in 会话资料 and (
        not isinstance(旧资料, dict) or str(旧资料.get("appid") or "").strip() != appid
    ):
        旧资料 = 会话资料[成员标识] = {}
        原昵称 = ""
    if 成员标识 not in 会话资料:
        while len(会话资料) >= 成员资料每会话上限:
            try:
                会话资料.pop(next(iter(会话资料)))
            except (StopIteration, RuntimeError):
                break
        会话资料[成员标识] = {
            "nickname": 昵称 or "",
            "is_bot": 是机器人 if isinstance(是机器人, bool) else None,
            "role": str(角色 or ""),
            "avatar": str(头像 or "").strip(),
            "appid": appid,
        }
    else:
        if 昵称:
            会话资料[成员标识]["nickname"] = 昵称
        if isinstance(是机器人, bool):
            会话资料[成员标识]["is_bot"] = 是机器人
        if 角色:
            会话资料[成员标识]["role"] = str(角色 or "")
        if 头像:
            会话资料[成员标识]["avatar"] = str(头像).strip()
        if appid:
            会话资料[成员标识]["appid"] = appid
    if 旧资料 is None:
        _限制成员资料总量()
    if 回填系统消息 and 昵称 and not 是机器人 and 昵称 != 原昵称:
        _回填群成员系统昵称(会话标识, 成员标识, 昵称)


def _回填群成员系统昵称(会话标识: str, 成员标识: str, 昵称: str) -> None:
    """资料晚到时更新原系统消息，不另增消息、人数或未读。"""
    会话 = 消息缓存.get(会话标识) or {}
    if 会话.get("chat_type") != "group" or not _有效用户昵称(昵称, 成员标识):
        return
    应用 = str(会话.get("appid") or "").strip()
    for 记录 in 会话.get("messages") or ():
        if not isinstance(记录, dict) or 记录.get("source") not in {"group_member_join", "group_member_leave"} or 记录.get("is_self"):
            continue
        if 应用 and str(记录.get("appid") or "").strip() != 应用:
            continue
        if _有效用户昵称(记录.get("nickname"), str(记录.get("user_id") or "")):
            continue
        if 成员标识 not in _群成员系统消息候选标识(记录, 应用):
            continue
        记录["nickname"] = 昵称
        记录["nickname_blank"] = False
        if _消息数据库已配置():
            _排队消息持久化("message", dict(记录))
        _推送消息事件(记录, 会话)


def _群成员系统消息候选标识(记录: dict[str, Any], appid: str = "") -> list[str]:
    """明确 AppID 时只取事件自身别名；未知作用域兼容旧内存映射。"""
    群标识 = str(记录.get("_session") or "").strip()
    成员标识 = str(记录.get("user_id") or "").strip()
    候选 = [成员标识] if 成员标识 else []
    原始 = _解析消息结构(记录.get("raw_message"))
    if isinstance(原始, dict) and str(原始.get("group_openid") or 群标识).strip() == 群标识:
        # 系统消息自己的 user_openid 才是身份关联；不使用 operator 的资料。
        用户标识 = str(原始.get("user_openid") or "").strip()
        if 用户标识:
            候选.append(用户标识)
    if 群标识 and 成员标识 and not str(appid or "").strip():
        try:
            from 功能文件.管理功能.群聊功能.群列表工具 import 获取官方群用户标识

            用户标识 = str(获取官方群用户标识(群标识, 成员标识) or "").strip()
            if 用户标识:
                候选.append(用户标识)
        except Exception:
            pass
    return list(dict.fromkeys(候选))


def _补齐群成员系统消息昵称(消息列表: list[dict[str, Any]]) -> int:
    """历史读取/成员事件的工作线程批量补名；实时载荷不做数据库查询。"""
    待查 = []
    查询 = {}
    分组 = {}
    补齐数 = 0
    for 记录 in 消息列表:
        if not isinstance(记录, dict) or 记录.get("source") not in {"group_member_join", "group_member_leave"} or 记录.get("is_self"):
            continue
        成员标识 = str(记录.get("user_id") or "").strip()
        群标识 = str(记录.get("_session") or "").strip()
        if not 成员标识 or not 群标识 or _有效用户昵称(记录.get("nickname"), 成员标识):
            continue
        应用 = str(记录.get("appid") or "").strip()
        会话应用 = (
            str(_读取作用域会话缓存(群标识, "group", 应用).get("appid") or "").strip()
            if 应用 else ""
        )
        if 应用 and 会话应用 and 应用 != 会话应用:
            continue
        应用 = 应用 or 会话应用
        标识列表 = _群成员系统消息候选标识(记录, 应用)
        分组.setdefault((应用, 群标识), []).append((记录, 标识列表))
    for (应用, 群标识), 项目 in 分组.items():
        成员列表 = {标识 for _, 标识列表 in 项目 for 标识 in 标识列表}
        缓存 = _批量读取群缓存昵称(群标识, 成员列表, 应用)
        for 记录, 标识列表 in 项目:
            昵称 = next((缓存[标识] for 标识 in 标识列表 if 标识 in 缓存), "")
            if 昵称:
                记录["nickname"] = 昵称
                记录["nickname_blank"] = False
                补齐数 += 1
            elif 应用:
                待查.append((记录, 应用, 标识列表))
                for 标识 in 标识列表:
                    查询[(应用, 标识)] = {"appid": 应用, "user_id": 标识}
    if not 待查 or _消息存储 is None or not _消息数据库已配置():
        return 补齐数
    昵称表 = {}
    for 名称 in ("批量读取用户昵称", "批量读取用户最近群聊昵称"):
        读取 = getattr(_消息存储, 名称, None)
        if not callable(读取):
            continue
        未命中查询 = [项目 for 键, 项目 in 查询.items() if 键 not in 昵称表]
        if not 未命中查询:
            break
        try:
            for 键, 值 in (读取(未命中查询) or {}).items():
                if 键 in 查询 and _有效用户昵称(值, 键[1]):
                    昵称表.setdefault(键, 值)
        except Exception as 异常:
            logger.debug("群成员系统消息昵称补查失败：错误类型=%s", type(异常).__name__)
    for 记录, 应用, 标识列表 in 待查:
        昵称 = next((昵称表[(应用, 标识)] for 标识 in 标识列表 if (应用, 标识) in 昵称表), "")
        if 昵称:
            记录["nickname"] = 昵称
            记录["nickname_blank"] = False
            补齐数 += 1
    return 补齐数


def _取得成员资料表(会话标识: str) -> dict[str, dict[str, Any]]:
    # 按最近写入顺序保留活跃会话，避免私聊用户离开消息窗口后长期累积。
    表 = 成员资料缓存.pop(会话标识, {})
    成员资料缓存[会话标识] = 表
    return 表


def _限制成员资料总量() -> None:
    if len(成员资料缓存) <= 缓存最大会话数 and len(成员资料缓存) * 成员资料每会话上限 <= 成员资料总上限:
        return
    总数 = sum(map(len, 成员资料缓存.values()))
    while 成员资料缓存 and (len(成员资料缓存) > 缓存最大会话数 or 总数 > 成员资料总上限):
        总数 -= len(成员资料缓存.pop(next(iter(成员资料缓存))))


def _裁剪成员资料缓存() -> None:
    """热重载后也限制旧模块遗留的成员资料数量。"""
    # 一次重建旧表，避免对大量已删除槽位反复从头扫描。
    保留 = {}
    剩余 = 成员资料总上限
    for 标识 in reversed(成员资料缓存):
        资料表 = 成员资料缓存[标识]
        if not isinstance(资料表, dict) or not 资料表:
            continue
        if len(资料表) > 成员资料每会话上限:
            资料表 = dict(list(资料表.items())[-成员资料每会话上限:])
        if len(资料表) > 剩余 or len(保留) >= 缓存最大会话数:
            break
        保留[标识] = 资料表
        剩余 -= len(资料表)
    成员资料缓存.clear()
    成员资料缓存.update(reversed(保留.items()))


def _私聊兜底昵称(会话标识: str) -> str:
    """私聊昵称无法从 QQ 官方事件/接口获取时，用 Elaina 同款可读兜底名。"""
    try:
        标识 = str(会话标识 or "").strip()
        if not 标识:
            return "未知用户"
        if len(标识) > 6:
            return "用户" + 标识[-6:]
        return "用户" + 标识
    except Exception:
        return "未知用户"


def _明确空白昵称(值: Any) -> bool:
    """区分明确非空的不可见昵称与字段缺失；控制字符只作为展示状态。"""
    return isinstance(值, str) and bool(值) and all(
        字符.isspace() or unicodedata.category(字符) in {"Cc", "Cf", "Zs", "Zl", "Zp"}
        for 字符 in 值
    )


def _提取私聊作者昵称(消息: Any, 用户标识: str = "") -> tuple[str, bool]:
    """只读私聊当前作者和原始事件包装，不扫描引用、群资料或保存昵称。"""
    待查 = [(消息, 0)]
    已查: set[int] = set()
    有空白 = False
    for _ in range(24):
        if not 待查:
            break
        当前, 深度 = 待查.pop(0)
        当前 = _解析消息结构(当前) or 当前
        if 当前 is None or isinstance(当前, (str, bytes)) or id(当前) in 已查:
            continue
        已查.add(id(当前))
        作者 = _读取字段(当前, "author")
        作者标识 = str(_读取字段(作者, "user_openid") or _读取字段(作者, "id") or "").strip()
        if 作者 is not None and (not 作者标识 or not 用户标识 or 作者标识 == 用户标识):
            for 字段 in ("username", "nickname", "user_name", "nick", "name"):
                值 = _读取字段(作者, 字段)
                昵称 = _有效用户昵称(值, 用户标识)
                if 昵称:
                    return 昵称, False
                if _明确空白昵称(值):
                    # 已明确提供的作者昵称是权威状态，不能再被旧别名补成可见名字。
                    return "", True
        if 深度 < 4:
            for 字段 in ("raw_data", "d", "data", "event", "payload"):
                子项 = _读取字段(当前, 字段)
                if 子项 is not None:
                    待查.append((子项, 深度 + 1))
    return "", 有空白


def _提取昵称展示状态(消息: Any, 用户标识: str = "") -> tuple[str, bool]:
    """有界读取作者及事件包装，任何有效别名优先于空白字段。"""
    待查 = [(消息, 0)]
    已查: set[int] = set()
    有空白 = False
    for _ in range(48):
        if not 待查:
            break
        当前, 深度 = 待查.pop(0)
        解析 = _解析消息结构(当前)
        当前 = 解析 if 解析 is not None else 当前
        if 当前 is None or isinstance(当前, (str, bytes)) or id(当前) in 已查:
            continue
        已查.add(id(当前))
        for 字段 in ("username", "member_name", "nickname", "dear_remark", "user_name", "name", "nick"):
            值 = _读取字段(当前, 字段)
            昵称 = _有效用户昵称(值, 用户标识)
            if 昵称:
                return 昵称, False
            有空白 = 有空白 or _明确空白昵称(值)
        if 深度 < 4:
            for 字段 in ("author", "member", "user", "raw_data", "d", "data", "event", "payload"):
                子项 = _读取字段(当前, 字段)
                if 子项 is not None:
                    待查.append((子项, 深度 + 1))
    return "", 有空白


def _补充记录昵称状态(记录: dict[str, Any], 原始消息: Any = None, *, 允许缓存: bool = True) -> None:
    """只补充展示标志/已提供的可见别名，不改原始事件或持久化结构。"""
    if not isinstance(记录, dict):
        return
    来源 = str(记录.get("source") or "")
    if 记录.get("is_self") or 来源.startswith("bot_") or 来源 == "web_panel" or _提取作者机器人状态(原始消息) is True:
        记录["nickname_blank"] = False
        return
    用户标识 = str(记录.get("user_id") or "")
    if 记录.get("chat_type") == "user":
        昵称, 空白 = _提取私聊作者昵称(
            原始消息 if 原始消息 is not None else 记录.get("raw_message"), 用户标识,
        )
        if 昵称:
            记录["nickname"] = 昵称
            记录["nickname_blank"] = False
        elif 空白:
            记录["nickname"] = ""
            记录["nickname_blank"] = True
        else:
            记录["nickname_blank"] = bool(记录.get("nickname_blank"))
            if 记录["nickname_blank"]:
                记录["nickname"] = ""
        return
    if 记录.get("chat_type") == "group" and 来源 == "qq_official":
        群昵称, 头像 = _提取QQ群作者资料(
            原始消息 if 原始消息 is not None else 记录.get("raw_message"),
            用户标识, str(记录.get("_session") or ""),
        )
        if 头像:
            记录["avatar"] = 头像
        if 群昵称:
            记录["nickname"] = 群昵称
            记录["nickname_blank"] = False
            return
    当前昵称 = _有效用户昵称(记录.get("nickname"), 用户标识)
    if 当前昵称:
        记录["nickname_blank"] = False
        return
    资料 = ((成员资料缓存.get(str(记录.get("_session") or "")) or {}).get(用户标识) or {}) if 允许缓存 else {}
    应用 = str(记录.get("appid") or "").strip()
    if 资料 and (not isinstance(资料, dict) or str(资料.get("appid") or "").strip() != 应用):
        资料 = {}
    缓存昵称 = _有效用户昵称(资料.get("nickname") or 资料.get("username"), 用户标识) if isinstance(资料, dict) else ""
    昵称, 空白 = _提取昵称展示状态(原始消息 if 原始消息 is not None else 记录.get("raw_message"), 用户标识)
    if 缓存昵称 or 昵称:
        记录["nickname"] = 缓存昵称 or 昵称
        记录["nickname_blank"] = False
    else:
        记录["nickname_blank"] = bool(记录.get("nickname_blank") or 空白 or _明确空白昵称(记录.get("nickname")))


def _有效用户昵称(值: Any, 用户标识: str = "") -> str:
    if _明确空白昵称(值):
        return ""
    昵称 = str(值 or "").strip()
    用户标识 = str(用户标识 or "").strip()
    if (
        not 昵称
        or 昵称 == 用户标识
        or 昵称 == "用户" + 用户标识[-6:]
    ):
        return ""
    if 昵称 in {"成员", "新成员", "未知", "未知用户", "机器人", "我"}:
        return ""
    if any(ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 昵称):
        return ""
    return 昵称


def _群消息作者标识(记录: dict[str, Any], 原始消息: Any) -> set[str]:
    """只提取作者及其显式别名，不展开操作人或被引用的消息。"""
    标识 = {str(记录.get("user_id") or "").strip()}
    if isinstance(原始消息, dict):
        for 容器 in (原始消息, 原始消息.get("data"), 原始消息.get("d"), 原始消息.get("raw_data")):
            if not isinstance(容器, dict):
                continue
            for 作者字段 in ("author", "member", "user"):
                作者 = 容器.get(作者字段)
                if isinstance(作者, dict):
                    for 键 in ("member_openid", "user_openid", "openid", "id"):
                        标识.add(str(作者.get(键) or "").strip())
    标识.discard("")
    return 标识


def _批量读取群缓存昵称(
    群标识: str, 成员列表: set[str], appid: str = "", *, 扫描消息: bool = True,
) -> dict[str, str]:
    """同一页的进退群事件共用一次逆序扫描，按成员分别保留最新的有效名字。"""
    应用 = str(appid or "").strip()
    群键 = str(群标识 or "").strip()
    会话 = (
        _读取作用域会话缓存(群键, "group", 应用)
        if 应用 else (消息缓存.get(群键) or {})
    )
    群资料 = 群信息缓存.get(群键) or {}
    会话应用 = str(会话.get("appid") or 群资料.get("appid") or "").strip()
    if str(会话.get("chat_type") or "") != "group" and not 群资料:
        return {}
    if 应用 and 会话应用 and 会话应用 != 应用:
        return {}
    # 成员详情或晚到资料可能早于消息页加载，不要求对应群消息仍在热点缓存中。
    结果 = {}
    成员表 = 成员资料缓存.get(群键) or {}
    for 标识 in 成员列表:
        资料 = 成员表.get(标识)
        if not isinstance(资料, dict) or 资料.get("is_bot"):
            continue
        if 应用 and str(资料.get("appid") or "").strip() != 应用:
            continue
        for 字段 in ("nickname", "username"):
            昵称 = _有效用户昵称(资料.get(字段), 标识)
            if 昵称:
                结果[标识] = 昵称
                break
    缺失 = 成员列表.difference(结果)
    if not 扫描消息 or not 缺失:
        return 结果
    for 记录 in reversed(会话.get("messages") or []):
        if not isinstance(记录, dict) or 记录.get("is_self"):
            continue
        if 应用 and not _引用作用域匹配(记录, 群键, "group", 应用):
            continue
        原始消息 = _解析消息结构(记录.get("raw_message"))
        for 标识, 名称 in _提取消息提及资料(原始消息).items():
            if 标识 in 缺失 and (昵称 := _有效用户昵称(名称, 标识)):
                结果[标识] = 昵称
                缺失.remove(标识)
        for 标识 in 缺失.intersection(_群消息作者标识(记录, 原始消息)):
            昵称 = _有效用户昵称(记录.get("nickname"), str(记录.get("user_id") or 标识))
            if not 昵称 and isinstance(原始消息, dict):
                昵称 = _有效用户昵称(_提取成员昵称(原始消息), 标识)
            if 昵称:
                结果[标识] = 昵称
                缺失.remove(标识)
        if not 缺失:
            break
    return 结果


def _读取群缓存昵称(
    群标识: str, 成员标识: str, appid: str = "", *, 扫描消息: bool = True,
) -> str:
    return _批量读取群缓存昵称(群标识, {成员标识}, appid, 扫描消息=扫描消息).get(成员标识, "")


def 记录收到消息(
    消息: Any,
    类型: str,
    appid: str = "",
    *,
    is_self: bool = False,
    源: str = "qq_official",
) -> dict[str, Any] | None:
    """把一条 QQ 官方消息写入进程内缓存。"""
    global 发送序号, _消息缓存总数缓存
    try:
        会话标识 = ""
        消息ID = _提取消息ID(消息)
        回显自己 = False
        回显记录: dict[str, Any] | None = None
        内容 = _提取消息文本(_读取字段(消息, "content"))
        作者 = _读取字段(消息, "author")
        统一用户标识 = str(
            _读取字段(作者, "union_openid")
            or _读取字段(消息, "union_openid")
            or ""
        ).strip()
        if 类型 == "user":
            会话标识 = _提取成员标识(消息, "user")
            成员标识 = 会话标识
        else:
            会话标识 = str(_读取字段(消息, "group_openid") or "").strip()
            成员标识 = _提取成员标识(消息, "group")
        if not 会话标识:
            return None
        _清理过期消息标识()
        回显自己 = bool(消息ID) and (_会话作用域键(会话标识, 类型, appid), 消息ID) in 自己发送消息ID
        is_self = bool(is_self) or 回显自己
        群用户标识 = ""
        群成员映射变化 = False
        if 类型 == "group":
            for 候选 in (作者, _读取字段(消息, "member")):
                if 候选 is None:
                    continue
                群成员标识 = str(_读取字段(候选, "member_openid") or "").strip()
                群用户标识 = str(
                    _读取字段(候选, "user_openid")
                    or _读取字段(候选, "openid")
                    or ""
                ).strip()
                if (
                    not 群用户标识
                    and 群成员标识
                    and str(_读取字段(候选, "id") or "").strip() == 群成员标识
                ):
                    群用户标识 = 群成员标识
                if 群用户标识 and 群成员标识:
                    try:
                        from 功能文件.管理功能.群聊功能.群列表工具 import 记录官方群成员映射

                        群成员映射变化 = bool(
                            记录官方群成员映射(会话标识, 群用户标识, 群成员标识)
                        )
                    except Exception as 映射异常:
                        logger.debug(
                            "QQ群成员昵称映射记录失败：错误类型=%s",
                            type(映射异常).__name__,
                        )
                    break
        if 群成员映射变化 and _消息数据库已配置():
            _排队消息持久化(
                "member_link",
                {
                    "appid": str(appid or ""),
                    "group_openid": 会话标识,
                    "user_openid": 群用户标识,
                    "member_openid": 群成员标识,
                },
            )
        通用昵称 = (
            _提取私聊作者昵称(消息, 成员标识)[0]
            if 类型 == "user" else _有效用户昵称(_提取成员昵称(消息), 成员标识)
        )
        群昵称, 群头像 = (
            _提取QQ群作者资料(消息, 成员标识, 会话标识)
            if 类型 == "group" and 源 == "qq_official" else ("", "")
        )
        昵称 = 群昵称 or 通用昵称
        是机器人 = _提取作者机器人状态(消息)
        角色 = _提取QQ群消息作者角色(消息) if 类型 == "group" else ""
        时间戳 = _读取字段(消息, "timestamp") or int(time.time())
        if not is_self and 类型 in {"group", "user"}:
            # 部分发送入口拿不到响应 ID，官方回显仍会再次经过消息事件。
            # 只在短时间窗口内把它并入已记录的机器人消息，避免重复展示。
            回显记录 = _查找机器人回显记录(
                _读取作用域会话缓存(会话标识, 类型, appid),
                消息ID,
                内容,
                时间戳,
            )
            if 回显记录 is not None:
                is_self = True
                if 消息ID and not _规范消息ID(回显记录.get("message_id")):
                    回显记录["message_id"] = 消息ID
                if 消息ID:
                    _记录自己发送消息(会话标识, 类型, appid, 消息ID)
        if is_self:
            是机器人 = True
        else:
            清除主动消息权限(会话标识, 类型, appid)
        引用索引: dict[str, Any] = {}
        _补充记录引用索引(引用索引, 消息)
        引用ID = 引用索引["reference_id"]
        自身REFIDX = 引用索引["refidx"]
        作者头像 = 群头像 or _提取成员头像(消息)
        _记录成员资料(
            会话标识,
            成员标识,
            昵称,
            是机器人,
            角色,
            作者头像,
            appid=str(appid or ""),
        )
        会话 = _取得会话缓存(会话标识, 类型, appid)
        发送序号 += 1
        媒体记录 = _提取媒体字段(内容, 消息)
        if 媒体记录:
            内容 = _媒体文字去占位(内容)
        默认记录昵称 = "未知用户"
        if 类型 == "user":
            默认记录昵称 = _私聊兜底昵称(会话标识)
        elif 源 == "group_member_join":
            默认记录昵称 = "新成员"
        elif 源 == "group_member_leave":
            默认记录昵称 = "成员"
        原始消息负载 = _读取字段(消息, "raw_data") or 消息
        if 群昵称 and not isinstance(原始消息负载, dict):
            # 旧 botpy 对象没有 raw_data，repr 还会把作者转成嵌套字符串。
            # 将同一作者的字段还原为对象，历史查询可识别群昵称的作用域。
            原始结构 = _解析消息结构(_序列化原始消息(原始消息负载))
            if isinstance(原始结构, dict):
                旧作者 = _解析消息结构(原始结构.get("author"))
                原始结构 = {**原始结构, "group_openid": 会话标识, "author": {
                    **(旧作者 if isinstance(旧作者, dict) else {}),
                    "member_openid": 成员标识,
                    "member_nickname": 群昵称,
                    **({"avatar": 群头像} if 群头像 else {}),
                }}
                原始消息负载 = 原始结构
        键盘按钮 = 提取消息键盘按钮(消息)
        记录: dict[str, Any] = {
            "id": 发送序号,
            **_新聊天记录接收标记(),
            "message_id": 消息ID,
            "user_id": 成员标识,
            "_session": 会话标识,
            "appid": str(appid or 会话.get("appid") or ""),
            "nickname": 昵称 or 默认记录昵称,
            "member_role": 角色,
            "msg_seq": _读取字段(消息, "msg_seq") or "",
            "content": 内容,
            "timestamp": _格式化时间戳(时间戳),
            "is_self": bool(is_self),
            "is_bot": 是机器人,
            "source": 源,
            "avatar": 作者头像,
            "raw_message": _序列化原始消息含键盘(原始消息负载, 键盘按钮),
            "keyboard_buttons": 键盘按钮,
            "recalled": False,
            "media": 媒体记录,
            "reference_id": 引用ID or "",
            "reference_preview": 引用索引.get("reference_preview"),
            "reference_ids": 引用索引.get("reference_ids") or [],
            "refidx": 自身REFIDX or "",
            "chat_type": 类型,
            "ts": _转数字时间戳(时间戳) or int(time.time()),
        }
        if 类型 == "group" and not is_self and 源 == "qq_official" and not 是本地系统消息(消息ID, 源):
            _记录群成员新活动(会话标识, 成员标识, str(appid or ""), _读取字段(消息, "timestamp"))
        _补充记录昵称状态(记录, 消息)
        _记录私聊作者昵称(会话, 记录, 消息)
        _归一化记录媒体文字(记录)
        内容 = str(记录.get("content") or "")
        if (
            not is_self
            and not 是机器人
            and 类型 in {"group", "user"}
            and 源 in {"qq_official", "group_member_join", "group_member_leave", "friend_add", "friend_del"}
            and (通用昵称 or 统一用户标识)
            and _消息数据库已配置()
        ):
            for 用户资料标识 in dict.fromkeys((成员标识, 群用户标识)):
                if 用户资料标识:
                    _排队消息持久化(
                        "user_profile",
                        {
                            "appid": 记录["appid"],
                            "user_id": 用户资料标识,
                            "nickname": 通用昵称,
                            "union_openid": 统一用户标识,
                        },
                    )
        撤回键 = (会话标识, 消息ID)
        _, 当前数据库键 = _群成员状态上下文()
        if _撤回标记有效(类型, (当前数据库键, str(appid or ""), 会话标识, 消息ID)):
            记录["recalled"] = True
        待同步时间 = 已撤回消息待同步.get(撤回键)
        if 待同步时间 is not None:
            if time.time() - float(待同步时间 or 0) < 10 * 60:
                记录["recalled"] = True
            已撤回消息待同步.pop(撤回键, None)
        _更新消息提及资料(记录, 消息, 持久化=True)
        已有记录 = next(
            (
                x for x in reversed(会话["messages"] or [])
                if (
                    (消息ID and _规范消息ID(x.get("message_id")) == 消息ID)
                    or (回显记录 is not None and x is 回显记录)
                    or _消息记录重复(x, 记录)
                )
            ),
            None,
        )
        新增记录 = 已有记录 is None
        资料已补全 = False
        if 新增记录:
            会话["messages"].append(记录)
            _消息缓存总数缓存 += 1
            会话["msg_count"] = max(
                int(会话.get("msg_count") or 0),
                len(会话["messages"]),
            )
            # 每条首次收到的消息都计入未读数，包括机器人和管理员本人发送的消息；
            # 重复 message_id 会走下方合并分支，不会重复累计。
            会话["unread"] = int(会话.get("unread") or 0) + 1
            _持久化未读数(_会话作用域键(会话标识, 类型, appid), 会话["unread"])
        else:
            # QQ 官方可能同时投递 at/group 两种回调；同一 message_id 只保留一条。
            合并前签名 = _消息资料签名(已有记录)
            记录 = _合并重复消息(已有记录, 记录)
            if _消息资料签名(记录) != 合并前签名:
                if _消息数据库已配置():
                    try:
                        _排队消息持久化("message", dict(记录))
                    except Exception as 存储异常:
                        logger.debug("消息记录补全入库失败：错误类型=%s", type(存储异常).__name__)
                资料已补全 = True
        if _消息数据库已配置() and 新增记录 and 源 not in {"friend_add", "friend_del"}:
            try:
                _排队消息持久化("message", dict(记录))
            except Exception as 存储异常:
                logger.debug("消息记录入库失败：错误类型=%s", type(存储异常).__name__)
        if len(会话["messages"]) > 每会话缓存消息数:
            旧数量 = len(会话["messages"])
            会话["messages"] = 会话["messages"][-每会话缓存消息数:]
            _消息缓存总数缓存 = max(
                0,
                _消息缓存总数缓存 - (旧数量 - len(会话["messages"])),
            )
        _更新会话摘要(会话, 记录)
        if 类型 == "group":
            _恢复新活动群会话查询(会话标识, appid)
        # 先维护摘要再通知网页；同消息晚到的媒体也同步刷新列表。
        if 新增记录 or 资料已补全:
            _推送消息事件(记录, 会话)
        _裁剪总缓存()
        _安排图床消息归档(记录)
        return 记录
    except Exception as exc:
        logger.warning("消息记录缓存写入失败：错误类型=%s", type(exc).__name__)
        return None


def _好友事件时间(值: Any) -> int:
    if type(值) is int:
        return 值 if 0 < 值 <= 253402300799 else 0
    if isinstance(值, str) and re.fullmatch(r"[0-9]{1,12}", 值):
        return _好友事件时间(int(值))
    return 0


def _好友作用域(用户标识: Any, appid: Any) -> tuple[str, str] | None:
    if not isinstance(用户标识, str) or not isinstance(appid, str):
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", 用户标识) or not re.fullmatch(r"[0-9]{4,32}", appid):
        return None
    return appid, 用户标识


def 获取好友关系状态(用户标识: str, appid: str = "") -> dict[str, Any]:
    应用 = appid or str((消息缓存.get(用户标识) or {}).get("appid") or "")
    状态 = 好友关系缓存.get(_好友作用域(用户标识, 应用)) or {}
    值 = 状态.get("status") if 状态.get("status") in {"active", "removed"} else "unknown"
    return {"friend_status": 值, "friend_checked_at": _好友事件时间(状态.get("event_ts")),
            "is_friend": None if 值 == "unknown" else 值 == "active"}


def _恢复好友关系状态(快照: dict[str, Any], 基线: dict[str, Any]) -> None:
    数据库键 = _私聊资料数据库键()
    for 状态键, 原值 in (快照.get("friend_states") or {}).items():
        try:
            值 = json.loads(原值) if isinstance(原值, str) else 原值
            if not isinstance(值, dict):
                continue
            键 = _好友作用域(值.get("openid"), 值.get("appid"))
            if 键 is None or 状态键 != ":".join(键) or 值.get("status") not in {"active", "removed"}:
                continue
            值["event_ts"] = _好友事件时间(值.get("event_ts"))
            if not 值["event_ts"]:
                continue
            现有 = 好友关系缓存.get(键) or {}
            if 现有 != (基线.get("friend_states") or {}).get(键, {}) or _好友事件时间(现有.get("event_ts")) > 值["event_ts"]:
                continue
            已见 = 值.get("seen") or []
            好友资料 = _好友资料昵称(值, 键[1], 已从当前库读取=True)
            值 = {"appid": 键[0], "openid": 键[1], "status": 值["status"], "event_ts": 值["event_ts"],
                  "seen": [项 for 项 in 已见 if isinstance(项, str) and re.fullmatch(r"[0-9a-f]{64}", 项)][-32:]}
            if 好友资料:
                值["profile_nickname"] = 好友资料
                值["_profile_database_key"] = 数据库键
            好友关系缓存[键] = 值
        except (TypeError, ValueError):
            continue


def _读取好友关系启动快照(配置: Any) -> dict[str, Any] | None:
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库
    快照 = _消息存储.读取启动快照(配置, 群机器人状态命名空间, 未读状态命名空间)
    if 快照 is not None:
        快照["friend_states"] = 运行状态数据库.读取运行状态命名空间(配置, 好友关系状态命名空间)
        快照["member_states"] = _消息存储.执行数据库配置快照操作(配置, _消息存储.读取群成员移除状态快照)
    return 快照


def _写入好友关系状态(项目: list[dict[str, Any]], 配置: Any) -> bool:
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库
    if not 运行状态数据库.已配置运行状态数据库(配置):
        return True
    状态表 = {}
    for 值 in 项目:
        键 = _好友作用域(值.get("openid"), 值.get("appid"))
        if 键 is None:
            continue
        状态键 = ":".join(键)
        if _好友事件时间(值.get("event_ts")) >= _好友事件时间((状态表.get(状态键) or {}).get("event_ts")):
            状态表[状态键] = {字段: 内容 for 字段, 内容 in 值.items() if 字段 != "_profile_database_key"}
    if 状态表:
        已序列化 = {键: json.dumps(值, ensure_ascii=False, separators=(",", ":")) for 键, 值 in 状态表.items()}
        return 运行状态数据库.批量写入运行状态值(配置, 好友关系状态命名空间, 已序列化) is not False
    return True


def 排队好友关系事件(客户端: Any, 数据: dict[str, Any], 事件名: str) -> bool:
    if 事件名 not in {"friend_add", "friend_del"} or not isinstance(数据, dict):
        return False
    appid = _平台实例appid(客户端)
    if _好友作用域(数据.get("openid"), appid) is None or not _好友事件时间(数据.get("timestamp")):
        return False
    return _排队收到消息(客户端, copy.deepcopy(数据), 事件名)


def 记录好友关系事件(数据: dict[str, Any], 事件名: str, appid: str) -> dict[str, Any] | None:
    """好友关系按事件时间更新；重复与迟到事件不新增历史或未读。"""
    if not isinstance(数据, dict) or 事件名 not in {"friend_add", "friend_del"}:
        return None
    用户 = 数据.get("openid")
    键 = _好友作用域(用户, appid)
    时间戳 = _好友事件时间(数据.get("timestamp"))
    if 键 is None or not 时间戳:
        return None
    指纹 = hashlib.sha256(json.dumps([appid, 用户, 事件名, 时间戳,
                       数据.get("_mantou_event_id") or ""], ensure_ascii=False).encode()).hexdigest()
    旧值 = 好友关系缓存.get(键) or {}
    if 时间戳 < _好友事件时间(旧值.get("event_ts")) or 指纹 in (旧值.get("seen") or []):
        return None
    状态 = "active" if 事件名 == "friend_add" else "removed"
    新值 = {"appid": appid, "openid": 用户, "status": 状态, "event_ts": 时间戳,
            "seen": [*(旧值.get("seen") or []), 指纹][-32:]}
    if 状态 == "active" and 旧值.get("status") == 状态:
        已查昵称 = _好友资料昵称(旧值, 用户)
        if 已查昵称:
            新值["profile_nickname"] = 已查昵称
            新值["_profile_database_key"] = 旧值["_profile_database_key"]
    try:
        好友关系缓存[键] = 新值
        已有会话 = 消息缓存.get(用户) or {}
        同作用域 = not 已有会话 or (str(已有会话.get("chat_type") or "user") == "user"
                                        and str(已有会话.get("appid") or "") in {"", appid})
        if 旧值.get("status") == 状态:
            if _消息数据库已配置():
                if _排队消息持久化("friend_state", 新值) is False:
                    raise RuntimeError("friend_state_queue_pending")
            return None
        作者 = 数据.get("author") if isinstance(数据.get("author"), dict) else {}
        真实作者 = {字段: 值 for 字段, 值 in 作者.items()
                  if 字段 in {"username", "nickname", "union_openid", "avatar", "avatar_url"} and isinstance(值, str)}
        原始 = {字段: 数据[字段] for 字段 in ("openid", "timestamp", "scene", "scene_param", "short_code", "_mantou_event_id") if 字段 in 数据}
        原始.update({"event": 事件名.upper(), "author": 真实作者})
        消息 = {"id": "friend-event:" + 指纹[:40], "timestamp": 时间戳,
                "content": "添加了机器人好友。" if 状态 == "active" else "删除了机器人好友。",
                "author": {**真实作者, "user_openid": 用户}, "raw_data": 原始}
        if 同作用域:
            记录 = 记录收到消息(消息, "user", appid=appid, 源=事件名)
        else:
            # 旧会话缓存键尚未按 AppID 拆分；不把另一机器人事件合入该缓存。
            记录 = {"_session": 用户, "chat_type": "user", "appid": appid, "user_id": 用户,
                    "message_id": 消息["id"], "nickname": _提取成员昵称(消息) or _私聊兜底昵称(用户),
                    "content": 消息["content"], "timestamp": _格式化时间戳(时间戳), "ts": 时间戳,
                    "source": 事件名, "is_self": False, "raw_message": _序列化原始消息(原始)}
        if 记录 is None:
            raise RuntimeError("friend_message_pending")
        if _消息数据库已配置():
            # 系统消息入队确认先于关系状态；队列满时以同一消息 ID 恢复，不增未读。
            if _排队消息持久化("message", dict(记录)) is False:
                raise RuntimeError("friend_message_queue_pending")
            if _排队消息持久化("friend_state", 新值) is False:
                raise RuntimeError("friend_state_queue_pending")
        return 记录
    except Exception:
        if 旧值:
            好友关系缓存[键] = 旧值
        else:
            好友关系缓存.pop(键, None)
        raise


_等待群移除确认 = globals().get("_等待群移除确认", {})
_群移除回调去重 = globals().get("_群移除回调去重", {})
_群移除回调窗口秒 = 30


def _群移除通知名单(记录: dict[str, Any], 原文: Any) -> list[str]:
    if (记录.get("source") != "group_members_removed"
            or not str(记录.get("message_id") or "").startswith("group-event:")
            or not isinstance(原文, dict) or 原文.get("event") != "LOCAL_GROUP_MEMBERS_REMOVED"):
        return []
    名单 = 原文.get("system_members")
    if not isinstance(名单, list) or not 1 <= len(名单) <= 20:
        return []
    if any(not isinstance(名称, str) or not 1 <= len(名称) <= 128 for 名称 in 名单):
        return []
    return list(名单)


def 暂存批量群移除(群: str, 应用: str, 成员: list[str], 昵称: dict[str, str]) -> dict[str, Any]:
    """调用方持有同一机器人及群的写入锁，匹配回调只等待本次 POST。"""
    批次 = {
        "timestamp": int(time.time()), "members": dict.fromkeys(成员),
        "names": dict(昵称), "rejoined": set(),
    }
    _等待群移除确认[(应用, 群)] = 批次
    return 批次


def _合并批量群移除回调(
    群: str, 应用: str, 成员: str, 时间戳: Any, 事件编号: str, 昵称: str,
    用户openid: str, 统一用户openid: str,
) -> bool:
    时间 = _转数字时间戳(时间戳)
    if not 时间:
        return False
    键 = (应用, 群, 成员)
    事件身份 = 事件编号 or str(时间)
    近期 = _群移除回调去重.get(键)
    if 近期:
        截止, 开始, 已见 = 近期
        if 截止 <= time.monotonic():
            _群移除回调去重.pop(键, None)
        elif 开始 <= 时间 <= 开始 + _群移除回调窗口秒 and (not 已见 or 已见 == 事件身份):
            _群移除回调去重[键] = (截止, 开始, 事件身份)
            return True
    批次 = _等待群移除确认.get((应用, 群))
    if (not 批次 or 成员 not in 批次["members"] or 成员 in 批次["rejoined"]
            or not 批次["timestamp"] <= 时间 <= 批次["timestamp"] + _群移除回调窗口秒):
        return False
    已见回调 = 批次["members"][成员]
    if 已见回调 is not None:
        return 已见回调["identity"] == 事件身份
    批次["members"][成员] = {
        "identity": 事件身份,
        "event": {"时间戳": 时间戳, "事件编号": 事件编号, "昵称": 昵称,
                  "用户openid": 用户openid, "统一用户openid": 统一用户openid},
    }
    return True


async def 完成批量群移除(群: str, 应用: str, 批次: dict[str, Any], 已确认: bool) -> None:
    if _等待群移除确认.get((应用, 群)) is not 批次:
        return
    _等待群移除确认.pop((应用, 群), None)
    成员 = 批次["members"]
    if 已确认:
        名单 = []
        for 标识, 回调 in 成员.items():
            昵称 = _有效用户昵称(回调["event"]["昵称"], 标识) if 回调 else ""
            名单.append((昵称 or 批次["names"].get(标识) or "成员")[:128])
        消息编号 = "group-event:" + secrets.token_hex(20)
        记录 = 记录收到消息({
            "id": 消息编号, "group_openid": 群,
            "content": "机器人将" + "、".join(名单) + "移出了群聊。",
            "raw_data": {"event": "LOCAL_GROUP_MEMBERS_REMOVED", "system_members": 名单},
        }, "group", appid=应用, 源="group_members_removed", is_self=True)
        if 记录:
            现在 = time.monotonic()
            for 键, 项 in list(_群移除回调去重.items()):
                if 项[0] <= 现在:
                    _群移除回调去重.pop(键, None)
            for 标识, 回调 in 成员.items():
                if 标识 in 批次["rejoined"]:
                    continue
                if len(_群移除回调去重) >= 4096:
                    _群移除回调去重.pop(next(iter(_群移除回调去重)))
                _群移除回调去重[(应用, 群, 标识)] = (
                    现在 + _群移除回调窗口秒, 批次["timestamp"], 回调["identity"] if 回调 else "",
                )
            return
    for 标识, 回调 in 成员.items():
        if 回调:
            await 记录群成员系统消息(
                群, 标识, "group_member_remove", appid=应用,
                _关联批量移除=False, **回调["event"],
            )


async def 记录群成员系统消息(
    会话标识: str,
    成员openid: str,
    事件名: str,
    *,
    appid: str = "",
    用户openid: str = "",
    统一用户openid: str = "",
    事件编号: str = "",
    时间戳: Any = "",
    昵称: str = "",
    _关联批量移除: bool = True,
) -> dict[str, Any] | None:
    """把官方群成员加入/退出事件写入消息历史和实时事件流。"""
    群标识 = str(会话标识 or "").strip()
    成员标识 = str(成员openid or "").strip()
    用户标识 = str(用户openid or "").strip()
    事件类型 = str(事件名 or "").strip().lower()
    来源映射 = {
        "group_member_add": ("group_member_join", "加入了群聊。", "新成员"),
        "group_member_remove": ("group_member_leave", "退出了群聊。", "成员"),
    }
    来源和文案 = 来源映射.get(事件类型)
    if not 群标识 or not 成员标识 or 来源和文案 is None:
        return None

    来源, 内容, 默认昵称 = 来源和文案
    原始时间戳 = 时间戳 if _转数字时间戳(时间戳) else int(time.time())
    事件身份 = str(事件编号 or "").strip() or str(时间戳 or 原始时间戳).strip()
    事件身份摘要 = hashlib.sha256(
        "|".join((str(appid or "").strip(), 群标识, 来源, 事件身份, 成员标识)).encode(
            "utf-8", errors="ignore"
        )
    ).hexdigest()[:40]
    消息ID = f"group-event:{事件身份摘要}"

    候选标识列表 = list(dict.fromkeys(标识 for 标识 in (成员标识, 用户标识) if 标识))
    if 用户标识 and 用户标识 != 成员标识:
        try:
            from 功能文件.管理功能.群聊功能.群列表工具 import 记录官方群成员映射

            记录官方群成员映射(群标识, 用户标识, 成员标识)
        except Exception as 异常:
            logger.debug("群成员事件 OpenID 映射记录失败：错误类型=%s", type(异常).__name__)
        if _消息数据库已配置():
            _排队消息持久化(
                "member_link",
                {
                    "appid": str(appid or ""),
                    "group_openid": 群标识,
                    "user_openid": 用户标识,
                    "member_openid": 成员标识,
                },
            )
    elif not 用户标识:
        try:
            from 功能文件.管理功能.群聊功能.群列表工具 import 获取官方群用户标识

            反向用户标识 = str(获取官方群用户标识(群标识, 成员标识) or "").strip()
            if 反向用户标识:
                候选标识列表.append(反向用户标识)
        except Exception:
            pass

    应用 = str(appid or "").strip()
    if 事件类型 == "group_member_add":
        _记录群成员新活动(群标识, 成员标识, 应用, 时间戳)
    if _关联批量移除:
        if 事件类型 == "group_member_add":
            近期 = _群移除回调去重.get((应用, 群标识, 成员标识))
            事件时间 = _转数字时间戳(时间戳)
            if 近期 and 事件时间 and 事件时间 >= 近期[1]:
                _群移除回调去重.pop((应用, 群标识, 成员标识), None)
            批次 = _等待群移除确认.get((应用, 群标识))
            if 批次 and 成员标识 in 批次["members"] and 事件时间 and 事件时间 >= 批次["timestamp"]:
                批次["rejoined"].add(成员标识)
        elif _合并批量群移除回调(
            群标识, 应用, 成员标识, 时间戳, 事件编号, 昵称, 用户标识, str(统一用户openid or ""),
        ):
            return None

    if 事件类型 == "group_member_remove" and _群成员状态版本(时间戳):
        try:
            await 标记群成员已移除(群标识, 成员标识, 应用, 确认时间=时间戳, 等待持久化=False)
        except Exception as 异常:
            logger.warning("群成员退群状态更新失败：错误类型=%s", type(异常).__name__)

    成员昵称 = _有效用户昵称(str(昵称 or "").strip(), 成员标识)
    for 候选标识 in 候选标识列表:
        if 成员昵称:
            break
        资料 = (成员资料缓存.get(群标识) or {}).get(候选标识) or {}
        if isinstance(资料, dict):
            成员昵称 = _有效用户昵称(
                资料.get("nickname") or 资料.get("username"), 候选标识
            )
        if not 成员昵称:
            成员昵称 = _读取群缓存昵称(群标识, 候选标识)
    if not 成员昵称:
        待补记录 = {
            "_session": 群标识, "appid": str(appid or ""),
            "user_id": 成员标识, "nickname": "", "source": 来源,
            "raw_message": {"group_openid": 群标识, "user_openid": 用户标识},
        }
        await _异步执行消息记录同步(_补齐群成员系统消息昵称, [待补记录])
        成员昵称 = _有效用户昵称(待补记录.get("nickname"), 成员标识)
    if not 成员昵称:
        成员昵称 = 默认昵称

    消息 = {
        "id": 消息ID,
        "content": 内容,
        "timestamp": 原始时间戳,
        "group_openid": 群标识,
        "author": {
            "member_openid": 成员标识,
            "user_openid": 用户标识,
            "username": 成员昵称,
            "union_openid": str(统一用户openid or "").strip(),
        },
        "raw_data": {
            "id": 消息ID,
            "event": "GROUP_MEMBER_ADD" if 事件类型 == "group_member_add" else "GROUP_MEMBER_REMOVE",
            "group_openid": 群标识,
            "member_openid": 成员标识,
            "user_openid": 用户标识,
            "union_openid": str(统一用户openid or "").strip(),
            "username": _有效用户昵称(昵称, 成员标识),
            "timestamp": 原始时间戳,
        },
    }
    return 记录收到消息(消息, "group", appid=appid, 源=来源)


def _图床热点记录(
    会话标识: str, 消息ID: str, 类型: str, appid: str,
    history_origin: str = "", history_order: int = 0,
) -> dict[str, Any] | None:
    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    for 记录 in reversed(会话.get("messages") or []):
        if not isinstance(记录, dict) or (
            str(记录.get("appid") or "") != appid
            or str(记录.get("chat_type") or "") != 类型
            or str(记录.get("_session") or "") != 会话标识
        ):
            continue
        相同编号 = bool(消息ID) and _规范消息ID(记录.get("message_id")) == 消息ID
        相同历史 = bool(history_origin and history_order) and (
            str(记录.get("history_origin") or "") == history_origin
            and 记录.get("history_order") == history_order
        )
        if 相同编号 or 相同历史:
            return 记录
    return None


def _图床数据库就绪错误(分类: str, 来源类型: str = "RuntimeError") -> RuntimeError:
    错误 = RuntimeError("imgbed_archive_unavailable")
    错误.operation = "readiness"
    错误.category = 分类
    错误.mysql_code = None
    错误.source_error_type = 来源类型
    错误.stage = "state_unavailable"
    return 错误


async def _等待图床数据库就绪(数据库键: str) -> None:
    """只等待已绑定库的消息初始化；换库或初始化失败时保留待处理项目。"""
    if _消息存储 is None or not 数据库键:
        raise _图床数据库就绪错误("initialization_pending")
    if _消息存储.获取数据库初始化键(当前插件配置) != 数据库键:
        raise _图床数据库就绪错误("database_changed")
    if 数据库键 == _消息数据库恢复完成键:
        return
    任务 = _消息数据库恢复任务 if 数据库键 == _消息数据库恢复键 else None
    if 任务 is None or 任务.done():
        任务 = _启动消息数据库恢复任务()
    if 任务 is None or 数据库键 != _消息数据库恢复键:
        raise _图床数据库就绪错误("initialization_pending")
    try:
        已完成 = await asyncio.shield(任务)
    except asyncio.CancelledError:
        当前任务 = asyncio.current_task()
        if 任务.cancelled() and (当前任务 is None or not 当前任务.cancelling()):
            raise _图床数据库就绪错误("initialization_failed", "CancelledError") from None
        raise
    except Exception as 异常:
        raise _图床数据库就绪错误("initialization_failed", type(异常).__name__) from None
    if _消息存储.获取数据库初始化键(当前插件配置) != 数据库键 or _消息数据库恢复键 != 数据库键:
        raise _图床数据库就绪错误("database_changed")
    if not 已完成 or _消息数据库恢复完成键 != 数据库键:
        raise _图床数据库就绪错误("initialization_failed")


async def _图床数据库操作(操作: Any, 参数: tuple[Any, ...], 关键字: dict[str, Any], 数据库快照: Any = None) -> tuple[Any, str]:
    if _消息存储 is None:
        raise RuntimeError("imgbed_archive_unavailable")
    快照 = 数据库快照 if 数据库快照 is not None else _消息存储.获取数据库配置快照(当前插件配置)
    数据库键 = _消息存储.获取数据库初始化键(快照)
    await _等待图床数据库就绪(数据库键)
    调用 = partial(操作, *参数, **关键字)
    上下文 = contextvars.copy_context()
    线程任务 = _获取图床数据库执行器().submit(上下文.run, _消息存储.执行数据库配置快照操作, 快照, 调用)
    任务 = asyncio.wrap_future(线程任务)
    try:
        return await asyncio.shield(任务), 数据库键
    except asyncio.CancelledError:
        if 线程任务.cancel():
            任务.cancel()
            raise
        while not 任务.done():
            try:
                await asyncio.shield(任务)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not 任务.cancelled():
            任务.exception()
        raise


async def 读取消息图床归档(
    会话标识: str, 消息ID: str, 类型: str, 媒体索引: int = 0, *,
    appid: str = "", history_origin: str = "", history_order: int = 0, 数据库快照: Any = None,
) -> dict[str, Any] | None:
    """读取确认的数据库状态；数据库失败不能伪装成尚未提交。"""
    方法 = getattr(_消息存储, "读取消息图床归档", None)
    if not callable(方法):
        raise RuntimeError("imgbed_archive_unavailable")
    结果, _ = await _图床数据库操作(
        方法, (会话标识, 消息ID, 类型, 媒体索引),
        {"appid": appid, "history_origin": history_origin, "history_order": history_order}, 数据库快照,
    )
    return copy.deepcopy(结果) if isinstance(结果, dict) else None


async def 列出待处理图床消息(*, after_id: int = 0, limit: int = 200, 数据库快照: Any = None) -> dict[str, Any]:
    方法 = getattr(_消息存储, "列出待处理图床消息", None)
    if not callable(方法):
        raise RuntimeError("imgbed_archive_unavailable")
    结果, _ = await _图床数据库操作(方法, (), {"after_id": after_id, "limit": limit}, 数据库快照)
    return 结果


async def 更新消息图床归档(
    会话标识: str, 消息ID: str, 类型: str, 媒体索引: int, 原归档: Any, 新归档: dict[str, Any], *,
    原记录: dict[str, Any] | None = None, appid: str = "", history_origin: str = "", history_order: int = 0,
    expected_source: str = "", 数据库快照: Any = None,
) -> str:
    """现有消息逐项 CAS 成功后，只更新同一数据库的热点副本。"""
    方法 = getattr(_消息存储, "更新消息图床归档", None)
    if not callable(方法):
        return "unavailable"
    try:
        结果, 数据库键 = await _图床数据库操作(
            方法, (会话标识, 消息ID, 类型, 媒体索引, 原归档, 新归档),
            {"原记录": 原记录, "appid": appid, "history_origin": history_origin,
             "history_order": history_order, "expected_source": expected_source}, 数据库快照,
        )
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.debug("消息图床状态保存失败：错误类型=%s", type(exc).__name__)
        raise
    if 结果 != "updated":
        return 结果 if 结果 in {"conflict", "missing", "unavailable"} else "unavailable"
    if 数据库键 != _消息存储.获取数据库初始化键(当前插件配置):
        return "updated"
    记录 = _图床热点记录(会话标识, _规范消息ID(消息ID), 类型, appid, history_origin, history_order)
    if 记录 is not None and not _聊天记录已清理(记录):
        媒体 = 记录.get("media")
        if isinstance(媒体, dict):
            归档表 = 媒体.setdefault("_imgbed_archives", {})
            if isinstance(归档表, dict):
                当前 = 归档表.get(str(媒体索引))
                if 当前 == 原归档 or 当前 == 新归档:
                    归档表[str(媒体索引)] = copy.deepcopy(新归档)
                    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
                    _推送消息事件(记录, 会话)
    return "updated"


def _清理图床本地来源(来源: Any) -> None:
    if not isinstance(来源, dict):
        return
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存

    缓存目录 = 文件缓存.临时缓存目录.resolve()
    for 项 in 来源.values():
        if not isinstance(项, dict) or not 项.get("owned") or not 项.get("path"):
            continue
        try:
            路径 = Path(项["path"])
            if 路径.resolve().parent != 缓存目录:
                continue
            路径.unlink(missing_ok=True)
            文件缓存.解除临时缓存占用(路径)
        except (OSError, TypeError, ValueError):
            pass


async def _准备图床本地来源(来源: Any) -> dict[int, dict[str, Any]]:
    """异步保留发送源的独立副本，调用者删除文件不影响后台保存。"""
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存

    结果: dict[int, dict[str, Any]] = {}
    if not isinstance(来源, dict):
        return 结果
    try:
        for 索引, 原项 in 来源.items():
            if not isinstance(索引, int) or isinstance(索引, bool) or not isinstance(原项, dict):
                continue
            项 = dict(原项)
            if isinstance(项.get("data"), bytes):
                结果[索引] = {**项, "owned": True}
                continue
            if not 项.get("path"):
                continue
            原路径 = Path(项["path"])
            新路径 = 文件缓存.创建临时缓存文件("mantou-imgbed-", 原路径.suffix[:12])
            文件缓存.标记临时缓存正在使用(新路径)
            def 复制(原路径=原路径, 新路径=新路径) -> int:
                已读 = 0
                with 原路径.open("rb") as 输入, 新路径.open("wb") as 输出:
                    while True:
                        块 = 输入.read(1024 * 1024)
                        if not 块:
                            return 已读
                        已读 += len(块)
                        输出.write(块)
            任务 = asyncio.create_task(asyncio.to_thread(复制))
            try:
                大小 = await asyncio.shield(任务)
            except BaseException:
                while not 任务.done():
                    try:
                        await asyncio.shield(任务)
                    except asyncio.CancelledError:
                        continue
                    except Exception:
                        break
                if not 任务.cancelled():
                    任务.exception()
                _清理图床本地来源({索引: {"path": str(新路径), "owned": True}})
                raise
            结果[索引] = {**项, "path": str(新路径), "size": 大小, "owned": True}
        return 结果
    except asyncio.CancelledError:
        _清理图床本地来源(结果)
        raise
    except Exception as exc:
        _清理图床本地来源(结果)
        logger.debug("图床发送源保留失败：错误类型=%s", type(exc).__name__)
        return {}


def _安排图床消息归档(记录: Any, 本地来源: Any = None, 已上传结果: Any = None) -> bool:
    if not isinstance(记录, dict) or not isinstance(记录.get("media"), dict):
        _清理图床本地来源(本地来源)
        return False
    try:
        from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档

        接收 = 图床媒体归档.安排归档消息媒体(当前插件配置, 记录, 本地来源=本地来源, 已上传结果=已上传结果)
        if 接收:
            return True
    except Exception as exc:
        logger.debug("消息图床归档入队失败：错误类型=%s", type(exc).__name__)
    _清理图床本地来源(本地来源)
    return False


def _图床发送返回记录(记录: Any) -> Any:
    if not isinstance(记录, dict):
        return 记录
    结果 = copy.deepcopy(记录)
    结果["id"] = _历史数据库序号(记录)
    if isinstance(结果.get("media"), dict):
        try:
            from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档

            结果["media"] = 图床媒体归档.构造网页媒体字段(结果["media"])
        except Exception:
            pass
        结果["media"] = 清理网页媒体内部字段(结果["media"])
    return 结果


def _准备消息接收队列() -> asyncio.Queue[tuple[Any, Any, str]]:
    """热重载切换事件循环后，在旧队列已经清空时重建队列。"""
    global _消息接收队列
    try:
        当前循环 = asyncio.get_running_loop()
    except RuntimeError:
        return _消息接收队列
    队列循环 = getattr(_消息接收队列, "_loop", None)
    任务运行中 = _消息接收任务 is not None and not _消息接收任务.done()
    if 队列循环 not in (None, 当前循环) and not 任务运行中:
        新队列: asyncio.Queue[tuple[Any, Any, str]] = asyncio.Queue(maxsize=_消息接收队列上限)
        while not _消息接收队列.empty():
            新队列.put_nowait(_消息接收队列.get_nowait())
        _消息接收队列 = 新队列
    return _消息接收队列


async def _消息接收工作() -> None:
    """单 worker 按 QQ 官方到达顺序更新缓存，接收回调不执行解析和写库。"""
    global _消息接收任务
    队列 = _准备消息接收队列()
    try:
        while True:
            来自队列 = True
            if _好友事件待恢复 and (not _消息数据库已配置() or (_消息数据库恢复键 and _消息数据库恢复完成键 == _消息数据库恢复键)):
                客户端, 消息, 类型 = _好友事件待恢复.pop(0)
                来自队列 = False
            else:
                客户端, 消息, 类型 = await 队列.get()
            try:
                if 类型 == "friend_resume":
                    continue
                appid = _平台实例appid(客户端)
                if 类型 in {"friend_add", "friend_del"}:
                    if _消息数据库已配置() and (not _消息数据库恢复键 or _消息数据库恢复完成键 != _消息数据库恢复键):
                        _好友事件待恢复.append((客户端, 消息, 类型))
                        _启动消息数据库恢复任务()
                        continue
                    记录 = 记录好友关系事件(消息, 类型, appid)
                    if 记录 is not None:
                        if 类型 == "friend_add":
                            _安排新好友资料查询(消息["openid"], appid)
                        elif (任务 := _新好友资料任务.pop((appid, 消息["openid"]), None)) is not None:
                            任务.cancel()
                    continue
                记录 = 记录收到消息(消息, 类型, appid)
                if 类型 == "group" and 记录:
                    会话标识 = str(记录.get("_session") or "").strip()
                    if 会话标识:
                        if 获取群机器人状态(会话标识, appid) != "active":
                            _设置群机器人状态(会话标识, "active", appid, 持久化=True, 来源="group_message")
                        else:
                            # 每条真实群消息都推进代次，阻止在途旧错误覆盖新活动。
                            状态键 = _群作用域缓存键(会话标识, appid)
                            群机器人状态代次[状态键] = 群机器人状态代次.get(状态键, 0) + 1
            except asyncio.CancelledError:
                raise
            except Exception as 异常:
                if 类型 in {"friend_add", "friend_del"}:
                    _好友事件待恢复.append((客户端, 消息, 类型))
                    await asyncio.sleep(0.1)
                logger.warning("消息记录接收队列处理失败：错误类型=%s", type(异常).__name__)
            finally:
                if 来自队列:
                    队列.task_done()
    except asyncio.CancelledError:
        raise
    finally:
        当前任务 = asyncio.current_task()
        if _消息接收任务 is 当前任务:
            _消息接收任务 = None


def _启动消息接收任务() -> asyncio.Task[Any] | None:
    global _消息接收任务
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if (
        _消息接收任务 is None
        or _消息接收任务.done()
        or getattr(_消息接收任务, "get_loop", lambda: None)() is not 循环
    ):
        _准备消息接收队列()
        _消息接收任务 = 循环.create_task(_消息接收工作())
    return _消息接收任务


def _排队收到消息(客户端: Any, 消息: Any, 类型: str) -> bool:
    """QQ 官方接收回调只做一次有界队列非阻塞投递。"""
    global _消息接收溢出数
    if not _消息接收入队:
        return False
    队列 = _准备消息接收队列()
    try:
        队列.put_nowait((客户端, 消息, 类型))
    except asyncio.QueueFull:
        _消息接收溢出数 += 1
        if _消息接收溢出数 == 1 or _消息接收溢出数 % 100 == 0:
            logger.warning(
                "消息记录接收队列已满：上限=%d，累计未入队=%d",
                _消息接收队列上限,
                _消息接收溢出数,
            )
        return False
    _启动消息接收任务()
    return True


async def _消息资料回填工作() -> None:
    """后台逐批恢复引用索引和昵称；进度在库中提交，重载后继续。"""
    global _消息资料回填任务
    已完成项目: set[str] = set()
    上轮配置键: str | None = None
    try:
        while True:
            读取配置键 = getattr(_消息存储, "获取数据库初始化键", None)
            配置键 = str(读取配置键(当前插件配置)) if callable(读取配置键) else ""
            if 配置键 != 上轮配置键:
                已完成项目.clear()
                上轮配置键 = 配置键
            本轮处理 = 0
            待继续 = False
            配置已变化 = False
            for 名称, 方法名, 额外参数 in (
                ("引用索引", "回填历史引用索引批次", (_补充记录引用索引,)),
                ("用户资料", "回填历史用户资料批次", ()),
            ):
                if 名称 in 已完成项目:
                    continue
                回填 = getattr(_消息存储, 方法名, None)
                if not callable(回填):
                    已完成项目.add(名称)
                    continue
                派发配置键 = str(读取配置键(当前插件配置)) if callable(读取配置键) else ""
                if 派发配置键 != 配置键:
                    已完成项目.clear()
                    配置已变化 = True
                    break
                try:
                    已处理, 已完成 = await _异步执行消息记录同步(回填, *额外参数, 300)
                except asyncio.CancelledError:
                    raise
                except Exception as 异常:
                    logger.debug("消息记录历史%s回填失败：错误类型=%s", 名称, type(异常).__name__)
                    已处理, 已完成 = 0, False
                返回配置键 = str(读取配置键(当前插件配置)) if callable(读取配置键) else ""
                if 返回配置键 != 派发配置键:
                    已完成项目.clear()
                    配置已变化 = True
                    break
                本轮处理 += max(0, int(已处理 or 0))
                if 已完成:
                    已完成项目.add(名称)
                else:
                    待继续 = True
            if 配置已变化:
                continue
            结束配置键 = str(读取配置键(当前插件配置)) if callable(读取配置键) else ""
            if 结束配置键 != 配置键:
                continue
            if not 待继续:
                return
            await asyncio.sleep(0.5 if 本轮处理 else 10.0)
    except asyncio.CancelledError:
        raise
    finally:
        if _消息资料回填任务 is asyncio.current_task():
            _消息资料回填任务 = None


def _启动消息资料回填任务() -> asyncio.Task[Any] | None:
    """后台启动可取消、可续跑的历史资料迁移。"""
    global _消息资料回填任务
    if not _消息数据库已配置() or not any(
        callable(getattr(_消息存储, 方法名, None))
        for 方法名 in ("回填历史引用索引批次", "回填历史用户资料批次")
    ):
        return None
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if _消息资料回填任务 is None or _消息资料回填任务.done():
        _消息资料回填任务 = 循环.create_task(
            _消息资料回填工作(),
            name="消息记录历史资料回填",
        )
    return _消息资料回填任务


def _停止旧消息裁剪任务() -> None:
    """接管旧版热重载任务，只取消数量清理，不再启动新的历史删除任务。"""
    global _消息数据库维护任务
    旧任务 = _消息数据库维护任务
    _消息数据库维护任务 = None
    if 旧任务 is not None and not 旧任务.done():
        旧任务.cancel()


def _裁剪总缓存() -> None:
    global _消息缓存总数缓存, _消息缓存总数检查时间
    # 仅淘汰内存热点副本，不删除数据库历史和媒体归档元数据。
    当前时间 = time.monotonic()
    需要重新统计 = (
        _消息缓存总数缓存 <= 0
        or 当前时间 - _消息缓存总数检查时间 >= _消息缓存总数检查间隔
    )
    if not 需要重新统计 and _消息缓存总数缓存 <= 内存消息缓存上限:
        return
    if 需要重新统计:
        _消息缓存总数检查时间 = 当前时间
        总数 = sum(len(会话.get("messages", [])) for _, 会话 in _遍历作用域会话缓存())
        _消息缓存总数缓存 = 总数
    else:
        # 追加和单会话裁剪都会维护计数；超限时直接使用增量值，
        # 避免消息洪峰期间每条消息都重新遍历全部会话。
        总数 = _消息缓存总数缓存
    if 总数 <= 内存消息缓存上限:
        return
    try:
        会话列表 = sorted(
            [会话 for _, 会话 in _遍历作用域会话缓存()],
            key=lambda s: (s.get("last_ts") or 0, s.get("appid") or ""),
        )
        目标会话数 = max(1, len(会话列表))
        目标保留数量 = max(
            1,
            min(每会话缓存消息数 // 2, 内存消息缓存上限 // 目标会话数),
        )
        for 会话 in 会话列表:
            if 总数 <= 内存消息缓存上限:
                break
            消息列表 = 会话.get("messages") or []
            保留数量 = 目标保留数量
            旧数量 = len(消息列表)
            if 旧数量 <= 保留数量:
                continue
            会话["messages"] = 消息列表[-保留数量:]
            总数 -= 旧数量 - len(会话["messages"])
        _消息缓存总数缓存 = max(0, 总数)
    except Exception:
        _消息缓存总数缓存 = max(0, 总数)


def 记录发送消息(
    会话标识: str,
    类型: str,
    内容: str,
    appid: str = "",
    *,
    消息ID: str = "",
    自身REFIDX: str = "",
    引用ID: str = "",
    媒体: dict[str, Any] | None = None,
    键盘按钮: list[list[dict[str, Any]]] | None = None,
    发送者昵称: str = "",
    发送者头像: str = "",
    来源: str = "",
    发送时间: Any = None,
) -> dict[str, Any] | None:
    """把机器人发送的消息写入缓存，并按一条新消息累计未读数。"""
    global 发送序号, _消息缓存总数缓存
    try:
        消息ID = _规范消息ID(消息ID)
        会话 = _取得会话缓存(会话标识, 类型, appid)
        成功时间戳 = _转数字时间戳(发送时间) or int(time.time())
        来源值 = str(来源 or "web_panel").strip() or "web_panel"
        键盘按钮值 = 提取消息键盘按钮({"keyboard_buttons": 键盘按钮})
        媒体值 = 媒体 or _提取媒体字段(内容)
        媒体值 = _补充媒体文字位置(媒体值, 内容)
        if 媒体值:
            内容 = _媒体文字去占位(内容)
        头像值 = str(发送者头像 or "").strip()
        机器人来源 = 来源值.startswith("bot_") or 来源值 == "web_panel"
        机器人资料: dict[str, Any] = {}
        if 机器人来源:
            资料键 = str(appid or "").strip()
            机器人缓存项 = 机器人资料缓存.get(资料键) if 资料键 else None
            if isinstance(机器人缓存项, tuple) and len(机器人缓存项) > 1:
                缓存资料 = 机器人缓存项[1]
                if isinstance(缓存资料, dict) and 缓存资料.get("appid") == 资料键:
                    机器人资料 = 缓存资料
                    if not 头像值:
                        头像值 = str(
                            机器人资料.get("avatar")
                            or 机器人资料.get("avatar_url")
                            or ""
                        ).strip()
        if 机器人来源 and not str(发送者昵称 or "").strip():
            发送者昵称 = str(
                机器人资料.get("username")
                or 机器人资料.get("name")
                or "机器人"
            ).strip()
        # event._post_send、send_by_session 和网页直发可能分别捕获同一
        # 次发送。响应没有消息 ID 时，以来源、内容和短时间窗口合并交叉记账。
        重复发送记录 = _查找重复机器人发送(
            会话,
            类型,
            内容,
            媒体值,
            成功时间戳,
            来源值,
            消息ID,
        )
        if 重复发送记录 is not None:
            _合并重复消息(
                重复发送记录,
                {
                    "message_id": 消息ID,
                    "content": 内容,
                    "media": 媒体值,
                    "avatar": 头像值,
                    "refidx": 自身REFIDX or "",
                    "reference_id": 引用ID or "",
                    "is_self": True,
                    "is_bot": True,
                    "source": 来源值,
                    "chat_type": 类型,
                    "appid": str(appid or ""),
                    "keyboard_buttons": 键盘按钮值,
                    "ts": 成功时间戳,
                },
            )
            if 键盘按钮值 and _消息数据库已配置():
                _排队消息持久化("message", dict(重复发送记录))
            _更新会话摘要(会话, 重复发送记录)
            _推送消息事件(重复发送记录, 会话)
            if 消息ID:
                _记录自己发送消息(会话标识, 类型, appid, 消息ID)
            _安排图床消息归档(重复发送记录)
            return 重复发送记录
        if 消息ID:
            已有记录 = next(
                (
                    x for x in reversed(会话["messages"] or [])
                    if _规范消息ID(x.get("message_id")) == 消息ID
                ),
                None,
            )
            if 已有记录 is not None:
                _合并重复消息(
                    已有记录,
                    {
                        "message_id": str(消息ID),
                        "content": 内容,
                        "media": 媒体 or _提取媒体字段(内容),
                        "avatar": 头像值,
                        "refidx": 自身REFIDX or "",
                        "reference_id": 引用ID or "",
                        "is_self": True,
                        "is_bot": True,
                        "source": 来源值,
                        "chat_type": 类型,
                        "appid": str(appid or ""),
                        "keyboard_buttons": 键盘按钮值,
                        "ts": 成功时间戳,
                    },
                )
                if 键盘按钮值 and _消息数据库已配置():
                    _排队消息持久化("message", dict(已有记录))
                _更新会话摘要(会话, 已有记录)
                _推送消息事件(已有记录, 会话)
                _记录自己发送消息(会话标识, 类型, appid, 消息ID)
                _安排图床消息归档(已有记录)
                return 已有记录
        发送序号 += 1
        记录: dict[str, Any] = {
            "id": 发送序号,
            **_新聊天记录接收标记(),
            "_session": str(会话标识 or ""),
            "message_id": 消息ID,
            "refidx": str(自身REFIDX or "").strip(),
            "user_id": "",
            "appid": str(appid or 会话.get("appid") or ""),
            "nickname": 发送者昵称 or "我",
            "content": 内容,
            "timestamp": _格式化时间戳(成功时间戳),
            "is_self": True,
            "is_bot": True,
            "source": 来源值,
            "avatar": 头像值,
            "raw_message": _序列化原始消息含键盘(None, 键盘按钮值),
            "keyboard_buttons": 键盘按钮值,
            "recalled": False,
            "media": 媒体值,
            "reference_id": 引用ID or "",
            "chat_type": 类型,
            "ts": 成功时间戳,
        }
        会话["messages"].append(记录)
        _消息缓存总数缓存 += 1
        会话["msg_count"] = max(
            int(会话.get("msg_count") or 0),
            len(会话["messages"]),
        )
        # 网页/机器人主动发送同样是一条新消息，保持未读红点按消息数累计。
        会话["unread"] = int(会话.get("unread") or 0) + 1
        _持久化未读数(_会话作用域键(会话标识, 类型, appid), 会话["unread"])
        if 来源.startswith("bot_"):
            logger.debug(
                "消息记录已捕获机器人发送：会话类型=%s，来源=%s，消息ID=%s，文本长度=%d",
                类型,
                来源,
                str(消息ID or "")[:80],
                len(str(内容 or "")),
            )
        if 消息ID:
            _记录自己发送消息(会话标识, 类型, appid, 消息ID)
        if _消息数据库已配置():
            try:
                _排队消息持久化("message", dict(记录))
            except Exception as 存储异常:
                logger.debug("消息记录入库失败：错误类型=%s", type(存储异常).__name__)
        if len(会话["messages"]) > 每会话缓存消息数:
            旧数量 = len(会话["messages"])
            会话["messages"] = 会话["messages"][-每会话缓存消息数:]
            _消息缓存总数缓存 = max(
                0,
                _消息缓存总数缓存 - (旧数量 - len(会话["messages"])),
            )
        _更新会话摘要(会话, 记录)
        if 类型 == "group":
            _恢复新活动群会话查询(会话标识, appid)
        # 机器人发送回复也属于一条新消息；只有设置会话已读才会清零红点。
        _推送消息事件(记录, 会话)
        _裁剪总缓存()
        _安排图床消息归档(记录)
        return 记录
    except Exception as exc:
        logger.warning("消息记录发送缓存写入失败：错误类型=%s", type(exc).__name__)
        return None


def 设置会话已读(会话标识: str, 类型: str = "group", appid: str = "") -> bool:
    try:
        会话标识 = str(会话标识 or "").strip()
        会话 = _读取作用域会话缓存(会话标识, 类型, appid)
        if 会话:
            会话["unread"] = 0
            会话["_history_read_order"] = _聊天记录接收序号 + 1
        _持久化未读数(_会话作用域键(会话标识, 类型, appid), 0)
        return True
    except Exception:
        return False


async def 获取群成员最近消息编号(
    会话标识: str, 用户标识: str, 当前消息: str, 上限: int = 30,
    appid: str = "", *, 历史过滤: Any = None,
) -> list[str]:
    """合并接收缓存与持久化历史，触发消息固定占用一个名额。"""
    会话标识 = str(会话标识 or "").strip()
    用户标识 = str(用户标识 or "").strip()
    当前消息 = _规范消息ID(当前消息)
    if not 会话标识 or not 用户标识 or not 当前消息 or 是本地系统消息(当前消息):
        return []
    上限 = max(1, min(30, int(上限)))
    if 历史过滤 is not None:
        appid = str(appid or "").strip()
        if not callable(历史过滤) or not re.fullmatch(r"[0-9]{4,32}", appid):
            return []
        数据库快照, 数据库键 = _群成员状态上下文()
        会话 = _读取作用域会话缓存(会话标识, "group", appid)
    else:
        会话 = 消息缓存.get(会话标识) or {}
        appid = str(appid or 会话.get("appid") or "").strip()
    缓存消息 = list(会话.get("messages") or [])

    def 完整编号(记录: dict[str, Any]) -> str:
        编号 = _规范消息ID(记录.get("message_id"))
        if 历史过滤 is not None and (
            not 编号 or len(编号) > 512 or any(not 33 <= ord(字符) <= 126 for 字符 in 编号)
        ):
            return ""
        if len(编号) == 128:
            if _消息存储 is None:
                return ""
            编号 = _消息存储.恢复群消息完整编号(
                编号, 记录.get("raw_message"), 会话标识, 用户标识, appid,
            )
            if 编号:
                记录["message_id"] = 编号
        return 编号

    def 当前作用域(记录: dict[str, Any]) -> bool:
        return (
            not 是本地系统消息(记录.get("message_id"), 记录.get("source"))
            and str(记录.get("user_id") or "") == 用户标识
            and str(记录.get("chat_type") or (会话.get("chat_type") if 历史过滤 is None else "") or "") == "group"
            and str(记录.get("_session") or (会话标识 if 历史过滤 is None else "")) == 会话标识
            and (not appid or str(记录.get("appid") or "") == appid)
        )

    截至时间 = int(time.time())
    缓存含触发消息 = False
    for 索引, 记录 in enumerate(缓存消息):
        旧编号 = _规范消息ID(记录.get("message_id"))
        是锚点 = 旧编号 == 当前消息 or (
            len(旧编号) == 128 and 当前消息.startswith(旧编号)
            and 当前作用域(记录) and 完整编号(记录) == 当前消息
        )
        if 当前作用域(记录) and 是锚点:
            截至时间 = int(记录.get("ts") or 截至时间)
            缓存消息 = 缓存消息[:索引 + 1]
            缓存含触发消息 = True
            break
    内存记录 = []
    已检查 = 0
    for 记录 in reversed(缓存消息):
        if (not 当前作用域(记录) or (历史过滤 is None and (记录.get("is_self")
                or str(记录.get("member_role") or "").lower() in {"owner", "admin", "群主", "管理员"}))
                or int(记录.get("ts") or 0) > 截至时间):
            continue
        已检查 += 1
        编号 = 完整编号(记录)
        if 历史过滤 is not None and not 编号:
            return []
        if 编号:
            项 = {"message_id": 编号, "ts": int(记录.get("ts") or 0),
                  "recalled": bool(记录.get("recalled"))}
            if 历史过滤 is not None:
                项.update({字段: copy.deepcopy(记录.get(字段)) for 字段 in (
                    "content", "raw_message", "appid", "_session", "chat_type", "user_id", "source", "member_role", "is_self",
                )})
            内存记录.append(项)
        if 已检查 >= 上限:
            break
    数据库记录 = []
    if _消息存储 is not None and _消息数据库已配置():
        if 历史过滤 is not None:
            数据库记录 = await _异步执行消息记录同步(
                _消息存储.执行数据库配置快照操作, 数据库快照,
                partial(_消息存储.读取群成员最近消息, 会话标识, 用户标识, 当前消息, 截至时间, 上限, appid, 包含内容=True),
            )
            if 数据库记录 is None or _群成员状态上下文()[1] != 数据库键:
                return []
        else:
            数据库记录 = await _异步执行消息记录同步(
                _消息存储.读取群成员最近消息, 会话标识, 用户标识, 当前消息, 截至时间, 上限, appid,
            )
    if not 缓存含触发消息:
        数据库触发记录 = next((记录 for 记录 in 数据库记录 if 记录["message_id"] == 当前消息), None)
        if 数据库触发记录 is not None:
            # 触发消息只在数据库时，同秒顺序以持久化 ID 边界为准。
            内存记录 = [记录 for 记录 in 内存记录 if 记录["ts"] < 数据库触发记录["ts"]]
    # 相同消息的撤回状态取并集；同秒时优先使用实时接收顺序。
    候选: dict[str, dict[str, Any]] = {}
    for 记录 in [*内存记录, *数据库记录]:
        if 历史过滤 is not None and not 当前作用域(记录):
            continue
        编号 = _规范消息ID(记录.get("message_id"))
        if not 编号 or 编号 == 当前消息 or 是本地系统消息(编号, 记录.get("source")):
            continue
        if 编号 in 候选:
            候选[编号]["recalled"] |= bool(记录.get("recalled"))
        else:
            候选[编号] = dict(记录)
    最近记录 = sorted(候选.values(), key=lambda 记录: 记录["ts"], reverse=True)[:上限 - 1]
    if 历史过滤 is None:
        return [当前消息, *[记录["message_id"] for 记录 in 最近记录 if not 记录["recalled"]]]
    结果 = [当前消息]
    for 记录 in 最近记录:
        if (记录["recalled"] or 记录.get("is_self")
                or str(记录.get("member_role") or "").lower() in {"owner", "admin", "群主", "管理员"}):
            continue
        原文, 内容 = 记录.get("raw_message"), 记录.get("content")
        if (not isinstance(原文, str) or not 原文 or 原文.endswith("...[已截断]")
                or not isinstance(内容, str)):
            continue
        try:
            if len(原文.encode("utf-8")) > 65536 or len(内容.encode("utf-8")) > 65536 or not 历史过滤(记录):
                continue
        except Exception as 异常:
            logger.debug("广告历史内容检查跳过：error_type=%s", type(异常).__name__)
            continue
        结果.append(记录["message_id"])
    return 结果 if _群成员状态上下文()[1] == 数据库键 else []


def _定位群成员撤回锚点(记录列表, 锚点消息ID):
    候选 = [项 for 项 in 记录列表 if 锚点消息ID in (项.get("_recall_original_id"), 项.get("_recall_id"))]
    if not 候选:
        return None
    if (not 候选[0].get("_recall_id")
            or len({(项.get("_recall_id"), _历史消息排序键(项)) for 项 in 候选}) != 1):
        raise RuntimeError("recall_anchor_conflict")
    return 候选[0]


def 群消息清理代次(会话标识: str, appid: str) -> tuple[int, int]:
    return _会话清理代次(会话标识, appid, "group")


def _会话清理代次(会话标识: str, appid: str, 类型: str) -> tuple[int, int]:
    return (_聊天记录清理代次.get((appid, "", ""), 0),
            _聊天记录清理代次.get((appid, 类型, 会话标识), 0))


async def 获取群成员最近可撤回消息编号(
    会话标识: str, 用户标识: str, appid: str = "", 上限: int = 40, *, 截至时间: Any = None,
    锚点消息ID: str | None = None,
) -> list[str]:
    """右键移除取所点消息前后各半，其他入口取最近消息。固定窗口后再过滤。"""
    if 锚点消息ID is not None and (not isinstance(锚点消息ID, str)
            or not re.fullmatch(r"[!-~]{1,512}", 锚点消息ID) or 是本地系统消息(锚点消息ID)):
        raise ValueError("invalid_recall_anchor")
    会话标识, 用户标识, appid = (str(值 or "").strip() for 值 in (会话标识, 用户标识, appid))
    if not appid:
        应用 = {str(会话.get("appid") or "").strip() for 标识, 会话 in _遍历作用域会话缓存()
                if 标识 == 会话标识 and 会话.get("chat_type") == "group"}
        appid = next(iter(应用)) if len(应用) == 1 else ""
    if not 会话标识 or not 用户标识 or not re.fullmatch(r"[0-9]{4,32}", appid) or _消息存储 is None:
        return []
    上限 = max(1, min(40, int(上限)))
    截止版本 = _群成员状态版本(time.time() if 截至时间 is None else 截至时间)
    if not 截止版本:
        return []
    截止 = 截止版本 / 1_000_000
    数据库快照, 数据库键 = _群成员状态上下文()
    清理代次 = 群消息清理代次(会话标识, appid)
    会话 = _读取作用域会话缓存(会话标识, "group", appid)
    缓存 = []
    for 项 in 会话.get("messages") or ():
        if not isinstance(项, dict) or (
            str(项.get("appid") or "") != appid or str(项.get("chat_type") or "") != "group"
            or str(项.get("_session") or 会话标识) != 会话标识 or str(项.get("user_id") or "") != 用户标识
            or 是本地系统消息(项.get("message_id"), 项.get("source"))
            or int(项.get("ts") or 0) > 截止 or _聊天记录已清理(项)
        ):
            continue
        记录 = dict(项)
        记录["_recall_original_id"] = _规范消息ID(项.get("message_id"))
        记录["_recall_id"] = _消息存储.恢复群消息完整编号(记录.get("message_id"), 记录.get("raw_message"), 会话标识, 用户标识, appid)
        if 记录["_recall_id"]:
            记录["message_id"] = 记录["_recall_id"]
        缓存.append(记录)
    数据库记录 = []
    if _消息数据库已配置():
        查询 = partial(_消息存储.读取群成员最近可撤回候选, 会话标识, 用户标识, appid, 截止, 上限)
        if 锚点消息ID is not None:
            热点 = _定位群成员撤回锚点(缓存, 锚点消息ID)
            查询 = partial(查询, 锚点消息ID=热点["_recall_id"] if 热点 else 锚点消息ID,
                         缓存位置=_历史消息排序键(热点) if 热点 else None, 接收来源=_聊天记录接收来源)
        数据库记录 = await _异步执行消息记录同步(_消息存储.执行数据库配置快照操作, 数据库快照, 查询)
        if (数据库记录 is None or _群成员状态上下文()[1] != 数据库键
                or 清理代次 != 群消息清理代次(会话标识, appid)):
            raise RuntimeError("recent_messages_unavailable")
    # 同一记录的撤回/保护状态取并集，按稳定历史身份或完整 ID 合并缓存与数据库。
    候选: list[dict[str, Any]] = []
    索引: dict[tuple[Any, ...], int] = {}
    全部记录 = [项 for 项 in [*数据库记录, *缓存] if isinstance(项, dict)
            and 项.get("appid") == appid and 项.get("chat_type") == "group"
            and (项.get("_session") or 会话标识) == 会话标识 and 项.get("user_id") == 用户标识
            and not 是本地系统消息(项.get("message_id"), 项.get("source")) and int(项.get("ts") or 0) <= 截止]
    锚点 = _定位群成员撤回锚点(全部记录, 锚点消息ID) if 锚点消息ID is not None else None
    if 锚点消息ID is not None and 锚点 is None:
        raise RuntimeError("recall_anchor_missing")
    for 项 in 全部记录:
        身份 = []
        # 相同的损坏或截断编号可能属于不同消息，不能把两个窗口位置合并成一个。
        编号 = 项.get("_recall_id") if 锚点 is not None else _规范消息ID(项.get("message_id"))
        if 编号:
            身份.append(("message", 编号))
        if 锚点 is not None:
            主键 = _历史数据库序号(项)
            if 主键:
                身份.append(("database", 主键))
        标记 = _历史接收标记(项.get("history_origin"), 项.get("history_order"))
        if 标记:
            身份.append(("history", *标记))
        位置 = next((索引[键] for 键 in 身份 if 键 in 索引), None)
        if 位置 is None:
            位置 = len(候选)
            候选.append(dict(项))
        else:
            已有 = 候选[位置]
            if 锚点 is not None and (not _历史身份兼容(已有, 项) or any(索引.get(键, 位置) != 位置 for 键 in 身份)):
                raise RuntimeError("recall_identity_conflict")
            已有["recalled"] = bool(已有.get("recalled") or 项.get("recalled"))
            已有["is_self"] = bool(已有.get("is_self") or 项.get("is_self"))
            已有["is_bot"] = bool(已有.get("is_bot") or 项.get("is_bot"))
            if _规范QQ群成员角色(项.get("member_role")) in {"owner", "admin"}:
                已有["member_role"] = 项["member_role"]
            if 项.get("_recall_id") and (not 已有.get("_recall_identity_checked") or 已有.get("_recall_id")):
                已有["_recall_id"] = 项["_recall_id"]
        for 键 in 身份:
            索引[键] = 位置
    def 撤回排序键(记录: dict[str, Any]) -> tuple[int, bool, int, str]:
        当前进程 = str(记录.get("history_origin") or "") == _聊天记录接收来源
        顺序 = int(记录.get("history_order") or 0) if 当前进程 else int(记录.get("id") or 0)
        return int(记录.get("ts") or 0), 当前进程, 顺序, _规范消息ID(记录.get("message_id"))
    if 锚点 is None:
        窗口 = sorted(候选, key=撤回排序键, reverse=True)[:上限]
    else:
        # 不把定位消息计入任一侧，不足、已撤回或受保护的位置不能跨侧补取。
        位置 = _历史消息排序键(锚点)
        if sum(_历史消息排序键(项) == 位置 for 项 in 候选) != 1:
            raise RuntimeError("recall_anchor_conflict")
        每侧 = 上限 // 2
        之前 = sorted((项 for 项 in 候选 if _历史消息排序键(项) < 位置), key=_历史消息排序键, reverse=True)
        之后 = sorted((项 for 项 in 候选 if _历史消息排序键(项) > 位置), key=_历史消息排序键)
        窗口 = 之前[:每侧] + 之后[:每侧]
    结果 = []
    for 记录 in 窗口:
        编号 = 记录.get("_recall_id")
        if (not 编号 or 记录.get("recalled") or 记录.get("is_self") or 记录.get("is_bot") or _规范QQ群成员角色(记录.get("member_role")) in {"owner", "admin"}
                or _撤回标记有效("group", (数据库键, appid, 会话标识, 编号))):
            continue
        if 编号 not in 结果:
            结果.append(编号)
    return 结果


async def 异步标记群消息撤回(会话标识: str, 消息ID: str, appid: str) -> bool:
    return await _异步标记会话撤回(会话标识, 消息ID, appid, "group")


async def _异步标记会话撤回(会话标识: str, 消息ID: str, appid: str, 类型: str) -> bool:
    """仅更新本数据库、机器人、会话类型及会话内的真实消息，不写入旧两元同步表。"""
    if 类型 not in _按类型撤回待同步:
        return False
    会话标识, 消息ID, appid = (str(值 or "").strip() for 值 in (会话标识, 消息ID, appid))
    if (not 会话标识 or not 消息ID or len(消息ID) > 512 or 是本地系统消息(消息ID)
            or not all(33 <= ord(字符) <= 126 for 字符 in 消息ID) or not re.fullmatch(r"[0-9]{4,32}", appid)):
        return False
    数据库快照, 数据库键 = _群成员状态上下文()
    当前时间 = time.time()
    待同步 = _按类型撤回待同步[类型]
    for 键, 时间 in list(待同步.items()):
        if 当前时间 - 时间 >= 600:
            待同步.pop(键, None)
    待同步[(数据库键, appid, 会话标识, 消息ID)] = 当前时间
    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    找到 = False
    for 记录 in 会话.get("messages") or ():
        if (isinstance(记录, dict) and str(记录.get("appid") or "") == appid and 记录.get("chat_type") == 类型
                and str(记录.get("_session") or 会话标识) == 会话标识 and str(记录.get("chat_id") or 会话标识) == 会话标识
                and _规范消息ID(记录.get("message_id")) == 消息ID):
            记录["recalled"] = True
            找到 = True
            _推送消息事件(记录, 会话)
    if _消息存储 is None or not _消息数据库已配置():
        return 找到
    async with _数据库写入锁:
        已存 = await _异步执行消息记录同步(_消息存储.执行数据库配置快照操作, 数据库快照,
            partial(_消息存储.标记作用域消息撤回, 会话标识, 消息ID, appid, 类型))
    return bool(找到 or 已存)


def 标记撤回(会话标识: str, 消息ID: str, *, 持久化: bool = True) -> bool:
    会话标识 = str(会话标识 or "").strip()
    消息ID = str(消息ID or "").strip()
    if not 会话标识 or not 消息ID:
        return False
    当前时间 = time.time()
    for 键, 时间戳 in list(已撤回消息待同步.items()):
        if 当前时间 - float(时间戳 or 0) >= 10 * 60:
            已撤回消息待同步.pop(键, None)
    会话 = 消息缓存.get(会话标识)
    找到 = False
    已更新记录: list[dict[str, Any]] = []
    if 会话:
        for 记录 in 会话.get("messages", []):
            if str(记录.get("message_id") or "").strip() == 消息ID:
                记录["recalled"] = True
                找到 = True
                已更新记录.append(记录)
    存储已标记 = False
    if 持久化 and _消息存储 is not None:
        try:
            存储已标记 = bool(_消息存储.标记消息撤回(会话标识, 消息ID))
        except Exception:
            存储已标记 = False
    if not 持久化 or (not 找到 and not 存储已标记):
        已撤回消息待同步[(会话标识, 消息ID)] = 当前时间
    if 已更新记录 and 会话:
        for 记录 in 已更新记录:
            _推送消息事件(记录, 会话)
    return 找到 or 存储已标记


def _读取平台实例列表(上下文: Any) -> list[Any]:
    平台管理器 = _读取字段(上下文, "platform_manager") if 上下文 is not None else None
    平台列表 = _读取字段(平台管理器, "platform_insts", None)
    if isinstance(平台列表, (list, tuple)):
        return list(平台列表)
    获取实例 = getattr(平台管理器, "get_insts", None)
    if not callable(获取实例):
        return []
    try:
        平台列表 = 获取实例()
    except Exception:
        return []
    return list(平台列表) if isinstance(平台列表, (list, tuple)) else []


def _是QQ官方平台(平台实例: Any) -> bool:
    try:
        元信息 = 平台实例.meta()
        名称 = str(_读取字段(元信息, "name") or "").strip().casefold()
        配置 = _读取字段(平台实例, "config")
        类型 = str(_读取字段(配置, "type") or "").strip().casefold()
        return (
            名称 in {"qq_official", "qqofficial"}
            or 类型 in {"qq_official", "qqofficial"}
            or "qq 机器人官方" in 名称
        )
    except Exception:
        return False


def _读取已配置QQ官方机器人(上下文: Any = None) -> list[dict[str, Any]]:
    """从 AstrBot 公开配置入口投影机器人资料，包含停用平台且不返回凭据。"""
    上下文 = 上下文 if 上下文 is not None else 当前插件上下文
    平台配置 = None
    获取配置 = getattr(上下文, "get_config", None)
    if callable(获取配置):
        try:
            配置 = 获取配置()
            读取 = getattr(配置, "get", None)
            平台配置 = 读取("platform") if callable(读取) else None
        except Exception as 异常:
            logger.debug("QQ官方机器人配置枚举失败：错误类型=%s", type(异常).__name__)
    if not isinstance(平台配置, (list, tuple)):
        管理器 = _读取字段(上下文, "platform_manager")
        平台配置 = _读取字段(管理器, "platforms_config")
    if not isinstance(平台配置, (list, tuple)):
        return []
    结果 = []
    for 配置 in 平台配置:
        if not isinstance(配置, dict):
            continue
        类型 = str(配置.get("type") or "").strip().casefold()
        appid = str(配置.get("appid") or 配置.get("app_id") or "").strip()
        if 类型 not in {"qq_official", "qqofficial"} or not re.fullmatch(r"[0-9]{4,32}", appid):
            continue
        结果.append({
            "appid": appid,
            "platform_id": str(配置.get("id") or "").strip(),
            "type": 类型,
            "enable": bool(配置.get("enable")),
        })
    return 结果


def _QQ官方配置映射(上下文: Any = None) -> dict[str, dict[str, Any]]:
    """同一 AppID 有多条配置时，与机器人选择页一致，优先启用项。"""
    结果: dict[str, dict[str, Any]] = {}
    for 配置 in _读取已配置QQ官方机器人(上下文):
        appid = 配置["appid"]
        if appid not in 结果 or 配置["enable"]:
            结果[appid] = 配置
    return 结果


def _通道认证AppID(http: Any) -> str:
    appid = str(_读取字段(_读取字段(http, "_token"), "app_id") or "").strip()
    return appid if re.fullmatch(r"[0-9]{4,32}", appid) else ""


def _已加载机器人认证AppID(平台: Any) -> str:
    return 获取QQ客户端认证AppID(_读取字段(平台, "client"))


def _QQ官方平台状态(平台: Any) -> str:
    状态值 = _读取字段(平台, "status")
    状态 = str(_读取字段(状态值, "value", 状态值) or "unknown").strip().casefold()
    客户端 = _读取字段(平台, "client")
    if 状态 == "running" and _读取字段(客户端, "closed") is True:
        return "stopped"
    连接 = _读取字段(客户端, "websocket")
    if 状态 == "running" and _读取字段(连接, "running") is True and _读取字段(连接, "ready") is False:
        return "pending"
    return 状态


def 获取已配置机器人AppID列表(上下文: Any = None) -> list[str]:
    """控制台只允许 AstrBot 已配置或真实加载的 QQ 官方机器人身份。"""
    上下文 = 上下文 if 上下文 is not None else 当前插件上下文
    appids = {项["appid"] for 项 in _读取已配置QQ官方机器人(上下文)}
    for 平台 in _读取平台实例列表(上下文):
        if _是QQ官方平台(平台):
            appids.add(_已加载机器人认证AppID(平台))
    return sorted(appid for appid in appids if appid)


def 获取QQ官方平台(上下文: Any = None, appid: str = "") -> Any | None:
    上下文 = 上下文 if 上下文 is not None else 当前插件上下文
    目标AppID = str(appid or "").strip()
    首个官方平台 = None
    for 平台实例 in _读取平台实例列表(上下文):
        try:
            if not _是QQ官方平台(平台实例):
                continue
            if 首个官方平台 is None:
                首个官方平台 = 平台实例
            if not 目标AppID:
                return 平台实例
            if _平台实例appid(平台实例) == 目标AppID:
                return 平台实例
        except Exception:
            continue
    return None if 目标AppID else 首个官方平台


def _获取消息操作平台(appid: str = "") -> tuple[Any, str]:
    """写操作只使用明确机器人；缺少 AppID 时仅兼容唯一官方实例。"""
    appid = str(appid or "").strip()
    if appid:
        平台 = 获取QQ官方平台(appid=appid)
    else:
        平台列表 = [项 for 项 in _读取平台实例列表(当前插件上下文) if _是QQ官方平台(项)]
        平台 = 平台列表[0] if len(平台列表) == 1 and len(获取已配置机器人AppID列表()) == 1 else None
        appid = _平台实例appid(平台) if 平台 is not None else ""
    if 平台 is None or not appid:
        return None, ""
    已配置 = _QQ官方配置映射().get(appid)
    if 已配置 and not 已配置["enable"]:
        return None, ""
    配置 = _读取字段(平台, "config")
    配置号 = str(_读取字段(配置, "appid") or _读取字段(配置, "app_id") or "").strip()
    if (_QQ官方平台状态(平台) in {"disabled", "stopped", "pending", "error"}
            or _读取字段(配置, "enable") is False or (配置号 and 配置号 != appid)):
        return None, ""
    通道 = 获取HTTP通道(平台)
    if 通道 is None or str(_读取字段(_读取字段(通道[1], "_token"), "app_id") or "").strip() != appid:
        return None, ""
    return 平台, appid


def 获取HTTP通道(平台实例: Any = None) -> tuple[Any, Any] | None:
    """返回指定实例的 (bot_api, http)，解析失败不借用其他机器人。"""
    if 平台实例 is None:
        return None
    客户端 = _读取字段(平台实例, "client")
    api = _读取字段(客户端, "api")
    _http = 获取QQ认证通道(客户端)
    if _http is None:
        return None
    return api, _http


async def _读取机器人公开资料(平台实例: Any, appid: str) -> dict[str, str]:
    """资料按真实认证 AppID 隔离；失败只短暂冷却，不写六小时空缓存。"""
    客户端 = _读取字段(平台实例, "client")
    api = _读取字段(客户端, "api")

    def 仍匹配() -> bool:
        配置 = _读取字段(平台实例, "config")
        配置号 = str(_读取字段(配置, "appid") or _读取字段(配置, "app_id") or "").strip()
        当前配置 = _QQ官方配置映射().get(appid)
        return (
            _读取字段(平台实例, "client") is 客户端 and _读取字段(客户端, "api") is api
            and _已加载机器人认证AppID(平台实例) == appid
            and _读取字段(客户端, "closed") is not True
            and _读取字段(配置, "enable") is not False and (not 配置号 or 配置号 == appid)
            and (当前配置 is None or 当前配置["enable"])
            and any(项 is 平台实例 for 项 in _读取平台实例列表(当前插件上下文))
        )

    if not appid or _已加载机器人认证AppID(平台实例) != appid:
        return {}
    锁 = 机器人资料请求锁.setdefault(appid, asyncio.Lock())
    async with 锁:
        if not 仍匹配():
            return {}
        当前时间 = time.time()
        已缓存 = 机器人资料缓存.get(appid)
        旧资料 = dict(已缓存[1]) if 已缓存 and 已缓存[1].get("appid") == appid else {}
        if 旧资料 and 当前时间 - float(已缓存[0] or 0) < 机器人资料缓存秒数:
            return 旧资料
        if 当前时间 < 机器人资料失败冷却.get(appid, 0):
            return 旧资料
        try:
            async with _机器人资料请求信号量:
                if not 仍匹配():
                    return {}
                # qq-botpy 和新版 QQOfficialPluginAPI 都提供 GET /users/@me。
                响应 = await asyncio.wait_for(api.me(), timeout=5)
            if not 仍匹配():
                return {}
            资料 = {
                "appid": appid,
                "id": str(_提取发送响应字段(响应, "id") or "").strip(),
                "username": str(_提取发送响应字段(响应, "username", "name") or "").strip(),
                "avatar": str(_提取发送响应字段(响应, "avatar", "avatar_url") or "").strip(),
            }
            if not 资料["username"] and not 资料["avatar"]:
                机器人资料失败冷却[appid] = 当前时间 + 30
                return 旧资料
            机器人资料缓存[appid] = (time.time(), dict(资料))
            机器人资料失败冷却.pop(appid, None)
            return 资料
        except Exception as 异常:
            if not 仍匹配():
                return {}
            机器人资料失败冷却[appid] = 当前时间 + 30
            字段 = 提取QQ官方错误字段(异常)
            logger.debug(
                "QQ官方机器人资料读取失败：错误类型=%s, http_status=%s, code=%s, err_code=%s, reason=%s",
                type(异常).__name__, 字段["http_status"], 字段["code"], 字段["err_code"],
                获取QQ官方异常说明(异常, "self_info"),
            )
            return 旧资料


async def 获取机器人资料(appid: str = "") -> dict[str, str]:
    """按认证 AppID 读取公开资料；未知目标不回退其他机器人。"""
    平台实例 = 获取QQ官方平台(appid=appid)
    if 平台实例 is None:
        return {}
    实际AppID = _已加载机器人认证AppID(平台实例)
    if appid and 实际AppID != appid:
        return {}
    return await _读取机器人公开资料(平台实例, 实际AppID)


async def _统计内存机器人消息(appid列表: list[str], *, 读取失败: bool = False) -> dict[str, dict[str, Any]]:
    """热点记录是部分统计；只按原消息身份计数，缺失身份不归入其他机器人。"""
    群集合 = {应用: set() for 应用 in appid列表}
    用户集合 = {应用: set() for 应用 in appid列表}
    已知应用: set[str] = set()
    已扫描 = 0
    for 会话标识, 会话 in _遍历作用域会话缓存():
        应用 = str(会话.get("appid") or "").strip()
        类型 = str(会话.get("chat_type") or "group")
        if 应用 not in 群集合 or 类型 not in {"group", "user"}:
            continue
        记录列表 = list(会话.get("messages") or [])
        if 记录列表 or int(会话.get("msg_count") or 0) > 0:
            已知应用.add(应用)
            if 类型 == "group" and 会话标识:
                群集合[应用].add(会话标识)
        for 记录 in 记录列表:
            已扫描 += 1
            if 已扫描 % 512 == 0:
                await asyncio.sleep(0)
            if (not isinstance(记录, dict) or str(记录.get("appid") or "").strip() != 应用
                    or 记录.get("is_self") or 记录.get("is_bot") is True):
                continue
            用户 = str(记录.get("user_id") or "").strip()
            if re.fullmatch(r"[A-Za-z0-9_-]{5,128}", 用户):
                用户集合[应用].add(用户)
    return {应用: {
        "group_count": None if 读取失败 and 应用 not in 已知应用 else len(群集合[应用]),
        "user_count": None if 读取失败 and 应用 not in 已知应用 else len(用户集合[应用]),
        "source": "memory", "status": "unavailable" if 读取失败 and 应用 not in 已知应用 else "partial",
    } for 应用 in appid列表}


async def 获取机器人消息统计(appid列表: list[str], *, 仅缓存: bool = False) -> dict[str, dict[str, Any]]:
    """选择页批量统计；仅缓存模式不等待在途任务，也不扫描消息。"""
    应用列表 = sorted({str(值).strip() for 值 in appid列表
                       if re.fullmatch(r"[0-9]{4,32}", str(值).strip())})
    if not 应用列表:
        return {}
    存储统计 = getattr(_消息存储, "批量统计机器人消息", None)
    if not _消息数据库已配置() or not callable(存储统计):
        return {} if 仅缓存 else await _统计内存机器人消息(应用列表)
    try:
        数据库快照 = _消息存储.获取数据库配置快照(当前插件配置)
        数据库键 = _消息存储.获取数据库初始化键(数据库快照)
    except Exception as 异常:
        logger.debug("机器人统计配置读取失败：错误类型=%s", type(异常).__name__)
        return {} if 仅缓存 else await _统计内存机器人消息(应用列表, 读取失败=True)
    键 = (数据库键, tuple(应用列表), _聊天记录清理序号)
    缓存 = _机器人消息统计缓存.get(键)
    # 首屏保留同库、同机器人集合的旧计数；常规请求仍按有效期刷新。
    if 缓存 and (仅缓存 or 缓存[0] > time.monotonic()):
        return copy.deepcopy(缓存[1])
    if 仅缓存:
        return {}
    任务 = _机器人消息统计任务.get(键)
    if 任务 is None or 任务.done() or 任务.get_loop() is not asyncio.get_running_loop():
        async def 读取() -> dict[str, dict[str, Any]]:
            try:
                循环 = asyncio.get_running_loop()
                结果 = await 循环.run_in_executor(
                    _获取消息记录执行器(),
                    partial(_消息存储.执行数据库配置快照操作, 数据库快照, 存储统计, 应用列表),
                )
            except Exception as 异常:
                logger.debug("机器人消息统计失败：错误类型=%s", type(异常).__name__)
                结果 = None
            if not isinstance(结果, dict):
                结果 = await _统计内存机器人消息(应用列表, 读取失败=True)
                有效秒数 = 30
            else:
                结果 = {应用: {**结果.get(应用, {"group_count": 0, "user_count": 0}),
                               "source": "database", "status": "ready"} for 应用 in 应用列表}
                有效秒数 = 60
            if len(_机器人消息统计缓存) >= 8:
                _机器人消息统计缓存.pop(next(iter(_机器人消息统计缓存)))
            _机器人消息统计缓存[键] = (time.monotonic() + 有效秒数, copy.deepcopy(结果))
            return 结果
        任务 = asyncio.create_task(读取(), name="机器人卡片消息统计")
        _机器人消息统计任务[键] = 任务
        def 清理(完成: asyncio.Task[Any]) -> None:
            if _机器人消息统计任务.get(键) is 完成:
                _机器人消息统计任务.pop(键, None)
        任务.add_done_callback(清理)
    return copy.deepcopy(await asyncio.shield(任务))


async def 获取机器人资料列表(*, 仅缓存: bool = False) -> list[dict[str, str]]:
    """合并已配置和已加载机器人；首屏或停用项只读取该 AppID 的公开缓存。"""
    配置映射 = _QQ官方配置映射()
    平台映射: dict[str, Any] = {}
    for 平台 in _读取平台实例列表(当前插件上下文):
        if _是QQ官方平台(平台):
            appid = _已加载机器人认证AppID(平台)
            if appid:
                平台映射.setdefault(appid, 平台)
    appids = list(dict.fromkeys((*配置映射, *平台映射)))

    async def 读取一项(appid: str) -> dict[str, str]:
        配置 = 配置映射.get(appid) or {}
        平台 = 平台映射.get(appid)
        停用 = bool(配置) and not 配置["enable"]
        结果 = {
            "appid": appid, "platform_id": str(配置.get("platform_id") or ""),
            "id": "", "username": "QQ官方机器人", "avatar": "",
            "status": "disabled" if 停用 else "stopped", "profile_status": "unavailable",
        }
        try:
            if 平台 is not None and not 结果["platform_id"]:
                try:
                    结果["platform_id"] = str(_读取字段(平台.meta(), "id") or "").strip()
                except Exception:
                    pass
            结果["username"] = 结果["platform_id"] or 结果["username"]
            if 平台 is not None and not 停用:
                状态 = _QQ官方平台状态(平台)
                结果["status"] = 状态 if 状态 in {"pending", "running", "error", "stopped"} else "unknown"
            if 平台 is not None and not 停用 and not 仅缓存:
                资料 = await _读取机器人公开资料(平台, appid)
                资料状态 = "ok" if 资料 else "unavailable"
            else:
                缓存 = 机器人资料缓存.get(appid)
                资料 = dict(缓存[1]) if isinstance(缓存, tuple) and len(缓存) > 1 and isinstance(缓存[1], dict) and 缓存[1].get("appid") == appid else {}
                资料状态 = "cached" if 资料 else "unavailable"
            结果.update({
                "id": str(资料.get("id") or ""),
                "username": str(资料.get("username") or 结果["username"]),
                "avatar": str(资料.get("avatar") or ""),
                "profile_status": 资料状态,
            })
        except Exception as 异常:
            logger.debug("QQ官方机器人资料枚举失败：错误类型=%s", type(异常).__name__)
        return 结果

    return list(await asyncio.gather(*(读取一项(appid) for appid in appids)))


def 获取本地最近消息ID(会话标识: str, 类型: str = "group", appid: str = "") -> str:
    """从进程内消息缓存找最近一条收到的消息 ID 作为被动发送 msg_id 兜底。"""
    try:
        会话 = _读取作用域会话缓存(会话标识, 类型, appid)
        消息列表 = 会话.get("messages") or []
        for 记录 in reversed(消息列表):
            if bool(记录.get("is_self")):
                continue
            消息ID = str(记录.get("message_id") or "").strip()
            if 消息ID:
                return 消息ID
    except Exception:
        pass
    return ""


def 获取本地最近消息时效(会话标识: str, 类型: str = "group", appid: str = "") -> float:
    """返回最近一条收到的消息的时间戳（秒），无消息时返回 0。"""
    try:
        会话 = _读取作用域会话缓存(会话标识, 类型, appid)
        消息列表 = 会话.get("messages") or []
        for 记录 in reversed(消息列表):
            if bool(记录.get("is_self")):
                continue
            消息ID = str(记录.get("message_id") or "").strip()
            if 消息ID:
                return int(_转数字时间戳(记录.get("timestamp")) or 0)
    except Exception:
        pass
    return 0


# ---------------------------------------------------------------------------
# 群信息与备注
# ---------------------------------------------------------------------------

def _读取会话元数据项(表: dict[str, Any], 会话标识: str, 类型: str, appid: str) -> Any:
    键 = _会话作用域键(会话标识, 类型, appid)
    if 键 in 表:
        return 表[键]
    if 会话标识 in 表 and _旧会话元数据可复用(会话标识, 类型, appid):
        return 表[会话标识]
    return None


def 获取群备注(会话标识: str, appid: str = "") -> str:
    数据 = _读取元数据快照()
    项 = _读取会话元数据项(数据.get("remarks") or {}, 会话标识, "group", appid) or {}
    return str(项.get("remark") or "")


def 获取群QQ号(会话标识: str, appid: str = "") -> str:
    数据 = _读取元数据快照()
    项 = _读取会话元数据项(数据.get("remarks") or {}, 会话标识, "group", appid) or {}
    return str(项.get("group_qq") or "")


def 保存群备注(会话标识: str, 备注: str = "", 群QQ: str = "", appid: str = "") -> bool:
    会话标识, appid = str(会话标识 or "").strip(), str(appid or "").strip()
    if not 会话标识:
        return False
    键 = _会话作用域键(会话标识, "group", appid)
    with _元数据写入锁:
        数据 = copy.deepcopy(_读取本地缓存文件(强制刷新=True))
        备注表 = 数据.setdefault("remarks", {})
        现有 = dict(_读取会话元数据项(备注表, 会话标识, "group", appid) or {})
        if 备注:
            现有["remark"] = 备注
        else:
            现有.pop("remark", None)
        if 群QQ:
            现有["group_qq"] = 群QQ
        elif 群QQ == "":
            现有.pop("group_qq", None)
        备注表[键] = 现有
        if _旧会话元数据可复用(会话标识, "group", appid):
            备注表.pop(会话标识, None)
        return _持久化元数据字段("remarks", 备注表, 数据)


def 删除群备注(会话标识: str, appid: str = "") -> bool:
    """删除某个会话的全部备注与群号信息。"""
    with _元数据写入锁:
        数据 = copy.deepcopy(_读取本地缓存文件(强制刷新=True))
        备注表 = 数据.get("remarks") or {}
        键 = _会话作用域键(会话标识, "group", appid)
        有变更 = 键 in 备注表
        备注表.pop(键, None)
        if _旧会话元数据可复用(会话标识, "group", appid):
            有变更 = 有变更 or 会话标识 in 备注表
            备注表.pop(会话标识, None)
        if 有变更:
            return _持久化元数据字段("remarks", 备注表, 数据)
        return True


def 设置会话置顶(会话标识: str, 置顶: bool, 类型: str = "group", appid: str = "") -> bool:
    会话标识 = str(会话标识 or "").strip()
    if not 会话标识:
        return False
    键 = _会话作用域键(会话标识, 类型, appid)
    with _元数据写入锁:
        数据 = copy.deepcopy(_读取本地缓存文件(强制刷新=True))
        置顶列表 = [str(项) for 项 in (数据.get("pinned") or []) if str(项 or "").strip()]
        if 置顶 and 键 not in 置顶列表:
            置顶列表.insert(0, 键)
        elif not 置顶:
            置顶列表 = [项 for 项 in 置顶列表 if 项 != 键 and not (项 == 会话标识 and _旧会话元数据可复用(会话标识, 类型, appid))]
        return _持久化元数据字段("pinned", 置顶列表, 数据)


_本地缓存内存: dict[str, Any] | None = globals().get("_本地缓存内存")
_本地缓存时间: float = float(globals().get("_本地缓存时间", 0.0))


def _读取本地缓存文件(强制刷新: bool = False) -> dict[str, Any]:
    """需要编辑元数据的调用方始终取得独立副本。"""
    return copy.deepcopy(_读取元数据快照(强制刷新))


def _读取元数据快照(强制刷新: bool = False) -> dict[str, Any]:
    """只读快照。写入方在锁内整体替换字典，列表和历史只读取相应字段。"""
    global _本地缓存内存, _本地缓存时间
    with _元数据写入锁:
        now = time.time()
        if not 强制刷新 and _本地缓存内存 is not None and now - _本地缓存时间 < 5.0:
            return _本地缓存内存
        try:
            if _消息存储 is not None:
                元数据 = _消息存储.读取全部元数据()
                # 空元数据也是有效结果，必须更新时间戳，否则每次会话
                # 显示名计算都会重新建立数据库连接。
                _本地缓存内存 = copy.deepcopy(元数据 or {})
                _本地缓存时间 = time.time()
                return _本地缓存内存
        except Exception as exc:
            logger.debug("消息记录 MySQL 元数据读取失败：错误类型=%s", type(exc).__name__)
            # 失败结果短暂缓存，避免同一请求内的会话循环触发 N+1 重试。
            if _本地缓存内存 is None:
                _本地缓存内存 = {}
            _本地缓存时间 = time.time()
        return _本地缓存内存 or {}


def _持久化元数据字段(字段名: str, 值: Any, 当前数据: dict[str, Any] | None = None) -> bool:
    """只提交一个元数据字段，避免置顶、备注和昵称并发操作互相覆盖。"""
    global _本地缓存内存, _本地缓存时间
    if _消息存储 is None:
        数据 = copy.deepcopy(当前数据 or _本地缓存内存 or {})
        数据[字段名] = copy.deepcopy(值)
        _本地缓存内存 = 数据
        _本地缓存时间 = time.time()
        return False
    try:
        if not _消息存储.写入元数据(字段名, 值):
            return False
    except Exception as 存储异常:
        logger.debug("消息记录元数据入库失败：字段=%s，错误类型=%s", 字段名, type(存储异常).__name__)
        return False
    数据 = copy.deepcopy(当前数据 or _本地缓存内存 or {})
    数据[字段名] = copy.deepcopy(值)
    _本地缓存内存 = 数据
    _本地缓存时间 = time.time()
    return True


def 标记群信息待刷新(会话标识: str, appid: str = "") -> None:
    会话标识 = str(会话标识 or "").strip()
    if 会话标识:
        appid = _获取群信息appid(会话标识, appid, 允许实例补全=False)
        if 群会话允许查询资料(会话标识, appid) and 群资料通道可用(appid):
            群信息待刷新.add((appid, 会话标识))


def 群会话允许查询资料(会话标识: str, appid: str = "") -> bool:
    """删除会话的管理动作与 QQ 是否在群分开，且不借用其他机器人的身份。"""
    会话标识, appid = str(会话标识 or "").strip(), str(appid or "").strip()
    return bool(会话标识 and appid) and (appid, 会话标识) not in _已删除群会话


def _停止已删除群会话查询(会话标识: str, appid: str) -> None:
    会话标识, appid = str(会话标识 or "").strip(), str(appid or "").strip()
    if not 会话标识 or not appid:
        return
    _已删除群会话.add((appid, 会话标识))
    群信息待刷新.discard((appid, 会话标识))
    缓存键 = _群作用域缓存键(会话标识, appid)
    群信息查询代次[缓存键] = 群信息查询代次.get(缓存键, 0) + 1
    群机器人状态代次[缓存键] = 群机器人状态代次.get(缓存键, 0) + 1
    失效群禁言状态(会话标识, appid)


def _恢复新活动群会话查询(会话标识: str, appid: str) -> None:
    """只由真实新消息或明确加群事件恢复；不清除聊天记录的清理边界。"""
    _已删除群会话.discard((str(appid or "").strip(), str(会话标识 or "").strip()))


def _群作用域缓存键(会话标识: str, appid: str) -> str:
    编码 = json.encoder.encode_basestring_ascii
    return f'[{编码(str(appid or "").strip())},{编码(str(会话标识 or "").strip())}]'


_群管理员权限项 = ("remove_member", "recall_others_message", "at_all_members")
_群接收范围 = ("all", "only_mention", "mention_and_context")
_群变更时间字段 = ("verified", "member_role", "allow_proactive_msg", "recv_msg_setting", *_群管理员权限项)
_群变更待复核: set[tuple[str, int]] = globals().get("_群变更待复核", set())


def _群资料标识(值: Any) -> str:
    return 值 if isinstance(值, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", 值) else ""


def _规范群管理员权限(列表: Any, 开关: str = "group_authorized") -> list[dict[str, Any]]:
    """只用官方三项真实布尔值，缺项和相互矛盾的重复项均保持未知。"""
    权限: dict[str, bool | None] = {}
    if isinstance(列表, list):
        for 项 in 列表:
            if not isinstance(项, dict) or 项.get("permission") not in _群管理员权限项:
                continue
            名称, 值 = 项["permission"], 项.get(开关)
            if type(值) is bool:
                权限[名称] = 值 if 权限.get(名称, 值) is 值 else None
    return [{"permission": 名称, "group_authorized": 权限[名称]}
            for 名称 in _群管理员权限项 if 权限.get(名称) is not None]


def _群机器人展示字段(状态: dict[str, Any]) -> dict[str, Any]:
    角色 = 状态.get("member_role") or ""
    return {
        "bot_role": 角色,
        "bot_is_admin": 状态.get("status") == "active" and 角色 in ("owner", "admin"),
        "admin_permissions": _规范群管理员权限(状态.get("admin_permissions")),
        "allow_proactive_msg": 状态.get("allow_proactive_msg") if 状态.get("status") == "active" else None,
        "recv_msg_setting": (状态.get("recv_msg_setting") or "") if 状态.get("status") == "active" else "",
        "owner_openid": 状态.get("owner_openid") or "",
        "owner_union_openid": 状态.get("owner_union_openid") or "",
        **({"group_avatar": 状态["group_avatar"]} if 状态.get("group_avatar") else {}),
    }


def _规范群成员状态信息(信息: dict[str, Any]) -> dict[str, Any]:
    信息 = dict(信息)
    if "membership_status" not in 信息:
        return 信息
    状态 = _解析群机器人状态值({
        **信息,
        "status": 信息.get("membership_status"),
        "checked_at": 信息.get("membership_checked_at") or 0,
        "source": 信息.get("membership_source"),
        "dismiss": 信息.get("membership_dismiss"),
        "revision": 信息.get("membership_revision"),
    })
    信息.update({
        "membership_status": 状态["status"], "membership_source": 状态["source"],
        "membership_revision": 状态["revision"], "membership_checked_at": 状态["checked_at"],
        "membership_dismiss": 状态["dismiss"],
        **_群机器人展示字段(状态),
    })
    if 状态["member_role"] or 状态["status"] == "removed":
        信息["is_admin"] = 信息["bot_is_admin"]
    if 状态["source"] == "legacy_unverified":
        信息.update({"member_role": "", "is_admin": False, "allow_proactive_msg": None,
                     "recv_msg_setting": "", "next_refresh_at": 0})
    return 信息


def _读取群作用域信息(会话标识: str, appid: str = "") -> dict[str, Any]:
    """仅复用当前机器人明确归属的资料，旧群号缓存不跨 AppID 借用。"""
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip() or _获取群信息appid(会话标识)
    if not appid:
        return {}
    for 信息 in (
        群信息作用域缓存.get(_群作用域缓存键(会话标识, appid)),
        群信息缓存.get(会话标识),
    ):
        if isinstance(信息, dict) and str(信息.get("appid") or "").strip() == appid:
            return _规范群成员状态信息(信息)
    return {}


def _写入群作用域信息(会话标识: str, 信息: dict[str, Any], appid: str = "") -> None:
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or 信息.get("appid") or "").strip()
    if not 会话标识 or not appid:
        return
    信息 = _规范群成员状态信息({**信息, "group_openid": 会话标识, "appid": appid})
    群信息作用域缓存[_群作用域缓存键(会话标识, appid)] = 信息
    旧信息 = 群信息缓存.get(会话标识)
    if not isinstance(旧信息, dict) or str(旧信息.get("appid") or "").strip() == appid:
        群信息缓存[会话标识] = dict(信息)


def _遍历群作用域信息() -> list[tuple[str, dict[str, Any]]]:
    已有: dict[tuple[str, str], dict[str, Any]] = {}
    for 信息 in (*群信息缓存.values(), *群信息作用域缓存.values()):
        if not isinstance(信息, dict):
            continue
        群号 = str(信息.get("group_openid") or "").strip()
        appid = str(信息.get("appid") or "").strip()
        if 群号 and appid:
            已有[(appid, 群号)] = _规范群成员状态信息(信息)
    return [(群号, dict(信息)) for (_, 群号), 信息 in 已有.items()]


def _解析群机器人状态值(值: Any) -> dict[str, Any]:
    if isinstance(值, dict):
        原始 = 值
    else:
        文本 = str(值 or "").strip()
        try:
            原始 = json.loads(文本) if 文本.startswith("{") else {"status": 文本}
        except (TypeError, ValueError, json.JSONDecodeError):
            原始 = {"status": 文本}
    状态 = str(原始.get("status") or "unknown").strip().lower()
    if 状态 not in {"active", "removed", "unknown"}:
        状态 = "unknown"
    try:
        检查时间 = int(原始.get("checked_at") or 0)
    except (TypeError, ValueError):
        检查时间 = 0
    来源 = str(原始.get("source") or "").strip()
    try:
        修订 = max(0, int(原始.get("revision") or 检查时间 * 1000))
    except (TypeError, ValueError, OverflowError):
        修订 = max(0, 检查时间 * 1000)
    旧误判 = 状态 == "removed" and 来源 not in {"GROUP_DEL_ROBOT", 群资源失效移除来源, 群非成员移除来源}
    if 旧误判:
        # 旧版曾将404、NotFound及任意正文中的“不存在”持久化为退群。
        # 未命中明确退群事件或指定资源错误来源时只回到待确认，不删历史资料。
        状态, 来源, 修订 = "unknown", "legacy_unverified", 修订 + 1
    允许主动消息 = None if 旧误判 else 原始.get("allow_proactive_msg")
    if isinstance(允许主动消息, str):
        文本 = 允许主动消息.strip().lower()
        if 文本 in {"true", "1", "yes", "on", "开启"}:
            允许主动消息 = True
        elif 文本 in {"false", "0", "no", "off", "关闭"}:
            允许主动消息 = False
        else:
            允许主动消息 = None
    elif not isinstance(允许主动消息, bool):
        允许主动消息 = None
    角色 = _规范QQ群成员角色(原始.get("member_role")) if 状态 == "active" else ""
    接收范围 = 原始.get("recv_msg_setting")
    事件时间 = 原始.get("change_timestamps")
    return {
        "group_openid": str(原始.get("group_openid") or "").strip(),
        "status": 状态,
        "checked_at": max(0, 检查时间),
        "appid": str(原始.get("appid") or "").strip(),
        "member_role": 角色,
        "member_openid": _群资料标识(原始.get("member_openid")) if 状态 == "active" else "",
        "owner_openid": _群资料标识(原始.get("owner_openid")),
        "owner_union_openid": _群资料标识(原始.get("owner_union_openid")),
        "group_avatar": _规范QQ群作者头像(原始["group_avatar"]) if isinstance(原始.get("group_avatar"), str) else "",
        "admin_permissions": _规范群管理员权限(原始.get("admin_permissions")) if 角色 in ("admin", "owner") else [],
        "change_timestamps": {键: 事件时间[键] for 键 in _群变更时间字段
                              if type(事件时间.get(键)) is int and 事件时间[键] > 0}
                             if isinstance(事件时间, dict) and 状态 == "active" else {},
        "allow_proactive_msg": 允许主动消息,
        "recv_msg_setting": 接收范围 if not 旧误判 and 接收范围 in _群接收范围 else "",
        "source": 来源,
        "dismiss": 原始.get("dismiss") if 状态 == "removed" and 来源 == "GROUP_DEL_ROBOT" and type(原始.get("dismiss")) is bool else None,
        "revision": 修订,
    }


def _读取群机器人状态(会话标识: str, appid: str = "") -> dict[str, Any]:
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip() or _获取群信息appid(会话标识)
    if not 会话标识 or not appid:
        return _解析群机器人状态值({})
    for 状态 in (群机器人状态缓存.get(_群作用域缓存键(会话标识, appid)), 群机器人状态缓存.get(会话标识)):
        if isinstance(状态, dict) and str(状态.get("appid") or "").strip() == appid:
            return _解析群机器人状态值(状态)
    信息 = _读取群作用域信息(会话标识, appid)
    if 信息.get("membership_status"):
        return _解析群机器人状态值(
            {
                **信息,
                "status": 信息.get("membership_status"),
                "source": 信息.get("membership_source"),
                "dismiss": 信息.get("membership_dismiss"),
                "revision": 信息.get("membership_revision"),
                "checked_at": 信息.get("membership_checked_at") or 信息.get("updated_at") or 0,
            }
        )
    return _解析群机器人状态值({"appid": appid, "group_openid": 会话标识})


def 获取群机器人状态(会话标识: str, appid: str = "") -> str:
    return str(_读取群机器人状态(会话标识, appid).get("status") or "unknown")


def 群机器人是否在群(会话标识: str, appid: str = "") -> bool:
    return 获取群机器人状态(会话标识, appid) != "removed"


def _设置群机器人状态(
    会话标识: str,
    状态: str,
    appid: str = "",
    成员角色: str = "",
    允许主动消息: bool | None = None,
    接收消息设置: str = "",
    *,
    持久化: bool = True,
    来源: str = "",
    解散: bool | None = None,
    机器人标识: str = "",
    管理员权限: list[dict[str, Any]] | None = None,
    变更时间: dict[str, int] | None = None,
    复核时间: int = 0,
) -> dict[str, Any]:
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip() or _获取群信息appid(会话标识)
    if not 会话标识 or not appid:
        return _解析群机器人状态值({})
    状态 = str(状态 or "unknown").strip().lower()
    if 状态 not in {"active", "removed", "unknown"}:
        状态 = "unknown"
    缓存键 = _群作用域缓存键(会话标识, appid)
    原记录 = _读取群机器人状态(会话标识, appid)
    旧状态 = str(原记录.get("status") or "unknown")
    # 明确退群事件的原因不能被后续接口错误或旧包装缺字段降级。
    if 状态 == 旧状态 == "removed" and 原记录.get("source") == "GROUP_DEL_ROBOT":
        if 来源 != "GROUP_DEL_ROBOT":
            来源, 解散 = "GROUP_DEL_ROBOT", 原记录.get("dismiss")
        elif type(解散) is not bool and type(原记录.get("dismiss")) is bool:
            解散 = 原记录["dismiss"]
    记录 = _解析群机器人状态值({
        "source": 来源,
        "dismiss": 解散,
        "revision": max(time.time_ns() // 1_000_000, int(原记录.get("revision") or 0) + 1),
        "group_openid": 会话标识,
        "status": 状态,
        # 增量事件不能为整份角色快照续期。
        "checked_at": 原记录["checked_at"] if 变更时间 is not None else int(time.time()),
        "appid": appid,
        "member_role": str(成员角色 or "").strip().lower(),
        "member_openid": 机器人标识,
        "owner_openid": 原记录["owner_openid"],
        "owner_union_openid": 原记录["owner_union_openid"],
        "group_avatar": 原记录.get("group_avatar", ""),
        "admin_permissions": 管理员权限,
        "change_timestamps": {"verified": 复核时间} if 复核时间 else 变更时间,
        "allow_proactive_msg": (
            允许主动消息
            if isinstance(允许主动消息, bool)
            else 原记录.get("allow_proactive_msg")
        ),
        "recv_msg_setting": str(
            接收消息设置
            or 原记录.get("recv_msg_setting")
            or ""
        ).strip().lower(),
    })
    状态 = 记录["status"]
    群机器人状态缓存[缓存键] = 记录
    群机器人状态代次[缓存键] = 群机器人状态代次.get(缓存键, 0) + 1
    信息 = _读取群作用域信息(会话标识, appid) or {"group_openid": 会话标识, "appid": appid}
    信息["membership_status"] = 状态
    信息["membership_checked_at"] = 记录["checked_at"]
    信息["membership_source"] = 记录["source"]
    信息["membership_revision"] = 记录["revision"]
    信息["membership_dismiss"] = 记录["dismiss"]
    信息["member_role"] = 记录["member_role"]
    信息.update(_群机器人展示字段(记录))
    信息["is_admin"] = 信息["bot_is_admin"]
    _写入群作用域信息(会话标识, 信息, appid)
    if any(记录[键] != 原记录[键] for 键 in ("status", "source", "dismiss", "member_role",
                                          "allow_proactive_msg", "recv_msg_setting", "admin_permissions")):
        _推送群状态事件(会话标识, 状态, appid)
    if 持久化:
        _持久化群机器人状态(缓存键, 记录)
    return 记录


def _持久化群机器人状态(缓存键: str, 记录: dict[str, Any]) -> None:
    if _消息数据库已配置():
        try:
            from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

            # 带查询参数的临时图片只在本进程展示，不把签名写入群状态。
            头像 = 记录.get("group_avatar") or ""
            if "?" in 头像 or "#" in 头像:
                记录 = {键: 值 for 键, 值 in 记录.items() if 键 != "group_avatar"}
            值 = json.dumps(记录, ensure_ascii=False, separators=(",", ":"))
            _后台执行同步(运行状态数据库.写入运行状态值, 当前插件配置, 群机器人状态命名空间, 缓存键, 值)
        except Exception as 异常:
            logger.debug("消息记录群成员状态持久化排队失败：错误类型=%s", type(异常).__name__)


async def 处理群机器人变更事件(客户端: Any, 事件名: str, 数据: dict[str, Any]) -> bool:
    """只更新同一认证实例、同群、同一机器人的快照，实际群管操作仍单独鉴权。"""
    if not isinstance(数据, dict) or 事件名 not in (
        "group_member_role_change", "group_bot_permission_change",
        "group_bot_proactive_msg_change", "group_bot_recv_scope_change",
    ):
        return False
    http = 获取QQ认证通道(客户端)
    appid = _通道认证AppID(http)
    群号 = _群资料标识(数据.get("group_openid"))
    目标 = _群资料标识(数据.get("member_openid" if 事件名 == "group_member_role_change" else "bot_openid"))
    时间 = 数据.get("timestamp")
    if (not re.fullmatch(r"[0-9]{4,32}", appid) or not 群会话允许查询资料(群号, appid)
            or not 目标 or not _群资料标识(数据.get("op_member_openid"))
            or type(时间) is not int or not 0 < 时间 <= time.time() + 60):
        return False
    if 事件名 == "group_bot_recv_scope_change" and 数据.get("recv_msg_setting") not in _群接收范围:
        return False
    if _消息数据库已配置() and not await 等待消息记录恢复():
        return False
    if not 群资料通道可用(appid, http) or not 群会话允许查询资料(群号, appid):
        return False
    记录 = _读取群机器人状态(群号, appid)
    变更时间 = dict(记录["change_timestamps"])
    缓存键 = _群作用域缓存键(群号, appid)
    复核键 = (缓存键, 时间)
    if (记录["status"] == "removed" or 时间 < 记录["checked_at"]
            or 时间 <= 变更时间.get("verified", 0) or 复核键 in _群变更待复核):
        return False
    if 记录["member_openid"] and 记录["member_openid"] != 目标:
        return False

    def 失效群管权限() -> None:
        if 事件名 in ("group_member_role_change", "group_bot_permission_change"):
            from 功能文件.管理功能.群聊功能 import 群管功能

            群管功能.QQ官方机器人权限缓存.pop((id(客户端), 群号), None)

    async def 复核() -> bool:
        # 同秒冲突无法按到达次序裁决，作废事件前的在途查询，合并为一次完整快照。
        失效群管权限()
        _群变更待复核.add(复核键)
        群机器人状态代次[缓存键] = 群机器人状态代次.get(缓存键, 0) + 1
        try:
            # 官方时间只有秒精度，本秒内重复切换时等这一秒结束后再读最终值。
            剩余 = 时间 + 1 - time.time()
            if 0 < 剩余 <= 1:
                await asyncio.sleep(剩余)
            # 普通群消息只推进请求代次，不应打断尚未发出的复核。
            if (群会话允许查询资料(群号, appid) and _读取群机器人状态(群号, appid)["revision"] == 记录["revision"]):
                if not 群资料通道可用(appid, http):
                    return False
                await _查询群机器人状态(群号, appid, 强制=True, 复核时间=时间)
        finally:
            _群变更待复核.discard(复核键)
        return False

    角色, 主动, 范围 = 记录["member_role"], 记录["allow_proactive_msg"], 记录["recv_msg_setting"]
    原权限 = {项["permission"]: 项["group_authorized"] for 项 in 记录["admin_permissions"]}
    权限 = dict(原权限)
    if 事件名 in ("group_bot_proactive_msg_change", "group_bot_recv_scope_change"):
        字段 = "allow_proactive_msg" if 事件名 == "group_bot_proactive_msg_change" else "recv_msg_setting"
        值 = 数据.get(字段)
        if 字段 == "allow_proactive_msg" and type(值) is not bool:
            return False
        if 时间 <= 变更时间.get(字段, 0):
            if 时间 == 变更时间[字段] and 值 != 记录[字段]:
                return await 复核()
            return False
        变更时间[字段] = 时间
        if 字段 == "allow_proactive_msg":
            主动 = 值
        else:
            范围 = 值
    elif 事件名 == "group_member_role_change":
        角色 = 数据.get("member_role")
        if 角色 not in ("member", "admin", "owner") or 时间 < 变更时间.get("member_role", 0):
            return False
        快照 = {项["permission"]: 项["group_authorized"] for 项 in _规范群管理员权限(数据.get("admin_permissions"))}
        if 角色 == "member":
            快照 = {}
        if any(变更时间.get(键) == 时间 and 快照.get(键) != 权限.get(键) for 键 in _群管理员权限项):
            return await 复核()
        权限 = {**快照, **{键: 值 for 键, 值 in 权限.items() if 变更时间.get(键, 0) > 时间}}
        if 时间 == 变更时间.get("member_role"):
            if 角色 != 记录["member_role"] or 权限 != 原权限:
                return await 复核()
            return False
        变更时间["member_role"] = 时间
    else:
        增量 = _规范群管理员权限(数据.get("changes"), "enabled")
        if not 增量 or 时间 < 变更时间.get("member_role", 0):
            return False
        if 角色 not in ("admin", "owner"):
            return await 复核()
        for 项 in 增量:
            键 = 项["permission"]
            上次 = max(变更时间.get(键, 0), 变更时间.get("member_role", 0))
            if 时间 == 上次 and 项["group_authorized"] != 权限.get(键):
                return await 复核()
            if 时间 > 上次:
                权限[键] = 项["group_authorized"]
                变更时间[键] = 时间
        if 变更时间 == 记录["change_timestamps"]:
            return False
    if not 记录["member_openid"]:
        # 旧版快照缺少目标身份，只接纳事件之后的权威查询结果。
        return await 复核()
    _设置群机器人状态(群号, "active", appid, 角色, 主动, 范围, 来源=事件名.upper(),
                  机器人标识=目标, 变更时间=变更时间,
                  管理员权限=[{"permission": 键, "group_authorized": 值} for 键, 值 in 权限.items()])
    失效群管权限()
    return True


def _提取群移除解散标记(事件: Any) -> bool | None:
    """只读取退群事件白名单包装中的真实布尔值，不把缺失或字符串当作 false。"""
    目标群 = _提取群机器人退出群号(事件)
    待查 = [(事件, 0)]
    已查: set[int] = set()
    while 待查 and len(已查) < 24:
        当前, 深度 = 待查.pop(0)
        if 当前 is None or id(当前) in 已查:
            continue
        已查.add(id(当前))
        当前群 = _读取字段(当前, "group_openid") or _读取字段(当前, "group_id")
        if 当前群 and str(当前群).strip() != 目标群:
            continue
        值 = _读取字段(当前, "dismiss")
        if type(值) is bool:
            return 值
        if 深度 < 4:
            for 字段 in ("raw_data", "d", "data", "payload", "event"):
                子项 = _读取字段(当前, 字段)
                if 子项 is not None:
                    待查.append((子项, 深度 + 1))
    return None


def 标记群机器人已移除(
    会话标识: str, appid: str = "", *, 原始事件: Any = None,
) -> dict[str, Any]:
    """保存可信 GROUP_DEL_ROBOT 的三态解散原因，不推测缺失的群或机器人身份。"""
    会话标识, appid = str(会话标识 or "").strip(), str(appid or "").strip()
    解散 = _提取群移除解散标记(原始事件)
    if not 会话标识:
        logger.warning("QQ官方群移除事件无法定位：stage=group_removed, reason=missing_group_openid, dismiss=%s",
                       "true" if 解散 is True else "false" if 解散 is False else "unknown")
        return _解析群机器人状态值({})
    if not re.fullmatch(r"[0-9]{4,32}", appid):
        logger.warning("QQ官方群移除事件无法定位：stage=group_removed, reason=missing_appid")
        return _解析群机器人状态值({})
    原始群 = _提取群机器人退出群号(原始事件)
    if 原始群 and 原始群 != 会话标识:
        logger.warning("QQ官方群移除事件无法定位：stage=group_removed, reason=group_mismatch")
        return _读取群机器人状态(会话标识, appid)
    return _设置群机器人状态(会话标识, "removed", appid, 持久化=True,
                         来源="GROUP_DEL_ROBOT", 解散=解散)


def 标记群机器人已加入(会话标识: str, appid: str = "") -> dict[str, Any]:
    """处理官方 GROUP_ADD_ROBOT 事件，恢复群的可用状态并持久化。"""
    appid = _获取群信息appid(会话标识, appid)
    _恢复新活动群会话查询(会话标识, appid)
    return _设置群机器人状态(会话标识, "active", appid, 持久化=True, 来源="GROUP_ADD_ROBOT")


def _群机器人状态需检查(会话标识: str, 强制: bool = False, appid: str = "") -> bool:
    if 强制:
        return True
    记录 = _读取群机器人状态(会话标识, appid)
    if 记录["status"] == "unknown":
        return True
    if 记录["status"] == "active" and not 记录.get("member_role"):
        return True
    return int(time.time()) - int(记录.get("checked_at") or 0) >= 群机器人状态缓存有效期秒


def _提取群资料错误字段(异常: Exception) -> dict[str, str]:
    """只读取明确数字字段，兼容 botpy 的 RuntimeError(str(data))。"""
    字段映射 = {
        "http_status": ("status", "status_code", "http_status"),
        "code": ("code", "ret_code", "error_code"),
        "err_code": ("err_code", "errno", "business_code"),
    }
    结果 = {键: "" for 键 in 字段映射}

    def _数字(值: Any) -> str:
        if isinstance(值, bool) or not isinstance(值, (int, str)):
            return ""
        文本 = str(值).strip()
        return str(int(文本)) if re.fullmatch(r"-?[0-9]{1,10}", 文本) else ""

    for 目标, 名称表 in 字段映射.items():
        for 名称 in 名称表:
            # 网络异常的 errno 是操作系统错误号，不属于 QQ 返回的 err_code。
            if 名称 == "errno" and isinstance(异常, OSError):
                continue
            try:
                值 = _数字(getattr(异常, 名称, None))
            except Exception:
                值 = ""
            if 值:
                结果[目标] = 值
                break
    for 原始 in (*异常.args, getattr(异常, "msgs", None)):
        if isinstance(原始, str):
            if len(原始) > 16 * 1024:
                continue
            原始 = 原始.strip()
            if not (原始.startswith("{") and 原始.endswith("}")):
                continue
            try:
                原始 = json.loads(原始)
            except (ValueError, RecursionError):
                try:
                    原始 = ast.literal_eval(原始)
                except (ValueError, SyntaxError, MemoryError, RecursionError):
                    continue
        if not isinstance(原始, dict):
            continue
        for 目标, 名称表 in 字段映射.items():
            if 结果[目标]:
                continue
            for 名称 in 名称表:
                值 = _数字(原始.get(名称))
                if 值:
                    结果[目标] = 值
                    break
    if 结果["http_status"] and not 100 <= int(结果["http_status"]) <= 599:
        结果["http_status"] = ""
    if not 结果["http_status"] and type(异常).__name__ == "AuthenticationFailedError":
        结果["http_status"] = "401"
    return 结果


def _群信息凭据无效(异常: Exception) -> bool:
    字段 = _提取群资料错误字段(异常)
    return "100016" in (字段["code"], 字段["err_code"])


def _群资料资源不可用(异常: Exception) -> bool:
    """只识别指定的完整数字码对，不扫描响应文字或 OpenID。"""
    字段 = _提取群资料错误字段(异常)
    return 字段["code"] == "11255" and 字段["err_code"] == "40011028"


def _群资料机器人非成员(异常: Exception) -> bool:
    """只识别已核对的完整非成员数字码对；不读取错误文字。"""
    字段 = _提取群资料错误字段(异常)
    return (字段["code"] == "11293" and 字段["err_code"] == "40011026"
            and 字段["http_status"] in {"", "400"})


def _处理群失效成员状态(
    会话标识: str, appid: str, 异常: Exception, 请求代次: int,
) -> dict[str, Any] | None:
    """按指定资源错误将本群置为已移除，迟到响应不得覆盖新活动。"""
    if (not 会话标识 or not re.fullmatch(r"[0-9]{4,32}", appid)
        or not (_群资料资源不可用(异常) or _群资料机器人非成员(异常))
        or _提取群资料错误字段(异常)["http_status"] not in {"", "400"}):
        return None
    缓存键 = _群作用域缓存键(会话标识, appid)
    if 群机器人状态代次.get(缓存键, 0) != 请求代次:
        return _读取群机器人状态(会话标识, appid)
    return _设置群机器人状态(
        会话标识, "removed", appid, 持久化=True,
        来源=群非成员移除来源 if _群资料机器人非成员(异常) else 群资源失效移除来源,
    )


def _群资料临时故障(异常: Exception) -> str:
    """只按类型和数字状态判断。无文字的 TimeoutError 也不能落入一小时默认冷却。"""
    字段 = _提取群资料错误字段(异常)
    if any(字段[名] not in ("", "0") for 名 in ("code", "err_code")):
        return ""
    if 字段["http_status"]:
        return "upstream" if 字段["http_status"] in {"408", "500", "502", "503", "504"} else ""
    if isinstance(异常, (TimeoutError, asyncio.TimeoutError)):
        return "timeout"
    if isinstance(异常, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
        return "network"
    if aiohttp is not None and isinstance(异常, (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError)):
        if not isinstance(异常, (aiohttp.ClientSSLError, aiohttp.ServerFingerprintMismatch)):
            return "network"
    return ""


def _群身份失败原因(异常: Exception) -> str:
    # 首次查询和冷却期使用相同的受控分类，不保留响应原文或异常对象。
    临时故障 = _群资料临时故障(异常)
    if 临时故障:
        return 临时故障
    原因 = getattr(异常, "reason", None)
    if isinstance(原因, str) and 原因 in {
        "http_error", "business_error", "invalid_json", "invalid_response",
        "response_too_large", "rate_limited",
    }:
        return 原因
    return "unknown"


class _群资料查询冷却中(RuntimeError):
    """共享冷却只保留到期时间、受控分类和数字字段，不保存原始错误。"""

    def __init__(self, message: str, *, 冷却至: float = 0, 上次原因: str = "", 上次字段: dict | None = None):
        super().__init__(message)
        self.冷却至 = 冷却至
        self.上次原因 = 上次原因
        self.上次字段 = 上次字段 or {}


class _群资料认证冷却中(_群资料查询冷却中):
    """同一 SDK Token 已失败；调用方保留缓存，不重复记录逐群告警。"""


class _群资料通道已变更(RuntimeError):
    """等待认证期间停用或替换了实例，丢弃本次刷新，不记录群或认证失败。"""


def _群资料失败需记录(异常: Exception) -> bool:
    """共享请求的等待者只记录一次真实错误，其余调用静默保留缓存。"""
    if isinstance(异常, (_群资料查询冷却中, _群资料通道已变更)) or getattr(异常, "_mantou_group_logged", False):
        return False
    异常._mantou_group_logged = True
    return True


def _群信息异常摘要(异常: Exception, 阶段: str = "") -> dict[str, str]:
    """提取群资料请求的受控诊断字段，避免日志只剩 ServerError。"""
    类型 = type(异常).__name__
    原文 = getattr(异常, "msgs", None) or str(异常)
    文本 = re.sub(r"\s+", " ", str(原文 or "")).strip()
    文本 = re.sub(r"https?://\S+", "<url>", 文本, flags=re.IGNORECASE)[:200]
    小写 = 文本.lower()
    字段 = _提取群资料错误字段(异常)
    if _群信息凭据无效(异常):
        分类 = "credential_invalid"
        文本 = "QQ机器人认证凭据无效，请核对平台AppID与ClientSecret"
    elif _群信息认证失败(异常):
        分类 = "auth_expired"
        文本 = "QQ机器人访问令牌认证失败"
    elif 文本 == "群资料认证 AppID 缺失或不匹配":
        分类 = "app_scope"
    elif 字段["http_status"] == "429":
        分类 = "rate_limit"
        文本 = "群资料请求触发频率限制"
    elif _群资料机器人非成员(异常):
        分类 = "bot_not_member"
        文本 = "QQ明确返回机器人不在该群，按已移出群处理并保留聊天记录"
    elif _群资料资源不可用(异常) and 字段["http_status"] in {"", "400"}:
        分类 = "resource_unavailable"
        文本 = "群资源失效，按已移出群处理并保留聊天记录"
    elif "11253" in (字段["code"], 字段["err_code"]) or 字段["http_status"] == "403":
        分类 = "access_denied"
        文本 = "群资料接口访问权限未通过，保留原成员状态"
    elif isinstance(异常, _群资料请求错误):
        分类 = 异常.reason
        文本 = {
            "http_error": "群资料接口返回非成功HTTP状态",
            "business_error": "群资料接口返回业务错误，保留原成员状态",
            "invalid_json": "群资料响应不是完整有效JSON",
            "invalid_response": "群资料响应缺少必要字段",
            "response_too_large": "群资料响应超过读取上限",
        }[异常.reason]
    elif "鉴权失败" in 文本 or "机器人非群成员" in 文本:
        分类 = "access_denied"
        文本 = "群资料接口访问权限未通过，保留原成员状态"
    elif any(词 in 小写 for 词 in ("rate limit", "rate_limit", "限流", "频率", "限制")):
        分类 = "rate_limit"
        文本 = "群资料请求触发频率限制"
    elif isinstance(异常, (TimeoutError, asyncio.TimeoutError)) or any(词 in 小写 for 词 in ("timeout", "timed out", "超时")):
        分类 = "timeout"
        文本 = "群资料请求超时，保留原成员状态"
    elif _群资料临时故障(异常) == "network" or any(词 in 小写 for 词 in ("connection", "connect", "网络", "socket")):
        分类 = "network"
        文本 = "群资料网络连接失败，保留原成员状态"
    else:
        分类 = "unknown"
        文本 = "群资料请求失败，保留原成员状态"

    if (阶段 and 分类 in {"http_error", "business_error", "access_denied", "unknown"}
            and any(字段[键] not in ("", "0") for 键 in ("err_code", "code"))):
        文本 += "，" + 获取QQ官方异常说明(字段, 阶段)
    return {
        "error_type": 类型,
        "category": 分类,
        **字段,
        "detail": 文本 or "(empty)",
    }


def _处理群资料查询移除(
    会话标识: str, appid: str, 异常: Exception, 请求代次: int, *, 阶段: str,
) -> dict[str, Any] | None:
    """只在查询结果已按现有规则归入已移除时记录状态，发送失败仍单独告警。"""
    已移除 = 获取群机器人状态(会话标识, appid) == "removed"
    状态 = _处理群失效成员状态(会话标识, appid, 异常, 请求代次)
    if 状态 is not None and 状态.get("status") == "removed":
        详情 = _群信息异常摘要(异常)
        记录 = logger.debug if 已移除 else logger.info
        记录(
            "消息记录群会话归入「已移除」，保留聊天记录：stage=%s, group_id=%s, appid=%s, "
            "category=%s, http_status=%s, code=%s, err_code=%s",
            阶段, 会话标识, appid, 详情["category"], 详情["http_status"] or "unknown",
            详情["code"], 详情["err_code"],
        )
    return 状态


def _构造已移除群摘要(
    会话标识: str, 已有: dict[str, Any] | None = None, appid: str = ""
) -> dict[str, Any]:
    """保留原群会话信息，只把机器人成员状态更新为已移除。"""
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip() or _获取群信息appid(会话标识)
    摘要 = dict(已有 or {}) if str((已有 or {}).get("appid") or "").strip() == appid else _读取群作用域信息(会话标识, appid)
    摘要.setdefault("group_openid", 会话标识)
    摘要["membership_status"] = "removed"
    状态 = _读取群机器人状态(会话标识, appid)
    摘要["membership_checked_at"] = 状态["checked_at"]
    摘要["membership_source"] = 状态["source"]
    摘要["membership_revision"] = 状态["revision"]
    摘要["membership_dismiss"] = 状态["dismiss"]
    if str(appid or "").strip():
        摘要.setdefault("appid", str(appid).strip())
    摘要.update(_群机器人展示字段(状态))
    摘要["member_role"] = ""
    摘要["is_admin"] = False
    _写入群作用域信息(会话标识, 摘要, appid)
    return 摘要


def 联动撤回限制(会话标识: str, appid: str) -> str:
    """只采纳同群有效的明确拒绝。资料缺失不代表无权，实际撤回权限由 QQ 校验。"""
    状态 = _读取群机器人状态(会话标识, appid)
    if 状态["appid"] != appid or 状态["group_openid"] != 会话标识:
        return ""
    if 状态["status"] == "removed":
        return "bot_removed"
    if 状态["status"] != "active":
        return ""
    变更 = 状态["change_timestamps"]
    现在 = time.time()

    def 有效(字段: str) -> bool:
        时间 = max(状态["checked_at"], 变更.get(字段, 0))
        return 0 <= 现在 - 时间 < 群机器人状态缓存有效期秒

    if 状态["member_role"] == "member" and 有效("member_role"):
        return "bot_not_admin"
    if 有效("recall_others_message") and any(
        项["permission"] == "recall_others_message" and 项["group_authorized"] is False
        for 项 in 状态["admin_permissions"]
    ):
        return "recall_disabled"
    return ""


async def _查询群机器人状态(
    会话标识: str, appid: str = "", 强制: bool = False, *, 复核时间: int = 0,
) -> dict[str, Any]:
    会话标识 = str(会话标识 or "").strip()
    appid = _获取群信息appid(会话标识, appid)
    现有 = _读取群机器人状态(会话标识, appid)
    缓存键 = _群作用域缓存键(会话标识, appid)
    请求代次 = 群机器人状态代次.get(缓存键, 0)
    if not 群会话允许查询资料(会话标识, appid) or not _群机器人状态需检查(会话标识, 强制, appid):
        return 现有
    _http = _可用群资料通道表().get(appid)
    if _http is None:
        return 现有
    请求时序: dict[str, float] = {}
    try:
        路由 = 群资料路由(会话标识, "bot_state")
        # 同一 GET 可由其他入口先发起，必须检查实际请求创建时的代次。
        # 复核若先等到旧请求，只补一次新查询，仍走同一合并、冷却和限流入口。
        for _ in range(2 if 复核时间 else 1):
            请求时序.clear()
            响应 = await _请求群资料GET(_http, 路由, 请求时序=请求时序, 群资料AppID=appid)
            最新状态 = _读取群机器人状态(会话标识, appid)
            if not 群资料通道可用(appid, _http) or 群机器人状态代次.get(缓存键, 0) != 请求代次:
                return 最新状态
            if 请求时序.get("group_generation", 请求代次) == 请求代次:
                break
        else:
            return 最新状态
        if not isinstance(响应, dict):
            raise RuntimeError("群机器人状态响应无效")
        错误码 = 响应.get("code")
        if 错误码 not in (None, 0, "", "0"):
            return 现有
        成员OpenID = _群资料标识(响应.get("member_openid"))
        if not 成员OpenID or ("group_openid" in 响应 and 响应["group_openid"] != 会话标识):
            raise RuntimeError("群机器人状态缺少成员标识")
        角色 = 响应.get("member_role")
        if 角色 not in {"owner", "admin", "member"}:
            raise RuntimeError("群机器人状态缺少有效成员角色")
        允许主动消息 = 响应.get("allow_proactive_msg")
        if isinstance(允许主动消息, str):
            允许主动消息文本 = 允许主动消息.strip().lower()
            if 允许主动消息文本 in {"true", "1", "yes", "on", "开启"}:
                允许主动消息 = True
            elif 允许主动消息文本 in {"false", "0", "no", "off", "关闭"}:
                允许主动消息 = False
            else:
                允许主动消息 = None
        elif not isinstance(允许主动消息, bool):
            允许主动消息 = None
        记录 = _设置群机器人状态(
            会话标识,
            "active",
            appid,
            角色,
            允许主动消息,
            str(响应.get("recv_msg_setting") or ""),
            持久化=True, 来源="bot_state", 机器人标识=成员OpenID,
            管理员权限=响应.get("admin_permissions"), 复核时间=复核时间,
        )
        请求开始时间 = 请求时序.get("started_at", 0.0)
        if 响应.get("allow_proactive_msg") is True and 请求开始时间 > 0:
            # checked_at 只有秒精度且可能继承旧权限，不能用它覆盖新发送拒绝。
            # 仅发布本次明确允许；GET 在途期间更新的发送结果仍以较新结果为准。
            权限键 = _主动消息权限键(会话标识, "group", appid)
            发送结果 = 主动消息权限缓存.get(权限键)
            if not 发送结果 or float(发送结果[1] or 0) < 请求开始时间:
                记录主动消息权限(会话标识, "group", True, appid)
        return 记录
    except Exception as 异常:
        最新状态 = _读取群机器人状态(会话标识, appid)
        if (not 群资料通道可用(appid, _http)
                or 群机器人状态代次.get(缓存键, 0) != 请求代次
                or 请求时序.get("group_generation", 请求代次) != 请求代次):
            return 最新状态
        if not _群资料失败需记录(异常):
            return 最新状态
        移除状态 = _处理群资料查询移除(会话标识, appid, 异常, 请求代次, 阶段="bot_state")
        if 移除状态 is not None:
            return 移除状态
        详情 = _群信息异常摘要(异常, "group_bot_state")
        logger.warning(
            "消息记录群机器人状态查询失败：stage=bot_state, group_id=%s, appid=%s, "
            "error_type=%s, category=%s, http_status=%s, code=%s, err_code=%s, detail=%s",
            会话标识,
            appid,
            详情["error_type"],
            详情["category"],
            详情["http_status"] or "unknown",
            详情["code"] or "unknown",
            详情["err_code"] or "unknown",
            详情["detail"],
        )
        return 现有


async def 查询群主动消息权限(会话标识: str, appid: str = "") -> bool | None:
    """查询 QQ 官方群内主动消息权限，并复用长期群状态缓存。

    返回 ``True`` 表示允许主动推送，``False`` 表示明确禁止或机器人已
    被移出群，``None`` 表示当前无法从官方状态或缓存确认。私聊没有对应
    的群状态接口，因此只返回已有的发送结果缓存。
    """
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip()
    if not 会话标识 or not re.fullmatch(r"[0-9]{4,32}", appid):
        return None
    await _查询群机器人状态(会话标识, appid)
    # 复用群快照不能伪装成新的发送结果，也不能延长发送结果缓存的寿命。
    return 主动消息是否允许(会话标识, "group", appid)


def _获取群信息appid(会话标识: str, appid: str = "", *, 允许实例补全: bool = True) -> str:
    """恢复群的机器人作用域；缺少历史资料时只允许唯一官方实例补全。"""
    appid = str(appid or "").strip()
    if appid:
        return appid
    会话标识 = str(会话标识 or "").strip()
    已知AppID = {
        str(资料.get("appid") or "").strip()
        for 资料 in (
        消息缓存.get(会话标识) or {},
        群信息缓存.get(会话标识) or {},
        群机器人状态缓存.get(会话标识) or {},
        *[资料 for 资料 in 群机器人状态缓存.values() if isinstance(资料, dict) and str(资料.get("group_openid") or "").strip() == 会话标识],
        *[资料 for 资料 in 群信息作用域缓存.values() if isinstance(资料, dict) and str(资料.get("group_openid") or "").strip() == 会话标识],
        ) if str(资料.get("appid") or "").strip()
    }
    if len(已知AppID) == 1:
        return next(iter(已知AppID))
    if 已知AppID or not 允许实例补全:
        return ""
    平台列表 = [平台 for 平台 in _读取平台实例列表(当前插件上下文) if _是QQ官方平台(平台)]
    if len(平台列表) == 1:
        return _已加载机器人认证AppID(平台列表[0])
    return ""


def _可用群资料通道表(上下文: Any = None) -> dict[str, Any]:
    """只投影可查询的认证通道。停用的机器人仍可查看本地历史和配置。"""
    上下文 = 上下文 if 上下文 is not None else 当前插件上下文
    配置映射 = _QQ官方配置映射(上下文)
    通道表: dict[str, Any] = {}
    for 平台 in _读取平台实例列表(上下文):
        if not _是QQ官方平台(平台):
            continue
        if _QQ官方平台状态(平台) in {"disabled", "stopped", "pending", "error"}:
            continue
        实例配置 = _读取字段(平台, "config")
        if _读取字段(实例配置, "enable") is False:
            continue
        http = 获取QQ认证通道(_读取字段(平台, "client"))
        if http is None:
            continue
        appid = _通道认证AppID(http)
        if not appid:
            continue
        配置 = 配置映射.get(appid)
        if 配置 and not 配置["enable"]:
            continue
        配置号 = str(_读取字段(实例配置, "appid") or _读取字段(实例配置, "app_id") or "").strip()
        if 配置号 and 配置号 != appid:
            continue
        通道表.setdefault(appid, http)
    return 通道表


def 群资料通道可用(appid: str, http: Any = None) -> bool:
    当前 = _可用群资料通道表().get(appid)
    return 当前 is not None and (http is None or 当前 is http)


def _群信息认证失败(异常: Exception) -> bool:
    字段 = _提取群资料错误字段(异常)
    if "100016" in (字段["code"], 字段["err_code"]):
        return False
    if 字段["http_status"] == "429":
        return False
    if 字段["err_code"] not in ("", "0", "11243"):
        return QQ官方重试策略(字段) == "refresh"
    return ("11243" in (字段["code"], 字段["err_code"])
            or (字段["code"] in ("", "0") and 字段["http_status"] == "401"))


class _群资料请求错误(RuntimeError):
    """仅保留官方响应中的数字诊断，不保留响应正文或认证资料。"""

    def __init__(self, status: Any = None, code: Any = None, err_code: Any = None, *, reason: str = "http_error"):
        def _数字(值: Any) -> int | None:
            if isinstance(值, bool) or not isinstance(值, (int, str)):
                return None
            文本 = str(值).strip()
            return int(文本) if re.fullmatch(r"-?[0-9]{1,10}", 文本) else None

        self.status = _数字(status)
        if self.status is not None and not 100 <= self.status <= 599:
            self.status = None
        self.code = _数字(code)
        self.err_code = _数字(err_code)
        self.reason = reason if reason in {
            "http_error", "business_error", "invalid_json", "invalid_response", "response_too_large"
        } else "http_error"
        super().__init__("群资料请求失败（" + self.reason + "）")


class _群资料配额耗尽(_群资料查询冷却中):
    """本地额度或官方限流冷却中，不代表权限或成员关系变化。"""
    status = 429
    http_status = 429
    reason = "rate_limited"


async def _读取群资料官方响应(
    http: Any, route: Any, *, 用户资料AppID: str = "", 公告分页: tuple[str, str, int] | None = None,
) -> dict[str, Any]:
    """复用已认证 SDK 会话，完整读取有界官方资料响应并保留数字错误码。"""
    端点 = getattr(route, "path", "")
    用户资料 = 端点 == _用户资料端点
    群公告 = 公告分页 is not None
    if 群公告 != (端点 == "/v2/groups/{group_openid}/announces"):
        raise ValueError("群公告分页参数与端点不匹配")
    if str(getattr(route, "method", "")).upper() != "GET" or 端点 not in {
        "/v2/groups/{group_openid}/announces",
        "/v2/groups/{group_openid}/bot_state", "/v2/groups/{group_openid}/info",
        "/v2/groups/{group_openid}/members/{member_openid}", _用户资料端点,
    }:
        raise ValueError("资料请求仅接受固定官方GET")
    令牌 = getattr(http, "_token", None)
    会话 = getattr(http, "_session", None)
    请求头 = dict(getattr(http, "_headers", None) or {})
    appid = str(getattr(令牌, "app_id", "") or "").strip()
    访问令牌 = getattr(令牌, "access_token", None)
    if (not re.fullmatch(r"[0-9]{4,32}", appid)
        or (用户资料 and appid != 用户资料AppID)
        or (公告分页 is not None and appid != 公告分页[0])
        or str(请求头.get("X-Union-Appid") or "").strip() != appid
        or not isinstance(访问令牌, str) or not 访问令牌.strip()
        or 请求头.get("Authorization") != "QQBot " + 访问令牌
        or 会话 is None or getattr(会话, "closed", True)):
        raise ValueError("群资料认证 AppID 缺失或不匹配")
    route.is_sandbox = http.is_sandbox
    地址 = _解析网址(route.url)
    路径规则 = r"/v2/users/[A-Za-z0-9_-]{5,128}/info" if 用户资料 else r"/v2/groups/[A-Za-z0-9_-]{1,128}/(bot_state|info|members/[A-Za-z0-9_-]{1,128})"
    参数 = {}
    if 公告分页 is not None:
        路径规则 = r"/v2/groups/[A-Za-z0-9_-]{1,128}/announces"
        参数["params"] = {"cursor": 公告分页[1], "limit": 公告分页[2]}
    可用主机 = {"sandbox.api.sgroup.qq.com"} if http.is_sandbox else {"api.bot.qq.com", "api.sgroup.qq.com"}
    if (地址.scheme != "https" or 地址.netloc not in 可用主机
        or 地址.query or 地址.fragment
        or not re.fullmatch(路径规则, 地址.path)):
        raise ValueError("资料请求仅接受固定官方GET")
    # 旧版 botpy 的 Route 仍生成旧域名。群资料与移除使用同一官方正式 API 主机，
    # 仅替换已校验的主机，不换账号、不跨环境重试，不改变共享限额。
    请求地址 = 地址.geturl()
    if not http.is_sandbox and not 用户资料:
        请求地址 = "https://api.bot.qq.com" + 地址.path

    async def 配额中间件(请求: Any, 发送: Any) -> Any:
        try:
            return await 发送(请求)
        except QQ官方限流错误:
            raise _群资料配额耗尽("群资料请求暂缓") from None

    超时 = min(10.0, http.timeout) if 用户资料 else http.timeout
    async with 会话.request(
        method="GET", url=请求地址, headers=请求头,
        timeout=ClientTimeout(total=超时), allow_redirects=False,
        middlewares=(配额中间件,), **参数,
    ) as 响应:
        状态码 = 响应.status
        上限 = 1024 * 1024 if 群公告 and 状态码 == 200 else 64 * 1024
        内容 = bytearray()
        async for 片段 in 响应.content.iter_chunked(8192):
            内容.extend(片段)
            if len(内容) > 上限:
                raise _群资料请求错误(状态码, reason="response_too_large")
        try:
            资料 = json.loads(bytes(内容))
        except (ValueError, UnicodeError, RecursionError):
            raise _群资料请求错误(状态码, reason="invalid_json") from None
        if not isinstance(资料, dict):
            raise _群资料请求错误(状态码, reason="invalid_response")
        业务码, 扩展码 = 资料.get("code"), 资料.get("err_code")
        错误 = _群资料请求错误(状态码, 业务码, 扩展码)
        if not 200 <= 状态码 < 300:
            raise 错误
        if any(
            原值 is not None and 原值 != "" and (规范值 is None or 规范值 != 0)
            for 原值, 规范值 in ((业务码, 错误.code), (扩展码, 错误.err_code))
        ):
            raise _群资料请求错误(状态码, 业务码, 扩展码, reason="business_error")
        if (not 用户资料 and "group_openid" in 资料
                and 资料["group_openid"] != 地址.path.split("/")[3]):
            raise _群资料请求错误(状态码, 业务码, 扩展码, reason="invalid_response")
        if 用户资料:
            if not any(字段 in 资料 for 字段 in ("username", "avatar", "allow_proactive_msg")):
                raise _群资料请求错误(状态码, 业务码, 扩展码, reason="invalid_response")
        elif 群公告:
            if 状态码 != 200 or not isinstance(资料.get("announces"), list):
                raise _群资料请求错误(状态码, 业务码, 扩展码, reason="invalid_response")
        elif 端点.endswith("/bot_state"):
            if not isinstance(资料.get("member_openid"), str) or not 资料["member_openid"].strip():
                raise _群资料请求错误(状态码, 业务码, 扩展码, reason="invalid_response")
        elif "/members/" in 端点:
            if (资料.get("member_openid") != 地址.path.rsplit("/", 1)[-1]
                    or not isinstance(资料.get("member_role"), str)
                    or 资料["member_role"] not in {"owner", "admin", "member"}
                    or type(资料.get("bot")) is not bool):
                raise _群资料请求错误(状态码, 业务码, 扩展码, reason="invalid_response")
        elif not any(字段 in 资料 for 字段 in (
            "group_openid", "group_name", "group_finger_memo", "group_class_text", "group_tags", "group_member_num"
        )):
            raise _群资料请求错误(状态码, 业务码, 扩展码, reason="invalid_response")
        return 资料


async def _请求群资料GET(
    http: Any, route: Any, *, 请求实现: Any = None, 用户资料AppID: str = "",
    请求时序: dict[str, float] | None = None, 群资料AppID: str = "", 校验通道: Any = None,
) -> Any:
    """同一 Token、对象和端点合并在途 GET；强制刷新也遵守失败冷却。"""
    if getattr(route, "path", "") == "/v2/groups/{group_openid}/members/{member_openid}":
        raise ValueError("群成员信息接口暂未开放")
    if 请求时序 is not None:
        请求时序["started_at"] = 0.0
    if str(getattr(route, "method", "")).upper() != "GET":
        raise ValueError("群资料认证重试仅接受 GET")
    if 请求实现 is not None:
        if 请求时序 is not None:
            请求时序["started_at"] = time.time()
        return await _执行群资料认证GET(
            http, route, 请求实现=请求实现, 群资料AppID=群资料AppID, 校验通道=校验通道,
        )
    用户资料 = getattr(route, "path", "") == _用户资料端点
    if 用户资料:
        if not 用户资料AppID or 用户资料AppID != str(getattr(http._token, "app_id", "") or "").strip():
            raise ValueError("用户资料认证 AppID 缺失或不匹配")

        async def 读取用户资料() -> dict[str, Any]:
            return await _读取群资料官方响应(http, route, 用户资料AppID=用户资料AppID)

        请求实现 = 读取用户资料
    route.is_sandbox = http.is_sandbox
    请求键 = route.url
    状态表 = getattr(http, "_mantou_group_get_state", None)
    if not isinstance(状态表, dict) or 状态表.get("token") is not http._token:
        状态表 = {"token": http._token, "queries": {}}
        http._mantou_group_get_state = 状态表
    查询表 = 状态表["queries"]
    if 状态表.get("policy_version") != 2:
        # 新移除规则需要复核旧失败；保留在途请求，不绕过认证通道冷却。
        for 旧键, 旧状态 in list(查询表.items()):
            if 旧状态["task"] is None:
                查询表.pop(旧键, None)
        状态表["policy_version"] = 2
    现在 = time.monotonic()
    for 旧键, 旧状态 in list(查询表.items()):
        if 旧状态["task"] is None and 旧状态["failed_until"] <= 现在:
            查询表.pop(旧键, None)
    状态 = 查询表.get(请求键)
    if 状态 is not None:
        if 状态["task"] is not None:
            if 请求时序 is not None:
                请求时序["started_at"] = 状态.get("started_at", 0.0)
                # 热升级中的旧任务没有代次，不得作为新事件后的查询发布。
                请求时序["group_generation"] = 状态.get("group_generation", -1)
            return copy.deepcopy(await asyncio.shield(状态["task"]))
        if 状态["failed_until"] > 现在:
            限流 = 状态.get("rate_limited") is True
            异常类 = _群资料配额耗尽 if 限流 else _群资料查询冷却中
            raise 异常类(
                "群资料限流冷却中" if 限流 else "群资料查询失败冷却中",
                冷却至=状态["failed_until"], 上次原因=状态.get("failure_kind", ""),
                上次字段=状态.get("failure_fields"),
            ) from None
    状态 = {"task": None, "failed_until": 0.0, "rate_limited": False, "started_at": time.time()}
    if getattr(route, "path", "") == "/v2/groups/{group_openid}/bot_state":
        群号 = (getattr(route, "parameters", None) or {}).get("group_openid")
        作用域 = _群作用域缓存键(群号, _读取字段(http._token, "app_id"))
        状态["group_generation"] = 群机器人状态代次.get(作用域, 0)
    查询表[请求键] = 状态
    if 请求时序 is not None:
        请求时序["started_at"] = 状态["started_at"]
        if "group_generation" in 状态:
            请求时序["group_generation"] = 状态["group_generation"]

    async def 执行() -> Any:
        try:
            return await _执行群资料认证GET(
                http, route, 请求实现=请求实现, 群资料AppID=群资料AppID, 校验通道=校验通道,
            )
        except (_群资料查询冷却中, _群资料通道已变更):
            raise
        except Exception as 异常:
            身份查询 = getattr(route, "path", "") in {
                "/v2/groups/{group_openid}/bot_state", "/v2/groups/{group_openid}/members/{member_openid}",
            }
            状态["rate_limited"] = _提取群资料错误字段(异常)["http_status"] == "429"
            if 身份查询:
                状态["failure_fields"] = 提取QQ官方错误字段(异常)
                状态["failure_kind"] = _群身份失败原因(异常)
            冷却秒 = 60 if 用户资料 else _群信息冷却秒数(异常, 身份查询=身份查询)
            状态["failed_until"] = time.monotonic() + 冷却秒
            if 身份查询 and hasattr(异常, "__dict__"):
                异常._mantou_group_retry_at = 状态["failed_until"]
            raise
        finally:
            状态["task"] = None
            if not 状态["failed_until"] and 查询表.get(请求键) is 状态:
                查询表.pop(请求键, None)

    任务 = asyncio.create_task(执行(), name="群资料合并GET")
    状态["task"] = 任务
    _群资料GET任务.add(任务)

    def 收尾(已完成: asyncio.Task[Any]) -> None:
        _群资料GET任务.discard(已完成)
        if not 已完成.cancelled():
            已完成.exception()

    任务.add_done_callback(收尾)
    return copy.deepcopy(await asyncio.shield(任务))


async def _执行群资料认证GET(
    http: Any, route: Any, *, 请求实现: Any = None, 群资料AppID: str = "", 校验通道: Any = None,
) -> Any:
    """只为幂等群资料 GET 续期一次，复用 SDK Token、会话及认证头。"""
    if str(getattr(route, "method", "")).upper() != "GET":
        raise ValueError("群资料认证重试仅接受 GET")

    超时 = QQ调用时限(http)
    if getattr(route, "path", "") == _用户资料端点:
        超时 = min(10.0, 超时)
    async with asyncio.timeout(超时):
        return await _读取认证资料(http, route, 请求实现, 群资料AppID, 校验通道)


async def _读取认证资料(http: Any, route: Any, 请求实现: Any, 群资料AppID: str, 校验通道: Any = None) -> Any:
    句柄 = QQ官方频率限制.当前限流句柄()
    状态 = 获取QQ认证状态(http)
    沙盒 = bool(getattr(http, "is_sandbox", False))

    def 核验通道() -> None:
        if (not QQ官方频率限制.限流句柄有效(句柄) or http._token is not 状态["token"]
                or bool(getattr(http, "is_sandbox", False)) != 沙盒
                or (群资料AppID and not 群资料通道可用(群资料AppID, http))
                or (校验通道 is not None and not 校验通道())):
            raise _群资料通道已变更("群资料通道已停止或变更") from None

    退避次数 = 0

    async def 读取() -> Any:
        nonlocal 退避次数
        while True:
            核验通道()
            if 状态["failed_until"] > time.monotonic():
                raise _群资料认证冷却中("群资料认证失败冷却中", 冷却至=状态["failed_until"]) from None
            try:
                return await 请求实现() if 请求实现 is not None else await _读取群资料官方响应(http, route)
            except Exception as 异常:
                if 退避次数 >= 2 or QQ官方重试策略(_提取群资料错误字段(异常)) != "backoff":
                    raise
                await QQ退避等待(退避次数)
                退避次数 += 1

    async with 状态["lock"]:
        核验通道()
        if 状态["failed_until"] > time.monotonic():
            raise _群资料认证冷却中("群资料认证失败冷却中", 冷却至=状态["failed_until"]) from None
        try:
            await http.check_session()
        except Exception as 异常:
            核验通道()
            if _群信息凭据无效(异常) or _群信息认证失败(异常):
                状态["failed_until"] = time.monotonic() + 群信息认证失败冷却秒
                状态["last_error"] = 异常
            raise
        核验通道()
        token = http._token
        旧令牌 = token.access_token
        旧代次 = 状态["generation"]
    try:
        return await 读取()
    except Exception as 异常:
        核验通道()
        if _群信息凭据无效(异常):
            async with 状态["lock"]:
                if 状态["failed_until"] > time.monotonic():
                    raise _群资料认证冷却中("群资料认证失败冷却中", 冷却至=状态["failed_until"]) from None
                状态["failed_until"] = time.monotonic() + 群信息认证失败冷却秒
                状态["last_error"] = 异常
            raise
        if not _群信息认证失败(异常):
            raise
        async with 状态["lock"]:
            核验通道()
            if 状态["failed_until"] > time.monotonic():
                raise _群资料认证冷却中("群资料认证失败冷却中", 冷却至=状态["failed_until"]) from None
            if 状态["generation"] == 旧代次 and token.access_token == 旧令牌:
                try:
                    await token.update_access_token()
                    核验通道()
                    await http.check_session()
                except Exception as 续期异常:
                    核验通道()
                    状态["failed_until"] = time.monotonic() + 群信息认证失败冷却秒
                    状态["last_error"] = 续期异常
                    raise
                状态["generation"] += 1
            重试代次 = 状态["generation"]
        核验通道()
        try:
            return await 读取()
        except Exception as 重试异常:
            核验通道()
            if _群信息凭据无效(重试异常) or _群信息认证失败(重试异常):
                async with 状态["lock"]:
                    if 状态["generation"] == 重试代次:
                        if 状态["failed_until"] > time.monotonic():
                            raise _群资料认证冷却中("群资料认证失败冷却中", 冷却至=状态["failed_until"]) from None
                        状态["failed_until"] = time.monotonic() + 群信息认证失败冷却秒
                        状态["last_error"] = 重试异常
            raise


def _网页群状态作用域(会话标识: str, appid: str = "") -> tuple[str, str]:
    会话标识 = str(会话标识 or "").strip()
    appid = _获取群信息appid(会话标识, appid)
    if not 会话标识 or not re.fullmatch(r"[0-9]{4,32}", appid):
        raise ValueError("群资料认证 AppID 缺失或不匹配")
    return 会话标识, appid


@asynccontextmanager
async def _占用群禁言请求锁(缓存键: tuple[str, str]):
    """同群请求串行；只回收无人使用的锁，满载时共享一个有界溢出锁。"""
    记录 = _群禁言状态请求锁表.get(缓存键)
    if 记录 is None:
        if int(_群禁言溢出请求锁.get("users") or 0) > 0:
            # 溢出任务仍在使用同一锁时，新键继续共享，不能为相同键另建锁。
            记录 = _群禁言溢出请求锁
        if len(_群禁言状态请求锁表) >= _群禁言状态请求锁上限:
            for 旧键, 旧记录 in list(_群禁言状态请求锁表.items()):
                if int(旧记录.get("users") or 0) == 0:
                    _群禁言状态请求锁表.pop(旧键, None)
                    if len(_群禁言状态请求锁表) < _群禁言状态请求锁上限:
                        break
        if 记录 is None and len(_群禁言状态请求锁表) < _群禁言状态请求锁上限:
            记录 = {"lock": asyncio.Lock(), "users": 0}
            _群禁言状态请求锁表[缓存键] = 记录
        elif 记录 is None:
            记录 = _群禁言溢出请求锁
    记录["users"] += 1
    try:
        async with 记录["lock"]:
            yield
    finally:
        记录["users"] -= 1


def _群禁言请求代次(缓存键: tuple[str, str]) -> tuple[int, int]:
    return _群禁言群代次.get(缓存键[1], 0), _群禁言状态代次.get(缓存键, 0)


def 失效群禁言状态(会话标识: str, appid: str = "") -> None:
    """禁言写入成功后清除快照，并阻止较早的 GET 回填旧结果。"""
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip()
    if not 会话标识:
        return
    if appid:
        缓存键 = (appid, 会话标识)
        _群禁言状态代次[缓存键] = _群禁言状态代次.get(缓存键, 0) + 1
        群禁言状态缓存.pop(缓存键, None)
    else:
        _群禁言群代次[会话标识] = _群禁言群代次.get(会话标识, 0) + 1
        for 缓存键 in list(群禁言状态缓存):
            if 缓存键[1] == 会话标识:
                群禁言状态缓存.pop(缓存键, None)


class _群禁言查询配额耗尽(RuntimeError):
    status = 429
    http_status = 429
    reason = "rate_limited"
    pass


class _群禁言请求错误(RuntimeError):
    def __init__(self, status: int, code: Any = None, err_code: Any = None):
        super().__init__("禁言状态请求失败")
        self.status = status
        self.code = code if isinstance(code, (int, str)) else None
        self.err_code = err_code if isinstance(err_code, (int, str)) else None


async def _读取群禁言官方状态(http: Any, 会话标识: str, appid: str) -> dict[str, Any]:
    """只读固定官方端点，每次底层发送（包括 aiohttp 内部重试）均独立计额。"""
    令牌 = getattr(http, "_token", None)
    会话 = getattr(http, "_session", None)
    请求头 = dict(getattr(http, "_headers", None) or {})
    if (not appid or str(getattr(令牌, "app_id", "") or "").strip() != appid
        or str(请求头.get("X-Union-Appid") or "").strip() != appid
        or not str(请求头.get("Authorization") or "").startswith("QQBot ")
        or not str(请求头.get("Authorization") or "")[6:].strip()
        or bool(getattr(http, "is_sandbox", False))
        or 会话 is None or getattr(会话, "closed", True)):
        raise ValueError("群资料认证 AppID 缺失或不匹配")

    async def 配额中间件(请求: Any, 发送: Any) -> Any:
        try:
            return await 发送(请求)
        except QQ官方限流错误:
            raise _群禁言查询配额耗尽("禁言状态查询暂缓") from None

    地址 = 群资料路由(会话标识, "restrict_chat_setting").url
    async with 会话.request(
        "GET", 地址, headers=请求头, allow_redirects=False,
        timeout=ClientTimeout(total=8, connect=3, sock_read=5),
        middlewares=(配额中间件,),
    ) as 响应:
        状态码 = 响应.status
        内容 = bytearray()
        async for 片段 in 响应.content.iter_chunked(65536):
            内容.extend(片段)
            if len(内容) > 2 * 1024 * 1024:
                raise _群禁言请求错误(状态码)
        try:
            资料 = json.loads(bytes(内容))
        except (ValueError, UnicodeError):
            raise _群禁言请求错误(状态码) from None
        if not isinstance(资料, dict):
            raise _群禁言请求错误(状态码)
        业务码, 扩展码 = 资料.get("code"), 资料.get("err_code")
        if (not 200 <= 状态码 < 300
            or 业务码 not in (None, 0, "", "0")
            or 扩展码 not in (None, 0, "", "0")):
            raise _群禁言请求错误(状态码, 业务码, 扩展码)
        return 资料


def _群禁言RFC3339(值: Any) -> tuple[str, float] | None:
    if not isinstance(值, str):
        return None
    文本 = 值.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})", 文本):
        return None
    try:
        日期 = _日期类.fromisoformat(文本.replace("t", "T").replace("z", "+00:00").replace("Z", "+00:00"))
        return 文本, 日期.timestamp()
    except (ValueError, TypeError, OverflowError):
        return None


def _规范群禁言全员规则(原始: Any) -> dict[str, Any]:
    原始 = 原始 if isinstance(原始, dict) else {}
    模式 = 原始.get("mode")
    结果: dict[str, Any] = {
        "mode": 模式 if 模式 in ("none", "always", "schedule") else "unknown",
        "schedule_rules": [], "recurring_rules": [],
    }
    定时列表 = 原始.get("schedule_rules")
    for 规则 in 定时列表 if isinstance(定时列表, list) else []:
        if not isinstance(规则, dict) or not isinstance(规则.get("enabled"), bool):
            continue
        开始, 结束 = _群禁言RFC3339(规则.get("start_at")), _群禁言RFC3339(规则.get("end_at"))
        if not 开始 or not 结束 or 结束[1] <= 开始[1]:
            continue
        结果["schedule_rules"].append({
            "task_id": str(规则.get("task_id") or "")[:128],
            "start_at": 开始[0], "end_at": 结束[0], "enabled": 规则["enabled"],
        })
    周期列表 = 原始.get("recurring_rules")
    for 规则 in 周期列表 if isinstance(周期列表, list) else []:
        if not isinstance(规则, dict) or not isinstance(规则.get("enabled"), bool):
            continue
        开始, 结束 = 规则.get("start_time"), 规则.get("end_time")
        if not all(isinstance(值, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", 值) for 值 in (开始, 结束)):
            continue
        星期 = 规则.get("weekdays")
        if not isinstance(星期, list):
            continue
        星期 = sorted({值 for 值 in 星期 if type(值) is int and 1 <= 值 <= 7})
        if not 星期:
            continue
        结果["recurring_rules"].append({
            "task_id": str(规则.get("task_id") or "")[:128], "weekdays": 星期,
            "start_time": 开始, "end_time": 结束, "enabled": 规则["enabled"],
        })
    return 结果


def _规范群禁言成员(原始: Any) -> list[dict[str, Any]]:
    结果: list[dict[str, Any]] = []
    现在 = time.time()
    for 成员 in 原始 if isinstance(原始, list) else []:
        if not isinstance(成员, dict):
            continue
        成员标识 = 成员.get("member_openid")
        if not isinstance(成员标识, str) or not 成员标识.strip():
            continue
        到期 = _群禁言RFC3339(成员.get("mute_expire_at"))
        if not 到期 or 到期[1] <= 现在:
            continue
        成员标识 = 成员标识.strip()[:200]
        结果.append({
            "member_openid": 成员标识,
            "union_openid": str(成员.get("union_openid") or "")[:200],
            "username": _有效用户昵称(成员.get("username"), 成员标识),
            "mute_expire_at": 到期[0], "mute_expire_ts": 到期[1],
        })
    return 结果


def _复制群禁言状态(状态: dict[str, Any] | None, *, cached: bool = False) -> dict[str, Any]:
    状态 = 状态 if isinstance(状态, dict) else {}
    字段 = ("available", "has_data", "checked_at", "last_success_at", "next_refresh_at")
    结果 = {键: copy.deepcopy(状态[键]) for 键 in 字段 if 键 in 状态}
    结果.setdefault("available", False)
    结果.setdefault("has_data", 状态.get("available") is True or bool(状态.get("members")) or bool(状态.get("global_rule")))
    结果["members"] = _规范群禁言成员(状态.get("members"))
    结果["global_rule"] = _规范群禁言全员规则(状态.get("global_rule"))
    结果["cached"] = bool(cached)
    return 结果


def 获取网页群禁言快照(会话标识: str, appid: str = "") -> tuple[dict[str, Any], bool]:
    """网页只读取内存；未知状态与已确认的空列表分开，刷新由控制台调度。"""
    会话标识, appid = _网页群状态作用域(会话标识, appid)
    if not 群会话允许查询资料(会话标识, appid):
        return {"chat_id": 会话标识, "chat_type": "group", "appid": appid,
                "available": False, "has_data": False, "members": [], "global_rule": {},
                "pending": False, "refreshing": False, "status": "unavailable"}, False
    现有 = 群禁言状态缓存.get((appid, 会话标识))
    结果 = _复制群禁言状态(现有, cached=isinstance(现有, dict))
    有资料 = bool(结果.get("has_data", 结果.get("available") is True
        or bool(结果.get("members")) or bool(结果.get("global_rule"))))
    现在 = time.time()
    下次刷新 = float(结果.get("next_refresh_at") or 0)
    最后成功 = float(结果.get("last_success_at") or 结果.get("checked_at") or 0)
    需刷新 = 下次刷新 <= 现在
    陈旧 = 有资料 and (结果.get("available") is False
        or 最后成功 + 群禁言状态缓存有效期秒 <= 现在)
    结果.update({
        "chat_id": 会话标识, "chat_type": "group", "appid": appid,
        "available": 有资料, "has_data": 有资料,
        "pending": not 有资料 and 需刷新, "stale": 陈旧, "refreshing": False,
        "status": "stale" if 陈旧 else "ready" if 有资料 else "pending" if 需刷新 else "unavailable",
    })
    return 结果, 需刷新


async def 查询群禁言状态(
    会话标识: str,
    appid: str = "",
    强制: bool = False,
) -> dict[str, Any]:
    """按 QQ 官方接口读取当前群的成员禁言状态并短时缓存。"""
    会话标识 = str(会话标识 or "").strip()
    if not 会话标识:
        return {"available": False, "members": [], "global_rule": {}, "checked_at": 0}
    会话标识, appid = _网页群状态作用域(会话标识, appid)
    缓存键 = (appid, 会话标识)
    if not 群会话允许查询资料(会话标识, appid):
        return {"available": False, "members": [], "global_rule": {}, "checked_at": 0}
    现在 = time.time()
    现有 = 群禁言状态缓存.get(缓存键)
    if (
        not 强制
        and isinstance(现有, dict)
        and float(现有.get("next_refresh_at") or 0) > 现在
    ):
        return _复制群禁言状态(现有, cached=True)

    async with _占用群禁言请求锁(缓存键):
        if not 群会话允许查询资料(会话标识, appid):
            return {"available": False, "members": [], "global_rule": {}, "checked_at": 0}
        现在 = time.time()
        现有 = 群禁言状态缓存.get(缓存键)
        if (
            not 强制
            and isinstance(现有, dict)
            and float(现有.get("next_refresh_at") or 0) > 现在
        ):
            return _复制群禁言状态(现有, cached=True)
        请求代次 = _群禁言请求代次(缓存键)
        _http = _可用群资料通道表().get(appid)
        if _http is None:
            return _复制群禁言状态(现有, cached=bool(现有))
        try:
            响应 = await _请求群资料GET(_http,
                群资料路由(会话标识, "restrict_chat_setting"),
                请求实现=lambda: _读取群禁言官方状态(_http, 会话标识, appid),
                群资料AppID=appid,
            )
            if not 群资料通道可用(appid, _http):
                return _复制群禁言状态(群禁言状态缓存.get(缓存键), cached=True)
            现在 = time.time()
            成员列表 = _规范群禁言成员(响应.get("members"))
            全员规则 = _规范群禁言全员规则(响应.get("global_rule"))
            状态 = {
                "available": True,
                "has_data": True,
                "members": 成员列表,
                "global_rule": 全员规则,
                "checked_at": int(现在),
                "last_success_at": 现在,
                "next_refresh_at": 现在 + 群禁言状态缓存有效期秒,
            }
            if 请求代次 != _群禁言请求代次(缓存键):
                return {**_复制群禁言状态(群禁言状态缓存.get(缓存键), cached=True),
                    "invalidated": True, "pending": True}
            群禁言状态缓存[缓存键] = 状态
            return _复制群禁言状态(状态)
        except Exception as 异常:
            if not 群资料通道可用(appid, _http):
                return _复制群禁言状态(群禁言状态缓存.get(缓存键), cached=True)
            if 请求代次 != _群禁言请求代次(缓存键):
                return {**_复制群禁言状态(群禁言状态缓存.get(缓存键), cached=True),
                    "invalidated": True, "pending": 群会话允许查询资料(会话标识, appid)}
            if isinstance(异常, _群资料查询冷却中):
                return {**_复制群禁言状态(群禁言状态缓存.get(缓存键), cached=True),
                    "pending": True}
            详情 = _群信息异常摘要(异常, "group_mute_get")
            logger.warning(
                "消息记录群禁言状态查询失败：stage=restrict_chat_setting, "
                "group_id=%s, appid=%s, error_type=%s, category=%s, http_status=%s, code=%s, err_code=%s, detail=%s, cooldown=%s",
                会话标识,
                appid,
                详情["error_type"],
                详情["category"],
                详情["http_status"] or "unknown",
                详情["code"] or "unknown",
                详情["err_code"] or "unknown",
                详情["detail"],
                群禁言状态失败冷却秒,
            )
            失败状态 = dict(现有) if isinstance(现有, dict) else {}
            失败状态["has_data"] = bool(失败状态.get("has_data", 失败状态.get("available") is True
                or bool(失败状态.get("members")) or bool(失败状态.get("global_rule"))))
            失败状态.update(
                {
                    "available": False,
                    "checked_at": int(现在),
                    "next_refresh_at": time.time() + 群禁言状态失败冷却秒,
                }
            )
            失败状态.setdefault("members", [])
            失败状态.setdefault("global_rule", {})
            群禁言状态缓存[缓存键] = 失败状态
            return _复制群禁言状态(失败状态, cached=bool(现有))


def _群信息需要刷新(信息: dict[str, Any] | None) -> bool:
    """判断群资料是否需要后台更新；失败冷却期间保留旧资料。"""
    信息 = 信息 if isinstance(信息, dict) else {}
    现在 = int(time.time())
    try:
        下次刷新 = int(信息.get("next_refresh_at") or 0)
    except (TypeError, ValueError):
        下次刷新 = 0
    if 下次刷新 > 现在:
        return False
    try:
        更新时间 = int(信息.get("updated_at") or 0)
    except (TypeError, ValueError):
        更新时间 = 0
    return 更新时间 <= 0 or 现在 - 更新时间 >= 群信息刷新间隔秒


async def 刷新待处理群信息() -> int:
    """批量刷新待处理群信息，返回成功数量（加锁防并发，逐个带间隔避免限流）。"""
    if not 群信息待刷新:
        return 0
    async with _群信息刷新锁:
        if not 群信息待刷新:
            return 0
        # 兼容热重载留下的队列。停用或已删除的项不占批次名额，余下的留给后续批次。
        可用通道 = _可用群资料通道表()
        批次 = []
        for 项目 in list(群信息待刷新):
            if isinstance(项目, tuple) and len(项目) == 2:
                appid, 会话标识 = 项目
            else:
                会话标识, appid = str(项目 or "").strip(), ""
            # 旧队列中只存群号的条目也必须有明确归属，不能借用唯一在线的另一台机器人。
            appid = _获取群信息appid(会话标识, appid, 允许实例补全=False)
            if appid not in 可用通道 or not 群会话允许查询资料(会话标识, appid):
                群信息待刷新.discard(项目)
                continue
            if len(批次) < 10:
                群信息待刷新.discard(项目)
                if 群机器人是否在群(会话标识, appid) and _群信息需要刷新(_读取群作用域信息(会话标识, appid)):
                    批次.append((appid, 会话标识))
        成功数 = 0
        for appid, 会话标识 in 批次:
            if (not 群会话允许查询资料(会话标识, appid)
                    or not 群资料通道可用(appid)
                    or not 群机器人是否在群(会话标识, appid)
                    or not _群信息需要刷新(_读取群作用域信息(会话标识, appid))):
                continue
            try:
                结果 = await 刷新群信息(会话标识, appid)
                if 结果:
                    成功数 += 1
            except Exception as exc:
                logger.warning("消息记录群信息后台刷新失败：错误类型=%s", type(exc).__name__)
            # 官方接口限制为 30 QPM，后台刷新保持更低的请求速率。
            await asyncio.sleep(群信息请求间隔秒)
    return 成功数


def 安排待处理群信息刷新() -> None:
    """为待刷新群资料复用单个后台任务，避免网页轮询重复排队。"""
    global _群信息刷新任务
    if not 群信息待刷新:
        return
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return
    if (
        _群信息刷新任务 is not None
        and not _群信息刷新任务.done()
        and getattr(_群信息刷新任务, "get_loop", lambda: None)() is 循环
    ):
        return
    _群信息刷新任务 = 循环.create_task(刷新待处理群信息())


async def _获取群信息轮询候选() -> list[tuple[str, str]]:
    """批量读取真实群会话；群资料和清理后的空缓存不独立触发查询。"""
    可用通道 = _可用群资料通道表()
    if not 可用通道:
        return []
    候选: set[tuple[str, str]] = set()

    def 添加候选(会话标识: Any, appid: Any, 数量: Any, 类型: Any = "group") -> None:
        会话标识, appid = str(会话标识 or "").strip(), str(appid or "").strip()
        try:
            数量 = int(数量 or 0)
        except (TypeError, ValueError):
            return
        if (not 会话标识 or str(类型 or "group") != "group" or 数量 <= 0
                or appid not in 可用通道
                or not 群会话允许查询资料(会话标识, appid)
                or 获取群机器人状态(会话标识, appid) == "removed"):
            return
        候选.add((appid, 会话标识))

    if _消息存储 is not None and _消息数据库已配置():
        try:
            数据库键 = _消息存储.获取数据库初始化键(当前插件配置)
            # 单次无上限聚合覆盖已被热点缓存淘汰的历史群；现有执行器固定
            # 数据库配置快照并在线程读取，不在事件循环逐群访问 MySQL。
            骨架 = await _异步执行消息记录同步(_消息存储.聚合聊天列表, 0, "group")
            # 读库期间可能刚好停用或重新连接，按最新平台列表筛选整批会话。
            可用通道 = _可用群资料通道表()
            if not 可用通道:
                return []
            if (_消息数据库已配置()
                    and 数据库键 == _消息存储.获取数据库初始化键(当前插件配置)):
                for 项 in 骨架 or []:
                    if isinstance(项, dict):
                        添加候选(项.get("会话标识"), 项.get("appid"), 项.get("msg_count"), 项.get("chat_type"))
        except Exception as 异常:
            logger.debug("消息记录群信息轮询摘要读取失败：错误类型=%s", type(异常).__name__)

    for 会话标识, 会话 in _遍历作用域会话缓存():
        if not isinstance(会话, dict):
            continue
        appid = str(会话.get("appid") or "").strip()
        if appid not in 可用通道:
            continue
        消息数 = sum(1 for 项 in (会话.get("messages") or []) if isinstance(项, dict)
                    and str(项.get("appid") or "").strip() == appid
                    and str(项.get("chat_type") or "group") == "group")
        try:
            消息数 = max(消息数, int(会话.get("msg_count") or 0))
        except (TypeError, ValueError):
            pass
        添加候选(会话标识, appid, 消息数, 会话.get("chat_type"))
    return list(候选)


async def _群信息轮询工作() -> None:
    """低频轮询群基本信息，实际请求复用待刷新队列的串行限流。"""
    global _群信息轮询任务
    try:
        while True:
            await asyncio.sleep(群信息轮询检查间隔秒)
            try:
                for appid, 会话标识 in await _获取群信息轮询候选():
                    if (群会话允许查询资料(会话标识, appid)
                            and _群信息需要刷新(_读取群作用域信息(会话标识, appid))):
                        # 批量筛选已经校验通道，出队时再读实时状态，避免逐群枚举平台。
                        群信息待刷新.add((appid, 会话标识))
                安排待处理群信息刷新()
            except Exception as 异常:
                logger.debug("消息记录群信息轮询检查失败：错误类型=%s", type(异常).__name__)
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        logger.debug("消息记录群信息轮询任务停止：错误类型=%s", type(异常).__name__)
    finally:
        当前任务 = asyncio.current_task()
        if _群信息轮询任务 is 当前任务:
            _群信息轮询任务 = None


def _启动群信息轮询任务() -> asyncio.Task[Any] | None:
    """启动单个群资料轮询任务，热重载时避免重复创建。"""
    global _群信息轮询任务
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if (
        _群信息轮询任务 is None
        or _群信息轮询任务.done()
        or getattr(_群信息轮询任务, "get_loop", lambda: None)() is not 循环
    ):
        _群信息轮询任务 = 循环.create_task(_群信息轮询工作())
    return _群信息轮询任务


def _群信息冷却秒数(异常: Exception, *, 身份查询: bool = False) -> int:
    """按错误类型返回冷却秒数，避免失败时持续触碰官方群信息接口。"""
    if _群信息凭据无效(异常) or _群信息认证失败(异常):
        return 群信息认证失败冷却秒
    if _提取群资料错误字段(异常)["http_status"] == "429":
        return 群信息限流冷却秒
    if _群资料资源不可用(异常) or _群资料机器人非成员(异常):
        return 86400
    if _群资料临时故障(异常):
        return 群身份短暂失败冷却秒 if 身份查询 else 30
    字段 = _提取群资料错误字段(异常)
    if 字段["http_status"] == "403" or "11253" in (字段["code"], 字段["err_code"]):
        return 群信息默认失败冷却秒
    try:
        文本 = str(异常)
    except Exception:
        文本 = ""
    if "注销" in 文本 or "不存在" in 文本:
        return 86400
    if "频率" in 文本 or "限流" in 文本 or "限制" in 文本:
        return 群信息限流冷却秒
    # 非暂时性错误不自动重试。身份读取失败保留一分钟保护，避免复用后台小时级轮询间隔。
    return 60 if 身份查询 else 群信息默认失败冷却秒


async def 刷新群信息(
    会话标识: str, appid: str = "", 强制: bool = False
) -> dict[str, Any] | None:
    """按需调用 QQ 官方群资料接口；成功结果写入数据库长期保存。"""
    if not 会话标识:
        return None
    appid = _获取群信息appid(会话标识, appid)
    # 旧发送挂钩曾把平台显示 ID 写入历史作用域。保留这些记录等待可信
    # 资料补全，不以平台名称选认证实例，也不把隔离会话猜成真实群号。
    if appid and not re.fullmatch(r"[0-9]{4,32}", appid):
        return None
    if not appid:
        return None
    if not 群会话允许查询资料(会话标识, appid):
        return None
    已有 = _读取群作用域信息(会话标识, appid)
    if not 强制 and not _群信息需要刷新(已有):
        return None
    # 停用、未连接和切换实例都不是某个群的请求失败，也不消耗手动刷新间隔。
    _http = _可用群资料通道表().get(appid)
    if _http is None:
        return None
    if 强制:
        try:
            上次请求 = int(已有.get("last_request_at") or 0)
        except (TypeError, ValueError):
            上次请求 = 0
        现在 = int(time.time())
        if 上次请求 and 现在 - 上次请求 < 群信息人工最短间隔秒:
            logger.info(
                "消息记录群信息刷新被频率保护：group_id=%s, cooldown=%s",
                会话标识,
                群信息人工最短间隔秒 - (现在 - 上次请求),
            )
            return None
        已有 = dict(已有)
        已有["last_request_at"] = 现在
        _写入群作用域信息(会话标识, 已有, appid)
    缓存键 = _群作用域缓存键(会话标识, appid)
    群信息查询代次[缓存键] = 群信息查询代次.get(缓存键, 0) + 1
    请求代次 = 群信息查询代次[缓存键]
    状态代次 = 群机器人状态代次.get(缓存键, 0)
    try:
        成员状态 = await _查询群机器人状态(会话标识, appid, 强制=强制)
        if (not 群资料通道可用(appid, _http) or not 群会话允许查询资料(会话标识, appid)
                or 群信息查询代次.get(缓存键) != 请求代次):
            return None
        状态代次 = 群机器人状态代次.get(缓存键, 0)
        if 成员状态.get("status") == "removed":
            return _构造已移除群摘要(会话标识, 已有, appid)
        route = 群资料路由(会话标识, "info")
        结果 = await _请求群资料GET(_http, route, 群资料AppID=appid)
        if not 群资料通道可用(appid, _http):
            return None
        if 群信息查询代次.get(缓存键) != 请求代次 or 群机器人状态代次.get(缓存键, 0) != 状态代次:
            return _读取群作用域信息(会话标识, appid) or None
        错误码 = 结果.get("code") if isinstance(结果, dict) else None
        有群资料字段 = isinstance(结果, dict) and any(
            字段 in 结果
            for 字段 in (
                "group_openid",
                "group_name",
                "group_finger_memo",
                "group_class_text",
                "group_tags",
                "group_member_num",
            )
        )
        if (
            not isinstance(结果, dict)
            or not 有群资料字段
            or ("group_openid" in 结果 and 结果["group_openid"] != 会话标识)
            or 错误码 not in (None, 0, "0", "")
        ):
            失败缓存 = dict(_读取群作用域信息(会话标识, appid))
            失败缓存.setdefault("group_openid", 会话标识)
            # 非成功业务响应也进入长冷却，防止权限/接口异常时每次打开会话都重试。
            失败缓存["next_refresh_at"] = int(time.time()) + 群信息默认失败冷却秒
            _写入群作用域信息(会话标识, 失败缓存, appid)
            返回字段 = (
                ",".join(sorted(str(字段) for 字段 in 结果.keys()))
                if isinstance(结果, dict)
                else ""
            )
            logger.warning(
                "消息记录群信息响应无效：stage=group_info_response, group_id=%s, appid=%s, "
                "response_type=%s, code=%s, fields=%s, cooldown=%s",
                会话标识,
                appid,
                type(结果).__name__,
                str(错误码 or "unknown"),
                返回字段 or "none",
                群信息默认失败冷却秒,
            )
            return None
        标签 = 结果.get("group_tags") if "group_tags" in 结果 else 已有.get("group_tags")
        if not isinstance(标签, (list, tuple)):
            标签 = [] if 标签 in (None, "") else [标签]
        标签 = [str(值).strip() for 值 in 标签 if str(值 or "").strip()]
        成员数 = _规范群成员人数(结果.get("group_member_num"))
        if 成员数 is None:
            最新资料 = _读取群作用域信息(会话标识, appid)
            成员数 = _规范群成员人数(最新资料.get("member_num")) or _规范群成员人数(已有.get("member_num"))
        群名 = str(结果.get("group_name") or "").strip() or str(已有.get("group_name") or "").strip()
        群备注 = (
            结果.get("group_finger_memo")
            if "group_finger_memo" in 结果
            else 已有.get("group_finger_memo")
        )
        群分类 = (
            结果.get("group_class_text")
            if "group_class_text" in 结果
            else 已有.get("group_class_text")
        )
        # 群表使用固定列，展示资料沿用当前 AppID/群的状态 JSON，不改变授权和查询时钟。
        展示资料 = {键: _群资料标识(结果.get(键)) for 键 in ("owner_openid", "owner_union_openid")}
        if any(键 in 结果 for 键 in _群头像字段):
            展示资料["group_avatar"] = _群资料头像(结果)
        elif 头像 := _群资料头像(已有):
            展示资料["group_avatar"] = 头像
        if any(成员状态.get(键) != 值 for 键, 值 in 展示资料.items()):
            成员状态 = {**成员状态, **展示资料, "group_openid": 会话标识, "appid": appid}
            群机器人状态缓存[缓存键] = 成员状态
            _持久化群机器人状态(缓存键, 成员状态)
        摘要 = {
            "group_openid": str(结果.get("group_openid") or 会话标识),
            "appid": appid,
            "group_name": str(群名 or ""),
            "group_avatar": 成员状态.get("group_avatar") or "",
            "group_finger_memo": str(群备注 or ""),
            "group_class_text": str(群分类 or ""),
            "group_tags": 标签,
            "member_num": 成员数,
            **_群机器人展示字段(成员状态),
            "is_admin": 成员状态.get("member_role") in ("owner", "admin"),
            "member_role": 成员状态.get("member_role") or "",
            "membership_status": str(成员状态.get("status") or "unknown"),
            "membership_checked_at": int(成员状态.get("checked_at") or time.time()),
            "membership_source": str(成员状态.get("source") or ""),
            "membership_revision": int(成员状态.get("revision") or 0),
            "membership_dismiss": 成员状态.get("dismiss"),
            "updated_at": int(time.time()),
            "last_request_at": int(已有.get("last_request_at") or 0),
        }
        _写入群作用域信息(会话标识, 摘要, appid)
        _推送群人数事件(会话标识, 成员数, appid)
        if _消息存储 is not None:
            try:
                写入群信息 = getattr(_消息存储, "写入群信息", None)
                if callable(写入群信息) and await 等待消息记录恢复():
                    async with _数据库写入锁:
                        if (not 群会话允许查询资料(会话标识, appid)
                                or not 群资料通道可用(appid, _http)
                                or 群信息查询代次.get(缓存键) != 请求代次
                                or 群机器人状态代次.get(缓存键, 0) != 状态代次):
                            return None
                        await _异步执行消息记录同步(写入群信息, 摘要, appid)
            except Exception as 存储异常:
                logger.debug(
                    "消息记录群资料持久化失败：错误类型=%s",
                    type(存储异常).__name__,
                )
        return 摘要
    except Exception as exc:
        if not 群资料通道可用(appid, _http):
            return None
        if 群信息查询代次.get(缓存键) != 请求代次 or 群机器人状态代次.get(缓存键, 0) != 状态代次:
            return _读取群作用域信息(会话标识, appid) or None
        if not _群资料失败需记录(exc):
            return None
        冷却秒数 = _群信息冷却秒数(exc)
        失败缓存 = dict(_读取群作用域信息(会话标识, appid))
        失败缓存.setdefault("group_openid", 会话标识)
        失败缓存["next_refresh_at"] = int(time.time()) + 冷却秒数
        _写入群作用域信息(会话标识, 失败缓存, appid)
        移除状态 = _处理群资料查询移除(会话标识, appid, exc, 状态代次, 阶段="group_info")
        if 移除状态 is not None and 移除状态.get("status") == "removed":
            return _构造已移除群摘要(会话标识, appid=appid)
        详情 = _群信息异常摘要(exc, "group_info")
        logger.warning(
            "消息记录群信息刷新失败：stage=group_info, group_id=%s, appid=%s, "
            "error_type=%s, category=%s, http_status=%s, code=%s, err_code=%s, detail=%s, cooldown=%s",
            会话标识,
            appid,
            详情["error_type"],
            详情["category"],
            详情["http_status"] or "unknown",
            详情["code"] or "unknown",
            详情["err_code"] or "unknown",
            详情["detail"],
            冷却秒数,
        )
        return None


def 群机器人是否管理员(会话标识: str, appid: str = "") -> bool:
    """检查机器人在该群是否具备管理员权限。"""
    会话标识 = str(会话标识 or "").strip()
    if not 会话标识:
        return False
    appid = _获取群信息appid(会话标识, appid)
    群信息 = _读取群作用域信息(会话标识, appid)
    if "is_admin" in 群信息:
        return bool(群信息.get("is_admin"))
    return _群管理展示值(会话标识, appid, {})


def _群管理展示值(会话标识: str, appid: str, 本次客户端: dict[str, Any]) -> bool:
    """仅供页面展示。一次列表生成中每个 AppID 只枚举一次平台，权限仍逐群核对。"""
    if not appid:
        return False
    try:
        if appid not in 本次客户端:
            平台 = 获取QQ官方平台(appid=appid)
            本次客户端[appid] = _读取字段(平台, "client")
        bot = 本次客户端[appid]
        if bot is None or _平台实例appid(bot) != appid:
            return False
        from 功能文件.管理功能.群聊功能 import 群管功能
        缓存 = 群管功能.QQ官方机器人权限缓存.get((id(bot), 会话标识))
        return bool(缓存 and time.monotonic() - 缓存[0] < 群管功能.QQ官方机器人权限缓存秒数 and 缓存[1])
    except Exception:
        return False


def 获取缓存的群信息(会话标识: str, appid: str = "") -> dict[str, Any]:
    appid = _获取群信息appid(会话标识, appid)
    信息 = _读取群作用域信息(会话标识, appid)
    返回 = dict(信息)
    返回.pop("next_refresh_at", None)
    返回.setdefault("group_openid", 会话标识)
    返回.setdefault("appid", appid)
    if "group_name" not in 返回:
        返回["group_name"] = 获取群备注(会话标识, appid) or ""
    返回.setdefault("group_finger_memo", "")
    返回.setdefault("group_class_text", "")
    返回.setdefault("group_tags", [])
    返回["member_num"] = _规范群成员人数(信息.get("member_num")) or _规范群成员人数(信息.get("group_member_num"))
    成员状态 = _读取群机器人状态(会话标识, appid)
    返回["membership_status"] = str(成员状态.get("status") or "unknown")
    返回["membership_checked_at"] = int(成员状态.get("checked_at") or 0)
    返回["membership_source"] = str(成员状态.get("source") or "")
    返回["membership_revision"] = int(成员状态.get("revision") or 0)
    返回["membership_dismiss"] = 成员状态.get("dismiss")
    返回.update(_群机器人展示字段(成员状态))
    返回["in_group"] = 返回.get("membership_status") != "removed"
    return 返回


def 调整群成员人数(
    会话标识: str,
    变化量: int,
    appid: str = "",
    事件名: str = "",
    事件编号: str = "",
    时间戳: str = "",
    成员openid: str = "",
) -> bool:
    """按官方群成员加入/退出事件调整缓存人数，并安排持久化与实时推送。"""
    群标识 = str(会话标识 or "").strip()
    事件名 = str(事件名 or "").strip().lower()
    成员标识 = str(成员openid or "").strip()
    try:
        变化量 = int(变化量)
    except (TypeError, ValueError):
        return False
    if not 群标识 or not 成员标识 or 变化量 not in (-1, 1):
        return False
    if 事件名 not in {"group_member_add", "group_member_remove"}:
        return False

    来源编号 = str(事件编号 or "").strip() or str(时间戳 or "").strip()
    if not 来源编号:
        logger.warning(
            "QQ官方群人数事件缺少去重字段：event=%s, has_group=%s, has_member=%s",
            事件名,
            bool(群标识),
            bool(成员标识),
        )
        return False
    去重键 = "|".join((str(appid or "").strip(), 群标识, 事件名, 来源编号, 成员标识))
    with 群成员人数事件锁:
        if 去重键 in 群成员人数事件缓存:
            return False
        群成员人数事件缓存[去重键] = time.monotonic()
        while len(群成员人数事件缓存) > 群成员人数事件缓存上限:
            群成员人数事件缓存.pop(next(iter(群成员人数事件缓存)))

    appid = _获取群信息appid(群标识, appid)
    信息 = _读取群作用域信息(群标识, appid)
    try:
        当前成员数 = int(信息.get("member_num")) if isinstance(信息, dict) else 0
        资料更新时间 = int(信息.get("updated_at") or 0) if isinstance(信息, dict) else 0
    except (TypeError, ValueError):
        当前成员数 = 0
        资料更新时间 = 0
    if not isinstance(信息, dict) or 当前成员数 <= 0 or 资料更新时间 <= 0:
        标记群信息待刷新(群标识, appid)
        安排待处理群信息刷新()
        return False

    新成员数 = max(0, 当前成员数 + 变化量)
    信息["member_num"] = 新成员数
    _写入群作用域信息(群标识, 信息, appid)
    _推送群人数事件(群标识, 新成员数, appid)
    if _消息存储 is not None and _消息数据库已配置():
        _后台执行同步(
            _消息存储.写入群信息,
            dict(信息),
            str(appid or 信息.get("appid") or "").strip(),
        )
    return True


# ---------------------------------------------------------------------------
# 聊天列表与历史
# ---------------------------------------------------------------------------

def _限制聊天列表预览(内容: Any) -> str:
    """聊天列表只返回可见预览，避免把整条超长消息重复传到浏览器。"""
    文本 = str(内容 or "")
    if len(文本) <= 512:
        return 文本
    文本 = 文本[:512]
    未闭合标签 = 文本.rfind("<") > 文本.rfind(">")
    return 文本[:文本.rfind("<")] if 未闭合标签 else 文本

def _记录私聊作者昵称(会话: dict[str, Any], 记录: dict[str, Any], 消息: Any) -> None:
    """保留本私聊作者的最新事件快照，迟到旧消息不能回退姓名。"""
    来源 = str(记录.get("source") or "")
    if (记录.get("chat_type") != "user" or 记录.get("is_self") or 记录.get("is_bot") is True
            or 来源.startswith("bot_") or 来源 == "web_panel"):
        return
    if (str(记录.get("appid") or "").strip() != str(会话.get("appid") or "").strip()
            or str(记录.get("user_id") or "").strip() != str(记录.get("_session") or "").strip()):
        return
    昵称, 空白 = _提取私聊作者昵称(消息, str(记录.get("user_id") or ""))
    时间戳 = int(记录.get("ts") or 0)
    if 时间戳 < int(会话.get("private_author_nickname_ts") or 0):
        return
    if 昵称:
        会话["private_author_nickname"] = 昵称
        会话["private_author_nickname_blank"] = False
        会话["private_author_nickname_ts"] = 时间戳
    elif 空白:
        会话["private_author_nickname"] = ""
        会话["private_author_nickname_blank"] = True
        会话["private_author_nickname_ts"] = 时间戳
    else:
        return
    资料 = (成员资料缓存.get(str(记录.get("_session") or "")) or {}).get(str(记录.get("user_id") or ""))
    if isinstance(资料, dict) and str(资料.get("appid") or "").strip() == str(记录.get("appid") or "").strip():
        资料.update(nickname=昵称, username=昵称, nickname_blank=空白, nickname_ts=时间戳)


def _私聊联系人资料(
    会话标识: str,
    会话: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """真实私聊作者优先；缺失姓名时使用同作用域的官方用户资料。"""
    标识 = str(会话标识 or "").strip()
    结果: dict[str, Any] = {
        "nickname": "", "avatar": "", "nickname_blank": False,
        "nickname_ts": 0, "nickname_source": "event",
    }
    if not 标识:
        return 结果
    当前会话 = 会话 if isinstance(会话, dict) else (消息缓存.get(标识) or {})
    应用 = str(当前会话.get("appid") or "").strip()
    实时会话 = _读取作用域会话缓存(标识, "user", 应用)
    会话列表 = [实时会话, 当前会话] if 实时会话 is not 当前会话 else [当前会话]
    最新姓名键 = (-1, -1, -1)

    def 姓名排序键(时间戳: Any, 优先级: tuple[int, int]) -> tuple[int, int, int]:
        try:
            时间 = max(0, int(时间戳 or 0))
        except (TypeError, ValueError, OverflowError):
            时间 = 0
        return (时间, *优先级)

    def 接纳姓名(昵称: str, 空白: bool, 键: tuple[int, int, int]) -> None:
        nonlocal 最新姓名键
        if (昵称 or 空白) and 键 > 最新姓名键:
            最新姓名键 = 键
            结果.update(nickname="" if 空白 else 昵称, nickname_blank=空白, nickname_ts=键[0])

    for 候选会话 in 会话列表:
        if str(候选会话.get("appid") or "").strip() != 应用 or 候选会话.get("chat_type") != "user":
            continue
        实时优先级 = int(候选会话 is 实时会话)
        空白 = 候选会话.get("private_author_nickname_blank") is True
        昵称 = "" if 空白 else _有效用户昵称(候选会话.get("private_author_nickname"), 标识)
        接纳姓名(昵称, 空白, 姓名排序键(候选会话.get("private_author_nickname_ts"), (实时优先级, 0)))
        for 记录 in reversed(候选会话.get("messages") or []):
            if not isinstance(记录, dict) or str(记录.get("user_id") or "").strip() != 标识:
                continue
            if str(记录.get("appid") or "").strip() != 应用 or 记录.get("chat_type", "user") != "user":
                continue
            if 记录.get("_session") and str(记录["_session"]).strip() != 标识:
                continue
            来源 = str(记录.get("source") or "")
            if (记录.get("is_self") or 记录.get("is_bot") is True
                    or 来源.startswith("bot_") or 来源 == "web_panel"):
                continue
            记录姓名键 = 姓名排序键(记录.get("ts"), (实时优先级, 1))
            头像 = str(记录.get("avatar") or "").strip() if not 结果["avatar"] else ""
            可补头像 = 头像.startswith(("https://", "http://"))
            if 记录姓名键 <= 最新姓名键 and not 可补头像:
                continue
            原始 = _解析消息结构(记录.get("raw_message"))
            if _提取作者机器人状态(原始) is True:
                continue
            if 记录姓名键 > 最新姓名键:
                昵称, 空白 = _提取私聊作者昵称(原始, 标识)
                if not 昵称 and not 空白:
                    空白 = 记录.get("nickname_blank") is True
                    if not 空白:
                        昵称 = _有效用户昵称(记录.get("nickname"), 标识)
                接纳姓名(昵称, 空白, 记录姓名键)
            if 可补头像:
                结果["avatar"] = 头像
    # 头像独立合并；通用成员资料的名字不能替代当前私聊明确提供的姓名状态。
    资料 = (成员资料缓存.get(标识) or {}).get(标识) or {}
    if isinstance(资料, dict) and str(资料.get("appid") or "").strip() == 应用:
        头像 = str(资料.get("avatar") or 资料.get("avatar_url") or "").strip()
        if not 结果["avatar"] and 头像.startswith(("https://", "http://")):
            结果["avatar"] = 头像
    官方资料 = _读取私聊官方资料(标识, 应用)
    if 官方资料:
        if (not 结果["nickname"] and not 结果["nickname_blank"]
                and (官方资料.get("nickname") or 官方资料.get("nickname_blank") is True)):
            结果.update(
                nickname=官方资料.get("nickname", ""),
                nickname_blank=官方资料.get("nickname_blank") is True,
                nickname_ts=官方资料.get("nickname_ts", 0),
                nickname_source="profile",
            )
        if not 结果["avatar"]:
            结果["avatar"] = 官方资料.get("avatar", "")
    if not 结果["nickname"] and not 结果["nickname_blank"]:
        已保存昵称 = _好友资料昵称(好友关系缓存.get((应用, 标识)) or {}, 标识)
        if 已保存昵称:
            结果.update(已保存昵称, nickname_source="profile")
    return 结果


def _好友资料昵称(状态: dict[str, Any], 标识: str, *, 已从当前库读取: bool = False) -> dict[str, Any]:
    资料 = 状态.get("profile_nickname")
    if 状态.get("status") != "active" or not isinstance(资料, dict):
        return {}
    if not 已从当前库读取 and 状态.get("_profile_database_key") != _私聊资料数据库键():
        return {}
    时间戳 = _好友事件时间(资料.get("nickname_ts"))
    昵称 = _有效用户昵称(资料.get("nickname"), 标识) if isinstance(资料.get("nickname"), str) else ""
    空白 = 资料.get("nickname_blank") is True
    if not 时间戳 or not (昵称 or 空白):
        return {}
    return {"nickname": "" if 空白 else 昵称, "nickname_blank": 空白, "nickname_ts": 时间戳}


def _私聊资料数据库键() -> str:
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 读取数据库配置值

    字段列表 = (
        ("database_host", "user_activation_database_host"),
        ("database_port", "user_activation_database_port"),
        ("database_user", "user_activation_database_user"),
        ("database_password", "user_activation_database_password"),
        ("database_name", "user_activation_database_name"),
        ("database_ssl_mode",), ("database_ssl_ca",), ("database_connect_timeout",),
    )
    数据库 = [读取数据库配置值(当前插件配置, *字段) for 字段 in 字段列表]
    return hashlib.sha256(json.dumps(
        数据库, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


def _私聊资料身份(标识: str, 应用: str) -> tuple[str, dict[str, Any]]:
    好友 = {字段: 值 for 字段, 值 in (好友关系缓存.get((应用, 标识)) or {}).items()
          if 字段 not in {"profile_nickname", "_profile_database_key"}}
    return _私聊资料数据库键(), 好友


def _读取私聊官方资料(标识: str, 应用: str) -> dict[str, Any]:
    已查 = _私聊官方资料缓存.get((应用, 标识))
    if not 已查 or float(已查.get("expires_at") or 0) <= time.monotonic():
        return {}
    数据库键, 好友 = _私聊资料身份(标识, 应用)
    if 已查.get("database_key") != 数据库键 or 已查.get("friend_state") != 好友:
        return {}
    return 已查


async def 刷新私聊资料(会话标识: str, appid: str = "", *, 仅补缺名: bool = False) -> dict[str, Any]:
    """按明确的机器人和用户 OpenID 查询官方资料，当前事件姓名优先。"""
    标识 = str(会话标识 or "").strip()
    if not 标识 or len(标识) > 128:
        raise ValueError("invalid conversation")
    应用 = str(appid or "").strip()
    会话 = _读取作用域会话缓存(标识, "user", 应用)
    资料 = _私聊联系人资料(标识, 会话 or {"chat_type": "user", "appid": 应用})
    关系 = 获取好友关系状态(标识, 应用)
    要查询 = not 仅补缺名 or (
        关系["friend_status"] == "active" and not (资料["nickname"] or 资料["nickname_blank"])
    )
    if 要查询 and _OPENID规则.fullmatch(标识) and re.fullmatch(r"[0-9]{4,32}", 应用):
        平台, 认证AppID = _获取消息操作平台(应用)
        通道 = 获取HTTP通道(平台) if 认证AppID == 应用 else None
        if 通道 is not None:
            try:
                数据库键, 好友 = _私聊资料身份(标识, 应用)
                原令牌 = 通道[1]._token
                原客户端 = _读取字段(平台, "client")

                def 资料身份有效() -> bool:
                    当前平台, 当前AppID = _获取消息操作平台(应用)
                    return (
                        当前平台 is 平台 and 当前AppID == 应用
                        and _读取字段(平台, "client") is 原客户端 and 获取QQ认证通道(原客户端) is 通道[1]
                        and 通道[1]._token is 原令牌
                        and _私聊资料身份(标识, 应用) == (数据库键, 好友)
                    )

                查询时间 = int(time.time())
                路由 = Route("GET", _用户资料端点, user_openid=标识)
                响应 = await _请求群资料GET(通道[1], 路由, 用户资料AppID=应用, 校验通道=资料身份有效)
                if 资料身份有效():
                    新资料 = dict(_读取私聊官方资料(标识, 应用))
                    用户名 = 响应.get("username")
                    昵称 = _有效用户昵称(用户名, 标识) if isinstance(用户名, str) else ""
                    空白 = _明确空白昵称(用户名)
                    if 昵称 or 空白:
                        新资料.update(nickname=昵称, nickname_blank=空白, nickname_ts=查询时间)
                    原头像 = 响应.get("avatar")
                    头像 = _规范QQ群作者头像(原头像) if isinstance(原头像, str) else ""
                    地址 = _解析网址(头像) if 头像 else None
                    if (地址 is not None and 地址.scheme == "https" and not 地址.fragment
                            and 地址.netloc in {"q.qlogo.cn", "thirdqq.qlogo.cn", "qlogo.cn"}):
                        新资料["avatar"] = 头像
                    if 新资料:
                        if len(_私聊官方资料缓存) >= 512 and (应用, 标识) not in _私聊官方资料缓存:
                            _私聊官方资料缓存.pop(next(iter(_私聊官方资料缓存)))
                        新资料.update(
                            expires_at=time.monotonic() + 300.0,
                            database_key=数据库键, friend_state=好友,
                        )
                        _私聊官方资料缓存[(应用, 标识)] = 新资料
                    if 好友.get("status") == "active" and (昵称 or 空白):
                        状态 = dict(好友关系缓存[(应用, 标识)])
                        状态["_profile_database_key"] = 数据库键
                        状态["profile_nickname"] = {
                            "nickname": 昵称, "nickname_blank": 空白, "nickname_ts": 查询时间,
                        }
                        if not _消息数据库已配置() or _排队消息持久化("friend_state", 状态) is not False:
                            好友关系缓存[(应用, 标识)] = 状态
            except _群资料查询冷却中:
                pass
            except Exception as 异常:
                logger.debug("QQ用户资料查询失败：error_type=%s", type(异常).__name__)
            会话 = _读取作用域会话缓存(标识, "user", 应用)
            资料 = _私聊联系人资料(标识, 会话 or {"chat_type": "user", "appid": 应用})
    return {"chat_id": 标识, "chat_type": "user", "appid": 应用, **资料,
            **获取好友关系状态(标识, 应用), "nickname_found": bool(资料["nickname"] or 资料["nickname_blank"])}


def _安排新好友资料查询(标识: str, 应用: str) -> None:
    键 = (应用, 标识)
    if not _消息数据库恢复接收启动 or 键 in _新好友资料任务 or len(_新好友资料任务) >= 8:
        return
    预期身份 = _私聊资料身份(标识, 应用)

    async def 查询并推送() -> None:
        if not _消息数据库恢复接收启动 or _私聊资料身份(标识, 应用) != 预期身份:
            return
        资料 = await 刷新私聊资料(标识, 应用, 仅补缺名=True)
        if (
            _消息数据库恢复接收启动 and _私聊资料身份(标识, 应用) == 预期身份
            and 资料["nickname_found"] and 资料["nickname_source"] == "profile"
        ):
            公开字段 = ("chat_id", "chat_type", "appid", "nickname", "nickname_blank",
                      "nickname_ts", "nickname_source", "avatar", "friend_checked_at")
            _投递网页消息事件({"type": "private_profile", "data": {字段: 资料[字段] for 字段 in 公开字段}})

    def 收尾(已完成: asyncio.Task[None]) -> None:
        if _新好友资料任务.get(键) is 已完成:
            _新好友资料任务.pop(键, None)
        if not 已完成.cancelled() and (异常 := 已完成.exception()) is not None:
            logger.debug("新好友资料查询失败：错误类型=%s", type(异常).__name__)

    任务 = asyncio.create_task(查询并推送(), name="新好友资料查询")
    _新好友资料任务[键] = 任务
    任务.add_done_callback(收尾)


def _聊天显示名(
    会话标识: str,
    会话: dict[str, Any],
    备注表: dict[str, Any] | None = None,
    *,
    联系人资料: dict[str, Any] | None = None,
) -> str:
    默认备注表 = 备注表 is None
    if 备注表 is None:
        备注表 = _读取元数据快照().get("remarks") or {}
    if not isinstance(备注表, dict):
        备注表 = {}
    类型 = str(会话.get("chat_type") or "group")
    appid = str(会话.get("appid") or "").strip()
    作用域键 = _会话作用域键(会话标识, 类型, appid)
    备注项 = (
        _读取会话元数据项(备注表, 会话标识, 类型, appid)
        if 默认备注表 else 备注表.get(作用域键, 备注表.get(会话标识))
    ) or {}
    备注 = str(备注项.get("remark") or "")
    if 备注:
        return 备注
    信息 = _读取群作用域信息(会话标识, appid) if 类型 == "group" else {}
    群名 = str(信息.get("group_name") or "")
    if 群名:
        return 群名
    if 类型 == "user":
        联系人 = 联系人资料 if 联系人资料 is not None else _私聊联系人资料(会话标识, 会话)
        if 联系人["nickname"]:
            return 联系人["nickname"]
        if 联系人["nickname_blank"]:
            return "\u00a0"
        return _私聊兜底昵称(会话标识)
    最近昵称 = str(会话.get("last_nickname") or "")
    # 群会话不把机器人和网页发送昵称当作群名退路，避免群名被"机器人"/"我"污染
    if 最近昵称 and 最近昵称 not in ("机器人", "我"):
        return 最近昵称
    return 会话标识


def _聊天群成员状态(会话标识: str, 类型: str, appid: str = "") -> dict[str, Any]:
    if str(类型 or "") != "group":
        return {"in_group": True, "membership_status": "active", "membership_checked_at": 0,
                **获取好友关系状态(会话标识, appid)}
    状态 = _读取群机器人状态(会话标识, appid)
    return {
        "in_group": 状态.get("status") != "removed",
        "membership_status": str(状态.get("status") or "unknown"),
        "membership_checked_at": int(状态.get("checked_at") or 0),
        "membership_revision": int(状态.get("revision") or 0),
        "membership_source": str(状态.get("source") or ""),
        "membership_dismiss": 状态.get("dismiss"),
    }


def _聊天已移除(聊天: dict[str, Any]) -> bool:
    """只按已归一化的好友关系或机器人群状态区分已移除会话。"""
    if str(聊天.get("chat_type") or "group") != "group":
        return str(聊天.get("friend_status") or "") == "removed"
    状态 = str(聊天.get("membership_status") or "").strip().lower()
    return 状态 == "removed"


def _会话列表头像(
    会话标识: str,
    类型: str,
    最后记录: dict[str, Any] | None = None,
    群信息: dict[str, Any] | None = None,
) -> str:
    """返回会话头像；群聊不能误用最后一条消息的成员头像。"""
    if str(类型 or "group").strip().lower() == "group":
        return _群资料头像(群信息) if isinstance(群信息, dict) else ""
    if isinstance(最后记录, dict):
        联系人 = _私聊联系人资料(会话标识)
        if 联系人["avatar"]:
            return 联系人["avatar"]
        记录标识 = str(最后记录.get("user_id") or "").strip()
        来源 = str(最后记录.get("source") or "").strip()
        if (
            记录标识 == str(会话标识 or "").strip()
            and not bool(最后记录.get("is_self"))
            and not 来源.startswith("bot_")
            and 来源 != "web_panel"
        ):
            地址 = str(最后记录.get("avatar") or 最后记录.get("avatar_url") or "").strip()
            if 地址.startswith(("https://", "http://")):
                return 地址
    return ""


def _旧会话元数据可复用(会话标识: str, 类型: str, appid: str) -> bool:
    """旧单键元数据只复用到已确认唯一、且机器人身份相同的会话。"""
    旧 = 消息缓存.get(会话标识) or {}
    if str(旧.get("chat_type") or "group") != 类型 or str(旧.get("appid") or "").strip() != str(appid or "").strip():
        return False
    return all(键 == (str(appid or "").strip(), 类型, 会话标识) for 键 in 作用域消息缓存 if 键[2] == 会话标识)


def _列表置顶位置(
    置顶顺序: dict[str, int], 作用域键: str, 应用: str, 类型: str, 标识: str,
) -> int | None:
    if 作用域键 in 置顶顺序:
        return 置顶顺序[作用域键]
    if 标识 in 置顶顺序 and _旧会话元数据可复用(标识, 类型, 应用):
        return 置顶顺序[标识]
    return None


def _快照分页来源(来源: dict, 置顶顺序: dict[str, int]):
    """索引与热点已经合并。按置顶、时间和身份取候选，暂不展开成员资料。"""
    from heapq import heapify, heappop

    堆 = []
    for 键, (索引, 会话, _, _) in 来源.items():
        应用, 类型, 标识 = 键
        位置 = None
        if 置顶顺序:
            位置 = _列表置顶位置(置顶顺序, _会话作用域键(标识, 类型, 应用), 应用, 类型, 标识)
        顺序 = 位置 if 位置 is not None else -max(int(索引.get("last_ts") or 0), int(会话.get("last_ts") or 0))
        堆.append((位置 is None, 顺序, 键))
    heapify(堆)
    while 堆:
        yield heappop(堆)[2]


def _首屏会话来源(
    appid: str, 每页: int, 置顶顺序: dict[str, int], 热点: list[tuple[str, dict[str, Any]]],
) -> tuple[list[dict[str, Any]], int] | None:
    """仅首屏快照可裁掉较旧索引。返回候选及确定不可能进入首屏的会话数。"""
    读取 = getattr(_消息存储, "读取会话首屏索引", None)
    if not callable(读取):
        return None
    # 包含所有热点，才能识别尚未入库的会话，并避免在总数中重复计数。
    补读 = {标识 for 标识, 会话 in 热点 if str(会话.get("appid") or "").strip() == appid}
    for 键 in 置顶顺序:
        if 键.startswith("["):
            try:
                作用域 = json.loads(键)
            except ValueError:
                作用域 = None
            if isinstance(作用域, list) and len(作用域) == 3 and isinstance(作用域[2], str):
                if 作用域[0] == appid:
                    补读.add(作用域[2])
                continue
        补读.add(键)
    上限 = 每页 * 2
    首屏 = 读取(appid, 上限, 补读)
    if 首屏 is None:
        return None
    候选, 总数 = 首屏
    省略 = 总数 - len(候选)
    if 省略 > 0:
        # 置顶和热点只会让已入选的会话提前。若最近两页中普通会话可能不足一页，
        # 必须读取完整索引，再将已移除会话排在所有普通会话之后。
        已移除 = sum(_聊天已移除({"chat_type": 项["chat_type"], **_聊天群成员状态(
            项["会话标识"], 项["chat_type"], appid,
        )}) for 项 in 候选)
        if 已移除 > 上限 - 每页:
            return None
    return 候选, 省略


def _生成会话列表预览(记录: dict[str, Any]) -> dict[str, Any]:
    """只保留会话列表所需的末条身份、昵称与预览文字，不缓存原始事件或完整媒体。"""
    _规范化聊天摘要(记录)
    预览 = {键: 记录[键] for 键 in (
        "appid", "chat_type", "_session", "id", "_history_db_id", "history_origin", "history_order",
        "ts", "message_id", "user_id", "is_self", "is_bot", "source", "nickname", "nickname_blank", "avatar",
    ) if 键 in 记录}
    文本 = 预览["_preview_text"] = _消息列表摘要(记录)
    if "<@" in 文本:
        提及 = _提取消息提及资料(_解析消息结构(记录.get("raw_message")))
        预览["_preview_mentions"] = {键: 提及[键] for 键 in _提及规则.findall(文本) if 键 in 提及}
    return 预览


def _数据库聚合聊天项(
    过滤: str, 搜索: str, 本地数据: dict[str, Any], 置顶顺序: dict[str, int],
    appid: str | None = None, 页码: int = 1, 每页: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """先合并精确作用域的索引和热点，再为入选会话补齐摘要。"""
    来源: dict[tuple[str, str, str], tuple[dict[str, Any], dict[str, Any], dict[str, Any], int]] = {}
    热点 = _遍历作用域会话缓存()
    省略 = 0
    if _消息存储 is not None:
        try:
            首屏 = None
            if 过滤 == "snapshot" and not 搜索 and 页码 == 1 and 每页 and appid:
                首屏 = _首屏会话来源(appid, 每页, 置顶顺序, 热点)
            if 首屏 is not None:
                骨架, 省略 = 首屏
            else:
                骨架 = _消息存储.聚合聊天列表(0, 类型过滤=过滤 if 过滤 in {"group", "user"} else "", appid=appid)
            for 项 in 骨架:
                标识, 类型, 应用 = str(项.get("会话标识") or ""), str(项.get("chat_type") or "group"), str(项.get("appid") or "").strip()
                if not 标识 or (appid is not None and 应用 != appid):
                    continue
                来源[(应用, 类型, 标识)] = (项, {}, {}, int(项.get("msg_count") or 0))
        except Exception as 异常:
            logger.debug("消息记录作用域索引读取失败：错误类型=%s", type(异常).__name__)
    for 标识, 会话 in 热点:
        类型, 应用 = str(会话.get("chat_type") or "group"), str(会话.get("appid") or "").strip()
        if appid is not None and 应用 != appid:
            continue
        键 = (应用, 类型, 标识)
        索引, _, _, 旧数量 = 来源.get(键, ({}, {}, {}, 0))
        消息 = 会话.get("messages") or []
        数量 = max(旧数量, int(会话.get("msg_count") or 0), 0)
        # 正常收发会维护计数，已覆盖缓存长度时只需倒查首条匹配记录。
        # 旧缓存计数不足时按原作用域逐条计数，不能用混合缓存长度补齐。
        需补计数 = 数量 < len(消息)
        匹配数, 热点最后 = 0, {}
        for 记录 in reversed(消息):
            if (not isinstance(记录, dict) or str(记录.get("appid") or "").strip() != 应用
                    or str(记录.get("chat_type") or 类型) != 类型):
                continue
            if not 匹配数:
                热点最后 = 记录
            if not 需补计数:
                break
            匹配数 += 1
        数量 = max(数量, 匹配数)
        # 群资料、失败查询及清理后的空热点副本不独立构成会话。
        if 数量 > 0:
            来源[键] = (索引, 会话, 热点最后, 数量)

    备注表 = 本地数据.get("remarks") or {}
    起点, 终点 = (页码 - 1) * 每页, 页码 * 每页
    快照分页 = 过滤 == "snapshot" and not 搜索 and 每页 > 0 and 终点 < len(来源)
    目标键 = _快照分页来源(来源, 置顶顺序) if 快照分页 else 来源
    普通数量 = 0
    候选 = []
    for 应用, 类型, 标识 in 目标键:
        索引, 会话, _, 数量 = 来源[(应用, 类型, 标识)]
        if 过滤 in {"group", "user"} and 类型 != 过滤:
            continue
        作用域键 = _会话作用域键(标识, 类型, 应用)
        备注项 = 备注表.get(作用域键) or {}
        if not 备注项 and 标识 in 备注表 and _旧会话元数据可复用(标识, 类型, 应用):
            备注项 = 备注表.get(标识) or {}
        备注 = str(备注项.get("remark") or "")
        if 过滤 == "remark" and not 备注:
            continue
        位置 = _列表置顶位置(置顶顺序, 作用域键, 应用, 类型, 标识)
        项 = {
            "chat_id": 标识, "chat_type": 类型, "appid": 应用, "msg_count": 数量,
            "last_ts": max(int(索引.get("last_ts") or 0), int(会话.get("last_ts") or 0)),
            "group_qq": str(备注项.get("group_qq") or ""), "remark": 备注,
            "pinned": 位置 is not None, "_pin_order": 位置 or 0, "_scope": 作用域键,
            **_聊天群成员状态(标识, 类型, 应用),
        }
        # 网页用一份快照切换四个标签。直接查询则在计数和分页前分开普通与已移除会话。
        if (过滤 != "snapshot" or 搜索) and _聊天已移除(项) != (过滤 == "removed"):
            continue
        候选.append(项)
        # 已移除项必须排到所有普通项之后。普通项不足一页时遍历到末尾，再统一排序补齐。
        if 快照分页 and not _聊天已移除(项):
            普通数量 += 1
            if 普通数量 == 终点:
                break

    总数 = (len(来源) if 快照分页 else len(候选)) + 省略
    # 首屏、翻页及全量刷新共用索引与热点的同一排序快照，不让摘要中的旧时间跨页移动会话。
    if not 搜索 and 每页 and 起点 >= 总数:
        return [], 总数
    if not 搜索 and 每页 and 终点 < 总数:
        from heapq import nsmallest

        候选 = nsmallest(终点, 候选, key=_聊天列表排序键)[起点:]
    else:
        候选.sort(key=_聊天列表排序键)
        if not 搜索 and 每页:
            候选 = 候选[起点:终点]
    摘要表 = {}
    if _消息存储 is not None:
        try:
            预览范围 = {}
            for 项 in 候选:
                键 = (项["appid"], 项["chat_type"], 项["chat_id"])
                索引 = 来源[键][0]
                预览范围[键] = (int(索引.get("last_id") or 0), int(索引.get("last_ts") or 0),
                              int(索引.get("msg_count") or 0))
            读取预览 = getattr(_消息存储, "批量读取会话预览", None)
            if 读取预览:
                摘要表 = 读取预览(预览范围, _生成会话列表预览)
            else:
                读取摘要 = getattr(_消息存储, "批量读取最后消息摘要", None) or _消息存储.批量读取最后消息
                摘要表 = 读取摘要([值[0] for 值 in 预览范围.values() if 值[0] > 0])
        except Exception as 异常:
            logger.debug("消息记录作用域摘要读取失败：错误类型=%s", type(异常).__name__)
    作用域列表 = tuple(项["_scope"] for 项 in 候选)
    未读表 = _读取全部持久化未读数(
        作用域列表 if len(候选) <= 100 else None, appid=appid or "",
    )
    本地未读 = _未读待写.批量读取未读(作用域列表)
    本次客户端: dict[str, Any] = {}
    聊天项 = []
    for 项 in 候选:
        应用, 类型, 标识 = 项["appid"], 项["chat_type"], 项["chat_id"]
        索引, 会话, 热点最后, _ = 来源[(应用, 类型, 标识)]
        最后 = dict(摘要表.get(int(索引.get("last_id") or 0)) or {})
        if 最后 and (str(最后.get("appid") or "").strip() != 应用 or str(最后.get("chat_type") or "group") != 类型
                   or str(最后.get("_session") or 标识) != 标识):
            # 只保留本作用域索引，拒绝错误摘要，不能因补查结果改变分页边界。
            最后 = {}
        if 最后 and "_preview_text" not in 最后:
            _规范化聊天摘要(最后)
        if 热点最后 and not _引用作用域匹配(热点最后, 标识, 类型, 应用):
            热点最后 = {}
        最后, 预览身份 = _会话列表预览(会话, 热点最后, 最后)
        备注 = 项["remark"]
        信息 = _读取群作用域信息(标识, 应用) if 类型 == "group" else {}
        if 类型 == "group":
            名称 = 备注 or str(信息.get("group_name") or 标识)
            头像 = _会话列表头像(标识, 类型, 最后, 信息)
            是管理员 = bool(信息["is_admin"]) if "is_admin" in 信息 else _群管理展示值(标识, 应用, 本次客户端)
        else:
            # 热点会话直接复用同一对象，避免联系人资料将同一组消息扫描两遍。
            联系人会话 = 会话 if 会话.get("messages") else {
                **会话, "chat_type": 类型, "appid": 应用, "messages": [最后] if 最后 else [],
            }
            联系人 = _私聊联系人资料(标识, 联系人会话)
            名称 = 备注 or _聊天显示名(标识, 联系人会话, {}, 联系人资料=联系人)
            头像 = str(联系人.get("avatar") or "")
        if 搜索 and not any(搜索 in str(值 or "").lower() for 值 in (
            标识, 名称, 备注, 信息.get("group_name"), 项["group_qq"] if 类型 == "group" else "",
        )):
            continue
        作用域键 = 项.pop("_scope")
        未读 = 本地未读.get(作用域键, max(int(会话.get("unread") or 0), int(未读表.get(作用域键) or 0)))
        正文 = 最后["_preview_text"] if "_preview_text" in 最后 else _消息列表摘要(最后)
        最后预览 = _替换消息提及名称(正文, 最后, 标识)
        聊天项.append({**项, "nickname": 名称,
                    "avatar": 头像 if 类型 == "user" else "", "group_avatar": 头像 if 类型 == "group" else "",
                    **({"nickname_blank": 联系人["nickname_blank"], "nickname_ts": 联系人["nickname_ts"],
                        "nickname_source": 联系人["nickname_source"]} if 类型 == "user" else {}),
                    "last_content": _限制聊天列表预览(最后预览), "last_time": _格式化时间戳(项["last_ts"]),
                    "last_message_id": _规范消息ID(最后.get("message_id")), **预览身份,
                    "unread": max(0, int(未读 or 0)),
                    "is_admin": 是管理员 if 类型 == "group" else False,
                    "group_name": str(信息.get("group_name") or ""), "group_info_updated_at": int(信息.get("updated_at") or 0),
                    "member_num": _规范群成员人数(信息.get("member_num")) or _规范群成员人数(信息.get("group_member_num"))})
    # 搜索依赖联系人名称，补齐名称后才能确定总数和分页范围。
    if 搜索:
        总数 = len(聊天项)
        if 每页:
            聊天项 = 聊天项[起点:终点]
    # 分页后仅补未解析的群提及。原始标签留给前端，以便收到成员资料时更新同一条预览。
    待查 = {}
    for 项 in 聊天项:
        if 项["chat_type"] != "group" or not 项["appid"] or _聊天已移除(项):
            continue
        for 标识 in _提及规则.findall(项["last_content"]):
            待查[(项["appid"], 项["chat_id"], 标识)] = 项
            if len(待查) >= 32:
                break
        if len(待查) >= 32:
            break
    for 键, 昵称 in _批量补查群提及昵称(list(待查)).items():
        待查[键].setdefault("mention_profiles", {})[键[2]] = {"nickname": 昵称, "appid": 键[0]}
    return 聊天项, 总数


def _聊天列表排序键(项: dict[str, Any]) -> tuple:
    return (_聊天已移除(项), not 项["pinned"], 项["_pin_order"] if 项["pinned"] else -项["last_ts"],
            项["appid"], 项["chat_type"], 项["chat_id"])


def 获取聊天列表(
    过滤: str = "all", 搜索: str = "", 页码: int = 1, 每页: int = 50,
    appid: str | None = None,
) -> dict[str, Any]:
    过滤, 搜索 = str(过滤 or "all").strip(), str(搜索 or "").strip().lower()
    appid = str(appid).strip() if appid is not None else None
    try:
        页码, 每页 = max(1, int(页码)), int(每页)
        每页 = 0 if 每页 <= 0 else min(100, 每页)
    except (TypeError, ValueError):
        页码, 每页 = 1, 50
    本地数据 = _读取元数据快照()
    置顶顺序 = {str(项): i for i, 项 in enumerate(本地数据.get("pinned") or [])}
    返回, 总数 = _数据库聚合聊天项(过滤, 搜索, 本地数据, 置顶顺序, appid, 页码, 每页)
    for 项 in 返回:
        项.pop("_pin_order", None)
    return {"chats": 返回, "total": 总数, "page": 页码, "page_size": 每页, "has_more": 每页 > 0 and 页码 * 每页 < 总数, "appid": appid or ""}


def _历史分页顺序(项: dict[str, Any]) -> tuple[bool, int]:
    # 数字页以连续主键划界，未落库页以同一进程的接收顺序划界。展示时间不参与裁页。
    主键 = _历史数据库序号(项)
    return not 主键, 主键 or _整数时间戳(项.get("history_order"))


def _合并历史热点页(
    数据库页: list[dict[str, Any]], 热点记录: list[dict[str, Any]],
    数据库有更多: bool, before_ts: int,
) -> list[dict[str, Any]]:
    """仅将页内副本和待写记录并入当前页，避免旧热点挤走迟到的大主键。"""
    主键集 = {_历史数据库序号(项) for 项 in 数据库页}
    消息ID集 = {_规范消息ID(项.get("message_id")) for 项 in 数据库页}
    消息ID集.discard("")
    首个顺序 = min((项["history_order"] for 项 in 数据库页
        if 项.get("history_origin") == _聊天记录接收来源
        and _历史接收标记(项.get("history_origin"), 项.get("history_order"))), default=0)
    合并 = list(数据库页)
    for 项 in 热点记录:
        if before_ts and _整数时间戳(项.get("ts")) >= before_ts:
            continue
        主键 = _历史数据库序号(项)
        if 主键 and 主键 not in 主键集:
            continue
        if 数据库有更多 and not 主键 and _规范消息ID(项.get("message_id")) not in 消息ID集:
            # 写入队列与缓存共用接收标记，前一页的同进程缓存没有数据库主键。
            # 页内同标记及同消息 ID 的记录仍保留，用于补齐回显和撤回等状态。
            标记 = _历史接收标记(项.get("history_origin"), 项.get("history_order"))
            if 标记 and 标记[0] == _聊天记录接收来源 and 标记[1] < 首个顺序:
                continue
        合并.append(_快速规范化历史消息(项))
    结果 = _去重消息列表(合并)
    结果.sort(key=_历史分页顺序)
    return 结果


def _读取历史热点(
    会话标识: str, 类型: str, appid: str, before_id: int = 0,
    before_origin: str = "", before_order: int = 0,
) -> list[dict[str, Any]]:
    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    if (会话.get("chat_type") != 类型 or str(会话.get("appid") or "").strip() != appid
            or str(会话.get("chat_id") or 会话标识).strip() != 会话标识):
        return []
    return [
        项 for 项 in list(会话.get("messages") or [])
        if _引用作用域匹配(项, 会话标识, 类型, appid)
        and (not before_id or 0 < _历史数据库序号(项) < before_id)
        and (not before_origin or 项.get("history_origin") != before_origin
             or _整数时间戳(项.get("history_order")) < before_order)
    ]


def _数据库历史消息(
    会话标识: str, 类型: str, before_date: str, limit: int, before_id: int = 0, appid: str = "",
    before_origin: str = "", before_order: int = 0,
) -> dict[str, Any] | None:
    """对齐 ElainaBot：从 MySQL 分页读取会话历史；不可用时返回 None 由调用方回退内存。

    等价于 ElainaBot 的 _query_chat_messages_sync（按 id 倒序分页）。
    优先使用 before_id，避免历史记录中的旧时区文本影响分页。
    """
    if _消息存储 is None:
        return None
    try:
        before_ts = 0 if before_id else int(_转数字时间戳(before_date) or 0)
        行列表 = _消息存储.分页读取历史(
            会话标识,
            before_id=max(0, int(before_id or 0)),
            上限=limit,
            before_ts=before_ts,
            返回额外=True,
            会话类型=类型,
            appid=appid,
            before_origin=before_origin, before_order=before_order,
        )
        if not 行列表:
            return None
        数据库有更多 = len(行列表) > limit
        if 数据库有更多:
            # 查询多取一条只用于判断分页，不把探测行返回给网页。
            行列表 = 行列表[:limit]
        原始会话消息: list[dict[str, Any]] = [
            _快速规范化历史消息(x) for x in reversed(行列表)
        ]
        热点记录 = _读取历史热点(会话标识, 类型, appid, before_id, before_origin, before_order)
        返回消息 = _合并历史热点页(原始会话消息, 热点记录, 数据库有更多, before_ts)
        有更多 = 数据库有更多 or len(返回消息) > limit
        返回消息 = 返回消息[-limit:]
        _补齐群成员系统消息昵称(返回消息)
        最后消息 = 返回消息[-1] if 返回消息 else {}
        引用映射 = _构造引用映射(
            会话标识, 类型, appid, 返回消息,
        )
        内存会话 = _读取作用域会话缓存(会话标识, 类型, appid)
        轻量会话 = {
            "chat_type": 类型,
            "last_nickname": str(最后消息.get("nickname") or 内存会话.get("last_nickname") or ""),
            "appid": appid,
            "messages": 返回消息,
        }
        显示名 = _聊天显示名(会话标识, 轻量会话)
        for 历史项 in 返回消息:
            if isinstance(历史项, dict) and 历史项.get("raw_message"):
                历史项["raw_message"] = _序列化原始消息(历史项.get("raw_message"), 3000)
            if isinstance(历史项, dict) and 历史项.get("content"):
                历史项["content"] = _表情标签规则.sub(lambda 匹配: _解码表情文本(匹配.group(0)), str(历史项.get("content") or ""))
        return {
            "messages": 返回消息,
            "chat_id": 会话标识, "chat_type": 类型, "appid": appid,
            "last_msg_id": str(最后消息.get("message_id") or ""),
            "oldest_date": str(返回消息[0].get("timestamp") or "") if 返回消息 else "",
            "has_more": 有更多,
            "chat_name": 显示名,
            "group_info": 获取缓存的群信息(会话标识, appid),
            "is_admin": bool(群机器人是否管理员(会话标识, appid)) if 类型 == "group" else False,
            "member_profiles": _获取消息相关成员资料(会话标识, 返回消息, 补查群应用=appid if 类型 == "group" else ""),
            "references": 引用映射,
            **(获取好友关系状态(会话标识, 轻量会话["appid"]) if 类型 == "user" else {}),
        }
    except Exception as exc:
        logger.debug("消息记录数据库历史读取失败，回退内存：错误类型=%s", type(exc).__name__)
        return None


def _读取撤回历史窗口(
    会话标识: str, 类型: str, appid: str, limit: int, 会话: dict[str, Any],
    before_id: int, after_id: int, before_message_id: str, after_message_id: str,
) -> dict[str, Any] | None:
    # 先筛热点记录与数据库，再合并分页。无数据库主键的热点消息排在持久记录之后。
    数字ID = _历史数据库序号

    def 游标顺序(项: dict[str, Any]) -> tuple[bool, int, tuple[int, bool, int]]:
        序号 = 数字ID(项)
        return not 序号, 序号, _历史消息排序键(项)

    def 消息编号(项: dict[str, Any]) -> str:
        return _规范消息ID(项.get("message_id"))

    def 属于会话的撤回消息(项: dict[str, Any]) -> bool:
        return (
            _引用作用域匹配(项, 会话标识, 类型, appid)
            and 项.get("recalled") in (True, 1, "1", "true", "True")
            and not 是本地系统消息(项.get("message_id"), 项.get("source"))
        )

    热点 = [
        dict(项) for 项 in list(会话.get("messages") or [])[-每会话缓存消息数:]
        if 属于会话的撤回消息(项)
    ]
    热点.sort(key=游标顺序)
    内存游标 = before_message_id or after_message_id
    仅内存 = False
    排除编号: set[str] = set()
    反向有热点 = False
    if 内存游标:
        位置列表 = [序号 for 序号, 项 in enumerate(热点) if 消息编号(项) == 内存游标]
        if len(位置列表) != 1:
            return None
        位置 = 位置列表[0]
        目标ID = 数字ID(热点[位置])
        if 目标ID:
            if before_message_id:
                before_id = 目标ID
            else:
                after_id = 目标ID
        elif before_message_id:
            排除编号 = {消息编号(项) for 项 in 热点[位置:]}
            反向有热点 = True
            热点 = 热点[:位置]
        else:
            仅内存 = True
            反向有热点 = True
            热点 = 热点[位置 + 1:]

    if before_id:
        反向有热点 = any(数字ID(项) == 0 or 数字ID(项) >= before_id for 项 in 热点)
        热点 = [项 for 项 in 热点 if 0 < 数字ID(项) < before_id]
    elif after_id:
        反向有热点 = any(0 < 数字ID(项) <= after_id for 项 in 热点)
        热点 = [项 for 项 in 热点 if 数字ID(项) == 0 or 数字ID(项) > after_id]

    读取 = getattr(_消息存储, "读取引用定位窗口", None)
    库页 = (
        读取(会话标识, 类型, appid, limit, "", before_id, after_id, 仅撤回=True)
        if not 仅内存 and callable(读取) else None
    ) or {}
    库记录 = [
        项 for 项 in 库页.get("messages") or []
        if 属于会话的撤回消息(项) and 消息编号(项) not in 排除编号
    ]
    合并 = _去重消息列表(库记录 + 热点)
    合并.sort(key=游标顺序)
    向后 = bool(after_id or after_message_id)
    更多 = len(合并) > limit
    页 = 合并[:limit] if 向后 else 合并[-limit:]
    return {
        "messages": 页,
        "has_more": bool(库页.get("has_more") or (反向有热点 if 向后 else 更多)),
        "has_newer": bool(库页.get("has_newer") or (更多 if 向后 else 反向有热点)),
    }


def 获取引用定位历史(
    会话标识: str, 类型: str, appid: str, limit: int = 100,
    引用标识: str = "", before_id: int = 0, after_id: int = 0,
    before_message_id: str = "", after_message_id: str = "", *, 仅撤回: bool = False,
) -> dict[str, Any] | None:
    """按游标读取独立历史窗口，也用于引用跳转与撤回消息筛选。"""
    会话标识, 类型, appid = str(会话标识 or "").strip(), str(类型 or "").strip(), str(appid or "").strip()
    limit = max(1, min(100, int(limit)))
    内存游标 = before_message_id or after_message_id
    游标个数 = sum(map(bool, (引用标识, before_id, after_id, before_message_id, after_message_id)))
    if (
        not 会话标识 or 类型 not in {"group", "user"}
        or (仅撤回 and (引用标识 or not appid or 游标个数 > 1))
        or (not 仅撤回 and 游标个数 != 1)
        or (内存游标 and not appid)
    ):
        raise ValueError("invalid history window")
    数字ID = _历史数据库序号

    读取 = getattr(_消息存储, "读取引用定位窗口", None)
    窗口 = (
        读取(会话标识, 类型, appid, limit, 引用标识, before_id, after_id)
        if not 仅撤回 and not 内存游标 and callable(读取) else None
    )
    if 窗口 and 窗口.get("failure") == "conflict":
        return None
    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    缓存作用域匹配 = str(会话.get("chat_type") or "") == 类型 and str(会话.get("appid") or "").strip() == appid
    if 仅撤回:
        窗口 = _读取撤回历史窗口(
            会话标识, 类型, appid, limit, 会话 if 缓存作用域匹配 else {},
            before_id, after_id, before_message_id, after_message_id,
        )
        if 窗口 is None:
            return None
    elif 内存游标:
        if not 缓存作用域匹配:
            return None
        缓存消息 = [
            项 for 项 in list(会话.get("messages") or [])[-每会话缓存消息数:]
            if _引用作用域匹配(项, 会话标识, 类型, appid)
        ]
        缓存消息.sort(key=_历史消息排序键)
        匹配位置 = [
            位置 for 位置, 项 in enumerate(缓存消息)
            if _规范消息ID(项.get("message_id")) == 内存游标
        ]
        if len(匹配位置) != 1:
            return None
        锚点 = 匹配位置[0]
        if before_message_id:
            起点, 终点 = max(0, 锚点 - limit), 锚点
        else:
            起点, 终点 = 锚点 + 1, min(len(缓存消息), 锚点 + 1 + limit)
        窗口 = {
            "messages": 缓存消息[起点:终点],
            "has_more": 起点 > 0, "has_newer": 终点 < len(缓存消息),
        }
    elif 窗口 is None or (引用标识 and not 窗口.get("found")):
        # 未落库的新消息只在本会话热点缓存精确查找，不逐页扫描持久化历史。
        缓存消息 = [
            dict(项) for 项 in list(会话.get("messages") or [])
            if _引用作用域匹配(项, 会话标识, 类型, appid)
        ] if 缓存作用域匹配 else []
        for 项 in 缓存消息:
            _补充记录引用索引(项)
        缓存有连续游标 = bool(缓存消息) and all(数字ID(项) for 项 in 缓存消息)
        缓存消息.sort(key=数字ID if 缓存有连续游标 else _历史消息排序键)
        if 引用标识:
            候选 = [项 for 项 in 缓存消息 if 引用标识 in {项.get("message_id"), 项.get("refidx")}]
            身份 = {项.get("message_id") or 项.get("refidx") for 项 in 候选}
            if len(身份) != 1:
                return None
            目标 = 候选[-1]
            位置 = 缓存消息.index(目标)
            起点 = max(0, 位置 - min(limit // 2, limit - 1))
            消息列表 = 缓存消息[起点:起点 + limit]
        else:
            目标 = {}
            消息列表 = [
                项 for 项 in 缓存消息
                if (before_id and 0 < 数字ID(项) < before_id)
                or (after_id and 数字ID(项) > after_id)
            ]
            消息列表 = 消息列表[:limit] if after_id else 消息列表[-limit:]
        最旧ID = min((数字ID(项) for 项 in 消息列表), default=after_id or before_id)
        最新ID = max((数字ID(项) for 项 in 消息列表), default=after_id or before_id)
        窗口 = {
            "messages": 消息列表,
            "has_more": 缓存有连续游标 and any(数字ID(项) < 最旧ID for 项 in 缓存消息),
            "has_newer": 缓存有连续游标 and any(数字ID(项) > 最新ID for 项 in 缓存消息),
            "located_message_id": str(目标.get("message_id") or ""),
            "located_refidx": str(目标.get("refidx") or ""),
        }
    返回消息 = _去重消息列表([
        _快速规范化历史消息(项, 允许成员缓存=缓存作用域匹配) for 项 in 窗口.get("messages") or []
        if _引用作用域匹配(项, 会话标识, 类型, appid)
    ])
    返回消息.sort(key=_历史消息排序键)
    if 缓存作用域匹配:
        _补齐群成员系统消息昵称(返回消息)
    引用映射 = _构造引用映射(会话标识, 类型, appid, 返回消息, 允许成员缓存=缓存作用域匹配)
    for 项 in 返回消息:
        if 项.get("raw_message"):
            项["raw_message"] = _序列化原始消息(项["raw_message"], 3000)
        if 项.get("content"):
            项["content"] = _表情标签规则.sub(lambda 匹配: _解码表情文本(匹配.group(0)), str(项["content"]))
    资料 = _获取消息相关成员资料(会话标识, 返回消息, 补查群应用=appid if 类型 == "group" else "") if 缓存作用域匹配 else {}
    群资料 = 获取缓存的群信息(会话标识, appid) if 类型 == "group" and 缓存作用域匹配 else {}
    游标消息 = (窗口.get("messages") or []) if 仅撤回 else 返回消息
    最旧, 最新 = (游标消息[0], 游标消息[-1]) if 游标消息 else ({}, {})

    return {
        "messages": 返回消息, "references": 引用映射, "member_profiles": 资料,
        "last_msg_id": str(最新.get("message_id") or ""),
        "oldest_date": str(最旧.get("timestamp") or ""),
        "oldest_id": 数字ID(最旧) if 仅撤回 else min((数字ID(项) for 项 in 返回消息 if 数字ID(项)), default=0),
        "newest_id": 数字ID(最新) if 仅撤回 else max((数字ID(项) for 项 in 返回消息), default=0),
        **({
            "oldest_message_id": str(最旧.get("message_id") or ""),
            "newest_message_id": str(最新.get("message_id") or ""),
        } if 内存游标 or 仅撤回 else {}),
        **({"recalled_only": True} if 仅撤回 else {}),
        "has_more": bool(窗口.get("has_more")), "has_newer": bool(窗口.get("has_newer")),
        "located_message_id": str(窗口.get("located_message_id") or ""),
        "located_refidx": str(窗口.get("located_refidx") or ""),
        "history_window": True, "chat_id": 会话标识, "chat_type": 类型, "appid": appid,
        "group_info": 群资料,
        "is_admin": bool(群机器人是否管理员(会话标识, appid)) if 类型 == "group" and 缓存作用域匹配 else False,
    }


def 获取消息历史(
    会话标识: str,
    类型: str = "group",
    before_date: str = "",
    limit: int = 100,
    before_id: int = 0,
    appid: str = "",
    before_origin: str = "",
    before_order: int = 0,
) -> dict[str, Any] | None:
    会话标识 = str(会话标识 or "").strip()
    appid = str(appid or "").strip()
    if before_origin != "" or before_order != 0:
        标记 = _历史接收标记(before_origin, before_order)
        if (not 标记 or before_date or before_id or not 会话标识 or len(会话标识) > 128
                or not re.fullmatch(r"[0-9]{4,32}", appid) or 类型 not in ("group", "user")):
            return None
        热点锚点 = [
            项 for 项 in _读取历史热点(会话标识, 类型, appid)
            if 项.get("_session") == 会话标识 and 项.get("chat_type") == 类型
            and _历史接收标记(项.get("history_origin"), 项.get("history_order")) == 标记
        ]
        if len(热点锚点) > 1:
            return None
        锚点 = 热点锚点[0] if 热点锚点 else {}
        库ID = 0
        if _消息存储 is not None:
            库ID = _消息存储.读取历史锚点(
                会话标识, 类型, appid, before_origin, before_order, _规范消息ID(锚点.get("message_id")),
            )
        if 库ID is None or _历史数据库序号(锚点) not in (0, 库ID):
            return None
        if 库ID:
            # 等待翻页时已经写入，改用真实主键，不能使用进程内的临时发送序号。
            before_id, before_origin, before_order = 库ID, "", 0
        elif before_origin != _聊天记录接收来源 or not 锚点:
            return None
    try:
        limit = max(1, min(100, int(limit)))
    except (TypeError, ValueError):
        limit = 100
    if 类型 == "group" and _群信息需要刷新(_读取群作用域信息(会话标识, appid)):
        # 历史请求只负责排队一次后台资料刷新，响应仍先返回消息内容。
        # 会话列表不会触发官方群接口，避免刷新页面反复消耗 30 QPM 配额。
        标记群信息待刷新(会话标识, appid)
    # 对齐 ElainaBot：MySQL 分页查询优先，不可用时回退内存缓存
    if 类型 in ("group", "user"):
        数据库结果 = _数据库历史消息(
            会话标识, 类型, before_date, limit, before_id, appid, before_origin, before_order,
        )
        if 数据库结果 is not None:
            return 数据库结果
    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    if not 会话:
        return {
            "messages": [],
            "chat_id": 会话标识, "chat_type": 类型, "appid": appid,
            "last_msg_id": "",
            "oldest_date": "",
            "has_more": False,
            "chat_name": _聊天显示名(会话标识, {"chat_type": 类型, "appid": appid}),
            "group_info": 获取缓存的群信息(会话标识, appid),
            "is_admin": bool(群机器人是否管理员(会话标识, appid)) if 类型 == "group" else False,
        }
    before_id = max(0, _整数时间戳(before_id))
    消息列表 = _读取历史热点(会话标识, 类型, appid, before_id, before_origin, before_order)
    会话消息 = _去重消息列表([_快速规范化历史消息(m) for m in 消息列表])
    会话消息.sort(key=_历史分页顺序)
    if not before_id and before_date:
        before_date = str(before_date or "").strip()
        before_ts = int(_转数字时间戳(before_date) or 0)
        if before_ts:
            会话消息 = [m for m in 会话消息 if int(m.get("ts") or 0) < before_ts]
    原始数量 = len(会话消息)
    返回消息 = 会话消息[-limit:]
    _补齐群成员系统消息昵称(返回消息)
    最后消息 = 会话消息[-1] if 会话消息 else {}
    引用映射 = _构造引用映射(
        会话标识, 类型, appid, 返回消息,
    )
    for 历史项 in 返回消息:
        if isinstance(历史项, dict) and 历史项.get("raw_message"):
            历史项["raw_message"] = _序列化原始消息(历史项.get("raw_message"), 3000)
        if isinstance(历史项, dict) and 历史项.get("content"):
            历史项["content"] = _表情标签规则.sub(lambda 匹配: _解码表情文本(匹配.group(0)), str(历史项.get("content") or ""))
    return {
        "messages": 返回消息,
        "chat_id": 会话标识, "chat_type": 类型, "appid": appid,
        "last_msg_id": str(最后消息.get("message_id") or ""),
        "oldest_date": str(返回消息[0].get("timestamp") or "") if 返回消息 else "",
        "has_more": 原始数量 > limit or (bool(before_id) and 原始数量 >= limit),
        "chat_name": _聊天显示名(会话标识, 会话),
        "group_info": 获取缓存的群信息(会话标识, appid),
        "is_admin": bool(群机器人是否管理员(会话标识, appid)) if 类型 == "group" else False,
        "member_profiles": _获取消息相关成员资料(会话标识, 返回消息, 补查群应用=appid if 类型 == "group" else ""),
        "references": 引用映射,
        **(获取好友关系状态(会话标识, str(会话.get("appid") or "")) if 类型 == "user" else {}),
    }


def _构造群角色结果(会话标识: str, 状态: dict[str, Any], appid: str = "") -> dict[str, Any]:
    成员表: dict[str, dict[str, Any]] = {}
    for 成员标识, 资料 in (成员资料缓存.get(会话标识) or {}).items():
        if appid and str(资料.get("appid") or "").strip() != appid:
            continue
        成员表[成员标识] = {
            "nickname": 资料.get("nickname") or "",
            "is_bot": 资料.get("is_bot") if isinstance(资料.get("is_bot"), bool) else None,
            "role": _规范QQ群成员角色(资料.get("member_role")),
            "appid": appid, "group_id": 会话标识,
        }
    return {
        "roles": 成员表,
        **_群机器人展示字段(状态),
        "bot_in_group": 状态.get("status") == "active" if 状态.get("status") in {"active", "removed"} else None,
        "membership_status": str(状态.get("status") or "unknown"),
        "membership_checked_at": int(状态.get("checked_at") or 0),
        "membership_revision": int(状态.get("revision") or 0),
        "membership_source": str(状态.get("source") or ""),
        "membership_dismiss": 状态.get("dismiss"),
    }


def 获取网页群角色快照(会话标识: str, appid: str = "") -> tuple[dict[str, Any], bool]:
    """复制同 AppID 的角色资料，未查询的角色保持 unknown 而不推断普通成员。"""
    会话标识, appid = _网页群状态作用域(会话标识, appid)
    if not 群会话允许查询资料(会话标识, appid):
        return {"chat_id": 会话标识, "chat_type": "group", "appid": appid,
                "available": False, "has_data": False, "bot_is_admin": None,
                "bot_in_group": None, "bot_role": "", "membership_status": "unknown",
                "pending": False, "refreshing": False, "status": "unavailable"}, False
    状态 = _读取群机器人状态(会话标识, appid)
    if str(状态.get("appid") or "").strip() != appid:
        状态 = {}
    有资料 = 状态.get("status") == "removed" or (
        状态.get("status") == "active" and 状态.get("member_role") in {"owner", "admin", "member"}
    )
    检查时间 = int(状态.get("checked_at") or 0)
    下次刷新 = 检查时间 + 群机器人状态缓存有效期秒 if 有资料 else 0
    需刷新 = 下次刷新 <= time.time()
    结果 = _构造群角色结果(会话标识, 状态, appid)
    结果.update({
        "chat_id": 会话标识, "chat_type": "group", "appid": appid,
        "available": 有资料, "has_data": 有资料, "cached": 有资料,
        "pending": not 有资料, "stale": 有资料 and 需刷新, "refreshing": False,
        "next_refresh_at": 下次刷新,
        "status": "stale" if 有资料 and 需刷新 else "ready" if 有资料 else "pending",
    })
    if not 有资料:
        结果.update({"bot_is_admin": None, "bot_in_group": None, "bot_role": "", "membership_status": "unknown"})
    return 结果, 需刷新


async def 获取群角色(会话标识: str, appid: str = "", 强制: bool = False) -> dict[str, Any]:
    """查询机器人在群状态与成员角色缓存，保留默认等待语义。"""
    appid = _获取群信息appid(会话标识, appid)
    状态 = await _查询群机器人状态(会话标识, appid, 强制=强制)
    结果 = _构造群角色结果(会话标识, 状态, appid)
    if 会话标识 and 群会话允许查询资料(会话标识, appid) and 群资料通道可用(appid):
        信息 = _读取群作用域信息(会话标识, appid)
        信息["is_admin"] = 结果["bot_is_admin"]
        _写入群作用域信息(会话标识, 信息, appid)
    return 结果


# ---------------------------------------------------------------------------
# 发送消息
# ---------------------------------------------------------------------------

def _规范化发送方式(方式: str) -> str:
    方式 = str(方式 or "default").strip()
    if 方式 in ("default", "passive", "active", "custom_msg_id", "custom_event_id"):
        return 方式
    return "default"


def _规范化消息类型(类型: str) -> str:
    类型 = str(类型 or "text").strip()
    if 类型 in ("text", "markdown", "media", "ark", "card"):
        return 类型
    return "text"


def _构造ARK数据(模板ID: str, 字段: dict[str, Any], 列表行: str) -> list[dict[str, Any]]:
    模板ID = str(模板ID or "24").strip()
    kv: list[dict[str, Any]] = []
    if 模板ID == "24":
        for 键 in ("#DESC#", "#PROMPT#", "#TITLE#", "#METADESC#", "#IMG#", "#LINK#", "#SUBTITLE#"):
            值 = str((字段 or {}).get(键) or "").strip()
            if 值:
                kv.append({"key": 键, "value": 值})
    elif 模板ID == "37":
        for 键 in ("#PROMPT#", "#METATITLE#", "#METASUBTITLE#", "#METACOVER#", "#METAURL#"):
            值 = str((字段 or {}).get(键) or "").strip()
            if 值:
                kv.append({"key": 键, "value": 值})
    else:  # 23 链接列表
        描述 = str((字段 or {}).get("#DESC#") or "").strip()
        提示 = str((字段 or {}).get("#PROMPT#") or "").strip()
        if 描述:
            kv.append({"key": "#DESC#", "value": 描述})
        if 提示:
            kv.append({"key": "#PROMPT#", "value": 提示})
        列表: list[dict[str, Any]] = []
        for 行 in str(列表行 or "").splitlines():
            行 = 行.strip()
            if not 行:
                continue
            部分 = 行.split("|", 1)
            if len(部分) == 2 and 部分[0].strip() and 部分[1].strip():
                列表.append(
                    {
                        "obj_kv": [
                            {"key": "desc", "value": 部分[0].strip()},
                            {"key": "link", "value": 部分[1].strip()},
                        ]
                    }
                )
        if 列表:
            kv.append({"key": "#LIST#", "obj": 列表})
    return kv


class _QQ媒体请求错误(RuntimeError):
    def __init__(self, stage: str, value: Any):
        self.stage = stage
        fields = 提取QQ官方错误字段(value)
        self.status = fields["http_status"]
        self.code = fields["code"]
        self.err_code = fields["err_code"]
        self.description = 获取QQ官方异常说明(value, stage)
        super().__init__(self.description)


async def _请求QQ官方媒体(
    http: Any, route: Any, stage: str, *, json: dict[str, Any], 校验身份: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """按实际端点解释错误，SDK 自动重试不参与上传确认。"""
    try:
        return await 单次上传QQ媒体(http, route, json, 校验身份=校验身份)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        error = _QQ媒体请求错误(stage, exc)
        logger.warning(
            "QQ官方媒体请求失败：stage=%s, http_status=%s, code=%s, err_code=%s, reason=%s",
            stage, error.status, error.code, error.err_code, error.description,
        )
        raise error from None


_QQ内联上传上限 = 5 * 1024 * 1024


async def _上传媒体(
    _http: Any,
    会话标识: str,
    类型: str,
    文件路径: str = "",
    文件URL: str = "",
    文件类型: int = 1,
    文件字节: bytes | None = None,
    文件名: str = "",
    *, 校验身份: Callable[[], bool] | None = None,
) -> str:
    """按 QQ 官方富媒体协议上传并返回 file_info。"""
    try:
        文件类型 = int(文件类型 or 4)
    except (TypeError, ValueError):
        文件类型 = 4
    if 文件类型 not in {1, 2, 3, 4}:
        文件类型 = 4
    地址 = str(文件路径 or "").strip()
    远程 = str(文件URL or "").strip()
    默认文件名 = {1: "image.png", 2: "video.mp4", 3: "audio.silk", 4: "attachment.bin"}[文件类型]
    文件名 = str(文件名 or "").strip()
    if 地址 and not 文件名:
        文件名 = Path(地址).name
    文件名 = re.sub(r"[\x00-\x1f\x7f\\/]", "_", 文件名)[:160].strip() or 默认文件名

    if 文件字节 is None and 地址:
        try:
            文件大小, _ = await _等待媒体文件线程(_核对媒体文件, Path(地址))
            if 文件大小 <= 0:
                return ""
            if 文件大小 > _QQ内联上传上限:
                return await _上传媒体分片(_http, 会话标识, 类型, 文件类型, 文件名, 文件路径=地址, 校验身份=校验身份)
            def 读取小文件() -> bytes:
                with Path(地址).open("rb") as 文件:
                    return 文件.read(_QQ内联上传上限 + 1)
            文件字节 = await _等待媒体文件线程(读取小文件)
            if len(文件字节) > _QQ内联上传上限:
                return await _上传媒体分片(_http, 会话标识, 类型, 文件类型, 文件名, 文件路径=地址, 校验身份=校验身份)
        except OSError:
            return ""
    if 文件字节 is not None:
        if len(文件字节) <= 0:
            return ""
        if len(文件字节) <= _QQ内联上传上限:
            return await _上传媒体单请求(
                _http,
                会话标识,
                类型,
                文件类型,
                文件名,
                文件字节,
                校验身份=校验身份,
            )
        return await _上传媒体分片(
            _http,
            会话标识,
            类型,
            文件类型,
            文件名,
            文件字节,
            校验身份=校验身份,
        )
    if not (远程.startswith("http://") or 远程.startswith("https://")):
        return ""
    payload: dict[str, Any] = {
        "file_type": 文件类型,
        "url": 远程,
        "file_name": 文件名,
        "srv_send_msg": False,
    }
    if 类型 == "user":
        route = Route("POST", "/v2/users/{openid}/files", openid=会话标识)
    else:
        route = Route(
            "POST",
            "/v2/groups/{group_openid}/files",
            group_openid=会话标识,
        )
    结果 = await _请求QQ官方媒体(
        _http, route, "user_files" if 类型 == "user" else "group_files", json=payload, 校验身份=校验身份,
    )
    return 结果["file_info"]


async def _上传媒体单请求(
    _http: Any,
    会话标识: str,
    类型: str,
    文件类型: int,
    文件名: str,
    文件字节: bytes,
    *, 校验身份: Callable[[], bool] | None = None,
) -> str:
    """按 QQ 官方适配器的小文件流程上传 file_data。"""
    payload: dict[str, Any] = {
        "file_data": base64.b64encode(文件字节).decode("ascii"),
        "file_type": 文件类型,
        "file_name": 文件名,
        "srv_send_msg": False,
    }
    if 类型 == "user":
        route = Route("POST", "/v2/users/{openid}/files", openid=会话标识)
    else:
        route = Route(
            "POST",
            "/v2/groups/{group_openid}/files",
            group_openid=会话标识,
        )
    结果 = await _请求QQ官方媒体(
        _http, route, "user_files" if 类型 == "user" else "group_files", json=payload, 校验身份=校验身份,
    )
    return 结果["file_info"]


def _核对媒体文件(路径: Path) -> tuple[int, str]:
    import stat

    状态 = 路径.stat()
    if not stat.S_ISREG(状态.st_mode):
        return 0, ""
    return 状态.st_size, str(路径.absolute())


async def _等待媒体文件线程(函数: Any, *参数: Any) -> Any:
    """取消也等待实际文件操作收尾，避免清理仍在读取的发送源。"""
    任务 = asyncio.create_task(asyncio.to_thread(函数, *参数))
    try:
        return await asyncio.shield(任务)
    except asyncio.CancelledError:
        while not 任务.done():
            try:
                await asyncio.shield(任务)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not 任务.cancelled():
            任务.exception()
        raise


def _解析QQ上传分片(预上传: dict[str, Any], 文件大小: int) -> list[tuple[int, int, int, Any]]:
    """在 PUT 前核对完整覆盖范围。确认沿用平台序号，文件偏移始终从零算起。"""
    from yarl import URL

    def 整数(值: Any) -> int:
        if type(值) is int or (isinstance(值, str) and re.fullmatch(r"[0-9]{1,16}", 值)):
            return int(值)
        raise ValueError("分片数字无效")

    try:
        块大小 = 整数(预上传.get("block_size", 5 * 1024 * 1024))
        列表 = 预上传.get("parts")
        if (块大小 <= 0 or not isinstance(列表, list) or not 列表
                or len(列表) != (文件大小 + 块大小 - 1) // 块大小):
            return []
        索引 = {}
        for 项 in 列表:
            if not isinstance(项, dict):
                return []
            序号 = 整数(项.get("index", 项.get("part_index")))
            if 序号 in 索引 or ("part_index" in 项 and 整数(项["part_index"]) != 序号):
                return []
            索引[序号] = 项
        首号 = min(索引)
        if 首号 not in (0, 1):
            return []
        结果 = []
        for 偏移 in range(len(列表)):
            序号 = 首号 + 偏移
            项 = 索引[序号]
            起点 = 偏移 * 块大小
            长度 = min(文件大小 - 起点, 块大小)
            if 整数(项.get("block_size", 块大小)) not in (块大小, 长度):
                return []
            地址 = 项.get("presigned_url") or 项.get("url")
            if not isinstance(地址, str) or not 地址 or any(ord(c) <= 32 for c in 地址):
                return []
            目标 = URL(地址, encoded=True)
            if 目标.scheme != "https" or not 目标.host or 目标.user is not None or 目标.fragment:
                return []
            结果.append((序号, 起点, 长度, 目标))
        return 结果
    except (ValueError, KeyError, TypeError, OverflowError):
        return []


async def _上传媒体分片(
    _http: Any,
    会话标识: str,
    类型: str,
    文件类型: int,
    文件名: str,
    文件字节: bytes | None = None,
    *, 文件路径: str = "", 校验身份: Callable[[], bool] | None = None,
) -> str:
    """执行官方 upload_prepare、分片 PUT、part_finish 和合并流程。"""
    if ClientSession is None or ClientTimeout is None:
        return ""
    块字节数 = 1024 * 1024
    源路径 = Path(文件路径) if 文件路径 else None
    初始状态 = None

    def 文件状态(文件: Any) -> tuple[int, int, int, int]:
        状态 = os.fstat(文件.fileno())
        return 状态.st_dev, 状态.st_ino, 状态.st_size, 状态.st_mtime_ns

    def 摘要() -> tuple[int, str, str, str, Any]:
        MD5, SHA1, 前十MD5 = hashlib.md5(), hashlib.sha1(), hashlib.md5()
        大小 = 0
        def 加入(块: Any) -> None:
            nonlocal 大小
            MD5.update(块)
            SHA1.update(块)
            if 大小 < 10002432:
                前十MD5.update(块[:max(0, 10002432 - 大小)])
            大小 += len(块)
        if 源路径 is not None:
            with 源路径.open("rb") as 文件:
                状态 = 文件状态(文件)
                while 块 := 文件.read(块字节数):
                    加入(块)
                if 文件状态(文件) != 状态 or 大小 != 状态[2]:
                    raise RuntimeError("媒体文件已变化")
        else:
            状态 = None
            if 文件字节 is None:
                raise RuntimeError("媒体数据无效")
            视图 = memoryview(文件字节)
            for 偏移 in range(0, len(视图), 块字节数):
                加入(视图[偏移:偏移 + 块字节数])
        if 大小 <= 0:
            raise RuntimeError("媒体数据无效")
        return 大小, MD5.hexdigest(), SHA1.hexdigest(), 前十MD5.hexdigest(), 状态

    文件大小, 文件MD5, 文件SHA1, 前十MBMD5, 初始状态 = await _等待媒体文件线程(摘要)

    def 读取范围(起点: int, 长度: int) -> bytes:
        with 源路径.open("rb") as 文件:
            if 文件状态(文件) != 初始状态:
                raise RuntimeError("媒体文件已变化")
            文件.seek(起点)
            数据 = 文件.read(长度)
            if len(数据) != 长度 or 文件状态(文件) != 初始状态:
                raise RuntimeError("媒体文件已变化")
            return 数据

    async def 分片数据流(起点: int, 长度: int):
        for 偏移 in range(0, 长度, 块字节数):
            本次长度 = min(块字节数, 长度 - 偏移)
            if 源路径 is not None:
                yield await _等待媒体文件线程(读取范围, 起点 + 偏移, 本次长度)
            else:
                yield memoryview(文件字节)[起点 + 偏移:起点 + 偏移 + 本次长度]

    def 分片摘要(起点: int, 长度: int) -> str:
        MD5 = hashlib.md5()
        if 源路径 is not None:
            with 源路径.open("rb") as 文件:
                if 文件状态(文件) != 初始状态:
                    raise RuntimeError("媒体文件已变化")
                文件.seek(起点)
                余量 = 长度
                while 余量:
                    块 = 文件.read(min(块字节数, 余量))
                    if not 块:
                        raise RuntimeError("媒体文件已变化")
                    MD5.update(块)
                    余量 -= len(块)
                if 文件状态(文件) != 初始状态:
                    raise RuntimeError("媒体文件已变化")
        else:
            视图 = memoryview(文件字节)
            for 偏移 in range(0, 长度, 块字节数):
                MD5.update(视图[起点 + 偏移:起点 + min(长度, 偏移 + 块字节数)])
        return MD5.hexdigest()
    if 类型 == "user":
        预上传路由 = Route("POST", "/v2/users/{user_id}/upload_prepare", user_id=会话标识)
        分片完成路由模板 = "/v2/users/{user_id}/upload_part_finish"
        合并路由 = Route("POST", "/v2/users/{openid}/files", openid=会话标识)
        路由参数名 = "user_id"
    else:
        预上传路由 = Route("POST", "/v2/groups/{group_id}/upload_prepare", group_id=会话标识)
        分片完成路由模板 = "/v2/groups/{group_id}/upload_part_finish"
        合并路由 = Route("POST", "/v2/groups/{group_openid}/files", group_openid=会话标识)
        路由参数名 = "group_id"
    预上传 = await _请求QQ官方媒体(
        _http, 预上传路由, "user_upload_prepare" if 类型 == "user" else "group_upload_prepare",
        校验身份=校验身份,
        json={
            "file_type": 文件类型,
            "file_size": str(文件大小),
            "file_name": 文件名,
            "md5": 文件MD5,
            "sha1": 文件SHA1,
            "md5_10m": 前十MBMD5,
        },
    )
    上传ID = 预上传.get("upload_id")
    分片列表 = _解析QQ上传分片(预上传, 文件大小)
    if not isinstance(上传ID, str) or not 上传ID.strip() or not 分片列表:
        return ""
    配置 = 预上传.get("upload_config") if isinstance(预上传.get("upload_config"), dict) else {}
    try:
        并发数 = max(1, min(4, int(配置.get("concurrency") or 1)))
    except (TypeError, ValueError):
        并发数 = 1

    async def 上传一个分片(客户端: Any, 分片: tuple[int, int, int, Any]) -> None:
        分片序号, 起点, 长度, 预签名地址 = 分片
        分片MD5 = await _等待媒体文件线程(分片摘要, 起点, 长度)
        for 次数 in range(3):
            if 校验身份 is not None and not 校验身份():
                raise RuntimeError("QQ 上传身份已变更")
            try:
                async with 客户端.put(
                    预签名地址, data=分片数据流(起点, 长度),
                    headers={"Content-Length": str(长度)}, allow_redirects=False,
                ) as 响应:
                    if not 200 <= 响应.status < 300:
                        raise RuntimeError(f"分片上传 HTTP {响应.status}")
                await _请求QQ官方媒体(
                    _http, Route(
                        "POST",
                        分片完成路由模板,
                        **{路由参数名: 会话标识},
                    ),
                    "user_upload_part_finish" if 类型 == "user" else "group_upload_part_finish",
                    校验身份=校验身份,
                    json={
                        "upload_id": 上传ID,
                        "part_index": 分片序号,
                        "block_size": str(长度),
                        "md5": 分片MD5,
                    },
                )
                return
            except _QQ媒体请求错误:
                # 完成确认请求无论已知拒绝还是结果未知，均不跟随 PUT 自动重放。
                raise
            except Exception:
                if 次数 >= 2:
                    raise
                await asyncio.sleep(1 + 次数)

    信号量 = asyncio.Semaphore(并发数)

    async def 限制上传(客户端: Any, 分片: tuple[int, int, int, Any]) -> None:
        async with 信号量:
            await 上传一个分片(客户端, 分片)

    async with ClientSession(
        timeout=ClientTimeout(total=300, connect=20, sock_read=300),
        trust_env=False, cookie_jar=aiohttp.DummyCookieJar(),
    ) as 客户端:
        if hasattr(客户端, "_retry_connection"):
            客户端._retry_connection = False
        任务列表 = [asyncio.create_task(限制上传(客户端, 分片)) for 分片 in 分片列表]
        try:
            await asyncio.gather(*任务列表)
        finally:
            for 任务 in 任务列表:
                if not 任务.done():
                    任务.cancel()
            await asyncio.gather(*任务列表, return_exceptions=True)
    合并 = await _请求QQ官方媒体(
        _http, 合并路由, "user_files" if 类型 == "user" else "group_files",
        校验身份=校验身份,
        json={
            "file_type": 文件类型,
            "file_name": 文件名,
            "upload_id": 上传ID,
            "srv_send_msg": False,
        },
    )
    return 合并["file_info"]


def _规范化公网图片地址(地址: Any) -> str:
    """接受公开 HTTP(S) 图片地址或已验证的 QQ 官方图片素材引用。"""
    文本 = str(地址 or "").strip()
    if re.fullmatch(r"qqbot-media://image/v1/[A-Za-z0-9._~%+=/-]+", 文本):
        return 文本
    try:
        解析结果 = _解析网址(文本)
    except ValueError:
        return ""
    if 解析结果.scheme.lower() not in {"http", "https"} or not 解析结果.netloc:
        return ""
    return 文本


def _构造Markdown图文内容(
    内容: Any,
    图片地址: Any,
    图片前文本: Any = "",
    图片后文本: Any = "",
    图片占位标记: Any = "\ufffc",
    图片宽度: int = 640,
    图片高度: int = 480,
) -> str:
    """按 QQ 官方 Markdown 图片语法拼接一条图文消息。"""
    文本 = str(内容 or "").strip()
    地址 = _规范化公网图片地址(图片地址)
    前文本 = str(图片前文本 or "").strip()
    后文本 = str(图片后文本 or "").strip()
    占位标记 = str(图片占位标记 or "\ufffc")
    拆分前文, 拆分后文, 已拆分 = _拆分图片两侧文字(文本, 占位标记)
    if 已拆分:
        if not 前文本:
            前文本 = 拆分前文
        if not 后文本:
            后文本 = 拆分后文
        文本 = f"{拆分前文}{拆分后文}".strip()
    if (前文本 or 后文本) and 地址:
        编码地址 = _网址编码(地址, safe=":/?#[]@!$&'*+,;=%~._-")
        图片标记 = f"![图片 #{图片宽度}px #{图片高度}px]({编码地址})"
        return "\n\n".join(值 for 值 in (前文本, 图片标记, 后文本) if 值)
    if 地址 and not 文本:
        编码地址 = _网址编码(地址, safe=":/?#[]@!$&'*+,;=%~._-")
        return f"![图片 #{图片宽度}px #{图片高度}px]({编码地址})"
    if not 地址:
        return ""
    编码地址 = _网址编码(地址, safe=":/?#[]@!$&'*+,;=%~._-")
    return f"{文本}\n\n![图片 #{图片宽度}px #{图片高度}px]({编码地址})"


def _规范全体成员提及(文本: Any) -> str:
    return re.sub(r"<qqbot-at-everyone\s*/\s*>", "<qqbot-at-everyone />", str(文本 or "").replace("<@all>", "<qqbot-at-everyone />"))


async def 发送消息(
    会话标识: str,
    类型: str,
    内容: str,
    appid: str = "",
    *,
    会话类型: str = "",
    消息ID: str = "",
    发送方式: str = "default",
    自定义ID: str = "",
    引用消息ID: str = "",
    引用消息REFIDX: str = "",
    图片路径: str = "",
    图片文件名: str = "",
    图片数据: str = "",
    图片URL: str = "",
    图片前文本: str = "",
    图片后文本: str = "",
    图片占位标记: str = "\ufffc",
    媒体路径: str = "",
    媒体URL: str = "",
    媒体数据: str = "",
    媒体文件名: str = "",
    媒体内容类型: str = "",
    媒体文件类型: int = 1,
    媒体文本: str = "",
    浏览器媒体键: str = "",
    ARK模板ID: str = "",
    ARK字段: dict[str, Any] | None = None,
    ARK列表: str = "",
    卡片字段: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """发送一条 QQ 官方消息，返回 {ok, message_id, message}。"""
    会话标识 = str(会话标识 or "").strip()
    类型 = _规范化消息类型(类型)
    发送方式 = _规范化发送方式(发送方式)
    内容 = str(内容 or "").strip()
    会话类型 = str(会话类型 or "group").strip().lower()
    if 会话类型 not in {"group", "user"}:
        return {"ok": False, "message": "会话参数无效"}
    平台实例, appid = _获取消息操作平台(appid)
    权限会话类型 = 会话类型
    if 会话类型 == "group" and _读取群机器人状态(会话标识, appid).get("status") == "removed":
        return {"ok": False, "message": "发送失败：机器人已移出该群"}
    通道 = 获取HTTP通道(平台实例)
    if 通道 is None:
        return {"ok": False, "message": "QQ官方平台未加载"}
    _, _http = 通道
    原客户端 = _读取字段(平台实例, "client")
    原令牌 = _http._token
    数据库键 = _群成员状态上下文()[1]
    清理代次 = _会话清理代次(会话标识, appid, 会话类型)

    def 发送身份有效() -> bool:
        当前平台, 当前AppID = _获取消息操作平台(appid)
        return (
            当前平台 is 平台实例 and 当前AppID == appid
            and _读取字段(平台实例, "client") is 原客户端 and 获取QQ认证通道(原客户端) is _http
            and _http._token is 原令牌 and _群成员状态上下文()[1] == 数据库键
            and _会话清理代次(会话标识, appid, 会话类型) == 清理代次
        )

    有全体提及 = any("<qqbot-at-everyone />" in _规范全体成员提及(值) for 值 in (内容, 图片前文本, 图片后文本))
    if 有全体提及:
        if 会话类型 != "group":
            return {"ok": False, "message": "全体成员提及仅支持群聊"}
        if 类型 not in ("text", "markdown"):
            return {"ok": False, "message": "请使用文字或图文消息提及全体成员"}
        类型 = "markdown"
        内容 = _规范全体成员提及(内容)
        图片前文本 = _规范全体成员提及(图片前文本)
        图片后文本 = _规范全体成员提及(图片后文本)
    # 控制台仅选取近期消息 ID，不据本地选取窗口推断平台的实际回复期限。
    本地最近时间 = 获取本地最近消息时效(会话标识, 会话类型, appid)
    近期消息ID = ""
    if 本地最近时间 and int(time.time()) - 本地最近时间 <= 100:
        近期消息ID = 获取本地最近消息ID(会话标识, 会话类型, appid)
    if 发送方式 == "active":
        被动ID = ""
    elif 发送方式 == "custom_msg_id":
        被动ID = 自定义ID
    elif 发送方式 == "custom_event_id":
        被动ID = ""
    elif 发送方式 == "passive":
        被动ID = 近期消息ID or ""
    else:
        # 默认先用近期消息 ID，没有可用消息时再检查主动推送权限。
        被动ID = 近期消息ID or ""
    事件ID = 自定义ID if 发送方式 == "custom_event_id" else ""
    实际使用主动消息 = not 被动ID and not 事件ID

    def 群主动消息受限提示(允许: bool | None) -> str:
        if 允许 is False:
            return "无法主动发言，请核对机器人是否在群内以及群主动发言开关"
        return "暂时无法确认群主动发言权限，请刷新群信息"

    if 实际使用主动消息:
        if 权限会话类型 == "group":
            查询权限 = await 查询群主动消息权限(会话标识, appid)
            if 查询权限 is not True:
                return {"ok": False, "message": 群主动消息受限提示(查询权限)}
        elif 主动消息是否允许(会话标识, 权限会话类型, appid) is False:
            return {"ok": False, "message": "发送失败：主动消息权限未开启"}
    消息体: dict[str, Any] = {
        "msg_type": 0,
        "content": 内容,
        "msg_seq": random.randint(1, 10000),
    }
    if 被动ID:
        消息体["msg_id"] = 被动ID
    if 事件ID:
        消息体["event_id"] = 事件ID
    if 引用消息ID:
        引用消息ID = _规范消息ID(引用消息ID)
        引用映射 = await asyncio.to_thread(
            _构造引用映射, 会话标识, 会话类型, appid,
            [{"reference_id": 引用消息ID, "_session": 会话标识, "chat_type": 会话类型, "appid": appid}],
        )
        被引用摘要 = 引用映射.get(引用消息ID) or {}
        # REFIDX 必须来自当前会话、消息类型及应用的记录，不按其它会话或客户端提示猜测。
        引用目标 = str(被引用摘要.get("refidx") or "").strip() or 引用消息ID
        消息体["message_reference"] = {"message_id": 引用目标, "ignore_get_message_error": True}

    图片公开地址 = _规范化公网图片地址(图片URL)
    图片前文本 = str(图片前文本 or "").strip()
    图片后文本 = str(图片后文本 or "").strip()
    图片文件名 = str(图片文件名 or "").strip()
    图片字节: bytes | None = None
    图片路径来源 = ""
    if 图片路径:
        图片路径值 = Path(str(图片路径).strip())
        try:
            文件大小, 图片路径来源 = await _等待媒体文件线程(_核对媒体文件, 图片路径值)
        except OSError:
            return {"ok": False, "message": "图片数据无效"}
        if 文件大小 <= 0:
            return {"ok": False, "message": "图片数据无效"}
        图片文件名 = 图片文件名 or 图片路径值.name or "image.png"
    if not 图片文件名:
        图片文件名 = "image.png"
    if 图片数据:
        图片数据 = str(图片数据 or "").strip()
        try:
            图片类型匹配 = re.match(r"^data:image/(png|jpe?g|gif|webp|bmp);base64,", 图片数据, re.IGNORECASE)
            if 图片类型匹配:
                扩展名 = 图片类型匹配.group(1).lower()
                图片文件名 = "image.jpg" if 扩展名 in {"jpg", "jpeg"} else f"image.{扩展名}"
            if 图片数据.startswith("data:") and "," in 图片数据:
                图片数据 = 图片数据.split(",", 1)[1]
            图片字节 = base64.b64decode(图片数据)
            if not 图片字节:
                return {"ok": False, "message": "图片数据无效"}
            图片路径来源 = ""
        except Exception:
            return {"ok": False, "message": "图片数据无效"}

    有本地图片 = bool(图片路径来源) or 图片字节 is not None
    媒体字节: bytes | None = None
    if 媒体数据:
        媒体原始数据 = str(媒体数据 or "").strip()
        try:
            if 媒体原始数据.startswith("data:") and "," in 媒体原始数据:
                媒体原始数据 = 媒体原始数据.split(",", 1)[1]
            媒体字节 = base64.b64decode(媒体原始数据, validate=True)
        except Exception:
            return {"ok": False, "message": "媒体数据无效"}
        if len(媒体字节) <= 0:
            return {"ok": False, "message": "媒体数据无效"}

    图片占位标记 = str(图片占位标记 or "\ufffc")
    富媒体文字内容 = _媒体文字去占位(内容, 图片占位标记)

    图片记录地址 = 图片公开地址
    媒体记录地址 = str(媒体URL or "").strip()
    Markdown图片地址 = 图片公开地址
    图片宽度, 图片高度 = 640, 480
    图床本地来源: dict[int, dict[str, Any]] = {}
    已上传图床结果: dict[int, dict[str, Any]] = {}
    if 有本地图片 and 类型 in ("text", "markdown"):
        QQ官方素材 = None
        try:
            from 功能文件.管理功能.基础功能.QQ官方 import QQ官方素材
            from 功能文件.管理功能.基础功能.媒体归档 import 自建图床
            from 功能文件.管理功能.基础功能.插件运行 import 机器人作用域

            素材原图 = 图片字节
            if 素材原图 is None and 图片路径来源:
                def _读取素材原图() -> bytes:
                    with Path(图片路径来源).open("rb") as 文件:
                        原始状态 = os.fstat(文件.fileno())
                        if not 0 < 原始状态.st_size <= QQ官方素材.图片大小上限:
                            return b""
                        数据 = 文件.read(QQ官方素材.图片大小上限 + 1)
                        当前状态 = os.fstat(文件.fileno())
                        if (原始状态.st_dev, 原始状态.st_ino, 原始状态.st_size, 原始状态.st_mtime_ns) != (
                            当前状态.st_dev, 当前状态.st_ino, 当前状态.st_size, 当前状态.st_mtime_ns
                        ) or len(数据) != 原始状态.st_size:
                            raise OSError("图片文件已变化")
                        return 数据

                素材原图 = await _等待媒体文件线程(_读取素材原图)
            if 素材原图 and len(素材原图) <= QQ官方素材.图片大小上限:
                if not 发送身份有效():
                    return {"ok": False, "message": "机器人或会话已变更，请重新选择"}
                try:
                    图片结果 = await QQ官方素材.获取Markdown图片(_http, appid, 素材原图)
                    Markdown图片地址 = 图片结果["url"]
                    图片宽度, 图片高度 = 图片结果["width"], 图片结果["height"]
                except asyncio.CancelledError:
                    raise
                except Exception as 素材异常:
                    if (isinstance(素材异常, QQ官方素材.QQ素材错误)
                            and 素材异常.unknown):
                        raise
                    素材字段 = 提取QQ官方错误字段(素材异常)
                    素材阶段 = 素材异常.stage if isinstance(素材异常, QQ官方素材.QQ素材错误) else "request"
                    logger.warning(
                        "QQ官方图片素材上传失败，回退自建图床：阶段=%s，HTTP状态=%s，code=%s，err_code=%s，原因=%s",
                        素材阶段, 素材字段["http_status"] or "none",
                        素材字段["code"] or "none", 素材字段["err_code"] or "none",
                        获取QQ官方异常说明(素材字段, "material_" + 素材阶段),
                    )
            if not Markdown图片地址:
                if not 发送身份有效():
                    return {"ok": False, "message": "机器人或会话已变更，请重新选择"}
                图片配置 = 机器人作用域.获取机器人配置(当前插件配置, appid)
                基础设置 = 图片配置.get("basic_settings", {}) if isinstance(图片配置, dict) else {}
                上传密码 = 基础设置.get("image_host_token", "") if isinstance(基础设置, dict) else ""
                if 图片路径来源:
                    图片结果 = await 自建图床.上传图片文件(图片路径来源, 上传密码, 文件名=图片文件名)
                else:
                    图片结果 = await 自建图床.上传图片(图片字节, 上传密码)
                Markdown图片地址 = 图片结果["url"]
                图片宽度, 图片高度 = 图片结果["width"], 图片结果["height"]
                已上传图床结果[0] = 图片结果
        except asyncio.CancelledError:
            raise
        except Exception as 素材异常:
            if QQ官方素材 is not None and isinstance(素材异常, QQ官方素材.QQ素材错误) and 素材异常.unknown:
                logger.warning(
                    "QQ官方图片素材结果待确认：阶段=%s，HTTP状态=%s，code=%s，err_code=%s，原因=%s",
                    素材异常.stage, 素材异常.status, 素材异常.code,
                    getattr(素材异常, "err_code", None), 素材异常.description,
                )
                return {"ok": False, "message": "图片上传结果未确认，请核对后再操作", "outcome_unknown": True}
            logger.warning(
                "图片上传流程失败：阶段=%s，HTTP状态=%s，错误类型=%s",
                getattr(素材异常, "stage", "request"), getattr(素材异常, "status", None) or "none",
                type(素材异常).__name__,
            )
            if getattr(素材异常, "stage", "") == "image_format":
                return {"ok": False, "message": "Markdown 图片仅支持 PNG、JPEG、GIF、WebP"}
            if getattr(素材异常, "stage", "") == "not_configured":
                return {"ok": False, "message": "请先在机器人基础设置中填写图床上传 Token"}
            return {"ok": False, "message": "图片上传失败，请稍后重试"}

    async def _保存本地发送媒体记录() -> None:
        """保留浏览器显示键，并在请求结束前交接独立归档来源。"""
        nonlocal 图片记录地址, 媒体记录地址, 图床本地来源
        if not 图床本地来源 and not 已上传图床结果:
            来源: dict[str, Any] = {}
            if 有本地图片:
                来源 = {"original_name": 图片文件名, "media_kind": "image", "content_type": "image"}
                来源["path" if 图片路径来源 else "data"] = 图片路径来源 or 图片字节
            elif 媒体字节 is not None or 媒体路径:
                来源 = {"original_name": str(媒体文件名 or ""), "content_type": str(媒体内容类型 or ""),
                      "media_kind": {2: "video", 3: "audio"}.get(int(媒体文件类型 or 4), "file")}
                来源["data" if 媒体字节 is not None else "path"] = 媒体字节 if 媒体字节 is not None else str(媒体路径)
            if 来源:
                图床本地来源 = await _准备图床本地来源({0: 来源})
        地址 = str(浏览器媒体键 or "").strip()
        if not re.fullmatch(
            r"/api/message/browser-media/[A-Za-z0-9_-]{16,96}\.[A-Za-z0-9]{1,8}",
            地址,
        ):
            return
        if 有本地图片:
            图片记录地址 = 地址
        elif 媒体字节 is not None and not 媒体记录地址:
            媒体记录地址 = 地址

    def _图片媒体记录() -> dict[str, Any]:
        原始文本 = str(内容 or "")
        拆分前文, 拆分后文, 已拆分 = _拆分图片两侧文字(
            原始文本,
            图片占位标记,
        )
        展示文本 = _媒体文字去占位(原始文本, 图片占位标记)
        前文本 = str(图片前文本 or "").strip()
        后文本 = str(图片后文本 or "").strip()
        if 已拆分:
            if not 前文本:
                前文本 = 拆分前文
            if not 后文本:
                后文本 = 拆分后文
        媒体记录: dict[str, Any] = {
            "type": "图片",
            "src": 图片记录地址,
            "name": 图片文件名,
            "text": 展示文本,
        }
        if 前文本 or 后文本:
            媒体记录["before_text"] = 前文本
            媒体记录["after_text"] = 后文本
        return 媒体记录

    def _普通媒体记录() -> dict[str, Any]:
        try:
            类型编号 = int(媒体文件类型 or 4)
        except (TypeError, ValueError):
            类型编号 = 4
        类型名称 = {2: "视频", 3: "语音", 4: "文件"}.get(类型编号, "文件")
        媒体地址 = str(媒体记录地址 or "").strip()
        if not (
            媒体地址.startswith(("http://", "https://"))
            or 媒体地址.startswith("/api/message/local-media/")
            or 媒体地址.startswith("/api/message/browser-media/")
        ):
            媒体地址 = ""
        return {
            "type": 类型名称,
            "src": 媒体地址,
            "name": str(媒体文件名 or "").strip(),
            "content_type": str(媒体内容类型 or "").strip(),
            "text": _媒体文字去占位(内容, 图片占位标记),
        }

    # 本地图片先取得自建图床外链，网络图片保留传入的公开地址。
    图文内容 = (
        _构造Markdown图文内容(
            内容,
            Markdown图片地址,
            图片前文本,
            图片后文本,
            图片占位标记,
            图片宽度,
            图片高度,
        )
        if 类型 in ("text", "markdown")
        else ""
    )
    if 图文内容:
        消息体["msg_type"] = 2
        消息体.pop("content", None)
        消息体["markdown"] = {"content": 图文内容}
        if Markdown图片地址.startswith(("http://", "https://")):
            消息体["markdown"]["force_verify_image_resource"] = True
    else:
        # 没有公网图片地址时，下面改用官方富媒体消息。
        if (有本地图片 or 图片公开地址) and 类型 == "markdown":
            类型 = "text"
    if not 图文内容 and (有本地图片 or 图片公开地址):
        try:
            file_info = await _上传媒体(
                _http,
                会话标识,
                会话类型 or "group",
                文件路径=图片路径来源,
                文件URL=图片公开地址,
                文件类型=1,
                文件字节=图片字节,
                文件名=图片文件名,
                校验身份=发送身份有效,
            )
        except _QQ媒体请求错误 as 异常:
            return {"ok": False, "message": "上传失败：" + 异常.description}
        if not file_info:
            return {"ok": False, "message": "图片上传失败"}
        消息体["msg_type"] = 7
        # QQ 官方富媒体消息允许同时携带 content，保持图片和文字在同一条消息。
        if 内容:
            消息体["content"] = 富媒体文字内容
        else:
            消息体.pop("content", None)
        消息体["media"] = {"file_info": file_info}

    if not 图文内容 and 类型 == "markdown":
        消息体["msg_type"] = 2
        消息体.pop("content", None)
        消息体["markdown"] = {"content": 内容}
    elif 类型 == "media":
        file_info = ""
        if 媒体路径 or 媒体URL or 媒体字节 is not None:
            try:
                file_info = await _上传媒体(
                    _http,
                    会话标识,
                    会话类型 or "group",
                    媒体路径,
                    媒体URL,
                    int(媒体文件类型 or 1),
                    媒体字节,
                    媒体文件名,
                    校验身份=发送身份有效,
                )
            except _QQ媒体请求错误 as 异常:
                return {"ok": False, "message": "上传失败：" + 异常.description}
        if not file_info:
            return {"ok": False, "message": "媒体上传失败"}
        消息体["msg_type"] = 7
        if 内容:
            消息体["content"] = 富媒体文字内容
        else:
            消息体.pop("content", None)
        消息体["media"] = {"file_info": file_info}
    elif 类型 == "ark":
        kv = _构造ARK数据(ARK模板ID, ARK字段 or {}, ARK列表)
        if not kv:
            return {"ok": False, "message": "请至少填写一个 ARK 字段"}
        消息体["msg_type"] = 3
        消息体.pop("content", None)
        消息体["ark"] = {"template_id": int(str(ARK模板ID or "24").strip() or 24), "kv": kv}
    elif 类型 == "card":
        卡片 = 卡片字段 or {}
        标题 = str(卡片.get("title") or "").strip()
        if not 标题:
            return {"ok": False, "message": "请填写卡片标题"}
        消息体["msg_type"] = 4
        消息体.pop("content", None)
        embed: dict[str, Any] = {
            "title": 标题,
            "desc": str(卡片.get("description") or "").strip(),
            "prompt": str(卡片.get("description") or "").strip(),
        }
        if str(卡片.get("pic_url") or "").strip():
            embed["image"] = str(卡片.get("pic_url") or "").strip()
        if str(卡片.get("url") or "").strip():
            embed["url"] = str(卡片.get("url") or "").strip()
        消息体["embed"] = embed

    if not 会话类型:
        会话缓存 = _读取作用域会话缓存(会话标识, 会话类型, appid)
        会话类型 = str(会话缓存.get("chat_type") or "group")
    发送群状态代次 = 群机器人状态代次.get(_群作用域缓存键(会话标识, appid), 0)

    async def 保存已确认发送(结果: dict[str, Any]) -> dict[str, Any]:
        响应ID = 结果["id"]
        if not 发送身份有效():
            return {"ok": True, "message_id": 响应ID}
        await _保存本地发送媒体记录()
        if not 发送身份有效():
            _清理图床本地来源(图床本地来源)
            return {"ok": True, "message_id": 响应ID}
        展示内容 = str(内容 or "").replace(图片占位标记, "").strip() if 图文内容 else 内容
        if 消息体.get("msg_type") == 7 and (有本地图片 or 图片公开地址):
            清理文本 = str(内容 or "").replace(图片占位标记, "").strip()
            展示内容 = "[图片]" if not 清理文本 else "[图片] " + 清理文本
        if 类型 == "media":
            展示内容 = f"[{_普通媒体记录().get('type') or '文件'}]"
        elif 类型 == "ark":
            展示内容 = "[ARK卡片] " + 展示内容
        elif 类型 == "card":
            展示内容 = "[图文卡片] " + 展示内容
        媒体记录 = None
        if 图文内容:
            媒体记录 = _图片媒体记录()
        elif 消息体.get("msg_type") == 7 and (有本地图片 or 图片公开地址):
            媒体记录 = _图片媒体记录()
        elif 类型 == "media":
            媒体记录 = _普通媒体记录()
        记录 = 记录发送消息(
            会话标识,
            会话类型 or "group",
            展示内容 or "（空消息）",
            appid,
            消息ID=响应ID,
            自身REFIDX=_提取发送响应REFIDX(结果),
            引用ID=引用消息ID,
            媒体=媒体记录,
            发送时间=_提取发送响应时间(结果),
        )
        _安排图床消息归档(记录, 本地来源=图床本地来源, 已上传结果=已上传图床结果)
        return {"ok": True, "message_id": 响应ID, "message": _图床发送返回记录(记录)}

    def _发送中止结果(异常: Exception) -> dict[str, Any] | None:
        # 无成功消息 ID 时不记为已送达，已受理的回执也不显示重发入口。
        已受理 = 获取QQ已受理消息说明(提取QQ官方错误字段(异常))
        if 已受理:
            return {"ok": False, "message": 已受理, "outcome_unknown": True, "qq_receipt": True}
        if not 发送身份有效():
            return {"ok": False, "message": "机器人或会话已变更，请核对原会话", "outcome_unknown": QQ发送结果未知(异常)}
        移除状态 = (_处理群失效成员状态(会话标识, appid, 异常, 发送群状态代次)
                if 会话类型 == "group" else None)
        if 移除状态 is None:
            return None
        字段 = _提取群资料错误字段(异常)
        logger.warning(
            "消息记录群资源失效：stage=send, http_status=%s, code=%s, err_code=%s",
            字段["http_status"] or "unknown", 字段["code"], 字段["err_code"],
        )
        提示 = "发送失败：机器人已移出该群" if 移除状态.get("status") == "removed" else "发送失败：群资源暂不可用"
        return {"ok": False, "message": 提示}

    try:
        if 会话类型 == "user":
            route = Route("POST", "/v2/users/{openid}/messages", openid=会话标识)
        else:
            route = Route(
                "POST",
                "/v2/groups/{group_openid}/messages",
                group_openid=会话标识,
            )
        结果 = await 提交QQ消息(_http, route, 消息体, appid, 校验身份=发送身份有效)
        if 实际使用主动消息 and 发送身份有效():
            记录主动消息权限(会话标识, 权限会话类型, True, appid)
    except Exception as exc:
        中止结果 = _发送中止结果(exc)
        if 中止结果 is not None:
            return 中止结果
        if QQ发送结果未知(exc):
            return {"ok": False, "message": "发送结果暂不明确，请刷新确认，勿重复发送", "outcome_unknown": True}
        if 实际使用主动消息 and 主动消息无权限(exc):
            记录主动消息权限(会话标识, 权限会话类型, False, appid)
        错误字段 = {
            "http_status": getattr(exc, "status", None),
            "code": getattr(exc, "code", None),
            "err_code": getattr(exc, "err_code", None),
        }
        logger.warning(
            "消息记录发送失败：错误类型=%s，原因=%s，http_status=%s，code=%s，err_code=%s",
            type(exc).__name__, QQ消息错误分类(exc),
            错误字段["http_status"] if 错误字段["http_status"] is not None else "unknown",
            错误字段["code"] if 错误字段["code"] is not None else "unknown",
            错误字段["err_code"] if 错误字段["err_code"] is not None else "unknown",
        )
        当前发送异常 = exc
        if 被动ID and 发送方式 in {"default", "passive"} and (
            被动消息ID已过期(exc) or 被动回复ID无效(exc)
        ):
            # QQ 明确拒绝被动 msg_id 后才可尝试主动发送；未知结果不重放。
            消息体.pop("msg_id", None)
            if 权限会话类型 == "group":
                查询权限 = await 查询群主动消息权限(会话标识, appid)
                if 查询权限 is not True:
                    return {"ok": False, "message": 群主动消息受限提示(查询权限)}
            elif 主动消息是否允许(会话标识, 权限会话类型, appid) is False:
                return {"ok": False, "message": "发送失败：主动消息权限未开启"}
            try:
                结果 = await 提交QQ消息(_http, route, 消息体, appid, 校验身份=发送身份有效)
                if 发送身份有效():
                    记录主动消息权限(会话标识, 权限会话类型, True, appid)
            except Exception as 重试异常:
                中止结果 = _发送中止结果(重试异常)
                if 中止结果 is not None:
                    return 中止结果
                if QQ发送结果未知(重试异常):
                    return {"ok": False, "message": "发送结果暂不明确，请刷新确认，勿重复发送", "outcome_unknown": True}
                if 主动消息无权限(重试异常):
                    记录主动消息权限(会话标识, 权限会话类型, False, appid)
                当前发送异常 = 重试异常
                字段 = {
                    "http_status": getattr(重试异常, "status", None),
                    "code": getattr(重试异常, "code", None),
                    "err_code": getattr(重试异常, "err_code", None),
                }
                logger.warning(
                    "消息记录主动重试失败：错误类型=%s，原因=%s，http_status=%s，code=%s，err_code=%s",
                    type(重试异常).__name__, QQ消息错误分类(重试异常),
                    字段["http_status"] if 字段["http_status"] is not None else "unknown",
                    字段["code"] if 字段["code"] is not None else "unknown",
                    字段["err_code"] if 字段["err_code"] is not None else "unknown",
                )
            else:
                return await 保存已确认发送(结果)
        错误分类 = QQ消息错误分类(当前发送异常)
        结果未知 = QQ发送结果未知(当前发送异常)
        if 结果未知:
            return {"ok": False, "message": "发送结果暂不明确，请刷新确认，勿重复发送", "outcome_unknown": True}
        if 错误分类 == "reply_expired":
            return {"ok": False, "message": "原消息已过期，请在目标会话发送新消息后再回复", "outcome_unknown": False}
        return {
            "ok": False,
            "message": 获取QQ官方异常说明(
                当前发送异常, "user_messages" if 会话类型 == "user" else "group_messages",
            ),
            "outcome_unknown": False,
        }

    return await 保存已确认发送(结果)


async def _读取撤回操作记录(会话标识: str, 消息ID: str, appid: str, 类型: str) -> dict[str, Any] | None:
    数据库快照, 数据库键 = _群成员状态上下文()
    会话 = _读取作用域会话缓存(会话标识, 类型, appid)
    候选 = list(会话.get("messages") or [])
    读取 = getattr(_消息存储, "批量读取引用消息", None)
    if callable(读取) and _消息数据库已配置():
        候选.extend(await _异步执行消息记录同步(_消息存储.执行数据库配置快照操作, 数据库快照, partial(读取, 会话标识, [消息ID], 类型, appid)) or [])
    if _群成员状态上下文()[1] != 数据库键:
        return None
    匹配 = [项 for 项 in 候选 if isinstance(项, dict) and _引用作用域匹配(项, 会话标识, 类型, appid)
            and str(项.get("chat_id") or 会话标识) == 会话标识
            and _规范消息ID(项.get("message_id")) == 消息ID]
    if not 匹配 or len({(str(项.get("user_id") or ""), 项.get("is_self") is True) for 项 in 匹配}) != 1:
        return None
    if len(消息ID) == 128 and not (
        匹配[0].get("is_self") is True
        and (_会话作用域键(会话标识, 类型, appid), 消息ID) in 自己发送消息ID
    ):
        # 本次运行的自发消息有完整发送回执。旧库的 128 字符前缀不能直接用于撤回。
        if 类型 != "group" or _消息存储 is None or any(
            _消息存储.恢复群消息完整编号(消息ID, 项.get("raw_message"), 会话标识, 项.get("user_id"), appid) != 消息ID
            for 项 in 匹配
        ):
            return None
    return next((项 for 项 in 匹配 if 项.get("recalled") is True), 匹配[0])


def _撤回原始成员(记录: dict, 群: str, appid: str, 编号: str, 成员: str) -> bool:
    """只信任服务端保存的同一条 QQ 群事件，不读引用、正文或网页提交的角色。"""
    from 功能文件.管理功能.群聊功能 import 群管功能

    if 记录.get("is_bot") or _规范QQ群成员角色(记录.get("member_role")) in {"admin", "owner"}:
        raise 群管功能.QQ官方群操作错误("target_protected")
    if 记录.get("source") != "qq_official" or not _OPENID规则.fullmatch(成员):
        return False
    原文 = 记录.get("raw_message")
    if isinstance(原文, str):
        if len(原文) > 65536:
            return False
        try:
            原文 = json.loads(原文)
        except (ValueError, RecursionError):
            return False
    for _ in range(4):
        if not isinstance(原文, dict):
            break
        if any(str(原文.get(键, appid)) != appid for 键 in ("appid", "app_id")):
            raise 群管功能.QQ官方群操作错误("scope_mismatch")
        作者 = 原文.get("author")
        if isinstance(作者, dict) and 原文.get("group_openid"):
            if (原文["group_openid"] != 群 or 原文.get("group_id", 群) != 群
                    or 原文.get("id", 编号) != 编号 or 原文.get("message_id", 编号) != 编号
                    or 作者.get("member_openid", 成员) != 成员):
                raise 群管功能.QQ官方群操作错误("scope_mismatch")
            if 作者.get("bot") is True or 作者.get("is_you") is True or _规范QQ群成员角色(作者.get("member_role")) in {"admin", "owner"}:
                raise 群管功能.QQ官方群操作错误("target_protected")
            return ((原文.get("id") or 原文.get("message_id")) == 编号 and 作者.get("member_openid") == 成员
                    and 作者.get("member_role") == "member" and 作者.get("bot") is False)
        原文 = next((原文[k] for k in ("raw_data", "d", "data", "payload") if isinstance(原文.get(k), dict)), None)
    return False


async def 撤回消息(
    会话标识: str, 消息ID: str, appid: str = "", 类型: str = ""
) -> dict[str, Any]:
    会话标识 = str(会话标识 or "").strip()
    消息ID = str(消息ID or "").strip()
    会话类型 = str(类型 or "group").strip().lower()
    if (会话类型 not in {"group", "user"} or not _OPENID规则.fullmatch(会话标识)
            or not re.fullmatch(r"[!-~]{1,512}", 消息ID) or 消息ID in {".", ".."}):
        return {"ok": False, "message": "参数无效"}
    if 是本地系统消息(消息ID):
        return {"ok": False, "message": "系统通知不能撤回"}
    平台, appid = _获取消息操作平台(appid)
    通道 = 获取HTTP通道(平台)
    if 通道 is None:
        return {"ok": False, "message": "QQ官方平台未加载"}
    _, http = 通道
    from 功能文件.管理功能.群聊功能 import 群管功能

    固定数据库键 = _群成员状态上下文()[1]
    清理代次 = _会话清理代次(会话标识, appid, 会话类型)
    令牌 = http._token
    沙箱 = http.is_sandbox
    bot = _读取字段(平台, "client")
    撤回键 = (固定数据库键, appid, 会话标识, 消息ID)

    def 校验作用域():
        if (_群成员状态上下文()[1] != 固定数据库键 or _读取字段(平台, "client") is not bot
                or _获取消息操作平台(appid)[0] is not 平台
                or 获取QQ认证通道(bot) is not http
                or http._token is not 令牌 or str(令牌.app_id) != appid or http.is_sandbox != 沙箱):
            raise 群管功能.QQ官方群操作错误("scope_mismatch")
        if _会话清理代次(会话标识, appid, 会话类型) != 清理代次:
            raise 群管功能.QQ官方群操作错误("history_changed")

    阶段 = "message"
    try:
        记录 = await _读取撤回操作记录(会话标识, 消息ID, appid, 会话类型)
        校验作用域()
        if 记录 is None:
            raise 群管功能.QQ官方群操作错误("message_unknown")
        自身 = 记录.get("is_self") is True
        if 会话类型 == "user" and not 自身:
            return {"ok": False, "message": "只能撤回机器人自己发送的私聊消息"}
        if 记录.get("recalled") is True or _撤回标记有效(会话类型, 撤回键):
            return {"ok": True, "message": "消息已撤回"}
        if 会话类型 == "user":
            阶段 = "session"
            await http.check_session()
            校验作用域()
            阶段 = "delete"
            成功 = await 群管功能._单次请求撤回(http, 会话标识, 消息ID, 群消息=False)
        else:
            目标 = "" if 自身 else str(记录.get("user_id") or "")
            if not 自身 and not 目标:
                raise 群管功能.QQ官方群操作错误("identity_unknown")
            if not 自身 and not _撤回原始成员(记录, 会话标识, appid, 消息ID, 目标):
                raise 群管功能.QQ官方群操作错误("identity_unknown")
            状态 = _读取群机器人状态(会话标识, appid)
            if not 自身:
                限制 = 联动撤回限制(会话标识, appid)
                if 限制:
                    raise 群管功能.QQ官方群操作错误(限制)
            角色时间 = max(状态["checked_at"], 状态["change_timestamps"].get("member_role", 0))
            if (状态["status"] == "active" and 状态["appid"] == appid and 状态["group_openid"] == 会话标识
                    and 状态["member_role"] in {"owner", "admin", "member"}
                    and 0 <= time.time() - 角色时间 < 群机器人状态缓存有效期秒):
                身份 = dict(appid=appid, group_id=会话标识, http=http, token=令牌, database_key=固定数据库键,
                          bot_openid=状态["member_openid"], bot_role=状态["member_role"], checked_at=time.monotonic())
            else:
                阶段 = "bot_state"
                身份 = await 群管功能.获取QQ官方群操作身份(bot, 会话标识)
                校验作用域()
            if not 自身:
                身份.update(member_openid=目标, member_role="member", member_bot=目标 == 身份["bot_openid"])
            身份 = 群管功能.校验QQ官方群操作权限(身份, "recall", 自身消息=自身)
            校验作用域()
            身份["recall_generation"] = 清理代次
            阶段 = "delete"
            成功 = await 群管功能.使用QQ官方消息撤回(bot, 消息ID, 会话标识, 权限上下文=身份)
        if 成功 is not True:
            raise 群管功能.QQ官方撤回错误("invalid_response")
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        字段 = 提取QQ官方错误字段(exc)
        原因 = exc.reason if isinstance(exc, (群管功能.QQ官方群操作错误, 群管功能.QQ官方撤回错误)) else "request_failed"
        logger.warning("消息记录撤回失败：stage=%s, reason=%s, error_type=%s, http_status=%s, code=%s, err_code=%s",
                       阶段, 原因, type(exc).__name__, 字段["http_status"], 字段["code"], 字段["err_code"])
        if isinstance(exc, 群管功能.QQ官方群操作错误):
            提示 = exc.message
        elif 阶段 == "bot_state":
            from 功能文件.管理功能.群聊功能 import 群聊设置

            诊断 = 群聊设置._群身份查询诊断(exc)
            提示 = "未提交撤回，" + 群聊设置.群成员资料失败提示(诊断, 查询机器人=True)
        elif 阶段 == "message":
            提示 = "未能读取消息归属，请刷新消息后重试"
        elif 阶段 == "session" or 原因 == "authentication_missing":
            提示 = "未提交撤回，机器人认证暂不可用"
        elif (原因 in {"request_failed", "connection_error", "request_timeout", "invalid_response", "response_too_large"}
              or (原因 == "upstream_error" and not 字段["code"] and not 字段["err_code"]
                  and (not 字段["http_status"] or int(字段["http_status"]) >= 500))):
            return {"ok": False, "outcome_unknown": True, "message": "撤回结果未确认，请核对 QQ 消息，避免重复操作"}
        else:
            提示 = 获取QQ官方异常说明(exc, "user_recall" if 会话类型 == "user" else "group_recall")
        return {"ok": False, "message": 提示}

    # QQ 已明确确认，后续本地状态写入失败不能把它变成可以再次提交的失败。
    try:
        校验作用域()
        await _异步标记会话撤回(会话标识, 消息ID, appid, 会话类型)
    except Exception as exc:
        logger.warning("QQ 已确认撤回，本地标记未完成：error_type=%s", type(exc).__name__)
    return {"ok": True, "message": "撤回成功"}


async def 禁言群成员(
    会话标识: str, 成员标识: str,
    分钟数: int,
    appid: str = "",
) -> dict[str, Any]:
    会话标识 = str(会话标识 or "").strip()
    成员标识 = str(成员标识 or "").strip()
    if not 会话标识 or not 成员标识:
        return {"ok": False, "message": "参数无效"}
    平台, appid = _获取消息操作平台(appid)
    if 获取HTTP通道(平台) is None:
        return {"ok": False, "message": "QQ官方平台未加载"}
    from 功能文件.管理功能.群聊功能 import 群管功能
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方异常说明
    try:
        分钟数 = max(1, min(43200, int(分钟数)))
        await 群管功能.使用QQ官方成员禁言接口(_读取字段(平台, "client"), 会话标识, 成员标识, 分钟数 * 60, "add")
        return {"ok": True, "message": "禁言成功"}
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("消息记录禁言失败：错误类型=%s，业务码=%s", type(exc).__name__, 群管功能.获取QQ官方撤回错误码(exc))
        提示 = exc.message if isinstance(exc, 群管功能.QQ官方群操作错误) else 获取QQ官方异常说明(exc, "group_mute")
        return {"ok": False, "message": 提示}


async def 解除群成员禁言(
    会话标识: str, 成员标识: str,
    appid: str = "",
) -> dict[str, Any]:
    会话标识 = str(会话标识 or "").strip()
    成员标识 = str(成员标识 or "").strip()
    if not 会话标识 or not 成员标识:
        return {"ok": False, "message": "参数无效"}
    平台, appid = _获取消息操作平台(appid)
    if 获取HTTP通道(平台) is None:
        return {"ok": False, "message": "QQ官方平台未加载"}
    from 功能文件.管理功能.群聊功能 import 群管功能
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方异常说明
    try:
        await 群管功能.使用QQ官方成员禁言接口(_读取字段(平台, "client"), 会话标识, 成员标识, 0, "del")
        return {"ok": True, "message": "解除禁言成功"}
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("消息记录解除禁言失败：错误类型=%s，业务码=%s", type(exc).__name__, 群管功能.获取QQ官方撤回错误码(exc))
        提示 = exc.message if isinstance(exc, 群管功能.QQ官方群操作错误) else 获取QQ官方异常说明(exc, "group_mute")
        return {"ok": False, "message": 提示}


# ---------------------------------------------------------------------------
# botpy 昵称修补
# ---------------------------------------------------------------------------

_昵称修补已安装 = globals().get("_昵称修补已安装", False)
_昵称修补安装版本 = int(globals().get("_昵称修补安装版本", 0) or 0)


def _修补botpy昵称() -> bool:
    """补回 botpy 丢弃的 author 身份、昵称及官方事件扩展头像字段。

    QQ 官方 C2C/群聊事件原始 JSON 的 author 带 username（用户昵称），但
    部分 botpy 版本的 C2CMessage._User / GroupMessage._User 只解析 openid。
    在事件构造后保留原 author 的明确 OpenID 关联、username 和头像扩展，
    下游按当前 AppID 保存身份关系；缺失字段保持为空，不从引用作者推断。
    """
    global _昵称修补已安装, _昵称修补安装版本
    修补版本 = 4
    if _昵称修补已安装 and _昵称修补安装版本 == 修补版本:
        return True
    try:
        import botpy.message as _botpy消息模块
    except Exception:
        return False
    消息模块列表 = [_botpy消息模块]
    try:
        from astrbot.core.platform.sources.qqofficial import (
            qqofficial_platform_adapter as _官方适配器模块,
        )

        消息模块列表.append(_官方适配器模块)
    except Exception:
        pass
    消息类列表: list[type[Any]] = []
    已处理类型: set[type[Any]] = set()
    for 消息模块 in 消息模块列表:
        for 类名 in (
            "C2CMessage",
            "GroupMessage",
            "PatchedC2CMessage",
            "PatchedGroupMessage",
            "PatchedDirectMessage",
        ):
            消息类 = getattr(消息模块, 类名, None)
            if not isinstance(消息类, type) or 消息类 in 已处理类型:
                continue
            已处理类型.add(消息类)
            消息类列表.append(消息类)
    for 消息类 in 消息类列表:
        if 消息类 is None:
            continue
        原初始化 = getattr(消息类, "__init__", None)
        if 原初始化 is None or getattr(原初始化, "__mantou_author_profile_version__", 0) == 修补版本:
            continue
        if getattr(原初始化, "__module__", "") == __name__:
            # 旧版只用模块名标记修补；热重载时取回原初始化，避免旧闭包拦住升级。
            原初始化 = getattr(原初始化, "__mantou_author_profile_original__", None) or (
                getattr(原初始化, "__kwdefaults__", None) or {}
            ).get("_原")
            if not callable(原初始化):
                continue

        def 新初始化(self: Any, *参数: Any, _原=原初始化, **关键字: Any) -> None:
            _原(self, *参数, **关键字)
            try:
                数据 = None
                for 项 in 参数:
                    if isinstance(项, dict) and 项.get("author") is not None:
                        数据 = 项
                        break
                if 数据 is None:
                    数据 = 关键字.get("data")
                if not isinstance(数据, dict):
                    return
                作者 = getattr(self, "author", None)
                作者数据 = 数据.get("author") or {}
                成员数据 = 数据.get("member") or {}
                资料对象列表 = [
                    项
                    for 项 in (
                        作者数据,
                        成员数据,
                        成员数据.get("user") if isinstance(成员数据, dict) else None,
                    )
                    if isinstance(项, dict)
                ]
                if isinstance(作者数据, dict):
                    if 作者 is not None:
                        for 字段 in ("union_openid", "user_openid", "member_openid"):
                            标识 = 作者数据.get(字段)
                            if (
                                isinstance(标识, str) and _OPENID规则.fullmatch(标识)
                                and not getattr(作者, 字段, None)
                            ):
                                try:
                                    setattr(作者, 字段, 标识)
                                except Exception:
                                    pass
                    if 作者 is not None and isinstance(作者数据.get("bot"), bool):
                        try:
                            作者.bot = 作者数据["bot"]
                        except Exception:
                            pass
                    昵称 = 作者数据.get("username")
                    if 作者 is not None:
                        if isinstance(昵称, str):
                            # 保留原字段用于明确空白判断；展示和资料写入由受限昵称状态处理。
                            try:
                                作者.username = 昵称
                            except (AttributeError, TypeError):
                                pass
                        群昵称 = 作者数据.get("member_nickname")
                        if isinstance(群昵称, str) and _读取字段(self, "group_openid"):
                            try:
                                作者.member_nickname = 群昵称
                            except (AttributeError, TypeError):
                                pass
                if 作者 is not None:
                    已保留头像字段: set[str] = set()
                    for 资料 in 资料对象列表:
                        for 字段 in ("avatar", "avatar_url", "avatarUrl", "icon"):
                            头像 = 资料.get(字段)
                            if isinstance(头像, str) and 头像 and 字段 not in 已保留头像字段:
                                try:
                                    setattr(作者, 字段, 头像.strip())
                                    已保留头像字段.add(字段)
                                except Exception:
                                    pass
                原始提及 = 数据.get("mentions") or []
                已解析提及 = getattr(self, "mentions", None) or []
                if isinstance(原始提及, dict):
                    原始提及 = list(原始提及.values())
                for 原始成员, 解析成员 in zip(原始提及, 已解析提及):
                    if not isinstance(原始成员, dict):
                        continue
                    标识 = str(
                        原始成员.get("member_openid")
                        or 原始成员.get("user_openid")
                        or 原始成员.get("openid")
                        or 原始成员.get("id")
                        or ""
                    ).strip()
                    if 标识:
                        for 字段 in ("member_openid", "user_openid", "openid", "id"):
                            try:
                                if not getattr(解析成员, 字段, None):
                                    setattr(解析成员, 字段, 标识)
                            except Exception:
                                pass
                    提及昵称 = str(
                        原始成员.get("username")
                        or 原始成员.get("member_name")
                        or 原始成员.get("nickname")
                        or 原始成员.get("name")
                        or ""
                    ).strip()
                    if 提及昵称:
                        try:
                            解析成员.username = 提及昵称
                        except Exception:
                            pass
            except Exception:
                pass

        setattr(新初始化, "__mantou_author_profile_version__", 修补版本)
        setattr(新初始化, "__mantou_author_profile_original__", 原初始化)
        消息类.__init__ = 新初始化  # type: ignore[method-assign]
    _昵称修补已安装 = True
    _昵称修补安装版本 = 修补版本
    return True


# ---------------------------------------------------------------------------
# 事件挂钩
# ---------------------------------------------------------------------------

_撤回事件名称 = {
    "message_delete",
    "message_recall",
    "group_message_delete",
    "group_message_recall",
    "group_message_recalled",
    "c2c_message_delete",
    "c2c_message_recall",
    "direct_message_delete",
    "direct_message_recall",
    "public_message_delete",
}


def _查找消息会话(消息ID: str) -> tuple[str, str] | None:
    """按消息 ID 在本地缓存中反查会话，兼容撤回事件缺少会话字段。"""
    目标ID = str(消息ID or "").strip()
    if not 目标ID:
        return None
    for 会话标识, 会话 in list(消息缓存.items()):
        if not isinstance(会话, dict):
            continue
        for 记录 in 会话.get("messages") or []:
            if isinstance(记录, dict) and str(记录.get("message_id") or "").strip() == 目标ID:
                return str(会话标识), str(记录.get("chat_type") or 会话.get("chat_type") or "group")
    return None


def _提取撤回事件目标(
    事件名: Any, 参数: tuple[Any, ...], 关键字: dict[str, Any]
) -> list[tuple[str, str, str]]:
    """从可能的 QQ 网关撤回负载提取会话、消息 ID 和会话类型。"""
    名称 = str(事件名 or "").strip().lower().replace("-", "_")
    默认类型 = "user" if any(值 in 名称 for 值 in ("c2c", "direct")) else "group"
    结果: list[tuple[str, str, str]] = []
    已见: set[tuple[str, str, str]] = set()

    def 加入(会话标识: Any, 消息ID: Any, 类型: str) -> None:
        会话值 = str(会话标识 or "").strip()
        消息值 = str(消息ID or "").strip()
        类型值 = "user" if 类型 == "user" else "group"
        if not 消息值:
            return
        if not 会话值:
            反查 = _查找消息会话(消息值)
            if 反查:
                会话值, 类型值 = 反查
        if not 会话值:
            return
        项 = (会话值, 消息值, 类型值)
        if 项 not in 已见:
            已见.add(项)
            结果.append(项)

    def 遍历(对象: Any, 类型: str, 会话标识: str = "", 深度: int = 0, 消息上下文: bool = False) -> None:
        if 对象 is None or 深度 > 7:
            return
        if isinstance(对象, dict):
            当前会话 = str(
                对象.get("group_openid")
                or 对象.get("group_id")
                or 对象.get("user_openid")
                or 对象.get("user_id")
                or 会话标识
                or ""
            ).strip()
            当前类型 = "user" if any(
                对象.get(字段) not in (None, "")
                for 字段 in ("user_openid", "user_id")
            ) else 类型
            消息值 = 对象.get("message_id") or 对象.get("msg_id") or 对象.get("messageId")
            if not 消息值 and 消息上下文:
                消息值 = 对象.get("id")
            if 消息值:
                加入(当前会话, 消息值, 当前类型)
            for 字段, 子对象 in 对象.items():
                if 字段 in {"group_openid", "group_id", "user_openid", "user_id", "message_id", "msg_id", "messageId"}:
                    continue
                遍历(
                    子对象,
                    当前类型,
                    当前会话,
                    深度 + 1,
                    消息上下文 or 字段 in {"message", "deleted_message", "deleted", "data"},
                )
            return
        if isinstance(对象, (list, tuple, set)):
            for 子对象 in 对象:
                遍历(子对象, 类型, 会话标识, 深度 + 1, 消息上下文)
            return
        if isinstance(对象, (str, bytes, int, float, bool)):
            return
        当前会话 = str(
            _读取字段(对象, "group_openid")
            or _读取字段(对象, "group_id")
            or _读取字段(对象, "user_openid")
            or _读取字段(对象, "user_id")
            or 会话标识
            or ""
        ).strip()
        当前类型 = "user" if _读取字段(对象, "user_openid") or _读取字段(对象, "user_id") else 类型
        消息值 = (
            _读取字段(对象, "message_id")
            or _读取字段(对象, "msg_id")
            or _读取字段(对象, "messageId")
            or (_读取字段(对象, "id") if 消息上下文 else "")
        )
        if 消息值:
            加入(当前会话, 消息值, 当前类型)
        for 字段 in ("message", "deleted_message", "deleted", "data", "payload", "raw_data"):
            子对象 = _读取字段(对象, 字段)
            if 子对象 not in (None, ""):
                遍历(子对象, 当前类型, 当前会话, 深度 + 1, 消息上下文 or 字段 in {"message", "deleted_message", "deleted", "data"})

    for 对象 in (*参数, *关键字.values()):
        遍历(对象, 默认类型)
    return 结果


def _处理撤回网关事件(事件名: Any, 参数: tuple[Any, ...], 关键字: dict[str, Any]) -> int:
    目标列表 = _提取撤回事件目标(事件名, 参数, 关键字)
    for 会话标识, 消息ID, _类型 in 目标列表:
        标记撤回(会话标识, 消息ID)
    if 目标列表:
        logger.debug(
            "消息记录撤回事件已同步：事件=%s，数量=%d",
            str(事件名 or "").strip().lower(),
            len(目标列表),
        )
    return len(目标列表)


def _安装消息撤回事件挂钩(客户端类: Any) -> bool:
    """兼容 QQ 网关可能下发的消息删除/撤回事件。"""
    global _消息撤回事件挂钩版本
    原分发方法 = getattr(客户端类, "ws_dispatch", None)
    if not callable(原分发方法):
        return False
    if getattr(原分发方法, "__mantou_recall_hook_version__", 0) >= 1:
        _消息撤回事件挂钩版本 = max(_消息撤回事件挂钩版本, 1)
        return True

    def 新分发方法(self: Any, 事件名: Any, *参数: Any, **关键字: Any) -> Any:
        名称 = str(事件名 or "").strip().lower().replace("-", "_")
        if 名称 in _撤回事件名称:
            try:
                _处理撤回网关事件(名称, 参数, 关键字)
            except Exception as 异常:
                logger.debug("消息记录撤回事件处理失败：错误类型=%s", type(异常).__name__)
        return 原分发方法(self, 事件名, *参数, **关键字)

    setattr(新分发方法, "__mantou_recall_hook_version__", 1)
    客户端类.ws_dispatch = 新分发方法
    _消息撤回事件挂钩版本 = 1
    logger.info("消息记录撤回事件挂钩已安装：已兼容网关删除/撤回事件")
    return True


async def 处理新版QQ消息事件(事件: Any, 名称: str, appid: str) -> None:
    """只记录群聊和 C2C 的原始消息，保留 SDK 结构化后会填默认值的字段。"""
    数据 = 事件.raw_data
    if 名称 in {"group_at_message_create", "group_message_create", "c2c_message_create"}:
        类型 = "user" if 名称 == "c2c_message_create" else "group"
        # 固定到达时的认证身份，避免后续队列读取已替换的 client。
        _排队收到消息({"app_id": appid}, 数据, 类型)
    elif 名称 in _撤回事件名称:
        # 频道/频道私信删除事件没有对应的群或 C2C 目标，不能按消息编号跨会话猜测。
        消息 = 数据.get("message") if isinstance(数据.get("message"), dict) else 数据
        群号 = 消息.get("group_openid") or 数据.get("group_openid")
        用户 = 消息.get("user_openid") or 数据.get("user_openid")
        消息ID = 消息.get("message_id") or 消息.get("msg_id") or 消息.get("id")
        if isinstance(消息ID, str) and bool(群号) != bool(用户) and _群资料标识(群号 or 用户):
            await _异步标记会话撤回(群号 or 用户, 消息ID, appid, "group" if 群号 else "user")


def _安装消息事件挂钩() -> bool:
    """为 QQ 官方 botClient 包装消息事件回调，把收到的消息写入缓存。"""
    global _挂钩已安装, _消息事件挂钩版本
    try:
        from astrbot.core.platform.sources.qqofficial import (
            qqofficial_platform_adapter as 适配器模块,
        )
    except Exception as 异常:
        logger.warning("消息记录挂钩加载失败：错误类型=%s", type(异常).__name__)
        return False
    if getattr(适配器模块, "QQOfficialClient", None) is not None:
        # 统一在交互桥接入，避免 on_group_at_message_create 转调普通消息时重复入队。
        from 功能文件.管理功能.基础功能.QQ官方 import QQ官方交互桥
        if not getattr(适配器模块.QQOfficialClient._deliver, "_mantou_original", None):
            if not QQ官方交互桥.安装QQ官方帮助交互(当前插件上下文):
                return False
        _挂钩已安装 = True
        _消息事件挂钩版本 = 6
        return True
    _修补botpy昵称()
    if _挂钩已安装 and _消息事件挂钩版本 >= 5 and _消息撤回事件挂钩版本 >= 1:
        return True
    客户端类 = getattr(适配器模块, "botClient", None)
    if 客户端类 is None:
        return False
    _安装消息撤回事件挂钩(客户端类)

    事件表 = (
        ("on_group_at_message_create", "group"),
        ("on_group_message_create", "group"),
        ("on_c2c_message_create", "user"),
        ("on_direct_message_create", "user"),
        ("on_group_del_robot", "group_removed"),
        ("on_group_add_robot", "group_added"),
    )
    for 事件名, 类型 in 事件表:
        原回调 = getattr(客户端类, 事件名, None)
        if 原回调 is None:
            continue
        if getattr(原回调, "__module__", "") == __name__:
            if 类型 not in {"group_removed", "group_added"}:
                continue
            if getattr(原回调, "__mantou_membership_hook_version__", 0) >= 5:
                continue
            原回调 = getattr(原回调, "__mantou_message_hook_original__", None) or (getattr(原回调, "__defaults__", ()) or (None,))[0]
            if not callable(原回调):
                continue

        async def 新回调(self: Any, 消息: Any, _原=原回调, _类型=类型) -> Any:
            try:
                _安装消息发送挂钩()
                # botpy 的事件回调位于网关接收热路径，只做一次非阻塞入队。
                # 解析、缓存、未读计数、昵称补查和数据库写入由独立 worker 顺序处理。
                if _类型 in {"group_removed", "group_added"}:
                    群号 = _提取群机器人退出群号(消息)
                    if _类型 == "group_removed":
                        标记群机器人已移除(群号, _平台实例appid(self), 原始事件=消息)
                    elif 群号:
                        标记群机器人已加入(群号, _平台实例appid(self))
                else:
                    _排队收到消息(self, 消息, _类型)
            except Exception as exc:
                logger.warning("消息记录事件入队失败：错误类型=%s", type(exc).__name__)
            结果 = _原(self, 消息)
            if asyncio.iscoroutine(结果):
                return await 结果
            return 结果

        新回调.__mantou_membership_hook_version__ = 5
        新回调.__mantou_message_hook_original__ = 原回调
        setattr(客户端类, 事件名, 新回调)
    _挂钩已安装 = True
    _消息事件挂钩版本 = 5
    logger.info("消息记录事件挂钩已安装：group/user 消息已接入缓存")
    return True


def _链消息段列表(消息链: Any) -> list[Any]:
    if isinstance(消息链, (list, tuple)):
        return list(消息链)
    return list(_读取字段(消息链, "chain") or _读取字段(消息链, "segments") or [])


def _链段类型(段: Any) -> str:
    类型 = _读取字段(段, "type") or ""
    return str(getattr(类型, "value", 类型)).strip().lower()


def _链提取媒体及来源(消息链: Any) -> tuple[dict[str, Any] | None, dict[int, dict[str, Any]]]:
    """按附件原顺序读取远端地址和本地来源，绝不读取 File.file 属性。"""
    def 本地路径(值: str) -> Path:
        from urllib.request import url2pathname

        解析 = _解析网址(值)
        if 解析.scheme.lower() != "file":
            return Path(值)
        主机 = 解析.netloc or ""
        路径 = 解析.path or ""
        if 主机 and 主机.lower() != "localhost":
            if len(主机) == 2 and 主机[0].isalpha() and 主机[1] == ":":
                return Path(url2pathname(主机 + 路径))
            return Path(url2pathname("//" + 主机 + 路径))
        路径 = url2pathname(路径)
        if len(路径) >= 4 and 路径[0] in ("/", "\\") and 路径[1].isalpha() and 路径[2] == ":":
            路径 = 路径[1:]
        elif os.name != "nt" and 路径.startswith("//"):
            路径 = "/" + 路径.lstrip("/")
        return Path(路径)

    项目: list[dict[str, Any]] = []
    来源: dict[int, dict[str, Any]] = {}
    for 段 in _链消息段列表(消息链):
        类型 = _链段类型(段)
        if 类型 not in {"image", "img", "video", "record", "recordmusic", "audio", "voice", "file", "files"}:
            continue
        数据 = _读取字段(段, "data")
        结构 = 数据 if isinstance(数据, dict) else 段
        种类 = "image" if 类型 in {"image", "img"} else "video" if 类型 == "video" else "audio" if 类型 in {"record", "recordmusic", "audio", "voice"} else "file"
        名称 = str(_读取字段(结构, "name") or _读取字段(结构, "file_name") or _读取字段(结构, "filename") or "").replace("\\", "/").rsplit("/", 1)[-1]
        MIME = str(_读取字段(结构, "content_type") or _读取字段(结构, "mime_type") or {"image": "image", "video": "video", "audio": "voice"}.get(种类, "file"))
        URL = _读取字段(结构, "url")
        文件字段 = "file_" if 类型 in {"file", "files"} and not isinstance(结构, dict) else "file"
        文件源 = _读取字段(结构, 文件字段)
        备用路径 = _读取字段(结构, "path")
        候选列表 = [URL, 文件源, 备用路径] if isinstance(URL, str) and URL.startswith(("http://", "https://")) else [文件源, URL, 备用路径]
        索引 = len(项目)
        本地: dict[str, Any] = {}
        地址 = ""
        for 候选 in 候选列表:
            if isinstance(候选, bytes):
                if 候选:
                    本地["data"] = 候选
                    break
                continue
            if not isinstance(候选, (str, os.PathLike)):
                continue
            文本 = os.fspath(候选)
            if not 文本:
                continue
            if 文本.startswith(("http://", "https://")):
                地址 = 文本
                break
            if 文本.startswith("base64://") or (文本.startswith("data:") and ";base64," in 文本):
                try:
                    编码 = 文本[9:] if 文本.startswith("base64://") else 文本.split(",", 1)[1]
                    内容 = base64.b64decode(编码, validate=True)
                    if 内容:
                        本地["data"] = 内容
                        break
                except (ValueError, TypeError):
                    pass
                continue
            try:
                路径 = 本地路径(文本)
                if 路径.is_file():
                    本地["path"] = str(路径.absolute())
                    名称 = 名称 or 路径.name
                    break
            except (OSError, ValueError):
                continue
        名称 = 名称 or f"media-{索引 + 1}"
        项目.append({"type": {"image": "图片", "video": "视频", "audio": "语音", "file": "文件"}[种类],
                     "src": 地址, "name": 名称, "content_type": MIME, "text": ""})
        if 本地:
            来源[索引] = {**本地, "original_name": 名称, "content_type": MIME, "media_kind": 种类}
    return _打包媒体项目(项目), 来源


def _链提取媒体(消息链: Any) -> dict[str, Any] | None:
    return _链提取媒体及来源(消息链)[0]


def _链提取文本(消息链: Any) -> str:
    """从 AstrBot MessageChain 提取展示文本（纯文本 + 媒体占位）。

    兼容新版 MessageChain.chain（pydantic 组件对象，文本在 text/content 字段，无 data 属性）
    与旧版 segments（type/data 字典）两种形态，组件类型大小写不敏感。
    """
    try:
        段们 = _链消息段列表(消息链)
        文本 = ""
        for 段 in 段们:
            if isinstance(段, dict):
                类型 = _链段类型(段)
                数据 = 段.get("data") or {}
                内容 = _链段取文本(类型, 数据)
            else:
                类型 = _链段类型(段)
                数据 = getattr(段, "data", None)
                内容 = _链段取文本(类型, 数据 if isinstance(数据, dict) else None, 段)
            if 内容:
                文本 += 内容
            elif 类型 in ("image", "img", "图片"):
                文本 += (" " if 文本 and not 文本.endswith(" ") else "") + "[图片] "
            elif 类型 in ("file", "files", "文件"):
                文本 += (" " if 文本 and not 文本.endswith(" ") else "") + "[文件] "
            elif 类型 in ("video", "视频"):
                文本 += (" " if 文本 and not 文本.endswith(" ") else "") + "[视频] "
            elif 类型 in ("record", "recordmusic", "语音"):
                文本 += (" " if 文本 and not 文本.endswith(" ") else "") + "[语音] "
            elif 类型 == "face":
                表情ID = _读取字段(数据, "id") if isinstance(数据, dict) else _读取字段(段, "id")
                文本 += f"[表情:{表情ID}]" if 表情ID is not None else "[表情]"
        return 文本.strip()
    except Exception:
        return ""


def _链段取文本(类型: str, 数据: dict[str, Any] | None, 段: Any = None) -> str:
    """取消息链单个段的展示文本（Plain 取 text，Markdown 取 content，兼容新旧形态）。"""
    if 类型 in ("plain", "text"):
        if 数据:
            return str(数据.get("text") or "")
        return str(getattr(段, "text", "") or "")
    if 类型 == "markdown":
        if 数据:
            return str(数据.get("content") or "")
        return str(getattr(段, "content", "") or "")
    return ""


def _会话标识兜底(session: Any, 消息对象: Any = None) -> str:
    """QQ 官方发送记录使用实际目标，不把群隔离 session_id 写成群 OpenID。"""
    try:
        消息类型 = str(_读取字段(session, "message_type") or _读取字段(消息对象, "type") or "")
        if "GROUP" in 消息类型.upper():
            原始消息 = _读取字段(消息对象, "raw_message")
            群号 = str(
                _读取字段(原始消息, "group_openid")
                or _读取字段(消息对象, "group_id")
                or _读取字段(session, "group_id")
                or ""
            ).strip()
            if 群号:
                return 群号
            # 与 QQOfficialPlatformAdapter._send_by_session_common 的投递目标
            # 一致；仅处理官方群主动会话，原始消息里的真实群号不拆分。
            return str(_读取字段(session, "session_id") or "").strip().rsplit("_", 1)[-1]
        候选 = [
            str(getattr(session, "session_id", "") or "").strip(),
            str(getattr(session, "group_id", "") or "").strip(),
            str(getattr(session, "user_id", "") or "").strip(),
            str(getattr(session, "target_id", "") or "").strip(),
            str(getattr(session, "openid", "") or "").strip(),
            str(getattr(session, "sender_id", "") or "").strip(),
        ]
        for 键 in 候选:
            if 键 and 键 in 消息缓存:
                return 键
        for 键 in 候选:
            if 键:
                return 键
    except Exception:
        pass
    return ""


def _发送挂钩原方法(发送方法: Any) -> Any:
    """热重载更新本插件包装，旧闭包保持兼容且不叠加重复记录。"""
    if not getattr(发送方法, "__mantou_record_after_send__", False):
        return 发送方法
    原方法 = getattr(发送方法, "__mantou_record_original__", None)
    if 原方法 is not None:
        return 原方法
    # 旧版本未记录 original；只解包已标记的自有闭包。
    自由变量 = getattr(getattr(发送方法, "__code__", None), "co_freevars", ())
    for 名称, 单元 in zip(自由变量, getattr(发送方法, "__closure__", ()) or ()):
        if 名称 == "发送方法":
            return 单元.cell_contents
    return None


def _包装事件发送(发送方法: Any) -> Any:
    """包装 QQ 官方事件发送，媒体源由独立副本交给后台保存。"""
    if 发送方法 is None or getattr(发送方法, "__mantou_record_version__", 0) == 4:
        return None
    发送方法 = _发送挂钩原方法(发送方法)
    if 发送方法 is None:
        return None

    async def 新发送(self: Any, stream: Any = None, **关键字: Any) -> Any:
        会话标识, 类型, appid, 内容 = "", "user", "", ""
        媒体 = None
        本地来源: dict[int, dict[str, Any]] = {}
        try:
            缓冲 = getattr(self, "send_buffer", None)
            if 缓冲 is not None:
                会话 = getattr(self, "session", None)
                会话标识 = _会话标识兜底(会话, getattr(self, "message_obj", None))
                类型 = "group" if "GROUP" in str(getattr(会话, "message_type", None)).upper() else "user"
                appid = _平台实例appid(self)
                内容 = _链提取文本(缓冲)
                媒体, 原来源 = _链提取媒体及来源(缓冲)
                本地来源 = await _准备图床本地来源(原来源)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("消息记录事件发送参数提取失败：错误类型=%s", type(exc).__name__)
        try:
            结果 = 发送方法(self, stream, **关键字)
            if asyncio.iscoroutine(结果):
                结果 = await 结果
        except BaseException:
            _清理图床本地来源(本地来源)
            raise
        try:
            原始消息 = getattr(self, "message_obj", None)
            原始消息ID = str(getattr(原始消息, "message_id", None) or getattr(原始消息, "id", None) or "").strip()
            if 会话标识 and (内容 or 媒体) and (结果 is not None or 原始消息ID):
                记录 = 记录发送消息(
                    会话标识, 类型, 内容 or "（媒体消息）", appid,
                    消息ID=_提取发送响应消息ID(结果), 自身REFIDX=_提取发送响应REFIDX(结果),
                    发送者昵称="机器人", 来源="bot_event", 媒体=媒体,
                    发送时间=_提取发送响应时间(结果),
                )
                if _安排图床消息归档(记录, 本地来源=本地来源):
                    本地来源 = {}
        except Exception as exc:
            logger.warning("消息记录事件发送成功后记录失败：错误类型=%s", type(exc).__name__)
        finally:
            _清理图床本地来源(本地来源)
        return 结果

    setattr(新发送, "__mantou_record_after_send__", True)
    setattr(新发送, "__mantou_record_version__", 4)
    setattr(新发送, "__mantou_record_original__", 发送方法)
    return 新发送


def _包装发送方法(发送方法: Any) -> Any:
    """包装主动会话发送，QQ 原调用只提交一次。"""
    if 发送方法 is None or getattr(发送方法, "__mantou_record_version__", 0) == 4:
        return None
    发送方法 = _发送挂钩原方法(发送方法)
    if 发送方法 is None:
        return None

    async def 新发送(self: Any, session: Any, message_chain: Any) -> Any:
        appid, 会话标识, 类型, 内容, 发送前消息ID = "", "", "user", "", ""
        媒体 = None
        本地来源: dict[int, dict[str, Any]] = {}
        try:
            appid = _平台实例appid(self)
            会话标识 = _会话标识兜底(session)
            类型 = "group" if "GROUP" in str(getattr(session, "message_type", "")).upper() else "user"
            内容 = _链提取文本(message_chain)
            媒体, 原来源 = _链提取媒体及来源(message_chain)
            本地来源 = await _准备图床本地来源(原来源)
            发送前消息ID = str((getattr(self, "_session_last_message_id", {}) or {}).get(会话标识) or "")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("消息记录主动发送参数提取失败：错误类型=%s", type(exc).__name__)
        try:
            结果 = 发送方法(self, session, message_chain)
            if asyncio.iscoroutine(结果):
                结果 = await 结果
        except BaseException:
            _清理图床本地来源(本地来源)
            raise
        try:
            发送后消息ID = str((getattr(self, "_session_last_message_id", {}) or {}).get(会话标识) or "")
            响应消息ID = _提取发送响应消息ID(结果)
            if 响应消息ID and 响应消息ID == 发送前消息ID:
                响应消息ID = ""
            消息ID = 响应消息ID or (发送后消息ID if 发送后消息ID and 发送后消息ID != 发送前消息ID else "")
            允许无ID记录 = 类型 == "user" or bool(发送前消息ID) or bool(getattr(self, "_allow_group_proactive_send", False))
            if 会话标识 and (内容 or 媒体) and (消息ID or 允许无ID记录):
                记录 = 记录发送消息(
                    会话标识, 类型, 内容 or "（媒体消息）", appid, 消息ID=消息ID,
                    自身REFIDX=_提取发送响应REFIDX(结果), 发送者昵称="机器人", 来源="bot_session", 媒体=媒体,
                )
                if _安排图床消息归档(记录, 本地来源=本地来源):
                    本地来源 = {}
        except Exception as exc:
            logger.warning("消息记录主动发送成功后记录失败：错误类型=%s", type(exc).__name__)
        finally:
            _清理图床本地来源(本地来源)
        return 结果

    setattr(新发送, "__mantou_record_after_send__", True)
    setattr(新发送, "__mantou_record_version__", 4)
    setattr(新发送, "__mantou_record_original__", 发送方法)
    return 新发送


_新版发送回执 = globals().get("_新版发送回执") or contextvars.ContextVar("mantou_qq_receipt", default=None)


def _新版发送目标(对象: Any, 会话: Any) -> tuple[str, str]:
    if 会话 is not None:
        # _send_session_chunk 收到的是适配器已解析好的投递目标，不再次拆分下划线。
        目标 = 会话.session_id
        场景 = 对象._session_scene.get(目标)
        if 场景 in {"dm", "guild", "channel"}:
            return "", ""
        if "GROUP" in str(会话.message_type).upper():
            return (目标, "group") if 场景 == "group" else ("", "")
        return 目标, "user"
    消息 = 对象.message_obj.raw_message
    if 消息.name in {"GROUP_MESSAGE_CREATE", "GROUP_AT_MESSAGE_CREATE"}:
        return 消息.group_openid, "group"
    if 消息.name == "C2C_MESSAGE_CREATE":
        return 消息.sender_id, "user"
    if 消息.name == "INTERACTION_CREATE":
        if 消息.scene == "group":
            return 消息.group_openid, "group"
        if 消息.scene == "c2c":
            return 消息.user_openid, "user"
    return "", ""


async def _记录新版发送分段(对象: Any, 消息链: Any, 原调用: Any, *, 会话: Any = None, 流: Any = None) -> Any:
    """以每段实际回执记账。适配器跳过投递、审核中及失败的段均无成功编号。"""
    if not _消息接收入队:
        return await 原调用()
    客户端属性 = "client" if 会话 is not None else "bot"
    本地来源 = {}
    try:
        客户端 = getattr(对象, 客户端属性)
        appid = 获取QQ客户端认证AppID(客户端)
        目标, 类型 = _新版发送目标(对象, 会话)
        数据库键 = _群成员状态上下文()[1]
        内容 = _链提取文本(消息链)
        媒体, 原来源 = _链提取媒体及来源(消息链)
        本地来源 = await _准备图床本地来源(原来源)
    except Exception as 异常:
        logger.debug("QQ官方分段发送资料提取失败：错误类型=%s", type(异常).__name__)
        return await 原调用()

    if (getattr(对象, 客户端属性) is not 客户端 or 获取QQ客户端认证AppID(客户端) != appid
            or (会话 is None and getattr(对象.message_obj.raw_message, "_client", 客户端) is not 客户端)):
        _清理图床本地来源(本地来源)
        raise RuntimeError("QQ 官方发送客户端已变更")

    # 主动发送的返回值为 None，适配器只在收到回执后调用 _extract_message_id。
    # 按任务捕获原回执，避免读取并发收发共用的最后消息 ID。
    作用域 = {"platform": 对象, "receipt": None}
    令牌 = _新版发送回执.set(作用域)
    try:
        try:
            结果 = await 原调用()
        except BaseException:
            _清理图床本地来源(本地来源)
            raise
    finally:
        _新版发送回执.reset(令牌)

    try:
        回执 = 作用域["receipt"] if 会话 is not None else 结果
        编号 = _提取发送响应消息ID(回执)
        if (not appid or not 目标 or not 编号 or not _消息接收入队
                or any(_读取字段(回执, 字段) not in (None, "", 0, "0") for 字段 in ("code", "err_code"))
                or 获取QQ客户端认证AppID(客户端) != appid or getattr(对象, 客户端属性) is not 客户端
                or _群成员状态上下文()[1] != 数据库键):
            return 结果
        if 流 is not None and 类型 == "user" and not 媒体:
            # 仅普通 C2C 文本会使用增量帧。每个分段独立持有其已确认的正文。
            片段 = 流.setdefault("_mantou_text", [])
            片段.extend(getattr(项, "text", "") for 项 in _链消息段列表(消息链))
            if 流.get("state") != 10:
                return 结果
            内容 = "".join(流.pop("_mantou_text")).strip()
        if 内容 or 媒体:
            记录 = 记录发送消息(
                目标, 类型, 内容 or "（媒体消息）", appid, 消息ID=编号,
                自身REFIDX=_提取发送响应REFIDX(回执), 发送时间=_提取发送响应时间(回执),
                来源="bot_session" if 会话 is not None else "bot_event", 媒体=媒体,
            )
            if _安排图床消息归档(记录, 本地来源=本地来源):
                本地来源 = {}
    except Exception as 异常:
        logger.warning("QQ官方分段发送记录失败：错误类型=%s", type(异常).__name__)
    finally:
        _清理图床本地来源(本地来源)
    return 结果


def _安装新版发送挂钩(适配器类: Any, 事件类: Any) -> bool:
    if all(getattr(方法, "__mantou_installer__", None) is _安装新版发送挂钩 for 方法 in (
        事件类._post_send_one, 适配器类._send_session_chunk, 适配器类._extract_message_id,
    )):
        return True
    原事件 = _发送挂钩原方法(事件类._post_send_one)
    原主动 = _发送挂钩原方法(适配器类._send_session_chunk)
    原提取 = _发送挂钩原方法(适配器类._extract_message_id)
    if not all(callable(方法) for 方法 in (原事件, 原主动, 原提取)):
        return False

    async def 事件发送(self, message_to_send, stream=None):
        return await _记录新版发送分段(
            self, message_to_send, lambda: 原事件(self, message_to_send, stream), 流=stream,
        )

    async def 主动发送(self, session, message_chain, msg_id):
        return await _记录新版发送分段(
            self, message_chain, lambda: 原主动(self, session, message_chain, msg_id), 会话=session,
        )

    def 提取编号(self, ret):
        编号 = 原提取(self, ret)
        作用域 = _新版发送回执.get()
        if 编号 and 作用域 is not None and 作用域["platform"] is self:
            作用域["receipt"] = ret
        return 编号

    # 热升级移除原先包在整条消息外的挂钩，每个实际发送分段只计一次。
    for 类, 名 in ((适配器类, "send_by_session"), (事件类, "_post_send")):
        方法 = getattr(类, 名, None)
        if getattr(方法, "__mantou_record_after_send__", False):
            原入口 = _发送挂钩原方法(方法)
            if callable(原入口):
                setattr(类, 名, 原入口)
    for 类, 名, 新方法, 原方法 in (
        (事件类, "_post_send_one", 事件发送, 原事件),
        (适配器类, "_send_session_chunk", 主动发送, 原主动),
        (适配器类, "_extract_message_id", 提取编号, 原提取),
    ):
        新方法.__mantou_record_after_send__ = True
        新方法.__mantou_record_original__ = 原方法
        新方法.__mantou_record_version__ = 5
        新方法.__mantou_installer__ = _安装新版发送挂钩
        setattr(类, 名, 新方法)
    return True


def _安装消息发送挂钩() -> bool:
    """包装平台发送入口，把机器人发送的消息写入缓存。

    事件回复和主动会话发送分别包装一次；不再包装 Platform 基类，避免
    QQOfficialPlatformAdapter 调用基类收尾时把同一条消息重复记录。
    """
    global _发送挂钩已安装
    已包装 = 0
    已就绪 = 0
    try:
        from astrbot.core.platform.sources.qqofficial import (
            qqofficial_message_event as 事件模块,
            qqofficial_platform_adapter as 适配器模块,
        )

        适配器类 = getattr(适配器模块, "QQOfficialPlatformAdapter", None)
        事件类 = getattr(事件模块, "QQOfficialMessageEvent", None)
        if getattr(适配器模块, "QQOfficialClient", None) is not None:
            _发送挂钩已安装 = _安装新版发送挂钩(适配器类, 事件类)
            return _发送挂钩已安装
        if 适配器类 is not None:
            原发送 = getattr(适配器类, "send_by_session", None)
            新发送 = _包装发送方法(原发送)
            if 新发送 is not None:
                setattr(适配器类, "send_by_session", 新发送)
                已包装 += 1
            if getattr(getattr(适配器类, "send_by_session", None), "__mantou_record_version__", 0) == 4:
                已就绪 += 1
        if 事件类 is not None:
            原发送 = getattr(事件类, "_post_send", None)
            新发送 = _包装事件发送(原发送)
            if 新发送 is not None:
                setattr(事件类, "_post_send", 新发送)
                已包装 += 1
            if getattr(getattr(事件类, "_post_send", None), "__mantou_record_version__", 0) == 4:
                已就绪 += 1
    except Exception as 异常:
        logger.warning("消息记录发送挂钩（适配器/事件）加载失败：错误类型=%s", type(异常).__name__)
    if 已就绪 == 0:
        return False
    _发送挂钩已安装 = True
    if 已包装:
        logger.info("消息记录发送挂钩已安装：机器人发送消息已接入缓存（%d 处）", 已包装)
    return True


def _提取群机器人退出群号(事件: Any) -> str:
    """仅遍历事件自身的有限包装，不从历史会话或引用推测空群标识。"""
    待查 = [(事件, 0)]
    已查: set[int] = set()
    while 待查 and len(已查) < 24:
        当前, 深度 = 待查.pop(0)
        if 当前 is None or id(当前) in 已查:
            continue
        已查.add(id(当前))
        for 字段 in ("group_openid", "group_id"):
            值 = _读取字段(当前, 字段)
            if isinstance(值, str) and 值.strip():
                return 值.strip()
        if 深度 < 4:
            for 字段 in ("raw_data", "d", "data", "payload", "event"):
                子项 = _读取字段(当前, 字段)
                if 子项 is not None:
                    待查.append((子项, 深度 + 1))
    return ""


def _平台实例appid(客户端: Any) -> str:
    """优先取实际发送/接收客户端的认证 AppID，平台显示 ID 不是 AppID。"""
    对象列表 = (
        客户端, _读取字段(客户端, "bot"), _读取字段(客户端, "client"),
        _读取字段(客户端, "platform"),
    )
    for 对象 in 对象列表:
        值 = 获取QQ客户端认证AppID(对象)
        if 值:
            return 值
    for 对象 in (*对象列表, *(_读取字段(项, "config") for 项 in 对象列表)):
        for 字段名 in ("appid", "app_id"):
            值 = str(_读取字段(对象, 字段名) or "").strip()
            if re.fullmatch(r"[0-9]{4,32}", 值):
                return 值
    return ""


def _停止旧私聊昵称补查() -> None:
    """热升级取消已移除的补名工作，等待旧 finally 收尾后丢弃其队列。"""
    旧任务 = list(globals().pop("_昵称补查任务", None) or [])
    旧字段 = (
        "_昵称补查接收入队", "_昵称补查队列", "_昵称补查等待中", "_昵称补查失败项目",
        "_昵称补查队列上限", "_昵称补查工作数", "_昵称补查溢出数",
        "_群消息昵称补查失败冷却", "_群消息昵称补查失败冷却秒", "_私聊列表批量昵称回查冷却秒",
        "_昵称需要补查", "_从已知群缓存读取昵称", "_批量从已知群缓存读取昵称",
        "_私聊昵称作用域匹配", "_私聊昵称读取快照", "_私聊昵称读取期间新名", "_回填私聊昵称",
        "_从群消息读取昵称", "_补查用户昵称", "_准备昵称补查队列", "_昵称补查工作",
        "_启动昵称补查任务", "_排队昵称补查", "排队私聊昵称补查", "_私聊历史显示名",
        "补查缺失私聊昵称", "_推送私聊昵称事件",
    )
    if not 旧任务 and not any(字段 in globals() for 字段 in 旧字段):
        return
    globals()["_昵称补查接收入队"] = False

    def 清理(_: Any = None) -> None:
        if all(任务.done() for 任务 in 旧任务):
            for 字段 in 旧字段:
                globals().pop(字段, None)
    for 任务 in 旧任务:
        if not 任务.done():
            任务.cancel()
            任务.add_done_callback(清理)
    清理()


def 安装消息记录(上下文: Any = None, 配置: Any = None) -> bool:
    """先恢复接收入口；建表和摘要读取放到单个后台任务。"""
    global 当前插件上下文, 当前插件配置
    global _消息接收入队, _消息持久化接收入队
    global _消息数据库配置缓存, _消息数据库配置缓存时间
    global _消息数据库恢复接收启动
    _停止旧消息裁剪任务()
    _停止旧私聊昵称补查()
    _消息数据库恢复接收启动 = True
    _消息接收入队 = True
    _消息持久化接收入队 = True
    _消息数据库配置缓存 = None
    _消息数据库配置缓存时间 = 0.0
    if 上下文 is not None:
        当前插件上下文 = 上下文
    if 配置 is not None or 上下文 is not None:
        当前插件配置 = 配置 if 配置 is not None else getattr(上下文, "config", None)
    try:
        if _消息存储 is not None:
            _消息存储.设置数据库配置(当前插件配置)
        if not _消息数据库已配置():
            _未读待写.数据库键 = ""
        _群成员移除状态缓存.安排转存()
        _未读待写.安排转存()
        _裁剪成员资料缓存()
        _清理过期消息标识()
        _安装消息事件挂钩()
        _安装消息发送挂钩()
        _启动消息数据库恢复任务()
        if _好友事件待恢复 or not _准备消息接收队列().empty():
            _启动消息接收任务()
        if _消息持久化失败批次 or not _准备消息持久化队列().empty():
            _启动消息持久化任务()
        _启动群信息轮询任务()
        return True
    except Exception as exc:
        logger.warning("消息记录安装失败：错误类型=%s", type(exc).__name__)
        return False


def _恢复会话签名(会话: Any) -> tuple[Any, ...]:
    return tuple((会话 or {}).get(键) for 键 in
                 ("last_ts", "last_message_id", "msg_count", "unread"))


async def _消息数据库恢复工作(键: str, 配置: Any) -> bool:
    global _消息数据库恢复完成键, _消息数据库恢复失败冷却
    for 尝试 in range(3):
        基线 = {
            "conversations": {标识: _恢复会话签名(会话) for 标识, 会话 in 消息缓存.items()},
            "scoped_conversations": {
                _会话作用域键(标识, str(会话.get("chat_type") or "group"), str(会话.get("appid") or "")): _恢复会话签名(会话)
                for 标识, 会话 in _遍历作用域会话缓存()
            },
            "groups": copy.deepcopy(群信息缓存),
            "scoped_groups": copy.deepcopy(群信息作用域缓存),
            "group_states": copy.deepcopy(群机器人状态缓存),
            "group_state_generations": dict(群机器人状态代次),
            "friend_states": copy.deepcopy(好友关系缓存),
            "meta_time": _本地缓存时间,
            "cleanup_generations": dict(_聊天记录清理代次),
        }
        try:
            # 快照读取不接触活动内存，锁只串行数据库工作，事件接收继续运行。
            async with _数据库写入锁:
                快照 = await _异步执行消息记录同步(
                    _读取好友关系启动快照, 配置
                )
            if 快照 is not None:
                if 键 != _消息数据库恢复键:
                    return False
                _从数据库恢复(快照, 基线)
                _消息数据库恢复完成键 = 键
                _消息数据库恢复失败冷却 = 0.0
                if _好友事件待恢复:
                    _排队收到消息(None, None, "friend_resume")
                _停止旧消息裁剪任务()
                _启动消息资料回填任务()
                return True
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            logger.debug("消息记录后台恢复失败：错误类型=%s", type(异常).__name__)
        if 尝试 < 2:
            await asyncio.sleep(0.5 * (尝试 + 1))
    if 键 == _消息数据库恢复键:
        _消息数据库恢复失败冷却 = time.monotonic() + 60.0
        logger.warning("消息记录后台恢复暂未完成：已尝试=3，冷却=60秒，待写项目保留")
    return False


def _启动消息数据库恢复任务() -> asyncio.Task[Any] | None:
    global _消息数据库恢复任务, _消息数据库恢复键, _消息数据库恢复失败冷却
    if not _消息数据库恢复接收启动 or not _消息数据库已配置():
        return None
    键 = _消息存储.获取数据库初始化键(当前插件配置)
    _未读待写.数据库键 = 键
    if 键 != _消息数据库恢复键:
        if _消息数据库恢复任务 is not None and not _消息数据库恢复任务.done():
            _消息数据库恢复任务.cancel()
        _消息数据库恢复任务 = None
        _消息数据库恢复键 = 键
        _消息数据库恢复失败冷却 = 0.0
    if 键 == _消息数据库恢复完成键:
        _停止旧消息裁剪任务()
        _启动消息资料回填任务()
        return None
    if time.monotonic() < _消息数据库恢复失败冷却:
        return None
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if _消息数据库恢复任务 is None or _消息数据库恢复任务.done():
        _消息数据库恢复任务 = 循环.create_task(
            _消息数据库恢复工作(键, _消息存储.获取数据库配置快照(当前插件配置)), name="消息记录后台恢复"
        )
    return _消息数据库恢复任务


async def 等待消息记录恢复() -> bool:
    """依赖消息表的后台写入等待初始化；接收入口和插件加载不等待。"""
    if not _消息数据库已配置():
        return True
    if _消息数据库恢复完成键 == _消息数据库恢复键 and _消息数据库恢复键:
        return True
    任务 = _启动消息数据库恢复任务()
    return bool(await asyncio.shield(任务)) if 任务 is not None else False


def _从数据库恢复(快照: dict[str, Any], 基线: dict[str, Any]) -> None:
    """在事件循环合并线程快照；恢复期间新消息、群状态和未读数优先。"""
    _恢复好友关系状态(快照, 基线)
    _恢复群成员移除状态(快照)
    已更新群 = {
        (str(信息.get("appid") or "").strip(), 标识)
        for 标识, 信息 in 群信息缓存.items()
        if isinstance(信息, dict) and 信息 != (基线.get("groups") or {}).get(标识)
    }
    已更新群.update(
        (str(信息.get("appid") or "").strip(), str(信息.get("group_openid") or "").strip())
        for 键, 信息 in 群信息作用域缓存.items()
        if 信息 != (基线.get("scoped_groups") or {}).get(键)
    )
    for 原键, 值 in (快照.get("group_states") or {}).items():
        记录 = _解析群机器人状态值(值)
        appid = str(记录.get("appid") or "").strip()
        会话标识 = str(记录.get("group_openid") or "").strip()
        if str(原键).startswith("["):
            try:
                作用域 = json.loads(原键)
            except (TypeError, ValueError):
                continue
            if not isinstance(作用域, list) or len(作用域) != 2 or str(作用域[0]) != appid:
                continue
            if 会话标识 and 会话标识 != str(作用域[1] or "").strip():
                continue
            会话标识 = str(作用域[1] or "").strip()
        elif 会话标识 and 会话标识 != str(原键 or "").strip():
            continue
        else:
            会话标识 = str(原键 or "").strip()
        if not 会话标识 or not appid:
            continue
        缓存键 = _群作用域缓存键(会话标识, appid)
        if 群机器人状态代次.get(缓存键, 0) != (基线.get("group_state_generations") or {}).get(缓存键, 0):
            continue
        if 群机器人状态缓存.get(缓存键) != (基线.get("group_states") or {}).get(缓存键):
            continue
        if 群机器人状态缓存.get(原键) != (基线.get("group_states") or {}).get(原键):
            continue
        现有 = _读取群机器人状态(会话标识, appid)
        if (现有["checked_at"], 现有["revision"]) > (记录["checked_at"], 记录["revision"]):
            continue
        记录["group_openid"] = 会话标识
        群机器人状态缓存[缓存键] = 记录
        群机器人状态代次[缓存键] = 群机器人状态代次.get(缓存键, 0) + 1
        信息 = _读取群作用域信息(会话标识, appid) or {"group_openid": 会话标识, "appid": appid}
        信息.update({"membership_status": 记录["status"],
                   "membership_checked_at": 记录["checked_at"],
                   "membership_source": 记录["source"], "membership_revision": 记录["revision"],
                   "membership_dismiss": 记录["dismiss"],
                   "member_role": 记录["member_role"]})
        信息.update(_群机器人展示字段(记录))
        _写入群作用域信息(会话标识, 信息, appid)
    # 热重载会保留旧模块的内存缓存，无论是否配置数据库都先清掉旧重复。
    for _, 会话 in _遍历作用域会话缓存():
        if isinstance(会话, dict):
            会话["messages"] = _去重消息列表(会话.get("messages") or [])
    if _消息存储 is None:
        return
    try:
        持久化群信息 = 快照.get("groups") or []
        恢复群数 = 0
        for 原始信息 in 持久化群信息 or []:
            if not isinstance(原始信息, dict):
                continue
            会话标识 = str(原始信息.get("group_openid") or "").strip()
            if not 会话标识:
                continue
            成员数 = _规范群成员人数(原始信息.get("member_num"))
            标签 = 原始信息.get("group_tags")
            if not isinstance(标签, list):
                标签 = [] if 标签 in (None, "") else [标签]
            资料 = {
                "group_openid": 会话标识,
                "appid": str(原始信息.get("appid") or ""),
                "group_name": str(原始信息.get("group_name") or ""),
                "group_finger_memo": str(原始信息.get("group_finger_memo") or ""),
                "group_class_text": str(原始信息.get("group_class_text") or ""),
                "group_tags": [str(值).strip() for 值 in 标签 if str(值 or "").strip()],
                "member_num": 成员数,
                "is_admin": bool(原始信息.get("is_admin")),
                "updated_at": int(原始信息.get("updated_at") or 0),
            }
            appid = str(资料.get("appid") or "").strip()
            if not appid:
                continue
            成员状态 = _读取群机器人状态(会话标识, appid)
            资料["membership_status"] = str(成员状态.get("status") or "unknown")
            资料["membership_checked_at"] = int(成员状态.get("checked_at") or 0)
            资料["membership_source"] = str(成员状态.get("source") or "")
            资料["membership_revision"] = int(成员状态.get("revision") or 0)
            资料["membership_dismiss"] = 成员状态.get("dismiss")
            资料["member_role"] = str(成员状态.get("member_role") or "")
            资料.update(_群机器人展示字段(成员状态))
            现有 = _读取群作用域信息(会话标识, appid)
            if (appid, 会话标识) in 已更新群:
                continue
            try:
                资料时间 = int(资料.get("updated_at") or 0)
            except (TypeError, ValueError):
                资料时间 = 0
            try:
                现有时间 = int(现有.get("updated_at") or 0)
            except (TypeError, ValueError):
                现有时间 = 0
            try:
                现有成员数 = int(现有.get("member_num") or 0)
            except (TypeError, ValueError):
                现有成员数 = 0
            现有有资料 = bool(
                str(现有.get("group_name") or "").strip()
                or str(现有.get("group_finger_memo") or "").strip()
                or str(现有.get("group_class_text") or "").strip()
                or 现有.get("group_tags")
                or 现有成员数 > 0
                or bool(现有.get("is_admin"))
            )
            if not 现有 or not 现有有资料 or 资料时间 >= 现有时间:
                if 资料["member_num"] is None:
                    资料["member_num"] = _规范群成员人数(现有.get("member_num"))
                _写入群作用域信息(会话标识, 资料, appid)
                恢复群数 += 1
        if 恢复群数:
            logger.info("消息记录数据库恢复群资料：数量=%s", 恢复群数)
    except Exception as exc:
        logger.debug("消息记录群资料恢复失败：错误类型=%s", type(exc).__name__)
    global _本地缓存内存, _本地缓存时间
    元数据 = 快照.get("meta") or {}
    if _本地缓存时间 == 基线.get("meta_time"):
        _本地缓存内存 = copy.deepcopy(元数据)
        _本地缓存时间 = time.time()
    else:
        元数据 = copy.deepcopy(_本地缓存内存 or {})
    持久化未读表 = 快照.get("unread") or {}
    启动会话 = 基线.get("scoped_conversations")
    if not isinstance(启动会话, dict):
        # 兼容重载交接中的旧基线；只复用已确认唯一的旧会话。
        启动会话 = {
            _会话作用域键(标识, str(会话.get("chat_type") or "group"), str(会话.get("appid") or "")): 签名
            for 标识, 签名 in (基线.get("conversations") or {}).items()
            if isinstance(会话 := 消息缓存.get(标识), dict)
            and _旧会话元数据可复用(标识, str(会话.get("chat_type") or "group"), str(会话.get("appid") or ""))
        }
    已更新会话 = {
        _会话作用域键(标识, str(会话.get("chat_type") or "group"), str(会话.get("appid") or ""))
        for 标识, 会话 in _遍历作用域会话缓存()
        if _恢复会话签名(会话) != 启动会话.get(
            _会话作用域键(标识, str(会话.get("chat_type") or "group"), str(会话.get("appid") or ""))
        )
    }
    快照作用域: dict[str, set[tuple[str, str]]] = {}
    for 项 in 快照.get("conversations") or []:
        标识 = str(项.get("会话标识") or "").strip()
        最后 = (快照.get("summaries") or {}).get(int(项.get("last_id") or 0)) or {}
        类型 = str(项.get("chat_type") or 最后.get("chat_type") or "group")
        应用 = str(项.get("appid") or 最后.get("appid") or "").strip()
        快照作用域.setdefault(标识, set()).add((应用, 类型))

    def 恢复会话未读(标识: str, 会话: dict[str, Any]) -> None:
        类型, 应用 = str(会话.get("chat_type") or "group"), str(会话.get("appid") or "").strip()
        if _恢复快照作用域已清理(应用, 类型, 标识, 基线):
            return
        键 = _会话作用域键(标识, 类型, 应用)
        当前未读 = _未读待写.get(键)
        if 当前未读 is not None:
            会话["unread"] = max(0, int(当前未读))
            return
        if 键 in 已更新会话:
            return
        旧键可复用 = _旧会话元数据可复用(标识, 类型, 应用) and 快照作用域.get(标识, {(应用, 类型)}) == {(应用, 类型)}
        旧未读 = _未读待写.get(标识) if 旧键可复用 else None
        if 旧未读 is not None:
            会话["unread"] = max(0, int(旧未读))
        elif 键 in 持久化未读表:
            会话["unread"] = max(int(会话.get("unread") or 0), max(0, int(持久化未读表[键] or 0)))
            # 摘要仅保留 200 个会话。单独记住已核对作用域的基数，不触发重复写库。
            if 会话["unread"] > 0:
                _未读待写[键] = 会话["unread"]
        elif 旧键可复用 and 标识 in 持久化未读表:
            会话["unread"] = max(int(会话.get("unread") or 0), max(0, int(持久化未读表[标识] or 0)))

    for 标识, 会话 in _遍历作用域会话缓存():
        恢复会话未读(标识, 会话)
    # 只恢复会话骨架和最后一条摘要；历史消息在打开会话时由分页接口读取。
    会话骨架 = 快照.get("conversations") or []
    摘要表 = 快照.get("summaries") or {}
    恢复数 = 0
    最大序号 = 0
    已恢复会话: set[str] = set()
    for 项 in 会话骨架:
        会话标识 = str(项.get("会话标识") or "").strip()
        if not 会话标识:
            continue
        最后ID = int(项.get("last_id") or 0)
        最后 = dict(摘要表.get(最后ID) or {})
        _规范化聊天摘要(最后)
        类型 = str(项.get("chat_type") or 最后.get("chat_type") or "group")
        appid = str(项.get("appid") or 最后.get("appid") or "").strip()
        if _恢复快照作用域已清理(appid, 类型, 会话标识, 基线):
            continue
        作用域键 = _会话作用域键(会话标识, 类型, appid)
        已恢复会话.add(作用域键)
        if 最后 and (str(最后.get("appid") or "").strip() != appid or str(最后.get("chat_type") or "group") != 类型):
            最后 = {}
        会话 = _取得会话缓存(会话标识, 类型, appid)
        会话["msg_count"] = max(int(会话.get("msg_count") or 0), int(项.get("msg_count") or 0))
        恢复会话未读(会话标识, 会话)
        摘要时间 = int(最后.get("ts") or 项.get("last_ts") or 0)
        当前摘要时间 = int(会话.get("last_ts") or 0)
        if 摘要时间 > 当前摘要时间 or (摘要时间 == 当前摘要时间 and 作用域键 not in 已更新会话):
            会话["last_content"] = _替换消息提及名称(_消息列表摘要(最后), 最后, 会话标识)
            会话["last_nickname"] = str(最后.get("nickname") or "")
            会话["last_message_id"] = str(最后.get("message_id") or "")
            会话["last_ts"] = 摘要时间
            会话["_last_history_key"] = _历史消息排序键(最后)
            会话["_last_preview_identity"] = _消息预览身份(最后)
        最大序号 = max(最大序号, 最后ID)
        恢复数 += 1
    # 元数据中的作用域 JSON 是身份键，不作为真实群 OpenID 创建占位。
    元数据会话: set[str] = set()
    for 字段 in ("pinned", "remarks", "nicknames"):
        值 = 元数据.get(字段)
        if isinstance(值, (dict, list)):
            元数据会话.update(str(键 or "").strip() for 键 in 值 if str(键 or "").strip())
    for 元数据键 in 元数据会话:
        类型, appid, 会话标识 = "group", "", 元数据键
        if 元数据键.startswith("["):
            try:
                作用域 = json.loads(元数据键)
            except (TypeError, ValueError):
                continue
            if not isinstance(作用域, list) or len(作用域) != 3 or 作用域[1] not in {"group", "user"}:
                continue
            appid, 类型, 会话标识 = (str(值 or "").strip() for 值 in 作用域)
        else:
            旧会话 = 消息缓存.get(会话标识) or {}
            旧类型, 旧应用 = str(旧会话.get("chat_type") or "group"), str(旧会话.get("appid") or "").strip()
            if _旧会话元数据可复用(会话标识, 旧类型, 旧应用):
                类型, appid = 旧类型, 旧应用
        作用域键 = _会话作用域键(会话标识, 类型, appid)
        if not 会话标识 or 作用域键 in 已恢复会话:
            continue
        会话 = _取得会话缓存(会话标识, 类型, appid)
        恢复会话未读(会话标识, 会话)
        已恢复会话.add(作用域键)
        恢复数 += 1
    global 发送序号
    if 最大序号 > 发送序号:
        发送序号 = 最大序号
    if 恢复数:
        logger.info("消息记录数据库恢复会话摘要：数量=%s，历史消息按会话分页加载", 恢复数)
