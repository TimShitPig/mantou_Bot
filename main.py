import importlib
import sys
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

插件目录 = Path(__file__).resolve().parent
if str(插件目录) not in sys.path:
    sys.path.insert(0, str(插件目录))


def 加载功能模块(模块路径: str):
    if 模块路径 in _载入前已有模块:
        return importlib.reload(importlib.import_module(模块路径))
    return importlib.import_module(模块路径)


_载入前已有模块 = set(sys.modules)
importlib.invalidate_caches()
平台隔离执行 = 加载功能模块("功能文件.管理功能.小说功能.功能.平台隔离执行")
小说文本处理 = 加载功能模块("功能文件.管理功能.小说功能.功能.文本处理")
文件缓存工具 = 加载功能模块("功能文件.管理功能.基础功能.文件缓存")
机器人作用域 = 加载功能模块("功能文件.管理功能.基础功能.机器人作用域")
权限工具 = 加载功能模块("功能文件.管理功能.基础功能.权限工具")
消息工具 = 加载功能模块("功能文件.管理功能.基础功能.消息工具")
消息日志防护 = 加载功能模块("功能文件.管理功能.基础功能.消息日志防护")
QQ官方频率限制 = 加载功能模块("功能文件.管理功能.基础功能.QQ官方频率限制")
QQ官方错误 = 加载功能模块("功能文件.管理功能.基础功能.QQ官方错误")
QQ官方消息发送 = 加载功能模块("功能文件.管理功能.基础功能.QQ官方消息发送")
QQ官方素材 = 加载功能模块("功能文件.管理功能.基础功能.QQ官方素材")
帮助功能 = 加载功能模块("功能文件.管理功能.基础功能.帮助功能")
帮助网页 = 加载功能模块("功能文件.页面功能.帮助网页")
Bridge路由注册 = 加载功能模块("功能文件.页面功能.Bridge路由注册")
Bridge控制台 = 加载功能模块("功能文件.页面功能.Bridge控制台")
消息记录存储 = 加载功能模块("功能文件.管理功能.基础功能.消息记录存储")
运行状态数据库 = 加载功能模块("功能文件.管理功能.基础功能.运行状态数据库")
自建图床 = 加载功能模块("功能文件.管理功能.基础功能.自建图床")
图床媒体归档 = 加载功能模块("功能文件.管理功能.基础功能.图床媒体归档")
图床媒体代理 = 加载功能模块("功能文件.页面功能.图床媒体代理")
消息记录 = 加载功能模块("功能文件.管理功能.基础功能.消息记录")
QQ官方交互桥 = 加载功能模块("功能文件.管理功能.基础功能.QQ官方交互桥")
状态功能 = 加载功能模块("功能文件.管理功能.基础功能.状态功能")
网盘Cookie功能 = 加载功能模块("功能文件.管理功能.网盘功能.网盘Cookie")
网盘状态功能 = 加载功能模块("功能文件.管理功能.网盘功能.网盘状态")
网盘清理工具 = 加载功能模块("功能文件.管理功能.网盘功能.网盘清理工具")
UC网盘功能 = 加载功能模块("功能文件.管理功能.网盘功能.UC网盘")
夸克网盘功能 = 加载功能模块("功能文件.管理功能.网盘功能.夸克网盘")
百度网盘功能 = 加载功能模块("功能文件.管理功能.网盘功能.百度网盘")
小说网盘功能 = 加载功能模块("功能文件.管理功能.网盘功能.小说网盘")
QQ阅读功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.QQ阅读")
QQ浏览器小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.QQ浏览器小说")
群列表工具 = 加载功能模块("功能文件.管理功能.群聊功能.群列表工具")
群管功能 = 加载功能模块("功能文件.管理功能.群聊功能.群管功能")
群聊设置 = 加载功能模块("功能文件.管理功能.群聊功能.群聊设置")
群成员事件 = 加载功能模块("功能文件.管理功能.群聊功能.群成员事件")
七猫小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.七猫小说")
书旗小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.书旗小说")
追书小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.追书小说")
番茄小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.番茄小说")
书耽小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.书耽小说")
话本小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.话本小说")
疯狂追书小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.疯狂追书小说")
梧桐小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.梧桐小说")
得间小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.得间小说")
点众小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.点众小说")
知乎小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.知乎小说")
塔读小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.塔读小说")
百度小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.百度小说")
小米小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.小米小说")
宜搜小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.宜搜小说")
米读小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.米读小说")
猫眼小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.猫眼小说")
酷我小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.酷我小说")
酷匠小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.酷匠小说")
连城小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.连城小说")
西瓜免费小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.西瓜免费小说")
疯读小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.疯读小说")
少年梦小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.少年梦小说")
起点客户端 = 加载功能模块("功能文件.管理功能.小说功能.小说.起点客户端")
起点小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.起点读书")
STV小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.STV小说")
菠萝包小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.菠萝包小说")
晋江小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.晋江小说")
ZLibrary小说功能 = 加载功能模块("功能文件.管理功能.小说功能.小说.Z-Library小说")
小说功能开关 = 加载功能模块("功能文件.管理功能.小说功能.功能.小说功能开关")
找书功能 = 加载功能模块("功能文件.管理功能.小说功能.功能.找书")
小说下载任务 = 加载功能模块("功能文件.管理功能.小说功能.功能.小说下载任务")
插件生命周期 = 加载功能模块("功能文件.管理功能.基础功能.插件生命周期")
获取命令文本 = getattr(消息工具, "获取命令文本")
插件版本 = "6.1.633"





