"""机器人选择、运行采样和工作台总览。"""

from __future__ import annotations

import re
import threading
import time
from typing import Any

from aiohttp import web

from .. import 帮助网页后端 as 核心
from . import 任务调度, 配置管理
from .传输 import JSON结果

# 系统计数器属于同一台主机。多个窗口同时采样时复用一份短时结果，
# 避免反复重置 CPU 差分起点；此处不缓存机器人、网盘或数据库数据。
_资源采样锁 = threading.Lock()
_资源采样时间 = 0.0
_资源采样结果: dict[str, Any] = {}


def _读取服务器资源() -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.基础指令 import 状态功能

    global _资源采样时间, _资源采样结果
    with _资源采样锁:
        if not _资源采样结果 or time.monotonic() - _资源采样时间 >= 0.5:
            资源 = {
                "runtime": 状态功能.格式化系统运行时间(),
                "cpu": 状态功能.格式化系统CPU(),
                "memory": 状态功能.格式化系统内存(),
                "disk": 状态功能.格式化磁盘信息(),
                "os": 状态功能.获取操作系统名称(),
            }
            _资源采样结果 = {"server": 资源, "updated_at": int(time.time())}
            _资源采样时间 = time.monotonic()
        return _资源采样结果


def _读取运行服务状态() -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 已配置运行状态数据库
    from 功能文件.管理功能.网盘功能 import 网盘Cookie

    配置 = 核心._当前作用域配置()
    已配置 = 已配置运行状态数据库(配置)
    try:
        网盘 = 网盘Cookie.读取运行页网盘状态(配置)
    except Exception as exc:
        核心.logger.warning("运行页网盘状态读取失败：错误类型=%s", type(exc).__name__)
        return {"database": "异常" if 已配置 else "未配置", "pans": None}
    # 已配置时，成功读取网盘状态已验证数据库可用，无需再开连接探测。
    return {"database": "正常" if 已配置 else "未配置", "pans": 网盘}


