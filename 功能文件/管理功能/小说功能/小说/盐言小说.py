from __future__ import annotations

import asyncio
import gzip
import hashlib
import html
import json
import math
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, AsyncIterator, Iterable
from urllib.parse import unquote, urlsplit

import aiohttp
from yarl import URL

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)

try:
    from 功能文件.管理功能.网盘功能 import 百度网盘
except Exception:
    百度网盘 = None

try:
    from 功能文件.管理功能.网盘功能 import 小说网盘
except Exception:
    小说网盘 = None

from 功能文件.管理功能.基础功能 import 文件缓存 as 文件缓存工具

from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用, 创建平台缓存调用

_平台同步调用 = 创建平台同步调用('盐言')
_平台缓存调用 = 创建平台缓存调用('盐言', 文件缓存工具.删除小说缓存文件)
from 功能文件.管理功能.小说功能.功能.文本处理 import 去除章节正文重复标题, 格式化小说字数
外部提取地址 = "http://154.12.91.167:17324/extract"
知乎分享提取地址 = "http://103.236.77.248:32838/fetch"
章节详情地址模板 = "https://api.zhihu.com/km-indep-home/manuscript/{}/{}/header"
盐言目录地址模板 = "https://api.zhihu.com/km-indep-home/catalog/{}"
盐言目录页大小 = 100
盐言目录章节上限 = 10000
请求超时秒数 = 20
正文提取总超时秒数 = 90
正文提取读取超时秒数 = 75
盐言网页请求头 = {
    "Accept": "application/json,text/plain,*/*",
    "Accept-Encoding": "identity",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://story.zhihu.com/",
}


# 跨同进程热重载保留冷却与缓存；无凭据的公开资源才跨机器人复用。
盐言查询缓存 = globals().get("盐言查询缓存", {})
盐言查询锁 = globals().get("盐言查询锁", {})
盐言查询下次时间 = globals().get("盐言查询下次时间", {})
盐言查询拒绝冷却 = globals().get("盐言查询拒绝冷却", {})
盐言查询最短间隔 = 3
盐言查询缓存秒数 = 300
盐言访问拒绝冷却秒数 = 600


class _盐言查询错误(RuntimeError):
    def __init__(self, 分类: str, http状态: int = 0, *, 来源: str = "remote", 剩余秒数: int = 0):
        self.分类, self.http状态 = 分类, http状态
        self.来源 = 来源 if 来源 in {"remote", "error_cache", "channel_cooldown"} else "remote"
        self.剩余秒数 = max(0, min(盐言访问拒绝冷却秒数, int(剩余秒数)))
        super().__init__(f"HTTP {http状态}" if http状态 else "盐言查询暂不可用")


def _盐言超时分类(异常: BaseException) -> str:
    for 类名, 分类 in (("ConnectionTimeoutError", "connect_timeout"), ("SocketTimeoutError", "read_timeout"), ("ServerTimeoutError", "server_timeout")):
        类型 = getattr(aiohttp, 类名, None)
        if 类型 is not None and isinstance(异常, 类型):
            return 分类
    return "total_timeout"


async def _盐言低频读取(session, 地址: str | URL, 键: tuple, 通道: str, *, headers: dict, params=None, 上限: int = 8 * 1024 * 1024, timeout: aiohttp.ClientTimeout | None = None) -> bytes:
    # 一个通道串行，等待后再次查缓存，实现同资源并发请求合并。
    async with 盐言查询锁.setdefault(通道, asyncio.Lock()):
        当前 = time.monotonic()
        for 旧键, 项 in list(盐言查询缓存.items()):
            if 项["expires"] <= 当前:
                盐言查询缓存.pop(旧键, None)
        缓存 = 盐言查询缓存.get(键)
        if 缓存:
            if "error" in 缓存:
                raise _盐言查询错误(*缓存["error"], 来源="error_cache", 剩余秒数=math.ceil(缓存["expires"] - 当前))
            return 缓存["body"]
        # 403只冷却被拒绝的主机；429与旧版本通道冷却继续共同生效至到期。
        拒绝范围 = (通道, urlsplit(str(地址)).hostname or "")
        for 冷却键 in (通道, 拒绝范围):
            冷却 = 盐言查询拒绝冷却.get(冷却键)
            if 冷却 and 冷却[0] > 当前:
                raise _盐言查询错误(
                    "http_" + str(冷却[1]), 冷却[1], 来源="channel_cooldown",
                    剩余秒数=math.ceil(冷却[0] - 当前),
                )
            if 冷却:
                盐言查询拒绝冷却.pop(冷却键, None)
        等待 = 盐言查询下次时间.get(通道, 0) - 当前
        if 等待 > 0:
            await asyncio.sleep(等待)
        盐言查询下次时间[通道] = time.monotonic() + 盐言查询最短间隔
        try:
            请求参数 = {"timeout": timeout} if timeout is not None else {}
            async with session.get(地址, headers=headers, params=params, allow_redirects=False, **请求参数) as response:
                if response.status != 200:
                    raise _盐言查询错误("http_" + str(response.status), response.status)
                原始 = bytearray()
                async for 分块 in response.content.iter_chunked(65536):
                    原始.extend(分块)
                    if len(原始) > 上限:
                        raise _盐言查询错误("response_too_large")
            内容 = bytes(原始)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            状态 = exc.http状态 if isinstance(exc, _盐言查询错误) else 0
            分类 = exc.分类 if isinstance(exc, _盐言查询错误) else _盐言超时分类(exc) if isinstance(exc, TimeoutError) else "http_client_error" if isinstance(exc, aiohttp.ClientError) else "query_failed"
            if 状态 in {403, 429}:
                盐言查询拒绝冷却[通道 if 状态 == 429 else 拒绝范围] = (time.monotonic() + 盐言访问拒绝冷却秒数, 状态)
            # 缓存固定错误分类，不保存异常对象、响应正文或请求票据。
            while len(盐言查询缓存) >= 16:
                盐言查询缓存.pop(next(iter(盐言查询缓存)))
            盐言查询缓存[键] = {"expires": time.monotonic() + (600 if 状态 in {403, 429} else 60), "error": (分类, 状态)}
            raise _盐言查询错误(分类, 状态, 剩余秒数=盐言访问拒绝冷却秒数 if 状态 in {403, 429} else 0) from exc
        else:
            # 原始字节总量至多 16 MiB，至多 16 项，淘汰最早条目。
            while 盐言查询缓存 and (len(盐言查询缓存) >= 16 or sum(len(x.get("body", b"")) for x in 盐言查询缓存.values()) + len(内容) > 16 * 1024 * 1024):
                盐言查询缓存.pop(next(iter(盐言查询缓存)))
            盐言查询缓存[键] = {"expires": time.monotonic() + 盐言查询缓存秒数, "body": 内容}
            return 内容