@register("馒头bot", "馒头", "QQ 官方机器人小说下载、网盘分享、群管理与 AstrBot 插件页控制台。", 插件版本)
class MyPlugin(Star):
    def __init__(self, context: Context, config=None):
        super().__init__(context)
        self.context = context
        self.config = config
        self._生命周期句柄 = None

    async def initialize(self):
        self._生命周期句柄 = await 插件生命周期.启动插件(
            self.context, self.config, 插件版本, 插件目录, self
        )

    @filter.on_platform_loaded()
    async def _QQ官方平台加载后同步(self):
        await QQ官方交互桥.QQ官方平台加载后同步(self.context)
        消息记录.安装消息记录(self.context, self.config)
        await 插件生命周期.同步STV后台任务(self._生命周期句柄)

    @filter.event_message_type(filter.EventMessageType.ALL)
    @机器人作用域.包装机器人事件入口
    async def on_all_message(self, event: AstrMessageEvent):
        if not 权限工具.是QQ官方机器人(event):
            return
        配置 = 机器人作用域.获取事件配置(event, self.config)
        群管功能.获取群号(event)
        命令文本 = 获取命令文本(event)
        回复内容 = None
        if await 群成员事件.处理公开帮助入口(event, 命令文本, 配置):
            event.stop_event()
            return

        async def _输出文本回复(文本):
            """QQ 官方群聊统一使用 Markdown 并提及发起人。"""
            if 权限工具.是QQ官方机器人(event):
                # 官方 POST 超时不能证明服务端没有收到消息；不再用
                # plain_result 立即重发，避免一次请求显示两条消息。
                await 帮助功能.发送QQ官方提及Markdown(event, str(文本))
                return
            yield event.plain_result(文本)

        async def _输出找书结果(找书结果):
            if 找书结果 is None:
                return
            if isinstance(找书结果, str):
                async for 输出内容 in _输出文本回复(找书结果):
                    yield 输出内容
                return
            if isinstance(找书结果, dict):
                md文本 = str(找书结果.get("md") or "")
                键盘 = 找书结果.get("keyboard")
                纯文本 = str(找书结果.get("text") or md文本)
                if md文本 and 权限工具.是QQ官方机器人(event):
                    await 帮助功能.发送Markdown键盘消息(event, md文本, 键盘)
                else:
                    async for 输出内容 in _输出文本回复(纯文本):
                        yield 输出内容
                return
            async for 找书回复内容 in 找书结果:
                if isinstance(找书回复内容, str):
                    async for 输出内容 in _输出文本回复(找书回复内容):
                        yield 输出内容
                else:
                    yield 找书回复内容

        ZLibrary账号回复流 = ZLibrary小说功能.获取ZLibrary账号回复流(event, 命令文本, 配置)
        if ZLibrary账号回复流 is not None:
            async for 回复文本 in ZLibrary账号回复流:
                async for 输出内容 in _输出文本回复(回复文本):
                    yield 输出内容
            event.stop_event()
            return

        网盘Cookie回复 = await 小说网盘功能.处理网盘Cookie指令(
            event,
            命令文本,
            配置,
        )
        if 网盘Cookie回复 is not None:
            if isinstance(网盘Cookie回复, str) and 网盘Cookie回复:
                async for 输出内容 in _输出文本回复(网盘Cookie回复):
                    yield 输出内容
            elif not isinstance(网盘Cookie回复, str):
                yield 网盘Cookie回复
            event.stop_event()
            return

        QQ阅读Cookie回复 = await QQ阅读功能.处理QQ阅读Cookie指令(
            event,
            命令文本,
            配置,
        )
        if QQ阅读Cookie回复 is not None:
            if QQ阅读Cookie回复:
                async for 输出内容 in _输出文本回复(QQ阅读Cookie回复):
                    yield 输出内容
            event.stop_event()
            return

        帮助回调 = 帮助功能.解析帮助回调命令(命令文本)
        if await 群成员事件.处理使用教程回调(event, 命令文本, 配置):
            event.stop_event()
            return
        欢迎回调内容 = 群成员事件.获取欢迎回调内容(命令文本, 配置)
        if 欢迎回调内容 is not None:
            md文本, 键盘 = 欢迎回调内容
            logger.info("QQ官方群欢迎回调分发")
            if 权限工具.是QQ官方机器人(event):
                await 帮助功能.发送Markdown键盘消息(event, md文本, 键盘)
            else:
                async for 输出内容 in _输出文本回复(md文本):
                    yield 输出内容
            event.stop_event()
            return

        if 帮助回调 is not None:
            回调类型, 回调命令 = 帮助回调
            logger.info(f"QQ官方帮助回调分发：类型={回调类型}, 命令={回调命令}")
            if 回调类型 == "菜单":
                md文本, 键盘 = 帮助功能.处理帮助指令MD带键盘(
                    event, 回调命令, 配置
                )
                if md文本 is not None:
                    if 权限工具.是QQ官方机器人(event):
                        await 帮助功能.发送Markdown键盘消息(event, md文本, 键盘)
                    else:
                        async for 输出内容 in _输出文本回复(md文本):
                            yield 输出内容
                event.stop_event()
                return
            命令文本 = 回调命令

        # 找书优先：搜索、翻页及按编号下载。
        找书下载 = await 找书功能.获取找书下载回复流(event, 命令文本, 配置)
        if 找书下载 is not None:
            if hasattr(找书下载, "__aiter__"):
                小说下载任务.启动小说回复流任务(event, 找书下载, 帮助功能, 权限工具)
            else:
                async for 片段 in _输出找书结果(找书下载):
                    yield 片段
            event.stop_event()
            return

        找书回复 = await 找书功能.处理找书指令(
            event,
            命令文本,
            配置,
            发送等待提示=lambda 文本: 帮助功能.发送QQ官方提及Markdown(event, 文本),
        )
        if 找书回复 is not None:
            async for 片段 in _输出找书结果(找书回复):
                yield 片段
            event.stop_event()
            return

        是广告消息 = 权限工具.是QQ官方机器人(event) and (
            群管功能.是否闪传消息(event)
            or 群管功能.是否群名片消息(event)
            or 群管功能.是否合并转发消息(event)
        )

        if 是广告消息:
            if await 群管功能.处理数字撤回(event, 配置):
                event.stop_event()
                return

        回复内容 = 小说功能开关.处理小说功能开关指令(event, 命令文本, 配置)
        if 回复内容 is None:
            回复内容 = 小说网盘功能.处理网盘切换指令(event, 命令文本, 配置)
        if 回复内容 is None:
            回复内容 = 状态功能.处理状态指令(event, 命令文本, 配置, 插件版本)
        if 回复内容 is None:
            回复内容 = await 群管功能.处理广告开关指令(
                event, 命令文本, 配置
            )
        if 回复内容 is None:
            if 权限工具.是QQ官方机器人(event):
                md文本, 键盘 = 帮助功能.处理帮助指令MD带键盘(
                    event, 命令文本, 配置
                )
                if md文本 is not None:
                    await 帮助功能.发送Markdown键盘消息(event, md文本, 键盘)
                    event.stop_event()
                    return
            回复内容 = 帮助功能.处理帮助指令(event, 命令文本, 配置)
        if 回复内容 is None:
            回复内容 = await 群管功能.处理群踢人(event, 命令文本, 配置)
        if 回复内容 is None:
            回复内容 = await 群管功能.处理群禁言(event, 命令文本, 配置)

        if 回复内容 is None:
            if (
                not 起点小说功能.是否起点书号指令(命令文本)
                or 群管功能.是否网盘分享广告消息(event, 命令文本)
            ) and await 群管功能.处理数字撤回(event, 配置):
                event.stop_event()
                return

            书旗回复流 = 书旗小说功能.获取书旗小说回复流(event, 命令文本, 配置)
            if 书旗回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "书旗", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("书旗", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 书旗回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            追书回复流 = 追书小说功能.获取追书小说回复流(
                event, 命令文本, 配置
            )
            if 追书回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(
                    event, "追书", 配置
                ):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("追书", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(
                    event, 追书回复流, 帮助功能, 权限工具
                )
                event.stop_event()
                return

            七猫回复流 = 七猫小说功能.获取七猫小说回复流(event, 命令文本, 配置)
            if 七猫回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "七猫", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("七猫", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 七猫回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            QQ浏览器回复流 = QQ浏览器小说功能.获取QQ浏览器小说回复流(
                event, 命令文本, 配置
            )
            if QQ浏览器回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(
                    event, "QQ浏览器", 配置
                ):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("QQ浏览器", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(
                    event, QQ浏览器回复流, 帮助功能, 权限工具
                )
                event.stop_event()
                return

            QQ阅读回复流 = QQ阅读功能.获取QQ阅读回复流(event, 命令文本, 配置)
            if QQ阅读回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(
                    event, "QQ阅读", 配置
                ):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("QQ阅读", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, QQ阅读回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            得间回复流 = 得间小说功能.获取得间小说回复流(event, 命令文本, 配置)
            if 得间回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "得间", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("得间", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 得间回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            点众回复流 = 点众小说功能.获取点众小说回复流(event, 命令文本, 配置)
            if 点众回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "点众", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("点众", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 点众回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            知乎回复流 = 知乎小说功能.获取知乎小说回复流(event, 命令文本, 配置)
            if 知乎回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "盐言", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("盐言", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 知乎回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            塔读回复流 = 塔读小说功能.获取塔读小说回复流(event, 命令文本, 配置)
            if 塔读回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "塔读", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("塔读", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 塔读回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            番茄回复流 = 番茄小说功能.获取番茄小说回复流(event, 命令文本, 配置)
            if 番茄回复流 is not None:
                logger.debug("番茄小说分发：使用本地下载链路")
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "番茄", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("番茄", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 番茄回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            百度回复流 = 百度小说功能.获取百度小说回复流(event, 命令文本, 配置)
            if 百度回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "百度", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("百度", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 百度回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            小米回复流 = 小米小说功能.获取小米小说回复流(event, 命令文本, 配置)
            if 小米回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "小米", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("小米", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 小米回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            宜搜回复流 = 宜搜小说功能.获取宜搜小说回复流(event, 命令文本, 配置)
            if 宜搜回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "宜搜", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("宜搜", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 宜搜回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            米读回复流 = 米读小说功能.获取米读小说回复流(event, 命令文本, 配置)
            if 米读回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "米读", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("米读", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 米读回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            猫眼回复流 = 猫眼小说功能.获取猫眼小说回复流(event, 命令文本, 配置)
            if 猫眼回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "猫眼", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("猫眼", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 猫眼回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            酷我回复流 = 酷我小说功能.获取酷我小说回复流(event, 命令文本, 配置)
            if 酷我回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "酷我", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("酷我", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 酷我回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            酷匠回复流 = 酷匠小说功能.获取酷匠小说回复流(event, 命令文本, 配置)
            if 酷匠回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "酷匠", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("酷匠", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 酷匠回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            连城回复流 = 连城小说功能.获取连城小说回复流(event, 命令文本, 配置)
            if 连城回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "连城", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("连城", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 连城回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            疯读回复流 = 疯读小说功能.获取疯读小说回复流(event, 命令文本, 配置)
            if 疯读回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "疯读", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("疯读", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 疯读回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            少年梦回复流 = 少年梦小说功能.获取少年梦小说回复流(event, 命令文本, 配置)
            if 少年梦回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "少年梦", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("少年梦", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 少年梦回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            起点回复流 = 起点小说功能.获取起点小说回复流(event, 命令文本, 配置)
            if 起点回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "起点", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("起点", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 起点回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            STV回复流 = STV小说功能.获取STV小说回复流(event, 命令文本, 配置)
            if STV回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "STV", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("STV", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, STV回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            菠萝包回复流 = 菠萝包小说功能.获取菠萝包小说回复流(
                event, 命令文本, 配置
            )
            if 菠萝包回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(
                    event, "菠萝包", 配置
                ):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("菠萝包", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 菠萝包回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            晋江回复流 = 晋江小说功能.获取晋江小说回复流(event, 命令文本, 配置)
            if 晋江回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "晋江", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("晋江", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 晋江回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            书耽回复流 = 书耽小说功能.获取书耽小说回复流(event, 命令文本, 配置)
            if 书耽回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "书耽", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("书耽", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 书耽回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            话本回复流 = 话本小说功能.获取话本小说回复流(event, 命令文本, 配置)
            if 话本回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "话本", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("话本", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 话本回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            疯狂追书回复流 = 疯狂追书小说功能.获取疯狂追书小说回复流(event, 命令文本, 配置)
            if 疯狂追书回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "疯狂追书", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("疯狂追书", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 疯狂追书回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            梧桐回复流 = 梧桐小说功能.获取梧桐小说回复流(event, 命令文本, 配置)
            if 梧桐回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(event, "梧桐", 配置):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("梧桐", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(event, 梧桐回复流, 帮助功能, 权限工具)
                event.stop_event()
                return

            ZLibrary回复流 = ZLibrary小说功能.获取ZLibrary小说回复流(
                event, 命令文本, 配置
            )
            if ZLibrary回复流 is not None:
                if not await 小说功能开关.异步当前事件可使用小说功能(
                    event, "ZLibrary", 配置
                ):
                    async for 输出内容 in _输出文本回复(
                        小说功能开关.获取小说功能关闭回复("ZLibrary", 配置)
                    ):
                        yield 输出内容
                    event.stop_event()
                    return
                小说下载任务.启动小说回复流任务(
                    event, ZLibrary回复流, 帮助功能, 权限工具
                )
                event.stop_event()
                return

        if not 回复内容:
            # 空字符串表示 markdown 已自行发送，跳过 plain_result 避免空消息链警告
            return

        async for 输出内容 in _输出文本回复(回复内容):
            yield 输出内容
        event.stop_event()

    async def terminate(self):
        await 插件生命周期.停止插件(self._生命周期句柄)
        self._生命周期句柄 = None
