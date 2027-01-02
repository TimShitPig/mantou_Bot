from __future__ import annotations

import asyncio
import contextvars
import copy
import functools
import inspect
import re
import threading
from contextlib import contextmanager
from typing import Any


当前机器人作用域 = globals().get("当前机器人作用域") or contextvars.ContextVar(
    "mantou_bot_appid", default=""
)
_机器人配置缓存 = globals().get("_机器人配置缓存") or {}
_机器人配置锁 = globals().get("_机器人配置锁") or threading.RLock()
_保存中字段 = globals().get("_保存中字段", {})
# 数字 AppID 下仅保留旧配置。图床 Token 没有顶层 schema 字段，继续放在隐藏自由映射中。
_共享配置键 = "shared"
机器人业务字段分类 = {
    "image_host_token": "basic_settings",
    "image_host_auth_code": "basic_settings",
    "group_file_cleanup_admin_qq": "basic_settings",
    "uc_pan_cookie": "uc_pan_settings", "uc_pan_upload_dir": "uc_pan_settings",
    "quark_pan_cookie": "quark_pan_settings", "quark_pan_upload_dir": "quark_pan_settings",
    "baidu_pan_cookie": "baidu_pan_settings", "baidu_pan_upload_dir": "baidu_pan_settings",
    "zlibrary_mail_api_key": "zlibrary_account_settings", "zlibrary_registration_rx": "zlibrary_account_settings",
    "shubl_account": "shubl_account_settings", "shubl_token": "shubl_account_settings",
    "shaoniandream_session": "shaoniandream_settings",
    "welcome_tutorial_image_width": "help_web_settings",
}


def _字段(对象: Any, 名称: str) -> Any:
    return 对象.get(名称) if isinstance(对象, dict) else getattr(对象, 名称, None)


def 规范化机器人AppID(值: Any) -> str:
    文本 = str(值 or "").strip()
    return 文本 if re.fullmatch(r"[0-9]{4,32}", 文本) else ""


def 获取QQ客户端认证AppID(客户端: Any) -> str:
    """只认 SDK 绑定的身份。新版 QQOfficialPluginAPI 与客户端必须互相指向。"""
    api = _字段(客户端, "api")
    http = _字段(api, "_http")
    if http is not None:
        return 规范化机器人AppID(_字段(_字段(http, "_token"), "app_id"))
    if 客户端 is not None and _字段(api, "_client") is 客户端:
        return 规范化机器人AppID(_字段(客户端, "app_id"))
    return ""


def 获取事件机器人AppID(event: Any) -> str:
    """消息身份只来自实际认证客户端；平台显示名不参与。"""
    对象列表 = (event, _字段(event, "bot"), _字段(event, "client"), _字段(event, "platform"))
    for 对象 in 对象列表:
        appid = 获取QQ客户端认证AppID(对象)
        if appid:
            return appid
    for 对象 in 对象列表:
        for 来源 in (对象, _字段(对象, "config")):
            for 名称 in ("appid", "app_id"):
                appid = 规范化机器人AppID(_字段(来源, 名称))
                if appid:
                    return appid
    return ""


def 获取当前机器人AppID(配置: Any = None) -> str:
    明确 = 规范化机器人AppID(
        配置.get("__mantou_bot_appid__") if isinstance(配置, dict)
        else getattr(配置, "机器人AppID", "")
    )
    return 明确 or 规范化机器人AppID(当前机器人作用域.get())


@contextmanager
def 绑定机器人作用域(appid: str):
    token = 当前机器人作用域.set(规范化机器人AppID(appid))
    try:
        yield
    finally:
        当前机器人作用域.reset(token)


def _原配置字典(配置: Any) -> dict[str, Any] | None:
    if isinstance(配置, dict):
        return 配置
    方法 = getattr(配置, "get_config", None)
    if callable(方法):
        数据 = 方法()
        if isinstance(数据, dict):
            return 数据
    for 名称 in ("config", "_config", "data"):
        数据 = getattr(配置, 名称, None)
        if isinstance(数据, dict):
            return 数据
    return None