class _盐言正文未就绪(RuntimeError):
    pass


小说缓存目录 = 文件缓存工具.小说缓存目录
文件声明 = (
    "声明：本文件由机器人自动整理生成，仅供个人学习交流和临时阅读使用。"
    "内容版权归原作者及相关平台所有，请勿用于商业用途或二次传播。"
    "如喜欢本书，请支持正版。"
)
链接正则 = re.compile(
    r"https?://(?:story\.zhihu\.com/manuscript/paid_column/[0-9]{8,30}/[0-9]{8,30}"
    r"|www\.zhihu\.com/market/paid_column/[0-9]{8,30}/section/[0-9]{8,30}"
    r"|zhuanlan\.zhihu\.com/p/[0-9]{1,30})(?![0-9A-Za-z_/-])(?:\?[^\s'\"<>，。；;！!]*)?",
    re.I,
)
允许主机 = {"story.zhihu.com", "zhuanlan.zhihu.com", "www.zhihu.com"}
知乎分享链接正则 = re.compile(
    r"https?://[^\s'\"<>，。；;！!]+", re.I,
)
正文键 = {
    "content",
    "body",
    "html",
    "text",
    "markdown",
    "richtext",
    "rich_text",
    "answercontent",
    "answer_content",
    "articlecontent",
    "article_content",
    "paidcontent",
    "paid_content",
    "正文",
    "内容",
    "文章内容",
    "回答内容",
}
标题键 = {
    "title",
    "name",
    "questiontitle",
    "question_title",
    "articletitle",
    "article_title",
    "contenttitle",
    "content_title",
    "booktitle",
    "book_title",
    "columntitle",
    "column_title",
    "标题",
    "名称",
    "问题标题",
    "文章标题",
}
class _正文HTML解析器(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.片段: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {
            "br",
            "p",
            "div",
            "section",
            "article",
            "li",
            "blockquote",
            "h1",
            "h2",
            "h3",
            "h4",
        }:
            self.片段.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {
            "p",
            "div",
            "section",
            "article",
            "li",
            "blockquote",
            "h1",
            "h2",
            "h3",
            "h4",
        }:
            self.片段.append("\n")

    def handle_data(self, data: str) -> None:
        self.片段.append(data)


def _规范键(值: Any) -> str:
    return re.sub(r"[\s_\-]", "", str(值 or "").strip().lower())


def _展开JSON文本(值: Any) -> Any:
    if not isinstance(值, str):
        return 值
    文本 = 值.strip()
    if 文本[:1] not in {"{", "["}:
        return 值
    try:
        return json.loads(文本)
    except (TypeError, ValueError, json.JSONDecodeError):
        return 值


def 清理正文(值: Any) -> str:
    if 值 is None:
        return ""
    if isinstance(值, (dict, list, tuple)):
        return _内容值转文本(值)
    文本 = html.unescape(str(值)).replace("\\r\\n", "\n").replace("\\n", "\n")
    文本 = re.sub(
        r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<title[\s\S]*?</title>",
        "",
        文本,
        flags=re.I,
    )
    if "<" in 文本 and ">" in 文本:
        解析器 = _正文HTML解析器()
        try:
            解析器.feed(文本)
            文本 = "".join(解析器.片段)
        except Exception:
            文本 = re.sub(r"<[^>]+>", "", 文本)
    文本 = html.unescape(文本).replace("\u200b", "").replace("\ufeff", "")
    行列表: list[str] = []
    for 行 in 文本.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        行 = re.sub(r"[ \t\u3000]+", " ", 行).strip()
        if 行列表 and not 行 and not 行列表[-1]:
            continue
        行列表.append(行)
    return "\n".join(行列表).strip()


def _内容值转文本(值: Any, 深度: int = 0) -> str:
    if 深度 > 12 or 值 is None:
        return ""
    值 = _展开JSON文本(值)
    if isinstance(值, str):
        return 清理正文(值)
    if isinstance(值, (list, tuple)):
        部分 = [_内容值转文本(项目, 深度 + 1) for 项目 in 值]
        return "\n\n".join(项目 for 项目 in 部分 if 项目).strip()
    if isinstance(值, dict):
        for 键 in (
            "text",
            "content",
            "body",
            "html",
            "value",
            "正文",
            "内容",
            "paragraphs",
            "blocks",
            "nodes",
            "children",
        ):
            if 键 in 值:
                文本 = _内容值转文本(值.get(键), 深度 + 1)
                if 文本:
                    return 文本
        子项 = 值.get("children") or 值.get("blocks") or 值.get("nodes")
        if isinstance(子项, (list, tuple)):
            return _内容值转文本(子项, 深度 + 1)
    return ""


def _遍历对象(根: Any, 最大深度: int = 10) -> Iterable[tuple[Any, int]]:
    待处理: list[tuple[Any, int]] = [(根, 0)]
    已访问: set[int] = set()
    while 待处理:
        当前, 深度 = 待处理.pop()
        if 当前 is None or 深度 > 最大深度:
            continue
        if isinstance(当前, (dict, list, tuple)):
            标识 = id(当前)
            if 标识 in 已访问:
                continue
            已访问.add(标识)
        yield 当前, 深度
        当前 = _展开JSON文本(当前)
        if isinstance(当前, dict):
            待处理.extend((值, 深度 + 1) for 值 in 当前.values())
        elif isinstance(当前, (list, tuple)):
            待处理.extend((值, 深度 + 1) for 值 in 当前)


def _字段值(根: Any, 目标键: set[str], *, 最长: bool = False) -> Any:
    目标键 = {_规范键(键) for 键 in 目标键}
    候选: list[Any] = []
    for 当前, _深度 in _遍历对象(根):
        if not isinstance(当前, dict):
            continue
        for 键, 值 in 当前.items():
            if _规范键(键) in 目标键 and 值 not in (None, "", [], {}):
                候选.append(值)
    if not 候选:
        return None
    if 最长:
        return max(候选, key=lambda 项: len(_内容值转文本(项)))
    return 候选[0]


def _解压响应(原始: bytes) -> bytes:
    if 原始.startswith(b"\x1f\x8b"):
        try:
            return gzip.decompress(原始)
        except OSError:
            return 原始
    return 原始


def _解析响应对象(原始: bytes) -> Any:
    原始 = _解压响应(原始)
    文本 = 原始.decode("utf-8", "replace").lstrip("\ufeff\n\r\t ")
    try:
        return json.loads(文本)
    except (TypeError, ValueError, json.JSONDecodeError):
        return 文本


def _解析盐言作者(值: Any) -> str:
    if isinstance(值, dict):
        return 清理正文(
            值.get("name")
            or 值.get("nick_name")
            or 值.get("nickname")
            or 值.get("display_name")
            or ""
        )
    if isinstance(值, (list, tuple)):
        for 项目 in 值:
            作者 = _解析盐言作者(项目)
            if 作者:
                return 作者
    return 清理正文(值)


def 解析盐言章节详情(
    原始: bytes | dict[str, Any], 业务编号: str = "", 章节编号: str = ""
) -> dict[str, Any]:
    数据 = _解析响应对象(原始) if isinstance(原始, bytes) else 原始
    if not isinstance(数据, dict):
        raise RuntimeError("盐言章节详情格式错误")
    if 数据.get("error"):
        raise RuntimeError("盐言章节详情返回错误")

    基础 = 数据.get("base") if isinstance(数据.get("base"), dict) else {}
    父级 = 数据.get("parent") if isinstance(数据.get("parent"), dict) else {}
    实际业务编号 = str(基础.get("business_id") or 业务编号 or "").strip()
    实际章节编号 = str(基础.get("id") or 章节编号 or "").strip()
    if 业务编号 and 实际业务编号 and 实际业务编号 != str(业务编号):
        raise RuntimeError("盐言章节详情专栏不匹配")
    if 章节编号 and 实际章节编号 and 实际章节编号 != str(章节编号):
        raise RuntimeError("盐言章节详情章节不匹配")

    作者 = _解析盐言作者(数据.get("authors"))
    if not 作者:
        作者 = _解析盐言作者(父级.get("authors"))
    标题 = 清理正文(数据.get("title") or 基础.get("title") or "")
    return {
        "business_id": 实际业务编号,
        "section_id": 实际章节编号,
        "title": 标题 or "盐言文章",
        "author": 作者 or "未知",
    }


async def _请求盐言章节详情(
    session: aiohttp.ClientSession,
    业务编号: str,
    章节编号: str,
) -> dict[str, Any]:
    原始 = await _盐言低频读取(
        session, 章节详情地址模板.format(业务编号, 章节编号),
        ("header", 业务编号, 章节编号), "zhihu", headers=盐言网页请求头,
    )
    return 解析盐言章节详情(原始, 业务编号, 章节编号)


def 解析字数(值: Any) -> int:
    if isinstance(值, bool):
        return 0
    if isinstance(值, (int, float)):
        return max(0, int(值))
    文本 = 清理正文(值).replace(",", "").replace("，", "")
    if not 文本:
        return 0
    匹配 = re.search(r"(\d+(?:\.\d+)?)\s*(万|千)?", 文本)
    if not 匹配:
        return 0
    数值 = float(匹配.group(1))
    if 匹配.group(2) == "万":
        数值 *= 10000
    elif 匹配.group(2) == "千":
        数值 *= 1000
    return max(0, int(数值))


def 解析盐言章节正文(原始: bytes, 默认标题: str = "") -> dict[str, str]:
    根对象 = _解析响应对象(原始)
    if isinstance(根对象, dict):
        代码 = 根对象.get("code")
        if 代码 not in (None, 0, "0"):
            raise RuntimeError("盐言正文接口返回错误")
    正文值 = _字段值(根对象, 正文键, 最长=True)
    正文 = _内容值转文本(正文值)
    if not 正文 and isinstance(根对象, str):
        正文 = 清理正文(根对象)
    if len(正文) < 2:
        raise RuntimeError("盐言章节正文为空")
    # 服务可能用 code=0 返回补录状态；这条固定提示不是文章正文。
    if 正文.rstrip("。.!！") == "正在补录中，请次日查看":
        raise _盐言正文未就绪("盐言章节正文尚未就绪")
    来源标题 = 清理正文(_字段值(根对象, 标题键))
    if 来源标题 in {"链接查阅", "文章详情", "盐言文章", "未知标题"}:
        来源标题 = ""
    标题 = 来源标题 or 清理正文(默认标题) or "盐言章节"
    return {"title": 标题, "content": 正文, "source_title": 来源标题}


def _规范盐言章节标题(值: Any) -> str:
    """用于校验正文来源标题，忽略空白和常见标题分隔符。"""
    文本 = 清理正文(值)
    return re.sub(r"[\s\W_]+", "", 文本, flags=re.UNICODE).lower()


def _盐言章节标题候选(值: Any) -> set[str]:
    标题 = _规范盐言章节标题(值)
    if not 标题:
        return set()
    候选 = {标题}
    去序号 = re.sub(r"^(?:第)?\d+(?:章|节|篇)?", "", 标题)
    if 去序号:
        候选.add(去序号)
    return 候选


def 盐言章节标题一致(期望标题: Any, 来源标题: Any) -> bool:
    """判断提取结果显式标题是否仍指向详情中的同一文章。"""
    期望候选 = _盐言章节标题候选(期望标题)
    来源候选 = _盐言章节标题候选(来源标题)
    return bool(期望候选 and 来源候选 and 期望候选 & 来源候选)


def _校验并固定盐言章节标题(结果: dict[str, str], 章节标题: str) -> dict[str, str]:
    """拒绝标题明确错配的正文，并始终使用当前文章详情标题写入 TXT。"""
    来源标题 = 清理正文(结果.pop("source_title", ""))
    详情标题 = 清理正文(章节标题)
    if 来源标题 and 详情标题 and not 盐言章节标题一致(详情标题, 来源标题):
        raise RuntimeError("盐言章节正文标题不匹配")
    if 详情标题:
        结果["title"] = 详情标题
    return 结果


async def _请求外部提取(
    session: aiohttp.ClientSession, 业务编号: str, 章节编号: str
) -> bytes:
    return await _盐言低频读取(
        session, 外部提取地址, ("extract", 业务编号, 章节编号), "extract",
        params={"q": 业务编号, "a": 章节编号},
        headers={"Accept": "application/json,text/plain,*/*", "User-Agent": "mantoubot/yanyan"},
        # 提取服务可能先获取并解析远端正文，不能沿用详情 GET 的 15 秒读取时限。
        timeout=aiohttp.ClientTimeout(total=正文提取总超时秒数, connect=10, sock_connect=8, sock_read=正文提取读取超时秒数),
    )


def _盐言错误分类(异常: BaseException, 深度: int = 0) -> str:
    """生成不含请求地址、响应正文或分享凭据的有限错误分类。"""
    if isinstance(异常, _盐言查询错误):
        return 异常.分类
    if isinstance(异常, asyncio.TimeoutError):
        return _盐言超时分类(异常)
    if isinstance(异常, aiohttp.ClientResponseError):
        return f"http_{int(异常.status)}"
    if isinstance(异常, aiohttp.ClientError):
        return "http_client_error"
    if 深度 < 5:
        原因 = getattr(异常, "__cause__", None) or getattr(异常, "__context__", None)
        if 原因 is not None and 原因 is not 异常:
            return _盐言错误分类(原因, 深度 + 1)
    文本 = str(异常 or "")
    状态码 = re.fullmatch(r"HTTP\s+(\d{3})", 文本, re.I)
    if 状态码:
        return f"http_{状态码.group(1)}"
    固定分类 = {
        "盐言正文接口返回错误": "provider_rejected",
        "盐言章节正文为空": "body_empty",
        "盐言章节正文尚未就绪": "body_pending",
        "盐言章节正文标题不匹配": "title_mismatch",
        "盐言章节正文不完整": "body_incomplete",
        "盐言章节正文获取失败": "body_fetch_failed",
        "盐言章节详情请求失败": "header_fetch_failed",
        "盐言链接参数不完整": "link_fields_missing",
    }
    return 固定分类.get(文本, type(异常).__name__)


async def _获取单章正文(
    session: aiohttp.ClientSession,
    来源: str,
    业务编号: str,
    章节: dict[str, Any],
) -> dict[str, str]:
    章节编号 = str(章节.get("id") or "").strip()
    章节标题 = str(章节.get("title") or "").strip()
    if not 章节编号:
        raise RuntimeError("盐言章节编号为空")

    原始 = await _请求外部提取(session, 业务编号, 章节编号)
    结果 = _校验并固定盐言章节标题(
        解析盐言章节正文(原始, 章节标题), 章节标题,
    )
    结果["section_id"] = 章节编号
    return 结果


async def _读取盐言专栏目录(session: aiohttp.ClientSession, 专栏编号: str) -> dict[str, Any]:
    目录: list[dict[str, Any]] = []
    已见章节: set[str] = set()
    总章节数 = 0
    书籍: dict[str, Any] = {}
    while True:
        偏移 = len(目录)
        原始 = await _盐言低频读取(
            session, 盐言目录地址模板.format(专栏编号), ("catalog", 专栏编号, 偏移), "zhihu",
            headers=盐言网页请求头, params={"limit": 盐言目录页大小, "offset": 偏移},
        )
        数据 = _解析响应对象(原始)
        if not isinstance(数据, dict) or 数据.get("error") or 数据.get("code") not in (None, 0, "0"):
            raise _盐言查询错误("catalog_invalid")
        项目, 分页 = 数据.get("data"), 数据.get("paging")
        if not isinstance(分页, dict) or not isinstance(项目, list):
            raise _盐言查询错误("catalog_invalid")
        本页总数, 页结束 = 分页.get("total"), 分页.get("is_end")
        页偏移, 页大小 = 分页.get("offset"), 分页.get("limit")
        if (type(本页总数) is not int or not 1 <= 本页总数 <= 盐言目录章节上限
                or type(页结束) is not bool or type(页偏移) is not int or 页偏移 != 偏移
                or type(页大小) is not int or not 1 <= 页大小 <= 盐言目录页大小
                or not 1 <= len(项目) <= 页大小 or 偏移 + len(项目) > 本页总数
                or 页结束 != (偏移 + len(项目) == 本页总数)
                or (not 页结束 and len(项目) != 页大小)):
            raise _盐言查询错误("catalog_incomplete")
        if 偏移 == 0:
            总章节数 = 本页总数
            专栏信息 = 数据.get("parent")
            if not isinstance(专栏信息, dict):
                专栏信息 = {}
            书籍 = {
                "title": 清理正文(专栏信息.get("title")) or "盐言专栏",
                "author": _解析盐言作者(数据.get("author")) or "未知",
                "intro": 清理正文(专栏信息.get("introduction")),
                "status": "完结",
                "column_id": 专栏编号,
            }
        elif 本页总数 != 总章节数:
            raise _盐言查询错误("catalog_incomplete")
        for 章节 in 项目:
            if not isinstance(章节, dict):
                raise _盐言查询错误("catalog_invalid")
            章节编号 = str(章节.get("section_id") or "")
            序号 = 章节.get("idx")
            标题 = 清理正文(章节.get("title")) if isinstance(章节.get("title"), str) else ""
            if (not re.fullmatch(r"[0-9]{8,30}", 章节编号) or 章节编号 in 已见章节
                    or str(章节.get("business_id") or "") != 专栏编号
                    or type(序号) is not int or 序号 != len(目录) or not 标题):
                raise _盐言查询错误("catalog_invalid")
            已见章节.add(章节编号)
            目录.append({"id": 章节编号, "title": 标题})
        if 页结束:
            return {**书籍, "chapters": 目录}


async def _下载盐言专栏(
    session: aiohttp.ClientSession, 来源: str, 书籍: dict[str, Any]
) -> dict[str, Any]:
    正文章节: list[dict[str, str]] = []
    跳过章数 = 0
    总字数 = 0
    for 目录章节 in 书籍["chapters"]:
        try:
            章节 = await _获取单章正文(session, 来源, 书籍["column_id"], 目录章节)
        except _盐言正文未就绪:
            跳过章数 += 1
            continue
        正文 = 章节.get("content", "")
        if (章节.get("section_id") != 目录章节["id"]
                or not 去除章节正文重复标题(目录章节["title"], 正文).strip()):
            raise _盐言查询错误("body_incomplete")
        总字数 += len(re.sub(r"\s+", "", 正文))
        正文章节.append(章节)
    if not 正文章节 and 跳过章数:
        raise _盐言正文未就绪("盐言章节正文尚未就绪")
    return {**书籍, "chapters": 正文章节, "word_count": 总字数, "pending_chapter_count": 跳过章数}


async def _准备盐言分享章节书籍(
    session: aiohttp.ClientSession, 来源: str
) -> dict[str, Any]:
    if _知乎分享提取来源(来源):
        return await _请求知乎分享提取书籍(session, 来源)
    文章编号 = 解析知乎文章编号(来源)
    if 文章编号:
        return await _请求知乎专栏文章(session, 文章编号)
    业务编号, 起始章节编号 = 解析盐言编号(来源)
    if not 业务编号 or not 起始章节编号:
        raise RuntimeError("盐言链接参数不完整")
    详情 = await _请求盐言章节详情(session, 业务编号, 起始章节编号)
    分享章节标题 = 清理正文(详情.get("title")) or "盐言章节"
    return {
        "title": 分享章节标题,
        "author": 详情.get("author") or "未知",
        "intro": "",
        "status": "完结",
        "word_count": 0,
        "chapters": [{"id": 起始章节编号, "title": 分享章节标题}],
        "column_id": 业务编号,
        "section_id": 起始章节编号,
    }


async def _下载盐言分享章节(
    session: aiohttp.ClientSession,
    来源: str,
    书籍: dict[str, Any],
) -> dict[str, Any]:
    章节列表 = list(书籍.get("chapters") or [])
    if len(章节列表) != 1:
        raise RuntimeError("盐言分享章节数量异常")
    if _知乎分享提取来源(来源):
        if 书籍.get("share_source_hash") != _知乎分享来源摘要(来源) or not 章节列表[0].get("content"):
            raise RuntimeError("盐言章节正文不完整")
        return 书籍
    if 解析知乎文章编号(来源):
        if 书籍.get("article_id") != 解析知乎文章编号(来源) or not 章节列表[0].get("content"):
            raise RuntimeError("盐言章节正文不完整")
        return 书籍
    章节 = await _获取单章正文(
        session,
        来源,
        str(书籍.get("column_id") or ""),
        章节列表[0],
    )
    if not str(章节.get("content") or "").strip():
        raise RuntimeError("盐言分享章节正文为空")
    书籍["title"] = str(章节.get("title") or 书籍.get("title") or "盐言章节")
    书籍["chapters"] = [章节]
    书籍["word_count"] = len(re.sub(r"\s+", "", str(章节.get("content") or "")))
    return 书籍


def _创建盐言会话() -> aiohttp.ClientSession:
    timeout = aiohttp.ClientTimeout(total=请求超时秒数, sock_connect=8, sock_read=15)
    connector = aiohttp.TCPConnector(
        limit=4,
        limit_per_host=4,
        ttl_dns_cache=300,
    )
    return aiohttp.ClientSession(timeout=timeout, connector=connector)


def _知乎App链接来源(来源: str) -> str:
    if not _是知乎分享提取链接(来源):
        return 来源
    内链 = urlsplit(来源).query[4:]
    for _ in range(2):
        if 内链.lower().startswith("https://"):
            break
        内链 = unquote(内链)
    return 内链


async def _解析盐言下载来源(来源: str) -> tuple[str, Any]:
    from . import 知乎小说
    原分享 = _知乎App链接来源(来源)
    来源 = 知乎小说.解包知乎公开链接(原分享) or 原分享
    已解析结果 = None
    if 知乎小说.提取知乎小说来源(来源):
        已解析结果 = await 知乎小说.转换知乎小说链接(来源)
        if getattr(已解析结果, "ok", None) is True and getattr(已解析结果, "resource_type", None) == "paid_content":
            书号 = getattr(已解析结果, "book_id", None)
            章节号 = getattr(已解析结果, "section_id", None)
            if (not isinstance(书号, str) or not re.fullmatch(r"[0-9]{1,32}", 书号)
                    or (章节号 is not None and (not isinstance(章节号, str) or not re.fullmatch(r"[0-9]{1,32}", 章节号)))):
                raise 知乎小说.知乎小说错误("link", "invalid_response")
            # 同一次公开换票结果供两条正文通道复用，不重复消耗分享票据。
            来源 = (f"https://story.zhihu.com/manuscript/paid_column/{书号}/{章节号}" if 章节号
                  else f"https://www.zhihu.com/xen/market/remix/paid_column/{书号}")
        else:
            实际来源 = getattr(已解析结果, "_resolved_source", None)
            if isinstance(实际来源, str) and 知乎小说.解包知乎公开链接(实际来源) == 实际来源:
                来源 = 实际来源
    return 来源, 已解析结果


async def 获取盐言正文(来源: str, 配置: Any = None) -> dict[str, Any]:
    from . import 知乎小说
    来源, 已解析结果 = await _解析盐言下载来源(来源)
    App书籍 = await 知乎小说.获取知乎VIP书籍(来源, 配置, 已解析结果=已解析结果)
    if App书籍 is not None:
        return App书籍
    async with _创建盐言会话() as session:
        专栏编号 = _解析知乎盐言专栏编号(来源)
        if 专栏编号:
            书籍 = await _读取盐言专栏目录(session, 专栏编号)
            return await _下载盐言专栏(session, 来源, 书籍)
        书籍 = await _准备盐言分享章节书籍(session, 来源)
        return await _下载盐言分享章节(session, 来源, 书籍)


def 获取盐言小说回复流(
    event: Any, 命令文本: str, 配置: Any = None
) -> AsyncIterator[str] | None:
    来源 = 提取直接盐言来源(命令文本) or 提取事件盐言来源(event)
    if not 来源:
        return None
    return 生成下载回复流(event, 来源, 配置)


async def _交付盐言书籍(event: Any, 书籍: dict[str, Any], 配置: Any = None) -> AsyncIterator[str]:
    章节 = list(书籍.get("chapters") or [])
    跳过章数 = 书籍.get("pending_chapter_count", 0)
    预期章数 = len(章节) + 跳过章数
    yield 格式化下载提示(书籍)
    文件名, 文件内容 = await _平台同步调用(生成小说文件内容,书籍)
    logger.info(
        f"盐言小说章节下载完成：业务编号={书籍.get('column_id')}, "
        f"成功={len(章节)}, 补录跳过={跳过章数}, 总数={预期章数}, 字数={书籍.get('word_count')}, "
        f"文件大小={len(文件内容)}"
    )
    发送结果 = await 准备发送文本文件(
        event,
        文件名,
        文件内容,
        配置,
        书名=书籍.get("title"),
        作者=书籍.get("author"),
    )
    源缓存路径 = 发送结果.get("source_cache_path")
    if 发送结果.get("sent"):
        启动百度后台上传并清理(配置, 源缓存路径, 文件名)
        return
    降级文本 = str(发送结果.get("fallback_text") or "")
    if 降级文本:
        try:
            yield 降级文本
        finally:
            启动百度后台上传并清理(配置, 源缓存路径, 文件名)
        return
    yield "文件发送失败，请稍后再试"


async def 生成下载回复流(event: Any, 来源: str, 配置: Any = None) -> AsyncIterator[str]:
    专栏编号 = _解析知乎盐言专栏编号(来源)
    阶段 = "app_request"
    try:
        from . import 知乎小说
        阶段 = "link"
        来源, 已解析结果 = await _解析盐言下载来源(来源)
        专栏编号 = _解析知乎盐言专栏编号(来源)
        阶段 = "app_request"
        App书籍 = await 知乎小说.获取知乎VIP书籍(来源, 配置, 已解析结果=已解析结果)
        if App书籍 is not None:
            阶段 = "app_delivery"
            async for 回复 in _交付盐言书籍(event, App书籍, 配置):
                yield 回复
            return
        阶段 = "create_session"
        async with _创建盐言会话() as session:
            if 专栏编号:
                阶段 = "column_catalog"
                书籍 = await _读取盐言专栏目录(session, 专栏编号)
            else:
                阶段 = "share_fetch" if _知乎分享提取来源(来源) else "article_fetch" if 解析知乎文章编号(来源) else "chapter_header"
                书籍 = await _准备盐言分享章节书籍(session, 来源)
            预期章数 = len(书籍["chapters"]) if 专栏编号 else 1
            logger.info(
                f"盐言小说开始下载：业务编号={书籍.get('column_id')}, "
                f"书名={书籍.get('title')}, 作者={书籍.get('author')}, "
                f"章节数={预期章数}"
            )
            阶段 = "body_extract"
            if 专栏编号:
                书籍 = await _下载盐言专栏(session, 来源, 书籍)
            else:
                书籍 = await _下载盐言分享章节(session, 来源, 书籍)
            阶段 = "body_validate"
            章节 = list(书籍.get("chapters") or [])
            跳过章数 = 书籍.get("pending_chapter_count", 0) if 专栏编号 else 0
            if (not 章节 or len(章节) + 跳过章数 != 预期章数
                    or any(not 项.get("content") for 项 in 章节)):
                raise RuntimeError("盐言章节正文不完整")
            阶段 = "delivery"
            async for 回复 in _交付盐言书籍(event, 书籍, 配置):
                yield 回复

    except _盐言正文未就绪:
        logger.info("盐言小说正文正在补录中，请次日查看：状态=body_pending")
        yield "正文正在补录中，请次日查看"
    except Exception as exc:
        if isinstance(exc, _盐言查询错误) and exc.http状态 in {403, 429}:
            # 缓存/冷却命中没有发出HTTP请求，不能重复报作新的远端下载失败。
            写日志 = logger.warning if exc.来源 == "remote" else logger.debug
            写日志(
                "盐言小说请求暂缓：stage=%s, category=%s, http_status=%d, source=%s, retry_after=%d",
                阶段, exc.分类, exc.http状态, exc.来源, exc.剩余秒数,
            )
            yield "当前访问受限，请稍后再试" if exc.http状态 == 403 else "请求较多，请稍后再试"
            return
        获取诊断 = getattr(locals().get("知乎小说"), "获取知乎请求错误诊断", None)
        诊断 = 获取诊断(exc, fallback_stage=阶段) if callable(获取诊断) else {}
        日志阶段 = 诊断.get("stage")
        日志分类 = 诊断.get("category")
        logger.warning(
            "盐言小说下载失败：阶段=%s, 错误类型=%s, 错误分类=%s, HTTP状态=%s, 业务码=%s",
            日志阶段 if 日志阶段 and 日志阶段 != "unknown" else 阶段,
            诊断.get("error_type", type(exc).__name__),
            日志分类 if 日志分类 and 日志分类 != "unknown" else _盐言错误分类(exc),
            诊断.get("http_status") if 诊断.get("http_status") is not None else "none",
            诊断.get("code") if 诊断.get("code") is not None else "none",
        )
        yield "下载失败 请重试"


def 生成小说文件内容(书籍: dict[str, Any]) -> tuple[str, bytes]:
    书名 = str(书籍.get("title") or "盐言文章").strip()
    作者 = str(书籍.get("author") or "未知").strip()
    章节 = 书籍.get("chapters") or []
    if not 章节 or any(not str(项目.get("content") or "").strip() for 项目 in 章节):
        raise RuntimeError("盐言章节正文不完整")
    行列表 = [
        文件声明,
        "",
        f"名称：{书名}",
        f"作者：{作者}",
        f"状态：{书籍.get('status') or '完结'}",
        f"字数：{格式化字数(书籍.get('word_count'))}",
        f"书籍ID：{书籍.get('column_id') or 书籍.get('question_id') or '未知'}",
        f"章节数：{len(章节)}",
        "",
    ]
    简介 = str(书籍.get("intro") or "").strip()
    if 简介:
        行列表.extend(["简介：", 简介, ""])
    for 序号, 项目 in enumerate(章节, 1):
        标题 = str(项目.get("title") or f"第{序号}节").strip()
        正文 = 去除章节正文重复标题(标题, 项目.get("content"))
        if not 正文:
            continue
        行列表.extend([标题, "", 正文, ""])
    文本 = "\n".join(行列表).replace("\r\n", "\n").replace("\r", "\n")
    return 生成小说文件名(书籍), 文本.replace("\n", "\r\n").encode("utf-8")


def 生成小说文件名(书籍: dict[str, Any]) -> str:
    状态原值 = str(书籍.get("status") or "")
    状态 = "完结" if "完" in 状态原值 else "连载" if "连载" in 状态原值 else "未知"
    return f"[{状态}]书名：{清理文件名(书籍.get('title') or '盐言文章')} 作者：{清理文件名(书籍.get('author') or '未知')}.txt"


def 格式化下载提示(书籍: dict[str, Any]) -> str:
    行列表 = [
        f"书名：{书籍.get('title') or '未知'}",
        f"作者：{书籍.get('author') or '未知'}",
        f"状态：{书籍.get('status') or '完结'}",
        f"章节：{len(书籍.get('chapters') or [])} 章",
        f"字数：{格式化字数(书籍.get('word_count'))}",
    ]
    跳过章数 = 书籍.get("pending_chapter_count", 0)
    if 跳过章数:
        行列表.append(f"已跳过 {跳过章数} 章（正文正在补录中）")
    行列表.extend(["", "正在下载中请稍等....."])
    return "\n".join(行列表)


def 格式化字数(值: Any) -> str:
    显示值 = 格式化小说字数(值)
    return 显示值 if 显示值 != "未知" else 格式化小说字数(解析字数(值))


async def 准备发送文本文件(
    event: Any,
    文件名: str,
    文件内容: bytes,
    配置: Any = None,
    *,
    书名: Any = "",
    作者: Any = "",
) -> dict[str, Any]:
    缓存路径 = await _平台缓存调用(写入缓存,文件名, 文件内容)
    if 小说网盘 is None:
        删除缓存(缓存路径)
        return {
            "sent": False,
            "fallback_text": "",
            "source_cache_path": None,
            "error": "网盘模块未加载",
        }
    try:
        上传结果 = await 小说网盘.上传小说并获取分享链接(配置, 缓存路径, 文件名)
        if not 上传结果.get("success"):
            logger.warning(
                f"盐言小说主网盘上传失败：文件={文件名}, 错误={type(上传结果.get('error')).__name__}"
            )
            删除缓存(缓存路径)
            return {
                "sent": False,
                "fallback_text": "",
                "source_cache_path": None,
                "error": "上传失败",
            }
        完成结果 = await 小说网盘.发送小说下载结果(
            event, 书名, 作者, 上传结果
        )
        if 完成结果.get("sent"):
            return {
                "sent": True,
                "fallback_text": "",
                "source_cache_path": 缓存路径,
                "error": "",
            }
        降级文本 = str(完成结果.get("fallback_text") or "")
        if 降级文本:
            return {
                "sent": False,
                "fallback_text": 降级文本,
                "source_cache_path": 缓存路径,
                "error": "",
            }
        删除缓存(缓存路径)
        return {
            "sent": False,
            "fallback_text": "",
            "source_cache_path": None,
            "error": "发送失败",
        }
    except Exception as exc:
        logger.warning(
            f"盐言小说主网盘上传异常：文件={文件名}, 错误={type(exc).__name__}"
        )
        删除缓存(缓存路径)
        return {
            "sent": False,
            "fallback_text": "",
            "source_cache_path": None,
            "error": "上传异常",
        }


def 启动百度后台上传并清理(配置: Any, 源缓存路径: Any, 文件名: str) -> None:
    if not 源缓存路径:
        return

    async def _任务() -> None:
        try:
            if 百度网盘 is not None:
                await 百度网盘.后台上传小说文件(配置, 源缓存路径, 文件名)
        except Exception as exc:
            logger.warning(
                f"盐言小说百度后台上传异常：文件={文件名}, 错误={type(exc).__name__}"
            )
        finally:
            删除缓存(源缓存路径)

    try:
        asyncio.create_task(_任务())
    except RuntimeError:
        删除缓存(源缓存路径)


def 写入缓存(文件名: str, 文件内容: bytes) -> Path:
    for _缓存写入重试 in range(1000):
        try:
            小说缓存目录.mkdir(parents=True, exist_ok=True)
            基础名 = Path(清理文件名(文件名)).name or "盐言文章.txt"
            if not 基础名.lower().endswith(".txt"):
                基础名 += ".txt"
            路径 = 小说缓存目录 / 基础名
            for 序号 in range(1000):
                候选 = 路径 if 序号 == 0 else 小说缓存目录 / f"{路径.stem}_{序号}{路径.suffix}"
                if not 候选.exists():
                    文件缓存工具.独占写入小说缓存(候选, 文件内容)
                    文件缓存工具.标记小说缓存正在使用(候选)
                    return 候选
            raise RuntimeError("下载缓存文件过多")
        except 文件缓存工具.小说缓存文件已存在:
            continue
    raise RuntimeError("小说缓存文件名冲突")


def 删除缓存(路径: Any) -> None:
    if not 路径:
        return
    文件缓存工具.删除小说缓存文件(路径)


def 清理文件名(值: Any) -> str:
    文本 = re.sub(r"[\\/:*?\"<>|]+", "_", str(值 or "").strip())
    return 文本[:80] or "盐言文章"


def 解析知乎文章编号(来源: str) -> str:
    try:
        地址 = urlsplit(来源)
        匹配 = re.fullmatch(r"/p/([0-9]{1,30})/?", 地址.path)
        if 地址.scheme.lower() in {"http", "https"} and 地址.netloc.lower() == "zhuanlan.zhihu.com" and 匹配:
            return 匹配.group(1)
    except ValueError:
        pass
    return ""


async def _请求知乎专栏文章(session: aiohttp.ClientSession, 文章编号: str) -> dict[str, Any]:
    # 专栏文章 ID 不能当作盐言专栏/章节 ID，独立读取官方文章资源。
    原始 = await _盐言低频读取(
        session, f"https://www.zhihu.com/api/v4/articles/{文章编号}",
        ("article", 文章编号), "zhihu", headers=盐言网页请求头,
    )
    文章 = json.loads(原始)
    if not isinstance(文章, dict) or str(文章.get("id") or "") != 文章编号:
        raise RuntimeError("知乎文章编号不匹配")
    标题 = 清理正文(文章.get("title"))
    正文 = 清理正文(文章.get("content"))
    if not 标题 or not 正文:
        raise RuntimeError("盐言章节正文为空")
    作者 = 文章.get("author")
    return {
        "title": 标题,
        "author": 清理正文(作者.get("name")) if isinstance(作者, dict) else "未知",
        "status": "完结",
        "word_count": len(re.sub(r"\s+", "", 正文)),
        "article_id": 文章编号,
        "column_id": 文章编号,
        "chapters": [{"id": 文章编号, "title": 标题, "content": 正文}],
    }


def 解析盐言编号(来源: str) -> tuple[str, str]:
    try:
        地址 = urlsplit(来源)
        if 地址.scheme.lower() not in {"http", "https"}:
            return "", ""
    except ValueError:
        return "", ""
    主机 = 地址.netloc.lower()
    if 主机 == "story.zhihu.com":
        匹配 = re.fullmatch(r"/manuscript/paid_column/([0-9]{8,30})/([0-9]{8,30})/?", 地址.path)
    elif 主机 == "www.zhihu.com":
        匹配 = re.fullmatch(r"/market/paid_column/([0-9]{8,30})/section/([0-9]{8,30})/?", 地址.path)
    else:
        return "", ""
    return (匹配.group(1), 匹配.group(2)) if 匹配 else ("", "")


def _是盐言链接(值: str) -> bool:
    if _知乎分享提取来源(值):
        return True
    try:
        地址 = urlsplit(值)
    except ValueError:
        return False
    主机 = (地址.hostname or "").lower().strip(".")
    return 主机 in 允许主机 and bool(解析盐言编号(值)[0] or 解析知乎文章编号(值))


def _解析知乎盐言专栏编号(值: str) -> str:
    if len(值) > 16384 or re.search(r"\s", 值):
        return ""
    try:
        地址 = urlsplit(值)
    except ValueError:
        return ""
    if 地址.scheme.lower() != "https" or 地址.netloc.lower() != "www.zhihu.com":
        return ""
    匹配 = re.fullmatch(r"/xen/market/remix/paid_column/([0-9]{8,30})/?", 地址.path)
    return 匹配.group(1) if 匹配 else ""


def _是知乎原始分享链接(值: str) -> bool:
    if len(值) > 16384 or re.search(r"\s", 值):
        return False
    try:
        地址 = urlsplit(值)
        return (
            地址.scheme.lower() == "https"
            and 地址.netloc.lower() in {"soia.zhihu.com", "oia.zhihu.com"}
            and 地址.path == "/km_paid_content/share"
            and not 地址.fragment
        )
    except ValueError:
        return False


def _是知乎分享提取链接(值: str) -> bool:
    """仅接受指定服务包装的知乎分享地址，不拆分或重写实际请求参数。"""
    if len(值) > 16384 or re.search(r"\s", 值):
        return False
    try:
        地址 = urlsplit(值)
        if 地址.scheme.lower() != "http" or 地址.netloc.lower() != "103.236.77.248:32838" or 地址.path != "/fetch" or 地址.fragment:
            return False
        if not 地址.query.startswith("url="):
            return False
        内链 = 地址.query[4:]
        # url= 后未编码的 & 也是分享参数；只拒绝重复目标，不把这些参数截掉。
        if any(unquote(项.split("=", 1)[0]).lower() == "url" for 项 in 内链.split("&")[1:]):
            return False
        for _ in range(2):
            if 内链.lower().startswith("https://"):
                break
            内链 = unquote(内链)
        return _是知乎原始分享链接(内链)
    except ValueError:
        return False


def _知乎分享提取来源(来源: str) -> str:
    if _是知乎分享提取链接(来源):
        return 来源
    if _是知乎原始分享链接(来源):
        # 保留分享票据的原始编码，不将 & 拆成外层参数后重新编码。
        包装地址 = 知乎分享提取地址 + "?url=" + 来源
        return 包装地址 if _是知乎分享提取链接(包装地址) else ""
    return ""


def _知乎分享来源摘要(来源: str) -> str:
    return hashlib.sha256((_知乎分享提取来源(来源) or 来源).encode("utf-8")).hexdigest()


async def _请求知乎分享提取书籍(session: aiohttp.ClientSession, 来源: str) -> dict[str, Any]:
    请求地址 = _知乎分享提取来源(来源)
    if not 请求地址:
        raise _盐言查询错误("link_fields_missing")
    摘要 = _知乎分享来源摘要(来源)
    原始 = await _盐言低频读取(
        session, URL(请求地址, encoded=True), ("share_fetch", 摘要), "share_fetch",
        headers={"Accept": "application/json", "User-Agent": "mantoubot/yanyan"},
        timeout=aiohttp.ClientTimeout(total=正文提取总超时秒数, connect=10, sock_connect=8, sock_read=正文提取读取超时秒数),
    )
    数据 = _解析响应对象(原始)
    if not isinstance(数据, dict):
        raise _盐言查询错误("share_response_invalid")
    if 数据.get("ok") is not True:
        raise _盐言查询错误("provider_rejected")
    项目列表 = 数据.get("items")
    if not isinstance(项目列表, list) or len(项目列表) != 1:
        raise _盐言查询错误("share_item_count")
    项目 = 项目列表[0]
    if not isinstance(项目, dict) or 项目.get("ok") is not True:
        raise _盐言查询错误("provider_rejected")
    标题 = 清理正文(项目.get("title")) if isinstance(项目.get("title"), str) else ""
    书号 = str(项目.get("book_id") or "")
    if not 标题 or not isinstance(项目.get("content"), str) or not re.fullmatch(r"[1-9][0-9]{0,29}", 书号):
        raise _盐言查询错误("share_fields_missing")
    章节 = 解析盐言章节正文(json.dumps({"title": 标题, "content": 项目["content"]}, ensure_ascii=False).encode("utf-8"), 标题)
    章节.pop("source_title", None)
    章节["id"] = 书号
    return {
        "title": 标题,
        "author": 清理正文(项目.get("author")) if isinstance(项目.get("author"), str) and 项目["author"].strip() else "未知",
        "intro": "",
        "status": "完结",
        "word_count": len(re.sub(r"\s+", "", 章节["content"])),
        "column_id": 书号,
        "chapters": [章节],
        "share_source_hash": 摘要,
    }


def 提取盐言链接(值: Any) -> str:
    if 值 is None:
        return ""
    if isinstance(值, dict):
        值 = list(值.values())
    候选专栏页 = ""
    if isinstance(值, (list, tuple, set)):
        for 子值 in 值:
            结果 = 提取盐言链接(子值)
            if not 结果:
                continue
            if not _解析知乎盐言专栏编号(结果):
                return 结果
            if not 候选专栏页:
                候选专栏页 = 结果
        return 候选专栏页
    文本 = html.unescape(str(值)).replace("\\/", "/")
    原文本 = 文本
    from . import 知乎小说
    for 次数 in range(3):
        # 按整条 URL 检查，兼容原始分享/包装链接并保留票据的 +/% 字节。
        for 匹配 in 知乎分享链接正则.finditer(文本):
            链接 = 匹配.group(0).rstrip("`)]}>，。；;！!")
            try:
                是官方包装 = (urlsplit(链接).hostname or "").lower() == "link.zhihu.com"
            except ValueError:
                是官方包装 = False
            if 是官方包装:
                内层来源 = 知乎小说.解包知乎公开链接(链接)
                有效来源 = (知乎小说.提取知乎小说来源(内层来源)
                        or (内层来源 if 解析知乎文章编号(内层来源) else ""))
                if 有效来源:
                    if not _解析知乎盐言专栏编号(有效来源):
                        return 有效来源
                    if not 候选专栏页:
                        候选专栏页 = 有效来源
                # 被拒绝的包装不能再经全局解码后捞出内层章节绕过校验。
                文本 = 文本.replace(匹配.group(0), " ", 1)
                continue
            if _知乎分享提取来源(链接):
                return 链接
            专栏候选 = 链接.partition("](")[0]
            if not 候选专栏页 and _解析知乎盐言专栏编号(专栏候选):
                候选专栏页 = 专栏候选
            if not _是盐言链接(链接) and not 知乎小说.提取知乎小说来源(链接):
                # 任意外链中夹带知乎地址，也不能被后续整段解码当作来源。
                文本 = 文本.replace(匹配.group(0), " ", 1)
        if 次数 == 2:
            break
        解码 = unquote(文本)
        if 解码 == 文本:
            break
        文本 = 解码
    for 匹配 in 链接正则.finditer(文本):
        链接 = 匹配.group(0).rstrip("`)]}>，。；;！!")
        if _是盐言链接(链接):
            return 链接
    if 候选专栏页:
        return 候选专栏页
    小说来源 = 知乎小说.提取知乎小说来源(原文本)
    if 小说来源:
        return 小说来源
    文章来源 = 知乎小说.解包知乎公开链接(原文本)
    return 文章来源 if 解析知乎文章编号(文章来源) else ""


def 提取直接盐言来源(命令文本: Any) -> str | None:
    链接 = 提取盐言链接(命令文本)
    return 链接 or None


def 提取事件盐言来源(event: Any) -> str | None:
    对象列表 = [event, getattr(event, "message_obj", None)]
    for 对象 in 对象列表:
        if 对象 is None:
            continue
        for 字段名 in ("message_str", "raw_message", "message", "raw_data", "data"):
            链接 = 提取盐言链接(
                getattr(对象, 字段名, None)
                if not isinstance(对象, dict)
                else 对象.get(字段名)
            )
            if 链接:
                return 链接
    return None
