"""插件页附件只落盘一次，HTTP 请求从服务端登记表领取，不接收客户端指定的路径。"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

请求头 = "X-Mantou-Upload"
_锁 = globals().get("_锁") or threading.Lock()


@dataclass(frozen=True, slots=True, repr=False)
class _附件:
    会话: str
    目标: tuple[str, str, str]
    路径: Path
    字段: str
    文件名: str
    到期: float


_待领取: dict[str, _附件] = globals().get("_待领取", {})


def _目标(数据: dict[str, Any]) -> tuple[str, str, str]:
    return 数据.get("appid", ""), 数据.get("chat_type", ""), 数据.get("chat_id", "")


def 登记(会话: str, 数据: dict[str, Any], 路径: Path, 字段: str, 文件名: str) -> str:
    appid, 类型, 标识 = _目标(数据)
    if (
        not 会话
        or not appid
        or 类型 not in ("group", "user")
        or not 标识
        or 字段 not in ("image_file", "media_file")
    ):
        raise ValueError("附件作用域无效")
    编号 = secrets.token_urlsafe(32)
    with _锁:
        if len(_待领取) >= 128:
            raise ValueError("附件队列已满")
        _待领取[编号] = _附件(会话, (appid, 类型, 标识), 路径, 字段, 文件名, time.monotonic() + 60)
    return 编号


def 领取(编号: str, 会话: str, 数据: dict[str, Any]) -> Path | None:
    """校验并原子交出文件所有权。领取后由发送处理器统一清理，不受上游断开影响。"""
    with _锁:
        附件 = _待领取.get(编号)
        if 附件 is None or 附件.到期 <= time.monotonic() or 附件.会话 != 会话 or 附件.目标 != _目标(数据):
            return None
        _待领取.pop(编号)
    名称 = "image" if 附件.字段 == "image_file" else "media"
    数据[名称] = str(附件.路径)
    数据[名称 + "_name"] = 附件.文件名[:160]
    return 附件.路径


def 取消(编号: str) -> None:
    """HTTP 拒绝、失败或取消时仅释放仍未领取的临时文件。"""
    with _锁:
        附件 = _待领取.pop(编号, None)
    if 附件 is not None:
        try:
            附件.路径.unlink(missing_ok=True)
        except OSError:
            pass
