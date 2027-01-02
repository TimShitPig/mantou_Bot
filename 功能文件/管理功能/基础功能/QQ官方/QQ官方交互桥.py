from __future__ import annotations

import asyncio
import inspect
import json
from typing import Any

from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取QQ客户端认证AppID
from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方异常说明, 提取QQ官方错误字段


try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)


帮助回调前缀 = "帮助回调:"
欢迎回调前缀 = "欢迎回调:"
群成员加入事件标记 = "mantou_group_member_add"
群成员事件意图位 = 1 << 24
群机器人退出事件意图位 = 1 << 25
# 与机器人退群共用 GROUP_AND_C2C_EVENT，无需添加新的订阅位。
_群机器人变更事件 = (
    "group_bot_proactive_msg_change", "group_bot_recv_scope_change",
    "group_member_role_change", "group_bot_permission_change",
)
群成员加入桥版本 = 17
帮助互动桥版本 = 3
QQ官方语音Silk补丁版本 = 1
当前插件上下文: Any = None
平台同步任务: asyncio.Task | None = None
平台同步已完成 = False


def _读取字段(对象: Any, 字段名: str, 默认值: Any = None) -> Any:
    if isinstance(对象, dict):
        return 对象.get(字段名, 默认值)
    return getattr(对象, 字段名, 默认值)


def _获取平台实例列表(上下文: Any) -> list[Any]:
    平台管理器 = _读取字段(上下文, "platform_manager") if 上下文 is not None else None
    平台列表 = _读取字段(平台管理器, "platform_insts", None)
    if isinstance(平台列表, (list, tuple)):
        return list(平台列表)
    获取实例 = getattr(平台管理器, "get_insts", None)
    if not callable(获取实例):
        return []
    try:
        平台列表 = 获取实例()
    except Exception:
        return []
    return list(平台列表) if isinstance(平台列表, (list, tuple)) else []


def _是QQ官方平台(平台实例: Any) -> bool:
    try:
        元信息 = 平台实例.meta()
        名称 = str(_读取字段(元信息, "name") or "").strip().casefold()
        标识 = str(_读取字段(元信息, "id") or "").strip().casefold()
        配置 = _读取字段(平台实例, "config")
        类型 = str(_读取字段(配置, "type") or "").strip().casefold()
        return (
            名称 in {"qq_official", "qqofficial"}
            or 标识 in {"qq_official", "qqofficial"}
            or 类型 in {"qq_official", "qqofficial"}
            or "qq 机器人官方" in 名称
        )
    except Exception:
        return False


def _已加载QQ官方平台(上下文: Any) -> bool:
    return any(_是QQ官方平台(平台实例) for 平台实例 in _获取平台实例列表(上下文))


def 安装QQ官方语音Silk兼容补丁() -> bool:
    """兼容 QQ 语音的 0x03 前缀 Tencent SILK 数据。"""
    try:
        from astrbot.core.utils import media_utils, tencent_record_helper
    except Exception as 异常:
        logger.warning("QQ官方语音兼容补丁加载失败：error_type=%s", type(异常).__name__)
        return False

    if getattr(media_utils, "_mantou_qq_silk_patch_version", 0) == QQ官方语音Silk补丁版本:
        return True
    from 功能文件.管理功能.基础功能.数据存储 import 文件缓存
    原始音频魔数探测 = getattr(media_utils, "_mantou_原始音频魔数探测", None)
    if not callable(原始音频魔数探测):
        原始音频魔数探测 = getattr(media_utils, "_get_audio_magic_type", None)
    原始腾讯Silk解码 = getattr(tencent_record_helper, "_mantou_原始腾讯Silk解码", None)
    if not callable(原始腾讯Silk解码):
        原始腾讯Silk解码 = getattr(tencent_record_helper, "tencent_silk_to_wav", None)
    if not callable(原始音频魔数探测) or not callable(原始腾讯Silk解码):
        logger.warning("QQ官方语音兼容补丁安装失败：媒体工具接口不可用")
        return False

    setattr(media_utils, "_mantou_原始音频魔数探测", 原始音频魔数探测)
    setattr(tencent_record_helper, "_mantou_原始腾讯Silk解码", 原始腾讯Silk解码)

    def 新音频魔数探测(音频路径: str) -> str:
        try:
            with open(音频路径, "rb") as 文件:
                头部 = 文件.read(12)
            if 头部.startswith(b"\x03#!SILK_V3"):
                return "silk"
        except OSError:
            pass
        return 原始音频魔数探测(音频路径)

    async def 新腾讯Silk到Wav(Silk路径: str, 输出路径: str) -> str:
        缓存输出路径 = 文件缓存.创建临时缓存文件("qq-silk-", ".wav")

        def 读取Silk数据() -> bytes:
            with open(Silk路径, "rb") as 文件:
                return 文件.read()

        try:
            数据 = await asyncio.to_thread(读取Silk数据)
        except OSError:
            return await 原始腾讯Silk解码(Silk路径, str(缓存输出路径))
        if not 数据.startswith(b"\x03#!SILK_V3"):
            return await 原始腾讯Silk解码(Silk路径, str(缓存输出路径))

        def 解码并写入() -> str:
            from io import BytesIO
            import wave

            import pysilk

            输出 = BytesIO()
            pysilk.decode(BytesIO(数据[1:]), 输出, 24000)
            输出.seek(0)
            with wave.open(str(缓存输出路径), "wb") as WAV文件:
                WAV文件.setnchannels(1)
                WAV文件.setsampwidth(2)
                WAV文件.setframerate(24000)
                WAV文件.writeframes(输出.read())
            return str(缓存输出路径)

        return await asyncio.to_thread(解码并写入)

    media_utils._get_audio_magic_type = 新音频魔数探测
    media_utils.tencent_silk_to_wav = 新腾讯Silk到Wav
    tencent_record_helper.tencent_silk_to_wav = 新腾讯Silk到Wav
    media_utils._mantou_qq_silk_patch_version = QQ官方语音Silk补丁版本
    logger.info("QQ官方语音兼容补丁已安装：支持 0x03 Tencent SILK")
    return True


def _提取按钮数据(交互: Any) -> str:
    按钮 = _读取字段(交互, "button_data")
    if isinstance(按钮, str) and 按钮:
        return 按钮.strip()
    数据 = _读取字段(交互, "data")
    已解析 = _读取字段(数据, "resolved")
    值 = _读取字段(已解析, "button_data")
    if 值 is None:
        值 = _读取字段(数据, "button_data")
    return str(值 or "").strip()


