"""受保护的媒体代理及本地发送文件。"""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import mimetypes
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, TCPConnector, web

from .. import 帮助网页后端 as 核心

媒体代理超时秒 = 30
媒体代理连接超时秒 = 10
媒体代理读取超时秒 = 60
媒体代理主机后缀 = (
    "multimedia.nt.qq.com.cn",
    "qqbot.ugcimg.cn",
    "gchat.qpic.cn",
    "qpic.cn",
    "qlogo.cn",
    "qq.com.cn",
    "qq.com",
)
媒体代理失败缓存有效期秒 = 5 * 60
媒体代理失败缓存上限 = 4096


async def 获取媒体代理会话() -> ClientSession:
    """复用媒体代理连接，避免每张图片重复建立 TCP/TLS 会话。"""
    if 核心._媒体代理会话 is None or 核心._媒体代理会话.closed:
        核心._媒体代理会话 = ClientSession(
            connector=TCPConnector(
                limit=0,
                limit_per_host=0,
                ttl_dns_cache=300,
                enable_cleanup_closed=True,
            ),
            trust_env=True,
        )
    if hasattr(核心._媒体代理会话, "_retry_connection"):
        核心._媒体代理会话._retry_connection = False
    return 核心._媒体代理会话


async def 关闭媒体代理会话() -> None:
    会话 = 核心._媒体代理会话
    核心._媒体代理会话 = None
    if 会话 is not None and not 会话.closed:
        await 会话.close()


def _允许媒体地址(地址: Any) -> bool:
    """只允许 QQ 媒体域名进入代理，避免把控制台变成开放 URL 转发器。"""
    try:
        from ..图床媒体代理 import 是图床文件地址

        if 是图床文件地址(地址):
            return True
        解析 = urlsplit(str(地址 or "").strip())
        主机 = str(解析.hostname or "").rstrip(".").lower()
        if 解析.scheme.lower() not in {"http", "https"} or not 主机:
            return False
        if 解析.username or 解析.password:
            return False
        try:
            IP地址 = ipaddress.ip_address(主机)
            if not IP地址.is_global:
                return False
        except ValueError:
            pass
        return any(主机 == 后缀 or 主机.endswith("." + 后缀) for 后缀 in 媒体代理主机后缀)
    except (TypeError, ValueError):
        return False


def _媒体文件名(值: Any) -> str:
    """过滤响应头中的文件名，避免控制字符或路径穿透。"""
    文本 = unquote(str(值 or "").strip())
    文本 = re.sub(r"[\x00-\x1f\x7f\\/:*?\"<>|]+", "_", 文本).strip(" .")
    return 文本[:160] or "附件文件"


def _识别媒体类型(响应类型: Any, 前缀: bytes, 地址: str, 模式: str) -> str:
    """QQ 下载接口偶尔返回 octet-stream，按文件头补出浏览器需要的图片 MIME。"""
    类型 = str(响应类型 or "").split(";", 1)[0].strip().lower()
    if 类型 and 类型 != "application/octet-stream":
        return 类型
    if 前缀.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if 前缀.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if 前缀.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(前缀) >= 12 and 前缀[:4] == b"RIFF" and 前缀[8:12] == b"WEBP":
        return "image/webp"
    if 前缀.lstrip().startswith(b"<svg") or b"<svg" in 前缀[:512].lower():
        return "image/svg+xml"
    if 模式 in {"image", "avatar"}:
        类型 = mimetypes.guess_type(urlsplit(地址).path)[0] or ""
        if 类型.startswith("image/"):
            return 类型
    elif 模式 == "video":
        类型 = mimetypes.guess_type(urlsplit(地址).path)[0] or ""
        if 类型.startswith("video/"):
            return 类型
    return 类型 or "application/octet-stream"


def _媒体代理缓存键(地址: str) -> str:
    """只在内存中保存地址摘要，避免失败缓存长期保留带签名 URL。"""
    return hashlib.sha256(str(地址 or "").encode("utf-8", errors="ignore")).hexdigest()


def _媒体代理失败缓存命中(缓存键: str) -> bool:
    if not 缓存键:
        return False
    当前时间 = time.monotonic()
    with 核心.媒体代理失败缓存锁:
        for 键, 截止时间 in list(核心.媒体代理失败缓存.items()):
            if float(截止时间 or 0) <= 当前时间:
                核心.媒体代理失败缓存.pop(键, None)
        return float(核心.媒体代理失败缓存.get(缓存键) or 0) > 当前时间


