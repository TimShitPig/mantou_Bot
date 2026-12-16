from __future__ import annotations

import asyncio
import base64
import ctypes
import hashlib
import json
import mimetypes
import os
import re
import stat
import time
import weakref
import xml.etree.ElementTree as ET
from email.utils import formatdate, parsedate_to_datetime
from pathlib import Path
from contextlib import nullcontext
from typing import Any, AsyncIterator, BinaryIO
from urllib.parse import urlsplit

import aiohttp
from astrbot.api import logger

from 功能文件.管理功能.网盘功能.网盘Cookie import (
    持久化刷新后的网盘Cookie,
    读取网盘Cookie,
)
from 功能文件.管理功能.网盘功能 import 网盘状态
from 功能文件.管理功能.网盘功能 import 交付计时, 网盘清理工具

基础接口地址 = "https://drive-m.quark.cn/1/clouddrive"
默认上传目录 = "/小说机器人"
App单片上传最大字节 = 2 * 1024 * 1024
PDS_ID = "ccp-sz3-zjk-1609940055"
目录列表每页数量 = 200
目录列表最大并发数 = 4
目录扫描完整性重试次数 = 3
目录扫描重试每页数量 = 100
账号上传最大并发数 = 8
目录缓存有效秒数 = 300
目录缓存最大条目 = 1024
连接池空闲秒数 = 30
文件可见重试次数 = 12
分享链接重试次数 = 12
查询失败重试次数 = 3
OSS分片上传尝试次数 = 3
OSS读取块字节 = 1024 * 1024
OSS默认分片字节 = 8 * 1024 * 1024
OSS分片字节下限 = 1024 * 1024
OSS分片字节上限 = 512 * 1024 * 1024
OSS最大分片数 = 10000
OSS默认分片并发 = 4
OSS最大分片并发 = 8
OSS账号分片并发 = 8
上传鉴权尝试次数 = 3
上传鉴权超时秒数 = 45
上传鉴权可重试状态 = frozenset({408, 429, 500, 502, 503, 504})
OSS可重试状态 = frozenset({408, 429, 500, 502, 503, 504})
OSS错误码白名单 = frozenset({
    "ServiceUnavailable", "InternalError", "RequestTimeout", "SlowDown",
    "RequestTimeTooSkewed", "AccessDenied", "SignatureDoesNotMatch",
    "InvalidAccessKeyId", "NoSuchUpload", "InvalidPart", "InvalidPartOrder",
    "BadDigest", "InvalidDigest", "CallbackFailed",
})
可重试查询路径 = frozenset({"/file/sort", "/task", "/share/mypage/detail"})
请求阶段 = {
    "/file/sort": "directory_list",
    "/file": "directory_create",
    "/file/upload/pre": "upload_pre",
    "/file/upload/getUploadUrls": "upload_part_auth",
    "/file/update/hash": "upload_hash",
    "/file/upload/auth": "upload_auth",
    "/file/upload/finish": "upload_finish",
    "/task": "task",
    "/share": "share_create",
    "/share/mypage/detail": "share_list",
    "/share/password": "share_link",
}
_夸克同名上传锁表 = globals().get("_夸克同名上传锁表")
if not isinstance(_夸克同名上传锁表, weakref.WeakValueDictionary):
    _夸克同名上传锁表 = weakref.WeakValueDictionary()
_夸克账号操作锁表 = globals().get("_夸克账号操作锁表")
if not isinstance(_夸克账号操作锁表, weakref.WeakValueDictionary):
    _夸克账号操作锁表 = weakref.WeakValueDictionary()
_夸克上传交接任务 = globals().get("_夸克上传交接任务")
if not isinstance(_夸克上传交接任务, dict):
    _夸克上传交接任务 = {}
_夸克目录缓存 = globals().get("_夸克目录缓存")
if not isinstance(_夸克目录缓存, dict):
    _夸克目录缓存 = {}
_夸克连接池表 = globals().get("_夸克连接池表")
if not isinstance(_夸克连接池表, dict):
    _夸克连接池表 = {}
_夸克分片额度表 = globals().get("_夸克分片额度表")
if not isinstance(_夸克分片额度表, weakref.WeakValueDictionary):
    _夸克分片额度表 = weakref.WeakValueDictionary()
浏览器请求头 = {
    "accept": "application/json, text/plain, */*",
    "content-type": "application/json",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
    ),
    "origin": "https://pan.quark.cn",
    "referer": "https://pan.quark.cn/",
}


class 夸克网盘请求错误(RuntimeError):
    def __init__(
        self,
        路径: str,
        *,
        HTTP状态: int | None = None,
        业务码: int | None = None,
        原因: str = "http_error",
        页码: int | None = None,
    ):
        self.阶段 = 请求阶段.get(路径, "api_request")
        self.HTTP状态 = HTTP状态
        self.业务码 = 业务码
        self.原因 = 原因
        self.页码 = 页码
        super().__init__(
            f"夸克网盘请求失败：阶段={self.阶段}, HTTP状态={HTTP状态}, "
            f"业务码={业务码}, 原因={原因}, 页码={页码}"
        )


class 夸克OSS请求错误(RuntimeError):
    def __init__(
        self, 阶段: str, *, HTTP状态: int | None = None,
        原因: str = "http_error", OSS码: str | None = None,
    ) -> None:
        self.阶段 = 阶段
        self.HTTP状态 = self.状态码 = HTTP状态
        self.业务码 = None
        self.原因 = 原因
        self.OSS码 = OSS码 if OSS码 in OSS错误码白名单 else None
        super().__init__(
            f"夸克OSS请求失败：stage={阶段}, http_status={HTTP状态}, "
            f"reason={原因}, oss_code={self.OSS码 or 'unknown'}"
        )


class _SHA1内部状态(ctypes.Structure):
    _fields_ = [
        ("h0", ctypes.c_uint32),
        ("h1", ctypes.c_uint32),
        ("h2", ctypes.c_uint32),
        ("h3", ctypes.c_uint32),
        ("h4", ctypes.c_uint32),
        ("缓冲区", ctypes.c_uint8 * 64),
        ("当前长度", ctypes.c_uint32),
        ("低位位数", ctypes.c_uint32),
        ("高位位数", ctypes.c_uint32),
    ]


async def 读取OSS错误码(响应: aiohttp.ClientResponse) -> str | None:
    """只解析完整且至多16 KiB的错误XML，不保留响应原文、票据或RequestId。"""
    内容 = bytearray()
    try:
        async with asyncio.timeout(10):
            while True:
                块 = await 响应.content.read(min(4096, 16385 - len(内容)))
                if not 块:
                    break
                内容.extend(块)
                if len(内容) > 16384:
                    return None
        root = ET.fromstring(内容)
    except (ET.ParseError, ValueError, aiohttp.ClientError, asyncio.TimeoutError):
        return None
    if root.tag.rsplit("}", 1)[-1] != "Error":
        return None
    for 节点 in root:
        if 节点.tag.rsplit("}", 1)[-1] == "Code":
            值 = (节点.text or "").strip()
            return 值 if 值 in OSS错误码白名单 else None
    return None