def _是否帮助回调(数据: str) -> bool:
    数据 = str(数据 or "").strip()
    return 数据.startswith(帮助回调前缀) and len(数据) > len(帮助回调前缀)


def _是否欢迎回调(数据: str) -> bool:
    数据 = str(数据 or "").strip()
    return 数据.startswith(欢迎回调前缀) and len(数据) > len(欢迎回调前缀)


def _获取最近可回复消息ID(平台: Any, 会话标识: str) -> str | None:
    """互动 ID 不是消息 ID；群聊仅复用当前会话最近的真实消息 ID。"""
    缓存 = _读取字段(平台, "_session_last_message_id", {})
    if not isinstance(缓存, dict):
        return None
    消息ID = str(缓存.get(会话标识) or "").strip()
    return 消息ID or None


async def _回应交互(客户端: Any, 交互: Any, 状态码: int = 0) -> None:
    交互编号 = str(_读取字段(交互, "id") or "").strip()
    if not 交互编号:
        return
    接口 = _读取字段(交互, "_api") or _读取字段(客户端, "api")
    方法 = getattr(接口, "on_interaction_result", None)
    if not callable(方法):
        return
    try:
        结果 = 方法(交互编号, int(状态码))
        if inspect.isawaitable(结果):
            await 结果
    except Exception as 异常:
        字段 = 提取QQ官方错误字段(异常)
        logger.warning(
            "QQ官方帮助回调回应失败：error_type=%s, http_status=%s, code=%s, err_code=%s, reason=%s",
            type(异常).__name__, 字段["http_status"], 字段["code"], 字段["err_code"],
            获取QQ官方异常说明(异常, "interaction"),
        )


def _构造桥接消息(适配器模块: Any, 客户端: Any, 事件编号: Any, 数据: dict[str, Any]) -> Any:
    群聊 = bool(数据.get("group_openid"))
    if _读取字段(客户端.api, "_client") is 客户端:
        # 新 SDK 的消息对象使用完整信封构造，外层 id 与内层消息/按钮编号独立。
        消息类 = 适配器模块.GroupMessage if 群聊 else 适配器模块.C2CMessage
        事件名 = "GROUP_MESSAGE_CREATE" if 群聊 else "C2C_MESSAGE_CREATE"
        return 消息类({"op": 0, "t": 事件名, "id": 事件编号, "d": 数据}, 客户端)
    消息类 = _读取字段(适配器模块, "PatchedGroupMessage" if 群聊 else "PatchedC2CMessage")
    if 消息类 is None:
        from botpy import message
        消息类 = message.GroupMessage if 群聊 else message.C2CMessage
    return 消息类(客户端.api, 事件编号, 数据)


async def _投递帮助回调(客户端: Any, 交互: Any, 数据: str, 适配器模块: Any) -> None:
    """把原生回调包装成 AstrBot 内部消息，交由 main 的帮助回调分发处理。"""
    平台 = _读取字段(客户端, "platform")
    if 平台 is None:
        raise RuntimeError("未找到QQ官方平台实例")

    群号 = str(_读取字段(交互, "group_openid") or "").strip()
    用户 = str(
        _读取字段(交互, "group_member_openid") or _读取字段(交互, "user_openid") or ""
    ).strip()
    if not 用户:
        raise RuntimeError("互动事件缺少用户标识")

    交互编号 = str(_读取字段(交互, "id") or _读取字段(交互, "event_id") or "").strip()
    原始数据: dict[str, Any] = {
        "id": 交互编号,
        "content": 数据,
        "attachments": [],
        "mantou_help_callback": True,
        "interaction_id": 交互编号,
        "interaction": {
            "id": 交互编号,
            "data": {"resolved": {"button_data": 数据}},
        },
    }
    事件编号 = _读取字段(交互, "event_id")
    消息类型 = _读取字段(适配器模块, "MessageType")

    if 群号:
        原始数据["group_openid"] = 群号
        原始数据["author"] = {"member_openid": 用户, "username": ""}
        原始消息 = _构造桥接消息(适配器模块, 客户端, 事件编号, 原始数据)
        解析结果 = await 平台._parse_from_qqofficial(
            原始消息,
            消息类型.GROUP_MESSAGE,
            force_group_mention=True,
        )
        解析结果.group_id = 群号
        解析结果.session_id = 群号
        解析结果.message_id = _获取最近可回复消息ID(平台, 群号)
        记录场景 = getattr(平台, "remember_session_scene", None)
        if callable(记录场景):
            记录场景(群号, "group")
    else:
        原始数据["author"] = {"user_openid": 用户, "username": ""}
        原始消息 = _构造桥接消息(适配器模块, 客户端, 事件编号, 原始数据)
        解析结果 = await 平台._parse_from_qqofficial(
            原始消息,
            消息类型.FRIEND_MESSAGE,
        )
        解析结果.session_id = 用户
        # 私聊主动发送不使用 interaction_id 作为 msg_id，避免无效或越权重试。
        解析结果.message_id = None
        记录场景 = getattr(平台, "remember_session_scene", None)
        if callable(记录场景):
            记录场景(用户, "friend")

    # 事件回复使用网关外层编号，不能使用按钮交互 id 或旧消息缓存。
    解析结果.mantou_help_callback = True
    解析结果.mantou_callback_event_id = 事件编号
    if _读取字段(平台, "client", 客户端) is 客户端:
        平台.commit_event(平台.create_event(解析结果))


def _开启互动事件(平台实例: Any) -> bool:
    意图 = _读取字段(平台实例, "intents")
    客户端 = _读取字段(平台实例, "client")
    if 意图 is None or 客户端 is None:
        return False
    try:
        意图.interaction = True
        客户端.intents = int(_读取字段(意图, "value", _读取字段(客户端, "intents", 0)))
        return True
    except Exception as 异常:
        logger.warning(f"QQ官方帮助回调订阅启用失败：error={异常}")
        return False


def _群成员加入意图已启用(意图: Any, 客户端: Any) -> bool:
    for 值 in (_读取字段(意图, "value"), _读取字段(客户端, "intents")):
        try:
            if int(值) & 群成员事件意图位:
                return True
        except (TypeError, ValueError):
            continue
    return False


def _启用群成员加入意图(意图: Any, 客户端: Any) -> tuple[bool, int | None, int | None]:
    """确保登录前后的客户端都带上官方 GROUP_MEMBER_EVENT。"""
    原意图值 = _读取字段(意图, "value")
    if 原意图值 is None:
        原意图值 = _读取字段(客户端, "intents")
    try:
        原值 = int(原意图值 or 0)
    except (TypeError, ValueError):
        return False, None, None
    目标值 = 原值 | 群成员事件意图位
    try:
        if 意图 is not None:
            意图.value = 目标值
        if 客户端 is not None:
            客户端.intents = 目标值
    except (AttributeError, TypeError, ValueError):
        return False, 原值, None
    return True, 原值, 目标值