def _记录媒体代理失败(缓存键: str) -> None:
    if not 缓存键:
        return
    当前时间 = time.monotonic()
    with 核心.媒体代理失败缓存锁:
        核心.媒体代理失败缓存[缓存键] = 当前时间 + 媒体代理失败缓存有效期秒
        if len(核心.媒体代理失败缓存) > 媒体代理失败缓存上限:
            最旧键 = min(
                核心.媒体代理失败缓存,
                key=lambda 键: float(核心.媒体代理失败缓存.get(键) or 0),
            )
            核心.媒体代理失败缓存.pop(最旧键, None)


def _清除媒体代理失败(缓存键: str) -> None:
    if not 缓存键:
        return
    with 核心.媒体代理失败缓存锁:
        核心.媒体代理失败缓存.pop(缓存键, None)


async def _媒体上游地址已过期(上游: Any) -> bool:
    """只从完整、有界的 JSON 响应确认 QQ 明确的附件签名过期码。"""

    async def 读取完整响应() -> bytes | None:
        内容 = bytearray()
        while True:
            块 = await 上游.content.read(min(4096, 16 * 1024 + 1 - len(内容)))
            if not 块:
                return bytes(内容)
            内容.extend(块)
            if len(内容) > 16 * 1024:
                return None

    try:
        if int(getattr(上游, "status", 0) or 0) != 400:
            return False
        内容 = await asyncio.wait_for(读取完整响应(), timeout=10)
        if 内容 is None:
            return False
        负载 = json.loads(内容.decode("utf-8"))
        if not isinstance(负载, dict):
            return False
        错误码 = 负载.get("retcode", 负载.get("code"))
        if type(错误码) is int:
            return 错误码 == -5503007
        return isinstance(错误码, str) and 错误码 == "-5503007"
    except asyncio.CancelledError:
        raise
    except (ClientError, asyncio.TimeoutError, TimeoutError, OSError, TypeError, ValueError, UnicodeError):
        return False


def _媒体代理失败响应(模式: str, *, 已过期: bool = False) -> web.Response:
    """保留真实失败状态，使网页可对临时代理失败执行一次直连回退。"""
    return web.Response(
        status=404 if 已过期 else 502,
        text="媒体已过期" if 已过期 else "媒体暂时不可用",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Mantou-Media-Error": "expired" if 已过期 else "temporary",
        },
    )


def _媒体代理请求超时(模式: str) -> ClientTimeout:
    if 模式 == "avatar":
        # 头像使用短预算，避免 CDN 无响应时长时间占用浏览器及上游连接。
        return ClientTimeout(total=5, connect=5, sock_connect=3, sock_read=3, ceil_threshold=6)
    return ClientTimeout(
        total=None if 模式 in {"file", "video"} else 媒体代理超时秒,
        # connect 包含连接池等待；实际新建连接仍单独限制为十秒。
        connect=媒体代理超时秒,
        sock_connect=媒体代理连接超时秒,
        sock_read=媒体代理读取超时秒,
    )


def _解析媒体代理范围(范围: str) -> tuple[int | None, int | None] | None:
    if not 范围:
        return None
    if len(范围) > 128:
        raise ValueError("range_invalid")
    匹配 = re.fullmatch(r"bytes=(\d*)-(\d*)", 范围.strip())
    if not 匹配 or not any(匹配.groups()):
        raise ValueError("range_invalid")
    首, 尾 = 匹配.groups()
    起点 = int(首) if 首 else None
    终点 = int(尾) if 尾 else None
    if (起点 is None and not 终点) or (起点 is not None and 终点 is not None and 终点 < 起点):
        raise ValueError("range_invalid")
    return 起点, 终点


