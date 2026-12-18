"""Sáng Tác Việt App 协议、小说、独立账号和可关闭的在线/奖励任务。"""

from __future__ import annotations

from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用, 创建平台缓存调用

_平台同步调用 = 创建平台同步调用('STV')

import asyncio
import hashlib
import html
import ipaddress
import json
import re
import ssl
import sys as _sys
import time
import unicodedata
from collections import deque
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from http.cookies import SimpleCookie
from typing import Any, AsyncIterator, Callable
from urllib.parse import urlencode

import aiohttp
from yarl import URL

BASE = "https://sangtacviet.app"
_DOMAIN = "sangtacviet.app"
_LEGACY_BASE = "https://sangtacviet.com"
_COOKIE_DOMAINS = frozenset({_DOMAIN, "sangtacviet.com"})
UA = (
    "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "x-stv-transport": "app",
    "x-requested-with": "com.sangtacviet.mobilereader",
    "Referer": BASE + "/app.v2.php",
    "Accept": "*/*",
    "Accept-Language": "vi-VN,vi;q=0.9",
}
_PATHS = {
    "/", "/index.php", "/mobile/userinfo.php", "/mobile/jsonify.php",
    "/mobile/bookinfo.php", "/io/searchtp/searchBooks", "/user/0/",
    "/io/grantcontext/context", "/io/user/online", "/io/userinfo/getuseritems",
}
# 首次合并时接手旧模块的在途连接与冷却；以后重载继续复用本模块字典。
_旧协议模块 = _sys.modules.get(__package__ + ".STV协议")
_CONNECTION_POOLS = globals().get(
    "_CONNECTION_POOLS", getattr(_旧协议模块, "_CONNECTION_POOLS", {}),
)
_ACCOUNT_QUERY_TIMEOUTS = (30.0, 60.0)
_ACCOUNT_QUERY_RETRY_DELAY = 0.5
_CHAPTER_DOWNLOAD_GATES = globals().get(
    "_CHAPTER_DOWNLOAD_GATES", getattr(_旧协议模块, "_CHAPTER_DOWNLOAD_GATES", {}),
)
_PROXY_POOLS = globals().get(
    "_PROXY_POOLS", getattr(_旧协议模块, "_PROXY_POOLS", {}),
)
STV_DOWNLOAD_CONCURRENCY = 200
STV_DOWNLOAD_REQUEST_INTERVAL = 0.9
_CHAPTER_DOWNLOAD_ATTEMPTS = 3
_CHAPTER_KEY_ATTEMPTS = 12
_REQUEST_GET_ATTEMPTS = 12
_CHAPTER_DOWNLOAD_MAX_WAIT = 60.0
_CHAPTER_DOWNLOAD_BUDGET = 120.0
_CHAPTER_KEY_BUDGET = 300.0
_CHAPTER_KEY_PATH = "/io/grantcontext/context"
_CHAPTER_READ_PATH = "/"
# 免费代理平台：ProxyScrape、proxifly（jsDelivr 镜像）、TheSpeedX/PROXY-List。仅使用可校验证书的 HTTP 代理。
STV_PROXY_SOURCES = (
    "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies"
    "&protocol=http&proxy_format=ipport&format=text&anonymity=all&timeout=10000",
    "https://openproxylist.xyz/http.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt",
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/http.txt",
    "https://raw.githubusercontent.com/zloi-user/hideip.me/main/https.txt",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/protocols/http/data.txt",
)
STV_PROXY_CHECK_PATH = "/mobile/bookinfo.php?host=qidian&hid=1041637443"
STV_PROXY_PER_PROXY_CONCURRENCY = 1
STV_PROXY_MIN_INTERVAL = 2.0
STV_PROXY_TARGET_LIVE = 300
STV_PROXY_VALIDATE_CONCURRENCY = 500
STV_PROXY_VALIDATE_TIMEOUT = 12.0
STV_PROXY_LIVE_MAX_AGE = 300.0
STV_PROXY_REVALIDATE_AGE = 90.0
STV_PROXY_COOLDOWN = 300.0
STV_PROXY_REFRESH_INTERVAL = 120.0
STV_PROXY_IDLE_TIMEOUT = 300.0
STV_PROXY_ACQUIRE_TIMEOUT = 30.0
STV_PROXY_FIRST_ACQUIRE_TIMEOUT = 60.0
STV_PROXY_SOURCE_TIMEOUT = 25.0
STV_PROXY_MAX_CANDIDATES = 40000


def _acquire_connector() -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    pool = _CONNECTION_POOLS.get(loop)
    if pool is None or pool["connector"].closed or pool["connector"].limit != STV_DOWNLOAD_CONCURRENCY:
        if pool is not None and not pool["connector"].closed and pool["users"] == 0:
            loop.create_task(_close_idle_connector(pool))
        pool = {"loop": loop, "connector": aiohttp.TCPConnector(
            limit=STV_DOWNLOAD_CONCURRENCY, limit_per_host=STV_DOWNLOAD_CONCURRENCY,
            ttl_dns_cache=300, keepalive_timeout=30,
        ), "users": 0, "idle": None}
        _CONNECTION_POOLS[loop] = pool
    if pool["idle"] is not None:
        pool["idle"].cancel()
        pool["idle"] = None
    pool["users"] += 1
    return pool


def _release_connector(pool: dict[str, Any]) -> None:
    pool["users"] -= 1
    if pool["users"] == 0 and not pool["loop"].is_closed():
        pool["idle"] = pool["loop"].call_later(
            30, lambda: pool["loop"].create_task(_close_idle_connector(pool)),
        )


async def _close_idle_connector(expected: dict[str, Any] | None = None) -> None:
    loop = asyncio.get_running_loop()
    pool = expected if expected is not None else _CONNECTION_POOLS.get(loop)
    if pool is not None and pool["users"] == 0:
        if _CONNECTION_POOLS.get(loop) is pool:
            _CONNECTION_POOLS.pop(loop, None)
        if pool["idle"] is not None:
            pool["idle"].cancel()
        await pool["connector"].close()


class STVError(RuntimeError):
    def __init__(self, category: str, http_status: int | None = None, code: Any = None,
                 *, retry_after: float | None = None):
        self.category = category
        self.http_status = http_status
        value = str(code) if isinstance(code, (str, int)) and not isinstance(code, bool) else ""
        self.code = value if re.fullmatch(r"-?\d{1,12}", value) else None
        self.retry_after = retry_after
        super().__init__(category)


# 旧会话仍可能在收尾；使其异常与当前账号/下载处理使用同一类型。
if _旧协议模块 is not None:
    _旧协议模块.STVError = STVError
del _旧协议模块


def _retry_after_seconds(value: Any, server_date: Any = None) -> float | None:
    if not isinstance(value, str) or len(value) > 128:
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9]+", value):
        return float(value)
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is not None:
            target = parsed.timestamp()
            delay = max(0.0, target - time.time())
            if isinstance(server_date, str) and len(server_date) <= 128:
                try:
                    date = parsedate_to_datetime(server_date)
                    if date.tzinfo is not None:
                        delay = max(delay, target - date.timestamp())
                except (ValueError, TypeError, OverflowError):
                    pass
            return delay
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def _proxy_failure(exc: STVError) -> bool:
    if exc.category in {"network_error", "timeout", "rate_limited"}:
        return True
    return (
        exc.category in {"http_error", "operation_unconfirmed"}
        and exc.http_status in {403, 407, 408, 429, 502, 503, 504}
    )


