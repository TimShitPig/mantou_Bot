from __future__ import annotations

import time
import threading
import hashlib
import json
import ipaddress
import re
import socket
import ssl
from contextlib import contextmanager
from typing import Any
from urllib.parse import urlsplit
from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 获取当前机器人AppID

运行状态数据库表名 = "mantou_runtime_state"
数据库配置分类名 = "database_settings"
_运行状态表结构版本 = 1
_已确保运行状态表: set[tuple[int, str]] = globals().get("_已确保运行状态表", set())
_运行状态表锁 = globals().get("_运行状态表锁") or threading.Lock()
# 这里只列插件业务设置。聊天记录、未读、关系和媒体继续使用各自的 AppID 会话键。
共享业务状态命名空间 = frozenset({
    "novel_pan_auth", "novel_pan_account_selection", "qq_reader_auth",
    "qidian_auth", "jinjiang_auth", "stv_auth", "zhihu_auth", "zlibrary_accounts",
    "admin_whitelist", "novel_pan_enabled", "novel_share_pan",
    "novel_feature_switch", "msg_console_layout", "group_ad_protection", "group_join_welcome",
})
_机器人状态快照缓存 = globals().get("_机器人状态快照缓存") or set()
_机器人状态快照锁 = globals().get("_机器人状态快照锁") or threading.RLock()
_机器人快照标记 = "__bot_scope_v1__"


def _旧空间(appid: str, 名称: str) -> str:
    return "bot_" + hashlib.sha256(f"{appid}\x1f{名称}".encode()).hexdigest()[:56]


def _初始化共享状态(游标, 表名, 来源, 原始, 新空间):
    # 沿用已共享账号的空间和标记。导入和标记同事务，删除、重载或并发初始化均不复活旧记录。
    游标.execute(
        f"INSERT IGNORE INTO `{表名}` (namespace,state_key,state_value,updated_at) VALUES (%s,%s,%s,%s)",
        (新空间, _机器人快照标记, "1", int(time.time())),
    )
    if not 游标.rowcount:
        return
    占位 = ",".join(["%s"] * len(来源))
    游标.execute(f"SELECT 1 FROM `{表名}` WHERE namespace IN ({占位}) LIMIT 1", tuple(来源))
    排除 = [_机器人快照标记]
    if not 游标.fetchone():
        来源, 占位 = [原始], "%s"
    elif 原始 == "admin_whitelist":
        # 旧机器人的配置对照值不代表新共用配置。先采用最近一次整份名单，再重新建立对照值。
        排除.append("config_snapshot")
    忽略 = ",".join(["%s"] * len(排除))
    游标.execute(
        f"INSERT IGNORE INTO `{表名}` (namespace,state_key,state_value,updated_at) "
        f"SELECT %s,state_key,state_value,updated_at FROM `{表名}` "
        f"WHERE namespace IN ({占位}) AND state_key NOT IN ({忽略}) ORDER BY updated_at DESC, namespace ASC",
        (新空间, *来源, *排除),
    )


def _机器人状态命名空间(配置: Any, 命名空间: str, *, 只读: bool = False) -> str:
    原始 = str(命名空间)
    if 原始 not in 共享业务状态命名空间:
        return 原始
    新空间 = "shared_" + 原始
    if not 已配置运行状态数据库(配置):
        return 新空间
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    缓存键 = (*_配置缓存键(数据库配置, 表名), 新空间)
    if 缓存键 in _机器人状态快照缓存:
        return 新空间
    批次 = getattr(_查询线程, "批次", None)
    if 只读 and 批次 and 批次.get(缓存键[:-1], False) is None:
        raise 数据库连接错误("network")
    with _机器人状态快照锁:
        if 缓存键 in _机器人状态快照缓存:
            return 新空间
        from 功能文件.管理功能.基础功能.插件运行.机器人作用域 import 枚举机器人AppID
        ids = 枚举机器人AppID(配置)
        if appid := 获取当前机器人AppID(配置):
            ids.add(appid)
        if not ids:
            # 平台延迟加载时也只访问共用空间，不提前标记升级完成。
            return 新空间
        来源 = [_旧空间(x, 原始) for x in sorted(ids)]
        with 打开数据库连接(数据库配置) as 连接:
            _确保运行状态表一次(连接, 数据库配置, 表名)
            with 连接.cursor() as 游标:
                _初始化共享状态(游标, 表名, 来源, 原始, 新空间)
            连接.commit()
        _机器人状态快照缓存.add(缓存键)
    return 新空间


