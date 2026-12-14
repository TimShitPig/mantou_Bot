"""小说分享链接与正文的通用文本处理。"""

from __future__ import annotations

import re
import urllib.parse
from collections.abc import Iterator
from decimal import Decimal, InvalidOperation


小说分享协议 = r"(?:https?|qb)://"
_网址字符 = r"[^\s'\"<>`，。；、！？：《》【】（）“”‘’\u200b\u3400-\u9fff]"
# 允许两个地址直接相连。查询串和片段里的回跳地址仍属于原链接。
_分享链接 = re.compile(rf"{小说分享协议}(?:(?!{小说分享协议}|[?#]){_网址字符})+(?:[?#]{_网址字符}*)?", re.I)


def 提取小说分享链接(文本: str) -> Iterator[str]:
    """按消息中的出现顺序拆出独立链接，保留查询串内的跳转地址。"""
    if r"\/" in 文本:
        文本 = re.sub(r"\\+/", "/", 文本)
    for 匹配 in _分享链接.finditer(文本):
        yield 匹配.group().rstrip(")]},.;!\\").replace("&amp;", "&")


def _指令链编码(文本: str) -> str:
    """QQ 官方 Markdown 指令链属性必须 URL 编码，单项最多 100 个字符。"""
    值 = str(文本 or "")[:100]
    return urllib.parse.quote(值, safe="")


def 生成小说文字指令(发送文本: str, 外显文本: str) -> str:
    """点击后只填入命令，由用户确认并发送。"""
    return (
        f'<qqbot-cmd-input text="{_指令链编码(发送文本)}" '
        f'show="{_指令链编码(外显文本)}" reference="false" />'
    )


def 去除章节正文重复标题(标题: object, 正文: object) -> str:
    """删除正文首行中与章节标题完全相同的重复标题。"""
    文本 = str(正文 or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    标题文本 = str(标题 or "").strip()
    if not 文本 or not 标题文本:
        return 文本

    行列表 = 文本.split("\n")
    首行 = 行列表[0].strip().lstrip("\ufeff")
    if _标题比较值(首行) != _标题比较值(标题文本):
        return 文本
    return "\n".join(行列表[1:]).lstrip("\n").strip()


def _标题比较值(文本: str) -> str:
    return re.sub(r"\s+", "", str(文本 or "")).strip()


def 格式化小说字数(值: object) -> str:
    """转换显示单位，调用方继续保留平台返回的精确字数。"""
    if 值 is None or isinstance(值, bool):
        return "未知"
    文本 = re.sub(r"[\s,，]", "", str(值))
    带单位 = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)(万|亿)字?", 文本)
    if 带单位:
        return (文本 if 文本.endswith("字") else f"{文本}字") if Decimal(带单位[1]) > 0 else "未知"
    数字文本 = 文本[:-1] if 文本.endswith("字") else 文本
    if not re.fullmatch(r"[0-9]+(?:\.0+)?", 数字文本):
        return "未知"
    try:
        数字 = int(Decimal(数字文本))
        if 数字 >= 10000:
            万字 = f"{Decimal(数字) / 10000:.2f}".rstrip("0").rstrip(".")
            return f"{万字}万字"
        return f"{数字:,}字" if 数字 > 0 else "未知"
    except (InvalidOperation, ValueError, OverflowError):
        return "未知"