class _ProxyPool:
    """免费代理列表拉取、验证、轮换与冷却；同一事件循环内共享。"""

    def __init__(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self.live: dict[str, float] = {}
        self.active: dict[str, int] = {}
        self.next_use: dict[str, float] = {}
        self.failed_until: dict[str, float] = {}
        self.candidates: deque[str] = deque()
        self.candidate_set: set[str] = set()
        self.task: asyncio.Task | None = None
        self.fetch_task: asyncio.Task | None = None
        self.last_used = time.monotonic()
        self.last_source_fetch = 0.0
        self.ever_live = False
        self.event = asyncio.Event()

    def ensure_worker(self) -> None:
        if self.task is None or self.task.done():
            self._prune_live(time.monotonic())
            if not self.live:
                self.last_source_fetch = 0.0
            self.task = self.loop.create_task(self._worker())

    def _prune_live(self, now: float) -> None:
        stale = [
            proxy for proxy, stamp in self.live.items()
            if now - stamp > STV_PROXY_LIVE_MAX_AGE and self.active.get(proxy, 0) <= 0
        ]
        for proxy in stale:
            self.live.pop(proxy, None)
            self.active.pop(proxy, None)
            self.next_use.pop(proxy, None)

    def try_acquire(self) -> str | None:
        now = time.monotonic()
        self._prune_live(now)
        best, best_key = None, None
        for proxy, stamp in self.live.items():
            if self.failed_until.get(proxy, 0.0) > now:
                continue
            if self.next_use.get(proxy, 0.0) > now:
                continue
            current = self.active.get(proxy, 0)
            if current >= STV_PROXY_PER_PROXY_CONCURRENCY:
                continue
            key = (current, -stamp)
            if best_key is None or key < best_key:
                best, best_key = proxy, key
        if best is None:
            return None
        self.active[best] = best_key[0] + 1
        self.next_use[best] = now + STV_PROXY_MIN_INTERVAL
        return best

    async def acquire(self, timeout: float) -> str | None:
        self.last_used = time.monotonic()
        self.ensure_worker()
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            proxy = self.try_acquire()
            if proxy is not None:
                return proxy
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self.ensure_worker()
            self.event.clear()
            proxy = self.try_acquire()
            if proxy is not None:
                return proxy
            try:
                await asyncio.wait_for(self.event.wait(), timeout=min(remaining, 1.0))
            except asyncio.TimeoutError:
                pass

    def release(self, proxy: str | None, ok: bool) -> None:
        if proxy is None:
            return
        current = self.active.get(proxy, 0) - 1
        if current > 0:
            self.active[proxy] = current
        else:
            self.active.pop(proxy, None)
        now = time.monotonic()
        if ok:
            if proxy in self.live:
                self.live[proxy] = now
        else:
            self.live.pop(proxy, None)
            self.next_use.pop(proxy, None)
            self.failed_until[proxy] = now + STV_PROXY_COOLDOWN
        self.event.set()

    async def _fetch_sources(self) -> None:
        self.last_source_fetch = time.monotonic()
        async with aiohttp.ClientSession(
            headers={"User-Agent": UA},
            timeout=aiohttp.ClientTimeout(total=STV_PROXY_SOURCE_TIMEOUT),
        ) as session:
            async def fetch(url: str) -> list[str]:
                try:
                    async with session.get(url, allow_redirects=True) as response:
                        if response.status != 200:
                            return []
                        text = await response.text(errors="ignore")
                except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                    return []
                if len(text) > 4 * 1024 * 1024:
                    return []
                found = []
                for raw in text.splitlines():
                    line = raw.strip()
                    if line.startswith("http://"):
                        line = line[7:]
                    elif line.startswith("https://"):
                        line = line[8:]
                    match = re.fullmatch(r"(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})(?::.*)?", line)
                    if match is None:
                        continue
                    try:
                        address = ipaddress.ip_address(match.group(1))
                        port = int(match.group(2))
                    except ValueError:
                        continue
                    if address.version != 4 or not address.is_global or not 0 < port < 65536:
                        continue
                    found.append(f"http://{address}:{port}")
                return found

            groups = await asyncio.gather(*(fetch(url) for url in STV_PROXY_SOURCES))
        now = time.monotonic()
        fresh: list[str] = []
        for group in groups:
            for proxy in group:
                if (
                    proxy in self.live or proxy in self.candidate_set
                    or self.failed_until.get(proxy, 0.0) > now
                ):
                    continue
                fresh.append(proxy)
                self.candidate_set.add(proxy)
        # 最新列表放到队首，优先验证本次平台的代理。
        for proxy in reversed(fresh):
            self.candidates.appendleft(proxy)
        while len(self.candidate_set) > STV_PROXY_MAX_CANDIDATES and self.candidates:
            dropped = self.candidates.pop()
            self.candidate_set.discard(dropped)
        added = len(fresh)
        # 列表源全部失败或没有新候选时 30 秒后重试，避免长时间空池。
        self.last_source_fetch = (
            now if added else max(0.0, now - STV_PROXY_REFRESH_INTERVAL + 30.0)
        )

    def _maybe_start_fetch(self, now: float) -> None:
        if self.fetch_task is not None and not self.fetch_task.done():
            return
        if len(self.live) < STV_PROXY_TARGET_LIVE and now - self.last_source_fetch >= STV_PROXY_REFRESH_INTERVAL:
            self.last_source_fetch = now
            self.fetch_task = self.loop.create_task(self._fetch_sources())

    async def _validate(
        self, session: aiohttp.ClientSession, batch: list[str], *, existing: bool = False,
    ) -> None:
        semaphore = asyncio.Semaphore(STV_PROXY_VALIDATE_CONCURRENCY)

        async def check(proxy: str) -> None:
            async with semaphore:
                ok = False
                try:
                    async with session.get(
                        BASE + STV_PROXY_CHECK_PATH, proxy=proxy, allow_redirects=False,
                        timeout=aiohttp.ClientTimeout(total=STV_PROXY_VALIDATE_TIMEOUT),
                    ) as response:
                        if response.status == 200:
                            body = await response.content.read(4096)
                            ok = body.lstrip().startswith(b"{")
                except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                    ok = False
                now = time.monotonic()
                if ok:
                    self.live[proxy] = now
                    self.active.setdefault(proxy, 0)
                    self.failed_until.pop(proxy, None)
                    self.ever_live = True
                    self.event.set()
                else:
                    if existing:
                        self.live.pop(proxy, None)
                        self.next_use.pop(proxy, None)
                        if not self.active.get(proxy):
                            self.active.pop(proxy, None)
                    self.failed_until[proxy] = now + STV_PROXY_COOLDOWN

        tasks = [asyncio.create_task(check(proxy)) for proxy in batch]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _worker(self) -> None:
        session = None
        current = asyncio.current_task()

        def client_session() -> aiohttp.ClientSession:
            nonlocal session
            if session is None or session.closed:
                connector = aiohttp.TCPConnector(
                    limit=STV_PROXY_VALIDATE_CONCURRENCY,
                    limit_per_host=STV_PROXY_VALIDATE_CONCURRENCY,
                    ttl_dns_cache=300, force_close=True,
                )
                session = aiohttp.ClientSession(
                    headers=HEADERS, connector=connector,
                    timeout=aiohttp.ClientTimeout(total=STV_PROXY_VALIDATE_TIMEOUT),
                )
            return session

        try:
            while True:
                now = time.monotonic()
                self._prune_live(now)
                if not self.active and now - self.last_used > STV_PROXY_IDLE_TIMEOUT:
                    break
                self._maybe_start_fetch(now)
                if len(self.live) < STV_PROXY_TARGET_LIVE and self.candidates:
                    batch = []
                    while self.candidates and len(batch) < STV_PROXY_VALIDATE_CONCURRENCY:
                        proxy = self.candidates.popleft()
                        self.candidate_set.discard(proxy)
                        if proxy in self.live or self.failed_until.get(proxy, 0.0) > time.monotonic():
                            continue
                        batch.append(proxy)
                    if not batch:
                        continue
                    await self._validate(client_session(), batch)
                    continue
                stale_live = [
                    proxy for proxy, stamp in self.live.items()
                    if now - stamp > STV_PROXY_REVALIDATE_AGE and self.active.get(proxy, 0) <= 0
                ]
                if stale_live:
                    await self._validate(
                        client_session(), stale_live[:STV_PROXY_VALIDATE_CONCURRENCY], existing=True,
                    )
                    continue
                for proxy in [key for key, stamp in self.failed_until.items() if stamp <= now]:
                    self.failed_until.pop(proxy, None)
                await asyncio.sleep(2.0)
        except asyncio.CancelledError:
            raise
        except Exception:
            # 后台拉取失败不影响正在等待的请求，下次取用会重建任务。
            pass
        finally:
            if self.fetch_task is not None and not self.fetch_task.done():
                self.fetch_task.cancel()
                await asyncio.gather(self.fetch_task, return_exceptions=True)
            if session is not None:
                await session.close()
            if not self.active:
                self.live.clear()
                self.next_use.clear()
            if self.task is current:
                self.task = None
            self.event.set()


def _identity(host: Any, bookid: Any) -> tuple[str, str]:
    host, bookid = str(host or "").strip(), str(bookid or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", host) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", bookid):
        raise STVError("invalid_input")
    return host, bookid


def _item_id(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise STVError("invalid_input")
    value = str(value).strip()
    if not value or len(value) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise STVError("invalid_input")
    return value


def _html_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    value = re.sub(r"(?i)<br\s*/?>", "\n", value)
    value = re.sub(r"(?i)</(?:p|div)\s*>", "\n\n", value)
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip()


def _js_eval(source: str, expression: str | None, data: dict[str, Any] | None = None) -> str:
    """独立无宿主绑定的 JS 环境；网络、文件和 Python 回调均不可用。"""
    try:
        import quickjs
    except ImportError as exc:
        raise STVError("js_runtime_missing") from exc
    try:
        program = POLYFILL + "\n" + MOCK_ENV.replace("__UA__", json.dumps(UA))
        if data is not None:
            program += "\nvar x=" + json.dumps(data, ensure_ascii=True) + ";"
        if expression is None:
            # App 读取 eval 的返回值；当前脚本也可能通过 reader 的 getter 提供密钥。
            program += (
                "\nvar __keyResult = eval(" + json.dumps(source, ensure_ascii=True) + ");\n"
                "typeof __keyResult === 'undefined' && typeof __registered.chapterkey === 'function'"
                " ? __registered.chapterkey.call(app.reader) : __keyResult;"
            )
        else:
            program += "\n" + source + "\n" + expression
        # Windows 由 quickjs-ng 提供相同 API，避免旧 MiniRacer 在实测脚本中耗满时限。
        context = quickjs.Context()
        context.set_memory_limit(96 * 1024 * 1024)
        context.set_max_stack_size(2 * 1024 * 1024)
        context.set_time_limit(5)
        result = context.eval(program)
        if not isinstance(result, str):
            raise STVError("invalid_response")
        return result
    except STVError:
        raise
    except Exception as exc:
        raise STVError("js_decode_failed") from exc


async def _run_js(source: str, expression: str | None, data: dict[str, Any] | None = None) -> str:
    async def execute() -> tuple[bool, Any]:
        try:
            return True, await _平台同步调用(_js_eval, source, expression, data)
        except Exception as exc:
            return False, exc

    # 在线程协程内收集异常，避免 Python 3.14 shield 的取消回调提前记录异常栈。
    worker = asyncio.create_task(execute())
    try:
        success, result = await asyncio.shield(worker)
    except asyncio.CancelledError:
        # JS 本身有 5 秒上限；退出会话前回收线程，避免取消后悬挂执行。
        while not worker.done():
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                continue
        raise
    if not success:
        raise result
    return result


class STVClient:
    """一次会话保存一个账号的 Cookie；正文 key 与 readcontextid 始终成对使用。"""

    def __init__(self, cookies: list[dict[str, Any]] | None = None, uid: str = "",
                 *, chapter_download: bool = False, public_reader: bool = False):
        if public_reader and (cookies or uid):
            raise STVError("invalid_input")
        if uid and not re.fullmatch(r"[1-9]\d*", str(uid)):
            raise STVError("invalid_input")
        self.uid = str(uid)
        self._initial_cookies = list(cookies or [])
        self.session: aiohttp.ClientSession | None = None
        self._connection_pool: dict[str, Any] | None = None
        self._reading_lock = asyncio.Lock()
        self._key_target: tuple[str, str] | None = None
        self._key = ""
        self._key_context = ""
        self._reward_offer: tuple[str, float] | None = None
        self.mutation_guard = None
        self._public_reader = public_reader
        self._chapter_download = chapter_download or public_reader

    async def __aenter__(self) -> STVClient:
        jar = aiohttp.CookieJar()
        for item in self._initial_cookies:
            if not isinstance(item, dict):
                raise STVError("invalid_cookie")
            name, value = item.get("name"), item.get("value")
            domain = str(item.get("domain") or "sangtacviet.com").lstrip(".")
            path = str(item.get("path") or "/")
            if (
                not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", name)
                or not isinstance(value, str) or len(value) > 16384
                or any(ord(c) < 32 or ord(c) == 127 for c in value)
                or domain not in _COOKIE_DOMAINS or not path.startswith("/") or len(path) > 300
                or name in {"readcontextid", "transmode", "foreignlang"}
            ):
                raise STVError("invalid_cookie")
            cookie = SimpleCookie()
            cookie[name] = value
            # 官方 App 在已确认的域名间携带同一登录态；旧会话仅定向迁至当前网关。
            cookie[name]["domain"] = _DOMAIN
            cookie[name]["path"] = path
            cookie[name]["secure"] = bool(item.get("secure", True))
            if item.get("expires"):
                cookie[name]["expires"] = str(item["expires"])
            jar.update_cookies(cookie, response_url=URL(BASE + path))
        jar.update_cookies({"mac_tt": "true", "transmode": "chinese", "foreignlang": "vi"}, response_url=URL(BASE))
        self._connection_pool = _acquire_connector()
        try:
            self.session = aiohttp.ClientSession(
                headers=HEADERS, cookie_jar=jar,
                connector=self._connection_pool["connector"], connector_owner=False,
                timeout=aiohttp.ClientTimeout(total=60, sock_connect=15, sock_read=45),
            )
        except BaseException:
            _release_connector(self._connection_pool)
            self._connection_pool = None
            raise
        if hasattr(self.session, "_retry_connection"):
            self.session._retry_connection = False
        return self

    async def __aexit__(self, *args: Any) -> None:
        try:
            if self.session is not None:
                await self.session.close()
        finally:
            self.session = None
            self._clear_reading_key()
            if self._connection_pool is not None:
                _release_connector(self._connection_pool)
                self._connection_pool = None

    def _session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            raise STVError("session_closed")
        return self.session

    def _has_access(self) -> bool:
        value = self._session().cookie_jar.filter_cookies(URL(BASE)).get("access")
        return bool(value and len(value.value) >= 32)

    def export_cookies(self) -> list[dict[str, Any]]:
        return [
            {"name": value.key, "value": value.value, "domain": value["domain"] or _DOMAIN,
             "path": value["path"] or "/", "secure": bool(value["secure"]), "expires": value["expires"]}
            for value in self._session().cookie_jar
            if value["domain"].lstrip(".") == _DOMAIN
            and value.key not in {"readcontextid", "transmode", "foreignlang"}
        ]

    async def _proxy_pool(self) -> _ProxyPool | None:
        if not STV_PROXY_SOURCES:
            return None
        loop = asyncio.get_running_loop()
        for closed in [key for key in _PROXY_POOLS if key.is_closed()]:
            _PROXY_POOLS.pop(closed, None)
        pool = _PROXY_POOLS.get(loop)
        if pool is None:
            pool = _ProxyPool(loop)
            _PROXY_POOLS[loop] = pool
        return pool

    async def _acquire_proxy(self, deadline: float | None = None) -> str | None:
        # 公开书源只发游客直连，不让外部读者触发机器人代理池初始化和等待。
        if self._public_reader:
            return None
        pool = await self._proxy_pool()
        if pool is None:
            return None
        timeout = STV_PROXY_FIRST_ACQUIRE_TIMEOUT if not pool.ever_live else STV_PROXY_ACQUIRE_TIMEOUT
        if deadline is not None:
            timeout = min(timeout, max(0.0, deadline - time.monotonic()))
        if timeout <= 0:
            return None
        return await pool.acquire(timeout)

    def _release_proxy(self, proxy: str | None, ok: bool) -> None:
        if proxy is None:
            return
        pool = _PROXY_POOLS.get(asyncio.get_running_loop())
        if pool is not None:
            pool.release(proxy, ok)

    async def _request(
        self, method: str, path: str, params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None, *, limit: int = 16 * 1024 * 1024,
        mutation: bool = False, account: bool = False,
    ) -> tuple[str, dict[str, str]]:
        chapter_read = path == _CHAPTER_KEY_PATH or (
            path in {_CHAPTER_READ_PATH, "/index.php"} and (params or {}).get("sajax") == "readchapter"
        )
        if not (self._chapter_download and method == "GET" and chapter_read and not mutation and not account):
            return await self._request_via_pool(
                method, path, params, data, limit=limit, mutation=mutation, account=account,
            )
        loop = asyncio.get_running_loop()
        gate = _CHAPTER_DOWNLOAD_GATES.setdefault(
            loop, {"cooldown_until": 0.0},
        )
        if gate.get("limit") != STV_DOWNLOAD_CONCURRENCY:
            gate["semaphore"] = asyncio.Semaphore(STV_DOWNLOAD_CONCURRENCY)
            gate["limit"] = STV_DOWNLOAD_CONCURRENCY
        gate.setdefault("next_start", 0.0)
        interval = gate.get("interval")
        if not isinstance(interval, (int, float)) or isinstance(interval, bool) or interval < 0:
            gate["interval"] = STV_DOWNLOAD_REQUEST_INTERVAL
        budget = _CHAPTER_KEY_BUDGET if path == _CHAPTER_KEY_PATH else _CHAPTER_DOWNLOAD_BUDGET
        deadline = time.monotonic() + budget
        attempts = _CHAPTER_KEY_ATTEMPTS if path == _CHAPTER_KEY_PATH else _CHAPTER_DOWNLOAD_ATTEMPTS
        last_error = None
        try:
            async with asyncio.timeout(budget):
                for attempt in range(1, attempts + 1):
                    async with gate["semaphore"]:
                        now = time.monotonic()
                        cooldown_delay = max(0.0, gate["cooldown_until"] - now)
                        if cooldown_delay > _CHAPTER_DOWNLOAD_MAX_WAIT or now + cooldown_delay >= deadline:
                            raise last_error or STVError("rate_limited")
                        if cooldown_delay:
                            await asyncio.sleep(cooldown_delay)
                        proxy = await self._acquire_proxy(deadline)
                        if proxy is None:
                            while True:
                                now = time.monotonic()
                                cooldown_delay = max(0.0, gate["cooldown_until"] - now)
                                if cooldown_delay > _CHAPTER_DOWNLOAD_MAX_WAIT or now + cooldown_delay >= deadline:
                                    raise last_error or STVError("rate_limited")
                                delay = max(cooldown_delay, gate["next_start"] - now)
                                if now + delay >= deadline:
                                    raise last_error or STVError("rate_limited")
                                if not delay:
                                    gate["next_start"] = now + gate["interval"]
                                    break
                                await asyncio.sleep(delay)
                        try:
                            result = await self._request_once(
                                method, path, params, data, limit=limit, proxy=proxy,
                            )
                        except STVError as exc:
                            if proxy is not None:
                                failed = _proxy_failure(exc)
                                self._release_proxy(proxy, ok=not failed)
                                if not failed:
                                    raise
                                last_error = exc
                                delay = exc.retry_after if exc.category == "rate_limited" else 0.0
                                if delay is not None and delay > 0:
                                    gate["cooldown_until"] = max(
                                        gate["cooldown_until"], time.monotonic() + delay,
                                    )
                                if attempt == attempts or (
                                    delay is not None and delay > _CHAPTER_DOWNLOAD_MAX_WAIT
                                ):
                                    raise
                                continue
                            last_error = exc
                            if exc.category == "rate_limited" and exc.http_status == 429:
                                delay = exc.retry_after if exc.retry_after is not None else 5.0 * 2 ** (attempt - 1)
                                gate["cooldown_until"] = max(gate["cooldown_until"], time.monotonic() + delay)
                                if attempt == attempts or delay > _CHAPTER_DOWNLOAD_MAX_WAIT:
                                    raise
                                continue
                            if (
                                STV_PROXY_SOURCES
                                and exc.category in {"network_error", "timeout", "http_error"}
                                and attempt < attempts
                            ):
                                continue
                            raise
                        except BaseException:
                            self._release_proxy(proxy, ok=True)
                            raise
                        else:
                            self._release_proxy(proxy, ok=True)
                            return result
        except asyncio.TimeoutError:
            raise last_error or STVError("timeout") from None
        raise last_error or STVError("rate_limited")

    async def _request_via_pool(
        self, method: str, path: str, params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None, *, limit: int = 16 * 1024 * 1024,
        mutation: bool = False, account: bool = False,
    ) -> tuple[str, dict[str, str]]:
        if not self._public_reader and method == "GET" and not mutation and not account:
            attempts = _CHAPTER_KEY_ATTEMPTS if path == _CHAPTER_KEY_PATH else _REQUEST_GET_ATTEMPTS
        else:
            attempts = 1
        last_error = None
        for attempt in range(1, attempts + 1):
            proxy = await self._acquire_proxy()
            try:
                result = await self._request_once(
                    method, path, params, data, limit=limit,
                    mutation=mutation, account=account, proxy=proxy,
                )
            except STVError as exc:
                if proxy is None:
                    if (
                        STV_PROXY_SOURCES and attempt < attempts
                        and exc.category in {"network_error", "timeout", "http_error"}
                    ):
                        last_error = exc
                        continue
                    raise
                failed = _proxy_failure(exc)
                self._release_proxy(proxy, ok=not failed)
                if not failed or attempt == attempts:
                    raise
                last_error = exc
                continue
            except BaseException:
                self._release_proxy(proxy, ok=True)
                raise
            else:
                self._release_proxy(proxy, ok=True)
                return result
        raise last_error or STVError("network_error")

    async def _request_once(
        self, method: str, path: str, params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None, *, limit: int = 16 * 1024 * 1024,
        mutation: bool = False, account: bool = False, proxy: str | None = None,
    ) -> tuple[str, dict[str, str]]:
        if path not in _PATHS or method not in {"GET", "POST"}:
            raise STVError("invalid_endpoint")
        query = urlencode(params or {})
        url = URL(BASE + path + ("?" + query if query else ""), encoded=True)
        headers = {"Origin": BASE, "Content-Type": "application/x-www-form-urlencoded"} if method == "POST" else {}
        if query:
            canonical = "".join(part + "&" for part in sorted(query.replace("?", "").split("&")))
            headers["X-STV-Sign"] = hashlib.md5((canonical + "erogh982^%*%^*").encode()).hexdigest()
        if mutation and self.mutation_guard is not None and self.mutation_guard() is False:
            raise PermissionError("STV管理权限已失效")
        try:
            key_read = path == _CHAPTER_KEY_PATH
            chapter_fetch = (
                path in {_CHAPTER_READ_PATH, "/index.php"} and (params or {}).get("sajax") == "readchapter"
            )
            if proxy is not None:
                if key_read:
                    total, connect, read = 25, 12, 18
                elif method == "GET" and not mutation and not account:
                    total, connect, read = (20, 8, 15) if chapter_fetch else (15, 8, 12)
                else:
                    total, connect, read = 25, 12, 18
            else:
                total, connect, read = (30 if account else 60), 15, (30 if account else 45)
            async with self._session().request(
                method, url, data=data, headers=headers, allow_redirects=False,
                proxy=proxy,
                timeout=aiohttp.ClientTimeout(
                    total=total, sock_connect=connect, sock_read=read,
                ),
            ) as response:
                if response.status in {401, 403} and account:
                    raise STVError("credential_invalid" if response.status == 401 else "verification_required", response.status)
                if response.status != 200:
                    category = "operation_unconfirmed" if mutation else (
                        "verification_required" if 300 <= response.status < 400 else
                        "rate_limited" if response.status == 429 else "http_error"
                    )
                    raise STVError(
                        category, response.status,
                        retry_after=_retry_after_seconds(
                            response.headers.get("Retry-After"), response.headers.get("Date"),
                        ) if response.status == 429 else None,
                    )
                raw = bytearray()
                async for chunk in response.content.iter_chunked(64 * 1024):
                    if len(raw) + len(chunk) > limit:
                        raise STVError("operation_unconfirmed" if mutation else "response_too_large", 200)
                    raw.extend(chunk)
                body = raw.decode("utf-8-sig", "strict")
                if account and (body.strip().lower() == "captcha" or body.lstrip().lower().startswith(("<!doctype", "<html"))):
                    raise STVError("verification_required", 200)
                return body, dict(response.headers)
        except STVError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError, UnicodeError) as exc:
            category = "operation_unconfirmed" if mutation else "timeout" if isinstance(exc, asyncio.TimeoutError) else "network_error"
            raise STVError(category) from exc

    @staticmethod
    def _json(body: str, *, mutation: bool = False, prefix: bool = False) -> dict[str, Any]:
        try:
            if prefix and not body.lstrip().startswith("{"):
                start = body.find("{")
                if start >= 0:
                    body = body[start:]
            value = json.loads(body)
        except (ValueError, TypeError) as exc:
            raise STVError("operation_unconfirmed" if mutation else "invalid_response", 200) from exc
        if not isinstance(value, dict):
            raise STVError("operation_unconfirmed" if mutation else "invalid_response", 200)
        return value

    @staticmethod
    def _code(data: dict[str, Any], expected: str, *, account: bool = False) -> None:
        code = str(data.get("code"))
        if code != expected:
            raise STVError("credential_invalid" if account or code in {"2", "12"} else "business_error", 200, data.get("code"))

    async def search(self, keyword: str, page: int = 0) -> list[dict[str, Any]]:
        if not isinstance(keyword, str) or not keyword.strip() or len(keyword) > 500 or isinstance(page, bool) or not isinstance(page, int) or page < 0:
            raise STVError("invalid_input")
        body, _ = await self._request("GET", "/io/searchtp/searchBooks", {
            "method": "search", "minc": 0, "category": "", "findinname": keyword,
            "find": "", "sort": "", "host": "", "tag": "", "step": "", "p": page,
        })
        data = self._json(body)
        self._code(data, "100")
        if not isinstance(data.get("list"), list) or any(not isinstance(item, dict) for item in data["list"]):
            raise STVError("invalid_response", 200)
        return data["list"]

    async def recommended(self) -> list[dict[str, str]]:
        body, _ = await self._request("GET", "/io/searchtp/searchBooks", {
            "method": "search", "find": "", "findinname": "", "category": "", "host": "",
            "minc": 50, "sort": "auto", "step": 5, "tag": "", "p": 0,
        })
        data = self._json(body)
        if data.get("message") or data.get("text") or not isinstance(data.get("list"), list):
            raise STVError("invalid_response", 200)
        books, known = [], set()
        for item in data["list"]:
            if not isinstance(item, dict):
                continue
            try:
                host, bookid = _identity(item.get("host"), item.get("id"))
            except STVError:
                continue
            if (host, bookid) not in known:
                known.add((host, bookid))
                books.append({"host": host, "id": bookid, "name": str(item.get("name") or item.get("tname") or item.get("hname") or bookid)})
        if not books:
            raise STVError("empty_response", 200)
        return books

    async def detail(self, host: str, bookid: str) -> dict[str, Any]:
        host, bookid = _identity(host, bookid)
        body, _ = await self._request("GET", "/mobile/bookinfo.php", {"host": host, "hid": bookid})
        data = self._json(body)
        if str(data.get("code")) == "101":
            raise STVError("book_unavailable", 200, data.get("code"))
        self._code(data, "100")
        if not isinstance(data.get("book"), dict):
            raise STVError("invalid_response", 200)
        return data["book"]

    async def catalog(self, host: str, bookid: str) -> list[dict[str, str]]:
        host, bookid = _identity(host, bookid)
        body, _ = await self._request("GET", "/index.php", {"ngmar": "chapterlist", "h": host, "bookid": bookid, "sajax": "getchapterlist"})
        data = self._json(body)
        self._code(data, "1")
        if data.get("enckey"):
            if not isinstance(data["enckey"], str) or len(data["enckey"]) > 2 * 1024 * 1024:
                raise STVError("invalid_response", 200)
            decoded = await _run_js("eval(atob(x.enckey));", "JSON.stringify(x)", data)
            data = self._json(decoded)
        raw = data.get("oridata") or data.get("data") or ""
        if not isinstance(raw, str):
            raise STVError("invalid_response", 200)
        unlocked_raw = data.get("unlocked")
        unlocked = set()
        if isinstance(unlocked_raw, dict):
            unlocked = {str(key) for key in unlocked_raw}
        elif isinstance(unlocked_raw, list):
            unlocked = {
                str(item) for item in unlocked_raw
                if isinstance(item, (str, int)) and not isinstance(item, bool)
            }
        result, known = [], set()
        for entry in raw.strip().split("-//-"):
            if not entry.strip():
                continue
            fields = entry.strip().split("-/-")
            if len(fields) < 3 or not fields[1].strip() or fields[1].strip() in known:
                raise STVError("invalid_response", 200)
            cid = _item_id(fields[1])
            known.add(cid)
            flag = fields[3].strip().lower() if len(fields) > 3 else ""
            result.append({
                "cid": cid, "title": fields[2].strip(),
                # vip 是锁定图标；unvip 是已解锁图标，可直接读取。
                "vip_locked": flag == "vip" and cid not in unlocked,
            })
        if not result:
            raise STVError("catalog_empty", 200)
        return list(reversed(result)) if host == "uukanshu" else result

    def _clear_reading_key(self) -> None:
        self._key, self._key_target, self._key_context = "", None, ""

    def _reading_context(self) -> str:
        cookie = self._session().cookie_jar.filter_cookies(URL(BASE)).get("readcontextid")
        return cookie.value if cookie is not None else ""

    async def _chapter_key(self, host: str, bookid: str) -> str:
        # 取密钥可能同时更新 readcontextid，旧密钥不能再与新上下文配对。
        self._clear_reading_key()
        body, _ = await self._request("GET", _CHAPTER_KEY_PATH, {"hostid": host, "bookid": bookid}, limit=2 * 1024 * 1024)
        context = self._reading_context()
        script = body.lstrip()
        if not context or not script or script.startswith("<"):
            raise STVError("invalid_response", 200)
        key = await _run_js(body, None)
        if (not key or len(key) > 16384 or key.strip() != key or key in {"undefined", "null"}
                or re.search(r"[\x00-\x1f\x7f-\x9f]", key) or self._reading_context() != context):
            raise STVError("invalid_response", 200)
        self._key, self._key_target, self._key_context = key, (host, bookid), context
        return key

    async def _chapter_raw(self, host: str, bookid: str, cid: str) -> dict[str, Any]:
        if (self._key_target != (host, bookid) or not self._key
                or not self._key_context or self._key_context != self._reading_context()):
            self._clear_reading_key()
            raise STVError("invalid_response")
        # App 原生阅读直接提交绝对 URL，根路径不会被通用请求层改写。
        body, _ = await self._request("GET", _CHAPTER_READ_PATH, {"sajax": "readchapter", "h": host, "bookid": bookid, "c": cid, "key": self._key})
        return self._json(body, prefix=True)

    def _chapter_code(self, data: dict[str, Any]) -> None:
        code = str(data.get("code"))
        if code == "0":
            return
        message = str(data.get("err") or data.get("info") or "").casefold()
        locked = code == "13" or (
            code in {"1", "2", "12"}
            and any(hint in message for hint in ("mở khóa", "mở khoá", "thần thạch", "unlock", "vip"))
        )
        category = (
            "paid_chapter" if locked else
            "credential_invalid" if code in {"2", "12"} and self.uid else
            "login_required" if code in {"2", "12"} else
            "verification_required" if code in {"7", "15", "18", "19", "21"} else
            "business_error"
        )
        raise STVError(category, 200, data.get("code"))

    async def chapter(self, host: str, bookid: str, cid: str, *, reward_reading: bool = False) -> dict[str, Any]:
        host, bookid = _identity(host, bookid)
        cid = _item_id(cid)
        async with self._reading_lock:
            jar = self._session().cookie_jar
            origin = URL(BASE)
            saved_mode = jar.filter_cookies(origin).get("transmode")
            old_mode = saved_mode.value if saved_mode is not None else "chinese"
            try:
                # App 默认 vp 对应 name；中文提取失败时再尝试 App 原文模式。
                modes = ("name", "chinese")
                refreshed = False
                for mode in modes:
                    jar.update_cookies({"transmode": mode}, response_url=origin)
                    if self._key_target != (host, bookid) or not self._key:
                        await self._chapter_key(host, bookid)
                    data = await self._chapter_raw(host, bookid, cid)
                    if not refreshed and str(data.get("code")) in {"10001", "10002"}:
                        refreshed = True
                        await self._chapter_key(host, bookid)
                        data = await self._chapter_raw(host, bookid, cid)
                    self._chapter_code(data)
                    try:
                        content = html_to_chinese_text(data.get("data"))
                    except (ValueError, TypeError) as exc:
                        if mode == modes[-1]:
                            raise _chapter_body_error(data, exc) from None
                        continue
                    if not content.strip():
                        raise STVError("chapter_empty", 200)
                    return {"title": str(data.get("chaptername") or ""), "content": content,
                            "reward_token_count": len(re.findall(r"<i(?:\s|>)", data.get("data") or "", re.IGNORECASE))}
            finally:
                jar.update_cookies({"transmode": old_mode}, response_url=origin)


    async def chapter_batch(self, host: str, bookid: str, chapter_ids: list[str]) -> list[dict[str, Any] | None]:
        """同一会话最多200路读取；切模式或刷新密钥前等待本批请求全部结束。"""
        host, bookid = _identity(host, bookid)
        if not self._chapter_download or not 0 < len(chapter_ids) <= STV_DOWNLOAD_CONCURRENCY:
            raise STVError("invalid_input")
        chapter_ids = [_item_id(cid) for cid in chapter_ids]

        async def fetch(indices: list[int]) -> list[dict[str, Any] | None]:
            async def one(index: int) -> dict[str, Any] | None:
                try:
                    return await self._chapter_raw(host, bookid, chapter_ids[index])
                except STVError as exc:
                    if exc.category in {
                        "timeout", "network_error", "http_error", "rate_limited", "invalid_response",
                    }:
                        return None
                    raise

            tasks = [asyncio.create_task(one(index)) for index in indices]
            try:
                return await asyncio.gather(*tasks)
            finally:
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

        async with self._reading_lock:
            jar = self._session().cookie_jar
            origin = URL(BASE)
            saved_mode = jar.filter_cookies(origin).get("transmode")
            old_mode = saved_mode.value if saved_mode is not None else "chinese"
            results: list[dict[str, Any] | None] = [None] * len(chapter_ids)
            pending = list(range(len(chapter_ids)))
            refreshed: set[int] = set()
            try:
                for mode in ("name", "chinese"):
                    jar.update_cookies({"transmode": mode}, response_url=origin)
                    if self._key_target != (host, bookid) or not self._key:
                        await self._chapter_key(host, bookid)
                    data = await fetch(pending)
                    renew = [offset for offset, item in enumerate(data)
                             if item is not None and pending[offset] not in refreshed
                             and str(item.get("code")) in {"10001", "10002"}]
                    if renew:
                        await self._chapter_key(host, bookid)
                        indices = [pending[offset] for offset in renew]
                        refreshed.update(indices)
                        for offset, item in zip(renew, await fetch(indices)):
                            data[offset] = item
                    fallback = []
                    for index, item in zip(pending, data):
                        if item is None:
                            continue
                        try:
                            self._chapter_code(item)
                        except STVError as exc:
                            if exc.category in {
                                "login_required", "credential_invalid", "paid_chapter",
                                "content_unavailable", "business_error", "verification_required",
                                "chapter_empty",
                            }:
                                continue
                            raise
                        try:
                            content = html_to_chinese_text(item.get("data"))
                        except (ValueError, TypeError) as exc:
                            if mode == "chinese":
                                continue
                            fallback.append(index)
                            continue
                        if not content.strip():
                            continue
                        results[index] = {"title": str(item.get("chaptername") or ""), "content": content,
                                          "reward_token_count": len(re.findall(r"<i(?:\s|>)", item.get("data") or "", re.IGNORECASE))}
                    if not fallback:
                        break
                    pending = fallback
                return results
            finally:
                jar.update_cookies({"transmode": old_mode}, response_url=origin)


    def _clear_account(self) -> None:
        self._session().cookie_jar.clear(lambda cookie: cookie.key in {"access", "useri2", "readcontextid"})
        self._clear_reading_key()
        self.uid, self._reward_offer = "", None

    async def account_info(self) -> dict[str, Any]:
        if not self._has_access():
            raise STVError("credential_invalid")
        body, _ = await self._request("POST", "/mobile/userinfo.php", data="", limit=1024 * 1024, account=True)
        info = self._json(body)
        code = str(info.get("code"))
        if code in {"101", "2", "12", "401"}:
            raise STVError("credential_invalid", 200, info.get("code"))
        if code != "400":
            raise STVError("business_error" if isinstance(info.get("code"), (str, int)) else "invalid_response", 200, info.get("code"))
        uid = str(info.get("id") or "")
        if not re.fullmatch(r"[1-9]\d*", uid) or not self._has_access() or (self.uid and self.uid != uid):
            raise STVError("credential_invalid", 200)
        self.uid = uid
        return info

    @staticmethod
    def _credentials(username: str, password: str) -> None:
        if not isinstance(username, str) or not username.strip() or not isinstance(password, str) or not password or len(username) > 500 or len(password) > 1000:
            raise STVError("invalid_input")

    async def login(self, username: str, password: str) -> dict[str, Any]:
        self._credentials(username, password)
        self._clear_account()
        body, _ = await self._request("POST", "/index.php", {"ajax": "login"}, {"username": username, "psw": password}, mutation=True, account=True, limit=1024 * 1024)
        if body.strip() != "success" or not self._has_access():
            raise STVError("credential_invalid", 200)
        return await self.account_info()

    async def register(self, username: str, password: str, repeat_password: str) -> dict[str, Any]:
        self._credentials(username, password)
        if password != repeat_password:
            raise STVError("password_mismatch")
        self._clear_account()
        body, _ = await self._request("POST", "/index.php", {"ajax": "register"}, {"username": username, "psw": password, "repsw": repeat_password}, mutation=True, account=True, limit=1024 * 1024)
        if body.strip() != "success":
            raise STVError("registration_rejected", 200)
        result: dict[str, Any] = {"registered": True, "logged_in": False, "info": None}
        if self._has_access():
            try:
                info = await self.account_info()
            except STVError:
                return result
            result.update(logged_in=True, info=info)
        return result

    async def heartbeat(self) -> dict[str, Any]:
        if not self.uid:
            await self.account_info()
        if not self._has_access():
            raise STVError("credential_invalid")
        await self._request("POST", "/index.php", {"ngmar": "onl2", "u": self.uid}, {"sajax": "online"}, account=True, limit=1024 * 1024)
        return await self.account_info()

    async def reward_status(self) -> bool:
        if not self.uid:
            await self.account_info()
        if not self._has_access():
            raise STVError("credential_invalid")
        self._reward_offer = None
        body, headers = await self._request("POST", "/io/user/online", {"ngmar": "ol2", "u": self.uid}, {"sajax": "online", "ngmar": "ol"}, account=True, limit=1024 * 1024)
        if "Bạn chưa đăng nhập" in body:
            raise STVError("credential_invalid", 200)
        available = next((value for key, value in headers.items() if key.lower() == "x-col"), "") == "1"
        if available:
            self._reward_offer = (self.uid, time.monotonic())
        return available

    def _reward_json(self, body: str) -> dict[str, Any]:
        data = self._json(body, mutation=True)
        reason = data.get("err")
        if (str(data.get("code")) != "1" and isinstance(reason, str)
                and unicodedata.normalize("NFC", reason).strip().casefold() in {
                    "bạn chưa đăng nhập", "bạn chưa đăng nhập!",
                }):
            raise STVError("reward_login_required", 200, data.get("code"))
        return data

    async def collect_reward(self, cid: str) -> dict[str, Any]:
        cid = _item_id(cid)
        offer, self._reward_offer = self._reward_offer, None
        if not self._has_access() or not self.uid:
            raise STVError("credential_invalid")
        if not offer or offer[0] != self.uid or not 0 <= time.monotonic() - offer[1] <= 300:
            raise STVError("reward_unavailable")
        body, _ = await self._request("POST", "/index.php", {"ngmar": "collect"}, {"sajax": "collect"}, mutation=True, account=True, limit=1024 * 1024)
        item = self._reward_json(body)
        if not all(key in item for key in ("name", "info", "level", "type")) or not isinstance(item["name"], str) or not item["name"].strip() or not isinstance(item["info"], str):
            raise STVError("operation_unconfirmed", 200)
        form = {"ajax": "fcollect", "c": cid}
        if str(item["type"]) in {"3", "4"}:
            name, info = _html_text(item["name"]), _html_text(item["info"])
            if len(name) > 80:
                raise STVError("operation_unconfirmed", 200)
            form.update(newname=name, newinfo=info)
        body, _ = await self._request("POST", "/index.php", {"ngmar": "fcl"}, form, mutation=True, account=True, limit=1024 * 1024)
        result = self._reward_json(body)
        code = result.get("code")
        if (not isinstance(code, (str, int)) or isinstance(code, bool)
                or not re.fullmatch(r"-?[0-9]{1,12}", str(code))):
            raise STVError("operation_unconfirmed", 200)
        collected = str(code) == "1"
        category = ""
        if not collected:
            reason = result.get("err")
            reason = unicodedata.normalize("NFC", reason).strip().casefold() if isinstance(reason, str) else ""
            category = {
                "cơ duyên của ngươi đã bay mất, thật xui xẻo.": "reward_expired",
                "không nhặt được gì": "reward_not_found",
            }.get(reason, "reward_rejected")
        outcome = {"collected": collected, "cid": cid, "item": item, "result": result, "category": category}
        if collected:
            # 预览不代表入包；只在 fcollect 明确成功后记录服务端实际物品资料。
            name = "".join(" " if unicodedata.category(char).startswith("C") else char
                           for char in _html_text(item["name"]))
            name = _inventory_name_text(name)
            reward = {"name": name if len(name) <= 80 else "名称暂未翻译"}
            level = item.get("level")
            if isinstance(level, (str, int)) and not isinstance(level, bool) and re.fullmatch(r"[0-9]{1,12}", str(level)):
                reward["level"] = int(level)
            # 已核实 collect 只返回 name/info/level/type，没有数量；不得猜成一个。
            outcome["reward"] = reward
        return outcome

    async def cultivation(self) -> dict[str, Any]:
        try:
            body, _ = await self._account_query("/user/0/", account=False, limit=2 * 1024 * 1024)
        except STVError as exc:
            if exc.http_status in {401, 403}:
                failure = STVError("credential_invalid" if exc.http_status == 401 else "verification_required", exc.http_status)
                for field in ("request_stage", "attempts", "timeout_kind"):
                    if hasattr(exc, field):
                        setattr(failure, field, getattr(exc, field))
                raise failure from exc
            raise
        if not self._has_access():
            raise STVError("credential_invalid")
        try:
            return _parse_cultivation_profile(body, self.uid)
        except ValueError as exc:
            raise STVError("invalid_response", 200) from exc

    async def breakthrough(self) -> dict[str, Any]:
        before = await self.cultivation()
        if not before["breakthrough_available"]:
            raise STVError("breakthrough_unavailable")
        body, _ = await self._request("POST", "/index.php", {"ngmar": "dotphavo"}, {"ajax": "dotphavothan"}, mutation=True, account=True, limit=1024 * 1024)
        result: dict[str, Any] = {"success": body.strip() == "success", "before": before, "after": None, "refresh_error": None}
        try:
            result["after"] = await self.cultivation()
        except STVError:
            result["refresh_error"] = "refresh_failed"
        return result

    async def inventory(self) -> dict[str, Any]:
        # App getinv 会把官网已有物品返回为空，使用官网同账号的库存和激活列表。
        if not self._has_access():
            raise STVError("credential_invalid")
        checked = None
        if not self.uid:
            checked = await self.account_info()
        uid = self.uid
        if not re.fullmatch(r"[1-9]\d*", uid):
            raise STVError("credential_invalid")
        tasks = [
            asyncio.create_task(self._request("POST", "/io/userinfo/getuseritems", {"uid": uid}, "", account=True, limit=2 * 1024 * 1024)),
            asyncio.create_task(self._request("POST", "/index.php", {"ngmar": "getactiv"}, {"ajax": "getactivateditem"}, account=True, limit=2 * 1024 * 1024)),
        ]
        if checked is None:
            tasks.append(asyncio.create_task(self.account_info()))
        try:
            responses = await asyncio.gather(*tasks)
            identity = checked if checked is not None else responses[2]
            if str(identity.get("id") or "") != uid or self.uid != uid or not self._has_access():
                raise STVError("credential_invalid", 200)
            return {"list": _parse_inventory_fragment(responses[0][0]),
                    "act": _parse_inventory_fragment(responses[1][0], active=True)}
        except BaseException:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

    async def _account_query(self, path: str, params: dict[str, Any] | None = None,
                             **kwargs: Any) -> tuple[str, dict[str, str]]:
        """仅修为查询的身份与资料各恢复一次；成功子请求不重复，总预算不增加。"""
        if path != "/user/0/" or params or kwargs.get("mutation"):
            raise STVError("invalid_endpoint")
        fixed_uid = self.uid

        def validate() -> None:
            self._session()
            if not self._has_access() or self.uid != fixed_uid:
                raise STVError("credential_invalid")
            if self.mutation_guard is not None and self.mutation_guard() is False:
                raise PermissionError("STV管理权限已失效")

        async def identity() -> dict[str, Any]:
            nonlocal fixed_uid
            info = await self.account_info()
            uid = str(info.get("id") or "")
            if not re.fullmatch(r"[1-9]\d*", uid) or self.uid != uid or (fixed_uid and fixed_uid != uid):
                raise STVError("credential_invalid", 200)
            fixed_uid = uid
            return info

        def causes(exc: Exception) -> list[BaseException]:
            chain = []
            while exc is not None and all(exc is not item for item in chain) and len(chain) < 16:
                chain.append(exc)
                exc = exc.__cause__
            return chain

        def retryable(exc: Exception) -> bool:
            chain = causes(exc)
            if any(isinstance(item, (ssl.SSLError, aiohttp.ClientSSLError, aiohttp.ServerFingerprintMismatch,
                                     UnicodeError, aiohttp.InvalidURL)) for item in chain):
                return False
            if isinstance(exc, STVError) and (
                exc.category not in {"timeout", "network_error"} or exc.http_status is not None or exc.code is not None
            ):
                return False
            return any(isinstance(item, (asyncio.TimeoutError, aiohttp.ClientConnectionError,
                                          aiohttp.ClientPayloadError)) for item in chain)

        def timeout_kind(exc: Exception) -> str:
            chain = causes(exc)
            if any(isinstance(item, getattr(aiohttp, "ConnectionTimeoutError", ())) for item in chain):
                return "connection_timeout"
            if any(isinstance(item, getattr(aiohttp, "SocketTimeoutError", ())) for item in chain):
                return "read_timeout"
            return "total_timeout" if any(isinstance(item, asyncio.TimeoutError) for item in chain) else "none"

        async def read(operation: Any, stage: str, budget: float) -> Any:
            attempts = 1
            kind = "none"
            total = asyncio.timeout(budget)
            try:
                async with total:
                    for attempts in (1, 2):
                        remaining = max(0.0, total.when() - asyncio.get_running_loop().time())
                        attempt = asyncio.timeout(min(budget / 2, remaining) if attempts == 1 else remaining)
                        try:
                            async with attempt:
                                validate()
                                result = await operation()
                                validate()
                                return result
                        except asyncio.TimeoutError as exc:
                            failure = STVError("timeout")
                            failure.__cause__ = exc
                            kind = "attempt_timeout" if attempt.expired() else timeout_kind(exc)
                        except Exception as exc:
                            failure = exc
                            kind = timeout_kind(exc)
                        if attempts == 2 or not retryable(failure):
                            raise failure
                        # 等待、排队及两次请求均在同一个原始总预算中；取消直接传播。
                        await asyncio.sleep(_ACCOUNT_QUERY_RETRY_DELAY)
            except asyncio.TimeoutError as exc:
                failure = STVError("timeout")
                failure.__cause__ = exc
                kind = "total_timeout" if total.expired() else timeout_kind(exc)
            except Exception as exc:
                failure = exc
            else:
                raise RuntimeError("STV只读查询未返回结果")
            failure.request_stage = stage
            failure.attempts = attempts
            failure.timeout_kind = kind
            raise failure

        tasks = [asyncio.create_task(read(identity, "account_info", _ACCOUNT_QUERY_TIMEOUTS[0])),
                 asyncio.create_task(read(lambda: self._request("GET", path, params, **kwargs),
                                          "cultivation_page", _ACCOUNT_QUERY_TIMEOUTS[1]))]
        try:
            _, result = await asyncio.gather(*tasks)
            validate()
            return result
        except BaseException:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

    @staticmethod
    def _find_item(data: dict[str, Any], item_id: str) -> tuple[dict[str, Any], bool]:
        found = []
        for field in ("list", "act"):
            matches = [item for item in data[field] if item.get("i") is not None and str(item["i"]).strip() == item_id]
            if len(matches) > 1:
                raise STVError("ambiguous_item")
            found.extend((item, field == "act") for item in matches)
        if not found:
            raise STVError("item_unavailable")
        return next((pair for pair in found if pair[1]), found[0])

    async def inventory_item(self, item_id: str) -> dict[str, Any]:
        item_id = _item_id(item_id)
        return self._find_item(await self.inventory(), item_id)[0]

    async def use_item(self, item_id: str) -> dict[str, Any]:
        item_id = _item_id(item_id)
        item, active = self._find_item(await self.inventory(), item_id)
        if active or str(item.get("ac", "")).lower() in {"1", "true"}:
            raise STVError("item_active")
        kind = str(item.get("t", ""))
        if kind not in {"1", "2", "3", "4", "5"}:
            raise STVError("unsupported_item")
        marker = "item" if kind == "5" else "useitem"
        form = {"ajax": "item", "sub": "useitem", "itemid": item_id} if kind == "5" else {"ajax": "useitem", "itemid": item_id}
        body, _ = await self._request("POST", "/index.php", {"ngmar": marker}, form, mutation=True, account=True, limit=1024 * 1024)
        if body.strip() != "success":
            raise STVError("operation_unconfirmed", 200)
        return {"used": True, "item_id": item_id, "type": kind}


POLYFILL = r"""
var __B64A='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=';
var btoa=function(input){
  var output=''; var i=0; input=String(input);
  while(i<input.length){
    var c1=input.charCodeAt(i++) & 0xff;
    var c2=input.charCodeAt(i++); var c3=input.charCodeAt(i++);
    var e1=c1>>2;
    var e2=((c1&3)<<4)|((isNaN(c2)?0:c2)>>4);
    var e3=isNaN(c2)?64:(((c2&15)<<2)|((isNaN(c3)?0:c3)>>6));
    var e4=isNaN(c3)?64:(c3&63);
    output+=__B64A[e1]+__B64A[e2]+__B64A[e3]+__B64A[e4];
  }
  return output;
};
var atob=function(input){
  var output=''; var i=0; var bs=0; var acc=0;
  input=String(input).replace(/[^A-Za-z0-9\+\/=]/g,'');
  for(i=0;i<input.length;i++){
    var ch=input[i]; if(ch==='='){ break; }
    acc=(acc<<6)|__B64A.indexOf(ch); bs+=6;
    if(bs>=8){ bs-=8; output+=String.fromCharCode((acc>>bs)&0xff); }
  }
  return output;
};
"""


MOCK_ENV = r"""
var navigator  = { userAgent: __UA__, platform: "Linux armv8l" };
var document   = { cookie: "mac_tt=true", addEventListener: function(){},
                   createElement: function(){ return {style:{}}; } };
var location   = { href: "https://sangtacviet.app/app.v2.php", hostname: "sangtacviet.app" };
var Capacitor  = { isNativePlatform: function(){ return true; },
                   getPlatformId: function(){ return "android"; }, Plugins: {} };
var __registered = {};
var reader = { __defineGetter__: function(name, fn){ __registered[String(name)] = fn; } };
var app = { reader: reader };
var window = { navigator: navigator, document: document, location: location,
               Capacitor: Capacitor, app: app };
"""


_BODY_REASONS = frozenset({"empty", "invalid_type", "missing_t", "no_han", "mixed_latin", "parse_error"})


def _chapter_body_error(data: dict[str, Any], exc: ValueError | TypeError) -> STVError:
    error = STVError("chinese_body_missing", 200, data.get("code"))
    reason = exc.args[0] if exc.args else None
    error.body_reason = reason if type(reason) is str and reason in _BODY_REASONS else "parse_error"
    return error


class _ChineseBodyParser(HTMLParser):
    """读取 App 词条的中文 t 属性，不使用越南语可见词面。"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output = []
        self.stack = []
        self.tokens = 0

    def handle_starttag(self, tag, attrs):
        suppressed = bool(self.stack and self.stack[-1][1])
        values = dict(attrs)
        if not suppressed and tag == "i":
            source = values.get("t")
            if not isinstance(source, str) or not source.strip():
                raise ValueError("missing_t")
            self.output.append(source)
            self.tokens += 1
            suppressed = True
        elif tag in ("script", "style"):
            suppressed = True
        elif not suppressed and tag == "br":
            self.output.append("\n")
        if tag not in ("br", "hr", "img", "input", "meta", "link", "wbr", "source", "area", "base", "embed", "param", "track", "col"):
            self.stack.append((tag, suppressed))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1][0] == tag:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                suppressed = self.stack[index][1]
                del self.stack[index:]
                if not suppressed and tag in ("p", "div", "section", "article"):
                    self.output.append("\n\n")
                break

    def handle_data(self, data):
        if self.stack and self.stack[-1][1]:
            return
        # App 注入的缓存提示不是小说正文。
        if data.strip() == "@Bạn đang đọc bản lưu trong hệ thống":
            return
        self.output.append(data)


def html_to_chinese_text(html):
    """从 App 返回的中文正文或 i[t] 词条提取中文，不经机器翻译。"""
    if html is None:
        raise ValueError("empty")
    if not isinstance(html, str):
        raise ValueError("invalid_type")
    parser = _ChineseBodyParser()
    parser.feed(html)
    parser.close()
    text = "".join(parser.output)
    if not re.search(r"[\u3400-\u9fff\U00020000-\U0003134f]", text):
        raise ValueError("no_han" if text.strip() else "empty")
    # 跳过拉丁字符区间内的乘号 U+00D7 和除号 U+00F7。
    if re.search(r"[\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u1e00-\u1eff]", text):
        raise ValueError("mixed_latin")
    if parser.tokens:
        # 服务端在越南语词条间插入空格；保留换行和 ASCII 词内空格。
        han = r"\u3400-\u9fff\U00020000-\U0003134f"
        text = re.sub(r"(?<=[" + han + r"])[ \t]+(?=\S)", "", text)
        text = re.sub(r"(?<=\S)[ \t]+(?=[" + han + r"])", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class _CultivationNode:
    def __init__(self, tag="", attrs=(), parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.parts = []

    def walk(self):
        yield self
        for part in self.parts:
            if isinstance(part, _CultivationNode):
                yield from part.walk()

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()

    def text(self, direct=False):
        return " ".join(" ".join(part if isinstance(part, str) else
            ("" if direct else part.text()) for part in self.parts).split())


class _CultivationParser(HTMLParser):
    """只读取官方账号卡片的DOM结构，不执行页面脚本。"""
    _void = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _CultivationNode()
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _CultivationNode(tag, attrs, self.stack[-1])
        self.stack[-1].parts.append(node)
        if tag not in self._void:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self._void:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if not any(node.tag in ("script", "style", "template") for node in self.stack):
            self.stack[-1].parts.append(data)


def _inventory_chinese_text(value: str) -> bool:
    # 中文自定义内容允许 S/SSR、HP 等短大写缩写，不将普通外语句子当成中文。
    han = r"[\u3400-\u9fff\U00020000-\U0003134f]"
    if not re.search(han, value) or re.search(r"[A-Z]{1,4}\s+[A-Z]{1,4}", value):
        return False
    text = re.sub(r"(?<![A-Za-z])[A-Z]{1,4}(?![A-Za-z])", "", value)
    return all(not unicodedata.category(char).startswith("L") or bool(re.fullmatch(han, char)) for char in text)


def _inventory_name_text(value: str) -> str:
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if _inventory_chinese_text(text):
        return text
    # 仅匹配实际名称；不根据 tag 用类别名称冒充物品名称。
    return {
        "mảnh vụn linh thạch": "灵石碎片", "thiên vận đan": "天运丹",
        "hạ phẩm thiên vận đan": "下品天运丹", "thượng phẩm tụ khí đan": "上品聚气丹",
        "hạ phẩm tẩy tủy đan": "下品洗髓丹", "trung phẩm tẩy tủy đan": "中品洗髓丹",
        "công kích bí kỹ": "攻击秘技",
        "linh thạch": "灵石", "đan dược": "丹药", "công pháp": "功法", "võ kỹ": "武技",
    }.get(text.casefold(), "名称暂未翻译")


def _inventory_description_text(value: str) -> str:
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if not text or _inventory_chinese_text(text):
        return text
    # 对照官方 ItemTool 的完整说明模板；数字、百分号来自响应，不用 b/l 重算。
    number = r"([0-9]+(?:[.,][0-9]+)*(?:[eE][+-]?[0-9]+)?)"
    templates = (
        (rf"Linh thạch sinh sản trong tự nhiên, hấp thu có thể tăng cường {number} tu vi\.?",
         "天然形成的灵石，吸收后可增加{0}点修为。"),
        (rf"Tẩy Tủy Đan, loại đan được thường nhe thấy, sử dụng bồi bổ {number} căn cơ\. Khi căn cơ vượt mức lịch luyện sẽ không nhận thêm căn cơ\.",
         "洗髓丹，一种常见丹药，使用后补充{0}点根基。根基超过历练上限时不再增加。"),
        (rf"Loại đan dược trong truyền thuyết, có thể tăng may mắn cho người sử dụng\. Tăng {number} vận khí\.?",
         "传说中的丹药，可提升使用者的运气。增加{0}点气运。"),
        (rf"Tụ Khí Đan là nhất bình thường đan được, chứa bàng bạc linh khí, sử dụng tăng {number} tu vi\.?",
         "聚气丹是一种普通丹药，蕴含充沛灵气，使用后增加{0}点修为。"),
        (rf"Công pháp trong lúc hữu tình nhặt được\. Tăng {number}\s*% tốc độ tu luyện và {number}\s*% toàn thuộc tính\.?",
         "偶然拾得的功法。修炼速度提高{0}%，全属性提高{1}%。"),
        (rf"Trong lúc lịch luyện (@[^\s@<>]{{1,128}}) đã ngộ ra môn bí kỹ này, uy lực vô cùng cường đại\. Tăng {number}\s*% lực tay cùng tốc độ\.?",
         "{0}在历练中领悟了这门秘技，威力极为强大。臂力和速度提高{1}%。"),
        (rf"Hấp thu tăng {number} tu vi\.?", "吸收后增加{0}点修为。"),
        (rf"(?:Sử dụng )?Tăng {number} tu vi\.?", "使用后增加{0}点修为。"),
        (rf"Sử dụng tăng {number}\s*% tốc độ hấp thu linh khí, hiệu lực trong {number} giờ, hiệu lực tối đa {number} viên cùng lúc\.?",
         "使用后灵气吸收速度增加{0}%，持续{1}小时，最多同时生效{2}颗。"),
        (rf"Sử dụng tăng {number}\s*% tốc độ hấp thu linh khí, hiệu lực trong {number} giờ, dùng chồng sẽ không có hiệu quả\.?",
         "使用后灵气吸收速度增加{0}%，持续{1}小时，重复使用不叠加效果。"),
        (rf"Sử dụng bồi bổ {number}\s*(%)? điểm căn cơ\.?", "使用后补充{0}{1}根基。"),
        (rf"(?:Sử dụng )?Tăng {number} (?:điểm )?vận khí\.?", "使用后增加{0}点气运。"),
        (r"Sử dụng lập tức thoát khỏi (?:trạng thái )?trọng thương\.?", "使用后立即脱离重伤状态。"),
        (rf"Tu luyện gia tăng {number}\s*% tốc độ tu luyện và toàn bộ thuộc tính\.?",
         "修炼后提升{0}%修炼速度及全部属性。"),
    )
    for pattern, translated in templates:
        match = re.fullmatch(pattern, text, re.IGNORECASE)
        if match:
            values = list(match.groups())
            # 官网的新旧根基说明分别有百分号和点数，按实际返回单位保留。
            if translated == "使用后补充{0}{1}根基。":
                values[1] = values[1] or "点"
            return translated.format(*values)
    attributes = {
        "lực tay": "臂力", "lực tay và tốc độ": "臂力和速度", "tinh thần lực": "精神力",
        "lực phòng ngự": "防御力", "tốc độ": "速度", "thực lực": "实力",
        "huyết khí": "血气", "huyết khí và phòng ngự": "血气和防御",
    }
    for source, translated in attributes.items():
        match = re.fullmatch(rf"Tu luyện gia tăng {number}\s*% {re.escape(source)}\.?", text, re.IGNORECASE)
        if match:
            return f"修炼后提升{match[1]}%{translated}。"
    return "说明暂未翻译"


def _inventory_info_text(name: str, info: _CultivationNode, item_level: int | None) -> str:
    text = " ".join(unicodedata.normalize("NFC", info.text()).split())
    heading = " ".join(unicodedata.normalize("NFC", name).split())
    level_line = r"(?:Cấp|等级)\s*[:：]\s*([0-9]{1,12})(?:\s+|$)"
    title = next((part for part in info.parts if not isinstance(part, str) or part.strip()), None)
    if isinstance(title, _CultivationNode) and title.tag == "b":
        display_title = unicodedata.normalize("NFC", title.text())
        # 自定义 itn 可能不同于官网加粗标题；后接等级才能确认是标题。
        if text.startswith(display_title + " ") and re.match(level_line, text[len(display_title):].lstrip(), re.IGNORECASE):
            heading = display_title
    pieces = []
    if text == heading or text.startswith(heading + " "):
        text = text[len(heading):].strip()
    level = re.match(level_line, text, re.IGNORECASE)
    if level:
        if int(level[1]) != item_level:
            pieces.append("等级：" + level[1])
        text = text[level.end():]
    description = _inventory_description_text(text)
    if description:
        pieces.append(description)
    return " ".join(pieces)


_INVENTORY_ICON_PATHS = frozenset({
    "/linhthach.jpg", "/danduoc.jpg", "/congphap.jpg", "/vuky.jpg",
    "/asset/hoa.jpg", "/asset/thuy.jpg", "/asset/kim.jpg", "/asset/moc.jpg", "/asset/tho.jpg",
    "/asset/phong.jpg", "/asset/loi.jpg", "/asset/quang.jpg", "/asset/bang.jpg", "/asset/am.jpg",
    "/game/asset/item/thon-thien-ma-cong-than-quyen.png", "/game/asset/item/thu-hon-dan.png",
})


def _inventory_icon_url(value: Any) -> str:
    """只返回已核实且可访问的官方物品图片，拒绝任意 URL 或查询参数。"""
    if not isinstance(value, str):
        return ""
    path = value
    for origin in (BASE, _LEGACY_BASE):
        if value.startswith(origin + "/"):
            path = value[len(origin):]
            break
    # 保留已保存的官方图标和分组身份，只切换协议请求网关。
    return _LEGACY_BASE + path if path in _INVENTORY_ICON_PATHS else ""


def _inventory_icon(attrs: dict[str, str], kind: str, level: int | None) -> str:
    # 官网 main.css 与用户页的物品图标级联；不执行 HTML 中的样式或脚本。
    backgrounds = [part.strip() for part in str(attrs.get("style") or "").split(";")
                   if re.match(r"\s*background(?:-image)?\s*:", part, re.IGNORECASE)]
    if backgrounds:
        match = re.fullmatch(r"background(?:-image)?\s*:\s*url\(\s*['\"]?([^'\"()\s]+)['\"]?\s*\)",
                             backgrounds[-1], re.IGNORECASE)
        return _inventory_icon_url(match[1]) if match else ""
    if kind == "3" and level == 50:
        return _inventory_icon_url("/game/asset/item/thon-thien-ma-cong-than-quyen.png")
    if attrs.get("b") == "3000000":
        return _inventory_icon_url("/game/asset/item/thu-hon-dan.png")
    if attrs.get("b") == "10000":
        # 官方此项图片目前返回 404，不用其他物品图片代替。
        return ""
    effects = {"19": "hoa", "20": "thuy", "21": "kim", "22": "moc", "23": "tho",
               "24": "phong", "25": "loi", "26": "quang", "27": "bang", "28": "am"}
    if attrs.get("e") in effects:
        return _inventory_icon_url("/asset/" + effects[attrs["e"]] + ".jpg")
    return _inventory_icon_url({"1": "/linhthach.jpg", "2": "/danduoc.jpg",
                                "3": "/congphap.jpg", "4": "/vuky.jpg"}.get(kind))


def _parse_inventory_fragment(body: str, *, active: bool = False) -> list[dict[str, Any]]:
    """解析官网库存片段；HTML 的 n 是数量，不沿用 App JSON 的名称含义。"""
    if not body.strip():
        return []
    if body.strip().lower() == "captcha" or re.match(r"\s*(?:<!doctype|<html)", body, re.IGNORECASE):
        raise STVError("verification_required", 200)
    parser = _CultivationParser()
    parser.feed(body)
    parser.close()
    items = [node for node in parser.root.walk() if node.has_class("item")]
    if not items or len(parser.stack) != 1:
        raise STVError("invalid_response", 200)
    result = []
    seen = set()
    for item in items:
        parent = item.parent
        while parent is not None:
            if parent.tag in {"script", "style", "template"} or parent.has_class("item"):
                raise STVError("invalid_response", 200)
            parent = parent.parent
        try:
            item_id = _item_id(item.attrs.get("i"))
        except STVError:
            raise STVError("invalid_response", 200) from None
        if item_id in seen:
            raise STVError("ambiguous_item", 200)
        seen.add(item_id)
        kind = (item.attrs.get("tag") or "").strip()
        active_value = (item.attrs.get("ac", "true" if active else "") or "").strip().lower()
        info_nodes = [node for node in item.walk() if node.has_class("iinfo")]
        if not re.fullmatch(r"[1-9]\d*", kind) or active_value not in {"0", "1", "false", "true"} or len(info_nodes) != 1:
            raise STVError("invalid_response", 200)
        info = info_nodes[0]
        name = (item.attrs.get("itn") or "").strip()
        if not name:
            title = next((part for part in info.parts if not isinstance(part, str) or part.strip()), None)
            name = title.text() if isinstance(title, _CultivationNode) and title.tag == "b" else ""
        if not name or not info.text():
            raise STVError("invalid_response", 200)
        row = {"i": item_id, "t": kind, "ac": active or active_value in {"1", "true"},
               "name": _inventory_name_text(name),
               # 官网按每个原始实例计一件，仅多件合并后生成 n；缺少 n 不是未知数量。
               "count": 1}
        for attribute, field in (("l", "level"), ("n", "count")):
            if attribute in item.attrs:
                value = (item.attrs[attribute] or "").strip()
                if (not re.fullmatch(r"[0-9]{1,12}", value)
                        or (attribute == "n" and int(value) <= 0)):
                    raise STVError("invalid_response", 200)
                row[field] = int(value)
                if attribute == "l":
                    row["l"] = value
        row["info"] = _inventory_info_text(name, info, row.get("level"))
        row["icon"] = _inventory_icon(item.attrs, kind, row.get("level"))
        # 使用原字段分组；两个未翻译名称或不同效果不能因显示占位相同而合并。
        normalize = lambda text: " ".join(unicodedata.normalize("NFC", text or "").split())
        identity = [normalize(name), normalize(info.text()), kind, item.attrs.get("e"),
                    item.attrs.get("l"), item.attrs.get("b"), row["ac"], row["icon"]]
        # 官网功法/武技保留独立实例，升级与消耗仍必须使用原实例 ID。
        if kind in {"3", "4"}:
            identity.append(item_id)
        row["group_key"] = hashlib.sha256(json.dumps(identity, ensure_ascii=False,
                                                   separators=(",", ":")).encode("utf-8")).hexdigest()
        result.append(row)
    return result


def _cultivation_number(value):
    value = str(value).strip()
    if not re.fullmatch(r"\d+(?:\.\d+)?", value):
        raise ValueError("官方修为字段不是有效数值：" + value[:60])
    return float(value) if "." in value else int(value)


def _cultivation_realm_text(value: str) -> str:
    # 官方个人页已核实词条及新手说明第5节的明确汉越境界；未知名称不套用。
    realms = {
        "huyền đạo": "玄道", "phong vương": "封王", "thông thần": "通神",
        "võ đồ": "武徒", "võ sư": "武师", "võ tông": "武宗",
        "võ vương": "武王", "võ hoàng": "武皇", "võ đế": "武帝", "võ thánh": "武圣",
        "võ thần": "武神", "tiêu dao": "逍遥", "vô cực": "无极", "thái thượng": "太上",
    }
    ranks = {"nhất": "一", "nhị": "二", "tam": "三", "tứ": "四", "ngũ": "五",
             "lục": "六", "thất": "七", "bát": "八", "cửu": "九"}
    phases = {"sơ kỳ": "初期", "trung kỳ": "中期", "hậu kỳ": "后期", "viên mãn": "圆满"}
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if re.fullmatch(r"[\u3400-\u9fff0-9\s]+", text) and re.search(r"[\u3400-\u9fff]", text):
        return text
    normalized = text.casefold()
    if normalized in realms:
        return realms[normalized]
    for source, translated in realms.items():
        if not normalized.startswith(source + " "):
            continue
        suffix = normalized[len(source) + 1:]
        if suffix in phases:
            return translated + phases[suffix]
        match = re.fullmatch(r"(nhất|nhị|tam|tứ|ngũ|lục|thất|bát|cửu|[1-9]) trọng", suffix)
        if match:
            rank = ranks.get(match[1]) or "一二三四五六七八九"[int(match[1]) - 1]
            return translated + rank + "重"
    return "暂未识别境界"


def _cultivation_status_text(value: str) -> str:
    text = " ".join(unicodedata.normalize("NFC", value).split())
    if re.fullmatch(r"[\u3400-\u9fff\s]+", text):
        return text
    return {"đang lịch luyện": "正在历练", "đang tu luyện": "正在修炼"}.get(text.casefold(), "暂未识别状态")


def _parse_cultivation_profile(html, user_id):
    parser = _CultivationParser()
    parser.feed(html)
    parser.close()

    def one(nodes, predicate, label):
        matches = [node for node in nodes if predicate(node)]
        if len(matches) != 1:
            raise ValueError("官方个人页缺少唯一的" + label + "，未使用其他字段替代")
        return matches[0]

    page = one(parser.root.walk(), lambda n: n.attrs.get("id") == "userpage", "账号卡片")
    identity = one(page.walk(), lambda n: n.attrs.get("id") == "dsname", "账号身份")
    if identity.attrs.get("usid") != str(user_id):
        raise STVError("credential_invalid")
    user_text = one(page.walk(), lambda n: n.has_class("user-info-text"), "境界区域")
    realm = user_text.text(direct=True)
    if not realm:
        raise ValueError("官方个人页未返回境界，未使用称号代替")
    speed_node = one(user_text.walk(), lambda n: n.has_class("user-culti-speed"), "修炼速度")
    status = one(user_text.walk(), lambda n: n.has_class("user-status-text"), "修炼状态").text()
    speed_match = re.search(r"\+?(\d+(?:\.\d+)?)\s+tu vi/phút", speed_node.text())
    if speed_match is None or not status or not (speed_node.attrs.get("title") or "").strip():
        raise ValueError("官方个人页未返回有效修炼速度或状态")
    stats = one(page.walk(), lambda n: n.has_class("user-stat"), "修为属性区域")
    extended = one(stats.walk(), lambda n: n.has_class("extended-stat"), "详细修为区域")

    def progress(label):
        box = one(extended.walk(), lambda n: n.has_class("stat-box") and any(
            child.has_class("stat-title") and child.text() == label for child in n.walk()), label)
        return one(box.walk(), lambda n: n.has_class("progress-bar"), label + "进度")

    cultivation = progress("Tu vi")
    current, minimum, next_value = (_cultivation_number(cultivation.attrs.get(key, "")) for key in
                                    ("aria-valuenow", "aria-valuemin", "aria-valuemax"))
    if minimum > next_value or current < minimum:
        raise ValueError("官方修为进度范围异常")
    foundation = progress("Căn cơ")
    foundation_match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", foundation.text())
    if foundation_match is None:
        raise ValueError("官方根基进度格式异常")
    foundation_current, foundation_max = map(_cultivation_number, foundation_match.groups())
    rows = {}
    attributes = {}
    for node in stats.walk():
        if not node.has_class("stat-row"):
            continue
        spans = [part for part in node.parts if isinstance(part, _CultivationNode) and part.tag == "span"]
        if len(spans) == 2:
            label, value = spans[0].text(), spans[1].text()
            if label in rows:
                raise ValueError("官方个人页存在重复属性：" + label)
            rows[label] = value
            if any(parent is node for parent in extended.walk()):
                attributes[label] = value

    def count(label, unit):
        match = re.fullmatch(r"(\d+)\s+" + unit, rows.get(label, ""))
        if match is None:
            raise ValueError("官方个人页未返回有效" + label)
        return int(match[1])

    def enabled(node):
        while node is not None:
            style = re.sub(r"\s+", "", node.attrs.get("style", "")).lower()
            if (node.tag in ("script", "style", "template") or "disabled" in node.attrs
                    or "hidden" in node.attrs or node.attrs.get("aria-disabled") == "true"
                    or node.attrs.get("aria-hidden") == "true" or "display:none" in style
                    or "visibility:hidden" in style):
                return False
            node = node.parent
        return True

    available = any(enabled(node) and re.fullmatch(
        r"\s*(?:return\s+)?UserTool\.showBreakThongThan\(\s*(?:this)?\s*\)\s*;?\s*",
        node.attrs.get("onclick") or "") for node in page.walk())
    speed_per_minute = _cultivation_number(speed_match[1])
    speed_display = str(speed_per_minute).removesuffix(".0")
    return {"user_id": str(user_id), "realm": _cultivation_realm_text(realm),
            "cultivation": {"current": current, "minimum": minimum, "next": next_value, "text": cultivation.text()},
            "foundation": {"current": foundation_current, "maximum": foundation_max, "text": foundation.text()},
            "speed": {"per_minute": speed_per_minute, "text": f"每分钟 +{speed_display} 修为",
                      "basis": speed_node.attrs.get("title", "")},
            "status": _cultivation_status_text(status), "training_minutes": count("Đã tu luyện", "phút"),
            "read_chapters": count("Đã đọc", "chương"), "attributes": attributes,
            "breakthrough_available": available}


# 小说下载、机器人隔离账号与后台任务。

import copy
import math
from pathlib import Path
import random
from urllib.parse import parse_qs, unquote, urlsplit
import uuid

try:
    from astrbot.api import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)

from 功能文件.管理功能.基础功能.数据存储 import 文件缓存 as 文件缓存工具

_平台缓存调用 = 创建平台缓存调用('STV', 文件缓存工具.删除小说缓存文件)
from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取当前机器人AppID
from 功能文件.管理功能.基础功能.数据存储.运行状态数据库 import (
    已配置运行状态数据库, 读取运行状态值, 写入运行状态值, 获取数据库配置, 数据库连接错误,
    比较并更新运行状态值, 批量读取运行状态值,
)
from 功能文件.管理功能.小说功能.功能.文本处理 import 去除章节正文重复标题, 格式化小说字数

_锁表 = globals().get("_锁表") or {}
_任务表 = globals().get("_任务表") or {}
_资料任务表 = globals().get("_资料任务表") or {}
_资料快照 = globals().get("_资料快照") or {}
_运行状态 = globals().get("_运行状态") or {}
_阅读记录 = globals().get("_阅读记录") or {}
_待写阅读记录 = globals().get("_待写阅读记录") or {}
_阅读写入任务 = globals().get("_阅读写入任务") or {}
_阅读事件 = frozenset({
    "online", "online_state", "online_started", "online_retry_wait", "online_stopped", "heartbeat",
    "reading_book", "reading_detail", "reading_catalog", "reading_chapter", "reading_completed",
    "reward_status", "reward_collect", "reward_collected", "reward_not_collected", "reward_unavailable",
})
_奖励事件 = frozenset({"reward_status", "reward_collect", "reward_collected", "reward_not_collected", "reward_unavailable"})
_阅读错误分类 = frozenset({
    "unknown", "timeout", "network_error", "session_closed", "credential_invalid", "verification_required",
    "access_denied", "operation_unconfirmed", "business_error", "invalid_response", "empty_response",
    "response_too_large", "invalid_cookie", "empty_recommendations", "empty_catalog", "empty_content",
    "catalog_empty", "chapter_empty", "chinese_body_missing", "js_runtime_missing", "js_decode_failed",
    "reward_unavailable", "database_error", "reward_expired", "reward_not_found", "reward_rejected", "reward_login_required",
})
_服务运行 = globals().get("_服务运行", True)
_命名空间 = "stv_auth"
_状态键 = "account"
_阅读状态键 = "reading_runtime"
_资料状态键 = "account_panel"
_随机 = random.SystemRandom()
_声明 = "声明：本文件由机器人自动整理生成，仅供个人学习交流和临时阅读使用。内容版权归原作者及相关平台所有，请勿用于商业用途或二次传播。如喜欢本书，请支持正版。"


class _STV账号状态错误(ValueError):
    def __init__(self, category: str):
        提示 = {"invalid_scope": "请选择有效机器人", "account_state_invalid": "STV账号状态无效",
              "account_identity_invalid": "STV账号身份无效"}
        self.category = category if category in 提示 else "account_state_invalid"
        super().__init__(提示[self.category])


def _空状态() -> dict[str, Any]:
    return {"uid": "", "username": "", "cookies": [], "revision": "",
            "auth_status": "unknown", "online_enabled": False, "rewards_enabled": False,
            "last_event": "", "last_time": 0}


def _作用域(配置: Any) -> str:
    appid = 获取当前机器人AppID(配置)
    if not re.fullmatch(r"[0-9]{4,32}", str(appid or "")):
        raise _STV账号状态错误("invalid_scope")
    return appid


def _任务键(配置: Any) -> str:
    values = json.dumps(获取数据库配置(配置) if 已配置运行状态数据库(配置) else {}, sort_keys=True, default=str)
    _作用域(配置)
    return "shared:" + hashlib.sha256(values.encode()).hexdigest()


def _锁(配置: Any, *, 调度: bool = False) -> asyncio.Lock:
    key = "shared:scheduler" if 调度 else _任务键(配置)
    loop = asyncio.get_running_loop()
    if key not in _锁表 or _锁表[key][0] is not loop:
        _锁表[key] = (loop, asyncio.Lock())
    return _锁表[key][1]


def _读取(配置: Any) -> dict[str, Any]:
    _作用域(配置)
    if not 已配置运行状态数据库(配置):
        return _空状态()
    return _解析账号状态(读取运行状态值(配置, _命名空间, _状态键, ""))


def _解析账号状态(raw: str) -> dict[str, Any]:
    if not raw:
        return _空状态()
    try:
        state = json.loads(raw)
    except (TypeError, ValueError):
        raise _STV账号状态错误("account_state_invalid") from None
    if not isinstance(state, dict) or not isinstance(state.get("cookies"), list):
        raise _STV账号状态错误("account_state_invalid")
    if state.get("uid") and not re.fullmatch(r"[1-9][0-9]{0,31}", str(state["uid"])):
        raise _STV账号状态错误("account_identity_invalid")
    result = {**_空状态(), **{key: state[key] for key in _空状态() if key in state}}
    for field in ("online_enabled", "rewards_enabled"):
        result[field] = result[field] is True
    return result


async def _读状态(配置: Any) -> dict[str, Any]:
    state = await _平台同步调用(_读取, 配置)
    await _加载阅读记录(配置, state)
    return state


def _校验(检查: Callable[[], bool] | None) -> None:
    if 检查 is not None and not 检查():
        raise PermissionError("账号操作会话已结束")


async def _写状态(配置: Any, state: dict[str, Any], 检查: Callable[[], bool] | None = None) -> None:
    def write() -> None:
        _校验(检查)
        if not 已配置运行状态数据库(配置):
            raise ValueError("请先配置数据库")
        写入运行状态值(配置, _命名空间, _状态键, json.dumps(state, ensure_ascii=True, separators=(",", ":")))

    # 写线程结束前不释放账号锁，取消与重新登录不会交叉覆盖状态。
    task = asyncio.create_task(_平台同步调用(write))
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
        if not task.cancelled():
            task.exception()
        raise


def _阅读记录键(配置: Any, state: dict[str, Any]) -> tuple[str, str, str]:
    return _任务键(配置), str(state.get("uid") or ""), str(state.get("revision") or "")


def _规范阅读活动(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or not isinstance(value.get("event"), str) or value["event"] not in _阅读事件:
        return {}
    stamp = value.get("time")
    if type(stamp) is not int or not 0 < stamp < 10**12:
        return {}
    success = value.get("success")
    category = value.get("category")
    result = {"event": value["event"], "time": stamp,
              "success": success if type(success) is bool else None,
              "category": category if isinstance(category, str) and category in _阅读错误分类 else ""}
    if result["event"] == "reward_collected" and result["success"] is True:
        reward = _奖励日志摘要({"collected": True, "reward": value.get("reward")}).get("reward")
        if reward:
            result["reward"] = reward
    return result


def _规范阅读进度(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    due = value.get("next_read_at")
    if type(due) not in (int, float) or not 0 < due < 10**12 or not math.isfinite(due):
        return {}

    def identity(row: Any, count: int) -> bool:
        return (isinstance(row, (list, tuple)) and len(row) == count
                and isinstance(row[0], str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", row[0])
                and isinstance(row[1], str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", row[1])
                and (count == 2 or (isinstance(row[2], str) and 0 < len(row[2]) <= 200
                                    and not any(ord(c) < 32 or ord(c) == 127 for c in row[2]))))

    book = value.get("last_book")
    recent = value.get("recent")
    return {"next_read_at": due, "last_book": list(book) if identity(book, 2) else None,
            "recent": [list(row) for row in recent[-256:] if identity(row, 3)] if isinstance(recent, list) else []}


async def _加载阅读记录(配置: Any, state: dict[str, Any]) -> None:
    if not state.get("uid") or not 已配置运行状态数据库(配置):
        return
    key = _阅读记录键(配置, state)
    if _阅读记录.get(key, {}).get("loaded"):
        return
    lock_key = key[0] + ":reading_load"
    loop = asyncio.get_running_loop()
    if lock_key not in _锁表 or _锁表[lock_key][0] is not loop:
        _锁表[lock_key] = (loop, asyncio.Lock())
    async with _锁表[lock_key][1]:
        if _阅读记录.get(key, {}).get("loaded"):
            return
        try:
            raw = await _平台同步调用(读取运行状态值, 配置, _命名空间, _阅读状态键, "")
        except Exception as exc:
            logger.warning("STV阅读记录读取失败：error_type=%s", type(exc).__name__)
            # 未取得持久进度时交给原任务退避，不能空状态起步再覆盖旧记录。
            raise
        try:
            saved = json.loads(raw) if raw and len(raw) <= 256 * 1024 else {}
        except (TypeError, ValueError):
            saved = {}
        if (not isinstance(saved, dict) or saved.get("schema_version") != 1
                or saved.get("uid") != state["uid"] or saved.get("revision") != state["revision"]):
            saved = {}
        bucket = _阅读记录.get(key, {})
        memory = _规范阅读活动(bucket.get("reading"))
        stored = _规范阅读活动(saved.get("reading"))
        reading = memory if memory.get("time", 0) >= stored.get("time", 0) else stored
        old_logs = bucket.get("reward_logs")
        disk_logs = saved.get("reward_logs")
        old_logs = [_规范阅读活动(row) for row in old_logs[-100:]] if isinstance(old_logs, list) else []
        disk_logs = [_规范阅读活动(row) for row in disk_logs[-100:]] if isinstance(disk_logs, list) else []
        old_logs = [row for row in old_logs if row.get("event") in _奖励事件 and row.get("success") is not None]
        disk_logs = [row for row in disk_logs if row.get("event") in _奖励事件 and row.get("success") is not None]
        if "new_logs" in bucket:
            new_logs = [_规范阅读活动(row) for row in bucket["new_logs"][-100:]]
            logs = (disk_logs + [row for row in new_logs if row.get("event") in _奖励事件 and row.get("success") is not None])[-100:]
        else:
            logs = old_logs if old_logs and (not disk_logs or old_logs[-1]["time"] >= disk_logs[-1]["time"]) else disk_logs
        progress = _规范阅读进度(bucket.get("progress")) or _规范阅读进度(saved.get("progress"))
        # 热重载可能保留旧模块的内存桶；成功读库后立即迁入持久状态，
        # 即使挂时长已关闭且之后没有新事件，也不能在进程重启时丢失日志。
        migrate_memory = bool(bucket.get("reading") or bucket.get("reward_logs")
                              or bucket.get("progress") or bucket.get("new_logs"))
        while key not in _阅读记录 and len(_阅读记录) >= 128:
            _阅读记录.pop(next(iter(_阅读记录)))
        merged = {"reading": reading, "reward_logs": logs, "progress": progress, "loaded": True}
        _阅读记录[key] = merged
        if migrate_memory:
            _排队阅读记录(配置, state, merged)


def _写阅读记录同步(配置: Any, snapshot: dict[str, Any]) -> bool:
    snapshot = copy.deepcopy(snapshot)
    payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    # 运行状态列为 MySQL TEXT；保留全部100条受控日志，超预算时仅裁掉最早章节索引。
    recent = snapshot.get("progress", {}).get("recent", [])
    while len(payload.encode("utf-8")) > 60 * 1024 and recent:
        recent.pop(0)
        payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    for _ in range(3):
        account = 读取运行状态值(配置, _命名空间, _状态键, "")
        try:
            current = json.loads(account) if account else {}
        except (TypeError, ValueError):
            return True
        # 记录不能覆盖换号/退出后的状态，且账号本身始终由原账号路径维护。
        if (not isinstance(current, dict) or current.get("uid", "") != snapshot["uid"]
                or current.get("revision", "") != snapshot["revision"]):
            return True
        old = 读取运行状态值(配置, _命名空间, _阅读状态键, "")
        expected = {_状态键: account or None, _阅读状态键: old or None}
        values = {_阅读状态键: payload} if snapshot["uid"] else {}
        if 比较并更新运行状态值(配置, _命名空间, expected, values,
                              删除=None if snapshot["uid"] else [_阅读状态键]):
            return True
    return False


async def _等待阅读写入(task: Any) -> Any:
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # 不留下取消后仍可能写库的线程；等它结束后继续传播取消。
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.exception()
        raise


async def _执行阅读写入(scope: str) -> None:
    try:
        while (pending := _待写阅读记录.get(scope)) is not None:
            config, snapshot = pending
            task = asyncio.create_task(_平台同步调用(_写阅读记录同步, config, snapshot))
            written = await _等待阅读写入(task)
            if not written:
                logger.warning("STV阅读记录保存暂缓：reason=state_changed")
                return
            if _待写阅读记录.get(scope) is pending:
                _待写阅读记录.pop(scope, None)
    except Exception as exc:
        logger.warning("STV阅读记录保存失败：error_type=%s", type(exc).__name__)
    finally:
        if _阅读写入任务.get(scope) is asyncio.current_task():
            _阅读写入任务.pop(scope, None)


def _启动阅读写入(scope: str) -> None:
    task = _阅读写入任务.get(scope)
    if scope in _待写阅读记录 and (task is None or task.done()):
        _阅读写入任务[scope] = asyncio.create_task(_执行阅读写入(scope), name="STV阅读记录保存")


def _排队阅读记录(配置: Any, state: dict[str, Any], bucket: dict[str, Any], *, 清空: bool = False) -> None:
    if not 已配置运行状态数据库(配置) or (not 清空 and not bucket.get("loaded")):
        return
    config = copy.deepcopy(dict(配置))
    config["__mantou_bot_appid__"] = _作用域(配置)
    snapshot = {"schema_version": 1, "uid": str(state.get("uid") or ""),
                "revision": str(state.get("revision") or ""),
                "reading": _规范阅读活动(bucket.get("reading")),
                "reward_logs": copy.deepcopy(bucket.get("reward_logs", [])[-100:]),
                "progress": _规范阅读进度(bucket.get("progress"))}
    scope = _任务键(配置)
    _待写阅读记录[scope] = (config, snapshot)
    _启动阅读写入(scope)


async def _冲刷阅读记录(配置: Any = None) -> None:
    scopes = [_任务键(配置)] if 配置 is not None else list(set(_待写阅读记录) | set(_阅读写入任务))
    for scope in scopes:
        _启动阅读写入(scope)
    tasks = [_阅读写入任务[scope] for scope in scopes if scope in _阅读写入任务]
    if tasks:
        await _等待阅读写入(asyncio.gather(*tasks, return_exceptions=True))


async def _清理阅读记录(配置: Any, state: dict[str, Any]) -> None:
    scope = _任务键(配置)
    for key in list(_阅读记录):
        if key[0] == scope:
            _阅读记录.pop(key, None)
    _排队阅读记录(配置, state, {}, 清空=True)
    await _冲刷阅读记录(配置)


def _空资料() -> dict[str, Any]:
    return {"profile": None, "inventory": None, "profile_updated_at": 0, "inventory_updated_at": 0}


def _资料分片数(raw: str) -> int:
    try:
        meta = json.loads(raw) if raw else {}
        count = meta.get("parts", 0)
        return count if type(count) is int and 0 <= count <= 512 else 0
    except (ValueError, TypeError, AttributeError):
        return 0


def _资料批读(配置: Any, keys: list[str]) -> dict[str, str]:
    values = 批量读取运行状态值(配置, tuple((_命名空间, key) for key in keys))
    return {key: values[(_命名空间, key)] for key in keys if (_命名空间, key) in values}


def _解读资料(values: dict[str, str], state: dict[str, Any]) -> dict[str, Any]:
    try:
        raw = values.get(_资料状态键, "")
        meta = json.loads(raw) if raw else {}
        if (meta.get("schema_version") != 1 or meta.get("uid") != state["uid"]
                or meta.get("revision") != state["revision"]):
            return _空资料()
        count = _资料分片数(raw)
        if not count:
            return _空资料()
        payload = "".join(values[f"{_资料状态键}:{i}"] for i in range(count))
        if hashlib.sha256(payload.encode()).hexdigest() != meta.get("sha256"):
            return _空资料()
        data = json.loads(payload)
        result = _空资料()
        for field in ("profile", "inventory"):
            value = data.get(field)
            stamp = data.get(field + "_updated_at")
            if not isinstance(value, dict) or type(stamp) is not int or not 0 < stamp < 10**12:
                continue
            if field == "profile" and str(value.get("user_id")) != state["uid"]:
                continue
            if field == "inventory" and not all(isinstance(value.get(name), list) for name in ("list", "act")):
                continue
            result[field] = _安全资料(value)
            result[field + "_updated_at"] = stamp
        return result
    except (ValueError, TypeError, KeyError, AttributeError):
        return _空资料()


def _读取资料同步(配置: Any, state: dict[str, Any]) -> dict[str, Any]:
    for _ in range(3):
        raw = 读取运行状态值(配置, _命名空间, _资料状态键, "")
        keys = [_状态键, _资料状态键, *[f"{_资料状态键}:{i}" for i in range(_资料分片数(raw))]]
        values = _资料批读(配置, keys)
        if values.get(_资料状态键, "") != raw:
            continue
        try:
            account = json.loads(values.get(_状态键, "{}"))
        except (ValueError, TypeError):
            return _空资料()
        if account.get("uid") != state["uid"] or account.get("revision") != state["revision"]:
            return _空资料()
        return _解读资料(values, state)
    raise STVError("snapshot_changed")


async def _加载资料快照(配置: Any, state: dict[str, Any]) -> None:
    if not state.get("uid") or not 已配置运行状态数据库(配置):
        return
    key = _阅读记录键(配置, state)
    if key in _资料快照:
        return
    data = await _平台同步调用(_读取资料同步, 配置, state)
    # 并发摘要不能覆盖刚完成的刷新；身份由键和数据库二次核验隔离。
    if key not in _资料快照:
        while len(_资料快照) >= 128:
            _资料快照.pop(next(iter(_资料快照)))
        _资料快照[key] = data


def _写资料同步(配置: Any, state: dict[str, Any], updates: dict[str, Any], 清空: bool = False,
                期望资料: dict[str, Any] | None = None) -> dict[str, Any] | None:
    for _ in range(3):
        raw = 读取运行状态值(配置, _命名空间, _资料状态键, "")
        old_count = _资料分片数(raw)
        keys = [_状态键, _资料状态键, *[f"{_资料状态键}:{i}" for i in range(old_count)]]
        values = _资料批读(配置, keys)
        if values.get(_资料状态键, "") != raw:
            continue
        try:
            account = json.loads(values.get(_状态键, "{}"))
        except (ValueError, TypeError):
            return None
        if (account.get("uid", "") != state["uid"] or account.get("revision", "") != state["revision"]
                or (not 清空 and account.get("cookies") != state["cookies"])
                or (not 清空 and account.get("auth_status") == "invalid")):
            return None
        expected = {key: values.get(key) for key in keys}
        if 清空:
            if 比较并更新运行状态值(配置, _命名空间, expected, {}, 删除=keys[1:]):
                return _空资料()
            continue
        result = _解读资料(values, state)
        accepted = copy.deepcopy(updates)
        if 期望资料 is not None:
            # 查询期间突破等操作已保存新资料时，旧查询不得把同字段写回旧值。
            for field in ("profile", "inventory"):
                stamp = field + "_updated_at"
                if (field in accepted and (result.get(field) != 期望资料.get(field)
                                          or result.get(stamp) != 期望资料.get(stamp))):
                    accepted.pop(field, None)
                    accepted.pop(stamp, None)
        if not accepted:
            return result
        result.update(accepted)
        payload = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        # MySQL TEXT 按 UTF-8 字节限额；分片与索引在同一事务提交，不截断库存。
        parts = [payload[i:i + 12000] for i in range(0, len(payload), 12000)]
        if len(parts) > 512:
            raise STVError("response_too_large")
        extra = [f"{_资料状态键}:{i}" for i in range(old_count, len(parts))]
        extra_values = _资料批读(配置, extra) if extra else {}
        expected.update({key: extra_values.get(key) for key in extra})
        meta = {"schema_version": 1, "uid": state["uid"], "revision": state["revision"],
                "parts": len(parts), "sha256": hashlib.sha256(payload.encode()).hexdigest()}
        writes = {_资料状态键: json.dumps(meta, separators=(",", ":"))}
        writes.update({f"{_资料状态键}:{i}": part for i, part in enumerate(parts)})
        removed = [f"{_资料状态键}:{i}" for i in range(len(parts), old_count)]
        if 比较并更新运行状态值(配置, _命名空间, expected, writes, 删除=removed):
            return result
    raise STVError("snapshot_changed")


async def _保存资料(配置: Any, state: dict[str, Any], updates: dict[str, Any], *, 清空: bool = False,
                  期望资料: dict[str, Any] | None = None) -> None:
    task = asyncio.create_task(_平台同步调用(_写资料同步, 配置, copy.deepcopy(state), updates, 清空, 期望资料))
    result = await _等待阅读写入(task)
    if result is None:
        raise STVError("snapshot_changed")
    if 清空:
        for key in list(_资料快照):
            if key[0] == _任务键(配置):
                _资料快照.pop(key, None)
    elif state.get("uid"):
        _资料快照[_阅读记录键(配置, state)] = result


def _资料锁(配置: Any) -> asyncio.Lock:
    key = _任务键(配置) + ":details"
    loop = asyncio.get_running_loop()
    if key not in _锁表 or _锁表[key][0] is not loop:
        _锁表[key] = (loop, asyncio.Lock())
    return _锁表[key][1]


async def _刷新资料(配置: Any, fields: tuple[str, ...] = ("profile", "inventory"), *,
                  检查: Callable[[], bool] | None = None, 后台: bool = False,
                  预期身份: tuple[str, str] | None = None) -> dict[str, Any]:
    async with _资料锁(配置):
        _校验(检查)
        async with _锁(配置):
            state = await _读状态(配置)
            if 预期身份 is not None and (state["uid"], state["revision"]) != 预期身份:
                raise STVError("snapshot_changed")
            if not state["uid"] or not state["cookies"] or state["auth_status"] == "invalid":
                raise STVError("credential_invalid")
        if 后台 and not _服务运行:
            return {}
        await _加载资料快照(配置, state)
        expected_details = copy.deepcopy(_资料快照.get(_阅读记录键(配置, state), _空资料()))
        methods = {"profile": "cultivation", "inventory": "inventory"}
        async with STVClient(cookies=state["cookies"], uid=state["uid"]) as client:
            tasks = [asyncio.create_task(getattr(client, methods[field])()) for field in fields]
            try:
                results = await asyncio.gather(*tasks, return_exceptions=True)
                updated_cookies = client.export_cookies()
            except BaseException:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise
        _校验(检查)
        async with _锁(配置):
            latest = await _读状态(配置)
            if (latest["uid"] != state["uid"] or latest["revision"] != state["revision"]
                    or latest["cookies"] != state["cookies"] or (后台 and not _服务运行)):
                raise STVError("snapshot_changed")
            updates = {}
            errors = []
            for field, result in zip(fields, results):
                if isinstance(result, BaseException):
                    if not isinstance(result, Exception):
                        raise result
                    errors.append(result)
                    logger.warning("STV资料同步失败：stage=%s, error_type=%s, category=%s",
                                   field, type(result).__name__, getattr(result, "category", "unknown"))
                    if getattr(result, "category", "") == "credential_invalid":
                        await _失效(配置, latest, result)
                        raise result
                else:
                    updates[field] = _安全资料(result)
                    updates[field + "_updated_at"] = int(time.time())
            if updates:
                if latest["cookies"] != updated_cookies:
                    latest.update(cookies=updated_cookies, auth_status="valid")
                    await _写状态(配置, latest, 检查)
                await _保存资料(配置, latest, updates, 期望资料=expected_details)
            if errors and not 后台:
                raise errors[0]
            return _摘要(配置, latest)


async def _资料后台任务(配置: Any, revision: str | None) -> None:
    uid = None
    try:
        while _服务运行:
            started = time.monotonic()
            try:
                state = await _读状态(配置)
                if (not state["uid"] or not state["cookies"] or state["auth_status"] == "invalid"
                        or (revision is not None and revision != state["revision"])
                        or (uid is not None and uid != state["uid"])):
                    return
                uid, revision = state["uid"], state["revision"]
                await _加载资料快照(配置, state)
                await _刷新资料(配置, 后台=True, 预期身份=(uid, revision))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("STV资料同步失败：stage=refresh, error_type=%s, category=%s",
                               type(exc).__name__, getattr(exc, "category", "unknown"))
            await asyncio.sleep(max(1, 60 - (time.monotonic() - started)))
    finally:
        key = _任务键(配置)
        if _资料任务表.get(key) is asyncio.current_task():
            _资料任务表.pop(key, None)


def _奖励日志摘要(result: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(result, dict):
        return {}
    summary: dict[str, Any] = {}
    category = result.get("category")
    if result.get("collected") is False and isinstance(category, str) and category in {
        "reward_expired", "reward_not_found", "reward_rejected",
    }:
        summary["category"] = category
    code = (result.get("result") or {}).get("code") if isinstance(result.get("result"), dict) else None
    if type(code) is int or type(code) is str:
        value = str(code)
        if re.fullmatch(r"-?[0-9]{1,12}", value):
            summary["code"] = value
    reward = result.get("reward")
    if result.get("collected") is True and isinstance(reward, dict):
        name = reward.get("name")
        if (isinstance(name, str) and 0 < len(name) <= 80
                and not any(ord(char) < 32 or ord(char) == 127 for char in name)):
            if _inventory_chinese_text(name):
                item = {"name": name}
                for field in ("level", "count"):
                    value = reward.get(field)
                    if type(value) is int and 0 <= value <= 999999999999 and (field != "count" or value > 0):
                        item[field] = value
                summary["reward"] = item
    return summary


def _记录阅读活动(配置: Any, state: dict[str, Any], event: str, *,
                    success: bool | None = None, exc: Exception | None = None,
                    奖励结果: dict[str, Any] | None = None) -> None:
    if event not in _阅读事件 or not state.get("uid"):
        return
    category = ""
    if exc is not None:
        if isinstance(exc, 数据库连接错误):
            category = "database_error"
        elif isinstance(exc, TimeoutError):
            category = "timeout"
        elif isinstance(exc, ConnectionError):
            category = "network_error"
        else:
            raw = getattr(exc, "category", "unknown")
            category = raw if isinstance(raw, str) and raw in _阅读错误分类 else "unknown"
        success = False
    key = _阅读记录键(配置, state)
    if key not in _阅读记录:
        # 长期进程的历史账号记录也有上限，不把账号身份放进返回内容。
        while len(_阅读记录) >= 128:
            _阅读记录.pop(next(iter(_阅读记录)))
        _阅读记录[key] = {"reading": {}, "reward_logs": [], "new_logs": []}
    reward = _奖励日志摘要(奖励结果)
    if exc is None and event == "reward_not_collected" and success is False:
        category = reward.get("category", "")
    record = {"event": event, "time": int(time.time()), "success": success, "category": category}
    if event == "reward_collected" and success is True and "reward" in reward:
        record["reward"] = reward["reward"]
    bucket = _阅读记录[key]
    bucket["reading"] = record
    if event in _奖励事件 and success is not None:
        bucket["reward_logs"] = [*bucket["reward_logs"], record][-100:]
        if not bucket.get("loaded"):
            bucket["new_logs"] = [*bucket.get("new_logs", []), record][-100:]
    _排队阅读记录(配置, state, bucket)


def _阅读摘要(配置: Any, state: dict[str, Any]) -> dict[str, Any]:
    bucket = _阅读记录.get(_阅读记录键(配置, state), {})
    return {
        "reading": copy.deepcopy(bucket.get("reading") or {"event": "", "time": 0, "success": None, "category": ""}),
        "reward_logs": copy.deepcopy(bucket.get("reward_logs", [])),
    }


def _日志(配置: Any, state: dict[str, Any], event: str, exc: Exception | None = None, *,
          记录活动: bool = True, 奖励结果: dict[str, Any] | None = None) -> None:
    if 记录活动:
        _记录阅读活动(配置, state, event, success=exc is None and event != "reward_not_collected",
                  exc=exc, 奖励结果=奖励结果)
    now = int(time.time())
    _运行状态[_任务键(配置)] = {"last_event": event, "last_time": now}
    if exc is None:
        message = "STV账号任务：appid=%s, uid=%s, event=%s"
        values = [_作用域(配置), state.get("uid") or "none", event]
        if event in {"reward_collected", "reward_not_collected"}:
            result = _奖励日志摘要(奖励结果)
            if event == "reward_not_collected":
                message += ", category=%s, code=%s"
                values.extend((result.get("category", "unknown"), result.get("code", "none")))
            elif "reward" in result:
                message += ", 领取物品=%s"
                values.append(result["reward"]["name"])
                for field, label in (("level", "等级"), ("count", "数量")):
                    if field in result["reward"]:
                        message += ", " + label + "=%s"
                        values.append(result["reward"][field])
        logger.info(message, *values)
    elif getattr(exc, "category", "") == "breakthrough_unavailable":
        logger.info("STV账号任务未提交：appid=%s, uid=%s, stage=%s, reason=breakthrough_unavailable",
                    _作用域(配置), state.get("uid") or "none", event)
    else:
        message = "STV账号任务失败：appid=%s, uid=%s, stage=%s, error_type=%s, category=%s, http_status=%s, code=%s"
        values = [_作用域(配置), state.get("uid") or "none", event, type(exc).__name__,
                  exc.reason if isinstance(exc, 数据库连接错误) else getattr(exc, "category", "unknown"),
                  getattr(exc, "http_status", None),
                  exc.mysql_code if isinstance(exc, 数据库连接错误) else getattr(exc, "code", None)]
        if isinstance(exc, STVError) and exc.category == "chinese_body_missing":
            message += ", body_reason=%s"
            reason = getattr(exc, "body_reason", None)
            values.append(reason if type(reason) is str and reason in _BODY_REASONS else "unknown")
        if event == "cultivation":
            stage = getattr(exc, "request_stage", "unknown")
            stage = stage if isinstance(stage, str) and stage in {"account_info", "cultivation_page"} else "unknown"
            attempts = getattr(exc, "attempts", None)
            attempts = attempts if type(attempts) is int and attempts in {1, 2} else "none"
            kind = getattr(exc, "timeout_kind", "none")
            kind = kind if isinstance(kind, str) and kind in {
                "connection_timeout", "read_timeout", "total_timeout", "attempt_timeout", "none",
            } else "unknown"
            message += ", request_stage=%s, attempts=%s, timeout_kind=%s"
            values.extend((stage, attempts, kind))
        logger.warning(message, *values)


def _账号版本(配置: Any, state: dict[str, Any]) -> str:
    if not state["uid"]:
        return ""
    # 登录代次在同 UID 重登时也会变更。仅没有代次的旧记录使用原会话区分。
    identity = [_任务键(配置), state["uid"], state["revision"] or state["cookies"]]
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _核对删除版本(配置: Any, state: dict[str, Any], 预期版本: str) -> None:
    if not 预期版本 or _账号版本(配置, state) != 预期版本:
        raise STVError("account_changed")


def _摘要(配置: Any, state: dict[str, Any]) -> dict[str, Any]:
    task = _任务表.get(_任务键(配置))
    return {key: state[key] for key in ("uid", "username", "auth_status", "online_enabled", "rewards_enabled", "last_event", "last_time")} | {
        "revision": _账号版本(配置, state),
        "logged_in": bool(state["uid"] and state["cookies"] and state["auth_status"] != "invalid"),
        "running": bool(state["online_enabled"] and state["auth_status"] != "invalid" and task and not task.done()),
        **_运行状态.get(_任务键(配置), {}),
        **_阅读摘要(配置, state),
        "details": copy.deepcopy(_资料快照.get(_阅读记录键(配置, state), _空资料())),
    }


async def 读取STV账号摘要(配置: Any) -> dict[str, Any]:
    # 只读取已持久化的整行快照，不等待后台网络或消耗操作持有的账号锁。
    state = await _读状态(配置)
    await _加载资料快照(配置, state)
    return _摘要(配置, state)


async def _失效(配置: Any, state: dict[str, Any], exc: Exception) -> None:
    if getattr(exc, "category", "") == "credential_invalid":
        state.update(auth_status="invalid", online_enabled=False, rewards_enabled=False,
                     last_event="credential_invalid", last_time=int(time.time()))
        await _写状态(配置, state)


async def 登录STV账号(配置: Any, username: str, password: str, *, 注册: bool = False,
                     重复密码: str = "", 提交前校验: Callable[[], bool] | None = None) -> dict[str, Any]:
    async with _锁(配置):
        _校验(提交前校验)
        if not 已配置运行状态数据库(配置):
            raise ValueError("请先配置数据库")
        old = await _读状态(配置)
        _校验(提交前校验)
        stage = "register" if 注册 else "login"
        try:
            async with STVClient() as client:
                client.mutation_guard = 提交前校验
                if 注册:
                    registered = await client.register(username, password, 重复密码)
                    if not registered.get("logged_in"):
                        _日志(配置, old, "registered_login_required")
                        return {**_摘要(配置, old), "registered": True, "registration_logged_in": False}
                    info = registered["info"]
                else:
                    info = await client.login(username, password)
                _校验(提交前校验)
                state = {**_空状态(), "uid": str(info["id"]), "username": username.strip(),
                         "cookies": client.export_cookies(), "revision": uuid.uuid4().hex,
                         "auth_status": "valid", "last_event": stage, "last_time": int(time.time())}
                await _写状态(配置, state, 提交前校验)
                await _清理阅读记录(配置, state)
                await _保存资料(配置, state, {}, 清空=True)
                _日志(配置, state, stage)
        except Exception as exc:
            _日志(配置, old, stage, exc)
            raise
    await _同步任务(配置)
    return {**await 读取STV账号摘要(配置), **({"registered": True, "registration_logged_in": True} if 注册 else {})}


async def 删除STV账号(配置: Any, *, 预期版本: str, 提交前校验: Callable[[], bool] | None = None) -> dict[str, Any]:
    _校验(提交前校验)
    if not isinstance(预期版本, str) or not re.fullmatch(r"[a-f0-9]{64}", 预期版本):
        raise STVError("account_changed")
    await _取消作用域任务(配置, 预期版本=预期版本, 提交前校验=提交前校验)

    def clear() -> dict[str, Any]:
        raw = 读取运行状态值(配置, _命名空间, _状态键, "")
        state = _解析账号状态(raw)
        _核对删除版本(配置, state, 预期版本)
        _校验(提交前校验)
        empty = json.dumps(_空状态(), separators=(",", ":"))
        if not 比较并更新运行状态值(配置, _命名空间, {_状态键: raw}, {_状态键: empty}):
            raise STVError("account_changed")
        return state

    try:
        async with _锁(配置):
            state = await _等待阅读写入(asyncio.create_task(_平台同步调用(clear)))
            await _清理阅读记录(配置, _空状态())
            await _保存资料(配置, _空状态(), {}, 清空=True)
            _日志(配置, state, "logout")
    finally:
        # 取消旧任务后若发生换号或写入冲突，按最新状态恢复调度。
        await _同步任务(配置)
    return await 读取STV账号摘要(配置)


async def 设置STV开关(配置: Any, 名称: str, 启用: bool, *,
                    提交前校验: Callable[[], bool] | None = None) -> dict[str, Any]:
    if 名称 not in {"online", "rewards"} or type(启用) is not bool:
        raise ValueError("开关参数无效")
    _校验(提交前校验)
    if not 启用:
        await _取消作用域任务(配置)
    async with _锁(配置):
        state = await _读状态(配置)
        if 启用 and (not state["uid"] or not state["cookies"] or state["auth_status"] == "invalid"):
            raise ValueError("请先登录STV账号")
        state[名称 + "_enabled"] = 启用
        await _写状态(配置, state, 提交前校验)
        _日志(配置, state, 名称 + ("_enabled" if 启用 else "_disabled"))
    await _同步任务(配置)
    return await 读取STV账号摘要(配置)


def _安全资料(value: Any) -> Any:
    """账号面板只返回业务展示字段，不透传远程原始对象。"""
    if isinstance(value, dict):
        allowed = {"user_id", "username", "realm", "cultivation", "foundation", "speed", "status", "training_minutes",
                   "read_chapters", "attributes", "breakthrough_available", "current", "maximum", "minimum", "next",
                   "per_minute", "basis", "text", "max", "min", "value",
                   "success", "used", "item_id", "type", "before", "after", "refresh_error", "list", "act",
                   "name", "info", "level", "i", "n", "t", "ac", "l", "d", "id", "title", "amount", "count", "group_key"}
        result = {key: _安全资料(item) for key, item in value.items() if key in allowed}
        if "icon" in value:
            result["icon"] = _inventory_icon_url(value["icon"])
        if isinstance(value.get("attributes"), dict):
            result["attributes"] = {_文本(key)[:80]: _安全资料(item)
                                    for key, item in list(value["attributes"].items())[:100]}
        return result
    if isinstance(value, list):
        return [_安全资料(item) for item in value]
    if isinstance(value, str):
        text = html.unescape(re.sub(r"<[^>]*>", "", value))
        return re.sub(r"https?://\S+", "", text)[:4000]
    if value is None or type(value) in (int, float, bool):
        return value
    return None


async def 执行STV账号操作(配置: Any, 操作: str, 物品ID: str = "", *,
                        提交前校验: Callable[[], bool] | None = None,
                        附带摘要: bool = False) -> dict[str, Any]:
    methods = {"refresh": "account_info", "cultivation": "cultivation", "breakthrough": "breakthrough",
               "inventory": "inventory", "item": "inventory_item", "use": "use_item"}
    if 操作 not in methods:
        raise ValueError("账号操作无效")
    if 操作 in {"cultivation", "inventory"}:
        field = "profile" if 操作 == "cultivation" else "inventory"
        summary = await _刷新资料(配置, (field,), 检查=提交前校验)
        result = summary["details"][field]
        return {"summary": summary, "result": result} if 附带摘要 else result
    async with _锁(配置):
        _校验(提交前校验)
        state = await _读状态(配置)
        _校验(提交前校验)
        if not state["uid"] or not state["cookies"] or state["auth_status"] == "invalid":
            raise ValueError("请先登录STV账号")
        try:
            async with STVClient(cookies=state["cookies"], uid=state["uid"]) as client:
                client.mutation_guard = 提交前校验
                method = getattr(client, methods[操作])
                result = await method(物品ID) if 操作 in {"item", "use"} else await method()
                _校验(提交前校验)
                state.update(cookies=client.export_cookies(), auth_status="valid",
                             last_event=操作, last_time=int(time.time()))
                await _写状态(配置, state, 提交前校验)
                _日志(配置, state, 操作)
                if 操作 == "breakthrough" and isinstance(result.get("after"), dict):
                    await _保存资料(配置, state, {"profile": _安全资料(result["after"]),
                                                "profile_updated_at": int(time.time())})
                await _加载资料快照(配置, state)
                summary = _摘要(配置, state)
                result = summary if 操作 == "refresh" else _安全资料(result)
                return {"summary": summary, "result": result} if 附带摘要 else result
        except Exception as exc:
            await _失效(配置, state, exc)
            _日志(配置, state, 操作, exc)
            raise


async def _同步任务(配置: Any) -> None:
    async with _锁(配置, 调度=True):
        await _替换任务(配置)


async def _替换任务(配置: Any) -> None:
    key = _任务键(配置)
    old_tasks = []
    for table in (_任务表, _资料任务表):
        for old_key in list(table):
            if old_key != key:
                old_tasks.append(table.pop(old_key))
    for task in old_tasks:
        if task is not asyncio.current_task() and not task.done():
            task.cancel()
    if old_tasks:
        await asyncio.gather(*old_tasks, return_exceptions=True)
    if not _服务运行:
        return
    async with _锁(配置):
        try:
            state = await _读状态(配置)
        except Exception as exc:
            if not _可恢复后台错误(exc):
                raise
            state = None
    identity = (state["uid"], state["revision"]) if state else None
    snapshot = copy.deepcopy(dict(配置))
    snapshot["__mantou_bot_appid__"] = _作用域(配置)
    logged_in = state is None or bool(state["uid"] and state["cookies"] and state["auth_status"] != "invalid")
    for table, enabled, worker, name in (
        (_任务表, logged_in and (state is None or state["online_enabled"]), _后台任务, "STV在线任务:"),
        (_资料任务表, logged_in, _资料后台任务, "STV资料同步:"),
    ):
        task = table.get(key)
        if (enabled and task and not task.done() and
                (state is None or getattr(task, "_stv_identity", None) == identity)):
            continue
        if task and task is not asyncio.current_task() and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if _服务运行 and enabled:
            task = asyncio.create_task(worker(snapshot, state["revision"] if state else None),
                                       name=name + _作用域(配置))
            task._stv_identity = identity
            table[key] = task
        elif table.get(key) is task:
            table.pop(key, None)


async def _取消作用域任务(配置: Any, *, 预期版本: str | None = None,
                     提交前校验: Callable[[], bool] | None = None) -> None:
    async with _锁(配置, 调度=True):
        if 预期版本 is not None:
            # 持有调度锁期间不会安装新账号的任务，旧页面不能取消当前任务。
            _核对删除版本(配置, await _平台同步调用(_读取, 配置), 预期版本)
            _校验(提交前校验)
        key = _任务键(配置)
        task = _任务表.pop(key, None)
        if task and task is not asyncio.current_task() and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def 启动STV后台任务(配置: Any = None) -> None:
    global _服务运行
    _服务运行 = True
    # 先恢复服务生命周期；无配置时不借用调用方的机器人作用域。
    if 配置 is None:
        return
    # 生命周期尚未枚举到机器人时没有账号作用域，不能恢复任务或借用其他机器人。
    if not 获取当前机器人AppID(配置):
        return
    await _同步任务(配置)


async def 停止STV后台任务() -> None:
    global _服务运行
    _服务运行 = False
    tasks = list(_任务表.values()) + list(_资料任务表.values())
    _任务表.clear()
    _资料任务表.clear()
    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    await _冲刷阅读记录()
    await _close_idle_connector()


def _可恢复后台错误(exc: Exception) -> bool:
    if isinstance(exc, 数据库连接错误):
        return exc.reason in {"dns", "timeout", "network", "server_busy"} or exc.mysql_code in {2006, 2013}
    return isinstance(exc, (TimeoutError, ConnectionError)) or (
        isinstance(exc, STVError) and exc.category in {"timeout", "network_error", "session_closed"}
    )


async def _后台任务(配置: Any, revision: str | None) -> None:
    state = _空状态()
    uid = None
    failures = 0
    try:
        while _服务运行:
            entered = False
            try:
                state = await _读状态(配置)
                if (not _服务运行 or not state["online_enabled"] or not state["uid"] or not state["cookies"]
                        or state["auth_status"] == "invalid"
                        or (revision is not None and state["revision"] != revision)
                        or (uid is not None and state["uid"] != uid)):
                    return
                revision, uid = state["revision"], state["uid"]
                entered = True
                failure = await _执行在线任务(配置, revision, uid)
                if failure is None:
                    return
                failed_state, exc = failure
                if failed_state["revision"] == revision and failed_state["uid"] == uid:
                    state = failed_state
                raise exc
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if not entered:
                    _日志(配置, state, "online_state", exc)
                if _可恢复后台错误(exc):
                    failures += 1
                    _日志(配置, state, "online_retry_wait")
                    await asyncio.sleep(min(5 * 2 ** min(failures - 1, 6), 300))
                    # 每次恢复都重新校验固定账号代次、身份和最新开关；不保存旧会话奖励。
                    continue
                # 无法恢复时同步关闭当前账号的挂时长，避免开关亮着但任务已消失。
                while _服务运行:
                    try:
                        async with _锁(配置):
                            latest = await _读状态(配置)
                            if (_服务运行 and revision is not None and latest["revision"] == revision
                                    and latest["uid"] == uid and latest["online_enabled"]):
                                if latest["cookies"] != state["cookies"]:
                                    break
                                latest.update(online_enabled=False, last_event="online_error", last_time=int(time.time()))
                                await _写状态(配置, latest)
                        return
                    except Exception as update_exc:
                        _日志(配置, state, "online_state", update_exc)
                        if not _可恢复后台错误(update_exc):
                            return
                        # 只恢复关闭状态的读写，不因同步失败重跑在线或领奖操作。
                        failures += 1
                        await asyncio.sleep(min(5 * 2 ** min(failures - 1, 6), 300))
    except asyncio.CancelledError:
        _日志(配置, state, "online_stopped")
        raise
    finally:
        key = _任务键(配置)
        if _任务表.get(key) is asyncio.current_task():
            _任务表.pop(key, None)


async def _执行在线任务(配置: Any, revision: str, uid: str) -> tuple[dict[str, Any], Exception] | None:
    state = _空状态()
    stage = "online"
    reward_pending = False
    reward_result = None
    reward_details = None
    try:
        state = await _读状态(配置)

        def current(row: dict[str, Any]) -> bool:
            return (_服务运行 and row["revision"] == revision and row["uid"] == uid
                    and row["online_enabled"] and row["auth_status"] != "invalid")

        progress = _规范阅读进度(_阅读记录.get(_阅读记录键(配置, state), {}).get("progress"))
        heartbeat_due = time.monotonic()
        reading_due = heartbeat_due + max(0, min(300, progress.get("next_read_at", 0) - time.time()))
        reward_due = float("inf")
        reward_cid = ""
        reward_needs_clear = False
        recent: list[tuple[str, str, str]] = [tuple(row) for row in progress.get("recent", [])]
        last_book = tuple(progress["last_book"]) if progress.get("last_book") else None
        reading_stage = "book"
        chapter: dict[str, Any] = {}
        failures = 0
        if not current(state):
            return
        _日志(配置, state, "online_started")
        while True:
            async with _锁(配置):
                state = await _读状态(配置)
                if not current(state):
                    return
                cookies = copy.deepcopy(state["cookies"])
            async with STVClient(cookies=cookies, uid=uid) as client:
                # 前台刷新可能更新 Cookie；旧会话不能覆盖它或据其失败误标失效。
                # 发生变化时关闭旧会话，按最新持久快照重建，奖励通知不跨会话复用。
                reward_cid = ""
                reward_due = float("inf")
                reward_attempted = False
                while True:
                    async with _锁(配置):
                        state = await _读状态(配置)
                        if not current(state):
                            return
                        if state["cookies"] != cookies:
                            break
                    now = time.monotonic()
                    try:
                        if now >= heartbeat_due:
                            stage = "heartbeat"
                            _记录阅读活动(配置, state, stage)
                            await client.heartbeat()
                            heartbeat_due = time.monotonic() + 120
                            async with _锁(配置):
                                state = await _读状态(配置)
                                if not current(state):
                                    return
                                if state["cookies"] != cookies:
                                    break
                                cookies = client.export_cookies()
                                state.update(cookies=cookies, auth_status="valid")
                                await _写状态(配置, state)
                                _日志(配置, state, "heartbeat")
                        if reward_cid and state["rewards_enabled"] and now >= reward_due:
                            stage = "reward_status"
                            _记录阅读活动(配置, state, stage)
                            final_check = now >= reading_due
                            reward_due = float("inf") if final_check else reading_due
                            offered = await client.reward_status()
                            async with _锁(配置):
                                state = await _读状态(配置)
                                if not current(state):
                                    return
                                if state["cookies"] != cookies:
                                    break
                                if not offered:
                                    reward_needs_clear = False
                                if offered and not reward_needs_clear and state["rewards_enabled"]:
                                    stage = "reward_collect"
                                    reward_result = None
                                    reward_details = None
                                    # 消耗仍串行；领取前持久关闭，取消或未知结果不重放。
                                    state["rewards_enabled"] = False
                                    await _写状态(配置, state)
                                    _记录阅读活动(配置, state, stage)
                                    reward_pending, reward_result = True, None
                                    reward_attempted = True
                                    reward_details = await client.collect_reward(reward_cid)
                                    reward_result = reward_details.get("collected") is True
                                    # 无通知 ID；拒绝后的连续可领标记不可当作新通知。
                                    reward_needs_clear = not reward_result
                                    # 领奖结果已经明确，后续状态保存失败也不能改写成领取失败。
                                    _日志(配置, state, "reward_collected" if reward_result else "reward_not_collected",
                                        奖励结果=reward_details)
                                    reward_pending = False
                                    await _冲刷阅读记录(配置)
                                    reward_cid = ""
                                    state["rewards_enabled"] = True
                                    await _写状态(配置, state)
                                elif final_check:
                                    reward_cid = ""
                                    if not offered and state["rewards_enabled"]:
                                        _日志(配置, state, "reward_unavailable")
                        if now >= reading_due:
                            stage = "reading_" + reading_stage
                            _记录阅读活动(配置, state, stage)
                            reading_due = time.monotonic() + 2
                            if reading_stage == "book":
                                reward_cid = ""
                                books = await client.recommended()
                                choices = [row for row in books if (str(row["host"]), str(row["id"])) != last_book]
                                if not choices:
                                    choices = books
                                if not choices:
                                    raise STVError("empty_recommendations")
                                book = _随机.choice(choices)
                            elif reading_stage == "detail":
                                await client.detail(*last_book)
                            elif reading_stage == "catalog":
                                catalog = await client.catalog(*last_book)
                                available = [row for row in catalog if not row.get("vip_locked")]
                                choices = [row for row in available if (*last_book, str(row["cid"])) not in recent]
                                if not choices:
                                    choices = available
                                if not choices:
                                    raise STVError("empty_catalog")
                                next_chapter = _随机.choice(choices)
                            else:
                                body = await client.chapter(*last_book, str(chapter["cid"]), reward_reading=True)
                                chars = len(re.sub(r"\s", "", body["content"]))
                                if not chars:
                                    raise STVError("empty_content")
                            # 只接受仍属于当前账号/开关的结果；网络期间不占账号锁。
                            async with _锁(配置):
                                state = await _读状态(配置)
                                if not current(state):
                                    return
                                if state["cookies"] != cookies:
                                    break
                                if reading_stage == "book":
                                    last_book = (str(book["host"]), str(book["id"]))
                                    reading_stage = "detail"
                                elif reading_stage == "detail":
                                    reading_stage = "catalog"
                                elif reading_stage == "catalog":
                                    chapter = next_chapter
                                    reading_stage = "chapter"
                                else:
                                    recent = [*recent, (*last_book, str(chapter["cid"]))][-256:]
                                    delay = _随机.randint(180, 300)
                                    chapter_ready_at = time.monotonic()
                                    reading_due = chapter_ready_at + delay
                                    _阅读记录[_阅读记录键(配置, state)]["progress"] = {
                                        "next_read_at": time.time() + delay,
                                        "last_book": list(last_book), "recent": [list(row) for row in recent],
                                    }
                                    if body.get("reward_token_count", 0) >= 400 and state["rewards_enabled"]:
                                        reward_cid = str(chapter["cid"])
                                        reward_attempted = False
                                        reward_due = chapter_ready_at + 60
                                    reading_stage = "book"
                                    _日志(配置, state, "reading_completed")
                                    await _冲刷阅读记录(配置)
                        failures = 0
                    except Exception as exc:
                        async with _锁(配置):
                            state = await _读状态(配置)
                            if not current(state):
                                return
                            if state["cookies"] != cookies:
                                break
                            if stage == "reward_collect" and reward_result is not None:
                                _日志(配置, state, stage, exc, 记录活动=False)
                            else:
                                _日志(配置, state, stage, exc)
                            reward_pending = False
                            if getattr(exc, "category", "") == "credential_invalid":
                                await _失效(配置, state, exc)
                                return
                            if stage == "reward_collect":
                                # 拒绝、异常和未确认结果需管理员核实后再开启。
                                state["rewards_enabled"] = False
                                await _写状态(配置, state)
                                reward_cid = ""
                            if getattr(exc, "category", "") in {"verification_required", "access_denied"}:
                                state["online_enabled"] = False
                                await _写状态(配置, state)
                                return
                        failures += 1
                        delay = min(120 * 2 ** min(failures - 1, 3), 600)
                        if stage == "heartbeat":
                            heartbeat_due = time.monotonic() + delay
                        elif stage not in {"reward_status", "reward_collect"}:
                            reading_due = time.monotonic() + delay
                            reading_stage = "book"
                    deadlines = [heartbeat_due, reading_due]
                    if reward_cid and state["rewards_enabled"]:
                        deadlines.append(reward_due)
                    await asyncio.sleep(max(0.1, min(deadlines) - time.monotonic()))
                if reward_cid and not reward_attempted and state["rewards_enabled"]:
                    logger.info("STV奖励未提交：appid=%s, uid=%s, reason=session_changed_before_submit",
                                _作用域(配置), uid)
    except asyncio.CancelledError:
        if reward_pending:
            if reward_result is None:
                _日志(配置, state, "reward_collect", STVError("operation_unconfirmed"))
            else:
                _日志(配置, state, "reward_collected" if reward_result else "reward_not_collected",
                    奖励结果=reward_details)
        raise
    except Exception as exc:
        if stage == "reward_collect" and reward_result is not None:
            _日志(配置, state, stage, exc, 记录活动=False)
        else:
            _日志(配置, state, stage, exc)
        return state, exc


def 提取STV书籍编号(source: Any) -> str:
    if not isinstance(source, str):
        return ""
    text = html.unescape(source).replace("\\/", "/").strip()
    for _ in range(2):
        text = unquote(text)
    if re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", text):
        return text
    try:
        parts = urlsplit(text)
        if parts.scheme not in {"http", "https"} or (parts.hostname or "").lower() not in {"sangtacviet.com", "www.sangtacviet.com"}:
            return ""
        query = parse_qs(parts.query)
        host = (query.get("host") or query.get("h") or [""])[0]
        book_id = (query.get("bookid") or query.get("hid") or [""])[0]
        # 官方书籍页面 /truyen/<host>/<语言>/<bookid>/。
        path = re.fullmatch(r"/truyen/([A-Za-z0-9_-]+)/[A-Za-z0-9_-]+/([A-Za-z0-9_-]+)(?:/.*)?", parts.path)
        if path:
            host, book_id = path.groups()
        result = str(host) + "/" + str(book_id)
        return result if re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", result) else ""
    except ValueError:
        return ""


def 构造STV链接(book_id: str) -> str:
    identity = 提取STV书籍编号(book_id)
    if not identity:
        return ""
    host, number = identity.split("/", 1)
    return f"https://sangtacviet.com/truyen/{host}/1/{number}/"


def 获取STV书源名称(identity: Any) -> str:
    """只显示官方书源标识已核实的中文站名，不根据未知标识猜测。"""
    book_id = 提取STV书籍编号(identity)
    host = book_id.partition("/")[0] if book_id else ""
    names = {
        "qidian": "起点中文网", "idejian": "得间小说", "qimao": "七猫小说",
        "fanqie": "番茄小说", "jjwxc": "晋江文学城", "sfacg": "菠萝包轻小说",
        "kujiang": "酷匠网", "tadu": "塔读小说", "zongheng": "纵横中文网",
        "69shuorg": "69书吧", "acqq": "腾讯动漫", "ciweimao": "刺猬猫阅读",
        "faloo": "飞卢小说网", "linovel": "轻之文库", "kanman": "看漫网",
        "ptwxz": "飘天文学", "quanben5": "全本小说网", "biquge5200": "新笔趣阁5200",
    }
    return names.get(host, "未知书源")


def _文本(value: Any) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", "", html.unescape(re.sub(r"<[^>]*>", "", str(value or "")))).strip()


def _元数据(row: dict[str, Any], identity: str) -> dict[str, Any]:
    status_value = row.get("status")
    status_raw = _文本(status_value).casefold()
    status = "完结" if status_raw in {"hoàn thành", "hoàn tất", "已完结", "完结", "completed"} else (
        "连载" if status_raw in {"còn tiếp", "đang ra", "连载", "连载中", "ongoing"} else
        "暂停" if status_raw == "tạm ngưng" else "未知")
    if isinstance(status_value, (int, str)) and not isinstance(status_value, bool):
        status = {"0": "未知", "1": "连载", "2": "暂停", "3": "完结"}.get(str(status_value).strip(), status)
    count = row.get("word_count")
    if isinstance(count, bool) or not re.fullmatch(r"[1-9][0-9]*", str(count or "")):
        count = 0
    return {"book_id": identity, "title": _文本(row.get("name") or row.get("hname") or row.get("tname")),
            "author": _文本(row.get("author")) or "未知", "status": status,
            "word_count": int(count), "intro": _文本(row.get("info")), "url": 构造STV链接(identity)}


async def 搜索STV小说(keyword: str, limit: int = 20, *, public_reader: bool = False) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    known: set[str] = set()
    async with STVClient(public_reader=public_reader) as client:
        for page in range(min(3, max(1, (limit + 9) // 10))):
            rows = await client.search(keyword, page=page)
            for row in rows:
                identity = 提取STV书籍编号(str(row.get("host") or "") + "/" + str(row.get("id") or ""))
                if not identity or identity in known or str(row.get("host") or "") == "cocomanga":
                    continue
                metadata = _元数据(row, identity)
                if metadata["title"]:
                    result.append(metadata)
                    known.add(identity)
            if not rows or len(result) >= limit:
                break
    return result[:limit]


def 获取STV小说回复流(event: Any, command: str, config: Any = None) -> AsyncIterator[Any] | None:
    text = str(command or "").strip()
    match = re.fullmatch(r"STV(?:小说)?\s+([A-Za-z0-9_-]+/[A-Za-z0-9_-]+)", text, re.I)
    if match:
        return 生成STV下载回复流(event, match.group(1), config)
    sources: list[str] = []
    _收集来源(command, sources, set())
    _收集来源(event, sources, set())
    for value in sources:
        for found in re.finditer(r"https?://(?:www\.)?sangtacviet\.com/[^\s<>\"']+", html.unescape(value).replace("\\/", "/"), re.I):
            source = found.group(0).rstrip("，。；;]}>）)")
            if 提取STV书籍编号(source):
                return 生成STV下载回复流(event, source, config)
    return None


def _收集来源(value: Any, result: list[str], seen: set[int], depth: int = 0) -> None:
    if depth > 7 or value is None:
        return
    if isinstance(value, str):
        result.append(value)
        return
    if id(value) in seen:
        return
    seen.add(id(value))
    if isinstance(value, dict):
        for name in ("url", "jump_url", "qqdocurl", "content", "data", "raw_message", "message", "message_obj", "json"):
            _收集来源(value.get(name), result, seen, depth + 1)
    elif isinstance(value, (tuple, list)):
        for item in value:
            _收集来源(item, result, seen, depth + 1)
    else:
        for name in ("message_str", "raw_message", "message_obj", "message", "data", "url", "content"):
            _收集来源(getattr(value, name, None), result, seen, depth + 1)


def _写缓存(filename: str, content: bytes) -> Path:
    directory = 文件缓存工具.小说缓存目录
    directory.mkdir(parents=True, exist_ok=True)
    for index in range(1000):
        path = directory / (filename if index == 0 else f"{Path(filename).stem}_{index}.txt")
        try:
            with path.open("xb") as stream:
                stream.write(content)
        except FileExistsError:
            continue
        文件缓存工具.标记小说缓存正在使用(path)
        return path
    raise STVError("cache_name_conflict")


async def _发送(event: Any, filename: str, content: bytes, config: Any, detail: dict[str, Any]) -> dict[str, Any]:
    from 功能文件.管理功能.网盘功能 import 小说网盘

    path = await _平台缓存调用(_写缓存,filename, content)
    cancelled = False
    try:
        result = await 小说网盘.上传小说并获取分享链接(config, path, filename)
        if not result.get("success"):
            return {"sent": False}
        return await 小说网盘.发送小说下载结果(event, detail["title"], detail["author"], result)
    except asyncio.CancelledError:
        cancelled = True
        raise
    finally:
        if cancelled:
            文件缓存工具.解除小说缓存占用(path)
        else:
            文件缓存工具.删除小说缓存文件(path)


def _生成STV文件(identity, detail, selected, contents):
    lines = [_声明, "", f"名称：{detail['title']}", f"作者：{detail['author']}", f"状态：{detail['status']}",
             f"字数：{格式化小说字数(detail['word_count'])}", f"书籍ID：{identity}", f"章节数：{len(selected)}", ""]
    if detail["intro"]:
        lines.extend(["简介：", detail["intro"], ""])
    for chapter, body in zip(selected, contents):
        lines.extend([chapter["title"], "", 去除章节正文重复标题(chapter["title"], body), ""])
    safe = lambda value: re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", value).strip(" .")[:80] or "STV小说"
    filename = f"[{detail['status']}]书名：{safe(detail['title'])} 作者：{safe(detail['author'])}.txt"
    content = "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n").encode("utf-8")
    return filename, content


async def 生成STV下载回复流(event: Any, source: str, config: Any = None) -> AsyncIterator[Any]:
    identity = 提取STV书籍编号(source)
    if not identity:
        yield "下载失败 请重试"
        return
    stage = "metadata"
    state = _空状态()
    try:
        state = await _读状态(config) if 获取当前机器人AppID(config) else _空状态()
        if state["auth_status"] == "invalid":
            state = _空状态()
        host, number = identity.split("/", 1)
        async with STVClient(cookies=state["cookies"], uid=state["uid"], chapter_download=True) as client:
            detail = _元数据(await client.detail(host, number), identity)
            if not detail["title"]:
                raise STVError("invalid_detail")
            chapters = await client.catalog(host, number)
            if not chapters:
                raise STVError("empty_catalog")
            total_chapters = len(chapters)
            chapters = [chapter for chapter in chapters if not chapter.get("vip_locked")]
            skipped_vip = total_chapters - len(chapters)
            if not chapters:
                logger.info("STV小说没有可下载章节：书籍编号=%s, 总章节=%s, vip_skipped=%s",
                            identity, total_chapters, skipped_vip)
                yield "\n".join([f"书名：{detail['title']}", f"作者：{detail['author']}", f"状态：{detail['status']}",
                                  f"章节：{total_chapters} 章", f"字数：{格式化小说字数(detail['word_count'])}",
                                  "", "没有可下载章节"])
                return
            logger.info("STV小说开始下载：书籍编号=%s, 章节数=%s, 可下载=%s, vip_skipped=%s, 并发数=%s",
                        identity, total_chapters, len(chapters), skipped_vip,
                        min(STV_DOWNLOAD_CONCURRENCY, len(chapters)))
            summary = [f"书名：{detail['title']}", f"作者：{detail['author']}", f"状态：{detail['status']}",
                       f"章节：{len(chapters)} 章", f"字数：{格式化小说字数(detail['word_count'])}"]
            if skipped_vip:
                summary.append(f"已跳过 VIP/需解锁章节：{skipped_vip} 章")
            summary.extend(["", "正在下载中请稍等....."])
            yield "\n".join(summary)
            stage = "chapters"
            contents = []
            selected = []
            failures = skipped_vip
            results: list[dict[str, Any] | None] = [None] * len(chapters)
            pending = list(range(len(chapters)))
            # 每批最多200章复用同一会话和密钥，批内并发；瞬时失败的章节补读一次。
            for _ in range(2):
                failed = []
                for offset in range(0, len(pending), STV_DOWNLOAD_CONCURRENCY):
                    indices = pending[offset:offset + STV_DOWNLOAD_CONCURRENCY]
                    bodies = await client.chapter_batch(
                        host, number, [str(chapters[index]["cid"]) for index in indices],
                    )
                    for index, body in zip(indices, bodies):
                        if body is None:
                            failed.append(index)
                        else:
                            results[index] = body
                pending = failed
                if not pending:
                    break
            for chapter, body in zip(chapters, results):
                if body is None:
                    failures += 1
                    continue
                selected.append(chapter)
                contents.append(body["content"])
            if not contents:
                logger.info("STV小说没有可下载章节：书籍编号=%s, 总章节=%s, skipped=%s",
                            identity, total_chapters, failures)
                yield "没有可下载章节"
                return
        if failures:
            logger.warning("STV小说章节下载汇总：book_id=%s, success=%s, skipped=%s, category=unavailable_chapters", identity, len(contents), failures)
        filename, content = await _平台同步调用(_生成STV文件, identity, detail, selected, contents)
        logger.info("STV小说章节下载完成：书籍编号=%s, 成功=%s, 总数=%s, 文件大小=%s", identity, len(contents), len(chapters), len(content))
        stage = "upload_send"
        result = await _发送(event, filename, content, config, detail)
        if result.get("sent"):
            return
        if result.get("fallback_text"):
            yield str(result["fallback_text"])
            return
        raise STVError("upload_or_delivery_failed")
    except Exception as exc:
        if getattr(exc, "category", "") == "credential_invalid" and state["uid"]:
            async with _锁(config):
                current = await _读状态(config)
                if current["revision"] == state["revision"]:
                    await _失效(config, current, exc)
        logger.warning("STV小说处理失败：stage=%s, book_id=%s, error_type=%s, category=%s, http_status=%s, code=%s",
                       stage, identity, type(exc).__name__, getattr(exc, "category", "unknown"),
                       getattr(exc, "http_status", None), getattr(exc, "code", None))
        if stage == "upload_send":
            yield "文件发送失败，请稍后再试"
        elif getattr(exc, "category", "") == "rate_limited":
            yield "请求较多，请稍后再试"
        else:
            yield "下载失败 请重试"