def _配置缓存键(数据库配置: dict[str, Any], 表名: str) -> tuple[int, str]:
    # 密码等配置只参与不可逆指纹；热重载保留成功结果，换连接配置或结构版本重新检查。
    配置文本 = json.dumps({**数据库配置, "runtime_state_table": str(表名 or "")},
                        sort_keys=True, ensure_ascii=False, default=str)
    return _运行状态表结构版本, hashlib.sha256(配置文本.encode("utf-8")).hexdigest()


# 仅供自动提交的独立读取使用。写事务、升级迁移和用户表单连接测试不经过池。
_查询线程 = globals().get("_查询线程") or threading.local()
_查询池锁 = globals().get("_查询池锁") or threading.Lock()
_空闲查询连接: list[tuple[float, tuple[int, str], Any]] = globals().get("_空闲查询连接", [])
_查询池代次 = globals().get("_查询池代次", 0)
_查询回收器: threading.Timer | None = globals().get("_查询回收器")
_查询连接空闲秒数 = 30.0
_查询连接上限 = 8


def _释放查询连接(连接: Any) -> None:
    try:
        连接.close()
    except Exception:
        pass


def _安排查询回收() -> None:
    # 整个池只保留一个计时器，空闲时也能释放数据库连接。
    global _查询回收器
    if _查询回收器 is None and _空闲查询连接:
        剩余 = _空闲查询连接[0][0] + _查询连接空闲秒数 - time.monotonic()
        _查询回收器 = threading.Timer(max(0.1, 剩余), _回收空闲查询连接)
        _查询回收器.daemon = True
        _查询回收器.start()


def _回收空闲查询连接() -> None:
    global _查询回收器
    待关 = []
    with _查询池锁:
        if _查询回收器 is not threading.current_thread():
            return
        _查询回收器 = None
        截止 = time.monotonic() - _查询连接空闲秒数
        while _空闲查询连接 and _空闲查询连接[0][0] <= 截止:
            待关.append(_空闲查询连接.pop(0)[2])
        _安排查询回收()
    for 连接 in 待关:
        _释放查询连接(连接)


def 读取查询池统计() -> dict[str, int]:
    with _查询池锁:
        return {"idle": len(_空闲查询连接), "max_idle": _查询连接上限}


def 关闭消息查询连接() -> None:
    """停止服务时立即清空空闲连接，在途批次结束后自行关闭。"""
    global _查询池代次, _查询回收器
    with _查询池锁:
        _查询池代次 += 1
        if _查询回收器 is not None:
            _查询回收器.cancel()
            _查询回收器 = None
        待关 = list(_空闲查询连接)
        _空闲查询连接.clear()
    for _, _, 连接 in 待关:
        _释放查询连接(连接)


@contextmanager
def 只读查询批次():
    """只复用物理连接。每条查询均读已提交数据，查询结果不存入连接池。"""
    if hasattr(_查询线程, "批次"):
        yield
        return
    代次 = _查询池代次
    批次 = _查询线程.批次 = {}
    成功 = False
    try:
        yield
        成功 = True
    finally:
        del _查询线程.批次
        for 键, 连接 in 批次.items():
            if 连接 is None:
                continue
            if 成功 and 连接.open and 连接.get_autocommit():
                # PyMySQL 在普通游标关闭后仍引用最后一批行。空闲期间不保留聊天内容。
                if getattr(连接, "_result", None) is not None:
                    连接._result = None
                with _查询池锁:
                    if 代次 == _查询池代次:
                        _空闲查询连接.append((time.monotonic(), 键, 连接))
                        _安排查询回收()
                        if len(_空闲查询连接) <= _查询连接上限:
                            continue
                        # 把最近使用过的库留在池中，在锁外关闭最早归还的连接。
                        连接 = _空闲查询连接.pop(0)[2]
            _释放查询连接(连接)


# 保留消息存储的现有批次入口，嵌套的状态读取共用同一个线程租约。
消息查询批次 = 只读查询批次


def 批次持有连接(连接: Any) -> bool:
    批次 = getattr(_查询线程, "批次", None)
    return bool(批次) and any(项 is 连接 for 项 in 批次.values())


