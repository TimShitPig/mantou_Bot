"""基础模块按职责分包，升级时沿用已加载模块的对象和全局状态。"""

import importlib
import sys
from pathlib import Path


_旧版分类 = {
    "QQ官方": ("QQ官方交互桥", "QQ官方消息发送", "QQ官方素材", "QQ官方错误", "QQ官方频率限制"),
    "消息管理": ("消息工具", "消息日志防护", "消息记录", "消息记录存储"),
    "媒体归档": ("图床媒体归档", "自建图床"),
    "数据存储": ("文件缓存", "运行状态数据库"),
    "插件运行": ("插件生命周期", "机器人作用域", "权限工具"),
    "基础指令": ("帮助功能", "状态功能"),
}


def 接管旧版模块() -> set[str]:
    """仅升级进程需要旧名。保留在途协程的相对导入及回调的 __module__ 身份。"""
    已载入 = set()
    for 分类, 模块列表 in _旧版分类.items():
        for 名称 in 模块列表:
            旧模块 = sys.modules.get(f"{__name__}.{名称}")
            if 旧模块 is None:
                continue
            分类包 = importlib.import_module(f"{__name__}.{分类}")
            新名 = f"{分类包.__name__}.{名称}"
            if sys.modules.get(新名, 旧模块) is not 旧模块:
                raise ImportError(f"基础模块重复加载：{名称}")
            # reload 按旧模块名查找源码，分类目录要优先于升级残留的旧文件。
            目录 = str(Path(__file__).resolve().parent / 分类)
            if 目录 not in __path__:
                __path__.insert(0, 目录)
            sys.modules[新名] = 旧模块
            setattr(分类包, 名称, 旧模块)
            已载入.add(新名)
    return 已载入
