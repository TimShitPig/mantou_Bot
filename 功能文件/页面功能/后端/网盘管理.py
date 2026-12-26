"""网盘登录、账号管理、开关及群网盘选择。"""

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


async def _处理网盘切换(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，默认网盘不能保存")
    数据 = await 核心._读取请求JSON(request)
    网盘名 = str((数据 or {}).get("key") or "").strip()
    if 网盘名 not in {"UC", "夸克", "百度"}:
        return 核心._控制台错误(400, "网盘参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie, 网盘状态

        网盘已开启 = await 任务调度._控制台线程执行(
            网盘状态.网盘开关是否开启,
            核心._当前作用域配置(),
            网盘名,
        )
        if not 网盘已开启:
            return 核心._控制台错误(409, "该网盘已关闭，请先开启")
        可用账号 = await 任务调度._控制台线程执行(
            网盘Cookie.获取启用网盘账号列表,
            核心._当前作用域配置(),
            网盘名,
        )
        if not 可用账号:
            return 核心._控制台错误(409, "该网盘没有启用的账号")
    except Exception as exc:
        核心.logger.warning(
            "帮助控制台主网盘开关读取失败：平台=%s，错误类型=%s",
            网盘名,
            type(exc).__name__,
        )
        return 核心._控制台错误(409, "网盘状态暂时不可用")

    def _写入() -> None:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import 写入运行状态值

        写入运行状态值(核心._当前作用域配置(), "novel_share_pan", "active", 网盘名)

    try:
        await 任务调度._控制台线程执行(_写入)
        return JSON结果({"ok": True})
    except Exception as exc:
        核心.logger.warning("帮助控制台主网盘切换失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "主网盘保存失败，请检查数据库配置")


async def _处理网盘开关(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    if 数据 is None or not isinstance(数据.get("enabled"), bool):
        return 核心._控制台错误(400, "请求参数无效")
    网盘名 = str(数据.get("key") or "").strip()
    if 网盘名 not in {"UC", "夸克", "百度"}:
        return 核心._控制台错误(400, "网盘参数无效")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，网盘开关不能保存")
    启用 = bool(数据["enabled"])
    try:
        from 功能文件.管理功能.网盘功能 import 网盘状态

        await 任务调度._控制台线程执行(
            网盘状态.写入网盘开关,
            核心._当前作用域配置(),
            网盘名,
            启用,
        )
        return JSON结果({"ok": True, "enabled": 启用, "message": "网盘开关已更新，对所有机器人生效"})
    except Exception as exc:
        核心.logger.warning("帮助控制台网盘开关写入失败：平台=%s，错误类型=%s", 网盘名, type(exc).__name__)
        return 核心._控制台错误(409, "网盘开关保存失败，请检查数据库配置")


def _规范化网盘平台(平台: Any) -> str:
    文本 = str(平台 or "").strip()
    return {"uc": "UC", "UC": "UC", "夸": "夸克", "夸克": "夸克", "百度": "百度"}.get(文本, "")


async def _处理网盘账号列表(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    if not 平台:
        return 核心._控制台错误(400, "网盘参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        if 平台 == "夸克":
            await 网盘Cookie._刷新夸克账号资料(
                核心._当前作用域配置(),
                强制=request.query.get("refresh") == "1",
            )
        _, 快照 = await 任务调度._控制台线程执行(
            网盘Cookie.读取控制台网盘快照,
            核心._当前作用域配置(),
            (平台,),
        )
        摘要 = 快照[平台]["account_summary"]
        当前序号 = 快照[平台]["default_account"]
        return JSON结果(
            {
                "ok": True,
                "platform": 平台,
                "selected_account": 当前序号,
                "default_account": 当前序号,
                "accounts": 摘要,
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台网盘账号读取失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return 核心._控制台错误(500, "网盘账号读取失败")


async def _处理网盘账号新增(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await 核心._读取请求JSON(request)
    身份 = 核心._账号操作上下文(request)
    Cookie文本 = str((数据 or {}).get("cookie") or "").strip()
    if not 平台 or not Cookie文本:
        return 核心._控制台错误(400, "网盘账号参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        解析结果 = 网盘Cookie.解析网盘Cookie(f"{平台} Cookie: {Cookie文本}")
        if not 解析结果 or 解析结果[0] != 平台 or not 解析结果[1]:
            return 核心._控制台错误(400, "网盘账号格式无效")
        资料保存参数: dict[str, Any] = {}
        if 平台 == "夸克":
            账号资料 = await 网盘Cookie._获取夸克账号资料(解析结果[1])
            资料保存参数 = 网盘Cookie._夸克账号资料保存参数(账号资料)
        if (
            not 核心._账号操作仍有效(身份)
            or request.transport is None
            or request.transport.is_closing()
            or 核心.网页服务启动状态 is False
        ):
            return 核心._控制台错误(409, "登录状态已变化，请重新打开网盘设置")
        字段名 = 网盘Cookie.平台配置Cookie字段[平台]
        配置 = {**身份["config"], 字段名: 网盘Cookie._读取平台配置Cookie(核心._当前作用域配置(), 平台)}

        def 保存() -> int:
            if not 核心._账号操作仍有效(身份):
                raise RuntimeError("account_session_changed")
            return 网盘Cookie._保存网盘Cookie(配置, 平台, 解析结果[1], **资料保存参数)

        序号 = await 核心._账号受保护写入(保存)
        return JSON结果({"ok": True, "index": 序号, "message": f"{平台}账号已保存"})
    except Exception as exc:
        核心.logger.warning("帮助控制台网盘账号保存失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return 核心._控制台错误(409, "网盘账号保存失败，请检查数据库配置")


def _夸克网页扫码状态文案(状态: str) -> str:
    return {
        "waiting": "请使用夸克 App 扫描二维码，二维码有效期为 5 分钟。",
        "saving": "扫码成功，正在读取账号资料并保存。",
        "success": "夸克账号已添加。",
        "expired": "二维码已过期，请重新获取。",
        "cancelled": "扫码已取消。",
        "error": "扫码失败，请重新获取二维码。",
    }.get(状态, "扫码状态暂不可用。")


def _夸克扫码仍有效(状态: dict[str, Any]) -> bool:
    return (
        核心.夸克扫码启动代次.get(状态.get("owner")) == 状态.get("generation")
        and 核心.控制台会话.get(状态.get("session"), 0) > time.time()
        and hmac.compare_digest(核心.获取控制台认证指纹(状态.get("config")), 核心.控制台会话认证指纹)
    )


def _保存夸克扫码账号(状态: dict[str, Any], Cookie: str, 资料: dict[str, Any]) -> int:
    if not _夸克扫码仍有效(状态):
        return 0
    from 功能文件.管理功能.网盘功能 import 网盘Cookie

    return 网盘Cookie._保存网盘Cookie(状态["config"], "夸克", Cookie, **资料)


async def _运行夸克网页扫码(scan_id: str) -> None:
    状态 = 核心.夸克网页扫码会话.get(scan_id)
    if not 状态:
        return
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        Cookie = await 状态["client"].等待登录并获取Cookie(状态["token"], timeout=300, interval=2)
        if not _夸克扫码仍有效(状态):
            状态["status"] = "cancelled"
            return
        状态["status"] = "saving"
        状态["updated_at"] = time.time()
        账号资料 = await 网盘Cookie._获取夸克账号资料(Cookie)
        资料保存参数 = 网盘Cookie._夸克账号资料保存参数(账号资料)
        序号 = await 任务调度._控制台线程执行(
            _保存夸克扫码账号,
            状态,
            Cookie,
            资料保存参数,
        )
        if not 序号:
            状态["status"] = "cancelled"
            return
        状态["status"] = "success"
        状态["index"] = int(序号)
        状态["updated_at"] = time.time()
    except asyncio.CancelledError:
        状态["status"] = "cancelled"
        状态["updated_at"] = time.time()
        raise
    except TimeoutError:
        状态["status"] = "expired"
        状态["updated_at"] = time.time()
    except Exception as exc:
        阶段 = str(getattr(exc, "阶段", "save" if 状态.get("status") == "saving" else "poll"))
        核心.logger.warning(
            "帮助控制台夸克扫码失败：阶段=%s，错误类型=%s",
            阶段,
            type(exc).__name__,
        )
        状态["status"] = "error"
        状态["updated_at"] = time.time()
    finally:
        状态.pop("token", None)
        try:
            await 状态["client"].关闭()
        except Exception as exc:
            核心.logger.debug("帮助控制台夸克扫码会话关闭失败：错误类型=%s", type(exc).__name__)


async def _移除夸克网页扫码会话(scan_id: str, 所有者: str | None = None) -> bool:
    状态 = 核心.夸克网页扫码会话.get(scan_id)
    if not 状态 or (所有者 is not None and 状态.get("owner") != 所有者):
        return False
    if 核心.夸克扫码启动代次.get(状态.get("owner")) == 状态.get("generation"):
        核心.夸克扫码启动代次.pop(状态.get("owner"), None)
    任务 = 状态.get("task")
    if isinstance(任务, asyncio.Task) and not 任务.done():
        任务.cancel()
        await asyncio.gather(任务, return_exceptions=True)
    try:
        await 状态["client"].关闭()
    except Exception as exc:
        核心.logger.debug("帮助控制台夸克扫码会话关闭失败：错误类型=%s", type(exc).__name__)
    核心.夸克网页扫码会话.pop(scan_id, None)
    return True


async def _取消夸克网页扫码所有者(所有者: str, 取消启动: bool = True) -> None:
    if not 所有者:
        return
    所有者摘要集合 = 核心._待取消扫码所有者(所有者)
    if 取消启动:
        for 摘要 in 所有者摘要集合:
            核心.夸克扫码启动代次.pop(摘要, None)
    for scan_id, 状态 in list(核心.夸克网页扫码会话.items()):
        if 状态.get("owner") in 所有者摘要集合:
            await _移除夸克网页扫码会话(scan_id, 状态.get("owner"))


async def _取消全部夸克网页扫码() -> None:
    核心.夸克扫码启动代次.clear()
    for scan_id in list(核心.夸克网页扫码会话):
        await _移除夸克网页扫码会话(scan_id)


async def _处理夸克网页扫码开始(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if _规范化网盘平台(request.match_info.get("platform")) != "夸克":
        return 核心._控制台错误(400, "网盘参数无效")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，扫码账号不能保存")

    from 功能文件.管理功能.网盘功能 import 网盘Cookie

    会话值 = 核心._取得请求会话(request)
    所有者 = 核心._扫码所有者(会话值)
    代次 = secrets.token_urlsafe(16)
    核心.夸克扫码启动代次[所有者] = 代次
    客户端 = None
    已登记 = False

    def 仍有效() -> bool:
        return (
            核心.夸克扫码启动代次.get(所有者) == 代次
            and 核心.网页服务启动状态 is not False
            and 核心._请求已授权(request)
        )

    try:
        await _取消夸克网页扫码所有者(会话值, 取消启动=False)
        if not 仍有效():
            return 核心._控制台错误(409, "扫码会话已结束")
        客户端 = 网盘Cookie.夸克扫码登录客户端()
        Token, 登录地址 = await 客户端.获取登录二维码()
        图片字节 = await asyncio.to_thread(网盘Cookie.生成夸克登录二维码, 登录地址)
        if not 仍有效():
            return 核心._控制台错误(409, "扫码会话已结束")
        图片编码 = base64.b64encode(图片字节).decode("ascii")
        scan_id = secrets.token_urlsafe(24)
        状态: dict[str, Any] = {
            "owner": 所有者,
            "session": 会话值,
            "appid": 获取当前机器人AppID(),
            "config": 核心.获取控制台会话配置快照(),
            "generation": 代次,
            "client": 客户端,
            "token": Token,
            "status": "waiting",
            "updated_at": time.time(),
            "index": 0,
        }
        核心.夸克网页扫码会话[scan_id] = 状态
        状态["task"] = asyncio.create_task(_运行夸克网页扫码(scan_id))
        已登记 = True
        return JSON结果(
            {
                "ok": True,
                "scan_id": scan_id,
                "qr_image": f"data:image/png;base64,{图片编码}",
                "status": "waiting",
                "message": _夸克网页扫码状态文案("waiting"),
                "expires_in": 300,
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台夸克二维码获取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(502, "夸克二维码获取失败，请稍后重试")
    finally:
        if not 已登记:
            if 核心.夸克扫码启动代次.get(所有者) == 代次:
                核心.夸克扫码启动代次.pop(所有者, None)
            if 客户端 is not None:
                try:
                    await 客户端.关闭()
                except Exception as exc:
                    核心.logger.debug("夸克扫码会话关闭失败：错误类型=%s", type(exc).__name__)


async def _处理夸克网页扫码状态(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if _规范化网盘平台(request.match_info.get("platform")) != "夸克":
        return 核心._控制台错误(400, "网盘参数无效")
    scan_id = str(request.match_info.get("scan_id") or "").strip()
    状态 = 核心.夸克网页扫码会话.get(scan_id)
    所有者 = 核心._扫码所有者(核心._取得请求会话(request))
    if not 状态 or 状态.get("owner") != 所有者:
        return 核心._控制台错误(404, "扫码会话已结束，请重新获取二维码")
    当前状态 = str(状态.get("status") or "error")
    if 当前状态 in {"success", "expired", "cancelled", "error"}:
        if time.time() - float(状态.get("updated_at") or 0) > 300:
            await _移除夸克网页扫码会话(scan_id, 状态.get("owner"))
            return 核心._控制台错误(404, "扫码会话已结束，请重新获取二维码")
    return JSON结果(
        {
            "ok": True,
            "status": 当前状态,
            "message": _夸克网页扫码状态文案(当前状态),
            "index": int(状态.get("index") or 0),
        },
        headers={"Cache-Control": "no-store"},
    )


async def _处理夸克网页扫码取消(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if _规范化网盘平台(request.match_info.get("platform")) != "夸克":
        return 核心._控制台错误(400, "网盘参数无效")
    scan_id = str(request.match_info.get("scan_id") or "").strip()
    if not scan_id:
        await _取消夸克网页扫码所有者(核心._取得请求会话(request))
        return JSON结果({"ok": True, "message": "扫码会话已结束"})
    所有者 = 核心._扫码所有者(核心._取得请求会话(request))
    await _移除夸克网页扫码会话(scan_id, 所有者)
    return JSON结果({"ok": True, "message": "扫码会话已结束"})


async def _处理网盘账号删除(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await 核心._读取请求JSON(request)
    序号 = (数据 or {}).get("index")
    凭据引用 = (数据 or {}).get("credential_ref")
    if not 平台 or type(序号) is not int or 序号 < 1:
        return 核心._控制台错误(400, "账号序号无效")
    if not isinstance(凭据引用, str) or not re.fullmatch(r"[0-9a-f]{64}", 凭据引用):
        return 核心._控制台错误(400, "请刷新页面后重新确认要删除的网盘账号")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, 原因 = await 核心._账号受保护写入(
            网盘Cookie._删除网盘账号, 核心._当前作用域配置(), 平台, 序号, 凭据引用=凭据引用
        )
        if not 成功:
            return 核心._控制台错误(409, 原因)
        return JSON结果({"ok": True, "message": "账号已删除"})
    except Exception as exc:
        核心.logger.warning("帮助控制台网盘账号删除失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return 核心._控制台错误(409, "网盘账号删除失败")


async def _处理网盘账号开关(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await 核心._读取请求JSON(request)
    try:
        序号 = int((数据 or {}).get("index"))
    except (TypeError, ValueError):
        序号 = 0
    启用 = (数据 or {}).get("enabled")
    if not 平台 or 序号 < 1 or not isinstance(启用, bool):
        return 核心._控制台错误(400, "网盘账号参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, _ = await 任务调度._控制台线程执行(
            网盘Cookie._设置网盘账号启用,
            核心._当前作用域配置(),
            平台,
            序号,
            启用,
        )
        if not 成功:
            return 核心._控制台错误(409, "账号状态保存失败，请检查账号和数据库配置")
        return JSON结果(
            {
                "ok": True,
                "enabled": 启用,
                "message": f"{平台}账号{序号}{'已启用' if 启用 else '已停用'}",
            }
        )
    except Exception as exc:
        核心.logger.warning(
            "帮助控制台网盘账号开关失败：平台=%s，错误类型=%s",
            平台,
            type(exc).__name__,
        )
        return 核心._控制台错误(409, "账号状态保存失败，请检查数据库配置")


async def _处理网盘账号默认(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    平台 = _规范化网盘平台(request.match_info.get("platform"))
    数据 = await 核心._读取请求JSON(request)
    try:
        序号 = int((数据 or {}).get("index"))
    except (TypeError, ValueError):
        序号 = 0
    if not 平台 or 序号 < 1:
        return 核心._控制台错误(400, "网盘账号参数无效")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，默认账号不能保存")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, _ = await 任务调度._控制台线程执行(
            网盘Cookie.设置默认网盘账号序号,
            核心._当前作用域配置(),
            平台,
            序号,
        )
        if not 成功:
            return 核心._控制台错误(409, "默认账号设置失败，请检查账号状态和数据库配置")
        return JSON结果(
            {
                "ok": True,
                "default_account": 序号,
                "message": f"{平台}默认账号已更新",
            }
        )
    except Exception as exc:
        核心.logger.warning(
            "帮助控制台网盘默认账号写入失败：平台=%s，错误类型=%s",
            平台,
            type(exc).__name__,
        )
        return 核心._控制台错误(409, "默认账号保存失败，请检查数据库配置")


async def _处理网盘账号选择(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    平台 = _规范化网盘平台((数据 or {}).get("platform"))
    群标识 = str((数据 or {}).get("group_id") or "").strip()
    try:
        序号 = int((数据 or {}).get("index"))
    except (TypeError, ValueError):
        序号 = 0
    if not 平台 or not 群标识 or len(群标识) > 128 or 序号 < 1:
        return 核心._控制台错误(400, "群账号参数无效")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        成功, _ = await 任务调度._控制台线程执行(
            网盘Cookie.设置网盘账号序号按群标识,
            核心._当前作用域配置(),
            平台,
            序号,
            群标识,
        )
        if not 成功:
            return 核心._控制台错误(409, "群账号选择失败，请检查账号和数据库配置")
        return JSON结果({"ok": True, "message": "群账号选择已保存"})
    except Exception as exc:
        核心.logger.warning("帮助控制台群账号选择失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
        return 核心._控制台错误(409, "群账号选择失败")


def _构建群网盘选择数据(配置: Any, 群标识: str) -> dict[str, Any]:
    from 功能文件.管理功能.网盘功能 import 网盘Cookie

    return {"ok": True, "editable": 核心._数据库会话可用(), **网盘Cookie.获取群网盘选择摘要(配置, 群标识)}


async def _处理群网盘选择(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    群标识 = str((数据 or {}).get("chat_id") or "").strip()
    操作 = str((数据 or {}).get("action") or "get").strip().lower()
    if not 群标识 or len(群标识) > 128:
        return 核心._控制台错误(400, "群标识无效")
    if 操作 == "get":
        try:
            结果 = await 任务调度._控制台线程执行(
                _构建群网盘选择数据,
                核心._当前作用域配置(),
                群标识,
            )
            return JSON结果(结果, headers={"Cache-Control": "no-store"})
        except Exception as exc:
            核心.logger.warning(
                "帮助控制台群网盘选择读取失败：错误类型=%s",
                type(exc).__name__,
            )
            return 核心._控制台错误(500, "群网盘选择读取失败")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，群网盘选择不能保存")
    try:
        from 功能文件.管理功能.网盘功能 import 网盘Cookie

        if 操作 == "reset":
            成功, _ = await 任务调度._控制台线程执行(
                网盘Cookie.清除群网盘账号选择,
                核心._当前作用域配置(),
                群标识,
            )
            if not 成功:
                return 核心._控制台错误(409, "群网盘选择清除失败")
            return JSON结果({"ok": True, "message": "已恢复全局默认网盘"})
        if 操作 == "file":
            成功, _ = await 任务调度._控制台线程执行(网盘Cookie.设置群小说文件直发, 核心._当前作用域配置(), 群标识)
            if not 成功:
                return 核心._控制台错误(409, "群文件直发设置失败")
            return JSON结果({"ok": True, "message": "本群已关闭网盘，小说将直接发送文件"})
        if 操作 != "set":
            return 核心._控制台错误(400, "群网盘操作无效")
        平台 = _规范化网盘平台((数据 or {}).get("platform"))
        try:
            序号 = int((数据 or {}).get("index"))
        except (TypeError, ValueError):
            序号 = 0
        if not 平台 or 序号 < 1:
            return 核心._控制台错误(400, "群网盘账号参数无效")
        成功, _ = await 任务调度._控制台线程执行(
            网盘Cookie.设置群网盘账号选择,
            核心._当前作用域配置(),
            平台,
            序号,
            群标识,
        )
        if not 成功:
            return 核心._控制台错误(409, "群网盘选择失败，请检查账号状态")
        return JSON结果({"ok": True, "message": "本群网盘账号已更新"})
    except Exception as exc:
        核心.logger.warning(
            "帮助控制台群网盘选择写入失败：错误类型=%s",
            type(exc).__name__,
        )
        return 核心._控制台错误(409, "群网盘选择保存失败")