def 取得消息查询连接(数据库配置: dict[str, Any]) -> Any | None:
    """仅在显式读取批次中借用；空闲连接复用前先核对完整配置并探活。"""
    批次 = getattr(_查询线程, "批次", None)
    if 批次 is None:
        return None
    键 = _配置缓存键(数据库配置, 数据库配置["runtime_state_table"])
    if 键 in 批次:
        连接 = 批次[键]
        if 连接 is None or not 连接.open:
            # 同一请求只等待一次建连超时；下一次请求可重新连接。
            raise 数据库连接错误("network")
        return 连接
    # 从最近归还的同库连接中选择，切换数据库不驱逐其他仍在使用的配置。
    with _查询池锁:
        for i in range(len(_空闲查询连接) - 1, -1, -1):
            if _空闲查询连接[i][1] == 键:
                上次, _, 连接 = _空闲查询连接.pop(i)
                break
        else:
            连接 = None
    if 连接 is not None:
        if time.monotonic() - 上次 < _查询连接空闲秒数:
            try:
                连接.ping(reconnect=False)
            except Exception:
                pass
            else:
                批次[键] = 连接
                return 连接
        _释放查询连接(连接)
    批次[键] = None
    连接 = 打开数据库连接(数据库配置, 自动提交=True)
    批次[键] = 连接
    return 连接


@contextmanager
def _使用查询连接(数据库配置: dict[str, Any]):
    with 只读查询批次():
        连接 = 取得消息查询连接(数据库配置)
        try:
            yield 连接
        except BaseException:
            # 被上层容错处理的查询失败也必须摘除，后续子查询不可在未知状态的连接上继续。
            键 = _配置缓存键(数据库配置, 数据库配置["runtime_state_table"])
            _查询线程.批次[键] = None
            _释放查询连接(连接)
            raise


def 读取批次连接状态(配置: Any) -> str:
    """总览只检查连接。不进行手动测试所需的版本查询，不复用用户编辑中的表单。"""
    if not 已配置运行状态数据库(配置):
        return "未配置"
    try:
        with _使用查询连接(获取数据库配置(配置)):
            return "正常"
    except Exception:
        return "异常"


def _确保运行状态表一次(连接: Any, 数据库配置: dict[str, Any], 表名: str) -> None:
    """进程内缓存建表结果，避免每次状态读写都执行 DDL 和提交。"""
    键 = _配置缓存键(数据库配置, 表名)
    if 键 in _已确保运行状态表:
        return
    with _运行状态表锁:
        if 键 in _已确保运行状态表:
            return
        确保运行状态数据库表(连接, 表名)
        _已确保运行状态表.add(键)


def 读取运行状态值(配置: Any, 命名空间: str, 状态键: str, 默认值: str = "") -> str:
    if not 已配置运行状态数据库(配置):
        return 默认值
    命名空间 = _机器人状态命名空间(配置, 命名空间, 只读=True)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    with _使用查询连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        with 连接.cursor() as 游标:
            游标.execute(
                f"""
                SELECT state_value
                FROM `{表名}`
                WHERE namespace=%s AND state_key=%s
                LIMIT 1
                """,
                (str(命名空间), str(状态键)),
            )
            记录 = 游标.fetchone()
    if not 记录:
        return 默认值
    return str(记录[0] if 记录[0] is not None else 默认值)



def 批量读取运行状态值(
    配置: Any, 查询项: tuple[tuple[str, str], ...],
) -> dict[tuple[str, str], str]:
    """单次查询读取跨命名空间的指定键，不缓存值、不载入无关群状态。"""
    if not 查询项 or not 已配置运行状态数据库(配置):
        return {}
    原查询键 = list(dict.fromkeys((str(空间), str(键)) for 空间, 键 in 查询项))
    查询映射 = {(_机器人状态命名空间(配置, 空间, 只读=True), 键): (空间, 键) for 空间, 键 in 原查询键}
    查询键 = list(查询映射)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    占位 = ",".join("(%s,%s)" for _ in 查询键)
    参数 = tuple(值 for 项 in 查询键 for 值 in 项)
    with _使用查询连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        with 连接.cursor() as 游标:
            游标.execute(
                f"SELECT namespace, state_key, state_value FROM `{表名}` "
                f"WHERE (namespace, state_key) IN ({占位})",
                参数,
            )
            记录列表 = 游标.fetchall()
    return {
        查询映射[(str(记录[0]), str(记录[1]))]: str(记录[2] if 记录[2] is not None else "")
        for 记录 in 记录列表
    }

def 写入运行状态值(配置: Any, 命名空间: str, 状态键: str, 状态值: Any) -> None:
    命名空间 = _机器人状态命名空间(配置, 命名空间)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    当前时间 = int(time.time())
    with 打开数据库连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        with 连接.cursor() as 游标:
            游标.execute(
                f"""
                INSERT INTO `{表名}` (namespace, state_key, state_value, updated_at)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE state_value=VALUES(state_value), updated_at=VALUES(updated_at)
                """,
                (str(命名空间), str(状态键), str(状态值), 当前时间),
            )
        连接.commit()


