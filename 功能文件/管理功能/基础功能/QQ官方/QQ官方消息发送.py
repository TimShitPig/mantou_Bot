"""保留 QQ 发送响应的受控数字错误，不重放提交结果未知的消息。"""
from __future__ import annotations

import asyncio
import copy
import json
import math
import random
import re
import time
from typing import Any, Callable
from urllib.parse import urlsplit

import aiohttp

from 功能文件.管理功能.基础功能.QQ官方 import QQ官方频率限制
from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import (
    QQ官方重试策略, 获取QQ官方错误码, 获取QQ官方异常说明, 提取QQ官方错误字段,
)


_响应字节上限 = 16 * 1024
_响应读取秒数 = 10.0


def _数字(值: Any) -> int | None:
    结果 = 获取QQ官方错误码(值)
    return int(结果) if 结果 is not None else None


class QQ消息发送错误(RuntimeError):
    def __init__(self, status: Any = None, code: Any = None, err_code: Any = None, *, reason: str = "http_error"):
        self.status = _数字(status)
        if self.status is not None and not 100 <= self.status <= 599:
            self.status = None
        self.code, self.err_code = _数字(code), _数字(err_code)
        self.reason = reason if reason in {
            "http_error", "business_error", "invalid_json", "invalid_response",
            "response_too_large", "auth_mismatch", "invalid_route", "invalid_reply",
            "timeout", "network",
        } else "http_error"
        self.description = 获取QQ官方异常说明(self, "message")
        super().__init__("QQ消息发送失败（" + self.reason + "）")


def 提取QQ消息错误字段(异常: Any) -> dict[str, int | None]:
    """兼容原整数字段合同，共用官方错误的有界完整响应解析。"""
    return {键: int(值) if 值 is not None else None
            for 键, 值 in 提取QQ官方错误字段(异常).items()}


def 主动消息权限被拒绝(异常: Any) -> bool:
    字段 = 提取QQ消息错误字段(异常)
    return 40034105 in (字段["code"], 字段["err_code"])


def 被动回复已过期(异常: Any) -> bool:
    字段 = 提取QQ消息错误字段(异常)
    return 40034005 in (字段["code"], 字段["err_code"])


def 被动回复ID无效(异常: Any) -> bool:
    """仅识别 QQ 明确拒绝的无效被动 msg_id，不把未知发送结果当拒绝。"""
    字段 = 提取QQ消息错误字段(异常)
    return 40034024 in (字段["code"], 字段["err_code"])


def QQ消息错误分类(异常: Any) -> str:
    字段 = 提取QQ消息错误字段(异常)
    状态 = 字段["http_status"]
    业务码 = {字段["code"], 字段["err_code"]}
    if 状态 == 429 or 40034100 in 业务码:
        return "rate_limit"
    if (状态 == 400 and 业务码 - {None, 0} == {40054007}
            and isinstance(异常, QQ消息发送错误) and 异常.reason == "http_error"):
        return "message_too_long"
    for 码, 分类 in (
        (40034105, "permissions_denied"), (40034127, "markdown_permission_denied"),
        (40034005, "reply_expired"), (40034006, "content_violation"),
        (40034024, "invalid_msg_id"), (40034025, "invalid_event_id"),
        (40034026, "event_expired"), (40034027, "unsupported_event"),
        (40034128, "reply_limit"), (40034145, "daily_limit"), (40034146, "daily_limit"),
        (40054013, "user_rejected"), (40054004, "not_friend"), (40034101, "bot_not_member"),
        (40011027, "credential_invalid"), (40011028, "resource_unavailable"), (40011036, "invalid_user"),
    ):
        if 码 in 业务码:
            return 分类
    if 状态 == 401 or 100016 in 业务码 or 11243 in 业务码:
        return "credential_invalid"
    if 状态 == 403:
        return "access_denied"
    if 状态 is not None and 状态 >= 500:
        return "server_error"
    if isinstance(异常, (asyncio.TimeoutError, TimeoutError)):
        return "timeout"
    if isinstance(异常, (aiohttp.ClientError, OSError)):
        return "network"
    if isinstance(异常, QQ消息发送错误) and 异常.reason not in {"http_error", "business_error"}:
        return 异常.reason
    return "request_failed"


