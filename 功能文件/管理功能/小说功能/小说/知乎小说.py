"""仅使用当前已核实 VIP 账号的知乎 App 小说通道。"""
from __future__ import annotations

import asyncio
import html
import re
from typing import Any, Callable
from urllib.parse import urlsplit

from ..功能.平台隔离执行 import 创建平台同步调用
from . import 知乎账号
from ._知乎协议 import parse


_平台同步调用 = 创建平台同步调用("ZHIHU", max_workers=1)
_书号规则 = re.compile(r"[0-9]{1,32}")
_最大目录页数 = 1000
_正文字符上限 = 32 * 1024 * 1024


class 知乎小说错误(RuntimeError):
    """只保留受控阶段、分类与数字；异常字符串不包含远端原文。"""

    def __init__(self, stage: str, category: str, http_status: Any = None, code: Any = None):
        self.stage = stage if stage in {"scope", "link", "details", "catalog", "chapter", "search"} else "scope"
        self.category = category if category in {
            "account_changed", "invalid_input", "invalid_response", "unsupported_resource",
            "link_failed", "request_failed", "catalog_incomplete", "chapter_missing",
            "chapter_mismatch", "preview_unavailable", "content_too_large",
        } else "request_failed"
        self.http_status = http_status if type(http_status) is int and 100 <= http_status <= 599 else None
        self.code = code if type(code) is int and abs(code) < 10**12 else None
        super().__init__("知乎小说请求失败")


def _固定错误(stage: str, error: Exception) -> 知乎小说错误:
    if isinstance(error, 知乎小说错误):
        return error
    return 知乎小说错误(stage, "request_failed", getattr(error, "http_status", None),
                         getattr(error, "error_code", None))


def _清理文本(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"</?em\s*>", "", html.unescape(value), flags=re.I).strip()


def _作者(value: Any) -> str:
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return "未知"
    names = [_清理文本(item.get("name")) for item in value if isinstance(item, dict)]
    return "、".join(dict.fromkeys(name for name in names if name)) or "未知"


def _状态(value: Any) -> str:
    return "完结" if value is True else "连载" if value is False else "未知"


def _字数(value: Any) -> int | None:
    return value if type(value) is int and value > 0 else None


def _付费链接(source: Any) -> list[Any]:
    if not isinstance(source, str):
        return []
    return [item for item in parse(source).matches
            if item.matched and item.resource_type == "paid_content"]


def 提取知乎小说来源(文本: Any) -> str:
    """离线规范唯一小说链接；分享票据的原查询串不重新编码。"""
    matches = _付费链接(文本)
    if len(matches) != 1:
        return ""
    match = matches[0]
    try:
        parsed = urlsplit(match.url)
        scheme = parsed.scheme.lower()
        if parsed.username is not None or parsed.password is not None:
            return ""
        if scheme not in {"https", "zhihu", "zhvip"}:
            return ""
        if scheme == "https" and parsed.port not in (None, 443):
            return ""
    except (TypeError, ValueError):
        return ""
    book_id = match.ids.get("book_id")
    section_id = match.ids.get("section_id")
    if book_id is not None:
        if not re.fullmatch(r"[0-9]{8,30}", book_id):
            return ""
        if section_id is not None:
            if not re.fullmatch(r"[0-9]{8,30}", section_id):
                return ""
            return f"https://story.zhihu.com/manuscript/paid_column/{book_id}/{section_id}"
        return f"https://www.zhihu.com/xen/market/remix/paid_column/{book_id}"
    # 只有完整的付费分享路径才保留不透明票据，普通短链不会进入此分支。
    return match.url if match.link_form == "paid_share" else ""


async def _校验快照(snapshot: dict[str, Any], config: Any) -> None:
    try:
        valid = (isinstance(snapshot, dict) and snapshot.get("is_vip") is True
                 and await 知乎账号.校验知乎VIP登录态(snapshot, config))
    except asyncio.CancelledError:
        raise
    except Exception:
        raise 知乎小说错误("scope", "account_changed") from None
    if valid is not True:
        raise 知乎小说错误("scope", "account_changed")


async def _请求(snapshot: dict[str, Any], config: Any, stage: str,
              action: Callable[[Any], Any]) -> Any:
    await _校验快照(snapshot, config)
    client = snapshot.get("client")
    guard = snapshot.get("is_current")

    def execute() -> Any:
        if not callable(guard) or guard() is not True:
            raise 知乎小说错误("scope", "account_changed")
        return action(client)

    # 已准入的同步 HTTP 必须收尾后才传播取消；不会继续下一章或使用迟到结果。
    async def collect() -> tuple[bool, Any]:
        try:
            return True, await _平台同步调用(execute)
        except Exception as error:
            return False, error

    task = asyncio.create_task(collect())
    try:
        ok, result = await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.result()
        raise
    if not ok:
        raise _固定错误(stage, result) from None
    await _校验快照(snapshot, config)
    return result