class 夸克网盘客户端:
    def __init__(self, cookie: str):
        self.cookie = 清理Cookie(cookie)
        self.session: aiohttp.ClientSession | None = None
        self.oss_session: aiohttp.ClientSession | None = None
        self._连接池: dict[str, Any] | None = None
        self.服务器时间偏移秒 = 0.0

    async def __aenter__(self) -> "夸克网盘客户端":
        await self.初始化()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.关闭()

    async def 初始化(self) -> None:
        await self.关闭()
        请求头 = dict(浏览器请求头)
        请求头["cookie"] = self.cookie
        self._连接池 = 获取夸克连接池()
        try:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=120),
                headers=请求头, connector=self._连接池["connector"], connector_owner=False,
            )
        except BaseException:
            释放夸克连接池(self._连接池)
            self._连接池 = None
            raise

    async def 关闭(self) -> None:
        会话, OSS会话, 连接池 = self.session, self.oss_session, self._连接池
        self.session = self.oss_session = self._连接池 = None
        try:
            if 会话 is not None:
                await 会话.close()
        finally:
            try:
                if OSS会话 is not None:
                    await OSS会话.close()
            finally:
                if 连接池 is not None:
                    释放夸克连接池(连接池)

    async def 上传文件并创建分享(
        self, 本地路径: str | Path, 文件名: str, 上传目录: str
    ) -> str:
        上传目录 = 网盘清理工具.生成每日上传目录(上传目录)
        上传锁 = 获取夸克同名上传锁(self.cookie, 上传目录, 文件名)
        交付计时.设置网盘("夸克网盘")
        开始排队 = time.perf_counter()
        async with 上传锁:
            # 不同文件共用账号并发额度，同名文件仍完整串行至分享确认。
            async with 获取夸克账号操作锁(self.cookie):
                交付计时.记录排队(开始排队)
                with 交付计时.阶段("夸克准备"):
                    目录ID, 文件信息 = await self._并行准备上传(Path(本地路径), 上传目录)
                with 交付计时.阶段("夸克上传"):
                    文件ID = await self.上传文件(
                        本地路径, 目录ID, 文件名, 允许同名回查=False, 文件信息=文件信息,
                    )
                if not 文件ID:
                    raise RuntimeError("夸克网盘上传后没有返回文件ID")
            with 交付计时.阶段("夸克分享"):
                分享链接 = await self.创建分享(文件ID, 文件名)
            if not 分享链接:
                raise RuntimeError("夸克网盘没有返回分享链接")
            return 分享链接

    async def _并行准备上传(
        self, 路径: Path, 上传目录: str,
    ) -> tuple[str, tuple[os.stat_result, str, str]]:
        async def 解析目录() -> str:
            with 交付计时.阶段("夸克目录"):
                return await self.确保目录路径(上传目录)

        # 目录请求和本地读盘无依赖，仍在同名锁和账号额度内完成。
        目录任务 = asyncio.create_task(解析目录())
        try:
            文件信息 = await _准备上传文件(路径)
            return await 目录任务, 文件信息
        except BaseException:
            目录任务.cancel()
            await asyncio.gather(目录任务, return_exceptions=True)
            raise

    async def 确保目录路径(self, 上传目录: str) -> str:
        当前目录ID = "0"
        for 目录名 in 拆分上传目录(上传目录):
            当前目录ID = await self.确保文件夹(目录名, 当前目录ID)
        return 当前目录ID

    async def 确保文件夹(self, 目录名: str, 父目录ID: str) -> str:
        缓存键 = (asyncio.get_running_loop(), 获取夸克账号摘要(self.cookie), str(父目录ID), 目录名)
        async with 网盘清理工具.获取目录创建锁(self.cookie, 父目录ID, 目录名):
            当前时间 = time.monotonic()
            缓存 = _夸克目录缓存.get(缓存键)
            if 缓存 and 缓存[1] > 当前时间:
                return 缓存[0]
            _夸克目录缓存.pop(缓存键, None)
            文件ID = await self._确保文件夹(目录名, 父目录ID)
            if 文件ID:
                for 键, 值 in list(_夸克目录缓存.items()):
                    if 值[1] <= 当前时间 or 键[0].is_closed():
                        _夸克目录缓存.pop(键, None)
                if len(_夸克目录缓存) >= 目录缓存最大条目:
                    _夸克目录缓存.pop(min(_夸克目录缓存, key=lambda 键: _夸克目录缓存[键][1]), None)
                _夸克目录缓存[缓存键] = (文件ID, time.monotonic() + 目录缓存有效秒数)
            return 文件ID

    async def _确保文件夹(self, 目录名: str, 父目录ID: str) -> str:
        已有ID = await self.查找文件夹ID(目录名, 父目录ID)
        if 已有ID:
            return 已有ID
        目录冲突: 夸克网盘请求错误 | None = None
        try:
            数据 = await self.请求JSON(
                "POST",
                "/file",
                json_data={
                    "pdir_fid": str(父目录ID),
                    "file_name": 目录名,
                    "dir_path": "",
                    "dir_init_lock": False,
                },
            )
        except 夸克网盘请求错误 as 异常:
            if 异常.业务码 != 23008:
                raise
            目录冲突 = 异常
        else:
            if not 接口成功(数据):
                raise RuntimeError(f"夸克网盘创建目录失败：{限制文本长度(数据)}")
            文件ID = 读取文件ID(数据.get("data"))
            if 文件ID:
                return 文件ID
        for 尝试次数 in range(1, 文件可见重试次数 + 1):
            await asyncio.sleep(计算等待秒数(尝试次数))
            文件ID = await self.查找文件夹ID(目录名, 父目录ID)
            if 文件ID:
                return 文件ID
        if 目录冲突 is not None:
            raise 目录冲突
        raise RuntimeError("夸克网盘创建目录后没有返回文件ID")

    async def 查找文件夹ID(self, 目录名: str, 父目录ID: str) -> str:
        for 项目 in await self.列出目录全部项目(父目录ID):
            if 是文件夹项目(项目) and 读取文件名(项目) == 目录名:
                return 读取文件ID(项目)
        return ""

    async def 列出目录全部项目(
        self, 父目录ID: str, *, _完整性重试次数: int = 0,
        _串行扫描: bool = False,
    ) -> list[dict[str, Any]]:
        class 扫描不一致(RuntimeError):
            def __init__(self, 原因: str, 页码: int, 已收集: int, 总数: int | None):
                self.原因, self.页码 = 原因, 页码
                self.已收集, self.总数 = 已收集, 总数

        async def 请求目录页(
            页码: int, 每页数量: int,
        ) -> tuple[list[dict[str, Any]], int | None, int]:
            数据 = await self.请求JSON(
                "GET", "/file/sort",
                params={
                    "pdir_fid": str(父目录ID),
                    "_page": 页码,
                    "_size": 每页数量,
                    "_fetch_total": 1,
                    "_fetch_sub_dirs": 0,
                    # 更新时间会随远端操作变化，不适合作为偏移分页的排序。
                    "_sort": "file_type:asc,file_name:asc",
                    "fetch_all_file": 1,
                    "fetch_risk_file_name": 1,
                },
            )
            if not 接口成功(数据):
                raise RuntimeError(f"夸克网盘目录列表获取失败：{限制文本长度(数据)}")
            数据主体 = 数据.get("data")
            if not isinstance(数据主体, dict):
                raise RuntimeError("夸克网盘目录响应缺少有效数据主体")
            项目列表 = 数据主体.get("list")
            if not isinstance(项目列表, list):
                raise RuntimeError("夸克网盘目录响应缺少有效列表")
            元数据字段: dict[str, int] = {}
            for 主体 in (数据主体, 数据):
                if "metadata" not in 主体:
                    continue
                元数据 = 主体["metadata"]
                if not isinstance(元数据, dict):
                    raise RuntimeError("夸克网盘目录元数据无效")
                for 字段 in ("_total", "total", "total_count", "total_num", "_page", "_size", "_count"):
                    值 = 元数据.get(字段)
                    if 值 is None:
                        continue
                    if type(值) is int and 值 >= 0:
                        数值 = 值
                    elif isinstance(值, str) and re.fullmatch(r"[0-9]+", 值):
                        数值 = int(值)
                    else:
                        raise RuntimeError("夸克网盘目录分页元数据无效")
                    键 = "_total" if 字段 in {"total", "total_count", "total_num"} else 字段
                    if 键 in 元数据字段 and 元数据字段[键] != 数值:
                        raise RuntimeError("夸克网盘目录分页元数据不一致")
                    元数据字段[键] = 数值
            总数 = 元数据字段.get("_total")
            实际页宽 = 元数据字段.get("_size", 每页数量)
            if 实际页宽 < 1 or 实际页宽 > 每页数量:
                raise RuntimeError("夸克网盘目录分页大小无效")
            if 元数据字段.get("_page", 页码) != 页码:
                raise 扫描不一致("page_mismatch", 页码, 0, 总数)
            if 元数据字段.get("_count", len(项目列表)) != len(项目列表):
                raise 扫描不一致("count_mismatch", 页码, 0, 总数)
            if len(项目列表) > 实际页宽 or (总数 is not None and len(项目列表) > 总数):
                raise 扫描不一致("page_overflow", 页码, len(项目列表), 总数)
            页内ID: set[str] = set()
            for 项目 in 项目列表:
                if not isinstance(项目, dict) or not 读取文件ID(项目).strip():
                    raise RuntimeError("夸克网盘目录项目结构或文件ID无效")
                文件ID = 读取文件ID(项目)
                if 文件ID in 页内ID:
                    raise 扫描不一致("duplicate_id", 页码, len(页内ID), 总数)
                页内ID.add(文件ID)
            return 项目列表, 总数, 实际页宽

        for 轮次 in range(_完整性重试次数, 目录扫描完整性重试次数 + 1):
            串行 = _串行扫描 or 轮次 > 0
            请求页宽 = 目录扫描重试每页数量 if 串行 else 目录列表每页数量
            结果: list[dict[str, Any]] = []
            已见ID: set[str] = set()
            总数量: int | None = None
            try:
                首页项目, 总数量, 实际页宽 = await 请求目录页(1, 请求页宽)
                前页未满 = False

                def 合并页面(
                    页码: int, 页面: tuple[list[dict[str, Any]], int | None, int],
                ) -> bool:
                    nonlocal 前页未满
                    项目列表, 页总数, 页宽 = 页面
                    if 页宽 != 实际页宽 or 页总数 != 总数量:
                        raise 扫描不一致("metadata_changed", 页码, len(结果), 页总数)
                    if 总数量 is None and 前页未满 and 项目列表:
                        raise 扫描不一致("short_page_followed_by_data", 页码, len(结果), None)
                    for 项目 in 项目列表:
                        文件ID = 读取文件ID(项目)
                        if 文件ID in 已见ID:
                            raise 扫描不一致("duplicate_id", 页码, len(结果), 总数量)
                        已见ID.add(文件ID)
                        结果.append(项目)
                    if 总数量 is not None:
                        预期数量 = min(实际页宽, max(0, 总数量 - (页码 - 1) * 实际页宽))
                        if len(项目列表) != 预期数量 or len(结果) > 总数量:
                            raise 扫描不一致("incomplete_page", 页码, len(结果), 总数量)
                        return len(结果) == 总数量
                    # 没有总数时必须继续至空页，不能把短页当作扫描终点。
                    前页未满 = len(项目列表) < 实际页宽
                    return not 项目列表

                已完成 = 合并页面(1, (首页项目, 总数量, 实际页宽))
                页码 = 2
                while not 已完成:
                    if not 串行 and 总数量 is not None:
                        总页数 = (总数量 + 实际页宽 - 1) // 实际页宽
                        页码列表 = list(range(页码, min(页码 + 目录列表最大并发数, 总页数 + 1)))
                        批次结果 = await asyncio.gather(
                            *(请求目录页(值, 实际页宽) for 值 in 页码列表),
                            return_exceptions=True,
                        )
                        if any(isinstance(响应, asyncio.CancelledError) for 响应 in 批次结果):
                            raise asyncio.CancelledError
                        # HTTP/业务失败保留原来的错误，不把它们当成目录不一致。
                        for 响应 in 批次结果:
                            if isinstance(响应, BaseException) and not isinstance(响应, 扫描不一致):
                                raise 响应
                        for 响应 in 批次结果:
                            if isinstance(响应, 扫描不一致):
                                raise 响应
                        for 当前页, 页面 in zip(页码列表, 批次结果):
                            已完成 = 合并页面(当前页, 页面)
                        页码 += len(页码列表)
                    else:
                        已完成 = 合并页面(页码, await 请求目录页(页码, 实际页宽))
                        页码 += 1
                # 总数相同仍可能换入/换出；复验首页，不拼接不同轮次的旧页面。
                复查首页, 复查总数, 复查页宽 = await 请求目录页(1, 实际页宽)
                if (
                    复查总数 != 总数量 or 复查页宽 != 实际页宽
                    or [读取文件ID(项目) for 项目 in 复查首页]
                    != [读取文件ID(项目) for 项目 in 首页项目]
                ):
                    raise 扫描不一致("head_changed", 1, len(结果), 复查总数)
                return 结果
            except 扫描不一致 as 异常:
                if 轮次 >= 目录扫描完整性重试次数:
                    logger.warning(
                        "夸克网盘目录扫描仍不完整，停止使用部分结果："
                        "page=%s, collected=%s, reported_total=%s, reason=%s",
                        异常.页码, 异常.已收集, 异常.总数, 异常.原因,
                    )
                    raise RuntimeError("夸克网盘目录扫描不完整，已停止后续文件操作") from None
                logger.info(
                    "夸克网盘目录扫描不一致，退避后从首页串行重扫："
                    "page=%s, collected=%s, reported_total=%s, reason=%s, attempt=%s/%s",
                    异常.页码, 异常.已收集, 异常.总数, 异常.原因,
                    轮次 + 1, 目录扫描完整性重试次数,
                )
                await asyncio.sleep(0.5 * 2 ** 轮次)
        raise RuntimeError("夸克网盘目录扫描不完整，已停止后续文件操作")


    async def 上传文件(
        self, 本地路径: str | Path, 父目录ID: str, 文件名: str,
        *, 允许同名回查: bool = True,
        文件信息: tuple[os.stat_result, str, str] | None = None,
    ) -> str:
        路径 = Path(本地路径)
        文件状态, MD5, SHA1 = 文件信息 or await _准备上传文件(路径)
        _核对上传文件(文件状态, 路径.stat())
        文件大小 = 文件状态.st_size
        内容类型 = mimetypes.guess_type(文件名)[0] or "application/octet-stream"
        if 文件大小 <= App单片上传最大字节:
            return await self.上传App单片文件(路径, 父目录ID, 文件名, MD5, SHA1, 文件状态, 内容类型)
        try:
            with 交付计时.阶段("夸克预上传"):
                预上传数据 = await self.请求JSON(
                    "POST",
                    "/file/upload/pre",
                    json_data={
                        "ccp_hash_update": True,
                        "parallel_upload": True,
                        "pdir_fid": str(父目录ID),
                        "dir_name": "",
                        "size": 文件大小,
                        "file_name": 文件名,
                        "format_type": 内容类型,
                        "l_updated_at": int(文件状态.st_mtime * 1000),
                        "l_created_at": int(文件状态.st_ctime * 1000),
                    },
                )
            if not 接口成功(预上传数据):
                raise RuntimeError(f"夸克网盘预上传失败：{限制文本长度(预上传数据)}")
        except Exception:
            清除夸克目录缓存(self.cookie)
            raise
        上传参数 = (
            预上传数据.get("data") if isinstance(预上传数据.get("data"), dict) else {}
        )
        任务ID = str(上传参数.get("task_id") or "")
        对象键 = str(上传参数.get("obj_key") or "")
        存储桶 = str(上传参数.get("bucket") or "")
        上传ID = str(上传参数.get("upload_id") or "")
        if not all((任务ID, 对象键, 存储桶, 上传ID)):
            raise RuntimeError(f"夸克网盘预上传参数不完整：{限制文本长度(预上传数据)}")

        with 交付计时.阶段("夸克秒传检查"):
            秒传数据 = await self.请求JSON(
                "POST",
                "/file/update/hash",
                json_data={"task_id": 任务ID, "md5": MD5, "sha1": SHA1},
            )
        秒传结果 = (
            秒传数据.get("data") if isinstance(秒传数据.get("data"), dict) else {}
        )
        if 接口成功(秒传数据) and 解析布尔值(秒传结果.get("finish")):
            文件ID = 读取文件ID(秒传结果)
            if not 文件ID and not 允许同名回查:
                文件ID = 读取文件ID(上传参数)
                if not 文件ID:
                    raise 夸克网盘请求错误("/file/update/hash", 原因="upload_file_id_missing")
            return 文件ID or await self.等待文件可见(文件名, 父目录ID, 文件大小)

        分片字节, 分片并发 = 解析OSS分片参数(预上传数据, 上传参数, 文件大小)
        if 分片字节:
            分片数 = (文件大小 + 分片字节 - 1) // 分片字节
            ETags: list[str] | None = None
            try:
                with 交付计时.阶段("OSS分片含授权"):
                    ETags = await self.上传OSS多分片(
                        路径, 上传参数, 文件状态, 分片字节, 分片并发, 分片数)
            except Exception as 异常:
                # 分片不被服务端接受时退回已实测的单分片流程；不重放预上传。
                logger.warning(
                    "夸克OSS多分片上传失败，回退单分片：parts=%s, error=%s, "
                    "stage=%s, http_status=%s, reason=%s, oss_code=%s",
                    分片数, type(异常).__name__,
                    getattr(异常, "阶段", "unknown"),
                    getattr(异常, "HTTP状态", None),
                    getattr(异常, "原因", "unknown"),
                    getattr(异常, "OSS码", None) or "unknown",
                )
            if ETags is None:
                with 交付计时.阶段("OSS分片含授权"):
                    ETag = await self.上传OSS单分片(路径, MD5, 上传参数, 文件状态)
                with 交付计时.阶段("OSS合并含授权"):
                    await self.完成OSS单分片(ETag, 上传参数)
            else:
                with 交付计时.阶段("OSS合并含授权"):
                    await self.完成OSS多分片(ETags, 上传参数)
        else:
            with 交付计时.阶段("OSS分片含授权"):
                ETag = await self.上传OSS单分片(路径, MD5, 上传参数, 文件状态)
            with 交付计时.阶段("OSS合并含授权"):
                await self.完成OSS单分片(ETag, 上传参数)
        with 交付计时.阶段("夸克完成确认"):
            完成数据 = await self.请求JSON(
                "POST",
                "/file/upload/finish",
                json_data={"task_id": 任务ID, "obj_key": 对象键},
            )
        if not 接口成功(完成数据):
            raise RuntimeError(f"夸克网盘完成上传失败：{限制文本长度(完成数据)}")
        文件ID = 读取文件ID(完成数据.get("data"))
        if not 文件ID and not 允许同名回查:
            文件ID = 读取文件ID(上传参数)
            if not 文件ID:
                raise 夸克网盘请求错误("/file/upload/finish", 原因="upload_file_id_missing")
        return 文件ID or await self.等待文件可见(文件名, 父目录ID, 文件大小)

    async def 上传App单片文件(
        self, 路径: Path, 父目录ID: str, 文件名: str, MD5: str, SHA1: str,
        文件状态: Any, 内容类型: str,
    ) -> str:
        # App 小文件 std 流程直接在 pre 带哈希，省去 hash/auth 和客户端 XML 合并。
        try:
            数据 = await self.请求JSON("POST", "/file/upload/pre", json_data={
                "pdir_fid": str(父目录ID), "file_name": 文件名, "size": 文件状态.st_size,
                "format_type": 内容类型, "fetch_file_name": True,
                "l_updated_at": int(文件状态.st_mtime * 1000),
                "l_created_at": int(文件状态.st_ctime * 1000),
                "md5": base64.b64encode(bytes.fromhex(MD5)).decode("ascii"),
                "sha1": SHA1, "source_file_sha1": SHA1,
                "header_ver": "v4", "pds_version": "std", "upload_type": "single_part",
                "parallel_upload": False, "ccp_hash_update": False,
                "part_info_list": [{"content_type": "application/octet-stream",
                                    "part_number": 1, "part_size": 文件状态.st_size}],
            })
        except Exception:
            清除夸克目录缓存(self.cookie)
            raise
        参数 = 数据.get("data")
        if not isinstance(参数, dict):
            raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_response")
        文件ID = 读取文件ID(参数)
        if 解析布尔值(参数.get("finish")):
            if not 文件ID:
                raise 夸克网盘请求错误("/file/upload/pre", 原因="upload_file_id_missing")
            return 文件ID
        if not all(isinstance(参数.get(键), str) and 参数[键] for 键 in ("task_id", "upload_id")):
            raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_response")
        with 交付计时.阶段("单片传输"):
            ETag = await self.上传App签名单片(路径, 参数, MD5, 文件状态.st_size)
        完成数据 = await self.请求JSON("POST", "/file/upload/finish", json_data={
            "task_id": 参数["task_id"], "pds_version": "std", "fetch_file_name": True,
            # App finish 要求带引号的原始 ETag；去掉引号会触发 43001。
            "part_info_list": [{"part_number": 1, "etag": ETag}],
        })
        文件ID = 读取文件ID(完成数据.get("data"))
        if not 文件ID:
            raise 夸克网盘请求错误("/file/upload/finish", 原因="upload_file_id_missing")
        return 文件ID

    async def 刷新App单片签名(self, 参数: dict[str, Any], MD5: str, 文件大小: int) -> dict[str, Any]:
        请求体 = {
            "task_id": 参数["task_id"], "upload_id": 参数["upload_id"], "header_ver": "v4",
            "part_info_list": [{"part_number": 1, "part_size": 文件大小,
                                "content_md5": base64.b64encode(bytes.fromhex(MD5)).decode("ascii"),
                                "content_type": "application/octet-stream"}],
        }
        for 次数 in range(1, 上传鉴权尝试次数 + 1):
            try:
                数据 = await asyncio.wait_for(
                    self.请求JSON("POST", "/file/upload/getUploadUrls", json_data=请求体),
                    timeout=上传鉴权超时秒数,
                )
            except (aiohttp.ClientSSLError, aiohttp.ServerFingerprintMismatch):
                raise 夸克网盘请求错误("/file/upload/getUploadUrls", 原因="tls_error") from None
            except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError, asyncio.TimeoutError) as 异常:
                错误 = 夸克网盘请求错误("/file/upload/getUploadUrls", 原因=(
                    "timeout" if isinstance(异常, asyncio.TimeoutError) else "network_error"))
            except 夸克网盘请求错误 as 异常:
                if 异常.HTTP状态 not in 上传鉴权可重试状态:
                    raise
                错误 = 异常
            else:
                主体 = 数据.get("data")
                if not isinstance(主体, dict) or not isinstance(主体.get("upload_urls"), list):
                    raise 夸克网盘请求错误("/file/upload/getUploadUrls", 原因="invalid_auth_response")
                return {**参数, "headers": 主体.get("headers"), "part_info_list": 主体["upload_urls"]}
            if 次数 >= 上传鉴权尝试次数:
                raise 错误 from None
            logger.warning("夸克App分片授权失败重试：stage=%s, http_status=%s, reason=%s, attempt=%s/%s",
                           错误.阶段, 错误.HTTP状态, 错误.原因, 次数, 上传鉴权尝试次数)
            await asyncio.sleep((3.0 if 错误.HTTP状态 == 429 else 1.0) * 2 ** (次数 - 1))
        raise 夸克网盘请求错误("/file/upload/getUploadUrls", 原因="invalid_auth_response")

    async def 上传App签名单片(self, 路径: Path, 参数: dict[str, Any], MD5: str, 文件大小: int) -> str:
        会话 = self.获取OSS会话()
        if getattr(会话, "_retry_connection", False):
            会话._retry_connection = False
        已校准时间 = False
        失败次数 = 0
        while True:
            if 失败次数 or 已校准时间:
                参数 = await self.刷新App单片签名(参数, MD5, 文件大小)
            地址, 请求头 = 解析App单片上传参数(参数, 文件大小)
            try:
                with 路径.open("rb") as 文件:
                    async with 会话.put(地址, data=文件, headers=请求头, allow_redirects=False) as 响应:
                        if 响应.status in (200, 201):
                            值 = str(响应.headers.get("ETag") or "").strip()
                            if re.fullmatch(r'"[0-9a-fA-F]{32}"', 值):
                                return 值
                            if re.fullmatch(r"[0-9a-fA-F]{32}", 值):
                                return '"' + 值 + '"'
                            raise 夸克OSS请求错误("oss_part_upload", 原因="invalid_etag")
                        OSS码 = await 读取OSS错误码(响应)
                        if not 已校准时间 and 响应.status == 403 and OSS码 == "RequestTimeTooSkewed":
                            self.同步服务器时间(响应.headers)
                            已校准时间 = True
                            continue
                        错误 = 夸克OSS请求错误("oss_part_upload", HTTP状态=响应.status, OSS码=OSS码)
                        if 响应.status not in OSS可重试状态:
                            raise 错误
            except (aiohttp.ClientSSLError, aiohttp.ServerFingerprintMismatch):
                raise 夸克OSS请求错误("oss_part_upload", 原因="tls_error") from None
            except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError, asyncio.TimeoutError) as 异常:
                错误 = 夸克OSS请求错误("oss_part_upload", 原因=(
                    "timeout" if isinstance(异常, asyncio.TimeoutError) else "network_error"))
            失败次数 += 1
            if 失败次数 >= OSS分片上传尝试次数:
                raise 错误 from None
            logger.warning("夸克App分片上传失败重试：stage=%s, http_status=%s, reason=%s, oss_code=%s, attempt=%s/%s",
                           错误.阶段, 错误.HTTP状态, 错误.原因, 错误.OSS码 or "unknown", 失败次数, OSS分片上传尝试次数)
            await asyncio.sleep((3.0 if 错误.HTTP状态 == 429 else 1.0) * 2 ** (失败次数 - 1))

    async def 上传OSS单分片(
        self, 路径: Path, MD5: str, 上传参数: dict[str, Any], 文件状态: os.stat_result,
    ) -> str:
        交付计时.记录OSS准备(文件状态.st_size, 1)
        ETag = await self.上传OSS分片(
            路径, 上传参数, 文件状态, 1, 0, 文件状态.st_size, 回退ETag=MD5, 计时=True)
        交付计时.确认OSS传输()
        return ETag

    async def 上传OSS多分片(
        self, 路径: Path, 上传参数: dict[str, Any], 文件状态: os.stat_result,
        分片字节: int, 分片并发: int, 分片数: int,
    ) -> list[str]:
        分片并发 = max(1, min(分片并发, OSS最大分片并发, 分片数))
        账号额度 = 获取夸克分片额度(self.cookie)
        交付计时.记录OSS准备(文件状态.st_size, 分片数)
        哈希上下文列表 = await asyncio.to_thread(
            计算SHA1哈希上下文, 路径, 分片字节, 分片数
        )

        async def 传一片(序号: int) -> str:
            async with 账号额度:
                return await self.上传OSS分片(
                    路径, 上传参数, 文件状态, 序号,
                    (序号 - 1) * 分片字节,
                    min(分片字节, 文件状态.st_size - (序号 - 1) * 分片字节),
                    哈希上下文=(
                        "" if 序号 == 1 else 哈希上下文列表[序号 - 2]
                    ),
                )

        # 分片并发受账号总额度约束；失败只重试同一分片，不重放预上传/合并/完成。
        额度 = asyncio.Semaphore(分片并发)

        async def 受限传一片(序号: int) -> str:
            async with 额度:
                return await 传一片(序号)

        任务 = [asyncio.create_task(受限传一片(序号)) for 序号 in range(1, 分片数 + 1)]
        try:
            with 交付计时.阶段("OSS分片PUT"):
                结果 = await asyncio.gather(*任务)
        except BaseException:
            for 单任务 in 任务:
                if not 单任务.done():
                    单任务.cancel()
            await asyncio.gather(*任务, return_exceptions=True)
            raise
        交付计时.确认OSS传输()
        return 结果

    async def 上传OSS分片(
        self, 路径: Path, 上传参数: dict[str, Any], 文件状态: os.stat_result,
        分片号: int, 起始偏移: int, 分片大小: int, *, 回退ETag: str = "", 计时: bool = False,
        哈希上下文: str = "",
    ) -> str:
        存储桶 = str(上传参数.get("bucket") or "")
        对象键 = str(上传参数.get("obj_key") or "")
        上传ID = str(上传参数.get("upload_id") or "")
        PDS编号 = str(上传参数.get("pds_id") or PDS_ID)
        OSS用户代理 = "aliyun-sdk-js/1.0.0 Chrome 150.0.0.0 on Windows 10 64-bit"
        内容类型 = mimetypes.guess_type(路径.name)[0] or "application/octet-stream"
        地址 = f"https://{存储桶}.pds.quark.cn/{对象键}?partNumber={分片号}&uploadId={上传ID}"
        已校准时间 = False
        失败次数 = 0
        会话 = self.获取OSS会话()
        # aiohttp新版本会隐式重发PUT并复用已耗尽文件流；由本层重开文件、刷新签名。
        if getattr(会话, "_retry_connection", False):
            会话._retry_connection = False
        while True:
            当前时间 = self.获取OSS时间()
            哈希上下文行 = f"x-oss-hash-ctx:{哈希上下文}\n" if 哈希上下文 else ""
            鉴权元数据 = (
                f"PUT\n\n{内容类型}\n{当前时间}\n"
                f"x-oss-date:{当前时间}\n"
                f"{哈希上下文行}"
                f"x-oss-user-agent:{OSS用户代理}\n"
                f"/{PDS编号}/{存储桶}/{对象键}?partNumber={分片号}&uploadId={上传ID}"
            )
            with 交付计时.阶段("OSS分片授权"):
                鉴权键 = await self.获取上传鉴权(上传参数, 鉴权元数据)
            请求头 = {
                "authorization": 鉴权键,
                "content-length": str(分片大小),
                "x-oss-date": 当前时间,
                "x-oss-user-agent": OSS用户代理,
                "content-type": 内容类型,
            }
            if 哈希上下文:
                请求头["x-oss-hash-ctx"] = 哈希上下文
            阶段 = 交付计时.阶段("OSS分片PUT") if 计时 else nullcontext()
            try:
                # UploadPart以uploadId+partNumber覆盖同一分片；每次重开文件，禁止重放预上传/合并/分享。
                with 路径.open("rb") as 文件:
                    _核对上传文件(文件状态, os.fstat(文件.fileno()))
                    文件.seek(起始偏移)
                    交付计时.记录OSS分片尝试()
                    with 阶段:
                        async with 会话.put(
                            地址, data=_读取OSS文件块(文件, 分片大小),
                            headers=请求头, allow_redirects=False,
                        ) as 响应:
                            if 响应.status in (200, 201):
                                _核对上传文件(文件状态, os.fstat(文件.fileno()))
                                _核对上传文件(文件状态, 路径.stat())
                                ETag = 提取ETag(响应.headers) or 回退ETag
                                if not ETag:
                                    raise 夸克OSS请求错误("oss_part_upload", 原因="invalid_etag")
                                return ETag
                            OSS码 = await 读取OSS错误码(响应)
                            if not 已校准时间 and 响应.status == 403 and OSS码 == "RequestTimeTooSkewed":
                                self.同步服务器时间(响应.headers)
                                已校准时间 = True
                                continue
                            错误 = 夸克OSS请求错误(
                                "oss_part_upload", HTTP状态=响应.status, OSS码=OSS码,
                            )
                            if 响应.status not in OSS可重试状态:
                                raise 错误
            except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError, asyncio.TimeoutError) as 异常:
                错误 = 夸克OSS请求错误(
                    "oss_part_upload", 原因="timeout" if isinstance(异常, asyncio.TimeoutError) else "network_error",
                )
            失败次数 += 1
            if 失败次数 >= OSS分片上传尝试次数:
                raise 错误 from None
            logger.warning(
                "夸克OSS分片上传失败重试：stage=%s, http_status=%s, reason=%s, oss_code=%s, attempt=%s/%s",
                错误.阶段, 错误.HTTP状态, 错误.原因, 错误.OSS码 or "unknown",
                失败次数, OSS分片上传尝试次数,
            )
            with 交付计时.阶段("OSS分片退避"):
                await asyncio.sleep((3.0 if 错误.HTTP状态 == 429 else 1.0) * 2 ** (失败次数 - 1))

    async def 完成OSS单分片(self, ETag: str, 上传参数: dict[str, Any]) -> None:
        await self.完成OSS分片([ETag], 上传参数)

    async def 完成OSS多分片(self, ETags: list[str], 上传参数: dict[str, Any]) -> None:
        await self.完成OSS分片(ETags, 上传参数)

    async def 完成OSS分片(self, ETags: list[str], 上传参数: dict[str, Any]) -> None:
        存储桶 = str(上传参数.get("bucket") or "")
        对象键 = str(上传参数.get("obj_key") or "")
        上传ID = str(上传参数.get("upload_id") or "")
        PDS编号 = str(上传参数.get("pds_id") or PDS_ID)
        OSS用户代理 = "aliyun-sdk-js/1.0.0 Chrome 150.0.0.0 on Windows 10 64-bit"
        回调文本 = 规范化回调文本(上传参数.get("callback"))
        回调编码 = base64.b64encode(回调文本.encode("utf-8")).decode("ascii")
        if not ETags:
            raise 夸克OSS请求错误("oss_complete", 原因="invalid_etag")
        分片XML = []
        for 序号, ETag in enumerate(ETags, 1):
            规范ETag = str(ETag or "").strip().strip('"')
            if not re.fullmatch(r"[0-9a-fA-F]{32}", 规范ETag):
                raise 夸克OSS请求错误("oss_complete", 原因="invalid_etag")
            规范ETag = 规范ETag.upper()
            分片XML.append(
                "<Part>\n"
                f"<PartNumber>{序号}</PartNumber>\n"
                f'<ETag>"{规范ETag}"</ETag>\n'
                "</Part>\n"
            )
        XML正文 = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            "<CompleteMultipartUpload>\n"
            + "".join(分片XML)
            + "</CompleteMultipartUpload>"
        )
        XML字节 = XML正文.encode("utf-8")
        内容MD5 = base64.b64encode(hashlib.md5(XML字节).digest()).decode("ascii")
        地址 = f"https://{存储桶}.pds.quark.cn/{对象键}?uploadId={上传ID}"
        for 尝试次数 in range(2):
            当前时间 = self.获取OSS时间()
            鉴权元数据 = (
                f"POST\n{内容MD5}\napplication/xml\n{当前时间}\n"
                f"x-oss-callback:{回调编码}\n"
                f"x-oss-date:{当前时间}\n"
                f"x-oss-user-agent:{OSS用户代理}\n"
                f"/{PDS编号}/{存储桶}/{对象键}?uploadId={上传ID}"
            )
            with 交付计时.阶段("OSS合并授权"):
                鉴权键 = await self.获取上传鉴权(上传参数, 鉴权元数据)
            请求头 = {
                "authorization": 鉴权键,
                "content-md5": 内容MD5,
                "content-type": "application/xml",
                "x-oss-date": 当前时间,
                "x-oss-user-agent": OSS用户代理,
                "x-oss-callback": 回调编码,
            }
            会话 = self.获取OSS会话()
            async with 会话.post(
                地址, data=XML字节, headers=请求头, allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=120),
            ) as 响应:
                if 响应.status in (200, 201):
                    return
                OSS码 = await 读取OSS错误码(响应)
                if 响应.status == 203 and OSS码 == "CallbackFailed":
                    logger.warning(
                        "夸克网盘OSS合并分片回调未确认，继续请求上传完成：status=%s",
                        响应.status,
                    )
                    return
                if 尝试次数 == 0 and 响应.status == 403 and OSS码 == "RequestTimeTooSkewed":
                    self.同步服务器时间(响应.headers)
                    continue
                raise 夸克OSS请求错误(
                    "oss_complete", HTTP状态=响应.status, OSS码=OSS码,
                )
        raise 夸克OSS请求错误("oss_complete", 原因="clock_skew")

    async def 获取上传鉴权(self, 上传参数: dict[str, Any], 鉴权元数据: str) -> str:
        # 这里只为同一上传任务取得签名，不提交文件、合并或分享写入。
        鉴权参数 = {
            "task_id": 上传参数.get("task_id"),
            "auth_info": 上传参数.get("auth_info"),
            "auth_meta": 鉴权元数据,
        }
        for 尝试次数 in range(1, 上传鉴权尝试次数 + 1):
            try:
                数据 = await asyncio.wait_for(
                    self.请求JSON("POST", "/file/upload/auth", json_data=鉴权参数),
                    timeout=上传鉴权超时秒数,
                )
            except (aiohttp.ClientSSLError, aiohttp.ServerFingerprintMismatch):
                raise 夸克网盘请求错误("/file/upload/auth", 原因="tls_error") from None
            except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError, asyncio.TimeoutError) as 异常:
                错误 = 夸克网盘请求错误(
                    "/file/upload/auth",
                    原因="timeout" if isinstance(异常, asyncio.TimeoutError) else "network_error",
                )
            except 夸克网盘请求错误 as 异常:
                if 异常.HTTP状态 not in 上传鉴权可重试状态:
                    raise
                错误 = 异常
            else:
                if not 接口成功(数据):
                    raise 夸克网盘请求错误("/file/upload/auth", 原因="business_error")
                鉴权数据 = 数据.get("data")
                鉴权键 = 鉴权数据.get("auth_key") if isinstance(鉴权数据, dict) else None
                if not isinstance(鉴权键, str) or not 鉴权键:
                    raise 夸克网盘请求错误("/file/upload/auth", 原因="invalid_auth_response")
                return 鉴权键
            if 尝试次数 >= 上传鉴权尝试次数:
                raise 错误 from None
            logger.warning(
                "夸克网盘上传授权失败重试：stage=%s, http_status=%s, code=%s, reason=%s, attempt=%s/%s",
                错误.阶段, 错误.HTTP状态, 错误.业务码, 错误.原因,
                尝试次数, 上传鉴权尝试次数,
            )
            with 交付计时.阶段("OSS授权退避"):
                await asyncio.sleep((3.0 if 错误.HTTP状态 == 429 else 1.0) * 2 ** (尝试次数 - 1))

    async def 等待文件可见(self, 文件名: str, 父目录ID: str, 文件大小: int) -> str:
        for 尝试次数 in range(1, 文件可见重试次数 + 1):
            for 项目 in await self.列出目录全部项目(父目录ID):
                if 是文件夹项目(项目) or 读取文件名(项目) != 文件名:
                    continue
                if 文件大小匹配(项目, 文件大小):
                    文件ID = 读取文件ID(项目)
                    if 文件ID:
                        return 文件ID
            await asyncio.sleep(计算等待秒数(尝试次数))
        return ""

    async def 创建分享(self, 文件ID: str, 文件名: str) -> str:
        数据 = await self.请求JSON(
            "POST",
            "/share",
            params={"uc_param_str": ""},
            json_data={
                "fid_list": [文件ID],
                "title": 文件名,
                "url_type": 1,
                "expired_type": 1,
            },
        )
        if not 接口成功(数据):
            raise RuntimeError(f"夸克网盘创建分享失败：{限制文本长度(数据)}")
        直接链接 = 提取分享链接(数据)
        if 直接链接:
            return 直接链接
        返回数据 = 数据.get("data") if isinstance(数据.get("data"), dict) else {}
        分享ID = str(返回数据.get("share_id") or "")
        任务ID = str(返回数据.get("task_id") or "")
        if 任务ID:
            with 交付计时.阶段("分享任务轮询"):
                任务数据 = await self.轮询任务(任务ID)
            直接链接 = 提取分享链接(任务数据)
            if 直接链接:
                return 直接链接
            任务结果 = (
                任务数据.get("data") if isinstance(任务数据.get("data"), dict) else {}
            )
            分享ID = str(任务结果.get("share_id") or 分享ID)
        查询异常 = None
        if 分享ID:
            try:
                密码数据 = await self.请求JSON(
                    "POST", "/share/password", json_data={"share_id": 分享ID}
                )
                分享链接 = 提取分享链接(密码数据)
                if 分享链接:
                    return 分享链接
            except 夸克网盘请求错误 as 异常:
                if 异常.原因 != "query_failed":
                    raise
                查询异常 = 异常
        with 交付计时.阶段("分享短链等待"):
            分享链接 = await self.等待分享短链接(分享ID, 文件ID)
        if not 分享链接 and 查询异常 is not None:
            raise 查询异常
        return 分享链接

    async def 轮询任务(self, 任务ID: str) -> dict[str, Any]:
        for 尝试次数 in range(分享链接重试次数):
            最后数据 = await self.请求JSON(
                "GET",
                "/task",
                params={"task_id": 任务ID, "retry_index": 尝试次数},
            )
            任务数据 = (
                最后数据.get("data") if isinstance(最后数据.get("data"), dict) else {}
            )
            if not 接口成功(最后数据):
                raise 夸克网盘请求错误(
                    "/task", HTTP状态=200,
                    业务码=安全整数(最后数据.get("code"), -1), 原因="business_error"
                )
            任务状态 = 安全整数(任务数据.get("status"), -1)
            if 任务状态 == 2:
                return 最后数据
            if 任务状态 == 3:
                raise 夸克网盘请求错误("/task", HTTP状态=200, 原因="task_failed")
            if 尝试次数 + 1 < 分享链接重试次数:
                await asyncio.sleep(1)
        raise 夸克网盘请求错误("/task", HTTP状态=200, 原因="task_timeout")

    async def 等待分享短链接(self, 分享ID: str, 文件ID: str) -> str:
        for 尝试次数 in range(1, 分享链接重试次数 + 1):
            数据 = await self.请求JSON(
                "GET",
                "/share/mypage/detail",
                params={
                    "_page": 1,
                    "_size": 50,
                    "_order_field": "created_at",
                    "_order_type": "desc",
                    "_fetch_total": 1,
                    "_fetch_notify_follow": 1,
                },
            )
            if 接口成功(数据):
                for 项目 in 读取列表(数据, ("data", "list")):
                    if not isinstance(项目, dict):
                        continue
                    当前分享ID = str(项目.get("share_id") or "")
                    首文件ID = str(项目.get("first_fid") or "")
                    文件ID列表 = {str(值) for 值 in (项目.get("fid_list") or [])}
                    if (
                        当前分享ID == 分享ID
                        if 分享ID
                        else 文件ID == 首文件ID or 文件ID in 文件ID列表
                    ):
                        链接 = 提取分享链接(项目)
                        if 链接:
                            return 链接
            await asyncio.sleep(计算等待秒数(尝试次数))
        return ""

    def 同步服务器时间(self, 响应头: Any) -> None:
        """按夸克/OSS Date 响应头校准本次上传会话的签名时间。"""
        try:
            日期文本 = str(响应头.get("Date") or "").strip()
            if not 日期文本:
                return
            服务器时间 = parsedate_to_datetime(日期文本).timestamp()
            偏移 = 服务器时间 - time.time()
            if abs(偏移) <= 365 * 24 * 60 * 60:
                self.服务器时间偏移秒 = 偏移
        except (AttributeError, TypeError, ValueError, OverflowError):
            return

    def 获取OSS时间(self) -> str:
        return formatdate(
            timeval=time.time() + float(self.服务器时间偏移秒 or 0),
            usegmt=True,
        )

    async def 请求JSON(
        self,
        方法: str,
        路径: str,
        *,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        会话 = self.获取会话()
        请求参数 = {"pr": "ucpro", "fr": "pc", "uc_param_str": ""}
        请求参数.update(params or {})
        # 业务仅向 App 网关发送现有 Cookie；扫码换票仍由账号模块独立处理。
        if not isinstance(路径, str) or not 路径.startswith("/") or 路径.startswith("//") or "?" in 路径 or "#" in 路径:
            raise 夸克网盘请求错误("unknown", 原因="invalid_api_path")
        地址 = f"{基础接口地址}{路径}"
        for 尝试次数 in range(1, 查询失败重试次数 + 1):
            async with 会话.request(方法, 地址, params=请求参数, json=json_data, allow_redirects=False) as 响应:
                self.同步服务器时间(响应.headers)
                文本 = await 响应.text()
                self.刷新会话Cookie(响应)
                HTTP状态 = 响应.status
            try:
                数据 = json.loads(文本)
            except (TypeError, ValueError):
                raise 夸克网盘请求错误(
                    路径, HTTP状态=HTTP状态,
                    原因="http_error" if HTTP状态 != 200 else "invalid_json"
                ) from None
            if not isinstance(数据, dict):
                raise 夸克网盘请求错误(路径, HTTP状态=HTTP状态, 原因="invalid_shape")
            业务码 = 安全整数(数据.get("code"), -1) if "code" in 数据 else None
            查询失败 = (
                HTTP状态 in (200, 400)
                and 业务码 == 15020
                and str(数据.get("message") or "").strip() == "query fail [61004]"
            )
            if HTTP状态 != 200 or not 接口成功(数据):
                异常 = 夸克网盘请求错误(
                    路径, HTTP状态=HTTP状态, 业务码=业务码,
                    原因="query_failed" if 查询失败 else (
                        "http_error" if HTTP状态 != 200 else "business_error"
                    ),
                    页码=安全整数(请求参数.get("_page"), 0) or None,
                )
                if (
                    查询失败 and 方法.upper() == "GET"
                    and 路径 in 可重试查询路径 and 尝试次数 < 查询失败重试次数
                ):
                    logger.warning(
                        "夸克网盘查询失败重试：阶段=%s, HTTP状态=%s, 业务码=%s, "
                        "页码=%s, 尝试=%s/%s",
                        异常.阶段, HTTP状态, 业务码, 异常.页码,
                        尝试次数, 查询失败重试次数,
                    )
                    await asyncio.sleep(计算等待秒数(尝试次数))
                    continue
                raise 异常
            return 数据
        raise 夸克网盘请求错误(路径, 原因="query_failed")

    def 刷新会话Cookie(self, 响应: aiohttp.ClientResponse) -> None:
        已更新 = False
        for 名称 in ("__puus",):
            新值 = 响应.cookies.get(名称)
            if not 新值:
                continue
            值 = str(getattr(新值, "value", 新值) or "").strip()
            if not 值:
                continue
            self.cookie = 更新Cookie字段(self.cookie, 名称, 值)
            已更新 = True
        if 已更新:
            self.获取会话().headers["cookie"] = self.cookie

    def 获取会话(self) -> aiohttp.ClientSession:
        if self.session is None:
            raise RuntimeError("夸克网盘客户端未初始化")
        return self.session

    def 获取OSS会话(self) -> aiohttp.ClientSession:
        if self._连接池 is None:
            raise RuntimeError("夸克网盘客户端未初始化")
        if self.oss_session is None:
            self.oss_session = aiohttp.ClientSession(
                connector=self._连接池["connector"], connector_owner=False,
                cookie_jar=aiohttp.DummyCookieJar(),
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=300),
            )
            # 重用连接不能恢复aiohttp对已耗尽文件流的隐式重放。
            if getattr(self.oss_session, "_retry_connection", False):
                self.oss_session._retry_connection = False
        return self.oss_session


