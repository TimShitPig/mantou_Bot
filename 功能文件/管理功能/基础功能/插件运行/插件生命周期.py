"""插件的快速启动、后台维护及热重载任务交接。"""

from __future__ import annotations

import asyncio
import importlib
import sys
import time
from typing import Any

from astrbot.api import logger

from 功能文件.管理功能.基础功能.QQ官方 import QQ官方频率限制, QQ官方交互桥
from 功能文件.管理功能.基础功能.数据存储 import 文件缓存, 运行状态数据库
from 功能文件.管理功能.基础功能.插件运行 import 权限工具, 机器人作用域
from 功能文件.管理功能.基础功能.消息管理 import 消息日志防护, 消息记录
from 功能文件.管理功能.基础功能.媒体归档 import 图床媒体归档
from 功能文件.页面功能 import Bridge控制台, 帮助网页
from 功能文件.管理功能.网盘功能 import 小说网盘
from 功能文件.管理功能.小说功能.功能 import 小说下载任务, 小说功能开关, 平台隔离执行
from 功能文件.管理功能.小说功能.小说 import QQ阅读, 得间小说, 塔读小说, STV小说, 书耽小说, 知乎小说, 起点小说

_ZLibrary = importlib.import_module("功能文件.管理功能.小说功能.小说.Z-Library小说")
_缓存准备任务: asyncio.Task[Any] | None = globals().get("_缓存准备任务")
_当前句柄: dict[str, Any] | None = globals().get("_当前句柄")


_旧聊天归档停止任务 = globals().get("_旧聊天归档停止任务")
if _旧聊天归档停止任务 is None:
    _旧聊天归档停止任务 = {}

_旧知乎账号停止任务 = globals().get("_旧知乎账号停止任务")
if _旧知乎账号停止任务 is None:
    _旧知乎账号停止任务 = {}


async def _停止旧知乎账号服务() -> None:
    """首次合并升级时等待旧账号操作结束，不重新导入已移除的模块。"""
    旧模块 = sys.modules.get("功能文件.管理功能.小说功能.小说.知乎账号")
    停止 = getattr(旧模块, "停止知乎账号服务", None)
    if not callable(停止):
        return
    任务 = _旧知乎账号停止任务.get(旧模块)
    if 任务 is None:
        任务 = asyncio.create_task(停止(), name="停止旧知乎账号服务")
        _旧知乎账号停止任务[旧模块] = 任务
    try:
        await asyncio.shield(任务)
    except asyncio.CancelledError:
        # 旧账号请求和写入真正收尾后再传播取消，不能与新版账号服务交叉。
        while not 任务.done():
            try:
                await asyncio.shield(任务)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not 任务.cancelled():
            任务.exception()
        raise


async def _停止旧聊天媒体归档() -> None:
    """只收尾已加载的旧模块，启动或停止交接均不重新导入归档功能。"""
    for 名称 in (
        "功能文件.管理功能.网盘功能.夸克媒体归档",
        "功能文件.管理功能.网盘功能.蓝奏云图片归档",
    ):
        旧模块 = sys.modules.get(名称)
        停止 = getattr(旧模块, "停止图片归档任务", None)
        if not callable(停止):
            continue
        任务 = _旧聊天归档停止任务.get(旧模块)
        if 任务 is None:
            任务 = asyncio.create_task(停止(), name="停止旧聊天媒体归档")
            _旧聊天归档停止任务[旧模块] = 任务
        try:
            await asyncio.shield(任务)
        except asyncio.CancelledError:
            # 旧上传子任务退出后再传播取消，防止下一代启动时仍在后台运行。
            while not 任务.done():
                try:
                    await asyncio.shield(任务)
                except asyncio.CancelledError:
                    continue
                except Exception:
                    break
            if not 任务.cancelled():
                任务.exception()
            raise


