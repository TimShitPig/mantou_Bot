"""Read the plain text provided by Zhihu's public story reader."""

from __future__ import annotations

import base64
from collections.abc import Mapping
from dataclasses import dataclass
from html.parser import HTMLParser
import json
import math
import re
import secrets
import struct
import threading


@dataclass(frozen=True)
class StoryContent:
    """Decoded response; is_preview is a legacy hint, not proof of truncation."""
    bookid: str
    section_id: str
    title: str
    authors: tuple[str, ...]
    text: str
    is_preview: bool
    preview_evidence: tuple[str, ...] = ()
    content_completeness: str = "unknown"


class StoryContentError(RuntimeError):
    def __init__(self, reason: str, detail: str, http_status: int | None = None):
        super().__init__(detail)
        self.reason = reason
        self.http_status = http_status


_MANUSCRIPT_RSA_MODULUS = int(
    "d04f1c10920d4cc202e85268bf9841c132ed478ad062b069725b49a9fa5dc077"
    "9cd7eb981b1d8c04eae45023d2b87433825c84372d2ad1728e4dc1d1db97e301"
    "3c554e97ec79ac73394fca8feb6a4545ffb809fc78fa7eeddb30ada6bceca314"
    "6dbf68aab4eaf043d410a1d779161531f4bd62554aab2a02819470399ae42add",
    16,
)
_MANUSCRIPT_RSA_EXPONENT = 65537
_TRANS_KEY_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
# Legacy public request fixture, not a value read from an Android display.
PUBLIC_REFERENCE_WINDOW_WIDTH = 360


def _reader_float32(value: float) -> float:
    try:
        return struct.unpack(">f", struct.pack(">f", value))[0]
    except OverflowError:
        return math.copysign(math.inf, value)


def resolve_reader_window_width(window_width: int | None, *, width_pixels: int | None = None,
                                system_density: float | None = None) -> int:
    """Reference 11.17 s.u -> d3.e -> bootstrap.e.b width resolution.

    An explicit Java Integer passes through, including zero/negative values.
    None selects App-like calculation from supplied Android provider outputs:
    application Resources.widthPixels and Resources.getSystem().density.
    width_pixels=None models a null Context (d3.e returns zero); density is
    still required. No host display lookup or silent reference360 fallback.
    """
    if window_width is not None:
        if type(window_width) is not int:
            raise TypeError("window_width must be a Java int or None")
        if not -(1 << 31) <= window_width < (1 << 31):
            raise ValueError("window_width is outside the Java int range")
        return window_width
    if width_pixels is not None:
        if type(width_pixels) is not int:
            raise TypeError("width_pixels must be a Java int or None")
        if not -(1 << 31) <= width_pixels < (1 << 31):
            raise ValueError("width_pixels is outside the Java int range")
    if system_density is None:
        raise ValueError("App-like auto width requires explicit system_density")
    if type(system_density) not in (int, float):
        raise TypeError("system_density must be an explicit Java float")
    numerator = _reader_float32(float(0 if width_pixels is None else width_pixels))
    try:
        denominator = _reader_float32(float(system_density))
    except OverflowError:
        denominator = math.inf if system_density > 0 else -math.inf
    if denominator == 0:
        quotient = (math.nan if numerator == 0 else
                    math.copysign(math.inf, math.copysign(1.0, numerator) * math.copysign(1.0, denominator)))
    else:
        quotient = _reader_float32(numerator / denominator)
    # Math.rint rounds to nearest integer, ties to even, preserving NaN/Inf.
    rounded = _reader_float32(float(round(quotient))) if math.isfinite(quotient) else quotient
    if math.isnan(rounded):
        return 0
    if rounded >= (1 << 31) - 1:
        return (1 << 31) - 1
    if rounded <= -(1 << 31):
        return -(1 << 31)
    return int(rounded)


def _new_trans_key() -> str:
    return "".join(secrets.choice(_TRANS_KEY_ALPHABET) for _ in range(16))


def _encrypt_trans_key(value: str) -> str:
    """Match the reference Android RSA alias (BC provider, NoPadding)."""
    message = value.encode("utf-8")
    size = (_MANUSCRIPT_RSA_MODULUS.bit_length() + 7) // 8
    number = int.from_bytes(message, "big")
    if len(message) > size or number >= _MANUSCRIPT_RSA_MODULUS:
        raise ValueError("trans_key is too long for the official RSA key")
    encrypted = pow(number, _MANUSCRIPT_RSA_EXPONENT, _MANUSCRIPT_RSA_MODULUS)
    return base64.b64encode(encrypted.to_bytes(size, "big")).decode("ascii")