def _启用群机器人退出意图(意图: Any, 客户端: Any) -> tuple[bool, int | None, int | None]:
    """确保登录前后的客户端带上官方 GROUP_AND_C2C_EVENT。"""
    原意图值 = _读取字段(意图, "value")
    if 原意图值 is None:
        原意图值 = _读取字段(客户端, "intents")
    try:
        原值 = int(原意图值 or 0)
    except (TypeError, ValueError):
        return False, None, None
    目标值 = 原值 | 群机器人退出事件意图位
    try:
        if 意图 is not None:
            意图.value = 目标值
        if 客户端 is not None:
            客户端.intents = 目标值
    except (AttributeError, TypeError, ValueError):
        return False, 原值, None
    return True, 原值, 目标值


def _写入群聊事件解析器(容器: Any, 解析器名称: str, 解析器: Any) -> bool:
    已写入 = False
    for 字段名 in ("parsers", "parser", "_parsers", "_parser"):
        解析器表 = _读取字段(容器, 字段名)
        if isinstance(解析器表, dict):
            解析器表[解析器名称] = 解析器
            已写入 = True
    return 已写入


def _提取好友事件数据(原始事件: Any) -> dict[str, Any]:
    """仅展开事件包装，scene_param 只保留来源，不作为用户标识。"""
    if not isinstance(原始事件, dict) and isinstance(_读取字段(原始事件, "raw"), dict):
        原始 = _读取字段(原始事件, "raw_data")
        if isinstance(原始, dict):
            数据 = _提取好友事件数据(原始)
            数据["openid"] = 原始.get("openid") or 原始.get("user_openid")
            数据.pop("_mantou_event_id", None)
            编号 = _读取字段(原始事件, "event_id")
            if isinstance(编号, str) and 编号:
                数据["_mantou_event_id"] = 编号
            return 数据
    待查 = [(原始事件, 0)]
    已查: set[int] = set()
    结果: dict[str, Any] = {}
    for _ in range(32):
        if not 待查:
            break
        数据, 深度 = 待查.pop(0)
        if 数据 is None or isinstance(数据, (str, bytes, int, float, bool)) or id(数据) in 已查:
            continue
        已查.add(id(数据))
        for 字段 in ("openid", "timestamp", "scene", "scene_param", "short_code", "author"):
            值 = _读取字段(数据, 字段)
            if 字段 not in 结果 and 值 is not None:
                if 字段 == "author":
                    if isinstance(值, dict):
                        结果[字段] = {名: 项 for 名, 项 in 值.items()
                                    if 名 in {"username", "nickname", "union_openid", "avatar", "avatar_url"}
                                    and isinstance(项, str)}
                elif 字段 == "scene":
                    if type(值) is int:
                        结果[字段] = 值
                elif 字段 == "timestamp" and type(值) in (int, str):
                    结果[字段] = 值
                elif isinstance(值, str):
                    结果[字段] = 值
        if "_mantou_event_id" not in 结果:
            编号 = _读取字段(数据, "_mantou_event_id") or _读取字段(数据, "event_id")
            if isinstance(编号, str) and 编号:
                结果["_mantou_event_id"] = 编号
        if 深度 < 4:
            for 字段 in ("raw_data", "data", "payload", "event", "d"):
                内层 = _读取字段(数据, 字段)
                if 内层 is not None:
                    待查.append((内层, 深度 + 1))
    return 结果


def _注册好友事件解析器(适配器模块: Any, 客户端: Any = None) -> bool:
    """保留 SDK 事件类型，并补回旧 C2CManageEvent 未解析的官方字段。"""
    连接状态类 = _读取字段(适配器模块, "ConnectionState")
    if 连接状态类 is None:
        try:
            from botpy.connection import ConnectionState as 连接状态类
        except ImportError:
            return False
    try:
        from botpy.manage import C2CManageEvent as 好友事件基类
    except ImportError:
        好友事件基类 = object

    class 扩展好友事件(好友事件基类):
        def __init__(self, api: Any, event_id: Any, data: dict[str, Any]) -> None:
            if 好友事件基类 is not object:
                super().__init__(api, event_id, data)
            else:
                self._api = api
                self.event_id = event_id
                self.openid = data.get("openid")
                self.timestamp = data.get("timestamp")
            self.raw_data = dict(data)
            self._mantou_event_id = event_id
            for 字段 in ("scene", "scene_param", "short_code", "author"):
                if 字段 in data:
                    setattr(self, 字段, data[字段])

    for 事件名 in ("friend_add", "friend_del"):
        方法名 = "parse_" + 事件名
        当前 = getattr(连接状态类, 方法名, None)
        if getattr(当前, "_mantou_friend_parser_version", 0) != 1:
            def 解析好友事件(self: Any, 负载: Any, _事件名=事件名) -> None:
                外层 = 负载 if isinstance(负载, dict) else {}
                数据 = 外层.get("d")
                if not isinstance(数据, dict):
                    return
                事件 = 扩展好友事件(_读取字段(self, "api"), 外层.get("id"), 数据)
                self._dispatch(_事件名, 事件)
            解析好友事件._mantou_friend_parser_version = 1
            setattr(连接状态类, 方法名, 解析好友事件)
    if 客户端 is not None:
        连接 = _读取字段(客户端, "_connection")
        状态 = _读取字段(连接, "state")
        for 事件名 in ("friend_add", "friend_del"):
            解析器 = getattr(状态, "parse_" + 事件名, None)
            if callable(解析器):
                _写入群聊事件解析器(连接, 事件名, 解析器)
                _写入群聊事件解析器(状态, 事件名, 解析器)
    return True


def _安装好友事件回调(客户端类: Any) -> None:
    for 事件名 in ("friend_add", "friend_del"):
        方法名 = "on_" + 事件名
        原回调 = getattr(客户端类, 方法名, None)
        if getattr(原回调, "_mantou_friend_callback_version", 0) == 1:
            continue
        async def 好友事件回调(self: Any, 原始事件: Any, _原=原回调, _事件名=事件名) -> Any:
            try:
                from 功能文件.管理功能.基础功能.消息管理 import 消息记录
                appid = 获取QQ客户端认证AppID(self)
                消息记录.排队好友关系事件({"app_id": appid} if appid else self, _提取好友事件数据(原始事件), _事件名)
            except Exception as 异常:
                logger.warning("QQ官方好友事件入队失败：event=%s，错误类型=%s", _事件名, type(异常).__name__)
            if callable(_原):
                结果 = _原(self, 原始事件)
                return await 结果 if inspect.isawaitable(结果) else 结果
            return None
        好友事件回调._mantou_friend_callback_version = 1
        setattr(客户端类, 方法名, 好友事件回调)


