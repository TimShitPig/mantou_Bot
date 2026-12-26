"""QQ 阅读账号、网页扫码与 App 登录。"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Any

from aiohttp import web

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import (
    获取当前机器人AppID,
)

from .. import 帮助网页后端 as 核心
from . import 任务调度
from .传输 import JSON结果


async def _处理QQ阅读登录态(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        摘要 = await 任务调度._控制台线程执行(QQ阅读.读取QQ阅读账号列表, 核心._当前作用域配置())
        return 核心._账号JSON({"ok": True, "editable": 核心._数据库会话可用(), **摘要})
    except Exception as exc:
        核心.logger.warning("帮助控制台 QQ阅读账号读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "QQ阅读账号读取失败")


QQ阅读重登失败文案 = "重新登录失败，请使用原QQ阅读账号"


def _QQ阅读重登账号ID(数据: dict[str, Any] | None) -> str:
    账号ID = (数据 or {}).get("account_id", "")
    if not isinstance(账号ID, str) or (账号ID and not re.fullmatch(r"qr_[a-f0-9]{20}", 账号ID)):
        raise ValueError("QQ阅读账号参数无效")
    return 账号ID


async def _处理QQ阅读登录态保存(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，账号未保存")
    数据 = await 核心._读取请求JSON(request)
    if not 数据:
        return 核心._控制台错误(400, "账号参数无效")
    文本 = str(数据.get("cookie") or "").strip()
    if not 文本:
        文本 = json.dumps({"ywguid": 数据.get("ywguid"), "ywkey": 数据.get("ywkey")})
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        账号ID = _QQ阅读重登账号ID(数据)
        登录态 = QQ阅读.解析QQ阅读Cookie(文本)
        if not 登录态:
            return 核心._控制台错误(400, "QQ阅读登录态格式无效")
        配置 = 核心.获取控制台会话配置快照()
        try:
            摘要 = await 任务调度._控制台线程执行(QQ阅读.保存QQ阅读账号, 配置, 登录态, 账号ID)
        except QQ阅读.QQ阅读重登账号错误:
            return 核心._控制台错误(409, QQ阅读重登失败文案)
        try:
            摘要 = await asyncio.wait_for(
                QQ阅读.刷新QQ阅读账号资料(配置, 账号ID or 摘要["selected_id"]), timeout=20
            )
        except Exception as exc:
            核心.logger.debug("QQ阅读新账号资料暂未更新：错误类型=%s", type(exc).__name__)
        文案 = "账号已重新登录" if 账号ID else "QQ阅读账号已保存并设为当前账号"
        return 核心._账号JSON({"ok": True, "message": 文案, **摘要})
    except ValueError:
        return 核心._控制台错误(400, "账号格式或账号身份无效")
    except Exception as exc:
        核心.logger.warning("帮助控制台 QQ阅读账号保存失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "QQ阅读账号保存失败")


async def _QQ阅读账号操作(request: web.Request, 操作: str) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，账号操作未保存")
    数据 = await 核心._读取请求JSON(request)
    账号ID = str((数据 or {}).get("account_id") or "").strip()
    if not 账号ID or len(账号ID) > 80:
        return 核心._控制台错误(400, "请选择QQ阅读账号")
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        配置 = 核心.获取控制台会话配置快照()
        if 操作 == "credential":
            凭据 = await 任务调度._控制台线程执行(QQ阅读.读取QQ阅读账号凭据, 配置, 账号ID)
            if not 凭据:
                return 核心._控制台错误(404, "QQ阅读账号不存在")
            return 核心._账号JSON({"ok": True, "ywguid": 凭据["ywguid"], "ywkey": 凭据["ywkey"]})
        if 操作 == "refresh":
            摘要 = await asyncio.wait_for(QQ阅读.刷新QQ阅读账号资料(配置, 账号ID), timeout=25)
        elif 操作 == "enable":
            if not isinstance(数据.get("enabled"), bool):
                return 核心._控制台错误(400, "账号开关参数无效")
            摘要 = await 任务调度._控制台线程执行(QQ阅读.设置QQ阅读账号启用, 配置, 账号ID, 数据["enabled"])
        else:
            函数 = QQ阅读.删除QQ阅读账号 if 操作 == "delete" else QQ阅读.切换QQ阅读账号
            摘要 = await 任务调度._控制台线程执行(函数, 配置, 账号ID)
        return 核心._账号JSON({"ok": True, **摘要})
    except ValueError:
        return 核心._控制台错误(409, "QQ阅读账号状态已变化或资料暂未获取，请刷新后重试")
    except Exception as exc:
        核心.logger.warning("帮助控制台 QQ阅读账号操作失败：阶段=%s，错误类型=%s", 操作, type(exc).__name__)
        return 核心._控制台错误(502 if 操作 == "refresh" else 409, "QQ阅读账号操作失败，请稍后重试")


async def _处理QQ阅读登录态删除(request: web.Request) -> JSON结果:
    return await _QQ阅读账号操作(request, "delete")


async def _处理QQ阅读账号选择(request: web.Request) -> JSON结果:
    return await _QQ阅读账号操作(request, "select")


async def _处理QQ阅读账号启用(request: web.Request) -> JSON结果:
    return await _QQ阅读账号操作(request, "enable")


async def _处理QQ阅读账号刷新(request: web.Request) -> JSON结果:
    return await _QQ阅读账号操作(request, "refresh")


async def _处理QQ阅读账号凭据(request: web.Request) -> JSON结果:
    return await _QQ阅读账号操作(request, "credential")


async def _移除QQ阅读网页扫码会话(scan_id: str, 所有者: str | None = None) -> bool:
    状态 = 核心.QQ阅读网页扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    状态["cancelled"] = True
    if 核心.QQ阅读扫码启动代次.get(状态["owner"]) == 状态["generation"]:
        核心.QQ阅读扫码启动代次.pop(状态["owner"], None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception as exc:
        核心.logger.debug("QQ阅读扫码会话关闭失败：错误类型=%s", type(exc).__name__)
    核心.QQ阅读网页扫码会话.pop(scan_id, None)
    return True


async def _取消QQ阅读网页扫码所有者(会话值: str, *, 取消启动: bool = True) -> None:
    if not 会话值:
        return
    所有者集合 = 核心._待取消扫码所有者(会话值)
    if 取消启动:
        for 所有者 in 所有者集合:
            核心.QQ阅读扫码启动代次.pop(所有者, None)
    for scan_id, 状态 in list(核心.QQ阅读网页扫码会话.items()):
        if 状态.get("owner") in 所有者集合:
            await _移除QQ阅读网页扫码会话(scan_id, 状态.get("owner"))


async def _取消全部QQ阅读网页扫码() -> None:
    核心.QQ阅读扫码启动代次.clear()
    for scan_id in list(核心.QQ阅读网页扫码会话):
        await _移除QQ阅读网页扫码会话(scan_id)


def _QQ阅读扫码仍有效(状态: dict[str, Any]) -> bool:
    return (
        not 状态.get("cancelled")
        and 核心.控制台会话.get(状态["session"], 0) > time.time()
        and hmac.compare_digest(状态["auth"], 核心.控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 核心.获取控制台认证指纹(核心._当前作用域配置()))
        and 核心.QQ阅读扫码启动代次.get(状态["owner"]) == 状态["generation"]
    )


def _QQ阅读扫码响应(scan_id: str, 状态: dict[str, Any]) -> dict[str, Any]:
    当前状态 = str(状态.get("status") or "waiting")
    if 当前状态 == "waiting" and getattr(状态["client"], "status", "") == "scanned":
        当前状态 = "scanned"
    文案 = {
        "waiting": "请使用QQ、微信或QQ阅读扫码并确认登录。",
        "scanned": "二维码已扫描，请在扫码的应用中确认登录。",
        "saving": "登录成功，正在保存账号。",
        "success": "账号已重新登录" if 状态.get("target_account_id") else "QQ阅读账号已添加并设为当前账号。",
        "relogin_rejected": QQ阅读重登失败文案,
        "expired": "二维码已过期，请重新获取。",
        "cancelled": "扫码已取消。",
        "error": "扫码登录失败，请重新获取二维码。",
    }
    return {
        "ok": True,
        "scan_id": scan_id,
        "status": 当前状态,
        "account_id": str(状态.get("account_id") or ""),
        "expires_in": max(0, int(状态["expires_at"] - time.time())),
        "message": 文案.get(当前状态, "请重新获取二维码。"),
    }


def _记录QQ阅读扫码失败(客户端: Any, exc: BaseException, 阶段: str) -> None:
    """只记录固定阶段、已知错误标识和数字状态，不输出异常或远端原文。"""
    允许原因 = {
        "qqreader_qr_closed",
        "qqreader_qr_response_large",
        "qqreader_qr_http_error",
        "qqreader_qr_session_started",
        "qqreader_qr_image_invalid",
        "qqreader_qr_reader_credentials_missing",
        "qqreader_qr_not_started",
        "qqreader_qr_endpoint_invalid",
        "qqreader_qr_json_invalid",
        "qqreader_qr_request_rejected",
        "qqreader_qr_data_invalid",
        "qqreader_qr_session_missing",
    }
    原因 = "unexpected_error"
    if isinstance(exc, RuntimeError) and len(exc.args) == 1:
        候选原因 = exc.args[0]
        if type(候选原因) is str and 候选原因 in 允许原因:
            原因 = 候选原因
    if 阶段 not in {"qr_start", "wait_login", "save_account", "refresh_profile"}:
        阶段 = "unknown"
    客户端阶段 = getattr(客户端, "诊断阶段", "unknown")
    if type(客户端阶段) is not str or 客户端阶段 not in {
        "created",
        "qr_image",
        "poll",
        "credentials",
        "confirmed",
    }:
        客户端阶段 = "unknown"
    HTTP状态 = getattr(客户端, "HTTP状态", None)
    if type(HTTP状态) is not int or not 100 <= HTTP状态 <= 599:
        HTTP状态 = "none"
    状态码 = []
    for 字段 in ("轮询状态", "业务码"):
        值 = getattr(客户端, 字段, None)
        if type(值) is int and -(10**12) < 值 < 10**12:
            值 = str(值)
        状态码.append(值 if type(值) is str and re.fullmatch(r"-?[0-9]{1,12}", 值) else "none")
    日志 = 核心.logger.debug if 阶段 == "refresh_profile" else 核心.logger.warning
    日志(
        "帮助控制台 QQ阅读扫码失败：阶段=%s，客户端阶段=%s，原因=%s，HTTP状态=%s，轮询码=%s，业务码=%s，错误类型=%s",
        阶段,
        客户端阶段,
        原因,
        HTTP状态,
        *状态码,
        type(exc).__name__,
    )


def _保存QQ阅读扫码账号(状态: dict[str, Any], 登录态: dict[str, Any]) -> dict[str, Any] | None:
    if not _QQ阅读扫码仍有效(状态):
        return None
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    return QQ阅读.保存QQ阅读账号(状态["config"], 登录态, 状态.get("target_account_id", ""))


async def _运行QQ阅读网页扫码(scan_id: str) -> None:
    状态 = 核心.QQ阅读网页扫码会话[scan_id]
    阶段 = "wait_login"
    try:
        from 功能文件.管理功能.小说功能.小说 import QQ阅读

        登录态 = await 状态["client"].等待登录并获取登录态(timeout=300, interval=2)
        if not _QQ阅读扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "saving"
        状态["updated_at"] = time.time()
        阶段 = "save_account"
        try:
            摘要 = await 任务调度._控制台线程执行(_保存QQ阅读扫码账号, 状态, 登录态)
        except QQ阅读.QQ阅读重登账号错误:
            状态["status"] = "relogin_rejected"
            return
        if 摘要 is None:
            状态["status"] = "cancelled"
            return
        状态["account_id"] = 状态.get("target_account_id") or 摘要["selected_id"]
        阶段 = "refresh_profile"
        try:
            await asyncio.wait_for(QQ阅读.刷新QQ阅读账号资料(状态["config"], 状态["account_id"]), timeout=20)
        except Exception as exc:
            _记录QQ阅读扫码失败(状态["client"], exc, 阶段)
        状态["status"] = "success"
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        raise
    except TimeoutError:
        状态["status"] = "expired"
    except Exception as exc:
        状态["status"] = "error"
        _记录QQ阅读扫码失败(状态["client"], exc, 阶段)
    finally:
        状态["updated_at"] = time.time()
        try:
            await 状态["client"].关闭()
        except Exception as exc:
            核心.logger.debug("QQ阅读扫码会话关闭失败：错误类型=%s", type(exc).__name__)


async def _处理QQ阅读网页扫码开始(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，扫码账号未保存")
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    try:
        账号ID = _QQ阅读重登账号ID(await 核心._读取请求JSON(request))
    except ValueError:
        return 核心._控制台错误(400, "QQ阅读账号参数无效")
    会话值 = 核心._取得请求会话(request)
    所有者 = 核心._扫码所有者(会话值)
    代次 = secrets.token_urlsafe(16)
    核心.QQ阅读扫码启动代次[所有者] = 代次
    客户端 = None
    已登记 = False
    try:
        await _取消QQ阅读网页扫码所有者(会话值, 取消启动=False)
        状态: dict[str, Any] = {
            "owner": 所有者,
            "session": 会话值,
            "appid": 获取当前机器人AppID(),
            "generation": 代次,
            "auth": 核心.控制台会话认证指纹,
            "config": 核心.获取控制台会话配置快照(),
            "client": QQ阅读.QQ阅读扫码登录客户端(),
            "status": "waiting",
            "target_account_id": 账号ID,
            "updated_at": time.time(),
            "expires_at": time.time() + 300,
        }
        客户端 = 状态["client"]
        if not _QQ阅读扫码仍有效(状态):
            return 核心._控制台错误(409, "扫码会话已更新")
        图片 = await 客户端.获取登录二维码()
        if not _QQ阅读扫码仍有效(状态):
            return 核心._控制台错误(409, "扫码会话已更新")
        scan_id = secrets.token_urlsafe(24)
        核心.QQ阅读网页扫码会话[scan_id] = 状态
        状态["task"] = asyncio.create_task(_运行QQ阅读网页扫码(scan_id))
        已登记 = True
        return 核心._账号JSON(
            {
                **_QQ阅读扫码响应(scan_id, 状态),
                "qr_image": "data:image/png;base64," + base64.b64encode(图片).decode("ascii"),
            }
        )
    except Exception as exc:
        _记录QQ阅读扫码失败(客户端, exc, "qr_start")
        return 核心._控制台错误(502, "QQ阅读二维码获取失败，请稍后重试")
    finally:
        if not 已登记:
            if 核心.QQ阅读扫码启动代次.get(所有者) == 代次:
                核心.QQ阅读扫码启动代次.pop(所有者, None)
            if 客户端 is not None:
                try:
                    await 客户端.关闭()
                except Exception:
                    pass


async def _处理QQ阅读网页扫码状态(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    scan_id = str(request.query.get("scan_id") or "")
    状态 = 核心.QQ阅读网页扫码会话.get(scan_id)
    所有者 = 核心._扫码所有者(核心._取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return 核心._控制台错误(404, "扫码会话已结束，请重新获取二维码")
    if not _QQ阅读扫码仍有效(状态):
        await _移除QQ阅读网页扫码会话(scan_id, 所有者)
        return 核心._控制台错误(404, "扫码会话已结束，请重新获取二维码")
    return 核心._账号JSON(_QQ阅读扫码响应(scan_id, 状态))


async def _处理QQ阅读网页扫码取消(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    scan_id = str((数据 or {}).get("scan_id") or "")
    会话值 = 核心._取得请求会话(request)
    所有者 = 核心._扫码所有者(会话值)
    if not scan_id:
        await _取消QQ阅读网页扫码所有者(会话值)
    else:
        await _移除QQ阅读网页扫码会话(scan_id, 所有者)
    return 核心._账号JSON({"ok": True, "message": "扫码会话已结束"})


def _QQ阅读AppJSON(数据: dict[str, Any], 状态码: int = 200) -> JSON结果:
    return JSON结果(
        数据,
        status=状态码,
        headers={
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer",
        },
    )


def _QQ阅读App所有者(会话值: str) -> str:
    return hashlib.sha256((会话值 + "\x1f" + 获取当前机器人AppID()).encode("utf-8")).hexdigest()


def _QQ阅读App操作ID(值: Any, *, 校验时间: bool = True) -> str:
    if type(值) is not str or not re.fullmatch(r"[0-9]{13}_[a-f0-9]{32}", 值):
        raise ValueError("app_operation_invalid")
    if 校验时间 and not -30 <= time.time() - int(值[:13]) / 1000 <= 300:
        raise ValueError("app_operation_expired")
    return 值


def _清理QQ阅读App取消墓碑() -> None:
    现在 = time.time()
    for 键, 到期 in list(核心.QQ阅读App登录取消墓碑.items()):
        if 到期 <= 现在:
            核心.QQ阅读App登录取消墓碑.pop(键, None)


def _标记QQ阅读App取消(所有者: str, 操作ID: str) -> None:
    _清理QQ阅读App取消墓碑()
    到期 = int(操作ID[:13]) / 1000 + 330
    if 到期 <= time.time():
        return
    键 = 所有者 + ":" + 操作ID
    if 键 not in 核心.QQ阅读App登录取消墓碑 and len(核心.QQ阅读App登录取消墓碑) >= 1024:
        # 容量满时短暂拒绝新尝试，不丢弃尚有效的取消记录而让迟到请求复活。
        核心.QQ阅读App登录取消屏障 = max(核心.QQ阅读App登录取消屏障, time.time() + 330)
        return
    核心.QQ阅读App登录取消墓碑[键] = 到期


def _QQ阅读App仍有效(状态: dict[str, Any]) -> bool:
    return (
        not 状态.get("cancelled")
        and 核心.网页服务启动状态 is True
        and time.time() < 状态["expires_at"]
        and 状态["service_generation"] == 核心.QQ阅读App登录服务代次
        and 核心.控制台会话.get(状态["session"], 0) > time.time()
        and 获取当前机器人AppID() == 状态["appid"]
        and hmac.compare_digest(状态["auth"], 核心.控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 核心.获取控制台认证指纹(核心._当前作用域配置()))
        and 核心.QQ阅读App登录代次.get(状态["owner"]) == 状态["operation_id"]
        and 核心.QQ阅读App登录会话.get(状态["owner"]) is 状态
        and 状态["owner"] + ":" + 状态["operation_id"] not in 核心.QQ阅读App登录取消墓碑
    )


async def _移除QQ阅读App登录会话(所有者: str, 操作ID: str = "") -> bool:
    状态 = 核心.QQ阅读App登录会话.get(所有者)
    if 操作ID:
        _标记QQ阅读App取消(所有者, 操作ID)
    if not 状态 or (操作ID and 状态["operation_id"] != 操作ID):
        return False
    状态["cancelled"] = True
    核心.QQ阅读App登录会话.pop(所有者, None)
    _标记QQ阅读App取消(所有者, 状态["operation_id"])
    if 核心.QQ阅读App登录代次.get(所有者) == 状态["operation_id"]:
        核心.QQ阅读App登录代次.pop(所有者, None)
    当前任务 = asyncio.current_task()
    待结束 = []
    for 字段 in ("task", "expiry_task"):
        任务 = 状态.pop(字段, None)
        if isinstance(任务, asyncio.Task) and 任务 is not 当前任务 and not 任务.done():
            任务.cancel()
            待结束.append(任务)
    if 待结束:
        await asyncio.gather(*待结束, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception as exc:
        核心.logger.debug("QQ阅读App登录关闭失败：错误类型=%s", type(exc).__name__)
    return True


async def _取消QQ阅读App登录所有者(会话值: str) -> None:
    if not 会话值:
        return
    当前AppID = 获取当前机器人AppID()
    for 所有者, 状态 in list(核心.QQ阅读App登录会话.items()):
        if 状态["session"] == 会话值 and (not 当前AppID or 状态["appid"] == 当前AppID):
            await _移除QQ阅读App登录会话(所有者, 状态["operation_id"])


async def _取消全部QQ阅读App登录() -> None:
    核心.QQ阅读App登录服务代次 += 1
    核心.QQ阅读App登录代次.clear()
    for 所有者, 状态 in list(核心.QQ阅读App登录会话.items()):
        await _移除QQ阅读App登录会话(所有者, 状态["operation_id"])
    _清理QQ阅读App取消墓碑()


async def _QQ阅读App登录到期(所有者: str, 操作ID: str, 到期: float) -> None:
    await asyncio.sleep(max(0, 到期 - time.time()))
    await _移除QQ阅读App登录会话(所有者, 操作ID)


async def _读取QQ阅读App请求(request: web.Request, 允许字段: set[str]) -> dict[str, Any]:
    """不缓存请求正文；登录小包严格限长，密码仅交给客户端首次等待前加密。"""
    if request.content_type != "application/json":
        raise ValueError("app_json_invalid")

    def 无重复字段(项目: list[tuple[str, Any]]) -> dict[str, Any]:
        结果: dict[str, Any] = {}
        for 键, 值 in 项目:
            if 键 in 结果:
                raise ValueError("app_json_invalid")
            结果[键] = 值
        return 结果

    async def 读取() -> dict[str, Any]:
        缓冲 = bytearray()
        async for 块 in request.content.iter_chunked(2048):
            缓冲.extend(块)
            if len(缓冲) > 8192:
                raise ValueError("app_json_large")
        数据 = json.loads(缓冲.decode("utf-8"), object_pairs_hook=无重复字段)
        缓冲.clear()
        if not isinstance(数据, dict) or set(数据) - (允许字段 | {"operation_id", "appid"}):
            raise ValueError("app_json_invalid")
        if "appid" in 数据 and 数据.pop("appid") != 获取当前机器人AppID():
            raise ValueError("app_scope_invalid")
        return 数据

    return await asyncio.wait_for(读取(), timeout=10)


def _QQ阅读App字符串(数据: dict[str, Any], 字段: str, 上限: int, *, 去空白: bool = True) -> str:
    值 = 数据.get(字段)
    if type(值) is not str or not 值 or len(值) > 上限:
        raise ValueError("app_parameter_invalid")
    return 值.strip() if 去空白 else 值


def _保存QQ阅读App账号(状态: dict[str, Any], 登录态: dict[str, Any]) -> dict[str, Any] | None:
    if not _QQ阅读App仍有效(状态):
        return None
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    return QQ阅读.保存QQ阅读账号(
        状态["config"],
        登录态,
        状态["target_account_id"],
        保存校验=lambda: _QQ阅读App仍有效(状态),
    )


async def _处理QQ阅读App登录(request: web.Request, 操作: str) -> JSON结果:
    if 核心.网页服务启动状态 is not True:
        return _QQ阅读AppJSON({"ok": False, "error": "服务正在停止，请稍后重试"}, 409)
    if not 核心._请求已授权(request):
        return _QQ阅读AppJSON({"ok": False, "error": "请先登录控制台"}, 401)
    if not 核心._数据库会话可用():
        return _QQ阅读AppJSON({"ok": False, "error": "数据库未配置，账号未保存"}, 409)
    from 功能文件.管理功能.小说功能.小说 import QQ阅读

    服务代次 = 核心.QQ阅读App登录服务代次
    认证 = 核心.控制台会话认证指纹
    数据: dict[str, Any] = {}
    状态 = None
    结束 = False
    允许字段 = {
        "send-code": {"phone", "account_id"},
        "phone": {"code"},
        "password": {"account", "password", "account_id"},
        "challenge": {"ticket", "randstr"},
    }
    try:
        数据 = await _读取QQ阅读App请求(request, 允许字段[操作])
        操作ID = _QQ阅读App操作ID(数据.get("operation_id"))
        会话值 = 核心._取得请求会话(request)
        所有者 = _QQ阅读App所有者(会话值)
        _清理QQ阅读App取消墓碑()
        if (
            服务代次 != 核心.QQ阅读App登录服务代次
            or not hmac.compare_digest(认证, 核心.控制台会话认证指纹)
            or 核心.控制台会话.get(会话值, 0) <= time.time()
            or not hmac.compare_digest(认证, 核心.获取控制台认证指纹(核心._当前作用域配置()))
            or 所有者 + ":" + 操作ID in 核心.QQ阅读App登录取消墓碑
        ):
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        状态 = 核心.QQ阅读App登录会话.get(所有者)
        if 操作 in {"send-code", "password"}:
            if 状态 or len(核心.QQ阅读App登录会话) >= 128 or time.time() < 核心.QQ阅读App登录取消屏障:
                return _QQ阅读AppJSON({"ok": False, "error": "已有登录过程，请取消后再试"}, 409)
            账号ID = _QQ阅读重登账号ID(数据)
            if 操作 == "send-code":
                手机号 = _QQ阅读App字符串(数据, "phone", 11)
                if not re.fullmatch(r"1[0-9]{10}", 手机号):
                    raise ValueError("app_phone_invalid")
            else:
                _QQ阅读App字符串(数据, "account", 128)
                _QQ阅读App字符串(数据, "password", 1024, 去空白=False)
            状态 = {
                "owner": 所有者,
                "session": 会话值,
                "appid": 获取当前机器人AppID(),
                "operation_id": 操作ID,
                "service_generation": 服务代次,
                "auth": 认证,
                "config": 核心.获取控制台会话配置快照(),
                "target_account_id": 账号ID,
                "client": QQ阅读.QQ阅读App登录客户端(),
                "status": "created",
                "method": "phone" if 操作 == "send-code" else "password",
                "expires_at": min(time.time() + 300, int(操作ID[:13]) / 1000 + 300),
            }
            核心.QQ阅读App登录代次[所有者] = 操作ID
            核心.QQ阅读App登录会话[所有者] = 状态
            状态["expiry_task"] = asyncio.create_task(_QQ阅读App登录到期(所有者, 操作ID, 状态["expires_at"]))
        elif not 状态 or 状态["operation_id"] != 操作ID:
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        if not _QQ阅读App仍有效(状态):
            结束 = True
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        if 状态.get("task") is not None:
            return _QQ阅读AppJSON({"ok": False, "error": "请求正在处理，请稍候"}, 409)
        if (操作 == "phone" and (状态["status"] != "sent" or 状态["method"] != "phone")) or (
            操作 == "challenge" and 状态["status"] != "challenge"
        ):
            return _QQ阅读AppJSON({"ok": False, "error": "当前验证步骤已更新，请重新开始"}, 409)
        客户端 = 状态["client"]
        状态["task"] = asyncio.current_task()
        if 操作 == "send-code":
            调用 = 客户端.发送手机验证码(手机号)
        elif 操作 == "phone":
            验证码 = _QQ阅读App字符串(数据, "code", 16)
            调用 = 客户端.手机号验证码登录(验证码)
        elif 操作 == "password":
            账号 = _QQ阅读App字符串(数据, "account", 128)
            密码 = _QQ阅读App字符串(数据, "password", 1024, 去空白=False)
            调用 = 客户端.账号密码登录(账号, 密码)
            账号 = 密码 = ""
        else:
            ticket = _QQ阅读App字符串(数据, "ticket", 4096)
            randstr = _QQ阅读App字符串(数据, "randstr", 256)
            调用 = 客户端.提交安全验证(ticket, randstr)
            ticket = randstr = ""
        数据.clear()
        # 密码方法在其首次 await 前完成 App RSA 加密，不跨网络等待保存明文。
        结果 = await 调用
        if not _QQ阅读App仍有效(状态):
            结束 = True
            return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
        if not isinstance(结果, dict):
            raise RuntimeError("qqreader_app_result_invalid")
        当前状态 = 结果.get("status")
        if 当前状态 == "success":
            结束 = True
            登录态 = 结果.pop("login", None)
            if not isinstance(登录态, dict):
                raise RuntimeError("qqreader_app_result_invalid")
            try:
                摘要 = await 任务调度._控制台线程执行(_保存QQ阅读App账号, 状态, 登录态)
            finally:
                登录态.clear()
                结果.clear()
            if 摘要 is None:
                return _QQ阅读AppJSON({"ok": False, "error": "登录过程已结束，请重新开始"}, 409)
            return _QQ阅读AppJSON(
                {
                    "ok": True,
                    "status": "success",
                    "operation_id": 操作ID,
                    "account_id": str(状态["target_account_id"] or 摘要.get("selected_id") or ""),
                    "message": "账号已重新登录" if 状态["target_account_id"] else "QQ阅读账号已添加并设为当前账号",
                }
            )
        if 当前状态 == "challenge" and 结果.get("captcha_app_id") == "1600000770":
            状态["status"] = "challenge"
            return _QQ阅读AppJSON(
                {
                    "ok": True,
                    "status": "challenge",
                    "operation_id": 操作ID,
                    "captcha_app_id": "1600000770",
                    "expires_in": max(0, int(状态["expires_at"] - time.time())),
                }
            )
        if 当前状态 == "sent":
            状态["status"] = "sent"
            return _QQ阅读AppJSON(
                {
                    "ok": True,
                    "status": "sent",
                    "operation_id": 操作ID,
                    "retry_after": 60,
                    "expires_in": max(0, int(状态["expires_at"] - time.time())),
                }
            )
        raise RuntimeError("qqreader_app_result_invalid")
    except asyncio.CancelledError:
        结束 = True
        raise
    except QQ阅读.QQ阅读重登账号错误:
        结束 = True
        return _QQ阅读AppJSON({"ok": False, "error": QQ阅读重登失败文案}, 409)
    except (ValueError, UnicodeError, TimeoutError):
        结束 = True
        return _QQ阅读AppJSON({"ok": False, "error": "登录参数无效或已过期，请检查后重新开始"}, 400)
    except Exception as exc:
        结束 = True
        原因 = (
            exc.args[0] if isinstance(exc, RuntimeError) and len(exc.args) == 1 and type(exc.args[0]) is str else ""
        )
        提示 = {
            "qqreader_app_action_required": "请先在官方QQ阅读App完成额外验证，再重新登录",
            "qqreader_app_credentials_invalid": "账号、密码或验证码不正确，请检查后重试",
            "qqreader_app_rejected": "登录请求未通过，请在官方QQ阅读App确认后重试",
            "qqreader_app_cooldown": "操作频繁，请稍后再试",
            "qqreader_app_session_expired": "登录过程已过期，请重新开始",
        }.get(原因, "QQ阅读App登录失败，请稍后重新开始")
        核心.logger.warning("帮助控制台 QQ阅读App登录失败：阶段=%s，错误类型=%s", 操作, type(exc).__name__)
        return _QQ阅读AppJSON({"ok": False, "error": 提示}, 409)
    finally:
        数据.clear()
        if 状态 is not None and 状态.get("task") is asyncio.current_task():
            状态.pop("task", None)
        if 结束 and 状态 is not None:
            await _移除QQ阅读App登录会话(状态["owner"], 状态["operation_id"])


async def _处理QQ阅读App发送验证码(request: web.Request) -> JSON结果:
    return await _处理QQ阅读App登录(request, "send-code")


async def _处理QQ阅读App手机登录(request: web.Request) -> JSON结果:
    return await _处理QQ阅读App登录(request, "phone")


async def _处理QQ阅读App密码登录(request: web.Request) -> JSON结果:
    return await _处理QQ阅读App登录(request, "password")


async def _处理QQ阅读App安全验证(request: web.Request) -> JSON结果:
    return await _处理QQ阅读App登录(request, "challenge")


async def _处理QQ阅读App登录取消(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return _QQ阅读AppJSON({"ok": False, "error": "请先登录控制台"}, 401)
    try:
        数据 = await _读取QQ阅读App请求(request, set())
        操作ID = _QQ阅读App操作ID(数据.get("operation_id"), 校验时间=False)
    except (ValueError, UnicodeError, TimeoutError):
        return _QQ阅读AppJSON({"ok": False, "error": "登录参数无效"}, 400)
    await _移除QQ阅读App登录会话(_QQ阅读App所有者(核心._取得请求会话(request)), 操作ID)
    return _QQ阅读AppJSON({"ok": True, "message": "登录过程已结束"})