async def 上传小说并获取分享链接(
    配置: Any, 源缓存路径: str | Path, 文件名: str
) -> dict[str, Any]:
    with 交付计时.阶段("夸克账号读取"):
        Cookie = await asyncio.to_thread(_读取启用的夸克账号, 配置)
    if not Cookie:
        return {
            "enabled": False,
            "success": False,
            "share_url": "",
            "provider": "夸克网盘",
            "error": "",
        }
    路径 = Path(源缓存路径)
    if not 路径.is_file():
        logger.warning(f"夸克网盘上传分享失败：file={文件名}, error=本地文件不存在")
        return {
            "enabled": True,
            "success": False,
            "share_url": "",
            "provider": "夸克网盘",
            "error": "本地文件不存在",
        }
    客户端 = 夸克网盘客户端(Cookie)
    try:
        async with 客户端:
            分享链接 = await 客户端.上传文件并创建分享(
                路径, 文件名, 读取夸克上传目录(配置)
            )
        return {
            "enabled": True,
            "success": True,
            "share_url": 分享链接,
            "provider": "夸克网盘",
            "error": "",
        }
    except Exception as 异常:
        logger.warning(f"夸克网盘上传分享失败：file={文件名}, error={异常}")
        return {
            "enabled": True,
            "success": False,
            "share_url": "",
            "provider": "夸克网盘",
            "error": str(异常),
        }
    finally:
        if 客户端.cookie != Cookie:
            with 交付计时.阶段("夸克账号回写"):
                await asyncio.to_thread(
                    持久化刷新后的网盘Cookie, 配置, "夸克", Cookie, 客户端.cookie
                )


