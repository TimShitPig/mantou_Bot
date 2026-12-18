"""Legado 单章适配。仅接受服务端目录中的章节，不读取机器人账号、聊天或上传配置。"""
from __future__ import annotations

import asyncio
import hashlib
import importlib
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from .书源检索 import 仅书目平台, 展示文字, 平台表, 有效书号, 书耽公开书目


class 暂无公开章节(Exception):
    pass


@dataclass
class 书籍:
    信息: dict[str, Any]
    目录: dict[str, dict[str, Any]] = field(default_factory=dict)
    附加: Any = None

    def 加入(self, cid: Any, title: Any, row: Any) -> None:
        title = 展示文字(title, 300)
        if type(cid) not in (str, int) or not str(cid).strip() or not title:
            return
        # 客户端只能引用本书目录中已有的项，不接收外部章节地址、会话或序列化对象。
        key = hashlib.sha256(str(cid).encode()).hexdigest()[:24]
        self.目录.setdefault(key, {"id": str(cid), "title": title, "row": row})


def _整理(info, rows, *, id_field="id", title_field="title", extra=None):
    if not info or not rows:
        raise 暂无公开章节
    book = 书籍(info, 附加=extra)
    for row in rows:
        book.加入(row.get(id_field), row.get(title_field), row)
    return book


def _模块(platform):
    name = {"qq": "QQ阅读", "changting": "番茄小说", "xigua": "西瓜免费小说",
            "zhihu": "知乎小说"}.get(platform, 平台表[platform] + "小说")
    return importlib.import_module("功能文件.管理功能.小说功能.小说." + name)


def _普通会话():
    return aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))


def _单章(rows):
    if not isinstance(rows, list) or len(rows) != 1 or rows[0].get("success") is False:
        raise 暂无公开章节
    return rows[0].get("content", "")


async def _QQ阅读(m, bid, chapter):
    with m.QQ阅读账号上下文(None):
        async with m.创建QQ阅读HTTP会话(concurrency=2) as session:
            if chapter:
                row = chapter["row"]
                reader = m.下载参考出版书正文 if row.get("published") else m.下载QQ阅读匿名免费正文
                return _单章(await reader(bid, [row], session))
            info = await m.获取参考书籍详情(bid, session)
            rows, published = await m.获取参考兼容目录(bid, info["chapters"], session)
            limit = info.get("max_free_chapter") or 0
            available = m.获取QQ阅读可下载目录(info, rows, 账号有VIP=False)
            return _整理(info, [
                row for row in available
                if (info.get("free") == 1 or 0 < row["_qq_source_index"] <= limit
                    or (not published and info.get("free") not in (2, None)
                        and not info.get("is_vip") and not info.get("vip_free")))
                and (info.get("free") == 1 or row.get("chapter_fee", 0) == 0)
            ], id_field="cid")


_通用平台 = {"yisou", "maoyan", "midu", "kujiang", "liancheng", "kuwo", "sfacg",
         "xiaomi", "baidu", "jinjiang", "qqbrowser", "fengdu", "xigua", "shaoniandream"}


async def _普通小说(m, platform, bid, chapter):
    name = "西瓜" if platform == "xigua" else 平台表[platform]
    session_factory = getattr(m, "创建" + name + "HTTP会话")
    if platform == "xiaomi":
        bid = "dushu:" + bid
    async with session_factory() as session:
        if not chapter:
            if platform == "qqbrowser":
                info = await m.获取QQ浏览器书籍详情(session, bid)
                rows = await m.获取QQ浏览器章节目录(session, bid)
                return _整理(info, [r for r in rows if r.get("is_free")])
            if platform == "xiaomi":
                info = {}
                rows = await m.获取小米目录(session, bid, 书目=info)
                return _整理(info, [r for r in rows if r.get("free") and not r.get("price")])
            detail = await getattr(m, "获取" + name + "详情")(session, bid)
            if platform in {"baidu", "jinjiang"}:
                info = detail
                rows = await getattr(m, "获取" + name + "目录")(session, bid)
                if platform == "jinjiang":
                    rows = [r for r in rows if r["available"]]
                else:
                    rows = [r for r in rows if str(r.get("public_status", 1)) == "1"]
            else:
                info, rows = detail
            return _整理(info, rows)

        row, cid = chapter["row"], chapter["id"]
        sem = asyncio.Semaphore(1)
        if platform == "sfacg":
            return await m._下载章节(session, row, sem)
        if platform == "jinjiang":
            return await m.获取晋江正文(session, bid, cid)
        if platform == "qqbrowser":
            return (await m._获取QQ浏览器正文批次(session, bid, [cid])).get(cid)
        if platform == "fengdu":
            return (await m._下载批次(session, bid, [row]))[0]
        if platform == "xigua":
            data = await m._正文元数据(session, bid, [row], 自动支付=False)
            return await m._下载正文(session, data[cid])
        if platform == "baidu":
            return await m._下载百度章节(session, bid, row, sem)
        if platform == "xiaomi":
            return await m._下载小米章节(session, bid, row, sem)
        return await m._下载章节(session, bid, row, sem)


