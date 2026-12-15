"""起点中文网（App 协议）客户端与下载入口。

复用疯狂追书小说的异步调度、进度回调与文件生成流程。本模块只负责
起点自身的协议细节：

* QDInfo / QDSign 请求头构造
* 整本批量内容接口 ``getcontentbatch``（一次请求取全部章节，返回单个 ZIP）
* 分层解密：3DES 一次层 + FOCK 变体 A 层
* 容器尾部解析（容忍 1KiB 块填充与图文混排多段 JSON）

与其它书源一致，本客户端不修改任何全局会话或跨平台参数。
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import io
import json
import logging
import os
import re
import secrets
import struct
import time
import zipfile
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from email.utils import parsedate_to_datetime
from weakref import WeakValueDictionary
from typing import Any, AsyncIterator, Callable, Mapping, Sequence
from urllib.parse import SplitResult, parse_qsl, quote, urlencode, urljoin, urlsplit

try:
    from astrbot.api import logger
except ImportError:  # pragma: no cover - 允许脱离 AstrBot 单独运行
    logger = logging.getLogger(__name__)

try:
    from Crypto.Cipher import AES, DES, DES3
    from Crypto.Util.Padding import pad, unpad
except ImportError as exc:  # pragma: no cover
    raise ImportError("起点书源需要 pycryptodome：pip install pycryptodome") from exc

from 功能文件.管理功能.小说功能.小说 import 疯狂追书小说
from 功能文件.管理功能.小说功能.小说 import 番茄小说
from 功能文件.管理功能.网盘功能 import 交付计时
from 功能文件.管理功能.小说功能.功能.文本处理 import 提取小说分享链接, 格式化小说字数
from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
    安全整数,
    已配置运行状态数据库,
    获取数据库配置,
    读取运行状态值,
    比较并更新运行状态值,
)
from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取当前机器人AppID

FkzsError = 疯狂追书小说.FkzsError
提取疯狂追书书籍编号 = 疯狂追书小说.提取疯狂追书书籍编号
生成番茄小说文件内容 = 番茄小说.生成番茄小说文件内容


# --------------------------------------------------------------------------
# 协议常量
# --------------------------------------------------------------------------

# 网关域名。实测同一 1000 章 POST 反复对比：
#   druidv6.if.qidian.com 1.83~1.89s
#   h5.if.qidian.com      1.35~1.63s   ← 快约 20%
# 两个域名响应体完全一致（35003B、Result=0），h5 可用且更快。
GATEWAY = "https://h5.if.qidian.com"

# 整本内容批量接口；一次传入全部章号，服务端返回单个 ZIP。
BATCH_CONTENT_PATH = "/argus/newapi/v2/bookcontent/getcontentbatch"
# 内容密钥池接口。
CONTENT_KEY_PATH = "/argus/api/v4/bookcontent/getkey"
# 目录接口。
TOC_PATH = "/argus/api/v3/chapterlist/chapterlist"
# 书籍详情。
BOOK_DETAIL_PATH = "/argus/api/v3/bookdetail/get"
# 搜索。
SEARCH_PATH = "/argus/api/v3/booksearch/searchbooks"
# 已购章节列表（用于精确判断授权边界）。
BOUGHT_LIST_PATH = "/argus/api/v2/subscription/getboughtchapterlist"

# FOCK 头部派生用的固定盐。
FOCK_EXTRA = b"TAOO8ZUCX129QZU5"
# FOCK 变体：magic → (名称, 尾部字节数)。
# 服务端按请求随机轮换（实测连续 12 次批次请求里 11 次 A、1 次 D），
# 必须全部实现，否则整本里会随机出现不可解章节。
#
# 2026-12-14 用真实账号的批次响应实测修正：
#   ``21132184`` 是既有资料未记录的 magic，算法为 ``AES(d3, DES(d3[:8], body))``，
#   尾部 8 字节（命名 D）。已用真实 DownloadUrl 解出合法 COS 地址逐字节验证。
#   变体 C 的公式（``DES(AES(body)[:-8])``）在真实响应里尚未观测到，保留实现。
FOCK_VARIANTS = {
    b"21123123": ("B", 16),
    b"34941028": ("A", 8),
    b"31932881": ("C", 0),
    b"21132184": ("D", 8),
}
# 第一层 3DES 密钥派生盐（uid + qid + cid + 本串）。
_固定密钥盐 = "2EEE1433A152E84B3756301D8FA3E69A"

# 容器：尾部允许的最大 JSON 段数（图文混排章节会超过 3 段）。
_MAX_TRAILER_FIELDS = 64
# 单次响应上限。整本一次请求时 ZIP 会很大：实测 3386 章约 48MB，原先 32MB
# 上限直接判 response_too_large、整批丢章。放到 256MB 覆盖 2 万章级整本。
_MAX_CACHE_BYTES = 256 * 1024 * 1024

# 相邻两次请求之间的最小间隔。App（pure_python/qidian_app.py 第 297/307/394 行）
# 用 ``delay=max(1.0, delay)`` 强制每个请求之间至少等 1 秒，这是它不被风控的
# 关键手段之一；这里对齐成同一数值。
整本请求间隔秒 = 1.0

# 公告/短章的字数上限：低于此值的章视为作者公告、说明、请假条这类非正文。
# 实测（《玄鉴仙族》1035420986）短章 6~1655 字共 64 个，正文从 1780 字起，
# 取 1700 作为分界：既不误伤最短的正文（1780 字），又能圈住全部短章。
_公告章字数上限 = 1700
# 短篇章数阈值：全书章数少于此值时，不做「未就绪章」判断。
# 短篇（1~2 章、几千字）的末章必然「最新 + 短章」，但它就是正文，不能跳过。
# 实测《一章完》1047396710（1 章 5279 字）、《一章为你，一心为你》1049871776
# （2 章 904/1125 字）都能正常下载，属于起点「短篇」形态。
_短篇章数阈值 = 5

# 协议固定密钥：与 App 7.9.484 观测值一致，用于 QDInfo / QDSign 的 3DES。
_信息KEY = b"0821CAAD409B84020821CAAD"
_签名KEY = b"{1dYgqE)h9,R)hKqEcv4]k[h"
_签名IV = bytes.fromhex("47b4c2b3a4e8bb65")
# APK 签名证书 MD5，参与 QDSign 明文第 9 段。
_证书MD5 = "f189adc92b816b3e9da29ea304d4a7e4"
_pad = pad

# --------------------------------------------------------------------------
# 扫码登录（阅文 SDK）
# --------------------------------------------------------------------------
# 起点 App 的扫码登录走阅文统一登录 SDK，与 App 内正文接口是两个不同的
# 签名体系：
#   * App 接口：QDInfo / QDSign（见上面的 _qd_info / _签名）
#   * 登录 SDK：单个 signature 表单字段，3DES-CBC 加密 ``imei|qimei|ts|qimei36``
# 两者密钥与 IV 都不同，不能混用。
_登录HOST = "https://ptlogin.yuewen.com"
_登录二维码路径 = "/sdkv2/scanQRCode"
_登录轮询路径 = "/sdkv2/scanQRCodeLogin"
_登录KEY = b"sewxf03hhz3ew9qcCXMHiDMk"
_登录IV = b"sh331nt1"
# SDK 固定公共参数：与 App 7.9.484 抓包一致，缺任一项会被判非法客户端。
_登录公共参数 = {
    "appid": "12",
    "areaid": "30",
    "source": "10000421",
    "version": "2016",
    "osversion": "Android15_7.9.484_2016",
    "devicename": "PGBM10",
    "devicetype": "PGBM10",
    "sdkversion": "401",
    "auto": "1",
    "autotime": "30",
    "ticket": "0",
    "returnurl": "http://www.qidian.com",
    "referer": "http://android.qidian.com",
    "format": "json",
}


class 起点错误(FkzsError):
    """起点协议错误，沿用统一的可重试语义。

    ``reason`` 用于日志与分支判断，``retryable`` 决定调度层是否重排该章。
    """

    def __init__(self, reason: str, *, retryable: bool = False,
                 retry_after: float = 0.0, **detail: Any) -> None:
        super().__init__(reason)
        self.reason = reason
        self.retryable = retryable
        self.retry_after = retry_after
        self.detail = detail

    def __str__(self) -> str:
        if not self.detail:
            return self.reason
        extra = ", ".join(f"{k}={v}" for k, v in self.detail.items())
        return f"{self.reason} ({extra})"


# --------------------------------------------------------------------------
# 容器解析
# --------------------------------------------------------------------------

@dataclass(slots=True)
class 起点接口错误(RuntimeError):
    """账号类操作的结构化错误，与下载链路的 起点错误 区分开。"""

    def __init__(self, category: str, status: Any = None, code: Any = None) -> None:
        super().__init__(category)
        self.category = category
        self.http_status = status if type(status) is int else None
        self.code = code if type(code) is int else None


@dataclass(slots=True)
class _容器:
    header_bytes: int
    payload: bytes
    total_bytes: int
    trailer_bytes: int | None = None


def _解析容器(raw: bytes) -> _容器:
    """解析 ``.qd`` 容器，返回密文区。

    支持两种头部：``flag=0``（8 字节）与 ``flag=64``（72 字节，含 64 字节元数据）。
    密文长度由头部前 4 字节声明，必须为正且 8 字节对齐。

    密文之后可能是若干「长度前缀 JSON」字段组成的尾部。普通章节为 3 段，
    图文混排章节会追加 Blocks/Resources 列表，因此循环读取而不是固定 3 次。
    文件末尾可能还有 1KiB 块对齐留下的填充，一并容忍。
    """
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise 起点错误("cache_not_bytes")
    data = bytes(raw)
    if len(data) > _MAX_CACHE_BYTES:
        raise 起点错误("cache_too_large")
    if len(data) < 24:
        raise 起点错误("cache_too_short")

    flag = struct.unpack_from("<I", data, 0)[0]
    if flag == 0:
        header = 8
    elif flag == 64:
        header = 72
        if len(data) < header + 16:
            raise 起点错误("cache_too_short")
    else:
        raise 起点错误("unsupported_container_flag")

    length = struct.unpack_from("<I", data, header - 4)[0]
    if length == 0 or length % 8:
        raise 起点错误("invalid_ciphertext_length")

    end = header + length + 16
    if end > len(data):
        raise 起点错误("ciphertext_exceeds_container")

    trailer = None
    if end != len(data):
        offset = header + length
        # 尾部是若干「4 字节长度 + JSON」字段。App 下载器产出的 .qd 在这之后
        # 还会跟一段高熵数据（实测 756B，非 JSON），它不影响正文解密，因此
        # 解析到第一个不可解释的字段就停止，而不是整份判废。
        for _ in range(_MAX_TRAILER_FIELDS):
            if offset + 4 > len(data):
                break
            count = struct.unpack_from("<I", data, offset)[0]
            if count > 1024 * 1024 or offset + 4 + count > len(data):
                break
            chunk = data[offset + 4:offset + 4 + count]
            if count:
                try:
                    item = json.loads(chunk.decode("utf-8"))
                except (ValueError, UnicodeError):
                    break
                if item is not None and not isinstance(item, (dict, list)):
                    break
            offset += 4 + count
        trailer = offset - header - length

    return _容器(header_bytes=header, payload=data[header:header + length],
                 total_bytes=end, trailer_bytes=trailer)


# --------------------------------------------------------------------------
# 分层解密
# --------------------------------------------------------------------------

def _派生密钥(uid: str, qid: str, cid: str) -> tuple[bytes, bytes]:
    """第一层 3DES 的双轮密钥。

    与 App 一致：消息为 ``uid + qid + cid + FIXED_KEY``；
    外层 key 用 qid 做 HMAC-SHA1，内层 key 用 uid 对「外层key+qid」做 HMAC-MD5，
    各取 24 字节 Base64。解密顺序是先内层后外层。
    """
    message = (uid + qid + cid + _固定密钥盐).encode("utf-8")
    outer = base64.b64encode(hmac.new(qid.encode(), message, hashlib.sha1).digest())[:24]
    inner = base64.b64encode(
        hmac.new(uid.encode(), outer + qid.encode(), hashlib.md5).digest()
    )[:24]
    return outer, inner


def _解一层(payload: bytes, uid: str, qid: str, cid: str) -> Any:
    outer, inner = _派生密钥(uid, qid, cid)
    mid = unpad(DES3.new(inner, DES3.MODE_CBC, b"\x00" * 8).decrypt(payload), 8)
    plain = unpad(DES3.new(outer, DES3.MODE_CBC, b"\x00" * 8).decrypt(mid), 8)
    return json.loads(plain.decode("utf-8"))


def _fock_header(blob: bytes, qid: str) -> tuple[bytes, bytes, int, int]:
    """解出 FOCK 的 256 字节头，返回 (magic, 头, keypool 索引, 变体尾长)。

    头部用 ``sha256(qid + FOCK_EXTRA)`` 做 AES-CBC 解出：
    ``[0:8]`` magic、``[8:16]`` keypool 索引、``[16:128]`` 版本、``[128:256]`` 正文头。
    """
    if not 264 <= len(blob) <= _MAX_CACHE_BYTES:
        raise 起点错误("invalid_fock_blob")
    digest = hashlib.sha256(qid.encode() + FOCK_EXTRA).digest()
    header = AES.new(digest, AES.MODE_CBC, iv=digest[:16]).decrypt(blob[:256])
    magic = header[:8]
    变体 = FOCK_VARIANTS.get(magic)
    if 变体 is None:
        # 解出的 magic 不认识，说明 qid 与密文不匹配，而不是变体缺失。
        raise 起点错误("fock_identity_mismatch", variant=magic.hex())
    token = header[8:16].rstrip(b"\0")
    if not re.fullmatch(rb"[0-9]{1,8}", token):
        raise 起点错误("invalid_fock_keypool_index")
    return magic, header, int(token), 变体[1]


def _解fock(blob: bytes, qid: str, cid: str, keypool: str) -> tuple[str, dict[str, Any]]:
    """解 FOCK 正文，支持变体 A/B/C/D。

    变体在请求间随机轮换，全部必须实现；否则整本里会随机出现不可解章节。
    密钥派生对所有变体一致：``d3 = sha256(kp16 + qid + cid)``，其中 ``kp16`` 是
    keypool 按 17 字节切片的第 ``tok`` 片前 16 字节。

    * A：``unpad(DES(d3[:8], DES(d3[:8], body)))``，尾部 8 字节
    * B：``unpad(AES(d3, AES(d3, body)))``，尾部 16 字节
    * C：``unpad(DES(d3[:8], AES(d3, body)[:-8]))``，无尾部
    * D：``unpad(AES(d3, DES(d3[:8], body)))``，尾部 8 字节

    D 是 2026-12-14 用真实批次响应实测出的变体（magic ``21132184``），
    已用真实 DownloadUrl 解出合法 COS 地址验证。
    """
    magic, header, index, 尾长 = _fock_header(blob, qid)
    变体名 = FOCK_VARIANTS[magic][0]
    version = header[16:128].split(b"\0", 1)[0]

    digest = hashlib.sha256(qid.encode() + FOCK_EXTRA).digest()
    try:
        pool_raw = base64.b64decode(keypool, validate=True)
        pool = unpad(AES.new(digest, AES.MODE_CBC, iv=digest[:16]).decrypt(pool_raw), 16)
    except (ValueError, TypeError, binascii.Error):
        raise 起点错误("invalid_keypool") from None
    if not pool or (len(pool) + 1) % 17:
        raise 起点错误("invalid_keypool")
    if index >= (len(pool) + 1) // 17:
        raise 起点错误("keypool_index_out_of_range")

    key = hashlib.sha256(
        pool[index * 17:index * 17 + 16] + qid.encode() + cid.encode()
    ).digest()

    head = header[128:256]
    seg = blob[256:-尾长] if 尾长 else blob[256:]
    body = (head if head != bytes(128) else b"") + seg
    if not body:
        raise 起点错误("invalid_fock_body")

    try:
        if 变体名 == "B":
            plain = unpad(AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(
                AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(body)), 16)
        elif 变体名 == "C":
            inner = AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(body)
            plain = unpad(DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(inner[:-8]), 8)
        elif 变体名 == "D":
            inner = DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(body)
            plain = unpad(AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(inner), 16)
        else:
            plain = unpad(DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(
                DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(body)), 8)
    except ValueError:
        raise 起点错误("fock_decrypt_failed") from None

    text = plain.decode("utf-8")
    return text, {
        "variant": 变体名,
        "keypool_index": index,
        "key_version": int(version) if version.isdigit() else None,
    }


def 解qd(raw: bytes, *, uid: str, qid: str, cid: str, keypool: str | None) -> dict[str, Any]:
    """完整解开一个 ``.qd``，返回 ``{"status", "success", "content", ...}``。

    失败只返回状态，不抛异常，便于批量处理后统计与重试。
    """
    结果: dict[str, Any] = {"status": "error:unprocessed", "success": False,
                            "content": "", "characters": 0}
    try:
        容器 = _解析容器(raw)
    except 起点错误 as exc:
        结果["status"] = "error:container"
        结果["error"] = str(exc)
        return 结果

    try:
        payload = _解一层(容器.payload, uid, qid, cid)
    except (ValueError, UnicodeError, TypeError):
        结果["status"] = "error:layer1"
        return 结果
    if not isinstance(payload, dict):
        结果["status"] = "unsupported:payload"
        return 结果

    # 两种等价外形：{"Content": str} 或 {"code":0,"type":N,"content": str}
    if isinstance(payload.get("Content"), str):
        结果.update(success=True, status="ok", content=payload["Content"],
                    characters=len(payload["Content"]), kind="plain")
        return 结果

    if "content" not in payload or "type" not in payload:
        结果["status"] = "unsupported:payload"
        return 结果
    if payload.get("code") not in (0, None):
        结果["status"] = "error:content_code"
        return 结果

    try:
        blob = base64.b64decode(payload["content"], validate=True)
    except (ValueError, binascii.Error):
        结果["status"] = "error:content_base64"
        return 结果

    if payload["type"] == 0:
        try:
            text = blob.decode("utf-8")
        except UnicodeError:
            结果["status"] = "error:content_utf8"
            return 结果
        结果.update(success=True, status="ok", content=text,
                    characters=len(text), kind="type0")
        return 结果

    if keypool is None:
        结果["status"] = "error:missing_keypool"
        return 结果
    try:
        text, diag = _解fock(blob, qid=qid, cid=cid, keypool=keypool)
    except 起点错误 as exc:
        结果["status"] = "unsupported:fock" if "variant" in str(exc) else "error:fock"
        结果["error"] = str(exc)
        return 结果

    if not text.strip():
        结果["status"] = "unsupported:empty"
        return 结果
    结果.update(success=True, status="ok", content=text, characters=len(text),
                kind="fock", fock=diag)
    return 结果


# --------------------------------------------------------------------------
# 设备身份与请求签名
# --------------------------------------------------------------------------

@dataclass(slots=True)
class 起点设备:
    """一份自洽的起点设备身份。

    ``imei`` 是 QDInfo 第 14/18 段的字段名，并非真实 IMEI；服务端要求它与
    ``qimei`` 完全一致，填成 android_id 会被判为身份不自洽而不发放权益。
    """

    qimei: str
    uid: str
    model: str = "PGBM10"
    version: str = "7.9.484"
    version_code: str = "2016"
    channel: str = "10000421"
    android_version: str = "15"
    app_id: str = "12"
    platform: str = "1"
    cert_md5: str = _证书MD5
    width: int = 1080
    height: int = 1920
    token: str = ""
    yw_guid: str = ""
    yw_key: str = ""
    extra_cookies: dict[str, str] = field(default_factory=dict)
    @property
    def imei(self) -> str:
        return self.qimei


def _登录签名(imei: str, qimei: str, qimei36: str, ts: int | None = None) -> str:
    """阅文登录 SDK 的 ``signature`` 字段。

    明文为 ``imei|qimei|时间戳|qimei36``，3DES-CBC（PKCS5 填充）后 Base64，
    再按 SDK 的 ``k.search`` 规则每 60 个字符插入一个空格（只在不完整的
    末组之前插），由 HTTP 表单层统一编码一次。

    实测（2026-12-14）：空标识返回 ``code=3``；随机 32 位 hex 与真实 36 位
    qimei 都能返回 ``code=0`` 并下发二维码，说明扫码阶段不要求真实设备指纹。
    """
    for 名, 值 in (("imei", imei), ("qimei", qimei), ("qimei36", qimei36)):
        if not isinstance(值, str) or "|" in 值 or len(值) > 256:
            raise 起点错误("invalid_login_identity", field=名)
    时刻 = int(time.time()) if ts is None else int(ts)
    明文 = "|".join((imei, qimei, str(时刻), qimei36)).encode("utf-8")
    加密 = DES3.new(_登录KEY, DES3.MODE_CBC, _登录IV).encrypt(_pad(明文, 8))
    编码 = base64.b64encode(加密).decode("ascii")
    完整组末尾 = len(加密) // 3 * 4
    return "".join(
        ch + (" " if (i + 1) % 60 == 0 and i + 1 <= 完整组末尾 else "")
        for i, ch in enumerate(编码)
    )


class 起点扫码登录客户端:
    """起点（阅文 SDK）扫码登录客户端，纯 Python，不依赖模拟器。

    流程：``获取登录二维码()`` → 用户用起点 App 扫码并在手机上确认 →
    ``等待登录并获取凭据()`` 拿到 ``ywguid`` / ``ywkey``。

    这两个值是**阅文登录标识**，不是起点 UID；保存账号时还需再用
    ``uid=0 + ywguid/ywkey`` 请求一次 ``getaccountpage`` 换出真实
    ``UserBasicInfo.UserId``（实测可行，见 ``_解析扫码账号()``）。
    """

    def __init__(self, *, imei: str, qimei: str, qimei36: str | None = None) -> None:
        self._imei = str(imei or "")
        self._qimei = str(qimei or "")
        self._qimei36 = str(qimei36 or qimei or "")
        self._session: Any = None
        self._session_key = ""
        self._closed = False
        self._expires_at = 0.0
        self.status = "created"
        self.诊断阶段 = "created"
        self.HTTP状态: int | None = None
        self.轮询状态: str | None = None
        self.业务码: str | None = None

    def _参数(self) -> dict[str, str]:
        参数 = dict(_登录公共参数)
        参数["signature"] = _登录签名(self._imei, self._qimei, self._qimei36)
        if self._session_key:
            参数["sessionKey"] = self._session_key
        return 参数

    async def _请求(self, 路径: str) -> dict[str, Any]:
        import aiohttp

        if self._closed or self._session is None:
            raise 起点错误("qr_closed")
        self.HTTP状态 = None
        self.业务码 = None
        async with self._session.post(
            _登录HOST + 路径, data=self._参数(), allow_redirects=False,
        ) as 响应:
            self.HTTP状态 = 响应.status
            if 响应.status != 200:
                raise 起点错误("qr_http_error", status=响应.status)
            原始 = await 响应.read()
        if self._closed:
            raise 起点错误("qr_closed")
        if len(原始) > 1024 * 1024:
            raise 起点错误("qr_response_large")
        try:
            载荷 = json.loads(原始.decode("utf-8"))
        except (ValueError, UnicodeError):
            raise 起点错误("qr_json_invalid") from None
        if not isinstance(载荷, dict):
            raise 起点错误("qr_json_invalid")
        码 = 载荷.get("code")
        self.业务码 = str(码) if type(码) in (int, str) else None
        if self.业务码 != "0":
            raise 起点错误("qr_rejected", code=self.业务码,
                          message=str(载荷.get("retmsg") or "")[:80])
        数据 = 载荷.get("data")
        if not isinstance(数据, dict):
            raise 起点错误("qr_data_invalid")
        return 数据

    async def 获取登录二维码(self) -> bytes:
        import aiohttp

        if self._closed or self._session is not None:
            raise 起点错误("qr_session_started")
        self._session = aiohttp.ClientSession(
            headers={"Referer": "http://android.qidian.com",
                     "User-Agent": "okhttp/3.12.6"},
            timeout=aiohttp.ClientTimeout(total=20, sock_connect=8, sock_read=15),
            connector=aiohttp.TCPConnector(limit=2, ttl_dns_cache=300),
            cookie_jar=aiohttp.DummyCookieJar(),
        )
        try:
            self.诊断阶段 = "qr_image"
            数据 = await self._请求(_登录二维码路径)
            会话键 = 数据.get("sessionKey")
            图片 = 数据.get("image")
            if (not isinstance(会话键, str) or not 1 <= len(会话键) <= 8192
                    or any(ord(c) < 33 or ord(c) == 127 for c in 会话键)):
                raise 起点错误("qr_session_missing")
            if not isinstance(图片, str):
                raise 起点错误("qr_image_invalid")
            if 图片.startswith("data:") and "," in 图片:
                图片 = 图片.split(",", 1)[1]
            try:
                原始 = base64.b64decode(图片, validate=True)
            except (ValueError, binascii.Error):
                raise 起点错误("qr_image_invalid") from None
            if not 原始.startswith(b"\x89PNG\r\n\x1a\n"):
                raise 起点错误("qr_image_invalid")
            self._session_key = 会话键
            self._expires_at = time.monotonic() + 300
            self.status = "waiting"
            return 原始
        except BaseException:
            await self.关闭()
            raise

    async def 等待登录并获取凭据(self, timeout: float = 300,
                                 interval: float = 2.0) -> dict[str, str]:
        """轮询扫码状态，确认后返回 ``{"yw_guid": ..., "yw_key": ...}``。"""
        if self._closed or self._session is None or not self._session_key:
            raise 起点错误("qr_not_started")
        截止 = min(self._expires_at, time.monotonic() + max(5.0, min(float(timeout), 300.0)))
        try:
            while not self._closed and time.monotonic() < 截止:
                self.诊断阶段 = "poll"
                数据 = await self._请求(_登录轮询路径)
                状态 = 数据.get("scanStatus")
                self.轮询状态 = str(状态) if type(状态) in (int, str) else None
                if self.轮询状态 == "5":
                    guid = 数据.get("ywGuid")
                    key = 数据.get("ywKey")
                    if type(guid) is int:
                        guid = str(guid)
                    if (not isinstance(guid, str)
                            or not re.fullmatch(r"[1-9][0-9]{5,31}", guid)
                            or not isinstance(key, str)
                            or not re.fullmatch(r"[^\s;,\"']{4,256}", key)):
                        raise 起点错误("qr_credentials_missing")
                    self.status = "confirmed"
                    self.诊断阶段 = "confirmed"
                    return {"yw_guid": guid, "yw_key": key}
                if self.轮询状态 == "4":
                    self.status = "expired"
                    raise 起点错误("qr_expired")
                self.status = "scanned" if self.轮询状态 in {"1", "2"} else "waiting"
                剩余 = 截止 - time.monotonic()
                if 剩余 <= 0:
                    break
                await asyncio.sleep(min(max(1.0, float(interval)), 剩余))
            self.status = "expired"
            raise 起点错误("qr_expired")
        finally:
            await self.关闭()

    async def 关闭(self) -> None:
        self._closed = True
        self._session_key = ""
        self._expires_at = 0.0
        会话, self._session = self._session, None
        if 会话 is not None:
            try:
                会话.cookie_jar.clear()
            finally:
                try:
                    await 会话.close()
                except Exception:
                    pass


def _是未就绪章(meta: Mapping[str, Any], 最大发布时刻: int,
                全书章数: int = 0) -> bool:
    """判断是否为「刚发布、服务端内容尚未就绪」的章，直接跳过不请求。

    实测三本书的短章逐个请求（2026-12-14）：
      《玄鉴仙族》1035420986 短章 65 个 → 1 个失败（「汇报」946898814，56 字）
      《诡秘：死亡颂唱者》1049785276 短章 2 个 → 0 个失败
      《全职法师》3489766 短章 10 个 → 0 个失败
    唯一失败的章同时满足：**全书最大发布时间戳（最新章）+ 短章 + 已购**。
    它单独请求、与其它章混批、重复请求都返回 ``-190021``，且是整批连坐——
    留着它会让整本正文全部失败。

    判据：发布时间等于全书最新、且字数低于 ``_公告章字数上限``。
    这类章是作者刚发的公告/说明，服务端还没生成内容；跳过它不影响正文。

    ``全书章数`` 用于排除**短篇**：只有 1~2 章的书，末章必然「最新 + 短章」，
    但它就是正文本身，不能跳过。实测《一章为你，一心为你》1049871776 两章
    都是 904/1125 字，都能正常下载。因此章数少于 ``_短篇章数阈值`` 时不做此判断。
    """
    if 全书章数 and 全书章数 < _短篇章数阈值:
        return False
    if not 最大发布时刻:
        return False
    try:
        发布 = int(meta.get("published_at") or 0)
    except (TypeError, ValueError):
        return False
    return 发布 == 最大发布时刻 and _是短章(meta)


def _是短章(meta: Mapping[str, Any]) -> bool:
    """判断是否为作者公告/说明/请假条这类「非正文」短章（按字数）。

    目录接口没有标识公告的字段：实测《玄鉴仙族》1035420986 的「明日休息」
    （6 字，能取）、「汇报」（56 字，单独请求被 ``-190021`` 拒）、「真王」
    （正文 6023 字）三者除 ``W``（字数）和 ``O``（递增序号）外**所有字段完全相同**
    （``V=1`` / ``Vc=80007`` / ``BF=0`` / ``END=0`` / ``Fl=0`` / ``EU=0`` /
    ``P=0`` / ``Ui=0`` / ``Cci=0`` / ``Ccs=0``）。``O`` 只是排序序号，与可取性无关。

    因此只能按字数把「短章」圈出来，让它们单独成批请求，避免其中一个不可取的章
    （如「汇报」）连坐整本正文。这是通用做法，不针对某一本书。
    """
    try:
        字数 = int(meta.get("word_count") or 0)
    except (TypeError, ValueError):
        return False
    return 0 < 字数 < _公告章字数上限


def _签名字符串(params: Sequence[tuple[str, Any]]) -> str:
    """按键小写后的字典序拼出参与签名的查询串。

    键统一转小写并按小写排序；值使用解码后的原始字符串，由传输层负责编码一次。
    """
    pairs = [(str(k).lower(), str(v)) for k, v in params]
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise 起点错误("duplicate_param")
    return "&".join(f"{k}={v}" for k, v in sorted(pairs, key=lambda p: p[0]))


def _签名(params: Sequence[tuple[str, Any]], ts: str, 设备: 起点设备) -> str:
    """QDSign：9 段明文 ``|`` 拼接后 3DES-CBC 加密，前置 IV 再按 60 字符分组。

    明文顺序固定为：``zce|时间戳|uid|imei|平台|版本|标志|参数MD5|证书MD5``。
    参数 MD5 取自 ``_签名字符串`` 的结果，因此与调用方传入顺序无关。
    """
    query = _签名字符串(params)
    params_md5 = hashlib.md5(query.encode("utf-8")).hexdigest()
    plain = "|".join((
        "zce", str(ts), str(设备.uid), str(设备.imei),
        "1", 设备.version, "0", params_md5, 设备.cert_md5,
    )).encode("utf-8")
    encrypted = DES3.new(_签名KEY, DES3.MODE_CBC, iv=_签名IV).encrypt(_pad(plain, 8))
    encoded = base64.b64encode(_签名IV + encrypted).decode("ascii")
    return " ".join(encoded[i:i + 60] for i in range(0, len(encoded), 60))


def _qd_info(设备: 起点设备, ts: str) -> str:
    """构造 QDInfo：20 段明文 ``|`` 拼接后 3DES-CBC 加密再 Base64。

    第 14 段（0-based）与第 18 段都必须等于 ``qimei``；这两段就是服务端用来
    校验身份自洽性的字段，填错会被判为身份不自洽而不发放阅读权益。
    """
    values = [
        设备.qimei,            # 0  qimei
        设备.version,          # 1
        str(设备.width),       # 2
        str(设备.height),      # 3
        设备.channel,          # 4
        设备.app_id,           # 5
        设备.platform,         # 6
        设备.model,            # 7
        设备.version_code,     # 8
        设备.channel,          # 9
        "4",                   # 10
        str(设备.uid),         # 11
        str(ts),               # 12
        "0",                   # 13
        设备.imei,             # 14 必须 = qimei
        "",                    # 15
        "",                    # 16
        "",                    # 17
        设备.imei,             # 18 必须 = qimei
        "1",                   # 19
    ]
    plain = "|".join(values).encode("utf-8")
    raw = DES3.new(_信息KEY, DES3.MODE_CBC, iv=bytes(8)).encrypt(_pad(plain, 8))
    return base64.b64encode(raw).decode("ascii")


class 异步起点客户端:
    """起点 App 协议客户端。

    与 ``AsyncFkzsClient`` 保持相同的对外形状（``search`` / ``get_book`` /
    ``get_catalog`` / ``download_all`` / ``close``），便于走统一的下载调度。
    """

    platform_name = "起点"
    worker_prefix = "mantou-qidian"
    concurrency = 2
    # 单次请求硬上限：超过即失败，不无限等待。
    # 实测正常请求耗时：目录 0.5s、POST 1 万章约 5s、33MB ZIP 约 3.5s，
    # 30s 已足够覆盖最坏情况（含 256MB ZIP），留足余量又不让用户干等。
    timeout = 30.0

    # 单页最多取多少条：实测 pageSize=50 时服务端能回 49 条、100 回 99 条，
    # 因此不再人为截到 30。取 50 兼顾单页响应体积与翻页次数。
    搜索单页上限 = 50
    # 找书一次最多返回多少条（跨页累计），防止翻页过多。
    搜索关键词上限 = 100
    # 单书串行分批。不同下载入口还需按起点账号排队。
    批量章节上限 = 10000
    批量间隔 = 0.0
    批次并发 = 1

    def __init__(self, *, 设备: 起点设备, concurrency: int = 2,
                 timeout: float = 60.0, session: Any = None) -> None:
        self.设备 = 设备
        self.concurrency = max(1, int(concurrency))
        self.timeout = float(timeout)
        self._session = session
        self.stats: dict[str, int] = {"http_429": 0, "http_5xx": 0, "retries": 0}
        self._keypool_cache: dict[str, dict[str, Any]] = {}
        self._circuit_open = False
        # 请求节流：App 的 QidianApp._send（pure_python/qidian_app.py 第 394-396 行）
        # 强制「上一次请求结束后至少等 delay 秒」，delay 默认且下限都是 1.0 秒。
        # 这是 App 避免触发风控的核心手段之一，必须对齐。
        self._last_request = 0.0
        self._校验下载身份: Callable[[], None] | None = None
        self.请求间隔 = max(1.0, float(整本请求间隔秒))
        # 最近一次整本下载的统计，供上层提示实际交付了多少章。
        self.下载统计: dict[str, int] = {}

    async def __aenter__(self) -> "异步起点客户端":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    async def close(self) -> None:
        session = self._session
        self._session = None
        if session is not None:
            try:
                await session.close()
            except Exception:
                pass

    # -- HTTP -------------------------------------------------------------

    async def _http(self, method: str, url: str, *, params: Any = None,
                    data: Any = None, headers: Mapping[str, str] | None = None,
                    allow_redirects: bool = False, limit: int = 64 * 1024 * 1024,
                    ) -> bytes:
        """发一次 HTTP 请求。

        失败一律直接上抛，不做任何重试：起点会按请求次数累计风控，
        重试只会延长限制时间，因此宁可本次失败也不加重处罚。
        """
        return await self._http_once(
            method, url, params=params, data=data, headers=headers,
            allow_redirects=allow_redirects, limit=limit,
        )

    async def _http_once(self, method: str, url: str, *, params: Any = None,
                         data: Any = None, headers: Mapping[str, str] | None = None,
                         allow_redirects: bool = False,
                         limit: int = 64 * 1024 * 1024) -> bytes:
        try:
            import aiohttp
        except ImportError:  # pragma: no cover
            raise 起点错误("aiohttp_missing") from None
        # 请求节流：与 App 一致，相邻请求之间至少间隔 请求间隔 秒。
        # App 靠这个把「单位时间请求数」压到安全线以下；我们之前连发多批，
        # 正是触发 -190021 的直接原因。
        剩余 = self.请求间隔 - (time.monotonic() - self._last_request)
        if 剩余 > 0:
            await asyncio.sleep(剩余)
        if self._校验下载身份 is not None:
            self._校验下载身份()
        session = self._session
        if session is None:
            # 连接池按批次并发数配置，多批共用同一条连接：网关与 COS 各自保活，
            # 避免每批重新握手 TLS。
            连接数 = max(4, int(self.批次并发) + 2)
            session = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(
                    limit=连接数,
                    limit_per_host=连接数,
                    ttl_dns_cache=300,
                    enable_cleanup_closed=True,
                ),
                trust_env=True,
            )
            if hasattr(session, "_retry_connection"):
                session._retry_connection = False
            self._session = session
        try:
            async with session.request(
                method, url, params=params, data=data, headers=headers,
                # 显式 ClientTimeout：数字形式的 timeout 只约束「拿到响应头」，
                # 之后 read() 读响应体不受它限制，大 ZIP 会一直拖着不结束。
                # 这里给出连接/首字节/总时长三段上限，任一超出即抛 TimeoutError。
                timeout=aiohttp.ClientTimeout(
                    total=self.timeout,
                    connect=min(15.0, self.timeout),
                    sock_read=self.timeout,
                ),
                allow_redirects=allow_redirects,
            ) as response:
                status = response.status
                if status == 429:
                    self.stats["http_429"] += 1
                    raise 起点错误("http_429", status=429,
                                retry_after=_起点等待秒数(response.headers.get("Retry-After")))
                if status >= 500:
                    self.stats["http_5xx"] += 1
                    raise 起点错误("http_5xx", retryable=True)
                # 202/401/402/403 是起点的验证或风控信号：不可重试，需人工介入。
                if status in (202, 401, 402, 403):
                    self._circuit_open = True
                    raise 起点错误("http_challenge", status=status, retryable=False)
                if status not in (200, 206):
                    raise 起点错误("http_error", status=status)
                body = await response.read()
                if len(body) > limit:
                    raise 起点错误("response_too_large")
                # 记录「本次请求结束」的时刻：下一次请求要在此基础上再等
                # 请求间隔 秒，与 App 的 delay 语义完全一致。
                self._last_request = time.monotonic()
                return body
        except 起点错误:
            self._last_request = time.monotonic()
            raise
        except asyncio.TimeoutError:
            self._last_request = time.monotonic()
            raise 起点错误("timeout", retryable=True) from None
        except Exception as exc:
            self._last_request = time.monotonic()
            raise 起点错误("network_error", detail=type(exc).__name__) from None

    def _headers(self, params: Sequence[tuple[str, Any]], *, form: bool = False) -> dict[str, str]:
        设备 = self.设备
        ts = str(int(time.time() * 1000))
        info = _qd_info(设备, ts)
        # Cookie 里的 QDInfo / appId / areaId / lang / mode 都是服务端要求项，
        # 缺少任一项会被判为非法客户端（HTTP 402）。
        cookie = [
            f"QDInfo={info}", f"appId={设备.app_id}",
            "areaId=30", "lang=cn", "mode=normal",
        ]
        cookie.append(f"qid={设备.imei}")
        cookie.append(f"qidth={设备.imei}")
        if 设备.token:
            cookie.append(f"cmfuToken={设备.token}")
        if 设备.yw_guid and 设备.yw_key:
            cookie.append(f"ywguid={设备.yw_guid}")
            cookie.append(f"ywkey={设备.yw_key}")
        for k, v in 设备.extra_cookies.items():
            cookie.append(f"{k}={v}")
        headers = {
            "QDInfo": info,
            "QDSign": _签名(params, ts, 设备),
            "tstamp": ts,
            "Cookie": "; ".join(cookie) + ";",
            "User-Agent": (
                f"QDReaderAndroid/{设备.version}/{设备.version_code}/{设备.channel} "
                f"(Android {设备.android_version}; {设备.model})"
            ),
            "Accept": "application/json",
            # App 的传输层（pure_python/qidian_http.py 第 153-154 行）在请求头
            # 没有 accept-encoding 时强制补 ``identity``，即从不接受压缩响应。
            # aiohttp 默认会发 ``gzip, deflate``，与 App 指纹不一致，显式对齐。
            "Accept-Encoding": "identity",
        }
        if form:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        return headers

    async def _get(self, path: str, params: Sequence[tuple[str, Any]]) -> dict[str, Any]:
        if self._circuit_open:
            raise 起点错误("circuit_open", retryable=False)
        # 失败直接上抛，不重试（见 _http 的说明）。
        body = await self._http("GET", GATEWAY + path, params=list(params),
                                headers=self._headers(params))
        if not body:
            raise 起点错误("empty_response")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeError):
            raise 起点错误("invalid_json") from None
        if not isinstance(payload, dict):
            raise 起点错误("invalid_json")
        result = payload.get("Result", payload.get("result"))
        if result != 0:
            服务端说明 = str(payload.get("Message") or payload.get("message") or "")[:200]
            # 与 _post 保持一致：限流与无权益分开处理。
            if result in (-190021, "-190021"):
                raise 起点错误("rate_limited", result=-190021)
            if result == -190020:
                raise 起点错误("no_entitlement", result=result, message=服务端说明)
            if result == -1012:
                # 作品失联：书已下架/删除，永久失败，重试无意义。
                raise 起点错误("book_unavailable", result=result, message=服务端说明)
            raise 起点错误("api_error", result=result,
                           message=服务端说明)
        return payload

    async def _post(self, path: str, params: Sequence[tuple[str, Any]]) -> dict[str, Any]:
        if self._circuit_open:
            raise 起点错误("circuit_open", retryable=False)
        # 失败直接上抛，不重试（见 _http 的说明）。
        body = await self._http("POST", GATEWAY + path, data=list(params),
                                headers=self._headers(params, form=True))
        if not body:
            # 空响应不是合法 JSON，显式报错而不是让 JSONDecodeError 冒到上层。
            raise 起点错误("empty_response")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeError):
            raise 起点错误("invalid_json") from None
        if not isinstance(payload, dict):
            raise 起点错误("invalid_json")
        result = payload.get("Result", payload.get("result"))
        if result != 0:
            服务端说明 = str(payload.get("Message") or payload.get("message") or "")[:200]
            # 两者性质不同，必须分开：
            #   -190021 限流：整批被挡，本次直接放弃，不重试；
            #   -190020 无权益：该批里有没买/没权限的章，与批量大小无关。
            if result in (-190021, "-190021"):
                raise 起点错误("rate_limited", result=-190021)
            if result == -190020:
                raise 起点错误("no_entitlement", result=result, message=服务端说明)
            if result == -1012:
                # 作品失联：书已下架/删除，永久失败，重试无意义。
                raise 起点错误("book_unavailable", result=result, message=服务端说明)
            raise 起点错误("api_error", result=result,
                           message=服务端说明)
        return payload

    # -- 业务接口 ---------------------------------------------------------

    async def search(self, keyword: str, page: int = 1, page_size: int = 20) -> dict[str, Any]:
        keyword = str(keyword or "").strip()
        if not keyword:
            return {"items": [], "total": 0}
        size = max(1, min(int(page_size), self.搜索单页上限))
        payload = await self._get(SEARCH_PATH, [
            ("keyword", keyword), ("pageIndex", page), ("pageSize", size),
        ])
        data = payload.get("Data") or payload.get("data") or {}
        # 搜索结果同时含两处：Data.CardList 里是完整书卡（含字数/章节数/评分/人气），
        # 顶层另有精简书籍列表。优先用书卡补全字段。
        cards = _收集卡片书籍(data.get("CardList") or data.get("cardList") or [])
        卡片索引: dict[str, dict[str, Any]] = {}
        for card in cards:
            bid = str(card.get("BookId") or card.get("book_id") or "")
            if bid:
                卡片索引.setdefault(bid, card)

        精简 = _收集卡片书籍(data) if not 卡片索引 else []
        候选 = list(卡片索引.values()) if 卡片索引 else 精简

        items = []
        for book in 候选:
            bid = str(book.get("BookId") or book.get("book_id") or book.get("bookId") or "")
            title = book.get("BookName") or book.get("title") or book.get("bookName")
            if not bid or not title:
                continue
            items.append({
                "book_id": bid,
                "title": str(title),
                "author": str(book.get("AuthorName") or book.get("author") or "未知"),
                "intro": str(book.get("Description") or book.get("description") or ""),
                "word_count": _正整数(book.get("WordsCount") or book.get("word_count")),
                "chapter_count": _正整数(book.get("SectionCount") or book.get("chapter_count")),
                "status": str(book.get("ActionStatusString") or book.get("status") or ""),
                "category": str(book.get("CategoryName") or ""),
                "sub_category": str(book.get("SubCategoryName") or ""),
                "score": _小数字(book.get("Rate") or book.get("score")),
                "heat": str(book.get("ExtValues") or ""),
                "url": "",
            })
            if len(items) >= size:
                break
        return {"items": items, "total": len(items)}

    async def get_book(self, book_id: Any) -> dict[str, Any]:
        bid = str(book_id).strip()
        if not re.fullmatch(r"[1-9][0-9]*", bid):
            raise 起点错误("invalid_book_id")
        payload = await self._get(BOOK_DETAIL_PATH, [("bookId", bid)])
        data = payload.get("Data") or payload.get("data") or {}
        # 书籍主信息在 BaseBookInfo（含 BookName/WordsCount/BookStatus/CategoryName），
        # 作者信息在 AuthorInfo，字段名是 Author 而不是 AuthorName。
        book = data.get("BaseBookInfo") or data.get("BookInfo") or data
        author_info = data.get("AuthorInfo") or {}
        if not isinstance(book, dict):
            raise 起点错误("invalid_book_payload")
        author = (author_info.get("Author")
                  or book.get("AuthorName") or book.get("Author") or "未知")
        words = (book.get("WordsCount") or book.get("WordCount")
                 or book.get("WordsCnt") or book.get("wordsCount"))
        # 详情接口不返回章节总数，只有目录接口才知道；这里保留可空，
        # 由调用方按需用 get_catalog 的结果补。
        chapters_total = (book.get("TotalChapterNum") or book.get("ChapterCount")
                          or book.get("SectionCount") or book.get("chapterCount"))
        return {
            "book_id": bid,
            "title": str(book.get("BookName") or book.get("bookName") or f"起点小说{bid}"),
            "author": str(author),
            "intro": str(book.get("Description") or book.get("description") or ""),
            "word_count": _正整数(words),
            "chapter_count": _正整数(chapters_total),
            "status": str(book.get("BookStatus") or book.get("ActionStatus") or ""),
            "category": str(book.get("CategoryName") or ""),
            "author_level": str(author_info.get("AuthorLevel") or ""),
            "author_id": str(author_info.get("AuthorId") or ""),
        }

    async def get_catalog(self, book_id: Any, toc_id: Any = None) -> list[dict[str, Any]]:
        bid = str(book_id).strip()
        if not re.fullmatch(r"[1-9][0-9]*", bid):
            raise 起点错误("invalid_book_id")
        payload = await self._get(TOC_PATH, [("bookId", bid)])
        data = payload.get("Data") or payload.get("data") or {}
        # 章节在 Data.Chapters 顶层（不按卷嵌套），字段为缩写：
        # C=章号, N=章名, W=字数, V=免费/付费标记（1 为付费）, Vc=价格, END=是否卷末。
        chapters = data.get("Chapters") or data.get("chapters") or []
        catalog: list[dict[str, Any]] = []
        for chapter in chapters:
            if not isinstance(chapter, dict):
                continue
            cid = chapter.get("C") or chapter.get("ChapterId") or chapter.get("chapterId")
            if cid is None or int(cid) <= 0:
                continue  # -10000 等负值是版权信息占位，不是正文
            # V=1 是目录标记的付费章；只有 V 明确为 0 才算免费，缺失时不猜。
            付费标记 = chapter.get("V")
            catalog.append({
                "book_id": bid,
                "chapter_id": str(cid),
                "title": str(chapter.get("N") or chapter.get("ChapterName") or cid),
                "free": 付费标记 in (0, "0"),
                "paid": 付费标记 in (1, "1"),
                "word_count": chapter.get("W"),
                "price": chapter.get("Vc"),
                # T 是章节发布时间戳（毫秒），用于识别「刚发布、服务端内容还没就绪」
                # 的章，见 download_all() 的可疑章排除。
                "published_at": chapter.get("T"),
            })
        if not catalog:
            raise 起点错误("empty_catalog")
        return catalog

    async def 获取密钥池(self, book_id: Any) -> dict[str, Any]:
        bid = str(book_id)
        cached = self._keypool_cache.get(bid)
        if cached is not None:
            return cached
        payload = await self._get(CONTENT_KEY_PATH, [("bookId", bid)])
        data = payload.get("Data") or payload.get("data") or {}
        keypool = (data.get("KeyPool") or data.get("keypool")
                   or data.get("Key") or data.get("key"))
        if not isinstance(keypool, str) or not keypool:
            raise 起点错误("missing_keypool")
        result = {"keypool": keypool,
                  "key_version": (data.get("KeyVersion") or data.get("keyVersion"))}
        self._keypool_cache[bid] = result
        return result

    async def 已购章节(self, book_id: Any) -> list[str]:
        bid = str(book_id)
        payload = await self._get(BOUGHT_LIST_PATH, [("bookId", bid)])
        data = payload.get("Data")
        if not isinstance(data, list):
            return []
        return [str(x) for x in data if str(x).isdigit()]

    async def 授权章节(self, book_id: Any, catalog: list[dict[str, Any]]) -> list[str]:
        """只请求免费及已购章。限流或验证拒绝时停止，普通清单异常仅保留免费章。"""
        bid = str(book_id)
        免费 = [str(meta.get("chapter_id")) for meta in catalog
                if meta.get("free") is True
                and str(meta.get("chapter_id") or "").isdigit()]
        try:
            已购 = set(await self.已购章节(bid))
        except 起点错误 as exc:
            if exc.reason in (*_起点限流原因, "http_challenge", "circuit_open", "book_unavailable", "account_changed"):
                raise
            logger.warning("起点小说已购清单读取失败：书籍编号=%s, 错误=%s, 仅请求免费章",
                           bid, exc.reason)
            已购 = set()
        已购 = {x for x in 已购 if x.isdigit()}

        授权 = list(免费)
        已见 = set(授权)
        付费已购 = [str(meta.get("chapter_id")) for meta in catalog
                    if meta.get("paid") is True
                    and str(meta.get("chapter_id") or "") in 已购
                    and str(meta.get("chapter_id") or "") not in 已见]
        授权.extend(付费已购)
        # 目录里 V 字段缺失的章：只有出现在已购清单里才请求。
        未知已购 = [str(meta.get("chapter_id")) for meta in catalog
                    if meta.get("free") is not True and meta.get("paid") is not True
                    and str(meta.get("chapter_id") or "") in 已购
                    and str(meta.get("chapter_id") or "") not in 已见]
        授权.extend(未知已购)

        锁定 = sum(1 for meta in catalog
                   if meta.get("free") is not True
                   and str(meta.get("chapter_id") or "") not in 已购
                   and str(meta.get("chapter_id") or "").isdigit())
        if 锁定:
            logger.info("起点小说跳过锁定章：书籍编号=%s, 免费=%d, 已购付费=%d, 跳过=%d",
                        bid, len(免费), len(付费已购), 锁定)
        return 授权

    async def 整本下载(self, book_id: Any, chapter_ids: Sequence[str], *,
                       progress: Any = None) -> dict[str, Any]:
        """按目录分批读取已授权章节。限流直接停止，只保留已有正文。"""
        bid = str(book_id).strip()
        ids = [str(x) for x in chapter_ids if str(x).isdigit()]
        requested = list(ids)
        if not ids:
            raise 起点错误("empty_chapter_list")
        keypool = (await self.获取密钥池(bid)).get("keypool")
        if not isinstance(keypool, str) or not keypool:
            raise 起点错误("missing_keypool")

        collected: dict[str, str] = {}
        unauthorized: set[str] = set()
        # 解不开的章：不在批次内重发，攒起来最后统一补取，避免碎片请求。
        待补: set[str] = set()
        risk_blocked = False
        # 0 或负数视为不限制（按实际章节数一次请求），正数才切片。
        批大小 = int(self.批量章节上限)
        if 批大小 <= 0:
            批大小 = max(1, len(ids))
        已发批次 = 0
        已补取地址 = False

        async def 处理一批(批: list[str]) -> None:
            nonlocal 已发批次, risk_blocked, 已补取地址
            待取 = [cid for cid in 批 if cid not in collected]
            if not 待取 or risk_blocked:
                return
            # 外层已串行调度。补取在本协程内完成，不持有并发名额等待子批。
            for 尝试 in range(2):
                已发批次 += 1
                try:
                    payload = await self._post(BATCH_CONTENT_PATH, [
                        ("b", bid), ("c", ",".join(待取)), ("useImei", 0),
                    ])
                    await 读取放行章节(payload, 待取)
                    return
                except 起点错误 as exc:
                    if exc.reason in _起点限流原因:
                        risk_blocked = True
                        _登记起点冷却(_起点账号键(self.设备), exc)
                    elif exc.reason == "url_decrypt_failed" and not 尝试 and not 已补取地址:
                        已补取地址 = True
                        待取 = [cid for cid in 待取 if cid not in unauthorized]
                        if not 待取:
                            return
                        await asyncio.sleep(0.8)
                        continue
                    elif exc.reason == "no_entitlement":
                        unauthorized.update(待取)
                    elif exc.reason not in ("api_error", "url_decrypt_failed"):
                        raise
                    业务码 = exc.detail.get("result", exc.detail.get("status"))
                    logger.warning(
                        "起点章节请求停止：书籍编号=%s, 章节数=%d, 原因=%s, 业务码=%s, 实际请求批次=%d",
                        bid, len(待取), exc.reason, 业务码 if type(业务码) is int else "未知", 已发批次,
                    )
                    return

        async def 读取放行章节(payload: dict[str, Any], 待取: list[str]) -> None:
            data = payload.get("Data") or payload.get("data") or {}
            status_list = (data.get("DownloadChapters")
                           or data.get("downloadChapters") or [])
            待取集合 = set(待取)
            放行 = set()
            for item in status_list:
                if not isinstance(item, dict):
                    continue
                try:
                    cid = str(int(item.get("ChapterId", 0)))
                    status = int(item.get("Status", 0))
                except (TypeError, ValueError):
                    continue
                if status == 1 and cid in 待取集合:
                    放行.add(cid)
            unauthorized.update(cid for cid in 待取 if cid not in 放行)
            if not 放行:
                return

            url = data.get("DownloadUrl") or data.get("downloadUrl")
            if not isinstance(url, str) or not url:
                raise 起点错误("missing_download_url")
            try:
                blob = base64.b64decode(url, validate=True)
            except (ValueError, binascii.Error):
                raise 起点错误("invalid_download_url") from None
            archive = await self._下载解包(blob, bid, keypool)

            # 解密是纯 CPU：放线程池，避免阻塞事件循环。
            条目 = [(cid, raw) for name, raw in archive.items()
                    for cid in [_从文件名取章号(name)]
                    if cid is not None and cid in 放行 and cid not in collected]
            if 条目:
                结果, 失败章 = await asyncio.to_thread(
                    self._批量解密, 条目, keypool)
                collected.update(结果)
                待补.update(失败章)
            if progress is not None:
                try:
                    progress(len(collected), len(requested))
                except Exception as exc:
                    logger.debug("起点进度回调失败：错误类型=%s", type(exc).__name__)

        批次列表 = [ids[i:i + 批大小] for i in range(0, len(ids), 批大小)]
        总数 = len(requested)
        分段数 = 番茄小说.番茄进度日志分段数
        日志间隔 = (总数 + 分段数 - 1) // 分段数
        下次进度 = 日志间隔
        logger.info(
            "起点小说章节进度：书籍编号=%s, 已处理=0/%d, 处理百分比=0%%, 成功=0, 失败=0, "
            "批次数=%d, 批量章节数=%d, 并发数=%d, 解密并发上限=%d",
            bid, 总数, len(批次列表), 批大小, self.批次并发, _起点解密并发数(总数),
        )
        已发章数 = 0
        for 序号, 批 in enumerate(批次列表):
            if 序号:
                await asyncio.sleep(max(0.0, float(self.批量间隔)))
            await 处理一批(批)
            if risk_blocked:
                break
            已发章数 += len(批)
            # 补取中的章节尚未定案，最终进度统一在补取结束后记录。
            已处理 = min(已发章数, 总数) - len(待补)
            if 下次进度 <= 已处理 < 总数:
                _记录起点章节进度(bid, 已处理, 总数, len(collected))
                下次进度 = (已处理 // 日志间隔 + 1) * 日志间隔

        # 仅补取已有授权且正文处理失败的章节，沿用原有的三轮退避。
        for 轮次 in range(1, 4):
            if not 待补 or risk_blocked:
                break
            重发列表 = [cid for cid in ids if cid in 待补]
            待补.clear()
            logger.debug("起点小说章节补取：书籍编号=%s, 轮次=%d, 章节数=%d, 原因=解密失败",
                         bid, 轮次, len(重发列表))
            await asyncio.sleep(2.0 * 轮次)
            for i in range(0, len(重发列表), 批大小):
                await 处理一批(重发列表[i:i + 批大小])
                if risk_blocked:
                    break
            if 待补 and not risk_blocked and 轮次 < 3:
                await asyncio.sleep(1.0 * 轮次)
        if 待补 and not risk_blocked:
            logger.warning("起点小说章节补取失败：书籍编号=%s, 章节数=%d, 错误=解密失败", bid, len(待补))

        missing = [cid for cid in requested if cid not in collected]
        self.下载统计 = {
            "requested": len(requested),
            "delivered": len(collected),
            "unauthorized": len(unauthorized),
            "batches": 已发批次,
            "risk_blocked": int(risk_blocked),
        }
        if not risk_blocked:
            _记录起点章节进度(bid, 总数, 总数, len(collected))
        return {"chapters": collected, "missing": missing, "unauthorized": sorted(unauthorized),
                "total": len(requested), "success_count": len(collected),
                "risk_blocked": risk_blocked}

    def _批量解密(self, 条目: list[tuple[str, bytes]],
                  keypool: str) -> tuple[list[tuple[str, str]], list[str]]:
        """在线程池里并行解一批 ``.qd``，返回 (成功列表, 失败章号)。

        解密是纯 CPU（3DES + AES 多层），单章约 2~4ms；千章级整本串行要
        2~4 秒，用进程池默认 worker 数并行可压到 1 秒内。失败章由调用方
        重发一次：服务端偶发下发坏密文，重发会换发正确密文。这是**唯一**
        会重试的情形——限流、无权益、业务码都不重试。
        """
        from concurrent.futures import ThreadPoolExecutor

        def 解一章(参数: tuple[str, bytes]) -> tuple[str, bool, str]:
            cid, raw = 参数
            try:
                r = 解qd(raw, uid=self.设备.uid, qid=self.设备.qimei,
                         cid=cid, keypool=keypool)
            except Exception:
                return cid, False, ""
            if r.get("success"):
                return cid, True, str(r.get("content") or "")
            return cid, False, ""

        输出: list[tuple[str, str]] = []
        失败: list[str] = []
        if not 条目:
            return 输出, 失败
        # CPU 核数即上限，块大小 64 保证分块调度开销可忽略。
        块数 = _起点解密并发数(len(条目))
        with ThreadPoolExecutor(max_workers=块数) as 池:
            for cid, ok, text in 池.map(解一章, 条目, chunksize=64):
                if ok:
                    输出.append((cid, text))
                else:
                    失败.append(cid)
        return 输出, 失败

    async def _下载解包(self, blob: bytes, book_id: str, keypool: str) -> dict[str, bytes]:
        """解 DownloadUrl（同样是 FOCK 加密）并下载 ZIP。

        与正文共用同一套 FOCK 变体，context_id 用书号。三种变体都要支持，
        否则整本会随机在某一批上失败。
        """
        qid = self.设备.qimei
        magic, header, index, 尾长 = _fock_header(blob, qid)
        变体名 = FOCK_VARIANTS[magic][0]
        digest = hashlib.sha256(qid.encode() + FOCK_EXTRA).digest()
        try:
            pool_raw = base64.b64decode(keypool, validate=True)
            pool = unpad(AES.new(digest, AES.MODE_CBC, iv=digest[:16]).decrypt(pool_raw), 16)
        except (ValueError, TypeError, binascii.Error):
            raise 起点错误("invalid_keypool") from None
        if not pool or (len(pool) + 1) % 17:
            raise 起点错误("invalid_keypool")
        if index >= (len(pool) + 1) // 17:
            raise 起点错误("url_keypool_index_out_of_range")

        key = hashlib.sha256(
            pool[index * 17:index * 17 + 16] + qid.encode() + book_id.encode()
        ).digest()
        head = header[128:256]
        seg = blob[256:-尾长] if 尾长 else blob[256:]
        body = (head if head != bytes(128) else b"") + seg
        try:
            if 变体名 == "B":
                plain = unpad(AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(
                    AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(body)), 16)
            elif 变体名 == "C":
                inner = AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(body)
                plain = unpad(DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(inner[:-8]), 8)
            elif 变体名 == "D":
                inner = DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(body)
                plain = unpad(AES.new(key, AES.MODE_CBC, iv=key[:16]).decrypt(inner), 16)
            else:
                plain = unpad(DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(
                    DES.new(key[:8], DES.MODE_CBC, iv=key[:8]).decrypt(body)), 8)
        except ValueError:
            raise 起点错误("url_decrypt_failed", retryable=True) from None
        url = plain.decode("utf-8")

        raw = await self._http("GET", url, headers={
            "Accept": "application/octet-stream",
            "User-Agent": self._headers([])["User-Agent"],
        }, limit=_MAX_CACHE_BYTES)
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                return {info.filename: archive.read(info) for info in archive.infolist()}
        except zipfile.BadZipFile:
            raise 起点错误("bad_zip", retryable=True) from None

    async def download_all(self, book_id: Any, catalog: list[dict[str, Any]], *,
                           toc_id: Any = None) -> list[dict[str, Any]]:
        """统一的整本下载入口，返回值形状与其它书源一致。

        先按授权边界筛出免费和已购章节。明确限流时不再发送后续请求。
        未放行的章节不占位，保证生成的 TXT 连续且不出现空章。
        调用方可用 ``self.下载统计`` 得知实际交付了多少章。
        """
        ids = [str((meta or {}).get("chapter_id") or "") for meta in catalog]
        ids = [cid for cid in ids if cid.isdigit()]
        if not ids:
            raise 起点错误("empty_catalog")
        if len(set(ids)) != len(ids):
            raise 起点错误("duplicate_chapter")
        bid = str(book_id).strip()

        授权 = await self.授权章节(book_id, catalog)
        if not 授权:
            raise 起点错误("no_entitled_chapter")
        未授权数 = len(ids) - len(授权)
        # 先跳过「刚发布、服务端内容未就绪」的章（实测必然返回 -190021，
        # 且整批连坐）。见 _是未就绪章() 的三本书实测记录。
        最新时刻 = max((int((meta or {}).get("published_at") or 0)
                        for meta in catalog), default=0)
        未就绪集 = {
            str((meta or {}).get("chapter_id") or "")
            for meta in catalog
            if _是未就绪章(meta, 最新时刻, len(catalog))
        }
        if 未就绪集:
            logger.info("起点小说跳过未就绪章：书籍编号=%s, 数量=%d",
                        bid, len(未就绪集))
        请求集 = [cid for cid in 授权 if cid not in 未就绪集]

        self.下载统计 = {}
        合并: dict[str, str] = {}
        风控 = False
        if 请求集:
            结果 = await self.整本下载(book_id, 请求集)
            合并.update(结果["chapters"])
            风控 = bool(结果["risk_blocked"])

        self.下载统计 = {
            "requested": len(授权),
            "delivered": len(合并),
            "unauthorized": 未授权数 + self.下载统计.get("unauthorized", 0),
            "batches": self.下载统计.get("batches", 0),
            "skipped_unentitled": 未授权数,
            "risk_blocked": int(风控),
        }
        if not 合并:
            if 风控:
                raise 起点错误("rate_limited")
            raise 起点错误("incomplete_book", missing_count=len(授权))

        by_id = 合并
        标题索引 = {str((meta or {}).get("chapter_id") or ""): meta for meta in catalog}
        章节列表 = []
        for cid in ids:
            if cid not in by_id:
                continue
            元信息 = 标题索引.get(cid) or {}
            章节列表.append({"chapter_id": cid,
                             "title": 元信息.get("title") or cid,
                             "free": bool(元信息.get("free")),
                             "content": by_id[cid]})
        return 章节列表


def _正整数(value: Any) -> int | None:
    """把 "1419" / 1419 这类值转成正整数；无法转换返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    return int(text) if text.isdigit() and int(text) > 0 else None


