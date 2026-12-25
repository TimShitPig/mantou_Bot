"""控制台独立调度器。只把已取得执行名额的工作放进线程池。"""

from __future__ import annotations

import asyncio
import contextvars
import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any, TypeVar

from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

logger = logging.getLogger(__name__)
T = TypeVar("T")


class _执行组:
    """每个组按需启动线程，等待中的协程可取消，不在执行器中堆积工作。"""

    def __init__(self, 名称: str, 并发: int) -> None:
        self.名称 = 名称
        self.并发 = 并发
        self.等待 = 0
        self.完成 = 0
        self.失败 = 0
        self.等待秒数 = 0.0
        self.线程池 = ThreadPoolExecutor(max_workers=并发, thread_name_prefix="mantou-" + 名称)
        self.额度 = asyncio.BoundedSemaphore(并发)
        self.关闭中 = False
        self.在途: set[asyncio.Future[Any]] = set()

    async def 提交(self, 调用: Callable[[], T]) -> T:
        if self.关闭中:
            raise asyncio.CancelledError
        开始 = time.monotonic()
        self.等待 += 1
        try:
            await self.额度.acquire()
        finally:
            self.等待 -= 1
        self.等待秒数 += time.monotonic() - 开始
        try:
            if self.关闭中:
                raise asyncio.CancelledError
            上下文 = contextvars.copy_context()
            结果 = asyncio.get_running_loop().run_in_executor(self.线程池, 上下文.run, 调用)
        except BaseException:
            self.额度.release()
            raise
        self.在途.add(结果)
        结果.add_done_callback(self._收尾)
        # 外层取消不能提前归还仍在阻塞 I/O 的线程所持有的名额。
        return await asyncio.shield(结果)

    def _收尾(self, 结果: asyncio.Future[Any]) -> None:
        self.在途.discard(结果)
        self.额度.release()
        if not 结果.cancelled():
            self.完成 += 1
            if 结果.exception() is not None:
                self.失败 += 1

    def 统计(self) -> dict[str, int]:
        return {
            "capacity": self.并发,
            "running": len(self.在途),
            "queued": self.等待,
            "completed": self.完成,
            "failed": self.失败,
            "total_wait_ms": round(self.等待秒数 * 1000),
        }

    def 停止接收(self) -> None:
        self.关闭中 = True
        self.线程池.shutdown(wait=False, cancel_futures=True)


class _调度器:
    def __init__(self) -> None:
        self.循环 = asyncio.get_running_loop()
        self.控制台 = _执行组("console", 4)
        self.首屏 = _执行组("message-open", 2)
        self.分页 = _执行组("message-pages", 2)
        self.编码 = _执行组("encode", 2)
        self.资源 = _执行组("metrics", 1)
        self.各组 = (self.首屏, self.分页, self.编码, self.资源, self.控制台)

    async def 停止(self) -> None:
        剩余 = []
        for 组 in self.各组:
            组.停止接收()
            剩余.extend(组.在途)
        if 剩余:
            await asyncio.gather(*(asyncio.shield(任务) for 任务 in 剩余), return_exceptions=True)


# 旧服务退出前保留正在工作的执行器。新监听器在旧服务完成交接后创建全新实例。
_当前: _调度器 | None = globals().get("_当前")
_已停止 = globals().get("_已停止", False)


def 启动调度() -> None:
    global _已停止
    _已停止 = False
    _调度()


def _调度() -> _调度器:
    global _当前
    if _已停止:
        raise asyncio.CancelledError
    if _当前 is None:
        _当前 = _调度器()
    return _当前


async def _控制台线程执行(函数: Callable[..., T], *参数: Any, **关键字参数: Any) -> T:
    return await _调度().控制台.提交(partial(函数, *参数, **关键字参数))


def 读取线程统计() -> dict[str, dict[str, int]]:
    return {组.名称: 组.统计() for 组 in _调度().各组}


async def 执行编码(函数: Callable[..., T], *参数: Any) -> T:
    调度器 = _调度()
    调用 = 调度器.编码.提交(partial(函数, *参数))
    if 调度器.循环 is asyncio.get_running_loop():
        return await 调用
    # 静态模板也可能由宿主的另一个事件循环首次加载。
    try:
        结果 = asyncio.run_coroutine_threadsafe(调用, 调度器.循环)
    except RuntimeError:
        调用.close()
        raise
    return await asyncio.wrap_future(结果)


async def 执行资源采样(函数: Callable[[], T]) -> T:
    return await _调度().资源.提交(函数)


async def _执行消息查询(类型: str, 查询: Callable[[], T], *, 首屏: bool) -> T:
    排队 = time.monotonic()

    def 读取() -> T:
        开始 = time.monotonic()
        with 运行状态数据库.消息查询批次():
            结果 = 查询()
        完成 = time.monotonic()
        if 完成 - 排队 >= 1:
            logger.info(
                "控制台%s较慢：排队=%dms，读取及编码=%dms",
                类型,
                round((开始 - 排队) * 1000),
                round((完成 - 开始) * 1000),
            )
        return 结果

    调度器 = _调度()
    return await (调度器.首屏 if 首屏 else 调度器.分页).提交(读取)


async def 关闭控制台执行器() -> None:
    global _当前, _已停止
    _已停止 = True
    旧实例, _当前 = _当前, None
    try:
        if 旧实例 is not None:
            await 旧实例.停止()
    finally:
        运行状态数据库.关闭消息查询连接()
