"""免费阅读中转，独立于需要 Key 的 QQ 阅读下载服务。"""
from __future__ import annotations

import asyncio
import base64
import binascii
import ipaddress
import json
import logging
import re
import time
from collections import OrderedDict
from urllib.parse import urlsplit, urlunsplit

from aiohttp import web

from . import 书源平台, 书源检索
from 功能文件.管理功能.小说功能.功能.文本处理 import 格式化小说字数

日志 = logging.getLogger(__name__)
路径 = "/legado/v1"
平台表 = {"all": "聚合搜索", **书源检索.平台表}
书源名称 = {k: v + (" · 仅书目" if k in 书源检索.仅书目平台 else "") for k, v in 平台表.items()}
响应头 = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
       "X-Content-Type-Options": "nosniff"}


def 规范公网地址(value):
    """只使用管理员保存的地址；不信任读者提交的 Host、代理头或跳转参数。"""
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        url = urlsplit(raw)
        host = url.hostname or ""
        port = url.port
        if (len(raw) > 512 or url.scheme not in {"http", "https"} or not host
                or url.username is not None or url.password is not None or "?" in raw or "#" in raw
                or re.search(r"[\s\x00-\x1f\x7f]", raw) or port == 0):
            raise ValueError
        if ":" in host:
            host = "[" + str(ipaddress.IPv6Address(host)) + "]"
        else:
            host = host.encode("idna").decode("ascii").lower()
            if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                       for part in host.split(".")):
                raise ValueError
        prefix = url.path.rstrip("/")
        if prefix and (not re.fullmatch(r"(?:/[A-Za-z0-9._~-]+)+", prefix)
                       or any(part in {".", ".."} for part in prefix.split("/"))
                       or 路径 in prefix):
            raise ValueError
        netloc = host + (f":{port}" if port else "")
        return urlunsplit((url.scheme, netloc, prefix, "", ""))
    except ValueError:
        raise ValueError("请填写完整 HTTP 或 HTTPS 地址，可含端口和路径，不能带账号、参数或片段") from None


def 生成书源(base, platform, *, enabled=True):
    root = base + 路径 + "/" + platform
    fields = {"name": "$.name", "author": "$.author", "kind": "$.kind",
              "wordCount": "$.words", "intro": "$.intro"}
    return {
        "bookSourceName": "馒头 · " + 书源名称[platform],
        "bookSourceUrl": root + "/source.json", "bookSourceGroup": "馒头阅读",
        "bookSourceType": 0, "enabled": enabled, "enabledExplore": False,
        "enabledCookieJar": False, "customOrder": list(平台表).index(platform),
        "bookSourceComment": ("仅提供公开书目和目录，暂无公开正文" if platform in 书源检索.仅书目平台
                              else "免费中转 · 仅公开章节 · 同名书按平台分列"),
        "searchUrl": root + "/search?q={{key}}&page={{page}}",
        "ruleSearch": {**fields, "bookList": "$.books[*]", "bookUrl": "$.bookUrl"},
        "ruleBookInfo": {**fields, "tocUrl": "$.tocUrl", "lastChapter": "$.lastChapter"},
        "ruleToc": {"chapterList": "$.chapters[*]", "chapterName": "$.title", "chapterUrl": "$.url"},
        "ruleContent": {"content": "$.content"},
    }


def _json(data, status=200, *, filename=None):
    headers = 响应头.copy()
    if filename:
        headers["Content-Disposition"] = f'attachment; filename="{filename}.json"'
    return web.Response(body=json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(),
                        content_type="application/json", charset="utf-8", headers=headers, status=status)


def _错误(status, message):
    return _json({"error": message}, status)


def _编码(bid):
    return base64.urlsafe_b64encode(bid.encode("ascii")).decode("ascii").rstrip("=")


def _解码(platform, encoded):
    if not re.fullmatch(r"[0-9A-Za-z_-]{1,248}", encoded):
        return ""
    try:
        bid = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("ascii")
    except (ValueError, binascii.Error):
        return ""
    return bid if 书源检索.有效书号(platform, bid) and _编码(bid) == encoded else ""


def _展示(platform, info):
    name = 平台表[platform]
    title = 书源检索.展示文字(info.get("title"), 256)
    words = info.get("word_count") or info.get("words_num") or info.get("words")
    intro = 书源检索.展示文字(info.get("intro") or info.get("abstract"), 2500)
    if platform in 书源检索.仅书目平台:
        name += "·仅书目"
        intro = "仅提供公开书目和目录，暂无公开正文。\n" + intro
    return {"name": f"{title}【{name}】", "author": 书源检索.展示文字(info.get("author"), 128) or "未知",
            "kind": name + " · " + (书源检索.展示文字(info.get("status"), 16) or "未知"),
            "words": 格式化小说字数(words) if words else "",
            "intro": intro}