def _提取群机器人变更数据(事件: Any) -> dict[str, Any]:
    """兼容旧解析器字典和 SDK 事件对象，保留 false 与缺失字段的区别。"""
    数据 = 事件
    for 包装 in ("raw_data", "data", "d"):
        内层 = _读取字段(事件, 包装)
        if _读取字段(内层, "group_openid") is not None:
            数据 = 内层
            break
    结果 = {}
    for 字段 in (
        "timestamp", "group_openid", "op_member_openid", "bot_openid", "member_openid",
        "allow_proactive_msg", "previous_allow_proactive_msg", "recv_msg_setting",
        "previous_recv_msg_setting", "member_role", "previous_member_role",
    ):
        值 = _读取字段(数据, 字段)
        if 值 is not None:
            结果[字段] = 值
    for 字段, 开关 in (("admin_permissions", "group_authorized"), ("changes", "enabled")):
        列表 = _读取字段(数据, 字段)
        if isinstance(列表, list):
            结果[字段] = [
                {"permission": _读取字段(项, "permission"), 开关: _读取字段(项, 开关)}
                for 项 in 列表
            ]
    编号 = _读取字段(事件, "_mantou_event_id") or _读取字段(事件, "event_id")
    if isinstance(编号, str) and 编号:
        结果["_mantou_event_id"] = 编号
    return 结果


def _安装群机器人变更回调(客户端类: Any) -> None:
    for 事件名 in _群机器人变更事件:
        方法名 = "on_" + 事件名
        原回调 = getattr(客户端类, 方法名, None)
        if getattr(原回调, "_mantou_group_change_version", 0) == 1:
            continue

        async def 变更回调(self: Any, 事件: Any, _原=原回调, _事件名=事件名) -> Any:
            try:
                from 功能文件.管理功能.基础功能.消息管理 import 消息记录

                结果 = 消息记录.处理群机器人变更事件(self, _事件名, _提取群机器人变更数据(事件))
                if inspect.isawaitable(结果):
                    await 结果
            except Exception as 异常:
                logger.warning("QQ官方群机器人变更处理失败：event=%s, error_type=%s", _事件名, type(异常).__name__)
            if callable(_原):
                结果 = _原(self, 事件)
                return await 结果 if inspect.isawaitable(结果) else 结果
            return None

        变更回调._mantou_group_change_version = 1
        setattr(客户端类, 方法名, 变更回调)


def _注册机器人退出解析器(连接状态类: Any) -> None:
    """旧 GroupManageEvent 会丢弃 dismiss，解析时保留原事件及 SDK 类型。"""
    当前 = getattr(连接状态类, "parse_group_del_robot", None)
    if getattr(当前, "_mantou_group_del_parser_version", 0) == 1:
        return
    try:
        from botpy.manage import GroupManageEvent as 群事件基类
    except ImportError:
        群事件基类 = object

    class 扩展机器人退出事件(群事件基类):
        def __init__(self, api: Any, event_id: Any, data: dict[str, Any]) -> None:
            if 群事件基类 is not object:
                super().__init__(api, event_id, data)
            else:
                self._api = api
                self.event_id = event_id
                self.timestamp = data.get("timestamp")
                self.group_openid = data.get("group_openid")
                self.op_member_openid = data.get("op_member_openid")
            self.raw_data = dict(data)
            self._mantou_event_id = event_id
            # 严格保留三态；不能把缺字段、0、字符串 false 当作明确未解散。
            self.dismiss = data.get("dismiss") if type(data.get("dismiss")) is bool else None

    def 解析机器人退出事件(self: Any, 负载: Any) -> None:
        外层 = 负载 if isinstance(负载, dict) else {}
        数据 = 外层.get("d")
        if not isinstance(数据, dict):
            return
        事件 = 扩展机器人退出事件(_读取字段(self, "api"), 外层.get("id"), 数据)
        self._dispatch("group_del_robot", 事件)

    解析机器人退出事件._mantou_group_del_parser_version = 1
    setattr(连接状态类, "parse_group_del_robot", 解析机器人退出事件)


def _注册群成员加入解析器(适配器模块: Any, 客户端: Any = None) -> bool:
    """补齐旧版 qq-botpy 未内置的官方群聊事件解析器。"""
    连接状态类 = _读取字段(适配器模块, "ConnectionState")
    if 连接状态类 is None:
        try:
            from botpy.connection import ConnectionState as 连接状态类  # type: ignore
        except Exception as 异常:
            logger.warning(f"QQ官方群成员加入解析器加载失败：error={异常}")
            return False

    def 安装解析器(解析器名称: str) -> None:
        if 解析器名称 == "group_del_robot":
            _注册机器人退出解析器(连接状态类)
            return
        方法名 = "parse_" + 解析器名称
        原解析器 = getattr(连接状态类, 方法名, None)
        if callable(原解析器) and getattr(原解析器, "__module__", "") != __name__:
            return

        def 解析官方群聊事件(self: Any, 负载: Any) -> None:
            外层数据 = 负载 if isinstance(负载, dict) else {}
            事件数据 = 外层数据.get("d", {})
            if not isinstance(事件数据, dict):
                事件数据 = {}
            已整理数据 = dict(事件数据)
            事件编号 = 外层数据.get("id")
            if 事件编号 is not None:
                已整理数据["_mantou_event_id"] = 事件编号
            self._dispatch(解析器名称, 已整理数据)

        setattr(连接状态类, 方法名, 解析官方群聊事件)

    _注册好友事件解析器(适配器模块, 客户端)
    事件名列表 = (
        "group_member_add", "group_member_remove", "group_add_robot", "group_del_robot",
        *_群机器人变更事件,
    )
    for 事件名 in 事件名列表:
        安装解析器(事件名)

    if 客户端 is None:
        return True

    连接容器 = _读取字段(客户端, "_connection")
    if 连接容器 is None:
        return True

    连接状态 = _读取字段(连接容器, "state")
    已同步 = False
    for 解析器名称 in 事件名列表:
        解析器 = getattr(连接状态, "parse_" + 解析器名称, None)
        if not callable(解析器):
            解析器 = getattr(连接容器, "parse_" + 解析器名称, None)
        if not callable(解析器):
            continue
        已同步 = _写入群聊事件解析器(连接容器, 解析器名称, 解析器) or 已同步
        已同步 = _写入群聊事件解析器(连接状态, 解析器名称, 解析器) or 已同步
    return 已同步


