"""AstrBot 插件页 API 路由注册辅助函数。

这里只负责把 Bridge 原生处理器注册到插件命名空间，不把 aiohttp 的
Request/Response 处理器伪装成 Bridge 处理器。处理器应从
``astrbot.api.web`` 读取当前请求，并返回 Bridge 支持的响应类型。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable


Bridge处理器 = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class 插件API路由:
    """一个 Bridge 原生 API 路由。

    ``path`` 是插件名之后的路径，例如 ``/console/state``。处理器使用
    ``**path_params`` 接收路径参数，并从 AstrBot Bridge request 读取查询、
    请求体和已认证的 ``request.username``。
    """

    path: str
    handler: Bridge处理器
    methods: tuple[str, ...]
    desc: str


def 注册插件API路由(
    context: Any,
    plugin_name: str,
    routes: Iterable[插件API路由],
) -> None:
    """注册插件名空间下的 Bridge 路由。

    AstrBot 注册路径需包含 ``/{plugin_name}`` 前缀；前端 Bridge 的
    ``apiGet``/``apiPost`` 路径则从插件名前的相对路径开始。
    """

    名称 = str(plugin_name or "").strip(" /")
    注册函数 = getattr(context, "register_web_api", None)
    if not 名称:
        raise ValueError("plugin_name 不能为空")
    if not callable(注册函数):
        raise TypeError("context 必须提供 register_web_api")

    已注册: set[tuple[str, tuple[str, ...]]] = set()
    for route in routes:
        路径 = str(route.path or "").strip()
        if (
            not 路径.startswith("/")
            or 路径 == f"/{名称}"
            or 路径.startswith(f"/{名称}/")
        ):
            raise ValueError(f"插件 API 路径必须以 / 开头且不含插件前缀：{路径!r}")
        方法 = tuple(dict.fromkeys(str(item).upper() for item in route.methods))
        if not 方法 or any(not item.isalpha() for item in 方法):
            raise ValueError(f"无效的 HTTP 方法：{方法!r}")
        键 = (路径, 方法)
        if 键 in 已注册:
            raise ValueError(f"重复的插件 API 路由：{路径} {','.join(方法)}")
        if not callable(route.handler):
            raise TypeError(f"插件 API 处理器不可调用：{路径}")
        已注册.add(键)
        注册函数(f"/{名称}{路径}", route.handler, list(方法), route.desc)
