"""分享票据换票链路的纯 Python 模型（不含任何写死的业务 ID）。

本模块记录的是 2026-11-06 在 127.0.0.1:16384 上实测 + APK 静态分析确认的结构：

    分享链接(soia.zhihu.com/km_paid_content/share?...&mst=...)
        └─ App 打开 → ShareDecodeFragment
              └─ POST https://api.zhihu.com/kmap/share_restore
                    body: {"scene": "oia", "query_info": <分享链接去掉固定前缀后的串>}
                    resp: {"statusCode": 200, "message": "", "data": {"router": "zhihu://market/paid_column/<book>/section/<section>?..."}}
              └─ com.zhihu.android.app.router.o->o(context, data.router)
                    └─ SipHostActivity 阅读器，business_id / track_id 即 book / section

同时实测：分享链接本身是 App 调
    GET https://api.zhihu.com/pluton/products/<book>/paid_column/share?section_id=<section>
由服务端签发的；同一本书每次分享得到的 mst 都不同（见 logs/samples/），
说明 mst 是服务端随机票据，不是本地可逆编码。

因此：
  * `parse_restore_response()` / `parse_router()` 是纯本地、通用的（拿到服务端返回就能还原 ID）；
  * 2026-11-19 已交叉解出 H.d 字符串常量：scene="oia"，query_info 是移除
    完整 `zhihu://km_paid_content/share?` 前缀后的原始查询串（保留百分号编码）；
  * 没有服务端响应时，本模块不会凭空产出 ID。
"""

from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import asdict, dataclass, field

RESTORE_URL = "https://api.zhihu.com/kmap/share_restore"
PAID_SHARE_PATH = "/km_paid_content/share"

# 服务端换票成功的状态码（APK 内 ShareDecode.validate() 判断 statusCode == 200）
RESTORE_OK_STATUS = 200

ROUTER_ID_RE = re.compile(
    r"/(?:market|story)?/?(?:paid_column|manuscript)/(\d+)(?:/(?:manuscript|section))?/(\d+)"
)
ROUTER_ID_RE_ALT = re.compile(
    r"paid_column/(\d+)/(?:manuscript|section)/(\d+)"
)


@dataclass
class RestoreRequest:
    method: str
    url: str
    body: dict
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RestoreResult:
    ok: bool
    status_code: int | None = None
    message: str | None = None
    router: str | None = None
    book_id: str | None = None
    section_id: str | None = None
    error: str | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def to_deeplink(share_url: str) -> str:
    """soia 分享页 → App 可解析的 zhihu:// 深链（与 RouterPortalActivity 的入参一致）。"""
    parts = urllib.parse.urlsplit(share_url)
    if parts.scheme in ("zhihu", "zhvip"):
        return urllib.parse.urlunsplit(("zhihu", parts.netloc, parts.path, parts.query, ""))
    if parts.hostname in {"soia.zhihu.com", "oia.zhihu.com", "story.zhihu.com"}:
        return "zhihu://" + parts.path.lstrip("/") + ("?" + parts.query if parts.query else "")
    return share_url


def query_info(url: str) -> str:
    """ShareDecodeFragment 里 queryInfo 的来源：把入参 URL 的固定前缀替换为空串。

    2026-11-19 从 H.d 常量解出完整前缀 `zhihu://km_paid_content/share?`。
    HTTPS 与 zhvip 输入先规范化为同等的 App 深链；queryInfo 只保留查询串。
    不解析/重编码查询参数，避免改动 mst、参数顺序和 fallback_url 编码。
    """
    parts = urllib.parse.urlsplit(url)
    return parts.query


def build_restore_request(share_url: str, scene: str = "oia") -> RestoreRequest:
    """构造换票请求；scene 与前缀已由 APK 字符串常量交叉验证。"""
    # Match the observed11.17 DTO property order; ciphertext depends on bytes.
    body = {"query_info": query_info(share_url), "scene": scene}
    return RestoreRequest(
        method="POST",
        url=RESTORE_URL,
        body=body,
        notes=[
            "scene='oia'、query_info 仅原始查询串，依据 2026-11-19 H.d 常量与 JsonProperty 字段注解",
            "换票的加密正文携带 X-Zse-93，省略 X-Zse-96",
        ],
    )


def parse_restore_response(text: str) -> RestoreResult:
    """解析 /kmap/share_restore 的响应 JSON（字段名来自 APK 的 ShareDecode / ShareDecode$Data）。

    设备实测响应是 snake_case（`status_code`/`data.router`），APK 反序列化模型用
    camelCase（`statusCode`），这里两者都兼容。
    """
    try:
        payload = json.loads(text)
    except Exception as exc:
        return RestoreResult(ok=False, error=f"响应不是合法 JSON: {exc}")

    if not isinstance(payload, dict):
        return RestoreResult(ok=False, error="响应 JSON 顶层必须是对象")
    status = payload.get("status_code", payload.get("statusCode"))
    message = payload.get("message")
    data = payload.get("data") or {}
    router = data.get("router") if isinstance(data, dict) else None

    result = RestoreResult(ok=False, status_code=status, message=message, router=router)
    if status != RESTORE_OK_STATUS:
        result.error = f"status_code={status} message={message!r}"
        return result
    if not isinstance(router, str) or not router:
        result.error = "status_code=200 但 data.router 为空"
        return result

    ids = parse_router(router)
    if ids:
        result.book_id, result.section_id = ids
        result.ok = True
    else:
        result.error = f"router 无法解析出 book/section: {router!r}"
    return result


def parse_router(router: str) -> tuple[str, str] | None:
    """从 router 字符串还原 (book_id, section_id)。

    实测形态（structure 日志 key_router_raw_url）：
      zhihu://market/paid_column/<book>/section/<section>?appkey=...&is_share_data=true...
    兼容 manuscript 变体与 https://www.zhihu.com/market/... 形态。
    """
    if not isinstance(router, str) or not router:
        return None
    decoded = urllib.parse.unquote(router)
    for pattern in (ROUTER_ID_RE, ROUTER_ID_RE_ALT):
        m = pattern.search(decoded)
        if m:
            return m.group(1), m.group(2)
    return None


def decode_with_response(share_url: str, response_text: str) -> RestoreResult:
    """端到端：分享链接 + 服务端响应 → book/section。全部逻辑在本地，无硬编码 ID。"""
    result = parse_restore_response(response_text)
    if result.ok:
        result.notes.append(f"输入链接: {share_url}")
        result.notes.append("ID 来自服务端 data.router，本地仅做字段解析")
    return result


def explain(share_url: str) -> dict:
    """说明这条链接在本地能算什么、必须依赖服务端哪一步。"""
    req = build_restore_request(share_url)
    return {
        "input": share_url,
        "local_possible": False,
        "local_steps": [
            "识别链接形态与参数（package / channel_id / appkey / ustkn / fallback_url / mst）",
            "把 soia 分享页转成 App 深链 zhihu://km_paid_content/share?...",
            "构造线上换票请求体 {scene, query_info}",
            "解析换票响应并正则还原 book/section",
        ],
        "server_steps": [
            "POST /kmap/share_restore 处理 mst/km_pst 票据，成功时从本次 data.router 提取 ID",
        ],
        "request": req.to_dict(),
    }