def 批量写入运行状态值(
    配置: Any,
    命名空间: str,
    状态值: dict[str, Any],
) -> None:
    """用单连接单事务写入同一命名空间的多条运行状态。"""
    if not 状态值 or not 已配置运行状态数据库(配置):
        return
    命名空间 = _机器人状态命名空间(配置, 命名空间)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    当前时间 = int(time.time())
    记录列表 = [
        (str(命名空间), str(状态键), str(状态值项), 当前时间)
        for 状态键, 状态值项 in 状态值.items()
    ]
    if not 记录列表:
        return
    with 打开数据库连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        with 连接.cursor() as 游标:
            游标.executemany(
                f"""
                INSERT INTO `{表名}` (namespace, state_key, state_value, updated_at)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE state_value=VALUES(state_value), updated_at=VALUES(updated_at)
                """,
                记录列表,
            )
        连接.commit()


def 比较并更新运行状态值(
    配置: Any, 命名空间: str, 期望: dict[str, str | None],
    写入: dict[str, str], 删除: list[str] | None = None,
) -> bool:
    """锁定明确状态键并比较原值后提交；新增键只 INSERT，不覆盖并发创建。"""
    删除 = list(dict.fromkeys(删除 or []))
    键集 = sorted(期望)
    if (not 键集 or len(键集) > 1000 or not set(写入).issubset(期望)
            or not set(删除).issubset(期望) or set(删除) & set(写入)
            or not 已配置运行状态数据库(配置)):
        return False
    命名空间 = _机器人状态命名空间(配置, 命名空间)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    with 打开数据库连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        try:
            连接.begin()
            with 连接.cursor() as 游标:
                占位 = ",".join(["%s"] * len(键集))
                游标.execute(f"SELECT state_key,state_value FROM `{表名}` WHERE namespace=%s AND state_key IN ({占位}) ORDER BY state_key FOR UPDATE", (命名空间, *键集))
                当前 = {str(行[0]): str(行[1]) for 行 in 游标.fetchall()}
                if any(当前.get(键) != 值 for 键, 值 in 期望.items()):
                    连接.rollback()
                    return False
                for 键, 值 in 写入.items():
                    if 期望[键] is None:
                        游标.execute(f"INSERT INTO `{表名}` (namespace,state_key,state_value,updated_at) VALUES (%s,%s,%s,%s)", (命名空间, 键, 值, int(time.time())))
                    else:
                        游标.execute(f"UPDATE `{表名}` SET state_value=%s,updated_at=%s WHERE namespace=%s AND state_key=%s", (值, int(time.time()), 命名空间, 键))
                for 键 in 删除:
                    游标.execute(f"DELETE FROM `{表名}` WHERE namespace=%s AND state_key=%s", (命名空间, 键))
            连接.commit()
            return True
        except Exception:
            连接.rollback()
            raise


def 读取运行状态命名空间(配置: Any, 命名空间: str, *, 键前缀: str = "") -> dict[str, str]:
    if not 已配置运行状态数据库(配置):
        return {}
    命名空间 = _机器人状态命名空间(配置, 命名空间, 只读=True)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    with _使用查询连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        with 连接.cursor() as 游标:
            SQL = f"SELECT state_key, state_value FROM `{表名}` WHERE namespace=%s"
            参数 = [str(命名空间)]
            if 键前缀:
                # 由参数传入匹配文本；用显式转义字符保留键中的百分号和下划线。
                SQL += " AND state_key LIKE %s ESCAPE '='"
                参数.append(键前缀.replace("=", "==").replace("%", "=%").replace("_", "=_") + "%")
            游标.execute(SQL, tuple(参数))
            记录列表 = 游标.fetchall()
    return {
        str(记录[0]): str(记录[1] if 记录[1] is not None else "") for 记录 in 记录列表
        if str(记录[0]) != _机器人快照标记
    }


