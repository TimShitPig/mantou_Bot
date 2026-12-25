"""HTTP 和插件页共用的请求、结果及消息传输格式。"""

from __future__ import annotations

import base64
import gzip
import json
import zlib
from dataclasses import dataclass, field
from typing import Any

from aiohttp import web
from multidict import MultiDictProxy


def 首选编码(request: web.Request) -> str:
    """按明确的权重协商，客户端拒绝的编码不能因子串命中而启用。"""
    权重 = {}
    for 行 in request.headers.getall("Accept-Encoding", ()):
        for 项 in 行.lower().split(","):
            名称, *选项 = 项.strip().split(";")
            名称 = 名称.strip()
            if 名称 not in {"gzip", "deflate", "*", "identity"}:
                continue
            值 = 1.0
            for 参数 in 选项:
                键, _, 数值 = 参数.partition("=")
                if 键.strip() == "q":
                    try:
                        值 = float(数值)
                    except ValueError:
                        值 = 0.0
            权重[名称] = 值 if 0 <= 值 <= 1 else 0.0
    通配 = 权重.get("*", 0.0)
    gzip权重 = 权重.get("gzip", 通配)
    deflate权重 = 权重.get("deflate", 通配)
    if not max(gzip权重, deflate权重) or 权重.get("identity", 0.0) > max(gzip权重, deflate权重):
        return ""
    return "gzip" if gzip权重 >= deflate权重 else "deflate"


def 压缩正文(正文: bytes, 编码: str) -> bytes:
    if 编码 == "gzip":
        return gzip.compress(正文, compresslevel=6, mtime=0)
    return zlib.compress(正文)


@dataclass(frozen=True, slots=True, repr=False)
class 内部查询:
    """只由已认证的 Bridge 入口建立。会话来自宿主用户绑定，不从查询参数或正文获取。"""

    path: str
    method: str
    query: MultiDictProxy[str]
    会话: str
    数据: dict[str, Any] | None


@dataclass(frozen=True, slots=True, repr=False)
class 消息正文:
    """只共享已核对身份的不可变字节。压缩在查询工作线程完成。"""

    appid: str
    原文: bytes
    压缩: bytes = b""

    @classmethod
    def 创建(cls, appid: str, 原文: bytes) -> 消息正文:
        压缩 = 压缩正文(原文, "gzip") if len(原文) >= 1024 else b""
        return cls(appid, 原文, 压缩)

    @property
    def 字节数(self) -> int:
        return len(self.原文) + len(self.压缩)


@dataclass(slots=True, repr=False)
class JSON结果:
    """控制器交付数据，传输层统一写入 AppID。HTTP 只序列化一次，Bridge 直接交付对象。"""

    数据: dict[str, Any] | 消息正文
    status: int = 200
    headers: dict[str, str] = field(default_factory=dict)

    def 绑定(self, appid: str) -> JSON结果:
        if not appid:
            return self
        if isinstance(self.数据, 消息正文):
            匹配 = self.数据.appid == appid
        else:
            匹配 = self.数据.get("appid", appid) == appid
            if 匹配 and "appid" not in self.数据:
                return JSON结果({**self.数据, "appid": appid}, self.status, self.headers)
        if not 匹配:
            return JSON结果({"ok": False, "error": "机器人身份已变化，请刷新后重试"}, status=409)
        return self

    def 转HTTP(self, request: web.Request) -> web.Response:
        headers = {"Cache-Control": "no-store", **self.headers}
        if isinstance(self.数据, 消息正文):
            data = self.数据.原文
            if self.数据.压缩:
                headers["Vary"] = "Accept-Encoding"
                if 首选编码(request) == "gzip":
                    data = self.数据.压缩
                    headers["Content-Encoding"] = "gzip"
            return web.Response(
                body=data,
                content_type="application/json",
                charset="utf-8",
                status=self.status,
                headers=headers,
                zlib_executor_size=256 * 1024,
            )
        return web.json_response(self.数据, status=self.status, headers=headers)

    async def 转插件页(self, 接受压缩: bool) -> dict[str, Any]:
        if not isinstance(self.数据, 消息正文):
            return {"http_status": self.status, "body": self.数据}
        from . import 任务调度

        标识 = self.headers.get("X-Mantou-Snapshot", "")
        if 接受压缩 and self.数据.压缩:
            二进制 = self.数据.压缩
            if len(二进制) >= 256 * 1024:
                编码 = await 任务调度.执行编码(base64.b64encode, 二进制)
            else:
                编码 = base64.b64encode(二进制)
            return {"http_status": self.status, "gzip_body": 编码.decode("ascii"), "snapshot_tag": 标识}
        原文 = self.数据.原文
        数据 = await 任务调度.执行编码(json.loads, 原文) if len(原文) >= 64 * 1024 else json.loads(原文)
        if 标识:
            数据["snapshot_tag"] = 标识
        return {"http_status": self.status, "body": 数据}
