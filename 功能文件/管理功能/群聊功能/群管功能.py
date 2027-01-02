from __future__ import annotations

import asyncio
import inspect
import json
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import partial
from types import SimpleNamespace
from typing import Any, Callable, NamedTuple
from urllib.parse import quote, unquote

import aiohttp

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)

try:
    from astrbot.api.event import AstrMessageEvent
except Exception:
    AstrMessageEvent = Any

try:
    from astrbot.api import message_components as Comp
except Exception:
    Comp = None

from 功能文件.管理功能.基础功能.消息管理.消息工具 import 是本地系统消息
from 功能文件.管理功能.基础功能.QQ官方.QQ官方资料通道 import 事件客户端匹配, 群资料路由, 获取QQ认证通道
from 功能文件.管理功能.基础功能.QQ官方.QQ官方频率限制 import QQ官方限流错误
from 功能文件.管理功能.基础功能.插件运行.权限工具 import (
    是QQ官方机器人,
    是群文件清理管理员,
)
from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 共享业务缓存键
from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
    已配置运行状态数据库,
    读取布尔运行状态值,
    写入布尔运行状态值,
)
from 功能文件.管理功能.群聊功能.群列表工具 import (
    记录官方群成员映射,
)

数字撤回规则 = re.compile(r"(?<!\d)\d{9,12}(?!\d)")
链接规则 = re.compile(
    r"https?://|https?%3A%2F%2F|qb://|qb%3A%2F%2F|\b\w+\.\w+/", re.IGNORECASE
)
白名单域名规则 = re.compile(
    r"changdunovel\.com|fanqienovel\.com|fqnovel\.com|novelfm\.com|qimao\.com|app-share\.wtzw\.com|shuqi\.com|shuqireader\.com|zhuishushenqi\.com|zhuishuvip\.com|https?://(?:[A-Za-z0-9-]+\.)*qidian\.com(?::\d+)?(?:/|$|[?#])|reader\.qq\.com|book\.qq\.com|bookshelf\.html5\.qq\.com|novel\.html5\.qq\.com|qbnovel\.qq\.com|qb(?::|%3A)(?:/|%2F){2}ext(?:/|%2F)novelreader|palmestore\.com|zhangyue\.com|ireader\.com|dianzhong\.com|mr\.baidu\.com|boxnovel\.baidu\.com|novel\.baidu\.com|(?<![A-Za-z0-9_.-])(?:yd|dushu)\.baidu\.com(?::\d+)?(?:/|$|[?#])|reader\.browser\.miui\.com|reader\.miui\.com|novel\.browser\.miui\.com|dushu\.xiaomi\.com|ieasou\.com|easou\.com|midureader\.com|sfacg\.com|kuwo\.cn|kuwo\.com|kujiang\.com|lc1001\.com|jjwxc\.net|jjwxc\.com|https?://(?:[A-Za-z0-9-]+\.)*ihuaben\.com(?::\d+)?(?:/|$|[?#])|soia\.zhihu\.com|story\.zhihu\.com|https?://(?:zhuanlan\.zhihu\.com/p/[0-9]+|www\.zhihu\.com/market/paid_column/[0-9]+/section/[0-9]+)(?=[/?#\s]|$)|(?<![A-Za-z0-9.-])(?:(?:zh\.)?z-library\.sk|zh\.zlib\.bz)(?::\d+)?(?:/|$|[?#])",
    re.IGNORECASE,
)
QQ阅读小程序白名单规则 = re.compile(
    r"(?:微信小程序|小程序).{0,2000}(?:source|来源)\s*[:：=]\s*[\"']?QQ阅读"
    r"|(?:source|来源)\s*[:：=]\s*[\"']?QQ阅读.{0,2000}(?:微信小程序|小程序)",
    re.IGNORECASE | re.DOTALL,
)
At消息规则 = re.compile(
    r"\[At:[^\]]+\]|<@!?[A-Za-z0-9_-]{5,64}>|ComponentType\.At",
    re.IGNORECASE,
)
闪传消息规则 = re.compile(
    r"^(?:QQ闪传|\[闪传(?:消息)?\])$", re.IGNORECASE
)
网盘分享广告链接规则 = re.compile(
    r"(?<![A-Za-z0-9_.-])(?:https?://)?(?:pan\.quark\.cn|pan\.baidu\.com)"
    r"/s/[A-Za-z0-9_-]{1,128}(?=[/?#&\s\"'<>()\[\]{}，。；：！？、]|$)",
    re.IGNORECASE,
)
用户编号规则 = re.compile(r"^[A-Za-z0-9_-]{5,64}$")
广告撤回禁言时长表 = (3 * 60, 10 * 60, 30 * 60, 86400, 30 * 86400)
进群欢迎命名空间 = "group_join_welcome"
进群欢迎命令 = re.compile(r"(?:(开启?|关闭?)(?:[进入]群)?欢迎|[进入]群欢迎(?:状态)?|欢迎状态)")
# 只用于识别生成好友链接期间的设置变更，不按群长期保存状态。
进群欢迎设置版本 = object()
广告开关状态命名空间 = "group_ad_protection"
广告开关状态默认值 = False
广告开关命令 = {
    "开广告": True,
    "开启广告": True,
    "关广告": False,
    "关闭广告": False,
}
广告状态命令 = {"广告状态"}
广告开关缓存有效期秒数 = 30.0
广告开关缓存: dict[tuple[tuple[int, str], str], tuple[float, bool]] = {}
广告开关缓存锁 = threading.RLock()
数字撤回触发次数: dict[str, int] = {}
数字撤回处理锁: asyncio.Lock | None = globals().get("数字撤回处理锁")
数字撤回处理中: set[str] = globals().get("数字撤回处理中", set())
数字撤回完成时间: dict[str, float] = globals().get("数字撤回完成时间", {})
数字撤回去重缓存秒数 = 120.0
# 此缓存只防止同一事件重复处理，不限制消息发送时间。
广告联动撤回上限 = 30
QQ官方撤回请求间隔秒 = 0.125
QQ官方撤回调度 = globals().get("QQ官方撤回调度", {})
群管功能模块版本 = "1.27.1"
QQ群管理角色集合 = {"owner", "admin", "群主", "管理员"}
QQ官方机器人权限缓存秒数 = 30.0
QQ官方机器人权限缓存: dict[tuple[int, str], tuple[float, bool]] = {}
QQ官方机器人权限锁: asyncio.Lock | None = None
单用户禁言前缀 = ("解除禁言", "解禁", "解", "禁言用户", "单独禁言", "禁言", "禁")
单用户禁言默认秒数 = 7 * 86400
单用户禁言时长规则 = re.compile(
    r"(?<!\d)(\d{1,8})\s*(秒钟|秒|分钟|分|小时|时|天|s|m|h|d)?(?!\w)",
    re.IGNORECASE,
)


def _写入短期群缓存(表: dict, 键: tuple, 值: bool, 有效期: float, 上限: int) -> None:
    # 覆盖时移到末尾，按写入时间从最早一项开始清理，不扫描所有活跃群。
    现在 = time.monotonic()
    表.pop(键, None)
    while 表:
        首项 = next(iter(表))
        if len(表) < 上限 and 现在 - 表[首项][0] < 有效期:
            break
        表.pop(首项, None)
    表[键] = (现在, bool(值))


def 获取群开关状态键(群号: Any) -> str:
    """把官方群标识转换成运行状态表中的稳定键。"""
    群号文本 = str(群号 or "").strip()
    if len(群号文本) <= 120:
        return 群号文本
    import hashlib

    return "sha256:" + hashlib.sha256(群号文本.encode("utf-8")).hexdigest()


def 群开关可持久化(配置: Any = None) -> bool:
    try:
        return bool(已配置运行状态数据库(配置))
    except Exception:
        return False


def 读取进群欢迎开关(配置: Any, 群号: Any) -> bool:
    """没有设置时沿用原欢迎行为。读库异常交给调用方处理，不能把失败当作开启。"""
    状态键 = 获取群开关状态键(群号)
    if not 状态键:
        raise ValueError("缺少群标识")
    return 读取布尔运行状态值(配置, 进群欢迎命名空间, 状态键, True)


def 写入进群欢迎开关(配置: Any, 群号: Any, 开启: bool) -> bool:
    global 进群欢迎设置版本
    状态键 = 获取群开关状态键(群号)
    if not 状态键 or type(开启) is not bool or not 群开关可持久化(配置):
        return False
    try:
        写入布尔运行状态值(配置, 进群欢迎命名空间, 状态键, 开启)
    except Exception as exc:
        logger.warning("进群欢迎开关写入失败：错误类型=%s", type(exc).__name__)
        return False
    finally:
        # 连接中断时也可能已经提交，在途欢迎须按数据库中的实际状态复核。
        进群欢迎设置版本 = object()
    return True


async def 处理进群欢迎指令(
    event: AstrMessageEvent, 命令文本: str, 配置: Any = None
) -> str | None:
    if "欢迎" not in (命令文本 or ""):
        return None
    匹配 = 进群欢迎命令.fullmatch(re.sub(r"\s+", "", 命令文本))
    if not 匹配 or not 是QQ官方机器人(event) or not 是群文件清理管理员(event, 配置):
        return None
    群号 = 获取群号(event)
    if not 群号:
        return "请在需要设置进群欢迎的 QQ 官方群聊中使用"
    动作 = 匹配.group(1)
    if not 群开关可持久化(配置):
        return "数据库未配置，无法保存进群欢迎设置" if 动作 else "本群默认开启进群欢迎（数据库未配置）"
    if 动作:
        开启 = 动作.startswith("开")
        if not await asyncio.to_thread(写入进群欢迎开关, 配置, 群号, 开启):
            return "进群欢迎保存未确认，请发送「进群欢迎状态」核对"
    else:
        try:
            开启 = await asyncio.to_thread(读取进群欢迎开关, 配置, 群号)
        except Exception as exc:
            logger.warning("进群欢迎开关查询失败：错误类型=%s", type(exc).__name__)
            return "进群欢迎状态暂时无法读取，请稍后再试"
    return f"本群已{'开启' if 开启 else '关闭'}进群欢迎"


def 读取群广告开关(配置: Any, 群号: Any) -> bool:
    """读取指定 QQ 官方群的广告拦截状态；没有记录时默认关闭。"""
    状态键 = 获取群开关状态键(群号)
    if not 状态键 or not 群开关可持久化(配置):
        return 广告开关状态默认值
    缓存键 = (共享业务缓存键(配置), 状态键)
    当前时间 = time.monotonic()
    with 广告开关缓存锁:
        缓存项 = 广告开关缓存.get(缓存键)
        if 缓存项 and 当前时间 - 缓存项[0] < 广告开关缓存有效期秒数:
            return 缓存项[1]
    try:
        状态 = bool(
            读取布尔运行状态值(
                配置,
                广告开关状态命名空间,
                状态键,
                广告开关状态默认值,
            )
        )
    except Exception as exc:
        logger.warning(
            "群广告开关读取失败：group_id=%s, error_type=%s",
            群号,
            type(exc).__name__,
        )
        状态 = 广告开关状态默认值
    with 广告开关缓存锁:
        if 广告开关缓存.get(缓存键) is 缓存项:
            _写入短期群缓存(广告开关缓存, 缓存键, 状态, 广告开关缓存有效期秒数, 4096)
    return 状态


def 写入群广告开关(配置: Any, 群号: Any, 开启: bool) -> bool:
    """保存指定官方群的广告拦截状态，并立即更新当前进程缓存。"""
    状态键 = 获取群开关状态键(群号)
    if not 状态键 or not 群开关可持久化(配置):
        return False
    try:
        写入布尔运行状态值(
            配置,
            广告开关状态命名空间,
            状态键,
            bool(开启),
        )
    except Exception as exc:
        logger.warning(
            "群广告开关写入失败：group_id=%s, error_type=%s",
            群号,
            type(exc).__name__,
        )
        return False
    with 广告开关缓存锁:
        _写入短期群缓存(广告开关缓存, (共享业务缓存键(配置), 状态键), 开启, 广告开关缓存有效期秒数, 4096)
    return True


