"""把消息附件逐项保存到自建图床；原 QQ 地址和附件索引保持不变。"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import ipaddress
import json
import logging
import math
import os
import re
import shutil
import socket
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit
from uuid import uuid4

import aiohttp

try:
    from astrbot.api import logger
except ImportError:
    logger = logging.getLogger(__name__)


_QQ主机后缀 = ("qq.com", "qq.com.cn", "qpic.cn", "qlogo.cn")
_图床主机 = "mantou-imgbed.pages.dev"
_进度字段 = frozenset({
    "stage", "operation", "submitted", "confirmed", "upload_id", "next_chunk", "total_chunks",
    "folder", "size", "sha256", "original_name", "content_type", "media_kind", "token_fingerprint", "started_at",
    "result_url", "uploaded_at",
})
_待归档 = globals().get("_待归档")
if not isinstance(_待归档, dict):
    _待归档 = {}
_归档任务 = globals().get("_归档任务")
if not isinstance(_归档任务, set):
    _归档任务 = set()
_接收开启 = False
_停止中 = False
_已提示待配置 = False
_过期来源数量 = globals().get("_过期来源数量", 0)
_过期汇总定时器 = globals().get("_过期汇总定时器")


def _输出过期汇总() -> None:
    global _过期来源数量, _过期汇总定时器
    if _过期汇总定时器 is not None:
        _过期汇总定时器.cancel()
        _过期汇总定时器 = None
    if _过期来源数量:
        logger.info("自建图床归档等待新来源：阶段=source_expired，QQ错误码=-5503007，附件数=%s", _过期来源数量)
        _过期来源数量 = 0


def _统计过期来源() -> None:
    global _过期来源数量, _过期汇总定时器
    _过期来源数量 += 1
    循环 = asyncio.get_running_loop()
    if _过期汇总定时器 is None or _过期汇总定时器.cancelled():
        _过期汇总定时器 = 循环.call_later(30, _输出过期汇总)


# 首次热升级时，旧定时器直接持有原函数，旧任务的完成回调则按全局名称查找它。
_唤醒 = globals().get("_唤醒")
if _唤醒 is not None:
    _唤醒.cancel()
    _唤醒 = None
if "_排空队列" in globals():
    def _排空队列() -> None:
        """旧回调只负责释放旧任务，积压项由新版启动流程接管。"""

_重试定时器: dict[tuple[Any, ...], asyncio.TimerHandle] = globals().get("_重试定时器", {})
_登记任务 = globals().get("_登记任务")
if not isinstance(_登记任务, set):
    _登记任务 = set()
# 热重载时清除旧版本保存的并发额度，不让旧信号量继续约束新任务。
globals().pop("_登记额度", None)
globals().pop("最大并发数", None)
_恢复任务 = globals().get("_恢复任务")
# 每个库只记一次需要补扫，不为每条已持久化的远端附件保留任务、配置和来源。
_令牌待恢复库: set[str] = globals().get("_令牌待恢复库", set())
_令牌恢复任务: dict[str, asyncio.Task[Any]] = globals().get("_令牌恢复任务", {})
_存储操作白名单 = frozenset({"read", "update", "restore", "readiness"})
_存储阶段白名单 = frozenset({"config", "connect", "query", "decode", "state_unavailable"})
_存储分类白名单 = frozenset({
    "configuration", "dependency", "dns", "timeout", "network", "tls", "tls_required",
    "tls_unavailable", "authentication", "host_denied", "permission", "database_missing",
    "auth_plugin", "server_busy", "unknown", "schema", "invalid_data", "unavailable",
    "initialization_pending", "initialization_failed", "database_changed",
})
_存储错误类型白名单 = frozenset({
    "RuntimeError", "ValueError", "TypeError", "OperationalError", "ProgrammingError",
    "InterfaceError", "InternalError", "DataError", "IntegrityError", "TimeoutError",
    "OSError", "ConnectionError", "DatabaseError", "Error", "UnicodeDecodeError",
    "JSONDecodeError", "数据库连接错误",
})


def _存储错误字段(异常: BaseException, 操作: str = "") -> dict[str, Any]:
    """只保留受控分类和数字码，不提取异常正文、SQL或连接配置。"""
    原操作 = getattr(异常, "operation", 操作)
    原阶段 = getattr(异常, "storage_stage", None) or getattr(异常, "stage", "")
    分类 = getattr(异常, "category", "unknown")
    错误码 = getattr(异常, "mysql_code", None)
    根类型 = getattr(异常, "source_error_type", None) or type(异常).__name__
    return {
        "operation": 原操作 if type(原操作) is str and 原操作 in _存储操作白名单 else 操作 if 操作 in _存储操作白名单 else "",
        "storage_stage": 原阶段 if type(原阶段) is str and 原阶段 in _存储阶段白名单 else "unknown",
        "category": 分类 if type(分类) is str and 分类 in _存储分类白名单 else "unknown",
        "mysql_code": 错误码 if type(错误码) is int and 0 < 错误码 < 100000 else None,
        "source_error_type": 根类型 if type(根类型) is str and 根类型 in _存储错误类型白名单 else "Error",
    }


def _上传错误字段(异常: BaseException) -> dict[str, str]:
    """上传诊断与数据库诊断分开，不把网络错误折叠成数据库 unknown。"""
    操作 = getattr(异常, "operation", "")
    阶段 = getattr(异常, "request_stage", "")
    分类 = getattr(异常, "request_category", "")
    根类型 = getattr(异常, "source_error_type", "")
    return {
        "operation": 操作 if type(操作) is str and 操作 in {"single", "init", "chunk", "merge"} else "",
        "stage": 阶段 if type(阶段) is str and 阶段 in {"request", "response", "confirm"} else "",
        "category": 分类 if type(分类) is str and 分类 in {
            "connect_timeout", "read_timeout", "server_timeout", "total_timeout", "dns", "tls",
            "payload", "connect", "network", "http", "io", "invalid_data", "invalid_response", "unknown",
            "server_storage_write", "server_storage_unconfigured",
            "server_file_invalid", "server_format_not_allowed", "server_telegram_unconfigured", "server_telegram_upload",
        } else "",
        "source_error_type": 根类型 if type(根类型) is str and 根类型 in {
            "ConnectionTimeoutError", "SocketTimeoutError", "ServerTimeoutError", "ClientConnectorDNSError",
            "ClientConnectorCertificateError", "ClientConnectorSSLError", "ClientSSLError", "ClientPayloadError",
            "ClientConnectorError", "ServerDisconnectedError", "ClientConnectionError", "ClientResponseError",
            "ClientError", "TimeoutError", "OSError", "ValueError", "TypeError", "图床错误", "Error",
        } else "",
    }


class 图床归档错误(RuntimeError):
    def __init__(self, stage: str, status: int | None = None, *, operation: str = "",
                 storage_stage: str = "", category: str = "unknown", mysql_code: int | None = None,
                 source_error_type: str = ""):
        super().__init__(stage)
        self.stage, self.status = stage, status
        self.operation, self.storage_stage = operation, storage_stage
        self.category, self.mysql_code, self.source_error_type = category, mysql_code, source_error_type


class _公网解析器(aiohttp.abc.AbstractResolver):
    """校验实际连接所用的 DNS 结果，不能依赖另一次预先解析。"""
    def __init__(self):
        self._resolver = aiohttp.DefaultResolver()

    async def resolve(self, host: str, port: int = 0, family: int = socket.AF_INET):
        结果 = await self._resolver.resolve(host, port, family=family)
        try:
            if not 结果 or any(not ipaddress.ip_address(项["host"]).is_global for 项 in 结果):
                raise 图床归档错误("source_host_not_public")
        except (KeyError, ValueError, TypeError):
            raise 图床归档错误("source_host_not_public") from None
        return 结果

    async def close(self):
        await self._resolver.close()


_媒体MIME扩展名 = {
    "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/pjpeg": ".jpg",
    "image/png": ".png", "image/x-png": ".png", "image/gif": ".gif", "image/webp": ".webp",
    "image/bmp": ".bmp", "image/tiff": ".tif", "image/avif": ".avif",
    "image/heic": ".heic", "image/heif": ".heif", "image/svg+xml": ".svg", "image/x-icon": ".ico",
    "video/ogg": ".ogv", "video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm", "video/x-msvideo": ".avi",
    "audio/mpeg": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/ogg": ".ogg",
    "audio/flac": ".flac", "audio/aac": ".aac", "audio/mp4": ".m4a",
    "application/pdf": ".pdf", "application/zip": ".zip", "application/x-zip-compressed": ".zip",
    "application/vnd.rar": ".rar", "application/x-7z-compressed": ".7z",
    "text/plain": ".txt", "application/json": ".json",
}


def _媒体签名MIME(路径: Path) -> str:
    """只读文件头的有限字节，以真实格式签名纠正错误类型标记。"""
    try:
        with 路径.open("rb") as 文件:
            头 = 文件.read(64)
    except (OSError, ValueError):
        return ""
    if 头.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if 头.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if 头.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(头) >= 12 and 头[:4] == b"RIFF" and 头[8:12] == b"WEBP":
        return "image/webp"
    if 头.startswith(b"BM"):
        return "image/bmp"
    if 头.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    if len(头) >= 12 and 头[4:8] == b"ftyp":
        品牌 = 头[8:12]
        if 品牌 in {b"avif", b"avis"}:
            return "image/avif"
        if 品牌 in {b"heic", b"heix", b"hevc", b"hevx"}:
            return "image/heic"
        if 品牌 in {b"mif1", b"msf1"}:
            return "image/heif"
        if 品牌 == b"qt  ":
            return "video/quicktime"
        if 品牌 in {b"M4A ", b"M4B ", b"M4P ", b"F4A ", b"F4B ", b"mp4a"}:
            return "audio/mp4"
        return "video/mp4"
    if 头.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    if len(头) >= 12 and 头[:4] == b"RIFF" and 头[8:12] == b"AVI ":
        return "video/x-msvideo"
    if len(头) >= 12 and 头[:4] == b"RIFF" and 头[8:12] == b"WAVE":
        return "audio/wav"
    if 头.startswith(b"fLaC"):
        return "audio/flac"
    if 头.startswith(b"OggS") and any(标记 in 头 for 标记 in (b"OpusHead", b"\x01vorbis", b"Speex   ")):
        return "audio/ogg"
    if 头.startswith(b"OggS") and b"\x80theora" in 头:
        return "video/ogg"
    if 头.startswith(b"%PDF-"):
        return "application/pdf"
    if 头.startswith(b"PK\x03\x04"):
        return "application/zip"
    if 头.startswith(b"Rar!\x1a\x07"):
        return "application/vnd.rar"
    if 头.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "application/x-7z-compressed"
    # ADTS 同步字也符合下方的 MPEG 前缀，先判定更具体的 AAC 帧头。
    if len(头) >= 2 and 头[0] == 0xFF and (头[1] & 0xF6) == 0xF0:
        return "audio/aac"
    if 头.startswith(b"ID3") or len(头) >= 2 and 头[0] == 0xFF and (头[1] & 0xE0) == 0xE0:
        return "audio/mpeg"
    return ""


def _媒体MIME种类(MIME: Any) -> str:
    值 = str(MIME or "").split(";", 1)[0].strip().lower()
    if 值.startswith("image/"):
        return "image"
    if 值.startswith("video/"):
        return "video"
    if 值.startswith("audio/"):
        return "audio"
    if 值 and 值 not in {"application/octet-stream", "binary/octet-stream", "application/x-binary"}:
        return "file"
    return ""


def _媒体文件名(名称: Any, MIME: str) -> str:
    """类型已核实时补齐或纠正通用/错误扩展名；保留可用的原文件名。"""
    原名 = str(名称 or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    扩展名 = _媒体MIME扩展名.get(MIME.lower())
    if not 扩展名:
        return 原名 or "file.bin"
    名称主体, 旧扩展 = os.path.splitext(原名)
    if not 名称主体 or 原名.lower() in {"file.bin", "media.bin"}:
        名称主体 = "file"
    if 旧扩展.lower() == 扩展名 or {旧扩展.lower(), 扩展名} <= {".jpg", ".jpeg"}:
        return 原名 or 名称主体 + 扩展名
    if 旧扩展.lower() in {".bin", ".dat", ".tmp"} or not 旧扩展 or 旧扩展.lower() != 扩展名:
        return 名称主体 + 扩展名
    return 原名


def _种类(项目: dict[str, Any]) -> str:
    # 只有内容签名或明确 MIME 能确认媒体类型；段标签、扩展名和通用 MIME 都不作证据。
    for 字段 in ("detected_content_type", "content_type", "mime_type"):
        分类 = _媒体MIME种类(项目.get(字段))
        if 分类:
            return 分类
    return "file"


def _附件列表(媒体: Any) -> list[tuple[int, dict[str, Any]]]:
    if not isinstance(媒体, dict):
        return []
    项目 = 媒体.get("items")
    项目 = 项目 if isinstance(项目, list) and 项目 else [媒体]
    return [(索引, 值) for 索引, 值 in enumerate(项目) if isinstance(值, dict)]


def _源地址(项目: dict[str, Any]) -> str:
    return str(项目.get("src") or 项目.get("url") or 项目.get("download_url") or "").strip()


def _图床地址(值: Any) -> str:
    if not isinstance(值, str) or not 值 or len(值) > 8192:
        return ""
    if any(字符.isspace() or ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 值):
        return ""
    try:
        地址 = urlsplit(值)
        解码路径 = unquote(地址.path)
        if (地址.scheme == "https" and 地址.hostname == _图床主机 and 地址.port in (None, 443)
                and 地址.username is None and 地址.password is None and 地址.path.startswith("/file/")
                and len(地址.path) > 6 and not 地址.query and not 地址.fragment and "\\" not in 解码路径
                and not any(段 in {".", ".."} for 段 in 解码路径.split("/"))
                and not any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 解码路径)):
            return 值
    except ValueError:
        pass
    return ""


def 构造网页媒体字段(媒体: Any) -> Any:
    """只新增保存状态和已确认外链，不改变原地址、顺序或图文索引。"""
    if not isinstance(媒体, dict):
        return 媒体
    结果 = copy.deepcopy(媒体)
    归档列表 = 结果.get("_imgbed_archives")
    归档列表 = 归档列表 if isinstance(归档列表, dict) else {}
    for 索引, 项目 in _附件列表(结果):
        项目.pop("imgbed_url", None)
        项目.pop("imgbed_status", None)
        归档 = 归档列表.get(str(索引))
        if not isinstance(归档, dict):
            continue
        状态 = str(归档.get("status") or "")
        状态 = {"saved": "stored", "pending": "queued", "saving": "uploading"}.get(状态, 状态)
        if 状态 == "failed" and 归档.get("error_stage") == "source_expired":
            项目["imgbed_status"] = "source_expired"
        elif 状态 in {"queued", "pending", "downloaded", "waiting_token", "waiting_source", "downloading", "uploading", "saving", "unknown", "failed", "saved", "stored"}:
            项目["imgbed_status"] = 状态
        地址 = _图床地址(归档.get("url"))
        if 状态 in {"stored", "saved"} and 地址:
            项目["imgbed_url"] = 地址
        elif 状态 in {"stored", "saved"}:
            项目["imgbed_status"] = "failed"
    if isinstance(结果.get("items"), list) and 结果["items"] and isinstance(结果["items"][0], dict):
        for 字段 in ("imgbed_url", "imgbed_status"):
            结果.pop(字段, None)
            if 字段 in 结果["items"][0]:
                结果[字段] = 结果["items"][0][字段]
    return 结果


def _配置快照(配置: Any, appid: str) -> tuple[dict[str, Any], str]:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录存储
    from 功能文件.管理功能.基础功能.插件运行 import 机器人作用域
    配置 = 机器人作用域.获取机器人配置(配置, appid)
    快照 = 消息记录存储.获取数据库配置快照(配置)
    return 快照, _数据库快照键(快照)


def _数据库快照键(快照: Any) -> str:
    return hashlib.sha256(json.dumps(快照, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _配置令牌(参数: dict[str, Any]) -> str:
    from 功能文件.管理功能.基础功能.插件运行 import 机器人作用域
    配置 = 机器人作用域.获取机器人配置(参数["config_source"], 参数["appid"])
    基础 = 配置.get("basic_settings", {}) if isinstance(配置, dict) else {}
    值 = 基础.get("image_host_token") if isinstance(基础, dict) else None
    return 值 if isinstance(值, str) else ""


def _任务键(记录: dict[str, Any], 数据库键: str, 索引: int) -> tuple[Any, ...] | None:
    appid = str(记录.get("appid") or "")
    类型 = str(记录.get("chat_type") or "")
    会话 = str(记录.get("_session") or "")
    消息ID = str(记录.get("message_id") or "")
    历史源 = str(记录.get("history_origin") or "")
    历史序号 = 记录.get("history_order")
    if (not re.fullmatch(r"[0-9]{4,32}", appid) or 类型 not in {"group", "user"}
            or not 会话 or len(会话) > 200 or len(消息ID) > 512):
        return None
    if 历史源 and isinstance(历史序号, int) and not isinstance(历史序号, bool) and 历史序号 > 0:
        身份 = ("history", 历史源, 历史序号)
    elif 消息ID:
        身份 = ("message", 消息ID)
    else:
        return None
    return 数据库键, appid, 类型, 会话, *身份, 索引


def 通知图床令牌已保存(配置: Any) -> int:
    """只恢复当前数据库等待共用 Token 的附件，保留原消息身份、索引和已确认进度。"""
    global _已提示待配置
    _已提示待配置 = False
    if not _接收开启 or _停止中 or not (_待归档 or _令牌待恢复库):
        return 0
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录存储
    基础 = getattr(配置, "基础配置", None)
    来源 = 配置 if 基础 is None else 基础
    快照 = 消息记录存储.获取数据库配置快照(来源)
    数据库键 = _数据库快照键(快照)
    if 数据库键 in _令牌待恢复库 and 数据库键 not in _令牌恢复任务:
        _令牌恢复任务[数据库键] = asyncio.create_task(
            _恢复等待令牌附件(来源, 快照, 数据库键), name="自建图床令牌保存后恢复"
        )
    数量 = 0
    for 键, 参数 in list(_待归档.items()):
        if (参数.get("last_error") != "not_configured" or 参数.get("database_key") != 数据库键
                or 参数.get("done") or 参数.get("gone") or 参数.get("appid") != 键[1]
                or 键 != _任务键(参数["record"], 数据库键, 参数["index"])
                or _提交未知(参数.get("archive")) or _提交未知(参数.get("pending_state"))):
            continue
        参数["config_source"] = 来源
        参数.pop("terminal", None)
        参数.pop("last_error", None)
        参数["retry_at"] = 0.0
        _调度单项(键, 参数)
        数量 += 1
    return 数量


def 通知消息已持久化(记录列表: Any, 数据库快照: Any) -> int:
    """提交确认只唤醒同一数据库和消息身份的未提交等待项，不创建消息或归档任务。"""
    if _停止中 or not isinstance(数据库快照, dict) or not isinstance(记录列表, (list, tuple)):
        return 0
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return 0
    数据库键 = _数据库快照键(数据库快照)
    身份 = set()
    消息身份 = set()
    for 记录 in 记录列表:
        if isinstance(记录, dict) and (键 := _任务键(记录, 数据库键, 0)) is not None:
            身份.add(键[:-1])
            编号 = 记录.get("message_id")
            if isinstance(编号, str) and 编号 and len(编号) <= 512:
                消息身份.add((*键[:4], "message", 编号))
    已唤醒 = 0
    for 键, 参数 in list(_待归档.items()):
        记录 = 参数.get("record") or {}
        编号 = 记录.get("message_id")
        相同消息 = isinstance(编号, str) and bool(编号) and (*键[:4], "message", 编号) in 消息身份
        if ((键[:-1] not in 身份 and not 相同消息) or 参数.get("done") or 参数.get("gone") or 参数.get("terminal")
                or _提交未知(参数.get("archive")) or _提交未知(参数.get("pending_state"))):
            continue
        # 在途登记可能已读到 missing、尚未进入 except；代次让它收尾时也能看到这次提交。
        参数["message_commit_generation"] = int(参数.get("message_commit_generation") or 0) + 1
        if 参数.get("last_error") == "message_waiting":
            参数["retry_at"] = 0.0
            已唤醒 += 1
            _调度单项(键, 参数)
    return 已唤醒


def _等待消息落库(参数: dict[str, Any], 开始代次: int) -> None:
    """正常异步 INSERT 等待保持安静；短轮询弥补丢通知，持续等待才受控提示。"""
    当前 = asyncio.get_running_loop().time()
    开始 = 参数.setdefault("message_wait_started", 当前)
    次数 = int(参数.get("message_wait_attempts") or 0)
    间隔 = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0)[min(次数, 5)]
    参数["message_wait_attempts"] = min(次数 + 1, 6)
    参数["last_error"] = "message_waiting"
    if 当前 - 开始 >= 60:
        间隔 = 5.0
        上次提示 = float(参数.get("message_wait_reported") or 开始)
        if 当前 - 上次提示 >= 60:
            logger.warning("自建图床仍在等待消息落库：阶段=message_waiting，媒体序号=%s，等待秒数=%s", 参数["index"], int(当前 - 开始))
            参数["message_wait_reported"] = 当前
    参数["retry_at"] = 当前 if int(参数.get("message_commit_generation") or 0) > 开始代次 else 当前 + 间隔


def _清除消息落库等待(参数: dict[str, Any]) -> None:
    for 字段 in ("message_wait_started", "message_wait_attempts", "message_wait_reported"):
        参数.pop(字段, None)
    if 参数.get("last_error") == "message_waiting":
        参数.pop("last_error", None)


def _每项参数(值: Any, 索引: int) -> dict[str, Any] | None:
    if not isinstance(值, dict):
        return None
    if "path" in 值 or "data" in 值 or "url" in 值 or "too_large" in 值:
        return dict(值) if 索引 == 0 else None
    单项 = 值.get(索引, 值.get(str(索引)))
    return dict(单项) if isinstance(单项, dict) else None


def _安全缓存路径(值: Any) -> Path | None:
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
    if not isinstance(值, (str, Path)) or not str(值):
        return None
    try:
        路径 = Path(值).resolve()
        if 路径.is_relative_to(文件缓存.临时缓存目录.resolve()) and 路径 != 文件缓存.临时缓存目录.resolve():
            return 路径
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def _原地址已过期(归档: Any, 项目: dict[str, Any]) -> bool:
    return (isinstance(归档, dict) and 归档.get("error_stage") == "source_expired"
            and 归档.get("source_fingerprint") == hashlib.sha256(_源地址(项目).encode()).hexdigest())


def _可恢复过期来源(参数: dict[str, Any], 项目: dict[str, Any], 历史归档: Any) -> bool:
    """停机交接期间可能收到换签，只接管同一已过期来源的新地址。"""
    if (not 参数.get("terminal") or 参数.get("pending_state") or 参数.get("confirmed_result")
            or 参数.get("task") or 参数.get("register_task")):
        return False
    旧地址, 新地址 = _源地址(参数["item"]), _源地址(项目)
    if not 旧地址 or 旧地址 == 新地址:
        return False
    指纹 = hashlib.sha256(旧地址.encode()).hexdigest()
    for 归档 in (参数.get("archive"), 历史归档):
        if (not isinstance(归档, dict) or 归档.get("error_stage") != "source_expired"
                or 归档.get("source_fingerprint") != 指纹 or _提交未知(归档)
                or 归档.get("url") or _已完成进度结果(归档.get("progress"))):
            return False
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    身份 = 消息记录._QQ附件换签身份(旧地址)
    return 身份 is not None and 身份 == 消息记录._QQ附件换签身份(新地址)


def _仅远端等待(归档: Any) -> bool:
    return (isinstance(归档, dict) and 归档.get("status") in {"waiting_token", "waiting_source"}
            and not any(归档.get(k) for k in ("local_path", "local_complete", "progress", "url")))


def 安排归档消息媒体(
    配置: Any, 记录: Any, 本地来源: Any = None, 已上传结果: Any = None, *, 恢复数据库键: str | None = None, 仅等待令牌: bool = False,
) -> bool:
    """同步入口只接管元数据和已准备好的缓存副本，不复制或读取媒体正文。"""
    if _停止中 or not isinstance(记录, dict):
        return False
    附件 = _附件列表(记录.get("media"))
    if not 附件:
        return False
    try:
        asyncio.get_running_loop()
        快照, 数据库键 = _配置快照(配置, str(记录.get("appid") or ""))
    except Exception:
        return False
    if 恢复数据库键 is not None and 恢复数据库键 != 数据库键:
        return False
    接受 = False
    原归档列表 = 记录["media"].get("_imgbed_archives") or {}
    # 存储校验只读身份和清理边界。各附件只复制自己的来源和进度。
    保存字段 = ("_session", "chat_type", "appid", "message_id", "history_origin", "history_order",
            "_history_db_id", "id", "ts", "timestamp", "source", "is_self")
    for 索引, 项目 in 附件:
        键 = _任务键(记录, 数据库键, 索引)
        if 键 is None:
            continue
        原归档 = 原归档列表.get(str(索引)) if isinstance(原归档列表, dict) else None
        if 仅等待令牌 and (not _仅远端等待(原归档) or 原归档["status"] != "waiting_token"):
            continue
        参数 = _待归档.get(键)
        # 恢复只补缺项或确认过期的换签，不能回退实时来源、进度或重试时间。
        if 恢复数据库键 is not None and 参数 is not None and not _可恢复过期来源(参数, 项目, 原归档):
            continue
        本地 = _每项参数(本地来源, 索引)
        已上传 = _每项参数(已上传结果, 索引)
        if isinstance(原归档, dict) and 原归档.get("status") in {"stored", "saved"} and _图床地址(原归档.get("url")):
            _释放本地描述(本地)
            接受 = True
            continue
        if (恢复数据库键 is not None and 参数 is None and 本地 is None and 已上传 is None
                and _仅远端等待(原归档)):
            if 原归档["status"] == "waiting_source" and not _源地址(项目).startswith("https://"):
                continue
            if 原归档["status"] == "waiting_token" and not _配置令牌({"config_source": 配置, "appid": 记录["appid"]}):
                _令牌待恢复库.add(数据库键)
                continue
        if (参数 is None and 本地 is None and 已上传 is None and _原地址已过期(原归档, 项目)
                and 原归档.get("status") == "failed" and not 原归档.get("progress")
                and not 原归档.get("local_complete") and not 原归档.get("url")
                and (not 原归档.get("local_path") or 原归档.get("local_complete") is False)):
            # 上次已落库，原签名未变。换签后仍按同一附件索引进入登记。
            continue
        精简记录 = {字段: copy.deepcopy(记录[字段]) for 字段 in 保存字段 if 字段 in 记录}
        if 参数 is None:
            参数 = {"record": 精简记录, "item": copy.deepcopy(项目), "index": 索引,
                    "appid": str(记录["appid"]), "database_snapshot": 快照, "database_key": 数据库键,
                    "config_source": 配置, "archive": copy.deepcopy(原归档), "retry_at": 0.0}
            _待归档[键] = 参数
        else:
            旧地址 = _源地址(参数["item"])
            参数["record"], 参数["item"] = 精简记录, copy.deepcopy(项目)
            参数["config_source"] = 配置
            if (旧地址 != _源地址(项目) and not _提交未知(参数.get("archive"))
                    and not _提交未知(参数.get("pending_state"))):
                参数.pop("terminal", None)
                参数.pop("source_failures", None)
                参数["retry_at"] = 0.0
        if 本地 is not None:
            if not isinstance(参数.get("local"), dict):
                参数["local"] = 本地
            elif 参数["local"].get("path") != 本地.get("path"):
                _释放本地描述(本地)
            if not _提交未知(参数.get("archive")) and not _提交未知(参数.get("pending_state")):
                参数.pop("terminal", None)
                参数["retry_at"] = 0.0
        if 已上传 is not None and _图床地址(已上传.get("url")):
            参数["confirmed_result"] = 已上传
            参数.pop("terminal", None)
            参数["retry_at"] = 0.0
        if not 参数.get("task") and not 参数.get("register_task"):
            参数["registered"] = False
        接受 = True
        _调度单项(键, 参数)
    return 接受


def _释放本地描述(描述: Any) -> None:
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
    if not isinstance(描述, dict) or 描述.get("owned") is not True:
        return
    路径 = _安全缓存路径(描述.get("path"))
    if 路径 is not None:
        try:
            路径.unlink(missing_ok=True)
        except OSError:
            return
        文件缓存.解除临时缓存占用(路径)


def _提交未知(归档: Any) -> bool:
    if not isinstance(归档, dict):
        return False
    进度 = 归档.get("progress")
    return 归档.get("status") == "unknown" or isinstance(进度, dict) and 进度.get("submitted") is True and 进度.get("confirmed") is not True


_可修复的提交前错误 = frozenset({"source_too_large", "file_size", "image_size", "file_name"})


def _旧提交前拒绝可恢复(归档: Any) -> bool:
    """只恢复在提交上传之前因大小或文件名校验失败的旧任务。"""
    if (not isinstance(归档, dict) or 归档.get("status") != "failed"
            or 归档.get("error_stage") not in _可修复的提交前错误
            or _提交未知(归档) or _图床地址(归档.get("url"))):
        return False
    进度 = 归档.get("progress")
    if 进度 is None or isinstance(进度, dict) and not 进度:
        return True
    if 归档.get("error_stage") == "file_name":
        # 一旦开始绑定原始文件名，不改名续传或重放。
        return False
    return (isinstance(进度, dict) and 进度.get("submitted") is False and 进度.get("confirmed") is True
            and 进度.get("operation", "prepare") == "prepare" and 进度.get("stage", "ready") == "ready"
            and type(进度.get("next_chunk", 0)) is int and 进度.get("next_chunk", 0) == 0 and not 进度.get("upload_id"))


def _解除旧提交前拒绝(参数: dict[str, Any]) -> bool:
    当前 = 参数.get("archive")
    if _提交未知(当前) or isinstance(当前, dict) and 当前.get("error_stage") == "source_expired":
        return False
    if isinstance(当前, dict):
        if 当前.get("status") in {"stored", "saved"} or 当前.get("url"):
            return False
        进度 = 当前.get("progress")
        if 进度 is not None and not (isinstance(进度, dict) and not 进度):
            if (not isinstance(进度, dict) or 进度.get("submitted") is not False or 进度.get("confirmed") is not True
                    or 进度.get("operation", "prepare") != "prepare" or 进度.get("next_chunk", 0) != 0 or 进度.get("upload_id")):
                return False
    待保存 = 参数.get("pending_state")
    if not _旧提交前拒绝可恢复(当前) and not _旧提交前拒绝可恢复(待保存):
        return False
    参数.pop("terminal", None)
    参数.pop("source_failures", None)
    参数.pop("last_error", None)
    参数["retry_at"] = 0.0
    if _旧提交前拒绝可恢复(待保存):
        参数.pop("pending_state", None)
    return True


def _旧提交前拒绝仍需保护(归档: Any) -> bool:
    return (isinstance(归档, dict) and 归档.get("status") == "failed"
            and 归档.get("error_stage") in _可修复的提交前错误
            and not _旧提交前拒绝可恢复(归档))


def _本地来源去旧大小标记(参数: dict[str, Any]) -> None:
    本地 = 参数.get("local")
    if not isinstance(本地, dict) or 本地.get("too_large") is not True:
        return
    if 本地.get("path") or isinstance(本地.get("data"), (bytes, bytearray, memoryview)):
        本地 = dict(本地)
        本地.pop("too_large", None)
        参数["local"] = 本地
    else:
        # 旧版只保留了超限标记，原件不可伪造；有远端附件地址时交给下载流程。
        参数.pop("local", None)


def _清理进度(进度: Any) -> dict[str, Any]:
    if not isinstance(进度, dict):
        return {}
    结果 = {键: copy.deepcopy(进度[键]) for 键 in _进度字段 if 键 in 进度}
    if "result_url" in 结果 and not _图床地址(结果["result_url"]):
        raise 图床归档错误("progress_invalid")
    return 结果


def _已完成进度结果(进度: Any) -> dict[str, Any] | None:
    if (not isinstance(进度, dict) or 进度.get("stage") != "completed"
            or 进度.get("submitted") is not False or 进度.get("confirmed") is not True
            or not _图床地址(进度.get("result_url"))):
        return None
    时间 = 进度.get("uploaded_at")
    if type(时间) not in (int, float) or not math.isfinite(时间) or 时间 <= 0:
        return None
    字段 = ("size", "sha256", "content_type", "original_name", "media_kind", "uploaded_at")
    return {键: copy.deepcopy(进度[键]) for 键 in 字段 if 键 in 进度} | {"url": 进度["result_url"]}


def _记录参数(参数: dict[str, Any]) -> tuple[Any, ...]:
    记录 = 参数["record"]
    return (str(记录.get("_session") or ""), str(记录.get("message_id") or ""),
            str(记录.get("chat_type") or ""), 参数["index"])


def _作用域参数(参数: dict[str, Any]) -> dict[str, Any]:
    记录 = 参数["record"]
    return {"appid": 参数["appid"], "history_origin": str(记录.get("history_origin") or ""),
            "history_order": 记录.get("history_order", 0), "数据库快照": 参数["database_snapshot"]}


async def _读取状态(参数: dict[str, Any]) -> dict[str, Any] | None:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    try:
        结果 = await 消息记录.读取消息图床归档(*_记录参数(参数), **_作用域参数(参数))
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        raise 图床归档错误("state_unavailable", **_存储错误字段(异常, "read")) from None
    return copy.deepcopy(结果) if isinstance(结果, dict) else None


async def _保存状态(参数: dict[str, Any], 新归档: dict[str, Any]) -> None:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录
    原归档 = 参数.get("archive")
    try:
        状态 = await 消息记录.更新消息图床归档(
            *_记录参数(参数), 原归档, 新归档, 原记录=参数["record"],
            expected_source=_源地址(参数["item"]), **_作用域参数(参数),
        )
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        raise 图床归档错误("state_unavailable", **_存储错误字段(异常, "update")) from None
    if 状态 == "updated":
        _清除消息落库等待(参数)
        参数["archive"] = copy.deepcopy(新归档)
        return
    if 状态 == "missing":
        已清理 = getattr(消息记录, "_聊天记录已清理", None)
        if callable(已清理) and 已清理(参数["record"]):
            参数["gone"] = True
            raise 图床归档错误("message_missing")
        raise 图床归档错误("message_waiting")
    if 状态 == "conflict":
        参数["archive"] = await _读取状态(参数)
        raise 图床归档错误("state_conflict")
    raise 图床归档错误("state_unavailable")


def _新状态(参数: dict[str, Any], 状态: str, **字段: Any) -> dict[str, Any]:
    已有 = 参数.get("archive")
    结果 = copy.deepcopy(已有) if isinstance(已有, dict) else {}
    结果.update({
        "status": 状态,
        "media_kind": 参数.get("_resolved_media_kind") or _种类(参数["item"]),
        "source_fingerprint": hashlib.sha256(_源地址(参数["item"]).encode()).hexdigest(),
        **字段,
    })
    if 状态 in {"queued", "downloading", "downloaded", "uploading", "stored"} and "error_stage" not in 字段:
        结果.pop("error_stage", None)
    return 结果


async def _校验下载地址(值: str, *, 允许公网: bool = False) -> str:
    if not isinstance(值, str) or not 值 or len(值) > 8192 or re.search(r"[\x00-\x20\x7f\\]", 值):
        raise 图床归档错误("source_url_invalid")
    try:
        地址 = urlsplit(值)
        主机 = str(地址.hostname or "").lower()
        可信 = 主机 in {_图床主机, "qqbot.ugcimg.cn"} or any(主机 == 后缀 or 主机.endswith("." + 后缀) for 后缀 in _QQ主机后缀)
        if (地址.scheme != "https" or not (可信 or 允许公网 is True) or 地址.username is not None or 地址.password is not None
                or 地址.port not in (None, 443) or 地址.fragment):
            raise 图床归档错误("source_url_invalid")
        if 主机 == _图床主机 and not _图床地址(值):
            raise 图床归档错误("source_url_invalid")
        try:
            字面地址 = ipaddress.ip_address(主机)
        except ValueError:
            字面地址 = None
        if 字面地址 is not None and not 字面地址.is_global:
            raise 图床归档错误("source_host_not_public")
    except 图床归档错误:
        raise
    except (OSError, ValueError, asyncio.TimeoutError):
        raise 图床归档错误("source_dns_failed") from None
    return 值


async def _源已过期(响应: Any) -> bool:
    if 响应.status != 400:
        return False
    async def 读取() -> bytes | None:
        内容 = bytearray()
        while True:
            块 = await 响应.content.read(min(4096, 16385 - len(内容)))
            if not 块:
                return bytes(内容)
            内容.extend(块)
            if len(内容) > 16384:
                return None
    try:
        内容 = await asyncio.wait_for(读取(), timeout=10)
        结果 = json.loads(内容.decode("utf-8")) if 内容 is not None else None
        码 = 结果.get("retcode", 结果.get("code")) if isinstance(结果, dict) else None
        return type(码) is int and 码 == -5503007 or isinstance(码, str) and 码 == "-5503007"
    except asyncio.CancelledError:
        raise
    except (aiohttp.ClientError, OSError, UnicodeError, ValueError, asyncio.TimeoutError):
        return False


async def _写文件块(文件: Any, 块: Any) -> None:
    写入 = asyncio.create_task(asyncio.to_thread(文件.write, 块))
    try:
        await asyncio.shield(写入)
    except asyncio.CancelledError:
        await 写入
        raise


async def _接管缓存文件(参数: dict[str, Any], 路径: Path) -> Path:
    """待确认文件放入专属子目录，普通临时缓存清理不删除这些原件。"""
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
    保存目录 = 文件缓存.临时缓存目录 / "图床待保存"
    await asyncio.to_thread(保存目录.mkdir, parents=True, exist_ok=True)
    if 路径.parent.resolve() == 保存目录.resolve():
        文件缓存.标记临时缓存正在使用(路径)
        return 路径
    后缀 = 路径.suffix if re.fullmatch(r"\.[A-Za-z0-9]{1,12}", 路径.suffix) else ".bin"
    目标 = 保存目录 / (uuid4().hex + 后缀)
    移动 = asyncio.create_task(asyncio.to_thread(os.replace, 路径, 目标))
    已取消 = False
    try:
        await asyncio.shield(移动)
    except asyncio.CancelledError:
        await 移动
        已取消 = True
    参数.setdefault("local", {}).update(path=str(目标), owned=True)
    文件缓存.标记临时缓存正在使用(目标)
    文件缓存.解除临时缓存占用(路径)
    if 已取消:
        raise asyncio.CancelledError
    return 目标


async def _下载来源(地址: str, 路径: Path, *, 允许公网: bool = False) -> tuple[int, str]:
    try:
        return await _下载已验证来源(地址, 路径, 允许公网=允许公网)
    except asyncio.CancelledError:
        raise
    except 图床归档错误:
        raise
    except aiohttp.ClientSSLError:
        raise 图床归档错误("source_tls_error") from None
    except (aiohttp.ClientError, OSError, asyncio.TimeoutError):
        raise 图床归档错误("source_request") from None


async def _下载已验证来源(地址: str, 路径: Path, *, 允许公网: bool = False) -> tuple[int, str]:
    解析器 = _公网解析器()
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, connect=20, sock_read=90),
                                         connector=aiohttp.TCPConnector(limit=0, resolver=解析器, use_dns_cache=False),
                                         cookie_jar=aiohttp.DummyCookieJar(), trust_env=False) as 会话:
            return await _下载会话来源(会话, 地址, 路径, 允许公网=允许公网)
    finally:
        await 解析器.close()


async def _下载会话来源(会话: Any, 地址: str, 路径: Path, *, 允许公网: bool = False) -> tuple[int, str]:
    for 跳转 in range(5):
        地址 = await _校验下载地址(地址, 允许公网=允许公网)
        响应 = await 会话.get(地址, allow_redirects=False, headers={"User-Agent": "Mozilla/5.0"})
        try:
            if 响应.status in {301, 302, 303, 307, 308}:
                位置 = 响应.headers.get("Location", "")
                if not 位置 or 跳转 == 4:
                    raise 图床归档错误("source_redirect_invalid")
                地址 = urljoin(地址, 位置)
                continue
            if 响应.status != 200:
                过期 = await _源已过期(响应)
                raise 图床归档错误("source_expired" if 过期 else "source_http", 响应.status)
            总长度 = 响应.content_length
            已读 = 0
            with 路径.open("wb") as 文件:
                async for 块 in 响应.content.iter_chunked(65536):
                    已读 += len(块)
                    await _写文件块(文件, 块)
            if 已读 <= 0 or 总长度 is not None and 已读 != 总长度:
                raise 图床归档错误("source_incomplete", 响应.status)
            return 已读, str(响应.headers.get("Content-Type") or "application/octet-stream").split(";", 1)[0]
        finally:
            响应.release()
    raise 图床归档错误("source_redirect_invalid")


async def _准备本地文件(参数: dict[str, Any]) -> Path:
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
    _本地来源去旧大小标记(参数)
    已有 = 参数.get("archive")
    本地 = 参数.get("local")
    if isinstance(本地, dict) and 本地.get("complete") is False:
        if 本地.get("remote") is True:
            本地 = None
        else:
            raise 图床归档错误("source_incomplete")
    if not isinstance(本地, dict) and isinstance(已有, dict) and 已有.get("local_complete") is True:
        路径 = _安全缓存路径(已有.get("local_path"))
        if 路径 is not None and await asyncio.to_thread(路径.is_file):
            本地 = 参数["local"] = {"path": str(路径), "owned": True}
    if isinstance(本地, dict):
        原路径 = Path(本地["path"]) if 本地.get("path") else None
        if 原路径 is not None:
            大小 = (await asyncio.to_thread(原路径.stat)).st_size
            if 大小 <= 0:
                raise 图床归档错误("source_data_invalid")
            安全路径 = _安全缓存路径(原路径)
            if 本地.get("owned") is True and 安全路径 is not None and 本地.get("complete", True):
                文件缓存.标记临时缓存正在使用(安全路径)
                return await _接管缓存文件(参数, 安全路径)
        else:
            数据 = 本地.get("data")
            if not isinstance(数据, (bytes, bytearray, memoryview)) or not 数据:
                raise 图床归档错误("source_data_invalid")
        新路径 = 文件缓存.创建临时缓存文件("mantou-imgbed-media-", ".bin")
        文件缓存.标记临时缓存正在使用(新路径)
        参数["local"] = {**本地, "path": str(新路径), "owned": True, "complete": False}
        参数["local"].pop("data", None)
        if 原路径 is not None:
            复制 = asyncio.create_task(asyncio.to_thread(shutil.copyfile, 原路径, 新路径))
            try:
                await asyncio.shield(复制)
            except asyncio.CancelledError:
                await 复制
                raise
        else:
            with 新路径.open("wb") as 文件:
                视图 = memoryview(数据)
                for 起点 in range(0, len(视图), 65536):
                    await _写文件块(文件, 视图[起点:起点 + 65536])
        参数["local"]["complete"] = True
        return await _接管缓存文件(参数, 新路径)
    地址 = _源地址(参数["item"])
    if not 地址.startswith("https://"):
        raise 图床归档错误("source_waiting")
    路径 = _安全缓存路径(已有.get("local_path")) if isinstance(已有, dict) else None
    if 路径 is None:
        路径 = 文件缓存.创建临时缓存文件("mantou-imgbed-media-", ".bin")
    文件缓存.标记临时缓存正在使用(路径)
    参数["local"] = {"path": str(路径), "owned": True, "complete": False, "remote": True}
    路径 = await _接管缓存文件(参数, 路径)
    await _保存状态(参数, _新状态(参数, "downloading", local_path=str(路径), local_complete=False))
    参数["source_attempt"] = 地址
    大小, MIME = await _下载来源(地址, 路径, 允许公网=参数["record"].get("is_self") is True)
    参数["local_complete"] = True
    参数["local"]["complete"] = True
    参数["local"]["content_type"] = MIME
    await _保存状态(参数, _新状态(参数, "downloaded", local_path=str(路径), local_complete=True, size=大小, content_type=MIME))
    return 路径


async def _等待图床令牌(参数: dict[str, Any], 已存: Any, **字段: Any) -> None:
    """缺配置时只登记一次。保存令牌或重载时恢复，不为每个附件反复读写数据库。"""
    global _已提示待配置
    等待 = _新状态(参数, "waiting_token", error_stage="not_configured", **字段)
    if 已存 != 等待:
        await _保存状态(参数, 等待)
    参数["registered"] = True
    # 保存配置的通知可能早于上面这次写库完成，登记后复查，避免漏掉唤醒。
    if 参数.get("confirmed_result") or _配置令牌(参数):
        参数.pop("terminal", None)
        参数["retry_at"] = 0.0
        return
    参数["terminal"] = True
    参数["last_error"] = "not_configured"
    if not _已提示待配置:
        _已提示待配置 = True
        logger.info("自建图床待配置，媒体已登记。请在「机器人 → 图床与教程」保存共用 API Token")


async def _执行归档(参数: dict[str, Any]) -> None:
    from 功能文件.管理功能.基础功能.媒体归档 import 自建图床
    已存 = await _读取状态(参数)
    if isinstance(已存, dict):
        参数["archive"] = 已存
    归档 = 参数.get("archive")
    已解除提交前拒绝 = _解除旧提交前拒绝(参数)
    if _旧提交前拒绝可恢复(参数.get("pending_state")) and not 已解除提交前拒绝 and isinstance(归档, dict):
        # 较新的已提交/已确认状态优先于旧提交前失败回填，不回退其进度。
        参数.pop("pending_state", None)
        if 参数.get("terminal") and not 参数.get("confirmed_result"):
            if 归档.get("status") in {"stored", "saved"} and _图床地址(归档.get("url")):
                参数["done"] = True
            return
    if isinstance(参数.get("pending_state"), dict):
        await _保存状态(参数, 参数["pending_state"])
        参数.pop("pending_state", None)
        if 参数.get("terminal"):
            return
        归档 = 参数.get("archive")
    已完成 = _已完成进度结果(归档.get("progress")) if isinstance(归档, dict) else None
    if 已完成:
        参数["confirmed_result"] = 已完成
    if isinstance(归档, dict) and 归档.get("status") in {"stored", "saved"} and _图床地址(归档.get("url")):
        参数["done"] = True
        return
    if _提交未知(归档) and not 参数.get("confirmed_result"):
        参数["terminal"] = True
        return
    if _旧提交前拒绝仍需保护(归档) and not 参数.get("confirmed_result"):
        参数["terminal"] = True
        return
    if (_原地址已过期(归档, 参数["item"]) and not 参数.get("confirmed_result")
            and (not 参数.get("local") or 参数["local"].get("complete") is False) and not 归档.get("local_complete")):
        参数["terminal"] = True
        return
    if not 参数.get("confirmed_result"):
        Token = _配置令牌(参数)
        if not Token:
            await _等待图床令牌(参数, 已存)
            return
        路径 = await _准备本地文件(参数)
        本地 = 参数.get("local") or {}
        项目 = 参数["item"]
        签名MIME = await asyncio.to_thread(_媒体签名MIME, 路径)
        声明MIME = str(本地.get("content_type") or 项目.get("content_type") or 项目.get("mime_type") or "").split(";", 1)[0].strip().lower()
        识别MIME = 签名MIME or 声明MIME
        if 识别MIME:
            本地["detected_content_type"] = 签名MIME
            本地["content_type"] = 识别MIME
        种类 = _种类({**项目, **本地})
        参数["_resolved_media_kind"] = 种类
        来源名 = 本地.get("original_name") or 本地.get("name") or 项目.get("name") or 项目.get("filename")
        原名 = _媒体文件名(来源名, 识别MIME)
        当前进度 = 归档.get("progress") if isinstance(归档, dict) else None
        if isinstance(当前进度, dict) and (签名MIME == "audio/aac" or 识别MIME == "video/ogg"):
            # 旧版准备上传时 AAC 被当作 MP3，Ogg 视频没有扩展名映射。
            旧名 = _媒体文件名(来源名, "audio/mpeg" if 签名MIME == "audio/aac" else "")
            if 当前进度.get("original_name") == 旧名:
                原名 = 旧名
        if not 当前进度:
            原名 = 自建图床.归档上传文件名(原名)
        本地["original_name"] = 原名
        await _保存状态(参数, _新状态(参数, "downloaded", local_path=str(路径), local_complete=True,
                                         media_kind=种类, content_type=识别MIME or "application/octet-stream"))
        async def 提交前(进度: Any = None) -> None:
            旧进度 = (参数.get("archive") or {}).get("progress")
            值 = {**(旧进度 if isinstance(旧进度, dict) else {}), **(进度 if isinstance(进度, dict) else {})}
            干净进度 = _清理进度(值)
            干净进度.update(submitted=True, confirmed=False)
            await _保存状态(参数, _新状态(参数, "uploading", progress=干净进度, local_path=str(路径), local_complete=True))
        async def 保存进度(进度: Any) -> None:
            if not isinstance(进度, dict):
                raise 图床归档错误("progress_invalid")
            干净进度 = _清理进度(进度)
            await _保存状态(参数, _新状态(参数, "uploading", progress=干净进度, local_path=str(路径), local_complete=True))
        结果 = await 自建图床.上传文件(
            路径, Token, 文件名=原名, 媒体种类=种类, 签名MIME=签名MIME,
            提交前=提交前, 进度回调=保存进度, 进度=copy.deepcopy(当前进度) if isinstance(当前进度, dict) else None,
        )
        if not isinstance(结果, dict) or not _图床地址(结果.get("url")):
            raise 图床归档错误("upload_result_invalid")
        参数["confirmed_result"] = 结果
    结果 = 参数["confirmed_result"]
    字段 = ("url", "size", "sha256", "content_type", "original_name", "media_kind", "uploaded_at")
    新归档 = {键: copy.deepcopy(结果[键]) for 键 in 字段 if 键 in 结果}
    新归档.update(status="stored", media_kind=结果.get("media_kind") or _种类(参数["item"]))
    if not _图床地址(新归档.get("url")):
        raise 图床归档错误("upload_result_invalid")
    await _保存状态(参数, 新归档)
    参数["done"] = True


async def _处理任务(键: tuple[Any, ...], 参数: dict[str, Any]) -> None:
    from 功能文件.管理功能.基础功能.插件运行 import 机器人作用域
    落库代次 = int(参数.get("message_commit_generation") or 0)
    try:
        _, 当前数据库键 = _配置快照(参数["config_source"], 参数["appid"])
        if 当前数据库键 != 参数["database_key"]:
            参数["terminal"] = True
            return
        with 机器人作用域.绑定机器人作用域(参数["appid"]):
            await _执行归档(参数)
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        阶段 = getattr(异常, "stage", "archive")
        归档 = 参数.get("archive")
        if 阶段 == "message_waiting" and not _提交未知(归档) and not _提交未知(参数.get("pending_state")):
            _等待消息落库(参数, 落库代次)
            return
        if (str(阶段).startswith("source_") and 参数.get("source_attempt")
                and 参数["source_attempt"] != _源地址(参数["item"]) and not _提交未知(归档)):
            参数.pop("terminal", None)
            参数.pop("source_failures", None)
            参数["retry_at"] = 0.0
            return
        已确认进度 = None
        try:
            错误进度 = _清理进度(getattr(异常, "progress", None))
            if 错误进度:
                已完成 = _已完成进度结果(错误进度)
                if 已完成:
                    参数["confirmed_result"] = 已完成
                if 错误进度.get("submitted") is False and 错误进度.get("confirmed") is True:
                    已确认进度 = 错误进度
        except 图床归档错误:
            pass
        if 已确认进度 is not None:
            参数["pending_state"] = _新状态(参数, "saving" if 参数.get("confirmed_result") else "uploading", progress=已确认进度)
            参数.pop("terminal", None)
            try:
                await _保存状态(参数, 参数["pending_state"])
                参数.pop("pending_state", None)
            except 图床归档错误:
                pass
        elif _提交未知(归档) and not 参数.get("confirmed_result"):
            参数["terminal"] = True
        elif 阶段 == "source_waiting":
            参数["terminal"] = True
        elif 阶段 in {"source_expired", "source_url_invalid", "source_host_not_public", "source_tls_error"}:
            参数["terminal"] = True
        elif str(阶段).startswith("source_"):
            参数["source_failures"] = int(参数.get("source_failures", 0)) + 1
            参数["terminal"] = 参数["source_failures"] >= 3
        elif 阶段 not in {"state_unavailable", "state_conflict", "message_missing", "message_waiting"}:
            参数["terminal"] = True
        if 已确认进度 is None and 阶段 not in {"state_unavailable", "state_conflict", "message_missing", "message_waiting"}:
            状态 = "unknown" if _提交未知(归档) else ("waiting_source" if 阶段 == "source_waiting" else "failed")
            参数["pending_state"] = _新状态(参数, 状态, error_stage=str(阶段))
            本地 = 参数.get("local") or {}
            if (阶段 == "source_expired" and 状态 == "failed" and 本地.get("remote") is True
                    and 本地.get("complete") is False and 本地.get("owned") is True
                    and 本地.get("path") == 参数["pending_state"].get("local_path")
                    and not 参数["pending_state"].get("progress") and not 参数["pending_state"].get("local_complete")):
                # QQ 明确拒绝下载，无已完成原件。释放本次远端下载占用的空文件。
                参数["pending_state"].pop("local_path", None)
                _释放本地描述(参数.pop("local"))
            try:
                await _保存状态(参数, 参数["pending_state"])
                参数.pop("pending_state", None)
            except 图床归档错误:
                参数["retry_at"] = asyncio.get_running_loop().time() + 30.0
        if not 参数.get("terminal"):
            参数["retry_at"] = asyncio.get_running_loop().time() + 30.0
        if 阶段 == "source_expired" and 参数.get("last_error") != 阶段 and not 参数.get("pending_state"):
            _统计过期来源()
            参数["last_error"] = 阶段
            if (参数.get("terminal") and not 参数.get("local") and not 参数.get("confirmed_result")
                    and _原地址已过期(参数.get("archive"), 参数["item"])
                    and not 参数["archive"].get("progress") and not _提交未知(参数["archive"])):
                _待归档.pop(键, None)
        elif 参数.get("last_error") != 阶段:
            详情 = _存储错误字段(异常)
            上传详情 = _上传错误字段(异常)
            logger.warning(
                "自建图床媒体保存失败：阶段=%s，上传操作=%s，请求阶段=%s，数据库操作=%s，数据库阶段=%s，分类=%s，MySQL错误码=%s，根错误类型=%s，媒体序号=%s，HTTP状态=%s，错误类型=%s",
                阶段, 上传详情["operation"] or "none", 上传详情["stage"] or "none",
                详情["operation"] or "none", 详情["storage_stage"], 上传详情["category"] or 详情["category"],
                详情["mysql_code"] if 详情["mysql_code"] is not None else "none", 上传详情["source_error_type"] or 详情["source_error_type"],
                参数["index"], getattr(异常, "status", None) or "none", type(异常).__name__,
            )
            参数["last_error"] = 阶段
    finally:
        if 参数.get("done") or 参数.get("gone"):
            _释放本地描述(参数.get("local"))
            _待归档.pop(键, None)


async def _登记单项(键: tuple[Any, ...], 参数: dict[str, Any]) -> None:
    """先独立落待保存状态；大文件不阻塞后续元数据登记。"""
    from 功能文件.管理功能.基础功能.插件运行 import 机器人作用域
    落库代次 = int(参数.get("message_commit_generation") or 0)
    try:
        with 机器人作用域.绑定机器人作用域(参数["appid"]):
            已有 = await _读取状态(参数)
            if isinstance(已有, dict):
                参数["archive"] = 已有
            归档 = 参数.get("archive")
            _解除旧提交前拒绝(参数)
            已完成 = _已完成进度结果(归档.get("progress")) if isinstance(归档, dict) else None
            if 已完成:
                参数["confirmed_result"] = 已完成
            if isinstance(归档, dict) and 归档.get("status") in {"saved", "stored"} and _图床地址(归档.get("url")):
                参数["done"] = True
                return
            if 参数.get("confirmed_result"):
                # 完成进度恢复后仍需接管已完整的专属原件，保存成功时才能释放。
                # 显式传入的本地描述保留其 owned 属性，不接管用户原路径。
                if (isinstance(归档, dict) and 归档.get("local_complete") is True
                        and not isinstance(参数.get("local"), dict)):
                    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
                    路径 = _安全缓存路径(归档.get("local_path"))
                    专属目录 = (文件缓存.临时缓存目录 / "图床待保存").resolve()
                    if (路径 is not None and 路径.parent == 专属目录
                            and await asyncio.to_thread(路径.is_file)):
                        文件缓存.标记临时缓存正在使用(路径)
                        参数["local"] = {"path": str(路径), "owned": True, "complete": True}
                参数["registered"] = True
                return
            if isinstance(归档, dict):
                路径 = _安全缓存路径(归档.get("local_path"))
                if 路径 is not None and await asyncio.to_thread(路径.is_file):
                    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
                    文件缓存.标记临时缓存正在使用(路径)
                    参数.setdefault("local", {"path": str(路径), "owned": True,
                                               "complete": 归档.get("local_complete") is True,
                                               "remote": 归档.get("local_complete") is not True})
            if _提交未知(归档) and not 参数.get("confirmed_result"):
                参数["terminal"] = True
                参数["registered"] = True
                return
            if _旧提交前拒绝仍需保护(归档):
                参数["terminal"] = True
                参数["registered"] = True
                return
            if (_原地址已过期(归档, 参数["item"]) and not 参数.get("confirmed_result")
                    and (not 参数.get("local") or 参数["local"].get("complete") is False)):
                参数["terminal"] = True
                参数["registered"] = True
                return
            字段 = {}
            _本地来源去旧大小标记(参数)
            if isinstance(参数.get("local"), dict) and 参数["local"].get("complete", True):
                路径 = await _准备本地文件(参数)
                字段.update(local_path=str(路径), local_complete=True)
            状态 = "queued" if _源地址(参数["item"]).startswith("https://") or 参数.get("local") or 参数.get("confirmed_result") else "waiting_source"
            if 状态 == "queued" and not 参数.get("confirmed_result") and not _配置令牌(参数):
                await _等待图床令牌(参数, 已有, **字段)
                return
            await _保存状态(参数, _新状态(参数, 状态, **字段))
            参数["registered"] = True
            if 状态 == "waiting_source":
                参数["terminal"] = True
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        if 参数.get("gone"):
            return
        阶段 = getattr(异常, "stage", "state_unavailable")
        if 阶段 == "message_waiting" and not _提交未知(参数.get("archive")) and not _提交未知(参数.get("pending_state")):
            _等待消息落库(参数, 落库代次)
            return
        参数["retry_at"] = asyncio.get_running_loop().time() + 30.0
        if 参数.get("last_error") != 阶段:
            详情 = _存储错误字段(异常)
            logger.warning(
                "自建图床待保存登记失败：阶段=%s，数据库操作=%s，数据库阶段=%s，分类=%s，MySQL错误码=%s，根错误类型=%s，媒体序号=%s，错误类型=%s",
                阶段, 详情["operation"] or "none", 详情["storage_stage"], 详情["category"],
                详情["mysql_code"] if 详情["mysql_code"] is not None else "none",
                详情["source_error_type"], 参数["index"], type(异常).__name__,
            )
            参数["last_error"] = 阶段
    finally:
        if 参数.get("done") or 参数.get("gone"):
            _释放本地描述(参数.get("local"))
            _待归档.pop(键, None)


def _单项完成(键: tuple[Any, ...], 参数: dict[str, Any], 字段: str, 任务: asyncio.Task[Any]) -> None:
    _登记任务.discard(任务)
    _归档任务.discard(任务)
    if not 任务.cancelled():
        任务.exception()
    # 协程首次执行前也可能被取消，此时不会进入协程的 finally。
    if 参数.get(字段) is 任务:
        参数.pop(字段)
        _调度单项(键, 参数)


def _调度单项(键: tuple[Any, ...], 参数: dict[str, Any]) -> None:
    """入队、登记完成和到期重试只推进对应附件，不反复遍历历史积压。"""
    if not _接收开启 or _停止中 or _待归档.get(键) is not 参数:
        return
    定时器 = _重试定时器.pop(键, None)
    if 定时器 is not None:
        定时器.cancel()
    for 字段 in ("task", "register_task"):
        旧任务 = 参数.get(字段)
        if isinstance(旧任务, asyncio.Task):
            if not 旧任务.done():
                return
            # 兼容旧版在开始执行前就取消、未清理句柄的任务。
            参数.pop(字段)
    if 参数.get("terminal") and not 参数.get("pending_state"):
        归档 = 参数.get("archive")
        if (参数.get("registered") and not 参数.get("local") and not 参数.get("confirmed_result")
                and _仅远端等待(归档)):
            if 归档["status"] == "waiting_token" and 参数.get("last_error") == "not_configured":
                _令牌待恢复库.add(参数["database_key"])
                _待归档.pop(键, None)
            elif 归档["status"] == "waiting_source" and not _源地址(参数["item"]).startswith("https://"):
                _待归档.pop(键, None)
        return
    循环 = asyncio.get_running_loop()
    截止 = float(参数.get("retry_at") or 0)
    if 截止 > 循环.time():
        _重试定时器[键] = 循环.call_at(截止, _调度单项, 键, 参数)
        return
    if 参数.get("registered"):
        字段 = "task"
        任务 = asyncio.create_task(_处理任务(键, 参数), name="自建图床媒体保存")
        _归档任务.add(任务)
    else:
        字段 = "register_task"
        任务 = asyncio.create_task(_登记单项(键, 参数), name="自建图床待保存登记")
        _登记任务.add(任务)
    参数[字段] = 任务
    任务.add_done_callback(partial(_单项完成, 键, 参数, 字段))


def 启动媒体归档任务(配置: Any, *, 网页就绪: asyncio.Event | None = None) -> None:
    global _接收开启, _停止中, _恢复任务
    _停止中 = False
    _接收开启 = True
    if _恢复任务 is None or _恢复任务.done():
        _恢复任务 = asyncio.create_task(_恢复待处理任务(配置, 网页就绪), name="自建图床任务恢复")


async def _恢复待处理任务(配置: Any, 网页就绪: asyncio.Event | None = None) -> None:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录, 消息记录存储
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库
    # 新消息已能接收。等网页启动流程返回，再让存量任务和缓存扫描参与调度。
    if 网页就绪 is not None:
        await 网页就绪.wait()
    if not 运行状态数据库.已配置运行状态数据库(配置):
        return
    try:
        快照 = 消息记录存储.获取数据库配置快照(配置)
    except 运行状态数据库.数据库连接错误:
        logger.warning("自建图床任务恢复失败：阶段=state_restore，数据库阶段=config，分类=configuration")
        return
    数据库键 = _数据库快照键(快照)
    for 序号, (键, 参数) in enumerate(list(_待归档.items()), 1):
        if not _接收开启 or _停止中:
            return
        if 序号 % 32 == 0:
            await asyncio.sleep(0)
        if (_待归档.get(键) is not 参数 or 参数.get("database_key") != 数据库键
                or 参数.get("appid") != 键[1] or 键 != _任务键(参数["record"], 数据库键, 参数["index"])):
            continue
        if 键 in _重试定时器 or any(
            isinstance(任务, asyncio.Task) and not 任务.done()
            for 任务 in (参数.get("task"), 参数.get("register_task"))
        ):
            continue
        参数["config_source"] = 配置
        _解除旧提交前拒绝(参数)
        if (参数.get("last_error") in {"not_configured", "state_unavailable", "state_conflict", "message_waiting"}
                and not _提交未知(参数.get("archive")) and not _提交未知(参数.get("pending_state"))):
            参数.pop("terminal", None)
            参数["retry_at"] = 0.0
        _调度单项(键, 参数)

    已扫描 = {}
    序号 = 0
    for 会话表 in (getattr(消息记录, "作用域消息缓存", {}), getattr(消息记录, "消息缓存", {})):
        for 会话 in list(会话表.values()) if isinstance(会话表, dict) else []:
            if not isinstance(会话, dict):
                continue
            for 记录 in list(会话.get("messages") or []):
                序号 += 1
                if 序号 % 32 == 0:
                    await asyncio.sleep(0)
                if not _接收开启 or _停止中:
                    return
                if not isinstance(记录, dict) or id(记录) in 已扫描:
                    continue
                媒体 = 记录.get("media")
                归档 = 媒体.get("_imgbed_archives") if isinstance(媒体, dict) else None
                if isinstance(归档, dict) and 归档:
                    # 只保留含归档的记录，防止跨调度轮次时已淘汰记录的 id 被复用。
                    已扫描[id(记录)] = 记录
                    安排归档消息媒体(配置, 记录, 恢复数据库键=数据库键)
    del 已扫描
    await _分页恢复附件(配置, 快照, 数据库键)


async def _恢复等待令牌附件(配置: Any, 快照: dict[str, Any], 数据库键: str) -> None:
    try:
        _令牌待恢复库.discard(数据库键)
        await _分页恢复附件(配置, 快照, 数据库键, 仅等待令牌=True)
    except asyncio.CancelledError:
        _令牌待恢复库.add(数据库键)
        raise
    finally:
        _令牌恢复任务.pop(数据库键, None)


async def _分页恢复附件(配置: Any, 快照: dict[str, Any], 数据库键: str, *, 仅等待令牌: bool = False) -> None:
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    游标 = 0
    while _接收开启 and not _停止中:
        try:
            if 仅等待令牌:
                from 功能文件.管理功能.基础功能.消息管理 import 消息记录存储
                if _数据库快照键(消息记录存储.获取数据库配置快照(配置)) != 数据库键:
                    _令牌待恢复库.add(数据库键)
                    return
            批次 = await 消息记录.列出待处理图床消息(after_id=游标, limit=200, 数据库快照=快照)
            if not isinstance(批次, dict):
                raise 图床归档错误("state_unavailable")
            for 序号, 记录 in enumerate(批次.get("records") or [], 1):
                if 序号 % 32 == 0:
                    await asyncio.sleep(0)
                if not _接收开启 or _停止中:
                    return
                if isinstance(记录, dict):
                    安排归档消息媒体(配置, 记录, 恢复数据库键=数据库键, 仅等待令牌=仅等待令牌)
            if not 批次.get("has_more"):
                return
            下一个 = 批次.get("next_id")
            if not isinstance(下一个, int) or isinstance(下一个, bool) or 下一个 <= 游标:
                raise 图床归档错误("state_cursor_invalid")
            游标 = 下一个
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            raise
        except Exception as 异常:
            详情 = _存储错误字段(异常, "restore")
            logger.warning(
                "自建图床任务恢复失败：阶段=state_restore，数据库操作=%s，数据库阶段=%s，分类=%s，MySQL错误码=%s，根错误类型=%s，错误类型=%s",
                详情["operation"], 详情["storage_stage"], 详情["category"],
                详情["mysql_code"] if 详情["mysql_code"] is not None else "none",
                详情["source_error_type"], type(异常).__name__,
            )
            await asyncio.sleep(30)


async def 停止媒体归档任务() -> None:
    global _接收开启, _停止中
    _接收开启 = False
    _停止中 = True
    for 定时器 in _重试定时器.values():
        定时器.cancel()
    _重试定时器.clear()
    任务列表 = list(_归档任务 | _登记任务 | set(_令牌恢复任务.values()))
    if isinstance(_恢复任务, asyncio.Task) and not _恢复任务.done():
        任务列表.append(_恢复任务)
    for 任务 in 任务列表:
        任务.cancel()
    if 任务列表:
        await asyncio.gather(*任务列表, return_exceptions=True)
    _令牌恢复任务.clear()
    _归档任务.clear()
    _登记任务.clear()
    _输出过期汇总()