def 迁移运行状态键(配置: Any, 命名空间: str, 标记: str, 生成映射: Any) -> None:
    """按完整旧键复制到新键。仅迁移一次，已有新值优先，同一目标键取最近更新的旧值。"""
    空间 = _机器人状态命名空间(配置, 命名空间)
    数据库 = 获取数据库配置(配置)
    表 = 数据库["runtime_state_table"]
    with 打开数据库连接(数据库) as 连接:
        _确保运行状态表一次(连接, 数据库, 表)
        with 连接.cursor() as 游标:
            插入 = f"INSERT IGNORE INTO `{表}` (namespace,state_key,state_value,updated_at) VALUES (%s,%s,%s,%s)"
            游标.execute(插入, (空间, 标记, "1", int(time.time())))
            if 游标.rowcount:
                游标.execute(
                    f"SELECT state_key,state_value,updated_at FROM `{表}` WHERE namespace=%s "
                    "ORDER BY updated_at DESC, state_key FOR UPDATE", (空间,),
                )
                记录 = 游标.fetchall()
                映射 = 生成映射({键: 值 for 键, 值, _ in 记录})
                新记录 = [(空间, 映射[键], 值, 时间) for 键, 值, 时间 in 记录 if 键 in 映射]
                if 新记录:
                    游标.executemany(插入, 新记录)
        连接.commit()


def 删除运行状态值(配置: Any, 命名空间: str, 状态键: str) -> None:
    """按命名空间+键删除一条运行状态；用于控制台持久会话等场景。"""
    命名空间 = _机器人状态命名空间(配置, 命名空间)
    数据库配置 = 获取数据库配置(配置)
    表名 = 数据库配置.get("runtime_state_table") or 运行状态数据库表名
    with 打开数据库连接(数据库配置) as 连接:
        _确保运行状态表一次(连接, 数据库配置, 表名)
        with 连接.cursor() as 游标:
            游标.execute(
                f"""
                DELETE FROM `{表名}`
                WHERE namespace=%s AND state_key=%s
                """,
                (str(命名空间), str(状态键)),
            )
        连接.commit()


def 读取布尔运行状态值(
    配置: Any, 命名空间: str, 状态键: str, 默认值: bool = True
) -> bool:
    默认文本 = "1" if 默认值 else "0"
    文本 = 读取运行状态值(配置, 命名空间, 状态键, 默认文本).strip().lower()
    if 文本 in {"1", "true", "yes", "on", "开启"}:
        return True
    if 文本 in {"0", "false", "no", "off", "关闭"}:
        return False
    return bool(默认值)


def 写入布尔运行状态值(配置: Any, 命名空间: str, 状态键: str, 状态值: bool) -> None:
    写入运行状态值(配置, 命名空间, 状态键, "1" if 状态值 else "0")


def 确保运行状态数据库表(连接: Any, 表名: str) -> None:
    with 连接.cursor() as 游标:
        游标.execute(
            f"""
            CREATE TABLE IF NOT EXISTS `{表名}` (
                namespace VARCHAR(64) NOT NULL,
                state_key VARCHAR(128) NOT NULL,
                state_value TEXT NOT NULL,
                updated_at BIGINT NOT NULL,
                PRIMARY KEY (namespace, state_key)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """
        )
    连接.commit()


def 获取数据库配置(配置: Any) -> dict[str, Any]:
    """读取通用运行状态数据库配置，并兼容历史配置字段。"""
    用户名 = str(
        读取数据库配置值(配置, "database_user", "user_activation_database_user") or ""
    ).strip()
    数据库名 = str(
        读取数据库配置值(配置, "database_name", "user_activation_database_name")
        or ""
    ).strip() or 用户名
    主机, 端口 = _规范化数据库地址(
        读取数据库配置值(配置, "database_host", "user_activation_database_host"),
        读取数据库配置值(配置, "database_port", "user_activation_database_port"),
    )
    加密模式 = str(读取数据库配置值(配置, "database_ssl_mode") or "preferred").strip().lower()
    if 加密模式 not in {"preferred", "required", "verify_identity", "disabled"}:
        raise 数据库连接错误("configuration")
    超时原值 = 读取数据库配置值(配置, "database_connect_timeout")
    try:
        连接超时 = int(str(超时原值).strip()) if 超时原值 is not None else 10
    except (TypeError, ValueError):
        raise 数据库连接错误("configuration") from None
    if not 1 <= 连接超时 <= 60:
        raise 数据库连接错误("configuration")
    数据库配置 = {
        "host": 主机,
        "port": 端口,
        "user": 用户名,
        "password": str(
            读取数据库配置值(
                配置, "database_password", "user_activation_database_password"
            )
            or ""
        ),
        "database": 数据库名,
        "runtime_state_table": 运行状态数据库表名,
        "ssl_mode": 加密模式,
        "ssl_ca": str(读取数据库配置值(配置, "database_ssl_ca") or "").strip(),
        "connect_timeout": 连接超时,
    }
    缺少字段 = [字段 for 字段 in ("host", "user", "database") if not 数据库配置[字段]]
    if 缺少字段:
        raise 数据库连接错误("configuration")
    return 数据库配置