def _读取启用的夸克账号(配置: Any) -> str:
    return 读取夸克网盘Cookie(配置) if 网盘状态.网盘开关是否开启(配置, "夸克") else ""


def 夸克网盘是否启用(配置: Any) -> bool:
    return bool(_读取启用的夸克账号(配置))


def 读取夸克网盘Cookie(配置: Any) -> str:
    配置Cookie = 清理Cookie(读取配置字段(配置, "quark_pan_cookie") or "")
    return 读取网盘Cookie(配置, "夸克", 配置Cookie)


def 读取夸克上传目录(配置: Any) -> str:
    return (
        str(读取配置字段(配置, "quark_pan_upload_dir") or 默认上传目录).strip()
        or 默认上传目录
    )


def 读取配置字段(配置: Any, 字段名: str) -> Any:
    if 配置 is None:
        return None
    if isinstance(配置, dict):
        if 字段名 in 配置:
            return 配置.get(字段名)
        分类 = 配置.get("quark_pan_settings") or 配置.get("夸克网盘设置")
        return 分类.get(字段名) if isinstance(分类, dict) else None
    获取配置方法 = getattr(配置, "get_config", None)
    if callable(获取配置方法):
        try:
            值 = 读取配置字段(获取配置方法(), 字段名)
            if 值 is not None:
                return 值
        except Exception:
            pass
    获取方法 = getattr(配置, "get", None)
    if callable(获取方法):
        try:
            值 = 获取方法(字段名)
            if 值 is not None:
                return 值
            分类 = 获取方法("quark_pan_settings")
            if isinstance(分类, dict):
                return 分类.get(字段名)
        except Exception:
            pass
    值 = getattr(配置, 字段名, None)
    if 值 is not None:
        return 值
    分类 = getattr(配置, "quark_pan_settings", None)
    return getattr(分类, 字段名, None) if 分类 is not None else None


