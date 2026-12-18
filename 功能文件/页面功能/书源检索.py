"""阅读书源使用各平台原始搜索结果，不进入聊天找书会话或跨平台合并。"""
from __future__ import annotations

import asyncio
import re
import unicodedata
from contextlib import nullcontext
from typing import Any
from urllib.parse import quote

import aiohttp

# 稳定的短名写入读者书架，不随页面显示名称变化。
平台表 = {
    "fanqie": "番茄", "changting": "番茄畅听", "qimao": "七猫", "shuqi": "书旗",
    "qq": "QQ阅读", "qqbrowser": "QQ浏览器", "dejian": "得间", "dianzhong": "点众",
    "tadu": "塔读", "baidu": "百度", "xiaomi": "小米", "yisou": "宜搜",
    "midu": "米读", "maoyan": "猫眼", "kuwo": "酷我", "kujiang": "酷匠",
    "liancheng": "连城", "sfacg": "菠萝包", "jinjiang": "晋江", "huaben": "话本",
    "fkzs": "疯狂追书", "wutong": "梧桐", "shubl": "书耽", "zhuishu": "追书",
    "xigua": "西瓜免费小说", "fengdu": "疯读", "shaoniandream": "少年梦",
    "zhihu": "盐言", "stv": "STV", "qidian": "起点",
}
仅书目平台 = {"shaoniandream", "shubl"}


def 规范关键词(value: str) -> str:
    value = " ".join(value.split())
    if not 1 <= len(value) <= 80 or "://" in value or any(unicodedata.category(c) in {"Cc", "Cs"} for c in value):
        raise ValueError("请输入 1 到 80 个字的书名或作者")
    return value


def 展示文字(value: Any, limit: int) -> str:
    """上游结构变化时丢弃意外对象，不把原始字段字典序列化进公开响应。"""
    return value.strip()[:limit] if isinstance(value, str) else ""


def 有效书号(platform: str, bid: str) -> bool:
    pattern = {
        "stv": r"[A-Za-z0-9_-]{1,80}/[A-Za-z0-9_-]{1,100}",
        "yisou": r"[0-9]{1,30}_[0-9]{1,30}",
        "midu": r"[A-Za-z0-9_-]{1,128}",
        "zhuishu": r"[a-fA-F0-9]{1,64}",
        "wutong": r"[a-fA-F0-9]{1,64}",
        "fkzs": r"[a-f0-9]{24}",
        "zhihu": r"[0-9]{8,30}:[0-9]{8,30}",
        "baidu": r"[a-f0-9]{5,64}",
        "qimao": r"(?:short:)?[0-9]{1,24}",
    }.get(platform, r"[0-9]{1,30}")
    return platform in 平台表 and bool(re.fullmatch(pattern, bid))


def 书目(platform: str, rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    seen = set()
    books = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        bid = str(row.get("book_id") or "").strip()
        title = 展示文字(row.get("title"), 256)
        original = bid
        if platform == "zhihu":
            # 先按合集书号去重，保留命中章节供平台校验，避免跳到合集里的另一篇。
            bid += ":" + str(row.get("section_id") or "")
        if not title or not 有效书号(platform, bid) or original in seen:
            continue
        seen.add(original)
        if platform == "qimao" and "/short-story-detail/" in str(row.get("url") or ""):
            bid = "short:" + bid
        books.append({
            "id": bid, "platform": platform, "title": title,
            "author": 展示文字(row.get("author"), 128) or "未知",
            "status": 展示文字(row.get("status"), 16) or "未知",
            "words": str(row.get("word_count") or "")[:24],
        })
    return books


def _解析书耽网页(data: bytes, *, search: bool):
    from bs4 import BeautifulSoup

    page = BeautifulSoup(data, "html.parser", from_encoding="utf-8")

    def text(parent, selector):
        node = parent.select_one(selector)
        return node.get_text(strip=True) if node else ""

    if search:
        rows = []
        for item in page.select("ul.book-list li"):
            link = item.select_one("a.book-name[href]")
            if not link:
                continue
            matched = re.fullmatch(r"https://www\.shubl\.com/book/book_detail/([0-9]+)", link["href"])
            if matched:
                rows.append({"book_id": matched[1], "title": link.get_text(strip=True),
                             "author": text(item, ".book-overlay-info .avatar")})
        return rows
    info = {"title": text(page, ".book-title > span"), "author": text(page, "div.username.text-primary"),
            "intro": text(page, ".book-brief").removeprefix("简介："),
            "status": text(page, ".book-title .tag-lianzai"),
            "word_count": text(page, ".book-info-numbers span:first-child").partition("总字数：")[2]}
    chapters = []
    for i, item in enumerate(page.select("#chapter_list .chapter_item")):
        title = text(item, "a")
        if title:
            chapters.append({"id": str(i), "title": title})
    return info, chapters


async def 书耽公开书目(value: str, *, search: bool):
    # 原脚本的 App 接口需要账号。公开书源只读官网书目，不加载脚本的账号会话。
    if search and (value in {".", ".."} or "/" in value or "\\" in value):
        return []
    path = "/index/get_search_book_list/" if search else "/book/book_detail/"
    url = "https://www.shubl.com" + path + quote(value, safe="")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8),
                                     cookie_jar=aiohttp.DummyCookieJar()) as session:
        async with session.get(url, allow_redirects=False) as response:
            if response.status != 200 or response.content_type != "text/html":
                raise RuntimeError("书耽书目暂不可用")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > 4 * 1024 * 1024:
                    raise RuntimeError("书耽书目过大")
    return await asyncio.to_thread(_解析书耽网页, bytes(data), search=search)


async def 单站搜索(platform: str, keyword: str) -> list[dict[str, str]]:
    from 功能文件.管理功能.小说功能.功能 import 找书

    if platform == "shubl":
        return 书目(platform, await 书耽公开书目(keyword, search=True))
    if platform == "stv":
        return 书目(platform, await 找书.STV小说.搜索STV小说(keyword, limit=30, public_reader=True))
    name = 平台表[platform]
    search = getattr(找书, "搜索" + ("知乎" if platform == "zhihu" else name))
    status = {}
    token = 找书._找书平台调用状态.set(status)
    try:
        if platform in {"fanqie", "changting", "qimao", "shuqi", "zhuishu"}:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                options = {"保留全部": True} if platform in {"fanqie", "changting"} else {}
                rows = await search(session, keyword, 需要数量=30, **options)
        else:
            with 找书.QQ阅读小说.QQ阅读账号上下文(None) if platform == "qq" else nullcontext():
                rows = await search(keyword, 需要数量=30)
        if not rows and status.get("failed"):
            raise RuntimeError("平台搜索暂不可用")
        return 书目(platform, rows)
    finally:
        找书._找书平台调用状态.reset(token)


def 汇总书目(keyword: str, results: list[list[dict[str, str]]]) -> list[dict[str, str]]:
    # 每个平台内部已按书号去重。保留同名同作者的跨站版本，按各站原始名次轮流展示。
    key = keyword.casefold()
    ranked = []
    for books in results:
        for rank, book in enumerate(books):
            title, author = book["title"].casefold(), book["author"].casefold()
            match = 0 if key == title else 1 if key == author or key in title else 2
            ranked.append((match, rank, book))
    return [book for _, _, book in sorted(ranked, key=lambda row: row[:2])]
