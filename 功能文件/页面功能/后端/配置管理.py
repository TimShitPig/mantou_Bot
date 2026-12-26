"""插件配置定义、校验、共用配置写入和小说开关。"""

from __future__ import annotations

import asyncio
import copy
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

插件配置字段定义: dict[str, dict[str, Any]] = {
    "image_host_token": {
        "category": "basic_settings",
        "label": "自建图床 API Token",
        "kind": "secret",
        "secret": True,
        "hint": "填写图床生成的 imgbed_ 开头 Token；只写入、不回显，留空保留原值。",
    },
    "group_file_cleanup_admin_qq": {
        "category": "basic_settings",
        "label": "插件管理员白名单",
        "kind": "admin_list",
        "secret": False,
    },
    "qq_reader_api_enabled": {
        "category": "qq_reader_api_settings",
        "label": "开启 QQ 阅读开放接口",
        "kind": "boolean",
        "secret": False,
        "default": False,
        "hint": "服务共用，复用帮助网页端口；只需 API Key，无需 AppID。",
    },
    "qq_reader_api_keys": {
        "category": "qq_reader_api_settings",
        "label": "QQ 阅读 API Keys",
        "kind": "api_keys",
        "secret": True,
        "hint": "每行一个 Key。填写后保存将替换全部 Key；留空不修改。可随机生成并追加，或单独撤销。",
    },
    "welcome_tutorial_image_width": {
        "category": "help_web_settings",
        "label": "使用教程图片宽度（像素）",
        "kind": "number",
        "secret": False,
        "default": 480,
    },
    "help_web_domain": {
        "category": "help_web_settings",
        "label": "公开资源/API地址",
        "kind": "text",
        "secret": False,
    },
    "help_web_host": {
        "category": "help_web_settings",
        "label": "API 服务监听地址",
        "kind": "text",
        "secret": False,
    },
    "help_web_port": {
        "category": "help_web_settings",
        "label": "API 服务端口",
        "kind": "number",
        "secret": False,
    },
    "help_web_admin_username": {
        "category": "help_web_settings",
        "label": "馒头控制台登录账号",
        "kind": "text",
        "secret": False,
    },
    "help_web_admin_password": {
        "category": "help_web_settings",
        "label": "馒头控制台登录密码",
        "kind": "secret",
        "secret": True,
    },
    "zlibrary_mail_api_key": {
        "category": "zlibrary_account_settings",
        "label": "ZLibrary 邮箱 API Key",
        "kind": "secret",
        "secret": True,
        "placeholder": "输入 AC- 开头的邮箱 API Key",
        "hint": "只写入、不回显；留空保持原值。保存后可发送“测试账号”，已有账号继续复用。",
    },
    "zlibrary_registration_rx": {
        "category": "zlibrary_account_settings",
        "label": "ZLibrary 注册表单 rx",
        "kind": "text",
        "secret": False,
        "default": "215",
        "hint": "默认 215，仅在远端注册表单变更时调整。",
    },
    "shaoniandream_session": {
        "category": "shaoniandream_settings",
        "label": "少年梦登录会话 JSON",
        "kind": "secret",
        "secret": True,
        "hint": "可用手机号和密码登录；也兼容粘贴已有登录结果或会话 JSON。只保存用户 ID 和 logintoken，密码不保存。所有机器人共用，只写入、不回显，留空保留，自动获取已有草稿作品 ID。",
    },
    "uc_pan_upload_dir": {
        "category": "uc_pan_settings",
        "label": "UC 上传目录",
        "kind": "text",
        "secret": False,
    },
    "quark_pan_upload_dir": {
        "category": "quark_pan_settings",
        "label": "夸克上传目录",
        "kind": "text",
        "secret": False,
    },
    "baidu_pan_upload_dir": {
        "category": "baidu_pan_settings",
        "label": "百度上传目录",
        "kind": "text",
        "secret": False,
    },
    "database_host": {
        "category": "database_settings",
        "label": "数据库地址",
        "kind": "text",
        "secret": False,
        "hint": "支持 IP、域名或带端口的 MySQL 地址。修改后重载插件生效。",
    },
    "database_port": {
        "category": "database_settings",
        "label": "数据库端口",
        "kind": "number",
        "secret": False,
        "default": "3306",
        "hint": "留空使用地址内端口，地址未带端口时使用 3306；有效范围 1 至 65535。",
    },
    "database_user": {
        "category": "database_settings",
        "label": "数据库用户名",
        "kind": "text",
        "secret": False,
        "hint": "MySQL 登录用户名。",
    },
    "database_name": {
        "category": "database_settings",
        "label": "数据库名",
        "kind": "text",
        "secret": False,
        "hint": "留空时使用数据库用户名作为数据库名。",
        "placeholder": "留空时与用户名相同",
    },
    "database_password": {
        "category": "database_settings",
        "label": "数据库密码",
        "kind": "secret",
        "secret": True,
        "hint": "密码仅写入、不回显；已配置时留空表示不修改。",
    },
    "database_ssl_mode": {
        "category": "database_settings",
        "label": "数据库加密连接",
        "kind": "select",
        "secret": False,
        "default": "preferred",
        "options": [
            {"value": "preferred", "label": "自动协商"},
            {"value": "required", "label": "必须加密"},
            {"value": "verify_identity", "label": "验证证书与主机名"},
            {"value": "disabled", "label": "关闭 TLS"},
        ],
        "hint": "公网数据库可选择必须加密；验证证书时地址须与证书匹配。",
    },
    "database_ssl_ca": {
        "category": "database_settings",
        "label": "数据库 CA 证书",
        "kind": "text",
        "secret": False,
        "default": "",
        "hint": "可选，填写 AstrBot 所在服务器可读取的 CA 证书文件；留空使用系统证书。",
    },
    "database_connect_timeout": {
        "category": "database_settings",
        "label": "数据库连接超时（秒）",
        "kind": "number",
        "secret": False,
        "default": "10",
        "hint": "有效范围 1 至 60 秒。",
    },
}