async def _追书系列(m, platform, bid, chapter):
    cls = {"fkzs": "AsyncFkzsClient", "wutong": "AsyncWutongClient",
           "huaben": "AsyncHuabenClient"}[platform]
    async with getattr(m, cls)() as client:
        if chapter:
            result = await client.get_chapter(bid, chapter["id"], meta=chapter["row"])
            return result.get("content_text") or result.get("text")
        detail = await client.get_book(bid)
        info = getattr(m, "规范化" + 平台表[platform] + "书籍信息")(bid, detail)
        if platform == "huaben":
            rows = await client.get_catalog(bid)
        else:
            rows = await client.get_catalog(bid, toc_id=detail.get("toc_id"))
        return _整理(info, [r for r in rows if not r.get("locked")], id_field="chapter_id")


async def _阅读(platform, bid, book=None, chapter=None):
    if platform == "shubl":
        return _整理(*await 书耽公开书目(bid, search=False))
    m = _模块(platform)
    if platform in _通用平台:
        return await _普通小说(m, platform, bid, chapter)
    if platform in {"fkzs", "huaben", "wutong"}:
        return await _追书系列(m, platform, bid, chapter)
    if platform == "qq":
        return await _QQ阅读(m, bid, chapter)
    if platform in {"fanqie", "changting"}:
        async with m.创建番茄正文HTTP客户端(2) as client:
            if chapter:
                return _单章(await m.异步下载番茄全部章节(book.附加, [chapter["row"]], client))
            result = await m.异步准备番茄下载数据(client, bid)
            return _整理(result.get("book_info"), result["chapters"], extra=result["book_id"])
    if platform == "qimao":
        short = bid.startswith("short:")
        bid = bid.removeprefix("short:")
        async with _普通会话() as session:
            if chapter:
                return await m.获取章节正文(session, bid, chapter["id"], short)
            info = await m.获取小说详情(session, bid, short)
            info["status"] = m.获取状态文本(info)
            rows = await m.获取小说目录(session, bid, short)
            return _整理(info, rows)
    if platform == "qidian":
        async with m.异步起点客户端(设备=m._游客设备()) as client:
            if chapter:
                cid = chapter["id"]
                data = await client.整本下载(bid, [cid])
                return data["chapters"].get(cid)
            info = await client.get_book(bid)
            rows = await client.get_catalog(bid)
            return _整理(info, [r for r in rows if r.get("free")], id_field="chapter_id")
    if platform == "tadu":
        async with m.创建塔读HTTP会话() as session:
            if chapter:
                return _单章(await m._下载全部章节(session, bid, [chapter["row"]]))
            info = m.解析塔读书籍详情(await m._获取详情(session, bid))
            return _整理(info, await m._获取目录(session, bid), id_field="chapter_id")
    if platform == "dianzhong":
        async with _普通会话() as session:
            device = await m.初始化设备(session)
            if chapter:
                return await m.异步获取章节正文(session, device, bid, chapter["id"], book.信息["title"])
            info = await m.异步获取详情(session, device, bid)
            rows = await m.异步获取目录(session, device, bid)
            return _整理(dict(title=info.get("title") or info.get("bookName"),
                            author=info.get("author") or info.get("authorName"),
                            intro=info.get("intro") or info.get("introduction"),
                            word_count=info.get("wordCount")),
                       [r for r in rows if not r.get("has_lock")])
    if platform == "dejian":
        async with m.创建得间HTTP会话(2) as session:
            if chapter:
                return await m.异步下载得间章节正文(session, bid, int(chapter["id"]), chapter["row"],
                                               asyncio.Semaphore(2), asyncio.Semaphore(1))
            info = (await m.异步获取得间书籍详情(session, bid))["detail"]
            if not info.get("is_free"):
                raise 暂无公开章节
            rows = (await m.异步获取得间章节目录(session, bid))["chapters"]
            manifest = await m.异步获取得间批量下载清单(session, bid)
            urls = {str(r.get("chapterId") or r.get("chapter_id")): r
                    for r in manifest.get("chapters", [])}
            return _整理(info, [{**urls[str(r["chapter_id"])], **r} for r in rows
                               if str(r["chapter_id"]) in urls], id_field="chapter_id")
    if platform in {"shuqi", "zhuishu"}:
        async with _普通会话() as session:
            if chapter:
                obj, catalog = book.附加
                if platform == "shuqi":
                    return (await m.获取章节正文(session, obj, chapter["row"]))[1]
                from dataclasses import replace
                guest = await m._获取游客令牌(session)
                return _单章(await m.下载全部章节(session, replace(obj, chapters=[chapter["row"]]), catalog, guest))
            if platform == "shuqi":
                obj, catalog = await m.获取书籍(session, bid), None
            else:
                obj, catalog = await m._获取书籍(session, bid)
            result = 书籍(dict(title=obj.book_name, author=obj.author_name, intro=obj.intro,
                             word_count=obj.word_count, status=obj.status_text), 附加=(obj, catalog))
            for row in obj.chapters:
                raw = getattr(row, "raw", {})
                if any(str(raw.get(k)).lower() in {"1", "true"} for k in ("isVip", "vip", "isLock")):
                    continue
                result.加入(row.chapter_id, row.name, row)
            return result
    if platform == "stv":
        host, bookid = bid.split("/")
        async with m.STVClient(public_reader=True) as client:
            if chapter:
                return (await client.chapter(host, bookid, chapter["id"]))["content"]
            info = m._元数据(await client.detail(host, bookid), bid)
            rows = await client.catalog(host, bookid)
            return _整理(info, [r for r in rows if not r.get("vip_locked")], id_field="cid")
    if platform == "zhihu":
        bid, section = bid.split(":")
        context = m._取可复用知乎公开上下文()
        if chapter:
            url = f"https://story.zhihu.com/manuscript/paid_column/{bid}/{chapter['id']}"
            story = await m._公开调用("chapter", lambda: context._client.get_content(url))
            if getattr(story, "is_preview", True) is not False:
                raise 暂无公开章节
            serial = chapter["row"].get("serial_number_text", "")
            return m._正文(story, bid, chapter["id"], chapter["title"], serial)["content"]
        info = await m.获取知乎章节公开资料(bid, section, 公开上下文=context)
        if info["is_long"] is True:
            scope = await m.获取知乎长篇目录范围(bid, section, 章节资料=info, 公开上下文=context)
            return _整理(scope, scope["chapters"])
        return _整理(info, [{"id": section, "title": info["title"]}])
    raise 暂无公开章节


async def 取书籍(platform: str, bid: str) -> 书籍:
    if not 有效书号(platform, bid):
        raise 暂无公开章节
    result = await _阅读(platform, bid)
    if not 展示文字(result.信息.get("title"), 256) or not result.目录:
        raise 暂无公开章节
    return result


async def 取正文(platform: str, bid: str, book: 书籍, key: str) -> str:
    chapter = book.目录.get(key)
    if platform in 仅书目平台 or not chapter:
        raise 暂无公开章节
    content = await _阅读(platform, bid, book, chapter)
    if not isinstance(content, str) or not content.strip():
        raise 暂无公开章节
    return content.strip()
