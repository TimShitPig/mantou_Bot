"""起点 App 业务适配。公开读书与管理员授权的只读权益查询分别使用独立客户端。"""
from __future__ import annotations

import asyncio
import re
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from typing import Any

from ..功能.平台隔离执行 import 创建平台同步调用


_执行 = 创建平台同步调用("起点读书", max_workers=4)
_账号执行 = 创建平台同步调用("起点账号", max_workers=2)


class 起点接口错误(RuntimeError):
    def __init__(self, category: str, status=None, code=None):
        super().__init__(category)
        self.category = category
        self.http_status = status if type(status) is int else None
        self.code = code if type(code) is int else None


def _加载():
    # 惰性引入用户提供的 pure_python 客户端。其他平台不依赖起点组件。
    try:
        from qidian_app import QidianApp
        from qidian_session import OwnerSession
    except ImportError:
        raise 起点接口错误("sdk_unavailable") from None
    return QidianApp, OwnerSession


def 客户端可用() -> bool:
    try:
        _加载()
        return True
    except 起点接口错误:
        return False


def _编号(value: Any) -> str:
    if type(value) not in (str, int) or not re.fullmatch(r"[1-9][0-9]{0,18}", str(value)):
        raise 起点接口错误("invalid_id")
    return str(value)


def _文本(value: Any, limit: int = 256) -> str:
    return " ".join(value.split())[:limit] if type(value) is str else ""


def _数字(value: Any) -> int | None:
    if type(value) in (str, int) and re.fullmatch(r"[0-9]{1,15}", str(value)):
        return int(value)
    return None


def _数据(response: Any) -> dict:
    if (not isinstance(response, dict) or response.get("source") != "app"
            or _数字(response.get("result")) != 0 or not isinstance(response.get("data"), dict)):
        raise 起点接口错误("invalid_response")
    check = response.get("verification")
    if (not isinstance(check, dict) or check.get("operation_verified") is not True
            or check.get("http_status") != 200):
        raise 起点接口错误("unverified_response")
    return response["data"]


def _转换错误(exc: Exception) -> 起点接口错误:
    status = getattr(exc, "status", None)
    kind = {401: "login_required", 403: "access_denied", 429: "rate_limited"}.get(status, "app_unavailable")
    return 起点接口错误(kind, status, getattr(exc, "result", None))


def _规范书目(book: dict, raw: dict) -> dict:
    bid = _编号(book.get("book_id"))
    title = _文本(book.get("title"))
    if not title:
        raise 起点接口错误("invalid_book")
    status = raw.get("BookStatus") or raw.get("ActionStatusString")
    words = _数字(raw.get("WordsCnt")) or _数字(raw.get("WordsCount"))
    return {
        "book_id": bid, "title": title, "author": _文本(book.get("author")) or "未知",
        "status": "完结" if status in ("完本", "完结", "已完结") else
                  "连载" if status in ("连载", "连载中") else "未知",
        "word_count": words or 0, "description": _文本(book.get("description"), 2000),
        "url": f"https://www.qidian.com/book/{bid}/",
    }


def _书卡索引(cards: list) -> dict[str, dict]:
    result = {}
    stack = [cards]
    while stack:
        row = stack.pop()
        if isinstance(row, list):
            stack.extend(reversed(row))
        elif isinstance(row, dict):
            if row.get("BookId") and row.get("BookName"):
                result.setdefault(str(row["BookId"]), row)
            stack.extend(reversed(row.values()))
    return result


def _目录(response: dict, bid: str) -> list[dict]:
    data = _数据(response)
    if _编号(data.get("BookId")) != bid or not isinstance(data.get("Chapters"), list):
        raise 起点接口错误("book_mismatch")
    chapters, seen = [], set()
    for row in data["Chapters"]:
        if not isinstance(row, dict):
            raise 起点接口错误("invalid_catalog")
        if str(row.get("C")) == "-10000" and _文本(row.get("N")) == "版权信息":
            continue
        cid, title = _编号(row.get("C")), _文本(row.get("N"))
        if not title or cid in seen or ("BookId" in row and _编号(row["BookId"]) != bid):
            raise 起点接口错误("invalid_catalog")
        seen.add(cid)
        chapters.append({"id": cid, "title": title, "free": _数字(row.get("V")) == 0})
    return chapters


@dataclass
class _阅读:
    client: Any = field(repr=False)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    free: set[tuple[str, str]] = field(default_factory=set)


_上下文: ContextVar[_阅读 | None] = ContextVar("qidian_read", default=None)


def _游客():
    cls, _ = _加载()
    return cls.synthetic_guest(timeout=6)


@asynccontextmanager
async def 阅读上下文():
    state = _阅读(await _执行(_游客))
    token = _上下文.set(state)
    try:
        yield
    finally:
        _上下文.reset(token)
        state.free.clear()
        await _执行(state.client.session.close)


async def _读取(fn):
    state = _上下文.get()
    if state is None:
        async with 阅读上下文():
            return await _读取(fn)
    async with state.lock:
        # 工作线程在取消时仍可能占用传输，关会话之前必须先回收它。
        pending = asyncio.create_task(_执行(fn, state.client))
        try:
            return await asyncio.shield(pending)
        except asyncio.CancelledError:
            await asyncio.gather(pending, return_exceptions=True)
            raise
        except 起点接口错误:
            raise
        except Exception as exc:
            raise _转换错误(exc) from None