def _quote_reader_json_string(value: str) -> bytes:
    """Write a Java String with the reference Jackson UTF-8 writer's escapes."""
    short_escapes = {
        '"': '\\"', "\\": "\\\\", "\b": "\\b", "\t": "\\t",
        "\n": "\\n", "\f": "\\f", "\r": "\\r",
    }
    parts = ['"']
    for char in value:
        escaped = short_escapes.get(char)
        if escaped is not None:
            parts.append(escaped)
            continue
        code = ord(char)
        if code < 0x20 or 0xD800 <= code <= 0xDFFF:
            parts.append(f"\\u{code:04X}")
        elif code > 0xFFFF:
            # Java Strings contain UTF-16 code units. The byte writer escapes
            # supplementary pairs rather than emitting a four-byte UTF-8 scalar.
            scalar = code - 0x10000
            parts.append(f"\\u{0xD800 + (scalar >> 10):04X}"
                         f"\\u{0xDC00 + (scalar & 0x3FF):04X}")
        else:
            parts.append(char)
    parts.append('"')
    return "".join(parts).encode("utf-8")


@dataclass(frozen=True)
class SearchPresetMsgUpload:
    """Original preset-history DTO values after loading, before serialization."""
    id: str | None = None
    valid: int = 0

    def __post_init__(self):
        if self.id is not None and not isinstance(self.id, str):
            raise TypeError("id must be a Java String or None")
        if type(self.valid) is not int:
            raise TypeError("valid must be a Java long")
        if not -(1 << 63) <= self.valid < (1 << 63):
            raise ValueError("valid is outside the Java long range")


def _quote_search_preset_writer_string(value: str) -> str:
    """Reference Jackson StringWriter quoting, retaining Java UTF-16 content."""
    short_escapes = {
        '"': '\\"', "\\": "\\\\", "\b": "\\b", "\t": "\\t",
        "\n": "\\n", "\f": "\\f", "\r": "\\r",
    }
    parts = ['"']
    for char in value:
        escaped = short_escapes.get(char)
        if escaped is not None:
            parts.append(escaped)
        elif ord(char) < 0x20:
            parts.append(f"\\u{ord(char):04X}")
        else:
            # This layer returns a Java String. Its UTF-16 units, including
            # surrogate pairs or isolated surrogates, reach the outer writer.
            parts.append(char)
    parts.append('"')
    return "".join(parts)


def serialize_search_preset_uploads(
    uploads: list[SearchPresetMsgUpload] | tuple[SearchPresetMsgUpload, ...],
) -> str:
    """Original 11.17 Upload-list StringWriter output in observed ART order."""
    if not isinstance(uploads, (list, tuple)):
        raise TypeError("uploads must be an ordered list or tuple of DTO values")
    encoded = []
    for upload in uploads:
        if not isinstance(upload, SearchPresetMsgUpload):
            raise TypeError("uploads must contain SearchPresetMsgUpload values")
        SearchPresetMsgUpload.__post_init__(upload)
        encoded_id = "null" if upload.id is None else _quote_search_preset_writer_string(upload.id)
        encoded.append('{"id":' + encoded_id + ',"valid":' + str(upload.valid) + "}")
    return "[" + ",".join(encoded) + "]"


def serialize_search_preset_upload_body(
    fake_url: str | None,
    uploads: list[SearchPresetMsgUpload] | tuple[SearchPresetMsgUpload, ...],
) -> bytes:
    """Generate the inner Upload JSON String, then the outer UTF-8 DTO bytes."""
    return serialize_search_preset_request_body(
        fake_url, serialize_search_preset_uploads(uploads))


def serialize_search_preset_request_body(fake_url: str | None, words_json: str | None) -> bytes:
    """Serialize SearchPreset DTO String fields in their observed Jackson order.

    words_json is the DTO's String value. Preserve its text without parsing or
    normalizing the JSON it may contain; None represents a model null.
    """
    if fake_url is not None and not isinstance(fake_url, str):
        raise TypeError("fake_url must be a Java String or None")
    if words_json is not None and not isinstance(words_json, str):
        raise TypeError("words_json must be a Java String or None")
    encoded_url = b"null" if fake_url is None else _quote_reader_json_string(fake_url)
    encoded_words = b"null" if words_json is None else _quote_reader_json_string(words_json)
    return b'{"fakeUrl":' + encoded_url + b',"w":' + encoded_words + b"}"


