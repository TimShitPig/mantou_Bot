"""Read a Reader chapter catalog using a caller-supplied signed transport.

``complete`` describes catalog enumeration and metadata consistency. It does not
establish that chapter bodies are available or that returned bodies are complete.
This module does not initialize sessions, read credentials, or download bodies.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
import math
import re
from typing import Callable
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit


_ORIGIN = "https://api.zhihu.com"
_IDENTIFIER = re.compile(r"[0-9]{1,32}\Z")
Transport = Callable[[str, bytes | None, dict[str, str], float], tuple[int, str | bytes]]


@dataclass(frozen=True)
class CatalogChapter:
    bookid: str
    section_id: str
    title: str
    index: int | None
    is_lock: bool | None


@dataclass(frozen=True)
class CatalogPage:
    # Diagnostic URL: only known pagination parameters are retained.
    url: str
    http_status: int | None
    row_count: int = 0
    chapter_count: int = 0
    reported_total: int | None = None
    is_end: bool | None = None


@dataclass(frozen=True)
class StoryCatalog:
    bookid: str
    chapters: tuple[CatalogChapter, ...]
    reported_total: int | None
    pages: tuple[CatalogPage, ...]
    complete: bool
    reasons: tuple[str, ...]


class StoryCatalogError(RuntimeError):
    def __init__(self, reason: str, detail: str, http_status: int | None = None):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail
        self.http_status = http_status


def _issue(reason: str, status: int | None = None) -> StoryCatalogError:
    # Response and transport exception strings may contain sensitive context.
    return StoryCatalogError(reason, "Reader catalog could not be verified", status)


def _checked_url(value: str, bookid: str) -> str:
    if not isinstance(value, str) or not value or any(ord(c) <= 32 or ord(c) == 127 for c in value):
        raise _issue("catalog_next_outside_book")
    try:
        url = urljoin(_ORIGIN + "/", value)
        parsed = urlsplit(url)
    except ValueError:
        raise _issue("catalog_next_outside_book") from None
    allowed = {
        "/km-indep-home-comm/catalog/" + bookid,
        "/km-indep-home/catalog/" + bookid + "/v2",
    }
    if (parsed.scheme != "https" or parsed.netloc != "api.zhihu.com"
            or parsed.path not in allowed or parsed.fragment):
        raise _issue("catalog_next_outside_book")
    return url


def _page_url(url: str) -> str:
    parsed = urlsplit(url)
    paging_fields = {"after_id", "before_id", "include_search_id", "need_boundary",
                     "limit", "offset"}
    query = urlencode([(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                       if key in paging_fields])
    return _ORIGIN + parsed.path + ("?" + query if query else "")


def _chapter(item: dict, bookid: str) -> CatalogChapter:
    section = item["section_id"]
    business = item.get("business_id")
    if business is None:
        business = bookid
    if (isinstance(section, bool) or not isinstance(section, (str, int))
            or not _IDENTIFIER.fullmatch(str(section))
            or isinstance(business, bool) or not isinstance(business, (str, int))
            or str(business) != bookid):
        raise _issue("catalog_identity_mismatch")
    title, index, locked = item.get("title", ""), item.get("idx"), item.get("is_lock")
    if (not isinstance(title, str)
            or index is not None and (isinstance(index, bool) or not isinstance(index, int))
            or locked is not None and not isinstance(locked, bool)):
        raise _issue("catalog_invalid_row")
    return CatalogChapter(bookid, str(section), title, index, locked)


def read_catalog(transport: Transport, bookid: str, timeout: float, limit: int, *,
                 max_pages: int = 100) -> StoryCatalog:
    """Return verified catalog metadata, retaining partial results on rejection.

    ``limit`` is the maximum UTF-8 response size in bytes per request. The Reader
    route uses pages of 20 rows. Invalid caller parameters raise ``ValueError``;
    transport, server, and pagination failures are recorded in ``reasons``.
    Unknown rows are recorded rather than silently allowing a complete result.
    """
    if not callable(transport):
        raise ValueError("transport must be callable")
    if not isinstance(bookid, str) or not _IDENTIFIER.fullmatch(bookid):
        raise ValueError("bookid must contain 1..32 ASCII decimal digits")
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not 0 < timeout <= 300 or not math.isfinite(timeout)):
        raise ValueError("timeout must be finite and greater than 0, at most 300")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive response byte limit")
    if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
        raise ValueError("max_pages must be a positive integer")

    url = _ORIGIN + "/km-indep-home-comm/catalog/" + bookid + "?" + urlencode({
        "include_search_id": 0, "need_boundary": 1, "limit": 20, "scene": "manuscript",
    })
    chapters: list[CatalogChapter] = []
    pages: list[CatalogPage] = []
    reasons: list[str] = []
    seen_urls: set[str] = set()
    seen_pages: set[tuple[str, ...]] = set()
    seen_chapters: dict[str, CatalogChapter] = {}
    total: int | None = None
    reached_end = False

    for page_number in range(max_pages):
        try:
            url = _checked_url(url, bookid)
            if url in seen_urls:
                raise _issue("catalog_repeated_url")
            seen_urls.add(url)
            try:
                status, raw = transport(url, None, {"Accept": "application/json"}, timeout)
            except Exception as error:
                status = getattr(error, "http_status", None)
                status = status if isinstance(status, int) and not isinstance(status, bool) else None
                pages.append(CatalogPage(_page_url(url), status))
                reason = ("catalog_response_too_large" if type(error).__name__ == "_ResponseTooLarge"
                          else "catalog_transport_error")
                raise _issue(reason, status) from None
            observed_status = status if isinstance(status, int) and not isinstance(status, bool) else None
            pages.append(CatalogPage(_page_url(url), observed_status))
            if observed_status is None:
                raise _issue("catalog_invalid_response")
            if status != 200:
                raise _issue("catalog_rejected", status)
            if not isinstance(raw, (str, bytes)):
                raise _issue("catalog_invalid_response", status)
            try:
                size = len(raw.encode("utf-8")) if isinstance(raw, str) else len(raw)
            except UnicodeError:
                raise _issue("catalog_invalid_response", status) from None
            if size > limit:
                raise _issue("catalog_response_too_large", status)
            try:
                payload = json.loads(raw)
            except (ValueError, UnicodeError, RecursionError):
                raise _issue("catalog_invalid_response", status) from None
            if not isinstance(payload, dict):
                raise _issue("catalog_invalid_response", status)
            if payload.get("error") is not None:
                raise _issue("catalog_rejected", status)
            data = payload.get("data")
            if not isinstance(data, list):
                raise _issue("catalog_invalid_response", status)
            pages[-1] = replace(pages[-1], row_count=len(data))
            paging = payload.get("paging")
            if not isinstance(paging, dict):
                raise _issue("catalog_missing_paging", status)
            reported = paging.get("total")
            if isinstance(reported, bool) or not isinstance(reported, int) or reported < 0:
                raise _issue("catalog_missing_total", status)
            is_end = paging.get("is_end")
            pages[-1] = replace(pages[-1], reported_total=reported,
                                is_end=is_end if isinstance(is_end, bool) else None)
            if total is not None and total != reported:
                raise _issue("catalog_total_changed", status)
            total = reported
            if not isinstance(is_end, bool):
                raise _issue("catalog_invalid_is_end", status)
            if "is_first" in paging and not isinstance(paging["is_first"], bool):
                raise _issue("catalog_invalid_is_first", status)
            if page_number == 0 and paging.get("is_first") is False:
                reasons.append("catalog_not_first_page")

            current: dict[str, CatalogChapter] = {}
            page_ids = []
            for item in data:
                if not isinstance(item, dict) or item.get("section_id") is None:
                    reasons.append("catalog_unknown_row")
                    continue
                chapter = _chapter(item, bookid)
                page_ids.append(chapter.section_id)
                previous = current.get(chapter.section_id) or seen_chapters.get(chapter.section_id)
                if previous is not None and previous != chapter:
                    raise _issue("catalog_conflicting_chapter", status)
                if chapter.section_id in current:
                    reasons.append("catalog_duplicate_chapter")
                current[chapter.section_id] = chapter
            signature = tuple(page_ids)
            if signature and signature in seen_pages:
                raise _issue("catalog_repeated_page", status)
            seen_pages.add(signature)
            added = 0
            for chapter in current.values():
                if chapter.section_id not in seen_chapters:
                    seen_chapters[chapter.section_id] = chapter
                    chapters.append(chapter)
                    added += 1
            pages[-1] = replace(pages[-1], chapter_count=added)
            if is_end:
                reached_end = True
                break
            if not current:
                raise _issue("catalog_empty_page", status)
            next_url = paging.get("next")
            if not isinstance(next_url, str) or not next_url:
                raise _issue("catalog_missing_next", status)
            url = _checked_url(next_url, bookid)
        except StoryCatalogError as error:
            reasons.append(error.reason)
            break
    else:
        reasons.append("catalog_page_limit")

    if total is not None and len(chapters) != total:
        reasons.append("catalog_total_mismatch")
    if not chapters:
        reasons.append("catalog_empty")
    unique_reasons = tuple(dict.fromkeys(reasons))
    return StoryCatalog(bookid, tuple(chapters), total, tuple(pages),
                        reached_end and bool(chapters) and not unique_reasons, unique_reasons)