async def 当前群广告拦截是否开启(event: AstrMessageEvent, 配置: Any = None) -> bool:
    """广告自动处理只对 QQ 官方群启用，状态按群独立读取。"""
    if not 是QQ官方机器人(event):
        return False
    群号 = 获取群号(event)
    if not 群号:
        return False
    return bool(await asyncio.to_thread(读取群广告开关, 配置, 群号))


async def 处理广告开关指令(
    event: AstrMessageEvent, 命令文本: str, 配置: Any = None
) -> str | None:
    """处理仅限 QQ 官方群的开关命令。"""
    文本 = re.sub(r"\s+", "", str(命令文本 or "").strip())
    if 文本 not in 广告开关命令 and 文本 not in 广告状态命令:
        return None
    if not 是QQ官方机器人(event) or not 是群文件清理管理员(event, 配置):
        return None
    群号 = 获取群号(event)
    if not 群号:
        return "广告开关只能在 QQ 官方群聊中使用"
    当前状态 = bool(await asyncio.to_thread(读取群广告开关, 配置, 群号))
    if 文本 in 广告状态命令:
        if 群开关可持久化(配置):
            return f"本群广告拦截：{'已开启' if 当前状态 else '已关闭'}"
        return f"本群广告拦截：{'已开启' if 当前状态 else '已关闭'}（数据库未配置，状态不会保存）"
    目标状态 = bool(广告开关命令[文本])
    if not 群开关可持久化(配置):
        return "数据库未配置，广告开关无法保存"
    if not await asyncio.to_thread(写入群广告开关, 配置, 群号, 目标状态):
        return "广告开关保存失败，请稍后再试"
    return f"本群广告拦截已{'开启' if 目标状态 else '关闭'}"


_踢人提及标记 = re.compile(
    r'\[At:([A-Za-z0-9_-]{1,128})\]|<@!?([A-Za-z0-9_-]{1,128})>'
    r'|<qqbot-at-user\s+id="([A-Za-z0-9_-]{1,128})"\s*/>',
    re.IGNORECASE,
)


def _踢人文字(文本: str) -> str:
    # QQ 客户端可在 @ 边界插入不可见分隔符，不能把正文中的两个词拼成命令。
    return 文本.replace("\u200b", " ").replace("\ufeff", " ").replace("\u2060", " ").strip()


def _踢人提及编号(对象: Any, 字段名: str) -> str:
    值 = 读取字段(对象, 字段名)
    return 规范化用户编号(值) if isinstance(值, str) else ""


def 解析群踢人参数(event: AstrMessageEvent, 命令文本: str) -> dict[str, Any] | None:
    """仅解析当前顶层文字与 @；引用、卡片及其子节点不参与命令。"""
    消息对象 = getattr(event, "message_obj", None)
    消息链 = None
    for 对象 in (消息对象, event):
        for 字段名 in ("message", "components", "content"):
            候选 = 读取字段(对象, 字段名)
            if isinstance(候选, (list, tuple)) and 候选:
                消息链 = 候选
                break
        if 消息链 is not None:
            break
    if 消息链 is None:
        获取消息 = getattr(event, "get_messages", None)
        if callable(获取消息) and not inspect.iscoroutinefunction(获取消息):
            try:
                候选 = 获取消息()
            except Exception:
                return None
            if isinstance(候选, (list, tuple)) and 候选:
                消息链 = 候选
    文本片段: list[str] = []
    目标: list[str] = []
    显示名: set[str] = set()
    if 消息链 is not None:
        for 消息段 in 消息链:
            if isinstance(消息段, str):
                文本片段.append(消息段)
                continue
            类型值 = 读取字段(消息段, "type")
            类型 = str(读取字段(类型值, "value") or 类型值 or "").lower()
            if 是否At类型值(类型值):
                数据 = 读取字段(消息段, "data")
                if any(读取字段(对象, "qq") == "all" or 读取字段(对象, "scope") == "all" for 对象 in (消息段, 数据)):
                    return None
                用户 = next((编号 for 字段 in ("member_openid", "qq", "user_id", "openid")
                             for 对象 in (消息段, 数据)
                             if (编号 := _踢人提及编号(对象, 字段))), "")
                if 用户:
                    目标.append(用户)
                    名称 = 读取字段(消息段, "name") or 读取字段(数据, "name")
                    if isinstance(名称, str) and 0 < len(名称) <= 128:
                        显示名.add(_踢人文字(名称))
            elif 类型 in {"plain", "text"} or 类型.endswith((".plain", ".text")):
                数据 = 读取字段(消息段, "data")
                文本 = (读取字段(消息段, "text") or 读取字段(消息段, "content")
                      or 读取字段(数据, "text") or 读取字段(数据, "content") or "")
                if not isinstance(文本, str):
                    return None
                文本片段.append(文本)
            else:
                return None
        文本 = "".join(文本片段)
    else:
        文本 = next((值 for 值 in (读取字段(event, "message_str"),
                              读取字段(消息对象, "message_str"), 命令文本)
                   if isinstance(值, str) and 值), "")

    # 普通聊天不读取管理员名单。部分适配器保留了带空格的 @群名片，
    # 只用本条消息的已验证提及消除显示文字，绝不通过昵称查人。
    if "踢" not in 文本:
        return None
    文本 = _踢人文字(文本)
    忽略用户 = 获取应忽略At用户(event)
    获取自身 = getattr(event, "get_self_id", None)
    if callable(获取自身):
        try:
            自身 = 获取自身()
        except Exception:
            自身 = None
        if isinstance(自身, str):
            忽略用户.add(自身)

    # AstrBot QQ 官方适配器可能只为机器人生成 At，其余提及留在 Plain，
    # 以 QQ 当前事件顶层 mentions 验证这些标签；普通用户可手输同样的文本。
    原消息 = 读取字段(消息对象, "raw_message")
    原数据 = 读取字段(原消息, "raw_data")
    if not isinstance(原数据, dict):
        原数据 = 原消息
    for 来源字段, 本地字段 in (("id", "message_id"), ("group_openid", "group_id")):
        来源 = 读取字段(原数据, 来源字段)
        本地 = 读取字段(消息对象, 本地字段)
        if isinstance(来源, str) and 来源 and isinstance(本地, str) and 本地 and 来源 != 本地:
            return None
    if (读取字段(原数据, "attachments") or 读取字段(原数据, "ark_data")
            or 读取字段(原数据, "message_type") in (3, 101, 102, 103, "3", "101", "102", "103")
            or 读取字段(读取字段(原数据, "message_reference"), "message_id")):
        return None
    提及列表 = 读取字段(原数据, "mentions")
    if not isinstance(提及列表, (list, tuple)):
        提及列表 = 读取字段(原消息, "mentions")
    已验证提及 = {用户: 用户 for 用户 in 目标}
    受保护提及 = set()
    缺少成员标识 = False
    if isinstance(提及列表, (list, tuple)):
        for 提及 in 提及列表:
            if 读取字段(提及, "scope") == "all":
                return None
            标签 = _踢人提及编号(提及, "id")
            用户 = _踢人提及编号(提及, "member_openid")
            自身提及 = 读取字段(提及, "is_you") is True
            if not 自身提及 and not 用户:
                # id 不是 member_openid，不能把未确认的成员 ID 交给移除接口。
                if 标签 not in 目标:
                    缺少成员标识 = True
                    if 标签:
                        忽略用户.add(标签)
                用户 = 标签
            for 字段 in ("member_nickname", "username"):
                名称 = 读取字段(提及, 字段)
                if isinstance(名称, str) and 0 < len(名称) <= 128 and 名称.strip():
                    显示名.add(_踢人文字(名称))
            if 自身提及 or not 用户:
                忽略用户.update((用户, 标签))
                continue
            if (读取字段(提及, "bot") is True or 读取字段(提及, "is_bot") is True
                    or 读取字段(提及, "member_role") in ("owner", "admin")):
                受保护提及.add(用户)
            目标.append(用户)
            已验证提及[用户] = 用户
            if 标签:
                已验证提及[标签] = 用户

    def 去除已验证提及(匹配: re.Match[str]) -> str:
        编号 = next(组 for 组 in 匹配.groups() if 组 is not None)
        if 编号 in 已验证提及 or 编号 in 忽略用户 or 编号 == "qq_official":
            return " "
        return 匹配.group()

    命令 = _踢人提及标记.sub(去除已验证提及, 文本).strip()
    if 命令 not in {"踢", "踢了"} and 显示名 and len(显示名) <= 42:
        可见提及 = "|".join(re.escape(名称) for 名称 in sorted(显示名, key=len, reverse=True) if 名称)
        if 可见提及:
            命令 = re.sub(rf"(?<!\S)[@＠](?:{可见提及})(?=\s|$)", " ", 命令).strip()
    if 命令 not in {"踢", "踢了"}:
        return None
    if 缺少成员标识:
        # 不能只移除能解析的部分成员，也不能把无法验证的 ID 当目标。
        return {"command": 命令, "targets": [], "protected": False}
    成员列表 = 去重保序([
        已验证提及[用户] for 用户 in 目标
        if 用户 not in 忽略用户 and 已验证提及[用户] not in 忽略用户
    ])
    return {"command": 命令, "targets": 成员列表, "protected": not 受保护提及.isdisjoint(成员列表)}


async def 处理群踢人(event: AstrMessageEvent, 命令文本: str, 配置: Any) -> str | None:
    """管理员明确指令才移除成员；权限以本次 POST 实际响应为准。"""
    if not 是QQ官方机器人(event):
        return None
    参数 = 解析群踢人参数(event, 命令文本)
    if 参数 is None:
        return None
    if not 是群文件清理管理员(event, 配置):
        logger.debug("QQ官方群踢人指令跳过：reason=not_plugin_admin")
        return None
    if not 获取群号(event):
        return "成员移除失败：只能在群聊中使用"
    目标 = 参数["targets"]
    if not 目标:
        return "成员移除失败：未取得群成员标识，请从 QQ 的 @ 列表选择成员后重试"
    if 参数.get("protected"):
        return "成员移除失败：不能移除群主、管理员或机器人"
    if len(目标) > 20:
        return "成员移除失败：单次最多20人"
    try:
        # 群聊设置依赖本模块，命令执行时再导入以避免循环加载。
        from 功能文件.管理功能.群聊功能 import 群聊设置

        结果 = await 群聊设置.批量移除事件群成员(event, member_openids=目标)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("QQ官方群踢人指令失败：error_type=%s", type(exc).__name__)
        return "成员移除失败，请稍后再试"
    if 结果.get("reason") == "duplicate_event":
        return None
    if 结果.get("ok") is True:
        提示 = 结果.get("recall_message")
        return f"已移除 {len(目标)} 位成员" + (f"，{提示}" if 提示 else "")
    if 结果.get("reason") == "group_permission":
        return "成员移除失败：请群主开启移除成员权限"
    if 结果.get("reason") == "api_permission":
        if 结果.get("code") == 40103011:
            return "成员移除失败：请在 QQ 机器人 Web 管理端开启移除群成员权限"
        return "成员移除失败：当前操作未获授权"
    if 结果.get("reason") == "target_protected":
        return "成员移除失败：不能移除群主、管理员或机器人"
    if 结果.get("reason") == "remove_unconfirmed":
        return "成员移除结果未确认，请查看群成员"
    return "成员移除失败，请稍后再试"


async def 处理群禁言(event: AstrMessageEvent, 命令文本: str, 配置: Any) -> str | None:
    单用户参数 = 解析单用户禁言参数(event, 命令文本)
    if 单用户参数 is not None:
        if not 是群文件清理管理员(event, 配置):
            return None

        群号 = 获取群号(event)
        目标列表 = list(单用户参数.get("targets") or [])
        if not 群号:
            return "成员禁言失败：只能在群聊中使用"
        if not 目标列表:
            return "成员禁言失败：请@要操作的成员"

        bot = getattr(event, "bot", None)
        if not 事件客户端匹配(event, bot):
            return "成员禁言失败，请稍后再试"
        if not await QQ官方机器人具备群管权限(bot, 群号):
            logger.info("群禁言跳过：QQ官方机器人不是群管理员，group_id=%s", 群号)
            return None

        操作 = str(单用户参数.get("operation") or "add")
        秒数 = 单用户参数.get("seconds")
        成功数量 = 0
        for 用户 in 目标列表:
            if not 事件客户端匹配(event, bot) or 获取群号(event) != 群号:
                break
            try:
                # QQ 官方群从当前 @ 消息取得目标成员 OpenID，直接交给官方接口。
                await 执行成员禁言(
                    bot,
                    群号,
                    用户,
                    int(秒数 or 0),
                    操作,
                )

                成功数量 += 1
            except Exception as exc:
                logger.warning(
                    "成员禁言失败：group_id=%s, user_id=%s, operation=%s, error_type=%s",
                    群号,
                    用户,
                    操作,
                    type(exc).__name__,
                )

        if 操作 == "del":
            return None
        if 成功数量 != len(目标列表):
            return "成员禁言失败，请稍后再试"
        return 构造成员禁言成功回复(event, 目标列表)