def _开启群成员加入事件(平台实例: Any, 适配器模块: Any) -> bool:
    """同步 GROUP_MEMBER_ADD 解析器，并记录网关订阅是否实际开启。"""
    意图 = _读取字段(平台实例, "intents")
    客户端 = _读取字段(平台实例, "client")
    if 意图 is None or 客户端 is None:
        return False
    try:
        解析器已注册 = _注册群成员加入解析器(适配器模块, 客户端)
        try:
            平台意图值 = int(_读取字段(意图, "value") or 0)
        except (TypeError, ValueError):
            平台意图值 = 0
        if not (平台意图值 & 群成员事件意图位):
            意图已开启, _, _ = _启用群成员加入意图(意图, 客户端)
        else:
            意图已开启 = _群成员加入意图已启用(意图, 客户端)
        try:
            当前意图值 = int(_读取字段(意图, "value") or _读取字段(客户端, "intents") or 0)
        except (TypeError, ValueError):
            当前意图值 = 0
        if not (当前意图值 & 群机器人退出事件意图位):
            退出意图已开启, _, _ = _启用群机器人退出意图(意图, 客户端)
        else:
            退出意图已开启 = True
        if not 意图已开启 or not 退出意图已开启 or not 解析器已注册:
            logger.warning(
                "QQ官方群成员事件监听异常：group_member_event=%s, group_del_robot_event=%s, parser_registered=%s",
                意图已开启, 退出意图已开启, 解析器已注册,
            )
        return 意图已开启 and 退出意图已开启 and 解析器已注册
    except Exception as 异常:
        logger.warning(
            "QQ官方群成员加入事件同步失败：error_type=%s",
            type(异常).__name__,
        )
        return False


def _提取群成员加入数据(原始事件: Any) -> dict[str, Any]:
    # 新 SDK 的 Event.name 是事件类型，只有 raw_data 中的 name 才可能是成员昵称。
    # 被动机器人欢迎只信外层信封编号，不能从内层业务数据补造。
    if not isinstance(原始事件, dict) and isinstance(_读取字段(原始事件, "raw"), dict):
        原始 = _读取字段(原始事件, "raw_data")
        if isinstance(原始, dict):
            数据 = _提取群成员加入数据(原始)
            数据.pop("_mantou_event_id", None)
            编号 = _读取字段(原始事件, "event_id")
            if isinstance(编号, str) and 编号:
                数据["_mantou_event_id"] = 编号
            return 数据
    # SDK 可能保留原始字典，也可能把它包在对象的 raw_data/data/d 中。
    # 仅展开事件包装与成员容器，不从 operator 读取当事人的昵称和统一标识。
    展开数据: list[Any] = []
    待展开 = [(原始事件, 0)]
    已展开: set[int] = set()
    while 待展开 and len(展开数据) < 32:
        数据, 深度 = 待展开.pop(0)
        if 数据 is None or isinstance(数据, (str, bytes, int, float, bool)):
            continue
        if id(数据) in 已展开:
            continue
        已展开.add(id(数据))
        展开数据.append(数据)
        if 深度 < 4:
            for 字段名 in ("raw_data", "data", "payload", "event", "d"):
                内层 = _读取字段(数据, 字段名)
                if 内层 is not None:
                    待展开.append((内层, 深度 + 1))

    def 读取容器字段(容器字段: tuple[str, ...], 字段名: str) -> Any:
        for 数据 in 展开数据:
            待检查 = [(_读取字段(数据, 名称), 0) for 名称 in 容器字段]
            已检查: set[int] = set()
            while 待检查 and len(已检查) < 16:
                容器, 深度 = 待检查.pop(0)
                if 容器 is None or id(容器) in 已检查:
                    continue
                已检查.add(id(容器))
                值 = _读取字段(容器, 字段名)
                if 值 is not None and str(值).strip():
                    return 值
                if 深度 < 2:
                    待检查.extend(
                        (_读取字段(容器, 名称), 深度 + 1)
                        for 名称 in 容器字段
                    )
        return None

    结果: dict[str, Any] = {}
    for 字段名 in (
        "timestamp",
        "group_openid",
        "member_openid",
        "op_member_openid",
        "user_openid",
        "union_openid",
        "_mantou_event_id",
    ):
        for 数据 in 展开数据:
            值 = _读取字段(数据, 字段名)
            if 值 is not None and str(值).strip():
                结果[字段名] = 值
                break
        if 字段名 == "_mantou_event_id" and 字段名 not in 结果:
            # 原生 qq-botpy GroupManageEvent 把外层事件编号保存在 event_id。
            for 数据 in 展开数据:
                值 = _读取字段(数据, "event_id")
                if isinstance(值, str) and 值:
                    结果[字段名] = 值
                    break
        if 字段名 not in 结果:
            if 字段名 in {"user_openid", "union_openid"}:
                容器字段 = ("member", "user", "author")
            elif 字段名 == "member_openid":
                容器字段 = ("member", "author")
            elif 字段名 == "op_member_openid":
                容器字段 = ("operator", "op_member")
            else:
                容器字段 = ()
            值 = 读取容器字段(容器字段, 字段名)
            if 值 is not None:
                结果[字段名] = 值
    for 数据 in 展开数据:
        解散 = _读取字段(数据, "dismiss")
        if type(解散) is bool:
            结果["dismiss"] = 解散
            break
    for 字段名 in ("username", "member_name", "nickname", "user_name", "nick", "name"):
        for 数据 in 展开数据:
            值 = _读取字段(数据, 字段名)
            if 值 is not None and str(值).strip():
                结果[字段名] = 值
                break
        if 字段名 not in 结果:
            值 = 读取容器字段(("member", "user", "author"), 字段名)
            if 值 is not None:
                结果[字段名] = 值
    return 结果


