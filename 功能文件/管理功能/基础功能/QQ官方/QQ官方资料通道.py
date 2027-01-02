"""QQ 群资料只读通道。沿用插件的有界响应读取、双错误码和认证冷却。"""
from __future__ import annotations

import re
from typing import Any

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取QQ客户端认证AppID


_正式地址 = "https://api.bot.qq.com"
_沙盒地址 = "https://sandbox.api.sgroup.qq.com"


class 群资料路由:
    method = "GET"
    is_sandbox = False

    def __init__(self, 群标识: str, 端点: str):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", 群标识) or 端点 not in {
            "info", "bot_state", "announces", "restrict_chat_setting",
        }:
            raise ValueError("群资料目标无效")
        self.path = "/v2/groups/{group_openid}/" + 端点
        self.parameters = {"group_openid": 群标识}

    @property
    def url(self) -> str:
        return (_沙盒地址 if self.is_sandbox else _正式地址) + self.path.format(**self.parameters)


class _资料认证:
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


class _新版资料通道:
    def __init__(self, 客户端: Any, appid: str):
        self.api = 客户端.api
        self._token = _资料认证(客户端, appid)
        self.凭据 = 客户端._http.credentials
        self.timeout = 客户端._http.timeout.total
        self.is_sandbox = 客户端._http.base == _沙盒地址

    def 匹配(self, 客户端: Any) -> bool:
        http = self._token.http
        return (
            客户端 is self._token.客户端 and 客户端.api is self.api
            and 客户端._http is http and http.credentials is self.凭据
            and 获取QQ客户端认证AppID(客户端) == self._token.app_id
            and http.base == (_沙盒地址 if self.is_sandbox else _正式地址)
            and http.token_url == _正式地址 + "/app/getAppAccessToken"
            and not 客户端.closed
        )

    async def check_session(self) -> None:
        客户端 = self._token.客户端
        if not self.匹配(客户端):
            raise ValueError("QQ 资料通道已变更")
        值 = await self._token.http.token()
        if not self.匹配(客户端):
            raise ValueError("QQ 资料通道已变更")
        self._token.access_token = 值
        self._session = self._token.http.session

    @property
    def _headers(self) -> dict[str, str]:
        return {"X-Union-Appid": self._token.app_id, "Authorization": "QQBot " + self._token.access_token}


def 获取新版资料通道(客户端: Any) -> _新版资料通道 | None:
    appid = 获取QQ客户端认证AppID(客户端)
    http = getattr(客户端, "_http", None)
    if (not appid or getattr(getattr(客户端, "api", None), "_client", None) is not 客户端
            or getattr(getattr(http, "credentials", None), "app_id", None) != appid
            or getattr(http, "base", None) not in {_正式地址, _沙盒地址}
            or getattr(http, "token_url", None) != _正式地址 + "/app/getAppAccessToken"
            or getattr(getattr(http, "timeout", None), "total", None) is None
            or getattr(客户端, "closed", True)):
        return None
    # 在原客户端上复用，保证查询合并、身份比较和热重载期间的冷却使用同一通道。
    通道 = getattr(客户端, "_mantou_profile_http", None)
    if 通道 is None or not 通道.匹配(客户端):
        通道 = _新版资料通道(客户端, appid)
        客户端._mantou_profile_http = 通道
    return 通道
