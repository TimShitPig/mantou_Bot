"""起点账号、设备和扫码会话。"""

from __future__ import annotations

import asyncio
import base64
import hmac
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


async def _处理起点账号(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    配置 = 核心._当前作用域配置()
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        摘要 = await 任务调度._控制台线程执行(起点小说.读取起点账号摘要, 配置)
        # 已配置账号时顺带刷新一次官方资料（昵称/头像/会员/余额）。
        # 内部有 10 分钟缓存，重复打开页签不会反复请求。
        if 摘要.get("configured") and not (摘要.get("account") or {}).get("profile_updated_at"):
            try:
                摘要 = await asyncio.wait_for(起点小说.异步刷新起点账号资料(配置), timeout=12)
            except Exception as exc:
                核心.logger.debug("帮助控制台 起点资料刷新失败：错误类型=%s", type(exc).__name__)
                # 补查期间账号可能已经更换或清除，避免返回旧卡片。
                摘要 = await 任务调度._控制台线程执行(起点小说.读取起点账号摘要, 配置)
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        return 核心._账号JSON({"ok": True, "editable": 核心._数据库会话可用(配置), **摘要})
    except Exception as exc:
        核心.logger.warning("帮助控制台 起点账号读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(500, "起点账号读取失败")


async def _处理起点账号刷新(request: web.Request) -> JSON结果:
    """强制刷新起点账号资料（昵称/头像/会员/余额）。"""
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    配置 = 核心._当前作用域配置()
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        摘要 = await asyncio.wait_for(起点小说.异步刷新起点账号资料(配置), timeout=20)
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        if not 摘要.get("configured"):
            return 核心._控制台错误(409, "起点账号已变化，请刷新列表")
        if not (摘要.get("account") or {}).get("profile_updated_at"):
            return 核心._控制台错误(502, "起点资料暂不可用，请稍后重试")
        return 核心._账号JSON(
            {"ok": True, "editable": 核心._数据库会话可用(配置), "message": "起点资料已刷新", **摘要}
        )
    except asyncio.TimeoutError:
        return 核心._控制台错误(504, "起点资料刷新超时，请稍后重试")
    except Exception as exc:
        核心.logger.warning("帮助控制台 起点资料刷新失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(502, "起点资料刷新失败，请稍后重试")


async def _处理起点账号保存(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    配置 = 核心.获取控制台会话配置快照()
    if not 核心._数据库会话可用(配置):
        return 核心._控制台错误(409, "数据库未配置，账号未保存")
    数据 = await 核心._读取请求JSON(request)
    if not isinstance(数据, dict):
        return 核心._控制台错误(400, "账号参数无效")
    cookie = 数据.get("cookie")
    if not isinstance(cookie, str) or not cookie.strip() or len(cookie) > 8192:
        return 核心._控制台错误(400, "请粘贴起点完整 Cookie")
    设备 = 数据.get("device", "")
    if not isinstance(设备, str) or len(设备) > 64:
        return 核心._控制台错误(400, "设备标识应为 16～64 位十六进制字符")
    版本 = 数据.get("revision", "")
    if not isinstance(版本, str) or (版本 and not re.fullmatch(r"[a-f0-9]{64}", 版本)):
        return 核心._控制台错误(400, "请刷新页面后重试")
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        await _取消起点扫码所有者(核心._取得请求会话(request))
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        摘要 = await 核心._账号受保护写入(起点小说.保存起点账号, 配置, cookie, 版本, 设备)
        return 核心._账号JSON({"ok": True, "editable": True, "message": "起点账号已保存", **摘要})
    except ValueError as exc:
        if isinstance(exc, 起点小说.起点账号已变化):
            return 核心._控制台错误(409, "起点账号已变化，请刷新列表后重试")
        if str(exc) == "起点设备标识无效":
            return 核心._控制台错误(400, "设备标识应为 16～64 位十六进制字符")
        return 核心._控制台错误(400, "Cookie 里解析不出账号 UID，请确认复制完整")
    except Exception as exc:
        核心.logger.warning("帮助控制台 起点账号保存失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "起点账号保存失败")


async def _处理起点设备保存(request: web.Request) -> JSON结果:
    """只修改当前起点账号的设备标识，保留已保存的账号凭据。"""
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    配置 = 核心.获取控制台会话配置快照()
    if not 核心._数据库会话可用(配置):
        return 核心._控制台错误(409, "数据库未配置，设备未保存")
    数据 = await 核心._读取请求JSON(request)
    if not isinstance(数据, dict):
        return 核心._控制台错误(400, "设备参数无效")
    设备 = 数据.get("device")
    if not isinstance(设备, str) or len(设备) > 64:
        return 核心._控制台错误(400, "设备标识应为 16～64 位十六进制字符")
    版本 = 数据.get("revision")
    if not isinstance(版本, str) or not re.fullmatch(r"[a-f0-9]{64}", 版本):
        return 核心._控制台错误(400, "请刷新页面后重试")
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        await _取消起点扫码所有者(核心._取得请求会话(request))
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        摘要 = await 核心._账号受保护写入(起点小说.保存起点设备, 配置, 设备, 版本)
        return 核心._账号JSON({"ok": True, "editable": True, "message": "起点设备已保存", **摘要})
    except ValueError as exc:
        if isinstance(exc, 起点小说.起点账号已变化):
            return 核心._控制台错误(409, "起点账号已变化，请刷新列表后重试")
        if str(exc) == "起点设备标识无效":
            return 核心._控制台错误(400, "设备标识应为 16～64 位十六进制字符")
        return 核心._控制台错误(409, "起点账号不存在或已变化，请刷新列表后重试")
    except Exception as exc:
        核心.logger.warning("帮助控制台 起点设备保存失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "起点设备保存失败")


async def _处理起点账号删除(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    配置 = 核心.获取控制台会话配置快照()
    if not 核心._数据库会话可用(配置):
        return 核心._控制台错误(409, "数据库未配置，账号未保存")
    数据 = await 核心._读取请求JSON(request)
    版本 = (数据 or {}).get("revision")
    if not isinstance(版本, str) or not re.fullmatch(r"[a-f0-9]{64}", 版本):
        return 核心._控制台错误(400, "请刷新页面后重新确认要清除的起点账号")
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        await _取消起点扫码所有者(核心._取得请求会话(request))
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        摘要 = await 核心._账号受保护写入(起点小说.删除起点账号, 配置, 版本)
        return 核心._账号JSON({"ok": True, "editable": True, "message": "起点账号已清除", **摘要})
    except ValueError:
        return 核心._控制台错误(409, "起点账号已变化，请刷新列表后重新确认")
    except Exception as exc:
        核心.logger.warning("帮助控制台 起点账号删除失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "起点账号清除失败")


def _起点扫码仍有效(状态: dict[str, Any]) -> bool:
    return (
        not 状态.get("cancelled")
        and 核心.网页服务启动状态 is True
        and bool(状态.get("appid"))
        and 状态["appid"] == 获取当前机器人AppID() == 获取当前机器人AppID(状态["config"])
        and 核心.控制台会话.get(状态["session"], 0) > time.time()
        and hmac.compare_digest(状态["auth"], 核心.控制台会话认证指纹)
        and hmac.compare_digest(状态["auth"], 核心.获取控制台认证指纹(核心._当前作用域配置()))
        and 核心.起点扫码启动代次.get(状态["owner"]) == 状态["generation"]
    )


def _起点扫码文案(状态: str) -> str:
    return {
        "waiting": "请打开起点 App，用右上角「扫一扫」扫描二维码并确认登录。",
        "scanned": "二维码已扫描，请在手机上点击确认登录。",
        "saving": "登录成功，正在读取账号信息。",
        "success": "起点账号已通过扫码登录。",
        "expired": "二维码已过期，请重新获取。",
        "cancelled": "扫码已取消。",
        "error": "扫码登录失败，请重新获取二维码。",
    }.get(状态, "请重新获取二维码。")


def _起点扫码响应(scan_id: str, 状态: dict[str, Any]) -> dict[str, Any]:
    当前 = str(状态.get("status") or "waiting")
    if 当前 == "waiting" and getattr(状态["client"], "status", "") == "scanned":
        当前 = "scanned"
    return {
        "ok": True,
        "scan_id": scan_id,
        "status": 当前,
        "expires_in": max(0, int(float(状态.get("expires_at") or 0) - time.time())),
        "message": _起点扫码文案(当前),
    }


async def _移除起点扫码会话(scan_id: str, 所有者: str | None = None) -> bool:
    状态 = 核心.起点扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    状态["cancelled"] = True
    if 核心.起点扫码启动代次.get(状态["owner"]) == 状态["generation"]:
        核心.起点扫码启动代次.pop(状态["owner"], None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception:
        pass
    if 核心.起点扫码会话.get(scan_id) is 状态:
        核心.起点扫码会话.pop(scan_id, None)
    return True


async def _取消起点扫码所有者(会话值: str, *, 取消启动: bool = True) -> None:
    if not 会话值:
        return
    所有者集合 = 核心._待取消扫码所有者(会话值)
    if 取消启动:
        for 所有者 in 所有者集合:
            核心.起点扫码启动代次.pop(所有者, None)
    for scan_id, 状态 in list(核心.起点扫码会话.items()):
        if 状态.get("owner") in 所有者集合:
            await _移除起点扫码会话(scan_id, 状态.get("owner"))


async def _取消全部起点扫码() -> None:
    核心.起点扫码启动代次.clear()
    for scan_id in list(核心.起点扫码会话):
        await _移除起点扫码会话(scan_id)


async def _运行起点扫码(scan_id: str) -> None:
    """后台等待扫码确认，成功后解析真实 UID 并保存账号。"""
    状态 = 核心.起点扫码会话[scan_id]
    阶段 = "wait_login"
    try:
        from 功能文件.管理功能.小说功能.小说 import 起点小说

        凭据 = await 状态["client"].等待登录并获取凭据(timeout=300, interval=2)
        if not _起点扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "saving"
        状态["updated_at"] = time.time()
        阶段 = "save_account"
        记录 = await asyncio.wait_for(
            起点小说.异步解析扫码账号(凭据["yw_guid"], 凭据["yw_key"], 状态.get("device")), timeout=25
        )
        if not _起点扫码仍有效(状态):
            状态["status"] = "cancelled"
            return

        def 保存账号() -> dict[str, Any] | None:
            if not _起点扫码仍有效(状态):
                return None
            return 起点小说.保存起点账号记录(状态["config"], 记录, 状态["account_revision"])

        摘要 = await 核心._账号受保护写入(保存账号)
        if 摘要 is None or not _起点扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "success"
        状态["摘要"] = 摘要
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        raise
    except Exception as exc:
        if 阶段 == "wait_login" and (
            getattr(状态["client"], "status", "") == "expired" or time.time() >= 状态["expires_at"]
        ):
            状态["status"] = "expired"
            return
        状态["status"] = "error"
        核心.logger.warning("帮助控制台 起点扫码失败：阶段=%s，错误类型=%s", 阶段, type(exc).__name__)
    finally:
        状态["updated_at"] = time.time()
        try:
            await 状态["client"].关闭()
        except Exception:
            pass


async def _处理起点扫码开始(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，扫码账号无法保存")
    from 功能文件.管理功能.小说功能.小说 import 起点小说

    数据 = await 核心._读取请求JSON(request)
    设备 = (数据 or {}).get("device", "")
    if not isinstance(设备, str) or len(设备) > 64:
        return 核心._控制台错误(400, "设备标识应为 16～64 位十六进制字符")
    会话值 = 核心._取得请求会话(request)
    所有者 = 核心._扫码所有者(会话值)
    代次 = secrets.token_urlsafe(16)
    状态: dict[str, Any] = {
        "owner": 所有者,
        "session": 会话值,
        "appid": 获取当前机器人AppID(),
        "generation": 代次,
        "auth": 核心.控制台会话认证指纹,
        "config": 核心.获取控制台会话配置快照(),
        "status": "waiting",
    }
    核心.起点扫码启动代次[所有者] = 代次
    scan_id = ""
    客户端 = None
    已登记 = False
    try:
        await _取消起点扫码所有者(会话值, 取消启动=False)
        if not _起点扫码仍有效(状态):
            return 核心._控制台错误(409, "扫码会话已更新")
        # 其他控制台若在扫码期间换号或清除，旧二维码不得覆盖新状态。
        状态["account_revision"] = await 任务调度._控制台线程执行(起点小说.读取起点账号版本, 状态["config"])
        if not _起点扫码仍有效(状态):
            return 核心._控制台错误(409, "扫码会话已更新")
        设备标识 = 起点小说.规范化起点设备(设备)
        if 设备标识 is None:
            return 核心._控制台错误(400, "设备标识应为 16～64 位十六进制字符")
        客户端 = 起点小说.起点扫码登录客户端(设备=设备标识)
        图片 = await 客户端.获取登录二维码()
        if not _起点扫码仍有效(状态):
            return 核心._控制台错误(409, "扫码会话已更新")
        状态.update(client=客户端, device=设备标识, updated_at=time.time(), expires_at=time.time() + 300)
        scan_id = secrets.token_urlsafe(24)
        响应 = 核心._账号JSON(
            {
                **_起点扫码响应(scan_id, 状态),
                "qr_image": "data:image/png;base64," + base64.b64encode(图片).decode("ascii"),
            }
        )
        核心.起点扫码会话[scan_id] = 状态
        状态["task"] = asyncio.create_task(_运行起点扫码(scan_id))
        已登记 = True
        return 响应
    except Exception as exc:
        核心.logger.warning("帮助控制台 起点二维码获取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(502, "起点二维码获取失败，请稍后重试")
    finally:
        if not 已登记:
            if 核心.起点扫码会话.get(scan_id) is 状态:
                核心.起点扫码会话.pop(scan_id, None)
            if 核心.起点扫码启动代次.get(所有者) == 代次:
                核心.起点扫码启动代次.pop(所有者, None)
            if 客户端 is not None:
                try:
                    await 客户端.关闭()
                except Exception:
                    pass


async def _处理起点扫码状态(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    scan_id = str(request.query.get("scan_id") or "")
    状态 = 核心.起点扫码会话.get(scan_id)
    所有者 = 核心._扫码所有者(核心._取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return 核心._控制台错误(404, "扫码会话已结束，请重新获取二维码")
    if not _起点扫码仍有效(状态):
        await _移除起点扫码会话(scan_id, 所有者)
        return 核心._控制台错误(404, "扫码会话已结束，请重新获取二维码")
    响应 = _起点扫码响应(scan_id, 状态)
    if 状态.get("status") == "success" and isinstance(状态.get("摘要"), dict):
        响应["account"] = 状态["摘要"].get("account")
    return 核心._账号JSON(响应)


async def _处理起点扫码取消(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    scan_id = str((数据 or {}).get("scan_id") or "")
    会话值 = 核心._取得请求会话(request)
    所有者 = 核心._扫码所有者(会话值)
    if not scan_id:
        await _取消起点扫码所有者(会话值)
    else:
        await _移除起点扫码会话(scan_id, 所有者)
    return 核心._账号JSON({"ok": True, "message": "扫码会话已结束"})