async def _同步群成员人数变化(
    客户端: Any,
    原始事件: Any,
    事件名: str,
    变化量: int,
) -> None:
    事件数据 = _提取群成员加入数据(原始事件)
    群号 = str(事件数据.get("group_openid") or "").strip()
    成员 = str(事件数据.get("member_openid") or "").strip()
    if not 群号 or not 成员:
        logger.warning(
            "QQ官方群人数事件字段无效：event=%s, has_group=%s, has_member=%s",
            事件名,
            bool(群号),
            bool(成员),
        )
        return
    from 功能文件.管理功能.基础功能.消息管理 import 消息记录

    appid = 消息记录._平台实例appid(客户端)
    try:
        消息记录.调整群成员人数(
            群号,
            变化量,
            appid=appid,
            事件名=事件名,
            事件编号=str(事件数据.get("_mantou_event_id") or ""),
            时间戳=str(事件数据.get("timestamp") or ""),
            成员openid=成员,
        )
    except Exception as 异常:
        logger.warning(
            "QQ官方群人数事件处理失败：event=%s, group_id=%s, error_type=%s",
            事件名,
            群号,
            type(异常).__name__,
        )
    try:
        await 消息记录.记录群成员系统消息(
            群号,
            成员,
            事件名,
            appid=appid,
            用户openid=str(事件数据.get("user_openid") or ""),
            统一用户openid=str(事件数据.get("union_openid") or ""),
            事件编号=str(事件数据.get("_mantou_event_id") or ""),
            时间戳=str(事件数据.get("timestamp") or ""),
            昵称=str(
                事件数据.get("username")
                or 事件数据.get("member_name")
                or 事件数据.get("nickname")
                or 事件数据.get("user_name")
                or 事件数据.get("nick")
                or 事件数据.get("name")
                or ""
            ),
        )
    except Exception as 异常:
        logger.warning(
            "QQ官方群成员系统消息记录失败：event=%s, group_id=%s, error_type=%s",
            事件名,
            群号,
            type(异常).__name__,
        )


async def _投递群成员加入事件(
    客户端: Any, 原始事件: Any, 适配器模块: Any,
    *, 事件类型: str = "GROUP_MEMBER_ADD",
) -> None:
    """将官方成员加入事件包装为内部事件，避免混入普通消息解析。"""
    平台 = _读取字段(客户端, "platform")
    if 平台 is None:
        raise RuntimeError("未找到QQ官方平台实例")

    事件数据 = _提取群成员加入数据(原始事件)
    群号 = str(事件数据.get("group_openid") or "").strip()
    成员 = str(
        事件数据.get("member_openid") or 事件数据.get("op_member_openid") or ""
    ).strip()
    用户 = str(事件数据.get("user_openid") or "").strip()
    统一用户 = str(事件数据.get("union_openid") or "").strip()
    昵称 = str(
        事件数据.get("username")
        or 事件数据.get("member_name")
        or 事件数据.get("nickname")
        or 事件数据.get("user_name")
        or 事件数据.get("nick")
        or 事件数据.get("name")
        or ""
    )
    if not 群号 or not 成员:
        logger.warning(
            "QQ官方群成员加入事件缺少必要标识：has_group=%s, has_member=%s",
            bool(群号),
            bool(成员),
        )
        return

    被动事件ID = None
    if 事件类型 == "GROUP_ADD_ROBOT":
        编号 = 事件数据.get("_mantou_event_id")
        if (
            not isinstance(编号, str)
            or not 编号
            or 编号 != 编号.strip()
            or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 编号)
        ):
            logger.warning(
                "QQ官方群欢迎诊断：stage=delivery, event_type=GROUP_ADD_ROBOT, reason=event_id_missing"
            )
            return
        被动事件ID = 编号

    if 用户:
        try:
            from 功能文件.管理功能.群聊功能.群列表工具 import 记录官方群成员映射

            记录官方群成员映射(群号, 用户, 成员)
        except Exception as 异常:
            logger.debug(
                "QQ官方群成员映射记录跳过：error_type=%s",
                type(异常).__name__,
            )

    时间戳 = str(事件数据.get("timestamp") or "")
    事件编号 = str(事件数据.get("_mantou_event_id") or "").strip()
    消息编号 = 事件编号 or f"group-member-add:{时间戳}:{成员}"
    原始数据: dict[str, Any] = {
        "id": 消息编号,
        "content": "",
        "attachments": [],
        "group_openid": 群号,
        "author": {
            "member_openid": 成员,
            "user_openid": 用户,
            "username": 昵称,
            "union_openid": 统一用户,
        },
        群成员加入事件标记: True,
        "group_member_add": {
            "timestamp": 事件数据.get("timestamp"),
            "group_openid": 群号,
            "member_openid": 成员,
            "user_openid": 用户,
            "username": 昵称,
            "union_openid": 统一用户,
        },
    }
    消息类型 = _读取字段(适配器模块, "MessageType")
    原始消息 = _构造桥接消息(适配器模块, 客户端, 消息编号, 原始数据)
    解析结果 = await 平台._parse_from_qqofficial(
        原始消息,
        消息类型.GROUP_MESSAGE,
    )
    解析结果.group_id = 群号
    解析结果.session_id = 群号
    解析结果.message_id = None
    记录场景 = getattr(平台, "remember_session_scene", None)
    if callable(记录场景):
        记录场景(群号, "group")
    if _读取字段(平台, "client", 客户端) is not 客户端:
        return
    内部事件 = 平台.create_event(解析结果)
    from 功能文件.管理功能.群聊功能 import 群成员事件

    # 权限跳过保持静默，真实发送失败由发送器记录受控告警。
    await 群成员事件.发送群成员加入欢迎(
        内部事件, 成员, 被动事件ID=被动事件ID,
    )


def _移除旧群成员欢迎回调(客户端类: Any, 适配器类: Any) -> None:
    """热重载时清除旧版本注入的新人欢迎回调。"""
    for 回调名称 in ("on_group_member_add", "on_group_add_robot"):
        回调 = getattr(客户端类, 回调名称, None)
        if getattr(回调, "__module__", "") != __name__:
            continue
        try:
            delattr(客户端类, 回调名称)
        except AttributeError:
            pass
    if getattr(适配器类, "_mantou_群成员加入已安装", False):
        try:
            delattr(适配器类, "_mantou_群成员加入已安装")
        except AttributeError:
            pass
    if getattr(适配器类, "_mantou_群成员加入桥版本", 0):
        try:
            delattr(适配器类, "_mantou_群成员加入桥版本")
        except AttributeError:
            pass


def _同步新版订阅(平台: Any, 模块: Any) -> None:
    # Intents 是不可变的位掩码。仅在已启用群聊/私聊时附加群成员事件。
    意图 = 平台.intents | 模块.Intents.INTERACTION
    if 意图 & 模块.Intents.GROUP_AND_C2C_EVENT:
        意图 |= 模块.Intents.GROUP_MEMBER_EVENT
    平台.intents = 意图


