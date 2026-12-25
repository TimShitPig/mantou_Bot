"""按数据库与真实 AppID 分发实时事件。生产线程不为每条消息排队执行回调。"""

from __future__ import annotations

import asyncio
import threading
from collections import deque
from typing import Any

_键 = tuple[str, str]
_锁 = globals().get("_锁") or threading.Lock()
_订阅: dict[str, dict[str, tuple[订阅队列, ...]]] = globals().get("_订阅", {})


class 订阅队列:
    """每条连接只保留最近 512 个事件。跨线程投递仅在空队列变为非空时唤醒。"""

    def __init__(self, 键: _键) -> None:
        self.键 = 键
        self.循环 = asyncio.get_running_loop()
        self._锁 = threading.Lock()
        self._事件 = asyncio.Event()
        self._待发: deque[dict[str, Any]] = deque(maxlen=512)
        self._关闭 = False
        self._已安排 = False

    def qsize(self) -> int:
        with self._锁:
            return len(self._待发)

    def _通知(self) -> None:
        with self._锁:
            self._已安排 = False
        self._事件.set()

    def 投递(self, 载荷: dict[str, Any]) -> None:
        with self._锁:
            if self._关闭:
                return
            唤醒 = not self._待发 and not self._已安排
            self._待发.append(载荷)
            if not 唤醒:
                return
            self._已安排 = True
        try:
            self.循环.call_soon_threadsafe(self._通知)
        except RuntimeError:
            取消订阅(self)

    async def get(self) -> dict[str, Any]:
        while True:
            with self._锁:
                if self._关闭:
                    raise asyncio.CancelledError
                if self._待发:
                    return self._待发.popleft()
                self._事件.clear()
            await self._事件.wait()

    def 关闭(self) -> None:
        with self._锁:
            if self._关闭:
                return
            self._关闭 = True
            self._待发.clear()
        try:
            self.循环.call_soon_threadsafe(self._事件.set)
        except RuntimeError:
            pass


def 订阅(数据库键: str, appid: str) -> 订阅队列 | None:
    if not (isinstance(appid, str) and 4 <= len(appid) <= 32 and appid.isascii() and appid.isdecimal()):
        return None
    队列 = 订阅队列((数据库键, appid))
    with _锁:
        库表 = _订阅.setdefault(appid, {})
        # 成员只在订阅变化时复制。收消息的线程只读不可变快照，不遍历别的机器人。
        库表[数据库键] = (*库表.get(数据库键, ()), 队列)
    return 队列


def 取消订阅(队列: 订阅队列) -> None:
    数据库键, appid = 队列.键
    with _锁:
        库表 = _订阅.get(appid)
        if 库表 and 数据库键 in 库表:
            其他 = tuple(项 for 项 in 库表[数据库键] if 项 is not 队列)
            if 其他:
                库表[数据库键] = 其他
            else:
                del 库表[数据库键]
                if not 库表:
                    del _订阅[appid]
    队列.关闭()


def 有订阅(appid: str | None = None) -> bool:
    return bool(_订阅) if appid is None else appid in _订阅


def 取订阅(数据库键: str, appid: str) -> tuple[订阅队列, ...]:
    库表 = _订阅.get(appid)
    return 库表.get(数据库键, ()) if 库表 else ()


def 分发(目标: tuple[订阅队列, ...], 载荷: dict[str, Any]) -> None:
    for 队列 in 目标:
        if 队列.循环.is_closed():
            取消订阅(队列)
        else:
            队列.投递(载荷)