async def 搜索页(关键词: str, 页码: int) -> tuple[list[dict], bool]:
    if type(页码) is not int or not 1 <= 页码 <= 5 or not 关键词.strip():
        raise 起点接口错误("invalid_input")
    response = await _读取(lambda app: app.search(关键词, page=页码, page_size=10))
    data = _数据(response)
    books, cards = response.get("books"), data.get("CardList")
    if not isinstance(books, list) or not isinstance(cards, list):
        raise 起点接口错误("invalid_search")
    index = _书卡索引(cards)
    rows = [_规范书目(book, index.get(str(book.get("book_id")), {})) for book in books if isinstance(book, dict)]
    total = _数字(data.get("TotalCount"))
    if not rows and (books or cards or (页码 == 1 and total)):
        raise 起点接口错误("invalid_search")
    return rows, bool(rows) and (页码 * 10 < total if total is not None else len(cards) >= 10)


async def 书籍详情(book_id: str) -> dict:
    bid = _编号(book_id)
    response = await _读取(lambda app: app.info(bid))
    raw, book = _数据(response).get("BaseBookInfo"), response.get("book")
    if (not isinstance(raw, dict) or not isinstance(book, dict) or _编号(book.get("book_id")) != bid
            or _编号(raw.get("BookId")) != bid):
        raise 起点接口错误("book_mismatch")
    return _规范书目(book, raw)


async def 章节目录(book_id: str) -> list[dict]:
    bid = _编号(book_id)
    state = _上下文.get()
    if state:
        state.free.clear()
    chapters = _目录(await _读取(lambda app: app.toc(bid)), bid)
    if state:
        state.free.update((bid, row["id"]) for row in chapters if row["free"])
    return chapters


async def 免费正文(book_id: str, chapter_id: str) -> str:
    bid, cid = _编号(book_id), _编号(chapter_id)
    state = _上下文.get()
    if state is None or (bid, cid) not in state.free:
        raise 起点接口错误("free_chapter_required")
    def read(app):
        if str(app.profile.uid) != "0" or app.token or app.yw_guid or app.yw_key:
            raise 起点接口错误("guest_required")
        return app.content(bid, cid, anonymous_free=True)
    response = await _读取(read)
    if (not isinstance(response, dict) or response.get("success") is not True
            or response.get("source") != "app" or response.get("anonymous_free_requested") is not True
            or response.get("book_id") != bid or response.get("chapter_id") != cid
            or not isinstance(response.get("content"), str) or not response["content"].strip()):
        raise 起点接口错误("invalid_content")
    return response["content"]


def _账号只读(session: dict, action: str, query: dict, valid) -> tuple[dict, dict]:
    cls, owner_cls = _加载()
    if not isinstance(session, dict) or set(session) - {"profile", "token", "yw_guid", "yw_key"}:
        raise 起点接口错误("invalid_account")
    try:
        owner = owner_cls.from_mapping(session)
        uid = _编号(owner.profile.uid)
        if owner.profile.identity_source == "synthetic_guest_test":
            raise ValueError()
        client = cls(owner.profile, token=owner.token, yw_guid=owner.yw_guid, yw_key=owner.yw_key, timeout=8)
    except (TypeError, ValueError, KeyError):
        raise 起点接口错误("invalid_account") from None
    try:
        if not valid():
            raise 起点接口错误("stale_operation")
        result = client.login()
        basic = _数据(result).get("UserBasicInfo")
        if (result.get("authenticated") is not True or result.get("session_verified") is not True
                or result.get("uid_matches") is not True or not isinstance(basic, dict)
                or _编号(basic.get("UserId")) != uid):
            raise 起点接口错误("identity_mismatch")
        if not valid():
            raise 起点接口错误("stale_operation")
        if action in ("bind", "refresh"):
            return {"uid": uid, "username": _文本(basic.get("NickName"), 80),
                    "checked_at": int(time.time())}, asdict(owner)
        if action == "free-list":
            page = query["page"]
            data = _数据(client.free_list(page=page, page_size=20))
            items = data.get("FreeReadList")
            if not isinstance(items, list):
                raise 起点接口错误("invalid_response")
            books = []
            for item in items[:20]:
                if not isinstance(item, dict) or not _文本(item.get("BookName")):
                    raise 起点接口错误("invalid_response")
                books.append({"book_id": _编号(item.get("BookId")), "title": _文本(item["BookName"]),
                              "author": _文本(item.get("Author") or item.get("AuthorName"))})
            total = _数字(data.get("TotalCount"))
            return {"books": books, "page": page, "has_more": bool(books) and page < 100 and
                    (page * 20 < total if total is not None else len(items) == 20)}, {}
        if action == "rights":
            bid, cid = _编号(query["book_id"]), _编号(query["chapter_id"])
            chapters = _目录(client.toc(bid), bid)
            if not any(row["id"] == cid for row in chapters):
                raise 起点接口错误("chapter_mismatch")
            if not valid():
                raise 起点接口错误("stale_operation")
            data = _数据(client.reading_property(bid, cid))
            for key, expected in (("BookId", bid), ("ChapterId", cid), ("UserId", uid)):
                if key in data and _编号(data[key]) != expected:
                    raise 起点接口错误("identity_mismatch")
            flag = data.get("CanFreeUnlock")
            return {"book_id": bid, "chapter_id": cid, "checked_at": int(time.time()),
                    "can_free_unlock": flag if type(flag) is bool else None}, {}
        raise 起点接口错误("invalid_input")
    except 起点接口错误:
        raise
    except Exception as exc:
        raise _转换错误(exc) from None
    finally:
        client.session.close()


async def 账号操作(session: dict, action: str, query: dict, valid) -> tuple[dict, dict]:
    return await _账号执行(_账号只读, session, action, query, valid)