async def _处理新版互动(客户端: Any, 事件: Any, 数据: str, 模块: Any, appid: str) -> None:
    if not 事件.needs_ack or not 事件.id:
        return
    场景匹配 = (
        (事件.scene == "group" and 事件.group_openid and 事件.group_member_openid)
        or (事件.scene == "c2c" and 事件.user_openid and not 事件.group_openid and not 事件.group_member_openid)
    )
    事件编号 = 事件.event_id
    if (not 场景匹配 or (事件.application_id and 事件.application_id != appid)
            or not isinstance(事件编号, str) or not 事件编号 or 事件编号.strip() != 事件编号
            or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 事件编号)):
        await 事件.ack(1)
        return
    await 事件.ack()
    if 获取QQ客户端认证AppID(客户端) == appid and 客户端.platform.client is 客户端 and not 客户端.closed:
        await _投递帮助回调(客户端, 事件, 数据, 模块)


def _安装新版事件分发(模块: Any) -> None:
    """SDK 在初始化时已绑定回调，两个传输都通过 _deliver 交付解析后的事件。"""
    客户端类 = 模块.QQOfficialClient
    适配器类 = 模块.QQOfficialPlatformAdapter
    if getattr(客户端类._deliver, "_mantou_bridge", None) is _安装新版事件分发:
        return
    原分发 = getattr(客户端类._deliver, "_mantou_original", 客户端类._deliver)
    原运行 = getattr(适配器类.run, "_mantou_original", 适配器类.run)
    额外事件 = {
        "friend_add", "friend_del", "group_member_add", "group_member_remove",
        "group_add_robot", "group_del_robot", *_群机器人变更事件,
    }

    async def 运行(self: Any, *参数: Any, **关键字: Any) -> Any:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录
        if 消息记录._消息接收入队:
            _同步新版订阅(self, 模块)
        return await 原运行(self, *参数, **关键字)

    async def 分发(self: Any, 事件: Any) -> Any:
        from 功能文件.管理功能.基础功能.消息管理 import 消息记录
        名称 = 事件.name.lower()
        appid = 获取QQ客户端认证AppID(self)
        if (not 消息记录._消息接收入队 or not appid or 事件.client is not self
                or not _是QQ官方平台(self.platform)
                or self.platform.client is not self or self.closed):
            return await 原分发(self, 事件)
        专属按钮 = False
        try:
            if 名称 == "interaction_create":
                数据 = _提取按钮数据(事件)
                专属按钮 = _是否帮助回调(数据) or _是否欢迎回调(数据)
                if 专属按钮:
                    await _处理新版互动(self, 事件, 数据, 模块, appid)
            elif 名称 in 额外事件:
                await getattr(self, "on_" + 名称)(事件)
            else:
                await 消息记录.处理新版QQ消息事件(事件, 名称, appid)
        except Exception as 异常:
            logger.warning("QQ官方事件处理失败：错误类型=%s", type(异常).__name__)
        # 专属按钮已由插件确认和投递，防止宿主二次 ACK 或再提交 ButtonInteraction。
        if not 专属按钮:
            return await 原分发(self, 事件)

    运行._mantou_original = 原运行
    分发._mantou_original = 原分发
    分发._mantou_bridge = _安装新版事件分发
    适配器类.run = 运行
    客户端类._deliver = 分发