async def _处理运行状态(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    try:
        if request.query.get("services") == "1":
            数据 = await 任务调度._控制台线程执行(_读取运行服务状态)
        else:
            数据 = await 任务调度.执行资源采样(_读取服务器资源)
        if request.query.get("diagnostics") == "1":
            from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

            from . import 消息查询

            # 只输出定长计数，避免按会话、用户或请求地址建立额外的常驻统计表。
            数据 = {
                **数据,
                "backend": {
                    "workers": 任务调度.读取线程统计(),
                    "queries": 消息查询.读取查询统计(),
                    "read_pool": 运行状态数据库.读取查询池统计(),
                },
            }
        return JSON结果(
            {"ok": True, "version": 核心.控制台版本, **数据},
            headers={"Cache-Control": "private, no-store"},
        )
    except Exception as exc:
        核心.logger.warning("控制台运行状态读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "运行状态暂时不可用")


def _读取控制台数据(登录用户名: str = "") -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 只读查询批次

    with 只读查询批次():
        return _组装工作台(登录用户名)


def _组装工作台(登录用户名: str) -> dict[str, Any]:
    from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
        已配置运行状态数据库,
        读取批次连接状态,
    )
    from 功能文件.管理功能.小说功能.功能 import 小说功能开关
    from 功能文件.管理功能.网盘功能 import (
        UC网盘,
        夸克网盘,
        百度网盘,
        网盘Cookie,
    )

    配置 = 核心._当前作用域配置()
    数据库已配置 = 已配置运行状态数据库(配置)
    数据库状态 = 读取批次连接状态(配置)
    数据库展示配置 = 核心.获取控制台会话配置快照(配置)["database_settings"]
    QQ登录态摘要: dict[str, Any] = {"configured": False}
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        QQ登录态摘要 = {"editable": 数据库已配置, **QQ阅读.读取QQ阅读账号列表(配置)}
    except Exception as exc:
        核心.logger.warning("帮助控制台 QQ阅读状态读取失败：错误类型=%s", type(exc).__name__)
    小说控制台状态 = 小说功能开关.读取小说功能控制台状态(配置)
    状态 = 小说控制台状态["platforms"]
    平台列表 = [
        {
            "key": 功能名,
            "name": 小说功能开关.功能显示名.get(功能名, 功能名),
            "enabled": bool(状态.get(功能名, True)),
        }
        for 功能名 in 状态
    ]
    网盘定义 = (
        ("UC", "UC网盘", UC网盘.读取UC上传目录),
        ("夸克", "夸克网盘", 夸克网盘.读取夸克上传目录),
        ("百度", "百度网盘", 百度网盘.读取百度上传目录),
    )
    try:
        当前网盘, 摘要 = 网盘Cookie.读取控制台网盘快照(配置)
    except Exception as exc:
        核心.logger.warning("帮助控制台网盘摘要读取失败：错误类型=%s", type(exc).__name__)
        # 数据异常时仍能进入设置修复连接，但不把默认值当作真实账号或开关展示。
        当前网盘, 摘要 = "", {}
        if 数据库已配置:
            数据库状态 = "异常"
    网盘列表 = [
        {
            "key": 标识,
            "name": 名称,
            **摘要[标识],
            "directory": str(读取目录(配置) or ""),
            "active": 标识 == 当前网盘,
        }
        for 标识, 名称, 读取目录 in 网盘定义
        if 标识 in 摘要
    ]

    host, port = 核心._读取监听配置(配置)
    配置摘要 = 配置管理._读取插件配置摘要()
    管理员字段 = next(
        (字段 for 字段 in 配置摘要.get("fields", []) if 字段.get("key") == "group_file_cleanup_admin_qq"),
        {},
    )
    采样 = _读取服务器资源()
    return {
        "ok": True,
        "version": 核心.控制台版本,
        "updated_at": 采样["updated_at"],
        "auth": {
            "username": str(登录用户名 or "管理员"),
            "role": "控制台管理员",
            "admin_count": int(管理员字段.get("count") or 0),
        },
        "database": {
            "configured": 数据库已配置,
            "status": 数据库状态,
            "address": str(数据库展示配置.get("database_host") or ""),
            "port": str(数据库展示配置.get("database_port") or ""),
            "username": str(数据库展示配置.get("database_user") or ""),
            "name": str(数据库展示配置.get("database_name") or ""),
            "password_configured": bool(数据库展示配置.get("database_password")),
        },
        "novels": {
            "global_enabled": bool(小说控制台状态["global_enabled"]),
            "test_mode": bool(小说控制台状态["test_mode"]),
            "editable": 数据库已配置,
            "platforms": 平台列表,
            "order_revision": 小说控制台状态.get("order_revision", ""),
        },
        "pans": {
            "active": 当前网盘,
            "editable": 数据库已配置,
            "config_editable": bool(配置摘要.get("editable")),
            "items": 网盘列表,
        },
        "server": {
            "listen": f"{host}:{port}",
            "address": 核心._计算帮助网页地址(配置),
            **采样["server"],
        },
        "config": {
            "help_web_host": host,
            "help_web_port": port,
            "custom_domain": bool(核心._规范化公开地址(核心._读取帮助网页字段(配置, "help_web_domain"))),
            "auth_mode": "账号密码 + 会话 Cookie",
            **配置摘要,
        },
        "qq_reader": QQ登录态摘要,
    }


async def _处理控制台数据(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    try:
        数据 = await 任务调度._控制台线程执行(_读取控制台数据, 核心._读取当前控制台身份(request))
        return JSON结果(数据, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        核心.logger.warning("帮助控制台数据读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "控制台数据暂时不可用")


async def _读取控制台机器人列表(*, 仅缓存: bool, 分项: str = "") -> list[dict[str, Any]]:
    """供已授权的选择页和刷新接口共用，首屏不触发 QQ 请求或数据库查询。"""
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    # 统计只需要当前机器人集合，不能因某个 QQ 实例的网络超时而推迟。
    资料列表 = await 消息记录.获取机器人资料列表(仅缓存=仅缓存 or 分项 == "stats")
    字段 = (
        ("appid",)
        if 分项 == "stats"
        else (
            "appid",
            "platform_id",
            "id",
            "username",
            "avatar",
            "status",
            "profile_status",
        )
    )
    资料列表 = [{键: str(资料.get(键) or "") for 键 in 字段} for 资料 in 资料列表 if isinstance(资料, dict)]
    if 分项 == "profiles":
        return 资料列表
    try:
        统计列表 = await 消息记录.获取机器人消息统计(
            [项["appid"] for 项 in 资料列表],
            仅缓存=仅缓存,
        )
        if not isinstance(统计列表, dict):
            统计列表 = {}
    except Exception as 统计异常:
        核心.logger.debug("帮助控制台机器人统计读取失败：错误类型=%s", type(统计异常).__name__)
        统计列表 = {}
    for 项 in 资料列表:
        项["stats"] = 统计列表.get(
            项["appid"],
            {
                "group_count": None,
                "user_count": None,
                "status": "unavailable",
            },
        )
    return 资料列表


async def _处理机器人资料(request: web.Request) -> JSON结果:
    """返回 QQ 官方机器人公开资料；首屏只取本地快照。"""
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    目标AppID = str(request.query.get("appid") or "").strip()
    if 目标AppID and not re.fullmatch(r"[0-9]{4,32}", 目标AppID):
        return 核心._控制台错误(400, "机器人参数无效")
    仅缓存 = request.query.get("summary") == "1"
    try:
        分项 = "" if 仅缓存 else request.query.get("part", "")
        资料列表 = await _读取控制台机器人列表(仅缓存=仅缓存, 分项=分项)
        资料 = (
            next((项 for 项 in 资料列表 if 项.get("appid") == 目标AppID), {})
            if 目标AppID
            else next(iter(资料列表), {})
        )
        return JSON结果(
            {
                "ok": True,
                "profile": 资料,
                "profiles": 资料列表,
                "version": 核心.控制台版本,
                "auth": {"username": 核心._读取当前控制台身份(request)},
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.debug("帮助控制台机器人资料读取失败：错误类型=%s", type(exc).__name__)
        if 仅缓存:
            return 核心._控制台错误(500, "机器人列表暂时不可用")
        return JSON结果(
            {"ok": True, "profile": {}, "profiles": [], "version": 核心.控制台版本},
            headers={"Cache-Control": "no-store"},
        )