def _小数字(value: Any) -> float | None:
    """把 "9.2" 这类评分转成 float；无法转换返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _从文件名取章号(name: str) -> str | None:
    """ZIP 条目名为 ``{书号}_{章号}_{状态}.qd``。"""
    parts = name.split("_")
    if len(parts) < 2:
        return None
    cid = parts[1]
    return cid if cid.isdigit() else None


def _收集卡片书籍(node: Any, depth: int = 0) -> list[dict[str, Any]]:
    """在搜索卡片流里找出所有带 book_id 与 title 的书籍对象。

    起点把书卡包在 ``CardList``/``ItemData`` 等容器里，层级不固定，
    因此按深度优先展开，命中即收集，最多下探 6 层避免异常结构。
    """
    found: list[dict[str, Any]] = []
    if depth > 6:
        return found
    if isinstance(node, dict):
        bid = node.get("book_id") or node.get("BookId") or node.get("bookId")
        title = node.get("title") or node.get("BookName") or node.get("bookName")
        if bid and title:
            found.append(node)
            return found
        for value in node.values():
            found.extend(_收集卡片书籍(value, depth + 1))
    elif isinstance(node, list):
        for value in node:
            found.extend(_收集卡片书籍(value, depth + 1))
    return found


# --------------------------------------------------------------------------
# 与馒头Bot 的对接层
# --------------------------------------------------------------------------

def 规范化起点书籍信息(书籍编号: str, 详情: Mapping[str, Any]) -> dict[str, Any]:
    标题 = str(详情.get("title") or "").strip()
    return {
        "book_id": 书籍编号,
        "title": 标题 or f"起点小说{书籍编号}",
        "author": str(详情.get("author") or "未知"),
        "intro": str(详情.get("intro") or ""),
        "platform": "起点",
        # 下载提示与 TXT 头部都要用到；起点详情接口给的 BookStatus 是中文
        # （"连载"/"完本"），字数单位是字，这里统一成其它书源的形状。
        "status": str(详情.get("status") or "连载"),
        "word_count": 详情.get("word_count") or "",
    }


def 格式化起点下载提示(书籍信息: Mapping[str, Any], 章节数: int) -> str:
    """下载提示：书名/作者/状态/章节/字数 + 空行 + 正在下载中请稍等。

    与番茄、书旗等其它书源保持完全一致的排版（见 AGENTS.md 的下载提示规范）。
    """
    return "\n".join(
        [
            f"书名：{书籍信息.get('title') or '未知'}",
            f"作者：{书籍信息.get('author') or '未知'}",
            f"状态：{书籍信息.get('status') or '连载'}",
            f"章节：{章节数} 章",
            f"字数：{格式化小说字数(书籍信息.get('word_count'))}",
            "",
            "正在下载中请稍等.....",
        ]
    )


async def 搜索起点小说(关键词: str, *, 最大页数: int = 1,
                     需要数量: int = 20, 配置: Any = None) -> list[dict[str, Any]]:
    """供找书统一调用的搜索入口。

    按 ``最大页数`` 翻页累积，直到凑够 ``需要数量`` 或页数用尽。
    设备身份优先取已注册的提供者，否则读控制台保存到数据库的起点账号。

    未配置设备时抛 ``起点接口错误("missing_device")``，让上层显示明确原因，
    而不是伪装成“没搜到”。
    """
    设备 = _从全局配置取设备(配置)
    if 设备 is None:
        raise 起点接口错误("missing_device")
    关键词 = str(关键词 or "").strip()
    if not 关键词:
        return []
    上限 = max(1, min(int(需要数量), 异步起点客户端.搜索关键词上限))
    页数 = max(1, int(最大页数))
    # 每页固定按单页上限请求，不随已取数量递减：递减会让后面的页请求量越来越小，
    # 加上服务端每页可能少回 1~2 条，跨页累计就凑不够需要数量。
    每页条数 = min(异步起点客户端.搜索单页上限, max(10, 上限))
    结果: list[dict[str, Any]] = []
    已见: set[str] = set()
    不完整 = False
    try:
        async with 异步起点客户端(设备=设备, concurrency=1) as client:
            for 页 in range(1, 页数 + 1):
                if len(结果) >= 上限:
                    break
                搜索 = await client.search(关键词, page=页, page_size=每页条数)
                条目 = 搜索.get("items") or []
                if not 条目:
                    break
                for 书 in 条目:
                    bid = str(书.get("book_id") or "")
                    if not bid or bid in 已见 or not 书.get("title"):
                        continue
                    已见.add(bid)
                    结果.append({
                        "status": 书.get("status"), "platform": "起点",
                        "book_id": bid, "title": 书["title"],
                        "author": 书.get("author") or "未知", "url": "",
                        "word_count": 书.get("word_count"),
                        "chapter_count": 书.get("chapter_count"),
                        "intro": 书.get("intro") or "", "score": 书.get("score"),
                        "heat": 书.get("heat"),
                    })
                    if len(结果) >= 上限:
                        break
    except Exception as exc:
        logger.debug("起点小说搜索失败：error_type=%s", type(exc).__name__)
        if not 结果:
            return []
        不完整 = True
    if 不完整:
        try:
            setattr(结果, "incomplete", True)
        except (AttributeError, TypeError):
            pass
    return 结果


# --------------------------------------------------------------------------
# 分享链接解析
# --------------------------------------------------------------------------

# 起点分享有两种形态：
#   1) 链接本身带 bookId（/book/{id}、?bookId=）→ 直接取
#   2) 短链只有 shareId（h5/share-link?id=）→ 调 getshareshortinfo 换原始长链
#
# ``getshareshortinfo`` 是 h5 分享页首屏自己调用的接口，参数名是 shortParam
# 而不是 shareId；返回的 OriginText 里带 bookId，是最稳的解析路径。
_SHARE_RESOLVE_PATH = "/argus/api/v1/bookdetail/getshareshortinfo"
_SHARE_HOST = "https://h5.if.qidian.com"

_HTML_UA = ("Mozilla/5.0 (Linux; Android 13; PGBM10) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")


@dataclass(frozen=True)
class _起点分享:
    链接: str
    书号: str | None = None
    短号: str | None = None


def _起点分享地址(链接: str) -> SplitResult | None:
    """入口和每次跳转都按实际主机判断，不能用文案或参数中的域名放行。"""
    try:
        地址 = urlsplit(链接)
        if 地址.scheme not in ("http", "https") or 地址.username is not None:
            return None
        if 地址.port not in (None, 80, 443):
            return None
        主机 = (地址.hostname or "").rstrip(".")
    except ValueError:
        return None
    if 主机 == "qidian.com" or 主机.endswith(".qidian.com") or 主机 == "acts.book.qq.com":
        return 地址
    return None


def _解析起点分享(链接: str) -> _起点分享 | None:
    地址 = _起点分享地址(链接)
    if 地址 is None:
        return None
    if (地址.hostname or "").rstrip(".") == "acts.book.qq.com":
        # QQ 阅读的其余页面不属于起点，只认官方分享跳转入口。
        return _起点分享(链接) if re.fullmatch(r"/s/ct/[^/]+/?", 地址.path) else None
    路径书号 = re.fullmatch(r"/book/([1-9][0-9]{5,11})/?", 地址.path, re.I)
    if 路径书号:
        return _起点分享(链接, 书号=路径书号[1])
    分享页 = 地址.path.rstrip("/").lower().endswith("/share-link")
    短号 = None
    for 名称, 值 in parse_qsl(地址.query):
        if 名称.lower() in ("bookid", "bid") and re.fullmatch(r"[1-9][0-9]{5,11}", 值):
            return _起点分享(链接, 书号=值)
        if 分享页 and 名称.lower() in ("id", "shortparam") and re.fullmatch(r"[0-9]{10,20}", 值):
            短号 = 值
    return _起点分享(链接, 短号=短号) if 短号 else None


def _提取起点分享(文本: Any) -> _起点分享 | None:
    if isinstance(文本, str):
        for 链接 in 提取小说分享链接(文本):
            分享 = _解析起点分享(链接)
            if 分享 is not None:
                return 分享
    return None


async def 解析分享链接(链接: str, 配置: Any = None) -> dict[str, Any]:
    """把起点分享链接解析成 ``{"book_id", "title", "source"}``。

    三条路依次尝试：
    1. 链接自带 bookId
    2. 跟随 HTTP 跳转（acts.book.qq.com 这类 QQ 短链会 302 到带 bookId 的分享页）
    3. 只有 shareId 时调 getshareshortinfo 换原始长链
    """
    分享 = _解析起点分享(链接)
    if 分享 is None:
        raise 起点接口错误("unsupported_share_link")
    if 分享.书号:
        return {"book_id": 分享.书号, "title": "", "source": "url"}

    # QQ 阅读短链等会直接 302 到带 bookId 的地址，跟随一次即可
    跳转书号 = await _跟随跳转取书号(链接)
    if 跳转书号:
        return {"book_id": 跳转书号, "title": "", "source": "redirect"}

    短号 = 分享.短号
    if not 短号:
        raise 起点接口错误("unsupported_share_link")

    try:
        import aiohttp
    except ImportError:  # pragma: no cover
        raise 起点接口错误("aiohttp_missing") from None

    参数 = f"shortParam={短号}"
    url = f"{_SHARE_HOST}{_SHARE_RESOLVE_PATH}?{参数}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers={
                "User-Agent": _HTML_UA, "Accept": "application/json",
            }, timeout=aiohttp.ClientTimeout(total=20)) as 响应:
                if 响应.status != 200:
                    raise 起点接口错误("share_resolve_http", 响应.status)
                文本 = await 响应.text()
    except 起点接口错误:
        raise
    except asyncio.TimeoutError:
        raise 起点接口错误("share_resolve_timeout") from None
    except Exception:
        raise 起点接口错误("share_resolve_error") from None

    try:
        载荷 = json.loads(文本)
    except (ValueError, UnicodeError):
        raise 起点接口错误("share_resolve_bad_json") from None
    if str(载荷.get("Result")) != "0":
        raise 起点接口错误("share_resolve_rejected")

    数据 = 载荷.get("Data") or {}
    原文 = str(数据.get("OriginText") or "")
    原分享 = _提取起点分享(原文)
    if not 原分享 or not 原分享.书号:
        raise 起点接口错误("share_no_book_id")
    return {"book_id": 原分享.书号, "title": "", "source": "share_api"}


async def _跟随跳转取书号(链接: str, 最大跳转: int = 5) -> str | None:
    """跟随最多 ``最大跳转`` 次 302，从任一跳的 Location 里取 bookId。

    QQ 阅读的 ``acts.book.qq.com/s/ct/xxx`` 短链会连续 302：
    先是 Location 带 bookId，再跳到 h5 分享页。只看 Location 就够了，
    不必真正渲染页面。
    """
    try:
        import aiohttp
    except ImportError:  # pragma: no cover
        return None
    cur = 链接
    try:
        async with aiohttp.ClientSession() as session:
            for _ in range(最大跳转):
                async with session.get(cur, headers={"User-Agent": _HTML_UA},
                                       timeout=aiohttp.ClientTimeout(total=15),
                                       allow_redirects=False) as 响应:
                    下一个 = 响应.headers.get("Location")
                    if not 下一个:
                        break
                    cur = urljoin(cur, 下一个)
                    if _起点分享地址(cur) is None:
                        break
                    分享 = _解析起点分享(cur)
                    if 分享 and 分享.书号:
                        return 分享.书号
    except asyncio.TimeoutError:
        return None
    except Exception:
        return None
    return None


_设备提供者: Any = None
# 设备缓存按数据库、机器人和账号代次隔离。
_配置缓存: dict[str, Any] = {}

# 起点账号和 QQ阅读一致：只存放在运行状态数据库，由馒头控制台维护，
# 不再出现在 AstrBot 插件配置里；保存后不需要重载插件即可生效。
起点登录态命名空间 = "qidian_auth"
起点登录态状态键 = "account"
# 保存/删除后递增，让设备缓存失效，同时避免每条消息都读一次数据库。
_起点账号代次: dict[tuple[str, str], int] = globals().get("_起点账号代次", {})


def _起点账号信息(cookie: Any) -> dict[str, Any] | None:
    """校验一份完整 Cookie 并整理成可入库的账号记录。

    Cookie 必须能解出设备标识与账号 UID，否则起点接口会判身份不自洽；
    解析不出来的内容直接拒绝，避免落库后反复失败。
    """
    cookie = str(cookie or "").strip()
    if not cookie or "=" not in cookie or len(cookie) > 8192:
        return None
    if any(ord(ch) < 32 for ch in cookie):
        return None
    解析 = 解析起点Cookie(cookie)
    qimei = str(解析.get("qimei") or "").strip()
    uid = str(解析.get("uid") or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{16,64}", qimei):
        return None
    if not re.fullmatch(r"[1-9][0-9]*", uid):
        return None
    return {
        "cookie": cookie,
        "qimei": qimei,
        "uid": uid,
        "token": str(解析.get("token") or ""),
        "yw_guid": str(解析.get("yw_guid") or ""),
        "yw_key": str(解析.get("yw_key") or ""),
        "updated_at": int(time.time()),
    }


def _旧配置Cookie(配置: Any) -> str:
    """兼容 6.1.636 及更早版本写在插件配置里的整段 Cookie。"""
    if 配置 is None:
        return ""
    try:
        节点 = (配置.get("qidian_account_settings") if isinstance(配置, Mapping)
                else getattr(配置, "qidian_account_settings", None))
    except Exception:
        return ""
    if isinstance(节点, Mapping):
        值 = 节点.get("qidian_cookie")
    else:
        值 = getattr(节点, "qidian_cookie", None) if 节点 is not None else None
    return str(值 or "").strip()


def _编码起点状态(信息: Mapping[str, Any]) -> str:
    # 每次写入独立版本，区分同一秒重新登录的相同 UID。清除标记不含原账号字段。
    return json.dumps({**信息, "revision": secrets.token_hex(16)}, ensure_ascii=True, separators=(",", ":"))


def _读取起点状态(配置: Any) -> tuple[str | None, dict[str, Any]]:
    原始 = 读取运行状态值(配置, 起点登录态命名空间, 起点登录态状态键, None)
    try:
        记录 = json.loads(原始) if 原始 else {}
    except ValueError:
        记录 = {}
    return 原始, 记录 if isinstance(记录, dict) else {}


def _起点记录版本(配置: Any, 记录: Mapping[str, Any]) -> str:
    # 旧记录没有随机版本，兼容其已保存的 UID 和时间。版本不依赖 Cookie 或设备信息。
    公开字段 = [获取当前机器人AppID(配置), 记录.get("uid"), 记录.get("updated_at"), 记录.get("revision")]
    return hashlib.sha256(json.dumps(公开字段).encode()).hexdigest()


def 读取起点账号版本(配置: Any) -> str:
    return _起点记录版本(配置, _读取起点状态(配置)[1])


def 迁移旧配置账号(配置: Any) -> bool:
    """把旧插件配置里的 Cookie 搬进数据库，成功后只认数据库。

    升级后 AstrBot 可能清理已删除的配置项，因此插件启动时调用一次；
    返回是否真的发生了迁移，未迁移时安静返回 False。
    """
    if 配置 is None or not 已配置运行状态数据库(配置):
        return False
    try:
        if 读取运行状态值(配置, 起点登录态命名空间, 起点登录态状态键, ""):
            return False
    except Exception:
        return False
    信息 = _起点账号信息(_旧配置Cookie(配置))
    if not 信息:
        return False
    try:
        if not 比较并更新运行状态值(
            配置, 起点登录态命名空间, {起点登录态状态键: None},
            {起点登录态状态键: _编码起点状态(信息)},
        ):
            return False
    except Exception as exc:
        logger.warning("起点旧配置迁移失败：错误类型=%s", type(exc).__name__)
        return False
    _更新起点账号代次(配置)
    logger.info("起点账号已从插件配置迁移到运行状态数据库")
    return True


def _读取起点账号记录(配置: Any) -> dict[str, Any] | None:
    """读取已保存的账号记录；数据库未配置或记录损坏时返回 None。"""
    if 配置 is None:
        return None
    if not 已配置运行状态数据库(配置):
        return None
    try:
        _, 记录 = _读取起点状态(配置)
    except Exception as exc:
        logger.warning("起点账号读取失败：错误类型=%s", type(exc).__name__)
        return None
    if not 记录 or 记录.get("deleted") is True:
        return None
    信息 = _起点账号信息(记录.get("cookie"))
    if 信息:
        信息["updated_at"] = max(0, 安全整数(记录.get("updated_at"), 0)) or 信息["updated_at"]
        信息["revision"] = _起点记录版本(配置, 记录)
    return 信息


def _起点设备标识展示(qimei: str) -> str:
    """只展示首尾，便于确认是哪台设备，又不把完整设备标识铺在页面上。"""
    qimei = str(qimei or "")
    return f"{qimei[:6]}…{qimei[-4:]}" if len(qimei) > 12 else qimei


def 读取起点账号摘要(配置: Any) -> dict[str, Any]:
    """控制台用的账号摘要；不返回 Cookie 原文。"""
    指纹 = _配置指纹(配置)
    记录 = _读取起点账号记录(配置)
    if not 记录:
        return {"configured": False, "account": None}
    资料 = _读取起点资料缓存(指纹, 记录["uid"])
    return {
        "configured": True,
        "account": {
            "uid": 记录["uid"],
            "revision": 记录["revision"],
            "yw_guid": str(记录.get("yw_guid") or ""),
            "device": _起点设备标识展示(记录["qimei"]),
            "has_token": bool(记录.get("token")),
            "has_yuewen": bool(记录.get("yw_guid") and 记录.get("yw_key")),
            "updated_at": int(记录.get("updated_at") or 0),
            "is_member": None,
            "profile_updated_at": None,
            **资料,
        },
    }


# 指纹已包含数据库、AppID 和账号代次，UID 相同的不同机器人也不共用资料。
_资料缓存: dict[tuple[str, str], dict[str, Any]] = {}
_资料缓存秒数 = 600
_资料缓存上限 = 128


def _读取起点资料缓存(指纹: str, uid: str) -> dict[str, Any]:
    """过期或没有资料时返回空，由控制台决定是否补查。"""
    项 = _资料缓存.get((指纹, uid))
    if not 项 or time.time() - 项["profile_updated_at"] >= _资料缓存秒数:
        return {}
    结果 = dict(项)
    # 限免倒计时：RemainTime 是响应时刻的绝对值，缓存期间按流逝时间扣减，
    # 否则 10 分钟内显示的天数会静止不动。
    限免 = 结果.get("limit_free")
    if isinstance(限免, dict) and 限免.get("remain_ms"):
        流逝 = max(0.0, (time.time() - float(限免.get("_fetched_at") or 0)) * 1000)
        剩余 = max(0, int(限免["remain_ms"]) - int(流逝))
        限免 = dict(限免)
        限免["remain_ms"] = 剩余
        限免["days_left"] = int(剩余 // 86_400_000)
        限免["active"] = 剩余 > 0
        限免["status"] = 1 if 剩余 > 0 else 2
        限免.pop("_fetched_at", None)
        结果["limit_free"] = 限免
    return 结果


def _解析起点账号资料(数据: Mapping[str, Any]) -> dict[str, Any]:
    """把 getaccountpage 的 Data 解析成控制台需要的资料字段。

    实测字段（2026-12-14，账号 509125262）：
      ``UserBasicInfo.NickName`` 昵称、``UserBasicInfo.Head`` 头像、
      ``UserBasicInfo.LevelName`` 等级名、``UserBasicInfo.Level`` 等级、
      ``Member.IsMember``/``ExpireTime`` 会员状态与到期时间、
      ``AccountBalance.QdFreeBalance``/``YdFreeBalance`` 免费余额、
      ``AccountBalance.Coupon``/``MonthTicket`` 券与月票。
    """
    基本 = 数据.get("UserBasicInfo") or {}
    会员 = 数据.get("Member") or {}
    余额 = 数据.get("AccountBalance") or {}
    if not isinstance(基本, dict):
        基本 = {}
    if not isinstance(会员, dict):
        会员 = {}
    if not isinstance(余额, dict):
        余额 = {}

    def _整数(值: Any) -> int:
        try:
            return max(0, int(值 or 0))
        except (TypeError, ValueError):
            return 0

    头像 = str(基本.get("Head") or "").strip()
    # 起点头像是 me.qidian.com 的固定路径，统一升到 200x200 更清晰。
    头像 = re.sub(r"/100x100/", "/200x200/", 头像) if 头像 else ""
    到期 = _整数(会员.get("ExpireTime"))
    标记 = 会员.get("IsMember")
    会员状态 = None
    if type(标记) in (bool, int, str) and 标记 in (0, 1, "0", "1"):
        会员状态 = 标记 in (1, "1")
    return {
        "nickname": str(基本.get("NickName") or "").strip()[:64],
        "avatar_url": 头像[:512],
        "level_name": str(基本.get("LevelName") or "").strip()[:32],
        "level": str(基本.get("Level") or "").strip()[:16],
        "growth": _整数((基本.get("UserGrowth") or {}).get("Growth")
                        if isinstance(基本.get("UserGrowth"), dict) else 0),
        "is_member": 会员状态,
        "member_title": str(会员.get("Title") or "").strip()[:32],
        "member_expire_at": 到期,
        "member_expire_text": (time.strftime("%Y-%m-%d", time.localtime(到期))
                               if 到期 else ""),
        "free_balance": _整数(余额.get("QdFreeBalance")) + _整数(余额.get("YdFreeBalance")),
        "coupon": _整数(余额.get("Coupon")),
        "month_ticket": _整数(余额.get("MonthTicket")),
    }


async def 异步刷新起点账号资料(配置: Any) -> dict[str, Any]:
    """只在取得当前账号的真实资料后返回成功，限免信息尽力补充。"""
    指纹 = _配置指纹(配置)
    设备 = await asyncio.to_thread(_从全局配置取设备, 配置)
    if 设备 is None:
        raise 起点错误("missing_credential")
    _核对起点账号(配置, 指纹, 设备)
    客户端 = 异步起点客户端(设备=设备, timeout=20)
    try:
        载荷 = await 客户端._get("/argus/api/v3/user/getaccountpage", [])
        数据 = 载荷.get("Data") or 载荷.get("data") or {}
        基本 = 数据.get("UserBasicInfo") if isinstance(数据, dict) else None
        if not isinstance(基本, dict) or not 基本:
            raise 起点错误("profile_missing")
        返回编号 = 基本.get("UserId")
        if 返回编号 not in (None, "") and str(返回编号).strip() != 设备.uid:
            raise 起点错误("identity_mismatch")
        资料 = _解析起点账号资料(数据)
        # 旧版响应可能没有 UserId，仍接受可展示的账号资料。
        if (返回编号 in (None, "") and 资料["is_member"] is None
                and not any(资料[k] for k in ("nickname", "avatar_url", "level_name", "level", "member_title"))):
            raise 起点错误("profile_missing")
        资料["profile_updated_at"] = int(time.time())
    except asyncio.TimeoutError:
        raise
    except Exception as exc:
        logger.warning("起点账号资料刷新失败：错误类型=%s", type(exc).__name__)
        raise 起点错误("profile_unavailable") from None
    finally:
        await 客户端.close()

    _核对起点账号(配置, 指纹, 设备)
    # 限免是可选资料，不能因福利中心响应过慢丢掉已取得的账号信息。
    try:
        限免 = await asyncio.wait_for(_查询起点限免(设备), timeout=3)
    except asyncio.TimeoutError:
        限免 = {}
    if 限免:
        资料["limit_free"] = 限免
    _核对起点账号(配置, 指纹, 设备)
    _资料缓存[指纹, 设备.uid] = 资料
    while len(_资料缓存) > _资料缓存上限:
        _资料缓存.pop(next(iter(_资料缓存)), None)
    摘要 = await asyncio.to_thread(读取起点账号摘要, 配置)
    _核对起点账号(配置, 指纹, 设备)
    账号 = 摘要.get("account") or {}
    if 账号.get("uid") != 设备.uid or not 账号.get("profile_updated_at"):
        raise 起点错误("profile_unavailable")
    return 摘要


# 新人福利中心接口。APK 反编译（libapp.so 里 Flutter 层的 Dart 字符串）发现，
# 这是唯一直接返回「剩余限免时间」的接口：
#   Data.WelfareCountdownModule = {
#       "IsExperiment": 0, "LimitfreeValidText": "今日生效中",
#       "RemainTime": 1138825336,        ← 剩余毫秒数，服务端实时计算
#       "Title": "海量作品限免", "Type": 1,
#   }
# 实测（2026-12-14，账号 509125262）：连续两次调用 RemainTime 分别为
# 1138810411、1138807998，逐次递减，换算 13.18 天 → 界面显示「剩余 13 天」。
_福利中心路径 = "/argus/api/v1/freshman/welfarecenter"


def _解析限免倒计时(数据: Mapping[str, Any]) -> dict[str, Any]:
    """从 welfarecenter 响应里提取限免倒计时。

    ``RemainTime`` 是**毫秒**，绝对值随请求时刻递减，所以必须记录
    「响应到达时刻」才能换算到期时间；缓存后按流逝时间扣减，避免显示静止。
    """
    if not isinstance(数据, Mapping):
        return {}
    模块 = 数据.get("WelfareCountdownModule")
    if not isinstance(模块, Mapping):
        return {}
    try:
        剩余毫秒 = max(0, int(模块.get("RemainTime") or 0))
    except (TypeError, ValueError):
        return {}
    if not 剩余毫秒:
        return {}
    现在 = time.time()
    到期 = 现在 + 剩余毫秒 / 1000
    return {
        "status": 1 if 剩余毫秒 > 0 else 2,
        "active": 剩余毫秒 > 0,
        "title": str(模块.get("Title") or "新人限免")[:32],
        "valid_text": str(模块.get("LimitfreeValidText") or "")[:24],
        # 界面按整天向下取整（13.18 → 13）。
        "days_left": int(剩余毫秒 // 86_400_000),
        "remain_ms": 剩余毫秒,
        "end_time": int(到期 * 1000),
        "end_text": time.strftime("%Y-%m-%d %H:%M", time.localtime(到期)),
        "end_date": time.strftime("%Y-%m-%d", time.localtime(到期)),
        "source": "welfarecenter",
        "_fetched_at": 现在,
    }


async def _查询起点限免(设备: 起点设备) -> dict[str, Any]:
    """沿用资料请求的设备，结果由调用方核对账号后与资料一起写入。"""
    客户端 = 异步起点客户端(设备=设备, timeout=15)
    try:
        载荷 = await 客户端._get(_福利中心路径, [])
        数据 = 载荷.get("Data") or 载荷.get("data") or {}
        return _解析限免倒计时(数据)
    except Exception as exc:
        logger.warning("起点限免刷新失败：错误类型=%s", type(exc).__name__)
        return {}
    finally:
        await 客户端.close()


def 保存起点账号(配置: Any, cookie: Any, 期望版本: str) -> dict[str, Any]:
    """校验并保存一份完整 Cookie，返回最新摘要。

    Cookie 无效时抛 ``ValueError``，由控制台转成可读提示。
    """
    if not 已配置运行状态数据库(配置):
        raise ValueError("数据库未配置")
    信息 = _起点账号信息(cookie)
    if not 信息:
        raise ValueError("起点 Cookie 无效")
    _按版本写入起点状态(配置, 期望版本, 信息)
    return 读取起点账号摘要(配置)


class 起点账号已变化(ValueError):
    """当前页面或扫码会话对应的账号已被替换或清除。"""


def _按版本写入起点状态(配置: Any, 期望版本: str, 信息: Mapping[str, Any]) -> None:
    原始, 记录 = _读取起点状态(配置)
    # 空版本仅用于从空列表添加账号，不允许旧页面直接覆盖已有账号。
    if not 期望版本:
        匹配 = not 记录.get("cookie") and not 信息.get("deleted")
    else:
        匹配 = 期望版本 == _起点记录版本(配置, 记录)
    if not 匹配 or not 比较并更新运行状态值(
        配置, 起点登录态命名空间, {起点登录态状态键: 原始},
        {起点登录态状态键: _编码起点状态(信息)},
    ):
        raise 起点账号已变化("起点账号已变化，请刷新列表")
    _更新起点账号代次(配置)


def 删除起点账号(配置: Any, 期望版本: str) -> dict[str, Any]:
    """用无凭据的标记替换当前账号，避免重载时从旧配置重新导入。"""
    _按版本写入起点状态(配置, 期望版本, {"deleted": True})
    return {"configured": False, "account": None}


def 读取起点Cookie(配置: Any) -> str:
    """取已保存的 Cookie 原文，只供本模块构造设备使用。"""
    记录 = _读取起点账号记录(配置)
    return str((记录 or {}).get("cookie") or "")


async def 异步解析扫码账号(yw_guid: str, yw_key: str,
                            qimei: str | None = None) -> dict[str, Any]:
    """把扫码得到的 ``ywguid`` / ``ywkey`` 换成可保存的账号记录。

    **关键点**：扫码返回的 ``ywGuid`` 与起点 ``UserId`` 是两套编号，不能互相当。
    实测（2026-12-14，账号 509125262）的可行路径是：

    1. 用 ``uid=0`` + ``ywguid/ywkey`` Cookie 请求 ``getaccountpage``，
       服务端会返回真实 ``UserBasicInfo.UserId``；
    2. 再用这个真实 UID 作为 QDInfo 第 11 段请求一次，确认账号自洽；
    3. 保存时只留 ``ywguid/ywkey``（无 cmfuToken 也能正常下载）。

    返回的账号记录形如 ``{"uid","qimei","yw_guid","yw_key","token"}``，
    可直接交给 ``保存起点账号记录()`` 落库。
    """
    guid = str(yw_guid or "").strip()
    key = str(yw_key or "").strip()
    if not re.fullmatch(r"[1-9][0-9]{5,31}", guid):
        raise 起点接口错误("invalid_yw_guid")
    if not key or any(c in key for c in ";| \r\n"):
        raise 起点接口错误("invalid_yw_key")
    # 扫码阶段不要求真实设备指纹，这里用传入值或生成一份稳定的本地标识。
    标识 = str(qimei or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{16,64}", 标识):
        标识 = hashlib.sha256(f"qidian-qr|{guid}".encode()).hexdigest()[:32]

    探测 = 起点设备(qimei=标识, uid="0", token="", yw_guid=guid, yw_key=key)
    客户端 = 异步起点客户端(设备=探测, timeout=20)
    try:
        载荷 = await 客户端._get("/argus/api/v3/user/getaccountpage", [])
    except 起点错误 as exc:
        raise 起点接口错误(exc.reason, exc.detail.get("status"),
                            exc.detail.get("result")) from None
    finally:
        await 客户端.close()
    数据 = 载荷.get("Data") or 载荷.get("data") or {}
    基本 = 数据.get("UserBasicInfo") or {}
    if not isinstance(基本, dict):
        raise 起点接口错误("qr_uid_missing")
    真实 = str(基本.get("UserId") or "").strip()
    if not re.fullmatch(r"[1-9][0-9]*", 真实):
        raise 起点接口错误("qr_uid_missing")
    return {
        "uid": 真实,
        "qimei": 标识,
        "token": "",
        "yw_guid": guid,
        "yw_key": key,
        "nickname": str(基本.get("NickName") or "").strip()[:64],
        "updated_at": int(time.time()),
    }


def 保存起点账号记录(配置: Any, 记录: Mapping[str, Any], 期望版本: str) -> dict[str, Any]:
    """把已解析好的账号记录写入运行状态数据库，返回最新摘要。

    与 ``保存起点账号()`` 的区别：那个接收 Cookie 原文并自行解析，
    这个接收扫码流程已经整理好的字段（含 ``ywguid/ywkey``，无 Cookie 原文）。
    """
    if not 已配置运行状态数据库(配置):
        raise ValueError("数据库未配置")
    uid = str(记录.get("uid") or "").strip()
    qimei = str(记录.get("qimei") or "").strip()
    if not re.fullmatch(r"[1-9][0-9]*", uid):
        raise ValueError("起点账号 UID 无效")
    if not re.fullmatch(r"[0-9a-fA-F]{16,64}", qimei):
        raise ValueError("起点设备标识无效")
    信息 = {
        # 扫码登录没有 Cookie 原文，这里按 QDInfo 结构回填一份等价 Cookie，
        # 供 解析起点Cookie / 从配置构造设备 复用同一条读取路径。
        "cookie": _由字段构造Cookie(qimei, uid, str(记录.get("token") or ""),
                                    str(记录.get("yw_guid") or ""),
                                    str(记录.get("yw_key") or "")),
        "qimei": qimei,
        "uid": uid,
        "token": str(记录.get("token") or ""),
        "yw_guid": str(记录.get("yw_guid") or ""),
        "yw_key": str(记录.get("yw_key") or ""),
        "updated_at": int(记录.get("updated_at") or time.time()),
    }
    _按版本写入起点状态(配置, 期望版本, 信息)
    return 读取起点账号摘要(配置)


def _由字段构造Cookie(qimei: str, uid: str, token: str,
                      yw_guid: str, yw_key: str) -> str:
    """按 QDInfo 的 20 段结构生成一份等价 Cookie 文本。

    扫码登录不产生 Cookie 原文，但内部所有读取路径都从 Cookie 解析设备，
    因此这里用同一套常量把字段重新拼回去，保证两种来源的账号记录同构。
    """
    设备 = 起点设备(qimei=qimei, uid=uid)
    时间戳 = str(int(time.time() * 1000))
    片段 = [
        f"QDInfo={_qd_info(设备, 时间戳)}",
        f"appId={设备.app_id}", "areaId=30", "lang=cn", "mode=normal",
        f"qid={qimei}", f"qidth={qimei}",
    ]
    if token:
        片段.append(f"cmfuToken={token}")
    if yw_guid and yw_key:
        片段.append(f"ywguid={yw_guid}")
        片段.append(f"ywkey={yw_key}")
    return "; ".join(片段) + ";"


def 注册设备提供者(provider: Any) -> None:
    """由配置层注入一个返回 ``起点设备`` 或 ``None`` 的同步函数。

    主插件在初始化时注册一次即可；未注册时回退到插件配置读取。
    """
    global _设备提供者
    _设备提供者 = provider
    _配置缓存.clear()


def 解析起点Cookie(cookie: str) -> dict[str, str]:
    """从完整 Cookie 里解出设备身份。

    QDInfo 是 20 段 ``|`` 分隔明文经 3DES-CBC 加密后 Base64，段 0 是 qimei、
    段 11 是 uid；令牌与悦文 cookie 都是明文项。这样只需粘贴一份 Cookie，
    其余字段都能自动得到，不用逐项填写。
    """
    片段: dict[str, str] = {}
    for part in str(cookie or "").split(";"):
        part = part.strip()
        if part and "=" in part:
            key, value = part.split("=", 1)
            片段[key.strip()] = value.strip()

    结果: dict[str, str] = {}
    if 片段.get("QDInfo"):
        try:
            原文 = base64.b64decode(片段["QDInfo"], validate=True)
            明文 = unpad(DES3.new(_信息KEY, DES3.MODE_CBC, iv=bytes(8)).decrypt(原文), 8)
            段 = 明文.decode("utf-8").split("|")
            if len(段) >= 20:
                结果["qimei"] = 段[0].strip()
                结果["uid"] = 段[11].strip()
        except (ValueError, binascii.Error, UnicodeError):
            pass
    # QDInfo 解密失败时退回到显式项
    if not 结果.get("qimei") and 片段.get("qid"):
        结果["qimei"] = 片段["qid"]
    for 键, 目标 in (("cmfuToken", "token"), ("ywguid", "yw_guid"), ("ywkey", "yw_key")):
        if 片段.get(键):
            结果[目标] = 片段[键]
    return 结果


def 从配置构造设备(配置: Any) -> 起点设备 | None:
    """按控制台保存的账号构造设备身份。

    账号只来自运行状态数据库（与 QQ阅读一致，保存即生效）；机型与
    Android 版本使用内置默认值，不再让用户填写。
    """
    if 配置 is None:
        return None
    记录 = _读取起点账号记录(配置)
    if not 记录:
        return None
    return 起点设备(
        qimei=记录["qimei"], uid=记录["uid"],
        token=记录.get("token", ""),
        yw_guid=记录.get("yw_guid", ""),
        yw_key=记录.get("yw_key", ""),
    )


def _起点作用域(配置: Any) -> tuple[str, str]:
    appid = 获取当前机器人AppID(配置)
    if not 已配置运行状态数据库(配置):
        return f"local:{id(配置)}", appid
    数据库 = json.dumps(获取数据库配置(配置), sort_keys=True, default=str)
    return hashlib.sha256(数据库.encode()).hexdigest(), appid


def _配置指纹(配置: Any) -> str:
    数据库, appid = _起点作用域(配置)
    return f"{数据库}|{appid}|{_起点账号代次.get((数据库, appid), 0)}"


def _更新起点账号代次(配置: Any) -> None:
    作用域 = _起点作用域(配置)
    _配置缓存.pop(_配置指纹(配置), None)
    _起点账号代次[作用域] = _起点账号代次.get(作用域, 0) + 1


def _从全局配置取设备(配置: Any = None) -> 起点设备 | None:
    提供者 = _设备提供者
    if 提供者 is not None:
        try:
            设备 = 提供者()
        except Exception:
            设备 = None
        if isinstance(设备, 起点设备):
            return 设备
    指纹 = _配置指纹(配置)
    if 指纹 in _配置缓存:
        return _配置缓存[指纹]
    设备 = 从配置构造设备(配置)
    if 设备 is not None and 已配置运行状态数据库(配置):
        # 多机器人各自一份设备；保留少量条目，避免切换机器人时反复读库。
        if len(_配置缓存) >= 8:
            _配置缓存.pop(next(iter(_配置缓存)))
        _配置缓存[指纹] = 设备
    return 设备


# 账号属于管理员配置项，普通群成员无法自行处理，因此只提示联系群主。
_未配置提示 = "请联系群主添加起点账号"
# 与番茄、QQ阅读等书源完全一致的失败文案：用户侧只说这两句，
# 限流/风控/密钥/解密等细节只写后端日志（见 AGENTS.md）。
_下载失败文案 = "下载失败 请重试"
_文件发送失败文案 = "文件发送失败，请稍后再试"
# 书号无效/作品失联是永久失败，重试无意义，给用户明确提示避免反复尝试。
_书号无效提示 = "书号不存在或作品已下架，请检查书号后重试"


def _起点解密并发数(数量: int) -> int:
    return min(数量, max(4, (os.cpu_count() or 4) * 2))


def _记录起点章节进度(书籍编号: str, 已处理: int, 总数: int, 成功: int) -> None:
    logger.info(
        "起点小说章节进度：书籍编号=%s, 已处理=%d/%d, 处理百分比=%d%%, 成功=%d, 失败=%d",
        书籍编号, 已处理, 总数, 已处理 * 100 // 总数, 成功, 已处理 - 成功,
    )


def _起点日志字段(值: Any) -> str:
    return " ".join(str(值 or "未知").split())[:100]


async def _交付起点小说(event: Any, 配置: Any, 书籍编号: str, 信息: dict[str, Any],
                    目录: list[dict[str, Any]], 章节: list[dict[str, Any]],
                    统计: dict[str, int]) -> tuple[dict[str, Any], str]:
    状态 = "中断"
    开始 = time.perf_counter()
    with 交付计时.采集() as 记录:
        try:
            with 交付计时.阶段("生成TXT"):
                文件名, 内容 = 生成起点文本文件(书籍编号, 信息, 目录, 章节)
            跳过 = 统计.get("skipped_unentitled", 0)
            成功 = sum(1 for 项目 in 章节 if str(项目.get("content") or "").strip())
            logger.info(
                "起点小说章节下载完成：书籍编号=%s, 书名=%s, 成功=%d, 总数=%d, 文件大小=%d, "
                "未授权跳过=%d, 失败=%d, 实际请求批次=%d",
                书籍编号, _起点日志字段(信息.get("title")), 成功, len(目录), len(内容),
                跳过, len(目录) - 跳过 - 成功, 统计.get("batches", 0),
            )
            结果 = await 番茄小说.准备发送番茄文本文件(
                event, 文件名, 内容, 配置, 书名=信息.get("title"), 作者=信息.get("author"),
            )
            if 结果.get("sent"):
                状态 = "已发送"
            else:
                状态 = "待文本发送" if 结果.get("fallback_text") else "失败"
            return 结果, 文件名
        finally:
            logger.info(
                "起点小说交付耗时：书籍编号=%s, 网盘=%s, 状态=%s, %s, 合计=%.3fs",
                书籍编号, 记录.网盘, 状态, 记录.摘要(), time.perf_counter() - 开始,
            )


_起点限流原因 = ("rate_limited", "http_429")
# 同一 UID 只共享排队和冷却。正文的复用还要逐项匹配数据库、机器人和登录身份。
_起点冷却截止: dict[str, float] = globals().get("_起点冷却截止", {})
_起点下载锁 = globals().get("_起点下载锁", WeakValueDictionary())
_起点上次请求: dict[str, float] = globals().get("_起点上次请求", {})


def _起点账号键(设备: 起点设备) -> str:
    return hashlib.sha256(设备.uid.encode()).hexdigest()


def _起点等待秒数(value: Any) -> float:
    if not isinstance(value, str) or len(value) > 128:
        return 0.0
    value = value.strip()
    if re.fullmatch(r"[0-9]+", value):
        return float(value)
    try:
        截止 = parsedate_to_datetime(value)
        if 截止.tzinfo is not None:
            return max(0.0, 截止.timestamp() - time.time())
    except (ValueError, TypeError, OverflowError, OSError):
        return 0.0
    return 0.0


def _登记起点冷却(账号: str, exc: 起点错误) -> None:
    当前 = time.monotonic()
    for 键, 截止 in list(_起点冷却截止.items()):
        if 截止 <= 当前:
            _起点冷却截止.pop(键, None)
    秒数 = max(60.0, exc.retry_after)
    _起点冷却截止[账号] = max(当前 + 秒数, _起点冷却截止.get(账号, 0.0))


def _检查起点冷却(账号: str) -> None:
    剩余 = _起点冷却截止.get(账号, 0.0) - time.monotonic()
    if 剩余 > 0:
        raise 起点错误("rate_limited", retry_after=剩余)
    _起点冷却截止.pop(账号, None)


@dataclass
class _起点共读:
    就绪: asyncio.Event = field(default_factory=asyncio.Event)
    提示: str = ""
    等待数: int = 0
    任务: asyncio.Task = field(init=False)


_起点在读: dict[tuple[Any, ...], _起点共读] = globals().get("_起点在读", {})


def _核对起点账号(配置: Any, 指纹: str, 设备: 起点设备) -> None:
    if _配置指纹(配置) != 指纹 or _从全局配置取设备(配置) != 设备:
        raise 起点错误("account_changed")


async def _读取起点小说(共读: _起点共读, 来源: str, 配置: Any, 指纹: str,
                    设备: 起点设备, 账号: str) -> tuple[dict, list, list, dict]:
    锁键 = (asyncio.get_running_loop(), 账号)
    锁 = _起点下载锁.setdefault(锁键, asyncio.Lock())
    try:
        async with 锁:
            # 前一本书可能刚被拒绝。排队后的本地拒绝不能再次延长冷却。
            _检查起点冷却(账号)
            _核对起点账号(配置, 指纹, 设备)
            async with 异步起点客户端(设备=设备, concurrency=2) as client:
                client._校验下载身份 = lambda: _核对起点账号(配置, 指纹, 设备)
                client._last_request = _起点上次请求.get(账号, 0.0)
                try:
                    详情 = await client.get_book(来源)
                    信息 = 规范化起点书籍信息(来源, 详情)
                    目录 = await client.get_catalog(来源)
                    logger.info(
                        "起点小说开始下载：书籍编号=%s, 书名=%s, 作者=%s, 章节数=%d",
                        来源, _起点日志字段(信息.get("title")), _起点日志字段(信息.get("author")), len(目录),
                    )
                    共读.提示 = 格式化起点下载提示(信息, len(目录))
                    共读.就绪.set()
                    章节 = await client.download_all(来源, 目录)
                except 起点错误 as exc:
                    if exc.reason in _起点限流原因 and not client.下载统计.get("risk_blocked"):
                        _登记起点冷却(账号, exc)
                    raise
                finally:
                    # 下一本书新建客户端时也要保留相邻请求的最小间隔。
                    当前 = time.monotonic()
                    for 键, 时刻 in list(_起点上次请求.items()):
                        if 当前 - 时刻 >= client.请求间隔:
                            _起点上次请求.pop(键, None)
                    if 当前 - client._last_request < client.请求间隔:
                        _起点上次请求[账号] = client._last_request
                return 信息, 目录, 章节, client.下载统计
    finally:
        # 详情阶段失败也须唤醒所有等待者，由原任务传递异常。
        共读.就绪.set()


@asynccontextmanager
async def _加入起点共读(来源: str, 配置: Any, 指纹: str, 设备: 起点设备):
    账号 = _起点账号键(设备)
    _检查起点冷却(账号)
    身份 = hashlib.sha256(json.dumps(asdict(设备), sort_keys=True).encode()).digest()
    键 = (asyncio.get_running_loop(), 指纹, 身份, 来源)
    共读 = _起点在读.get(键)
    if 共读 is None or 共读.任务.done():
        共读 = _起点共读()
        共读.任务 = asyncio.create_task(
            _读取起点小说(共读, 来源, 配置, 指纹, 设备, 账号), name="起点小说读取",
        )
        _起点在读[键] = 共读
    else:
        logger.info("起点小说合并在途读取：书籍编号=%s", 来源)
    共读.等待数 += 1
    try:
        yield 共读
    finally:
        共读.等待数 -= 1
        if not 共读.等待数:
            if _起点在读.get(键) is 共读:
                _起点在读.pop(键)
            if not 共读.任务.done():
                共读.任务.cancel()
            await asyncio.gather(共读.任务, return_exceptions=True)


async def 生成起点下载回复流(event: Any, 来源: str, 配置: Any = None) -> AsyncIterator[Any]:
    try:
        设备 = _从全局配置取设备(配置)
        if 设备 is None:
            logger.warning("起点小说下载失败：书籍编号=%s, 错误=未配置起点账号", 来源)
            yield _未配置提示
            return
        指纹 = _配置指纹(配置)
        async with _加入起点共读(来源, 配置, 指纹, 设备) as 共读:
            await 共读.就绪.wait()
            if 共读.提示:
                _核对起点账号(配置, 指纹, 设备)
                yield 共读.提示
            信息, 目录, 章节, 统计 = await asyncio.shield(共读.任务)

        # 每个会话沿用自己的交付上下文。此时已释放读取锁，慢上传不会阻塞下一本。
        _核对起点账号(配置, 指纹, 设备)
        发送结果, 文件名 = await _交付起点小说(event, 配置, 来源, 信息, 目录, 章节, 统计)
        降级文本 = str(发送结果.get("fallback_text") or "")
        if 发送结果.get("sent") or 降级文本:
            try:
                if not 发送结果.get("sent"):
                    yield 降级文本
            finally:
                番茄小说.启动番茄百度后台上传并清理源文件(
                    配置, 发送结果.get("source_cache_path"), 文件名,
                )
            return
        logger.warning("起点小说文件发送失败：书籍编号=%s", 来源)
        yield _文件发送失败文案
    except 起点错误 as exc:
        业务码 = exc.detail.get("result", exc.detail.get("status"))
        logger.warning("起点小说下载失败：书籍编号=%s, 错误=%s, 业务码=%s",
                       来源, exc.reason, 业务码 if type(业务码) is int else "未知")
        yield _下载失败提示(exc)
    except Exception as exc:
        logger.warning("起点小说下载失败：书籍编号=%s, 错误类型=%s", 来源, type(exc).__name__)
        yield _下载失败文案


def _下载失败提示(exc: "起点错误") -> str:
    """用户可见的失败提示。

    与番茄、QQ阅读等书源保持一致：用户侧只说「下载失败 请重试」或
    「文件发送失败，请稍后再试」，限流/风控/密钥等细节只写后端日志，
    避免把技术原因暴露给用户（见 AGENTS.md 的下载失败文案规范）。
    """
    原因 = exc.reason
    if 原因 == "missing_device":
        return _未配置提示
    if 原因 == "book_unavailable":
        return _书号无效提示
    return _下载失败文案


def 生成起点文本文件(
    书籍编号: str,
    书籍信息: dict[str, Any],
    目录: list[dict[str, Any]],
    章节结果: list[dict[str, Any]],
) -> tuple[str, bytes]:
    """按番茄同一格式生成 TXT：书名/作者/状态/字数/书籍ID/章节数 + 简介 + 正文。

    章节结果可能只包含部分章节（未放行的章被剔除），因此必须按章号与目录对齐，
    不能按位置 zip，否则标题会整体错位。
    """
    结果索引 = {str((结果 or {}).get("chapter_id") or ""): 结果
                for 结果 in 章节结果 if (结果 or {}).get("chapter_id")}
    输出 = []
    for 序号, 章节 in enumerate(目录, 1):
        结果 = 结果索引.get(str((章节 or {}).get("chapter_id") or ""))
        if 结果 is None:
            continue
        正文 = str(结果.get("content") or "")
        if not 正文.strip():
            continue
        标题 = str(结果.get("title") or (章节 or {}).get("title") or f"第{序号}章")
        输出.append({"index": 序号, "title": 标题, "content": 正文, "success": True})
    if not 输出:
        raise 起点错误("empty_content")
    return 生成番茄小说文件内容(书籍编号, 书籍信息, 目录, 输出)


def 获取起点小说回复流(event: Any, 命令文本: str, 配置: Any = None) -> AsyncIterator[Any] | None:
    分享 = _提取起点分享(命令文本)
    if 分享 is None:
        消息文本 = (event.get("message_str") if isinstance(event, Mapping)
                    else getattr(event, "message_str", ""))
        if 消息文本 != 命令文本:
            分享 = _提取起点分享(消息文本)
    if 分享 is None:
        return None
    return 生成起点分享回复流(event, 分享.书号, None if 分享.书号 else 分享.链接, 配置)


async def 生成起点分享回复流(
    event: Any, 来源: str | None, 短链: str | None, 配置: Any = None,
) -> AsyncIterator[Any]:
    """固定本条分享的书号或短链，排队和重载后不再从整条消息取书号。"""
    if 短链:
        try:
            解析 = await 解析分享链接(短链, 配置)
        except 起点接口错误 as exc:
            logger.warning("起点分享链接解析失败：category=%s", exc.category)
            yield _下载失败文案
            return
        来源 = 解析["book_id"]
    if not 来源:
        yield _下载失败文案
        return
    回复流 = 生成起点下载回复流(event, 来源, 配置)
    try:
        async for 片段 in 回复流:
            yield 片段
    finally:
        await 回复流.aclose()


# --------------------------------------------------------------------------
# 账号权益查询（原 起点客户端.py 的能力，此处内联）
# --------------------------------------------------------------------------


async def 账号权益查询(书籍编号: Any, 章节编号: Any, 配置: Any = None) -> dict[str, Any]:
    """查询某章当前账号是否可免费解锁。

    只做只读查询，不购买、不消耗券、不开订阅。
    设备凭证缺失时抛 起点接口错误("missing_device")。
    """
    设备 = _从全局配置取设备(配置)
    if 设备 is None:
        raise 起点接口错误("missing_device")
    书籍 = str(书籍编号).strip()
    章节 = str(章节编号).strip()
    if not re.fullmatch(r"[1-9][0-9]*", 书籍) or not re.fullmatch(r"[1-9][0-9]*", 章节):
        raise 起点接口错误("invalid_id")

    客户端 = 异步起点客户端(设备=设备, timeout=30)
    try:
        await 客户端._get("/argus/api/v1/userReadingProperty/userProperty",
                          [("bookId", 书籍), ("chapterId", 章节)])
    except 起点错误 as exc:
        raise 起点接口错误(exc.reason, exc.detail.get("status"),
                            exc.detail.get("result")) from None
    finally:
        await 客户端.close()

    return {"book_id": 书籍, "chapter_id": 章节,
            "checked_at": int(time.time()), "can_free_unlock": None}


async def 账号登录校验(配置: Any = None) -> dict[str, Any]:
    """用当前配置里的凭证做一次登录校验，返回账号基本信息。

    任何一项与配置不符即抛错，避免把错配的凭证当成有效账号使用。
    """
    设备 = _从全局配置取设备(配置)
    if 设备 is None:
        raise 起点接口错误("missing_device")
    if not 设备.token and not (设备.yw_guid and 设备.yw_key):
        raise 起点接口错误("missing_credential")

    客户端 = 异步起点客户端(设备=设备, timeout=30)
    try:
        载荷 = await 客户端._get("/argus/api/v3/user/getaccountpage", [])
    except 起点错误 as exc:
        raise 起点接口错误(exc.reason, exc.detail.get("status"),
                            exc.detail.get("result")) from None
    finally:
        await 客户端.close()

    数据 = 载荷.get("Data") or 载荷.get("data") or {}
    基本 = 数据.get("UserBasicInfo") or 数据.get("userBasicInfo") or {}
    if not isinstance(基本, dict) or not 基本.get("UserId"):
        raise 起点接口错误("anonymous_session")
    返回 = {
        "uid": str(基本.get("UserId") or 基本.get("userId")),
        "username": str(基本.get("NickName") or 基本.get("nickName") or ""),
        "checked_at": int(time.time()),
    }
    if 返回["uid"] != 设备.uid:
        raise 起点接口错误("identity_mismatch")
    return 返回
