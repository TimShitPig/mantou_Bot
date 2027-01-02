"""从本地原图取得 QQ Markdown 素材引用；仅缓存素材元数据，不保存认证票据。"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import io
import json
import re
import time
from typing import Any
from urllib.parse import urlsplit

import aiohttp
from PIL import Image
from yarl import URL

from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方错误码, 获取QQ官方异常说明
from 功能文件.管理功能.基础功能.QQ官方.QQ官方频率限制 import QQ官方限流错误


图片大小上限 = 10 * 1024 * 1024
_响应上限 = 1024 * 1024
_图片类型 = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif", "WEBP": "image/webp"}
_素材缓存 = globals().get("_素材缓存") or {}
_素材上传任务 = globals().get("_素材上传任务") or {}
_结果未知素材 = globals().get("_结果未知素材") or {}
_素材缓存上限 = 512
_未知结果上限 = 512


def _清理素材缓存(当前时间: float | None = None) -> None:
    """移除过期/异常成功项，并把成功缓存限制在固定上限内。"""
    当前时间 = time.time() if 当前时间 is None else 当前时间
    for 键, 值 in tuple(_素材缓存.items()):
        try:
            截止 = float(值.get("cache_until") or 0) if isinstance(值, dict) else 0
        except (TypeError, ValueError, OverflowError):
            截止 = 0
        if 截止 <= 当前时间:
            _素材缓存.pop(键, None)
    while len(_素材缓存) > _素材缓存上限:
        最早键 = min(
            _素材缓存,
            key=lambda 项: float((_素材缓存.get(项) or {}).get("cache_until") or 0),
        )
        _素材缓存.pop(最早键, None)


def _限制成功素材缓存() -> None:
    while len(_素材缓存) >= _素材缓存上限:
        try:
            最早键 = min(
                _素材缓存,
                key=lambda 项: float((_素材缓存.get(项) or {}).get("cache_until") or 0),
            )
        except (TypeError, ValueError, OverflowError):
            最早键 = next(iter(_素材缓存), None)
        if 最早键 is None:
            break
        _素材缓存.pop(最早键, None)


class QQ素材错误(RuntimeError):
    def __init__(
        self, stage: str, status: int | None = None, code: int | None = None,
        *, err_code: int | str | None = None, unknown: bool = False,
    ):
        self.stage = stage
        状态, 业务码 = 获取QQ官方错误码(status), 获取QQ官方错误码(code)
        self.status = int(状态) if 状态 is not None and 100 <= int(状态) <= 599 else None
        self.code = int(业务码) if 业务码 is not None else None
        # code 沿用既有的首个非零码，另保留不同的 err_code 供说明查询。
        扩展码 = 获取QQ官方错误码(err_code)
        self.err_code = int(扩展码) if 扩展码 not in (None, "0", 业务码) else None
        self.unknown = unknown
        self.description = 获取QQ官方异常说明(self, "material_" + stage if stage in {"prepare", "complete"} else "")
        super().__init__(self.description)

def _校验认证(http: Any, appid: str, 原令牌: Any = None) -> Any:
    令牌 = getattr(http, "_token", None)
    当前 = str(getattr(令牌, "app_id", "") or "").strip()
    if (not re.fullmatch(r"[0-9]{4,32}", appid) or 当前 != appid
            or (原令牌 is not None and 令牌 is not 原令牌)):
        raise QQ素材错误("auth_mismatch")
    if getattr(http, "is_sandbox", False):
        raise QQ素材错误("sandbox")
    return 令牌


def 读取图片资料(数据: bytes) -> dict[str, Any]:
    """校验格式和可解码性，不转码或改动原字节。"""
    if not isinstance(数据, bytes) or not 数据 or len(数据) > 图片大小上限:
        raise QQ素材错误("image_size")
    try:
        with Image.open(io.BytesIO(数据)) as 图片:
            格式 = str(图片.format or "").upper()
            宽, 高 = 图片.size
            图片.verify()
        with Image.open(io.BytesIO(数据)) as 图片:
            图片.load()
    except Exception:
        raise QQ素材错误("image_format") from None
    if 格式 not in _图片类型 or 宽 <= 0 or 高 <= 0:
        raise QQ素材错误("image_format")
    后缀 = "jpg" if 格式 == "JPEG" else 格式.lower()
    return {"content_type": _图片类型[格式], "file_name": "image." + 后缀, "width": 宽, "height": 高}


async def _读取响应(响应: Any, 阶段: str) -> dict[str, Any]:
    数据 = bytearray()
    async for 块 in 响应.content.iter_chunked(65536):
        数据.extend(块)
        if len(数据) > _响应上限:
            raise QQ素材错误(阶段 + "_response_size", 响应.status, unknown=True)
    try:
        结果 = json.loads(数据)
    except (ValueError, UnicodeError):
        raise QQ素材错误(阶段 + "_response", 响应.status, unknown=True) from None
    if not isinstance(结果, dict):
        raise QQ素材错误(阶段 + "_response", 响应.status, unknown=True)
    业务码 = None
    for 键 in ("code", "err_code"):
        值 = 结果.get(键)
        if (值 is None or (type(值) is int and 值 == 0)
                or (type(值) is str and 值 in ("", "0"))):
            continue
        数字码 = 获取QQ官方错误码(值)
        if 数字码 is None or 数字码 == "0":
            raise QQ素材错误(阶段 + "_response", 响应.status, unknown=True)
        业务码 = int(数字码)
        break
    if not 200 <= 响应.status < 300 or 业务码 is not None:
        raise QQ素材错误(
            阶段, 响应.status, 业务码, err_code=结果.get("err_code"), unknown=响应.status >= 500,
        )
    return 结果


async def _请求素材(
    http: Any, appid: str, 阶段: str, 请求体: dict[str, Any], *, 原令牌: Any,
) -> dict[str, Any]:
    if 阶段 not in {"prepare", "complete"}:
        raise QQ素材错误("invalid_operation")
    _校验认证(http, appid, 原令牌)
    await http.check_session()
    _校验认证(http, appid, 原令牌)
    请求头 = dict(getattr(http, "_headers", {}) or {})
    访问令牌 = getattr(原令牌, "access_token", None)
    会话 = getattr(http, "_session", None)
    if (not isinstance(访问令牌, str) or not 访问令牌
            or 会话 is None or getattr(会话, "closed", True)
            or 请求头.get("Authorization") != "QQBot " + 访问令牌
            or str(请求头.get("X-Union-Appid", "")) != appid):
        raise QQ素材错误("auth_mismatch")
    # SDK request() 可能包含连接重试；素材 POST 只提交一次。
    try:
        async with 会话.request(
            "POST", "https://api.bot.qq.com/v2/media-images/" + 阶段,
            json=请求体, headers=请求头, allow_redirects=False, timeout=aiohttp.ClientTimeout(total=30),
        ) as 响应:
            return await _读取响应(响应, 阶段)
    except asyncio.CancelledError:
        raise
    except QQ素材错误:
        raise
    except QQ官方限流错误:
        raise QQ素材错误(阶段, 429, unknown=False) from None
    except Exception:
        raise QQ素材错误(阶段 + "_unknown", unknown=True) from None


async def 上传Markdown图片(http: Any, appid: str, 数据: bytes) -> dict[str, Any]:
    """申请、原字节 PUT、确认各提交一次；预签名地址只进入无认证的独立会话。"""
    原令牌 = _校验认证(http, appid)
    资料 = await asyncio.to_thread(读取图片资料, 数据)
    MD5 = hashlib.md5(数据).hexdigest()
    准备 = await _请求素材(http, appid, "prepare", {
        "file_name": 资料["file_name"], "file_size": len(数据), "content_type": 资料["content_type"],
        "md5": MD5, "sha1": hashlib.sha1(数据).hexdigest(),
    }, 原令牌=原令牌)
    _校验认证(http, appid, 原令牌)
    上传ID = 准备.get("upload_id")
    地址 = 准备.get("presigned_url")
    if not isinstance(上传ID, str) or not 上传ID.strip() or not isinstance(地址, str):
        raise QQ素材错误("prepare_fields", unknown=True)
    try:
        解析 = urlsplit(地址)
        有效 = (解析.scheme == "https" and bool(re.fullmatch(
            r"[a-z0-9][a-z0-9-]*-[0-9]+\.cos\.[a-z0-9-]+\.myqcloud\.com", 解析.hostname or ""))
            and 解析.username is None and 解析.password is None and 解析.port in (None, 443) and not 解析.fragment)
    except ValueError:
        有效 = False
    if not 有效:
        raise QQ素材错误("prepare_fields", unknown=True)
    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=90, connect=15), trust_env=False,
            cookie_jar=aiohttp.DummyCookieJar(),
        ) as 客户端:
            if hasattr(客户端, "_retry_connection"):
                客户端._retry_connection = False
            # SDK 的预签名查询串要求保持原始转义，避免 aiohttp 二次编码。
            async with 客户端.put(URL(地址, encoded=True), data=数据, headers={"Content-Type": 资料["content_type"]}, allow_redirects=False) as 响应:
                if not 200 <= 响应.status < 300:
                    # 5xx 可能发生在对象已收下数据之后；不得把它当成明确拒绝再发起另一条上传。
                    raise QQ素材错误("upload", 响应.status, unknown=响应.status >= 500)
                ETag = str(响应.headers.get("ETag") or "").strip('"').lower()
                if ETag != MD5:
                    raise QQ素材错误("upload_etag", 响应.status, unknown=True)
    except asyncio.CancelledError:
        raise
    except QQ素材错误:
        raise
    except Exception:
        raise QQ素材错误("upload_unknown", unknown=True) from None
    完成 = await _请求素材(http, appid, "complete", {"upload_id": 上传ID, "md5": MD5}, 原令牌=原令牌)
    _校验认证(http, appid, 原令牌)
    引用, 图片ID, 有效期 = 完成.get("url"), 完成.get("image_id"), 完成.get("ttl")
    if (not isinstance(引用, str) or not re.fullmatch(r"qqbot-media://image/v1/[A-Za-z0-9._~%+=/-]+", 引用)
            or not isinstance(图片ID, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", 图片ID)
            or type(有效期) is not int or not 0 < 有效期 <= 7776000):
        raise QQ素材错误("complete_fields", unknown=True)
    return {"url": 引用, "image_id": 图片ID, "width": 资料["width"], "height": 资料["height"], "ttl": 有效期}


async def 获取Markdown图片(http: Any, appid: str, 数据: bytes) -> dict[str, Any]:
    """按认证 AppID 和原图摘要单飞；取消等待者也等待本次上传收尾，不重传未知结果。"""
    _校验认证(http, appid)
    键 = appid, hashlib.sha256(数据).hexdigest()
    _清理素材缓存()
    已存 = _素材缓存.get(键)
    if isinstance(已存, dict):
        return copy.deepcopy(已存)
    未知 = _结果未知素材.get(键)
    if isinstance(未知, dict):
        raise QQ素材错误(
            未知.get("stage", "unknown_result"), 未知.get("status"), 未知.get("code"),
            err_code=未知.get("err_code"), unknown=True,
        )
    任务 = _素材上传任务.get(键)
    if 任务 is None:
        # 每个新上传都先占用一个未知结果预算；这样同时在途任务即使全部
        # 得到未知结果，也不会突破有界防重状态容量。
        if len(_结果未知素材) + len(_素材上传任务) >= _未知结果上限:
            raise QQ素材错误("unknown_cache_full")
        async def 单次上传() -> dict[str, Any]:
            try:
                结果 = await 上传Markdown图片(http, appid, 数据)
                # complete.ttl 是官方滑动窗口；本地只保守使用这次确认时的截止，不伪造 expires_at。
                有效期 = 结果["ttl"]
                结果["cache_until"] = time.time() + 有效期 - min(60, max(1, 有效期 // 10))
                _清理素材缓存()
                _限制成功素材缓存()
                _素材缓存[键] = copy.deepcopy(结果)
                return 结果
            except asyncio.CancelledError:
                _结果未知素材[键] = {"stage": "cancelled_unknown"}
                raise
            except QQ素材错误 as 异常:
                if 异常.unknown:
                    _结果未知素材[键] = {
                        "stage": 异常.stage, "status": 异常.status, "code": 异常.code,
                        "err_code": getattr(异常, "err_code", None),
                    }
                raise
            finally:
                if _素材上传任务.get(键) is asyncio.current_task():
                    _素材上传任务.pop(键, None)
        任务 = asyncio.create_task(单次上传(), name="QQ官方图片素材上传")
        _素材上传任务[键] = 任务
    try:
        return copy.deepcopy(await asyncio.shield(任务))
    except asyncio.CancelledError:
        while not 任务.done():
            try:
                await asyncio.shield(任务)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not 任务.cancelled():
            任务.exception()
        raise
