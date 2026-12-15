"""按一次小说交付收集阶段耗时，网盘子任务继承当前上下文。"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter
from typing import Iterator


@dataclass
class 交付记录:
    网盘: str = "未确定"
    耗时: dict[str, float] = field(default_factory=dict)
    OSS文件字节: int = 0
    OSS分片数: int = 0
    OSS尝试次数: int = 0
    OSS传输成功: bool = False

    def 摘要(self) -> str:
        主步骤 = ("生成TXT", "写入缓存", "网盘处理合计", "QQ发送")
        字段 = [f"{名称}={self.耗时[名称]:.3f}s" for 名称 in 主步骤 if 名称 in self.耗时]
        明细 = [f"{名称}={值:.3f}s" for 名称, 值 in self.耗时.items() if 名称 not in 主步骤]
        if self.OSS尝试次数:
            明细.extend((
                f"OSS文件字节={self.OSS文件字节}",
                f"OSS分片数={getattr(self, 'OSS分片数', 0) or 1}",
                f"PUT次数={self.OSS尝试次数}",
            ))
            传输耗时 = self.耗时.get("OSS分片PUT", 0.0)
            if self.OSS传输成功 and 传输耗时 > 0:
                # 按成功交付的一份原文件计算，包含失败 PUT 花费的时间。
                明细.append(f"PUT有效速率={self.OSS文件字节 * 8 / 1_000_000 / 传输耗时:.2f}Mbps")
        if 明细:
            字段.append("网盘明细（含子步骤）=[" + ", ".join(明细) + "]")
        return ", ".join(字段)


_当前记录: ContextVar[交付记录 | None] = globals().get(
    "_当前记录", ContextVar("mantou_delivery_timing", default=None)
)


@contextmanager
def 采集() -> Iterator[交付记录]:
    记录 = 交付记录()
    令牌 = _当前记录.set(记录)
    try:
        yield 记录
    finally:
        _当前记录.reset(令牌)


def 设置网盘(名称: str) -> None:
    记录 = _当前记录.get()
    if 记录 is not None:
        记录.网盘 = 名称 if 名称 in ("夸克网盘", "UC网盘", "百度网盘", "直接文件") else "未确定"


@contextmanager
def 阶段(名称: str) -> Iterator[None]:
    记录 = _当前记录.get()
    if 记录 is None:
        yield
        return
    开始 = perf_counter()
    try:
        yield
    finally:
        记录.耗时[名称] = 记录.耗时.get(名称, 0.0) + (perf_counter() - 开始)


def 记录排队(开始: float) -> None:
    记录 = _当前记录.get()
    if 记录 is not None:
        记录.耗时["夸克排队"] = perf_counter() - 开始


def 记录OSS传输(文件大小: int) -> None:
    记录 = _当前记录.get()
    if 记录 is not None:
        记录.OSS文件字节 = 文件大小
        记录.OSS尝试次数 = getattr(记录, "OSS尝试次数", 0) + 1
        记录.OSS传输成功 = False


def 记录OSS准备(文件大小: int, 分片数: int = 1) -> None:
    记录 = _当前记录.get()
    if 记录 is not None:
        记录.OSS文件字节 = 文件大小
        记录.OSS分片数 = max(1, int(分片数))
        记录.OSS尝试次数 = 0
        记录.OSS传输成功 = False


def 记录OSS分片尝试() -> None:
    记录 = _当前记录.get()
    if 记录 is not None:
        记录.OSS尝试次数 = getattr(记录, "OSS尝试次数", 0) + 1


def 确认OSS传输() -> None:
    记录 = _当前记录.get()
    if 记录 is not None:
        记录.OSS传输成功 = True