def serialize_reader_request_body(trans_key: str | None, window_width: int | None) -> bytes:
    """Serialize nullable Reader DTO fields with the original UTF-8 Jackson rules.

    This is the Java String/Integer model boundary. Production request builders
    resolve window_width before calling it; None here represents a model null.
    The field names and order are those observed from the original Reader DTO.
    """
    if trans_key is not None and not isinstance(trans_key, str):
        raise TypeError("trans_key must be a Java String or None")
    if window_width is not None:
        if type(window_width) is not int:
            raise TypeError("window_width must be a Java int or None")
        if not -(1 << 31) <= window_width < (1 << 31):
            raise ValueError("window_width is outside the Java int range")
    encoded_key = b"null" if trans_key is None else _quote_reader_json_string(trans_key)
    encoded_width = b"null" if window_width is None else str(window_width).encode("ascii")
    return b'{"trans_key":' + encoded_key + b',"window_width":' + encoded_width + b"}"


def _official_content_request(window_width: int = PUBLIC_REFERENCE_WINDOW_WIDTH) -> tuple[bytes, str]:
    window_width = resolve_reader_window_width(window_width)
    trans_key = _new_trans_key()
    body = serialize_reader_request_body(_encrypt_trans_key(trans_key), window_width)
    return body, trans_key


def _reader_query_is_blank(value: str) -> bool:
    # Kotlin isBlank uses Character.isWhitespace || Character.isSpaceChar.
    # Python str.isspace/strip also accepts U+0085, which the App preserves.
    return all(
        0x09 <= ord(char) <= 0x0D or 0x1C <= ord(char) <= 0x20
        or ord(char) in (0x00A0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000)
        or 0x2000 <= ord(char) <= 0x200A
        for char in value
    )


class ReaderArgumentsRequiredError(RuntimeError):
    """The initial lazy track_id read requires explicit Fragment arguments."""


_READER_TRACK_ID_UNINITIALIZED = object()


class ReaderQueryContext:
    """Original lazy track_id and live koc_title rules for unpacked arguments.

    The mapping is an explicit, already unpacked Bundle input. Android parcel
    loading and type-warning side effects are outside this String-value model.
    Construction keeps its reference without reading or enumerating entries.
    """

    def __init__(self, arguments: Mapping[str, object] | None = None):
        self.arguments = arguments
        self._track_id = _READER_TRACK_ID_UNINITIALIZED
        self._track_id_lock = threading.RLock()

    def _resolved_track_id(self) -> str:
        track_id = self._track_id
        if track_id is _READER_TRACK_ID_UNINITIALIZED:
            with self._track_id_lock:
                track_id = self._track_id
                if track_id is _READER_TRACK_ID_UNINITIALIZED:
                    arguments = self.arguments
                    if arguments is None:
                        raise ReaderArgumentsRequiredError(
                            "Fragment arguments are required to resolve track_id")
                    if not isinstance(arguments, Mapping):
                        raise TypeError("arguments must be an explicit unpacked mapping or None")
                    value = arguments.get("track_id", "")
                    track_id = value if isinstance(value, str) else ""
                    self._track_id = track_id
        return track_id

    def extra_query_for(self, section_id: str) -> dict[str, str]:
        if not isinstance(section_id, str):
            raise TypeError("section_id must be a Java String")
        track_id = self._resolved_track_id()
        if (section_id.encode("utf-16-le", "surrogatepass")
                != track_id.encode("utf-16-le", "surrogatepass")):
            return {}
        arguments = self.arguments
        if arguments is None:
            return {}
        if not isinstance(arguments, Mapping):
            raise TypeError("arguments must be an explicit unpacked mapping or None")
        value = arguments.get("koc_title")
        if not isinstance(value, str) or _reader_query_is_blank(value):
            return {}
        return {"koc_title": value}


