"""知乎 App 分享链接解析核心（仅标准库，不联网）。

设计约定
--------
1. 所有链接形态的识别规则集中在本文件，知乎改版时优先只改这里的常量/路由表。
2. 只做“识别 + 规范化”，不做网络跳转；短链不猜测资源 ID。
3. 不抛异常给“无法识别”的输入，统一返回 status="unmatched" 的结构化结果。
4. 资源 ID 一律按数字串宽松匹配；people 主页 slug 允许字母、数字、连字符和百分号编码。

已知假设（无法逐条对照官方文档的部分）
--------------------------------------
- App 深链使用复数资源段：answers / questions / articles / pins / collections；
  同时兼容单数写法（answer / question / article / pin / collection）。
- zvideo 深链假设为 zhihu://zvideo/<id>；pin 深链假设为 zhihu://pins/<id>。
- 回答网页链接允许 /answer/<aid> 这种不带 question id 的形态，此时 canonical
  保留为 https://www.zhihu.com/answer/<aid>，并在 notes 中说明。
- 短链域名按 oia.zhihu.com、link.zhihu.com 处理；短链路径不解析 ID。
- 知识付费/故事分享链接 `/km_paid_content/share` 的 `mst` 是服务端分享票据，
  不是可离线还原的编码；只有链接里明文带 book/chapter/section id 时才填入 ids。
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from urllib.parse import parse_qs, quote, unquote, urlsplit

# ---------------------------------------------------------------------------
# 链接提取规则
# ---------------------------------------------------------------------------
# 说明：只认显式 scheme，避免把正文里的英文单词误当链接。
# 字符集刻意排除中文（CJK）与中文标点：知乎分享文字里链接常被中文直接包裹，
# 例如“推荐https://zhuanlan.zhihu.com/p/123456看完”，遇到中文即视为链接结束。
# 允许 URL 合法字符（含 % 编码字符），因此普通网页链接和带追踪参数的链接都能完整命中。
_URL_RE = re.compile(
    r"(?:https?://|zhihu://|zhvip://)[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]*",
    re.IGNORECASE,
)

# 一次 URL 编码后的链接形态：https%3A%2F%2Fwww.zhihu.com%2F...
# 用于“微信/QQ 二次转发时链接被整体转义”的场景。
_ENCODED_URL_RE = re.compile(
    r"(?:https?|zhihu|zhvip)%3A%2F%2F[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]*",
    re.IGNORECASE,
)

# 链接末尾可能被正文标点污染：如“https://... ，”“(https://...)”。
# 只从尾部剥离；如果链接本身合法地以右括号结尾，会连带去掉，属于宽松匹配的取舍。
_TRAILING_PUNCT = set("。，、；：！？）】》」』”’,.;:!?)]}>\"'…")

# 知乎网页域名（含移动端、专栏、短链域名），统一小写比较。
_ZHIHU_HOSTS = frozenset(
    {
        "zhihu.com",
        "www.zhihu.com",
        "m.zhihu.com",
        "zhuanlan.zhihu.com",
        "oia.zhihu.com",
        "soia.zhihu.com",
        "story.zhihu.com",
        "link.zhihu.com",
    }
)

# 知识付费/故事分享链接：App 分享出来的 `/km_paid_content/share`。
# 这些页面本身只是“打开 App”的落地页，参数里的 mst 需要服务端换票。
_PAID_SHARE_HOSTS = frozenset({"soia.zhihu.com", "oia.zhihu.com", "story.zhihu.com"})
_PAID_SHARE_PATH = "/km_paid_content/share"

# 分享链接里可能出现的资源 ID 参数名（规范化后：去掉 _/-、转小写）。
# 注意不能把 channel_id 之类当资源 ID：这里只认显式列出的键名。
_PAID_ID_KEYS = {
    "bookid": "book_id",
    "book": "book_id",
    "wellid": "book_id",
    "businessid": "book_id",
    "chapterid": "chapter_id",
    "chapter": "chapter_id",
    "sectionid": "section_id",
    "section": "section_id",
}

# 分享短链/跳转域名：无法从路径直接拿到资源 ID，需要二次跳转。
_SHORT_LINK_HOSTS = frozenset({"oia.zhihu.com", "link.zhihu.com"})

# 网页路径中的数字 ID。知乎 question/answer/article/zvideo/pin/collection 的 ID
# 目前都是纯数字；这里只做形态校验，不假设具体长度。
_DIGITS_RE = re.compile(r"\d+")

# resource_type / ids 键名 / 规范化 URL / 等价 App 深链模板。
# {xxx} 占位符由 ids 填充；canonical 统一不带 share_code、utm 等追踪参数。
_RESOURCE_RULES = {
    "question": {
        "canonical": "https://www.zhihu.com/question/{question_id}",
        "deeplink": "zhihu://questions/{question_id}",
        "id_key": "question_id",
    },
    "answer": {
        "canonical": "https://www.zhihu.com/question/{question_id}/answer/{answer_id}",
        "deeplink": "zhihu://answers/{answer_id}",
        "id_key": "answer_id",
    },
    "article": {
        "canonical": "https://zhuanlan.zhihu.com/p/{article_id}",
        "deeplink": "zhihu://articles/{article_id}",
        "id_key": "article_id",
    },
    "zvideo": {
        "canonical": "https://www.zhihu.com/zvideo/{zvideo_id}",
        "deeplink": "zhihu://zvideo/{zvideo_id}",
        "id_key": "zvideo_id",
    },
    "pin": {
        "canonical": "https://www.zhihu.com/pin/{pin_id}",
        "deeplink": "zhihu://pins/{pin_id}",
        "id_key": "pin_id",
    },
    "people": {
        "canonical": "https://www.zhihu.com/people/{people_slug}",
        "deeplink": "zhihu://people/{people_slug}",
        "id_key": "people_slug",
    },
    "collection": {
        "canonical": "https://www.zhihu.com/collection/{collection_id}",
        "deeplink": "zhihu://collections/{collection_id}",
        "id_key": "collection_id",
    },
}

# 网页路径第二段 -> (资源类型, ids 键名)。对应形如 /<prefix>/<id> 的两段路径。
_WEB_TWO_SEGMENT_RULES = {
    "question": ("question", "question_id"),
    "answer": ("answer", "answer_id"),
    "p": ("article", "article_id"),
    "article": ("article", "article_id"),
    "zvideo": ("zvideo", "zvideo_id"),
    "pin": ("pin", "pin_id"),
    "collection": ("collection", "collection_id"),
}

# zhihu:// 深链资源段 -> 资源类型。复数为主，单数为兼容写法。
_DEEPLINK_SEGMENT_RULES = {
    "questions": "question",
    "question": "question",
    "answers": "answer",
    "answer": "answer",
    "articles": "article",
    "article": "article",
    "zvideos": "zvideo",
    "zvideo": "zvideo",
    "pins": "pin",
    "pin": "pin",
    "people": "people",
    "collections": "collection",
    "collection": "collection",
}


@dataclass
class LinkMatch:
    """单条链接的解析结果。status 为 matched / unmatched。"""

    status: str
    # 整个输入的外层形态：share_text / deeplink / web / short_link / paid_share / unknown
    source_form: str
    # 链接自身形态：deeplink / web / short_link / paid_share / unknown
    link_form: str
    resource_type: str | None = None
    resource_id: str | None = None
    ids: dict[str, str] = field(default_factory=dict)
    # 知识付费分享链接的原始查询参数（已 URL 解码，同名参数取首个值）
    params: dict[str, str] = field(default_factory=dict)
    canonical_url: str | None = None
    deeplink: str | None = None
    # 从原文中命中的原始片段（可能是 URL 编码后的形态）
    raw_url: str = ""
    # 解码/清理后的链接
    url: str = ""
    share_code: str | None = None
    utm_params: dict[str, str] = field(default_factory=dict)
    matched_text: str = ""
    reason: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def matched(self) -> bool:
        return self.status == "matched"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["matched"] = self.matched
        return data


@dataclass
class ParseResult:
    input_text: str
    matches: list[LinkMatch]

    @property
    def status(self) -> str:
        return "matched" if any(m.matched for m in self.matches) else "unmatched"

    def to_dict(self) -> dict:
        return {
            "input": self.input_text,
            "status": self.status,
            "count": len(self.matches),
            "matches": [m.to_dict() for m in self.matches],
        }


def parse(text: str) -> ParseResult:
    """解析一段分享文字或单个链接，返回列表结果（多链接时逐条返回）。"""
    original = "" if text is None else str(text)
    if not original.strip():
        return ParseResult(original, [_unmatched("", "输入为空")])

    found: list[dict] = []  # {"snippet": 原文片段, "url": 实际解析用的链接, "note": 说明}
    plain_spans: list[tuple[int, int]] = []

    # 1) 普通链接（含 http/https 与 zhihu://）
    for match in _URL_RE.finditer(original):
        raw = _trim_url(match.group(0))
        if not raw:
            continue
        plain_spans.append(match.span())
        found.append({"snippet": raw, "url": raw, "note": None})

    # 2) URL 编码一次的链接；跳过与普通链接重叠的命中
    for match in _ENCODED_URL_RE.finditer(original):
        if _overlaps(match.span(), plain_spans):
            continue
        decoded = _trim_url(unquote(match.group(0)))
        if not _looks_like_url(decoded):
            continue
        found.append(
            {
                "snippet": match.group(0),
                "url": decoded,
                "note": "链接原文被 URL 编码了一次，已解码",
            }
        )

    probe_text = original
    # 3) 整段文字被 URL 编码时（例如“作者%3A...%E9%93%BE%E6%8E%A5%3Ahttps%3A...”），
    #    整体解码后再找一次；只在前面没找到链接时触发，避免重复。
    if not found and "%" in original:
        decoded_all = unquote(original)
        for match in _URL_RE.finditer(decoded_all):
            raw = _trim_url(match.group(0))
            if raw:
                found.append(
                    {
                        "snippet": raw,
                        "url": raw,
                        "note": "输入整体被 URL 编码，已解码一次",
                    }
                )
        probe_text = decoded_all

    # 同一链接重复出现时去重（保留首次出现的位置/片段）
    deduped: list[dict] = []
    seen_urls: set[str] = set()
    for item in found:
        if item["url"] in seen_urls:
            continue
        seen_urls.add(item["url"])
        deduped.append(item)

    if not deduped:
        return ParseResult(
            original,
            [_unmatched(original.strip(), "未在输入中找到可识别的链接")],
        )

    # 判断链接是否只是“裸链接”：把命中的链接从文本里移除后，若还剩字母/数字/汉字，
    # 说明它来自一段分享文字（作者、来源、版权声明等噪声会被保留在剩余文本里）。
    remainder = probe_text
    for item in deduped:
        snippet = item["snippet"] if item["snippet"] in remainder else item["url"]
        if snippet in remainder:
            remainder = remainder.replace(snippet, " ", 1)
    has_context = any(ch.isalnum() for ch in remainder)

    matches: list[LinkMatch] = []
    for item in deduped:
        link = _parse_one(item["url"], item["snippet"])
        if item["note"]:
            link.notes.insert(0, item["note"])
        if has_context:
            link.source_form = "share_text"
        matches.append(link)

    return ParseResult(original, matches)


# ---------------------------------------------------------------------------
# 单链接解析
# ---------------------------------------------------------------------------
def _parse_one(url: str, raw_snippet: str) -> LinkMatch:
    try:
        split = urlsplit(url)
        host = (split.hostname or "").lower()
        # urlsplit 本身不校验端口，访问 port 才会拒绝非数字/越界端口。
        split.port
    except ValueError:
        return _unmatched(raw_snippet, "链接格式不合法", url=url)
    scheme = split.scheme.lower()

    if scheme in ("zhihu", "zhvip"):
        route = "/" + (split.netloc + split.path).lstrip("/")
        if _is_paid_share_path(route):
            return _paid_share_match(url, raw_snippet)
        paid_ids = _paid_ids_from_path(route)
        if paid_ids:
            return _paid_content_match(url, raw_snippet, paid_ids, "deeplink")
        resource = _resource_from_deeplink(split.netloc, split.path)
        if resource and scheme == "zhihu":
            return _matched(resource, url, raw_snippet, link_form="deeplink")
        return _unmatched(
            raw_snippet,
            f"{scheme}:// 深链路径无法推导资源类型",
            url=url,
            link_form="deeplink",
            source_form="deeplink",
        )

    if host not in _ZHIHU_HOSTS:
        return _unmatched(
            raw_snippet,
            "非知乎域名",
            url=url,
            link_form="unknown",
            source_form="unknown",
        )

    if _is_paid_share(host, split.path):
        return _paid_share_match(url, raw_snippet)

    paid_ids = _paid_ids_from_path(
        split.path,
        allow_xen=scheme == "https" and split.netloc.lower() == "www.zhihu.com",
    )
    if paid_ids:
        return _paid_content_match(url, raw_snippet, paid_ids, "web")

    resource = _resource_from_web_path(split.path)
    if resource:
        return _matched(resource, url, raw_snippet, link_form="web")

    if host in _SHORT_LINK_HOSTS:
        share_code, utm_params = _query_info(url)
        return LinkMatch(
            status="matched",
            source_form="short_link",
            link_form="short_link",
            resource_type="short_link",
            raw_url=raw_snippet,
            url=url,
            share_code=share_code,
            utm_params=utm_params,
            matched_text=raw_snippet,
            notes=["短链需二次跳转才能拿到资源 ID，未做 ID 猜测"],
        )

    return _unmatched(
        raw_snippet,
        "知乎域名但路径无法解析出资源类型",
        url=url,
        link_form="web",
        source_form="unknown",
    )


def _resource_from_web_path(path: str) -> tuple[str, dict[str, str]] | None:
    """把网页 path 转为 (resource_type, ids)；无法识别返回 None。"""
    segments = [unquote(seg) for seg in path.strip("/").split("/") if seg]
    if not segments:
        return None

    # 回答：/question/<qid>/answer/<aid>（App 分享最常见的网页形态）
    if (
        len(segments) == 4
        and segments[0] == "question"
        and segments[2] == "answer"
        and _is_digits(segments[1])
        and _is_digits(segments[3])
    ):
        return "answer", {
            "question_id": segments[1],
            "answer_id": segments[3],
        }

    # 个人主页：/people/<slug>，允许后面带 /answers、/posts 等标签页后缀。
    if len(segments) >= 2 and segments[0] == "people" and segments[1]:
        return "people", {"people_slug": segments[1]}

    if len(segments) != 2:
        return None

    prefix, value = segments
    rule = _WEB_TWO_SEGMENT_RULES.get(prefix)
    if not rule or not value:
        return None
    resource_type, id_key = rule
    if id_key != "people_slug" and not _is_digits(value):
        return None
    return resource_type, {id_key: value}


def _resource_from_deeplink(netloc: str, path: str) -> tuple[str, dict[str, str]] | None:
    """把 zhihu:// 深链转为 (resource_type, ids)。

    兼容 zhihu://answers/123 与 zhihu:///answers/123 两种写法。
    """
    segments = [unquote(seg) for seg in (netloc + path).split("/") if seg]
    if len(segments) < 2:
        return None

    resource_type = _DEEPLINK_SEGMENT_RULES.get(segments[0].lower())
    if not resource_type:
        return None

    value = segments[1]
    if not value:
        return None
    if resource_type == "people":
        return "people", {"people_slug": value}
    if not _is_digits(value):
        return None
    id_key = _RESOURCE_RULES[resource_type]["id_key"]
    return resource_type, {id_key: value}


def _is_paid_share(host: str, path: str) -> bool:
    """判断是否是知识付费/故事的 App 分享入口。

    兼容写法：`/km_paid_content/share`、末尾带斜杠、以及后面追加 token 段。
    """
    if host not in _PAID_SHARE_HOSTS:
        return False
    return _is_paid_share_path(path)


def _is_paid_share_path(path: str) -> bool:
    normalized = path.rstrip("/").lower()
    return normalized == _PAID_SHARE_PATH or normalized.startswith(_PAID_SHARE_PATH + "/")


def _paid_ids_from_path(path: str, *, allow_xen: bool = False) -> dict[str, str]:
    """仅匹配完整故事路由，不从追踪参数或任意路径子串猜 ID。"""
    if allow_xen:
        xen = re.fullmatch(r"/xen/market/remix/paid_column/([0-9]{8,30})/?", path)
        if xen:
            return {"book_id": xen.group(1)}
    path = "/" + path.strip("/")
    patterns = (
        r"/manuscript/paid_column/([0-9]+)(?:/([0-9]+))?",
        r"/market/paid_column/([0-9]+)(?:/(?:manuscript|section)/([0-9]+))?",
        r"/paid_column/([0-9]+)/(?:manuscript|section)/([0-9]+)",
    )
    for pattern in patterns:
        match = re.fullmatch(pattern, path)
        if match:
            ids = {"book_id": match.group(1)}
            if match.group(2):
                ids["section_id"] = match.group(2)
                ids["chapter_id"] = match.group(2)
            return ids
    return {}


def _paid_content_match(
    url: str, raw_snippet: str, ids: dict[str, str], link_form: str,
) -> LinkMatch:
    book = ids["book_id"]
    section = ids.get("section_id")
    canonical = f"https://story.zhihu.com/manuscript/paid_column/{book}"
    deeplink = f"zhihu://market/paid_column/{book}"
    if section:
        canonical += f"/{section}"
        deeplink += f"/section/{section}"
    share_code, utm_params = _query_info(url)
    return LinkMatch(
        status="matched", source_form=link_form, link_form=link_form,
        resource_type="paid_content", resource_id=book, ids=dict(ids),
        params=_all_query_params(url), canonical_url=canonical, deeplink=deeplink,
        raw_url=raw_snippet, url=url, share_code=share_code,
        utm_params=utm_params, matched_text=raw_snippet,
        notes=["资源 ID 来自链接明文路径，未经过跳转验证"],
    )


def _paid_share_match(url: str, raw_snippet: str) -> LinkMatch:
    """知识付费分享链接：结构化保留全部参数，只在明文有 ID 时填 ids。"""
    split = urlsplit(url)
    params = _all_query_params(url)
    ids = _paid_ids_from_params(params)
    share_code, utm_params = _query_info(url)

    notes: list[str] = []
    if ids:
        notes.append("资源 ID 来自分享链接的明文参数，未经过跳转验证")
    else:
        notes.append("需跳转解析，链接参数不含资源 ID")
    if "mst" in params:
        notes.append("mst 是服务端分享票据（不透明 token），Web 端不消费它，需 App 侧接口换票")
    if "fallback_url" in params:
        notes.append(f"fallback_url 已解码为 {params['fallback_url']}")
    if "km_pst" in params:
        notes.append("km_pst 是旧版分享票据字段，同样需要服务端换票")

    canonical = None
    if ids.get("book_id") and ids.get("section_id"):
        canonical = (
            "https://story.zhihu.com/manuscript/paid_column/"
            f"{ids['book_id']}/{ids['section_id']}"
        )

    # App 深链与分享 URL 同构：zhvip://<path>?<原样 query>
    deeplink = "zhvip://km_paid_content/share"
    if split.query:
        deeplink += "?" + split.query

    return LinkMatch(
        status="matched",
        source_form="paid_share",
        link_form="paid_share",
        resource_type="paid_content",
        resource_id=ids.get("book_id"),
        ids=ids,
        params=params,
        canonical_url=canonical,
        deeplink=deeplink,
        raw_url=raw_snippet,
        url=url,
        share_code=share_code,
        utm_params=utm_params,
        matched_text=raw_snippet,
        notes=notes,
    )


def _all_query_params(url: str) -> dict[str, str]:
    """保留全部查询参数（已 URL 解码；同名多值取第一个，空值保留为空串）。"""
    raw = parse_qs(urlsplit(url).query, keep_blank_values=True)
    return {key: values[0] for key, values in raw.items()}


def _paid_ids_from_params(params: dict[str, str]) -> dict[str, str]:
    """从分享参数里提取显式命名的 book/chapter/section id；不做任何推断。"""
    ids: dict[str, str] = {}
    for key, value in params.items():
        normalized = re.sub(r"[_\-]", "", key).lower()
        target = _PAID_ID_KEYS.get(normalized)
        if not target or target in ids:
            continue
        if re.fullmatch(r"[0-9]+", value):
            ids[target] = value
    return ids


def _matched(
    resource: tuple[str, dict[str, str]],
    url: str,
    raw_snippet: str,
    link_form: str,
) -> LinkMatch:
    resource_type, ids = resource
    rule = _RESOURCE_RULES[resource_type]
    id_key = rule["id_key"]
    resource_id = ids[id_key]

    # people slug 可能存在中文/百分号编码，规范化时重新编码；其余资源是纯数字。
    values = dict(ids)
    if resource_type == "people":
        values["people_slug"] = quote(values["people_slug"], safe="")

    canonical: str
    if resource_type == "answer" and "question_id" not in values:
        # 没有 question id 时无法拼出 /question/.../answer/...，使用知乎可跳转的短路径。
        canonical = f"https://www.zhihu.com/answer/{values['answer_id']}"
    else:
        canonical = rule["canonical"].format(**values)
    deeplink = rule["deeplink"].format(**values)

    share_code, utm_params = _query_info(url)
    notes: list[str] = []
    if resource_type == "answer" and "question_id" not in ids:
        notes.append("原始链接缺少 question id，canonical 使用 /answer/<id> 形式")

    return LinkMatch(
        status="matched",
        source_form=link_form,  # 外层是否分享文字由 parse() 覆盖
        link_form=link_form,
        resource_type=resource_type,
        resource_id=resource_id,
        ids=dict(ids),
        canonical_url=canonical,
        deeplink=deeplink,
        raw_url=raw_snippet,
        url=url,
        share_code=share_code,
        utm_params=utm_params,
        matched_text=raw_snippet,
        notes=notes,
    )


def _unmatched(
    raw_snippet: str,
    reason: str,
    *,
    url: str = "",
    link_form: str = "unknown",
    source_form: str = "unknown",
) -> LinkMatch:
    return LinkMatch(
        status="unmatched",
        source_form=source_form,
        link_form=link_form,
        raw_url=raw_snippet,
        url=url or raw_snippet,
        matched_text=raw_snippet,
        reason=reason,
    )


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def _query_info(url: str) -> tuple[str | None, dict[str, str]]:
    """提取 share_code 与全部 utm_* 参数（同名多值取第一个）。"""
    params = parse_qs(urlsplit(url).query, keep_blank_values=True)
    share_code = None
    utm_params: dict[str, str] = {}
    for key, values in params.items():
        low = key.lower()
        if low == "share_code":
            share_code = values[0] or None
        elif low.startswith("utm_"):
            utm_params[low] = values[0]
    return share_code, utm_params


def _trim_url(raw: str) -> str:
    url = raw.strip()
    while url and url[-1] in _TRAILING_PUNCT:
        url = url[:-1]
    return url


def _looks_like_url(text: str) -> bool:
    return text.lower().startswith(("http://", "https://", "zhihu://", "zhvip://"))


def _is_digits(value: str) -> bool:
    return bool(_DIGITS_RE.fullmatch(value))


def _overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(other_start <= start < other_end for other_start, other_end in spans)