def _准备缓存同步() -> dict[str, Any]:
    文件缓存.初始化文件缓存目录()
    return {
        "migrated": 文件缓存.迁移旧文件缓存(),
        "temporary": 文件缓存.清理过期临时文件缓存(),
        "remaining": 文件缓存.清理残留小说缓存(),
        "expired": 文件缓存.清理过期小说缓存(),
    }


async def _准备缓存() -> dict[str, Any]:
    global _缓存准备任务
    循环 = asyncio.get_running_loop()
    if (
        _缓存准备任务 is None
        or _缓存准备任务.done()
        or _缓存准备任务.get_loop() is not 循环
    ):
        _缓存准备任务 = 循环.create_task(
            asyncio.to_thread(_准备缓存同步), name="插件缓存准备"
        )
    # 取消维护任务不会中断磁盘扫描；下一轮重载接管同一准备任务。
    return await asyncio.shield(_缓存准备任务)


def _记录每日缓存清理(数量: int) -> None:
    if 数量:
        logger.info("每日零点清理过期小说缓存：数量=%s", 数量)


async def _后台恢复(句柄: dict[str, Any]) -> None:
    开始 = time.monotonic()
    try:
        结果 = await _准备缓存()
        if 句柄["stopped"]:
            return
        logger.info(
            "插件缓存准备完成：残留=%s，过期=%s，临时=%s，用时=%.3f秒",
            结果["remaining"], 结果["expired"], 结果["temporary"],
            time.monotonic() - 开始,
        )
        if any(结果["migrated"].values()):
            logger.info("插件旧缓存迁移完成：数量=%s", sum(结果["migrated"].values()))
        句柄["cache_daily"] = 文件缓存.启动每日文件缓存任务(
            清理完成回调=_记录每日缓存清理
        )
        小说网盘.启动每日网盘远端清理任务(句柄["config"])
        数量 = 小说下载任务.恢复中断小说任务(帮助功能=句柄["help"], 权限工具=权限工具, 配置=句柄["config"])
        # 调度器先重新占用自己的 TXT，全局扫描只接管没有原会话的遗留任务。
        小说网盘.启动恢复待续传上传任务(句柄["config"])
        logger.info("插件重载任务恢复已启动：小说=%s，用时=%.3f秒", 数量, time.monotonic() - 开始)
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        logger.warning("插件后台恢复失败：stage=cache_resume, error_type=%s", type(异常).__name__)


async def _同步共用账号状态(配置: Any) -> None:
    async def _白名单() -> None:
        try:
            await asyncio.to_thread(权限工具.同步管理员白名单, 配置, 强制=True)
        except Exception as 异常:
            logger.warning("插件后台状态同步失败：stage=admins, error_type=%s", type(异常).__name__)

    async def _阅读() -> None:
        try:
            await QQ阅读.加载保存的QQ阅读登录态(配置)
        except Exception as 异常:
            logger.warning("插件后台状态同步失败：stage=reader, error_type=%s", type(异常).__name__)

    async def _起点() -> None:
        try:
            # 旧版本把 Cookie 写在插件配置里；升级后搬进数据库，之后只认数据库。
            await asyncio.to_thread(起点小说.迁移旧配置账号, 配置)
        except Exception as 异常:
            logger.warning("插件后台状态同步失败：stage=qidian, error_type=%s", type(异常).__name__)

    await asyncio.gather(_白名单(), _阅读(), _起点())