def 获取群禁言候选文本(event: AstrMessageEvent, 命令文本: str) -> list[str]:
    候选列表: list[str] = []
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        for 字段名 in ("message", "components", "content"):
            文本 = 从消息段提取非At文本(读取字段(对象, 字段名))
            if 文本:
                候选列表.append(文本)
    候选列表.append(str(命令文本 or ""))
    候选列表.extend(获取原始文本候选(event))
    return 候选列表


def 解析单用户禁言参数(event: AstrMessageEvent, 命令文本: str) -> dict[str, Any] | None:
    """解析「禁言/禁 @成员 [时长]」和「解除禁言/解 @成员」。"""
    for 候选 in 获取群禁言候选文本(event, 命令文本):
        文本 = 清理踢出命令文本(候选)
        if not 文本:
            continue

        命令前缀 = next(
            (
                前缀
                for 前缀 in sorted(单用户禁言前缀, key=len, reverse=True)
                if (
                    文本 == 前缀
                    or 文本.startswith(前缀 + " ")
                    or (
                        文本.startswith(前缀)
                        and len(文本) > len(前缀)
                        and 文本[len(前缀)].isdigit()
                    )
                )
            ),
            None,
        )
        if 命令前缀 is None:
            continue

        操作 = "del" if 命令前缀 in {"解除禁言", "解禁", "解"} else "add"
        参数文本 = 文本[len(命令前缀) :].strip()
        秒数: int | None = None
        if 操作 != "del":
            匹配 = 单用户禁言时长规则.search(参数文本)
            if 匹配:
                数值 = int(匹配.group(1))
                单位 = (匹配.group(2) or "天").lower()
                倍数 = {
                    "秒钟": 1,
                    "秒": 1,
                    "s": 1,
                    "分钟": 60,
                    "分": 60,
                    "m": 60,
                    "小时": 3600,
                    "时": 3600,
                    "h": 3600,
                    "天": 86400,
                    "d": 86400,
                }.get(单位, 60)
                秒数 = max(1, 数值 * 倍数)
            else:
                秒数 = 单用户禁言默认秒数

        return {
            "targets": 提取被艾特用户QQ列表(event),
            "seconds": 秒数,
            "operation": 操作,
            "command": 命令前缀,
        }

    return None


def 构造成员禁言成功回复(event: AstrMessageEvent, 用户列表: list[str]) -> str:
    """禁言成功后提及被禁言成员，避免只回复操作者。"""
    行列表: list[str] = []
    for 用户 in 去重保序(用户列表):
        提及 = f"<@{用户}>"
        行列表.append(f"{提及} 你已经被禁言，请联系群主说明情况")
    return "\n".join(行列表)


def 提取被艾特用户QQ(event: AstrMessageEvent) -> str:
    用户列表 = 提取被艾特用户QQ列表(event)
    return 用户列表[0] if 用户列表 else ""


def 提取被艾特用户QQ列表(event: AstrMessageEvent) -> list[str]:
    忽略用户 = 获取应忽略At用户(event)
    原始消息 = 读取字段(读取字段(event, "message_obj"), "raw_message")
    提及列表 = 读取字段(读取字段(原始消息, "raw_data"), "mentions")
    成员映射 = {}
    if isinstance(提及列表, list):
        # 新版 AstrBot 的 At.qq 取自 mention.id，群管理接口使用 member_openid。
        for 提及 in 提及列表:
            编号 = _踢人提及编号(提及, "id")
            成员 = _踢人提及编号(提及, "member_openid")
            if 读取字段(提及, "is_you") is True or 读取字段(提及, "scope") == "all":
                忽略用户.update((编号, 成员))
            elif 编号 and 成员:
                if 成员映射.setdefault(编号, 成员) != 成员:
                    return []
    结果: list[str] = []
    for 用户 in 获取At用户列表(event):
        成员 = 成员映射.get(用户, 用户)
        if 用户 in 忽略用户 or 成员 in 忽略用户:
            continue
        结果.append(成员)
    return 去重保序(结果)


def 获取应忽略At用户(event: AstrMessageEvent) -> set[str]:
    结果: set[str] = set()
    消息对象 = getattr(event, "message_obj", None)
    bot = getattr(event, "bot", None)
    for 对象 in (event, 消息对象, bot):
        if 对象 is None:
            continue
        for 字段名 in ("self_id", "bot_id", "robot_id", "uin", "qq"):
            用户 = 规范化用户编号(读取字段(对象, 字段名))
            if 用户:
                结果.add(用户)
    return 结果


def 获取At用户列表(event: AstrMessageEvent) -> list[str]:
    结果: list[str] = []
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        for 字段名 in ("message", "components", "content"):
            结果.extend(从消息段提取At用户列表(读取字段(对象, 字段名)))
        for 字段名 in ("message_str", "raw_message"):
            结果.extend(从文本提取At用户列表(读取字段(对象, 字段名)))
    return 去重保序(结果)


def 从消息段提取At用户列表(消息: Any) -> list[str]:
    if 消息 is None:
        return []
    if isinstance(消息, (list, tuple, set)):
        结果: list[str] = []
        for 消息段 in 消息:
            结果.extend(从消息段提取At用户列表(消息段))
        return 结果
    if isinstance(消息, dict):
        结果: list[str] = []
        if 是否At类型值(消息.get("type")):
            用户 = 规范化用户编号(
                消息.get("qq")
                or 读取字段(消息.get("data"), "qq")
                or 读取字段(消息.get("data"), "user_id")
                or 读取字段(消息.get("data"), "member_openid")
                or 读取字段(消息.get("data"), "user_openid")
                or 读取字段(消息.get("data"), "openid")
            )
            if 用户:
                结果.append(用户)
        for 子值 in 消息.values():
            结果.extend(从消息段提取At用户列表(子值))
        return 结果
    if Comp is not None:
        try:
            if isinstance(消息, Comp.At):
                用户 = 规范化用户编号(
                    getattr(消息, "qq", "")
                    or getattr(消息, "member_openid", "")
                    or getattr(消息, "user_openid", "")
                    or getattr(消息, "openid", "")
                )
                return [用户] if 用户 else []
        except Exception:
            pass
    if 是否At类型值(读取字段(消息, "type")):
        用户 = 规范化用户编号(
            读取字段(消息, "qq")
            or 读取字段(消息, "user_id")
            or 读取字段(消息, "member_openid")
            or 读取字段(消息, "user_openid")
            or 读取字段(消息, "openid")
            or 读取字段(读取字段(消息, "data"), "qq")
            or 读取字段(读取字段(消息, "data"), "user_id")
            or 读取字段(读取字段(消息, "data"), "member_openid")
            or 读取字段(读取字段(消息, "data"), "user_openid")
            or 读取字段(读取字段(消息, "data"), "openid")
        )
        return [用户] if 用户 else []
    return []


def 从消息段提取非At文本(消息: Any) -> str:
    if 消息 is None:
        return ""
    if isinstance(消息, str):
        return 消息
    if isinstance(消息, (list, tuple, set)):
        return "".join(从消息段提取非At文本(消息段) for 消息段 in 消息)
    if isinstance(消息, dict):
        if 是否At类型值(消息.get("type")):
            return ""
        消息类型 = str(消息.get("type") or "").strip().lower()
        if 消息类型 in {"text", "plain"}:
            数据 = 消息.get("data")
            if isinstance(数据, dict):
                return str(数据.get("text") or 数据.get("content") or "")
            return str(消息.get("text") or 消息.get("content") or "")
        return ""

    消息类型 = str(读取字段(消息, "type") or "")
    if 是否At类型值(消息类型):
        return ""
    消息类型小写 = 消息类型.lower()
    if 消息类型小写 in {"text", "plain"} or 消息类型小写.endswith((".plain", ".text")):
        return str(读取字段(消息, "text") or 读取字段(消息, "content") or "")
    return ""


def 从文本提取At用户列表(文本: Any) -> list[str]:
    if not isinstance(文本, str) or not 文本:
        return []
    原文 = 文本
    结果: list[str] = []
    for 匹配 in re.finditer(r"\[At:([^\]]+)\]", 原文, re.IGNORECASE):
        用户 = 规范化用户编号(匹配.group(1))
        if 用户:
            结果.append(用户)
    for 匹配 in re.finditer(r"<@!?([A-Za-z0-9_-]{5,64})>", 原文):
        用户 = 规范化用户编号(匹配.group(1))
        if 用户:
            结果.append(用户)
    for 匹配 in re.finditer(r"@[^\s()]{1,80}\(([A-Za-z0-9_-]{5,64})\)", 原文):
        用户 = 规范化用户编号(匹配.group(1))
        if 用户:
            结果.append(用户)
    return 结果


def 清理踢出命令文本(文本: Any) -> str:
    结果 = str(文本 or "")
    结果 = re.sub(r"\[At:[^\]]+\]", "", 结果, flags=re.IGNORECASE)
    结果 = re.sub(r"<@!?[A-Za-z0-9_-]{5,64}>", "", 结果)
    结果 = 结果.replace("＠", "@").strip()
    while 结果.startswith("@"):
        新结果 = re.sub(r"^@[^\s]+\s*", "", 结果, count=1)
        if 新结果 == 结果:
            break
        结果 = 新结果.strip()
    结果 = re.sub(r"\s+", " ", 结果).strip()
    return 结果


def 去重保序(列表: list[str]) -> list[str]:
    结果: list[str] = []
    已见: set[str] = set()
    for 项目 in 列表:
        if 项目 in 已见:
            continue
        已见.add(项目)
        结果.append(项目)
    return 结果


def 规范化用户编号(值: Any) -> str:
    文本 = str(值 or "").strip()
    if not 文本 or 文本.lower() in {"all", "qq_official"}:
        return ""
    return 文本 if 用户编号规则.fullmatch(文本) else ""


async def 处理数字撤回(event: AstrMessageEvent, 配置: Any = None) -> bool:
    if not 是否需要撤回消息(event, 获取消息文本(event)):
        return False
    卡片类型 = 获取卡片撤回类型(event) or "文本"
    群号 = 获取群号(event)
    if not 群号:
        return False
    用户 = 获取撤回发送者标识(event)
    编号 = 获取当前消息编号(event)
    if type(编号) is int and 编号 > 0:
        编号 = str(编号)
    bot = getattr(event, "bot", None)
    if not 用户 or not isinstance(编号, str) or not re.fullmatch(r"[!-~]{1,512}", 编号) or 是本地系统消息(编号):
        logger.warning("广告撤回跳过：类型=%s，原因=identity_missing", 卡片类型)
        return False
    try:
        appid, http = _QQ官方操作通道(bot, 群号)
    except QQ官方群操作错误:
        logger.warning("广告撤回跳过：类型=%s，原因=scope_mismatch", 卡片类型)
        return False
    令牌 = http._token

    def 同一事件() -> bool:
        return (事件客户端匹配(event, bot) and 获取QQ认证通道(bot) is http
                and http._token is 令牌 and str(令牌.app_id) == appid
                and 获取群号(event) == 群号 and 获取撤回发送者标识(event) == 用户
                and str(获取当前消息编号(event)) == 编号)

    if not await 当前群广告拦截是否开启(event, 配置):
        logger.debug("广告撤回跳过：类型=%s，原因=disabled", 卡片类型)
        return False
    去重键 = await 开始消息撤回去重(群号, 编号, appid)
    if not 去重键:
        return False
    撤回成功 = False
    撤回已提交 = False
    try:
        try:
            if not 同一事件():
                raise QQ官方群操作错误("scope_mismatch")
            身份 = await _获取广告撤回身份(event, 群号, 用户, 编号)
            if not 同一事件():
                raise QQ官方群操作错误("scope_mismatch")
        except asyncio.CancelledError:
            raise
        except QQ官方群操作错误 as exc:
            logger.info("广告撤回跳过：类型=%s，原因=%s", 卡片类型, exc.reason)
            return False
        except Exception as exc:
            logger.warning("广告撤回身份核验失败：类型=%s，错误类型=%s，业务码=%s",
                           卡片类型, type(exc).__name__, 获取QQ官方撤回错误码(exc))
            return False
        撤回已提交 = True
        撤回成功 = await 尝试撤回指定群消息(bot, 群号, 编号, 权限上下文=身份)
        if 撤回成功:
            # 在途期间如换群、换号或清理了记录，不把已完成的撤回联动到新作用域。
            if not 同一事件():
                return True
            try:
                _校验消息撤回范围(bot, 群号, 编号, 身份)
            except QQ官方群操作错误:
                return True
            触发次数 = await 记录撤回触发(event)
            if 触发次数:
                禁言秒数 = 计算广告撤回禁言秒数(触发次数)
                # 名片事件的撤回范围不能用于禁言。禁言仍须独立核验机器人和目标成员。
                禁言身份 = 身份 if isinstance(身份, dict) else None
                if await 尝试广告撤回禁言(event, 禁言秒数, 触发次数, 权限上下文=禁言身份):
                    await 发送撤回广告提醒(event)
        await 尝试撤回广告历史消息(event, 权限上下文=身份)
        return 撤回成功
    finally:
        await 结束数字撤回去重(去重键, 撤回成功, 已提交=撤回已提交)


