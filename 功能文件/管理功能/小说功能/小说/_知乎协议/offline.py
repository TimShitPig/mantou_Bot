"""离线解码：只凭分享链接本身能拿到什么（不联网、不读登录态）。

结论（2026-11-06 实测 + APK 静态分析，详见 docs/soia_resolution.md 与 logs/samples/）
--------------------------------------------------------------------------------
`soia.zhihu.com/km_paid_content/share` 的 `mst` 是服务端签发的分享票据，
不是本地可逆的密文。整条链路在设备上实测为：

1. 分享时 App 调 `GET https://api.zhihu.com/pluton/products/<book>/paid_column/share?section_id=<section>`，
   由服务端返回带 `mst` 的分享链接；同一本书每次分享的 mst 都不同（5 组样本可证）。
2. 打开链接时 `ShareDecodeFragment` 构造
   `POST https://api.zhihu.com/kmap/share_restore`，线上请求体 `{"scene":"oia", "query_info":…}`。
3. 服务端返回 `{"statusCode":200,"message":"","data":{"router":"zhihu://market/paid_column/<book>/section/<section>?…"}}`，
   App 再用 `router.o->o(context, data.router)` 打开 SipHostActivity，
   落地页的 `business_id` / `track_id` 就是 book / section。
4. 对照：无效 mst 的响应体只有 90 字节（有效为 338 字节），不跳转阅读器。

结论：mst → book/section 的映射只存在于服务端响应里，本地没有可逆算法。
本模块不猜测、不伪造：
- 链接本身已带故事路径或明确的 bookid / bookId / book_id 等参数时直接解析；
- 否则返回 `ok=False`，`blocked_reason="mst_is_server_side_ticket"`，
  并列出缺失环节与已确认的证据。
- 旧版 `km_pst` 原样保留为票据，返回 `server_side_ticket`；只表示需要换票，
  不表示该旧票据已经通过真实服务端验证。

换票请求/响应的字段模型见 `zhihu_share/share_exchange.py`（纯本地、无硬编码 ID）。
联网入口为 `zhihu_share.decode()` / `get_bookid()`，只依赖标准库和本包源码，
自动建立内存匿名会话。2026-11-19 已用该入口在线验证三本书的新票据，只有
服务端返回成功路由时才提取 ID。
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import asdict, dataclass, field

from .parser import parse

BASE62_RE = re.compile(r"^[0-9A-Za-z]{16,64}$")


@dataclass
class OfflineResult:
    url: str
    ok: bool
    params: dict[str, str] = field(default_factory=dict)
    mst: str | None = None
    book_id: str | None = None
    section_id: str | None = None
    chapter_id: str | None = None
    landing_url: str | None = None
    blocked_reason: str | None = None
    missing: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    km_pst: str | None = None
    # 仅描述链接携带的票据；两种并存时优先 mst，原值始终保留在 params。
    ticket: dict[str, str] | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def parse_params(url: str) -> dict[str, str]:
    split = urllib.parse.urlsplit(url)
    return {
        key: values[0]
        for key, values in urllib.parse.parse_qs(split.query, keep_blank_values=True).items()
    }


def decode(url: str) -> OfflineResult:
    """复用链接识别规则；单条付费链接有明文 book_id 才算离线成功。"""
    result = OfflineResult(url="" if url is None else str(url), ok=False)
    candidates = [match for match in parse(url).matches
                  if match.matched and match.resource_type == "paid_content"]
    if not candidates:
        result.blocked_reason = "not_a_paid_share_link"
        result.missing = ["知乎故事详情链接或 km_paid_content/share 分享链接"]
        return result
    if len(candidates) != 1:
        result.blocked_reason = "ambiguous_paid_links"
        result.missing = ["一次提供一条付费内容链接"]
        return result

    match = candidates[0]
    result.url = match.url
    result.params = dict(match.params)
    result.mst = mst = match.params.get("mst") or None
    result.km_pst = km_pst = match.params.get("km_pst") or None
    if mst and mst.strip():
        result.ticket = {"type": "mst", "value": mst}
    elif km_pst and km_pst.strip():
        result.ticket = {"type": "km_pst", "value": km_pst}
    result.book_id = match.ids.get("book_id")
    result.section_id = match.ids.get("section_id")
    result.chapter_id = match.ids.get("chapter_id") or result.section_id
    if result.book_id:
        result.ok = True
        result.landing_url = match.canonical_url or match.url
        result.notes.extend(match.notes)
        result.notes.append("书籍 ID 来自链接自身的明文路径或参数，无需换票；未联网验证内容")
        return result

    if result.ticket is None:
        result.blocked_reason = "missing_mst"
        result.missing = ["mst 或 km_pst 参数"]
        return result

    # 保留 mst 的旧失败码；旧票据仅确认存在，不冒充已通过线上换票。
    result.blocked_reason = ("mst_is_server_side_ticket" if result.ticket["type"] == "mst"
                             else "server_side_ticket")
    if result.ticket["type"] == "km_pst":
        result.missing = ["支持该 km_pst 票据的 App 换票响应及其中的真实书籍 ID"]
        result.evidence = [
            "链接携带旧版 km_pst 票据，但没有明文 book_id",
            "本地只解析并保留 km_pst 原值，没有将其改名为 mst，也未验证线上换票结果",
        ]
        result.notes.append("km_pst 不能作为 bookid；须由对应分享链路换票后再提取 ID")
        return result
    result.missing = [
        "App 服务端换票接口 POST https://api.zhihu.com/kmap/share_restore 的响应 data.router",
        "可用的 App 换票会话或请求环境",
    ]
    result.evidence = [
        ("mst 为 base62 随机票据，每次分享重新生成，长度/字符集与业务 ID 无关"
         if BASE62_RE.match(mst) else "mst 为不透明字符串，长度/字符集与业务 ID 无关"),
        "分享时 App 调 GET /pluton/products/<book>/paid_column/share?section_id=<section> 由服务端签发带 mst 的链接",
        "同一本书多次分享得到的 mst 都不同（logs/samples/ 下 5 组样本，含同一本书的 2 个不同 mst）",
        "打开链接时 ShareDecodeFragment 构造 POST /kmap/share_restore，线上 body {scene, query_info}",
        "响应 ShareDecode{statusCode, message, data.router}；statusCode==200 时用 data.router 打开 SipHostActivity",
        "落地页 structure 日志 key_router_raw_url=zhihu://market/paid_column/<book>/section/<section>?…is_share_data=true，business_id/track_id 即真实 ID",
        "对照：无效 mst 的换票响应仅 90 字节（有效为 338 字节），且不进入阅读器",
    ]
    result.notes.append("未做任何猜测；离线阶段没有可用 ID，换票请求/响应模型见 share_exchange.py")
    return result


def decode_json(url: str, indent: int = 2) -> str:
    import json

    return json.dumps(decode(url).to_dict(), ensure_ascii=False, indent=indent)