def 已配置运行状态数据库(配置: Any) -> bool:
    """只判断配置是否完整（库名缺省用用户名）；未配置时读取状态不应尝试连接 MySQL。"""
    用户名 = str(
        读取数据库配置值(配置, "database_user", "user_activation_database_user") or ""
    ).strip()
    主机 = str(
        读取数据库配置值(配置, "database_host", "user_activation_database_host") or ""
    ).strip()
    return bool(主机 and 用户名)


def 检查运行状态数据库(配置: Any) -> str:
    """按需执行一次数据库连通性检查，不返回连接参数或异常原文。"""
    return str(测试运行状态数据库连接(配置)["status"])


数据库连接提示 = {
    "configuration": "数据库配置无效，请检查地址格式、端口、加密模式和超时",
    "dependency": "数据库驱动或认证依赖缺失，请更新插件依赖",
    "dns": "数据库域名解析失败，请检查地址与服务器 DNS",
    "timeout": "数据库连接超时，请检查公网端口、安全组与防火墙",
    "network": "数据库网络连接失败，请检查监听地址、端口和访问规则",
    "tls": "数据库加密连接失败，请检查 TLS 模式与证书",
    "tls_required": "数据库要求加密连接，请启用 TLS",
    "tls_unavailable": "目标数据库未提供 TLS，请检查服务端加密配置",
    "authentication": "数据库账号或密码校验失败",
    "host_denied": "数据库未允许当前服务器访问，请检查账号来源授权",
    "permission": "数据库账号权限不足，请检查目标数据库授权",
    "database_missing": "目标数据库不存在，请先创建数据库或检查库名",
    "auth_plugin": "数据库认证方式不可用，请更新驱动并检查账号认证配置",
    "server_busy": "数据库连接数已满，请稍后重试",
    "unknown": "数据库连接失败，请检查后端受控诊断信息",
}


class 数据库连接错误(RuntimeError):
    def __init__(self, 原因: str, mysql_code: int | None = None):
        self.reason = 原因 if 原因 in 数据库连接提示 else "unknown"
        self.mysql_code = mysql_code
        super().__init__(数据库连接提示[self.reason])


def _规范化数据库地址(地址: Any, 端口: Any = None) -> tuple[str, int]:
    文本 = str(地址 or "").strip()
    if not 文本 or re.search(r"[\s\x00-\x1f\x7f]", 文本):
        raise 数据库连接错误("configuration")
    独立端口 = None
    if 端口 is not None and str(端口).strip():
        try:
            独立端口 = int(str(端口).strip())
        except (TypeError, ValueError):
            raise 数据库连接错误("configuration") from None
    try:
        if "://" not in 文本 and 文本.count(":") > 1 and not 文本.startswith("["):
            ipaddress.IPv6Address(文本)
            主机, 内嵌端口 = 文本, None
        else:
            解析 = urlsplit(文本 if "://" in 文本 else "mysql://" + 文本)
            if (解析.scheme.lower() != "mysql" or 解析.username is not None
                    or 解析.password is not None or 解析.path not in {"", "/"}
                    or 解析.query or 解析.fragment):
                raise ValueError("address")
            主机, 内嵌端口 = 解析.hostname or "", 解析.port
        if not 主机 or any(符号 in 主机 for 符号 in "/\\@?#;"):
            raise ValueError("host")
        if ":" not in 主机:
            主机 = 主机.encode("idna").decode("ascii")
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,253}", 主机):
                raise ValueError("host")
        else:
            ipaddress.IPv6Address(主机)
    except (ValueError, UnicodeError):
        raise 数据库连接错误("configuration") from None
    if 独立端口 is not None and 内嵌端口 is not None and 独立端口 != 内嵌端口:
        raise 数据库连接错误("configuration")
    最终端口 = 独立端口 if 独立端口 is not None else 内嵌端口 if 内嵌端口 is not None else 3306
    if not 1 <= 最终端口 <= 65535:
        raise 数据库连接错误("configuration")
    return 主机, 最终端口