async def 开始消息撤回去重(群号: str, 消息编号: str, appid: str) -> str | None:
    if not 消息编号:
        return None
    去重键 = f"{appid}:{群号}:{消息编号}"

    global 数字撤回处理锁
    if 数字撤回处理锁 is None:
        数字撤回处理锁 = asyncio.Lock()
    当前时间 = time.monotonic()
    async with 数字撤回处理锁:
        for 键, 时间戳 in list(数字撤回完成时间.items()):
            if 当前时间 - 时间戳 >= 数字撤回去重缓存秒数:
                数字撤回完成时间.pop(键, None)
        # 同进程升级还可能有旧版的在途操作或结果未知的请求，保留原防重时限。
        旧键 = f"{群号}:{消息编号}"
        if any(键 in 数字撤回处理中 or 键 in 数字撤回完成时间 for 键 in (去重键, 旧键)):
            return ""
        数字撤回处理中.add(去重键)
    return 去重键


async def 结束数字撤回去重(去重键: str | None, 成功: bool, *, 已提交: bool = False) -> None:
    if not 去重键:
        return
    global 数字撤回处理锁
    if 数字撤回处理锁 is None:
        数字撤回处理锁 = asyncio.Lock()
    async with 数字撤回处理锁:
        数字撤回处理中.discard(去重键)
        # 失败和取消也可能已到达 QQ；同一事件不应立即重放整批请求。
        if 成功 or 已提交:
            数字撤回完成时间[去重键] = time.monotonic()


def 计算广告撤回禁言秒数(触发次数: int) -> int:
    """按同一成员跨群累计的撤回次数递增禁言时长，超过第五次保持 30 天。"""
    次数 = max(1, int(触发次数 or 1))
    return 广告撤回禁言时长表[min(次数, len(广告撤回禁言时长表)) - 1]


def 获取撤回发送者标识(event: AstrMessageEvent) -> str:
    """读取 QQ 官方消息中的成员 OpenID。"""
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        for 字段名 in ("sender", "author", "member", "user"):
            发送者 = 读取字段(对象, 字段名)
            for 标识字段 in (
                "member_openid",
                "user_openid",
                "openid",
                "user_id",
                "qq",
                "id",
            ):
                标识 = 规范化用户编号(读取字段(发送者, 标识字段))
                if 标识:
                    return 标识
        for 标识字段 in (
            "member_openid",
            "user_openid",
            "openid",
            "sender_id",
            "user_id",
            "qq",
        ):
            标识 = 规范化用户编号(读取字段(对象, 标识字段))
            if 标识:
                return 标识
    return ""


def 获取撤回发送者统一标识(event: AstrMessageEvent) -> str:
    """读取可跨 QQ 官方群复用的 user_openid。"""
    消息对象 = getattr(event, "message_obj", None)
    对象列表 = (event, 消息对象)
    标识字段 = ("user_openid", "openid")
    for 对象 in 对象列表:
        if 对象 is None:
            continue
        for 字段名 in ("sender", "author", "member", "user"):
            发送者 = 读取字段(对象, 字段名)
            for 标识字段名 in 标识字段:
                标识 = 规范化用户编号(读取字段(发送者, 标识字段名))
                if 标识:
                    return 标识
        for 标识字段名 in 标识字段:
            标识 = 规范化用户编号(读取字段(对象, 标识字段名))
            if 标识:
                return 标识
    return ""


def 记录当前群成员映射(event: AstrMessageEvent, 群号: str) -> None:
    """从当前官方群消息记录 user_openid 与本群 member_openid。"""
    群号文本 = str(群号 or "").strip()
    if not 群号文本:
        return
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        候选对象 = [对象] + [
            读取字段(对象, 字段名) for 字段名 in ("sender", "author", "member", "user")
        ]
        for 候选 in 候选对象:
            if 候选 is None:
                continue
            成员 = 规范化用户编号(读取字段(候选, "member_openid"))
            用户 = 规范化用户编号(
                读取字段(候选, "user_openid") or 读取字段(候选, "openid")
            )
            if 成员 and 用户:
                记录官方群成员映射(群号文本, 用户, 成员)
                break
        for 字段名 in ("message", "components", "content", "raw_message"):
            记录消息段成员映射(读取字段(对象, 字段名), 群号文本)


def 记录消息段成员映射(消息: Any, 群号: str) -> None:
    if 消息 is None or not 群号:
        return
    if isinstance(消息, (list, tuple, set)):
        for 消息段 in 消息:
            记录消息段成员映射(消息段, 群号)
        return
    if isinstance(消息, dict):
        数据 = 消息.get("data") if isinstance(消息.get("data"), dict) else 消息
        成员 = 规范化用户编号(数据.get("member_openid"))
        用户 = 规范化用户编号(数据.get("user_openid") or 数据.get("openid"))
        if 成员 and 用户:
            记录官方群成员映射(群号, 用户, 成员)
        for 子值 in 消息.values():
            if isinstance(子值, (dict, list, tuple, set)):
                记录消息段成员映射(子值, 群号)
        return
    成员 = 规范化用户编号(getattr(消息, "member_openid", None))
    用户 = 规范化用户编号(
        getattr(消息, "user_openid", None) or getattr(消息, "openid", None)
    )
    if 成员 and 用户:
        记录官方群成员映射(群号, 用户, 成员)




async def 尝试广告撤回禁言(
    event: AstrMessageEvent, 秒数: int, 触发次数: int, *, 权限上下文: dict | None,
) -> bool:
    群号 = 获取群号(event)
    用户标识 = 获取撤回发送者标识(event)
    bot = getattr(event, "bot", None)
    if not 群号 or not 用户标识 or bot is None:
        return False
    try:
        await 使用QQ官方成员禁言接口(bot, 群号, 用户标识, 秒数, "add", 权限上下文=权限上下文)
        return True
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("广告消息已撤回，自动禁言未确认：count=%s, error_type=%s, code=%s",
                       触发次数, type(exc).__name__, 获取QQ官方撤回错误码(exc))
        return False


def 获取撤回发送者提及(event: AstrMessageEvent) -> str:
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        for 字段名 in ("sender", "author", "member", "user"):
            发送者 = 读取字段(对象, 字段名)
            for 标识字段 in ("member_openid", "user_openid", "openid", "user_id", "id"):
                标识 = str(读取字段(发送者, 标识字段) or "").strip()
                if 标识:
                    return (
                        f"<@{标识}>"
                        if not 标识.isdigit() and 用户编号规则.fullmatch(标识)
                        else "发送者"
                    )
        for 字段名 in (
            "member_openid",
            "user_openid",
            "openid",
            "sender_id",
            "user_id",
        ):
            标识 = str(读取字段(对象, 字段名) or "").strip()
            if 标识:
                return (
                    f"<@{标识}>"
                    if not 标识.isdigit() and 用户编号规则.fullmatch(标识)
                    else "发送者"
                )
    return "发送者"


def 构造撤回广告提醒(event: AstrMessageEvent) -> str:
    return f"{获取撤回发送者提及(event)}\n请勿发送此类消息\n如果是小说请联系群主"


async def 发送撤回广告提醒(event: AstrMessageEvent) -> bool:
    if not 是QQ官方机器人(event):
        return False
    文本 = 构造撤回广告提醒(event)
    try:
        from 功能文件.管理功能.基础功能.基础指令 import 帮助功能

        return bool(
            await 帮助功能.发送Markdown键盘消息(
                event,
                文本,
                None,
                自动提及=False,
            )
        )
    except Exception as exc:
        logger.warning(
            "广告撤回提醒发送失败：error_type=%s",
            type(exc).__name__,
        )
        return False


def _当前官方名片原文(event: AstrMessageEvent) -> dict | None:
    """AstrBot 的 PatchedGroupMessage._User 不保留 member_role，原始作者在 raw_data 中。"""
    原始 = 读取字段(读取字段(event, "message_obj"), "raw_message")
    负载 = 读取字段(原始, "raw_data")
    if 负载 is None:
        负载 = 原始
    if not isinstance(负载, dict) or not _是官方名片负载(负载):
        return None
    return 负载


async def _获取广告撤回身份(event: AstrMessageEvent, 群号: str, 用户: str, 编号: str) -> dict | 已核验群消息撤回范围:
    """名片优先核对当前官方事件的真实发送者。缺少身份字段时仍走原有的官方身份查询。"""
    if 是QQ群管理角色(提取事件发送者群角色(event)):
        raise QQ官方群操作错误("target_protected")
    bot = getattr(event, "bot", None)
    appid, http = _QQ官方操作通道(bot, 群号)
    名片 = _当前官方名片原文(event)
    if 名片 is not None:
        作者 = 名片.get("author")
        角色 = 读取字段(作者, "member_role")
        机器人 = 读取字段(作者, "bot")
        if 是QQ群管理角色(角色) or 机器人 is True or 读取字段(作者, "is_you") is True:
            raise QQ官方群操作错误("target_protected")
        成员 = 读取字段(作者, "member_openid")
        if (名片.get("group_openid") not in (None, "", 群号) or 名片.get("id") not in (None, "", 编号)
                or 名片.get("group_id") not in (None, "", 群号)
                or any(str(名片.get(键, appid)) != appid for 键 in ("appid", "app_id"))
                or 成员 not in (None, "", 用户)
                or (callable(getattr(event, "get_sender_id", None)) and event.get_sender_id() not in ("", 用户))
                or not 事件客户端匹配(event, bot)):
            raise QQ官方群操作错误("scope_mismatch")
        if (角色 == "member" and 机器人 is False and 成员 == 用户 and 用户
                and 名片.get("group_openid") == 群号 and 名片.get("id") == 编号):
            from 功能文件.管理功能.基础功能.消息管理 import 消息记录

            限制 = 消息记录.联动撤回限制(群号, appid)
            if 限制:
                raise QQ官方群操作错误(限制)
            令牌 = http._token
            数据库键 = 消息记录._群成员状态上下文()[1]
            清理代次 = 消息记录.群消息清理代次(群号, appid)
            if getattr(getattr(http, "_session", None), "closed", True):
                await http.check_session()
            return 已核验群消息撤回范围(
                appid, 群号, http, 令牌, 数据库键, http._session, 清理代次,
                frozenset((编号,)), time.monotonic(), 广告发送者=用户,
            )
    身份 = await 获取QQ官方群操作身份(bot, 群号, 用户)
    return 校验QQ官方群操作权限(身份, "recall")


def 提取事件发送者群角色(event: AstrMessageEvent) -> str:
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        角色 = 提取对象发送者角色(对象)
        if 角色:
            return 角色
    return ""


