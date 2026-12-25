"""进程内的消息状态缓存。仅将超出热点窗口的数值移到本地，不代替 MySQL。"""
from __future__ import annotations

import asyncio
import contextvars
import hashlib
import json
import logging
import os
import tempfile
import threading
import time
import weakref
from collections import OrderedDict
from itertools import islice
from pathlib import Path
from typing import Any

from 功能文件.管理功能.基础功能.数据存储 import 文件缓存

日志 = logging.getLogger(__name__)


def _关闭临时表(连接: Any, 路径: Path) -> None:
    try:
        连接.close()
    finally:
        路径.unlink(missing_ok=True)


def _未读身份(原键: str) -> tuple[str, str, str]:
    try:
        身份 = json.loads(原键)
        if isinstance(身份, list) and len(身份) == 3:
            return tuple(map(str, 身份))
    except (TypeError, ValueError):
        pass
    return "", "", 原键


class 消息状态表:
    """成员键已包含数据库摘要。未读键另外绑定数据库，落盘只存摘要和数字。"""

    def __init__(self, 上限: int, 数据库键: str = "") -> None:
        self.上限 = 上限
        self.数据库键 = 数据库键
        self.热点 = OrderedDict()
        self._锁 = threading.Lock()
        self._转存锁 = threading.Lock()
        self._文件锁 = threading.Lock()
        self._连接 = None
        self._清理代次 = {}
        self._任务 = None
        self._重试时间 = 0.0
        self._读错误提示时间 = 0.0
        self._索引 = None

    def _打开(self):
        if self._连接 is None:
            import sqlite3

            目录 = 文件缓存.消息记录缓存目录
            目录.mkdir(parents=True, exist_ok=True)
            描述符, 文件名 = tempfile.mkstemp(dir=目录, prefix="session-", suffix=".sqlite3")
            os.close(描述符)
            路径 = Path(文件名)
            连接 = None
            try:
                连接 = sqlite3.connect(路径, timeout=0, check_same_thread=False)
                # 文件只属于当前进程。掉电后由 MySQL 重新恢复，不重用旧文件。
                连接.execute("PRAGMA journal_mode=MEMORY")
                连接.execute("PRAGMA synchronous=OFF")
                连接.execute("PRAGMA cache_size=-512")
                连接.execute("CREATE TABLE entries (k BLOB PRIMARY KEY, v INTEGER, extra INTEGER) WITHOUT ROWID")
            except BaseException:
                if 连接 is not None:
                    连接.close()
                路径.unlink(missing_ok=True)
                raise
            weakref.finalize(self, _关闭临时表, 连接, 路径)
            self._连接 = 连接
            self._索引 = bytearray(1 << 17)
        return self._连接

    @staticmethod
    def _摘要(键):
        if isinstance(键, bytes):
            return 键
        库, 原键 = 键
        return hashlib.sha256((库 + "\0" + 原键).encode()).digest()

    def _代次(self, 键):
        库, 原键 = 键
        return self._清理代次.get((库, _未读身份(原键)[0]), 0)

    def _行(self, 键, 值):
        if isinstance(键, bytes):
            if isinstance(值, dict):
                版本 = 值["member_state_version"]
                时间 = 值.get("member_removed_at")
                return 键, 版本, 时间 if type(时间) is int else 版本 // 1_000_000
            return 键, 值, None
        return self._摘要(键), 值, self._代次(键)

    def _转存(self):
        # 同步入口也可能从其他线程调用。禁止旧批次迟于新批次覆盖同一条冷记录。
        if not self._转存锁.acquire(blocking=False):
            return
        try:
            while True:
                with self._锁:
                    多余 = len(self.热点) - (self.上限 - min(128, self.上限 // 8))
                    if 多余 <= 0:
                        return
                    批次 = list(islice(self.热点.items(), min(128, 多余)))
                    行 = [self._行(*项) for 项 in 批次]
                with self._文件锁:
                    with self._打开() as 连接:
                        连接.executemany("INSERT OR REPLACE INTO entries VALUES(?,?,?)", 行)
                with self._锁:
                    # 未提交、写入期间已变更的值留在热点中。旧代次写回不能覆盖清理。
                    for (键, 值), (摘要, _, 代次) in zip(批次, 行):
                        位 = int.from_bytes(摘要[:3], "big") >> 4
                        self._索引[位 >> 3] |= 1 << (位 & 7)
                        if self.热点.get(键) is 值 and (isinstance(键, bytes) or self._代次(键) == 代次):
                            del self.热点[键]
        except Exception as 异常:
            self._重试时间 = time.monotonic() + 60
            日志.warning("消息状态缓存暂留内存，稍后重试：错误类型=%s", type(异常).__name__)
        finally:
            self._转存锁.release()

    def 安排转存(self):
        if len(self.热点) <= self.上限 or time.monotonic() < self._重试时间:
            return
        if self._转存锁.locked() or (self._任务 is not None and not self._任务.done()):
            return
        try:
            循环 = asyncio.get_running_loop()
        except RuntimeError:
            self._转存()
            return
        try:
            self._任务 = 循环.run_in_executor(None, self._转存)
        except RuntimeError:
            # 事件循环正关闭，留给下一次安装接管。
            return
        self._任务.add_done_callback(self._完成, context=contextvars.Context())

    def _完成(self, 任务):
        if self._任务 is 任务:
            self._任务 = None
            if not 任务.cancelled():
                self.安排转存()

    async def 等待转存(self, 剩余秒):
        if self._任务 is not None and not self._任务.done() and 剩余秒 > 0:
            await asyncio.wait((self._任务,), timeout=剩余秒)

    def __setitem__(self, 键, 值):
        with self._锁:
            索引 = 键 if isinstance(键, bytes) else (self.数据库键, 键)
            self.热点[索引] = 值
            self.热点.move_to_end(索引)
        self.安排转存()

    def get(self, 键, 默认=None, *, 数据库键=None):
        with self._锁:
            库 = self.数据库键 if 数据库键 is None else 数据库键
            索引 = 键 if isinstance(键, bytes) else (库, 键)
            if 索引 in self.热点:
                self.热点.move_to_end(索引)
                return self.热点[索引]
            if self._索引 is None:
                return 默认
            摘要 = self._摘要(索引)
            # 位图仅用于排除不可能命中的新身份，实际命中仍比较完整摘要。
            位 = int.from_bytes(摘要[:3], "big") >> 4
            if not self._索引[位 >> 3] & (1 << (位 & 7)):
                return 默认
        try:
            with self._文件锁:
                行 = self._连接.execute("SELECT v,extra FROM entries WHERE k=?", (摘要,)).fetchone()
        except Exception as 异常:
            # 缓存介质故障时仍允许消息接收，暂停转存，不删除旧文件或重建空表。
            self._记录读错误(异常)
            行 = None
        with self._锁:
            if 索引 in self.热点:
                return self.热点[索引]
            if 行 is None:
                return 默认
            值, 附加 = 行
            if isinstance(键, bytes):
                return 值 if 附加 is None else (值, 附加)
            return 值 if self._代次(索引) == 附加 else 0

    def 批量读取未读(self, 键列表):
        """面向列表的分块查询。未命中不返回条目，显式清零仍返回 0。"""
        结果 = {}
        库 = self.数据库键
        for 偏移 in range(0, len(键列表), 128):
            块 = 键列表[偏移:偏移 + 128]
            待查 = {}
            with self._锁:
                for 键 in 块:
                    索引 = (库, 键)
                    if 索引 in self.热点:
                        self.热点.move_to_end(索引)
                        结果[键] = self.热点[索引]
                    elif self._索引 is not None:
                        摘要 = self._摘要(索引)
                        位 = int.from_bytes(摘要[:3], "big") >> 4
                        if self._索引[位 >> 3] & (1 << (位 & 7)):
                            待查[摘要] = 索引
            if not 待查:
                continue
            占位 = ",".join("?" for _ in 待查)
            try:
                with self._文件锁:
                    行 = self._连接.execute(
                        f"SELECT k,v,extra FROM entries WHERE k IN ({占位})", tuple(待查),
                    ).fetchall()
            except Exception as 异常:
                self._记录读错误(异常)
                continue
            # 转存期间可能收到了新消息或已读确认。内存新值优先，整群清理后旧代次归零。
            with self._锁:
                for 摘要, 值, 代次 in 行:
                    索引 = 待查[摘要]
                    当前代次 = self._代次(索引) if self._清理代次 else 0
                    结果[索引[1]] = self.热点.get(索引, 值 if 代次 == 当前代次 else 0)
        return 结果

    def _记录读错误(self, 异常):
        现在 = time.monotonic()
        self._重试时间 = 现在 + 60
        if 现在 >= self._读错误提示时间:
            self._读错误提示时间 = 现在 + 60
            日志.warning("消息临时状态读取失败：错误类型=%s", type(异常).__name__)

    def 清除历史未读(self, 边界, 活跃会话):
        应用 = 边界["appid"]
        if 边界["scope"] != "bot":
            身份 = (应用, 边界["chat_type"], 边界["chat_id"])
            if 身份 not in 活跃会话:
                self[json.dumps(身份, ensure_ascii=False, separators=(",", ":"))] = 0
            return
        with self._锁:
            # 全机器人清理只推进此库、此 AppID 的代次，无需遍历磁盘上的旧会话。
            范围 = self.数据库键, 应用
            self._清理代次[范围] = self._清理代次.get(范围, 0) + 1
            for 键 in self.热点:
                库, 原键 = 键
                身份 = _未读身份(原键)
                if 库 == self.数据库键 and 身份[0] == 应用 and 身份 not in 活跃会话:
                    self.热点[键] = 0


def 接管状态表(旧表, 上限: int, 数据库键: str = "") -> 消息状态表:
    if hasattr(旧表, "热点"):
        # 同进程重载复用锁、在途写入和文件，不能把已转存的值丢在旧实例中。
        旧表.__class__ = 消息状态表
        旧表.上限 = 上限
        return 旧表
    表 = 消息状态表(上限, 数据库键)
    for 键, 值 in (旧表 or {}).items():
        表.热点[键 if isinstance(键, bytes) else (数据库键, 键)] = 值
    return 表