配置字段分类显示名 = {
    "qq_reader_api_settings": "QQ 阅读开放接口",
    "zlibrary_account_settings": "ZLibrary 账号注册",
    "shaoniandream_settings": "少年梦账号",
    "basic_settings": "权限设置",
    "help_web_settings": "帮助网页",
    "uc_pan_settings": "UC 网盘",
    "quark_pan_settings": "夸克网盘",
    "baidu_pan_settings": "百度网盘",
    "database_settings": "数据库连接",
}


def _读取插件配置摘要() -> dict[str, Any]:
    配置 = 核心._当前作用域配置()
    try:
        from 功能文件.管理功能.基础功能.插件运行 import 权限工具

        权限工具.同步管理员白名单(配置)
    except Exception as exc:
        核心.logger.debug("帮助控制台管理员白名单同步失败：错误类型=%s", type(exc).__name__)
    字段列表: list[dict[str, Any]] = []
    for 字段名, 定义 in 插件配置字段定义.items():
        原值 = 核心._读取插件配置值(
            配置,
            str(定义["category"]),
            字段名,
            定义.get("default", [] if 定义["kind"] == "admin_list" else ""),
        )
        if 字段名 == "shaoniandream_session" and not 获取当前机器人AppID(配置):
            原值 = ""
        项目: dict[str, Any] = {
            "key": 字段名,
            "category": 定义["category"],
            "category_name": 配置字段分类显示名.get(str(定义["category"]), str(定义["category"])),
            "label": 定义["label"],
            "kind": 定义["kind"],
            "secret": bool(定义.get("secret")),
            "configured": bool(原值),
            "scope": "shared",
        }
        if 定义.get("hint"):
            项目["hint"] = str(定义["hint"])
        if 定义.get("placeholder"):
            项目["placeholder"] = str(定义["placeholder"])
        if 定义.get("options"):
            项目["options"] = list(定义["options"])
        if 定义["kind"] == "api_keys":
            from 功能文件.页面功能 import QQ阅读开放接口

            项目["keys"] = QQ阅读开放接口.读取接口密钥摘要(配置)
            项目["count"] = len(项目["keys"])
            项目["configured"] = bool(项目["keys"])
        elif 定义["kind"] == "admin_list":
            值列表 = 原值 if isinstance(原值, list) else str(原值 or "").split(",")
            值列表 = [str(值).strip() for 值 in 值列表 if str(值).strip()]
            项目["count"] = len(值列表)
            # 管理员标识不是密钥，网页需要能编辑它；其它敏感字段仍只返回摘要。
            项目["value"] = 值列表
        elif 定义["kind"] == "boolean":
            文本值 = str(原值 or "").strip().lower()
            项目["value"] = (
                原值 if isinstance(原值, bool) else 文本值 in {"1", "true", "yes", "on", "enabled", "开启", "开"}
            )
        elif not 定义.get("secret"):
            项目["value"] = list(原值) if isinstance(原值, list) else str(原值 or "")
        else:
            # 敏感值只返回是否已配置。Cookie、密码、数据库凭据和密钥
            # 即使脱敏后也不应进入网页响应。
            项目["configured"] = bool(原值)
        字段列表.append(项目)
    return {
        "editable": 核心._插件配置可持久化(配置) or isinstance(配置, dict),
        "restart_required": True,
        "fields": 字段列表,
        "appid": 获取当前机器人AppID(配置),
    }