def _分类数据库连接异常(异常: BaseException) -> tuple[str, int | None]:
    已检查: set[int] = set()
    待检查: list[BaseException] = [异常]
    错误码 = None
    while 待检查:
        当前 = 待检查.pop(0)
        if id(当前) in 已检查:
            continue
        已检查.add(id(当前))
        if isinstance(当前, 数据库连接错误):
            return 当前.reason, 当前.mysql_code
        if isinstance(当前, (ImportError, ModuleNotFoundError)):
            return "dependency", 错误码
        if isinstance(当前, socket.gaierror):
            return "dns", 错误码
        if isinstance(当前, ssl.SSLError):
            return "tls", 错误码
        if isinstance(当前, (TimeoutError, socket.timeout)):
            return "timeout", 错误码
        参数 = getattr(当前, "args", ())
        if 参数 and type(参数[0]) is int and 1000 <= 参数[0] <= 9999:
            错误码 = 参数[0]
        # PyMySQL 对操作系统连接异常保留 original_exception。
        for 关联 in (getattr(当前, "original_exception", None), 当前.__cause__, 当前.__context__):
            if isinstance(关联, BaseException):
                待检查.append(关联)
        if isinstance(当前, RuntimeError) and "cryptography" in str(当前).lower():
            return "dependency", 错误码
    原因 = {
        1040: "server_busy", 1044: "permission", 1045: "authentication", 1049: "database_missing",
        1130: "host_denied", 1142: "permission", 1143: "permission", 1251: "auth_plugin",
        1524: "auth_plugin", 2002: "network", 2003: "network", 2005: "dns",
        2006: "network", 2013: "network", 2026: "tls", 2059: "auth_plugin",
        2061: "auth_plugin", 3159: "tls_required",
    }.get(错误码, "network" if isinstance(异常, OSError) else "unknown")
    return 原因, 错误码


def _建立数据库连接(数据库配置: dict[str, Any], *, 自动提交: bool = False) -> Any:
    try:
        import pymysql
        from pymysql.constants import CLIENT
    except ImportError as 异常:
        raise 数据库连接错误("dependency") from 异常
    模式 = str(数据库配置.get("ssl_mode") or "preferred")
    if 模式 not in {"preferred", "required", "verify_identity", "disabled"}:
        raise 数据库连接错误("configuration")
    参数 = {
        "host": 数据库配置["host"], "port": 数据库配置["port"],
        "user": 数据库配置["user"], "password": 数据库配置["password"],
        "database": 数据库配置["database"], "charset": "utf8mb4", "autocommit": 自动提交,
        "connect_timeout": 数据库配置.get("connect_timeout", 10),
        "read_timeout": max(15, 数据库配置.get("connect_timeout", 10)),
        "write_timeout": max(15, 数据库配置.get("connect_timeout", 10)),
    }
    if 模式 != "disabled":
        if 模式 == "verify_identity":
            try:
                参数["ssl"] = ssl.create_default_context(cafile=数据库配置.get("ssl_ca") or None)
            except (OSError, ssl.SSLError) as 异常:
                raise 数据库连接错误("tls") from 异常
        else:
            上下文 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            上下文.check_hostname = False
            上下文.verify_mode = ssl.CERT_NONE
            参数["ssl"] = 上下文
    else:
        参数["ssl_disabled"] = True
    if 模式 in {"required", "verify_identity"}:
        class 必须加密连接(pymysql.connections.Connection):
            def _request_authentication(self):
                # 上游仅在服务端声明 SSL 时协商；在认证发送前强制拒绝无 TLS 服务端。
                if not self.server_capabilities & CLIENT.SSL:
                    raise 数据库连接错误("tls_unavailable")
                return super()._request_authentication()
        return 必须加密连接(**参数)
    return pymysql.connect(**参数)


def 测试运行状态数据库连接(配置: Any) -> dict[str, Any]:
    """只连接指定数据库并 SELECT，探测不创建库、表或运行状态。"""
    if not 已配置运行状态数据库(配置):
        return {"ok": False, "status": "未配置", "reason": "configuration", "message": "请先填写数据库地址和用户名", "mysql_code": None, "version": "", "tls": False}
    连接 = None
    try:
        数据库配置 = 获取数据库配置(配置)
        连接 = _建立数据库连接(数据库配置)
        with 连接.cursor() as 游标:
            游标.execute("SELECT 1, VERSION()")
            记录 = 游标.fetchone()
        版本原文 = str((记录.get("VERSION()") if isinstance(记录, dict) else 记录[1]) or "")
        版本 = re.match(r"[0-9]+(?:\.[0-9]+){1,3}(?:-MariaDB)?", 版本原文)
        return {"ok": True, "status": "正常", "reason": "connected", "message": "数据库连接正常", "mysql_code": None, "version": 版本.group(0) if 版本 else "", "tls": bool(getattr(连接, "_secure", False))}
    except Exception as 异常:
        原因, 错误码 = _分类数据库连接异常(异常)
        return {"ok": False, "status": "异常", "reason": 原因, "message": 数据库连接提示[原因], "mysql_code": 错误码, "version": "", "tls": False}
    finally:
        if 连接 is not None:
            try:
                连接.close()
            except Exception:
                pass