def QQ发送结果未知(异常: Any) -> bool:
    """保守判断 POST 结果是否可能已提交，避免让网页重试造成重复消息。"""
    if isinstance(异常, QQ消息发送错误):
        if 异常.reason in {"network", "timeout", "invalid_json", "invalid_response", "response_too_large"}:
            return True
        if 异常.status is not None:
            return 异常.status >= 500
        if 异常.reason in {"business_error", "invalid_route", "invalid_reply", "auth_mismatch"}:
            return False
    字段 = 提取QQ消息错误字段(异常)
    状态 = 字段["http_status"]
    if 状态 is not None:
        return 状态 >= 500 or 200 <= 状态 < 300
    return True


def QQ调用时限(http: Any) -> float:
    超时 = float(getattr(http, "timeout", 30))
    return 超时 if math.isfinite(超时) and 超时 > 0 else 30.0


def 获取QQ认证状态(http: Any) -> dict[str, Any]:
    """同一 SDK 通道的读取和被动回复共用续期锁及代次。"""
    状态 = getattr(http, "_mantou_group_auth_state", None)
    if not isinstance(状态, dict) or 状态.get("token") is not http._token:
        状态 = {"lock": asyncio.Lock(), "generation": 0, "failed_until": 0, "last_error": None, "token": http._token}
        http._mantou_group_auth_state = 状态
    return 状态


async def QQ退避等待(次数: int) -> None:
    await asyncio.sleep(2 ** 次数 + random.uniform(0, 0.4))