async def 同步账号后台任务(句柄: dict[str, Any] | None) -> None:
    # 平台可能在插件初始化之后才加载；补启动只接受仍存活的当前代句柄。
    if not 句柄 or 句柄 is not _当前句柄 or 句柄.get("stopped"):
        return
    # 空枚举也须恢复服务标记，后续带有效作用域的开关请求才能创建任务。
    await STV小说.启动STV后台任务()

    async def _同步(当前配置: Any) -> None:
        appid = 机器人作用域.获取当前机器人AppID(当前配置)
        if not appid or 句柄 is not _当前句柄 or 句柄.get("stopped"):
            return
        with 机器人作用域.绑定机器人作用域(appid):
            try:
                await STV小说.启动STV后台任务(当前配置)
            except Exception as 异常:
                分类 = getattr(异常, "category", "unknown")
                if 分类 not in {"invalid_scope", "account_state_invalid", "account_identity_invalid"}:
                    分类 = "unknown"
                logger.warning("插件后台状态同步失败：stage=stv, appid=%s, error_type=%s, category=%s",
                               appid, type(异常).__name__, 分类)

    配置 = 机器人作用域.获取共用后台配置(句柄["config"], 句柄["context"])
    if 配置 is None or 句柄 is not _当前句柄 or 句柄.get("stopped"):
        return
    tasks = [asyncio.create_task(_同步(配置))]
    # 首次启动没有加载平台时，留到平台就绪再同步。避免空配置抢先覆盖旧账号或白名单。
    if not 句柄.get("accounts_started"):
        句柄["accounts_started"] = True
        tasks.append(asyncio.create_task(_同步共用账号状态(配置), name="插件账号状态同步"))
    # on_platform_loaded 触发的补启动也纳入句柄，停止期间回收并等待。
    句柄["background"].extend(tasks)
    try:
        if tasks:
            await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        句柄["background"] = [task for task in 句柄["background"] if task not in tasks]


async def 启动插件(
    上下文: Any,
    配置: Any,
    版本: str,
    源码目录: Any,
    插件实例: Any = None,
) -> dict[str, Any]:
    global _当前句柄
    if _当前句柄:
        if (not _当前句柄["stopped"] and _当前句柄["context"] is 上下文 and _当前句柄["config"] is 配置
                and _当前句柄.get("version") == 版本):
            Bridge控制台.绑定插件存储(插件实例)
            if 插件实例 is not None:
                _当前句柄["plugin"] = 插件实例
            return _当前句柄
        await 停止插件(_当前句柄)
    from 功能文件.管理功能.基础功能.基础指令 import 帮助功能

    开始 = time.monotonic()
    句柄 = {"context": 上下文, "config": 配置, "version": 版本, "plugin": 插件实例, "stopped": False,
          "help": 帮助功能, "web": None, "cache_daily": None, "background": [], "log_filter": None}
    _当前句柄 = 句柄
    try:
        await _停止旧聊天媒体归档()
        await _停止旧知乎账号服务()
        平台隔离执行.启动平台执行器()
        知乎小说.启动知乎账号服务()
        书耽小说.启动书耽资源()
        句柄["qq_rate"] = QQ官方频率限制.安装QQ官方限流()
        句柄["log_filter"] = 消息日志防护.安装消息日志过滤器()
        QQ官方交互桥.安装QQ官方帮助交互(上下文)
        挂钩开始 = time.monotonic()
        消息记录.安装消息记录(上下文, 配置)
        文件缓存.重置进程上传占用()
        小说下载任务.保护中断小说缓存()
        网页就绪 = asyncio.Event()
        图床媒体归档.启动媒体归档任务(配置, 网页就绪=网页就绪)
        Bridge控制台.注册(上下文, 插件实例)
        网页开始 = time.monotonic()
        句柄["web"] = await 帮助网页.启动帮助网页服务(配置, 插件版本=版本)
        # 监听失败时仍需恢复图床。启动抛异常时由停止流程取消等待者。
        网页就绪.set()
        句柄["background"] = [
            asyncio.create_task(_后台恢复(句柄), name="插件后台恢复"),
            asyncio.create_task(同步账号后台任务(句柄), name="插件账号任务恢复"),
        ]
    except BaseException:
        await 停止插件(句柄)
        raise
    完成 = time.monotonic()
    logger.info(
        "馒头bot基础服务已启动：版本=%s, 源码目录=%s, 用时=%.3f秒, 前置初始化=%.3f秒, 消息与路由=%.3f秒, 网页启动=%.3f秒",
        版本, 源码目录, 完成 - 开始, 挂钩开始 - 开始, 网页开始 - 挂钩开始, 完成 - 网页开始,
    )
    return 句柄


