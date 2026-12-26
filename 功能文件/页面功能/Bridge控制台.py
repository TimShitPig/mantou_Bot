"""将既有 aiohttp 控制台安全接到 AstrBot 插件页 Bridge。"""

from __future__ import annotations

import asyncio
import base64
import codecs
from functools import lru_cache
import gzip
import hashlib
from http.cookies import SimpleCookie
import importlib
import json
import logging
import re
from pathlib import Path
import secrets
import time
from typing import Any
from urllib.parse import unquote, urlencode, urlsplit

from aiohttp import ClientSession, ClientTimeout, DummyCookieJar
from astrbot.api.web import PluginUploadFile, json_response, request, stream_response

from .Bridge路由注册 import 插件API路由, 注册插件API路由
from . import 帮助网页
from .后端 import 附件交接
from .控制台 import 帮助网页页面
from .登录认证 import 登录页面

try:
    from astrbot.api import logger
except Exception:
    logger = logging.getLogger(__name__)


_PLUGIN_NAME = "馒头bot"
_PLUGIN_STORAGE_OWNER: Any = globals().get("_PLUGIN_STORAGE_OWNER")
_THEME_PREFERENCES: dict[str, str] = globals().get("_THEME_PREFERENCES") or {}
_USER_SESSIONS: dict[str, tuple[str, float]] = globals().get("_USER_SESSIONS") or {}
_UPLOADS: dict[str, tuple[str, Path, str, str, float]] = globals().get("_UPLOADS") or {}
_REQUESTS: dict[tuple[str, str], asyncio.Task[Any]] = globals().get("_REQUESTS") or {}
_旧取消请求 = globals().get("_CANCELLED_REQUESTS")
if isinstance(_旧取消请求, dict):
    _CANCELLED_REQUESTS: dict[tuple[str, str], float] = _旧取消请求
elif isinstance(_旧取消请求, set):
    _CANCELLED_REQUESTS = {key: time.time() + 30 for key in _旧取消请求}
else:
    _CANCELLED_REQUESTS = {}
_STREAM_TASKS: set[asyncio.Task[Any]] = globals().get("_STREAM_TASKS") or set()
_CLIENT: ClientSession | None = globals().get("_CLIENT")
_上传代次 = object()
_UPLOAD_TTL = 10 * 60
_上传回收器: asyncio.TimerHandle | None = globals().get("_上传回收器")
_CANCEL_TTL = 30
_CANCELLED_REQUEST_LIMIT = 2048
_SESSION_COOKIE_NAME = "mantou_console_session"


def _用户() -> str:
    value = getattr(request, "username", None)
    return value.strip() if isinstance(value, str) else ""


def _主题存储键(用户: str) -> str:
    digest = hashlib.sha256(用户.encode("utf-8")).hexdigest()
    return f"console_theme_v1_{digest}"


async def _读取主题偏好(用户: str) -> str | None:
    if not 用户:
        return None
    key = _主题存储键(用户)
    getter = getattr(_PLUGIN_STORAGE_OWNER, "get_kv_data", None)
    if callable(getter):
        try:
            value = await getter(key, None)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("AstrBot 插件页主题偏好读取失败：stage=read, error_type=%s", type(exc).__name__)
            value = _THEME_PREFERENCES.get(key)
    else:
        value = _THEME_PREFERENCES.get(key)
    if not isinstance(value, str) or value not in {"dark", "light"}:
        value = _THEME_PREFERENCES.get(key)
    return value if isinstance(value, str) and value in {"dark", "light"} else None


async def _写入主题偏好(用户: str, 主题: str) -> bool:
    if not 用户 or not isinstance(主题, str) or 主题 not in {"dark", "light"}:
        return False
    key = _主题存储键(用户)
    _THEME_PREFERENCES.pop(key, None)
    while len(_THEME_PREFERENCES) >= 512:
        _THEME_PREFERENCES.pop(next(iter(_THEME_PREFERENCES)))
    _THEME_PREFERENCES[key] = 主题
    setter = getattr(_PLUGIN_STORAGE_OWNER, "put_kv_data", None)
    if not callable(setter):
        return False
    try:
        await setter(key, 主题)
        return True
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("AstrBot 插件页主题偏好保存失败：stage=write, error_type=%s", type(exc).__name__)
        return False