def _书目详情(payload: Any, book_id: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise 知乎小说错误("details", "invalid_response")
    value = payload.get("id")
    if type(value) not in (str, int) or str(value) != book_id:
        raise 知乎小说错误("details", "invalid_response")
    title = _清理文本(payload.get("title"))
    if not title:
        raise 知乎小说错误("details", "invalid_response")
    return {
        "title": title, "author": _作者(payload.get("authors")), "intro": "",
        "status": _状态(payload.get("update_finished")), "column_id": book_id,
        "word_count": _字数(payload.get("word_count")), "chapters": [],
        "content_completeness": "unknown",
    }


def _正文(story: Any, book_id: str, chapter_id: str, expected_title: str = "") -> dict[str, str]:
    if str(getattr(story, "bookid", "")) != book_id or str(getattr(story, "section_id", "")) != chapter_id:
        raise 知乎小说错误("chapter", "chapter_mismatch")
    title = _清理文本(getattr(story, "title", None))
    content = getattr(story, "text", None)
    if not title or not isinstance(content, str) or not content.strip():
        raise 知乎小说错误("chapter", "chapter_missing")
    # is_free=False 只是收费属性；只有明确截断配置阻止把此响应拼为全文。
    evidence = getattr(story, "preview_evidence", ())
    if not isinstance(evidence, (tuple, list)) or any(not isinstance(item, str) for item in evidence):
        raise 知乎小说错误("chapter", "invalid_response")
    if "truncate_jump_url_present" in evidence:
        raise 知乎小说错误("chapter", "preview_unavailable")
    if expected_title and title != expected_title:
        raise 知乎小说错误("chapter", "chapter_mismatch")
    return {"id": chapter_id, "title": title, "content": content}


async def 获取知乎VIP书籍(来源: str, 配置: Any = None) -> dict[str, Any] | None:
    matches = _付费链接(来源)
    if not matches:
        return None
    snapshot = await 知乎账号.获取知乎VIP登录态(配置)
    if snapshot is None:
        return None
    if len(matches) != 1:
        raise 知乎小说错误("link", "invalid_input")
    result = await _请求(snapshot, 配置, "link", lambda client: client.decode(来源))
    if getattr(result, "resource_type", None) == "answer":
        return None
    book_id = getattr(result, "book_id", None)
    if getattr(result, "ok", None) is not True or not isinstance(book_id, str) or not _书号规则.fullmatch(book_id):
        raise 知乎小说错误("link", "link_failed", getattr(result, "http_status", None))
    chapter_id = getattr(result, "section_id", None)
    if chapter_id is not None and (not isinstance(chapter_id, str) or not _书号规则.fullmatch(chapter_id)):
        raise 知乎小说错误("link", "invalid_response")
    details = await _请求(snapshot, 配置, "details", lambda client: client.get_book_detail(book_id))
    book = _书目详情(details, book_id)
    if chapter_id:
        catalog_rows = [(chapter_id, "")]
    else:
        catalog = await _请求(snapshot, 配置, "catalog",
                            lambda client: client.get_catalog(book_id, max_pages=_最大目录页数))
        rows = getattr(catalog, "chapters", ())
        if (getattr(catalog, "bookid", None) != book_id
                or getattr(catalog, "complete", None) is not True or not rows):
            raise 知乎小说错误("catalog", "catalog_incomplete")
        catalog_rows = []
        seen: set[str] = set()
        for row in rows:
            cid = getattr(row, "section_id", None)
            title = _清理文本(getattr(row, "title", None))
            if (getattr(row, "bookid", None) != book_id or not isinstance(cid, str)
                    or not _书号规则.fullmatch(cid) or cid in seen or not title):
                raise 知乎小说错误("catalog", "invalid_response")
            seen.add(cid)
            catalog_rows.append((cid, title))
    chapters: list[dict[str, str]] = []
    total = 0
    for cid, expected_title in catalog_rows:
        url = f"https://story.zhihu.com/manuscript/paid_column/{book_id}/{cid}"
        story = await _请求(snapshot, 配置, "chapter", lambda client, url=url: client.get_content(url))
        chapter = _正文(story, book_id, cid, expected_title)
        total += len(chapter["content"])
        if total > _正文字符上限:
            raise 知乎小说错误("chapter", "content_too_large")
        chapters.append(chapter)
    await _校验快照(snapshot, 配置)
    if len(chapters) != len(catalog_rows):
        raise 知乎小说错误("chapter", "chapter_missing")
    if chapter_id:
        book["title"] = chapters[0]["title"]
    book["chapters"] = chapters
    return book


def _搜索书目(item: Any) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    # App SearchResult 的 object 为业务对象，外层 id 是搜索行而非书号。
    value = item.get("object") if item.get("type") == "search_result" else item
    if not isinstance(value, dict):
        return None
    title = _清理文本(value.get("title"))
    urls = _付费链接(value.get("url"))
    if len(urls) != 1 or not title:
        return None
    match = urls[0]
    book_id = match.ids.get("book_id")
    if not isinstance(book_id, str) or not re.fullmatch(r"[0-9]{8,30}", book_id):
        return None
    object_id = value.get("id")
    if object_id is not None and (type(object_id) not in (str, int) or str(object_id) != book_id):
        return None
    return {
        "title": title, "author": _作者(value.get("authors") or value.get("author")),
        "intro": "", "status": _状态(value.get("update_finished")), "platform": "盐言",
        "display_platform": "知乎",
        "book_id": book_id, "url": f"https://www.zhihu.com/xen/market/remix/paid_column/{book_id}",
        "word_count": _字数(value.get("word_count")),
    }


async def 搜索小说(关键词: str, *, 需要数量: int = 20, 配置: Any = None) -> list[dict[str, Any]]:
    keyword = 关键词.strip() if isinstance(关键词, str) else ""
    if not keyword or len(keyword) > 200:
        return []
    if type(需要数量) is not int or not 1 <= 需要数量 <= 100:
        raise 知乎小说错误("search", "invalid_input")
    snapshot = await 知乎账号.获取知乎VIP登录态(配置)
    if snapshot is None:
        return []
    payload = await _请求(snapshot, 配置, "search",
                        lambda client: client.search_novels(keyword, limit=需要数量))
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise 知乎小说错误("search", "invalid_response")
    result = []
    seen: set[str] = set()
    for row in payload["data"]:
        book = _搜索书目(row)
        if book is None or book["book_id"] in seen:
            continue
        seen.add(book["book_id"])
        result.append(book)
        if len(result) >= 需要数量:
            break
    await _校验快照(snapshot, 配置)
    return result
