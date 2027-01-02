"""复用 AstrBot 新旧 QQ 客户端的认证会话，保留插件对请求和回执的控制。"""
from __future__ import annotations

import re
from typing import Any

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取QQ客户端认证AppID
from 功能文件.管理功能.基础功能.插件运行.权限工具 import 读取字段


_正式地址 = "https://api.bot.qq.com"
_沙盒地址 = "https://sandbox.api.sgroup.qq.com"


class Route:
    """仅生成插件使用的固定官方端点，参数不能引入路径或查询串。"""

    def __init__(self, method: str, path: str, **parameters: str):
        if method not in {"GET", "POST"} or not path.startswith("/v2/"):
            raise ValueError("QQ 请求路由无效")
        if any(not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", v)
               for v in parameters.values()):
            raise ValueError("QQ 请求目标无效")
        self.method = method
        self.path = path
        self.parameters = parameters
        self.is_sandbox = False

    @property
    def url(self) -> str:
        return (_沙盒地址 if self.is_sandbox else _正式地址) + self.path.format(**self.parameters)


def 群资料路由(群标识: str, 端点: str) -> Route:
    if 端点 not in {"info", "bot_state", "announces", "restrict_chat_setting"}:
        raise ValueError("群资料目标无效")
    return Route("GET", "/v2/groups/{group_openid}/" + 端点, group_openid=群标识)


def 事件客户端匹配(event: Any, bot: Any) -> bool:
    """核对原消息的接收客户端，兼容旧 SDK 的 _api 和新版 SDK 的 _client。"""
    if bot is None or 读取字段(event, "bot") is not bot:
        return False
    消息对象 = 读取字段(event, "message_obj")
    原始 = 读取字段(消息对象, "raw_message")
    原群 = 读取字段(原始, "group_openid") or 读取字段(读取字段(原始, "raw_data"), "group_openid")
    if 原群 and 读取字段(消息对象, "group_id") not in (None, "", 原群):
        return False
    客户端 = 读取字段(原始, "_client")
    接口 = 读取字段(原始, "_api")
    return ((客户端 is None or 客户端 is bot)
            and (接口 is None or 接口 is 读取字段(bot, "api")))


def _平台仍绑定(客户端: Any, appid: str) -> bool:
    平台 = getattr(客户端, "platform", None)
    if 平台 is None:
        return True
    if getattr(平台, "client", 客户端) is not 客户端:
        return False
    配置 = getattr(平台, "config", None)
    if isinstance(配置, dict):
        配置号 = str(配置.get("appid") or 配置.get("app_id") or "").strip()
        if 配置.get("enable") is False or (配置号 and 配置号 != appid):
            return False
    状态 = getattr(平台, "status", None)
    return getattr(状态, "value", 状态) not in ("disabled", "stopped")


class _客户端认证:
    """同一 SDK 身份保持稳定，访问令牌轮换时仍共用原续期锁。"""

    def __init__(self, 客户端: Any, appid: str):
        self.客户端 = 客户端
        self.http = 客户端._http
        self.app_id = appid
        self.access_token = ""

    async def update_access_token(self) -> None:
        # 只使本次被拒的值失效，其他请求已刷新的令牌由 SDK 直接复用。
        self.http.invalidate(self.access_token)
        self.access_token = await self.http.token()


class _新版认证通道:
    def __init__(self, 客户端: Any, appid: str):
        self.api = 客户端.api
        self._token = _客户端认证(客户端, appid)
        self.凭据 = 客户端._http.credentials
        self.timeout = 客户端._http.timeout.total
        self.is_sandbox = 客户端._http.base == _沙盒地址
        self._session = None

    def 匹配(self, 客户端: Any) -> bool:
        http = self._token.http
        return (
            客户端 is self._token.客户端 and 客户端.api is self.api
            and 客户端._http is http and http.credentials is self.凭据
            and 获取QQ客户端认证AppID(客户端) == self._token.app_id
            and http.base == (_沙盒地址 if self.is_sandbox else _正式地址)
            and http.token_url == _正式地址 + "/app/getAppAccessToken"
            and not 客户端.closed
            and _平台仍绑定(客户端, self._token.app_id)
        )

    async def check_session(self) -> None:
        客户端 = self._token.客户端
        if not self.匹配(客户端):
            raise ValueError("QQ 认证通道已变更")
        值 = await self._token.http.token()
        if not self.匹配(客户端):
            raise ValueError("QQ 认证通道已变更")
        self._token.access_token = 值
        self._session = self._token.http.session

    @property
    def _headers(self) -> dict[str, str]:
        return {"X-Union-Appid": self._token.app_id, "Authorization": "QQBot " + self._token.access_token}


def 获取QQ认证通道(客户端: Any) -> Any:
    """旧版使用 BotHttp，新版绑定原 SDK 客户端、凭据对象和连接池。"""
    appid = 获取QQ客户端认证AppID(客户端)
    if not appid or not _平台仍绑定(客户端, appid):
        return None
    api = 读取字段(客户端, "api")
    旧通道 = 读取字段(api, "_http")
    if 旧通道 is not None:
        return 旧通道
    http = getattr(客户端, "_http", None)
    if (getattr(api, "_client", None) is not 客户端
            or getattr(getattr(http, "credentials", None), "app_id", None) != appid
            or getattr(http, "base", None) not in {_正式地址, _沙盒地址}
            or getattr(http, "token_url", None) != _正式地址 + "/app/getAppAccessToken"
            or getattr(getattr(http, "timeout", None), "total", None) is None
            or getattr(客户端, "closed", True)):
        return None
    # 在原客户端上复用，保证查询合并、身份比较和热重载期间的冷却使用同一通道。
    通道 = getattr(客户端, "_mantou_profile_http", None)
    if 通道 is None or not 通道.匹配(客户端):
        通道 = _新版认证通道(客户端, appid)
        客户端._mantou_profile_http = 通道
    elif type(通道) is not _新版认证通道:
        # 仅升级本插件创建的包装，保留原对象身份、在途 GET、令牌和冷却锁。
        通道.__class__ = _新版认证通道
        通道._token.__class__ = _客户端认证
    return 通道