async def 提交QQ消息(
    http: Any, route: Any, payload: dict[str, Any], appid: str, *, 校验身份: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """只对有去重键且收到官方明确错误的被动回复做有限恢复。"""
    if (not isinstance(payload.get("msg_id"), str) or not payload["msg_id"].strip()
            or payload.get("event_id") or type(payload.get("msg_seq")) is not int or payload["msg_seq"] <= 0):
        return await 单次提交QQ消息(http, route, payload, appid, 校验身份=校验身份)
    async with asyncio.timeout(QQ调用时限(http)):
        return await _提交被动回复(http, route, copy.deepcopy(payload), appid, 校验身份)


async def _提交被动回复(
    http: Any, route: Any, 消息: dict[str, Any], appid: str, 校验身份: Callable[[], bool] | None,
) -> dict[str, Any]:
    句柄 = QQ官方频率限制.当前限流句柄()
    令牌 = getattr(http, "_token", None)
    if (令牌 is None or str(getattr(令牌, "app_id", "")) != appid
            or (校验身份 is not None and not 校验身份())):
        raise QQ消息发送错误(reason="auth_mismatch")
    沙盒 = bool(getattr(http, "is_sandbox", False))
    route.is_sandbox = 沙盒
    目标 = getattr(route, "url", None)
    状态 = 获取QQ认证状态(http)
    # 新客户端可能尚未发起过任何请求，首次提交前先取得实际使用的认证代次。
    if not getattr(令牌, "access_token", None):
        await http.check_session()
    已续期 = False
    退避次数 = 0
    while True:
        if (令牌 is not getattr(http, "_token", None) or bool(getattr(http, "is_sandbox", False)) != 沙盒
                or getattr(route, "url", None) != 目标 or not QQ官方频率限制.限流句柄有效(句柄)):
            raise QQ消息发送错误(reason="auth_mismatch")
        旧值, 旧代次 = getattr(令牌, "access_token", None), 状态["generation"]
        try:
            return await 单次提交QQ消息(
                http, route, 消息, appid, 绑定=(令牌, 目标, 沙盒, 句柄), 校验身份=校验身份,
            )
        except QQ消息发送错误 as 异常:
            if 异常.reason not in {"http_error", "business_error"}:
                raise
            策略 = QQ官方重试策略(提取QQ消息错误字段(异常))
            if 策略 == "backoff" and 退避次数 < 2:
                await QQ退避等待(退避次数)
                退避次数 += 1
                continue
            if 策略 != "refresh" or 令牌 is not http._token:
                raise
            async with 状态["lock"]:
                if (令牌 is not http._token or str(令牌.app_id) != appid
                        or not QQ官方频率限制.限流句柄有效(句柄)
                        or (校验身份 is not None and not 校验身份())
                        or 状态["failed_until"] > time.monotonic()):
                    raise
                仍是原凭证 = 旧代次 == 状态["generation"] and 旧值 == 令牌.access_token
                if 已续期:
                    if 仍是原凭证:
                        状态["failed_until"] = time.monotonic() + 60
                    raise
                已续期 = True
                if 仍是原凭证:
                    try:
                        await 令牌.update_access_token()
                        if 令牌 is not http._token or not QQ官方频率限制.限流句柄有效(句柄):
                            raise QQ消息发送错误(reason="auth_mismatch")
                        await http.check_session()
                    except Exception:
                        状态["failed_until"] = time.monotonic() + 60
                        raise QQ消息发送错误(reason="auth_mismatch") from None
                    状态["generation"] += 1


async def 单次提交QQ消息(
    http: Any, route: Any, payload: dict[str, Any], appid: str, *,
    绑定: tuple | None = None, 校验身份: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    if (getattr(route, "method", "") != "POST" or getattr(route, "path", "") not in {
        "/v2/groups/{group_openid}/messages", "/v2/users/{openid}/messages"
    }):
        raise QQ消息发送错误(reason="invalid_route")
    if payload.get("msg_id") and payload.get("event_id"):
        raise QQ消息发送错误(reason="invalid_reply")
    结果, 状态 = await _认证提交(http, route, payload, appid, "messages", 绑定, 校验身份)
    消息ID = 结果.get("id")
    if not isinstance(消息ID, str) or not 消息ID.strip() or len(消息ID) > 512:
        raise QQ消息发送错误(状态, reason="invalid_response")
    return 结果


async def 单次上传QQ媒体(
    http: Any, route: Any, payload: dict[str, Any], *, 校验身份: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """上传、分片确认和合并只提交一次，兼容原生与 data 包装的回执。"""
    端点 = route.path.rsplit("/", 1)[-1]
    if (route.method != "POST" or 端点 not in {"files", "upload_prepare", "upload_part_finish"}
            or payload.get("srv_send_msg", False) is not False):
        raise QQ消息发送错误(reason="invalid_route")
    appid = str(getattr(getattr(http, "_token", None), "app_id", ""))
    结果, 状态 = await _认证提交(http, route, payload, appid, 端点, None, 校验身份)
    if 端点 != "upload_part_finish" and "data" in 结果:
        结果 = _校验业务响应(结果["data"], 状态)
    if 端点 == "files":
        文件信息 = 结果.get("file_info")
        if not isinstance(文件信息, str) or not 文件信息.strip():
            raise QQ消息发送错误(状态, reason="invalid_response")
    return 结果


async def _认证提交(
    http: Any, route: Any, payload: dict[str, Any], appid: str, 端点: str,
    绑定: tuple | None, 校验身份: Callable[[], bool] | None,
) -> tuple[dict[str, Any], int]:
    原令牌 = getattr(http, "_token", None)
    if (str(getattr(原令牌, "app_id", "")) != appid or not re.fullmatch(r"[0-9]{4,32}", appid)
            or (校验身份 is not None and not 校验身份())):
        raise QQ消息发送错误(reason="auth_mismatch")
    沙盒 = route.is_sandbox = bool(getattr(http, "is_sandbox", False))
    目标 = route.url
    地址 = urlsplit(目标)
    允许主机 = {"sandbox.api.sgroup.qq.com"} if 沙盒 else {"api.sgroup.qq.com", "api.bot.qq.com"}
    if (地址.scheme != "https" or 地址.netloc not in 允许主机
            or 地址.query or 地址.fragment or not re.fullmatch(
        r"/v2/(?:groups|users)/[A-Za-z0-9_-]{5,128}/" + 端点, 地址.path
    )):
        raise QQ消息发送错误(reason="invalid_route")
    句柄 = QQ官方频率限制.当前限流句柄()
    await http.check_session()
    令牌 = getattr(http, "_token", None)
    会话 = getattr(http, "_session", None)
    请求头 = dict(getattr(http, "_headers", None) or {})
    访问令牌 = getattr(令牌, "access_token", None)
    if (原令牌 is not 令牌 or route.url != 目标 or bool(getattr(http, "is_sandbox", False)) != 沙盒
        or not QQ官方频率限制.限流句柄有效(句柄) or (校验身份 is not None and not 校验身份())
        or str(getattr(令牌, "app_id", "")) != appid
        or str(请求头.get("X-Union-Appid", "")) != appid
        or not isinstance(访问令牌, str) or not 访问令牌
        or 请求头.get("Authorization") != "QQBot " + 访问令牌
        or 会话 is None or getattr(会话, "closed", True)):
        raise QQ消息发送错误(reason="auth_mismatch")
    if 绑定 is not None and (绑定[0] is not 令牌 or 绑定[1] != 目标 or 绑定[2] != 沙盒 or 绑定[3] is not 句柄):
        raise QQ消息发送错误(reason="auth_mismatch")
    async with 会话.request(
        method="POST", url=目标, json=payload, headers=请求头,
        timeout=aiohttp.ClientTimeout(total=QQ调用时限(http)), allow_redirects=False,
    ) as 响应:
        状态 = 响应.status
        上限 = _响应字节上限
        if 端点 == "upload_prepare" and 200 <= 状态 < 300:
            上限 = 2 * 1024 * 1024

        async def 读取() -> bytes:
            内容 = bytearray()
            async for 块 in 响应.content.iter_chunked(4096):
                内容.extend(块)
                if len(内容) > 上限:
                    raise QQ消息发送错误(状态, reason="response_too_large")
            return bytes(内容)

        try:
            内容 = await asyncio.wait_for(读取(), timeout=_响应读取秒数)
        except asyncio.TimeoutError:
            raise QQ消息发送错误(状态, reason="timeout") from None
        except (aiohttp.ClientError, OSError):
            raise QQ消息发送错误(状态, reason="network") from None
        try:
            结果 = json.loads(内容)
        except (ValueError, UnicodeError, RecursionError):
            raise QQ消息发送错误(状态, reason="invalid_json") from None
        return _校验业务响应(结果, 状态), 状态


def _校验业务响应(结果: Any, 状态: int) -> dict[str, Any]:
    if not isinstance(结果, dict):
        raise QQ消息发送错误(状态, reason="invalid_response")
    错误 = QQ消息发送错误(状态, 结果.get("code"), 结果.get("err_code"))
    if (结果.get("id") and (错误.code or 错误.err_code)) or any(
        原值 is not None and 原值 != "" and _数字(原值) is None
        for 原值 in (结果.get("code"), 结果.get("err_code"))
    ):
        raise QQ消息发送错误(状态, reason="invalid_response")
    # 冲突的业务码不能触发分段、主动改发或凭证刷新。
    if (错误.code and 错误.err_code and 错误.code != 错误.err_code
            and (错误.code >= 10000000 or 40054007 in (错误.code, 错误.err_code))):
        raise QQ消息发送错误(状态, reason="invalid_response")
    if not 200 <= 状态 < 300:
        raise 错误
    for 原值 in (结果.get("code"), 结果.get("err_code")):
        if (原值 is None or (type(原值) is int and 原值 == 0)
                or (type(原值) is str and 原值 in ("", "0"))):
            continue
        数字码 = 获取QQ官方错误码(原值)
        if 数字码 is None or 数字码 == "0":
            raise QQ消息发送错误(状态, reason="invalid_response")
        raise QQ消息发送错误(状态, 错误.code, 错误.err_code, reason="business_error")
    return 结果