def 打开数据库连接(数据库配置: dict[str, Any], *, 自动提交: bool = False) -> Any:
    """打开 MySQL 连接；目标库不存在时自动创建。"""
    库名 = str(数据库配置.get("database") or "").strip()
    if not 库名:
        raise 数据库连接错误("configuration")
    临时连接 = None
    try:
        return _建立数据库连接(数据库配置, 自动提交=自动提交)
    except Exception as 连接异常:
        # 只有 MySQL 1049（未知数据库）需要建库。网络/鉴权失败继续建库
        # 只会重复等待连接超时，占住控制台或消息写入线程。
        原因, 错误码 = _分类数据库连接异常(连接异常)
        if 错误码 != 1049:
            raise 数据库连接错误(原因, 错误码) from 连接异常
        try:
            临时连接 = _建立数据库连接({**数据库配置, "database": None})
            with 临时连接.cursor() as 游标:
                游标.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{库名.replace('`', '``')}` "
                    "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            临时连接.commit()
            return _建立数据库连接(数据库配置, 自动提交=自动提交)
        except Exception as 建库异常:
            原因, 错误码 = _分类数据库连接异常(建库异常)
            raise 数据库连接错误(原因, 错误码) from 建库异常
        finally:
            if 临时连接 is not None:
                try:
                    临时连接.close()
                except Exception:
                    pass


_配置字段缺失 = object()


def 读取数据库配置值(配置: Any, *字段列表: str) -> Any:
    """规范字段只有真正缺失时才兼容旧别名，明确空值不复活旧连接参数。"""
    for 字段名 in 字段列表:
        值 = 读取配置字段(配置, 字段名, _配置字段缺失)
        if 值 is not _配置字段缺失:
            return 值
    return None


def 读取配置字段(配置: Any, 字段名: str, 默认值: Any = None) -> Any:
    if 配置 is None:
        return 默认值
    配置字典 = 获取配置字典(配置)
    来源列表 = [配置字典] if 配置字典 is not None else []
    if 配置字典 is not 配置:
        来源列表.append(配置)
    for 来源 in 来源列表:
        # 与网页编辑器一致：当前 schema 分类优先于旧根字段。
        # 中文旧分类仅在两种规范存储均缺失时兼容，空串/None 都是明确值。
        for 分类名 in (数据库配置分类名, None, "数据库配置"):
            分类 = 来源 if 分类名 is None else 读取字段(来源, 分类名, _配置字段缺失)
            if 分类 is _配置字段缺失 or 分类 is None:
                continue
            值 = 读取字段(分类, 字段名, _配置字段缺失)
            if 值 is not _配置字段缺失:
                return 值
    return 默认值


def 获取配置字典(配置: Any) -> dict[str, Any] | None:
    if isinstance(配置, dict):
        return 配置
    获取方法 = getattr(配置, "get_config", None)
    if callable(获取方法):
        try:
            数据 = 获取方法()
            if isinstance(数据, dict):
                return 数据
        except Exception:
            pass
    for 字段名 in ("data", "obj"):
        数据 = getattr(配置, 字段名, None)
        if isinstance(数据, dict):
            return 数据
    return None


def 读取字段(对象: Any, 字段名: str, 默认值: Any = None) -> Any:
    if isinstance(对象, dict):
        return 对象.get(字段名, 默认值)
    值 = getattr(对象, 字段名, _配置字段缺失)
    if 值 is not _配置字段缺失:
        return 值
    return 读取旧版配置字段(对象, 字段名, 默认值)


def 读取旧版配置字段(配置: Any, 字段名: str, 默认值: Any = None) -> Any:
    获取方法 = getattr(配置, "get", None)
    if callable(获取方法):
        try:
            return 获取方法(字段名, 默认值)
        except TypeError:
            # 仅接受单参数的旧对象无存在性接口时，None 保持缺失语义。
            try:
                值 = 获取方法(字段名)
                return 默认值 if 值 is None else 值
            except Exception:
                pass
        except Exception:
            pass
    return 默认值


def 安全整数(值: Any, 默认值: int) -> int:
    try:
        return int(str(值).strip())
    except (TypeError, ValueError):
        return 默认值