async def _处理消息媒体(request: web.Request) -> web.StreamResponse:
    """在同源会话中转发 QQ 附件，解决签名 URL 的跨域和响应类型问题。"""
    if not 核心._请求已授权(request):
        return web.Response(status=401, text="请先登录控制台")
    地址 = str(request.query.get("src") or "").strip()
    if len(地址) > 8192 or not _允许媒体地址(地址):
        return web.Response(status=400, text="媒体地址无效")
    模式 = str(request.query.get("mode") or "image").strip().lower()
    if 模式 not in {"image", "avatar", "video", "file"}:
        模式 = "file"
    显示图片 = 模式 in {"image", "avatar"}
    范围头 = str(request.headers.get("Range") or "").strip()
    范围列表 = (
        request.headers.getall("Range", []) if hasattr(request.headers, "getall") else ([范围头] if 范围头 else [])
    )
    try:
        范围 = _解析媒体代理范围(范围头)
        if len(范围列表) > 1:
            raise ValueError("range_invalid")
    except ValueError:
        return web.Response(status=416, text="媒体范围无效")
    缓存键 = _媒体代理缓存键(地址)
    if _媒体代理失败缓存命中(缓存键):
        return _媒体代理失败响应(模式, 已过期=True)
    文件名 = _媒体文件名(request.query.get("name"))
    from ..图床媒体代理 import 处理图床媒体, 是图床文件地址

    if 是图床文件地址(地址):
        return await 处理图床媒体(request, 地址, 模式, 文件名)
    阶段 = "session"
    已发送 = 0
    上游状态: int | None = None
    响应: web.StreamResponse | None = None
    try:
        超时 = _媒体代理请求超时(模式)
        客户端 = await 获取媒体代理会话()
        阶段 = "upstream_request"
        请求头 = {"Accept": "image/*,application/octet-stream,*/*", "User-Agent": "MantouBot/console-media"}
        if 范围 is not None:
            请求头["Range"] = 范围头
        async with 客户端.get(
            地址,
            allow_redirects=True,
            max_redirects=3,
            timeout=超时,
            headers=请求头,
        ) as 上游:
            上游状态 = int(getattr(上游, "status", 0) or 0)
            最终地址 = str(getattr(上游, "url", 地址) or 地址)
            if not _允许媒体地址(最终地址):
                return web.Response(status=502, text="媒体地址不可用")
            if 上游.status == 416:
                响应头 = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
                无效范围 = re.fullmatch(r"bytes \*/(\d+)", 上游.headers.get("Content-Range", ""))
                if 无效范围:
                    响应头["Content-Range"] = 无效范围.group(0)
                return web.Response(status=416, headers=响应头)
            预期范围长度 = None
            内容范围 = ""
            if 上游.status == 206:
                匹配 = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", 上游.headers.get("Content-Range", ""))
                if not 匹配:
                    return _媒体代理失败响应(模式)
                首字节, 尾字节, 总量 = map(int, 匹配.groups())
                if not 0 <= 首字节 <= 尾字节 < 总量:
                    return _媒体代理失败响应(模式)
                if 范围 is not None:
                    首, 尾 = 范围
                    预期首 = max(0, 总量 - 尾) if 首 is None else 首
                    预期尾 = 总量 - 1 if 首 is None or 尾 is None else min(尾, 总量 - 1)
                    if (首字节, 尾字节) != (预期首, 预期尾):
                        return _媒体代理失败响应(模式)
                内容范围 = 匹配.group(0)
                预期范围长度 = 尾字节 - 首字节 + 1
            if 上游.status not in {200, 206}:
                # QQ 附件仅在明确返回 -5503007 时才不可恢复；429、403 和
                # CDN 短暂 4xx 都让前端立即尝试一次原地址，不能进入五分钟负缓存。
                if await _媒体上游地址已过期(上游):
                    _记录媒体代理失败(缓存键)
                    return _媒体代理失败响应(模式, 已过期=True)
                return _媒体代理失败响应(模式)
            _清除媒体代理失败(缓存键)
            try:
                内容长度 = int(上游.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                内容长度 = 0
            if 预期范围长度 is not None:
                if 上游.headers.get("Content-Length") is not None and 内容长度 != 预期范围长度:
                    return _媒体代理失败响应(模式)
                内容长度 = 预期范围长度

            阶段 = "read_prefix"
            前缀 = await 上游.content.read(64 * 1024)
            if 预期范围长度 is not None and len(前缀) > 预期范围长度:
                return _媒体代理失败响应(模式)
            类型 = _识别媒体类型(上游.headers.get("Content-Type"), 前缀, 最终地址, 模式)
            if 显示图片 and not 类型.startswith("image/"):
                return web.Response(status=415, text="不是可预览的图片")
            响应头 = {
                # 只由登录用户自己的浏览器缓存；服务器不保存收到的图片字节。
                # 保留已成功展示的 QQ 图片，避免同一带签名地址过期后再次请求变占位。
                "Cache-Control": "private, max-age=86400, stale-if-error=604800",
                "X-Content-Type-Options": "nosniff",
                "Content-Type": 类型,
            }
            if 内容长度 > 0:
                响应头["Content-Length"] = str(内容长度)
            if 内容范围:
                响应头["Content-Range"] = 内容范围
                响应头["Accept-Ranges"] = "bytes"
            elif 上游.headers.get("Accept-Ranges") in {"bytes", "none"}:
                响应头["Accept-Ranges"] = 上游.headers["Accept-Ranges"]
            if 显示图片 or 模式 == "video":
                响应头["Content-Disposition"] = "inline"
            else:
                响应头["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(文件名, safe="")
            响应 = web.StreamResponse(status=上游.status, headers=响应头)
            阶段 = "prepare_response"
            await 响应.prepare(request)
            if 前缀:
                阶段 = "response_write"
                await 响应.write(前缀)
                已发送 += len(前缀)
            阶段 = "upstream_read"
            async for 数据块 in 上游.content.iter_chunked(64 * 1024):
                if 预期范围长度 is not None and 已发送 + len(数据块) > 预期范围长度:
                    raise ValueError("media_range_length_mismatch")
                阶段 = "response_write"
                await 响应.write(数据块)
                已发送 += len(数据块)
                阶段 = "upstream_read"
            if 预期范围长度 is not None and 已发送 != 预期范围长度:
                raise ValueError("media_range_length_mismatch")
            阶段 = "response_eof"
            await 响应.write_eof()
            阶段 = "upstream_release"
            return 响应
    except asyncio.CancelledError:
        raise
    except (ClientError, asyncio.TimeoutError, TimeoutError, OSError, ValueError) as exc:
        # 异步读取与响应写入会抛出同类连接错误，必须在实际 I/O 边界区分方向。
        客户端断开 = 阶段 in {"prepare_response", "response_write", "response_eof"} and isinstance(
            exc, ConnectionError
        )
        if 客户端断开:
            核心.logger.debug(
                "帮助控制台媒体请求被客户端中断：模式=%s，阶段=%s，错误类型=%s，上游状态=%s，已发送字节=%d",
                模式,
                阶段,
                type(exc).__name__,
                上游状态 if 上游状态 is not None else "none",
                已发送,
            )
        else:
            核心.logger.warning(
                "帮助控制台媒体代理失败：模式=%s，阶段=%s，错误类型=%s，上游状态=%s，已发送字节=%d",
                模式,
                阶段,
                type(exc).__name__,
                上游状态 if 上游状态 is not None else "none",
                已发送,
            )
        if 响应 is not None and (响应.prepared or 客户端断开):
            响应.force_close()
            传输 = request.transport
            if 传输 is not None:
                传输.close()
            return 响应
        return _媒体代理失败响应(模式)


本地发送媒体有效期秒 = 3 * 24 * 60 * 60
本地发送媒体清理间隔秒 = 5 * 60
本地发送媒体上次清理时间 = float(globals().get("本地发送媒体上次清理时间", 0.0) or 0.0)
本地发送媒体扩展名 = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".mp4", ".silk", ".dat"})