def _共享业务配置(数据: dict[str, Any]) -> dict[str, Any]:
    """首次升级提取旧业务配置，之后只读共用值，不按访问顺序选择机器人。"""
    表 = 数据.setdefault("bot_profiles", {})
    if not isinstance(表, dict):
        raise ValueError("机器人配置格式无效")
    if _共享配置键 in 表:
        if not isinstance(表[_共享配置键], dict):
            raise ValueError("共用配置格式无效")
        return 表[_共享配置键]

    旧配置 = [项 for 键, 项 in 表.items() if 规范化机器人AppID(键) and isinstance(项, dict)]
    共享: dict[str, Any] = {}
    # 旧快照没有时间戳。按配置中原有顺序取自定义值，不拿默认目录、空密钥覆盖已有值。
    默认值 = {"welcome_tutorial_image_width": 480, "zlibrary_registration_rx": "215"}
    for 字段, 分类 in 机器人业务字段分类.items():
        if 字段 == "image_host_auth_code":
            continue
        if 分类 in {"shubl_account_settings", "shaoniandream_settings"}:
            continue
        原分类 = 数据.get(分类) or {}
        原值 = 原分类.get(字段, 数据.get(字段))
        候选 = [项[分类][字段] for 项 in 旧配置
              if isinstance(项.get(分类), dict) and 字段 in 项[分类]]
        if 字段 == "group_file_cleanup_admin_qq":
            # 允许显式清空，绝不把不同机器人的管理员取并集。
            值 = next((值 for 值 in 候选 if 值 != 原值), 原值)
        else:
            默认 = "/小说机器人" if 字段.endswith("_pan_upload_dir") else 默认值.get(字段)
            值 = 原值 if 原值 and 原值 != 默认 else next(
                (值 for 值 in 候选 if 值 and 值 != 默认), 原值
            )
        if 值 is not None:
            目标 = 共享 if 字段 == "image_host_token" else 数据
            目标.setdefault(分类, {})[字段] = copy.deepcopy(值)
    for 分类 in ("shubl_account_settings", "shaoniandream_settings"):
        # 账号字段必须来自同一条记录，不能拼接不同账号的登录名和凭据。
        if any((数据.get(分类) or {}).values()):
            continue
        平铺 = {键: 数据[键] for 键, 组 in 机器人业务字段分类.items() if 组 == 分类 and 键 in 数据}
        for 旧值 in (平铺, *(项.get(分类) for 项 in 旧配置)):
            if isinstance(旧值, dict) and any(旧值.values()):
                数据[分类] = copy.deepcopy(旧值)
                break
    表[_共享配置键] = 共享
    return 共享