def _清理取消请求() -> None:
    now = time.time()
    for key, expires in tuple(_CANCELLED_REQUESTS.items()):
        if expires <= now:
            _CANCELLED_REQUESTS.pop(key, None)
    if len(_CANCELLED_REQUESTS) > _CANCELLED_REQUEST_LIMIT:
        保留 = sorted(_CANCELLED_REQUESTS.items(), key=lambda item: item[1], reverse=True)[
            :_CANCELLED_REQUEST_LIMIT
        ]
        _CANCELLED_REQUESTS.clear()
        _CANCELLED_REQUESTS.update(保留)


_下次用户清理 = 0.0


def _有效会话(用户: str) -> str:
    global _下次用户清理
    if time.monotonic() >= _下次用户清理:
        _下次用户清理 = time.monotonic() + 60
        现在 = time.time()
        for 名, 记录 in tuple(_USER_SESSIONS.items()):
            if 记录[1] <= 现在 and _USER_SESSIONS.get(名) is 记录:
                _USER_SESSIONS.pop(名, None)
    当前 = _USER_SESSIONS.get(用户)
    if not 当前:
        return ""
    cookie, 到期 = 当前
    token = str(cookie or "").strip()
    后端 = 帮助网页.后端
    if (
        到期 <= time.time()
        or not token
        or 后端.控制台会话.get(token, 0.0) <= time.time()
        or 后端.控制台会话认证指纹 != 后端.获取控制台认证指纹(
            后端._当前作用域配置()
        )
    ):
        _USER_SESSIONS.pop(用户, None)
        return ""
    return token


def _清理过期上传() -> None:
    now = time.time()
    for upload_id, (_, path, _, _, expires) in tuple(_UPLOADS.items()):
        if expires > now:
            continue
        _UPLOADS.pop(upload_id, None)
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def _安排上传回收() -> None:
    global _上传回收器
    if _上传回收器 is not None or not _UPLOADS:
        return
    最近到期 = min(项[4] for 项 in _UPLOADS.values())
    循环 = asyncio.get_running_loop()
    _上传回收器 = 循环.call_later(max(0.1, 最近到期 - time.time()), _回收上传)


def _回收上传() -> None:
    global _上传回收器
    _上传回收器 = None
    _清理过期上传()
    _安排上传回收()


def _获取服务地址() -> str:
    服务 = 帮助网页.后端.当前帮助网页服务
    if 服务 is None:
        return ""
    host = str(服务.host or "").strip()
    if host in {"", "0.0.0.0", "::", "[::]"}:
        host = "127.0.0.1"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"http://{host}:{int(服务.port)}"


def _客户端() -> ClientSession:
    global _CLIENT
    if _CLIENT is None or _CLIENT.closed:
        _CLIENT = ClientSession(
            timeout=ClientTimeout(total=600, connect=10, sock_read=300),
            trust_env=False, cookie_jar=DummyCookieJar(),
        )
    return _CLIENT


async def _读取JSON响应(响应: Any, *, 消息查询: bool = False) -> Any:
    try:
        if 消息查询 and 响应.status == 200:
            正文 = await 响应.read()
            if len(正文) >= 256 * 1024:
                return await 帮助网页.任务调度.执行编码(json.loads, 正文)
        return await 响应.json(content_type=None)
    except (ValueError, UnicodeDecodeError):
        return {"ok": False, "error": "服务器返回格式错误"}