def 解析App单片上传参数(参数: dict[str, Any], 文件大小: int) -> tuple[str, dict[str, str]]:
    分片 = 参数.get("part_info_list")
    if not isinstance(分片, list) or len(分片) != 1 or not isinstance(分片[0], dict):
        raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_part")
    项目 = 分片[0]
    if 项目.get("part_number") != 1 or ("part_size" in 项目 and 项目["part_size"] != 文件大小):
        raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_part")
    地址 = 项目.get("upload_url")
    try:
        解析 = urlsplit(地址) if isinstance(地址, str) else None
        有效 = (解析 is not None and 解析.scheme == "https" and 解析.port in (None, 443)
                and 解析.username is None and 解析.password is None and not 解析.fragment
                and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.pds\.quark\.cn", str(解析.hostname or ""))
                and not any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 地址))
    except ValueError:
        有效 = False
    签名 = 项目.get("signature_info")
    鉴权 = 签名.get("signature") if isinstance(签名, dict) else None
    if not 有效 or not isinstance(鉴权, str) or not 鉴权 or len(鉴权) > 8192 or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 鉴权):
        raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_part")
    请求头 = {"Authorization": 鉴权, "Content-Type": "application/octet-stream"}
    头部 = 参数.get("headers")
    if not isinstance(头部, dict):
        raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_headers")
    for 名称, 值 in 头部.items():
        if not isinstance(名称, str) or not isinstance(值, str):
            raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_headers")
        if 名称.lower().startswith("x-oss-") or 名称.lower() == "content-md5":
            if not re.fullmatch(r"[A-Za-z0-9-]{1,128}", 名称) or len(值) > 8192 or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 值):
                raise 夸克网盘请求错误("/file/upload/pre", 原因="invalid_upload_headers")
            请求头[名称] = 值
    return 地址, 请求头


