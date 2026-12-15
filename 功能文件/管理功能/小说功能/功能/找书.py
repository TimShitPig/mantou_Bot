from __future__ import annotations

from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用

_平台同步调用 = 创建平台同步调用('番茄')

import asyncio
import html
import importlib
import json
import math
import re
import time
import unicodedata
import urllib.parse
from collections import Counter
from contextlib import AsyncExitStack
from contextvars import ContextVar
from difflib import SequenceMatcher
from typing import Any, AsyncIterator, Awaitable, Callable, Coroutine, Iterable, Iterator

import aiohttp
from yarl import URL

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)

from 功能文件.管理功能.基础功能.插件运行.权限工具 import 获取发送者QQ, 读取字段
from 功能文件.管理功能.小说功能.功能 import 小说功能开关
from 功能文件.管理功能.小说功能.功能.文本处理 import 生成小说文字指令

try:
    from 功能文件.管理功能.基础功能.插件运行.权限工具 import 是QQ官方机器人
except Exception:

    def 是QQ官方机器人(event: Any) -> bool:  # type: ignore
        return False


try:
    from 功能文件.管理功能.小说功能.小说 import 七猫小说
except Exception as exc:
    七猫小说 = None
    logger.warning(f"找书加载七猫失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 书旗小说
except Exception as exc:
    书旗小说 = None
    logger.warning(f"找书加载书旗失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 追书小说
except Exception as exc:
    追书小说 = None
    logger.warning(f"找书加载追书失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 番茄小说
except Exception as exc:
    番茄小说 = None
    logger.warning(f"找书加载番茄失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 得间小说
except Exception as exc:
    得间小说 = None
    logger.warning(f"找书加载得间失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 点众小说
except Exception as exc:
    点众小说 = None
    logger.warning(f"找书加载点众失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import QQ阅读 as QQ阅读小说
except Exception as exc:
    QQ阅读小说 = None
    logger.warning(f"找书加载QQ阅读失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import QQ浏览器小说
except Exception as exc:
    QQ浏览器小说 = None
    logger.warning(f"找书加载QQ浏览器失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 塔读小说
except Exception as exc:
    塔读小说 = None
    logger.warning(f"找书加载塔读失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 百度小说
except Exception as exc:
    百度小说 = None
    logger.warning(f"找书加载百度失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 小米小说
except Exception as exc:
    小米小说 = None
    logger.warning(f"找书加载小米失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 宜搜小说
except Exception as exc:
    宜搜小说 = None
    logger.warning(f"找书加载宜搜失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 米读小说
except Exception as exc:
    米读小说 = None
    logger.warning(f"找书加载米读失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 猫眼小说
except Exception as exc:
    猫眼小说 = None
    logger.warning(f"找书加载猫眼失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 酷我小说
except Exception as exc:
    酷我小说 = None
    logger.warning(f"找书加载酷我失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 酷匠小说
except Exception as exc:
    酷匠小说 = None
    logger.warning(f"找书加载酷匠失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 连城小说
except Exception as exc:
    连城小说 = None
    logger.warning(f"找书加载连城失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 西瓜免费小说
except Exception as exc:
    西瓜免费小说 = None
    logger.warning("找书加载西瓜免费小说失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 疯读小说
except Exception as exc:
    疯读小说 = None
    logger.warning("找书加载疯读失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 少年梦小说
except Exception as exc:
    少年梦小说 = None
    logger.warning("找书加载少年梦失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 知乎小说
except Exception as exc:
    知乎小说 = None
    logger.warning("找书加载知乎失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import STV小说
except Exception as exc:
    STV小说 = None
    logger.warning("找书加载STV失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 菠萝包小说
except Exception as exc:
    菠萝包小说 = None
    logger.warning(f"找书加载菠萝包失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 晋江小说
except Exception as exc:
    晋江小说 = None
    logger.warning(f"找书加载晋江失败：错误={exc}")

try:
    from 功能文件.管理功能.小说功能.小说 import 话本小说
except Exception as exc:
    话本小说 = None
    logger.warning("找书加载话本失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 疯狂追书小说
except Exception as exc:
    疯狂追书小说 = None
    logger.warning("找书加载疯狂追书失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 梧桐小说
except Exception as exc:
    梧桐小说 = None
    logger.warning("找书加载梧桐失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 起点小说
except Exception as exc:
    起点小说 = None
    logger.warning("找书加载起点失败：错误类型=%s", type(exc).__name__)

try:
    from 功能文件.管理功能.小说功能.小说 import 书耽小说
except Exception as exc:
    书耽小说 = None
    logger.warning("找书加载书耽失败：错误类型=%s", type(exc).__name__)

try:
    ZLibrary小说 = importlib.import_module(
        "功能文件.管理功能.小说功能.小说.Z-Library小说"
    )
except Exception as exc:
    ZLibrary小说 = None
    logger.warning("找书加载ZLibrary下载器失败：错误类型=%s", type(exc).__name__)


每页数量 = 5
会话等待秒数 = 600
# 候选条数按"页"折算：番茄每页 30 条、番茄畅听每页 20 条，其余平台单次
# 返回整页后由需要数量截断。全平台搜索每个平台只取首页即可完成跨平台
# 比对；指定平台时用户只看一个来源，取满 5 页候选才看得到该平台的全部书。
找书全平台单页候选数 = 30
找书指定平台候选数 = 150
找书单平台超时秒数 = 12.0
找书ZLibrary单独查询超时秒数 = 330.0
找书联想超时秒数 = 5.0
找书容错补搜上限 = 3
找书容错补搜预算秒数 = 8.0
找书容错补搜并发数 = 8
找书盐言最小补搜预算秒数 = 4.0
_找书平台调用状态: ContextVar[dict[str, bool] | None] = ContextVar("找书平台调用状态", default=None)
找书结果缓存秒数 = 60.0
找书结果缓存上限 = 128
找书会话: dict[str, dict[str, Any]] = {}
正在处理的找书: dict[str, object] = {}
找书结果缓存: dict[
    tuple[str, str, tuple[str, ...], str], tuple[float, list[dict[str, Any]]]
] = {}
找书进行中任务: dict[
    tuple[str, str, tuple[str, ...], str], asyncio.Task[list[dict[str, Any]]]
] = globals().get("找书进行中任务") or {}
找书命令正则 = re.compile(r"^(?:找书|找)\s*(.+)$")
找书名命令正则 = re.compile(r"^找(?:书名|小说名)\s*[:：]?\s*(.+)$")
找作者命令正则 = re.compile(r"^找(?:作者|作家)\s*[:：]?\s*(.+)$")
空找书模式正则 = re.compile(r"^找(?:书名|小说名|作者|作家)\s*[:：]?\s*$")
查询书名模式正则 = re.compile(r"^(?:书名|小说名)\s*[:：]?\s*(.+)$")
查询作者模式正则 = re.compile(r"^(?:作者|作家)\s*[:：]?\s*(.+)$")
找书指定平台 = (
    "番茄", "番茄畅听", "七猫", "书旗", "QQ阅读", "QQ浏览器", "得间", "点众", "塔读",
    "百度", "小米", "宜搜", "米读", "猫眼", "酷我", "酷匠", "连城", "菠萝包",
    "晋江", "话本", "疯狂追书", "梧桐", "书耽", "追书", "西瓜免费小说", "ZLibrary", "疯读", "少年梦", "盐言", "STV",
    "起点",
)
指定平台找书正则 = re.compile(
    r"^(" + "|".join(
        r"QQ\s*阅读" if 平台 == "QQ阅读" else r"QQ\s*浏览器" if 平台 == "QQ浏览器"
        else r"Z[-\s]*Library" if 平台 == "ZLibrary"
        else r"(?:盐言|知乎)" if 平台 == "盐言"
        else r"西瓜" if 平台 == "西瓜免费小说" else re.escape(平台)
        for 平台 in sorted(找书指定平台, key=len, reverse=True)
    ) + r")(?:\s*小说)?\s*(找.*)$", re.I,
)
翻页命令集合 = {"上一页", "下一页", "上页", "下页", "上", "下"}
# 找书列表中的番茄记录有一部分已下线，只能从搜索接口拿到壳信息。
# 搜索时只预检最可能展示在前面的候选，避免用户点击后才发现没有目录。
番茄目录预检缓存秒数 = 600
番茄目录预检并发数 = 4
番茄目录预检预算秒数 = 2.5
番茄目录预检最大候选数 = 8
番茄目录预检缓存: dict[str, tuple[float, bool | None]] = {}
# QQ 阅读找书会保留有免费章节的 VIP/单章付费书籍；搜索候选必须先完成详情
# 与完整目录预检，没有可下载免费章节或目录不完整时不保留。
QQ阅读预检缓存秒数 = 600
QQ阅读预检并发数 = 5
QQ阅读预检缓存: dict[str, tuple[float, bool]] = {}


def _清理已移除平台找书任务() -> None:
    """升级时取消含已移除平台的旧聚合任务，保留其他平台在途查询。"""
    for 缓存键, 任务 in tuple(找书进行中任务.items()):
        if (
            not isinstance(缓存键, tuple) or len(缓存键) < 3
            or not isinstance(缓存键[2], (tuple, frozenset))
            or not (set(缓存键[2]) - set(找书指定平台))
        ):
            continue
        找书进行中任务.pop(缓存键, None)
        if not 任务.done():
            try:
                任务.get_loop().call_soon_threadsafe(任务.cancel)
            except RuntimeError:
                # 已关闭循环不会再执行旧请求。
                pass


_清理已移除平台找书任务()
# importlib.reload 复用模块字典，移除已删除实现的旧引用。
for _旧搜索名称 in ("_补全本页知乎章节资料",):
    globals().pop(_旧搜索名称, None)
del _旧搜索名称


def _找书平台开关键(平台: str) -> str:
    """两个搜索来源共用原有番茄开关，不新增运行状态。"""
    return "番茄" if 平台 == "番茄畅听" else 平台


def _按开关展开找书平台(可用平台: Iterable[str]) -> frozenset[str]:
    可用开关 = frozenset(可用平台)
    return frozenset(平台 for 平台 in 找书指定平台 if _找书平台开关键(平台) in 可用开关)


def _规范化允许平台(允许平台: Any = None) -> frozenset[str]:
    """只搜索仍受支持且当前允许的平台；下载开关不代表支持找书。"""
    支持平台 = _按开关展开找书平台(小说功能开关.默认状态)
    if 允许平台 is None:
        return 支持平台
    if isinstance(允许平台, str):
        值列表 = [允许平台]
    else:
        try:
            值列表 = list(允许平台)
        except TypeError:
            值列表 = []
    return frozenset(
        str(值).strip()
        for 值 in 值列表
        if str(值).strip() in 支持平台
    )


def _过滤不可用平台结果(
    结果: Any, 允许平台: frozenset[str]
) -> list[dict[str, Any]]:
    """只保留当前事件允许使用的平台结果，避免旧缓存/会话泄漏关闭平台。"""
    if not isinstance(结果, list):
        return []
    return [
        项
        for 项 in 结果
        if isinstance(项, dict)
        and str(项.get("platform") or "").strip() in 允许平台
        and str(项.get("platform") or "").strip() in 找书指定平台
    ]


def 清理文本(值: Any) -> str:
    文本 = html.unescape(str(值 or ""))
    文本 = re.sub(r"<[^>]+>", "", 文本)
    文本 = re.sub(r"\s+", " ", 文本).strip()
    return 文本


def 清理搜索关键词(值: Any) -> str:
    """删除搜索词中的标点和装饰符，只保留文字、数字及必要空格。

    平台搜索接口对书名中的全角标点、引号和分享文案兼容性不一致，
    统一在请求前净化可以避免同一查询在不同平台得到不一致结果。空白
    会折叠为单个 ASCII 空格，保留文字和数字并统一全角兼容形式。
    """
    文本 = unicodedata.normalize("NFKC", 清理文本(值)).replace(r"\/", "/")
    # 分享链接由平台链接入口处理，不把链接及其 JSON 查询参数当书名。
    if re.search(r"(?:https?://|https?%3a%2f%2f|https?%253a%252f%252f|www\.)", 文本, flags=re.I):
        return ""
    保留字符 = [字符 for 字符 in 文本 if 字符.isspace() or 字符.isalnum()]
    return re.sub(r"\s+", " ", "".join(保留字符)).strip()


def 规范标题(值: Any) -> str:
    文本 = unicodedata.normalize("NFKC", 清理文本(值)).casefold()
    文本 = re.sub(
        r"[\s\-_/\\|·•·【】\[\]（）()《》<>\"'“”‘’：:，,。.!！?？~～]+", "", 文本
    )
    return 文本


def _数字转中文(数字: int) -> str:
    if 数字 == 0:
        return "零"
    结果 = ""
    待补零 = False
    for 位值, 单位 in ((1000, "千"), (100, "百"), (10, "十"), (1, "")):
        位数, 数字 = divmod(数字, 位值)
        if 位数:
            if 待补零:
                结果 += "零"
            if not (位数 == 1 and 位值 == 10 and not 结果):
                结果 += "零一二三四五六七八九"[位数]
            结果 += 单位
            待补零 = False
        elif 结果 and 数字:
            待补零 = True
    return 结果


def _中文数字转阿拉伯(匹配: re.Match[str]) -> str:
    原文 = 匹配.group()
    文本 = 原文.replace("两", "二").replace("〇", "零")
    数字表 = {字: 位 for 位, 字 in enumerate("零一二三四五六七八九")}
    if not any(字 in "十百千" for 字 in 文本):
        return str(int("".join(str(数字表[字]) for 字 in 文本))) if len(文本) <= 4 else 原文
    总数 = 当前 = 0
    for 字 in 文本:
        if 字 in 数字表:
            当前 = 数字表[字]
        else:
            总数 += (当前 or 1) * {"十": 10, "百": 100, "千": 1000}[字]
            当前 = 0
    总数 += 当前
    标准写法 = 文本[1:] if 文本.startswith("一十") else 文本
    return str(总数) if 0 <= 总数 <= 9999 and _数字转中文(总数) == 标准写法 else 原文


def 规范书名匹配键(值: Any) -> str:
    """数字等价仅用于书名匹配；作者、原始查询与同书去重保留字面身份。"""
    return re.sub(r"[零〇一二两三四五六七八九十百千]+", _中文数字转阿拉伯, 规范标题(值))


def _书名仅差一字(候选: str, 查询: str) -> bool:
    if min(len(候选), len(查询)) < 3 or abs(len(候选) - len(查询)) > 1:
        return False
    位置 = 0
    while 位置 < min(len(候选), len(查询)) and 候选[位置] == 查询[位置]:
        位置 += 1
    if len(候选) == len(查询):
        return 候选[位置 + 1:] == 查询[位置 + 1:] or (
            位置 + 1 < len(查询)
            and 候选[位置:位置 + 2] == 查询[位置:位置 + 2][::-1]
            and 候选[位置 + 2:] == 查询[位置 + 2:]
        )
    长串, 短串 = (候选, 查询) if len(候选) > len(查询) else (查询, 候选)
    return 长串[位置 + 1:] == 短串[位置:]


def _显式书名作者查询(关键词: str) -> tuple[str, str] | None:
    匹配 = re.fullmatch(r"(.+?)\s*(?:作者|作家)\s*[:：]?\s*(.+)", 清理文本(关键词))
    if not 匹配:
        return None
    书名, 作者 = (清理搜索关键词(值) for 值 in 匹配.groups())
    return (书名, 作者) if 书名 and 作者 else None


def _空格书名作者候选(关键词: str, 搜索类型: str) -> tuple[str, str] | None:
    """仅提出补搜假设，不能据空格直接改变原查询的匹配方式。"""
    词组 = 关键词.split()
    if 搜索类型 != "auto" or len(词组) != 2 or min(map(len, 词组)) < 2:
        return None
    if 规范标题(词组[1]) in 无效作者名称 or _显式书名作者查询(关键词):
        return None
    return 词组[0], 词组[1]


def _识别书名作者查询(
    关键词: str, 搜索类型: str = "auto", 候选: Iterable[dict[str, Any]] = (),
) -> tuple[str, str] | None:
    """无分隔查询只以候选真实作者为锚点，不猜测任意两个字是作者。"""
    if 搜索类型 != "auto":
        return None
    候选 = list(候选)
    查询 = 规范标题(关键词)
    显式 = _显式书名作者查询(关键词)
    if 显式:
        return 显式
    # 未写作者标记时，完整书名也可能包含作者姓名，保留其书名身份。
    if any(规范书名匹配键(项.get("title")) == 规范书名匹配键(关键词) for 项 in 候选):
        return None
    词组 = 关键词.split()
    完整词 = {规范标题(词) for 词 in 词组} if len(词组) == 2 else None
    拆分: dict[tuple[str, str], tuple[int, float, int]] = {}
    for 项 in 候选:
        作者 = 规范标题(项.get("author"))
        if 作者 in 无效作者名称 or len(作者) < 2 or (完整词 is not None and 作者 not in 完整词):
            continue
        for 书名 in (
            查询[:-len(作者)] if 查询.endswith(作者) else "",
            查询[len(作者):] if 查询.startswith(作者) else "",
        ):
            if len(书名) < 2:
                continue
            详情 = _计算文本匹配详情(项.get("title"), 书名, 字段类型="title")
            if int(详情["tier"]) < 2:
                continue
            键 = (书名, 作者)
            强度 = (int(详情["tier"]), float(详情["coverage"]), int(详情["chars"]))
            拆分[键] = max(拆分.get(键, (0, 0.0, 0)), 强度)
    if not 拆分:
        return None
    最强 = max(拆分.values())
    命中 = [键 for 键, 强度 in 拆分.items() if 强度 == 最强]
    return 命中[0] if len(命中) == 1 else None


def 生成找书容错查询(
    关键词: str, 搜索类型: str = "auto", 候选: Iterable[dict[str, Any]] = (),
) -> list[str]:
    """数字等价优先；没有强匹配时才补搜受约束的书名片段。"""
    if 搜索类型 == "author":
        return []
    查询 = 清理搜索关键词(关键词)
    词组 = 查询.split()
    if not 词组:
        return []
    候选 = list(候选)
    组合 = _识别书名作者查询(关键词, 搜索类型, 候选)
    已匹配 = 排序找书结果(候选, 关键词, 搜索类型)
    if 搜索类型 == "auto" and 组合 is None and any(
        项.get("_match_type") == "author" for 项 in 已匹配
    ):
        return []
    if 组合:
        词组 = [组合[0]]
    书名词 = 词组[0]
    结果: list[str] = []
    已见 = {查询.casefold()}
    已有强匹配 = any(int(项.get("_match_tier") or 0) >= 3 for 项 in 已匹配)
    if not 组合 and not 已有强匹配 and _空格书名作者候选(查询, 搜索类型):
        # 有些平台只接受书名，拼回第二个词会再次漏掉目标书。
        结果.append(书名词)
        已见.add(书名词.casefold())

    def 加入(书名: str) -> None:
        if len(书名) < 2:
            return
        词 = " ".join([书名, *词组[1:]])
        if 词.casefold() not in 已见:
            已见.add(词.casefold())
            结果.append(词)

    数字书名 = re.sub(r"[零〇一二两三四五六七八九十百千]+", _中文数字转阿拉伯, 书名词)
    加入(数字书名)
    中文书名 = re.sub(
        r"[0-9]+",
        lambda 匹配: _数字转中文(int(匹配.group()))
        if len(匹配.group()) <= 4 and not (len(匹配.group()) > 1 and 匹配.group().startswith("0"))
        else 匹配.group(),
        书名词,
    )
    加入(中文书名)
    if 已有强匹配:
        return 结果[:找书容错补搜上限]
    if 组合:
        # 上游只需召回候选，最终仍严格校验原查询中的书名和作者。
        加入(书名词)
        加入(组合[1])
    片段计数: Counter[str] = Counter()
    for 项 in 候选:
        片段计数.update(set(_提取书名公共片段(项.get("title") or "", 书名词)))
    查询键 = 规范书名匹配键(书名词)
    for 片段 in sorted(片段计数, key=lambda 词: (-len(词), -片段计数[词], 查询键.find(词), 词)):
        加入(片段)
        if len(结果) >= 找书容错补搜上限:
            break
    if 组合 is None and 5 <= len(书名词) <= 6:
        # 短书名加三四字作者时，中点未必正好是书名边界；只补召回，不放宽校验。
        加入(书名词[:2])
    if len(书名词) >= 3:
        # 长标题的片段至少达到反向包含匹配的长度。
        最短片段 = 8 if len(书名词) >= 12 else 2
        前缀长度 = max(最短片段, (len(书名词) + 1) // 2)
        后缀长度 = max(最短片段, len(书名词) // 2)
        加入(书名词[:前缀长度])
        加入(书名词[-后缀长度:])
    return 结果[:找书容错补搜上限]


def _收集事件对象(event: Any) -> list[Any]:
    候选: list[Any] = [
        event,
        getattr(event, "message_obj", None),
        getattr(event, "raw_message", None),
    ]
    消息对象 = getattr(event, "message_obj", None)
    if 消息对象 is not None:
        候选.extend(
            [
                getattr(消息对象, "raw_message", None),
                getattr(消息对象, "raw", None),
                getattr(消息对象, "data", None),
                getattr(消息对象, "extra", None),
            ]
        )
    结果: list[Any] = []
    for 对象 in 候选:
        if 对象 is None:
            continue
        if isinstance(对象, str):
            文本 = 对象.strip()
            if not 文本:
                continue
            try:
                对象 = json.loads(文本)
            except Exception:
                continue
        结果.append(对象)
        if isinstance(对象, dict):
            for 键 in ("d", "data", "interaction", "payload", "event", "raw"):
                内 = 对象.get(键)
                if 内 is not None:
                    结果.append(内)
    return 结果


def 获取找书会话键(event: Any) -> str:
    from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取事件机器人AppID

    appid = 获取事件机器人AppID(event)
    群号 = 获取群号(event)
    用户 = 获取找书用户标识(event)
    if not 用户:
        return ""
    if not appid:
        return ""
    return f"{appid}:{群号 or 'private'}:{用户}"


def 获取找书用户标识(event: Any) -> str:
    群聊 = bool(获取群号(event))
    # QQ 官方群消息与按钮回调可能分别只提供 user_openid 或
    # group_member_openid；群聊优先成员 openid，保证两种事件能命中同一会话。

    def 安全用户文本(值: Any) -> str:
        if 值 is None:
            return ""
        文本 = str(值).strip()
        if not 文本 or re.search(r"<[^>]+ object at 0x[0-9a-f]+>", 文本, re.IGNORECASE):
            return ""
        return 文本

    if not 群聊:
        用户文本 = 安全用户文本(获取发送者QQ(event))
        if 用户文本:
            return 用户文本
    对象列表 = _收集事件对象(event)

    def 读取用户字段(对象: Any, 字段名: str) -> Any:
        值 = 读取字段(对象, 字段名)
        if isinstance(值, dict):
            值 = (
                值.get("user_id")
                or 值.get("id")
                or 值.get("openid")
                or 值.get("user_openid")
            )
        return 值

    if 群聊:
        # 先扫描所有对象及 sender/author 的成员字段，避免顶层 user_openid
        # 抢在官方群本群成员标识前面。
        for 对象 in 对象列表:
            for 字段名 in ("group_member_openid", "member_openid"):
                值 = 安全用户文本(读取用户字段(对象, 字段名))
                if 值:
                    return 值
            for 发送者字段 in ("author", "sender", "user", "member"):
                发送者 = 读取字段(对象, 发送者字段)
                if 发送者 is not None:
                    for 字段名 in ("group_member_openid", "member_openid"):
                        值 = 安全用户文本(读取用户字段(发送者, 字段名))
                        if 值:
                            return 值
            # AstrBot 对部分 QQ 官方普通群消息会把 member_openid 映射为
            # sender.user_id；在顶层同时存在 user_openid 时仍应优先本群成员。
            发送者 = 读取字段(对象, "sender")
            if 发送者 is not None:
                for 字段名 in ("user_id", "openid"):
                    值 = 安全用户文本(读取用户字段(发送者, 字段名))
                    if 值:
                        return 值

    for 对象 in 对象列表:
        for 字段名 in (
            "user_openid",
            "openid",
            "user_id",
            "sender_id",
        ):
            值 = 读取字段(对象, 字段名)
            if isinstance(值, dict):
                值 = (
                    值.get("user_id")
                    or 值.get("id")
                    or 值.get("openid")
                    or 值.get("user_openid")
                )
            值文本 = 安全用户文本(值)
            if 值文本:
                return 值文本
        for 发送者字段 in ("author", "sender", "user", "member"):
            发送者 = 读取字段(对象, 发送者字段)
            if 发送者 is None:
                continue
            for 字段名 in ("user_openid", "id", "user_id", "openid"):
                值 = 安全用户文本(读取用户字段(发送者, 字段名))
                if 值:
                    return 值

    if 群聊:
        用户 = 获取发送者QQ(event)
        用户文本 = 安全用户文本(用户)
        if 用户文本:
            return 用户文本
    return ""


def 获取群号(event: Any) -> str:
    for 方法名 in ("get_group_id",):
        方法 = getattr(event, 方法名, None)
        if callable(方法):
            try:
                值 = 方法()
            except Exception:
                continue
            if hasattr(值, "__await__"):
                关闭方法 = getattr(值, "close", None)
                if callable(关闭方法):
                    try:
                        关闭方法()
                    except Exception:
                        pass
                continue
            if 值:
                return str(值)
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        for 字段名 in ("group_openid", "group_id", "group_open_id"):
            值 = 读取字段(对象, 字段名)
            if isinstance(值, dict):
                值 = (
                    值.get("group_openid")
                    or 值.get("group_id")
                    or 值.get("id")
                )
            if 值:
                return str(值)
    for 对象 in _收集事件对象(event):
        for 字段名 in ("group_openid", "group_id", "group_open_id"):
            值 = 读取字段(对象, 字段名)
            if isinstance(值, dict):
                值 = (
                    值.get("group_openid")
                    or 值.get("group_id")
                    or 值.get("id")
                )
            if 值:
                return str(值)
    return ""


def 清理过期会话() -> None:
    截止时间 = time.monotonic() - 会话等待秒数
    for 键 in [键 for 键, 会话 in 找书会话.items() if 会话["ts"] <= 截止时间]:
        找书会话.pop(键, None)


def 解析找书查询(命令文本: str) -> dict[str, str] | None:
    文本 = str(命令文本 or "").strip()
    if not 文本:
        return None
    指定平台 = ""
    平台匹配 = 指定平台找书正则.fullmatch(文本)
    if 平台匹配:
        平台名 = re.sub(r"[\s-]+", "", 平台匹配.group(1)).casefold()
        平台名 = ("西瓜免费小说" if 平台名 == "西瓜"
                  else "盐言" if 平台名 == "知乎"
                  else "起点" if 平台名 in ("起点读书", "起点中文网", "起点小说")
                  else 平台名)
        指定平台 = next(平台 for 平台 in 找书指定平台 if 平台.casefold() == 平台名)
        文本 = 平台匹配.group(2)
    if 空找书模式正则.fullmatch(文本):
        return None
    搜索类型 = "auto"
    匹配 = 找书名命令正则.match(文本)
    if 匹配:
        搜索类型 = "title"
    else:
        匹配 = 找作者命令正则.match(文本)
        if 匹配:
            搜索类型 = "author"
        else:
            匹配 = 找书命令正则.match(文本)
    if not 匹配:
        return None
    # 先按原始文本识别「找 书名：」/「找 作者：」前缀，再净化实际查询词；
    # 直接先删标点会把前缀和关键词粘在一起，导致类型判断失效。
    关键词 = 清理文本(匹配.group(1))
    if 搜索类型 == "auto":
        类型匹配 = 查询书名模式正则.match(关键词)
        if 类型匹配:
            搜索类型 = "title"
            关键词 = 清理文本(类型匹配.group(1))
        else:
            类型匹配 = 查询作者模式正则.match(关键词)
            if 类型匹配:
                搜索类型 = "author"
                关键词 = 清理文本(类型匹配.group(1))
    关键词 = 清理搜索关键词(关键词)
    if not 关键词 or 关键词 in 翻页命令集合:
        return None
    # 避免误伤其他「找」开头命令
    if 关键词.startswith(("书登录", "书状态", "书清理")):
        return None
    查询 = {"keyword": 关键词, "type": 搜索类型}
    if 指定平台:
        查询["platform"] = 指定平台
    return 查询


def _找书平台显示名(平台: str) -> str:
    return "知乎小说" if 平台 == "盐言" else 平台


def _格式化找书空结果(关键词: str, 平台显示名: str = "") -> str:
    if not 关键词:
        return f"{平台显示名}没有找到相关书籍"
    return f"{平台显示名}没有找到和「{关键词}」相关的书"


def _格式化找书等待提示(查询: dict[str, str]) -> str:
    平台 = _找书平台显示名(查询.get("platform", ""))
    if 平台:
        return f"正在为您在{平台}查找「{查询['keyword']}」，请稍等"
    return f"正在为您找{查询['keyword']}请稍等"


def 构造番茄链接(书籍编号: str) -> str:
    return f"https://fanqienovel.com/page/{书籍编号}"


def 构造七猫链接(书籍编号: str, 是否短篇: bool = False) -> str:
    if 是否短篇:
        return (
            f"https://app-share.wtzw.com/app-h5/freebook/short-story-detail/{书籍编号}"
        )
    return f"https://www.qimao.com/shuku/{书籍编号}/"


def 构造书旗链接(书籍编号: str) -> str:
    return f"https://www.shuqi.com/book/{书籍编号}.html"


def 构造追书链接(书籍编号: str) -> str:
    if 追书小说 is not None and hasattr(追书小说, "构造追书链接"):
        return str(追书小说.构造追书链接(书籍编号))
    return f"https://m.zhuishushenqi.com/books/{书籍编号}?shareFrom=app"


def 构造QQ阅读链接(书籍编号: str) -> str:
    return f"https://book.qq.com/book-detail/{书籍编号}"


def 构造QQ浏览器链接(书籍编号: str) -> str:
    return f"https://bookshelf.html5.qq.com/autojump/intro?bookid={书籍编号}"


def 构造塔读链接(书籍编号: str) -> str:
    return f"https://reader.tadu.com/book/{书籍编号}"


def 构造百度链接(书籍编号: str) -> str:
    书籍编号 = str(书籍编号 or "").strip().lower()
    if not re.fullmatch(r"(?:[0-9]{5,30}|[0-9a-f]{16,64})", 书籍编号):
        return ""
    if 百度小说 is not None and hasattr(百度小说, "构造百度链接"):
        return str(百度小说.构造百度链接(书籍编号))
    if re.fullmatch(r"[0-9]{5,30}", 书籍编号):
        return f"https://boxnovel.baidu.com/boxnovel/reader?gid={书籍编号}"
    数据 = json.dumps({"doc_id": 书籍编号}, separators=(",", ":"))
    return "https://boxnovel.baidu.com/boxnovel/yuedu/wapdetail?" + urllib.parse.urlencode(
        {"data": 数据}
    )


def 构造小米链接(书籍编号: str) -> str:
    return f"https://reader.browser.miui.com/#page=book&id={书籍编号}"


def 构造晋江链接(书籍编号: str) -> str:
    return f"https://www.jjwxc.net/onebook.php?novelid={书籍编号}"


def _安全浮点(值: Any, 默认: float = 0.0) -> float:
    if isinstance(值, bool) or not isinstance(值, (int, float, str)):
        return 默认
    try:
        数值 = float(值)
    except (ValueError, OverflowError):
        return 默认
    return 数值 if math.isfinite(数值) else 默认


def _安全热度(值: Any) -> float:
    """平台可能返回小数、带单位的阅读量或占位文本。无效热度不影响书目。"""
    倍率 = 1
    if isinstance(值, str):
        值 = 值.strip().replace(",", "").replace("，", "")
        if 值.endswith(("万", "亿")):
            倍率 = 10000 if 值[-1] == "万" else 100000000
            值 = 值[:-1]
    热度 = _安全浮点(值) * 倍率
    return 热度 if math.isfinite(热度) else 0.0


def _安全整数热度(值: Any) -> int:
    return int(_安全热度(值))


def _格式化数量(数量: int) -> str:
    if 数量 >= 100000000:
        return f"{数量 / 100000000:.1f}".rstrip("0").rstrip(".") + "亿"
    if 数量 >= 10000:
        return f"{数量 / 10000:.1f}".rstrip("0").rstrip(".") + "万"
    return str(int(数量))


def 格式化热度显示(热度值: float, 评分: float = 0.0, 阅读量: int = 0) -> str:
    """仅内部兼容保留，找书结果不再展示热度。"""
    if 阅读量 > 0:
        return _格式化数量(阅读量)
    if 评分 > 0:
        文本 = f"{评分:.1f}".rstrip("0").rstrip(".")
        return f"评分{文本}"
    return ""


def 计算热度排序值(阅读量: int = 0, 评分: float = 0.0, 字数: int = 0) -> float:
    """平台内热度参考值，仅用于同平台归一化，不直接跨平台比较。"""
    if 阅读量 > 0:
        return float(阅读量) + 评分 * 1000.0
    if 评分 > 0:
        return 评分 * 100000.0 + (字数 / 100.0)
    return float(字数) / 1000.0


书名噪声后缀 = (
    "原版小说",
    "原版",
    "修订版",
    "修订本",
    "典藏版",
    "珍藏版",
    "纪念版",
    "精校版",
    "完整版",
    "大全集",
    "全集",
    "完本",
)
无效作者名称 = {"", "未知", "unknown", "佚名", "匿名"}


def _是否书名分册匹配(书名: str, 查询: str) -> bool:
    """只提升带明确卷册结构的标题，不把任意同名前缀视为原作版本。"""
    文本 = unicodedata.normalize("NFKC", 清理文本(书名)).casefold()
    文本 = re.sub(r"[\s《》【】\[\]（）()\"'“”‘’]+", "", 文本)
    return bool(
        re.match(
            re.escape(查询) + r"(?:第)?(?:[0-9一二三四五六七八九十百零〇两]+|[ivx]+)"
            r"(?=[:：·.、\-]|卷|部|册|集|辑|$)",
            文本,
        )
    )


def 计算匹配字数(候选文本: Any, 关键词: Any) -> int:
    候选 = 规范标题(候选文本)
    查询 = 规范标题(关键词)
    if not 候选 or not 查询:
        return 0
    return sum((Counter(候选) & Counter(查询)).values())


# 虚词不能单独成为相关依据；保留“不”等会改变书名含义的字。
找书片段停用字 = frozenset("的地得了着过是在和与及或而也又都就还被把让我你他她它们这那个有要能会吗呢啊吧")
找书英文停用词 = frozenset({
    "a", "an", "the", "of", "to", "in", "on", "and", "or", "is", "it", "my", "me",
    "as", "for", "by", "at", "be", "we", "you", "your", "with",
})


def _提取书名公共片段(候选文本: Any, 关键词: Any) -> list[str]:
    """中文保留至少两个实字的连续命中，英文保留共同完整单词。"""
    候选, 查询 = 规范书名匹配键(候选文本), 规范书名匹配键(关键词)
    片段: set[str] = set()
    # 每个位置独立查找，词序变化不能让整体对齐跳过已有的关键词。
    for 匹配 in re.finditer(r"[\u3400-\u9fff]+", 查询):
        中文 = 匹配.group()
        for 起点 in range(len(中文) - 1):
            终点 = 起点 + 2
            if 中文[起点:终点] not in 候选:
                continue
            while 终点 < len(中文) and 中文[起点:终点 + 1] in 候选:
                终点 += 1
            词 = 中文[起点:终点].strip("".join(找书片段停用字))
            if len(词) >= 2 and sum(字 not in 找书片段停用字 for 字 in 词) >= 2:
                片段.add(词)

    def 英文词(值: Any) -> set[str]:
        文本 = unicodedata.normalize("NFKC", 清理文本(值)).casefold()
        return set(re.findall(r"(?<![a-z0-9])[a-z][a-z0-9]*(?![a-z0-9])", 文本)) - 找书英文停用词
    片段.update(词 for 词 in 英文词(候选文本) & 英文词(关键词) if len(词) >= 2)
    片段 = {词 for 词 in 片段 if not any(词 != 长词 and 词 in 长词 for 长词 in 片段)}
    return sorted(片段, key=lambda 词: (查询.find(词), 词))


def _计算书名片段匹配(候选文本: Any, 关键词: Any) -> dict[str, Any] | None:
    片段 = _提取书名公共片段(候选文本, 关键词)
    if not 片段:
        return None
    查询 = 规范书名匹配键(关键词)
    有效查询 = Counter(字 for 字 in 查询 if 字 not in 找书片段停用字 and not 字.isdigit())
    命中: Counter[str] = Counter()
    for 词 in 片段:
        命中 |= Counter(字 for 字 in 词 if 字 not in 找书片段停用字 and not 字.isdigit())
    字数 = sum((命中 & 有效查询).values())
    覆盖率 = 字数 / max(1, sum(有效查询.values()))
    最长片段 = max(map(len, 片段))
    相似度 = SequenceMatcher(None, 查询, 规范书名匹配键(候选文本), autojunk=False).ratio()
    # 两字偶合、低覆盖及相距很远的散片段不作为书名相关依据。
    if 最长片段 < 3 or 覆盖率 < 0.6 or 相似度 < 0.55:
        return None
    return {
        "tier": 1,
        "score": 800.0 + 覆盖率 * 700.0 + 最长片段 * 80.0 + 相似度 * 200.0,
        "chars": 字数,
        "coverage": 覆盖率,
        "ratio": 相似度,
    }


def _计算文本匹配详情(候选文本: Any, 关键词: Any, *, 字段类型: str) -> dict[str, Any]:
    原文 = 清理文本(候选文本)
    候选 = 规范标题(原文)
    查询 = 规范标题(关键词)
    if not 候选 or not 查询:
        return {"tier": 0, "score": 0.0, "chars": 0, "coverage": 0.0, "ratio": 0.0}
    if 字段类型 == "author" and 候选 in 无效作者名称:
        return {"tier": 0, "score": 0.0, "chars": 0, "coverage": 0.0, "ratio": 0.0}

    字面相同 = 候选 == 查询
    if 字段类型 == "title":
        候选, 查询 = 规范书名匹配键(候选), 规范书名匹配键(查询)
        候选数字, 查询数字 = re.findall(r"[0-9]+", 候选), re.findall(r"[0-9]+", 查询)
        if any(甲 != 乙 for 甲, 乙 in zip(候选数字, 查询数字)):
            return {"tier": 0, "score": 0.0, "chars": 0, "coverage": 0.0, "ratio": 0.0}

    匹配字数 = 计算匹配字数(候选, 查询)
    覆盖率 = 匹配字数 / max(len(查询), 1)
    相似度 = SequenceMatcher(None, 查询, 候选).ratio()

    if 候选 == 查询:
        return {
            "tier": 6,
            "score": 10000.0 if 字面相同 else 9900.0,
            "chars": 匹配字数,
            "coverage": 1.0,
            "ratio": 1.0,
        }

    if 字段类型 == "title":
        去后缀 = 候选
        for 后缀 in 书名噪声后缀:
            规范后缀 = 规范标题(后缀)
            if 规范后缀 and 去后缀.endswith(规范后缀) and len(去后缀) > len(规范后缀):
                去后缀 = 去后缀[: -len(规范后缀)]
                break
        if 去后缀 == 查询 or _是否书名分册匹配(原文, 查询):
            return {
                "tier": 5,
                "score": 9000.0,
                "chars": 匹配字数,
                "coverage": 覆盖率,
                "ratio": 相似度,
            }

    if 候选.startswith(查询):
        多余 = len(候选) - len(查询)
        基础分 = 7800.0 if 字段类型 == "author" else 7600.0
        return {
            "tier": 4,
            "score": max(基础分 - 多余 * 35.0, 5200.0),
            "chars": 匹配字数,
            "coverage": 覆盖率,
            "ratio": 相似度,
        }
    if 查询 in 候选:
        位置 = 候选.find(查询)
        多余 = len(候选) - len(查询)
        基础分 = 7000.0 if 字段类型 == "author" else 6200.0
        return {
            "tier": 3,
            "score": max(基础分 - 位置 * 20.0 - 多余 * 20.0, 4300.0),
            "chars": 匹配字数,
            "coverage": 覆盖率,
            "ratio": 相似度,
        }

    最少反向长度 = max(3 if 字段类型 == "title" else 2, (len(查询) * 2 + 2) // 3)
    if 候选 in 查询 and (
        len(候选) >= 最少反向长度
        or (字段类型 == "title" and len(候选) >= 8 and len(候选) * 2 >= len(查询))
    ):
        return {
            "tier": 2,
            "score": 4800.0 + 覆盖率 * 600.0,
            "chars": 匹配字数,
            "coverage": 覆盖率,
            "ratio": 相似度,
        }

    if 字段类型 == "author":
        最少匹配字数 = max(2, (len(查询) * 3 + 3) // 4)
        可模糊 = (
            len(查询) >= 3
            and 匹配字数 >= 最少匹配字数
            and 覆盖率 >= 0.75
            and 相似度 >= 0.78
        )
    else:
        最少匹配字数 = max(3, (len(查询) * 80 + 99) // 100)
        可模糊 = _书名仅差一字(候选, 查询) or (
            len(查询) >= 5
            and 匹配字数 >= 最少匹配字数
            and 覆盖率 >= 0.8
            and 相似度 >= 0.82
        )
    if 可模糊:
        return {
            "tier": 2 if 字段类型 == "title" else 1,
            "score": 1800.0 + 匹配字数 * 260.0 + 覆盖率 * 700.0 + 相似度 * 700.0,
            "chars": 匹配字数,
            "coverage": 覆盖率,
            "ratio": 相似度,
        }
    if 字段类型 == "title" and len(查询) >= 3:
        部分匹配 = _计算书名片段匹配(原文, 关键词)
        if 部分匹配 is not None:
            return 部分匹配
    return {
        "tier": 0,
        "score": 0.0,
        "chars": 匹配字数,
        "coverage": 覆盖率,
        "ratio": 相似度,
    }


def 计算标题相关度(标题: str, 关键词: str) -> float:
    return float(_计算文本匹配详情(标题, 关键词, 字段类型="title")["score"])


def 计算作者相关度(作者: str, 关键词: str) -> float:
    return float(_计算文本匹配详情(作者, 关键词, 字段类型="author")["score"])


def _拆分查询词(关键词: str) -> list[str]:
    结果: list[str] = []
    for 文本 in re.split(r"[\s,，;；/|]+", 清理文本(关键词)):
        规范词 = 规范标题(文本)
        if 规范词 and 规范词 not in 结果:
            结果.append(规范词)
    return 结果 or ([规范标题(关键词)] if 规范标题(关键词) else [])


def _评估找书项(
    项: dict[str, Any], 关键词: str, *, 组合: tuple[str, str] | None = None,
) -> dict[str, Any]:
    标题 = 清理文本(项.get("title") or "")
    作者 = 清理文本(项.get("author") or "")
    标题匹配 = _计算文本匹配详情(标题, 组合[0] if 组合 else 关键词, 字段类型="title")
    作者匹配 = _计算文本匹配详情(作者, 组合[1] if 组合 else 关键词, 字段类型="author")
    if 组合 is None:
        for 匹配, 字段键, 查询键 in (
            (标题匹配, 规范书名匹配键(标题), 规范书名匹配键(关键词)),
            (作者匹配, 规范标题(作者), 规范标题(关键词)),
        ):
            if int(匹配["tier"]) not in {1, 2}:
                continue
            余词 = 查询键[len(字段键):] if 字段键 and 查询键.startswith(字段键) else ""
            if not 余词 and 字段键 and 查询键.endswith(字段键):
                余词 = 查询键[:-len(字段键)]
            版本后缀 = 匹配 is 标题匹配 and 余词 in {规范书名匹配键(词) for 词 in 书名噪声后缀}
            if len(余词) >= 2 and not 版本后缀:
                # 完整书名或作者前后还有实词，不能只凭反向包含忽略另一字段。
                匹配.update(tier=0, score=0.0)
    查询词 = list(组合) if 组合 else _拆分查询词(关键词)
    标题词详情 = [_计算文本匹配详情(标题, 词, 字段类型="title") for 词 in 查询词]
    作者词详情 = [_计算文本匹配详情(作者, 词, 字段类型="author") for 词 in 查询词]
    标题词全匹配 = bool(查询词) and all(详情["score"] > 0 for 详情 in 标题词详情)
    作者词全匹配 = bool(查询词) and all(详情["score"] > 0 for 详情 in 作者词详情)
    混合词详情 = [
        max(
            标题词,
            作者词,
            key=lambda 详情: (详情["tier"], 详情["chars"], 详情["score"]),
        )
        for 标题词, 作者词 in zip(标题词详情, 作者词详情)
    ]
    混合词全匹配 = bool(查询词) and all(详情["score"] > 0 for 详情 in 混合词详情)
    详情 = {
        "title": 标题匹配,
        "author": 作者匹配,
        "tokens": 查询词,
        "title_tokens": 标题词详情,
        "author_tokens": 作者词详情,
        "mixed_tokens": 混合词详情,
        "title_all": 标题词全匹配,
        "author_all": 作者词全匹配,
        "mixed_all": 混合词全匹配,
    }
    if 组合:
        # 已识别的组合要求两个字段同时命中，作者必须是同一完整姓名。
        有效 = int(标题匹配["tier"]) >= 2 and 作者匹配["tier"] == 6
        详情["combined"] = {
            "tier": int(标题匹配["tier"]) if 有效 else 0,
            "score": (标题匹配["score"] + 作者匹配["score"]) / 2 if 有效 else 0.0,
            "chars": 标题匹配["chars"] + 作者匹配["chars"] if 有效 else 0,
            "coverage": 标题匹配["coverage"] if 有效 else 0.0,
            "ratio": 标题匹配["ratio"] if 有效 else 0.0,
        }
    return 详情


def _推断找书搜索类型(评估结果: list[dict[str, Any]], 搜索类型: str) -> str:
    if 搜索类型 in {"title", "author"}:
        return 搜索类型
    if not 评估结果:
        return "auto"
    if any("combined" in 详情 for 详情 in 评估结果):
        return "mixed"
    if any(len(详情["tokens"]) > 1 and 详情["mixed_all"] for 详情 in 评估结果):
        return "mixed"
    # 书名包含完整关键词时，精确同名作者不应把自动搜索变成仅查作者。
    if not any(详情["title"]["tier"] >= 3 for 详情 in 评估结果) and any(
        详情["author"]["tier"] == 6 for 详情 in 评估结果
    ):
        return "author"
    # 其余情况按每本候选的书名/作者相关性比较，不按候选数量判断意图。
    return "auto"


def _选择主匹配(详情: dict[str, Any], 搜索类型: str) -> dict[str, Any]:
    if "combined" in 详情:
        return 详情["combined"]
    字段 = [搜索类型] if 搜索类型 in {"title", "author"} else ["title", "author"]
    整体 = max(
        (详情[字段名] for 字段名 in 字段),
        key=lambda 项: (项["tier"], 项["coverage"], 项["chars"], 项["score"]),
    )
    if len(详情["tokens"]) <= 1:
        return 整体
    词匹配 = 详情.get(f"{字段[0]}_tokens") if len(字段) == 1 else 详情["mixed_tokens"]
    if not 词匹配 or any(项["score"] <= 0 for 项 in 词匹配):
        return {"tier": 0, "score": 0.0, "chars": 0, "coverage": 0.0, "ratio": 0.0}
    总字数 = sum(len(词) for 词 in 详情["tokens"])
    # 每个词都必须相关；最弱词限定匹配档，避免模糊沾边词被统一升为最高档。
    return {
        "tier": max(int(整体["tier"]), min(int(项["tier"]) for 项 in 词匹配)),
        "score": max(float(整体["score"]), sum(项["score"] for 项 in 词匹配) / len(词匹配)),
        "chars": sum(int(项["chars"]) for 项 in 词匹配),
        "coverage": min(1.0, sum(int(项["chars"]) for 项 in 词匹配) / max(总字数, 1)),
        "ratio": sum(项["ratio"] for 项 in 词匹配) / len(词匹配),
    }


def _按相关度排序(候选: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按平台优先级、匹配层级、相关度与热度排序，不改动条目内容。"""
    if not 候选:
        return []
    平台原始: dict[str, list[float]] = {}
    for 项 in 候选:
        平台原始.setdefault(str(项.get("platform") or ""), []).append(
            _安全热度(项.get("heat"))
        )
    平台区间 = {
        平台: (min(值列表), max(值列表)) if 值列表 else (0.0, 0.0)
        for 平台, 值列表 in 平台原始.items()
    }

    def 平台内相对热度(项: dict[str, Any]) -> float:
        下限, 上限 = 平台区间.get(str(项.get("platform") or ""), (0.0, 0.0))
        当前值 = _安全热度(项.get("heat"))
        return (当前值 - 下限) / (上限 - 下限) if 上限 > 下限 else 0.5

    def 排序键(项: dict[str, Any]) -> tuple:
        标题规范 = 规范标题(项.get("title"))
        作者规范 = 规范标题(项.get("author"))
        共识平台数 = max(1, int(项.get("_source_count") or 1))
        有效作者 = 1 if 作者规范 not in 无效作者名称 else 0
        return (
            _平台优先级值(项.get("platform")),
            str(项.get("platform") or ""),
            int(项.get("_match_tier") or 0),
            float(项.get("_match_coverage") or 0),
            int(项.get("_match_chars") or 0),
            float(项.get("_match_score") or 0),
            _平台原始排序信号(项),
            共识平台数,
            1 if 项.get("目录可用") else 0,
            平台内相对热度(项),
            有效作者,
            -len(标题规范),
        )

    候选.sort(key=排序键, reverse=True)
    return 候选


def 排序找书结果(
    结果: list[dict[str, Any]],
    关键词: str,
    搜索类型: str = "auto",
    *,
    保留全部: bool = False,
) -> list[dict[str, Any]]:
    """过滤无关候选后按平台分组，同一平台按书名/作者相关度排序。

    保留全部为 True 时（用户已指定平台），只做相关度排序而不丢弃候选：
    指定平台本身已经把范围收敛到一处，用户需要看到该平台找到的全部书籍；
    只有全平台搜索才需要筛选，避免大量低相关条目淹没结果。
    """
    if not 结果:
        return []
    组合 = _识别书名作者查询(关键词, 搜索类型, 结果)
    全部评估 = [_评估找书项(项, 关键词, 组合=组合) for 项 in 结果]
    实际类型 = _推断找书搜索类型(全部评估, 搜索类型)
    if 保留全部:
        保留: list[dict[str, Any]] = []
        for 原项, 详情 in zip(结果, 全部评估):
            主匹配 = _选择主匹配(详情, 实际类型)
            项 = dict(原项)
            项["_match_type"] = 实际类型
            项["_match_tier"] = int(主匹配["tier"])
            项["_match_chars"] = int(主匹配["chars"])
            项["_match_coverage"] = float(主匹配["coverage"])
            项["_match_score"] = float(主匹配["score"])
            保留.append(项)
        if not 保留:
            return []
        # 指定平台不做任何丢弃：该平台返回什么就展示什么，仅按相关度排序。
        return _按相关度排序(保留)
    筛选后: list[dict[str, Any]] = []
    for 原项, 详情 in zip(结果, 全部评估):
        主匹配 = _选择主匹配(详情, 实际类型)
        if 实际类型 == "title" and len(详情["tokens"]) > 1 and not 详情["title_all"]:
            continue
        if 实际类型 == "author" and len(详情["tokens"]) > 1 and not 详情["author_all"]:
            continue
        if float(主匹配["score"]) <= 0:
            continue
        项 = dict(原项)
        项["_match_type"] = 实际类型
        项["_match_tier"] = int(主匹配["tier"])
        项["_match_chars"] = int(主匹配["chars"])
        项["_match_coverage"] = float(主匹配["coverage"])
        项["_match_score"] = float(主匹配["score"])
        筛选后.append(项)
    if (
        not 筛选后 and 组合 is None and 搜索类型 in {"auto", "title"}
        and len(_拆分查询词(关键词)) == 1
        and len(规范标题(关键词)) >= 3
    ):
        # 改名等情况可能仅由官方“猜你想找”召回；这不是书名精确命中。
        # 仅接收本次完整原词的明确标记，补搜、作者及多词约束不借此放宽。
        查询身份 = 清理搜索关键词(关键词).casefold()
        for 原项 in 结果:
            推荐 = 原项.get("_番茄原词推荐")
            if (
                原项.get("platform") != "番茄" or not isinstance(推荐, dict)
                or 推荐.get("query") != 查询身份
                or 推荐.get("book_id") != 原项.get("book_id")
            ):
                continue
            项 = dict(原项)
            项.update(
                _match_type="official_suggestion", _match_tier=0,
                _match_chars=0, _match_coverage=0.0, _match_score=0.0,
            )
            筛选后.append(项)
    if not 筛选后:
        return []
    if any(项["_match_tier"] >= 3 for 项 in 筛选后):
        筛选后 = [项 for 项 in 筛选后 if 项["_match_tier"] >= 2]

    return _按相关度排序(筛选后)


def 规范化找书状态(value: Any, *, platform: str = "", field: str = "") -> str:
    """只采用当前书籍的明确状态；未知字段或缺失值不猜测为连载。"""
    if platform == "番茄畅听":
        platform = "番茄"
    if isinstance(value, dict):
        字段 = (
            "status", "status_text", "statusText", "bookStatusText", "book_status_text",
            "creation_status_text", "serial_state_text", "stateText", "novelStepText",
            "creation_status", "book_status", "bookStatus", "novelStep", "novelstep",
            "novelStatus", "NovelStatus", "state", "STATE", "serialStatus", "completeState",
            "isfinished", "isFinished", "finished", "finishstate", "is_finished",
            "is_over", "is_finish", "finish", "completed", "isEnd", "isSerial", "is_serial",
        )
        原始状态 = value.get("_search_status")
        if platform == "番茄" and 番茄小说 is not None:
            for 来源 in (value, 原始状态 if isinstance(原始状态, dict) else {}):
                末章状态 = 番茄小说.提取番茄末章状态标签(来源)
                if 末章状态 != "未知":
                    return 末章状态
        已知状态: set[str] = set()
        for 来源 in (value, 原始状态 if isinstance(原始状态, dict) else {}):
            for 键 in 字段:
                状态 = 规范化找书状态(来源.get(键), platform=platform, field=键)
                if 状态 != "未知":
                    已知状态.add(状态)
        # 七猫搜索把状态与字数放在副标题中，只读取有明确分隔的状态词。
        if platform == "七猫":
            匹配 = re.search(
                r"(?:^|[\s|·/，,])((?:已)?完结|完本|连载(?:中)?)(?=$|[\s|·/，,])",
                str(value.get("sub_title") or ""),
            )
            if 匹配:
                已知状态.add(规范化找书状态(匹配.group(1)))
        return 已知状态.pop() if len(已知状态) == 1 else "未知"
    if value is None or not isinstance(value, (str, int, float, bool)):
        return "未知"
    文本 = str(value).strip().casefold()
    if platform == "STV" and 文本 == "暂停":
        return "暂停"
    if 文本 in {"完结", "已完结", "完本", "已完本", "全本", "已完成", "finish", "finished", "completed", "complete"}:
        return "完结"
    if 文本 in {"连载", "连载中", "更新中", "连载更新", "未完结", "尚未完结", "未完本", "ongoing", "serial", "serializing", "updating"}:
        return "连载"
    键 = field.casefold()
    # 数值含义只沿用各平台现有详情/下载解析，不能跨平台套用。
    枚举: dict[tuple[str, str], dict[str, str]] = {
        ("番茄", "creation_status"): {"0": "完结", "2": "完结", "1": "连载", "3": "连载", "4": "连载"},
        ("番茄", "status"): {"0": "完结", "2": "完结", "1": "连载", "3": "连载", "4": "连载"},
        ("书旗", "state"): {"1": "连载", "2": "完结"},
        ("晋江", "novelstep"): {"1": "连载", "2": "完结"},
        ("得间", "completestate"): {"y": "完结", "n": "连载"},
        ("猫眼", "completestate"): {"y": "完结", "n": "连载"},
        ("宜搜", "status"): {"1": "完结", "2": "完结", "0": "连载"},
        ("连城", "state"): {"1": "完结", "0": "连载"},
    }
    if (platform, 键) in 枚举:
        return 枚举[(platform, 键)].get(文本, "未知")
    if platform in {"米读", "猫眼", "酷我", "酷匠"} and 键 == "status":
        return {"1": "完结", "0": "连载"}.get(文本, "未知")
    if platform == "菠萝包" and 键 in {"novelstatus", "status", "state"}:
        return {"1": "完结", "2": "完结", "0": "连载"}.get(文本, "未知")
    正向字段 = {
        "七猫": {"is_over", "is_finish", "finish", "completed"},
        "QQ阅读": {"status", "isfinished", "finished", "finishstate"},
        "QQ浏览器": {"is_finished"}, "小米": {"finish"},
        "点众": {"isend"}, "塔读": {"isend", "isfinished", "finish"},
    }
    反向 = platform in {"追书", "疯狂追书", "梧桐", "塔读"} and 键 in {"isserial", "is_serial"}
    if 反向 or 键 in 正向字段.get(platform, set()):
        if 文本 in {"1", "true", "yes", "y"}:
            return "连载" if 反向 else "完结"
        if 文本 in {"0", "false", "no", "n"}:
            return "完结" if 反向 else "连载"
    return "未知"


def 提取番茄搜索书(row: Any, *, 原词推荐: str = "", 平台: str = "番茄") -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    books = row.get("books")
    book = (
        books[0]
        if isinstance(books, list) and books and isinstance(books[0], dict)
        else None
    )
    if book is None:
        book = row.get("book") or row.get("book_info") or row
    if not isinstance(book, dict):
        return None
    book_id = str(
        book.get("book_id") or row.get("book_id") or book.get("id") or ""
    ).strip()
    title = 清理文本(
        book.get("book_name") or book.get("title") or row.get("title") or ""
    )
    author = 清理文本(book.get("author") or row.get("author") or "未知") or "未知"
    if not book_id or not book_id.isdigit() or not title:
        return None
    if 番茄小说.是否番茄非文字作品(book_id, book):
        return None
    阅读量 = max(
        _安全整数热度(book.get("read_count")),
        _安全整数热度(book.get("play_num")),
        _安全整数热度(book.get("subscribe_num")),
        _安全整数热度(book.get("collect_num")),
        _安全整数热度(book.get("search_num")),
    )
    评分 = _安全浮点(book.get("score"))
    原始字数 = book.get("word_number") or book.get("word_count")
    字数 = _安全整数热度(原始字数)
    下载候选字数 = 番茄小说.提取有效番茄字数(
        book.get("word_number"), book.get("word_count"), book.get("words"),
    )
    热度值 = 计算热度排序值(阅读量=阅读量, 评分=评分, 字数=字数)
    状态 = 规范化找书状态(book, platform="番茄")
    项 = {
        "status": 状态,
        "_番茄末章待核验": str(book.get("genre_type")) == "1" and 状态 == "连载",
        "platform": 平台,
        "book_id": book_id,
        "title": title,
        "author": author,
        "url": 构造番茄链接(book_id),
        "heat": 热度值,
        "heat_text": 格式化热度显示(热度值, 评分=评分, 阅读量=阅读量),
        "score": 评分,
        "read_count": 阅读量,
        "word_count": 下载候选字数,
    }
    推荐信息 = book.get("secondary_info_list")
    if 平台 == "番茄" and 原词推荐 and isinstance(推荐信息, list) and any(
        isinstance(信息, dict)
        and type(信息.get("data_type")) is int and 信息["data_type"] == 39
        and 信息.get("content") == "猜你想找"
        for 信息 in 推荐信息
    ):
        项["_番茄原词推荐"] = {
            "query": 清理搜索关键词(原词推荐).casefold(), "book_id": book_id,
        }
    return 项


async def _请求番茄搜索页(
    session: aiohttp.ClientSession, 关键词: str, 偏移: int, 每批: int, 截止时间: float,
    *, 回传参数: str = "", 搜索ID: str = "",
) -> dict[str, Any]:
    """小说 App 搜索；仅同页瞬时失败有界补试，注册 POST 不重放。"""
    for 尝试 in range(3):
        if 截止时间 <= asyncio.get_running_loop().time():
            raise _找书平台查询错误("search_timeout")
        try:
            return await 番茄小说.异步获取番茄小说搜索页(
                session, 关键词, 偏移, 每批, 截止时间,
                回传参数=回传参数, 搜索ID=搜索ID,
            )
        except asyncio.TimeoutError:
            raise _找书平台查询错误("search_timeout") from None
        except 番茄小说.番茄小说搜索错误 as 异常:
            if not 异常.retryable or 尝试 == 2:
                logger.warning(
                    "找书番茄搜索失败：stage=%s, category=%s, reason=%s, http_status=%d, code=%s, response_bytes=%s, offset=%d, attempts=%d, protocol=%s%s, source=%s",
                    异常.stage, 异常.category, 异常.reason, 异常.http_status, 异常.code,
                    异常.response_bytes, 偏移, 尝试 + 1, 异常.protocol,
                    getattr(异常, "空响应诊断", ""), getattr(番茄小说, "__file__", "unknown"),
                )
                raise _找书平台查询错误(异常.category) from None
            延迟 = 0.2 * (尝试 + 1)
            if 截止时间 - asyncio.get_running_loop().time() <= 延迟:
                raise _找书平台查询错误("search_timeout") from None
            logger.debug(
                "找书番茄搜索重试：stage=%s, category=%s, reason=%s, http_status=%d, code=%s, response_bytes=%s, offset=%d, attempt=%d",
                异常.stage, 异常.category, 异常.reason, 异常.http_status, 异常.code,
                异常.response_bytes, 偏移, 尝试 + 1,
            )
        await asyncio.sleep(延迟)
    raise _找书平台查询错误("search_unavailable")


async def 搜索番茄(
    session: aiohttp.ClientSession, 关键词: str, *, 需要数量: int = 30,
    原始关键词: str = "", 搜索类型: str = "auto", 截止时间: float | None = None,
    搜索平台: str = "番茄", 最大页数: int = 1, 保留全部: bool = False,
) -> list[dict[str, Any]]:
    if 搜索平台 not in {"番茄", "番茄畅听"}:
        raise _找书平台查询错误("platform_unavailable")
    if 番茄小说 is None:
        raise _找书平台查询错误("platform_unavailable")
    结果: list[dict[str, Any]] = []
    偏移 = 0
    每批 = 30
    搜索截止 = asyncio.get_running_loop().time() + 10.0
    if 截止时间 is not None:
        搜索截止 = min(搜索截止, 截止时间)
    原始关键词 = 原始关键词 or 关键词
    原词推荐 = (
        原始关键词
        if 清理搜索关键词(关键词).casefold() == 清理搜索关键词(原始关键词).casefold()
        else ""
    )
    畅听搜索ID = ""
    小说回传参数 = 小说搜索ID = ""
    # 每页返回的书数和偏移步长都可能变化，按实际页数计数。
    for _ in range(最大页数):
        try:
            if 搜索平台 == "番茄畅听":
                try:
                    data = await 番茄小说.搜索番茄畅听小说(
                        session, 关键词, 偏移=偏移, 每批=每批,
                        截止时间=搜索截止, 搜索ID=畅听搜索ID,
                    )
                except 番茄小说.番茄畅听搜索错误 as 异常:
                    logger.warning(
                        "找书番茄畅听搜索失败：stage=%s, category=%s, reason=%s, http_status=%d, code=%s, response_bytes=%s, offset=%d, attempts=%d%s",
                        异常.stage, 异常.category, 异常.reason, 异常.http_status,
                        异常.code, 异常.response_bytes, 偏移, 异常.attempts, 异常.空响应诊断,
                    )
                    raise _找书平台查询错误(异常.category) from None
                except asyncio.TimeoutError:
                    raise _找书平台查询错误("search_timeout") from None
            else:
                data = await _请求番茄搜索页(
                    session, 关键词, 偏移, 每批, 搜索截止,
                    回传参数=小说回传参数, 搜索ID=小说搜索ID,
                )
            if not isinstance(data, dict) or data.get("code") not in (0, "0"):
                code = data.get("code") if isinstance(data, dict) else None
                数字码 = int(code) if str(code).lstrip("-").isdigit() else None
                logger.warning("找书%s搜索失败：category=business_error, code=%s, offset=%s", 搜索平台, 数字码, 偏移)
                raise _找书平台查询错误("search_rejected")
            页数据 = data.get("data")
            rows = 页数据.get("search_data") if isinstance(页数据, dict) else None
            if not isinstance(rows, list):
                raise _找书平台查询错误("invalid_response")
            if 搜索平台 == "番茄畅听":
                新搜索ID = 页数据.get("search_id")
                if isinstance(新搜索ID, str) and 新搜索ID:
                    畅听搜索ID = 新搜索ID
        except _找书平台查询错误:
            if not 结果:
                raise
            _标记找书平台失败()
            break
        if not rows and not 页数据.get("has_more"):
            break
        本页结果 = []
        for row in rows:
            # 作者卡片和系列书单可能把多本书放在同一个 books 数组中。
            for book in 番茄小说.提取番茄搜索书籍行(row):
                item = 提取番茄搜索书(
                    {**row, "books": None, "book": book}, 原词推荐=原词推荐, 平台=搜索平台,
                )
                if item:
                    item["_platform_rank"] = 偏移 + len(本页结果)
                    本页结果.append(item)
        结果 = 去重合并([结果, 本页结果])
        if not 页数据.get("has_more"):
            break
        下一偏移 = 页数据["next_offset"]
        if 搜索平台 == "番茄":
            小说回传参数 = 页数据["passback"]
            小说搜索ID = 页数据["search_id"] or 小说搜索ID
        if 下一偏移 <= 偏移:
            break
        偏移 = 下一偏移
    # 全平台先筛选再截断，指定平台保留该来源的有效候选。
    return 排序找书结果(结果, 原始关键词, 搜索类型, 保留全部=保留全部)[:需要数量]


async def 搜索番茄畅听(
    session: aiohttp.ClientSession, 关键词: str, *, 需要数量: int = 30, 最大页数: int = 1,
    原始关键词: str = "", 搜索类型: str = "auto", 截止时间: float | None = None, 保留全部: bool = False,
) -> list[dict[str, Any]]:
    return await 搜索番茄(
        session, 关键词, 需要数量=需要数量, 原始关键词=原始关键词,
        搜索类型=搜索类型, 截止时间=截止时间, 搜索平台="番茄畅听", 最大页数=最大页数,
        保留全部=保留全部,
    )


async def 预检番茄目录(客户端: Any, 书籍编号: str) -> bool | None:
    """仅明确没有章节或属于非文字作品时返回 False，网络异常保留候选。"""
    状态: bool | None = None
    try:
        响应 = {}
        目录 = await 番茄小说.异步解析番茄目录(客户端, 书籍编号, 目录响应容器=响应)
        状态 = bool(目录) and not 番茄小说.番茄目录为非文字作品(书籍编号, 响应)
    except Exception as 异常:
        错误文本 = str(异常)
        # 目录接口正常返回、但没有章节，是已下线候选的稳定特征；其余
        # 网络/签名问题不能据此排除搜索结果。
        if "未返回章节" in 错误文本:
            状态 = False
        else:
            _标记找书平台失败()
            logger.debug("找书番茄目录预检暂不可判断：错误类型=%s", type(异常).__name__)
    if 状态 is not None:
        番茄目录预检缓存[书籍编号] = (time.time(), 状态)
    return 状态


def 获取番茄预检候选(
    结果: list[dict[str, Any]],
    关键词: str,
    *,
    搜索类型: str = "auto",
    最大数量: int = 番茄目录预检最大候选数,
) -> list[dict[str, Any]]:
    """只预检与书名或作者相关、且最终最可能展示的番茄候选。"""
    数量上限 = max(1, int(最大数量))
    return 排序找书结果(结果, 关键词, 搜索类型)[:数量上限]


def _番茄目录缓存状态(编号: str, 现在: float) -> bool | None:
    缓存 = 番茄目录预检缓存.get(编号)
    if 缓存 is not None and 现在 - 缓存[0] < 番茄目录预检缓存秒数:
        return 缓存[1]
    return None


async def _预检番茄候选(
    结果: list[dict[str, Any]], 关键词: str, 状态表: dict[str, bool | None],
    *, 搜索类型: str, 最大数量: int, 截止: float,
) -> None:
    """排序、排队、建连和目录请求共用绝对截止，每本完成即记录。"""
    循环 = asyncio.get_running_loop()
    截止 = min(截止, 循环.time() + 番茄目录预检预算秒数)
    if 循环.time() >= 截止:
        raise asyncio.TimeoutError
    候选 = 获取番茄预检候选(结果, 关键词, 搜索类型=搜索类型, 最大数量=最大数量)
    if not 候选:
        return
    现在 = time.time()
    if len(番茄目录预检缓存) >= 512:
        for 编号, (缓存时间, _) in list(番茄目录预检缓存.items()):
            if 现在 - 缓存时间 >= 番茄目录预检缓存秒数:
                番茄目录预检缓存.pop(编号, None)
    待查 = []
    for 编号 in dict.fromkeys(str(项.get("book_id") or "").strip() for 项 in 候选):
        缓存状态 = _番茄目录缓存状态(编号, 现在)
        if 缓存状态 is not None:
            状态表[编号] = 缓存状态
        elif 编号:
            待查.append(编号)
    if not 待查:
        return
    if 循环.time() >= 截止:
        raise asyncio.TimeoutError
    限流 = asyncio.Semaphore(番茄目录预检并发数)

    async def 检查(编号: str) -> None:
        async with 限流:
            if 循环.time() < 截止:
                状态表[编号] = await 预检番茄目录(客户端, 编号)

    async with asyncio.timeout_at(截止):
        # 加载本地证书可能阻塞。构造阶段不发请求，进入上下文后才开始查目录。
        客户端 = await _平台同步调用(番茄小说.创建番茄正文HTTP客户端, 番茄目录预检并发数)
        async with 客户端, asyncio.TaskGroup() as 任务组:
            for 编号 in 待查:
                任务组.create_task(检查(编号))
    if any(编号 not in 状态表 for 编号 in 待查):
        _标记找书平台失败()


def 过滤无目录番茄搜索结果(
    结果: list[dict[str, Any]], 状态表: dict[str, bool | None],
) -> list[dict[str, Any]]:
    """只移除明确无目录的书，未完成的检查不改变候选。"""
    现在 = time.time()
    筛选后: list[dict[str, Any]] = []
    for 项 in 结果:
        书籍编号 = str(项.get("book_id") or "").strip()
        状态 = 状态表.get(书籍编号)
        if 状态 is None:
            状态 = _番茄目录缓存状态(书籍编号, 现在)
        if 状态 is False:
            logger.info(
                f"找书跳过无目录番茄候选：书籍编号={书籍编号}, "
                f"书名={清理文本(项.get('title') or '')}"
            )
            continue
        if 状态 is True:
            项 = dict(项)
            项["目录可用"] = True
        筛选后.append(项)
    return 筛选后


def _标记找书平台失败() -> None:
    # wait_for 的子任务继承同一次调用的状态，避免跨查询或跨平台串扰。
    状态 = _找书平台调用状态.get()
    if 状态 is not None:
        状态["failed"] = True


async def 搜索七猫(
    session: aiohttp.ClientSession, 关键词: str, *, 需要数量: int = 30
) -> list[dict[str, Any]]:
    if 七猫小说 is None:
        _标记找书平台失败()
        return []
    结果: list[dict[str, str]] = []
    页码 = 1
    # 页数由需要数量推导：全平台只取首页，指定平台取满 5 页。
    最大页数 = 1 if 需要数量 <= 30 else 5
    while len(结果) < 需要数量 and 页码 <= 最大页数:
        try:
            参数 = 七猫小说.签名参数(
                {
                    "extend": "",
                    "tab": "0",
                    "gender": "0",
                    "refresh_state": "8",
                    "page": str(页码),
                    "wd": 关键词,
                    "is_short_story_user": "0",
                }
            )
            数据 = await 七猫小说.请求JSON(
                session,
                "https://api-bc.wtzw.com/search/v1/words",
                参数,
                七猫小说.生成请求头("00000000", "api-bc.wtzw.com"),
            )
        except Exception as exc:
            _标记找书平台失败()
            logger.warning(
                "找书七猫搜索失败：页码=%d, 错误类型=%s", 页码, type(exc).__name__
            )
            break
        书籍列表 = (
            七猫小说.读取字段路径(数据, ("data", "books"))
            if hasattr(七猫小说, "读取字段路径")
            else ((数据 or {}).get("data") or {}).get("books")
        )
        if not isinstance(书籍列表, list) or not 书籍列表:
            break
        for 书籍 in 书籍列表:
            if not isinstance(书籍, dict):
                continue
            book_id = str(书籍.get("id") or "").strip()
            title = 清理文本(书籍.get("title") or 书籍.get("original_title") or "")
            author = (
                清理文本(书籍.get("author") or 书籍.get("original_author") or "未知")
                or "未知"
            )
            if not book_id or not title:
                continue
            reader_type = str(书籍.get("reader_type") or 书籍.get("type") or "")
            是否短篇 = reader_type in {"4", "short"} or "短篇" in str(
                书籍.get("sub_title") or ""
            )
            评分 = _安全浮点(书籍.get("score"))
            字数 = _安全整数热度(
                书籍.get("words_num") or 书籍.get("word_count") or 书籍.get("words")
            )
            # sub_title 里常有「653万字」
            if 字数 <= 0:
                副 = str(书籍.get("sub_title") or "")
                m = re.search(r"([\d.]+)\s*万字", 副)
                if m:
                    字数 = int(float(m.group(1)) * 10000)
            热度值 = 计算热度排序值(评分=评分, 字数=字数)
            结果.append(
                {
                    "status": 规范化找书状态(书籍, platform="七猫"),
                    "platform": "七猫",
                    "book_id": book_id,
                    "title": title,
                    "author": author,
                    "url": 构造七猫链接(book_id, 是否短篇),
                    "heat": 热度值,
                    "heat_text": 格式化热度显示(热度值, 评分=评分, 阅读量=0),
                    "score": 评分,
                    "read_count": 0,
                }
            )
        if len(书籍列表) < 8:
            break
        页码 += 1
    return 结果[:需要数量]


async def 搜索书旗(
    session: aiohttp.ClientSession,
    关键词: str,
    *,
    需要数量: int = 30,
) -> list[dict[str, Any]]:
    if 书旗小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await 书旗小说.搜索小说(session, 关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(f"找书书旗搜索失败：关键词={关键词}, 错误={exc}")
        return []

    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        book_id = str(书籍.get("book_id") or "").strip()
        title = 清理文本(书籍.get("title"))
        if not book_id.isdigit() or not title:
            continue
        author = 清理文本(书籍.get("author") or "未知") or "未知"
        评分 = _安全浮点(书籍.get("score"))
        字数 = _安全整数热度(书籍.get("word_count"))
        阅读量 = _安全整数热度(书籍.get("read_count"))
        热度值 = 计算热度排序值(阅读量=阅读量, 评分=评分, 字数=字数)
        结果.append(
            {
                "status": 规范化找书状态(书籍, platform="书旗"),
                "platform": "书旗",
                "book_id": book_id,
                "title": title,
                "author": author,
                "url": str(书籍.get("url") or 构造书旗链接(book_id)),
                "heat": 热度值,
                "heat_text": 格式化热度显示(热度值, 评分=评分, 阅读量=阅读量),
                "score": 评分,
                "read_count": 阅读量,
            }
        )
    return 结果[:需要数量]


async def 搜索书旗联想(session: aiohttp.ClientSession, 关键词: str) -> list[str]:
    if 书旗小说 is None:
        _标记找书平台失败()
        return []
    try:
        return await 书旗小说.搜索联想(session, 关键词)
    except Exception as exc:
        _标记找书平台失败()
        logger.debug(f"找书书旗联想失败：关键词={关键词}, 错误={exc}")
        return []


async def 搜索追书(
    session: aiohttp.ClientSession,
    关键词: str,
    *,
    需要数量: int = 20,
) -> list[dict[str, Any]]:
    if 追书小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await 追书小说.搜索小说(
            session,
            关键词,
            需要数量=需要数量,
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug(
            "找书追书搜索失败：关键词=%s, 错误类型=%s",
            关键词,
            type(exc).__name__,
        )
        return []
    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        书籍编号 = str(书籍.get("_id") or 书籍.get("id") or "").strip()
        书名 = 清理文本(书籍.get("title") or 书籍.get("name"))
        if not 书籍编号 or not 书名:
            continue
        # 追书搜索会同时返回不可公开阅读的记录；找书只展示允许免费读取的书。
        if 书籍.get("allowFree") is False and not 书籍.get("hasCp"):
            continue
        作者 = 清理文本(书籍.get("author") or 书籍.get("originalAuthor") or "未知") or "未知"
        评分 = _安全浮点(
            书籍.get("rating", {}).get("score")
            if isinstance(书籍.get("rating"), dict)
            else 书籍.get("score")
        )
        字数 = _安全整数热度(
            书籍.get("wordCount") or 书籍.get("word_count") or 书籍.get("words")
        )
        阅读量 = _安全整数热度(
            书籍.get("latelyFollower")
            or 书籍.get("totalFollower")
            or 书籍.get("dailyLatelyFollower")
        )
        热度值 = 计算热度排序值(阅读量=阅读量, 评分=评分, 字数=字数)
        结果.append(
            {
                "status": 规范化找书状态(书籍, platform="追书"),
                "platform": "追书",
                "book_id": 书籍编号,
                "title": 书名,
                "author": 作者,
                "url": 构造追书链接(书籍编号),
                "heat": 热度值,
                "heat_text": 格式化热度显示(热度值, 评分=评分, 阅读量=阅读量),
                "score": 评分,
                "read_count": 阅读量,
                "word_count": 字数,
            }
        )
    return 结果[: max(1, int(需要数量 or 20))]


class _找书平台查询错误(RuntimeError):
    """平台异常不能伪装成成功的空搜索结果；只携带受控归因。"""

    def __init__(self, reason: str, *, diagnostics: dict[str, Any] | None = None):
        self.reason = reason if reason in {
            "platform_unavailable", "search_timeout", "search_unavailable", "search_incomplete",
            "search_rejected", "invalid_response", "response_too_large", "missing_account",
        } else "search_unavailable"
        self.diagnostics = diagnostics or {}
        super().__init__(self.reason)


def _找书异常诊断(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, _找书平台查询错误):
        return exc.diagnostics
    # 仅暴露本模块最内层位置，不记录异常文本、请求参数或第三方堆栈。
    诊断 = {}
    帧 = exc.__traceback__
    while 帧 is not None:
        if 帧.tb_frame.f_globals is globals():
            诊断 = {"function": 帧.tb_frame.f_code.co_name, "line": 帧.tb_lineno}
        帧 = 帧.tb_next
    return 诊断


async def 搜索QQ阅读(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if QQ阅读小说 is None:
        raise _找书平台查询错误("platform_unavailable")
    try:
        原始结果 = await QQ阅读小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(
            f"找书QQ阅读搜索失败：错误={type(exc).__name__}, "
            f"category={getattr(exc, 'reason', 'unknown')}, "
            f"http_status={getattr(exc, 'http_status', 0)}, code={getattr(exc, 'code', None)}"
        )
        raise _找书平台查询错误("search_unavailable") from None

    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        book_id = str(书籍.get("book_id") or "").strip()
        title = 清理文本(书籍.get("title"))
        if not book_id.isdigit() or not title:
            continue
        author = 清理文本(书籍.get("author") or "未知") or "未知"
        评分 = _安全浮点(书籍.get("score"))
        if 评分 > 10:
            评分 /= 10
        字数 = _安全整数热度(书籍.get("word_count"))
        阅读量 = _安全整数热度(书籍.get("read_count"))
        热度值 = 计算热度排序值(阅读量=阅读量, 评分=评分, 字数=字数)
        结果.append(
            {
                "status": 规范化找书状态(书籍, platform="QQ阅读"),
                "platform": "QQ阅读",
                "book_id": book_id,
                "title": title,
                "author": author,
                "url": str(书籍.get("url") or 构造QQ阅读链接(book_id)),
                "heat": 热度值,
                "heat_text": 格式化热度显示(热度值, 评分=评分, 阅读量=阅读量),
                "score": 评分,
                "read_count": 阅读量,
                "word_count": 书籍.get("word_count") or 0,
            }
        )
    return 结果[:需要数量]


async def 搜索QQ浏览器(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if QQ浏览器小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await QQ浏览器小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(
            f"找书QQ浏览器搜索失败：关键词={关键词}, 错误={type(exc).__name__}"
        )
        return []

    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        book_id = str(书籍.get("book_id") or "").strip()
        title = 清理文本(书籍.get("title"))
        if not book_id.isdigit() or not title:
            continue
        author = 清理文本(书籍.get("author") or "未知") or "未知"
        字数 = _安全整数热度(书籍.get("word_count"))
        热度值 = _安全热度(书籍.get("heat"))
        if 热度值 <= 0:
            热度值 = 计算热度排序值(字数=字数)
        结果.append(
            {
                "status": 规范化找书状态(书籍, platform="QQ浏览器"),
                "platform": "QQ浏览器",
                "book_id": book_id,
                "title": title,
                "author": author,
                "url": str(书籍.get("url") or 构造QQ浏览器链接(book_id)),
                "heat": 热度值,
                "heat_text": 格式化热度显示(热度值),
                "score": 0,
                "read_count": 0,
                "word_count": 书籍.get("word_count") or 0,
            }
        )
    return 结果[:需要数量]


async def 搜索百度(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 百度小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await 百度小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(f"找书百度搜索失败：关键词={关键词}, 错误={type(exc).__name__}")
        return []
    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        book_id = str(书籍.get("book_id") or "").strip().lower()
        title = 清理文本(书籍.get("title"))
        if not re.fullmatch(r"(?:[0-9]{5,30}|[0-9a-f]{16,64})", book_id) or not title:
            continue
        评分 = _安全浮点(书籍.get("score"))
        字数 = _安全整数热度(书籍.get("word_count"))
        结果.append(
            {
                "status": 规范化找书状态(书籍, platform="百度"),
                "platform": "百度",
                "book_id": book_id,
                "title": title,
                "author": 清理文本(书籍.get("author") or "未知") or "未知",
                "url": str(书籍.get("url") or 构造百度链接(book_id)),
                "heat": 计算热度排序值(评分=评分, 字数=字数),
                "heat_text": "",
                "score": 评分,
                "read_count": 0,
                "word_count": 字数,
            }
        )
    return 结果[:需要数量]


async def 搜索小米(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 小米小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await 小米小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(f"找书小米搜索失败：关键词={关键词}, 错误={type(exc).__name__}")
        return []
    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        book_id = str(书籍.get("book_id") or "").strip()
        title = 清理文本(书籍.get("title"))
        if not book_id.isdigit() or not title:
            continue
        评分 = _安全浮点(书籍.get("score"))
        热度 = _安全整数热度(书籍.get("heat"))
        结果.append(
            {
                "status": 规范化找书状态(书籍, platform="小米"),
                "platform": "小米",
                "book_id": book_id,
                "title": title,
                "author": 清理文本(书籍.get("author") or "未知") or "未知",
                "url": str(书籍.get("url") or 构造小米链接(book_id)),
                "heat": 热度 or 计算热度排序值(评分=评分),
                "heat_text": "",
                "score": 评分,
                "read_count": 热度,
                "word_count": 书籍.get("word_count") or 0,
            }
        )
    return 结果[:需要数量]


def _盐言单章去重身份(
    项: dict[str, Any], *, 平台: str | None = None
) -> tuple[str, str] | None:
    if (平台 if 平台 is not None else 项.get("platform")) != "盐言":
        return None
    书号, 章号 = 项.get("book_id"), 项.get("section_id")
    if (type(书号) is not str or type(章号) is not str
            or not re.fullmatch(r"[0-9]{8,30}", 书号)
            or not re.fullmatch(r"[0-9]{8,30}", 章号)):
        return None
    return 书号, 章号


def _整理新增平台搜索结果(
    平台: str, 原始结果: Any, 需要数量: int
) -> list[dict[str, Any]]:
    """把各独立平台模块的搜索字段接入统一找书会话。"""
    if not isinstance(原始结果, list):
        return []
    结果: list[dict[str, Any]] = []
    for 书籍 in 原始结果:
        if not isinstance(书籍, dict):
            continue
        书籍编号 = str(书籍.get("book_id") or "").strip()
        书名 = 清理文本(书籍.get("title"))
        if not 书籍编号 or not 书名:
            continue
        作者 = 清理文本(书籍.get("author") or "未知") or "未知"
        评分 = _安全浮点(书籍.get("score"))
        字数 = _安全整数热度(书籍.get("word_count"))
        热度 = _安全整数热度(书籍.get("heat"))
        书目 = {
            "status": 规范化找书状态(书籍, platform=平台),
            "platform": 平台,
            "book_id": 书籍编号,
            "title": 书名,
            "author": 作者,
            "url": str(书籍.get("url") or ""),
            "heat": 热度 or 计算热度排序值(评分=评分, 字数=字数),
            "heat_text": "",
            "score": 评分,
            "read_count": 热度,
            "word_count": 字数,
        }
        单章身份 = _盐言单章去重身份(书籍, 平台=平台)
        if 单章身份 is not None:
            书目["section_id"] = 单章身份[1]
        结果.append(书目)
    return 结果[: max(1, int(需要数量 or 20))]


async def 搜索宜搜(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 宜搜小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "宜搜", await 宜搜小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书宜搜搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索米读(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 米读小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "米读", await 米读小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书米读搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索猫眼(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 猫眼小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "猫眼", await 猫眼小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书猫眼搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索酷我(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 酷我小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "酷我", await 酷我小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书酷我搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索酷匠(
    关键词: str, *, 需要数量: int = 20,
    会话: aiohttp.ClientSession | None = None, 截止时间: float | None = None,
) -> list[dict[str, Any]]:
    if 酷匠小说 is None:
        raise _找书平台查询错误("platform_unavailable")
    try:
        return _整理新增平台搜索结果(
            "酷匠", await 酷匠小说.搜索小说(
                关键词, 需要数量=需要数量, 会话=会话, 截止时间=截止时间,
            ), 需要数量
        )
    except 酷匠小说._酷匠请求错误 as exc:
        原因 = {
            "timeout": "search_timeout", "rate_limited": "search_rejected",
            "business_error": "search_rejected", "invalid_search": "invalid_response",
            "invalid_response": "invalid_response", "response_too_large": "response_too_large",
        }.get(exc.category, "search_unavailable")
        raise _找书平台查询错误(原因, diagnostics=exc.diagnostics) from None


async def 搜索连城(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 连城小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "连城", await 连城小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书连城搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索西瓜免费小说(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 西瓜免费小说 is None:
        _标记找书平台失败()
        logger.warning("找书西瓜免费小说搜索失败：category=platform_unavailable")
        raise _找书平台查询错误("platform_unavailable")
    try:
        return _整理新增平台搜索结果(
            "西瓜免费小说", await 西瓜免费小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        category = getattr(exc, "category", "unknown")
        if not isinstance(category, str) or category not in {
            "timeout", "network_error", "http_error", "rate_limited", "business_error",
            "access_restricted", "invalid_response", "invalid_search", "response_too_large",
        }:
            category = "unknown"
        http_status, code = getattr(exc, "http_status", None), getattr(exc, "code", None)
        if isinstance(http_status, bool) or not isinstance(http_status, int) or not 100 <= http_status <= 599:
            http_status = None
        if isinstance(code, bool) or not isinstance(code, int):
            code = None
        logger.warning("找书西瓜免费小说搜索失败：错误类型=%s, category=%s, http_status=%s, code=%s",
                       type(exc).__name__, category, http_status, code)
        if category == "timeout" or isinstance(exc, asyncio.TimeoutError):
            reason = "search_timeout"
        elif category in {"invalid_response", "invalid_search"}:
            reason = "invalid_response"
        elif category == "response_too_large":
            reason = "response_too_large"
        elif category in {"business_error", "access_restricted", "rate_limited"} or (
            http_status is not None and 400 <= http_status < 500
        ):
            reason = "search_rejected"
        else:
            reason = "search_unavailable"
        raise _找书平台查询错误(reason) from None


async def 搜索疯读(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 疯读小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await 疯读小说.搜索小说(关键词, 需要数量=需要数量)
        if getattr(原始结果, "incomplete", False):
            _标记找书平台失败()
        return _整理新增平台搜索结果("疯读", 原始结果, 需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning("找书疯读搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索少年梦(
    关键词: str, *, 需要数量: int = 20, 配置: Any = None,
) -> list[dict[str, Any]]:
    if 少年梦小说 is None:
        _标记找书平台失败()
        raise _找书平台查询错误("search_unavailable")
    try:
        原始结果 = await 少年梦小说.搜索少年梦小说(关键词, limit=需要数量, config=配置)
        if getattr(原始结果, "incomplete", False):
            _标记找书平台失败()
        return _整理新增平台搜索结果("少年梦", 原始结果, 需要数量)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        _标记找书平台失败()
        logger.warning("找书少年梦搜索失败：错误类型=%s", type(exc).__name__)
        raise _找书平台查询错误("search_unavailable") from None


async def 搜索知乎(
    关键词: str, *, 需要数量: int = 20, 配置: Any = None, 截止时间: float | None = None,
) -> list[dict[str, Any]]:
    if 知乎小说 is None:
        _标记找书平台失败()
        raise _找书平台查询错误("search_unavailable")
    try:
        原始结果 = await 知乎小说.搜索小说(
            关键词, 需要数量=需要数量, 配置=配置, 截止时间=截止时间,
        )
        if getattr(原始结果, "incomplete", False) is True:
            _标记找书平台失败()
            获取诊断 = getattr(知乎小说, "获取知乎请求错误诊断", None)
            失败 = 知乎小说.知乎小说错误(
                "search", getattr(原始结果, "failure_category", "request_failed"),
                getattr(原始结果, "http_status", None), getattr(原始结果, "code", None),
                source=getattr(原始结果, "source", "remote"),
                retry_after=getattr(原始结果, "retry_after", None),
            )
            诊断 = 获取诊断(失败, fallback_stage="search") if callable(获取诊断) else {}
            记录 = logger.debug if 诊断.get("source") in {"error_cache", "channel_cooldown"} else logger.warning
            记录(
                "知乎找书分页未完成：阶段=search, 错误分类=%s, HTTP状态=%s, 业务码=%s, 来源=%s, 本地冷却秒数=%s, 已得条数=%s",
                诊断.get("category", "unknown"), 诊断.get("http_status"),
                诊断.get("code"), 诊断.get("source", "remote"), 诊断.get("retry_after"), len(原始结果),
            )
        return _整理新增平台搜索结果("盐言", 原始结果, 需要数量)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        _标记找书平台失败()
        获取诊断 = getattr(知乎小说, "获取知乎请求错误诊断", None)
        诊断 = 获取诊断(exc, fallback_stage="search") if callable(获取诊断) else {}
        记录 = logger.debug if 诊断.get("source") in {"error_cache", "channel_cooldown"} else logger.warning
        记录(
            "知乎找书失败：阶段=%s, 请求步骤=%s, 错误类型=%s, 底层类型=%s, 错误分类=%s, HTTP状态=%s, 业务码=%s, 业务状态=%s, 本地冷却秒数=%s",
            诊断.get("stage", "search"), 诊断.get("request_stage", "unknown"),
            诊断.get("error_type", type(exc).__name__),
            诊断.get("source_error_type", "Exception"),
            诊断.get("category", "unknown"),
            诊断.get("http_status") if 诊断.get("http_status") is not None else "none",
            诊断.get("code") if 诊断.get("code") is not None else "none",
            诊断.get("business_status") if 诊断.get("business_status") is not None else "none",
            诊断.get("retry_after") if 诊断.get("retry_after") is not None else "none",
        )
        raise _找书平台查询错误("search_unavailable") from None


async def 搜索STV(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if STV小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "STV", await STV小说.搜索STV小说(关键词, limit=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.warning("找书STV搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索菠萝包(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 菠萝包小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "菠萝包", await 菠萝包小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书菠萝包搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索晋江(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 晋江小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "晋江", await 晋江小说.搜索小说(关键词, 需要数量=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书晋江搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索ZLibrary(
    关键词: str, *, 需要数量: int = 20, 配置: Any = None
) -> list[dict[str, Any]]:
    if ZLibrary小说 is None:
        _标记找书平台失败()
        return []
    try:
        原始结果 = await ZLibrary小说.搜索ZLibrary(
            关键词, 需要数量=需要数量, 配置=配置
        )
        return _整理新增平台搜索结果("ZLibrary", 原始结果, 需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书ZLibrary搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索话本(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 话本小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "话本", await 话本小说.搜索话本小说(关键词, 数量上限=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书话本搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索疯狂追书(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 疯狂追书小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "疯狂追书", await 疯狂追书小说.搜索疯狂追书小说(关键词, 数量上限=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书疯狂追书搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索梧桐(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 梧桐小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "梧桐", await 梧桐小说.搜索梧桐小说(关键词, 数量上限=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书梧桐搜索失败：错误类型=%s", type(exc).__name__)
        return []


async def 搜索起点(
    关键词: str, *, 最大页数: int = 1, 需要数量: int = 20, 配置: Any = None,
) -> list[dict[str, Any]]:
    """起点搜索；设备身份由插件配置提供，未配置时抛明确原因而非空结果。"""
    if 起点小说 is None:
        _标记找书平台失败()
        raise _找书平台查询错误("platform_unavailable")
    try:
        return await 起点小说.搜索起点小说(
            关键词, 最大页数=最大页数, 需要数量=需要数量, 配置=配置,
        )
    except Exception as exc:
        _标记找书平台失败()
        类别 = getattr(exc, "category", "")
        if 类别 == "missing_device":
            logger.warning("找书起点搜索失败：未配置起点账号")
            raise _找书平台查询错误("missing_account") from None
        logger.debug("找书起点搜索失败：错误类型=%s", type(exc).__name__)
        raise _找书平台查询错误("search_unavailable") from None


async def 搜索书耽(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 书耽小说 is None:
        _标记找书平台失败()
        return []
    try:
        return _整理新增平台搜索结果(
            "书耽", await 书耽小说.搜索书耽小说(关键词, 数量上限=需要数量), 需要数量
        )
    except Exception as exc:
        _标记找书平台失败()
        logger.debug("找书书耽搜索失败：错误类型=%s", type(exc).__name__)
        return []


def _清理QQ阅读预检缓存() -> None:
    现在 = time.time()
    if len(QQ阅读预检缓存) < 512:
        return
    for book_id, (缓存时间, _状态) in list(QQ阅读预检缓存.items()):
        if 现在 - 缓存时间 >= QQ阅读预检缓存秒数:
            QQ阅读预检缓存.pop(book_id, None)


async def 预检QQ阅读候选(
    book_id: str,
    session: aiohttp.ClientSession | None = None,
) -> bool:
    """确认目录完整且至少有一章可下载的 QQ 阅读候选可以进入找书结果。"""
    书籍编号 = str(book_id or "").strip()
    if not 书籍编号.isdigit() or QQ阅读小说 is None:
        return False
    _清理QQ阅读预检缓存()
    现在 = time.time()
    缓存 = QQ阅读预检缓存.get(书籍编号)
    if 缓存 is not None and 现在 - 缓存[0] < QQ阅读预检缓存秒数:
        return 缓存[1]

    async def _检查(有效会话: aiohttp.ClientSession | None) -> bool:
        details = await QQ阅读小说.获取参考书籍详情(书籍编号, 有效会话)
        chapter_count = _安全整数热度(details.get("chapters"))
        catalog, _published = await QQ阅读小说.获取参考兼容目录(
            书籍编号,
            chapter_count,
            有效会话,
        )
        # 目录必须完整，避免搜索页保留最终无法合成完整 TXT 的候选。
        available = bool(catalog) and (
            chapter_count <= 0 or len(catalog) == chapter_count
        )
        catalog = QQ阅读小说.获取QQ阅读可下载目录(details, catalog)
        return available and bool(catalog)

    try:
        if session is not None:
            allowed = await _检查(session)
        else:
            allowed = await _检查(None)
    except Exception as exc:
        logger.debug(
            f"找书QQ阅读候选预检失败：书籍编号={书籍编号}, 错误={type(exc).__name__}"
        )
        _标记找书平台失败()
        return False
    QQ阅读预检缓存[书籍编号] = (现在, allowed)
    return allowed


async def _收集已完成目录预检(
    检查列表: Iterable[Coroutine[Any, Any, tuple[str, bool | None]]],
    超时: float | None,
) -> list[tuple[str, bool | None]]:
    任务 = [asyncio.create_task(检查) for 检查 in 检查列表]
    if not 任务:
        return []
    try:
        完成, 未完成 = await asyncio.wait(任务, timeout=超时)
        结果 = []
        if 未完成:
            _标记找书平台失败()
        for 项 in 任务:
            if 项 not in 完成:
                continue
            if 项.cancelled() or 项.exception() is not None:
                _标记找书平台失败()
                continue
            结果.append(项.result())
        return 结果
    finally:
        for 项 in 任务:
            if not 项.done():
                项.cancel()
        await asyncio.gather(*任务, return_exceptions=True)


async def 过滤章节单独付费QQ阅读搜索结果(
    结果: list[dict[str, Any]], *, 超时: float | None = None,
) -> list[dict[str, Any]]:
    """找书保留全免费、VIP 或含免费章节的单章付费 QQ 阅读书籍。"""
    if not 结果 or QQ阅读小说 is None:
        return []
    限流 = asyncio.Semaphore(QQ阅读预检并发数)

    async def 检查(
        项: dict[str, Any],
        session: aiohttp.ClientSession | None = None,
    ) -> tuple[str, bool]:
        书籍编号 = str(项.get("book_id") or "").strip()
        async with 限流:
            try:
                allowed = await asyncio.wait_for(
                    预检QQ阅读候选(书籍编号, session),
                    timeout=12.0,
                )
            except asyncio.TimeoutError:
                logger.debug(f"找书QQ阅读候选预检超时：书籍编号={书籍编号}")
                _标记找书平台失败()
                allowed = False
            return 书籍编号, allowed

    创建会话 = getattr(QQ阅读小说, "创建QQ阅读HTTP会话", None)
    if callable(创建会话):
        async with 创建会话(concurrency=QQ阅读预检并发数) as session:
            检查结果 = await _收集已完成目录预检((检查(项, session) for 项 in 结果), 超时)
    else:
        检查结果 = await _收集已完成目录预检((检查(项) for 项 in 结果), 超时)
    可用书籍编号 = {编号 for 编号, 可用 in 检查结果 if 可用}
    return [项 for 项 in 结果 if str(项.get("book_id") or "").strip() in 可用书籍编号]


def _平台优先级值(平台: Any) -> int:
    """平台展示和同书择优顺序；QQ阅读在QQ浏览器之前。"""
    return {
        "番茄": 12,
        "番茄畅听": 11,
        "七猫": 10,
        "书旗": 9,
        "塔读": 8,
        "追书": 7,
        "QQ阅读": 6,
        "QQ浏览器": 5,
        "米读": 4,
        "得间": 3,
        "点众": 2,
        "百度": 1,
        "小米": 0,
        "宜搜": -1,
        "猫眼": -2,
        "酷我": -3,
        "酷匠": -4,
        "连城": -5,
        "菠萝包": -6,
        "晋江": -7,
        "话本": -7,
        "疯狂追书": -8,
        "梧桐": -8,
        "书耽": -8,
        "ZLibrary": -8,
        "西瓜免费小说": -9,
        "疯读": -10,
        "少年梦": -12,
        "STV": -11,
    }.get(str(平台 or ""), 0)


def _平台原始排序信号(项: dict[str, Any]) -> float:
    """RRF 融合各平台真实排名，同平台只取最佳位次，不把缺失位次当第一。"""
    排名 = 项.get("_source_ranks")
    if not isinstance(排名, dict):
        排名 = {str(项.get("platform") or ""): 项.get("_platform_rank")}
    return sum(
        1.0 / (60.0 + 位次 + 1.0)
        for 位次 in 排名.values()
        if type(位次) is int and 位次 >= 0
    )


def _书籍优劣键(项: dict[str, Any]) -> tuple:
    """跨平台同书择优：平台优先级 > 评分 > 热度参考 > 有效作者。"""
    作者 = 规范标题(项.get("author"))
    有效作者 = 1 if 作者 and 作者 not in {"未知", "unknown"} else 0
    return (
        _平台优先级值(项.get("platform")),
        _安全浮点(项.get("score")),
        _安全热度(项.get("heat")),
        有效作者,
    )


def 去重合并(结果列表: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """知乎章节按书号章号合并；畅听独立，其余按显示书名与作者合并。"""
    合并: list[dict[str, Any]] = []
    书名作者位置: dict[tuple[str, ...], int] = {}
    for 列表 in 结果列表:
        for 排名, 原项 in enumerate(列表):
            项 = dict(原项)
            平台 = str(项.get("platform") or "")
            标题 = 清理文本(项.get("title"))
            作者 = 规范标题(项.get("author"))
            if not 标题:
                continue
            if "heat" not in 项:
                项["heat"] = 0
            项["_source_platforms"] = [平台] if 平台 else []
            项["_source_count"] = max(1, len(项["_source_platforms"]))
            位次 = 项.get("_platform_rank")
            位次 = 位次 if type(位次) is int and 位次 >= 0 else 排名
            项["_platform_rank"] = 位次
            项["_source_ranks"] = {平台: 位次} if 平台 else {}
            单章身份 = _盐言单章去重身份(项)
            书名键 = (("盐言单章", *单章身份) if 单章身份 is not None
                      else (标题, 作者, "番茄畅听" if 平台 == "番茄畅听" else ""))
            if 书名键 in 书名作者位置:
                旧位 = 书名作者位置[书名键]
                旧项 = 合并[旧位]
                共识排名 = dict(旧项.get("_source_ranks") or {})
                if 平台:
                    共识排名[平台] = min(共识排名.get(平台, 位次), 位次)
                共识平台 = set(旧项.get("_source_platforms") or []) | set(
                    项.get("_source_platforms") or []
                )
                胜出项 = 项 if _书籍优劣键(项) > _书籍优劣键(旧项) else 旧项
                胜出项 = dict(胜出项)
                if (
                    胜出项.get("platform") == "番茄"
                    and 旧项.get("platform") == 项.get("platform")
                    and 旧项.get("book_id") == 项.get("book_id")
                    and "_番茄原词推荐" not in 胜出项
                ):
                    推荐 = 旧项.get("_番茄原词推荐") or 项.get("_番茄原词推荐")
                    if isinstance(推荐, dict) and 推荐.get("book_id") == 胜出项.get("book_id"):
                        # 同书后续页可能省略展示标记；不传给同名的另一书号或平台。
                        胜出项["_番茄原词推荐"] = dict(推荐)
                胜出项["_source_platforms"] = sorted(
                    平台名 for 平台名 in 共识平台 if 平台名
                )
                胜出项["_source_count"] = max(1, len(胜出项["_source_platforms"]))
                胜出项["_source_ranks"] = 共识排名
                合并[旧位] = 胜出项
                continue
            书名作者位置[书名键] = len(合并)
            合并.append(项)
    return 合并


async def 搜索得间(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 得间小说 is None:
        _标记找书平台失败()
        return []
    try:
        return await 得间小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(f"找书得间搜索失败：关键词={关键词}, 错误={exc}")
        return []


async def 搜索点众(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 点众小说 is None:
        _标记找书平台失败()
        return []
    try:
        return await 点众小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(f"找书点众搜索失败：关键词={关键词}, 错误={exc}")
        return []


async def 搜索塔读(关键词: str, *, 需要数量: int = 20) -> list[dict[str, Any]]:
    if 塔读小说 is None:
        _标记找书平台失败()
        return []
    try:
        return await 塔读小说.搜索小说(关键词, 需要数量=需要数量)
    except Exception as exc:
        _标记找书平台失败()
        logger.warning(f"找书塔读搜索失败：关键词={关键词}, 错误={exc}")
        return []


async def _限时搜索(
    平台: str,
    任务: Awaitable[list[Any]],
    超时秒数: float = 找书单平台超时秒数,
    *, 失败抛出: bool = False,
) -> list[Any]:
    """限制单个平台的等待时间，避免一个慢源拖住全部找书结果。"""
    try:
        结果 = await asyncio.wait_for(任务, timeout=max(1.0, float(超时秒数)))
        return 结果 if isinstance(结果, list) else []
    except _找书平台查询错误:
        if 失败抛出:
            raise
    except asyncio.TimeoutError:
        logger.debug(f"找书平台搜索超时：平台={平台}")
        if 失败抛出:
            raise _找书平台查询错误("search_timeout") from None
    except Exception as exc:
        logger.debug(f"找书平台搜索异常：平台={平台}, 错误={type(exc).__name__}")
        if 失败抛出:
            raise _找书平台查询错误("search_unavailable") from None
    return []


async def _聚合搜索未缓存(
    关键词: str,
    搜索类型: str = "auto",
    允许平台: Any = None,
    配置: Any = None,
    *,
    指定平台: str = "",
) -> tuple[list[dict[str, Any]], bool]:
    timeout = aiohttp.ClientTimeout(total=30, sock_connect=10, sock_read=20)
    关键词 = 清理搜索关键词(关键词)
    if not 关键词:
        return [], True
    组合查询 = _识别书名作者查询(关键词, 搜索类型)
    平台关键词 = 组合查询[0] if 组合查询 else 关键词
    匹配关键词 = 关键词
    async with aiohttp.ClientSession(timeout=timeout) as session, AsyncExitStack() as 资源:
        允许平台集合 = _规范化允许平台(允许平台)
        酷匠会话 = None
        if "酷匠" in 允许平台集合 and 酷匠小说 is not None:
            酷匠会话 = await 资源.enter_async_context(酷匠小说.创建酷匠HTTP会话(4))

        失败平台: set[str] = set()
        失败明细: dict[str, str] = {}
        请求诊断: dict[str, dict[str, Any]] = {}
        待完成阶段: set[str] = set()

        def 记录失败(平台: str, 阶段: str, 原因: str) -> None:
            失败平台.add(平台)
            失败明细[f"{平台}:{阶段}"] = 原因

        async def 平台搜索任务(
            平台: str,
            工厂: Callable[[], Awaitable[list[Any]]],
            日志平台: str | None = None,
            *, 补搜: bool = False, 补搜超时: float = 找书联想超时秒数,
            阶段: str = "", 补搜序号: int = 0,
        ) -> list[Any]:
            if 平台 not in 允许平台集合:
                return []
            状态: dict[str, bool] = {}
            当前阶段 = 阶段 or ("补搜" if 补搜 else "原查询")
            失败原因 = "platform_error"
            标记 = _找书平台调用状态.set(状态)
            try:
                结果 = await _限时搜索(
                    日志平台 or 平台, 工厂(),
                    超时秒数=补搜超时 if 补搜 else (
                        找书ZLibrary单独查询超时秒数
                        if 允许平台集合 == {"ZLibrary"} else 找书单平台超时秒数
                    ),
                    失败抛出=True,
                )
                if 状态.get("failed") and not 结果 and 允许平台集合 == {平台} and not 补搜:
                    raise _找书平台查询错误("search_unavailable")
                return 结果
            except _找书平台查询错误 as exc:
                状态["failed"] = True
                失败原因 = exc.reason
                if 平台 == "酷匠" and exc.diagnostics:
                    请求诊断[f"{平台}:{当前阶段}"] = {"term_index": 补搜序号, **exc.diagnostics}
                if 允许平台集合 == {平台} and not 补搜:
                    exc.diagnostics = {
                        **({"request_details": 请求诊断} if 请求诊断 else {}),
                        "failed_platforms": [平台],
                        "failures": {f"{平台}:{当前阶段}": 失败原因},
                    }
                    raise
                return []
            finally:
                if 状态.get("failed"):
                    记录失败(平台, 当前阶段, 失败原因)
                _找书平台调用状态.reset(标记)

        def 平台搜索工厂(
            词: str, 数量: int, 截止: float | None = None, *, 补搜: bool = False,
        ) -> tuple[tuple[str, Callable[[], Awaitable[list[Any]]]], ...]:
            return (
                ("番茄", lambda: 搜索番茄(
                    session, 词, 需要数量=数量, 原始关键词=匹配关键词, 搜索类型=搜索类型, 截止时间=截止,
                    最大页数=5 if 指定平台 and not 补搜 else 1, 保留全部=bool(指定平台),
                )),
                ("番茄畅听", lambda: 搜索番茄畅听(
                    session, 词, 需要数量=数量, 原始关键词=匹配关键词, 搜索类型=搜索类型,
                    # 获得名额后再算单词时限，给外层取消和结果汇总预留时间。
                    截止时间=(
                        min(截止, 循环.time() + 找书联想超时秒数) - 0.05
                        if 补搜 and 截止 is not None else 截止
                    ),
                    最大页数=5 if 指定平台 and not 补搜 else 1, 保留全部=bool(指定平台),
                )),
                ("七猫", lambda: 搜索七猫(session, 词, 需要数量=数量)),
                ("QQ阅读", lambda: 搜索QQ阅读(词, 需要数量=数量)),
                ("QQ浏览器", lambda: 搜索QQ浏览器(词, 需要数量=数量)),
                ("书旗", lambda: 搜索书旗(session, 词, 需要数量=数量)),
                ("追书", lambda: 搜索追书(session, 词, 需要数量=数量)),
                ("得间", lambda: 搜索得间(词, 需要数量=数量)),
                ("点众", lambda: 搜索点众(词, 需要数量=数量)),
                ("塔读", lambda: 搜索塔读(词, 需要数量=数量)),
                ("百度", lambda: 搜索百度(词, 需要数量=数量)),
                ("小米", lambda: 搜索小米(词, 需要数量=数量)),
                ("宜搜", lambda: 搜索宜搜(词, 需要数量=数量)),
                ("米读", lambda: 搜索米读(词, 需要数量=数量)),
                ("猫眼", lambda: 搜索猫眼(词, 需要数量=数量)),
                ("酷我", lambda: 搜索酷我(词, 需要数量=数量)),
                ("酷匠", lambda: 搜索酷匠(
                    词, 需要数量=数量, 会话=酷匠会话,
                    截止时间=截止 - 0.05 if 补搜 and 截止 is not None else 截止,
                )),
                ("连城", lambda: 搜索连城(词, 需要数量=数量)),
                ("西瓜免费小说", lambda: 搜索西瓜免费小说(词, 需要数量=数量)),
                ("菠萝包", lambda: 搜索菠萝包(词, 需要数量=数量)),
                ("晋江", lambda: 搜索晋江(词, 需要数量=数量)),
                ("话本", lambda: 搜索话本(词, 需要数量=数量)),
                ("疯狂追书", lambda: 搜索疯狂追书(词, 需要数量=数量)),
                ("梧桐", lambda: 搜索梧桐(词, 需要数量=数量)),
                ("起点", lambda: 搜索起点(词, 需要数量=数量, 配置=配置)),
                ("书耽", lambda: 搜索书耽(词, 需要数量=数量)),
                ("ZLibrary", lambda: 搜索ZLibrary(词, 需要数量=数量, 配置=配置)),
                ("疯读", lambda: 搜索疯读(词, 需要数量=数量)),
                ("少年梦", lambda: 搜索少年梦(词, 需要数量=数量, 配置=配置)),
                ("盐言", lambda: 搜索知乎(词, 需要数量=数量, 配置=配置, 截止时间=截止)),
                ("STV", lambda: 搜索STV(词, 需要数量=数量)),
            )

        async def 预检平台结果(
            平台: str, 结果: list[dict[str, Any]], 阶段: str, 截止: float,
            结果表: dict[str, list[dict[str, Any]]],
        ) -> None:
            结果 = [项 for 项 in 结果 if isinstance(项, dict)]
            for 排名, 项 in enumerate(结果):
                项.setdefault("_platform_rank", 排名)
            if not 结果 or 平台 not in {"番茄", "番茄畅听", "QQ阅读"}:
                结果表[平台] = 结果
                return
            状态: dict[str, bool] = {}
            标记 = _找书平台调用状态.set(状态)
            # 预留清理时间。即使外层先取消，番茄仍按本批已完成的单书状态汇总。
            截止 -= 0.05
            try:
                if 平台 in {"番茄", "番茄畅听"}:
                    状态表: dict[str, bool | None] = {}
                    try:
                        await _预检番茄候选(
                            结果, 匹配关键词, 状态表, 搜索类型=搜索类型, 截止=截止,
                            最大数量=5 if 阶段 == "补搜" else 番茄目录预检最大候选数,
                        )
                    finally:
                        结果表[平台] = 过滤无目录番茄搜索结果(结果, 状态表)
                else:
                    # QQ 阅读只提交完整验证了目录和免费章节的书籍。
                    候选 = 排序找书结果(结果, 匹配关键词, 搜索类型)
                    超时 = max(0, 截止 - asyncio.get_running_loop().time())
                    结果表[平台] = await 过滤章节单独付费QQ阅读搜索结果(候选, 超时=超时)
            except asyncio.TimeoutError:
                状态["timeout"] = True
            except Exception:
                状态["failed"] = True
            finally:
                if 状态.get("timeout"):
                    记录失败(平台, f"{阶段}预检", "precheck_timeout")
                elif 状态.get("failed"):
                    记录失败(平台, f"{阶段}预检", "precheck_error")
                _找书平台调用状态.reset(标记)

        async def 收集平台结果(
            任务表: dict[asyncio.Task[None], str], 平台阶段: dict[str, str],
            阶段: str, 超时: float,
        ) -> None:
            """等所有任务收尾后再读取结果表，避免丢失预检中已经取得的书目。"""
            if not 任务表:
                return
            try:
                已完成, 未完成 = await asyncio.wait(任务表, timeout=超时)
                for 任务 in 未完成:
                    平台 = 任务表[任务]
                    进度 = 平台阶段.get(平台, "queue")
                    待完成阶段.add(f"{阶段}:{平台}:{进度}")
                    if 进度 != "queue":
                        记录失败(平台, 阶段, f"{进度}_timeout")
                for 任务, 平台 in 任务表.items():
                    if 任务 not in 已完成:
                        continue
                    if 任务.cancelled():
                        记录失败(平台, 阶段, "task_cancelled")
                        continue
                    try:
                        任务.result()
                    except _找书平台查询错误:
                        # 平台搜索任务只在单平台原查询失败时抛出具体原因。
                        raise
                    except Exception:
                        记录失败(平台, 阶段, "task_error")
            finally:
                for 任务 in 任务表:
                    if not 任务.done():
                        任务.cancel()
                await asyncio.gather(*任务表, return_exceptions=True)

        原查询阶段: dict[str, str] = {}
        原查询结果: dict[str, list[dict[str, Any]]] = {}
        循环 = asyncio.get_running_loop()
        # 指定平台也要有截止时间：单路查询同样需要上限，否则只能等
        # aiohttp 的 30 秒总超时，用户会以为卡住。
        原查询截止 = 循环.time() + 找书单平台超时秒数

        async def 搜索并预检(平台: str, 工厂: Callable[[], Awaitable[list[Any]]]) -> None:
            原查询阶段[平台] = "search"
            结果 = await 平台搜索任务(平台, 工厂)
            原查询阶段[平台] = "precheck"
            await 预检平台结果(平台, 结果, "原查询", 原查询截止, 原查询结果)

        原查询任务 = {
            asyncio.create_task(搜索并预检(平台, 工厂)): 平台
            for 平台, 工厂 in 平台搜索工厂(
                平台关键词,
                找书指定平台候选数 if 指定平台 else 找书全平台单页候选数,
                原查询截止,
            )
            if 平台 in 允许平台集合
        }
        await 收集平台结果(
            原查询任务, 原查询阶段, "原查询",
            max(0, 原查询截止 - 循环.time()),
        )
        已完成平台 = sorted(原查询结果.keys() - 失败平台)
        # 结果表按完成时间写入，合并仍按平台提交顺序。
        结果集合 = [原查询结果[平台] for 平台 in 原查询任务.values() if 平台 in 原查询结果]
        合并 = 去重合并(结果集合)
        组合查询 = _识别书名作者查询(关键词, 搜索类型, 合并)
        if 组合查询:
            匹配关键词 = f"{组合查询[0]} 作者 {组合查询[1]}"
        初步结果 = 排序找书结果(
            合并, 匹配关键词, 搜索类型, 保留全部=bool(指定平台))
        # 已有可靠命中时只保留数字等价补搜，不再泛化为任意前后片段。
        已有强匹配 = any(int(项.get("_match_tier") or 0) >= 3 for 项 in 初步结果)
        待核组合 = None if 组合查询 or 已有强匹配 else _空格书名作者候选(关键词, 搜索类型)
        if 指定平台:
            # 指定平台只允许一次定向书名补搜，保留首轮平台返回的全部候选。
            补搜词 = [待核组合[0]] if 待核组合 else []
        else:
            补搜词 = [
                词 for 词 in 生成找书容错查询(匹配关键词, 搜索类型, 候选=合并)
                if 词.casefold() != 平台关键词.casefold()
            ]
        补搜截止时间 = asyncio.get_running_loop().time() + 找书容错补搜预算秒数
        补搜超时 = False
        联想词: list[str] = []
        if (
            not 指定平台 and not 已有强匹配 and 组合查询 is None
            and 搜索类型 != "author"
            and len(补搜词) < 找书容错补搜上限
            and "书旗" in 允许平台集合 and "书旗" not in 失败平台
        ):
            联想预算 = 找书容错补搜预算秒数 / 3 if 补搜词 else 找书容错补搜预算秒数
            (联想结果,) = await asyncio.gather(
                平台搜索任务(
                    "书旗", lambda: 搜索书旗联想(session, 关键词), "书旗联想",
                    补搜=True, 补搜超时=min(找书联想超时秒数, 联想预算),
                    阶段="联想",
                ),
                return_exceptions=True,
            )
            if isinstance(联想结果, BaseException):
                原因 = "task_cancelled" if isinstance(联想结果, asyncio.CancelledError) else "task_error"
                记录失败("书旗", "联想", 原因)
            else:
                联想词 = 联想结果
        已查词 = {关键词.casefold(), 平台关键词.casefold(), *(词.casefold() for 词 in 补搜词)}
        for 词 in 联想词:
            词 = 清理搜索关键词(词)
            if 词 and 词.casefold() not in 已查词 and len(补搜词) < 找书容错补搜上限:
                已查词.add(词.casefold())
                补搜词.append(词)
        if 补搜词:
            补搜并发 = asyncio.Semaphore(找书容错补搜并发数)
            平台阶段: dict[str, str] = {}
            按词结果: list[dict[str, list[dict[str, Any]]]] = [{} for _ in 补搜词]
            补搜工厂 = [dict(平台搜索工厂(词, 10, 补搜截止时间, 补搜=True)) for 词 in 补搜词]
            平台顺序 = tuple(补搜工厂[0])
            作者命中词序 = 0 if 搜索类型 == "author" and 已有强匹配 else len(补搜词)

            async def 补搜平台(平台: str) -> None:
                nonlocal 作者命中词序
                for 词序, 工厂表 in enumerate(补搜工厂):
                    if 平台 in 失败平台 or 词序 > 作者命中词序:
                        break
                    平台阶段[平台] = "queue"
                    async with 补搜并发:
                        剩余时间 = 补搜截止时间 - 循环.time()
                        if 平台 in {"番茄畅听", "酷匠"} and 剩余时间 < 1.0:
                            logger.debug("找书%s补搜预算不足，跳过本次补搜：剩余秒数=%.1f", 平台, 剩余时间)
                            break
                        if 剩余时间 <= 0:
                            待完成阶段.add(f"补搜:{平台}:queue")
                            break
                        # 盐言通道至少间隔三秒，预算不足时必然超时；不发起、不计失败，
                        # 也不标记为待完成，避免已成功的原查询被误判不完整而无法缓存。
                        if 平台 == "盐言" and 剩余时间 < 找书盐言最小补搜预算秒数:
                            平台阶段[平台] = "queue"
                            logger.debug(
                                "找书盐言补搜预算不足，跳过本次补搜：剩余秒数=%.1f", 剩余时间)
                            break
                        平台阶段[平台] = "search"
                        结果 = await 平台搜索任务(
                            平台, 工厂表[平台], f"{平台}补搜", 补搜=True,
                            # 酷匠单次请求已限制为 5 秒。退避和重试可使用整轮剩余时间。
                            补搜超时=剩余时间 if 平台 == "酷匠" else min(找书联想超时秒数, 剩余时间),
                            补搜序号=词序 + 1,
                        )
                    if 待核组合 and 补搜词[词序] == 待核组合[0]:
                        # 裸书名召回的同名书先核验作者，再占用目录预检预算。
                        结果 = [
                            项 for 项 in 结果 if isinstance(项, dict)
                            and _评估找书项(项, 关键词, 组合=待核组合)["combined"]["tier"] >= 2
                        ]
                    if 结果 and 平台 in {"番茄", "番茄畅听", "QQ阅读"}:
                        # 预检重新排队，让已排队的其他平台先获得搜索名额。
                        平台阶段[平台] = "precheck_queue"
                        try:
                            async with 补搜并发:
                                平台阶段[平台] = "precheck"
                                await 预检平台结果(平台, 结果, "补搜", 补搜截止时间, 按词结果[词序])
                        finally:
                            # 未获名额时仍应用已有的目录结论，不能把原查询剔除的书带回来。
                            if 平台阶段[平台] == "precheck_queue" and 平台 in {"番茄", "番茄畅听"}:
                                按词结果[词序][平台] = 过滤无目录番茄搜索结果(结果, {})
                        结果 = 按词结果[词序].get(平台, [])
                    else:
                        按词结果[词序][平台] = 结果
                    if 搜索类型 == "author" and any(
                        int(项.get("_match_tier") or 0) >= 5
                        for 项 in 排序找书结果(结果, 匹配关键词, 搜索类型)
                    ):
                        作者命中词序 = min(作者命中词序, 词序)
                        break

            任务表 = {
                asyncio.create_task(补搜平台(平台)): 平台
                for 平台 in 平台顺序
                if 平台 in 允许平台集合 and 平台 not in 失败平台
            }
            待完成数 = len(待完成阶段)
            await 收集平台结果(
                任务表, 平台阶段, "补搜", max(0.0, 补搜截止时间 - 循环.time()),
            )
            补搜超时 = len(待完成阶段) > 待完成数
            # 保留词序、平台提交顺序及已完成的单次结果，不依赖完成先后。
            for 词序, 当前词结果 in enumerate(按词结果):
                if 词序 > 作者命中词序:
                    break
                结果集合.extend(当前词结果[平台] for 平台 in 平台顺序 if 平台 in 当前词结果)
            合并 = 去重合并(结果集合)
        组合查询 = _识别书名作者查询(关键词, 搜索类型, 合并)
        if 组合查询:
            匹配关键词 = f"{组合查询[0]} 作者 {组合查询[1]}"
        最终结果 = 排序找书结果(
            合并, 匹配关键词, 搜索类型, 保留全部=bool(指定平台))
        查询完整 = not (失败平台 or 待完成阶段 or 补搜超时)
        if not 最终结果 and not 查询完整:
            raise _找书平台查询错误("search_incomplete", diagnostics={
                "completed_primary_platforms": 已完成平台,
                "failed_platforms": sorted(失败平台),
                "failures": dict(sorted(失败明细.items())),
                **({"request_details": 请求诊断} if 请求诊断 else {}),
                "supplement_timeout": 补搜超时,
                "pending_stages": sorted(待完成阶段),
                "candidate_count": len(合并),
                "matched_count": len(最终结果),
            })
        return 最终结果, 查询完整


async def 聚合搜索(
    关键词: str,
    搜索类型: str = "auto",
    允许平台: Any = None,
    配置: Any = None,
    *,
    指定平台: str = "",
) -> list[dict[str, Any]]:
    """搜索结果短缓存，避免重复查询反复等待所有平台响应。"""
    关键词 = 清理搜索关键词(关键词)
    if not 关键词:
        return []
    缓存键 = (规范标题(关键词), str(搜索类型 or "auto"))
    if not 缓存键[0]:
        return []
    允许平台集合 = _规范化允许平台(允许平台)
    if 指定平台:
        允许平台集合 = 允许平台集合 & {指定平台}
    书耽账号 = (
        书耽小说.书耽搜索账号标识(配置)
        if "书耽" in 允许平台集合 and 书耽小说 is not None else None
    )
    if 书耽账号 is None and 指定平台 != "书耽":
        允许平台集合 = 允许平台集合 - {"书耽"}
    if not 允许平台集合:
        return []
    缓存键 = (
        缓存键[0], 缓存键[1], tuple(sorted(允许平台集合)),
        tuple(_拆分查询词(关键词)), "search-v52-fanqie-non-text", 书耽账号,
        指定平台,
    )

    现在 = time.monotonic()
    缓存 = 找书结果缓存.get(缓存键)
    if 缓存 is not None:
        缓存时间, 缓存结果 = 缓存
        if 现在 - 缓存时间 < 找书结果缓存秒数:
            return _过滤不可用平台结果([dict(项) for 项 in 缓存结果], 允许平台集合)
        找书结果缓存.pop(缓存键, None)

    当前循环 = asyncio.get_running_loop()
    进行中任务 = 找书进行中任务.get(缓存键)
    任务循环 = getattr(进行中任务, "get_loop", lambda: None)() if 进行中任务 else None
    if (
        进行中任务 is not None
        and not 进行中任务.done()
        and 任务循环 is 当前循环
    ):
        结果 = await asyncio.shield(进行中任务)
        return _过滤不可用平台结果([dict(项) for 项 in 结果], 允许平台集合)
    if 进行中任务 is not None:
        找书进行中任务.pop(缓存键, None)

    async def _执行并缓存() -> list[dict[str, Any]]:
        try:
            结果, 查询完整 = await _聚合搜索未缓存(
                关键词,
                搜索类型,
                允许平台=允许平台集合,
                配置=配置,
                指定平台=指定平台,
            )
            结果 = _过滤不可用平台结果(结果, 允许平台集合)
            副本 = [dict(项) for 项 in 结果]
            if 查询完整:
                找书结果缓存[缓存键] = (time.monotonic(), 副本)
                while len(找书结果缓存) > 找书结果缓存上限:
                    最旧键 = min(找书结果缓存, key=lambda key: 找书结果缓存[key][0])
                    找书结果缓存.pop(最旧键, None)
            return 副本
        finally:
            当前任务 = asyncio.current_task()
            if 找书进行中任务.get(缓存键) is 当前任务:
                找书进行中任务.pop(缓存键, None)

    进行中任务 = 当前循环.create_task(_执行并缓存(), name="找书聚合搜索")
    找书进行中任务[缓存键] = 进行中任务
    结果 = await asyncio.shield(进行中任务)
    return _过滤不可用平台结果([dict(项) for 项 in 结果], 允许平台集合)


def _获取找书分页(会话: dict[str, Any]) -> tuple[list[dict[str, Any] | None], int, int]:
    结果: list[dict[str, Any] | None] = 会话["results"]
    总页 = max(1, (len(结果) + 每页数量 - 1) // 每页数量)
    页码 = min(总页, max(1, int(会话.get("page") or 1)))
    会话["page"] = 页码
    起始 = (页码 - 1) * 每页数量
    return 结果[起始 : 起始 + 每页数量], 页码, 总页


async def _补全本页番茄状态(会话: dict[str, Any]) -> None:
    """本页状态或字数缺失时补查同书及官方原著关联，超时保留已有结果。"""
    if 番茄小说 is None:
        return
    当前页, _, _ = _获取找书分页(会话)
    待补项 = [
        项 for 项 in 当前页
        if 项 and 项["platform"] in {"番茄", "番茄畅听"}
        and (
            项.get("status") == "未知" or 项.get("_番茄末章待核验")
            or not 项.get("word_count")
        )
        and not 项.get("_番茄详情已核验")
    ]
    if not 待补项:
        return

    async def 补查(客户端: Any, 项: dict[str, Any]) -> None:
        书号 = str(项["book_id"])
        try:
            详情 = await 番茄小说.异步获取番茄书籍详情(客户端, 书号)
        except Exception as exc:
            logger.debug("找书番茄状态补查失败：错误类型=%s", type(exc).__name__)
            return
        同书 = 番茄小说.标准化番茄书籍比对文本
        if (
            str(详情.get("book_id") or "") != 书号
            or 同书(清理文本(详情.get("book_name") or 详情.get("title"))) != 同书(项.get("title"))
            or 同书(清理文本(详情.get("author") or 详情.get("author_name"))) != 同书(项.get("author"))
        ):
            return

        状态 = 规范化找书状态(详情, platform="番茄")
        if 状态 != "未知":
            项["status"] = 状态
        # 先保留已取得的状态，目录或原著补查超时不丢失当前页结果。
        补查完成 = True
        if 状态 == "未知" or (
            not 番茄小说.提取有效番茄字数(
                详情.get("word_number"), 详情.get("word_count"), 详情.get("words"),
            ) and not 项.get("word_count")
        ):
            详情 = await 番茄小说.异步补全番茄书籍展示元数据(客户端, 书号, 详情)
            补查完成 = 详情.get("_番茄展示补查完成") is True
            状态 = 规范化找书状态(详情, platform="番茄")
            if 状态 != "未知":
                项["status"] = 状态
        if not 项.get("word_count"):
            项["word_count"] = 番茄小说.提取有效番茄字数(
                详情.get("word_number"), 详情.get("word_count"), 详情.get("words"),
            )
        项["_番茄详情已核验"] = 补查完成

    try:
        async with asyncio.timeout(2.5):
            async with 番茄小说.创建番茄正文HTTP客户端(len(待补项)) as 客户端:
                await asyncio.gather(*(补查(客户端, 项) for 项 in 待补项))
    except Exception as exc:
        logger.debug("找书番茄状态补查提前结束：错误类型=%s", type(exc).__name__)


async def _补全本页米读状态(会话: dict[str, Any]) -> None:
    """只补当前页同一本米读书的真实详情，不为搜索候选拉取目录。"""
    if 米读小说 is None:
        return
    当前页, _, _ = _获取找书分页(会话)
    待补项 = [
        项 for 项 in 当前页
        if 项 and 项["platform"] == "米读"
        and 规范化找书状态(项, platform="米读") == "未知"
        and not 项.get("_米读详情已核验")
    ]
    if not 待补项:
        return
    信号量 = asyncio.Semaphore(4)

    async def 补查(客户端: Any, 项: dict[str, Any]) -> None:
        try:
            async with 信号量:
                详情 = await 米读小说.获取米读元数据(客户端, str(项["book_id"]))
        except Exception as exc:
            logger.debug("找书米读状态补查失败：错误类型=%s", type(exc).__name__)
            return
        if (
            str(详情.get("book_id") or "") != str(项["book_id"])
            or 规范标题(详情.get("title")) != 规范标题(项.get("title"))
            or 规范标题(详情.get("author")) != 规范标题(项.get("author"))
        ):
            return
        状态 = 规范化找书状态(详情, platform="米读")
        if 状态 != "未知":
            项["status"] = 状态
            项["_米读详情已核验"] = True
        if not 项.get("word_count"):
            项["word_count"] = _安全整数热度(详情.get("word_count"))

    try:
        async with asyncio.timeout(2.5):
            async with 米读小说.创建米读HTTP会话(4) as 客户端:
                await asyncio.gather(*(补查(客户端, 项) for 项 in 待补项))
    except Exception as exc:
        logger.debug("找书米读状态补查提前结束：错误类型=%s", type(exc).__name__)


async def _补全本页平台状态(会话: dict[str, Any]) -> None:
    """限时补全当前页同书详情，只读取百度、小米及酷匠元数据。"""
    接口表 = {
        "百度": (百度小说, "创建百度HTTP会话", "获取百度详情"),
        "小米": (小米小说, "创建小米HTTP会话", "获取小米详情"),
        "酷匠": (酷匠小说, "创建酷匠HTTP会话", "获取酷匠元数据"),
    }
    当前页, _, _ = _获取找书分页(会话)
    分组: dict[str, list[dict[str, Any]]] = {}
    for 项 in 当前页:
        if not 项 or 项.get("platform") not in 接口表:
            continue
        平台 = 项["platform"]
        if (
            接口表[平台][0] is not None
            and 规范化找书状态(项, platform=平台) == "未知"
            and not 项.get("_平台详情已核验")
        ):
            分组.setdefault(平台, []).append(项)
    if not 分组:
        return
    信号量 = asyncio.Semaphore(4)

    async def 补查(客户端: Any, 平台: str, 查询: Any, 项: dict[str, Any]) -> None:
        书号 = str(项["book_id"])
        try:
            async with 信号量:
                详情 = await 查询(客户端, f"dushu:{书号}" if 平台 == "小米" else 书号)
        except Exception as exc:
            logger.debug("找书平台状态补查失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)
            return
        if (
            not isinstance(详情, dict)
            or str(详情.get("doc_id" if 平台 == "百度" else "book_id") or "") != 书号
            or 规范标题(详情.get("title")) != 规范标题(项.get("title"))
            or 规范标题(详情.get("author")) != 规范标题(项.get("author"))
        ):
            return
        状态 = 规范化找书状态(详情, platform=平台)
        if 状态 != "未知":
            项["status"] = 状态
            项["_平台详情已核验"] = True
        if not 项.get("word_count"):
            项["word_count"] = _安全整数热度(详情.get("word_count"))

    async def 补查平台(平台: str, 项目: list[dict[str, Any]]) -> None:
        模块, 会话函数, 查询函数 = 接口表[平台]
        try:
            async with getattr(模块, 会话函数)(4) as 客户端:
                await asyncio.gather(*(补查(客户端, 平台, getattr(模块, 查询函数), 项) for 项 in 项目))
        except Exception as exc:
            logger.debug("找书平台状态会话失败：平台=%s, 错误类型=%s", 平台, type(exc).__name__)

    try:
        async with asyncio.timeout(2.5):
            await asyncio.gather(*(补查平台(平台, 项目) for 平台, 项目 in 分组.items()))
    except Exception as exc:
        logger.debug("找书平台状态补查提前结束：错误类型=%s", type(exc).__name__)


async def _补全本页知乎资料(会话: dict[str, Any]) -> None:
    """只补当前页同章作者与合集明确状态，不读取目录或正文。"""
    if 知乎小说 is None:
        return
    当前页, _, _ = _获取找书分页(会话)
    待补项 = [
        项 for 项 in 当前页
        if 项 and _盐言单章去重身份(项) is not None
        and not 项.get("_知乎合集资料已核验")
        and (
            规范标题(项.get("author")) in 无效作者名称
            or 规范化找书状态(项, platform="盐言") == "未知"
        )
    ]
    if not 待补项:
        return
    创建会话 = getattr(知乎小说, "创建知乎找书展示HTTP会话", None)
    获取资料 = getattr(知乎小说, "获取知乎找书展示资料", None)
    if not callable(创建会话) or not callable(获取资料):
        return
    信号量 = asyncio.Semaphore(4)
    任务: list[asyncio.Task[None]] = []

    async def 补查(客户端: Any, 项: dict[str, Any]) -> None:
        身份 = _盐言单章去重身份(项)
        if 身份 is None:
            return
        书号, 章号 = 身份
        try:
            async with 信号量:
                资料 = await 获取资料(客户端, 书号, 章号)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("找书知乎合集资料补查失败：错误类型=%s", type(exc).__name__)
            return
        # 迟到结果不得回填已替换的书目或另一本书。
        if (
            not isinstance(资料, dict)
            or 资料.get("book_id") != 书号 or 资料.get("section_id") != 章号
            or _盐言单章去重身份(项) != 身份
        ):
            return
        if 规范标题(项.get("author")) in 无效作者名称:
            作者 = 清理文本(资料.get("author")) if type(资料.get("author")) is str else ""
            if 规范标题(作者) not in 无效作者名称:
                项["author"] = 作者
        if 规范化找书状态(项, platform="盐言") == "未知":
            状态 = 规范化找书状态(资料, platform="盐言")
            if 状态 != "未知":
                项["status"] = 状态
        项["_知乎合集资料已核验"] = True

    try:
        async with asyncio.timeout(2.5):
            async with 创建会话(4) as 客户端:
                任务 = [asyncio.create_task(补查(客户端, 项)) for 项 in 待补项]
                await asyncio.gather(*任务)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.debug("找书知乎合集资料补查提前结束：错误类型=%s", type(exc).__name__)
    finally:
        for 子任务 in 任务:
            if not 子任务.done():
                子任务.cancel()
        if 任务:
            await asyncio.gather(*任务, return_exceptions=True)


def _找书展示字段(项: dict[str, Any]) -> tuple[str, str, str, str]:
    书名 = 清理文本(项.get("title") or "未知") or "未知"
    作者 = 清理文本(项.get("author") or "未知") or "未知"
    平台 = 清理文本(项.get("platform") or "未知") or "未知"
    状态 = 规范化找书状态(项, platform=平台)
    平台 = _找书平台显示名(平台)
    if 平台 == "番茄畅听":
        平台 = "番茄小说"
    if 平台 == "STV":
        平台 = STV小说.获取STV书源名称(项.get("book_id")) if STV小说 is not None else "未知书源"
    if 平台 == "番茄" and 项.get("_match_type") == "official_suggestion":
        书名 += "（猜你想找）"
    return 书名, 作者, 平台, 状态


找书书目分隔线 = "──────────"


def 格式化找书结果(会话: dict[str, Any]) -> str:
    当前页, 页码, 总页 = _获取找书分页(会话)
    平台 = _找书平台显示名(清理文本(会话.get("requested_platform") or ""))
    关键词 = 清理搜索关键词(会话.get("keyword"))
    if not 当前页:
        return _格式化找书空结果(关键词, 平台)
    行: list[str] = [f"{平台}找书结果 · {页码}/{总页}"]
    if 关键词:
        行.append(f"关键词：{关键词}")
    行.append("")
    起始编号 = (页码 - 1) * 每页数量 + 1
    for 序号, 项 in enumerate(当前页, start=起始编号):
        if 序号 > 起始编号:
            行.extend([找书书目分隔线, ""])
        if 项 is None:
            行.extend(["暂不可用", ""])
            continue
        书名, 作者, 来源, 状态 = _找书展示字段(项)
        行.extend([f"书名：{书名}", f"作者：{作者} · {来源} · {状态}", ""])
    翻页 = (["上一页"] if 页码 > 1 else []) + (["下一页"] if 页码 < 总页 else [])
    if 翻页:
        行.append("  ".join(翻页))
    行.append("直接发送编号下载")
    return "\n".join(行)


def 格式化找书结果MD(会话: dict[str, Any]) -> str:
    """每本两行，书名、作者、平台和状态均可点选同一本书。"""
    当前页, 页码, 总页 = _获取找书分页(会话)
    平台 = _找书平台显示名(清理文本(会话.get("requested_platform") or ""))
    关键词 = 清理搜索关键词(会话.get("keyword"))
    if not 当前页:
        return _格式化找书空结果(关键词, 平台)
    行: list[str] = [f"**{平台}找书结果 · {页码}/{总页}**"]
    if 关键词:
        行.extend(["", f"关键词：{关键词}"])
    行.append("")
    起始编号 = (页码 - 1) * 每页数量 + 1
    for 序号, 项 in enumerate(当前页, start=起始编号):
        if 序号 > 起始编号:
            行.extend([找书书目分隔线, ""])
        if 项 is None:
            行.extend(["暂不可用", ""])
            continue
        书名, 作者, 来源, 状态 = _找书展示字段(项)
        指令 = f"选{序号}"
        行.extend([
            f"书名：{生成小说文字指令(指令, 书名)}",
            f"作者：{生成小说文字指令(指令, f'{作者} · {来源} · {状态}')}",
            "",
        ])
    行.append("直接发送编号，或点击书名、作者后发送")
    return "\n".join(行)


def _找书超限分段(正文: str) -> tuple[str, str] | None:
    """仅在本页生成的书目分隔线处断开，保留原编码、占位和跨页选书指令。"""
    分隔 = f"\n\n{找书书目分隔线}\n\n"
    候选 = ((正文[:匹配.start()], 正文[匹配.end():]) for 匹配 in re.finditer(re.escape(分隔), 正文))
    return min(候选, key=lambda 两段: max(len(段.encode("utf-8")) for 段 in 两段), default=None)


def 生成找书翻页键盘(
    会话: dict[str, Any], 用户标识: str, *, 私聊: bool = False,
) -> dict[str, Any] | None:
    当前页, 页码, 总页 = _获取找书分页(会话)
    if not 当前页 or 总页 <= 1 or not 用户标识:
        return None
    from 功能文件.管理功能.基础功能.基础指令.帮助功能 import 帮助命令回调前缀

    方向 = ([('search_prev', '上一页')] if 页码 > 1 else []) + (
        [('search_next', '下一页')] if 页码 < 总页 else []
    )
    return {"rows": [{"buttons": [
        {
            "id": 编号,
            "render_data": {"label": 标签, "visited_label": 标签, "style": 1},
            "action": {
                "type": 1,
                "permission": {"type": 2} if 私聊 else {"type": 0, "specify_user_ids": [用户标识]},
                "data": f"{帮助命令回调前缀}{标签}",
                "unsupport_tips": f"请发送{标签}",
            },
        }
        for 编号, 标签 in 方向
    ]}]}


选书命令正则 = re.compile(
    r"(?:(选)\s*)?([1-9][0-9]{0,3}|[零〇一二两三四五六七八九十百千]{1,8})"
)


async def 获取找书下载回复流(
    event: Any, 命令文本: str, 配置: Any = None
) -> AsyncIterator[Any] | str | None:
    """用当前用户的整份结果解析编号，再调用对应平台的下载流程。"""
    匹配 = 选书命令正则.fullmatch(str(命令文本 or "").strip())
    if 匹配 is None:
        return None
    显式选书, 编号文本 = 匹配.groups()
    if not 显式选书 and not 编号文本.isascii():
        return None
    if not 编号文本.isascii():
        编号文本 = re.sub(r".+", _中文数字转阿拉伯, 编号文本)
        if not 编号文本.isascii():
            return None
    清理过期会话()
    会话键 = 获取找书会话键(event)
    会话 = 找书会话.get(会话键)
    if not 会话:
        return None
    序号 = int(编号文本)
    if not 1 <= 序号 <= len(会话["results"]):
        return "没有这个书目编号" if 显式选书 else None
    会话["ts"] = time.monotonic()
    选中 = 会话["results"][序号 - 1]
    if not isinstance(选中, dict) or 选中.get("platform") not in 找书指定平台:
        return "该书目已不可用，请重新找书" if 显式选书 else None
    平台 = str(选中.get("platform") or "")
    可下载 = await 小说功能开关.异步当前事件可使用小说功能(event, _找书平台开关键(平台), 配置)
    if 找书会话.get(会话键) is not 会话:
        return None
    if not 可下载:
        return 小说功能开关.获取小说功能关闭回复(平台, 配置)
    链接 = str(选中.get("url") or "")
    书籍编号 = str(选中.get("book_id") or "").strip()
    标题 = 选中.get("title") or ""
    logger.info(f"找书选择下载：平台={平台}, 书名={标题}, 书籍编号={书籍编号}")
    if 平台 in {"番茄", "番茄畅听"} and 番茄小说 is not None:
        # 找书结果只在内部把已校验的书籍 ID 交给下载器，不开放裸 ID 消息入口。
        if not re.fullmatch(r"\d{15,25}", 书籍编号):
            return "下载失败 请重试"
        return 番茄小说.生成番茄下载回复流(
            event,
            书籍编号,
            配置,
            找书候选=选中,
        )
    if 平台 == "疯狂追书" and 疯狂追书小说 is not None:
        if not 疯狂追书小说.提取疯狂追书书籍编号(书籍编号):
            return "下载失败 请重试"
        return 疯狂追书小说.生成疯狂追书下载回复流(event, 书籍编号, 配置)
    if 平台 == "梧桐" and 梧桐小说 is not None:
        if not 梧桐小说.提取梧桐书籍编号(书籍编号):
            return "下载失败 请重试"
        return 梧桐小说.生成梧桐下载回复流(event, 书籍编号, 配置)
    if 平台 == "起点" and 起点小说 is not None:
        if not re.fullmatch(r"[1-9][0-9]{4,11}", 书籍编号):
            return "下载失败 请重试"
        return 起点小说.生成起点下载回复流(event, 书籍编号, 配置)
    if 平台 == "书耽" and 书耽小说 is not None:
        来源 = 书耽小说.书耽来源(书籍编号)
        if not 来源:
            return "下载失败 请重试"
        return 书耽小说.生成书耽下载回复流(event, 来源, 配置)
    if 平台 == "少年梦" and 少年梦小说 is not None:
        if not 少年梦小说.提取少年梦书籍编号(书籍编号):
            return "下载失败 请重试"
        return 少年梦小说.生成少年梦下载回复流(event, 书籍编号, 配置)
    if not 链接:
        return "下载失败 请重试"
    if 平台 == "七猫" and 七猫小说 is not None:
        return 七猫小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "书旗" and 书旗小说 is not None:
        return 书旗小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "追书" and 追书小说 is not None:
        return 追书小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "盐言" and 知乎小说 is not None:
        return 知乎小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "QQ阅读" and QQ阅读小说 is not None:
        return QQ阅读小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "QQ浏览器" and QQ浏览器小说 is not None:
        return QQ浏览器小说.生成QQ浏览器下载回复流(event, 链接, 配置)
    if 平台 == "得间" and 得间小说 is not None:
        return 得间小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "点众" and 点众小说 is not None:
        return 点众小说.生成下载回复流(event, 链接, 配置)
    if 平台 == "塔读" and 塔读小说 is not None:
        return 塔读小说.生成塔读下载回复流(event, 链接, 配置)
    if 平台 == "百度" and 百度小说 is not None:
        return 百度小说.生成百度下载回复流(event, 链接, 配置)
    if 平台 == "小米" and 小米小说 is not None:
        return 小米小说.生成小米下载回复流(event, 链接, 配置)
    if 平台 == "宜搜" and 宜搜小说 is not None:
        return 宜搜小说.生成宜搜下载回复流(event, 链接, 配置)
    if 平台 == "米读" and 米读小说 is not None:
        return 米读小说.生成米读下载回复流(event, 链接, 配置)
    if 平台 == "猫眼" and 猫眼小说 is not None:
        return 猫眼小说.生成猫眼下载回复流(event, 链接, 配置)
    if 平台 == "酷我" and 酷我小说 is not None:
        return 酷我小说.生成酷我下载回复流(event, 链接, 配置)
    if 平台 == "酷匠" and 酷匠小说 is not None:
        return 酷匠小说.生成酷匠下载回复流(event, 链接, 配置)
    if 平台 == "连城" and 连城小说 is not None:
        return 连城小说.生成连城下载回复流(event, 链接, 配置)
    if 平台 == "西瓜免费小说" and 西瓜免费小说 is not None:
        return 西瓜免费小说.生成西瓜下载回复流(event, 链接, 配置)
    if 平台 == "疯读" and 疯读小说 is not None:
        return 疯读小说.生成疯读下载回复流(event, 链接, 配置)
    if 平台 == "STV" and STV小说 is not None:
        return STV小说.生成STV下载回复流(event, 链接, 配置)
    if 平台 == "菠萝包" and 菠萝包小说 is not None:
        return 菠萝包小说.生成菠萝包下载回复流(event, 链接, 配置)
    if 平台 == "晋江" and 晋江小说 is not None:
        return 晋江小说.生成晋江下载回复流(event, 链接, 配置)
    if 平台 == "话本" and 话本小说 is not None:
        return 话本小说.获取话本小说回复流(event, 链接, 配置)
    if 平台 == "ZLibrary" and ZLibrary小说 is not None:
        if not 链接:
            return "下载失败 请重试"
        return ZLibrary小说.生成ZLibrary下载回复流(event, 链接, 配置)
    return "下载失败 请重试"


async def _开始找书(
    event: Any,
    会话键: str,
    查询: dict[str, str],
    配置: Any,
    发送等待提示: Callable[[str], Awaitable[Any]] | None,
) -> dict[str, Any] | str | None:
    找书会话.pop(会话键, None)
    查询标记 = object()
    正在处理的找书[会话键] = 查询标记
    指定平台 = 查询.get("platform", "")
    关键词 = 查询["keyword"]
    搜索类型 = 查询["type"]
    try:
        总开关开启 = await 小说功能开关.异步小说总开关是否开启(配置)
        if 正在处理的找书.get(会话键) is not 查询标记:
            return None
        if not 总开关开启:
            return 小说功能开关.获取小说功能关闭回复("", 配置)

        允许平台 = _按开关展开找书平台(
            await 小说功能开关.异步获取当前事件可用小说平台(event, 配置)
        )
        if 正在处理的找书.get(会话键) is not 查询标记:
            return None
        if 指定平台:
            if 指定平台 not in 允许平台:
                return 小说功能开关.获取小说功能关闭回复(指定平台, 配置)
            允许平台 = 允许平台 & {指定平台}
        if 发送等待提示 is not None:
            await 发送等待提示(_格式化找书等待提示(查询))
            if 正在处理的找书.get(会话键) is not 查询标记:
                return None
        try:
            结果 = _过滤不可用平台结果(
                await 聚合搜索(
                    关键词, 搜索类型, 允许平台=允许平台, 配置=配置, 指定平台=指定平台,
                ),
                允许平台,
            )
        except Exception as exc:
            原因 = exc.reason if isinstance(exc, _找书平台查询错误) else "unexpected_error"
            诊断 = _找书异常诊断(exc)
            部分平台无匹配 = (
                原因 == "search_incomplete" and not 指定平台
                and bool(诊断.get("completed_primary_platforms"))
            )
            失败平台 = 诊断.get("failed_platforms", ())
            失败名单 = "、".join(_找书平台显示名(平台) for 平台 in 找书指定平台 if 平台 in 失败平台)
            if 失败名单:
                记录日志 = logger.info if 部分平台无匹配 else logger.warning
                记录日志("找书未返回结果：失败平台=%s", 失败名单)
            elif 原因 != "search_incomplete":
                logger.warning("找书查询异常：category=%s, 错误类型=%s", 原因, type(exc).__name__)
            logger.debug(
                "找书查询诊断：category=%s, 错误类型=%s, diagnostics=%s",
                原因, type(exc).__name__, json.dumps(诊断, ensure_ascii=False, sort_keys=True),
            )
            if 正在处理的找书.get(会话键) is not 查询标记:
                return None
            if 部分平台无匹配:
                return _格式化找书空结果(关键词)
            return f"{_找书平台显示名(指定平台)}搜索失败，请稍后再试"
        if 正在处理的找书.get(会话键) is not 查询标记:
            return None
        logger.info(
            f"找书搜索完成：关键词={关键词}, 类型={搜索类型}, "
            f"平台={指定平台 or '全部可用平台'}, 总数={len(结果)}, 会话={会话键}"
        )
        if not 结果:
            return _格式化找书空结果(关键词, _找书平台显示名(指定平台))
        会话 = {
            "keyword": 关键词,
            "requested_platform": 指定平台,
            "results": 结果,
            "page": 1,
            "ts": time.monotonic(),
        }
        找书会话[会话键] = 会话
        return 会话
    finally:
        if 正在处理的找书.get(会话键) is 查询标记:
            正在处理的找书.pop(会话键, None)


async def _翻阅找书结果(
    event: Any, 会话键: str, 文本: str, 配置: Any,
) -> dict[str, Any] | str | None:
    会话 = 找书会话.get(会话键)
    if not 会话:
        return None
    会话["ts"] = time.monotonic()
    总开关开启 = await 小说功能开关.异步小说总开关是否开启(配置)
    if 找书会话.get(会话键) is not 会话:
        return None
    if not 总开关开启:
        return 小说功能开关.获取小说功能关闭回复("", 配置)
    允许平台 = _按开关展开找书平台(
        await 小说功能开关.异步获取当前事件可用小说平台(event, 配置)
    )
    if 找书会话.get(会话键) is not 会话:
        return None
    _, 页码, 总页 = _获取找书分页(会话)
    if 文本 in {"上一页", "上页", "上"}:
        if 页码 <= 1:
            return "已经是第一页了"
        会话["page"] = 页码 - 1
    else:
        if 页码 >= 总页:
            return "已经是最后一页了"
        会话["page"] = 页码 + 1
    # 翻走后又回到同一页时，也要终止上次尚未发完的回复。
    会话["page_revision"] = object()
    # 保留原序号；关闭的平台只隐藏对应书目，避免数字指向其他书。
    展示结果 = [项 if 项["platform"] in 允许平台 else None for 项 in 会话["results"]]
    return {**会话, "results": 展示结果}


async def 处理找书指令(
    event: Any, 命令文本: str, 配置: Any = None, *,
    发送等待提示: Callable[[str], Awaitable[Any]] | None = None,
) -> str | dict[str, Any] | None:
    """返回纯文本；官方机器人返回可点书名/作者及本人翻页键盘。"""
    清理过期会话()
    文本 = str(命令文本 or "").strip()
    查询 = 解析找书查询(文本)
    if 查询 is None and 文本 not in 翻页命令集合:
        return None
    会话键 = 获取找书会话键(event)
    if 查询 is not None:
        if not 会话键:
            return "暂时无法识别当前用户，请稍后再试"
        会话 = await _开始找书(event, 会话键, 查询, 配置, 发送等待提示)
    else:
        会话 = await _翻阅找书结果(event, 会话键, 文本, 配置)
    if not isinstance(会话, dict):
        return 会话
    当前会话 = 找书会话.get(会话键)
    if 当前会话 is None:
        return None
    页码 = 会话["page"]
    页面标记 = 会话.get("page_revision")

    def 仍是当前页() -> bool:
        return (
            找书会话.get(会话键) is 当前会话 and 当前会话["page"] == 页码
            and 当前会话.get("page_revision") is 页面标记
        )

    await asyncio.gather(
        _补全本页番茄状态(会话), _补全本页米读状态(会话),
        _补全本页平台状态(会话), _补全本页知乎资料(会话),
    )
    if not 仍是当前页():
        return None
    if 是QQ官方机器人(event):
        正文 = 格式化找书结果MD(会话)

        def 超限分段() -> Iterator[str]:
            for 段 in _找书超限分段(正文) or ():
                # 原消息或上一段等待响应期间，用户可能已经重新找书或翻页。
                if not 仍是当前页():
                    return
                yield 段

        return {
            "md": 正文,
            "length_fallback": 超限分段,
            "keyboard": 生成找书翻页键盘(
                会话, 获取找书用户标识(event), 私聊=not bool(获取群号(event)),
            ),
            "text": 格式化找书结果(会话),
        }
    return 格式化找书结果(会话)