def 提取对象发送者角色(对象: Any) -> str:
    if 对象 is None:
        return ""
    for 字段名 in ("author",):
        子对象 = 读取字段(对象, 字段名)
        角色 = 读取首个字段(子对象, ("member_role", "role", "sender_role", "user_role"))
        if 角色:
            return str(角色).strip()

    for 字段名 in ("raw_message", "raw", "payload", "data", "event"):
        原始对象 = 读取字段(对象, 字段名)
        角色 = 提取原始数据发送者角色(原始对象)
        if 角色:
            return 角色

    for 字段名 in ("sender", "member", "user"):
        子对象 = 读取字段(对象, 字段名)
        角色 = 读取首个字段(子对象, ("member_role", "role", "sender_role", "user_role"))
        if 角色:
            return str(角色).strip()

    直接角色 = 读取首个字段(对象, ("member_role", "role", "sender_role", "user_role"))
    if 直接角色:
        return str(直接角色).strip()
    return ""


def 提取原始数据发送者角色(原始对象: Any) -> str:
    if 原始对象 is None:
        return ""
    if isinstance(原始对象, str):
        文本 = 原始对象.strip()
        if not (文本.startswith("{") and "role" in 文本):
            return ""
        try:
            原始对象 = json.loads(文本)
        except Exception:
            return ""
    if not isinstance(原始对象, dict):
        原始对象 = 读取字段(原始对象, "raw_data")
    if not isinstance(原始对象, dict):
        return ""
    for 字段名 in ("author", "d", "data", "event"):
        子对象 = 原始对象.get(字段名)
        角色 = 提取原始数据发送者角色(子对象)
        if 角色:
            return 角色
    for 字段名 in ("sender", "member", "user"):
        子对象 = 原始对象.get(字段名)
        角色 = 提取原始数据发送者角色(子对象)
        if 角色:
            return 角色
    直接角色 = 读取首个字段(
        原始对象, ("member_role", "role", "sender_role", "user_role")
    )
    if 直接角色:
        return str(直接角色).strip()
    return ""


def 读取首个字段(对象: Any, 字段列表: tuple[str, ...]) -> Any:
    for 字段名 in 字段列表:
        值 = 读取字段(对象, 字段名)
        if 值 not in (None, ""):
            return 值
    return None


def 是QQ群管理角色(角色: Any) -> bool:
    return str(角色 or "").strip().lower() in QQ群管理角色集合


def 提取QQ官方机器人群角色(响应: Any) -> str:
    数据 = 响应.get("data") if isinstance(响应, dict) and "data" in 响应 else 响应
    角色 = 数据.get("member_role") if isinstance(数据, dict) else getattr(数据, "member_role", None)
    return 角色 if isinstance(角色, str) and 角色 in {"owner", "admin", "member"} else ""


class QQ官方群操作错误(RuntimeError):
    """群权限失败仅保存固定分类，不携带远端原文或认证资料。"""

    def __init__(self, reason: str):
        self.reason = reason
        self.http_status = 403
        self.code = "unknown"
        self.message = {
            "bot_not_admin": "机器人不是该群管理员，无法执行此操作",
            "target_protected": "群主、管理员和机器人不能执行此成员操作",
            "identity_unknown": "无法从本群消息核实成员身份，暂不能执行此操作",
            "message_unknown": "消息归属未确认，请刷新消息后重试",
            "history_changed": "聊天记录已清理，请重新选择消息",
            "recall_disabled": "该群未授权机器人撤回他人消息",
            "bot_removed": "机器人已不在本群",
            "rate_limited": "操作过于频繁，请稍后重试",
        }.get(reason, "群聊与机器人身份不匹配，请刷新资料后重试")
        super().__init__(self.message)