def 安装QQ官方帮助交互(上下文: Any = None) -> bool:
    """为 QQ 官方 WebSocket 适配器补齐原生帮助交互。

    QQ 官方 `action.type=1` 通过 `INTERACTION_CREATE` 投递；AstrBot 默认适配器
    与旧版 qq-botpy 的回调需要在此转入现有插件消息流水线。
    """
    global 当前插件上下文
    if 上下文 is not None:
        当前插件上下文 = 上下文
    try:
        from astrbot.core.platform.sources.qqofficial import (
            qqofficial_platform_adapter as 适配器模块,
        )
    except Exception as 异常:
        logger.warning("QQ官方帮助回调桥加载失败：error_type=%s", type(异常).__name__)
        return False

    安装QQ官方语音Silk兼容补丁()

    适配器类 = getattr(适配器模块, "QQOfficialPlatformAdapter", None)
    新版客户端类 = getattr(适配器模块, "QQOfficialClient", None)
    客户端类 = 新版客户端类 or getattr(适配器模块, "botClient", None)
    if 适配器类 is None or 客户端类 is None:
        logger.warning("QQ官方帮助回调桥加载失败：适配器类或客户端类不存在")
        return False

    _安装好友事件回调(客户端类)
    _安装群机器人变更回调(客户端类)
    # ConnectionState 构造时会复制 parse_* 方法，已有连接另在平台同步时补齐。
    if 新版客户端类 is None:
        _注册群成员加入解析器(适配器模块)
    else:
        _安装新版事件分发(适配器模块)
    _移除旧群成员欢迎回调(客户端类, 适配器类)
    # 旧版只记录是否安装，热更新时需替换仍会打印翻页日志的回调。
    if 新版客户端类 is None and getattr(适配器类, "_mantou_帮助互动桥版本", 0) != 帮助互动桥版本:
        from 功能文件.管理功能.基础功能.基础指令 import 帮助功能

        原互动回调 = getattr(客户端类, "on_interaction_create", None)

        async def 新互动回调(self: Any, 交互: Any) -> Any:
            数据 = _提取按钮数据(交互)
            if not (_是否帮助回调(数据) or _是否欢迎回调(数据)):
                if callable(原互动回调):
                    结果 = 原互动回调(self, 交互)
                    if inspect.isawaitable(结果):
                        return await 结果
                    return 结果
                return None

            await _回应交互(self, 交互, 0)
            try:
                await _投递帮助回调(self, 交互, 数据, 适配器模块)
                if 数据 not in 帮助功能.静默翻页回调数据:
                    logger.info(f"QQ官方互动回调已投递：data={数据}")
            except Exception as 异常:
                logger.warning("QQ官方互动回调投递失败：error_type=%s", type(异常).__name__)
            return None

        客户端类.on_interaction_create = 新互动回调
        适配器类._mantou_帮助互动已安装 = True
        适配器类._mantou_帮助互动桥版本 = 帮助互动桥版本
        logger.info("QQ官方帮助回调桥已安装：已订阅 INTERACTION 事件")

    if getattr(适配器类, "_mantou_群成员加入桥版本", 0) != 群成员加入桥版本:
        原成员加入回调 = getattr(客户端类, "on_group_member_add", None)
        原机器人入群回调 = getattr(客户端类, "on_group_add_robot", None)
        原机器人退群回调 = getattr(客户端类, "on_group_del_robot", None)
        if getattr(原成员加入回调, "__module__", "") == __name__:
            原成员加入回调 = None
        if getattr(原机器人入群回调, "__module__", "") == __name__:
            原机器人入群回调 = None
        if getattr(原机器人退群回调, "__module__", "") == __name__:
            原机器人退群回调 = None

        async def 新成员加入回调(self: Any, 原始事件: Any) -> Any:
            try:
                await _同步群成员人数变化(self, 原始事件, "group_member_add", 1)
            except Exception as 异常:
                logger.warning(
                    "QQ官方群人数事件处理失败：event=group_member_add, error_type=%s",
                    type(异常).__name__,
                )
            try:
                await _投递群成员加入事件(self, 原始事件, 适配器模块)
            except Exception as 异常:
                logger.warning(
                    "QQ官方群成员加入事件投递失败：error_type=%s",
                    type(异常).__name__,
                )
            if callable(原成员加入回调):
                结果 = 原成员加入回调(self, 原始事件)
                if inspect.isawaitable(结果):
                    return await 结果
                return 结果
            return None

        async def 新机器人入群回调(self: Any, 原始事件: Any) -> Any:
            try:
                from 功能文件.管理功能.基础功能.消息管理 import 消息记录

                事件数据 = _提取群成员加入数据(原始事件)
                群号 = str(事件数据.get("group_openid") or "").strip()
                if 群号:
                    appid = 获取QQ客户端认证AppID(self) or 消息记录._平台实例appid(self)
                    消息记录.标记群机器人已加入(群号, appid)
                await _投递群成员加入事件(
                    self, 原始事件, 适配器模块, 事件类型="GROUP_ADD_ROBOT",
                )
            except Exception as 异常:
                logger.warning(
                    "QQ官方机器人入群欢迎投递失败：error_type=%s",
                    type(异常).__name__,
                )
            if callable(原机器人入群回调):
                结果 = 原机器人入群回调(self, 原始事件)
                if inspect.isawaitable(结果):
                    return await 结果
                return 结果
            return None

        原成员退出回调 = getattr(客户端类, "on_group_member_remove", None)
        if getattr(原成员退出回调, "__module__", "") == __name__:
            原成员退出回调 = None

        async def 新成员退出回调(self: Any, 原始事件: Any) -> Any:
            try:
                await _同步群成员人数变化(self, 原始事件, "group_member_remove", -1)
            except Exception as 异常:
                logger.warning(
                    "QQ官方群人数事件处理失败：event=group_member_remove, error_type=%s",
                    type(异常).__name__,
                )
            if callable(原成员退出回调):
                结果 = 原成员退出回调(self, 原始事件)
                if inspect.isawaitable(结果):
                    return await 结果
                return 结果
            return None

        async def 新机器人退群回调(self: Any, 原始事件: Any) -> Any:
            try:
                from 功能文件.管理功能.基础功能.消息管理 import 消息记录

                事件数据 = _提取群成员加入数据(原始事件)
                群标识 = 事件数据.get("group_openid")
                群号 = 群标识.strip() if isinstance(群标识, str) else ""
                appid = 消息记录._平台实例appid(self)
                消息记录.标记群机器人已移除(群号, appid, 原始事件=原始事件)
            except Exception as 异常:
                logger.warning(
                    "QQ官方群机器人退出状态记录失败：error_type=%s",
                    type(异常).__name__,
                )
            if callable(原机器人退群回调):
                结果 = 原机器人退群回调(self, 原始事件)
                if inspect.isawaitable(结果):
                    return await 结果
                return 结果
            return None

        客户端类.on_group_member_add = 新成员加入回调
        客户端类.on_group_member_remove = 新成员退出回调
        客户端类.on_group_add_robot = 新机器人入群回调
        客户端类.on_group_del_robot = 新机器人退群回调
        适配器类._mantou_群成员加入已安装 = True
        适配器类._mantou_群成员加入桥版本 = 群成员加入桥版本

    已启用帮助数量 = 0
    已启用成员加入数量 = 0
    找到官方适配器 = False
    for 平台实例 in _获取平台实例列表(上下文):
        try:
            if not _是QQ官方平台(平台实例):
                continue
            找到官方适配器 = True
            if 新版客户端类 is not None:
                _同步新版订阅(平台实例, 适配器模块)
                已启用帮助数量 += 1
                已启用成员加入数量 += int(bool(平台实例.intents & 群成员事件意图位))
                continue
            if _开启互动事件(平台实例):
                已启用帮助数量 += 1
            if _开启群成员加入事件(平台实例, 适配器模块):
                已启用成员加入数量 += 1
        except Exception as 异常:
            logger.warning(
                "QQ官方帮助桥诊断：stage=platform_sync, success=False, error_type=%s",
                type(异常).__name__,
            )
            continue
    global 平台同步已完成
    平台同步已完成 = 找到官方适配器
    if 上下文 is not None and not 找到官方适配器:
        logger.warning("QQ官方帮助桥诊断：stage=platform_sync, qq_official_found=False")
    if 已启用帮助数量 or 已启用成员加入数量:
        logger.info(
            "QQ官方群事件桥已同步运行中适配器："
            f"interaction={已启用帮助数量}, "
            f"group_member_events={已启用成员加入数量}",
        )
    if 上下文 is not None and not 找到官方适配器:
        _安排平台加载后同步(上下文)
    return True


async def _等待QQ官方平台加载(上下文: Any) -> None:
    """兼容未触发 OnPlatformLoadedEvent 的运行时，等待官方平台实例出现后同步帮助桥。"""
    try:
        for _ in range(360):
            if 平台同步已完成:
                return
            if _已加载QQ官方平台(上下文):
                logger.info(
                    "QQ官方帮助桥诊断：stage=platform_poll, qq_official_found=True",
                )
                安装QQ官方帮助交互(上下文)
                return
            await asyncio.sleep(0.5)
        logger.debug(
            "QQ官方帮助桥诊断：stage=platform_poll, qq_official_found=False",
        )
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        logger.warning(
            "QQ官方帮助桥诊断：stage=platform_poll, success=False, error_type=%s",
            type(异常).__name__,
        )


def _安排平台加载后同步(上下文: Any) -> None:
    global 平台同步任务
    if 平台同步已完成 or 上下文 is None:
        return
    if 平台同步任务 is not None and not 平台同步任务.done():
        return
    try:
        事件循环 = asyncio.get_running_loop()
    except RuntimeError:
        平台同步任务 = None
        return
    平台同步任务 = 事件循环.create_task(_等待QQ官方平台加载(上下文))


async def QQ官方平台加载后同步(上下文: Any) -> None:
    """由插件主模块接收平台生命周期事件，避免子模块 handler 无法归属插件。"""
    logger.info("QQ官方帮助桥诊断：stage=platform_loaded_hook, begin=True")
    安装QQ官方帮助交互(上下文)
