# -*- coding: utf-8 -*-
"""消息记录 MySQL 持久化层。

- 消息记录写入 mantou_message_records 表；用户昵称写入 mantou_message_user_profiles 表。
- 群资料按 AppID/群号写入 mantou_group_infos_v2 表，启动时恢复；旧表保留只读兼容。
- 置顶/备注/昵称等元数据写入现有 mantou_runtime_state 表（namespace 隔离）。
- 依赖插件 database_settings 配置；未配置时接口直接返回默认值/空，
  不尝试连接数据库、不刷告警（与运行状态数据库一致）。
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import threading
import unicodedata
from collections import OrderedDict
from collections.abc import Callable, Mapping
from typing import Any

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)

from 功能文件.管理功能.基础功能.消息管理.消息工具 import (
    是本地系统消息, 本地系统消息来源, 本地系统消息编号前缀,
)

消息记录表名 = "mantou_message_records"
会话索引表名 = "mantou_message_conversations_v2"
会话索引状态表名 = "mantou_message_conversation_state"
群信息表名 = "mantou_group_infos_v2"
旧群信息表名 = "mantou_group_infos"
用户资料表名 = "mantou_message_user_profiles"
群成员映射表名 = "mantou_message_member_links"
元数据命名空间 = "message_panel_meta"
群成员状态命名空间 = "qq_group_member_status"
会话索引就绪键 = "conversation_summary_v2"
群成员映射回填键 = "group_member_links_v1"
统一用户资料回填键 = "user_profile_union_openid_v1"
历史昵称资料回填键 = "user_profile_names_v2"
历史完整引用索引回填键 = "message_reference_indexes_v2"

_消息写入SQL = (
    f"INSERT INTO `{消息记录表名}` "
    "(会话标识, 消息类型, appid, message_id, user_id, nickname, content, "
    "timestamp, ts, is_self, source, recalled, media, reference_id, refidx, avatar, raw_message, member_role, msg_seq, history_origin, history_order) "
    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
)
# 已归档对象不随消息快照回退；数据库中的直链缓存可能比排队快照更新。
# 仅合并现有归档对象，传入媒体中的其它字段和首次新增归档索引仍正常写入。
_已有媒体SQL = "IF(JSON_VALID(media), media, '{}')"
# 会话摘要只投影两个有界类型字段，保持列顺序，不读取 URL 或归档 JSON。
_聊天摘要媒体SQL = (
    f"JSON_OBJECT('type', LEFT(JSON_UNQUOTE(JSON_EXTRACT({_已有媒体SQL}, '$.type')), 16), "
    f"'items', JSON_ARRAY(JSON_OBJECT('type', LEFT(JSON_UNQUOTE(JSON_EXTRACT({_已有媒体SQL}, '$.items[0].type')), 16))))"
)
_归档保留SQL = ", ".join(
    "CASE WHEN JSON_TYPE(JSON_EXTRACT("
    + _已有媒体SQL
    + f", '$.{字段}'))='OBJECT' THEN JSON_OBJECT('{字段}', JSON_EXTRACT("
    + _已有媒体SQL
    + f", '$.{字段}')) ELSE JSON_OBJECT() END"
    for 字段 in ("_lanzou_archives", "_lanzou_archive", "_quark_archives", "_imgbed_archives")
)
_消息更新SQL = (
    f"UPDATE `{消息记录表名}` SET 消息类型=%s, appid=%s, user_id=%s, nickname=%s, content=%s, "
    "timestamp=%s, ts=%s, is_self=%s, source=%s, recalled=%s, "
    f"media=JSON_MERGE_PATCH(%s, {_归档保留SQL}), "
    "reference_id=CASE WHEN CHAR_LENGTH(%s)=128 AND CHAR_LENGTH(reference_id)>128 "
    "AND BINARY LEFT(reference_id,128)=BINARY %s THEN reference_id "
    "ELSE COALESCE(NULLIF(%s,''),reference_id) END, "
    "refidx=CASE WHEN CHAR_LENGTH(%s)=128 AND CHAR_LENGTH(refidx)>128 "
    "AND BINARY LEFT(refidx,128)=BINARY %s THEN refidx "
    "ELSE COALESCE(NULLIF(%s,''),refidx) END, "
    "avatar=%s, raw_message=%s, member_role=%s, msg_seq=%s "
    "WHERE 会话标识=%s AND 消息类型=%s AND appid=%s AND message_id=%s"
)
_消息查重分块大小 = 200


def _历史引用字符串SQL(路径: str, 上限: int) -> str:
    """引用快照只投影有界字符串，不把对象或附件地址转成展示文本。"""
    值 = f"JSON_EXTRACT(raw_message, '{路径}')"
    return (
        f"CASE WHEN JSON_TYPE({值})='STRING' "
        f"THEN LEFT(JSON_UNQUOTE({值}), {上限}) ELSE '' END"
    )


def _历史引用标识SQL(路径: str) -> str:
    """身份必须完整；超出支持长度时忽略，不把截断前缀当成真实索引。"""
    值 = f"JSON_EXTRACT(raw_message, '{路径}')"
    文本 = f"JSON_UNQUOTE({值})"
    return (
        f"CASE WHEN JSON_TYPE({值})='STRING' AND CHAR_LENGTH({文本}) BETWEEN 1 AND 512 "
        f"THEN {文本} ELSE '' END"
    )


def _历史引用场景SQL(包装: str) -> str:
    """仅提取前 32 项里的 ref_msg_idx 参数，拒绝嵌套值，不返回其它扩展。"""
    扩展 = f"JSON_EXTRACT(raw_message, '{包装}.message_scene.ext')"
    # CHAR(37) 避免把 LIKE 通配符与驱动的参数占位符混在一起。
    路径 = f"JSON_UNQUOTE(JSON_SEARCH({扩展}, 'one', CONCAT('ref!_msg!_idx=', CHAR(37)), '!', '$'))"
    索引 = f"CAST(SUBSTRING_INDEX(SUBSTRING_INDEX({路径}, '[', -1), ']', 1) AS UNSIGNED)"
    位置有效 = (
        f"(JSON_TYPE({扩展})='STRING' AND BINARY {路径}=BINARY '$') OR "
        f"(JSON_TYPE({扩展})='ARRAY' AND {索引}<32 "
        f"AND BINARY {路径}=BINARY CONCAT('$[', {索引}, ']'))"
    )
    文本 = f"JSON_UNQUOTE(JSON_EXTRACT({扩展}, {路径}))"
    参数 = f"SUBSTRING_INDEX({文本}, '&', 1)"
    return (
        f"CASE WHEN ({位置有效}) AND BINARY LEFT({文本}, 12)=BINARY 'ref_msg_idx=' "
        f"AND CHAR_LENGTH({参数}) BETWEEN 13 AND 524 THEN {参数} ELSE '' END"
    )


def _生成历史引用快照SQL() -> str:
    """先于原文截断提取首项引用；没有元素键的普通消息跳过 JSON 解析。"""
    分支: list[str] = []
    for 包装 in ("$", "$.raw_data", "$.raw_data.d", "$.d", "$.data", "$.payload", "$.message"):
        元素 = f"{包装}.msg_elements[0]"
        是引用 = (
            f"JSON_UNQUOTE(JSON_EXTRACT(raw_message, '{包装}.message_type'))='103' "
            f"OR JSON_UNQUOTE(JSON_EXTRACT(raw_message, '{元素}.message_type'))='103' "
            f"OR (JSON_TYPE(JSON_EXTRACT(raw_message, '{包装}.message_reference.message_id'))='STRING' "
            f"AND JSON_UNQUOTE(JSON_EXTRACT(raw_message, '{包装}.message_reference.message_id'))<>'')"
        )
        作者字段 = ", ".join(
            f"'{字段}', {_历史引用字符串SQL(f'{元素}.author.{字段}', 上限)}"
            for 字段, 上限 in (
                ("id", 128), ("member_openid", 128), ("user_openid", 128),
                ("username", 255), ("nickname", 255),
            )
        )
        附件路径 = f"{元素}.attachments[0]"
        附件字段 = ", ".join(
            f"'{字段}', {_历史引用字符串SQL(f'{附件路径}.{字段}', 上限)}"
            for 字段, 上限 in (("content_type", 80), ("type", 80), ("filename", 255))
        )
        # 摘要只需首项附件类型；场景仅白名单提取引用参数，不投影鉴权字段。
        附件 = (
            f"CASE WHEN JSON_TYPE(JSON_EXTRACT(raw_message, '{附件路径}'))='OBJECT' "
            f"THEN JSON_ARRAY(JSON_OBJECT({附件字段})) ELSE JSON_ARRAY() END"
        )
        快照 = (
            "JSON_OBJECT('message_type', 103, 'message_reference', JSON_OBJECT("
            f"'message_id', {_历史引用标识SQL(f'{包装}.message_reference.message_id')}), "
            f"'message_scene', JSON_OBJECT('ext', JSON_ARRAY({_历史引用场景SQL(包装)})), "
            "'msg_elements', JSON_ARRAY(JSON_OBJECT("
            f"'message_type', 103, 'msg_idx', {_历史引用标识SQL(f'{元素}.msg_idx')}, "
            f"'content', {_历史引用字符串SQL(f'{元素}.content', 4096)}, "
            f"'author', JSON_OBJECT({作者字段}), 'attachments', {附件})))"
        )
        分支.append(
            f"WHEN JSON_TYPE(JSON_EXTRACT(raw_message, '{元素}'))='OBJECT' "
            f"AND ({是引用}) THEN {快照}"
        )
    return (
        "CASE WHEN LOCATE('\"msg_elements\"', raw_message)=0 THEN NULL "
        f"WHEN JSON_VALID(raw_message) THEN CASE {' '.join(分支)} ELSE NULL END ELSE NULL END"
    )


_历史引用快照SQL = _生成历史引用快照SQL()


def _生成历史作者机器人SQL() -> str:
    """原文截断前只投影当前作者的布尔标记，不进入引用或提及列表。"""
    分支: list[str] = []
    for 包装 in ("$", "$.raw_data", "$.raw_data.d", "$.d", "$.data", "$.payload", "$.message"):
        值 = f"JSON_EXTRACT(raw_message, '{包装}.author.bot')"
        分支.append(
            f"WHEN JSON_TYPE({值})='BOOLEAN' "
            f"THEN CASE WHEN JSON_UNQUOTE({值})='true' THEN 1 ELSE 0 END"
        )
    return (
        "CASE WHEN LOCATE('\"bot\"', raw_message)=0 THEN NULL "
        f"WHEN JSON_VALID(raw_message) THEN CASE {' '.join(分支)} ELSE NULL END ELSE NULL END"
    )


_历史作者机器人SQL = _生成历史作者机器人SQL()


def _生成历史作者昵称SQL() -> str:
    """私聊原文截断前投影当前作者昵称，保留明确空白而不读取引用作者。"""
    def 字符串(路径: str, *, 限长: bool = False) -> str:
        值 = f"JSON_EXTRACT(raw_message, '{路径}')"
        文本 = f"JSON_UNQUOTE({值})"
        返回 = f"LEFT({文本}, 255)" if 限长 else 文本
        return f"CASE WHEN JSON_TYPE({值})='STRING' AND CHAR_LENGTH({文本})>0 THEN {返回} END"

    分支: list[str] = []
    for 包装 in ("$", "$.raw_data", "$.raw_data.d", "$.d", "$.data", "$.payload", "$.message"):
        作者 = f"{包装}.author"
        # author 的明确用户 ID 与消息行冲突时，不把其姓名带到另一位私聊联系人。
        # 外层只核对 user 字段；顶层 id 是消息 ID，不参与用户判断。
        身份条件 = []
        for 路径 in (f"{作者}.user_openid", f"{作者}.id", f"{包装}.user_openid", f"{包装}.user_id"):
            标识 = 字符串(路径)
            身份条件.append(f"({标识} IS NULL OR BINARY {标识}=BINARY user_id)")
        值 = f"JSON_EXTRACT(raw_message, '{作者}.username')"
        文本 = f"JSON_UNQUOTE({值})"
        别名 = ', '.join(字符串(f"{作者}.{字段}", 限长=True) for 字段 in ("nickname", "user_name", "nick", "name"))
        # 非空 username（包括 DEL 等不可见值）权威；仅缺失/null/空串才读作者别名。
        昵称 = (
            f"CASE WHEN {值} IS NULL OR JSON_TYPE({值})='NULL' "
            f"OR (JSON_TYPE({值})='STRING' AND CHAR_LENGTH({文本})=0) "
            f"THEN COALESCE({别名}) ELSE {字符串(f'{作者}.username', 限长=True)} END"
        )
        分支.append(
            f"CASE WHEN JSON_TYPE(JSON_EXTRACT(raw_message, '{作者}'))='OBJECT' "
            f"AND {' AND '.join(身份条件)} THEN {昵称} END"
        )
    return (
        "CASE WHEN 消息类型<>'user' OR is_self<>0 OR LOCATE('\"author\"', raw_message)=0 THEN NULL "
        f"WHEN JSON_VALID(raw_message) THEN COALESCE({', '.join(分支)}) ELSE NULL END"
    )


_历史作者昵称SQL = _生成历史作者昵称SQL()

# 常见消息的原文完整落在预览内，可直接在本地读取作者。
# 避免每一次翻页都向 MySQL 发送重复的多层 JSON 投影（约 64 KiB）。
_历史正文列 = (
    "id, 会话标识, 消息类型, appid, message_id, user_id, nickname, content, "
    "timestamp, ts, is_self, source, recalled, media, reference_id, refidx, "
    "avatar, LEFT(raw_message, 4096) AS raw_message, member_role, msg_seq, "
)
_摘要正文列 = (
    "id, 会话标识, 消息类型, appid, message_id, user_id, nickname, LEFT(content,1024) AS content, "
    f"timestamp, ts, is_self, source, recalled, {_聊天摘要媒体SQL} AS media, reference_id, refidx, avatar, "
    "CASE WHEN CHAR_LENGTH(raw_message)<=2560 THEN raw_message "
    "ELSE CONCAT(LEFT(raw_message,2048),RIGHT(raw_message,512)) END AS raw_message, member_role, msg_seq, "
)
_原文内作者列 = "NULL AS reference_payload,NULL AS author_is_bot,history_origin,history_order,NULL AS author_nickname"
_长原文作者列 = (
    f"{_历史作者机器人SQL} AS author_is_bot, history_origin, history_order, "
    f"{_历史作者昵称SQL} AS author_nickname"
)
_历史查询字段SQL = _历史正文列 + f"{_历史引用快照SQL} AS reference_payload, " + _长原文作者列


def _短原文作者(原文: str, 用户: str, 读昵称: bool) -> tuple[bool | None, str | None]:
    """与长原文投影同序，只读取当前作者；空白 username 不回退至旧别名。"""
    if '"author"' not in 原文 or (not 读昵称 and '"bot"' not in 原文):
        return None, None
    try:
        根 = json.loads(原文)
    except (ValueError, RecursionError):
        return None, None
    if not isinstance(根, dict):
        return None, None
    原始 = 根.get("raw_data")
    机器人 = 昵称 = None
    for 当前 in (根, 原始, 原始.get("d") if isinstance(原始, dict) else None,
               根.get("d"), 根.get("data"), 根.get("payload"), 根.get("message")):
        if not isinstance(当前, dict) or not isinstance(作者 := 当前.get("author"), dict):
            continue
        if 机器人 is None and isinstance(作者.get("bot"), bool):
            机器人 = 作者["bot"]
        if not 读昵称 or 昵称 is not None:
            continue
        if any(isinstance(值, str) and 值 and 值 != 用户 for 值 in (
            作者.get("user_openid"), 作者.get("id"), 当前.get("user_openid"), 当前.get("user_id"),
        )):
            continue
        值 = 作者.get("username")
        if 值 is None or 值 == "":
            值 = next((作者.get(键) for 键 in ("nickname", "user_name", "nick", "name")
                      if isinstance(作者.get(键), str) and 作者[键]), None)
        if isinstance(值, str) and 值:
            昵称 = 值[:255]
    return 机器人, 昵称


def _读取历史投影(游标: Any, 来源: str, 参数: tuple[Any, ...], *, 引用目标: bool = False) -> list[dict[str, Any]]:
    """完整短消息走轻量查询。含引用或可能被截断时，整页使用原有的白名单投影。"""
    def 读取(列: str) -> list[Any]:
        if 引用目标:
            列 = 列.replace("recalled, media, reference_id", f"recalled, {_聊天摘要媒体SQL} AS media, reference_id")
        游标.execute(f"SELECT {列} {来源}", 参数)
        return 游标.fetchall() or []

    行列表 = 读取(_历史正文列 + _原文内作者列)
    for 行 in 行列表:
        原文 = str(_行字段(行, 17, "raw_message") or "")
        if len(原文) >= 4096 or '"msg_elements"' in 原文:
            # 复用同一组作用域、锚点和 LIMIT，绝不拼接两个时间点的数据。
            return [_行转记录(项) for 项 in 读取(_历史查询字段SQL)]
    return [_行转记录(行, 短原文=True) for 行 in 行列表]


# 各 VARCHAR 列的最大字符数，写入前按列宽截断，避免 DataError (1406 Data too long)
_列最大长度: dict[str, int] = {
    "会话标识": 128,
    "消息类型": 16,
    "appid": 64,
    "message_id": 512,
    "user_id": 128,
    "nickname": 255,
    "timestamp": 32,
    "source": 32,
    "reference_id": 512,
    "refidx": 512,
    "avatar": 1024,
    "member_role": 16,
    "msg_seq": 64,
}

_数据库配置引用: dict[str, Any] = globals().get("_数据库配置引用", {})
_数据库线程配置 = globals().get("_数据库线程配置") or threading.local()
_消息表结构版本 = 8
_已初始化消息结构: set[str] = globals().get("_已初始化消息结构", set())
_消息结构初始化锁 = globals().get("_消息结构初始化锁") or threading.RLock()
_历史清理边界: dict[tuple[str, str, str, str], dict[str, Any]] = globals().get("_历史清理边界") or {}
_历史清理写锁 = globals().get("_历史清理写锁") or threading.RLock()


def _运行状态表名() -> str:
    """返回与运行状态数据库相同的表名，避免消息面板读写另一张表。"""
    try:
        from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

        配置 = 运行状态数据库.获取数据库配置(_读取插件配置())
        表名 = str(配置.get("runtime_state_table") or 运行状态数据库.运行状态数据库表名).strip()
    except Exception:
        表名 = "mantou_runtime_state"
    # 表名不能使用参数占位符，只接受数据库标识符，防止配置值破坏 SQL。
    if not re.fullmatch(r"[A-Za-z0-9_]+", 表名):
        return "mantou_runtime_state"
    return 表名


def _行字段(行: Any, 索引: int, *字段名: str, 默认值: Any = None) -> Any:
    """兼容 PyMySQL 元组游标和 DictCursor，避免字典行按数字索引触发 TypeError。"""
    if isinstance(行, Mapping):
        for 字段 in 字段名:
            if 字段 in 行:
                return 行.get(字段)
        return 默认值
    try:
        return 行[索引] if 索引 < len(行) else 默认值
    except (IndexError, KeyError, TypeError):
        return 默认值


def _原始消息统一用户标识表达式(别名: str) -> str:
    路径列表 = (
        "$.author.union_openid",
        "$.union_openid",
        "$.member.union_openid",
        "$.data.union_openid",
        "$.data.author.union_openid",
        "$.d.union_openid",
        "$.d.author.union_openid",
        "$.raw_data.union_openid",
        "$.raw_data.author.union_openid",
    )
    候选项 = ",".join(
        "NULLIF(NULLIF(JSON_UNQUOTE(JSON_EXTRACT(" + f"{别名}.raw_message, '{路径}'" + ")),''),'null')"
        for 路径 in 路径列表
    )
    return (
        f"CASE WHEN JSON_VALID({别名}.raw_message) "
        f"THEN COALESCE({候选项},'') ELSE '' END"
    )


def _有效用户昵称SQL(表达式: str, 用户字段: str) -> str:
    """先验证各候选再选择，避免占位名或控制字符遮住后续真实昵称。"""
    空白规则 = getattr(_有效用户昵称SQL, "_纯不可见规则", "")
    if not 空白规则:
        # MySQL 5.7 的正则按字节工作；逐字符完整 UTF-8 备选项不使用多字节范围。
        # ASCII/C1 控制字符由下方 cntrl 排除，此处保持与消息层的 Unicode 空白规则一致。
        # 基本平面外仅这些区段含 Cf，Zs/Zl/Zp 均在基本平面。再由当前 Python
        # 的 Unicode 数据核验，避免第一次点开含进退群事件的会话遍历 111 万个码点。
        空白字符 = (
            chr(码点) for 区段 in (
                range(0x10000), range(0x11000, 0x13500),
                range(0x1BCA0, 0x1D180), range(0xE0000, 0xE0080),
            ) for 码点 in 区段
            if unicodedata.category(chr(码点)) in {"Cf", "Zs", "Zl", "Zp"}
            or (chr(码点).isspace() and unicodedata.category(chr(码点)) != "Cc")
        )
        正则 = "^(" + "|".join(空白字符) + ")+$"
        空白规则 = "CONVERT(0x" + 正则.encode("utf-8").hex() + " USING utf8mb4)"
        _有效用户昵称SQL._纯不可见规则 = 空白规则
    昵称 = f"TRIM({表达式})"
    return (
        f"CASE WHEN {昵称}<>'' AND {昵称}<>'null' "
        f"AND {昵称}<>COALESCE({用户字段},'') "
        f"AND {昵称}<>CONCAT('用户',RIGHT(COALESCE({用户字段},''),6)) "
        f"AND {昵称} NOT IN ('成员','新成员','未知','未知用户','机器人','我') "
        f"AND {表达式} NOT REGEXP '[[:cntrl:]]' "
        f"AND {表达式} NOT REGEXP {空白规则} THEN {昵称} END"
    )


def _原始消息昵称表达式(别名: str, 用户字段: str) -> str:
    路径列表 = (
        "$.author.username",
        "$.author.member_name",
        "$.author.nickname",
        "$.author.user_name",
        "$.author.name",
        "$.member.username",
        "$.member.nick",
        "$.member.nickname",
        "$.member.member_name",
        "$.username",
        "$.member_name",
        "$.nickname",
        "$.data.author.username",
        "$.data.author.member_name",
        "$.data.author.nickname",
        "$.d.author.username",
        "$.d.author.member_name",
        "$.d.author.nickname",
        "$.raw_data.author.username",
        "$.raw_data.author.member_name",
        "$.raw_data.author.nickname",
    )
    原始候选 = ",".join(
        _有效用户昵称SQL(
            f"JSON_UNQUOTE(JSON_EXTRACT({别名}.raw_message, '{路径}'))", 用户字段
        ) for 路径 in 路径列表
    )
    保存昵称 = _有效用户昵称SQL(f"{别名}.nickname", 用户字段)
    # 跨群资料回查只能复用通用昵称。若行里的展示昵称来自群内称呼，改读作者通用资料。
    群昵称路径 = tuple(f"{包装}.author.member_nickname" for 包装 in ("$", "$.data", "$.d", "$.raw_data"))
    群昵称值 = ",".join(f"NULLIF(TRIM(JSON_UNQUOTE(JSON_EXTRACT({别名}.raw_message, '{路径}'))),'null')" for 路径 in 群昵称路径)
    可复用昵称 = f"CASE WHEN {别名}.nickname IN ({群昵称值}) THEN NULL ELSE {保存昵称} END"
    return (
        f"CASE WHEN JSON_VALID({别名}.raw_message) THEN "
        f"COALESCE({可复用昵称},{原始候选},'') "
        f"ELSE COALESCE({保存昵称},'') END"
    )


def _MySQL错误摘要(异常: Exception) -> str:
    """生成不包含连接配置的 MySQL 诊断信息。"""
    参数 = getattr(异常, "args", ())
    错误码 = getattr(异常, "errno", None)
    if 错误码 is None and 参数 and isinstance(参数[0], int):
        错误码 = 参数[0]
    SQL状态 = getattr(异常, "sqlstate", None) or getattr(异常, "sql_state", None)
    详情值 = getattr(异常, "msg", None)
    if not 详情值 and len(参数) > 1:
        详情值 = 参数[1]
    if not 详情值:
        详情值 = str(异常)
    详情 = re.sub(r"\s+", " ", str(详情值)).strip()
    详情 = re.sub(
        r"(?i)\b(password|passwd|token|cookie|secret|key)\b\s*([=:])\s*[^\s,;]+",
        r"\1\2<redacted>",
        详情,
    )
    详情 = re.sub(r"(?<![\w])(?:\d{1,3}\.){3}\d{1,3}(?!\w)", "<ip>", 详情)
    详情 = re.sub(r"https?://\S+", "<url>", 详情)
    return (
        f"错误码={错误码 if 错误码 is not None else 'none'}, "
        f"SQLSTATE={SQL状态 or 'none'}, 错误详情={详情[:240] or 'none'}"
    )


def 设置数据库配置(配置: Any) -> None:
    """注入插件配置引用，用于读取 MySQL 连接信息。"""
    _数据库配置引用["配置"] = 配置


def _读取插件配置() -> Any:
    return getattr(_数据库线程配置, "配置", _数据库配置引用.get("配置"))


def _MySQL可用() -> bool:
    try:
        from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

        return 运行状态数据库.已配置运行状态数据库(_读取插件配置())
    except Exception:
        return False


def _打开连接(*, 批次读取: bool = False) -> Any | None:
    """打开 MySQL 连接；失败返回 None。"""
    try:
        from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

        if not 运行状态数据库.已配置运行状态数据库(_读取插件配置()):
            return None
        配置 = 运行状态数据库.获取数据库配置(_读取插件配置())
        if 批次读取:
            借用 = 运行状态数据库.取得消息查询连接(配置)
            if 借用 is not None:
                return 借用
        return 运行状态数据库.打开数据库连接(配置)
    except Exception as exc:
        logger.warning("消息记录 MySQL 连接失败：错误类型=%s", type(exc).__name__)
        if getattr(_数据库线程配置, "严格读取", False):
            raise
        return None


def _关闭连接(连接: Any | None) -> None:
    if 连接 is None:
        return
    try:
        from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

        if not 运行状态数据库.批次持有连接(连接):
            连接.close()
    except Exception:
        pass


def 获取数据库配置快照(配置: Any) -> dict[str, Any]:
    """只固定数据库字段，避免复制 AstrBotConfig 附带的线程锁等对象。"""
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

    数据 = 运行状态数据库.获取数据库配置(配置)
    return {"database_settings": {
        "database_host": 数据["host"], "database_port": 数据["port"],
        "database_user": 数据["user"], "database_password": 数据["password"],
        "database_name": 数据["database"],
        "database_ssl_mode": 数据.get("ssl_mode", "preferred"),
        "database_ssl_ca": 数据.get("ssl_ca", ""),
        "database_connect_timeout": 数据.get("connect_timeout", 10),
    }}


def 获取数据库初始化键(配置: Any = None) -> str:
    """结构版本和完整连接配置共同决定缓存键，敏感值不直接存入键。"""
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

    数据库配置 = 运行状态数据库.获取数据库配置(
        配置 if 配置 is not None else _读取插件配置()
    )
    编码 = json.dumps([_消息表结构版本, 数据库配置], sort_keys=True,
                    ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(编码).hexdigest()


def 初始化数据库() -> bool:
    """每种配置/结构版本仅检查一次；失败不缓存，并串行处理并发启动。"""
    if not _MySQL可用():
        return False
    键 = 获取数据库初始化键()
    with _消息结构初始化锁:
        if 键 in _已初始化消息结构:
            return True
        if not _初始化数据库结构():
            return False
        _已初始化消息结构.add(键)
        return True


def _兼容旧群资料(游标: Any) -> None:
    """只补新表缺失的明确账号资料，保留旧表且不覆盖已有作用域。"""
    游标.execute(
        "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s",
        (旧群信息表名,),
    )
    旧列 = {str(_行字段(行, 0, "COLUMN_NAME", 默认值="")) for 行 in 游标.fetchall()}
    if not {"group_openid", "appid"}.issubset(旧列):
        return
    字段默认值 = (
        ("group_openid", "''"), ("appid", "''"), ("group_name", "''"),
        ("group_finger_memo", "''"), ("group_class_text", "''"),
        ("group_tags", "'[]'"), ("member_num", "0"), ("is_admin", "0"), ("updated_at", "0"),
    )
    字段 = ",".join(f"`{列}`" for 列, _ in 字段默认值)
    来源 = ",".join(
        f"COALESCE(`{列}`, {默认值})" if 列 in 旧列 else 默认值
        for 列, 默认值 in 字段默认值
    )
    游标.execute(
        f"INSERT IGNORE INTO `{群信息表名}` ({字段}) SELECT {来源} FROM `{旧群信息表名}` "
        "WHERE appid REGEXP '^[0-9]{4,32}$' AND group_openid<>'' "
        "AND CHAR_LENGTH(group_openid)<=128"
    )


def _确保历史身份索引(游标: Any) -> None:
    """为稳定历史身份补非唯一索引；重复历史仍由归档查询拒绝。"""
    游标.execute(
        "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
        (消息记录表名, "idx_msg_records_history_identity"),
    )
    if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
        游标.execute(
            f"ALTER TABLE `{消息记录表名}` ADD KEY idx_msg_records_history_identity "
            "(history_origin, history_order)"
        )


def _初始化数据库结构() -> bool:
    """建消息记录、群资料与元数据表；返回是否成功。"""
    if not _MySQL可用():
        return False
    连接 = _打开连接()
    if 连接 is None:
        return False
    状态表名 = _运行状态表名()
    初始化阶段 = "建消息记录表"
    try:
        with 连接.cursor() as 游标:
            初始化阶段 = "建消息记录表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{消息记录表名}` (
                    id BIGINT NOT NULL AUTO_INCREMENT,
                    会话标识 VARCHAR(128) NOT NULL,
                    消息类型 VARCHAR(16) DEFAULT 'group',
                    appid VARCHAR(64) DEFAULT '',
                    message_id VARCHAR(512) DEFAULT '',
                    user_id VARCHAR(128) DEFAULT '',
                    nickname VARCHAR(255) DEFAULT '',
                    content MEDIUMTEXT,
                    timestamp VARCHAR(32) DEFAULT '',
                    ts BIGINT DEFAULT 0,
                    is_self TINYINT DEFAULT 0,
                    source VARCHAR(32) DEFAULT '',
                    recalled TINYINT DEFAULT 0,
                    media TEXT,
                    reference_id VARCHAR(512) DEFAULT '',
                    refidx VARCHAR(512) DEFAULT '',
                    avatar VARCHAR(1024) DEFAULT '',
                    raw_message MEDIUMTEXT,
                    member_role VARCHAR(16) DEFAULT '',
                    msg_seq VARCHAR(64) DEFAULT '',
                    history_origin VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL DEFAULT '',
                    history_order BIGINT UNSIGNED NOT NULL DEFAULT 0,
                    PRIMARY KEY (id),
                    KEY idx_msg_records_session (会话标识, ts),
                    KEY idx_msg_records_session_id (会话标识, id),
                    KEY idx_msg_records_scope_id (会话标识(64), 消息类型, appid(32), id),
                    KEY idx_msg_records_scope_recalled (会话标识(64), 消息类型, appid(32), recalled, id),
                    KEY idx_msg_records_member_time (会话标识(64), user_id(64), ts, id),
                    KEY idx_msg_records_session_message (会话标识(64), message_id(64)),
                    KEY idx_msg_records_scope_refidx (会话标识(32), 消息类型, appid(16), refidx(64), id),
                    KEY idx_msg_records_message (message_id),
                    KEY idx_msg_records_history_identity (history_origin, history_order),
                    KEY idx_msg_records_user_id (user_id(64), 消息类型, is_self, id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            初始化阶段 = "检查聊天记录清理标记"
            for 字段, 定义 in (
                ("history_origin", "VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL DEFAULT ''"),
                ("history_order", "BIGINT UNSIGNED NOT NULL DEFAULT 0"),
            ):
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
                    (消息记录表名, 字段),
                )
                if int(_行字段(游标.fetchone(), 0, "c", 默认值=0) or 0) == 0:
                    游标.execute(f"ALTER TABLE `{消息记录表名}` ADD COLUMN `{字段}` {定义}")
            初始化阶段 = "检查索引_idx_msg_records_history_identity"
            _确保历史身份索引(游标)
            初始化阶段 = "建用户资料表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{用户资料表名}` (
                    profile_key CHAR(64) NOT NULL,
                    appid VARCHAR(64) NOT NULL DEFAULT '',
                    user_id VARCHAR(128) NOT NULL,
                    nickname VARCHAR(255) NOT NULL DEFAULT '',
                    union_openid VARCHAR(128) NOT NULL DEFAULT '',
                    updated_at BIGINT NOT NULL DEFAULT 0,
                    PRIMARY KEY (profile_key),
                    KEY idx_user_profiles_lookup (appid(32), user_id(64)),
                    KEY idx_user_profiles_user (user_id(64), updated_at),
                    KEY idx_user_profiles_union (union_openid(64), updated_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            初始化阶段 = "检查用户资料统一OpenID字段"
            游标.execute(
                "SELECT COUNT(*) AS c FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME='union_openid'",
                (用户资料表名,),
            )
            if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                游标.execute(
                    f"ALTER TABLE `{用户资料表名}` "
                    "ADD COLUMN union_openid VARCHAR(128) NOT NULL DEFAULT ''"
                )
            初始化阶段 = "检查索引_idx_user_profiles_union"
            游标.execute(
                "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
                (用户资料表名, "idx_user_profiles_union"),
            )
            if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                游标.execute(
                    f"ALTER TABLE `{用户资料表名}` "
                    "ADD KEY idx_user_profiles_union (union_openid(64), updated_at)"
                )
            初始化阶段 = "建群成员映射表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{群成员映射表名}` (
                    mapping_key CHAR(64) NOT NULL,
                    appid VARCHAR(64) NOT NULL DEFAULT '',
                    group_openid VARCHAR(128) NOT NULL,
                    user_openid VARCHAR(128) NOT NULL,
                    member_openid VARCHAR(128) NOT NULL,
                    updated_at BIGINT NOT NULL DEFAULT 0,
                    PRIMARY KEY (mapping_key),
                    KEY idx_member_links_user (appid(32), user_openid(64), updated_at),
                    KEY idx_member_links_group_user (group_openid(64), user_openid(64)),
                    KEY idx_member_links_user_openid (user_openid(64), appid(32), updated_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            初始化阶段 = "检查群成员映射字段_mapping_key"
            游标.execute(
                "SELECT IS_NULLABLE FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME='mapping_key'",
                (群成员映射表名,),
            )
            映射键字段 = 游标.fetchone()
            if 映射键字段 is None:
                游标.execute(
                    f"ALTER TABLE `{群成员映射表名}` ADD COLUMN mapping_key CHAR(64) NULL"
                )
            if 映射键字段 is None or str(
                _行字段(映射键字段, 0, "IS_NULLABLE", 默认值="") or ""
            ).upper() == "YES":
                初始化阶段 = "回填群成员映射字段_mapping_key"
                游标.execute(
                    f"UPDATE `{群成员映射表名}` SET mapping_key=SHA2(CONCAT("
                    "COALESCE(appid,''),CHAR(31),group_openid,CHAR(31),member_openid),256) "
                    "WHERE mapping_key IS NULL OR mapping_key=''"
                )
                游标.execute(
                    f"ALTER TABLE `{群成员映射表名}` MODIFY COLUMN mapping_key CHAR(64) NOT NULL"
                )
            初始化阶段 = "建会话摘要表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{会话索引表名}` (
                    appid VARCHAR(64) NOT NULL DEFAULT '',
                    chat_type VARCHAR(16) NOT NULL,
                    conversation_id VARCHAR(128) NOT NULL,
                    last_id BIGINT NOT NULL DEFAULT 0,
                    last_ts BIGINT NOT NULL DEFAULT 0,
                    message_count BIGINT NOT NULL DEFAULT 0,
                    PRIMARY KEY (appid, chat_type, conversation_id),
                    KEY idx_message_conversations_recent (chat_type, last_ts, last_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin
                """
            )
            初始化阶段 = "建会话摘要状态表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{会话索引状态表名}` (
                    state_key VARCHAR(64) NOT NULL,
                    state_value VARCHAR(32) NOT NULL DEFAULT '',
                    PRIMARY KEY (state_key)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            初始化阶段 = "建群资料表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{群信息表名}` (
                    group_openid VARCHAR(128) NOT NULL,
                    appid VARCHAR(64) NOT NULL,
                    group_name VARCHAR(255) DEFAULT '',
                    group_finger_memo VARCHAR(255) DEFAULT '',
                    group_class_text VARCHAR(255) DEFAULT '',
                    group_tags TEXT,
                    member_num INT DEFAULT 0,
                    is_admin TINYINT DEFAULT 0,
                    updated_at BIGINT DEFAULT 0,
                    PRIMARY KEY (appid, group_openid),
                    KEY idx_group_infos_updated (updated_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin
                """
            )
            初始化阶段 = "兼容明确账号旧群资料"
            _兼容旧群资料(游标)
            初始化阶段 = "建运行状态表"
            游标.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{状态表名}` (
                    namespace VARCHAR(64) NOT NULL,
                    state_key VARCHAR(128) NOT NULL,
                    state_value TEXT NOT NULL,
                    updated_at BIGINT NOT NULL,
                    PRIMARY KEY (namespace, state_key)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
            # 表结构检查必须在游标仍有效时执行。旧实现离开 with 后复用已关闭游标，
            # 导致字符集和历史列修复被异常吞掉。
            try:
                初始化阶段 = "检查消息表字符集"
                游标.execute(
                    "SELECT CHARACTER_SET_NAME FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = 'content'",
                    (消息记录表名,),
                )
                行 = 游标.fetchone()
                if str(_行字段(行, 0, "CHARACTER_SET_NAME", 默认值="") or "").lower() != "utf8mb4":
                    游标.execute(f"ALTER TABLE `{消息记录表名}` CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                    logger.warning("消息记录 MySQL 表已转为 utf8mb4")
                for 列名, 定义 in (
                    ("refidx", "VARCHAR(512) DEFAULT ''"),
                    ("recalled", "TINYINT DEFAULT 0"),
                    ("reference_id", "VARCHAR(512) DEFAULT ''"),
                    ("media", "TEXT"),
                    ("source", "VARCHAR(32) DEFAULT ''"),
                    ("avatar", "VARCHAR(1024) DEFAULT ''"),
                    ("member_role", "VARCHAR(16) DEFAULT ''"),
                    ("msg_seq", "VARCHAR(64) DEFAULT ''"),
                ):
                    初始化阶段 = f"检查消息字段_{列名}"
                    游标.execute(
                        "SELECT COUNT(*) FROM information_schema.COLUMNS "
                        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s",
                        (消息记录表名, 列名),
                    )
                    if int(_行字段(游标.fetchone(), 0, "COUNT(*)", 默认值=0) or 0) == 0:
                        游标.execute(f"ALTER TABLE `{消息记录表名}` ADD COLUMN `{列名}` {定义}")
                        logger.warning("消息记录 MySQL 表已补列 %s", 列名)
                for 列名 in ("message_id", "reference_id", "refidx"):
                    初始化阶段 = f"检查消息标识字段长度_{列名}"
                    游标.execute(
                        "SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.COLUMNS "
                        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
                        (消息记录表名, 列名),
                    )
                    字段长度 = int(_行字段(
                        游标.fetchone(), 0, "CHARACTER_MAXIMUM_LENGTH", 默认值=0,
                    ) or 0)
                    if 字段长度 < _列最大长度[列名]:
                        游标.execute(
                            f"ALTER TABLE `{消息记录表名}` MODIFY COLUMN `{列名}` "
                            f"VARCHAR({_列最大长度[列名]}) DEFAULT ''"
                        )
                        logger.info("消息记录 MySQL 消息标识字段已扩容：列=%s", 列名)
                初始化阶段 = "检查群资料字段_is_admin"
                游标.execute(
                    "SELECT COUNT(*) FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = 'is_admin'",
                    (群信息表名,),
                )
                if int(_行字段(游标.fetchone(), 0, "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(f"ALTER TABLE `{群信息表名}` ADD COLUMN `is_admin` TINYINT DEFAULT 0")
                    logger.info("群信息 MySQL 表已补列 is_admin")
                # 旧版本可能把长字段建成 TEXT；原始消息/卡片超过 64KB 时会直接 DataError。
                for 列名 in ("content", "media", "raw_message"):
                    初始化阶段 = f"检查长字段_{列名}"
                    游标.execute(
                        "SELECT DATA_TYPE FROM information_schema.COLUMNS "
                        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s",
                        (消息记录表名, 列名),
                    )
                    数据类型 = str(_行字段(游标.fetchone(), 0, "DATA_TYPE", 默认值="") or "").lower()
                    if 数据类型 and 数据类型 not in {"mediumtext", "longtext"}:
                        游标.execute(f"ALTER TABLE `{消息记录表名}` MODIFY COLUMN `{列名}` MEDIUMTEXT")
                        logger.warning("消息记录 MySQL 长字段已扩容：列=%s", 列名)
                初始化阶段 = "检查索引_idx_msg_records_session_id"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
                    "AND INDEX_NAME = %s",
                    (消息记录表名, "idx_msg_records_session_id"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(
                        f"ALTER TABLE `{消息记录表名}` "
                        "ADD KEY idx_msg_records_session_id (会话标识, id)"
                    )
                    logger.info("消息记录 MySQL 已补充会话分页索引")
                初始化阶段 = "检查索引_idx_msg_records_session_message"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
                    "AND INDEX_NAME = %s",
                    (消息记录表名, "idx_msg_records_session_message"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(
                        f"ALTER TABLE `{消息记录表名}` "
                        "ADD KEY idx_msg_records_session_message (会话标识(64), message_id(64))"
                    )
                    logger.info("消息记录 MySQL 已补充会话消息去重索引")
                初始化阶段 = "检查索引_idx_msg_records_scope_id"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
                    (消息记录表名, "idx_msg_records_scope_id"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(f"ALTER TABLE `{消息记录表名}` ADD KEY idx_msg_records_scope_id "
                               "(会话标识(64), 消息类型, appid(32), id)")
                初始化阶段 = "检查索引_idx_msg_records_scope_recalled"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
                    (消息记录表名, "idx_msg_records_scope_recalled"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(f"ALTER TABLE `{消息记录表名}` ADD KEY idx_msg_records_scope_recalled "
                               "(会话标识(64), 消息类型, appid(32), recalled, id)")
                初始化阶段 = "检查索引_idx_msg_records_scope_refidx"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s",
                    (消息记录表名, "idx_msg_records_scope_refidx"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(
                        f"ALTER TABLE `{消息记录表名}` ADD KEY idx_msg_records_scope_refidx "
                        "(会话标识(32), 消息类型, appid(16), refidx(64), id)"
                    )
                    logger.info("消息记录 MySQL 已补充引用定位索引")
                初始化阶段 = "检查索引_idx_msg_records_member_time"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
                    (消息记录表名, "idx_msg_records_member_time"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(
                        f"ALTER TABLE `{消息记录表名}` "
                        "ADD KEY idx_msg_records_member_time (会话标识(64), user_id(64), ts, id)"
                    )
                    logger.info("消息记录 MySQL 已补充群成员历史索引")
                初始化阶段 = "检查索引_idx_msg_records_user_id"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
                    (消息记录表名, "idx_msg_records_user_id"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(
                        f"ALTER TABLE `{消息记录表名}` "
                        "ADD KEY idx_msg_records_user_id (user_id(64), 消息类型, is_self, id)"
                    )
                    logger.info("消息记录 MySQL 已补充用户 OpenID 查询索引")
                初始化阶段 = "检查索引_idx_member_links_user_openid"
                游标.execute(
                    "SELECT COUNT(*) AS c FROM information_schema.STATISTICS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND INDEX_NAME = %s",
                    (群成员映射表名, "idx_member_links_user_openid"),
                )
                if int(_行字段(游标.fetchone(), 0, "c", "COUNT(*)", 默认值=0) or 0) == 0:
                    游标.execute(
                        f"ALTER TABLE `{群成员映射表名}` "
                        "ADD KEY idx_member_links_user_openid (user_openid(64), appid(32), updated_at)"
                    )
                    logger.info("消息记录 MySQL 已补充群成员映射反查索引")
                初始化阶段 = "读取群成员映射回填状态"
                游标.execute(
                    f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                    (群成员映射回填键,),
                )
                映射回填状态 = 游标.fetchone()
                if str(_行字段(映射回填状态, 0, "state_value", 默认值="") or "") != "ready":
                    初始化阶段 = "回填群成员 OpenID 映射"
                    用户OpenID表达式 = "COALESCE(" + ",".join(
                        "NULLIF(JSON_UNQUOTE(JSON_EXTRACT(raw_message, '%s')), '')" % 路径
                        for 路径 in (
                            "$.author.user_openid",
                            "$.user_openid",
                            "$.raw_data.user_openid",
                            "$.raw_data.author.user_openid",
                            "$.data.author.user_openid",
                            "$.d.author.user_openid",
                        )
                    ) + ")"
                    成员OpenID表达式 = "COALESCE(" + ",".join(
                        "NULLIF(JSON_UNQUOTE(JSON_EXTRACT(raw_message, '%s')), '')" % 路径
                        for 路径 in (
                            "$.author.member_openid",
                            "$.member_openid",
                            "$.raw_data.member_openid",
                            "$.raw_data.author.member_openid",
                            "$.data.author.member_openid",
                            "$.d.author.member_openid",
                        )
                    ) + ")"
                    # ONLY_FULL_GROUP_BY 不推导组合表达式的函数依赖。先按完整身份聚合，
                    # 再从已分组的列计算原映射键，避免阻断后续会话索引初始化。
                    游标.execute(
                        f"INSERT INTO `{群成员映射表名}` "
                        "(mapping_key, appid, group_openid, user_openid, member_openid, updated_at) "
                        "SELECT SHA2(CONCAT(应用编号,CHAR(31),群编号,CHAR(31),成员编号),256), "
                        "应用编号, 群编号, 用户编号, 成员编号, 最近时间 FROM ("
                        "SELECT COALESCE(appid,'') AS 应用编号, 会话标识 AS 群编号, "
                        f"{用户OpenID表达式} AS 用户编号, {成员OpenID表达式} AS 成员编号, COALESCE(MAX(ts),0) AS 最近时间 "
                        f"FROM `{消息记录表名}` "
                        "WHERE 消息类型='group' AND source IN ('group_member_join','group_member_leave') "
                        "AND message_id LIKE 'group-event:%' AND 会话标识<>'' AND JSON_VALID(raw_message) "
                        "GROUP BY 应用编号, 群编号, 用户编号, 成员编号 "
                        "HAVING 用户编号 IS NOT NULL AND 成员编号 IS NOT NULL) AS 成员事件 "
                        "ON DUPLICATE KEY UPDATE "
                        "user_openid=IF(VALUES(updated_at)>=updated_at,VALUES(user_openid),user_openid), "
                        "updated_at=GREATEST(updated_at,VALUES(updated_at))"
                    )
                    游标.execute(
                        f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                        "ON DUPLICATE KEY UPDATE state_value=VALUES(state_value)",
                        (群成员映射回填键, "ready"),
                    )
                    logger.info("消息记录 MySQL 群成员 ID 映射历史回填完成")
                初始化阶段 = "读取会话摘要初始化状态"
                游标.execute(
                    f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                    (会话索引就绪键,),
                )
                状态行 = 游标.fetchone()
                if str(_行字段(状态行, 0, "state_value", 默认值="") or "") != "ready":
                    初始化阶段 = "回填会话摘要"
                    游标.execute(
                        f"""
                        INSERT INTO `{会话索引表名}`
                            (appid, chat_type, conversation_id, last_id, last_ts, message_count)
                        SELECT 汇总.appid, 汇总.chat_type, 汇总.会话标识, 汇总.摘要最后ID, 最后消息.ts, 汇总.摘要消息数
                        FROM (
                            SELECT COALESCE(appid, '') AS appid, COALESCE(消息类型, 'group') AS chat_type, 会话标识,
                                MAX(id) AS 摘要最后ID, COUNT(*) AS 摘要消息数
                            FROM `{消息记录表名}`
                            WHERE 会话标识 != ''
                            GROUP BY COALESCE(appid, ''), COALESCE(消息类型, 'group'), 会话标识
                        ) 汇总
                        JOIN `{消息记录表名}` 最后消息 ON 最后消息.id = 汇总.摘要最后ID
                        ON DUPLICATE KEY UPDATE
                            last_ts=IF(VALUES(last_id)>=last_id, VALUES(last_ts), last_ts),
                            last_id=GREATEST(last_id, VALUES(last_id)),
                            message_count=GREATEST(message_count, VALUES(message_count))
                        """
                    )
                    初始化阶段 = "标记会话摘要就绪"
                    游标.execute(
                        f"INSERT INTO `{会话索引状态表名}` (state_key, state_value) VALUES (%s, %s) "
                        "ON DUPLICATE KEY UPDATE state_value=VALUES(state_value)",
                        (会话索引就绪键, "ready"),
                    )
                    logger.info("消息记录 MySQL 会话索引已初始化")
            except Exception as 修复异常:
                # 部分迁移失败不能记作结构就绪；下一次后台恢复继续重试。
                连接.rollback()
                logger.warning(
                    "消息记录 MySQL 结构/会话索引初始化失败：阶段=%s，错误类型=%s，%s",
                    初始化阶段,
                    type(修复异常).__name__,
                    _MySQL错误摘要(修复异常),
                )
                return False
        初始化阶段 = "提交初始化事务"
        连接.commit()
        return True
    except Exception as exc:
        logger.warning(
            "消息记录 MySQL 建表失败：阶段=%s，错误类型=%s，%s",
            初始化阶段,
            type(exc).__name__,
            _MySQL错误摘要(exc),
        )
        return False
    finally:
        _关闭连接(连接)


def 执行数据库配置快照操作(配置: Any, 操作: Any, *参数: Any) -> Any:
    """即使重载取消等待，正在运行的线程也只使用派发时的数据库。"""
    原有覆盖 = hasattr(_数据库线程配置, "配置")
    原有配置 = getattr(_数据库线程配置, "配置", None)
    _数据库线程配置.配置 = 配置
    try:
        return 操作(*参数)
    finally:
        if 原有覆盖:
            _数据库线程配置.配置 = 原有配置
        else:
            del _数据库线程配置.配置


def 读取启动快照(配置: Any, 群状态命名空间: str, 未读命名空间: str) -> dict[str, Any] | None:
    """在线程内读取恢复快照，不修改消息模块的活动缓存或共享配置。"""
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

    原有配置 = getattr(_数据库线程配置, "配置", None)
    原有覆盖 = hasattr(_数据库线程配置, "配置")
    原有严格读取 = getattr(_数据库线程配置, "严格读取", False)
    _数据库线程配置.配置 = 配置
    _数据库线程配置.严格读取 = True
    try:
        if not 初始化数据库():
            return None
        群状态 = 运行状态数据库.读取运行状态命名空间(配置, 群状态命名空间)
        未读 = 运行状态数据库.读取运行状态命名空间(配置, 未读命名空间)
        会话 = 聚合聊天列表(500) or []
        摘要ID = [int(项.get("last_id") or 0) for 项 in 会话 if int(项.get("last_id") or 0)]
        return {
            "group_states": 群状态,
            "groups": 读取全部群信息() or [],
            "meta": 读取全部元数据() or {},
            "unread": {str(会话): max(0, int(值 or 0)) for 会话, 值 in 未读.items()},
            "conversations": 会话,
            "summaries": 批量读取最后消息摘要(摘要ID) if 摘要ID else {},
        }
    finally:
        _数据库线程配置.严格读取 = 原有严格读取
        if 原有覆盖:
            _数据库线程配置.配置 = 原有配置
        else:
            del _数据库线程配置.配置


def _有效历史引用索引(值: Any) -> str:
    """索引完整保留或拒绝；不截断身份，不接收空白/控制字符。"""
    文本 = _规范消息ID(值)
    if not 文本 or len(文本) > _列最大长度["refidx"]:
        return ""
    return 文本 if all(33 <= ord(字符) <= 126 for 字符 in 文本) else ""


def 回填历史引用索引批次(补充索引: Any, 批次大小: int = 300) -> tuple[int, bool]:
    """在后台按主键恢复旧引用索引，索引 CAS 与游标提交保持同一事务。"""
    本次回填键 = 历史完整引用索引回填键
    if not _MySQL可用():
        return 0, True
    if not callable(补充索引):
        return 0, False
    try:
        批次大小 = max(1, min(1000, int(批次大小)))
    except (TypeError, ValueError):
        批次大小 = 300
    连接 = _打开连接()
    if 连接 is None:
        return 0, False
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                (本次回填键,),
            )
            if str(_行字段(游标.fetchone(), 0, "state_value", 默认值="") or "") == "ready":
                return 0, True
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                (本次回填键 + "_cursor",),
            )
            try:
                游标状态 = _行字段(游标.fetchone(), 0, "state_value", 默认值=None)
                游标位置 = max(0, int(游标状态)) if 游标状态 is not None else None
            except (TypeError, ValueError):
                游标位置 = None
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                (本次回填键 + "_upper",),
            )
            上界状态 = _行字段(游标.fetchone(), 0, "state_value", 默认值=None)
            if 上界状态 is None:
                游标.execute(f"SELECT COALESCE(MAX(id),0) AS max_id FROM `{消息记录表名}`")
                初始上界 = max(0, int(_行字段(游标.fetchone(), 0, "max_id", 默认值=0) or 0))
                游标.execute(
                    f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                    "ON DUPLICATE KEY UPDATE state_value=state_value",
                    (本次回填键 + "_upper", str(初始上界)),
                )
                # 热重载交接中的旧线程可能同时完成首批，当前读取以已保存上界为准。
                游标.execute(
                    f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1 FOR UPDATE",
                    (本次回填键 + "_upper",),
                )
                上界状态 = _行字段(游标.fetchone(), 0, "state_value", 默认值=初始上界)
            扫描上界 = max(0, int(上界状态 or 0))
            if 游标位置 is None:
                游标位置 = 扫描上界 + 1
            游标.execute(
                f"SELECT id,会话标识,消息类型,appid,refidx,reference_id,raw_message "
                f"FROM `{消息记录表名}` WHERE id<%s AND id<=%s AND 消息类型 IN ('group','user') "
                "AND (COALESCE(refidx,'')='' OR COALESCE(reference_id,'')='' "
                "OR CHAR_LENGTH(refidx)=128 OR CHAR_LENGTH(reference_id)=128) "
                "ORDER BY id DESC LIMIT %s",
                (游标位置, 扫描上界, 批次大小),
            )
            行列表 = list(游标.fetchall() or ())
            if not 行列表:
                游标.execute(
                    f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                    "ON DUPLICATE KEY UPDATE state_value=VALUES(state_value)",
                    (本次回填键, "ready"),
                )
                连接.commit()
                return 0, True
            待补索引: list[tuple[Any, ...]] = []
            for 行 in 行列表:
                记录ID = int(_行字段(行, 0, "id", 默认值=0) or 0)
                会话标识 = str(_行字段(行, 1, "会话标识", 默认值="") or "")
                类型 = str(_行字段(行, 2, "消息类型", 默认值="") or "")
                appid = str(_行字段(行, 3, "appid", 默认值="") or "")
                原自身索引 = str(_行字段(行, 4, "refidx", 默认值="") or "")
                原引用索引 = str(_行字段(行, 5, "reference_id", 默认值="") or "")
                原文 = _行字段(行, 6, "raw_message", 默认值="")
                # 独立从完整原文解析；旧的非空截断值不能阻止提取真正的完整索引。
                补充: dict[str, Any] = {}
                补充索引(补充, 原文)
                自身索引 = _有效历史引用索引(补充.get("refidx"))
                引用索引 = _有效历史引用索引(补充.get("reference_id"))
                if 原自身索引 and not (
                    len(原自身索引) == 128 and len(自身索引) > 128 and 自身索引.startswith(原自身索引)
                ):
                    自身索引 = ""
                if 原引用索引 and not (
                    len(原引用索引) == 128 and len(引用索引) > 128 and 引用索引.startswith(原引用索引)
                ):
                    引用索引 = ""
                if 记录ID and 会话标识 and 类型 in {"group", "user"} and (自身索引 or 引用索引):
                    待补索引.append((
                        原自身索引, 自身索引, 自身索引, 原引用索引, 引用索引, 引用索引,
                        记录ID, 会话标识, 类型, appid, 原自身索引, 自身索引, 原引用索引, 引用索引,
                    ))
            if 待补索引:
                游标.executemany(
                    f"UPDATE `{消息记录表名}` SET "
                    "refidx=CASE WHEN BINARY COALESCE(refidx,'')=BINARY %s AND %s<>'' THEN %s ELSE refidx END, "
                    "reference_id=CASE WHEN BINARY COALESCE(reference_id,'')=BINARY %s AND %s<>'' THEN %s ELSE reference_id END "
                    "WHERE id=%s AND 会话标识=%s AND 消息类型=%s AND appid=%s "
                    "AND ((BINARY COALESCE(refidx,'')=BINARY %s AND %s<>'') "
                    "OR (BINARY COALESCE(reference_id,'')=BINARY %s AND %s<>''))",
                    待补索引,
                )
            最后ID = min(游标位置, int(_行字段(行列表[-1], 0, "id", 默认值=游标位置) or 游标位置))
            游标.execute(
                f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                "ON DUPLICATE KEY UPDATE state_value=CAST(LEAST("
                "CAST(state_value AS UNSIGNED),CAST(VALUES(state_value) AS UNSIGNED)) AS CHAR)",
                (本次回填键 + "_cursor", str(最后ID)),
            )
        连接.commit()
        return len(行列表), False
    except Exception as 异常:
        try:
            连接.rollback()
        except Exception:
            pass
        logger.warning("消息记录 MySQL 历史引用索引回填失败：错误类型=%s", type(异常).__name__)
        return 0, False
    finally:
        _关闭连接(连接)


def _历史消息本人资料(原文: Any, 用户标识: str, 已存昵称: Any, 类型: str) -> list[dict[str, Any]]:
    """只展开消息包装及本人 author/member，不遍历操作者、引用消息或成员列表。"""
    if isinstance(原文, Mapping):
        原始 = 原文
    else:
        try:
            原始 = json.loads(原文 or "{}")
        except (TypeError, ValueError, RecursionError):
            原始 = {}
    if not isinstance(原始, Mapping):
        原始 = {}
    保存名 = _有效用户昵称(用户标识, 已存昵称)
    保存名是群昵称 = False

    def 标识(值: Any) -> str:
        if not isinstance(值, str):
            return ""
        文本 = 值.strip()
        # 身份只完整保存或忽略，不截断后建立另一人的关联。
        if not 文本 or 文本.lower() in {"null", "none"} or len(文本) > 128:
            return ""
        return 文本 if all(ord(字符) > 32 and not 127 <= ord(字符) <= 159 for 字符 in 文本) else ""

    def 信息(对象: Mapping[str, Any], 包装: Mapping[str, Any], 是根: bool) -> dict[str, Any] | None:
        nonlocal 保存名是群昵称
        用户 = 标识(对象.get("user_openid"))
        成员 = 标识(对象.get("member_openid"))
        对象ID = "" if 是根 else 标识(对象.get("id"))
        显式别名 = {值 for 值 in (用户, 成员, 对象ID, 标识(对象.get("user_id"))) if 值}
        # 明确是另一个人的 author/member 不能复用当前消息的 user_id。
        if 显式别名 and 用户标识 not in 显式别名:
            return None
        if 是根 and not 显式别名:
            # 顶层 id 是消息 ID；顶层无主体 ID 的名字只由 author/member 读取。
            return None
        包装用户 = 标识(包装.get("user_openid"))
        包装成员 = 标识(包装.get("member_openid"))
        包装别名 = {值 for 值 in (包装用户, 包装成员, 标识(包装.get("user_id"))) if 值}
        if not 显式别名 and 包装别名 and 用户标识 not in 包装别名:
            return None
        if 类型 == "group" and 保存名 and 对象 is 包装.get("author"):
            群昵称 = 对象.get("member_nickname")
            if isinstance(群昵称, str) and 保存名 == 群昵称.strip():
                保存名是群昵称 = True
        包装一致 = not 包装别名 or 用户标识 in 包装别名 or bool(显式别名 & 包装别名)
        if not 是根:
            # 同一消息根的另一种主体 ID 仅在无冲突时补上；operator 不参与。
            if 包装一致 and not 用户 and 包装用户 and (not 成员 or not 包装成员 or 包装成员 == 成员):
                用户 = 包装用户
            if 包装一致 and not 成员 and 包装成员 and (not 用户 or not 包装用户 or 包装用户 == 用户):
                成员 = 包装成员
        统一 = 标识(对象.get("union_openid"))
        if not 统一 and not 是根 and 包装一致:
            统一 = 标识(包装.get("union_openid"))
        昵称 = ""
        for 字段 in ("username", "member_name", "nickname", "nick", "user_name", "name"):
            昵称 = _有效用户昵称(用户标识, 对象.get(字段))
            if 昵称:
                break
        别名 = {用户标识, 用户, 成员, 对象ID}
        return {
            "nickname": 昵称[:255], "union_openid": 统一,
            "user_openid": 用户, "member_openid": 成员,
            "aliases": tuple(sorted(值 for 值 in 别名 if 值)),
        }

    待看 = [(原始, 0)]
    已看: set[int] = set()
    资料列表 = []
    while 待看 and len(已看) < 16:
        包装, 深度 = 待看.pop(0)
        if not isinstance(包装, Mapping) or id(包装) in 已看:
            continue
        已看.add(id(包装))
        for 字段 in ("author", "member"):
            对象 = 包装.get(字段)
            if isinstance(对象, Mapping):
                资料 = 信息(对象, 包装, False)
                if 资料:
                    资料列表.append(资料)
        资料 = 信息(包装, 包装, True)
        if 资料:
            资料列表.append(资料)
        if 深度 < 3:
            for 字段 in ("data", "d", "raw_data"):
                子包装 = 包装.get(字段)
                if isinstance(子包装, Mapping):
                    待看.append((子包装, 深度 + 1))
    # 无原始资料的老消息仍可恢复已经按消息本人保存的有效昵称。
    if 保存名 and not 保存名是群昵称:
        资料列表.append({
            "nickname": 保存名[:255], "union_openid": "", "user_openid": "",
            "member_openid": "", "aliases": (用户标识,),
        })
    return 资料列表


def 回填历史用户资料批次(批次大小: int = 300) -> tuple[int, bool]:
    """固定上界、降序扫描实际消息行，事务性恢复普通昵称及确切身份关联。"""
    本次回填键 = 历史昵称资料回填键
    if not _MySQL可用():
        return 0, True
    try:
        批次大小 = max(1, min(300, int(批次大小)))
    except (TypeError, ValueError):
        批次大小 = 300
    连接 = _打开连接()
    if 连接 is None:
        return 0, False
    try:
        with 连接.cursor() as 游标:
            # 锁定本版状态行，热重载重叠批次不会共享旧版键或抢跑游标。
            游标.execute(
                f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                "ON DUPLICATE KEY UPDATE state_value=state_value",
                (本次回填键, "running"),
            )
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1 FOR UPDATE",
                (本次回填键,),
            )
            if str(_行字段(游标.fetchone(), 0, "state_value", 默认值="") or "") == "ready":
                连接.commit()
                return 0, True
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                (本次回填键 + "_upper",),
            )
            上界状态 = _行字段(游标.fetchone(), 0, "state_value", 默认值=None)
            if 上界状态 is None:
                游标.execute(f"SELECT COALESCE(MAX(id),0) AS max_id FROM `{消息记录表名}`")
                上界状态 = max(0, int(_行字段(游标.fetchone(), 0, "max_id", 默认值=0) or 0))
                游标.execute(
                    f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                    "ON DUPLICATE KEY UPDATE state_value=state_value",
                    (本次回填键 + "_upper", str(上界状态)),
                )
            扫描上界 = max(0, int(上界状态 or 0))
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                (本次回填键 + "_cursor",),
            )
            游标状态 = _行字段(游标.fetchone(), 0, "state_value", 默认值=None)
            try:
                游标位置 = min(扫描上界 + 1, max(0, int(游标状态))) if 游标状态 is not None else 扫描上界 + 1
            except (TypeError, ValueError):
                游标位置 = 扫描上界 + 1
            # 不用 JSON 条件遍历全表，不要求 union，始终只取最多 300 条主键行。
            游标.execute(
                f"SELECT id,会话标识,消息类型,appid,user_id,nickname,ts,is_self,raw_message "
                f"FROM `{消息记录表名}` WHERE id<%s AND id<=%s ORDER BY id DESC LIMIT %s",
                (游标位置, 扫描上界, 批次大小),
            )
            行列表 = list(游标.fetchall() or ())
            if not 行列表:
                游标.execute(
                    f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                    "ON DUPLICATE KEY UPDATE state_value=VALUES(state_value)",
                    (本次回填键, "ready"),
                )
                连接.commit()
                return 0, True
            按用户: dict[tuple[str, str], list[Any]] = {}
            按成员: dict[tuple[str, str, str], tuple[Any, ...]] = {}
            for 行 in 行列表:
                类型 = str(_行字段(行, 2, "消息类型", 默认值="") or "")
                if 类型 not in {"group", "user"} or bool(_行字段(行, 7, "is_self", 默认值=False)):
                    continue
                appid = str(_行字段(行, 3, "appid", 默认值="") or "").strip()
                用户标识 = str(_行字段(行, 4, "user_id", 默认值="") or "").strip()
                群标识 = str(_行字段(行, 1, "会话标识", 默认值="") or "").strip() if 类型 == "group" else ""
                if not 用户标识 or len(用户标识) > 128 or len(appid) > 64 or len(群标识) > 128:
                    continue
                try:
                    更新时间 = max(0, int(float(_行字段(行, 6, "ts", 默认值=0) or 0)))
                except (TypeError, ValueError, OverflowError):
                    更新时间 = 0
                资料列表 = _历史消息本人资料(
                    _行字段(行, 8, "raw_message", 默认值=""), 用户标识,
                    _行字段(行, 5, "nickname", 默认值=""), 类型,
                )
                for 资料 in 资料列表:
                    昵称 = str(资料.get("nickname") or "")
                    统一 = str(资料.get("union_openid") or "")
                    if 昵称 or 统一:
                        for 别名 in 资料["aliases"]:
                            键 = (appid, 别名)
                            已有 = 按用户.get(键)
                            if 已有 is None:
                                摘要 = hashlib.sha256(f"{appid}\0{别名}".encode("utf-8", errors="ignore")).hexdigest()
                                按用户[键] = [摘要, appid, 别名, 昵称, 统一, 更新时间]
                            elif 更新时间 > 已有[5]:
                                已有[3] = 昵称 or 已有[3]
                                已有[4] = 统一 or 已有[4]
                                已有[5] = 更新时间
                            else:
                                已有[3] = 已有[3] or 昵称
                                已有[4] = 已有[4] or 统一
                    用户 = 资料["user_openid"]
                    成员 = 资料["member_openid"]
                    if 群标识 and 用户 and 成员:
                        键 = (appid, 群标识, 成员)
                        已有映射 = 按成员.get(键)
                        if 已有映射 is None or 更新时间 > 已有映射[5]:
                            摘要 = hashlib.sha256("\x1f".join(键).encode("utf-8", errors="ignore")).hexdigest()
                            按成员[键] = (摘要, appid, 群标识, 用户, 成员, 更新时间)
            if 按用户:
                已有有效昵称SQL = _有效用户昵称SQL("nickname", "user_id")
                游标.executemany(
                    f"INSERT INTO `{用户资料表名}` "
                    "(profile_key,appid,user_id,nickname,union_openid,updated_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
                    "nickname=IF(VALUES(nickname)<>'' AND (VALUES(updated_at)>updated_at "
                    f"OR ({已有有效昵称SQL}) IS NULL),VALUES(nickname),nickname), "
                    "union_openid=IF(VALUES(union_openid)<>'' AND (VALUES(updated_at)>updated_at "
                    "OR union_openid=''),VALUES(union_openid),union_openid), "
                    "updated_at=GREATEST(updated_at,VALUES(updated_at))",
                    [tuple(资料) for 资料 in 按用户.values()],
                )
            if 按成员:
                游标.executemany(
                    f"INSERT INTO `{群成员映射表名}` "
                    "(mapping_key,appid,group_openid,user_openid,member_openid,updated_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
                    "user_openid=IF(VALUES(updated_at)>updated_at,VALUES(user_openid),user_openid), "
                    "updated_at=GREATEST(updated_at,VALUES(updated_at))",
                    list(按成员.values()),
                )
            最后ID = min(游标位置, int(_行字段(行列表[-1], 0, "id", 默认值=游标位置) or 游标位置))
            游标.execute(
                f"INSERT INTO `{会话索引状态表名}` (state_key,state_value) VALUES (%s,%s) "
                "ON DUPLICATE KEY UPDATE state_value=VALUES(state_value)",
                (本次回填键 + "_cursor", str(最后ID)),
            )
        连接.commit()
        return len(行列表), False
    except Exception as 异常:
        try:
            连接.rollback()
        except Exception:
            pass
        logger.warning(
            "消息记录 MySQL 历史昵称资料分批回填失败：错误类型=%s，%s",
            type(异常).__name__, _MySQL错误摘要(异常),
        )
        return 0, False
    finally:
        _关闭连接(连接)


def _按列宽截断(值: Any, 列名: str) -> str:
    文本 = str(值 if 值 is not None else "")
    上限 = _列最大长度.get(列名)
    if 上限 and len(文本) > 上限:
        return 文本[:上限]
    return 文本


def _规范消息ID(值: Any) -> str:
    """统一历史消息 ID，避免旧记录空白导致重复落库。"""
    return (
        str(值 or "")
        .replace("\u200b", "")
        .replace("\u200c", "")
        .replace("\u200d", "")
        .replace("\ufeff", "")
        .strip()
    )


def _完整写入消息ID(值: Any) -> str:
    if 值 is not None and (isinstance(值, bool) or not isinstance(值, (str, int))):
        raise ValueError("message_id has invalid type")
    文本 = _规范消息ID(值)
    if len(文本) > _列最大长度["message_id"]:
        raise ValueError("message_id exceeds storage limit")
    return 文本


def _筛选有效消息标识记录(记录列表: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """拒绝不可恢复的标识错误；拒绝项已处理，不能当数据库故障重试。"""
    有效记录: list[dict[str, Any]] = []
    超限数量 = 类型异常数量 = 最大长度 = 0
    for 记录 in 记录列表:
        值 = 记录.get("message_id")
        try:
            _完整写入消息ID(值)
        except ValueError:
            if isinstance(值, (str, int)) and not isinstance(值, bool):
                超限数量 += 1
                最大长度 = max(最大长度, len(_规范消息ID(值)))
            else:
                类型异常数量 += 1
            continue
        有效记录.append(记录)
    if 超限数量 or 类型异常数量:
        logger.warning(
            "消息记录已拒绝无效消息标识，停止该项重试：超限数量=%d，类型异常数量=%d，最大长度=%d，上限=%d",
            超限数量, 类型异常数量, 最大长度, _列最大长度["message_id"],
        )
    return 有效记录


def 恢复群消息完整编号(
    消息ID: Any, 原文: Any, 会话标识: str, 用户标识: str, appid: str = "",
) -> str:
    """仅凭同条消息的自身原文确认旧 128 字符身份，不读取引用或猜测前缀。"""
    旧编号 = _规范消息ID(消息ID)
    if not 旧编号 or len(旧编号) > _列最大长度["message_id"]:
        return ""
    if not all(33 <= ord(字符) <= 126 for 字符 in 旧编号):
        return ""
    if len(旧编号) != 128:
        return 旧编号
    if isinstance(原文, str):
        try:
            if len(原文) > 65536 or len(原文.encode("utf-8")) > 65536:
                return ""
            原始 = json.loads(原文)
        except (TypeError, ValueError, RecursionError):
            return ""
    elif isinstance(原文, Mapping):
        原始 = 原文
    else:
        return ""
    if not isinstance(原始, Mapping):
        return ""
    会话标识 = str(会话标识 or "").strip()
    用户标识 = str(用户标识 or "").strip()
    appid = str(appid or "").strip()
    if not 会话标识 or not 用户标识:
        return ""

    def 标识集合(对象: Mapping[str, Any], 字段: tuple[str, ...]) -> set[str]:
        return {
            str(值).strip() for 名 in 字段
            if isinstance((值 := 对象.get(名)), (str, int))
            and not isinstance(值, bool) and str(值).strip()
        }

    待看 = [(原始, 0, set(), set(), set())]
    已看: set[int] = set()
    自身编号: set[str] = set()
    while 待看 and len(已看) < 16:
        对象, 深度, 上层群, 上层用户, 上层应用 = 待看.pop(0)
        if id(对象) in 已看:
            continue
        已看.add(id(对象))
        群 = 上层群 | 标识集合(对象, ("group_openid", "group_id"))
        用户 = 上层用户 | 标识集合(对象, ("member_openid", "user_openid", "user_id"))
        应用 = 上层应用 | 标识集合(对象, ("appid", "app_id"))
        for 字段 in ("author", "member"):
            主体 = 对象.get(字段)
            if isinstance(主体, Mapping):
                主体用户 = 标识集合(主体, ("id", "member_openid", "user_openid", "user_id"))
                if 主体用户 and 用户标识 not in 主体用户:
                    return ""
                用户 |= 主体用户
        if 群 and 群 != {会话标识}:
            return ""
        if 用户 and 用户标识 not in 用户:
            return ""
        if 应用 and (len(应用) != 1 or not appid or 应用 != {appid}):
            return ""
        # 包装层的事件 ID 不能当作消息 ID；只有群及发送者均确认的消息对象参与。
        if 群 == {会话标识} and 用户标识 in 用户:
            for 字段 in ("id", "message_id", "messageId"):
                值 = 对象.get(字段)
                if not isinstance(值, str) or not 值:
                    continue
                编号 = _规范消息ID(值)
                if not 编号 or len(编号) > _列最大长度["message_id"]:
                    return ""
                if not all(33 <= ord(字符) <= 126 for 字符 in 编号):
                    return ""
                自身编号.add(编号)
        if 深度 < 3:
            for 字段 in ("d", "data", "payload", "raw_data", "message"):
                子对象 = 对象.get(字段)
                if isinstance(子对象, Mapping):
                    待看.append((子对象, 深度 + 1, 群, 用户, 应用))
    if 待看 or len(自身编号) != 1:
        return ""
    完整编号 = next(iter(自身编号))
    return 完整编号 if 完整编号.startswith(旧编号) else ""


def _消息写入参数(记录: dict[str, Any]) -> tuple[Any, ...]:
    return (
        _按列宽截断(记录.get("_session") or "", "会话标识"),
        _按列宽截断(记录.get("chat_type") or "group", "消息类型"),
        _按列宽截断(记录.get("appid") or "", "appid"),
        _完整写入消息ID(记录.get("message_id")),
        _按列宽截断(记录.get("user_id") or "", "user_id"),
        _按列宽截断(记录.get("nickname") or "", "nickname"),
        str(记录.get("content") or ""),
        _按列宽截断(记录.get("timestamp") or "", "timestamp"),
        int(记录.get("ts") or 0),
        1 if 记录.get("is_self") else 0,
        _按列宽截断(记录.get("source") or "", "source"),
        1 if 记录.get("recalled") else 0,
        json.dumps(记录.get("media") or {}, ensure_ascii=False),
        _有效历史引用索引(记录.get("reference_id")),
        _有效历史引用索引(记录.get("refidx")),
        _按列宽截断(记录.get("avatar") or "", "avatar"),
        str(记录.get("raw_message") or ""),
        _按列宽截断(记录.get("member_role") or "", "member_role"),
        _按列宽截断(记录.get("msg_seq") or "", "msg_seq"),
        str(记录.get("history_origin") or "")[:32],
        max(0, int(记录.get("history_order") or 0)),
    )


def _消息更新参数(记录: dict[str, Any]) -> tuple[Any, ...]:
    值 = _消息写入参数(记录)
    return (
        *值[1:3], *值[4:13],
        值[13], 值[13], 值[13], 值[14], 值[14], 值[14],
        *值[15:19], 值[0], 值[1], 值[2], 值[3],
    )


def _消息记录去重键(记录: dict[str, Any]) -> tuple[str, str, str, str]:
    """消息身份由机器人、类型、会话和完整消息 ID 共同确定。"""
    return (
        _按列宽截断(记录.get("_session") or "", "会话标识"),
        _按列宽截断(记录.get("chat_type") or "group", "消息类型"),
        _按列宽截断(记录.get("appid") or "", "appid"),
        _完整写入消息ID(记录.get("message_id")),
    )


def _写入会话索引(
    游标: Any, 会话标识: str, 类型: str, 最后消息ID: int, 时间戳: int, 新增数量: int,
    appid: str = "",
) -> None:
    if not 会话标识:
        return
    游标.execute(
        f"INSERT INTO `{会话索引表名}` "
        "(appid, chat_type, conversation_id, last_id, last_ts, message_count) "
        "VALUES (%s, %s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE "
        "last_ts=IF(VALUES(last_id)>=last_id, VALUES(last_ts), last_ts), "
        "last_id=GREATEST(last_id, VALUES(last_id)), message_count=message_count+VALUES(message_count)",
        (_按列宽截断(appid, "appid"), _按列宽截断(类型 or "group", "消息类型"),
         _按列宽截断(会话标识, "会话标识"), max(0, int(最后消息ID or 0)),
         max(0, int(时间戳 or 0)), max(0, int(新增数量 or 0))),
    )


def _同步批量会话索引(游标: Any, 新增参数: list[tuple[Any, ...]]) -> None:
    """批量回查本次新增消息；所有查重和摘要键都包含机器人作用域。"""
    数量表: dict[tuple[str, str, str], int] = {}
    有ID: list[tuple[str, str, str, str]] = []
    无ID: set[tuple[str, str, str]] = set()
    for 参数 in 新增参数:
        会话, 类型, 应用, 消息ID = str(参数[0] or ""), str(参数[1] or "group"), str(参数[2] or ""), str(参数[3] or "")
        if not 会话:
            continue
        键 = (会话, 类型, 应用)
        数量表[键] = 数量表.get(键, 0) + 1
        if 消息ID:
            有ID.append((*键, 消息ID))
        else:
            无ID.add(键)
    最后表: dict[tuple[str, str, str], tuple[int, int]] = {}
    def 合并行(行列表: Any) -> None:
        for 行 in 行列表:
            键 = tuple(str(_行字段(行, i, 字段, 默认值="") or "") for i, 字段 in enumerate(("会话标识", "消息类型", "appid")))
            编号, 时间 = int(_行字段(行, 3, "id", 默认值=0) or 0), int(_行字段(行, 4, "ts", 默认值=0) or 0)
            if 键 in 数量表 and 编号 > 最后表.get(键, (0, 0))[0]:
                最后表[键] = (编号, 时间)
    for 起点 in range(0, len(有ID), _消息查重分块大小):
        分块 = 有ID[起点:起点 + _消息查重分块大小]
        占位 = ",".join(["(%s,%s,%s,%s)"] * len(分块))
        游标.execute(f"SELECT 会话标识, 消息类型, appid, id, ts FROM `{消息记录表名}` "
                   f"WHERE (会话标识, 消息类型, appid, message_id) IN ({占位})",
                   tuple(值 for 键 in 分块 for 值 in 键))
        合并行(游标.fetchall())
    无ID列表 = list(无ID)
    for 起点 in range(0, len(无ID列表), _消息查重分块大小):
        分块 = 无ID列表[起点:起点 + _消息查重分块大小]
        占位 = ",".join(["(%s,%s,%s)"] * len(分块))
        游标.execute(f"SELECT m.会话标识, m.消息类型, m.appid, m.id, m.ts FROM `{消息记录表名}` m "
                   f"JOIN (SELECT MAX(id) AS last_id FROM `{消息记录表名}` "
                   f"WHERE (会话标识, 消息类型, appid) IN ({占位}) "
                   "GROUP BY 会话标识, 消息类型, appid) 最新 ON m.id=最新.last_id",
                   tuple(值 for 键 in 分块 for 值 in 键))
        合并行(游标.fetchall())
    for (会话, 类型, 应用), 数量 in 数量表.items():
        最后ID, 时间 = 最后表.get((会话, 类型, 应用), (0, 0))
        if 最后ID:
            _写入会话索引(游标, 会话, 类型, 最后ID, 时间, 数量, 应用)


def _批量读取已存在消息键(
    游标: Any, 键列表: list[tuple[str, str, str, str]],
) -> set[tuple[str, str, str, str]]:
    已存在: set[tuple[str, str, str, str]] = set()
    有效键 = [键 for 键 in 键列表 if 键[0] and 键[3]]
    for 起点 in range(0, len(有效键), _消息查重分块大小):
        分块 = 有效键[起点:起点 + _消息查重分块大小]
        占位符 = ",".join(["(%s,%s,%s,%s)"] * len(分块))
        游标.execute(
            f"SELECT 会话标识, 消息类型, appid, message_id FROM `{消息记录表名}` "
            f"WHERE (会话标识, 消息类型, appid, message_id) IN ({占位符})",
            tuple(值 for 键 in 分块 for 值 in 键),
        )
        for 行 in 游标.fetchall():
            键 = tuple(str(_行字段(行, i, 字段, 默认值="") or "")
                       for i, 字段 in enumerate(("会话标识", "消息类型", "appid", "message_id")))
            if 键[0] and 键[3]:
                已存在.add(键)
    return 已存在


def _清理范围条件(范围: dict[str, Any], *, 会话索引: bool = False) -> tuple[str, tuple[Any, ...]]:
    应用 = str(范围.get("appid") or "").strip()
    if not re.fullmatch(r"[0-9]{4,32}", 应用) or 范围.get("scope") not in {"chat", "bot"}:
        raise ValueError("invalid_cleanup_scope")
    # 普通等值供 MySQL 选择索引，二进制等值继续排除大小写或尾部空格不同的身份。
    条件, 参数 = "appid=%s AND BINARY appid=BINARY %s", (应用, 应用)
    if 范围["scope"] == "chat":
        类型, 会话 = str(范围.get("chat_type") or ""), str(范围.get("chat_id") or "").strip()
        if 类型 not in {"group", "user"} or not 会话 or len(会话) > 128:
            raise ValueError("invalid_cleanup_chat")
        类型列, 会话列 = ("chat_type", "conversation_id") if 会话索引 else ("消息类型", "会话标识")
        条件 += (f" AND {类型列}=%s AND {会话列}=%s"
               f" AND BINARY {类型列}=BINARY %s AND BINARY {会话列}=BINARY %s")
        参数 += (类型, 会话, 类型, 会话)
    return 条件, 参数


def 登记聊天记录清理边界(范围: dict[str, Any]) -> None:
    """成功提交后保留清理墓碑；迟到的队列和媒体更新只作为已处理跳过。"""
    _清理范围条件(范围)
    键 = (str(范围.get("database_key") or ""), str(范围["appid"]),
         str(范围.get("chat_type") or "") if 范围["scope"] == "chat" else "",
         str(范围.get("chat_id") or "") if 范围["scope"] == "chat" else "")
    原值 = _历史清理边界.get(键) or {}
    _历史清理边界[键] = {**范围,
        "cutoff_id": max(int(范围.get("cutoff_id") or 0), int(原值.get("cutoff_id") or 0)),
        "cutoff_order": max(int(范围.get("cutoff_order") or 0), int(原值.get("cutoff_order") or 0))}


def _记录已被清理(记录: dict[str, Any]) -> bool:
    if not _历史清理边界:
        return False
    数据库键 = 获取数据库初始化键()
    应用, 类型, 会话 = (str(记录.get(字段) or "") for 字段 in ("appid", "chat_type", "_session"))
    for 键 in ((数据库键, 应用, "", ""), (数据库键, 应用, 类型, 会话)):
        边界 = _历史清理边界.get(键)
        if not 边界:
            continue
        来源 = str(记录.get("history_origin") or "")
        顺序 = int(记录.get("history_order") or 0)
        数据库ID = int(记录.get("_history_db_id") or 0)
        if 来源 == 边界.get("origin") and 顺序 > int(边界.get("cutoff_order") or 0):
            continue
        if (not 来源 or (来源 == 边界.get("origin") and 顺序 <= int(边界.get("cutoff_order") or 0))
                or (数据库ID and 数据库ID <= int(边界.get("cutoff_id") or 0))):
            return True
    return False


def 预览聊天记录清理(范围: dict[str, Any]) -> dict[str, Any] | None:
    条件, 参数 = _清理范围条件(范围)
    连接 = _打开连接()
    if 连接 is None:
        return None
    try:
        with 连接.cursor() as 游标:
            来源 = str(范围.get("origin") or "")
            截止 = max(0, int(范围.get("cutoff_order") or 0))
            # 会话索引与消息同事务维护。就绪标志、最大主键、总数与越界检查必须在同一个快照。
            # 越界检查按 (history_origin, history_order) 定位，不逐行扫描消息正文表。
            索引条件, 索引参数 = _清理范围条件(范围, 会话索引=True)
            try:
                游标.execute(
                    f"SELECT COALESCE(MAX(last_id),0) AS cutoff_id,COALESCE(SUM(message_count),0) AS message_count, "
                    f"(SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s) AS ready, "
                    f"EXISTS(SELECT 1 FROM `{消息记录表名}` WHERE history_origin=%s AND history_order>%s "
                    f"AND BINARY history_origin=BINARY %s AND {条件}) AS has_newer "
                    f"FROM `{会话索引表名}` WHERE {索引条件}",
                    (会话索引就绪键, 来源, 截止, 来源, *参数, *索引参数),
                )
                行 = 游标.fetchone()
            except Exception as 异常:
                # 首次升级时摘要表或字段可能尚未创建，其它数据库错误不能被当成零条。
                if not 异常.args or 异常.args[0] not in (1054, 1146):
                    raise
                行 = None
            if (_行字段(行, 2, "ready") != "ready" or _行字段(行, 3, "has_newer", 默认值=1)
                    or bool(_行字段(行, 0, "cutoff_id")) != bool(_行字段(行, 1, "message_count"))):
                # 旧库尚未完成回填，或已有边界后的消息入库，回到原始精确统计。
                游标.execute(
                    f"SELECT COALESCE(MAX(id),0) AS cutoff_id,COUNT(*) AS message_count "
                    f"FROM `{消息记录表名}` WHERE {条件} AND NOT "
                    "(BINARY history_origin=BINARY %s AND history_order>%s)", (*参数, 来源, 截止),
                )
                行 = 游标.fetchone()
            if not 行:
                return None
            return {"cutoff_id": int(_行字段(行, 0, "cutoff_id", 默认值=0) or 0),
                    "database_count": int(_行字段(行, 1, "message_count", 默认值=0) or 0)}
    except Exception as 异常:
        logger.warning("聊天记录清理预览失败：错误类型=%s", type(异常).__name__)
        return None
    finally:
        _关闭连接(连接)


def 执行聊天记录清理(范围: dict[str, Any]) -> dict[str, Any] | None:
    """仅删除显式确认边界内的消息；摘要和未读状态在同一事务中更新。"""
    条件, 参数 = _清理范围条件(范围)
    with _历史清理写锁:
        连接 = _打开连接()
        if 连接 is None:
            return None
        try:
            with 连接.cursor() as 游标:
                游标.execute(
                    f"DELETE FROM `{消息记录表名}` WHERE {条件} AND "
                    "((id<=%s AND NOT (BINARY history_origin=BINARY %s AND history_order>%s)) "
                    "OR (BINARY history_origin=BINARY %s AND history_order<=%s))",
                    (*参数, max(0, int(范围.get("cutoff_id") or 0)), str(范围.get("origin") or ""),
                     max(0, int(范围.get("cutoff_order") or 0)), str(范围.get("origin") or ""),
                     max(0, int(范围.get("cutoff_order") or 0))),
                )
                删除数 = max(0, int(游标.rowcount or 0))
                索引条件, 索引参数 = _清理范围条件(范围, 会话索引=True)
                游标.execute(f"DELETE FROM `{会话索引表名}` WHERE {索引条件}", 索引参数)
                游标.execute(
                    f"INSERT INTO `{会话索引表名}` (appid,chat_type,conversation_id,last_id,last_ts,message_count) "
                    "SELECT m.appid,m.消息类型,m.会话标识,m.id,m.ts,s.message_count "
                    f"FROM `{消息记录表名}` m JOIN (SELECT MAX(id) AS last_id,COUNT(*) AS message_count "
                    f"FROM `{消息记录表名}` WHERE {条件} GROUP BY BINARY appid,BINARY 消息类型,BINARY 会话标识) s ON m.id=s.last_id",
                    参数,
                )
                游标.execute(f"SELECT appid,chat_type,conversation_id,message_count FROM `{会话索引表名}` "
                           f"WHERE {索引条件}", 索引参数)
                剩余会话 = [{"appid": str(_行字段(行, 0, "appid", 默认值="") or ""),
                         "chat_type": str(_行字段(行, 1, "chat_type", 默认值="") or ""),
                         "chat_id": str(_行字段(行, 2, "conversation_id", 默认值="") or ""),
                         "count": int(_行字段(行, 3, "message_count", 默认值=0) or 0)}
                        for 行 in (游标.fetchall() or [])]
                状态表 = _运行状态表名()
                游标.execute(f"SELECT state_key FROM `{状态表}` WHERE namespace=%s", ("msg_console_unread",))
                for 行 in 游标.fetchall() or []:
                    原键 = str(_行字段(行, 0, "state_key", 默认值="") or "")
                    try:
                        键 = json.loads(原键)
                    except (TypeError, ValueError):
                        continue
                    if (not isinstance(键, list) or len(键) != 3 or str(键[0]) != 范围["appid"]
                            or (范围["scope"] == "chat" and 键[1:] != [范围["chat_type"], 范围["chat_id"]])):
                        continue
                    游标.execute(f"DELETE FROM `{状态表}` WHERE namespace=%s AND BINARY state_key=BINARY %s",
                               ("msg_console_unread", 原键))
            连接.commit()
            登记聊天记录清理边界(范围)
            if 范围["scope"] == "chat":
                _丢弃会话预览(范围["appid"], 范围["chat_type"], 范围["chat_id"])
            else:
                _丢弃会话预览(范围["appid"], "", "")
            return {"database_deleted_count": 删除数, "conversations": 剩余会话,
                    "remaining_count": sum(项["count"] for 项 in 剩余会话)}
        except Exception as 异常:
            try:
                连接.rollback()
            except Exception:
                pass
            logger.warning("聊天记录清理事务失败：错误类型=%s", type(异常).__name__)
            return None
        finally:
            _关闭连接(连接)


def _写入消息记录(记录: dict[str, Any]) -> bool:
    with _历史清理写锁:
        return _实际写入消息记录(记录)


def _实际写入消息记录(记录: dict[str, Any]) -> bool:
    if _记录已被清理(记录):
        return True
    if not _筛选有效消息标识记录([记录]):
        return True
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            会话标识, 类型, 应用, 消息ID = _消息记录去重键(记录)
            if 消息ID:
                游标.execute(
                    f"SELECT id FROM `{消息记录表名}` WHERE 会话标识=%s AND 消息类型=%s AND appid=%s AND message_id=%s LIMIT 1",
                    (会话标识, 类型, 应用, 消息ID),
                )
                已有行 = 游标.fetchone()
                if 已有行:
                    游标.execute(_消息更新SQL, _消息更新参数(记录))
                    最后消息ID = int(_行字段(已有行, 0, "id", 默认值=0) or 0)
                    游标.execute(
                        f"SELECT ts FROM `{消息记录表名}` WHERE id=%s LIMIT 1",
                        (最后消息ID,),
                    )
                    时间行 = 游标.fetchone()
                    参数 = _消息写入参数(记录)
                    _写入会话索引(
                        游标,
                        会话标识,
                        str(参数[1] or "group"),
                        最后消息ID,
                        int(_行字段(时间行, 0, "ts", 默认值=0) or 0),
                        0,
                        应用,
                    )
                    连接.commit()
                    _丢弃会话预览(应用, 类型, 会话标识)
                    return True
            参数 = _消息写入参数(记录)
            游标.execute(_消息写入SQL, 参数)
            _写入会话索引(
                游标,
                会话标识,
                str(参数[1] or "group"),
                int(getattr(游标, "lastrowid", 0) or 0),
                int(参数[8] or 0),
                1,
                应用,
            )
        连接.commit()
        return True
    except Exception as exc:
        logger.warning(
            "消息记录 MySQL 写入失败：错误类型=%s，详情=%s",
            type(exc).__name__,
            str(exc)[:600],
        )
        return False
    finally:
        _关闭连接(连接)


def 写入消息(记录: dict[str, Any]) -> bool:
    """返回是否已处理；无效标识明确拒绝，数据库失败返回False以便重试。"""
    if not 记录 or not 记录.get("_session"):
        return False
    if not _MySQL可用():
        return False
    return _写入消息记录(记录)


def 批量读取引用消息(
    会话标识: str, 消息标识列表: list[str], 类型: str = "group", appid: str = "",
) -> list[dict[str, Any]]:
    """一次补读当前会话最多 100 条引用目标，不扫描或返回其它群/应用记录。"""
    会话标识 = str(会话标识 or "").strip()
    类型 = str(类型 or "").strip()
    appid = str(appid or "").strip()
    标识列表 = list(dict.fromkeys(_规范消息ID(项) for 项 in (消息标识列表 or []) if _规范消息ID(项)))[:100]
    if not 会话标识 or 类型 not in {"group", "user"} or not 标识列表 or not _MySQL可用():
        return []
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return []
    try:
        占位符 = ",".join("%s" for _ in 标识列表)
        # 两个标识各走自己的索引，避免优化器放弃 index_merge 时扫描整个群。
        # 先按主键去重、限量，再读取原文和媒体；旧库不区分大小写时也要精确核对。
        条件 = (
            "会话标识=%s AND 消息类型=%s AND appid=%s "
            "AND BINARY 会话标识=BINARY %s AND BINARY 消息类型=BINARY %s AND BINARY appid=BINARY %s"
        )
        参数 = (会话标识, 类型, appid, 会话标识, 类型, appid, *标识列表, *标识列表)
        分支 = [
            f"(SELECT id FROM `{消息记录表名}` FORCE INDEX ({索引}) WHERE {条件} "
            f"AND {列} IN ({占位符}) AND BINARY {列} IN ({占位符}) ORDER BY id DESC LIMIT 100)"
            for 列, 索引 in (("message_id", "idx_msg_records_session_message"), ("refidx", "idx_msg_records_scope_refidx"))
        ]
        with 连接.cursor() as 游标:
            return _读取历史投影(
                游标, f"FROM ({' UNION '.join(分支)} ORDER BY id DESC LIMIT 100) AS refs "
                f"JOIN `{消息记录表名}` USING (id) ORDER BY id DESC",
                参数 * 2, 引用目标=True,
            )
    except Exception as 异常:
        logger.debug("消息记录 MySQL 引用目标读取失败：错误类型=%s", type(异常).__name__)
        return []
    finally:
        _关闭连接(连接)


def 读取引用定位窗口(
    会话标识: str, 会话类型: str, appid: str, 上限: int = 100,
    引用标识: str = "", before_id: int = 0, after_id: int = 0, *, 仅撤回: bool = False,
) -> dict[str, Any] | None:
    """按完整作用域定位原消息及相邻页，或读取已撤回消息；不回退其它会话。"""
    if not _MySQL可用():
        return None
    上限 = max(1, min(100, int(上限)))
    before_id, after_id = max(0, int(before_id or 0)), max(0, int(after_id or 0))
    if not 会话标识 or 会话类型 not in {"group", "user"} or (before_id and after_id):
        raise ValueError("invalid history window")
    连接 = _打开连接()
    if 连接 is None:
        raise RuntimeError("history storage unavailable")
    # 普通等值条件用于索引，BINARY 再排除不区分大小写/尾空格的旧表排序规则。
    作用域 = (
        "会话标识=%s AND 消息类型=%s AND appid=%s "
        "AND BINARY 会话标识=BINARY %s AND BINARY 消息类型=BINARY %s "
        "AND BINARY appid=BINARY %s"
    )
    参数 = (会话标识, 会话类型, appid, 会话标识, 会话类型, appid)
    if 仅撤回:
        作用域 += " AND recalled=1"
        来源占位 = ",".join("%s" for _ in 本地系统消息来源)
        作用域 += f" AND COALESCE(source,'') NOT IN ({来源占位})"
        参数 += 本地系统消息来源
        for 前缀 in 本地系统消息编号前缀:
            作用域 += " AND COALESCE(message_id,'') NOT LIKE %s"
            参数 += (前缀 + "%",)
    try:
        with 连接.cursor() as 游标:
            def 读取邻页(边界: int, 方向: str, 数量: int) -> list[dict[str, Any]]:
                比较符, 排序 = ("<", "DESC") if 方向 == "before" else (">", "ASC")
                边界条件 = f" AND id {比较符} %s" if 边界 else ""
                邻页参数 = (*参数, 边界, 数量) if 边界 else (*参数, 数量)
                return _读取历史投影(
                    游标, f"FROM `{消息记录表名}` WHERE {作用域}{边界条件} ORDER BY id {排序} LIMIT %s",
                    邻页参数,
                )

            目标: dict[str, Any] = {}
            if 引用标识:
                候选: dict[int, dict[str, Any]] = {}
                # 分开查询使 message_id/refidx 各自使用索引，不用 OR 扫描整段历史。
                for 字段 in ("message_id", "refidx"):
                    游标.execute(
                        # 先按完整身份去重，避免两条重复行挡住第三条冲突身份。
                        f"SELECT MAX(id) AS located_id FROM `{消息记录表名}` WHERE {作用域} "
                        f"AND {字段}=%s AND BINARY {字段}=BINARY %s "
                        "GROUP BY BINARY COALESCE(NULLIF(message_id,''),refidx) "
                        "ORDER BY located_id DESC LIMIT 2",
                        (*参数, 引用标识, 引用标识),
                    )
                    候选ID = [int(_行字段(行, 0, "located_id", 默认值=0) or 0) for 行 in (游标.fetchall() or [])]
                    if not 候选ID:
                        continue
                    占位 = ",".join("%s" for _ in 候选ID)
                    for 记录 in _读取历史投影(
                        游标, f"FROM `{消息记录表名}` WHERE {作用域} AND id IN ({占位}) LIMIT 2",
                        (*参数, *候选ID),
                    ):
                        if 引用标识 in {记录.get("message_id"), 记录.get("refidx")}:
                            候选[int(记录["id"])] = 记录
                身份 = {项.get("message_id") or 项.get("refidx") for 项 in 候选.values()}
                if len(身份) != 1:
                    return {"messages": [], "found": False, "failure": "conflict" if 身份 else "not_found"}
                目标 = 候选[max(候选)]
                前数 = min(上限 // 2, 上限 - 1)
                后数 = 上限 - 前数 - 1
                之前 = 读取邻页(目标["id"], "before", 前数 + 1)
                之后 = 读取邻页(目标["id"], "after", 后数 + 1)
                记录列表 = list(reversed(之前[:前数])) + [目标] + 之后[:后数]
                有更早, 有更新 = len(之前) > 前数, len(之后) > 后数
            elif 仅撤回 and not before_id and not after_id:
                记录列表 = 读取邻页(0, "before", 上限 + 1)
                有更早, 有更新 = len(记录列表) > 上限, False
                记录列表 = list(reversed(记录列表[:上限]))
            else:
                if not before_id and not after_id:
                    raise ValueError("missing history window cursor")
                向后 = bool(after_id)
                记录列表 = 读取邻页(after_id or before_id, "after" if 向后 else "before", 上限 + 1)
                更多 = len(记录列表) > 上限
                记录列表 = 记录列表[:上限]
                if not 向后:
                    记录列表.reverse()
                边界 = (记录列表[0]["id"] if 向后 else 记录列表[-1]["id"]) if 记录列表 else (after_id or before_id)
                游标.execute(
                    f"SELECT id FROM `{消息记录表名}` WHERE {作用域} "
                    f"AND id {'<' if 向后 else '>'} %s LIMIT 1",
                    (*参数, 边界),
                )
                反向有记录 = 游标.fetchone() is not None
                有更早, 有更新 = (反向有记录, 更多) if 向后 else (更多, 反向有记录)
        return {
            "messages": 记录列表, "found": True,
            "has_more": 有更早, "has_newer": 有更新,
            "located_message_id": str(目标.get("message_id") or ""),
            "located_refidx": str(目标.get("refidx") or ""),
        }
    finally:
        _关闭连接(连接)


_图床存储错误分类 = frozenset({
    "configuration", "dependency", "dns", "timeout", "network", "tls", "tls_required",
    "tls_unavailable", "authentication", "host_denied", "permission", "database_missing",
    "auth_plugin", "server_busy", "schema", "invalid_data", "unavailable", "unknown",
})


class 图床状态存储错误(RuntimeError):
    """只传递固定分类及数字码，不保留数据库异常原文或连接参数。"""
    def __init__(self, operation: str, stage: str, category: str = "unknown",
                 mysql_code: int | None = None, source_error_type: str = "RuntimeError"):
        self.operation = operation if operation in {"read", "update", "restore"} else "read"
        self.stage = stage if stage in {"config", "connect", "query", "decode"} else "query"
        self.category = category if category in _图床存储错误分类 else "unknown"
        self.mysql_code = mysql_code if type(mysql_code) is int else None
        self.source_error_type = (
            source_error_type if isinstance(source_error_type, str)
            and len(source_error_type) <= 64 and source_error_type.isidentifier() else "Error"
        )
        super().__init__("imgbed_archive_unavailable")


def _图床存储错误(operation: str, stage: str, error: Exception) -> 图床状态存储错误:
    if isinstance(error, 图床状态存储错误):
        return error
    错误码 = None
    for 值 in (getattr(error, "mysql_code", None), getattr(error, "errno", None),
               error.args[0] if error.args else None):
        if type(值) is int:
            错误码 = 值
            break
    分类 = "unknown"
    try:
        from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

        分类, 关联码 = 运行状态数据库._分类数据库连接异常(error)
        if 错误码 is None and type(关联码) is int:
            错误码 = 关联码
    except Exception:
        pass
    if 错误码 in {1054, 1064, 1146, 1253, 1273, 1305}:
        分类 = "schema"
    elif 错误码 in {1264, 1292, 1366, 1406, 3140, 3141}:
        分类 = "invalid_data"
    elif isinstance(error, (TypeError, ValueError, UnicodeError, RecursionError, OverflowError)):
        分类 = "invalid_data"
    return 图床状态存储错误(operation, stage, 分类, 错误码, type(error).__name__)


def _打开图床状态连接(*, 批次读取: bool = False) -> Any:
    """图床必须区分连接故障，不能把真实错误码吞成无连接。"""
    原有覆盖 = hasattr(_数据库线程配置, "严格读取")
    原有值 = getattr(_数据库线程配置, "严格读取", False)
    _数据库线程配置.严格读取 = True
    try:
        return _打开连接(批次读取=批次读取)
    finally:
        if 原有覆盖:
            _数据库线程配置.严格读取 = 原有值
        else:
            del _数据库线程配置.严格读取


def _图床归档查询条件(
    会话标识: str, 消息ID: str, 类型: str, 媒体索引: int,
    appid: str, history_origin: str, history_order: int,
) -> tuple[str, tuple[Any, ...]]:
    if (
        not isinstance(会话标识, str) or not 会话标识.strip() or len(会话标识) > 128
        or 类型 not in {"group", "user"} or not isinstance(appid, str)
        or (appid and not re.fullmatch(r"[0-9]{4,32}", appid))
        or not isinstance(媒体索引, int) or isinstance(媒体索引, bool) or not 0 <= 媒体索引 < 10000
    ):
        raise ValueError("invalid_imgbed_archive_scope")
    编号 = _完整写入消息ID(消息ID)
    字段 = ["会话标识", "消息类型", "appid"]
    参数: tuple[Any, ...] = (会话标识.strip(), 类型, appid)
    历史有效 = (
        isinstance(history_origin, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,32}", history_origin)
        and type(history_order) is int and history_order > 0
    )
    if 历史有效:
        字段.append("history_origin")
        参数 = (*参数, history_origin)
        后缀, 后缀参数 = " AND history_order=%s", (history_order,)
    elif 编号:
        字段.append("message_id")
        参数 = (*参数, 编号)
        后缀, 后缀参数 = "", ()
    else:
        raise ValueError("invalid_imgbed_archive_history")
    # 普通等值保留复合索引入口，再按原字节核对，兼容不区分大小写的库排序规则。
    条件 = " AND ".join(f"{列}=%s" for 列 in 字段) + 后缀
    精确条件 = " AND ".join(f"BINARY {列}=BINARY %s" for 列 in 字段)
    return 条件 + " AND " + 精确条件, (*参数, *后缀参数, *参数)


def _图床归档查询候选(
    会话标识: str, 消息ID: str, 类型: str, 媒体索引: int,
    appid: str, history_origin: str, history_order: int,
) -> list[tuple[str, tuple[Any, ...]]]:
    首选 = _图床归档查询条件(会话标识, 消息ID, 类型, 媒体索引, appid, history_origin, history_order)
    候选 = [首选]
    if "history_order=%s" in 首选[0] and _完整写入消息ID(消息ID):
        # 重启后重复投递可带新接收序号；只有历史身份完全缺行才查独立的官方消息身份。
        候选.append(_图床归档查询条件(会话标识, 消息ID, 类型, 媒体索引, appid, "", 0))
    return 候选


def _读取图床匹配行(游标: Any, 字段: str, 查询候选: list[tuple[str, tuple[Any, ...]]], *, 锁定: bool = False) -> Any:
    for 条件, 参数 in 查询候选:
        游标.execute(
            f"SELECT {字段} FROM `{消息记录表名}` WHERE {条件} LIMIT 2" + (" FOR UPDATE" if 锁定 else ""),
            参数,
        )
        行列表 = 游标.fetchall()
        if 行列表:
            # 多行或已匹配后的状态/来源冲突由调用方拒绝，不能转查另一身份。
            return 行列表
    return ()


def _图床归档JSON(归档: Any) -> str:
    """归档仅接受普通 JSON 元数据，凭据不能混入内部记录。"""
    def 检查(值: Any, 深度: int = 0) -> None:
        if 深度 > 16:
            raise ValueError("invalid_imgbed_archive_json")
        if isinstance(值, dict):
            for 键, 内容 in 值.items():
                if not isinstance(键, str):
                    raise ValueError("invalid_imgbed_archive_json")
                if 键 == "token_fingerprint":
                    if not isinstance(内容, str) or not re.fullmatch(r"[0-9a-f]{64}", 内容):
                        raise ValueError("invalid_imgbed_archive_fingerprint")
                    continue
                规范键 = unicodedata.normalize("NFKC", 键).casefold()
                if any(词 in 规范键 for 词 in (
                    "password", "passwd", "token", "cookie", "authorization", "secret", "credential",
                    "access_key", "api_key", "apikey", "密码", "口令", "令牌", "票据", "密钥", "凭据",
                )):
                    raise ValueError("invalid_imgbed_archive_field")
                检查(内容, 深度 + 1)
        elif isinstance(值, list):
            for 项目 in 值:
                检查(项目, 深度 + 1)
        elif 值 is not None and type(值) not in {str, int, float, bool}:
            raise ValueError("invalid_imgbed_archive_json")

    if not isinstance(归档, dict):
        raise ValueError("invalid_imgbed_archive_json")
    检查(归档)
    编码 = json.dumps(归档, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
    if len(编码.encode("utf-8")) > 64 * 1024:
        raise ValueError("invalid_imgbed_archive_size")
    return 编码


def _图床归档媒体(原文: Any, 媒体索引: int) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    if isinstance(原文, bytes):
        原文 = 原文.decode("utf-8")
    媒体 = json.loads(原文) if isinstance(原文, str) else 原文
    if not isinstance(媒体, dict):
        raise ValueError("invalid_imgbed_archive_media")
    项目列表 = 媒体.get("items")
    if isinstance(项目列表, list) and 项目列表:
        项目 = 项目列表[媒体索引] if 媒体索引 < len(项目列表) else None
    else:
        项目 = 媒体 if 媒体索引 == 0 else None
    if not isinstance(项目, dict):
        raise ValueError("invalid_imgbed_archive_index")
    归档列表 = 媒体.get("_imgbed_archives", {})
    if not isinstance(归档列表, dict):
        raise ValueError("invalid_imgbed_archive_map")
    return 媒体, 项目, 归档列表


def 读取消息图床归档(
    会话标识: str, 消息ID: str, 类型: str, 媒体索引: int = 0,
    *, appid: str = "", history_origin: str = "", history_order: int = 0,
) -> dict[str, Any] | None:
    """读取现有消息原索引的图床状态；读取故障不能冒充尚未上传。"""
    连接 = None
    阶段 = "config"
    错误 = None
    try:
        查询候选 = _图床归档查询候选(会话标识, 消息ID, 类型, 媒体索引, appid, history_origin, history_order)
        if not _MySQL可用():
            raise 图床状态存储错误("read", 阶段, "configuration")
        阶段 = "connect"
        if (连接 := _打开图床状态连接()) is None:
            raise 图床状态存储错误("read", 阶段, "unavailable")
        阶段 = "query"
        with 连接.cursor() as 游标:
            行列表 = _读取图床匹配行(游标, "media", 查询候选)
        if not 行列表:
            return None
        if len(行列表) != 1:
            raise 图床状态存储错误("read", "decode", "invalid_data")
        阶段 = "decode"
        _, _, 归档列表 = _图床归档媒体(_行字段(行列表[0], 0, "media", 默认值="{}"), 媒体索引)
        if str(媒体索引) not in 归档列表:
            return None
        return json.loads(_图床归档JSON(归档列表[str(媒体索引)]))
    except Exception as exc:
        错误 = _图床存储错误("read", 阶段, exc)
    finally:
        _关闭连接(连接)
    raise 错误 from None


def 更新消息图床归档(
    会话标识: str, 消息ID: str, 类型: str, 媒体索引: int, 原归档: Any, 新归档: Any,
    *, 原记录: Any = None, appid: str = "", history_origin: str = "", history_order: int = 0,
    expected_source: str = "",
) -> str:
    """锁行 CAS 一个原附件索引，不新建消息、不覆盖其它附件或原 QQ 地址。"""
    try:
        查询候选 = _图床归档查询候选(会话标识, 消息ID, 类型, 媒体索引, appid, history_origin, history_order)
        新编码 = _图床归档JSON(新归档)
        旧编码 = _图床归档JSON(原归档) if 原归档 is not None else None
        if not isinstance(expected_source, str):
            return "conflict"
        if 原记录 is not None:
            if not isinstance(原记录, dict):
                return "conflict"
            for 字段, 预期 in (("_session", 会话标识.strip()), ("chat_type", 类型), ("appid", appid)):
                if 字段 in 原记录 and 原记录[字段] != 预期:
                    return "conflict"
            if 消息ID and 原记录.get("message_id") and _完整写入消息ID(原记录["message_id"]) != _完整写入消息ID(消息ID):
                return "conflict"
    except (TypeError, ValueError, UnicodeError, RecursionError):
        return "conflict"
    连接 = None
    阶段 = "config"
    错误 = None
    try:
        with _历史清理写锁:
            if isinstance(原记录, dict) and _记录已被清理(原记录):
                return "missing"
            if not _MySQL可用():
                raise 图床状态存储错误("update", 阶段, "configuration")
            阶段 = "connect"
            if (连接 := _打开图床状态连接()) is None:
                raise 图床状态存储错误("update", 阶段, "unavailable")
            阶段 = "query"
            with 连接.cursor() as 游标:
                行列表 = _读取图床匹配行(游标, "id, media, history_origin, history_order", 查询候选, 锁定=True)
                if len(行列表) != 1:
                    连接.rollback()
                    return "missing" if not 行列表 else "conflict"
                行 = 行列表[0]
                清理记录 = {"_session": 会话标识.strip(), "chat_type": 类型, "appid": appid,
                        "_history_db_id": int(_行字段(行, 0, "id", 默认值=0)),
                        "history_origin": _行字段(行, 2, "history_origin", 默认值=""),
                        "history_order": _行字段(行, 3, "history_order", 默认值=0)}
                if _记录已被清理(清理记录):
                    连接.rollback()
                    return "missing"
                阶段 = "decode"
                try:
                    媒体, 项目, 归档列表 = _图床归档媒体(_行字段(行, 1, "media", 默认值="{}"), 媒体索引)
                    当前归档 = 归档列表.get(str(媒体索引))
                    if (旧编码 is None and str(媒体索引) in 归档列表) or (
                        旧编码 is not None and _图床归档JSON(当前归档) != 旧编码
                    ):
                        连接.rollback()
                        return "conflict"
                    来源 = [项目[字段] for 字段 in ("src", "url", "download_url")
                          if isinstance(项目.get(字段), str) and 项目[字段]]
                    if expected_source and not any(
                        expected_source == 地址 or expected_source == "sha256:" + hashlib.sha256(地址.encode("utf-8")).hexdigest()
                        for 地址 in 来源
                    ):
                        连接.rollback()
                        return "conflict"
                except (TypeError, ValueError, UnicodeError, RecursionError):
                    连接.rollback()
                    return "conflict"
                归档列表[str(媒体索引)] = json.loads(新编码)
                媒体["_imgbed_archives"] = 归档列表
                阶段 = "query"
                游标.execute(f"UPDATE `{消息记录表名}` SET media=%s WHERE id=%s",
                        (json.dumps(媒体, ensure_ascii=False, allow_nan=False), 清理记录["_history_db_id"]))
            连接.commit()
            return "updated"
    except Exception as exc:
        if 连接 is not None:
            try:
                连接.rollback()
            except Exception:
                pass
        错误 = _图床存储错误("update", 阶段, exc)
    finally:
        _关闭连接(连接)
    raise 错误 from None


_图床恢复字段 = (
    "id", "会话标识", "消息类型", "appid", "message_id", "timestamp", "ts", "is_self",
    "source", "media", "history_origin", "history_order",
)


def _图床恢复行(行: Any, 编号: int) -> dict[str, Any] | None:
    值 = {字段: _行字段(行, 索引, 字段, 默认值=None) for 索引, 字段 in enumerate(_图床恢复字段)}
    原媒体 = 值["media"]
    媒体 = json.loads(原媒体) if isinstance(原媒体, (str, bytes, bytearray)) else 原媒体
    if not isinstance(媒体, dict) or not isinstance(媒体.get("_imgbed_archives"), dict):
        return None
    会话 = str(值["会话标识"] or "").strip()
    类型 = str(值["消息类型"] or "")
    appid = str(值["appid"] or "")
    if not 会话 or len(会话) > 128 or 类型 not in {"group", "user"} or not re.fullmatch(r"[0-9]{4,32}", appid):
        return None

    def 整数(内容: Any) -> int:
        try:
            return int(内容 or 0) if not isinstance(内容, bool) else 0
        except (TypeError, ValueError, OverflowError):
            return 0

    return {
        "id": 编号, "_history_db_id": 编号, "_session": 会话, "chat_type": 类型, "appid": appid,
        "message_id": _规范消息ID(值["message_id"]), "timestamp": str(值["timestamp"] or ""),
        "ts": 整数(值["ts"]), "is_self": str(值["is_self"] or "0") in {"1", "true", "True"},
        "source": str(值["source"] or ""), "media": 媒体,
        "history_origin": str(值["history_origin"] or ""), "history_order": 整数(值["history_order"]),
    }


def 列出待处理图床消息(*, after_id: int = 0, limit: int = 200) -> dict[str, Any]:
    """在图床专用执行器中复用短时空闲的只读连接，不借用写事务。"""
    from 功能文件.管理功能.基础功能.数据存储 import 运行状态数据库

    with 运行状态数据库.消息查询批次():
        return _读取图床恢复页(after_id, limit)


def _读取图床恢复页(after_id: int, limit: int) -> dict[str, Any]:
    """先按主键扫描有界原始页，再筛图床状态；空匹配页也必须推进扫描游标。"""
    连接 = None
    阶段 = "config"
    错误 = None
    try:
        if (
            not isinstance(after_id, int) or isinstance(after_id, bool) or after_id < 0
            or not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0
        ):
            raise ValueError("invalid_imgbed_archive_cursor")
        上限 = min(limit, 200)
        if not _MySQL可用():
            raise 图床状态存储错误("restore", 阶段, "configuration")
        阶段 = "connect"
        if (连接 := _打开图床状态连接(批次读取=True)) is None:
            raise 图床状态存储错误("restore", 阶段, "unavailable")
        阶段 = "query"
        with 连接.cursor() as 游标:
            游标.execute(
                f"SELECT id, media FROM `{消息记录表名}` WHERE id>%s ORDER BY id ASC LIMIT %s",
                (after_id, 上限 + 1),
            )
            行列表 = 游标.fetchall()
            阶段 = "decode"
            扫描游标 = after_id
            待查 = []
            for 行 in 行列表[:上限]:
                编号 = _行字段(行, 0, "id", 默认值=0)
                if type(编号) is not int or 编号 <= 扫描游标:
                    raise 图床状态存储错误("restore", 阶段, "invalid_data")
                扫描游标 = 编号
                原文 = _行字段(行, 1, "media")
                # 普通文本消息不需要回传身份等十个字段。兼容键名含 JSON Unicode 转义的旧记录。
                if 原文 and (not isinstance(原文, str) or "_imgbed_archives" in 原文 or "\\u" in 原文):
                    待查.append(编号)
            if not 待查:
                return {"records": [], "next_id": 扫描游标, "has_more": len(行列表) > 上限}
            阶段 = "query"
            占位 = ",".join(["%s"] * len(待查))
            游标.execute(
                f"SELECT {', '.join(_图床恢复字段)} FROM `{消息记录表名}` WHERE id IN ({占位}) ORDER BY id",
                tuple(待查),
            )
            归档行 = 游标.fetchall()
        阶段 = "decode"
        记录列表 = []
        for 行 in 归档行:
            编号 = _行字段(行, 0, "id", 默认值=0)
            if type(编号) is not int or 编号 not in 待查:
                raise 图床状态存储错误("restore", 阶段, "invalid_data")
            try:
                记录 = _图床恢复行(行, 编号)
            except (TypeError, ValueError, UnicodeError, RecursionError, OverflowError):
                # 损坏媒体不能阻断后面的状态；主键仍按实际扫描行前进。
                continue
            if 记录 is not None:
                记录列表.append(记录)
        return {"records": 记录列表, "next_id": 扫描游标, "has_more": len(行列表) > 上限}
    except Exception as exc:
        错误 = _图床存储错误("restore", 阶段, exc)
    finally:
        _关闭连接(连接)
    raise 错误 from None


def 批量写入消息(记录列表: list[dict[str, Any]]) -> bool:
    with _历史清理写锁:
        return _实际批量写入消息(记录列表)


def _实际批量写入消息(记录列表: list[dict[str, Any]]) -> bool:
    """使用单连接、单事务批量写入消息，供异步持久化队列调用。"""
    有效记录 = [记录 for 记录 in (记录列表 or []) if 记录 and 记录.get("_session")]
    if not 有效记录 or not _MySQL可用():
        return False
    有效记录 = [记录 for 记录 in 有效记录 if not _记录已被清理(记录)]
    if not 有效记录:
        return True
    去重记录: list[dict[str, Any]] = []
    已见索引: dict[tuple[str, str, str, str], int] = {}
    for 记录 in _筛选有效消息标识记录(有效记录):
        键 = _消息记录去重键(记录)
        消息ID = 键[3]
        if 消息ID and 键 in 已见索引:
            去重记录[已见索引[键]] = 记录
            continue
        if 消息ID:
            已见索引[键] = len(去重记录)
        去重记录.append(记录)
    if not 去重记录:
        # 永久无效项已明确拒绝；返回已处理，释放队列，不能阻塞后续消息。
        return True
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            记录键列表 = [(记录, _消息记录去重键(记录)) for 记录 in 去重记录]
            已存在 = _批量读取已存在消息键(
                游标,
                [键 for _, 键 in 记录键列表],
            )
            待更新记录 = [记录 for 记录, 键 in 记录键列表 if 键[3] and 键 in 已存在]
            待写入记录 = [记录 for 记录, 键 in 记录键列表 if not 键[3] or 键 not in 已存在]
            待更新 = [_消息更新参数(记录) for 记录 in 待更新记录]
            待写入 = [_消息写入参数(记录) for 记录 in 待写入记录]
            if 待更新:
                游标.executemany(_消息更新SQL, 待更新)
            if 待写入:
                游标.executemany(_消息写入SQL, 待写入)
                _同步批量会话索引(游标, 待写入)
        连接.commit()
        for 会话, 类型, 应用 in {键[:3] for 键 in 已存在}:
            _丢弃会话预览(应用, 类型, 会话)
        return True
    except Exception as exc:
        try:
            连接.rollback()
        except Exception:
            pass
        logger.warning(
            "消息记录 MySQL 批量写入失败：数量=%d，错误类型=%s",
            len(去重记录),
            type(exc).__name__,
        )
        return False
    finally:
        _关闭连接(连接)


def 标记消息撤回(会话标识: str, message_id: str) -> bool:
    会话标识 = str(会话标识 or "")
    message_id = _规范消息ID(message_id)
    if not message_id or not _MySQL可用():
        return False
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"UPDATE `{消息记录表名}` SET recalled=1 WHERE 会话标识=%s AND message_id=%s",
                (会话标识, message_id),
            )
            已更新 = int(getattr(游标, "rowcount", 0) or 0)
        连接.commit()
        return 已更新 > 0
    except Exception as exc:
        logger.warning("消息记录 MySQL 撤回标记失败：错误类型=%s", type(exc).__name__)
        return False
    finally:
        _关闭连接(连接)


def 读取群成员移除状态快照() -> dict[str, Any]:
    """读取当前数据库的成员状态；状态键另含认证 AppID、群和成员身份。"""
    if not _MySQL可用():
        return {}
    连接 = _打开连接()
    if 连接 is None:
        return {}
    try:
        with 连接.cursor() as 游标:
            游标.execute(f"SELECT state_key,state_value FROM `{_运行状态表名()}` WHERE namespace=%s", (群成员状态命名空间,))
            return {str(_行字段(行, 0, "state_key")): _行字段(行, 1, "state_value") for 行 in 游标.fetchall() or ()}
    finally:
        _关闭连接(连接)


def 写入群成员移除状态(状态: dict[str, Any]) -> dict[str, Any] | None:
    """锁定单成员运行状态，迟到的移除或活动不能覆盖更新的状态墓碑。"""
    if not isinstance(状态, dict) or not _MySQL可用():
        return None
    身份 = [str(状态.get(字段) or "").strip() for 字段 in ("appid", "group_id", "member_id")]
    版本 = 状态.get("member_state_version")
    if (not re.fullmatch(r"[0-9]{4,32}", 身份[0]) or not all(身份)
            or type(版本) is not int or not 0 < 版本 < 2**53
            or type(状态.get("member_removed")) is not bool):
        return None
    键 = hashlib.sha256(json.dumps(身份, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    编码 = json.dumps(状态, ensure_ascii=False, separators=(",", ":"))
    连接 = _打开连接()
    if 连接 is None:
        return None
    try:
        连接.begin()
        with 连接.cursor() as 游标:
            表 = _运行状态表名()
            游标.execute(f"INSERT IGNORE INTO `{表}` (namespace,state_key,state_value,updated_at) VALUES (%s,%s,%s,%s)",
                       (群成员状态命名空间, 键, 编码, int(time.time())))
            游标.execute(f"SELECT state_value FROM `{表}` WHERE namespace=%s AND state_key=%s FOR UPDATE", (群成员状态命名空间, 键))
            行 = 游标.fetchone()
            已存 = json.loads(str(_行字段(行, 0, "state_value", 默认值="{}")))
            if not isinstance(已存, dict) or [已存.get(字段) for 字段 in ("appid", "group_id", "member_id")] != 身份:
                连接.rollback()
                return None
            原版本 = 已存.get("member_state_version")
            if type(原版本) is not int:
                连接.rollback()
                return None
            if 版本 > 原版本 or (版本 == 原版本 and 状态["member_removed"] and not 已存.get("member_removed")):
                游标.execute(f"UPDATE `{表}` SET state_value=%s,updated_at=%s WHERE namespace=%s AND state_key=%s",
                           (编码, int(time.time()), 群成员状态命名空间, 键))
                已存 = 状态
        连接.commit()
        return dict(已存)
    except Exception as 异常:
        连接.rollback()
        logger.warning("群成员移除状态保存失败：错误类型=%s", type(异常).__name__)
        return None
    finally:
        _关闭连接(连接)


def 标记作用域消息撤回(会话标识: str, message_id: str, appid: str, 类型: str) -> bool:
    """使用会话与消息索引定位，再精确区分机器人、会话类型及大小写。"""
    if 类型 not in {"group", "user"} or not appid or not 会话标识 or not message_id or not _MySQL可用():
        return False
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"UPDATE `{消息记录表名}` SET recalled=1 WHERE 会话标识=%s AND message_id=%s "
                "AND BINARY 会话标识=BINARY %s AND BINARY message_id=BINARY %s "
                "AND BINARY appid=BINARY %s AND BINARY 消息类型=BINARY %s",
                (会话标识, message_id, 会话标识, message_id, appid, 类型),
            )
        连接.commit()
        return True
    finally:
        _关闭连接(连接)


def _读取群成员撤回邻域(
    游标, 查询, 参数, 会话标识, 用户标识, appid, 锚点消息ID, 缓存位置, 接收来源, 每侧,
):
    """按本群成员的同一条消息定位，不按页码或浏览器提供的时间划界。"""
    # 长 ID 可能仍以旧 128 字符形式落库，必须从同一行原文还原后精确核对。
    标识 = tuple(dict.fromkeys((锚点消息ID, 锚点消息ID[:128])))
    占位 = ','.join('%s' for _ in 标识)
    游标.execute(查询 + f" AND message_id IN ({占位}) AND BINARY message_id IN ({占位}) LIMIT 2",
               (*参数, *标识, *标识))
    定位行 = list(游标.fetchall() or ())
    if len(定位行) > 1:
        return None
    if 定位行:
        行 = 定位行[0]
        旧编号 = _行字段(行, 0, "message_id")
        完整编号 = 恢复群消息完整编号(旧编号, _行字段(行, 5, "raw_message"), 会话标识, 用户标识, appid)
        if not 完整编号 or 锚点消息ID not in (旧编号, 完整编号):
            return None
        顺序 = int(_行字段(行, 10, "history_order") or 0)
        同源 = _行字段(行, 9, "history_origin") == 接收来源 and 顺序 > 0
        位置 = (int(_行字段(行, 1, "ts") or 0), 同源, 顺序 if 同源 else int(_行字段(行, 3, "id")))
        if 缓存位置 is not None and 位置 != 缓存位置:
            return None
    elif 缓存位置 is not None and 缓存位置[1]:
        # 刚收到的消息可能还在写入队列，采用服务端接收顺序与持久化邻居合并。
        位置 = 缓存位置
    else:
        return None
    时间, 当前进程, 序号 = 位置
    if 当前进程:
        # 同一接收位置若有另一条记录，两侧的严格不等式会漏掉它，不能继续取窗口。
        游标.execute(查询 + " AND history_origin=%s AND history_order=%s AND ts=%s LIMIT 2",
                   (*参数, 接收来源, 序号, 时间))
        同位置 = list(游标.fetchall() or ())
        if (len(同位置) != len(定位行) or (同位置 and
                _行字段(同位置[0], 3, "id") != _行字段(定位行[0], 3, "id"))):
            return None
    # 与消息记录._历史消息排序键一致。旧进程同秒按主键，本进程按接收顺序。
    同源条件 = "(BINARY history_origin=BINARY %s AND history_order>0)"
    排序序号 = f"CASE WHEN {同源条件} THEN history_order ELSE id END"
    for 比较, 排序 in (("<", "DESC"), (">", "ASC")):
        游标.execute(
            查询 + f" AND (ts{比较}%s OR (ts=%s AND ({同源条件}, {排序序号}){比较}(%s,%s)))"
            f" ORDER BY ts {排序}, {同源条件} {排序}, {排序序号} {排序} LIMIT %s",
            (*参数, 时间, 时间, 接收来源, 接收来源, int(当前进程), 序号, 接收来源, 接收来源, 每侧),
        )
        定位行.extend(游标.fetchall() or ())
    return 定位行


def 读取群成员最近可撤回候选(
    会话标识: str, 用户标识: str, appid: str, 截至时间: float, 上限: int = 40, *,
    锚点消息ID: str | None = None, 缓存位置: tuple[int, bool, int] | None = None, 接收来源: str = "",
) -> list[dict[str, Any]] | None:
    """先取真实群消息窗口，再验证 ID。保护或已撤回项目仍占据窗口。"""
    if not 会话标识 or not 用户标识 or not re.fullmatch(r"[0-9]{4,32}", appid) or not _MySQL可用():
        return None
    连接 = _打开连接()
    if 连接 is None:
        return None
    try:
        with 连接.cursor() as 游标:
            来源占位 = ",".join(["%s"] * len(本地系统消息来源))
            条件 = ["BINARY 会话标识=BINARY %s", "BINARY user_id=BINARY %s", "BINARY appid=BINARY %s", "BINARY 消息类型=BINARY 'group'", "ts<=%s",
                  f"COALESCE(source,'') NOT IN ({来源占位})"]
            参数: list[Any] = [会话标识, 用户标识, appid, 截至时间, *本地系统消息来源]
            for 前缀 in 本地系统消息编号前缀:
                条件.append("COALESCE(message_id,'') NOT LIKE %s")
                参数.append(前缀 + "%")
            上限 = max(1, min(40, int(上限)))
            查询 = (f"SELECT message_id,ts,recalled,id,appid,CASE WHEN OCTET_LENGTH(raw_message)<=65536 THEN raw_message ELSE '' END AS raw_message,"
                  f"is_self,member_role,source,history_origin,history_order,{_历史作者机器人SQL} AS author_is_bot FROM `{消息记录表名}` "
                  "WHERE 会话标识=%s AND user_id=%s AND " + " AND ".join(条件))
            # 普通等值走成员时间索引，同时保留上面的 BINARY 精确身份校验。
            参数 = [会话标识, 用户标识, *参数]
            if 锚点消息ID is None:
                游标.execute(查询 + " ORDER BY ts DESC,id DESC LIMIT %s", (*参数, 上限))
                行列表 = list(游标.fetchall() or ())
            else:
                行列表 = _读取群成员撤回邻域(
                    游标, 查询, 参数, 会话标识, 用户标识, appid, 锚点消息ID, 缓存位置, 接收来源, 上限 // 2,
                )
                if 行列表 is None:
                    return None
            结果 = []
            已修复 = False
            for 行 in 行列表:
                旧编号 = _规范消息ID(_行字段(行, 0, "message_id"))
                原文 = _行字段(行, 5, "raw_message", 默认值="")
                编号 = 恢复群消息完整编号(旧编号, 原文, 会话标识, 用户标识, appid)
                记录ID = int(_行字段(行, 3, "id", 默认值=0) or 0)
                if 编号 and 编号 != 旧编号:
                    摘要 = hashlib.sha256(原文.encode()).hexdigest() if isinstance(原文, str) else ""
                    游标.execute(f"UPDATE `{消息记录表名}` SET message_id=%s WHERE id=%s AND BINARY 会话标识=BINARY %s AND BINARY user_id=BINARY %s AND BINARY appid=BINARY %s AND BINARY 消息类型=BINARY 'group' "
                               "AND BINARY message_id=BINARY %s AND SHA2(raw_message,256)=%s",
                               (编号, 记录ID, 会话标识, 用户标识, appid, 旧编号, 摘要))
                    if int(getattr(游标, "rowcount", 0) or 0) > 0:
                        已修复 = True
                    else:
                        游标.execute(f"SELECT message_id FROM `{消息记录表名}` WHERE id=%s AND BINARY 会话标识=BINARY %s AND BINARY user_id=BINARY %s AND BINARY appid=BINARY %s AND BINARY 消息类型=BINARY 'group' LIMIT 1",
                                   (记录ID, 会话标识, 用户标识, appid))
                        if _规范消息ID(_行字段(游标.fetchone(), 0, "message_id")) != 编号:
                            编号 = ""
                结果.append({"message_id": 编号 or 旧编号, "_recall_id": 编号, "_recall_identity_checked": True,
                           "_recall_original_id": 旧编号, "_history_db_id": 记录ID,
                           "ts": int(_行字段(行, 1, "ts", 默认值=0) or 0),
                           "recalled": bool(_行字段(行, 2, "recalled", 默认值=False)), "id": 记录ID,
                           "appid": appid, "_session": 会话标识, "chat_type": "group", "user_id": 用户标识,
                           "is_self": bool(_行字段(行, 6, "is_self", 默认值=False)),
                           "member_role": str(_行字段(行, 7, "member_role", 默认值="") or ""),
                           "source": str(_行字段(行, 8, "source", 默认值="") or ""),
                           "history_origin": str(_行字段(行, 9, "history_origin", 默认值="") or ""),
                           "history_order": _行字段(行, 10, "history_order", 默认值=0),
                           "is_bot": bool(_行字段(行, 11, "author_is_bot", 默认值=False))})
            if 已修复:
                连接.commit()
                _丢弃会话预览(appid, "group", 会话标识)
            return 结果
    except Exception as 异常:
        连接.rollback()
        logger.warning("群成员最近撤回窗口读取失败：错误类型=%s", type(异常).__name__)
        return None
    finally:
        _关闭连接(连接)


def 读取群成员最近消息(
    会话标识: str, 用户标识: str, 当前消息: str, 截至时间: int, 上限: int = 30,
    appid: str = "", *, 包含内容: bool = False,
) -> list[dict[str, Any]] | None:
    """有界读取撤回身份；旧截断 ID 仅由同一行原文按需恢复并 CAS 写回。"""
    if not 会话标识 or not 用户标识 or 是本地系统消息(当前消息):
        return []
    if not _MySQL可用():
        return None if 包含内容 else []
    appid = str(appid or "").strip()
    连接 = _打开连接()
    if 连接 is None:
        return None if 包含内容 else []
    try:
        with 连接.cursor() as 游标:
            范围条件 = "会话标识=%s AND user_id=%s AND 消息类型='group'"
            范围参数: list[Any] = [会话标识, 用户标识]
            # 在 LIMIT 前排除系统通知，避免它们占掉最近真实消息的名额。
            来源占位 = ",".join(["%s"] * len(本地系统消息来源))
            范围条件 += f" AND COALESCE(source,'') NOT IN ({来源占位})"
            范围参数.extend(本地系统消息来源)
            for 前缀 in 本地系统消息编号前缀:
                范围条件 += " AND message_id NOT LIKE %s"
                范围参数.append(前缀 + "%")
            if appid:
                范围条件 += " AND appid=%s"
                范围参数.append(appid)
            原文投影 = (
                "CASE WHEN OCTET_LENGTH(raw_message)<=65536 THEN raw_message "
                "ELSE '' END AS raw_message"
            )
            已修复 = False

            def 完整编号(行: Any) -> str:
                nonlocal 已修复
                旧编号 = _规范消息ID(_行字段(行, 0, "message_id"))
                原文 = _行字段(行, 5, "raw_message", 默认值="")
                行应用 = str(_行字段(行, 4, "appid", 默认值="") or "")
                编号 = 恢复群消息完整编号(
                    旧编号, 原文, 会话标识, 用户标识, appid or 行应用,
                )
                if not 编号 or 编号 == 旧编号:
                    return 编号
                记录ID = int(_行字段(行, 3, "id", 默认值=0) or 0)
                if not 记录ID or not isinstance(原文, str):
                    return ""
                原文摘要 = hashlib.sha256(原文.encode("utf-8")).hexdigest()
                游标.execute(
                    f"UPDATE `{消息记录表名}` SET message_id=%s "
                    "WHERE id=%s AND 会话标识=%s AND user_id=%s AND 消息类型='group' "
                    "AND appid=%s AND BINARY message_id=BINARY %s AND SHA2(raw_message,256)=%s",
                    (编号, 记录ID, 会话标识, 用户标识, 行应用, 旧编号, 原文摘要),
                )
                if int(getattr(游标, "rowcount", 0) or 0) > 0:
                    已修复 = True
                    return 编号
                # 旧快照或另一线程已经改写时不猜测、不覆盖，只接受同作用域相同最终 ID。
                游标.execute(
                    f"SELECT message_id FROM `{消息记录表名}` WHERE id=%s AND "
                    + 范围条件 + " AND appid=%s LIMIT 1",
                    (记录ID, *范围参数, 行应用),
                )
                当前行 = 游标.fetchone()
                return 编号 if _规范消息ID(_行字段(当前行, 0, "message_id")) == 编号 else ""

            游标.execute(
                f"SELECT message_id,ts,recalled,id,appid,{原文投影} FROM `{消息记录表名}` "
                "WHERE " + 范围条件 + " AND message_id IN (%s,%s) ORDER BY id DESC LIMIT 2",
                (*范围参数, 当前消息, 当前消息[:128]),
            )
            锚点行 = list(游标.fetchall() or ())
            锚点 = next((行 for 行 in 锚点行 if 完整编号(行) == 当前消息), None)
            锚点ID = int(_行字段(锚点, 3, "id", 默认值=0) or 0)
            锚点时间 = int(_行字段(锚点, 1, "ts", 默认值=截至时间) or 截至时间)
            时间上限 = min(截至时间, 锚点时间)
            条件 = [范围条件, "message_id<>''", "ts<=%s"]
            if not 包含内容:
                条件.insert(1, "is_self=0")
                条件.append("COALESCE(member_role,'') NOT IN ('owner','admin','群主','管理员')")
            参数: list[Any] = [*范围参数, 时间上限]
            if 锚点ID:
                条件.append("id<=%s")
                参数.append(锚点ID)
            参数.append(max(1, min(30, int(上限))))
            内容投影 = (
                ",CASE WHEN OCTET_LENGTH(content)<=65536 THEN content ELSE NULL END AS content,"
                "source,member_role,会话标识,user_id,消息类型,is_self"
                if 包含内容 else ""
            )
            游标.execute(
                f"SELECT message_id,ts,recalled,id,appid,{原文投影}{内容投影} FROM `{消息记录表名}` WHERE "
                + " AND ".join(条件) + " ORDER BY ts DESC, id DESC LIMIT %s",
                tuple(参数),
            )
            行列表 = list(游标.fetchall() or ())
            结果: dict[str, dict[str, Any]] = {}
            for 行 in 行列表:
                编号 = 完整编号(行)
                if not 编号:
                    if 包含内容:
                        if 已修复:
                            连接.commit()
                            _丢弃会话预览(appid, "group", 会话标识)
                        return None
                    continue
                已撤回 = bool(_行字段(行, 2, "recalled", 默认值=False))
                if 编号 in 结果:
                    结果[编号]["recalled"] |= 已撤回
                else:
                    结果[编号] = {"message_id": 编号,
                                "ts": int(_行字段(行, 1, "ts", 默认值=0) or 0),
                                "recalled": 已撤回}
                    if 包含内容:
                        结果[编号].update({
                            "raw_message": _行字段(行, 5, "raw_message", 默认值=""),
                            "content": _行字段(行, 6, "content"),
                            "source": _行字段(行, 7, "source", 默认值=""),
                            "member_role": _行字段(行, 8, "member_role", 默认值=""),
                            "_session": _行字段(行, 9, "会话标识", 默认值=""),
                            "user_id": _行字段(行, 10, "user_id", 默认值=""),
                            "chat_type": _行字段(行, 11, "消息类型", 默认值=""),
                            "is_self": bool(_行字段(行, 12, "is_self", 默认值=False)),
                            "appid": _行字段(行, 4, "appid", 默认值=""),
                        })
            if 已修复:
                连接.commit()
                _丢弃会话预览(appid, "group", 会话标识)
            return list(结果.values())
    except Exception as exc:
        try:
            连接.rollback()
        except Exception:
            pass
        logger.warning(
            "群成员历史消息读取失败：group_id=%s, user_id=%s, error_type=%s",
            会话标识, 用户标识, type(exc).__name__,
        )
        return None if 包含内容 else []
    finally:
        _关闭连接(连接)


def _有效用户昵称(用户标识: str, 昵称: Any) -> str:
    if isinstance(昵称, str) and 昵称 and all(
        字符.isspace() or unicodedata.category(字符) in {"Cc", "Cf", "Zs", "Zl", "Zp"}
        for 字符 in 昵称
    ):
        return ""
    昵称 = str(昵称 or "").strip()
    if (
        not 昵称
        or 昵称 == 用户标识
        or 昵称 == "用户" + str(用户标识 or "")[-6:]
        or 昵称 in {"成员", "新成员", "未知", "未知用户", "机器人", "我"}
        or any(ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 昵称)
    ):
        return ""
    return 昵称


def 批量保存用户昵称(资料列表: list[dict[str, Any]]) -> bool:
    """按应用和 OpenID 持久化 QQ 消息事件中的有效用户名。"""
    if not _MySQL可用() or not 资料列表:
        return not 资料列表
    当前时间 = int(time.time())
    按用户去重: dict[tuple[str, str], tuple[str, str, str, str, str, int]] = {}
    for 资料 in 资料列表:
        if not isinstance(资料, dict):
            continue
        用户标识 = str(资料.get("user_id") or "").strip()
        昵称 = _有效用户昵称(用户标识, 资料.get("nickname"))
        统一用户标识 = str(资料.get("union_openid") or "").strip()[:128]
        if not 用户标识 or (not 昵称 and not 统一用户标识):
            continue
        appid = str(资料.get("appid") or "").strip()
        profile_key = hashlib.sha256(f"{appid}\0{用户标识}".encode("utf-8")).hexdigest()
        按用户去重[(appid, 用户标识)] = (
            profile_key, appid, 用户标识, 昵称, 统一用户标识, 当前时间
        )
    if not 按用户去重:
        return True
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            游标.executemany(
                f"INSERT INTO `{用户资料表名}` "
                "(profile_key, appid, user_id, nickname, union_openid, updated_at) "
                "VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
                "nickname=IF(VALUES(nickname)<>'',VALUES(nickname),nickname), "
                "union_openid=IF(VALUES(union_openid)<>'',VALUES(union_openid),union_openid), "
                "updated_at=GREATEST(updated_at,VALUES(updated_at))",
                list(按用户去重.values()),
            )
        连接.commit()
        return True
    except Exception as exc:
        logger.warning("QQ用户昵称资料写入失败：错误类型=%s", type(exc).__name__)
        return False
    finally:
        _关闭连接(连接)


def 批量保存群成员映射(映射列表: list[dict[str, Any]]) -> bool:
    """持久化 QQ 群成员 OpenID 与私聊 user_openid 的关联。"""
    if not _MySQL可用() or not 映射列表:
        return not 映射列表
    当前时间 = int(time.time())
    去重映射: dict[tuple[str, str, str], tuple[str, str, str, str, str, int]] = {}
    for 映射 in 映射列表:
        if not isinstance(映射, dict):
            continue
        appid = str(映射.get("appid") or "").strip()[:64]
        群标识 = str(映射.get("group_openid") or "").strip()[:128]
        用户标识 = str(映射.get("user_openid") or "").strip()[:128]
        成员标识 = str(映射.get("member_openid") or "").strip()[:128]
        if not 群标识 or not 用户标识 or not 成员标识:
            continue
        映射键 = hashlib.sha256(
            "\x1f".join((appid, 群标识, 成员标识)).encode("utf-8", errors="ignore")
        ).hexdigest()
        去重映射[(appid, 群标识, 成员标识)] = (
            映射键, appid, 群标识, 用户标识, 成员标识, 当前时间
        )
    if not 去重映射:
        return True
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            游标.executemany(
                f"INSERT INTO `{群成员映射表名}` "
                "(mapping_key, appid, group_openid, user_openid, member_openid, updated_at) "
                "VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
                "user_openid=VALUES(user_openid), updated_at=VALUES(updated_at)",
                list(去重映射.values()),
            )
        连接.commit()
        return True
    except Exception as exc:
        logger.warning("QQ群成员映射写入失败：错误类型=%s", type(exc).__name__)
        return False
    finally:
        _关闭连接(连接)


def 保存用户昵称(appid: str, 用户标识: str, 昵称: str) -> bool:
    return 批量保存用户昵称([{"appid": appid, "user_id": 用户标识, "nickname": 昵称}])


def 读取用户昵称(用户标识: str, appid: str = "") -> str:
    """按应用和 OpenID 读取消息事件中最近保存的用户昵称。"""
    用户标识 = str(用户标识 or "").strip()
    appid = str(appid or "").strip()
    if not 用户标识 or not _MySQL可用():
        return ""
    连接 = _打开连接()
    if 连接 is None:
        return ""
    try:
        with 连接.cursor() as 游标:
            if appid:
                游标.execute(
                    f"SELECT nickname FROM `{用户资料表名}` WHERE appid=%s AND user_id=%s LIMIT 1",
                    (appid, 用户标识),
                )
            else:
                游标.execute(
                    f"SELECT nickname FROM `{用户资料表名}` WHERE user_id=%s "
                    "ORDER BY updated_at DESC LIMIT 1",
                    (用户标识,),
                )
            行 = 游标.fetchone()
        return _有效用户昵称(用户标识, _行字段(行, 0, "nickname", 默认值=""))
    except Exception as exc:
        logger.warning("QQ用户昵称资料读取失败：错误类型=%s", type(exc).__name__)
        return ""
    finally:
        _关闭连接(连接)


def 批量读取用户昵称(用户列表: list[dict[str, Any]]) -> dict[tuple[str, str], str]:
    """按 appid + user_openid 批量读取资料，避免聊天列表逐用户查库。"""
    结果: dict[tuple[str, str], str] = {}
    if not 用户列表 or not _MySQL可用():
        return 结果
    查询项 = list(dict.fromkeys(
        (str(项.get("appid") or "").strip()[:64], str(项.get("user_id") or "").strip()[:128])
        for 项 in 用户列表
        if isinstance(项, dict) and str(项.get("user_id") or "").strip()
    ))
    if not 查询项:
        return 结果
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return 结果
    try:
        for 起点 in range(0, len(查询项), 200):
            分块 = 查询项[起点 : 起点 + 200]
            条件 = " OR ".join("(appid=%s AND user_id=%s)" for _ in 分块)
            参数: list[str] = []
            for appid, 用户标识 in 分块:
                参数.extend((appid, 用户标识))
            with 连接.cursor() as 游标:
                游标.execute(
                    f"SELECT appid, user_id, nickname FROM `{用户资料表名}` WHERE {条件}",
                    tuple(参数),
                )
                for 行 in 游标.fetchall() or ():
                    appid = str(_行字段(行, 0, "appid", 默认值="") or "").strip()
                    用户标识 = str(_行字段(行, 1, "user_id", 默认值="") or "").strip()
                    昵称 = _有效用户昵称(用户标识, _行字段(行, 2, "nickname", 默认值=""))
                    if 用户标识 and 昵称:
                        结果[(appid, 用户标识)] = 昵称
        return 结果
    except Exception as exc:
        logger.warning("QQ用户昵称批量读取失败：错误类型=%s", type(exc).__name__)
        return 结果
    finally:
        _关闭连接(连接)


def 批量读取本群成员昵称(
    查询: list[tuple[str, str, str]],
) -> dict[tuple[str, str, str], str]:
    """按 (AppID, 群 OpenID, 成员 OpenID) 查本人最近有效发言昵称，仅供本群展示。"""
    结果: dict[tuple[str, str, str], str] = {}
    if not 查询 or not _MySQL可用():
        return 结果
    查询项: dict[tuple[str, str, str], None] = {}
    for 键 in 查询:
        if not isinstance(键, tuple) or len(键) != 3:
            continue
        if not all(isinstance(值, str) and 值 and 值 == 值.strip() and len(值) <= 上限
                   for 值, 上限 in zip(键, (64, 128, 128))):
            continue
        查询项[键] = None
        if len(查询项) >= 32:
            break
    if not 查询项:
        return 结果
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return 结果
    try:
        # 普通等值命中成员时间索引，BINARY 再核对身份，避免大小写不同的 OpenID 互串。
        # 每个身份只返回一行，整批一次往返，不读取正文、原始事件或跨群资料。
        排除通知 = ''.join(" AND message_id NOT LIKE %s" for _ in 本地系统消息编号前缀)
        单项 = (
            f"SELECT appid,会话标识,user_id,nickname FROM `{消息记录表名}` "
            "WHERE 会话标识=%s AND user_id=%s AND BINARY appid=BINARY %s "
            "AND BINARY 会话标识=BINARY %s AND BINARY user_id=BINARY %s "
            "AND 消息类型='group' AND is_self=0 AND source='qq_official' "
            f"{排除通知} AND {_有效用户昵称SQL('nickname', 'user_id')} IS NOT NULL "
            "ORDER BY ts DESC,id DESC LIMIT 1"
        )
        参数: list[str] = []
        for 应用, 群, 成员 in 查询项:
            参数.extend((群, 成员, 应用, 群, 成员))
            参数.extend(前缀 + "%" for 前缀 in 本地系统消息编号前缀)
        语句 = 单项 if len(查询项) == 1 else " UNION ALL ".join(f"({单项})" for _ in 查询项)
        with 连接.cursor() as 游标:
            游标.execute(语句, tuple(参数))
            for 行 in 游标.fetchall() or ():
                键 = (_行字段(行, 0, "appid"), _行字段(行, 1, "会话标识"), _行字段(行, 2, "user_id"))
                if 键 in 查询项:
                    昵称 = _有效用户昵称(键[2], _行字段(行, 3, "nickname"))
                    if 昵称:
                        结果[键] = 昵称
    except Exception as 异常:
        logger.warning("本群成员历史昵称批量读取失败：错误类型=%s", type(异常).__name__)
    finally:
        _关闭连接(连接)
    return 结果


def _批量读取历史昵称行(
    连接: Any, appid: str, 用户标识列表: list[str], *, 严格应用: bool = True,
) -> list[Any]:
    """索引分页读取本人姓名；每批有界，查到有效姓名后停止该用户。"""
    if not 用户标识列表:
        return []
    appid条件 = " AND x.appid=%s" if 严格应用 or appid else ""
    已找到: dict[tuple[str, str], tuple[Any, ...]] = {}
    当前用户 = list(用户标识列表)
    游标ID: int | None = None
    while 当前用户:
        # 合并多个成员和两种会话类型后再排序，优化器可能沿全表主键倒扫。
        # 每个成员、类型各自沿已有复合索引取至多一页主键，再为全局前 N 条取原文。
        页长 = min(200, max(8, 4 * len(当前用户))) if 游标ID is None and appid条件 else 200
        翻页条件 = " AND x.id<%s" if 游标ID is not None else ""
        单项 = (
            f"(SELECT x.id FROM `{消息记录表名}` x FORCE INDEX (idx_msg_records_user_id) "
            "WHERE x.user_id=%s AND x.消息类型=%s AND x.is_self=0 AND BINARY x.user_id=BINARY %s "
            f"{appid条件}{翻页条件} ORDER BY x.id DESC LIMIT %s)"
        )
        参数: list[Any] = []
        for 标识 in 当前用户:
            for 类型 in ("group", "user"):
                参数.extend((标识, 类型, 标识))
                if appid条件:
                    参数.append(appid)
                if 游标ID is not None:
                    参数.append(游标ID)
                参数.append(页长)
        子查询 = " UNION ALL ".join([单项] * (len(当前用户) * 2))
        with 连接.cursor() as 游标:
            游标.execute(
                "SELECT x.appid,x.user_id,x.nickname,x.ts,x.id,x.raw_message,x.消息类型 "
                f"FROM ({子查询} ORDER BY id DESC LIMIT %s) AS h "
                f"JOIN `{消息记录表名}` x ON x.id=h.id ORDER BY x.id DESC", (*参数, 页长),
            )
            行列表 = 游标.fetchall() or ()
        if not 行列表:
            break
        for 行 in 行列表:
            记录appid = str(_行字段(行, 0, "appid", 默认值="") or "").strip()
            标识 = str(_行字段(行, 1, "user_id", 默认值="") or "").strip()
            键 = (记录appid, 标识)
            if 键 in 已找到:
                continue
            已存昵称 = _行字段(行, 2, "nickname", 默认值="")
            原文 = _行字段(行, 5, "raw_message", 默认值="")
            类型 = str(_行字段(行, 6, "消息类型", 默认值="") or "")
            昵称 = _有效用户昵称(标识, 已存昵称)
            if not 昵称 or (类型 == "group" and isinstance(原文, str) and '"member_nickname"' in 原文):
                昵称 = next(
                    (资料["nickname"] for 资料 in _历史消息本人资料(原文, 标识, 已存昵称, 类型) if 资料["nickname"]),
                    "",
                )
            if 昵称:
                已找到[键] = (
                    记录appid, 标识, 昵称,
                    _行字段(行, 3, "ts", 默认值=0), _行字段(行, 4, "id", 默认值=0),
                )
        下页ID = min(int(_行字段(行, 4, "id", 默认值=0) or 0) for 行 in 行列表)
        if 下页ID <= 0 or (游标ID is not None and 下页ID >= 游标ID):
            break
        游标ID = 下页ID
        if 严格应用 or appid:
            当前用户 = [标识 for 标识 in 当前用户 if (appid, 标识) not in 已找到]
        if len(行列表) < 页长:
            break
    return list(已找到.values())


def _批量读取关联昵称行(
    连接: Any, appid: str, 用户列表: list[str],
) -> list[Any]:
    """先取已确认的成员映射，再按主键倒序批量检查每个成员的最新消息。"""
    占位 = ",".join("%s" for _ in 用户列表)
    应用条件 = " AND (appid=%s OR appid='')" if appid else ""
    with 连接.cursor() as 游标:
        游标.execute(
            f"SELECT mapping_key,appid,user_openid,member_openid FROM `{群成员映射表名}` "
            f"WHERE user_openid IN ({占位}){应用条件}",
            (*用户列表, appid) if appid else tuple(用户列表),
        )
        映射 = 游标.fetchall() or ()
    if not 映射:
        return []

    # MySQL 对关联子查询仍可能先逐行计算 JSON 再排序。把成员固定为参数，
    # 每个分支只取一小页主键，外层才解析这些行的通用昵称。再次核对映射防止换绑。
    消息条件 = " AND (r.appid=%s OR r.appid='')" if appid else ""
    昵称字段 = _原始消息昵称表达式("m", "m.user_id")
    结果 = []
    for 起点 in range(0, len(映射), 16):
        待查 = {
            _行字段(行, 0, "mapping_key"): (
                _行字段(行, 1, "appid"), _行字段(行, 2, "user_openid"), _行字段(行, 3, "member_openid"),
            )
            for 行 in 映射[起点:起点 + 16]
        }
        游标表: dict[str, int] = {}
        while 待查:
            页长 = min(100, 200 // len(待查)) if 游标表 else 2
            翻页条件 = " AND r.id<%s" if 游标表 else ""
            单项 = (
                f"SELECT l.mapping_key,l.appid,l.user_openid,r.id FROM `{群成员映射表名}` l "
                f"JOIN `{消息记录表名}` r FORCE INDEX (idx_msg_records_user_id) "
                "ON r.会话标识=l.group_openid AND BINARY r.会话标识=BINARY l.group_openid "
                "AND BINARY r.user_id=BINARY l.member_openid AND (l.appid='' OR r.appid=l.appid) "
                "WHERE l.mapping_key=%s AND l.appid=%s AND BINARY l.user_openid=BINARY %s "
                "AND r.user_id=%s AND r.消息类型='group' AND r.is_self=0 "
                f"{消息条件}{翻页条件} ORDER BY r.id DESC LIMIT %s"
            )
            参数 = []
            for 键, (应用, 用户, 成员) in 待查.items():
                参数.extend((键, 应用, 用户, 成员))
                if appid:
                    参数.append(appid)
                if 游标表:
                    参数.append(游标表[键])
                参数.append(页长)
            子查询 = 单项 if len(待查) == 1 else " UNION ALL ".join([f"({单项})"] * len(待查))
            with 连接.cursor() as 游标:
                游标.execute(
                    f"SELECT h.appid,h.user_openid,{昵称字段} AS nickname,m.ts,m.id,h.mapping_key "
                    f"FROM ({子查询}) AS h JOIN `{消息记录表名}` m ON m.id=h.id ORDER BY m.id DESC",
                    tuple(参数),
                )
                行列表 = 游标.fetchall() or ()
            数量: dict[str, int] = {}
            for 行 in 行列表:
                键 = _行字段(行, 5, "mapping_key")
                if 键 not in 待查:
                    continue
                if _行字段(行, 2, "nickname"):
                    结果.append(行)
                    del 待查[键]
                else:
                    数量[键] = 数量.get(键, 0) + 1
                    游标表[键] = int(_行字段(行, 4, "id"))
            待查 = {键: 项 for 键, 项 in 待查.items() if 数量.get(键) == 页长}
    return 结果


def 批量读取用户最近群聊昵称(用户列表: list[dict[str, Any]]) -> dict[tuple[str, str], str]:
    """兼容入口：直接匹配全部聊天历史，再补充已确认的跨群身份关联。"""
    结果: dict[tuple[str, str], str] = {}
    if not 用户列表 or not _MySQL可用():
        return 结果
    分组: dict[str, list[str]] = {}
    for 项 in 用户列表:
        if not isinstance(项, dict):
            continue
        appid = str(项.get("appid") or "").strip()[:64]
        用户标识 = str(项.get("user_id") or "").strip()[:128]
        if 用户标识:
            用户列表项 = 分组.setdefault(appid, [])
            if 用户标识 not in 用户列表项:
                用户列表项.append(用户标识)
    if not 分组:
        return 结果
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return 结果
    结果时间: dict[tuple[str, str], tuple[int, int]] = {}

    def 记录昵称(
        记录appid: str,
        用户标识: str,
        昵称: str,
        时间戳: Any,
        记录ID: Any,
        允许跨应用回退: bool,
    ) -> None:
        排序键 = (int(时间戳 or 0), int(记录ID or 0))
        键列表 = [(记录appid, 用户标识)]
        if 允许跨应用回退:
            键列表.append(("", 用户标识))
        for 键 in 键列表:
            if 排序键 >= 结果时间.get(键, (-1, -1)):
                结果时间[键] = 排序键
                结果[键] = 昵称

    阶段 = "direct_user_index"
    try:
        for appid, 用户标识列表 in 分组.items():
            for 起点 in range(0, len(用户标识列表), 200):
                分块 = 用户标识列表[起点 : 起点 + 200]
                占位符 = ",".join("%s" for _ in 分块)
                阶段 = "direct_user_index"
                直接行列表 = [
                    行 for 偏移 in range(0, len(分块), 32)
                    for 行 in _批量读取历史昵称行(连接, appid, 分块[偏移:偏移 + 32], 严格应用=bool(appid))
                ]
                for 行 in 直接行列表:
                    记录appid = str(_行字段(行, 0, "appid", 默认值="") or "").strip()
                    用户标识 = str(_行字段(行, 1, "user_id", 默认值="") or "").strip()
                    昵称 = _有效用户昵称(
                        用户标识,
                        _行字段(行, 2, "nickname", 默认值=""),
                    )
                    if not 用户标识 or not 昵称:
                        continue
                    记录昵称(
                        记录appid,
                        用户标识,
                        昵称,
                        _行字段(行, 3, "ts", 默认值=0),
                        _行字段(行, 4, "id", 默认值=0),
                        not appid,
                    )

                阶段 = "member_mapping"
                映射行列表 = _批量读取关联昵称行(连接, appid, 分块)
                for 行 in 映射行列表:
                    # 未知应用的旧映射也只服务当前请求应用，不写共享空应用键。
                    记录appid = str(_行字段(行, 0, "appid", 默认值="") or "").strip() or appid
                    用户标识 = str(_行字段(行, 1, "user_openid", 默认值="") or "").strip()
                    昵称 = _有效用户昵称(
                        用户标识,
                        _行字段(行, 2, "nickname", 默认值=""),
                    )
                    if not 用户标识 or not 昵称:
                        continue
                    记录昵称(
                        记录appid,
                        用户标识,
                        昵称,
                        _行字段(行, 3, "ts", 默认值=0),
                        _行字段(行, 4, "id", 默认值=0),
                        not appid or not 记录appid,
                    )

                资料appid条件 = " AND (p.appid=%s OR p.appid='')" if appid else ""
                资料参数: list[str] = list(分块)
                if appid:
                    资料参数.append(appid)
                阶段 = "union_profile"
                # 每个已请求用户只取最新一份关联资料；全批 LIMIT 会让资料多的
                # 用户挤占结果，导致其余用户即使已有昵称也被漏掉。
                with 连接.cursor() as 游标:
                    游标.execute(
                        "SELECT p.appid,p.user_id,g.nickname,g.updated_at "
                        f"FROM `{用户资料表名}` p JOIN `{用户资料表名}` g "
                        "ON g.profile_key=(SELECT r.profile_key "
                        f"FROM `{用户资料表名}` r WHERE r.union_openid=p.union_openid "
                        "AND (r.appid=p.appid OR r.appid='') "
                        f"AND {_有效用户昵称SQL('r.nickname', 'r.user_id')} IS NOT NULL "
                        "ORDER BY r.updated_at DESC,r.profile_key DESC LIMIT 1) "
                        f"WHERE p.user_id IN ({占位符}){资料appid条件} "
                        "AND p.union_openid<>''",
                        tuple(资料参数),
                    )
                    资料行列表 = 游标.fetchall() or ()
                for 行 in 资料行列表:
                    记录appid = str(_行字段(行, 0, "appid", 默认值="") or "").strip() or appid
                    用户标识 = str(_行字段(行, 1, "user_id", 默认值="") or "").strip()
                    昵称 = _有效用户昵称(
                        用户标识,
                        _行字段(行, 2, "nickname", 默认值=""),
                    )
                    if not 用户标识 or not 昵称:
                        continue
                    记录昵称(
                        记录appid,
                        用户标识,
                        昵称,
                        _行字段(行, 3, "updated_at", 默认值=0),
                        0,
                        not appid,
                    )
        return 结果
    except Exception as exc:
        logger.warning("QQ用户批量群昵称读取失败：阶段=%s，错误类型=%s，%s", 阶段, type(exc).__name__, _MySQL错误摘要(exc))
        return 结果
    finally:
        _关闭连接(连接)


def 读取会话消息(
    会话标识: str, 上限: int = 500, 会话类型: str = "", appid: str | None = None
) -> list[dict[str, Any]]:
    """按时间正序返回某会话最近 N 条消息。"""
    if not _MySQL可用():
        return []
    上限 = max(1, min(上限, 5000))
    连接 = _打开连接()
    if 连接 is None:
        return []
    try:
        with 连接.cursor() as 游标:
            会话类型 = str(会话类型 or "").strip().lower()
            类型条件 = " AND 消息类型=%s" if 会话类型 in {"group", "user"} else ""
            应用条件 = " AND appid=%s" if appid is not None else ""
            参数 = (str(会话标识 or ""), *((会话类型,) if 类型条件 else ()),
                    *((str(appid).strip(),) if 应用条件 else ()), 上限)
            游标.execute(
                f"SELECT * FROM (SELECT {_历史查询字段SQL} FROM `{消息记录表名}` "
                f"WHERE 会话标识=%s{类型条件}{应用条件} ORDER BY ts DESC, id DESC LIMIT %s) t ORDER BY ts ASC, id ASC",
                参数,
            )
            行列表 = 游标.fetchall()
        return [_行转记录(行) for 行 in 行列表]
    except Exception as exc:
        logger.warning("消息记录 MySQL 读取失败：错误类型=%s", type(exc).__name__)
        return []
    finally:
        _关闭连接(连接)


def 读取全部会话标识() -> list[str]:
    if not _MySQL可用():
        return []
    连接 = _打开连接()
    if 连接 is None:
        return []
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1",
                (会话索引就绪键,),
            )
            索引就绪 = str(
                _行字段(游标.fetchone(), 0, "state_value", 默认值="") or ""
            ) == "ready"
            if 索引就绪:
                游标.execute(
                    f"SELECT DISTINCT conversation_id FROM `{会话索引表名}` WHERE message_count > 0"
                )
            else:
                游标.execute(f"SELECT DISTINCT 会话标识 FROM `{消息记录表名}`")
            return [
                str(_行字段(行, 0, "conversation_id" if 索引就绪 else "会话标识", 默认值=""))
                for 行 in 游标.fetchall()
                if _行字段(行, 0, "conversation_id" if 索引就绪 else "会话标识", 默认值="")
            ]
    except Exception as exc:
        logger.warning("消息记录 MySQL 会话列表读取失败：错误类型=%s", type(exc).__name__)
        return []
    finally:
        _关闭连接(连接)


def _会话索引行(行: Any) -> dict[str, Any]:
    return {
        "appid": str(_行字段(行, 0, "appid", 默认值="") or ""),
        "chat_type": str(_行字段(行, 1, "chat_type", 默认值="group") or "group"),
        "会话标识": str(_行字段(行, 2, "会话标识", 默认值="") or ""),
        "last_id": int(_行字段(行, 3, "last_id", 默认值=0) or 0),
        "last_ts": int(_行字段(行, 4, "last_ts", 默认值=0) or 0),
        "msg_count": int(_行字段(行, 5, "msg_count", 默认值=0) or 0),
    }


def 读取会话首屏索引(
    appid: str, 上限: int, 补读标识: set[str],
) -> tuple[list[dict[str, Any]], int] | None:
    """一次读取最近会话、置顶及热点对应的索引和精确总数；未就绪时回退完整聚合。"""
    if not appid or not 0 < 上限 <= 200 or len(补读标识) > 600 or not _MySQL可用():
        return None
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return None
    try:
        来源 = f"FROM `{会话索引表名}` WHERE appid=%s AND message_count>0"
        候选 = f"SELECT appid,chat_type,conversation_id,last_id,last_ts,message_count {来源}"
        最近 = f"{候选} ORDER BY last_ts DESC,chat_type,conversation_id LIMIT %s"
        参数 = [会话索引就绪键, appid, appid, 上限]
        if 补读标识:
            占位 = ",".join("%s" for _ in 补读标识)
            最近 = f"({最近}) UNION {候选} AND conversation_id IN ({占位})"
            参数.extend((appid, *补读标识))
        with 连接.cursor() as 游标:
            # 总数和候选必须来自同一条语句，以免新消息写入时首屏漏报后续页。
            游标.execute(
                "SELECT c.appid,c.chat_type,c.conversation_id AS 会话标识,c.last_id,c.last_ts,"
                "c.message_count AS msg_count,s.total FROM ("
                f"SELECT (SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s) AS ready,"
                f"COUNT(*) AS total {来源}) AS s "
                f"LEFT JOIN ({最近}) AS c ON 1=1 WHERE s.ready='ready'",
                tuple(参数),
            )
            行列表 = 游标.fetchall()
        if not 行列表:
            return None
        总数 = int(_行字段(行列表[0], 6, "total", 默认值=0) or 0)
        return ([_会话索引行(行) for 行 in 行列表] if 总数 else []), 总数
    except Exception as 异常:
        logger.debug("会话首屏回退完整索引：错误类型=%s", type(异常).__name__)
        return None
    finally:
        _关闭连接(连接)


def 聚合聊天列表(
    上限: int = 200, 类型过滤: str = "", appid: str | None = None,
) -> list[dict[str, Any]]:
    """会话摘要按 AppID、聊天类型、OpenID 分组；旧无 AppID 行保持独立。"""
    if not _MySQL可用():
        return []
    try:
        上限 = int(上限)
    except (TypeError, ValueError):
        上限 = 200
    上限 = 0 if 上限 <= 0 else min(上限, 5000)
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return []
    try:
        with 连接.cursor() as 游标:
            游标.execute(f"SELECT state_value FROM `{会话索引状态表名}` WHERE state_key=%s LIMIT 1", (会话索引就绪键,))
            就绪 = str(_行字段(游标.fetchone(), 0, "state_value", 默认值="") or "") == "ready"
            条件, 参数 = [], []
            if 就绪:
                查询 = f"SELECT appid, chat_type, conversation_id AS 会话标识, last_id, last_ts, message_count AS msg_count FROM `{会话索引表名}`"
                条件.append("message_count > 0")
                类型列 = "chat_type"
            else:
                查询 = (f"SELECT COALESCE(appid,'') AS appid, COALESCE(消息类型,'group') AS chat_type, 会话标识, "
                        f"MAX(id) AS last_id, COUNT(*) AS msg_count FROM `{消息记录表名}`")
                条件.append("会话标识<>''")
                类型列 = "消息类型"
            if 类型过滤 in {"group", "user"}:
                条件.append(f"{类型列}=%s")
                参数.append(类型过滤)
            if appid is not None:
                条件.append("appid=%s")
                参数.append(str(appid).strip())
            查询 += " WHERE " + " AND ".join(条件)
            if not 就绪:
                查询 += " GROUP BY COALESCE(appid,''), COALESCE(消息类型,'group'), 会话标识"
                # 与索引回填一致，以最大主键对应行的时间排序，不能独立取 MAX(ts)。
                查询 = ("SELECT 汇总.appid, 汇总.chat_type, 汇总.会话标识, 汇总.last_id, "
                        f"末条.ts AS last_ts, 汇总.msg_count FROM ({查询}) AS 汇总 "
                        f"JOIN `{消息记录表名}` AS 末条 ON 末条.id=汇总.last_id")
            # 启动快照需要最近 N 项。全量索引会合并热点和置顶顺序，只在业务层排序。
            if 上限:
                查询 += " ORDER BY last_ts DESC, last_id DESC LIMIT %s"
                参数.append(上限)
            游标.execute(查询, tuple(参数))
            return [_会话索引行(行) for 行 in 游标.fetchall()]
    except Exception as 异常:
        logger.debug("消息记录聊天摘要读取失败：错误类型=%s", type(异常).__name__)
        if getattr(_数据库线程配置, "严格读取", False):
            raise
        return []
    finally:
        _关闭连接(连接)


def 批量统计机器人消息(appid列表: list[str]) -> dict[str, dict[str, int]] | None:
    """仅返回按认证 AppID 聚合的计数；不把历史正文或用户标识传出数据库。"""
    应用列表 = sorted({str(值).strip() for 值 in appid列表
                       if re.fullmatch(r"[0-9]{4,32}", str(值).strip())})
    if not 应用列表:
        return {}
    if not _MySQL可用():
        return None
    连接 = _打开连接()
    if 连接 is None:
        return None
    结果 = {应用: {"group_count": 0, "user_count": 0} for 应用 in 应用列表}
    try:
        with 连接.cursor() as 游标:
            for 起点 in range(0, len(应用列表), 128):
                分块 = 应用列表[起点:起点 + 128]
                占位 = ",".join(["%s"] * len(分块))
                游标.execute(
                    "SELECT /*+ MAX_EXECUTION_TIME(2000) */ appid, "
                    "COUNT(DISTINCT CASE WHEN 消息类型='group' AND 会话标识<>'' "
                    "THEN BINARY 会话标识 END) AS group_count, "
                    "COUNT(DISTINCT CASE WHEN is_self=0 "
                    "AND user_id REGEXP '^[A-Za-z0-9_-]{5,128}$' "
                    f"AND COALESCE(({_历史作者机器人SQL}),0)=0 "
                    "THEN BINARY user_id END) AS user_count "
                    f"FROM `{消息记录表名}` WHERE appid IN ({占位}) "
                    "AND 消息类型 IN ('group','user') GROUP BY appid",
                    tuple(分块),
                )
                for 行 in 游标.fetchall():
                    应用 = str(_行字段(行, 0, "appid", 默认值="") or "")
                    if 应用 in 结果:
                        结果[应用] = {
                            "group_count": max(0, int(_行字段(行, 1, "group_count", 默认值=0) or 0)),
                            "user_count": max(0, int(_行字段(行, 2, "user_count", 默认值=0) or 0)),
                        }
        return 结果
    except Exception as 异常:
        logger.debug("机器人消息统计读取失败：错误类型=%s", type(异常).__name__)
        return None
    finally:
        _关闭连接(连接)


def 批量读取最后消息(id列表: list[int]) -> dict[int, dict[str, Any]]:
    """按 id 批量读取消息，返回 {id: 记录}，分块 500 对齐 ElainaBot 的 last_content 补查。"""
    结果: dict[int, dict[str, Any]] = {}
    if not id列表 or not _MySQL可用():
        return 结果
    连接 = _打开连接()
    if 连接 is None:
        return 结果
    try:
        for 起点 in range(0, len(id列表), 500):
            分块 = id列表[起点 : 起点 + 500]
            占位 = ",".join(["%s"] * len(分块))
            with 连接.cursor() as 游标:
                游标.execute(
                    f"SELECT {_历史查询字段SQL} FROM `{消息记录表名}` WHERE id IN ({占位})",
                    tuple(分块),
                )
                for 行 in 游标.fetchall():
                    记录 = _行转记录(行)
                    结果[int(记录.get("id") or 0)] = 记录
    except Exception as exc:
        logger.warning("消息记录 MySQL 最后消息补查失败：错误类型=%s", type(exc).__name__)
    finally:
        _关闭连接(连接)
    return 结果


# 缓存只保存归一化的列表预览。历史、未读、好友关系、群资料及备注仍按请求实时读取。
_预览键 = tuple[str, str, str, str]
_预览版本 = tuple[int, int, int]
_会话预览锁 = threading.Lock()
_会话预览: OrderedDict[_预览键, tuple[_预览版本, float, dict[str, Any] | None]] = OrderedDict()
_会话预览上限 = 8192


def _丢弃会话预览(应用: str, 类型: str, 会话: str) -> None:
    """同一主键被补写、消息编号修复或清理时，也撤销在途的旧预览。"""
    if not _会话预览:
        return
    # 事务已经提交，切库时即使无法取得旧配置也不能把已成功的写入报告为失败。
    try:
        数据库键 = 获取数据库初始化键()
    except Exception:
        数据库键 = ""
    with _会话预览锁:
        if 数据库键 and 应用 and 类型 and 会话:
            _会话预览.pop((数据库键, 应用, 类型, 会话), None)
            return
        for 键 in list(_会话预览):
            if ((not 数据库键 or 键[0] == 数据库键) and (not 应用 or 键[1] == 应用)
                    and (not 类型 or 键[2] == 类型) and (not 会话 or 键[3] == 会话)):
                _会话预览.pop(键, None)


def 批量读取会话预览(
    范围: dict[tuple[str, str, str], _预览版本],
    生成预览: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[int, dict[str, Any]]:
    """先核对本次数据库索引中的末条主键、时间和条数，仅补读变化的会话。"""
    数据库键 = 获取数据库初始化键()
    现在 = time.monotonic()
    结果 = {}
    待读 = {}
    with _会话预览锁:
        for 顺位, (作用域, 版本) in enumerate(范围.items()):
            编号 = 版本[0]
            if 编号 <= 0:
                continue
            键 = (数据库键, *作用域)
            命中 = _会话预览.get(键)
            if 命中 and 命中[0] == 版本 and 命中[1] > 现在 and 命中[2] is not None:
                if 顺位 < _会话预览上限:
                    _会话预览.move_to_end(键)
                结果[编号] = 命中[2]
                continue
            # 超大列表只缓存排序靠前的预览，尾部仍正常读取。
            待读[编号] = (键, (版本, 现在, None) if 顺位 < _会话预览上限 else None)
        # 先把所有命中项移至末尾，再为新会话腾位置，避免新增一条就依次淘汰整页。
        # 不持锁执行 SQL。按占位对象回填，不能覆盖较新的查询或清理操作。
        for 键, 占位 in 待读.values():
            if 占位 is not None:
                _会话预览[键] = 占位
                _会话预览.move_to_end(键)
                if len(_会话预览) > _会话预览上限:
                    _会话预览.popitem(last=False)
    if not 待读:
        return 结果
    for 编号, 记录 in 批量读取最后消息摘要(list(待读)).items():
        if 编号 not in 待读:
            continue
        键, 占位 = 待读[编号]
        if (记录.get("appid"), 记录.get("chat_type"), 记录.get("_session")) != 键[1:]:
            continue
        预览 = 生成预览(记录)
        结果[编号] = 预览
        if 占位 is None:
            continue
        with _会话预览锁:
            if _会话预览.get(键) is 占位:
                # 分散外部同主键修改的兜底复核，避免数千条记录在一轮同时过期。
                _会话预览[键] = (占位[0], 现在 + 60 + 编号 % 61, 预览)
    return 结果


def 批量读取最后消息摘要(id列表: list[int]) -> dict[int, dict[str, Any]]:
    """只读取会话列表需要的最后消息字段。

    会话列表只展示昵称、时间、文本及媒体类型，不需要完整消息原文和媒体 JSON。
    这里保持与 ``_行转记录`` 相同的列顺序，用原文首尾摘要保留时间字段，
    避免列表请求把历史卡片/原始消息整批从 MySQL 传回 Python。
    """
    结果: dict[int, dict[str, Any]] = {}
    if not id列表 or not _MySQL可用():
        return 结果
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return 结果
    try:
        with 连接.cursor() as 游标:
            def 读取(编号: list[int], 列: str) -> list[Any]:
                占位 = ",".join(["%s"] * len(编号))
                游标.execute(f"SELECT {_摘要正文列}{列} FROM `{消息记录表名}` WHERE id IN ({占位})", tuple(编号))
                return 游标.fetchall() or []

            # 按主键分块减少随机回表。仅对可能被截断的原文补查完整的作者投影。
            编号列表 = sorted(set(id列表))
            for 起点 in range(0, len(编号列表), 500):
                待补查 = []
                for 行 in 读取(编号列表[起点 : 起点 + 500], _原文内作者列):
                    if len(str(_行字段(行, 17, "raw_message") or "")) >= 2560:
                        待补查.append(int(_行字段(行, 0, "id")))
                        continue
                    记录 = _行转记录(行, 短原文=True)
                    结果[记录["id"]] = 记录
                if 待补查:
                    for 行 in 读取(待补查, "NULL AS reference_payload, " + _长原文作者列):
                        记录 = _行转记录(行)
                        结果[记录["id"]] = 记录
    except Exception as exc:
        logger.warning("消息记录 MySQL 最后消息摘要补查失败：错误类型=%s", type(exc).__name__)
        if getattr(_数据库线程配置, "严格读取", False):
            raise
    finally:
        _关闭连接(连接)
    return 结果


def 读取历史锚点(
    会话标识: str, 类型: str, appid: str, history_origin: str, history_order: int, 消息ID: str = "",
) -> int | None:
    """仅返回同一会话中唯一接收标记的主键。未落库返回 0，歧义或读取失败返回 None。"""
    if (
        not isinstance(会话标识, str) or not 会话标识.strip() or len(会话标识) > 128
        or 类型 not in ("group", "user") or not isinstance(appid, str)
        or (appid and not re.fullmatch(r"[0-9]{4,32}", appid))
        or not isinstance(history_origin, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", history_origin)
        or type(history_order) is not int or not 0 < history_order < 2**63
    ):
        return None
    if not _MySQL可用():
        return 0
    连接 = None
    try:
        连接 = _打开连接(批次读取=True)
        if 连接 is None:
            return None
        with 连接.cursor() as 游标:
            # 普通等值命中接收标记索引，BINARY 兼容旧表不区分大小写的排序规则。
            游标.execute(
                f"SELECT id,message_id FROM `{消息记录表名}` WHERE history_origin=%s AND history_order=%s "
                "AND BINARY history_origin=BINARY %s AND BINARY 会话标识=BINARY %s "
                "AND BINARY 消息类型=BINARY %s AND BINARY appid=BINARY %s LIMIT 2",
                (history_origin, history_order, history_origin, 会话标识, 类型, appid),
            )
            行列表 = 游标.fetchall()
        if not 行列表:
            return 0
        if len(行列表) != 1:
            return None
        库消息ID = _规范消息ID(_行字段(行列表[0], 1, "message_id", 默认值=""))
        if 消息ID and 库消息ID and 消息ID != 库消息ID:
            return None
        主键 = int(_行字段(行列表[0], 0, "id", 默认值=0) or 0)
        return 主键 if 主键 > 0 else None
    except Exception as 异常:
        logger.debug("消息记录历史锚点读取失败：错误类型=%s", type(异常).__name__)
        return None
    finally:
        _关闭连接(连接)


def 分页读取历史(
    会话标识: str,
    before_id: int = 0,
    上限: int = 200,
    before_ts: int = 0,
    返回额外: bool = False,
    会话类型: str = "",
    appid: str = "",
    *, before_origin: str = "", before_order: int = 0,
) -> list[dict[str, Any]]:
    """数字游标按主键翻页。未落库锚点按已核验的接收顺序保留同秒较早消息。"""
    if not _MySQL可用():
        return []
    会话标识 = str(会话标识 or "")
    上限 = max(1, min(上限, 2000))
    查询上限 = min(2001, 上限 + (1 if 返回额外 else 0))
    before_id = max(0, int(before_id or 0))
    before_ts = max(0, int(before_ts or 0))
    会话类型 = str(会话类型 or "").strip().lower()
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return []
    try:
        with 连接.cursor() as 游标:
            # 保留普通等值索引，同时拒绝旧表大小写不敏感排序规则命中的其他会话。
            应用 = str(appid or "").strip()
            条件 = ["会话标识=%s", "appid=%s", "BINARY 会话标识=BINARY %s", "BINARY appid=BINARY %s"]
            参数列表: list[Any] = [会话标识, 应用, 会话标识, 应用]
            if 会话类型 in {"group", "user"}:
                条件.extend(("消息类型=%s", "BINARY 消息类型=BINARY %s"))
                参数列表.extend((会话类型, 会话类型))
            if before_origin or before_order:
                if (before_id or before_ts or 会话类型 not in {"group", "user"}
                        or not isinstance(before_origin, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", before_origin)
                        or type(before_order) is not int or not 0 < before_order < 2**63):
                    return []
                # 核验后锚点可能已写入。按接收顺序在 LIMIT 前过滤，不能再按秒丢弃迟到的大主键。
                条件.append("NOT (BINARY history_origin=BINARY %s AND history_order >= %s)")
                参数列表.extend((before_origin, before_order))
            elif before_id:
                条件.append("id < %s")
                参数列表.append(before_id)
            elif before_ts:
                条件.append("ts < %s")
                参数列表.append(before_ts)
            参数列表.append(查询上限)
            # 先按完整作用域选出本页主键，再读取正文、媒体并计算原文 JSON 投影。
            # LIMIT 阻止 MySQL 合并子查询，排序大历史时不搬运整行内容。
            # 按主键翻页时优先使用可倒序读取的会话索引，避免先按时间扫完整个群再排序。
            # 按日期查询仍保留时间索引。升级中的旧库可能还没有这两个索引。
            索引 = "" if before_ts and not before_id else "USE INDEX (idx_msg_records_session_id,idx_msg_records_scope_id) "

            def 读取页(提示: str) -> list[dict[str, Any]]:
                return _读取历史投影(
                    游标, f"FROM (SELECT id FROM `{消息记录表名}` {提示}WHERE {' AND '.join(条件)} "
                    f"ORDER BY id DESC LIMIT %s) AS history_page JOIN `{消息记录表名}` USING (id) ORDER BY id DESC",
                    tuple(参数列表),
                )

            try:
                return 读取页(索引)
            except Exception as 异常:
                if not 索引 or not 异常.args or 异常.args[0] != 1176:
                    raise
                return 读取页("")
    except Exception as exc:
        logger.warning("消息记录 MySQL 历史分页读取失败：错误类型=%s", type(exc).__name__)
        return []
    finally:
        _关闭连接(连接)


def 统计会话消息数(会话标识: str) -> int:
    """统计某会话在 MySQL 中的消息总数（用于判断是否还有更早历史）。"""
    if not _MySQL可用():
        return 0
    会话标识 = str(会话标识 or "")
    连接 = _打开连接()
    if 连接 is None:
        return 0
    try:
        with 连接.cursor() as 游标:
            游标.execute(f"SELECT COUNT(*) FROM `{消息记录表名}` WHERE 会话标识=%s", (会话标识,))
            行 = 游标.fetchone()
        return int(_行字段(行, 0, "c", "COUNT(*)", 默认值=0) or 0) if 行 else 0
    except Exception as exc:
        logger.warning("消息记录 MySQL 会话消息数统计失败：错误类型=%s", type(exc).__name__)
        return 0
    finally:
        _关闭连接(连接)


def 裁剪总消息(上限: int = 0) -> None:
    """旧版热重载调用的兼容入口；历史不限条数保存，永不执行自动 DELETE。"""
    return None


def 读取元数据(key: str, 默认值: Any = None) -> Any:
    """读取一条元数据（置顶/备注/昵称等）。"""
    if not _MySQL可用():
        return 默认值
    连接 = _打开连接()
    if 连接 is None:
        return 默认值
    状态表名 = _运行状态表名()
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"SELECT state_value FROM `{状态表名}` WHERE namespace=%s AND state_key=%s LIMIT 1",
                (元数据命名空间, str(key)),
            )
            行 = 游标.fetchone()
        if 行:
            return json.loads(str(_行字段(行, 0, "state_value", 默认值="")))
    except Exception as exc:
        logger.warning("消息记录 MySQL 元数据读取失败：错误类型=%s", type(exc).__name__)
    finally:
        _关闭连接(连接)
    return 默认值


def 写入元数据(key: str, value: Any) -> bool:
    """写入一条元数据（置顶/备注/昵称等）。"""
    if not _MySQL可用():
        return False
    连接 = _打开连接()
    if 连接 is None:
        return False
    状态表名 = _运行状态表名()
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"INSERT INTO `{状态表名}` (namespace, state_key, state_value, updated_at) VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE state_value=VALUES(state_value), updated_at=VALUES(updated_at)",
                (元数据命名空间, str(key), json.dumps(value, ensure_ascii=False), int(time.time())),
            )
        连接.commit()
        return True
    except Exception as exc:
        logger.warning("消息记录 MySQL 元数据写入失败：错误类型=%s", type(exc).__name__)
        return False
    finally:
        _关闭连接(连接)


def 读取全部元数据() -> dict[str, Any]:
    if not _MySQL可用():
        return {}
    结果: dict[str, Any] = {}
    连接 = _打开连接(批次读取=True)
    if 连接 is None:
        return {}
    状态表名 = _运行状态表名()
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"SELECT state_key, state_value FROM `{状态表名}` WHERE namespace=%s",
                (元数据命名空间,),
            )
            for 行 in 游标.fetchall():
                键 = _行字段(行, 0, "state_key", 默认值="")
                值 = _行字段(行, 1, "state_value", 默认值="")
                if 键:
                    try:
                        结果[str(键)] = json.loads(str(值))
                    except (TypeError, ValueError, json.JSONDecodeError):
                        logger.debug("消息记录元数据格式无效：键=%s", str(键)[:80])
    except Exception as exc:
        logger.warning("消息记录 MySQL 元数据批量读取失败：错误类型=%s", type(exc).__name__)
        if getattr(_数据库线程配置, "严格读取", False):
            raise
    finally:
        _关闭连接(连接)
    return 结果


def 写入群信息(信息: dict[str, Any], appid: str = "") -> bool:
    """持久化一份 QQ 官方群资料；只保存公开群资料，不保存消息或凭据。"""
    if not _MySQL可用() or not isinstance(信息, dict):
        return False
    群OpenID = str(信息.get("group_openid") or "").strip()
    appid = str(appid or 信息.get("appid") or "").strip()
    信息AppID = str(信息.get("appid") or "").strip()
    if not 群OpenID or len(群OpenID) > 128 or not re.fullmatch(r"[0-9]{4,32}", appid):
        return False
    if 信息AppID and 信息AppID != appid:
        return False
    try:
        成员数 = max(0, int(信息.get("member_num") or 信息.get("group_member_num") or 0))
    except (TypeError, ValueError):
        成员数 = 0
    标签 = 信息.get("group_tags")
    if not isinstance(标签, (list, tuple)):
        标签 = [] if 标签 in (None, "") else [标签]
    标签 = [str(值).strip() for 值 in 标签 if str(值 or "").strip()]
    连接 = _打开连接()
    if 连接 is None:
        return False
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"""
                INSERT INTO `{群信息表名}` (
                    group_openid, appid, group_name, group_finger_memo,
                    group_class_text, group_tags, member_num, is_admin, updated_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    group_name=VALUES(group_name),
                    group_finger_memo=VALUES(group_finger_memo),
                    group_class_text=VALUES(group_class_text),
                    group_tags=VALUES(group_tags),
                    member_num=VALUES(member_num),
                    is_admin=VALUES(is_admin),
                    updated_at=VALUES(updated_at)
                """,
                (
                    群OpenID,
                    appid,
                    str(信息.get("group_name") or "")[:255],
                    str(信息.get("group_finger_memo") or "")[:255],
                    str(信息.get("group_class_text") or "")[:255],
                    json.dumps(标签, ensure_ascii=False),
                    成员数,
                    1 if bool(信息.get("is_admin")) else 0,
                    int(信息.get("updated_at") or time.time()),
                ),
            )
        连接.commit()
        return True
    except Exception as exc:
        logger.warning("消息记录 MySQL 群资料写入失败：错误类型=%s", type(exc).__name__)
        return False
    finally:
        _关闭连接(连接)


def 读取全部群信息(appid: str = "") -> list[dict[str, Any]]:
    """读取持久化群资料，供插件启动时恢复内存缓存。"""
    if not _MySQL可用():
        return []
    连接 = _打开连接()
    if 连接 is None:
        return []
    结果: list[dict[str, Any]] = []
    appid = str(appid or "").strip()
    if appid and not re.fullmatch(r"[0-9]{4,32}", appid):
        _关闭连接(连接)
        return []
    try:
        with 连接.cursor() as 游标:
            游标.execute(
                f"""
                SELECT group_openid, appid, group_name, group_finger_memo,
                       group_class_text, group_tags, member_num, is_admin, updated_at
                FROM `{群信息表名}`
                {"WHERE appid=%s" if appid else ""}
                """,
                (appid,) if appid else (),
            )
            for 行 in 游标.fetchall():
                群OpenID = str(_行字段(行, 0, "group_openid", 默认值="") or "").strip()
                行AppID = str(_行字段(行, 1, "appid", 默认值="") or "").strip()
                if not 群OpenID or not re.fullmatch(r"[0-9]{4,32}", 行AppID) or (appid and 行AppID != appid):
                    continue
                标签原值 = _行字段(行, 5, "group_tags", 默认值="[]")
                try:
                    标签 = json.loads(str(标签原值 or "[]"))
                except (TypeError, ValueError, json.JSONDecodeError):
                    标签 = []
                if not isinstance(标签, list):
                    标签 = [str(标签)] if 标签 else []
                try:
                    成员数 = max(0, int(_行字段(行, 6, "member_num", 默认值=0) or 0))
                except (TypeError, ValueError):
                    成员数 = 0
                try:
                    更新时间 = int(_行字段(行, 8, "updated_at", 默认值=0) or 0)
                except (TypeError, ValueError):
                    更新时间 = 0
                结果.append(
                    {
                        "group_openid": 群OpenID,
                        "appid": 行AppID,
                        "group_name": str(_行字段(行, 2, "group_name", 默认值="") or ""),
                        "group_finger_memo": str(_行字段(行, 3, "group_finger_memo", 默认值="") or ""),
                        "group_class_text": str(_行字段(行, 4, "group_class_text", 默认值="") or ""),
                        "group_tags": [str(值) for 值 in 标签 if str(值 or "").strip()],
                        "member_num": 成员数,
                        "is_admin": bool(int(_行字段(行, 7, "is_admin", 默认值=0) or 0) == 1),
                        "updated_at": 更新时间,
                    }
                )
        return 结果
    except Exception as exc:
        logger.warning("消息记录 MySQL 群资料读取失败：错误类型=%s", type(exc).__name__)
        if getattr(_数据库线程配置, "严格读取", False):
            raise
        return []
    finally:
        _关闭连接(连接)


# 与历史查询及会话摘要的前 20 列同序，所有行共用，不为每次取值重建映射。
_消息基础列名 = (
    "id", "会话标识", "消息类型", "appid", "message_id", "user_id", "nickname",
    "content", "timestamp", "ts", "is_self", "source", "recalled", "media",
    "reference_id", "refidx", "avatar", "raw_message", "member_role", "msg_seq",
)


def _行转记录(行: Any, *, 短原文: bool = False) -> dict[str, Any]:
    """MySQL 行转消息记录；兼容元组游标（默认）与字典游标。列顺序见建表语句。"""
    def 取值(索引: int, 默认值: str = "") -> str:
        值 = _行字段(行, 索引, _消息基础列名[索引], 默认值=None)
        return str(值 if 值 is not None else 默认值)

    try:
        媒体 = json.loads(取值(13, "{}"))
    except Exception:
        媒体 = {}
    记录 = {
        "id": int(取值(0, "0") or 0),
        "_session": 取值(1),
        "chat_type": 取值(2, "group") or "group",
        "appid": 取值(3),
        "message_id": _规范消息ID(取值(4)),
        "user_id": 取值(5),
        "nickname": 取值(6),
        "content": 取值(7),
        "timestamp": 取值(8),
        "ts": int(取值(9, "0") or 0),
        "is_self": str(取值(10, "0") or "0").strip() in ("1", "true", "True"),
        "source": 取值(11),
        "recalled": str(取值(12, "0") or "0").strip() in ("1", "true", "True"),
        "media": 媒体 or None,
        "reference_id": 取值(14),
        "refidx": 取值(15),
        "avatar": 取值(16),
        "raw_message": 取值(17),
        "member_role": 取值(18),
        "msg_seq": 取值(19),
        "history_origin": str(_行字段(行, 22, "history_origin", 默认值="") or ""),
        "history_order": int(_行字段(行, 23, "history_order", 默认值=0) or 0),
        "_history_db_id": int(取值(0, "0") or 0),
    }
    # 兼容旧的二十/二十四列查询和默认/字典游标；投影只供展示，不持久化或回传。
    引用快照 = _行字段(行, 20, "reference_payload", 默认值=None)
    if isinstance(引用快照, (str, bytes, bytearray)):
        try:
            引用快照 = json.loads(引用快照)
        except (TypeError, ValueError, UnicodeDecodeError):
            引用快照 = None
    if isinstance(引用快照, dict):
        记录["_reference_payload"] = 引用快照
    if 短原文:
        作者机器人, 作者昵称 = _短原文作者(
            记录["raw_message"], 记录["user_id"], 记录["chat_type"] == "user" and not 记录["is_self"],
        )
    else:
        作者机器人 = _行字段(行, 21, "author_is_bot", 默认值=None)
        作者昵称 = _行字段(行, 24, "author_nickname", 默认值=None)
    if isinstance(作者机器人, (bool, int)) and 作者机器人 in (0, 1):
        记录["is_bot"] = bool(作者机器人)
    if (
        记录["chat_type"] == "user" and not 记录["is_self"] and not 记录.get("is_bot")
        and not 记录["source"].startswith("bot_") and 记录["source"] != "web_panel"
    ):
        昵称 = _有效用户昵称(记录["user_id"], 作者昵称) if isinstance(作者昵称, str) else ""
        if 昵称:
            记录["nickname"] = 昵称
            记录["nickname_blank"] = False
        elif isinstance(作者昵称, str) and 作者昵称 and all(
            字符.isspace() or unicodedata.category(字符) in {"Cc", "Cf", "Zs", "Zl", "Zp"}
            for 字符 in 作者昵称
        ):
            记录["nickname"] = ""
            记录["nickname_blank"] = True
        elif any(ord(字符) < 32 or 127 <= ord(字符) <= 159 for 字符 in 记录["nickname"]):
            # 旧记录可能曾直接保存控制字符；展示不泄漏它，缺失投影不误标空白。
            记录["nickname"] = ""
    return 记录