def filter_reader_extra_query(extra_query: Mapping[str, str] | None = None) -> dict[str, str]:
    """Copy explicit normal-Reader query inputs using the original ne filters."""
    if extra_query is None:
        return {}
    if not isinstance(extra_query, Mapping):
        raise TypeError("extra_query must be a mapping of Java Strings or None")
    selected = {}
    for name in extra_query:
        if not isinstance(name, str):
            raise TypeError("extra_query keys must be Java Strings")
        if name != "is_mid_long":
            selected[name] = extra_query[name]
    result = {}
    for name, value in selected.items():
        if not isinstance(value, str):
            raise TypeError("extra_query values must be Java Strings")
        if not _reader_query_is_blank(value):
            result[name] = value
    return result


def _encode_reader_query_component(value: str) -> str:
    # OkHttp addQueryParameter(encoded=false) preserves '*' but encodes '~'.
    # Okio writes a valid UTF-16 pair as one scalar and isolated units as '?'.
    text = value.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass")
    safe = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._*"
    return "".join(chr(byte) if byte in safe else f"%{byte:02X}"
                   for byte in text.encode("utf-8", "replace"))


def build_reader_content_url(bookid: str, section_id: str, window_width: int, *,
                             extra_query: Mapping[str, str] | None = None) -> str:
    """Build the Reader URL with its fixed query followed by explicit extras."""
    extra = filter_reader_extra_query(extra_query)
    if not all(isinstance(identifier, str) and re.fullmatch(r"[0-9]{1,32}", identifier)
               for identifier in (bookid, section_id)):
        raise StoryContentError("invalid_id", "书籍或章节 ID 格式不正确")
    resolved_width = resolve_reader_window_width(window_width)
    url = (f"https://api.zhihu.com/remix-pre-web/manuscript/{bookid}/{section_id}"
           f"/content?window_width={resolved_width}")
    for name, value in extra.items():
        url += "&" + _encode_reader_query_component(name) + "=" + _encode_reader_query_component(value)
    return url


def restore_font_text(text: str, font: dict) -> str:
    """Reject the legacy web-font route; Reader decoding uses its own crypto."""
    raise StoryContentError(
        "content_decode_unavailable", "网页字体还原已禁用；请使用官方 Reader 正文解密接口", 200
    )