def _QQ官方操作通道(bot: Any, 群号: str) -> tuple[str, Any]:
    http = 获取QQ认证通道(bot)
    appid = str(getattr(getattr(http, "_token", None), "app_id", "") or "")
    if (http is None or not re.fullmatch(r"[0-9]{4,32}", appid)
            or not isinstance(群号, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", 群号)
            or getattr(http, "is_sandbox", False)):
        raise QQ官方群操作错误("scope_mismatch")
    return appid, http


async def 获取QQ官方群操作身份(
    bot: Any, 群号: str, 成员标识: str = "", *, 机器人身份: dict | None = None,
) -> dict:
    """同一次操作固定认证 AppID/群/Token；不借用网页管理员身份。"""
    appid, http = _QQ官方操作通道(bot, 群号)
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    数据库键 = 消息记录._群成员状态上下文()[1]
    if 机器人身份 is not None:
        _校验QQ官方固定权限(bot, 群号, 机器人身份, "identity")
        身份 = dict(机器人身份)
    else:
        令牌 = http._token

        def 通道仍有效():
            return (获取QQ认证通道(bot) is http and http._token is 令牌 and str(令牌.app_id) == appid
                    and 消息记录._群成员状态上下文()[1] == 数据库键)

        数据 = await 消息记录._请求群资料GET(http, 群资料路由(群号, "bot_state"), 校验通道=通道仍有效)
        if not 通道仍有效():
            raise QQ官方群操作错误("scope_mismatch")
        角色 = 提取QQ官方机器人群角色(数据)
        编号 = 数据.get("member_openid") if isinstance(数据, dict) else None
        if not 角色 or not isinstance(编号, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", 编号):
            raise QQ官方群操作错误("identity_unknown")
        身份 = {"appid": appid, "group_id": 群号, "http": http, "token": http._token,
                "bot_openid": 编号, "bot_role": 角色, "checked_at": time.monotonic(), "database_key": 数据库键}
        _写入短期群缓存(QQ官方机器人权限缓存, (id(bot), 群号), 角色 in {"owner", "admin"}, QQ官方机器人权限缓存秒数, 2048)
    身份.update(member_openid="", member_role="", member_bot=None, self_message=False)
    if 成员标识:
        if not isinstance(成员标识, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", 成员标识):
            raise QQ官方群操作错误("identity_unknown")
        if 成员标识 == 身份["bot_openid"]:
            身份.update(member_openid=成员标识, member_role=身份["bot_role"], member_bot=True)
        else:
            # 成员详情未开放。只采信该成员最近的同群、同应用官方事件。
            会话 = 消息记录._读取作用域会话缓存(群号, "group", appid)
            for 记录 in reversed(会话.get("messages") or []):
                if (记录.get("user_id") != 成员标识 or 记录.get("appid") != appid
                        or 记录.get("chat_type") != "group" or 记录.get("_session") != 群号):
                    continue
                编号 = 记录.get("message_id")
                时间 = 记录.get("ts")
                if (not 编号 or 记录.get("is_self") or type(时间) not in (int, float)
                        or not 0 <= time.time() - 时间 <= 120
                        or not 消息记录._撤回原始成员(记录, 群号, appid, 编号, 成员标识)):
                    raise QQ官方群操作错误("identity_unknown")
                身份.update(member_openid=成员标识, member_role="member", member_bot=False)
                break
            else:
                raise QQ官方群操作错误("identity_unknown")
    _校验QQ官方固定权限(bot, 群号, 身份, "identity")
    return 身份


def 校验QQ官方群操作权限(身份: dict, 操作: str, *, 自身消息: bool = False) -> dict:
    机器人角色 = 身份.get("bot_role")
    if not isinstance(机器人角色, str) or 机器人角色 not in {"owner", "admin", "member"}:
        raise QQ官方群操作错误("identity_unknown")
    if 操作 in {"recall", "mute", "unmute"} and not (操作 == "recall" and 自身消息):
        if 机器人角色 not in {"owner", "admin"}:
            raise QQ官方群操作错误("bot_not_admin")
    if 操作 in {"recall", "mute"} and not (操作 == "recall" and 自身消息):
        if not 身份.get("member_openid") or 身份.get("member_role") not in {"owner", "admin", "member"} or type(身份.get("member_bot")) is not bool:
            raise QQ官方群操作错误("identity_unknown")
        if 身份["member_role"] != "member" or 身份["member_bot"]:
            raise QQ官方群操作错误("target_protected")
    return {**身份, "self_message": 自身消息 is True}


def _校验QQ官方固定权限(bot: Any, 群号: str, 身份: dict | None, 操作: str) -> dict:
    appid, http = _QQ官方操作通道(bot, 群号)
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    if (not isinstance(身份, dict) or 身份.get("database_key") != 消息记录._群成员状态上下文()[1] or 身份.get("appid") != appid or 身份.get("group_id") != 群号
            or 身份.get("http") is not http or 身份.get("token") is not http._token
            or not 0 <= time.monotonic() - 身份.get("checked_at", -1000) <= 120):
        raise QQ官方群操作错误("identity_unknown")
    return 校验QQ官方群操作权限(身份, 操作, 自身消息=身份.get("self_message") is True)


async def 获取QQ官方机器人群角色(bot: Any, 群号: str) -> str:
    """请求 QQ 官方群 bot_state；非官方数字群不走该接口。"""
    群号文本 = str(群号 or "").strip()
    if not 群号文本 or 群号文本.isdigit():
        return ""
    身份 = await 获取QQ官方群操作身份(bot, 群号文本)
    return 身份["bot_role"]


async def QQ官方机器人具备群管权限(
    bot: Any,
    群号: str,
    *,
    未缓存时允许: bool = False,
) -> bool:
    """只有 QQ 官方机器人为群主/管理员时才允许撤回和禁言。"""
    群号文本 = str(群号 or "").strip()
    if not 群号文本 or 群号文本.isdigit():
        return True

    global QQ官方机器人权限锁
    if QQ官方机器人权限锁 is None:
        QQ官方机器人权限锁 = asyncio.Lock()

    缓存键 = (id(bot), 群号文本)
    当前时间 = time.monotonic()
    缓存 = QQ官方机器人权限缓存.get(缓存键)
    if 缓存 and 当前时间 - 缓存[0] < QQ官方机器人权限缓存秒数:
        return 缓存[1]

    async with QQ官方机器人权限锁:
        当前时间 = time.monotonic()
        缓存 = QQ官方机器人权限缓存.get(缓存键)
        if 缓存 and 当前时间 - 缓存[0] < QQ官方机器人权限缓存秒数:
            return 缓存[1]
        try:
            角色 = await 获取QQ官方机器人群角色(bot, 群号文本)
            允许 = 角色 in {"owner", "admin"}
        except Exception as exc:
            允许 = False
            logger.debug(
                "QQ官方机器人群权限获取失败：group_id=%s, error_type=%s",
                群号文本,
                type(exc).__name__,
            )
            角色 = "unknown"
        _写入短期群缓存(QQ官方机器人权限缓存, 缓存键, 允许, QQ官方机器人权限缓存秒数, 2048)
        if not 允许:
            logger.debug(
                "QQ官方机器人群管权限不足：group_id=%s, member_role=%s",
                群号文本,
                角色,
            )
        return 允许


def 是否需要撤回消息(event: AstrMessageEvent, 消息文本: str = "") -> bool:
    if not 是QQ官方机器人(event):
        return False
    return 是否命中广告撤回内容(event, 消息文本)


def 是否命中广告撤回内容(event: Any, 消息文本: str = "") -> bool:
    """仅判定本条可见内容，供现场事件与已核验身份的历史记录共用。"""
    if 是否At消息(event):
        return False
    if 是否网盘分享广告消息(event, 消息文本):
        return True
    if 是否白名单消息(event, 消息文本):
        return False
    if 是否群名片消息(event) or 是否合并转发消息(event) or 是否闪传消息(event):
        return True
    # JSON/Share及官方ARK都是通用卡片；其元信息和ID不充当数字正文。
    if 是否普通分享卡片(event):
        return False
    return 是否需要撤回数字消息(消息文本)


def 是否普通分享卡片(event: Any) -> bool:
    消息对象 = 读取字段(event, "message_obj")
    for 对象 in (event, 消息对象):
        消息 = 读取字段(对象, "message")
        消息段列表 = 消息 if isinstance(消息, (list, tuple)) else [消息]
        if any(获取群管消息段类型(段) in {"json", "share", "unknown"} for 段 in 消息段列表):
            return True
        原始消息 = 读取字段(对象, "raw_message")
        for 负载 in (对象, 原始消息, 读取字段(原始消息, "raw_data")):
            if 包含QQ官方内容类型(负载, 3):
                return True
    return False


def 历史消息仍需广告撤回(记录: Any, *, 群号: str, 用户标识: str, appid: str) -> bool:
    """仅重判同一官方原文；缺失、截断、身份冲突及未知卡片均不联动。"""
    if not isinstance(记录, dict) or (
        记录.get("chat_type") != "group" or 记录.get("_session") != 群号
        or 记录.get("user_id") != 用户标识 or 记录.get("appid") != appid
        or 记录.get("source") != "qq_official" or 记录.get("is_self") or 记录.get("is_bot")
        or 记录.get("member_role") in {"owner", "admin", "群主", "管理员"}
    ):
        return False
    原文 = 记录.get("raw_message")
    if not isinstance(原文, str) or not 原文.strip() or len(原文.encode("utf-8")) > 65536:
        return False
    try:
        原始结构 = json.loads(原文)
    except (ValueError, RecursionError):
        return False
    待检查 = [原始结构]
    for _ in range(8):
        if not 待检查:
            break
        负载 = 待检查.pop()
        if not isinstance(负载, dict):
            continue
        for 字段 in ("d", "data", "raw_data", "payload"):
            子结构 = 负载.get(字段)
            if isinstance(子结构, dict):
                待检查.append(子结构)
        作者 = 负载.get("author")
        if not isinstance(作者, dict):
            continue
        原编号 = 负载.get("id") or 负载.get("message_id")
        原群号 = 负载.get("group_openid")
        原用户 = 作者.get("member_openid") or 作者.get("id")
        原应用 = 负载.get("appid", 负载.get("app_id"))
        if (原编号 != 记录.get("message_id") or 原群号 != 群号 or 原用户 != 用户标识
                or 负载.get("group_id", 群号) != 群号 or (原应用 is not None and 原应用 != appid)
                or 作者.get("member_role") != "member" or 作者.get("bot") is True or 作者.get("is_you") is True):
            continue
        文本 = 负载.get("content")
        文本 = 文本 if isinstance(文本, str) else ""
        消息段 = 负载.get("message")
        历史事件 = SimpleNamespace(
            message_str=文本,
            message_obj=SimpleNamespace(
                message=消息段 if isinstance(消息段, (list, tuple)) else [], raw_message=负载,
            ),
        )
        return 是否命中广告撤回内容(历史事件, 文本)
    return False


def 是否需要撤回数字消息(消息文本: str) -> bool:
    文本 = str(消息文本 or "").strip()
    当前文本 = 文本
    for _ in range(3):
        if 链接规则.search(当前文本):
            return False
        解码文本 = unquote(当前文本)
        if 解码文本 == 当前文本:
            break
        当前文本 = 解码文本
    return bool(数字撤回规则.search(文本))


def 是否网盘分享广告消息(event: AstrMessageEvent, 消息文本: str = "") -> bool:
    if 包含网盘分享广告链接(消息文本):
        return True
    for 文本 in 获取原始文本候选(event):
        if 包含网盘分享广告链接(文本):
            return True

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (消息对象, event):
        for 字段名 in ("message", "content"):
            if 包含网盘分享广告链接(读取字段(对象, 字段名)):
                return True
    return False


def 是否白名单消息(event: AstrMessageEvent, 消息文本: str = "") -> bool:
    from 功能文件.管理功能.小说功能.小说.书耽小说 import 提取书耽详情书号

    if 提取书耽详情书号(event, 消息文本):
        return True
    if 包含QQ阅读小程序白名单(消息文本):
        return True
    if 包含白名单域名(消息文本):
        return True
    for 文本 in 获取原始文本候选(event):
        if 包含QQ阅读小程序白名单(文本):
            return True
        if 包含白名单域名(文本):
            return True

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (消息对象, event):
        消息 = 读取字段(对象, "message")
        if 包含QQ阅读小程序白名单(消息):
            return True
        if 包含白名单域名(消息):
            return True
    return False


def 是否群名片消息(event: AstrMessageEvent) -> bool:
    """识别当前消息的群/好友名片，保留旧入口名供消息分发调用。"""
    消息对象 = getattr(event, "message_obj", None)
    已记录诊断 = False
    for 对象 in (消息对象, event):
        for 原始候选 in (对象, 读取字段(对象, "raw_message")):
            if 包含QQ官方名片消息(原始候选):
                return True
        消息 = 读取字段(对象, "message")
        if 包含群名片消息段(消息):
            return True
        if not 已记录诊断:
            消息段列表 = 消息 if isinstance(消息, (list, tuple)) else [消息]
            for 索引, 消息段 in enumerate(消息段列表):
                if 获取群管消息段类型(消息段) in {"json", "share", "contact", "unknown"}:
                    logger.debug("群名片识别跳过：category=unconfirmed_card, segment_index=%s", 索引)
                    已记录诊断 = True
                    break
    return False


def _是官方名片负载(对象: Any) -> bool:
    消息类型 = 读取字段(对象, "message_type")
    if not ((type(消息类型) is int and 消息类型 == 3)
            or (isinstance(消息类型, str) and 消息类型.strip() == "3")):
        return False
    卡片 = 读取字段(对象, "ark_data")
    return isinstance(卡片, dict) and 卡片.get("ark_type") == "contact_card"


def 包含QQ官方名片消息(对象: Any) -> bool:
    """只沿同条官方原文及当前消息元素读取明确的 contact_card。"""
    待检查 = [对象]
    已检查: set[int] = set()
    while 待检查 and len(已检查) < 128:
        当前对象 = 待检查.pop()
        if 当前对象 is None or id(当前对象) in 已检查:
            continue
        已检查.add(id(当前对象))
        if isinstance(当前对象, (list, tuple)):
            待检查.extend(当前对象[:128])
            continue
        消息类型 = 读取字段(当前对象, "message_type")
        if (type(消息类型) is int and 消息类型 == 103) or (
            isinstance(消息类型, str) and 消息类型.strip() == "103"
        ):
            continue
        if _是官方名片负载(当前对象):
            return True
        for 字段名 in ("raw_data", "msg_elements"):
            子对象 = 读取字段(当前对象, 字段名)
            if 子对象 is not None:
                待检查.append(子对象)
    return False


def 是否合并转发消息(event: AstrMessageEvent) -> bool:
    消息对象 = getattr(event, "message_obj", None)
    官方消息候选 = [event, 消息对象]
    for 对象 in (event, 消息对象):
        原始消息 = 读取字段(对象, "raw_message")
        if 原始消息 is not None:
            官方消息候选.append(原始消息)
    if any(包含QQ官方聊天记录类型(对象) for 对象 in 官方消息候选):
        return True

    for 对象 in (消息对象, event):
        消息 = 读取字段(对象, "message")
        if 包含合并转发消息段(消息):
            return True
    return False


def 是否闪传消息(event: AstrMessageEvent) -> bool:
    for 文本 in 获取原始文本候选(event):
        if 闪传消息规则.fullmatch(文本.strip()):
            return True

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (消息对象, event):
        消息 = 读取字段(对象, "message")
        if 包含闪传标记(消息):
            return True
    return False


def 获取卡片撤回类型(event: AstrMessageEvent) -> str:
    if 是否群名片消息(event):
        return "名片"
    if 是否合并转发消息(event):
        return "合并转发"
    if 是否闪传消息(event):
        return "QQ闪传"
    return ""


def 是否At消息(event: AstrMessageEvent) -> bool:
    名片 = _当前官方名片原文(event)
    提及 = 名片.get("mentions") if 名片 else None
    if isinstance(提及, (list, tuple)) and any(读取字段(项, "is_you") is not True for 项 in 提及):
        return True
    for 文本 in 获取原始文本候选(event):
        去除At机器人文本 = re.sub(r"\[At:qq_official\]", "", 文本)
        if At消息规则.search(去除At机器人文本):
            return True

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (消息对象, event):
        消息 = 读取字段(对象, "message")
        if 包含At消息段(消息):
            return True
    return False


def 获取原始文本候选(event: AstrMessageEvent) -> list[str]:
    消息对象 = getattr(event, "message_obj", None)
    结果: list[str] = []
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        for 字段名 in ("message_str", "raw_message"):
            值 = 读取字段(对象, 字段名)
            if isinstance(值, str) and 值:
                结果.append(值)
    return 结果


def 包含群名片消息段(消息: Any) -> bool:
    if isinstance(消息, (list, tuple)):
        return any(是否群名片消息段(消息段) for 消息段 in 消息)
    return 是否群名片消息段(消息)


def 包含At消息段(消息: Any) -> bool:
    if isinstance(消息, (list, tuple)):
        return any(是否At消息段(消息段) for 消息段 in 消息)
    return 是否At消息段(消息)


def 包含合并转发消息段(消息: Any) -> bool:
    if isinstance(消息, (list, tuple)):
        return any(是否合并转发消息段(消息段) for 消息段 in 消息)
    return 是否合并转发消息段(消息)


def 是否At消息段(消息段: Any) -> bool:
    if isinstance(消息段, dict):
        return 是否At类型值(消息段.get("type"))
    return 是否At类型值(读取字段(消息段, "type"))


def 是否合并转发消息段(消息段: Any) -> bool:
    if isinstance(消息段, dict):
        return 是否合并转发类型值(消息段.get("type"))
    return 是否合并转发类型值(读取字段(消息段, "type"))


def 包含QQ官方聊天记录类型(对象: Any) -> bool:
    """只读取官方群消息结构中的聊天记录类型，避免普通数字误触发。"""
    return 包含QQ官方内容类型(对象, 102)


def 包含QQ官方内容类型(对象: Any, 类型编号: int) -> bool:
    """只沿官方原文及当前消息元素判断；引用内容不作为当前消息。"""
    待检查 = [对象]
    已检查: set[int] = set()
    while 待检查:
        当前对象 = 待检查.pop()
        if 当前对象 is None:
            continue
        标识 = id(当前对象)
        if 标识 in 已检查:
            continue
        已检查.add(标识)
        if isinstance(当前对象, (list, tuple, set)):
            待检查.extend(当前对象)
            continue
        消息类型 = 读取字段(当前对象, "message_type")
        if (type(消息类型) is int and 消息类型 == 类型编号) or (
            isinstance(消息类型, str) and 消息类型.strip() == str(类型编号)
        ):
            return True
        if (type(消息类型) is int and 消息类型 == 103) or (
            isinstance(消息类型, str) and 消息类型.strip() == "103"
        ):
            continue
        for 字段名 in ("msg_elements", "raw_data"):
            子对象 = 读取字段(当前对象, 字段名)
            if 子对象 is not None:
                待检查.append(子对象)
    return False


def 是否QQ官方聊天记录类型值(值: Any) -> bool:
    return (type(值) is int and 值 == 102) or (isinstance(值, str) and 值.strip() == "102")


def 包含闪传标记(值: Any) -> bool:
    """只读取真实文本段，不把卡片字段、ID或对象表示当闪传类型。"""
    if isinstance(值, (list, tuple)):
        return any(包含闪传标记(子值) for 子值 in 值)
    if 获取群管消息段类型(值) not in {"plain", "text"}:
        return False
    数据 = 读取字段(值, "data")
    文本 = 数据.get("text") if isinstance(数据, dict) else 读取字段(值, "text")
    return isinstance(文本, str) and bool(闪传消息规则.fullmatch(文本.strip()))


def 包含白名单域名(值: Any) -> bool:
    if 值 is None:
        return False
    if isinstance(值, (list, tuple, set)):
        return any(包含白名单域名(子值) for 子值 in 值)
    if isinstance(值, dict):
        return any(包含白名单域名(子值) for 子值 in 值.values())
    if not isinstance(值, str):
        return any(
            包含白名单域名(子值)
            for 字段 in ("data", "text", "url", "title", "content")
            if (子值 := 读取字段(值, 字段)) is not None and 子值 is not 值
        )
    当前文本 = 值.replace("\\/", "/")
    for _ in range(3):
        if 白名单域名规则.search(当前文本):
            return True
        解码文本 = unquote(当前文本)
        if 解码文本 == 当前文本:
            break
        当前文本 = 解码文本
    return False


def 包含网盘分享广告链接(值: Any) -> bool:
    if 值 is None:
        return False
    if isinstance(值, (list, tuple, set)):
        return any(包含网盘分享广告链接(子值) for 子值 in 值)
    if isinstance(值, dict):
        return any(包含网盘分享广告链接(子值) for 子值 in 值.values())
    if not isinstance(值, str):
        return any(
            包含网盘分享广告链接(子值)
            for 字段 in ("data", "text", "url", "title", "content")
            if (子值 := 读取字段(值, 字段)) is not None and 子值 is not 值
        )
    当前文本 = 值.replace("\\/", "/")
    for _ in range(3):
        if 网盘分享广告链接规则.search(当前文本):
            return True
        解码文本 = unquote(当前文本)
        if 解码文本 == 当前文本:
            break
        当前文本 = 解码文本
    return False


def 包含QQ阅读小程序白名单(值: Any) -> bool:
    """放行来源明确为 QQ 阅读的小程序/卡片分享，避免误伤正常书籍分享。"""
    if 值 is None:
        return False
    if isinstance(值, (list, tuple, set)):
        return any(包含QQ阅读小程序白名单(子值) for 子值 in 值)
    if isinstance(值, dict):
        小写字段 = {键.lower(): 子值 for 键, 子值 in 值.items() if isinstance(键, str)}
        来源值 = next(
            (
                小写字段.get(键)
                for 键 in ("source", "来源", "source_name", "app_source", "provider")
                if 小写字段.get(键) is not None
            ),
            None,
        )
        来源文本 = re.sub(r"\s+", "", 来源值 if isinstance(来源值, str) else "").strip("\"'")
        if 来源文本 == "QQ阅读":
            卡片字段文本 = " ".join(
                小写字段[键]
                for 键 in (
                    "type",
                    "tag",
                    "title",
                    "summary",
                    "description",
                    "content",
                    "name",
                    "app_name",
                    "appname",
                )
                if isinstance(小写字段.get(键), str)
            ).lower()
            if (
                "小程序" in 卡片字段文本
                or "miniapp" in 卡片字段文本
                or "wechat" in 卡片字段文本
                or (isinstance(小写字段.get("type"), str) and 小写字段["type"].lower() in {"json", "share"})
            ):
                return True
        return any(包含QQ阅读小程序白名单(子值) for 子值 in 值.values())
    if isinstance(值, str):
        return bool(QQ阅读小程序白名单规则.search(值))
    数据 = 读取字段(值, "data")
    return 数据 is not None and 数据 is not 值 and 包含QQ阅读小程序白名单(数据)


def 是否At类型值(值: Any) -> bool:
    for 候选 in (值, 读取字段(值, "value"), 读取字段(值, "name")):
        if not isinstance(候选, str):
            continue
        文本 = 候选.strip().lower()
        if 文本 in {"at", "componenttype.at"}:
            return True
    return False


def 是否合并转发类型值(值: Any) -> bool:
    for 候选 in (值, 读取字段(值, "value"), 读取字段(值, "name")):
        if not isinstance(候选, str):
            continue
        文本 = 候选.strip().lower()
        if 文本 in {"forward", "node", "nodes", "componenttype.forward", "componenttype.node", "componenttype.nodes"}:
            return True
    return False


def 获取群管消息段类型(消息段: Any) -> str:
    值 = 读取字段(消息段, "type")
    for 候选 in (值, 读取字段(值, "value")):
        if isinstance(候选, str):
            return 候选.strip().lower().removeprefix("componenttype.")
    return ""


def 是否群名片消息段(消息段: Any) -> bool:
    # Contact 组件本身已明确为名片，群名片与推荐好友都进入同一撤回流程。
    return 获取群管消息段类型(消息段) == "contact"


def 获取消息文本(event: AstrMessageEvent) -> str:
    候选文本: list[str] = []
    原事件文本 = getattr(event, "message_str", "")
    事件文本 = 清理可见文本(原事件文本) if isinstance(原事件文本, str) else ""
    if 事件文本:
        候选文本.append(事件文本)
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        for 字段名 in ("message", "content"):
            文本 = 转成文本(读取字段(对象, 字段名))
            if 文本 and 文本 not in 候选文本:
                候选文本.append(文本)

    for 文本 in 候选文本:
        if 是否需要撤回数字消息(文本):
            return 文本
    return 候选文本[0] if 候选文本 else ""


async def 尝试撤回指定群消息(
    bot: Any, 群号: str, 消息编号: str, *, 权限上下文: dict | 已核验群消息撤回范围,
) -> bool:
    """只提交同次操作核验过的群消息，QQ 最终裁定权限和时限。"""
    try:
        await 使用QQ官方消息撤回(bot, 消息编号, 群号, 权限上下文=权限上下文)
        try:
            from 功能文件.管理功能.基础功能.消息管理 import 消息记录

            appid, http = _QQ官方操作通道(bot, 群号)
            if isinstance(权限上下文, 已核验群消息撤回范围):
                if (appid != 权限上下文.appid or http is not 权限上下文.客户端
                        or 消息记录._群成员状态上下文()[1] != 权限上下文.数据库键
                        or 消息记录.群消息清理代次(群号, appid) != 权限上下文.清理代次):
                    return True
            elif appid != 权限上下文.get("appid") or 消息记录._群成员状态上下文()[1] != 权限上下文.get("database_key"):
                return True
            await 消息记录.异步标记群消息撤回(群号, 消息编号, appid)
        except Exception as 记录异常:
            logger.debug("自动撤回消息记录标记失败：错误类型=%s", type(记录异常).__name__)
        logger.debug("群消息撤回成功：group_id=%s, message_id=%s", 群号, 消息编号)
        return True
    except Exception as exc:
        logger.warning(
            "群消息撤回失败：group_id=%s, message_id=%s, error_type=%s, http_status=%s, code=%s, reason=%s",
            群号, 消息编号, type(exc).__name__, getattr(exc, "http_status", "unknown"),
            获取QQ官方撤回错误码(exc), getattr(exc, "reason", "request_failed"),
        )
        return False


async def 尝试撤回广告历史消息(
    event: AstrMessageEvent, *, 权限上下文: dict | 已核验群消息撤回范围,
) -> None:
    """只在广告身份/权限检查后调用；包含触发消息在内最多取最近 30 条。"""
    群号 = 获取群号(event)
    用户标识 = 获取撤回发送者标识(event)
    当前消息 = str(获取当前消息编号(event) or "").strip()
    bot = getattr(event, "bot", None)
    if not 群号 or not 用户标识 or not 当前消息 or bot is None:
        return
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录

        appid, _ = _QQ官方操作通道(bot, 群号)
        if not 事件客户端匹配(event, bot):
            return
        if isinstance(权限上下文, 已核验群消息撤回范围):
            if 权限上下文.广告发送者 != 用户标识 or 当前消息 not in 权限上下文.消息编号:
                return
            _校验消息撤回范围(bot, 群号, 当前消息, 权限上下文)
        elif 权限上下文.get("member_openid") != 用户标识:
            return
        消息编号列表 = await 消息记录.获取群成员最近消息编号(
            群号, 用户标识, 当前消息, 广告联动撤回上限,
            appid=appid,
            历史过滤=partial(历史消息仍需广告撤回, 群号=群号, 用户标识=用户标识, appid=appid),
        )
    except Exception as exc:
        logger.warning(
            "广告历史撤回查询失败：group_id=%s, user_id=%s, error_type=%s",
            群号, 用户标识, type(exc).__name__,
        )
        return
    历史消息 = [编号 for 编号 in 消息编号列表 if 编号 != 当前消息][:广告联动撤回上限 - 1]
    if isinstance(权限上下文, 已核验群消息撤回范围):
        # 仅接受服务端窗口中同一成员、原始作者和广告内容均复核通过的记录。
        权限上下文 = 权限上下文._replace(消息编号=frozenset(历史消息))
    并发限制 = asyncio.Semaphore(3)

    async def 撤回一条(编号: str) -> bool | None:
        async with 并发限制:
            去重键 = await 开始消息撤回去重(群号, 编号, appid)
            if not 去重键:
                return None
            成功 = False
            try:
                成功 = await 尝试撤回指定群消息(bot, 群号, 编号, 权限上下文=权限上下文)
                return 成功
            finally:
                await 结束数字撤回去重(去重键, 成功, 已提交=True)

    结果 = await asyncio.gather(*(撤回一条(编号) for 编号 in 历史消息))
    logger.info(
        "广告历史联动撤回：group_id=%s, user_id=%s, 历史候选=%s, 成功=%s, 失败=%s, 去重跳过=%s, 总条数上限=%s",
        群号, 用户标识, len(历史消息), 结果.count(True), 结果.count(False),
        结果.count(None), 广告联动撤回上限,
    )


async def 记录撤回触发(event: AstrMessageEvent) -> int:
    群号 = 获取群号(event)
    用户QQ = 获取撤回发送者统一标识(event) or 获取撤回发送者标识(event)
    if not 群号 or not 用户QQ:
        logger.info("广告撤回计数跳过：缺少群或成员标识")
        return 0

    计数键 = 用户QQ
    当前次数 = 数字撤回触发次数.get(计数键, 0) + 1
    数字撤回触发次数[计数键] = 当前次数
    logger.info(
        "广告撤回触发计数：group_id=%s, user_id=%s, count=%s",
        群号,
        用户QQ,
        当前次数,
    )
    return 当前次数


def 获取当前消息编号(event: AstrMessageEvent) -> Any:
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (消息对象, event):
        if 对象 is None:
            continue
        if isinstance(对象, dict):
            消息编号 = 对象.get("message_id") or 对象.get("id")
        else:
            消息编号 = getattr(对象, "message_id", None) or getattr(对象, "id", None)
        if 消息编号:
            return 消息编号
    return None


def 获取群号(event: AstrMessageEvent) -> str:
    方法 = getattr(event, "get_group_id", None)
    if callable(方法):
        try:
            值 = 方法()
        except Exception:
            值 = None
        if inspect.isawaitable(值):
            if inspect.iscoroutine(值):
                try:
                    值.close()
                except Exception:
                    pass
            值 = None
        if 值:
            群号 = 提取安全群号(值)
            if 群号:
                记录当前群成员映射(event, 群号)
                return 群号

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        值 = (
            读取字段(对象, "group_openid")
            or 读取字段(对象, "group_id")
            or 读取字段(对象, "group")
        )
        if isinstance(值, dict):
            值 = 值.get("group_openid") or 值.get("group_id") or 值.get("id")
        群号 = 提取安全群号(值)
        if 群号:
            记录当前群成员映射(event, 群号)
            return 群号
    return ""


def 提取安全群号(值: Any) -> str:
    if inspect.isawaitable(值):
        if inspect.iscoroutine(值):
            try:
                值.close()
            except Exception:
                pass
        return ""
    if callable(值):
        return ""
    文本 = str(值 or "").strip()
    if (
        not 文本
        or "coroutine object" in 文本.lower()
        or "generator object" in 文本.lower()
    ):
        return ""
    if re.search(r"<[^>]+ object at 0x[0-9a-f]+>", 文本, re.IGNORECASE):
        return ""
    return 文本


def 获取发送者QQ(event: AstrMessageEvent) -> str:
    for 方法名 in ("get_sender_id", "get_user_id"):
        方法 = getattr(event, 方法名, None)
        if callable(方法):
            值 = 方法()
            if 值:
                return str(值)

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        值 = (
            读取字段(对象, "sender_id")
            or 读取字段(对象, "user_id")
            or 读取字段(对象, "sender")
        )
        if isinstance(值, dict):
            值 = 值.get("user_id") or 值.get("id")
        if 值:
            return str(值)
    return ""


def 读取字段(对象: Any, 字段名: str) -> Any:
    if isinstance(对象, dict):
        return 对象.get(字段名)
    return getattr(对象, 字段名, None)


def 转成文本(值: Any) -> str:
    if 值 is None:
        return ""
    if isinstance(值, str):
        return 清理可见文本(值)
    if isinstance(值, list):
        return 清理可见文本("".join(转消息段文本(消息段) for 消息段 in 值))
    if isinstance(值, dict):
        return 清理可见文本(转消息段文本(值))
    return ""


def 清理可见文本(文本: str) -> str:
    文本 = re.sub(r"\[At:[^\]]+\]", "", 文本)
    文本 = re.sub(r"<@!?[A-Za-z0-9_-]{5,64}>", "", 文本)
    return 文本.strip()


def 转消息段文本(消息段: Any) -> str:
    if 获取群管消息段类型(消息段) not in {"text", "plain"}:
        return ""
    数据 = 读取字段(消息段, "data")
    文本 = 数据.get("text") if isinstance(数据, dict) else 读取字段(消息段, "text")
    return 文本 if isinstance(文本, str) else ""


class QQ官方撤回错误(RuntimeError):
    """只保留受控状态，不把上游原文、认证信息带入异常。"""

    def __init__(self, reason: str, http_status: int | None = None, code: str = "unknown"):
        super().__init__("QQ 官方撤回请求未确认成功")
        self.reason = reason
        self.http_status = http_status if http_status is not None else "unknown"
        self.code = code


class 已核验群消息撤回范围(NamedTuple):
    """只允许已核验的官方广告事件或确认移除后选定的本群消息，不授予禁言等权限。"""
    appid: str
    群号: str
    客户端: Any
    令牌: Any
    数据库键: str
    认证会话: Any
    清理代次: tuple[int, int]
    消息编号: frozenset[str]
    创建时间: float
    广告发送者: str = ""
    校验通道: Callable[[], bool] | None = None


def _校验消息撤回范围(bot: Any, 群号: str, 编号: str, 范围: Any) -> None:
    if not isinstance(范围, 已核验群消息撤回范围):
        _校验QQ官方固定权限(bot, 群号, 范围, "recall")
        if "recall_generation" in 范围:
            from 功能文件.管理功能.基础功能.消息管理 import 消息记录

            if 消息记录.群消息清理代次(群号, 范围["appid"]) != 范围["recall_generation"]:
                raise QQ官方群操作错误("history_changed")
        return
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    appid, http = _QQ官方操作通道(bot, 群号)
    if (appid != 范围.appid or 群号 != 范围.群号 or 编号 not in 范围.消息编号
            or http is not 范围.客户端 or http._token is not 范围.令牌
            or (范围.校验通道 is not None and not 范围.校验通道())
            or not 0 <= time.monotonic() - 范围.创建时间 <= 120
            or 消息记录._群成员状态上下文()[1] != 范围.数据库键
            or getattr(http, "_session", None) is not 范围.认证会话 or getattr(范围.认证会话, "closed", True)):
        raise QQ官方群操作错误("scope_mismatch")
    if 消息记录.群消息清理代次(群号, appid) != 范围.清理代次:
        raise QQ官方群操作错误("history_changed")
    限制 = 消息记录.联动撤回限制(群号, appid)
    if 限制:
        raise QQ官方群操作错误(限制)


async def 使用QQ官方消息撤回(bot: Any, 消息编号: Any, 群号: str = "", *, 权限上下文: dict | 已核验群消息撤回范围 | None = None) -> bool:
    """复用官方认证会话；只按明确 HTTP 响应确认，不自动重放 DELETE。"""
    群号文本 = str(群号 or "").strip()
    消息编号文本 = str(消息编号 or "").strip()
    if 是本地系统消息(消息编号文本):
        raise QQ官方撤回错误("local_system_event")
    if (not 用户编号规则.fullmatch(群号文本) or not 消息编号文本
            or len(消息编号文本) > 512
            or any(ord(字符) < 33 or 127 <= ord(字符) <= 159 for 字符 in 消息编号文本)):
        raise QQ官方撤回错误("invalid_parameters")
    appid, http客户端 = _QQ官方操作通道(bot, 群号文本)
    _校验消息撤回范围(bot, 群号文本, 消息编号文本, 权限上下文)
    await http客户端.check_session()
    _校验消息撤回范围(bot, 群号文本, 消息编号文本, 权限上下文)
    # 官方群消息撤回接口为 10 QPS；网页与广告撤回共用调度，留出间隔余量。
    调度 = QQ官方撤回调度.setdefault(appid, {"lock": asyncio.Lock(), "last": 0.0})
    async with 调度["lock"]:
        等待秒数 = QQ官方撤回请求间隔秒 - (time.monotonic() - 调度["last"])
        if 等待秒数 > 0:
            await asyncio.sleep(等待秒数)
        调度["last"] = time.monotonic()
    _校验消息撤回范围(bot, 群号文本, 消息编号文本, 权限上下文)
    return await _单次请求撤回(http客户端, 群号文本, 消息编号文本, 群消息=True)


async def _单次请求撤回(http客户端: Any, 会话标识: str, 消息编号: str, *, 群消息: bool) -> bool:
    """调用方已核实消息归属和权限。只借用认证连接池，在发送前复核当前认证头。"""
    主机 = "sandbox.api.sgroup.qq.com" if http客户端.is_sandbox else "api.bot.qq.com"
    路径 = "groups" if 群消息 else "users"
    地址 = f"https://{主机}/v2/{路径}/{quote(会话标识, safe='')}/messages/{quote(消息编号, safe='')}"
    请求头 = dict(http客户端._headers)
    令牌 = http客户端._token
    访问令牌 = getattr(令牌, "access_token", None)
    if (not isinstance(访问令牌, str) or not 访问令牌.strip()
            or 请求头.get("Authorization") != "QQBot " + 访问令牌
            or str(请求头.get("X-Union-Appid") or "") != str(令牌.app_id)):
        raise QQ官方撤回错误("authentication_missing")
    状态 = None
    try:
        # aiohttp 3.14 默认会重试幂等 DELETE。独立会话借用 SDK 连接池，
        # 仅关闭本次自动重试，不改变共享 SDK 会话或关闭其连接器。
        async with aiohttp.ClientSession(
            connector=http客户端._session.connector, connector_owner=False,
        ) as 撤回会话:
            撤回会话._retry_connection = False
            async with 撤回会话.request(
                "DELETE", 地址, headers=请求头,
                timeout=aiohttp.ClientTimeout(total=20), allow_redirects=False,
            ) as 响应:
                状态 = 响应.status
                内容 = bytearray()
                async for 块 in 响应.content.iter_chunked(8192):
                    内容.extend(块)
                    if len(内容) > 65536:
                        raise QQ官方撤回错误("response_too_large", 状态)
                数据 = None
                if 内容.strip():
                    try:
                        数据 = json.loads(内容)
                    except (ValueError, UnicodeError):
                        raise QQ官方撤回错误("invalid_response", 状态) from None
                    if not isinstance(数据, dict):
                        raise QQ官方撤回错误("invalid_response", 状态)
                业务码 = 获取QQ官方撤回错误码(数据)
                if 群消息 and 业务码 == "40064010":
                    return True
                if 状态 not in (200, 204) or (数据 is not None and not 撤回响应成功(数据)):
                    原因 = {
                        "40061001": "invalid_parameters", "40062003": "permission_denied",
                        "40064004": "message_expired", "40064009": "recalled_by_other",
                        "40064010": "already_recalled", "50065001": "recall_failed",
                    }.get(业务码, "upstream_error")
                    raise QQ官方撤回错误(原因, 状态, 业务码)
                return True
    except QQ官方限流错误:
        raise QQ官方撤回错误("rate_limited", 429) from None
    except QQ官方撤回错误:
        raise
    except asyncio.TimeoutError:
        raise QQ官方撤回错误("request_timeout", 状态) from None
    except (aiohttp.ClientError, ConnectionError):
        raise QQ官方撤回错误("connection_error", 状态) from None


def 获取QQ官方撤回错误码(错误: Any) -> str:
    from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方错误码
    零码 = None
    for 字段 in ("err_code", "code", "error_code"):
        值 = 错误.get(字段) if isinstance(错误, dict) else getattr(错误, 字段, None)
        码 = 获取QQ官方错误码(值)
        if 码 == "0":
            零码 = 码
        elif 码 is not None:
            return 码
    return 零码 or "unknown"


def 撤回响应成功(响应: Any) -> bool:
    """空响应由HTTP确认；JSON成功码仅接受整数0或字符串0。"""
    if not isinstance(响应, dict):
        return False
    状态 = 响应.get("status", "")
    if not isinstance(状态, str) or 状态.strip().lower() not in {"", "ok", "success"}:
        return False
    for 字段 in ("err_code", "code", "retcode"):
        if 字段 in 响应 and 响应[字段] not in (None, ""):
            值 = 响应[字段]
            if not ((type(值) is int and 值 == 0) or (type(值) is str and 值 == "0")):
                return False
    if "success" in 响应 and 响应["success"] is not True:
        return False
    return True


def 构造QQ官方成员禁言请求体(
    用户列表: list[str],
    操作: str,
    禁言到期时间: str | None = None,
) -> dict[str, Any]:
    if 操作 not in {"add", "update", "del"}:
        raise ValueError("不支持的成员禁言操作")

    成员列表: list[dict[str, str]] = []
    for 用户 in 去重保序([规范化用户编号(项目) for 项目 in 用户列表]):
        if not 用户:
            continue
        成员: dict[str, str] = {"op": 操作, "member_openid": 用户}
        if 操作 in {"add", "update"} and 禁言到期时间:
            成员["mute_expire_at"] = 禁言到期时间
        成员列表.append(成员)
    return {"members": 成员列表}


def 生成QQ官方禁言到期时间(秒数: int) -> str:
    北京时区 = timezone(timedelta(hours=8))
    到期时间 = datetime.now(北京时区) + timedelta(seconds=max(1, int(秒数)))
    return 到期时间.isoformat(timespec="seconds")




async def 使用QQ官方成员禁言接口(
    bot: Any, 群OpenID: str, 用户OpenID: str, 秒数: int, 操作: str,
    *, 权限上下文: dict | None = None,
) -> bool:
    appid, http客户端 = _QQ官方操作通道(bot, 群OpenID)
    if 权限上下文 is None or 权限上下文.get("member_openid") != 用户OpenID:
        权限上下文 = await 获取QQ官方群操作身份(bot, 群OpenID, 用户OpenID)
    _校验QQ官方固定权限(bot, 群OpenID, 权限上下文, "unmute" if 操作 == "del" else "mute")
    到期时间 = None if 操作 == "del" else 生成QQ官方禁言到期时间(秒数)
    请求体 = 构造QQ官方成员禁言请求体([用户OpenID], 操作, 到期时间)
    await http客户端.check_session()
    _校验QQ官方固定权限(bot, 群OpenID, 权限上下文, "unmute" if 操作 == "del" else "mute")
    请求头 = dict(getattr(http客户端, "_headers", {}) or {})
    访问令牌 = getattr(http客户端._token, "access_token", None)
    if (str(getattr(http客户端._token, "app_id", "")) != appid
            or str(请求头.get("X-Union-Appid") or "") != appid
            or not isinstance(访问令牌, str) or not 访问令牌.strip()
            or 请求头.get("Authorization") != "QQBot " + 访问令牌
            or getattr(getattr(http客户端, "_session", None), "closed", True)):
        raise QQ官方群操作错误("scope_mismatch")
    # 统一实际发送限流；额度不足立即拒绝，不延后提交消耗操作。
    # POST 仅提交一次，避开 SDK 对未知连接结果的请求重放。
    _校验QQ官方固定权限(bot, 群OpenID, 权限上下文, "unmute" if 操作 == "del" else "mute")
    async with http客户端._session.request(
        "POST", "https://api.bot.qq.com/v2/groups/%s/restrict_chat_setting" % 群OpenID,
        headers=请求头, json=请求体, timeout=aiohttp.ClientTimeout(total=20), allow_redirects=False,
    ) as 响应:
        内容 = bytearray()
        async for 块 in 响应.content.iter_chunked(4096):
            内容.extend(块)
            if len(内容) > 16 * 1024:
                raise QQ官方撤回错误("response_too_large", 响应.status)
        数据 = {}
        if 内容.strip():
            try:
                数据 = json.loads(内容)
            except (ValueError, UnicodeError):
                raise QQ官方撤回错误("invalid_response", 响应.status) from None
        if 响应.status != 200 or not 撤回响应成功(数据):
            raise QQ官方撤回错误("mute_failed", 响应.status, 获取QQ官方撤回错误码(数据))
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    消息记录.失效群禁言状态(群OpenID, appid)
    return True



async def 执行成员禁言(
    bot: Any,
    群号: str,
    用户QQ: str,
    秒数: int,
    操作: str = "add",
) -> bool:
    """只使用 QQ 官方成员禁言接口。"""
    群号文本 = str(群号 or "").strip()
    用户文本 = str(用户QQ or "").strip()
    return await 使用QQ官方成员禁言接口(
        bot,
        群号文本,
        用户文本,
        秒数,
        操作,
    )