def _核对上传文件(原始: os.stat_result, 当前: os.stat_result) -> None:
    # Windows 上路径和已打开句柄的 st_ctime 语义可能不同。
    if (not os.path.samestat(原始, 当前) or 原始.st_size != 当前.st_size
            or 原始.st_mtime_ns != 当前.st_mtime_ns):
        raise RuntimeError("夸克网盘上传期间源文件发生变化")


async def _准备上传文件(路径: Path) -> tuple[os.stat_result, str, str]:
    try:
        状态 = 路径.stat()
    except FileNotFoundError:
        raise RuntimeError("夸克网盘上传文件不存在") from None
    if not stat.S_ISREG(状态.st_mode):
        raise RuntimeError("夸克网盘上传文件不存在")
    with 交付计时.阶段("夸克文件哈希"):
        MD5, SHA1 = await asyncio.to_thread(计算文件哈希, 路径)
    return 状态, MD5, SHA1


def 解析OSS分片参数(
    预上传数据: dict[str, Any], 上传参数: dict[str, Any], 文件大小: int,
) -> tuple[int, int]:
    """按预上传返回的元数据决定远端分片；未返回分片大小时沿用单分片。"""
    元数据: dict[str, Any] | None = None
    数据体 = 预上传数据.get("data") if isinstance(预上传数据, dict) else None
    for 来源 in (
        预上传数据.get("metadata") if isinstance(预上传数据, dict) else None,
        数据体.get("metadata") if isinstance(数据体, dict) else None,
        上传参数.get("metadata"),
    ):
        if isinstance(来源, dict):
            元数据 = 来源
            break
    if not isinstance(元数据, dict):
        return 0, 1
    分片字节 = 安全整数(元数据.get("part_size"), 0)
    if not (OSS分片字节下限 <= 分片字节 <= OSS分片字节上限) or 文件大小 <= 分片字节:
        return 0, 1
    if 分片字节 % 64:
        return 0, 1
    if (文件大小 + 分片字节 - 1) // 分片字节 > OSS最大分片数:
        return 0, 1
    分片并发 = 安全整数(元数据.get("part_thread"), 0)
    if not 1 <= 分片并发 <= OSS最大分片并发:
        分片并发 = OSS默认分片并发
    return 分片字节, 分片并发