def _校验插件配置字段(字段名: str, 值: Any) -> Any:
    定义 = 插件配置字段定义.get(字段名)
    if not 定义:
        raise ValueError("配置字段不支持")
    kind = 定义["kind"]
    if kind == "api_keys":
        from 功能文件.页面功能 import QQ阅读开放接口

        return QQ阅读开放接口.规范接口密钥列表(值)
    if kind == "select":
        文本 = str(值 or "").strip()
        允许值 = {str(项.get("value")) if isinstance(项, dict) else str(项) for 项 in 定义.get("options", [])}
        if 文本 not in 允许值:
            raise ValueError("配置选项无效")
        return 文本
    if kind == "boolean":
        if isinstance(值, bool):
            return 值
        文本 = str(值 or "").strip().lower()
        if 文本 in {"1", "true", "yes", "on", "enabled", "开启", "开"}:
            return True
        if 文本 in {"0", "false", "no", "off", "disabled", "关闭", "关"}:
            return False
        raise ValueError("布尔配置值无效")
    if 定义.get("secret"):
        if 字段名 == "shaoniandream_session":
            if not isinstance(值, str) or not 值.strip() or len(值) > 20000:
                raise ValueError("少年梦登录会话 JSON 格式无效")
            try:
                会话 = json.loads(值)
            except (json.JSONDecodeError, RecursionError):
                raise ValueError("少年梦登录会话 JSON 格式无效") from None
            if isinstance(会话, dict) and "response" in 会话:
                会话 = 会话["response"]
            if isinstance(会话, dict) and "data" in 会话:
                if type(会话.get("status")) is not int or 会话["status"] != 1:
                    raise ValueError("少年梦登录结果未成功")
                会话 = 会话["data"]
            if not isinstance(会话, dict):
                raise ValueError("少年梦登录会话 JSON 格式无效")
            用户编号, 令牌 = 会话.get("id"), 会话.get("logintoken")
            if type(用户编号) is not int or 用户编号 <= 0:
                raise ValueError("少年梦用户 ID 格式无效")
            if (
                not isinstance(令牌, str)
                or not 令牌.strip()
                or len(令牌) > 4096
                or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 令牌)
            ):
                raise ValueError("少年梦登录令牌格式无效")
            return json.dumps({"id": 用户编号, "logintoken": 令牌}, ensure_ascii=False, separators=(",", ":"))
        if 字段名 == "image_host_token":
            if not isinstance(值, str) or not re.fullmatch(r"imgbed_[A-Za-z0-9_-]{16,256}", 值):
                raise ValueError("图床 Token 格式无效")
            return 值
        文本 = str(值 or "").strip()
        if not 文本 and not 定义.get("allow_empty"):
            raise ValueError("敏感字段不能为空")
        if len(文本) > 20000:
            raise ValueError("配置值过长")
        if 字段名 == "zlibrary_mail_api_key" and not re.fullmatch(r"AC-[A-Za-z0-9_-]{1,256}", 文本):
            raise ValueError("邮箱 API Key 格式无效")
        return 文本
    if kind == "admin_list":
        原列表 = 值 if isinstance(值, list) else re.split(r"[,，\n\r\s]+", str(值 or ""))
        结果 = []
        for 项 in 原列表:
            文本 = str(项 or "").strip()
            if 文本 and 文本 not in 结果:
                if len(文本) > 128:
                    raise ValueError("管理员标识过长")
                结果.append(文本)
        if len(结果) > 200:
            raise ValueError("管理员白名单过多")
        return 结果
    文本 = str(值 or "").strip()
    if len(文本) > 500:
        raise ValueError("配置值过长")
    if 字段名 == "welcome_tutorial_image_width":
        if not 文本.isdigit() or not 160 <= int(文本) <= 1080:
            raise ValueError("教程图片宽度应为 160 至 1080 像素")
        return int(文本)
    if 字段名 == "database_port":
        if not 文本:
            return ""
        if not 文本.isdigit() or not 1 <= int(文本) <= 65535:
            raise ValueError("数据库端口无效")
        return 文本
    if 字段名 == "database_connect_timeout":
        if not 文本.isdigit() or not 1 <= int(文本) <= 60:
            raise ValueError("数据库连接超时应为 1 至 60 秒")
        return int(文本)
    if 字段名 == "database_ssl_ca" and any(ord(字符) < 32 for 字符 in 文本):
        raise ValueError("数据库证书路径无效")
    if 字段名 == "database_name":
        if len(文本) > 64 or any(ord(字符) < 32 or ord(字符) == 127 or 字符 in "`\\" for 字符 in 文本):
            raise ValueError("数据库名无效")
        return 文本
    if 字段名 == "help_web_port":
        if not 文本.isdigit() or not 1 <= int(文本) <= 65535:
            raise ValueError("帮助网页端口无效")
        return 文本
    if 字段名 == "help_web_domain":
        if not 文本:
            return ""
        地址 = 核心._规范化公开地址(文本)
        if not 地址:
            raise ValueError("帮助网页地址无效")
        return 地址
    if 字段名.endswith("_upload_dir") and 文本 and not 文本.startswith("/"):
        raise ValueError("上传目录必须以 / 开头")
    return 文本