async def _调用控制台API(
    用户: str,
    路径: str,
    方法: str,
    查询: list[list[str]] | None = None,
    数据: Any = None,
    文件: list[dict[str, Any]] | None = None,
    *, 消息压缩: bool = False,
) -> dict[str, Any]:
    """明确登记的查询交给同进程控制器，其他请求仅转发本插件监听地址。"""
    if not 用户:
        return {"http_status": 403, "body": {"ok": False, "error": "无法确认当前 AstrBot 用户"}}
    method = str(方法 or "GET").upper()
    path = str(路径 or "")
    try:
        decoded_path = unquote(path, errors="strict")
    except (UnicodeDecodeError, ValueError):
        decoded_path = ""
    if (
        not path.startswith("/api/") or not decoded_path.startswith("/api/")
        or "\\" in decoded_path
        or any(part in {".", ".."} for part in decoded_path.split("/"))
        or "?" in decoded_path
        or "#" in decoded_path
        or method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}
    ):
        return {"http_status": 400, "body": {"ok": False, "error": "请求路径无效"}}
    base = _获取服务地址()
    if not base:
        return {"http_status": 503, "body": {"ok": False, "error": "服务暂不可用"}}

    cookie = _有效会话(用户)
    if path == "/api/login" and method == "POST":
        cookie = ""
    elif path == "/api/plugin-view/media-token":
        if not cookie:
            return {"http_status": 401, "body": {"ok": False, "error": "请先登录控制台"}}
    elif path == "/api/logout" and method == "POST":
        if not cookie:
            return {"http_status": 401, "body": {"ok": False, "error": "请先登录控制台"}}
    elif not cookie:
        return {"http_status": 401, "body": {"ok": False, "error": "请先登录控制台"}}

    normalized_query = []
    for pair in 查询 or ():
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return {"http_status": 400, "body": {"ok": False, "error": "请求参数无效"}}
        normalized_query.append((str(pair[0]), str(pair[1])))
    if not 文件 and cookie:
        try:
            result = await 帮助网页.分发内部查询(
                path, method, normalized_query, 数据, cookie, 消息压缩=消息压缩,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("控制台内部查询失败：错误类型=%s", type(exc).__name__)
            return {"http_status": 503, "body": {"ok": False, "error": "服务暂不可用"}}
        if result is not None:
            if _有效会话(用户) != cookie:
                return {"http_status": 401, "body": {"ok": False, "error": "登录状态已更新"}}
            if path == "/api/plugin-view/media-token" and result["http_status"] == 200:
                result["body"]["media_base"] = 帮助网页.获取帮助网页地址(帮助网页.后端._当前作用域配置())
            return result
    query_string = urlencode(normalized_query)
    url = f"{base}{path}" + (f"?{query_string}" if query_string else "")
    service_address = urlsplit(base)
    headers = {
        "Cache-Control": "no-store",
        "Origin": f"{service_address.scheme}://{service_address.netloc}",
        "Host": service_address.netloc,
    }
    if cookie:
        headers["Cookie"] = f"{_SESSION_COOKIE_NAME}={cookie}"
    request_kwargs: dict[str, Any] = {"headers": headers, "allow_redirects": False}
    消息查询 = method == "POST" and path in {"/api/message/chats", "/api/message/history"}
    透传压缩 = 消息查询 and 消息压缩
    if 透传压缩:
        # 内层 aiohttp 已按请求压缩。Bridge 只能返回 JSON，用 Base64 保留这份 gzip，
        # 避免在 AstrBot 主线程解压、展开几千个会话对象，再逐个序列化发给宿主。
        headers["Accept-Encoding"] = "gzip"
        request_kwargs["auto_decompress"] = False
    交接编号 = ""
    if 文件:
        if path != "/api/message/send" or method != "POST" or len(文件) > 2 or not isinstance(数据, list):
            return {"http_status": 400, "body": {"ok": False, "error": "文件请求无效"}}
        表单 = {}
        大小 = 0
        for field in 数据:
            if not isinstance(field, dict) or not isinstance(field.get("name"), str):
                return {"http_status": 400, "body": {"ok": False, "error": "文件参数无效"}}
            名称 = field["name"]
            文本 = str(field.get("value") or "")
            大小 += len(文本.encode("utf-8"))
            if 大小 > 64 * 1024 or 名称 in {"image", "media"}:
                return {"http_status": 400, "body": {"ok": False, "error": "文件参数无效"}}
            表单[名称] = 文本
        上传项 = []
        for item in 文件:
            if not isinstance(item, dict) or item.get("field") not in ("media_file", "image_file"):
                return {"http_status": 400, "body": {"ok": False, "error": "上传字段无效"}}
            upload_id = str(item.get("id") or "")
            stored = _UPLOADS.get(upload_id)
            if not stored or stored[0] != 用户 or stored[3] != cookie or stored[4] <= time.time():
                return {"http_status": 400, "body": {"ok": False, "error": "上传文件已过期"}}
            上传项.append((upload_id, stored, item["field"]))
        # 旧的 multipart 解析器仅消费第一个文件，其余临时文件由分发层释放。
        upload_id, stored, 字段 = 上传项[0]
        try:
            交接编号 = 附件交接.登记(cookie, 表单, stored[1], 字段, stored[2])
        except ValueError:
            return {"http_status": 400, "body": {"ok": False, "error": "附件交接失败"}}
        _UPLOADS.pop(upload_id, None)
        headers[附件交接.请求头] = 交接编号
        request_kwargs["json"] = 表单
    elif 数据 is not None and method not in {"GET", "HEAD"}:
        request_kwargs["json"] = 数据

    开始 = time.monotonic()
    try:
        async with _客户端().request(method, url, **request_kwargs) as response:
            if 透传压缩 and response.headers.get("Content-Encoding", "").lower() == "gzip":
                压缩正文 = await response.read()
                return {
                    "http_status": int(response.status),
                    "gzip_body": base64.b64encode(压缩正文).decode("ascii"),
                    "snapshot_tag": response.headers.get("X-Mantou-Snapshot", ""),
                }
            body = await _读取JSON响应(response, 消息查询=消息查询)
            if path == "/api/message/chats" and response.status == 200 and isinstance(body, dict):
                标识 = response.headers.get("X-Mantou-Snapshot")
                if 标识:
                    body["snapshot_tag"] = 标识
            if path == "/api/login" and method == "POST" and response.status < 400:
                cookie_header = response.headers.get("Set-Cookie", "")
                parsed = SimpleCookie()
                try:
                    parsed.load(cookie_header)
                except Exception:
                    parsed = SimpleCookie()
                morsel = parsed.get(_SESSION_COOKIE_NAME)
                token = str(morsel.value if morsel else "").strip()
                if token and token in 帮助网页.后端.控制台会话:
                    expires = min(
                        float(帮助网页.后端.控制台会话[token]),
                        time.time() + 帮助网页.后端.控制台会话有效期,
                    )
                    _USER_SESSIONS[用户] = (token, expires)
                else:
                    return {"http_status": 503, "body": {"ok": False, "error": "登录状态未建立"}}
            if path == "/api/logout" and method == "POST":
                _USER_SESSIONS.pop(用户, None)
            if path == "/api/plugin-view/media-token" and response.status < 400:
                data = body if isinstance(body, dict) else {}
                data["media_base"] = 帮助网页.获取帮助网页地址(帮助网页.后端._当前作用域配置())
                body = data
            return {"http_status": int(response.status), "body": body}
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("AstrBot 插件页 Bridge 转发失败：stage=proxy, error_type=%s", type(exc).__name__)
        return {"http_status": 503, "body": {"ok": False, "error": "服务暂不可用"}}
    finally:
        if (消息查询 or path == "/api/login") and time.monotonic() - 开始 >= 1:
            logger.info("控制台 Bridge 转发较慢：接口=%s，耗时=%dms", path.rsplit("/", 1)[-1],
                        round((time.monotonic() - 开始) * 1000))
        if 交接编号:
            附件交接.取消(交接编号)


def _json包装(结果: dict[str, Any]) -> Any:
    return json_response({"data": 结果})


@lru_cache(maxsize=1)
def _适配器标签() -> str:
    # 隔离 iframe 内的脚本随静态模板下发，避免等背景图和图标加载后再取适配器。
    路径 = Path(__file__).resolve().parents[2] / "views" / "console" / "bridge-adapter.js"
    try:
        脚本 = 路径.read_text(encoding="utf-8")
    except OSError:
        return '<script src="./bridge-adapter.js"></script>'
    return f"<script>\n{脚本}\n</script>"


def _注入Bridge适配器(html: str) -> str:
    return str(html or "").replace("<head>", "<head>\n  " + _适配器标签(), 1)


_压缩模板缓存: tuple[str, str] | None = None


def _压缩控制台模板(模板: str) -> str:
    html = _注入Bridge适配器(模板)
    return base64.b64encode(gzip.compress(html.encode("utf-8"), compresslevel=4, mtime=0)).decode("ascii")


_模板任务: dict[asyncio.AbstractEventLoop, tuple[str, asyncio.Task[str]]] = {}


async def _读取压缩模板() -> str:
    # 只合并静态页面。用户会话、机器人和短期媒体令牌均在请求中单独核验。
    模板 = 帮助网页页面.渲染控制台页面()
    缓存 = _压缩模板缓存
    if 缓存 is not None and 缓存[0] is 模板:
        return 缓存[1]
    循环 = asyncio.get_running_loop()
    现有 = _模板任务.get(循环)
    if 现有 and 现有[0] is 模板:
        return await asyncio.shield(现有[1])

    async def 压缩模板() -> str:
        global _压缩模板缓存
        结果 = await 帮助网页.任务调度.执行编码(_压缩控制台模板, 模板)
        if 模板 is 帮助网页页面.渲染控制台页面():
            _压缩模板缓存 = (模板, 结果)
        return 结果

    def 完成(任务: asyncio.Task[str]) -> None:
        当前 = _模板任务.get(循环)
        if 当前 and 当前[1] is 任务:
            _模板任务.pop(循环, None)
        if not 任务.cancelled():
            任务.exception()

    任务 = asyncio.create_task(压缩模板(), name="控制台静态模板压缩")
    _模板任务[循环] = (模板, 任务)
    任务.add_done_callback(完成)
    return await asyncio.shield(任务)


def _登录页数据() -> Any:
    return _json包装({
        "html": _注入Bridge适配器(登录页面.渲染登录页面()),
        "media_base": "", "media_token": "",
    })


async def _页面数据() -> Any:
    用户 = _用户()
    if not 用户:
        return _json包装({
            "html": """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>馒头控制台</title><body style="font:16px system-ui;padding:2rem;color:#34413b"><h1>无法识别 AstrBot 用户</h1><p>请重新登录 AstrBot 工作台后，再打开馒头控制台插件页。</p></body></html>""",
            "media_base": "", "media_token": "",
        })
    cookie = _有效会话(用户)
    if not cookie:
        return _登录页数据()
    token_result = await _调用控制台API(用户, "/api/plugin-view/media-token", "GET", [["bot_summary", "1"]])
    if token_result.get("http_status") == 401:
        return _登录页数据()
    payload = token_result.get("body")
    if not isinstance(payload, dict):
        payload = {}
    media_token = str(payload.get("view_token") or "")
    page: dict[str, Any] = {"media_base": str(payload.get("media_base") or ""), "media_token": media_token}
    摘要 = payload.get("bot_summary")
    if (token_result.get("http_status") == 200 and payload.get("ok") is True and media_token
            and isinstance(摘要, dict) and isinstance(摘要.get("profiles"), list)):
        page["bot_summary"] = 摘要
    if request.query.get("encoding") == "gzip":
        page["gzip_html"] = await _读取压缩模板()
    else:
        page["html"] = _注入Bridge适配器(帮助网页页面.渲染控制台页面())
    if _有效会话(用户) != cookie:
        return _登录页数据()
    return _json包装(page)


async def _分发控制台API() -> Any:
    用户 = _用户()
    if not 用户:
        return _json包装({
            "http_status": 403,
            "body": {"ok": False, "error": "无法确认当前 AstrBot 用户"},
        })
    try:
        数据 = await request.json()
    except Exception:
        数据 = {}
    if not isinstance(数据, dict):
        return _json包装({"http_status": 400, "body": {"ok": False, "error": "请求参数无效"}})
    request_id = str(数据.get("request_id") or "").strip()
    key = (用户, request_id or secrets.token_hex(16))
    if len(request_id) > 128:
        return _json包装({"http_status": 400, "body": {"ok": False, "error": "请求编号无效"}})
    if key in _REQUESTS:
        return _json包装({"http_status": 409, "body": {"ok": False, "error": "请求正在处理中"}})
    if len(_REQUESTS) >= 256:
        return _json包装({"http_status": 503, "body": {"ok": False, "error": "服务繁忙，请稍后重试", "outcome_unknown": False}})
    _清理取消请求()
    if _CANCELLED_REQUESTS.pop(key, 0.0) > time.time():
        return _json包装({
            "http_status": 499,
            "body": {"ok": False, "error": "请求已取消", "outcome_unknown": False},
        })
    # 只取消子任务。取消宿主自己的处理任务会导致中间件收不到响应，
    # 快速切会话时宿主连接因此可能异常退出，后续的聊天请求也要排队。
    task = asyncio.create_task(_调用控制台API(
        用户,
        str(数据.get("path") or ""),
        str(数据.get("method") or "GET"),
        数据.get("query") if isinstance(数据.get("query"), list) else [],
        数据.get("body"),
        数据.get("files") if isinstance(数据.get("files"), list) else [],
        消息压缩=数据.get("accept_gzip") is True,
    ))
    _REQUESTS[key] = task
    try:
        # 子任务主动取消时向宿主返回确定的 HTTP 包装；外部断开或服务停止仍传播取消。
        result, = await asyncio.gather(task, return_exceptions=True)
        if isinstance(result, asyncio.CancelledError):
            return _json包装({"http_status": 499, "body": {"ok": False, "error": "请求已取消"}})
        if isinstance(result, BaseException):
            raise result
        return _json包装(result)
    finally:
        if _REQUESTS.get(key) is task:
            _REQUESTS.pop(key, None)
        files = 数据.get("files") if isinstance(数据.get("files"), list) else []
        for item in files:
            upload_id = str(item.get("id") or "") if isinstance(item, dict) else ""
            stored = _UPLOADS.get(upload_id)
            if not stored or stored[0] != 用户:
                continue
            _UPLOADS.pop(upload_id, None)
            try:
                stored[1].unlink(missing_ok=True)
            except OSError:
                pass


async def _取消控制台请求() -> Any:
    用户 = _用户()
    if not 用户:
        return _json包装({"cancelled": False})
    try:
        数据 = await request.json()
    except Exception:
        数据 = {}
    request_id = str(数据.get("request_id") or "") if isinstance(数据, dict) else ""
    upload_ids = 数据.get("upload_ids") if isinstance(数据, dict) else None
    task = _REQUESTS.get((用户, request_id)) if 用户 and request_id else None
    if task is not None and task is not asyncio.current_task() and not task.done():
        task.cancel()
    else:
        if 用户 and 0 < len(request_id) <= 128:
            _清理取消请求()
            _CANCELLED_REQUESTS[(用户, request_id)] = time.time() + _CANCEL_TTL
            _清理取消请求()
        if isinstance(upload_ids, list):
            for upload_id in upload_ids[:2]:
                token = str(upload_id or "")
                stored = _UPLOADS.get(token)
                if not stored or stored[0] != 用户:
                    continue
                _UPLOADS.pop(token, None)
                try:
                    stored[1].unlink(missing_ok=True)
                except OSError:
                    pass
    return _json包装({"cancelled": bool(task is not None)})


async def _上传文件() -> Any:
    用户 = _用户()
    代次 = _上传代次
    会话 = _有效会话(用户) if 用户 else ""
    if not 会话:
        return _json包装({"http_status": 401, "body": {"ok": False, "error": "请先登录控制台"}})
    _清理过期上传()
    files = await request.files()
    upload = files.get("file")
    if isinstance(upload, list):
        upload = upload[0] if upload else None
    if not isinstance(upload, PluginUploadFile):
        return _json包装({"http_status": 400, "body": {"ok": False, "error": "缺少上传文件"}})
    if len(_UPLOADS) >= 128:
        return _json包装({"http_status": 429, "body": {"ok": False, "error": "上传队列繁忙"}})
    cache = importlib.import_module("功能文件.管理功能.基础功能.数据存储.文件缓存")
    文件名 = Path(str(upload.filename or "attachment")).name[:255]
    后缀 = re.sub(r"[^A-Za-z0-9.]", "", Path(文件名).suffix.lower())[:12]
    path = cache.创建临时缓存文件("astrbot-view-upload-", 后缀)
    try:
        await upload.save(path)
    except asyncio.CancelledError:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    except Exception as exc:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        logger.warning("AstrBot 插件页上传失败：stage=save, error_type=%s", type(exc).__name__)
        return _json包装({"http_status": 400, "body": {"ok": False, "error": "文件上传失败"}})
    if 代次 is not _上传代次 or _有效会话(用户) != 会话 or len(_UPLOADS) >= 128:
        path.unlink(missing_ok=True)
        return _json包装({"http_status": 409, "body": {"ok": False, "error": "上传状态已变化，请重新选择附件"}})
    upload_id = secrets.token_urlsafe(24)
    _UPLOADS[upload_id] = (用户, path, 文件名, 会话, time.time() + _UPLOAD_TTL)
    _安排上传回收()
    return _json包装({"id": upload_id})


async def _获取主题偏好() -> Any:
    用户 = _用户()
    return _json包装({"theme": await _读取主题偏好(用户)})


async def _保存主题偏好() -> Any:
    用户 = _用户()
    try:
        数据 = await request.json()
    except Exception:
        数据 = {}
    主题 = 数据.get("theme") if isinstance(数据, dict) else None
    if not 用户 or 主题 not in {"dark", "light"}:
        return _json包装({"ok": False})
    saved = await _写入主题偏好(用户, 主题)
    return _json包装({"ok": saved, "theme": 主题})


async def _消息事件() -> Any:
    用户 = _用户()
    cookie = _有效会话(用户) if 用户 else ""
    if not cookie:
        async def unauthenticated():
            yield "event: error\ndata: {\"error\":\"unauthorized\"}\n\n"
        return stream_response(unauthenticated())
    base = _获取服务地址()
    if not base:
        async def unavailable():
            yield "event: error\ndata: {\"error\":\"unavailable\"}\n\n"
        return stream_response(unavailable())
    # AstrBot 的 PluginMultiDict 支持按键访问，直接迭代会触发 __getitem__(0)。
    query = request.query
    pairs = [(key, value) for key in query.keys() for value in query.getlist(key)]
    url = f"{base}/api/message/events"
    if pairs:
        url += "?" + urlencode(pairs)
    service_address = urlsplit(base)

    async def events():
        task = asyncio.current_task()
        if task is not None:
            _STREAM_TASKS.add(task)
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        try:
            async with _客户端().get(
                url,
                headers={
                    "Cookie": f"{_SESSION_COOKIE_NAME}={cookie}",
                    "Accept": "text/event-stream",
                    "Origin": f"{service_address.scheme}://{service_address.netloc}",
                    "Host": service_address.netloc,
                },
                timeout=ClientTimeout(total=None, connect=10, sock_read=None),
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    yield "event: error\ndata: {\"error\":\"stream_unavailable\"}\n\n"
                    return
                async for chunk in response.content.iter_any():
                    if chunk:
                        text = decoder.decode(chunk)
                        if text:
                            yield text
                tail = decoder.decode(b"", final=True)
                if tail:
                    yield tail
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.debug("AstrBot 插件页实时流结束：error_type=%s", type(exc).__name__)
        finally:
            if task is not None:
                _STREAM_TASKS.discard(task)

    return stream_response(events())


def 绑定插件存储(插件实例: Any) -> None:
    global _PLUGIN_STORAGE_OWNER
    if 插件实例 is not None:
        _PLUGIN_STORAGE_OWNER = 插件实例


def 注册(context: Any, 插件实例: Any = None) -> None:
    绑定插件存储(插件实例)
    routes = (
        插件API路由("/console/page", _页面数据, ("GET",), "加载馒头控制台"),
        插件API路由("/console/theme", _获取主题偏好, ("GET",), "读取插件页主题偏好"),
        插件API路由("/console/theme", _保存主题偏好, ("POST",), "保存插件页主题偏好"),
        插件API路由("/console/dispatch", _分发控制台API, ("POST",), "转发馒头控制台 API"),
        插件API路由("/console/cancel", _取消控制台请求, ("POST",), "取消馒头控制台请求"),
        插件API路由("/console/upload", _上传文件, ("POST",), "上传控制台消息附件"),
        插件API路由("/console/events", _消息事件, ("GET",), "馒头控制台实时消息"),
    )
    注册插件API路由(context, _PLUGIN_NAME, routes)


async def 停止() -> None:
    global _CLIENT, _上传回收器, _上传代次
    _上传代次 = object()
    if _上传回收器 is not None:
        _上传回收器.cancel()
        _上传回收器 = None
    当前任务 = asyncio.current_task()
    requests = {
        task for task in _REQUESTS.values()
        if task is not 当前任务 and not task.done()
    }
    requests.update(
        task for task in _STREAM_TASKS
        if task is not 当前任务 and not task.done()
    )
    模板任务 = _模板任务.pop(asyncio.get_running_loop(), None)
    if 模板任务 is not None:
        requests.add(模板任务[1])
    _REQUESTS.clear()
    _CANCELLED_REQUESTS.clear()
    _STREAM_TASKS.clear()
    for task in requests:
        task.cancel()
    if requests:
        await asyncio.gather(*requests, return_exceptions=True)
    client, _CLIENT = _CLIENT, None
    if client is not None and not client.closed:
        await client.close()
    for _, path, _, _, _ in tuple(_UPLOADS.values()):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    _UPLOADS.clear()


__all__ = ["注册", "停止", "绑定插件存储"]