class _ReaderText(HTMLParser):
    _blocks = {"p", "div", "li", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"}
    _skip = {"script", "style", "template", "iframe", "noscript"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._omitted: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._skip:
            self._omitted.append(tag)
        elif not self._omitted:
            if tag == "br":
                self.parts.append("\n")
            elif tag in self._blocks:
                self.parts.append("\n\n")

    def handle_endtag(self, tag):
        if self._omitted:
            if tag == self._omitted[-1]:
                self._omitted.pop()
        elif tag in self._blocks:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self._omitted:
            self.parts.append(re.sub(r"[ \t\r\n]+", " ", data))

    def text(self) -> str:
        text = re.sub(r"[ \t]+(?=\n)|(?<=\n)[ \t]+", "", "".join(self.parts))
        return re.sub(r"\n{3,}", "\n\n", text).strip()


def _read_json(transport, url: str, data: bytes, timeout: float, limit: int) -> dict:
    try:
        status, raw = transport(
            url, data,
            {"Accept": "application/json", "Content-Type": "application/json; charset=UTF-8"},
            timeout,
        )
    except Exception as exc:
        status = getattr(exc, "http_status", None)
        if status is not None:
            raise StoryContentError("response_too_large", "正文响应超出大小限制", status) from None
        raise StoryContentError("network_error", "无法连接知乎正文接口") from None
    if status != 200:
        reason = "access_denied" if status in (401, 403, 451) else "http_error"
        detail = "知乎拒绝了匿名正文请求" if reason == "access_denied" else f"知乎正文接口返回 HTTP {status}"
        raise StoryContentError(reason, detail, status)
    if not isinstance(raw, (str, bytes)):
        raise StoryContentError("invalid_response", "知乎正文接口返回了无效数据", status)
    try:
        raw_size = len(raw.encode("utf-8")) if isinstance(raw, str) else len(raw)
    except UnicodeError:
        raise StoryContentError("invalid_response", "知乎正文接口返回了无效编码", status) from None
    if raw_size > limit:
        raise StoryContentError("response_too_large", "正文响应超出大小限制", status)
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        result = None
    if not isinstance(result, dict):
        raise StoryContentError("invalid_response", "知乎正文接口返回了无效 JSON", status)
    if result.get("error"):
        raise StoryContentError("access_denied", "知乎未开放本次匿名正文请求", status)
    return result


def read_public_content(transport, bookid: str, section_id: str, timeout: float, limit: int, *,
                        window_width: int | None = PUBLIC_REFERENCE_WINDOW_WIDTH,
                        width_pixels: int | None = None, system_density: float | None = None,
                        extra_query: Mapping[str, str] | None = None,
                        reader_context: ReaderQueryContext | None = None) -> StoryContent:
    if reader_context is not None and extra_query is not None:
        raise ValueError("reader_context and extra_query cannot both be supplied")
    if reader_context is not None and not isinstance(reader_context, ReaderQueryContext):
        raise TypeError("reader_context must be ReaderQueryContext or None")
    if not all(isinstance(identifier, str) and re.fullmatch(r"[0-9]{1,32}", identifier)
               for identifier in (bookid, section_id)):
        raise StoryContentError("invalid_id", "书籍或章节 ID 格式不正确")
    resolved_width = resolve_reader_window_width(window_width, width_pixels=width_pixels,
                                                system_density=system_density)
    extra = (reader_context.extra_query_for(section_id) if reader_context is not None
             else extra_query)
    url = build_reader_content_url(bookid, section_id, resolved_width, extra_query=extra)
    body, trans_key = _official_content_request(resolved_width)
    response = _read_json(transport, url, body, timeout, limit)
    manuscript = response.get("manuscript_sum")
    manuscript = manuscript if isinstance(manuscript, dict) else {}
    info = manuscript.get("manuscript_info")
    if not isinstance(info, dict):
        raise StoryContentError("invalid_response", "知乎未返回章节元数据", 200)
    title = info.get("title")
    returned_id = info.get("id")
    if (type(returned_id) not in (str, int) or str(returned_id) != section_id
            or not isinstance(title, str) or not title.strip()):
        raise StoryContentError("invalid_response", "知乎返回的章节信息无效", 200)
    authors = info.get("authors")
    names = tuple(author["name"].strip() for author in authors if isinstance(author, dict)
                  and isinstance(author.get("name"), str) and author["name"].strip()) if isinstance(authors, list) else ()

    manuscript_content = manuscript.get("manuscript_content")
    content_data = manuscript_content.get("data") if isinstance(manuscript_content, dict) else None
    if not isinstance(content_data, dict) or not isinstance(content_data.get("script"), str):
        raise StoryContentError("invalid_response", "知乎未返回可识别的正文数据", 200)
    script_type = content_data.get("script_type")
    if isinstance(script_type, bool) or not isinstance(script_type, int):
        raise StoryContentError("invalid_response", "知乎返回的正文类型无效", 200)
    if script_type == 1:
        from .reader_crypto import ReaderDecodeError, decode_script
        code = response.get("code")
        if not isinstance(code, dict):
            raise StoryContentError("invalid_response", "知乎未返回 Reader 解码元信息", 200)
        try:
            script_text = decode_script(content_data["script"], code.get("article_code"),
                                        code.get("log"), trans_key)
        except (ReaderDecodeError, TypeError, UnicodeError):
            raise StoryContentError("content_decode_failed", "Reader 正文载荷未通过解码校验", 200) from None
    elif script_type == 0:
        try:
            script_text = base64.b64decode(content_data["script"], validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            raise StoryContentError("invalid_response", "知乎返回的文本正文编码无效", 200) from None
    else:
        raise StoryContentError("content_decode_unavailable", f"暂不支持知乎正文类型 script_type={script_type}", 200)
    parser = _ReaderText()
    parser.feed(script_text)
    parser.close()
    text = parser.text()
    if not text:
        raise StoryContentError("content_unavailable", "此章节没有可直接读取的公开正文", 200)
    evidence = []
    if info.get("is_free") is False:
        evidence.append("is_free_false")
    elif info.get("is_free") is not True:
        evidence.append("is_free_unknown")
    if bool(info.get("truncate_jump_url")):
        evidence.append("truncate_jump_url_present")
    is_preview = info.get("is_free") is not True or bool(info.get("truncate_jump_url"))
    # Payment and navigation metadata do not establish the returned text's scope.
    return StoryContent(bookid, section_id, title.strip(), names, text, is_preview,
                        tuple(evidence), "unknown")