async def _读取OSS文件块(文件: BinaryIO, 文件大小: int) -> AsyncIterator[bytes]:
    # 只放大本地读块，遵守写端背压，远端仍是一次定长 UploadPart。
    剩余 = 文件大小
    while 剩余:
        块 = await asyncio.to_thread(文件.read, min(剩余, OSS读取块字节))
        if not 块:
            raise RuntimeError("夸克网盘上传源文件提前结束")
        剩余 -= len(块)
        yield 块


def _读取SHA1中间状态(哈希对象: Any) -> tuple[int, int, int, int, int, int, int]:
    原始指针 = getattr(哈希对象, "_state", None)
    if 原始指针 is None:
        raise RuntimeError("夸克网盘SHA1中间状态不可用")
    指针 = 原始指针.get() if hasattr(原始指针, "get") else 原始指针
    try:
        from Crypto.Util import _raw_api
    except ImportError:
        _raw_api = None
    大小 = ctypes.sizeof(_SHA1内部状态)
    if getattr(_raw_api, "backend", "") == "cffi":
        # 部分环境（如安装 cffi 或 PyPy）下 pycryptodome 返回 cffi 指针，
        # 不能交给 ctypes.cast；按其自带 ffi 读取同一块 SHA1 状态。
        ffi = getattr(_raw_api, "ffi", None)
        if ffi is None or 指针 == ffi.NULL:
            raise RuntimeError("夸克网盘SHA1中间状态不可用")
        原始字节 = bytes(ffi.buffer(ffi.cast("const char *", 指针), 大小))
    else:
        if not 指针:
            raise RuntimeError("夸克网盘SHA1中间状态不可用")
        原始字节 = ctypes.string_at(指针, 大小)

    def 读无符号整数(偏移: int) -> int:
        return int.from_bytes(原始字节[偏移:偏移 + 4], "little")

    return (
        读无符号整数(0), 读无符号整数(4), 读无符号整数(8), 读无符号整数(12),
        读无符号整数(16), 读无符号整数(88), 读无符号整数(92),
    )


def 计算SHA1哈希上下文(路径: Path, 分片字节: int, 分片数: int) -> list[str]:
    """按实际分片边界生成夸克 OSS 要求的增量 SHA1 中间状态。"""
    if 分片数 <= 1:
        return []
    if 分片字节 <= 0 or 分片字节 % 64:
        raise RuntimeError("夸克网盘分片字节不支持SHA1中间状态")
    from Crypto.Hash import SHA1

    校验哈希 = SHA1.new(bytes(range(64)))
    if _读取SHA1中间状态(校验哈希) != (
        3115087227, 3156834597, 774009460, 109522836, 3421132449, 512, 0,
    ):
        raise RuntimeError("夸克网盘SHA1中间状态布局不兼容")
    哈希对象 = SHA1.new()
    上下文列表: list[str] = []
    with 路径.open("rb") as 文件:
        for 序号 in range(1, 分片数):
            剩余 = 分片字节
            while 剩余:
                块 = 文件.read(min(剩余, OSS读取块字节))
                if not 块:
                    raise RuntimeError("夸克网盘上传源文件提前结束")
                哈希对象.update(块)
                剩余 -= len(块)
            h0, h1, h2, h3, h4, 低位位数, 高位位数 = _读取SHA1中间状态(哈希对象)
            状态文本 = json.dumps({
                "hash_type": "sha1",
                "h0": str(h0), "h1": str(h1), "h2": str(h2),
                "h3": str(h3), "h4": str(h4),
                "Nl": str(低位位数), "Nh": str(高位位数),
                "data": "", "num": "0",
            }, separators=(",", ":"))
            上下文列表.append(
                base64.b64encode(状态文本.encode("utf-8")).decode("ascii")
            )
    return 上下文列表


def 计算文件哈希(路径: Path) -> tuple[str, str]:
    MD5 = hashlib.md5()
    SHA1 = hashlib.sha1()
    with 路径.open("rb") as 文件:
        while True:
            数据 = 文件.read(1024 * 1024)
            if not 数据:
                break
            MD5.update(数据)
            SHA1.update(数据)
    return MD5.hexdigest().lower(), SHA1.hexdigest().lower()


def 拆分上传目录(上传目录: str) -> list[str]:
    return [
        片段.strip()
        for 片段 in str(上传目录 or 默认上传目录).replace("\\", "/").split("/")
        if 片段.strip()
    ]


def 获取夸克账号摘要(cookie: str) -> str:
    稳定Cookie = sorted(
        片段.strip()
        for 片段 in 清理Cookie(cookie).split(";")
        if 片段.strip()
        and 片段.split("=", 1)[0].strip().lower() not in {"__puus", "ctoken"}
    )
    return hashlib.sha256(";".join(稳定Cookie).encode("utf-8")).hexdigest()


class 夸克交接上传额度(asyncio.BoundedSemaphore):
    def __init__(self) -> None:
        super().__init__(账号上传最大并发数)
        self.交接就绪 = asyncio.get_running_loop().create_future()

    async def acquire(self) -> bool:
        # 单个排队任务取消不能取消共享交接，旧窗口取消则所有等待者退出。
        await asyncio.shield(self.交接就绪)
        return await super().acquire()