async def _处理数据库连接测试(request: web.Request) -> JSON结果:
    """测试当前表单，不保存配置，也不创建数据库或表。"""
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return 核心._控制台错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
    字段 = (数据 or {}).get("fields")
    if (
        not isinstance(字段, dict)
        or not 字段
        or any(名 not in 插件配置字段定义 or 插件配置字段定义[名]["category"] != "database_settings" for 名 in 字段)
    ):
        return 核心._控制台错误(400, "数据库测试参数无效")
    快照 = 核心.获取控制台会话配置快照()
    try:
        for 名, 值 in 字段.items():
            if 名 == "database_password" and (值 is None or 值 == ""):
                continue
            快照["database_settings"][名] = _校验插件配置字段(名, 值)
    except (ValueError, TypeError):
        return 核心._控制台错误(400, "数据库测试参数无效")
    认证 = 核心.控制台会话认证指纹
    try:
        from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
            测试运行状态数据库连接,
        )

        结果 = await 任务调度._控制台线程执行(测试运行状态数据库连接, 快照)
        if not 核心._请求已授权(request) or 认证 != 核心.控制台会话认证指纹:
            return 核心._控制台错误(401, "登录状态已更新，请重新登录")
        return JSON结果(
            {
                "ok": True,
                "connected": bool(结果["ok"]),
                **{名: 结果[名] for 名 in ("status", "reason", "message", "mysql_code", "version", "tls")},
            },
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        核心.logger.warning("帮助控制台数据库测试失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(502, "数据库测试暂时未完成，请稍后重试")


async def _处理小说开关(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    数据 = await 核心._读取请求JSON(request)
    if 数据 is None or not isinstance(数据.get("enabled"), bool):
        return 核心._控制台错误(400, "请求参数无效")
    功能名 = str(数据.get("key") or "").strip()
    enabled = bool(数据["enabled"])

    def _写入() -> None:
        from 功能文件.管理功能.小说功能.功能 import 小说功能开关

        公共开关 = {
            "__global__": 小说功能开关.小说总开关状态键,
            "__test__": 小说功能开关.管理员测试模式状态键,
        }
        if 功能名 not in 公共开关 and 功能名 not in 小说功能开关.默认状态:
            raise ValueError("unknown feature")
        小说功能开关.写入小说功能状态(核心._当前作用域配置(), 公共开关.get(功能名, 功能名), enabled)

    try:
        await 任务调度._控制台线程执行(_写入)
        return JSON结果({"ok": True})
    except Exception as exc:
        核心.logger.warning("帮助控制台小说开关写入失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(409, "小说开关保存失败，请检查数据库配置")


async def _处理小说排序(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    if not 核心._请求来自同源(request):
        return 核心._控制台错误(403, "请求来源无效")
    数据 = await 核心._读取请求JSON(request)
    if (not 数据 or set(数据) - {"appid", "order", "revision"}
            or not isinstance(数据.get("order"), list)
            or not isinstance(数据.get("revision"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", 数据["revision"])):
        return 核心._控制台错误(400, "平台排序参数无效")
    if not 核心._数据库会话可用():
        return 核心._控制台错误(409, "数据库未配置，暂时无法保存平台排序")
    上下文 = 核心._账号操作上下文(request)

    def _保存() -> str | None:
        from 功能文件.管理功能.小说功能.功能 import 小说功能开关

        if not 核心._账号操作仍有效(上下文):
            return None
        return 小说功能开关.保存小说平台顺序(上下文["config"], 数据["order"], 数据["revision"])

    try:
        版本 = await 任务调度._控制台线程执行(_保存)
    except ValueError:
        return 核心._控制台错误(400, "请在相同开关状态的平台之间排序")
    except Exception as exc:
        核心.logger.warning("小说平台排序保存失败：错误类型=%s", type(exc).__name__)
        return 核心._控制台错误(503, "未能确认平台排序，请刷新后检查")
    if not 版本:
        return 核心._控制台错误(409, "顺序或开关已变更，请按最新列表重试")
    return JSON结果({"ok": True, "order_revision": 版本}, headers={"Cache-Control": "no-store"})


async def _处理插件配置数据(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    return JSON结果(
        {"ok": True, **await 任务调度._控制台线程执行(_读取插件配置摘要)},
        headers={"Cache-Control": "no-store"},
    )


async def _串行写入插件配置(request: web.Request, 处理函数: Any) -> JSON结果:
    配置 = 核心._当前作用域配置()
    # 普通保存、手机号登录和 API Key 管理共同串行，切换机器人不改变写入目标。
    键 = _共用配置键(配置)
    项 = 核心._机器人配置请求锁.setdefault(键, {"lock": asyncio.Lock(), "users": 0})
    项["users"] += 1
    try:
        async with 项["lock"]:
            return await 处理函数(request)
    finally:
        项["users"] -= 1
        if 项["users"] == 0 and 核心._机器人配置请求锁.get(键) is 项:
            核心._机器人配置请求锁.pop(键, None)


async def _处理插件配置写入(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    return await _串行写入插件配置(request, _处理当前机器人配置写入)


def _共用配置键(配置: Any) -> tuple[int, str]:
    基础 = getattr(配置, "基础配置", None)
    return id(配置 if 基础 is None else 基础), "shared_config"


def _少年梦登录JSON(数据: dict[str, Any], 状态码: int = 200) -> JSON结果:
    return JSON结果(
        数据,
        status=状态码,
        headers={
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer",
        },
    )


async def _等待少年梦配置保存(任务: asyncio.Task[Any]) -> None:
    # 已开始的保存必须收尾；反复取消也不能让写入越过回滚和配置锁。
    while not 任务.done():
        try:
            await asyncio.shield(任务)
        except asyncio.CancelledError:
            continue
        except Exception:
            break
    任务.result()


async def _处理少年梦账号登录(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return _少年梦登录JSON({"ok": False, "error": "请先登录控制台"}, 401)
    if not 核心._请求来自同源(request):
        return _少年梦登录JSON({"ok": False, "error": "请求来源无效"}, 403)
    数据 = await 核心._读取请求JSON(request)
    手机号 = 数据.get("phone") if isinstance(数据, dict) else None
    密码 = 数据.get("password") if isinstance(数据, dict) else None
    if (
        not isinstance(手机号, str)
        or not re.fullmatch(r"[0-9]{11}", 手机号)
        or not isinstance(密码, str)
        or not 0 < len(密码) <= 1024
    ):
        return _少年梦登录JSON({"ok": False, "error": "请输入有效的手机号和密码"}, 400)
    配置 = 核心._当前作用域配置()
    appid = 获取当前机器人AppID(配置)
    if not appid or not isinstance(核心._读取插件配置字典(配置), dict):
        return _少年梦登录JSON({"ok": False, "error": "请先选择机器人"}, 400)
    if not 核心._请求已授权(request):
        return _少年梦登录JSON({"ok": False, "error": "登录状态已更新，请重新登录控制台"}, 401)
    会话值, 认证 = 核心._取得请求会话(request), 核心.控制台会话认证指纹
    键, 代次 = _共用配置键(配置), object()
    核心._少年梦登录请求代次[键] = 代次
    原会话 = 核心._读取插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", "")

    def 仍有效() -> bool:
        return (
            核心._少年梦登录请求代次.get(键) is 代次
            and 核心._当前作用域配置() is 配置
            and 获取当前机器人AppID(配置) == appid
            and 核心._取得请求会话(request) == 会话值
            and 核心.控制台会话.get(会话值, 0) > time.time()
            and hmac.compare_digest(认证, 核心.控制台会话认证指纹)
            and hmac.compare_digest(认证, 核心.获取控制台认证指纹(配置))
        )

    async def 保存登录结果(_: web.Request) -> JSON结果:
        if (
            not 仍有效()
            or 核心._读取插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", "") != 原会话
        ):
            return _少年梦登录JSON({"ok": False, "error": "账号设置已更新，请重新登录"}, 409)
        字典 = 核心._读取插件配置字典(配置)
        旧分类 = 核心._复制插件配置值(字典.get("shaoniandream_settings"))
        保存任务 = None
        try:
            核心._设置插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", 新会话)
            if 核心._插件配置可持久化(配置):
                保存任务 = asyncio.create_task(核心._持久化插件配置(配置))
                await asyncio.shield(保存任务)
            elif not isinstance(配置, dict):
                raise RuntimeError("config_unavailable")
            if not 仍有效():
                raise PermissionError("session_changed")
        except BaseException as exc:
            if 保存任务 is not None:
                try:
                    await _等待少年梦配置保存(保存任务)
                except BaseException:
                    pass
            if 旧分类 is None:
                字典.pop("shaoniandream_settings", None)
            else:
                字典["shaoniandream_settings"] = 旧分类
            清除 = getattr(配置, "清除待保存字段", None)
            if callable(清除):
                清除()
            if 核心._插件配置可持久化(配置):
                # 已经保存、但授权失效或调用方取消时，也要把共用字段写回原值。
                核心._设置插件配置值(配置, "shaoniandream_settings", "shaoniandream_session", 原会话)
                回滚任务 = asyncio.create_task(核心._持久化插件配置(配置))
                try:
                    await _等待少年梦配置保存(回滚任务)
                except BaseException as 回滚异常:
                    核心.logger.warning(
                        "少年梦登录状态保存失败：stage=rollback, error_type=%s", type(回滚异常).__name__
                    )
            if not isinstance(exc, Exception):
                raise
            核心.logger.warning("少年梦登录状态保存失败：stage=save, error_type=%s", type(exc).__name__)
            return _少年梦登录JSON({"ok": False, "error": "少年梦登录状态保存失败，请稍后重试"}, 409)
        return _少年梦登录JSON({"ok": True, "configured": True, "message": "少年梦账号已登录"})

    try:
        from 功能文件.管理功能.小说功能.小说 import 少年梦小说

        if not 仍有效():
            return _少年梦登录JSON({"ok": False, "error": "登录状态已更新，请重新登录控制台"}, 401)
        新会话 = _校验插件配置字段("shaoniandream_session", await 少年梦小说.登录少年梦账号(手机号, 密码))
        return await _串行写入插件配置(request, 保存登录结果)
    except Exception as exc:
        核心.logger.warning("少年梦账号登录失败：stage=login, error_type=%s", type(exc).__name__)
        return _少年梦登录JSON({"ok": False, "error": "少年梦登录失败，请检查账号后重试"}, 502)
    finally:
        if 核心._少年梦登录请求代次.get(键) is 代次:
            核心._少年梦登录请求代次.pop(键, None)


async def _处理QQ阅读API密钥(request: web.Request) -> JSON结果:
    if not 核心._请求已授权(request):
        return 核心._控制台错误(401, "请先登录控制台")
    return await _串行写入插件配置(request, _修改QQ阅读API密钥)


async def _修改QQ阅读API密钥(request: web.Request) -> JSON结果:
    from 功能文件.页面功能 import QQ阅读开放接口

    数据 = await 核心._读取请求JSON(request)
    if not isinstance(数据, dict) or 数据.get("action") not in ("generate", "delete"):
        return 核心._控制台错误(400, "密钥操作无效")
    配置 = 核心._当前作用域配置()
    if 配置 is None:
        return 核心._控制台错误(503, "插件配置不可用")
    分类名 = "qq_reader_api_settings"
    字典 = 核心._读取插件配置字典(配置)
    if not isinstance(字典, dict):
        return 核心._控制台错误(503, "插件配置不可用")
    旧分类 = copy.deepcopy(字典.get(分类名))
    keys = QQ阅读开放接口.读取接口密钥(配置)
    新密钥 = ""
    if 数据["action"] == "generate":
        新密钥 = secrets.token_urlsafe(32)
        while 新密钥 in keys:
            新密钥 = secrets.token_urlsafe(32)
        keys.append(新密钥)
    else:
        标识 = 数据.get("id")
        if not isinstance(标识, str) or not re.fullmatch(r"[a-f0-9]{16}", 标识):
            return 核心._控制台错误(400, "密钥标识无效")
        摘要 = QQ阅读开放接口.读取接口密钥摘要(配置)
        匹配 = [key for key, 项 in zip(keys, 摘要) if hmac.compare_digest(项["id"], 标识)]
        if len(匹配) != 1:
            return 核心._控制台错误(404, "密钥不存在")
        keys.remove(匹配[0])
    try:
        核心._设置插件配置值(配置, 分类名, "qq_reader_api_keys", keys)
        核心._设置插件配置值(配置, 分类名, "qq_reader_api_key", "")
        if 核心._插件配置可持久化(配置):
            await 核心._持久化插件配置(配置)
        elif not isinstance(配置, dict):
            raise RuntimeError("插件配置不可保存")
    except BaseException as exc:
        if 旧分类 is None:
            字典.pop(分类名, None)
        else:
            字典[分类名] = 旧分类
        清除 = getattr(配置, "清除待保存字段", None)
        if callable(清除):
            清除()
        if isinstance(exc, asyncio.CancelledError):
            raise
        if not isinstance(exc, Exception):
            raise
        核心.logger.warning("QQ阅读API密钥保存失败：error_type=%s", type(exc).__name__)
        return 核心._控制台错误(409, "密钥保存失败，请稍后重试")
    响应 = {
        "ok": True,
        "keys": QQ阅读开放接口.读取接口密钥摘要(配置),
        "message": "新 Key 已添加，请立即复制保存，仅显示本次" if 新密钥 else "Key 已撤销",
    }
    if 新密钥:
        响应["key"] = 新密钥
    return JSON结果(响应, headers={"Cache-Control": "no-store"})


async def _处理当前机器人配置写入(request: web.Request) -> JSON结果:
    数据 = await 核心._读取请求JSON(request)
    字段数据 = (数据 or {}).get("fields")
    if not isinstance(字段数据, dict) or not 字段数据:
        return 核心._控制台错误(400, "配置参数无效")
    配置 = 核心._当前作用域配置()
    if 配置 is None:
        return 核心._控制台错误(503, "插件配置不可用")
    配置字典: dict[str, Any] | None = None
    原配置快照: dict[str, Any] | None = None
    阶段 = "读取配置"
    try:
        配置字典 = 核心._读取插件配置字典(配置)
        原认证指纹 = 核心.获取控制台认证指纹(配置)
        阶段 = "创建配置快照"
        原配置快照 = 核心._复制插件配置值(配置字典) if isinstance(配置字典, dict) else None
        待更新: list[tuple[str, dict[str, Any], Any]] = []
        阶段 = "校验配置"
        for 字段名, 原值 in 字段数据.items():
            字段名 = str(字段名 or "").strip()
            定义 = 插件配置字段定义.get(字段名)
            if not 定义:
                raise ValueError("配置字段不支持")
            if 字段名 == "shaoniandream_session" and not 获取当前机器人AppID(配置):
                raise ValueError("请先选择机器人")
            if 定义.get("secret") and (
                原值 is None
                or isinstance(原值, str)
                and (原值 == "" if 字段名 == "image_host_token" else not 原值.strip())
            ):
                continue
            值 = _校验插件配置字段(字段名, 原值)
            待更新.append((字段名, 定义, 值))
        已更新 = []
        阶段 = "写入配置"
        # 先完整校验，再一次性写入，避免同一请求中后续字段失败时留下半套配置。
        for 字段名, 定义, 值 in 待更新:
            if 字段名 == "shaoniandream_session":
                核心._少年梦登录请求代次.pop(_共用配置键(配置), None)
            核心._设置插件配置值(
                配置,
                str(定义["category"]),
                字段名,
                值,
            )
            if 字段名 == "qq_reader_api_keys":
                核心._设置插件配置值(配置, "qq_reader_api_settings", "qq_reader_api_key", "")
            已更新.append(字段名)
        阶段 = "持久化配置"
        if 已更新 and 核心._插件配置可持久化(配置):
            await 核心._持久化插件配置(配置)
        elif 已更新 and not isinstance(配置, dict):
            raise RuntimeError("插件配置没有持久化接口")
        if "image_host_token" in 已更新:
            try:
                from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档

                图床媒体归档.通知图床令牌已保存(配置)
            except Exception as exc:
                核心.logger.warning("共用图床配置已保存，待保存附件唤醒失败：错误类型=%s", type(exc).__name__)
        if "group_file_cleanup_admin_qq" in 已更新:
            阶段 = "同步管理员白名单"
            from 功能文件.管理功能.基础功能.插件运行 import 权限工具

            await 任务调度._控制台线程执行(权限工具.同步管理员白名单, 配置, 强制=True, 配置优先=True)
        需要重载 = any(
            键.startswith("database_")
            or 键 in {"help_web_host", "help_web_port", "help_web_admin_username", "help_web_admin_password"}
            for 键 in 已更新
        )
        return JSON结果(
            {
                "ok": True,
                "updated": 已更新,
                "restart_required": 需要重载,
                "auth_changed": not hmac.compare_digest(
                    原认证指纹,
                    核心.获取控制台认证指纹(配置),
                ),
                "message": "共用配置已保存，重载插件后生效" if 需要重载 else "配置已保存，所有机器人共用",
            }
        )
    except ValueError:
        return 核心._控制台错误(400, "配置参数无效")
    except asyncio.CancelledError:
        if isinstance(配置字典, dict) and isinstance(原配置快照, dict):
            配置字典.clear()
            配置字典.update(原配置快照)
        清除 = getattr(配置字典, "清除待保存字段", None)
        if callable(清除):
            清除()
        raise
    except Exception as exc:
        if isinstance(配置字典, dict) and isinstance(原配置快照, dict):
            配置字典.clear()
            配置字典.update(原配置快照)
        清除 = getattr(配置字典, "清除待保存字段", None)
        if callable(清除):
            清除()
        核心.logger.warning(
            "帮助控制台插件配置保存失败：阶段=%s，错误类型=%s",
            阶段,
            type(exc).__name__,
        )
        return 核心._控制台错误(409, "配置保存失败，请稍后重试")
