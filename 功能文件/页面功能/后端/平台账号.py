"""STV 与 ZLibrary 账号操作。"""

from __future__ import annotations

import re
from typing import Any

from aiohttp import web

from .. import 帮助网页后端 as 核心
from .传输 import JSON结果


async def _处理ZLibrary账号资料(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    try:
        import importlib

        模块 = importlib.import_module("功能文件.管理功能.小说功能.小说.Z-Library小说")
        if request.path == "/api/zlibrary-accounts":
            摘要 = await 模块.获取ZLibrary账号列表(核心._当前作用域配置())
        else:
            摘要 = await 模块.获取ZLibrary账号摘要(
                核心._当前作用域配置(), 刷新=request.method == "POST", 账号标识=request.query.get("account_id", "")
            )
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        return JSON结果({"ok": True, **摘要}, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})
    except Exception as exc:
        核心.logger.warning("帮助控制台 ZLibrary账号资料读取失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(502, "账号资料暂不可用，请稍后刷新")


async def _处理ZLibrary账号管理(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，账号未保存")
    数据 = await 核心._读取请求JSON(request)
    if not 数据:
        return 核心._控制台错误(400, "账号参数无效")
    try:
        import importlib

        模块 = importlib.import_module("功能文件.管理功能.小说功能.小说.Z-Library小说")
        函数 = 模块.导入ZLibrary账号 if request.path.endswith("/import") else 模块.管理ZLibrary账号
        摘要 = await 函数(核心.获取控制台会话配置快照(), 数据, lambda: 核心._请求已授权(request))
        if not 核心._请求已授权(request):
            return 核心._控制台错误(401, "请重新登录控制台")
        return JSON结果({"ok": True, **摘要}, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})
    except PermissionError:
        return 核心._控制台错误(401, "请重新登录控制台")
    except ValueError as exc:
        # 此业务层 ValueError 只含固定短提示，不含上游响应或凭据。
        允许 = {
            "账号操作参数无效",
            "请选择一个账号",
            "分组或备注过长",
            "账号已变化或尚未完成注册，请刷新",
            "请先启用账号",
            "账号额度未确认或已耗尽，暂不能切换",
            "账号已变化，请刷新后重试",
            "每次导入 1～50 个账号",
            "账号格式无效",
            "邮箱或密码格式无效",
            "导入内容包含重复邮箱",
        }
        return 核心._控制台错误(409, str(exc) if str(exc) in 允许 else "账号参数无效")
    except Exception as exc:
        核心.logger.warning("帮助控制台 ZLibrary账号操作失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(502, "账号操作失败，请刷新列表确认后重试")


def _STVJSON(数据: dict[str, Any], 状态码: int = 200) -> JSON结果:
    return JSON结果(
        数据,
        status=状态码,
        headers={
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer",
        },
    )


def _STV操作错误(异常: Exception, 操作: str) -> JSON结果:
    """只返回固定分类提示，不把服务端原文或账号凭据带到浏览器。"""
    分类 = getattr(异常, "category", "")
    if 分类 == "account_changed":
        return _STVJSON({"ok": False, "error": "STV 账号已变化，请刷新列表后重新确认"}, 409)
    if 分类 == "breakthrough_unavailable":
        return _STVJSON({"ok": False, "error": "当前境界未提供可用突破入口，未提交突破；请先查询修为"}, 409)
    核心.logger.warning("帮助控制台 STV账号操作失败：阶段=%s，错误类型=%s", 操作, type(异常).__name__)
    if isinstance(异常, PermissionError):
        return _STVJSON({"ok": False, "error": "登录状态已更新，请重新登录控制台"}, 401)
    if isinstance(异常, ValueError):
        return _STVJSON({"ok": False, "error": "账号或操作参数无效，请检查后重试"}, 400)
    if 分类 in {"operation_unconfirmed", "reward_unconfirmed", "result_unknown"}:
        提示 = "操作结果未确认，请先查询修为或背包，勿重复提交"
    elif 分类 in {"credential_invalid", "account_required", "not_logged_in"}:
        提示 = "账号登录态无效，请重新登录或在官方 App 完成验证"
    elif 分类 in {"database_unavailable", "database_required"}:
        提示 = "数据库暂时不可用，账号设置未保存"
    elif 分类 == "timeout":
        提示 = "STV 查询超时，请稍后重试"
    elif 分类 == "network_error":
        提示 = "STV 网络连接暂时异常，请稍后重试"
    else:
        提示 = "STV 账号操作未完成，请稍后查询状态"
    return _STVJSON({"ok": False, "error": 提示}, 409)


async def _处理STV账号(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return _STVJSON({"ok": False, "error": "请先登录控制台"}, 401)
    状态 = 核心._账号操作上下文(request)
    try:
        from 功能文件.管理功能.小说功能.小说 import STV小说

        摘要 = await STV小说.读取STV账号摘要(状态["config"])
        if not 核心._账号操作仍有效(状态):
            raise PermissionError()
        return _STVJSON({"ok": True, "editable": 核心._数据库会话可用(状态["config"]), **摘要})
    except Exception as exc:
        return _STV操作错误(exc, "summary")


async def _STV修改请求(request: web.Request, 操作: str) -> JSON结果:
    if not 核心._请求已授权(request):
        return _STVJSON({"ok": False, "error": "请先登录控制台"}, 401)
    if not 核心._请求来自同源(request):
        return _STVJSON({"ok": False, "error": "请求来源无效"}, 403)
    if not 核心._数据库会话可用():
        return _STVJSON({"ok": False, "error": "数据库未配置，账号设置未保存"}, 409)
    数据 = await 核心._读取请求JSON(request)
    if not isinstance(数据, dict):
        return _STVJSON({"ok": False, "error": "请求参数无效"}, 400)
    状态 = 核心._账号操作上下文(request)
    仍有效 = lambda: 核心._账号操作仍有效(状态)
    try:
        from 功能文件.管理功能.小说功能.小说 import STV小说

        if not 仍有效():
            raise PermissionError()
        if 操作 == "auth":
            动作 = 数据.get("action")
            用户名, 密码, 重复密码 = 数据.get("username"), 数据.get("password"), 数据.get("repeat_password", "")
            if (
                动作 not in {"login", "register"}
                or not isinstance(用户名, str)
                or not 0 < len(用户名.strip()) <= 128
                or not isinstance(密码, str)
                or not 0 < len(密码) <= 4096
                or not isinstance(重复密码, str)
                or len(重复密码) > 4096
                or (动作 == "register" and 密码 != 重复密码)
            ):
                raise ValueError()
            摘要 = await STV小说.登录STV账号(
                状态["config"],
                用户名,
                密码,
                注册=动作 == "register",
                重复密码=重复密码,
                提交前校验=仍有效,
            )
            响应 = {"ok": True, "editable": True, **摘要}
        elif 操作 == "delete":
            版本 = 数据.get("revision")
            if (
                数据.get("action") != "delete"
                or set(数据) - {"action", "revision", "appid"}
                or not isinstance(版本, str)
                or not re.fullmatch(r"[a-f0-9]{64}", 版本)
            ):
                return _STVJSON({"ok": False, "error": "请刷新页面后重新确认要删除的 STV 账号"}, 400)
            摘要 = await STV小说.删除STV账号(状态["config"], 预期版本=版本, 提交前校验=仍有效)
            响应 = {"ok": True, "editable": True, **摘要}
        else:
            动作 = 数据.get("action")
            if 动作 in {"online", "rewards"}:
                if not isinstance(数据.get("enabled"), bool):
                    raise ValueError()
                摘要 = await STV小说.设置STV开关(
                    状态["config"],
                    名称=动作,
                    启用=数据["enabled"],
                    提交前校验=仍有效,
                )
                响应 = {"ok": True, "editable": True, **摘要}
            elif 动作 in {"refresh", "cultivation", "breakthrough", "inventory", "item", "use"}:
                物品ID = 数据.get("item_id", "")
                if (
                    not isinstance(物品ID, str)
                    or len(物品ID) > 128
                    or (动作 in {"item", "use"} and not 物品ID.strip())
                ):
                    raise ValueError()
                操作结果 = await STV小说.执行STV账号操作(
                    状态["config"],
                    操作=动作,
                    物品ID=物品ID,
                    提交前校验=仍有效,
                    附带摘要=True,
                )
                响应 = {"ok": True, "editable": True, **操作结果["summary"], "result": 操作结果["result"]}
            else:
                raise ValueError()
        if not 仍有效():
            raise PermissionError()
        return _STVJSON(响应)
    except Exception as exc:
        return _STV操作错误(exc, 操作)


async def _处理STV账号登录(request: web.Request) -> JSON结果:
    return await _STV修改请求(request, "auth")


async def _处理STV账号删除(request: web.Request) -> JSON结果:
    return await _STV修改请求(request, "delete")


async def _处理STV账号操作(request: web.Request) -> JSON结果:
    return await _STV修改请求(request, "action")