def 获取夸克账号操作锁(cookie: str) -> asyncio.Semaphore:
    """小说与媒体共用八路额度，热升级保留旧任务及同一份计数。"""
    循环 = asyncio.get_running_loop()
    账号摘要 = 获取夸克账号摘要(cookie)
    键 = (循环, 账号摘要)
    额度 = _夸克账号操作锁表.get(键)
    if 额度 is None:
        旧锁 = _夸克账号操作锁表.get(账号摘要)
        if 旧锁 is not None and getattr(旧锁, "_loop", None) in (None, 循环):
            额度 = 夸克交接上传额度()

            async def 交接旧窗口() -> None:
                async with 旧锁:
                    额度.交接就绪.set_result(None)

            def 清理交接(任务: asyncio.Task[Any]) -> None:
                # done回调也覆盖协程首次运行前取消，不留下永远无法获取的额度。
                if not 额度.交接就绪.done():
                    额度.交接就绪.cancel()
                    if _夸克账号操作锁表.get(键) is 额度:
                        _夸克账号操作锁表.pop(键, None)
                if _夸克上传交接任务.get(键) is 任务:
                    _夸克上传交接任务.pop(键, None)
                if not 任务.cancelled():
                    任务.exception()

            任务 = 循环.create_task(交接旧窗口())
            _夸克上传交接任务[键] = 任务
            任务.add_done_callback(清理交接)
        else:
            额度 = asyncio.BoundedSemaphore(账号上传最大并发数)
        _夸克账号操作锁表[键] = 额度
    else:
        # 原地扩容保留旧持有者和等待者；不能另建八路与旧四路叠加。
        旧容量 = 额度._bound_value
        if 旧容量 < 账号上传最大并发数:
            额度._bound_value = 账号上传最大并发数
            for _ in range(账号上传最大并发数 - 旧容量):
                额度.release()
    return 额度


def 获取夸克分片额度(cookie: str) -> asyncio.Semaphore:
    """同账号共享总 PUT 并发，单文件多分片与多文件上传不会叠加超过既有上限。"""
    循环 = asyncio.get_running_loop()
    键 = (循环, 获取夸克账号摘要(cookie))
    额度 = _夸克分片额度表.get(键)
    if 额度 is None:
        额度 = asyncio.Semaphore(OSS账号分片并发)
        _夸克分片额度表[键] = 额度
    return 额度


def 清除夸克目录缓存(cookie: str) -> None:
    循环, 账号摘要 = asyncio.get_running_loop(), 获取夸克账号摘要(cookie)
    for 键 in list(_夸克目录缓存):
        if 键[0] is 循环 and 键[1] == 账号摘要:
            _夸克目录缓存.pop(键, None)


def 获取夸克连接池() -> dict[str, Any]:
    循环 = asyncio.get_running_loop()
    池 = _夸克连接池表.get(循环)
    if 池 is None or 池["connector"].closed:
        池 = {"loop": 循环, "connector": aiohttp.TCPConnector(
            limit=64, limit_per_host=16, keepalive_timeout=30, ttl_dns_cache=300,
        ), "users": 0, "idle": None}
        _夸克连接池表[循环] = 池
    if 池["idle"] is not None:
        池["idle"].cancel()
        池["idle"] = None
    池["users"] += 1
    return 池


def 释放夸克连接池(池: dict[str, Any]) -> None:
    池["users"] -= 1
    if 池["users"] == 0 and not 池["loop"].is_closed():
        池["idle"] = 池["loop"].call_later(
            连接池空闲秒数, lambda: 池["loop"].create_task(关闭闲置连接池(池)),
        )


async def 关闭闲置连接池(预期连接池: dict[str, Any] | None = None) -> None:
    """停止或空闲时只回收无人使用的连接，不中断重载保留的媒体上传。"""
    循环 = asyncio.get_running_loop()
    池 = _夸克连接池表.get(循环)
    if 池 is not None and (预期连接池 is None or 池 is 预期连接池) and 池["users"] == 0:
        _夸克连接池表.pop(循环, None)
        if 池["idle"] is not None:
            池["idle"].cancel()
        await 池["connector"].close()


def 获取夸克同名上传锁(cookie: str, 上传目录: str, 文件名: str) -> asyncio.Lock:
    账号摘要 = 获取夸克账号摘要(cookie)
    目录路径 = "/".join(拆分上传目录(上传目录))
    锁键 = hashlib.sha256(
        f"{账号摘要}\0{目录路径}\0{文件名}".encode("utf-8")
    ).hexdigest()
    键 = (asyncio.get_running_loop(), 锁键)
    # 旧客户端仍持有的同名锁先复用，避免热升级期间并发提交同名任务。
    旧锁 = _夸克同名上传锁表.get(锁键)
    if 旧锁 is not None and getattr(旧锁, "_loop", None) not in (None, asyncio.get_running_loop()):
        旧锁 = None
    锁 = 旧锁 or _夸克同名上传锁表.get(键)
    if 锁 is None:
        锁 = asyncio.Lock()
        _夸克同名上传锁表[键] = 锁
    return 锁


def 接口成功(数据: Any) -> bool:
    if not isinstance(数据, dict):
        return False
    状态 = 数据.get("status")
    错误码 = 数据.get("code")
    return 状态 in (None, 200, "200") and 错误码 in (None, 0, "0")


def 提取分享链接(数据: Any) -> str:
    if isinstance(数据, dict):
        for 字段名 in ("share_url", "url"):
            值 = str(数据.get(字段名) or "").strip()
            if re.match(r"^https?://pan\.quark\.cn/", 值, re.I):
                return 值
        for 值 in 数据.values():
            链接 = 提取分享链接(值)
            if 链接:
                return 链接
    elif isinstance(数据, list):
        for 值 in 数据:
            链接 = 提取分享链接(值)
            if 链接:
                return 链接
    return ""


def 读取列表(数据: Any, 路径: tuple[str, ...]) -> list[Any]:
    当前 = 数据
    for 字段名 in 路径:
        if not isinstance(当前, dict):
            return []
        当前 = 当前.get(字段名)
    return 当前 if isinstance(当前, list) else []


def 读取文件ID(数据: Any) -> str:
    if not isinstance(数据, dict):
        return ""
    for 字段名 in ("fid", "file_id", "fileId", "id"):
        值 = 数据.get(字段名)
        if 值 not in (None, ""):
            return str(值)
    for 字段名 in ("file", "item"):
        文件ID = 读取文件ID(数据.get(字段名))
        if 文件ID:
            return 文件ID
    return ""


def 读取文件名(项目: dict[str, Any]) -> str:
    return str(项目.get("file_name") or 项目.get("fileName") or 项目.get("name") or "")


def 是文件夹项目(项目: dict[str, Any]) -> bool:
    return 解析布尔值(项目.get("dir") if "dir" in 项目 else 项目.get("is_dir"))


def 文件大小匹配(项目: dict[str, Any], 文件大小: int) -> bool:
    for 字段名 in ("size", "file_size", "file_size_int", "length"):
        if 项目.get(字段名) not in (None, ""):
            return 安全整数(项目.get(字段名), -1) == 文件大小
    return True


def 解析布尔值(值: Any) -> bool:
    if isinstance(值, str):
        return 值.strip().lower() in {"1", "true", "yes", "on"}
    return bool(值)


def 安全整数(值: Any, 默认值: int = 0) -> int:
    try:
        return int(值)
    except Exception:
        return 默认值


def 清理Cookie(cookie: Any) -> str:
    文本 = str(cookie or "").strip()
    if 文本.startswith("夸克网盘#"):
        文本 = 文本.split("#", 1)[1].strip()
    if 文本.lower().startswith("cookie:"):
        文本 = 文本.split(":", 1)[1].strip()
    return 文本


def 更新Cookie字段(cookie: str, 字段名: str, 值: str) -> str:
    片段列表 = [片段.strip() for 片段 in str(cookie or "").split(";") if 片段.strip()]
    结果: list[str] = []
    已更新 = False
    for 片段 in 片段列表:
        if 片段.startswith(f"{字段名}="):
            结果.append(f"{字段名}={值}")
            已更新 = True
        else:
            结果.append(片段)
    if not 已更新:
        结果.append(f"{字段名}={值}")
    return "; ".join(结果)


def 规范化回调文本(值: Any) -> str:
    if isinstance(值, str):
        if 是回调JSON对象(值):
            return 值
        try:
            已解码文本 = base64.b64decode(
                值.strip().encode("ascii"), validate=True
            ).decode("utf-8")
        except (UnicodeDecodeError, ValueError):
            return 值
        if 是回调JSON对象(已解码文本):
            return 已解码文本
        return 值
    return json.dumps(值 or {}, ensure_ascii=False, separators=(",", ":"))


def 是回调JSON对象(文本: str) -> bool:
    try:
        数据 = json.loads(文本)
    except (TypeError, ValueError):
        return False
    return isinstance(数据, dict) and bool(
        数据.get("callbackUrl") or 数据.get("callback_url")
    )


def 提取ETag(响应头: Any) -> str:
    for 字段名 in ("etag", "ETag", "Etag"):
        值 = 响应头.get(字段名) if hasattr(响应头, "get") else None
        if 值:
            return str(值).strip().strip('"')
    return ""


def 计算等待秒数(尝试次数: int) -> float:
    return min(max(尝试次数, 1), 5) * 0.5


def 限制文本长度(值: Any, 长度: int = 500) -> str:
    try:
        文本 = (
            json.dumps(值, ensure_ascii=False)
            if isinstance(值, (dict, list))
            else str(值)
        )
    except Exception:
        文本 = str(type(值).__name__)
    return 文本[:长度]