async def 停止插件(句柄: dict[str, Any] | None) -> None:
    if not 句柄:
        return
    task = 句柄.get("stop_task")
    if task is None:
        if 句柄.get("stopped"):
            return
        句柄["stopped"] = True
        task = asyncio.create_task(_完成停止插件(句柄), name="插件停止交接")
        句柄["stop_task"] = task
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        # 标记停止不等于交接完成；取消调用方也须等旧任务收尾后再允许新版启动。
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
        if not task.cancelled():
            task.exception()
        raise


async def _完成停止插件(句柄: dict[str, Any]) -> None:
    global _当前句柄
    开始 = time.monotonic()
    for 任务 in 句柄["background"]:
        任务.cancel()
    if 句柄["background"]:
        await asyncio.gather(*句柄["background"], return_exceptions=True)

    慢步骤 = []

    def _记录耗时(阶段: str, 起时: float) -> None:
        耗时 = time.monotonic() - 起时
        if 耗时 >= 0.1:
            慢步骤.append(f"{阶段}={耗时:.3f}秒")

    _记录耗时("background", 开始)

    async def _停止(阶段: str, 调用: Any, *参数: Any, **关键字: Any) -> None:
        起时 = time.monotonic()
        try:
            await 调用(*参数, **关键字)
        except Exception as 异常:
            logger.warning("插件停止步骤失败：stage=%s, error_type=%s", 阶段, type(异常).__name__)
        finally:
            _记录耗时(阶段, 起时)

    await _停止("novels", 小说下载任务.停止小说下载任务, 保留待恢复=True)
    await _停止("pan", 小说网盘.停止网盘后台任务)
    await _停止("accounts", _ZLibrary.停止ZLibrary账号任务)
    await _停止("stv", STV小说.停止STV后台任务)
    await _停止("legacy_zhihu", _停止旧知乎账号服务)
    await _停止("zhihu", 知乎小说.停止知乎账号服务)
    await _停止("legacy_chat_media", _停止旧聊天媒体归档)
    await _停止("imgbed_media", 图床媒体归档.停止媒体归档任务)
    await _停止("bridge", Bridge控制台.停止)
    await _停止("web", 帮助网页.停止帮助网页服务, 句柄["web"], 保留会话=True)
    await _停止("shubl", 书耽小说.关闭书耽资源)
    await _停止("cache_daily", 文件缓存.停止每日文件缓存任务, 句柄["cache_daily"])
    await _停止("messages", 消息记录.停止消息记录, 超时=2.0)
    for 阶段, 关闭 in (
        ("switches", 小说功能开关.关闭小说功能状态执行器),
        ("reader", QQ阅读.关闭QQ阅读签名执行器),
        ("dejian", 得间小说.关闭得间资源),
        ("tadu", 塔读小说.关闭塔读资源),
    ):
        起时 = time.monotonic()
        try:
            关闭()
        except Exception as 异常:
            logger.warning("插件资源关闭失败：stage=%s, error_type=%s", 阶段, type(异常).__name__)
        finally:
            _记录耗时(阶段, 起时)
    await _停止("platform_executors", 平台隔离执行.关闭全部平台执行器)
    # 网页之后停止的消息冲刷及平台任务也可能借用只读连接，退出前再回收最后一批。
    运行状态数据库.关闭消息查询连接()
    QQ官方频率限制.停止QQ官方限流(句柄.get("qq_rate"))
    消息日志防护.移除消息日志过滤器(句柄.get("log_filter"))
    if _当前句柄 is 句柄:
        _当前句柄 = None
    logger.info("馒头bot重载交接完成：用时=%.3f秒%s", time.monotonic() - 开始,
                ", " + ", ".join(慢步骤) if 慢步骤 else "")