class 机器人配置(dict):
    """每个请求保留真实 AppID。业务字段共用基础配置，仅提交本次编辑的字段。"""

    def __init__(self, 基础配置: Any, appid: str):
        super().__init__()
        self.基础配置 = 基础配置
        self.机器人AppID = appid
        self._共享待更新: dict[tuple[str, str], Any] = {}
        self.刷新共享配置()

    def 刷新共享配置(self) -> None:
        原始 = _原配置字典(self.基础配置)
        if 原始 is None:
            raise RuntimeError("配置对象不可读取")
        共享 = _共享业务配置(原始)
        新值 = {
            分类: copy.deepcopy(值) for 分类, 值 in 原始.items()
            if 分类 not in ("bot_profiles", "__mantou_bot_appid__") and 分类 not in 机器人业务字段分类
        }
        新值["__mantou_bot_appid__"] = self.机器人AppID
        新值["__mantou_legacy_appids__"] = tuple(
            appid for 键 in 原始["bot_profiles"] if (appid := 规范化机器人AppID(键))
        )
        图床 = 共享.get("basic_settings") or {}
        if "image_host_token" in 图床:
            新值.setdefault("basic_settings", {})["image_host_token"] = 图床["image_host_token"]
        # AstrBot 异步落盘前需先更新基础配置。其他请求在提交成功前仍使用上一次的值。
        for (来源, 分类, 字段), (存在, 旧值, _) in _保存中字段.items():
            if 来源 != id(self.基础配置):
                continue
            if 存在:
                新值[分类][字段] = copy.deepcopy(旧值)
            else:
                新值[分类].pop(字段, None)
        for (分类, 字段), 值 in self._共享待更新.items():
            新值.setdefault(分类, {})[字段] = 值
        self.update(新值)
        for 键 in self.keys() - 新值.keys():
            self.pop(键, None)

    def get_config(self) -> dict[str, Any]:
        return self

    def 设置配置字段(self, 分类: str, 字段: str, 值: Any) -> None:
        with _机器人配置锁:
            self.setdefault(分类, {})[字段] = 值
            self._共享待更新[(分类, 字段)] = 值

    def _开始保存(self) -> list[tuple[Any, ...]]:
        原始 = _原配置字典(self.基础配置)
        if 原始 is None:
            raise RuntimeError("配置对象不可写入")
        共享 = _共享业务配置(原始)
        快照 = []
        for (分类, 字段), 值 in self._共享待更新.items():
            目标 = 共享 if 字段 == "image_host_token" else 原始
            分类值 = 目标.setdefault(分类, {})
            键 = (id(self.基础配置), 分类, 字段)
            已有 = _保存中字段.get(键)
            原值 = 已有[:2] if 已有 else (字段 in 分类值, 分类值.get(字段))
            写入 = (*原值, copy.deepcopy(值))
            _保存中字段[键] = 写入
            快照.append((分类值, 键, 写入))
            分类值[字段] = 写入[2]
        self._共享待更新.clear()
        return 快照

    def _结束保存(self, 快照: list[tuple[Any, ...]], *, 回滚: bool = False) -> None:
        with _机器人配置锁:
            for 分类值, 键, 写入 in 快照:
                if _保存中字段.get(键) is not 写入:
                    continue  # 另一次写入已经接管这个字段。
                del _保存中字段[键]
                字段 = 键[2]
                曾存在, 旧值, 新值 = 写入
                if 回滚 and 分类值.get(字段) == 新值:
                    if 曾存在:
                        分类值[字段] = 旧值
                    else:
                        分类值.pop(字段, None)
            for 视图 in _机器人配置缓存.values():
                if 视图.基础配置 is self.基础配置 and isinstance(视图, 机器人配置):
                    视图.刷新共享配置()

    def 清除待保存字段(self) -> None:
        with _机器人配置锁:
            self._共享待更新.clear()
            self.刷新共享配置()

    def _调用保存(self) -> Any:
        保存 = getattr(self.基础配置, "save_config", None)
        if callable(保存):
            必填 = [项 for 项 in inspect.signature(保存).parameters.values()
                    if 项.default is inspect.Parameter.empty and 项.kind in
                    (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
            return 保存(_原配置字典(self.基础配置)) if 必填 else 保存()

    def save_config(self, *参数: Any) -> Any:
        with _机器人配置锁:
            快照 = self._开始保存()
            try:
                结果 = self._调用保存()
            except BaseException:
                self._结束保存(快照, 回滚=True)
                raise
            self._结束保存(快照)
            return 结果

    async def save_config_async(self) -> None:
        方法 = getattr(self.基础配置, "save_config_async", None)
        with _机器人配置锁:
            快照 = self._开始保存()
        try:
            结果 = 方法() if callable(方法) else self._调用保存()
            if inspect.isawaitable(结果):
                await 结果
        except BaseException:
            self._结束保存(快照, 回滚=True)
            # 取消等待不会终止写盘线程，同步管理员时也可能已把整份配置写盘。
            # 用较新修订恢复当前值，保留其他机器人已提交的字段。
            if 快照 and callable(方法) and callable(getattr(self.基础配置, "save_config", None)):
                try:
                    await asyncio.to_thread(self._调用保存)
                except Exception:
                    import logging
                    logging.getLogger(__name__).warning("共用配置回滚写入失败，请检查配置文件")
            raise
        self._结束保存(快照)


def 获取机器人配置(配置: Any, appid: str = "") -> Any:
    目标 = 规范化机器人AppID(appid) or 获取当前机器人AppID(配置)
    if not 目标:
        return 配置
    # 旧版热重载留下的包装对象也要从基础配置重建，不能复用旧的独立视图。
    配置 = _获取基础配置(配置)
    if isinstance(配置, dict):
        已绑定 = 规范化机器人AppID(配置.get("__mantou_bot_appid__"))
        if 已绑定:
            if 已绑定 != 目标:
                raise ValueError("机器人配置身份不匹配")
            return 配置
    if _原配置字典(配置) is None:
        return 配置
    键 = (id(配置), 目标)
    with _机器人配置锁:
        已有 = _机器人配置缓存.get(键)
        if isinstance(已有, 机器人配置) and 已有.基础配置 is 配置:
            已有.刷新共享配置()
            return 已有
        结果 = 机器人配置(配置, 目标)
        if len(_机器人配置缓存) >= 128:
            _机器人配置缓存.pop(next(iter(_机器人配置缓存)))
        _机器人配置缓存[键] = 结果
        return 结果


def 获取事件配置(event: Any, 配置: Any) -> Any:
    return 获取机器人配置(配置, 获取事件机器人AppID(event))


def _获取基础配置(配置: Any) -> Any:
    # AstrBotConfig 的缺失属性返回 None，getattr 的默认值不会生效。
    基础 = getattr(配置, "基础配置", None)
    return 配置 if 基础 is None else 基础


def 共享业务缓存键(配置: Any) -> tuple[int, str]:
    """同库的实时视图和工作线程快照共用缓存，换库不能沿用旧权限或开关。"""
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库
    try:
        数据库 = 运行状态数据库.获取数据库配置(配置)
    except 运行状态数据库.数据库连接错误:
        return id(_获取基础配置(配置)), "local"
    return 运行状态数据库._配置缓存键(数据库, 数据库["runtime_state_table"])


def 枚举机器人AppID(配置: Any, 上下文: Any = None) -> set[str]:
    基础 = _获取基础配置(配置)
    数据 = _原配置字典(基础) or {}
    appids = {规范化机器人AppID(值) for 值 in (数据.get("bot_profiles") or {})}
    # 独立工作线程快照不携带旧账号内容，仅保留升级所需的数字 AppID。
    appids.update(规范化机器人AppID(值) for 值 in 数据.get("__mantou_legacy_appids__", ()))
    if 上下文 is None:
        try:
            from 功能文件.管理功能.基础功能.消息管理 import 消息记录
            上下文 = 消息记录.当前插件上下文
        except (ImportError, AttributeError):
            pass
    管理器 = getattr(上下文, "platform_manager", None)
    for 平台 in getattr(管理器, "platform_insts", ()) or ():
        appids.add(获取事件机器人AppID(平台))
    try:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录
        appids.update(消息记录.获取已配置机器人AppID列表(上下文))
    except (ImportError, AttributeError):
        pass
    return appids - {""}


def 获取共用后台配置(配置: Any, 上下文: Any = None) -> Any | None:
    """账号同步、网盘清理每轮只运行一次。此配置不用于消息收发或恢复交付。"""
    基础 = _获取基础配置(配置)
    appid = min(枚举机器人AppID(基础, 上下文), default="")
    return 获取机器人配置(基础, appid) if appid else None


def 枚举机器人配置(配置: Any, 上下文: Any = None) -> list[Any]:
    基础 = _获取基础配置(配置)
    return [获取机器人配置(基础, 值) for 值 in sorted(枚举机器人AppID(基础, 上下文))]


def 包装机器人事件入口(函数: Any) -> Any:
    if inspect.isasyncgenfunction(函数):
        @functools.wraps(函数)
        async def 生成器(self: Any, event: Any, *参数: Any, **关键字: Any):
            appid = 获取事件机器人AppID(event)
            迭代 = 函数(self, event, *参数, **关键字).__aiter__()
            try:
                while True:
                    with 绑定机器人作用域(appid):
                        try:
                            项 = await anext(迭代)
                        except StopAsyncIteration:
                            return
                    # 交回 AstrBot pipeline 前必须恢复消费方原有上下文。
                    yield 项
            finally:
                with 绑定机器人作用域(appid):
                    await 迭代.aclose()
        return 生成器
    @functools.wraps(函数)
    async def 协程(self: Any, event: Any, *参数: Any, **关键字: Any):
        with 绑定机器人作用域(获取事件机器人AppID(event)):
            return await 函数(self, event, *参数, **关键字)
    return 协程