class _繁忙(Exception):
    pass


class _暂缓(Exception):
    pass


class 书源服务:
    """一个监听实例共用有界缓存，同一请求只取一次，不在服务器生成小说文件。"""

    def __init__(self, 读取地址):
        self.读取地址 = 读取地址
        self.缓存 = OrderedDict()
        self.总量 = 0
        self.在途 = {}
        self.稍后重试 = OrderedDict()
        self.搜索位 = asyncio.Semaphore(20)
        self.目录位 = asyncio.Semaphore(6)
        self.正文位 = asyncio.Semaphore(10)
        self.停止 = False

    async def 关闭(self, app):
        self.停止 = True
        tasks = list(self.在途.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self.缓存.clear()
        self.稍后重试.clear()
        self.总量 = 0

    async def _加载(self, key, worker, gate, ttl):
        async with gate:
            result = await worker()
        if isinstance(result, 书源平台.书籍):
            size = 4096 + len(result.目录) * 2048
        elif isinstance(result, list):
            size = 1024 + len(result) * 2048
        else:
            size = 256 + 4 * len(result)
        if size <= 32 * 1024 * 1024:
            while self.缓存 and (len(self.缓存) >= 1024 or self.总量 + size > 64 * 1024 * 1024):
                _, (_, _, old) = self.缓存.popitem(last=False)
                self.总量 -= old
            self.缓存[key] = (time.monotonic() + ttl, result, size)
            self.总量 += size
        return result

    def _提交(self, key, worker, gate, timeout, ttl):
        if self.停止:
            raise _繁忙
        if key in self.缓存:
            expires, value, size = self.缓存[key]
            if time.monotonic() < expires:
                self.缓存.move_to_end(key)
                ready = asyncio.get_running_loop().create_future()
                ready.set_result(value)
                return ready
            del self.缓存[key]
            self.总量 -= size
        if key not in self.在途:
            if gate is self.搜索位:
                until = max(self.稍后重试.get(key[:2], 0), self.稍后重试.get(key, 0))
                if until > time.monotonic():
                    raise _暂缓
            # 聚合搜索不能挤占目录和正文的全部等待位置。排队也计入超时。
            if len(self.在途) >= (120 if gate is self.搜索位 else 160):
                raise _繁忙

            async def load():
                try:
                    return await asyncio.wait_for(self._加载(key, worker, gate, ttl), timeout)
                except Exception as exc:
                    if gate is self.搜索位:
                        # 复搜时不连续请求刚失败的平台，尤其是上游已明确拒绝的情形。
                        denied = getattr(exc, "http_status", None) in {401, 403, 429}
                        retry_key = key[:2] if denied else key
                        self.稍后重试[retry_key] = time.monotonic() + (60 if denied else 10)
                        self.稍后重试.move_to_end(retry_key)
                        if len(self.稍后重试) > 256:
                            self.稍后重试.popitem(last=False)
                    raise

            task = asyncio.create_task(load())
            self.在途[key] = task

            def done(finished):
                self.在途.pop(key, None)
                if not finished.cancelled():
                    finished.exception()

            task.add_done_callback(done)
        return self.在途[key]

    async def 搜索(self, base, platform, keyword):
        codes = list(书源检索.平台表) if platform == "all" else [platform]
        # 优先启动分页或初始化较慢的平台。展示顺序始终按平台表，与网络先后无关。
        slow = {"zhihu", "fkzs", "wutong", "qidian", "stv", "kujiang"}
        tasks = {}
        busy = False
        for code in sorted(codes, key=lambda k: k not in slow):
            key = ("search", code, keyword)
            try:
                tasks[code] = self._提交(
                    key, lambda k=code: 书源检索.单站搜索(k, keyword),
                    self.搜索位, 12, 90)
            except _暂缓:
                continue
            except _繁忙:
                busy = True
        if not tasks:
            if busy:
                raise _繁忙
            return _错误(502, "平台暂不可用，请稍后再试或切换平台")

        def 成功(t):
            return t is not None and t.done() and not t.cancelled() and t.exception() is None

        if platform == "all":
            # 首次搜索只等首批。慢站继续填入各自的缓存，复搜和单站检索均可复用。
            ready = [t for t in tasks.values() if 成功(t)]
            if len(ready) < len(codes) * 0.6 or not any(t.result() for t in ready):
                deadline = time.monotonic() + 6
                _, pending = await asyncio.wait(tasks.values(), timeout=1.8)
                # 生僻关键词不提前报空，继续等到有结果、全部结束或总预算耗尽。
                while pending and not any(成功(t) and t.result() for t in tasks.values()):
                    left = deadline - time.monotonic()
                    if left <= 0:
                        break
                    _, pending = await asyncio.wait(pending, timeout=left, return_when=asyncio.FIRST_COMPLETED)
        else:
            await asyncio.shield(tasks[platform])
        good = [tasks[k].result() for k in codes if 成功(tasks.get(k))]
        if not good:
            if busy:
                raise _繁忙
            if any(not t.done() for t in tasks.values()):
                raise asyncio.TimeoutError
            raise RuntimeError("搜索失败")
        failed = [平台表[k] for k in codes if k not in tasks or (tasks[k].done() and not 成功(tasks[k]))]
        pending = [平台表[k] for k in codes if k in tasks and not tasks[k].done()]
        books = []
        for row in 书源检索.汇总书目(keyword, good):
            code = row["platform"]
            url = f"{base}{路径}/{code}/book/{_编码(row['id'])}"
            books.append({**_展示(code, row), "bookUrl": url, "platform": 平台表[code]})
        return _json({"books": books, "unavailable": failed, "pending": pending})

    async def 处理(self, request):
        base = self.读取地址()
        if not base:
            return _错误(404, "书源未开启")
        params = request.match_info
        platform = params.get("platform", "")
        op = request.path.rsplit("/", 1)[-1]
        if not platform:
            if request.query:
                return _错误(400, "不支持额外参数")
            return _json([生成书源(base, k, enabled=k == "all") for k in 平台表],
                         filename="mantou-sources")
        if platform not in 平台表:
            return _错误(404, "找不到该平台")
        if "bid" not in params and op == "search":
            if (set(request.query) - {"q", "page"} or len(request.query) != len(set(request.query))
                    or not re.fullmatch("[1-9][0-9]{0,4}", request.query.get("page", "1"))):
                return _错误(400, "搜索参数无效")
            try:
                keyword = 书源检索.规范关键词(request.query.get("q", ""))
            except ValueError as e:
                return _错误(400, str(e))
            if request.query.get("page", "1") != "1":
                return _json({"books": []})
            work = self.搜索(base, platform, keyword)
        else:
            if request.query:
                return _错误(400, "不支持额外参数")
            if "bid" not in params:
                return _json([生成书源(base, platform)], filename="mantou-" + platform)
            bid = _解码(platform, params["bid"])
            if not bid:
                return _错误(404, "书籍编号无效")
            work = self.阅读(base, platform, bid, params["bid"], params.get("part"), params.get("cid"))
        try:
            response = await asyncio.wait_for(work, 24)
            if self.读取地址() != base:
                return _错误(404, "书源设置已变化")
            return response
        except 书源平台.暂无公开章节:
            return _错误(404, "该书或章节暂未提供公开文字内容")
        except _繁忙:
            return _错误(503, "服务繁忙，请稍后再试")
        except asyncio.TimeoutError:
            return _错误(504, "平台响应超时，请稍后再试")
        except Exception as exc:
            日志.warning("阅读书源请求失败：平台=%s，错误类型=%s", platform, type(exc).__name__)
            return _错误(502, "平台暂时无法提供内容，请稍后重试或选择其他平台")

    async def 阅读(self, base, platform, bid, encoded, part, cid):
        if cid and platform in 书源检索.仅书目平台:
            return _错误(404, "该平台仅提供公开书目和目录")
        book = await asyncio.shield(self._提交(
            ("toc", platform, bid), lambda: 书源平台.取书籍(platform, bid), self.目录位, 18, 180))
        root = f"{base}{路径}/{platform}"
        if part == "book":
            last = next(reversed(book.目录.values()))
            return _json({**_展示(platform, book.信息), "lastChapter": last["title"],
                          "tocUrl": f"{root}/toc/{encoded}"})
        if part == "toc":
            return _json({"chapters": [
                {"title": ch["title"], "url": f"{root}/chapter/{encoded}/{key}"}
                for key, ch in book.目录.items()]})
        if cid not in book.目录:
            raise 书源平台.暂无公开章节
        body = await asyncio.shield(self._提交(
            ("text", platform, bid, cid), lambda: 书源平台.取正文(platform, bid, book, cid),
            self.正文位, 18, 150))
        return _json({"title": book.目录[cid]["title"], "content": body})


def 注册路由(app, 后端):
    def 读取地址():
        config = 后端.已保存的书源配置()
        if 后端._读取插件配置值(config, "legado_settings", "legado_enabled", False) is not True:
            return ""
        try:
            return 规范公网地址(后端._读取插件配置值(config, "legado_settings", "legado_base_url", ""))
        except ValueError:
            return ""

    service = 书源服务(读取地址)
    for suffix in ("/sources.json", "/{platform}/source.json", "/{platform}/search",
                   "/{platform}/{part:book|toc}/{bid}", "/{platform}/chapter/{bid}/{cid:[a-f0-9]{24}}"):
        app.router.add_get(路径 + suffix, service.处理, allow_head=False)
    app.on_cleanup.append(service.关闭)