def _默认本地发送媒体目录() -> Path:
    """返回统一文件缓存下的媒体分类目录。"""
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存

    return 文件缓存.媒体缓存目录


本地发送媒体目录 = _默认本地发送媒体目录()


def _本地发送媒体路径(文件名: Any) -> Path | None:
    名称 = str(文件名 or "").strip()
    if not re.fullmatch(r"[0-9a-f]{32}\.[A-Za-z0-9]{1,8}", 名称, re.IGNORECASE):
        return None
    路径 = (本地发送媒体目录 / 名称).resolve()
    根目录 = 本地发送媒体目录.resolve()
    if 路径.parent != 根目录:
        return None
    return 路径


def _清理本地发送媒体同步(现在: float | None = None) -> None:
    global 本地发送媒体上次清理时间
    是否强制 = 现在 is not None
    当前时间 = float(现在 if 现在 is not None else time.time())
    if not 是否强制 and 当前时间 - 本地发送媒体上次清理时间 < 本地发送媒体清理间隔秒:
        return
    本地发送媒体上次清理时间 = 当前时间
    截止时间 = 当前时间 - 本地发送媒体有效期秒
    try:
        if not 本地发送媒体目录.is_dir():
            return
        for 路径 in 本地发送媒体目录.iterdir():
            if not 路径.is_file() or 路径.suffix.lower() not in 本地发送媒体扩展名:
                continue
            try:
                if 路径.stat().st_mtime < 截止时间:
                    路径.unlink(missing_ok=True)
            except OSError:
                continue
    except OSError:
        return


async def _处理本地发送媒体(request: web.Request) -> web.Response:
    if not 核心._请求已授权(request):
        return web.Response(status=401, text="请先登录控制台")
    路径 = _本地发送媒体路径(request.match_info.get("filename"))
    if 路径 is None or not 路径.is_file():
        return web.Response(status=404, text="媒体暂时不可用")
    try:
        # 清理只做后台维护；当前文件用 mtime 单点校验，避免 GET 等待目录扫描。
        核心._安排控制台后台任务(_清理本地发送媒体同步)
        if not 路径.is_file() or 路径.stat().st_mtime < time.time() - 本地发送媒体有效期秒:
            return web.Response(status=404, text="媒体暂时不可用")
        类型 = mimetypes.guess_type(路径.name)[0] or "application/octet-stream"
        return web.FileResponse(
            路径,
            headers={
                "Cache-Control": "private, max-age=120",
                "Content-Type": 类型,
                "X-Content-Type-Options": "nosniff",
            },
        )
    except OSError:
        return web.Response(status=404, text="媒体暂时不可用")
