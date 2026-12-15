"""番茄小说下载功能。

仅保留番茄小说 TXT 下载和 QQ 文件发送，正文下载使用番茄畅听接口。
公开搜索使用独立番茄小说 App 游客接口；不包含音频、媒体、命令行调试和抓包请求逻辑。
"""

from __future__ import annotations

from 功能文件.管理功能.小说功能.功能.平台隔离执行 import 创建平台同步调用, 创建平台缓存调用
from 功能文件.管理功能.网盘功能 import 交付计时

_平台同步调用 = 创建平台同步调用('番茄')

import asyncio
import base64
import binascii
import gzip
import hashlib
import html
import json
import os
import re
import secrets
import socket
import ssl
import struct
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    import aiohttp
except Exception:
    aiohttp = None

try:
    import httpx
except Exception:
    httpx = None

try:
    from Crypto.Cipher import AES as PYCRYPTODOME_AES
except Exception:
    PYCRYPTODOME_AES = None

try:
    import gmpy2
except Exception:
    gmpy2 = None

try:
    from astrbot.api import logger
except Exception:
    import logging

    logger = logging.getLogger(__name__)

try:
    from 功能文件.管理功能.网盘功能 import 小说网盘
except Exception as 异常:
    小说网盘 = None
    logger.warning(f"小说网盘模块加载失败, 错误={异常}")

try:
    from 功能文件.管理功能.网盘功能 import 百度网盘
except Exception as 异常:
    百度网盘 = None
    logger.warning(f"百度网盘模块加载失败, 错误={异常}")

from 功能文件.管理功能.基础功能.数据存储 import 文件缓存 as 文件缓存工具

_平台缓存调用 = 创建平台缓存调用('番茄', 文件缓存工具.删除小说缓存文件)
from 功能文件.管理功能.小说功能.功能.文本处理 import 去除章节正文重复标题, 格式化小说字数, 生成小说文字指令

# 正文接口按章节 ID 解析内容，固定一个已可用的请求书籍上下文以兼容已下线的书籍记录。
NOVELFM_REQUEST_BOOK_ID = (
    os.environ.get("FANQIE_NOVELFM_REQUEST_BOOK_ID", "7320841644486446142").strip()
    or "7320841644486446142"
)


# ===== 番茄畅听签名算法 =====
SIGN_KEY32_3040 = bytes.fromhex(
    "4e54b707757a4c15473ba0ba01740ed1b3eac6088de0441fbaf79d28dee33ddf"
)


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def u32le(x: int) -> bytes:
    return struct.pack("<I", x & 0xFFFFFFFF)


def proto_varint(n: int) -> bytes:
    n = int(n)
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _proto_read_varint(data: bytes | bytearray, offset: int = 0) -> tuple[int, int]:
    """Read protobuf varint and return `(value, next_offset)`."""
    value = 0
    shift = 0
    i = offset
    while i < len(data):
        b = data[i]
        i += 1
        value |= (b & 0x7F) << shift
        if b < 0x80:
            return value, i
        shift += 7
        if shift > 70:
            raise ValueError("protobuf varint too long")
    raise ValueError("truncated protobuf varint")


def proto_key(field_no: int, wire_type: int) -> bytes:
    return proto_varint((field_no << 3) | wire_type)


def proto_field_varint(field_no: int, value: int) -> bytes:
    return proto_key(field_no, 0) + proto_varint(value)


def proto_field_bytes(field_no: int, value: bytes | str) -> bytes:
    if isinstance(value, str):
        value = value.encode()
    return proto_key(field_no, 2) + proto_varint(len(value)) + value


IV = [
    0x7380166F,
    0x4914B2B9,
    0x172442D7,
    0xDA8A0600,
    0xA96F30BC,
    0x163138AA,
    0xE38DEE4D,
    0xB0FB0E4E,
]


def _rol(x: int, n: int) -> int:
    x &= 0xFFFFFFFF
    return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF


def _p0(x: int) -> int:
    return x ^ _rol(x, 9) ^ _rol(x, 17)


def _p1(x: int) -> int:
    return x ^ _rol(x, 15) ^ _rol(x, 23)


def sm3(data: bytes) -> bytes:
    msg = bytearray(data)
    bit_len = len(msg) * 8
    msg.append(0x80)
    while (len(msg) % 64) != 56:
        msg.append(0)
    msg += bit_len.to_bytes(8, "big")

    v = IV[:]
    for off in range(0, len(msg), 64):
        block = msg[off : off + 64]
        w = [int.from_bytes(block[i : i + 4], "big") for i in range(0, 64, 4)]
        for j in range(16, 68):
            w.append(
                _p1(w[j - 16] ^ w[j - 9] ^ _rol(w[j - 3], 15))
                ^ _rol(w[j - 13], 7)
                ^ w[j - 6]
            )
        w1 = [w[j] ^ w[j + 4] for j in range(64)]
        a, b, c, d, e, f, g, h = v
        for j in range(64):
            tj = 0x79CC4519 if j <= 15 else 0x7A879D8A
            ss1 = _rol((_rol(a, 12) + e + _rol(tj, j % 32)) & 0xFFFFFFFF, 7)
            ss2 = ss1 ^ _rol(a, 12)
            if j <= 15:
                ff = a ^ b ^ c
                gg = e ^ f ^ g
            else:
                ff = (a & b) | (a & c) | (b & c)
                gg = (e & f) | ((~e) & g)
            tt1 = (ff + d + ss2 + w1[j]) & 0xFFFFFFFF
            tt2 = (gg + h + ss1 + w[j]) & 0xFFFFFFFF
            d = c
            c = _rol(b, 9)
            b = a
            a = tt1
            h = g
            g = _rol(f, 19)
            f = e
            e = _p0(tt2)
        v = [x ^ y for x, y in zip(v, [a, b, c, d, e, f, g, h])]
    return b"".join(x.to_bytes(4, "big") for x in v)


def x_argus(khronos: int | None = None) -> str:
    if khronos is None:
        khronos = int(time.time())
    return b64(u32le(khronos))


def reverse_xor(reverse_source: bytes, key4: bytes) -> bytes:
    """first_intermediate = reverse(source) xor repeating key4."""
    if len(key4) != 4:
        raise ValueError("key4 must be 4 bytes")
    n = len(reverse_source)
    return bytes(reverse_source[n - 1 - i] ^ key4[i & 3] for i in range(n))


STAGE34A_FINALIZER_TARGET_BITS = (6, 5, 3, 4, 2, 7, 1, 0)

STAGE34A_FINALIZER_CONTROL_BIT_BY_TARGET = (1, 7, 3, 6, 2, 0, 4, 5)

MEDUSA3040_F2_BYTE_PER_BIT = (7, 5, 6, 2, 4, 0, 3, 1)

MEDUSA3040_F2_BIT_BASE = (4, 0, 3, 1, 2, 7, 6, 5)


def medusa3040_prefix20(khronos: int) -> bytes:
    """3040 X-Medusa raw prefix[0:20] = khronos_le XOR five constants."""
    k = int(khronos) & 0xFFFFFFFF
    return b"".join(
        ((k ^ item) & 0xFFFFFFFF).to_bytes(4, "little")
        for item in (
            0x00000005,
            0xCA4F4B2D,
            0x430D7549,
            0x2CAEB53F,
            0x56CC6D22,
        )
    )


def stage34a_finalizer_after_bits_from_control(control: int) -> int:
    value = 0
    current = int(control) & 0xFF
    for target_index, source_bit in enumerate(STAGE34A_FINALIZER_CONTROL_BIT_BY_TARGET):
        value |= ((current >> int(source_bit)) & 1) << target_index
    return value & 0xFF


def apply_stage34a_finalizer_control(
    chunk8: bytes | bytearray | memoryview, control: int
) -> bytes:
    raw = bytearray(bytes(chunk8))
    if len(raw) != 8:
        raise ValueError("stage34a finalizer chunk must be exactly 8 bytes")
    after_bits = stage34a_finalizer_after_bits_from_control(control)
    for index, target_bit in enumerate(STAGE34A_FINALIZER_TARGET_BITS):
        mask = 1 << int(target_bit)
        if (after_bits >> index) & 1:
            raw[index] |= mask
        else:
            raw[index] &= (~mask) & 0xFF
    return bytes(raw)


def stage34a_finalizer_control_from_target_bits(
    chunk8: bytes | bytearray | memoryview,
) -> int:
    raw = bytes(chunk8)
    if len(raw) != 8:
        raise ValueError("stage34a finalizer chunk must be exactly 8 bytes")
    after_bits = 0
    for index, target_bit in enumerate(STAGE34A_FINALIZER_TARGET_BITS):
        after_bits |= ((raw[index] >> int(target_bit)) & 1) << index
    control = 0
    for target_index, source_bit in enumerate(STAGE34A_FINALIZER_CONTROL_BIT_BY_TARGET):
        control |= ((after_bits >> target_index) & 1) << int(source_bit)
    return control & 0xFF


def stage34a_prefinalizer_prefix248_from_head9_and_stage33f(
    head9: bytes | bytearray | memoryview,
    stage33f: bytes | bytearray | memoryview,
) -> bytes:
    head = bytes(head9)
    source = bytes(stage33f)
    if len(head) != 9:
        raise ValueError("stage34a head must be exactly 9 bytes")
    if len(source) < 239:
        raise ValueError("stage33f must contain at least 239 bytes")
    return head + source[:239]


def finalizer_copy_source31_from_stage34a_prefix248(
    prefix248: bytes | bytearray | memoryview,
) -> bytes:
    raw = bytes(prefix248)
    if len(raw) != 31 * 8:
        raise ValueError("stage34a pre-finalizer prefix must be exactly 248 bytes")
    return bytes(
        stage34a_finalizer_control_from_target_bits(raw[i : i + 8])
        for i in range(0, 31 * 8, 8)
    )


def finalizer_copy_source31_from_head9_and_stage33f(
    head9: bytes | bytearray | memoryview,
    stage33f: bytes | bytearray | memoryview,
) -> bytes:
    return finalizer_copy_source31_from_stage34a_prefix248(
        stage34a_prefinalizer_prefix248_from_head9_and_stage33f(head9, stage33f)
    )


def apply_stage34a_finalizer_control31(
    prefix248: bytes | bytearray | memoryview,
    control31: bytes | bytearray | memoryview,
) -> bytes:
    prefix = bytes(prefix248)
    control = bytes(control31)
    if len(prefix) != 31 * 8:
        raise ValueError("stage34a finalizer prefix must be exactly 248 bytes")
    if len(control) < 31:
        raise ValueError("stage34a finalizer control must contain at least 31 bytes")
    out = bytearray()
    for index in range(31):
        out.extend(
            apply_stage34a_finalizer_control(
                prefix[index * 8 : (index + 1) * 8], control[index]
            )
        )
    return bytes(out)


def stage34a_tail_fields_from_rand3(rand3: int) -> tuple[int, bytes]:
    high2 = ((int(rand3) >> 16) & 0xFFFF).to_bytes(2, "little")
    # Current 3040 appends only the two high-rand bytes at the end of the
    # stage34a body.  Older notes treated this as `low, high, NUL`; live
    # 6.5.6.32 traces show the byte before these two bytes still belongs to
    # stage33f, and the final two bytes are exactly high16(rand3) little-endian.
    return high2[0], high2[1:2]


def stage33f_to_stage34a_with_control(
    stage33f: bytes | bytearray | memoryview,
    head9: bytes | bytearray | memoryview,
    control31: bytes | bytearray | memoryview,
    *,
    rand3: int | None = None,
    tail_marker: int | None = None,
    tail2: bytes | bytearray | memoryview | None = None,
) -> bytes:
    source = bytes(stage33f)
    if len(source) < 240:
        raise ValueError("stage33f must contain at least 240 bytes")
    if rand3 is not None:
        tail_marker, tail2 = stage34a_tail_fields_from_rand3(int(rand3))
    if tail_marker is None or tail2 is None:
        raise ValueError("either rand3 or tail_marker/tail2 must be supplied")
    suffix = bytes(tail2)
    if len(suffix) not in {1, 2}:
        raise ValueError("stage34a tail2 must be one or two bytes")
    prefix248 = stage34a_prefinalizer_prefix248_from_head9_and_stage33f(head9, source)
    finalized_prefix = apply_stage34a_finalizer_control31(prefix248, control31)
    return finalized_prefix + source[239:-1] + bytes([int(tail_marker) & 0xFF]) + suffix


def medusa3040_f2_scatter(
    pre_slot8: bytes | bytearray | memoryview,
    slot10: bytes | bytearray | memoryview,
    count: int = 19,
) -> bytes:
    """Pure Python equivalent of the current 3040 late F2 bit scatter."""
    out = bytearray(bytes(pre_slot8))
    source = bytes(slot10)
    for source_index in range(min(int(count), len(source))):
        for source_bit in range(8):
            dest_byte = 8 * source_index + MEDUSA3040_F2_BYTE_PER_BIT[source_bit]
            if dest_byte >= len(out):
                continue
            dest_bit = MEDUSA3040_F2_BIT_BASE[source_bit]
            value = (source[source_index] >> source_bit) & 1
            out[dest_byte] = (out[dest_byte] & ~(1 << dest_bit)) | (value << dest_bit)
    return bytes(out)


def medusa3040_f2_recover_slot10(
    post_slot8: bytes | bytearray | memoryview, count: int = 19
) -> bytes:
    """Recover the F2 slot10 bytes that are visible in a final X-Medusa body."""
    post = bytes(post_slot8)
    out = bytearray(int(count))
    for source_index in range(int(count)):
        value = 0
        for source_bit in range(8):
            dest_byte = 8 * source_index + MEDUSA3040_F2_BYTE_PER_BIT[source_bit]
            if dest_byte >= len(post):
                continue
            dest_bit = MEDUSA3040_F2_BIT_BASE[source_bit]
            value |= ((post[dest_byte] >> dest_bit) & 1) << source_bit
        out[source_index] = value
    return bytes(out)


CONTROL32_SBOX_3892_3040 = bytes.fromhex(
    "38922563e36406d37a24100b7902a028044e218453c2a399199c9d13dc40c55b"
    "a67e502273850ebdc1a2e2188b8f2d9e3cb909b8c46a2a9f4a6dd93007eafa"
    "65b7b3a881aa908cc74f0ad76bbbb58617c37012ca05a469fd44e62eecf1e"
    "4272ce860c0ae5eadf99b20d8f0234174006f3f110d7657d01645d4eff8f714"
    "71cbfe1cb2f52648727bf3c9de55153e031b4d61757db63dbf7782eeafe9018"
    "a8891362fb14759ac32bab03b349aeb5a377c5156be4c8dfbe13a684bda39cf"
    "836697c894545fe0f2491acea9fc6252f4ff1e0fe72bd2df6e67a7f635e5bc"
    "c6d1a5dd951d89960887a18eb40c785cdb1f80ed42299333ab98cdd67f316c"
    "d54346585dcc"
)

CONTROL32_SBOX_5329_3040 = bytes.fromhex(
    "53290fe9e51f316f90f74a7e034d367784ab49237cd0135cdc632c322fd3be0e"
    "2624a417ecd9151a7ff64f60730a87f9445ec6ada2f865d22b696c4188f24c"
    "0df37b75510b939f6bc2fe6883e68bc8c722181ba0bdb08c9871b50c9a16"
    "b46eea8eed20ba4b8a14e0fcf1468dbbef05a93e5a9d7dcf06898635c1f"
    "d99f5de287a80c594daaab19b6279fbd75070cb52eb2555c456e39e78398"
    "53874e2f0013ac0b64742d8ca10e4b79c955de8b843ce4ed464a6a72ed5"
    "08091c92e7b3eedd1e1dd12afac321618fa3d65f9167c982f43d66a53c6"
    "a1997585b346dbf9672ff37cdbc073b2dae11453304df00815476b2a13fcc"
    "db30b957a8acafe1274002485912"
)

CONTROL32_SBOX_D09A_3040 = bytes.fromhex(
    "d09a515ba58cbbab3e37b09fd4f6d9244df80512e84cd7956be301cf64f1429d"
    "58577cc241f3a2c655144f81aaf95a4e108da894b38970561ae9002619fbbac9"
    "1fa922ed202bfc62cb08e0de2a7f3631435f8b47c8a3c563b4db4071ce74c46d"
    "a6fa696a9e282d1e825d663b93bfd56c48dce1884bb10fccea063929f746443"
    "fd830a4232e53da21a1f2d1bdfebc3a02c10a1b8ad31d04fd616590d272ac"
    "737e98eb33af60528716bee78ec0ee8699031177277d9cff32542c67caf5f44"
    "591681335ae0e178f3409a7803db83892dde5b9b7f0c750e24aef077badd6"
    "78a09b850b84ec1597e4963cb5e675df1c0d6fb618496ecd76c35c79832559"
    "0c2fb27a5e"
)

CONTROL32_MD5_SIGN_KEY_HALF_3040 = hashlib.md5(SIGN_KEY32_3040[16:32]).digest()

CONTROL32_3892_ORDER = (1, 3, 2, 0)

CONTROL32_3892_SHIFT = (0, 9, 14, 11, 4, 13, 2, 3, 8, 1, 6, 15, 12, 5, 10, 7)

CONTROL32_3892_MIX_OUT_COLS = (3, 0, 2, 1)

CONTROL32_3892_K0_RAW = bytes.fromhex("335d5f2dfc59c1543d880c5519c489e6")

CONTROL32_3892_MID_RAW = bytes.fromhex("4c83d1b1b0da10e58d521cb094969556")

CONTROL32_3892_B_RAW = bytes.fromhex("583cb88ce8e6a86965b4b4d9f122218f")

CONTROL32_3892_FINAL_XOR = bytes.fromhex("4c83d1b1b0da10e58d521cb094969556")

CONTROL32_FULL_MGET_PROFILES_3040 = {
    "5329": {
        "sbox": CONTROL32_SBOX_5329_3040,
        "order": (2, 0, 3, 1),
        "shift": (0, 9, 14, 15, 4, 13, 2, 7, 8, 1, 6, 3, 12, 5, 10, 11),
        "mix_out_cols": (1, 3, 0, 2),
        "k0_raw": bytes.fromhex("1a0e8942d50a173b14dbda3a30975f89"),
        "mid_raw": bytes.fromhex("fde4720628ee653d3c35bf070ca2e08e"),
        "b_raw": bytes.fromhex("0a58200522b645381e83fa3f12211ab1"),
        "final_xor": bytes.fromhex("fde4720628ee653d3c35bf070ca2e08e"),
    },
    "3892": {
        "sbox": CONTROL32_SBOX_3892_3040,
        "order": CONTROL32_3892_ORDER,
        "shift": CONTROL32_3892_SHIFT,
        "mix_out_cols": CONTROL32_3892_MIX_OUT_COLS,
        "k0_raw": CONTROL32_3892_K0_RAW,
        "mid_raw": CONTROL32_3892_MID_RAW,
        "b_raw": CONTROL32_3892_B_RAW,
        "final_xor": CONTROL32_3892_FINAL_XOR,
    },
    "d09a": {
        "sbox": CONTROL32_SBOX_D09A_3040,
        "order": (2, 3, 1, 0),
        "shift": (0, 9, 14, 15, 4, 13, 2, 3, 8, 1, 6, 11, 12, 5, 10, 7),
        "mix_out_cols": (3, 2, 0, 1),
        "k0_raw": bytes.fromhex("a171c4706e755a09afa497088be812bb"),
        "mid_raw": bytes.fromhex("b57431cddb016bc474a5fcccff4dee77"),
        "b_raw": bytes.fromhex("321bfd93e91a96579dbf6a9b62f284ec"),
        "final_xor": bytes.fromhex("b57431cddb016bc474a5fcccff4dee77"),
    },
}


def _control32_reorder_u32_blocks_3040(
    block16: bytes, order: tuple[int, int, int, int]
) -> bytes:
    if len(block16) != 16:
        raise ValueError("block16 must be exactly 16 bytes")
    return bytes(
        block16[4 * group + int(order[index])]
        for group in range(4)
        for index in range(4)
    )


def _control32_subbytes_group_permuted_3040(
    block16: bytes, sbox: bytes, group_perm: tuple[int, int, int, int]
) -> bytes:
    if len(block16) != 16:
        raise ValueError("block16 must be exactly 16 bytes")
    substituted = bytes(sbox[value] for value in block16)
    return b"".join(
        substituted[4 * int(group) : 4 * int(group) + 4] for group in group_perm
    )


def _control32_mix_column(col: list[int]) -> list[int]:
    a0, a1, a2, a3 = [x & 0xFF for x in col]
    return [
        _gf256_mul_aes(a0, 2) ^ _gf256_mul_aes(a1, 3) ^ a2 ^ a3,
        a0 ^ _gf256_mul_aes(a1, 2) ^ _gf256_mul_aes(a2, 3) ^ a3,
        a0 ^ a1 ^ _gf256_mul_aes(a2, 2) ^ _gf256_mul_aes(a3, 3),
        _gf256_mul_aes(a0, 3) ^ a1 ^ a2 ^ _gf256_mul_aes(a3, 2),
    ]


def _control32_mix_columns_profile_3040(
    block16: bytes, out_cols: tuple[int, int, int, int]
) -> bytes:
    if len(block16) != 16:
        raise ValueError("block16 must be exactly 16 bytes")
    out = bytearray(16)
    for in_col, out_col in enumerate(out_cols):
        mixed = _control32_mix_column([block16[in_col + 4 * row] for row in range(4)])
        for row, val in enumerate(mixed):
            out[int(out_col) + 4 * row] = val & 0xFF
    return bytes(out)


def _xor_same_len(left: bytes, right: bytes) -> bytes:
    if len(left) != len(right):
        raise ValueError("xor inputs must have the same length")
    return bytes(a ^ b for a, b in zip(left, right))


def _control32_profile_3040(profile: str):
    name = str(profile or "3892").strip().lower()
    aliases = {
        "default": "3892",
        "current": "d09a",
        "latest": "d09a",
        "53290f": "5329",
        "389225": "3892",
        "d09a51": "d09a",
    }
    name = aliases.get(name, name)
    if name not in CONTROL32_FULL_MGET_PROFILES_3040:
        raise ValueError(f"unknown 3040 control32 profile: {profile!r}")
    return name, CONTROL32_FULL_MGET_PROFILES_3040[name]


def _control32_half_transform_profile_3040(block16: bytes, profile_data) -> bytes:
    order = tuple(profile_data["order"])
    k0 = _control32_reorder_u32_blocks_3040(profile_data["k0_raw"], order)
    mid = _control32_reorder_u32_blocks_3040(profile_data["mid_raw"], order)
    b_region = _control32_reorder_u32_blocks_3040(profile_data["b_raw"], order)
    x = _xor_same_len(block16, k0)
    x = _control32_subbytes_group_permuted_3040(x, profile_data["sbox"], order)
    x = bytes(x[index] for index in tuple(profile_data["shift"]))
    x = _control32_mix_columns_profile_3040(x, tuple(profile_data["mix_out_cols"]))
    x = _xor_same_len(x, mid)
    x = _control32_subbytes_group_permuted_3040(x, profile_data["sbox"], order)
    x = bytes(x[index] for index in tuple(profile_data["shift"]))
    x = _xor_same_len(x, b_region)
    return _xor_same_len(x, profile_data["final_xor"])


def medusa3040_control32_profile_from_random32(
    random32: bytes | bytearray | memoryview,
    *,
    profile: str = "3892",
    force_last: int = 1,
) -> bytes:
    """3040/full-mget control32 generator for recovered profiles 5329/3892/d09a."""
    _name, profile_data = _control32_profile_3040(profile)
    state = bytearray(bytes(random32))
    if len(state) != 32:
        raise ValueError("random32 must be exactly 32 bytes")
    state[31] = int(force_last) & 0xFF
    for i, v in enumerate(CONTROL32_MD5_SIGN_KEY_HALF_3040):
        state[i] ^= v
    first16 = _control32_half_transform_profile_3040(bytes(state[:16]), profile_data)
    second_pre = _xor_same_len(bytes(state[16:32]), first16)
    return first16 + _control32_half_transform_profile_3040(second_pre, profile_data)


def medusa3040_control32_3892_from_random32(
    random32: bytes | bytearray | memoryview,
    *,
    force_last: int = 1,
) -> bytes:
    """3040/full-mget control32 profile `3892`, pure Python.

    Current 6.5.6.32 sets byte31 to 1.  The older server-accepted 6.4.4.32
    profile uses the same transform but sets byte31 to 0x41.
    """
    return medusa3040_control32_profile_from_random32(
        random32, profile="3892", force_last=force_last
    )


def medusa3040_control32_3892_legacy41_from_random32(
    random32: bytes | bytearray | memoryview,
) -> bytes:
    return medusa3040_control32_3892_from_random32(random32, force_last=0x41)


def medusa3040_head9_from_query_rand4_byte(
    query: bytes | bytearray | memoryview | str,
    rand4: int,
    head_byte: int = 1,
) -> bytes:
    """Build the current full/mget head9 when the head byte is separate.

    Live 6.5.6.32 traces show the suffix byte used here is not always the
    first byte of source336.field13.  For the current full/mget family it is
    stable as low6 == 1.
    """
    q = query.encode("ascii") if isinstance(query, str) else bytes(query)
    suffix = (
        ((0x18 & 0xFF) << 24)
        | ((sm3(q)[0] & 0x3F) << 14)
        | ((int(head_byte) & 0x3F) << 8)
        | 1
    )
    return (
        b"\x8a"
        + (int(rand4) & 0xFFFFFFFF).to_bytes(4, "little")
        + suffix.to_bytes(4, "little")
    )


SOURCE336_ALLOC_SIZE = 0x400

SOURCE336_FIELD1_FIXED_SEED = bytes.fromhex("2d4b4fca49750d433fb5ae2c226dcc56")

SOURCE336_MSSDK_VERSION = b"v04.09.09-ml-android"

SOURCE336_REPORT_VERSION = b"v04.09.09.01-bugfix"

SOURCE336_NOT_SET = b"!notset!"

SOURCE336_3040_MSSDK_LICENSE = b"1532254240"

SOURCE336_3040_DEVICE_INSTALL_ID = b"AOpP2oWXxrKyOifBQBXX_Rjlc"

SOURCE336_3040_TIMEZONE = b"Asia/Shanghai,8"

SOURCE336_3040_LOCALE = b"zh_CN"

SOURCE336_3040_PHYSICAL_SIZE = b"Physical size: 1440x2560"

SOURCE336_3040_DEVICE_TYPE = b"SM-S9260"

SOURCE336_3040_DEVICE_BRAND = b"Samsung"

SOURCE336_3040_SOC_MODEL = b"marlin"

SOURCE336_3040_HARDWARE = b"qcom"

SOURCE336_3040_FIELD23_SENTINEL = 1_777_775


def source336_3040_field15_message(
    *,
    field1: int = 190,
    field2: int = 8,
    field3: int = 1_388_734,
    field4: int | None = None,
    field5: int = 716_836_180,
) -> bytes:
    out = bytearray()
    out += proto_field_varint(1, int(field1))
    out += proto_field_varint(2, int(field2))
    out += proto_field_varint(3, int(field3))
    if field4 is not None:
        out += proto_field_varint(4, int(field4))
    out += proto_field_varint(5, int(field5))
    return bytes(out)


def source336_3040_metrics_json(
    *,
    cmr: int = 16_777_216,
    cmr2: int = 16_777_216,
    un_h: int = 1_884_036_224,
    vpn: int = 0,
    sts: int = 32_251,
    kd: int = 0,
    fkd: int = 842_674_847,
    pd: int = -575_868_740,
    lp: str = "2|520830913191|522717356745|2089099191808|129984601251936",
    fl: str = "0|0|737340615|3344993835|2856852299|859378443|1595182919|0|0|0",
    dyn: str = "",
    do: int = 0,
    tk: bool = True,
) -> bytes:
    tk_text = "true" if bool(tk) else "false"
    return (
        f'{{"cmr":{int(cmr)},"cmr2":{int(cmr2)},"un_h":{int(un_h)},"vpn":{int(vpn)},'
        f'"sts":{int(sts)},"kd":{int(kd)},"fkd":{int(fkd)},"pd":{int(pd)},'
        f'"lp":"{str(lp)}","fl":"{str(fl)}","dyn":"{str(dyn)}","do":{int(do)},"tk":{tk_text}}}'
    ).encode("utf-8")


def _bswap32(value: int) -> int:
    return int.from_bytes((int(value) & 0xFFFFFFFF).to_bytes(4, "little"), "big")


def source336_3040_metrics_fl_from_words(
    *,
    fl2: int,
    fl4: int,
    fl5: int,
    fl6: int,
    ladon_raw: bytes | bytearray | memoryview | None = None,
    fl9: int = 0,
) -> str:
    raw = bytes(ladon_raw or b"")
    last = int(fl9)
    if raw:
        if len(raw) != 4:
            raise ValueError("ladon raw must be exactly 4 bytes")
        last = int.from_bytes(raw, "big")
    return "|".join(
        str(x)
        for x in (
            0,
            0,
            int(fl2) & 0xFFFFFFFF,
            _bswap32(fl2),
            int(fl4) & 0xFFFFFFFF,
            int(fl5) & 0xFFFFFFFF,
            int(fl6) & 0xFFFFFFFF,
            0,
            0,
            last & 0xFFFFFFFF,
        )
    )


def _query_value_bytes(url: str, key: str, default: str = "") -> bytes:
    for current_key, current_value in urllib.parse.parse_qsl(
        urllib.parse.urlsplit(str(url)).query, keep_blank_values=True
    ):
        if current_key == key:
            return current_value.encode("utf-8")
    return default.encode("utf-8")


def source336_3040_nested_device_message(
    url: str,
    *,
    timestamp_base: int,
    field16: int = 1_111_836_827,
    field17: int = 1_111_724_915,
    field18: int = 1_085_939_368,
    field19: int = 1_083_679_440,
    field20: int = 1_117_544_273,
    field21: int = 1_116_735_557,
    field25: int = 3_565_709_330_792,
    field26: int = 0,
    field27: int = 0,
    field28: int | None = None,
    field40: int = 0,
) -> bytes:
    base_ms = int(timestamp_base) * 1000
    if not field26:
        field26 = base_ms - 40_250
    if not field27:
        field27 = base_ms - 1_482_000
    if field28 is None:
        field28 = base_ms + 3_534
    if not field40:
        field40 = base_ms - 40_796
    out = bytearray()
    out += proto_field_varint(1, 2)
    out += proto_field_varint(2, 4)
    out += proto_field_bytes(3, _query_value_bytes(url, "aid", "3040"))
    out += proto_field_bytes(4, _query_value_bytes(url, "device_id", ""))
    out += proto_field_bytes(5, SOURCE336_3040_DEVICE_INSTALL_ID)
    out += proto_field_bytes(6, b"!noperm!")
    out += proto_field_varint(7, SOURCE336_3040_FIELD23_SENTINEL)
    out += proto_field_varint(8, SOURCE336_3040_FIELD23_SENTINEL)
    out += proto_field_varint(9, 4)
    out += proto_field_varint(10, SOURCE336_3040_FIELD23_SENTINEL)
    out += proto_field_bytes(11, SOURCE336_NOT_SET)
    out += proto_field_bytes(12, SOURCE336_3040_TIMEZONE)
    out += proto_field_bytes(13, SOURCE336_3040_LOCALE)
    out += proto_field_varint(14, 12)
    out += proto_field_bytes(15, SOURCE336_3040_PHYSICAL_SIZE)
    for no, val in (
        (16, field16),
        (17, field17),
        (18, field18),
        (19, field19),
        (20, field20),
        (21, field21),
    ):
        out += proto_field_fixed32(no, int(val))
    out += proto_field_bytes(22, b"9")
    out += proto_field_varint(23, 204)
    out += proto_field_varint(24, 10)
    for no, val in (
        (25, field25),
        (26, field26),
        (27, field27),
        (28, field28),
        (29, 1),
    ):
        out += proto_field_varint(no, int(val))
    out += proto_field_bytes(30, SOURCE336_3040_DEVICE_TYPE)
    out += proto_field_bytes(31, SOURCE336_3040_DEVICE_BRAND)
    out += proto_field_bytes(32, SOURCE336_3040_DEVICE_TYPE)
    out += proto_field_bytes(33, SOURCE336_3040_DEVICE_TYPE)
    out += proto_field_bytes(34, SOURCE336_3040_SOC_MODEL)
    out += proto_field_bytes(35, SOURCE336_3040_DEVICE_BRAND)
    out += proto_field_bytes(36, SOURCE336_3040_HARDWARE)
    out += proto_field_varint(38, 62)
    out += proto_field_varint(40, int(field40))
    return bytes(out)


def source336_3040_nested_report_message_accepted881(
    url: str, timestamp_base: int
) -> bytes:
    """Build the server-accepted 6.5.6.32 / full/mget 881-byte source report.

    This family is recovered by inverting an accepted App request from
    ``out/frida_main_requests.log``.  It uses the 0x4081 top field10 family,
    a 387-byte nested report, and top-level field21=624.
    """
    ts2 = int(timestamp_base)
    base_ms = ts2 * 1000
    nested13 = (
        proto_field_varint(1, ts2 - 1_182)
        + proto_field_varint(2, 3)
        + proto_field_varint(4, 400)
    )
    device = source336_3040_nested_device_message(
        url,
        timestamp_base=ts2,
        field16=0x4245489B,
        field17=0x4244CDEF,
        field18=0x40BA1EA8,
        field19=0x4098AA28,
        field20=0x429C5F51,
        field21=0x4293E288,
        field25=base_ms - 1_213_168,
        field26=base_ms - 1_214_530,
        field27=base_ms - 112_618_000,
        field28=base_ms + 6_366,
        field40=base_ms - 1_340_644,
    )
    # This accepted family omits device subfield 5 (install/device token).
    token_field = proto_field_bytes(5, SOURCE336_3040_DEVICE_INSTALL_ID)
    device = device.replace(token_field, b"", 1)
    out = bytearray()
    out += proto_field_varint(1, 1_222)
    out += proto_field_varint(2, 2_943_156_234)
    out += proto_field_varint(3, 2_943_156_236)
    out += proto_field_varint(5, 14)
    out += proto_field_bytes(6, SOURCE336_REPORT_VERSION)
    out += proto_field_varint(7, 11_348)
    out += proto_field_bytes(12, device)
    out += proto_field_bytes(13, nested13)
    out += proto_field_bytes(14, b"6.5.6.32")
    out += proto_field_varint(15, 3_152)
    out += proto_field_varint(17, 12_286)
    out += proto_field_varint(18, 259_962_334_872_344 + ts2)
    out += proto_field_varint(19, ts2 - 8)
    out += proto_field_varint(20, (ts2 - 125_245_400) & 0xFFFFFFFF)
    out += proto_field_varint(22, 3_476_936_026)
    out += proto_field_varint(23, 3_476_936_026)
    return bytes(out)


def source336_container_alloc_3040_accepted881(
    url: str,
    *,
    rand2: int,
    khronos: int,
    field13: bytes,
    ladon_raw: bytes,
) -> tuple[bytes, int]:
    """Build the server-accepted 881-byte 0x4081 source336 family."""
    query = urllib.parse.urlsplit(str(url)).query.encode("ascii")
    timestamp_base = int(khronos) * 2
    field3 = (int(rand2) << 1) & 0xFFFFFFFF
    raw13 = bytes(field13)
    if len(raw13) != 20:
        raise ValueError("field13 must be exactly 20 bytes")
    out = bytearray()
    out += proto_field_bytes(1, SOURCE336_FIELD1_FIXED_SEED)
    out += proto_field_varint(2, 10)
    out += proto_field_varint(3, field3)
    out += proto_field_bytes(4, _query_value_bytes(url, "aid", "3040"))
    out += proto_field_bytes(5, _query_value_bytes(url, "device_id", ""))
    out += proto_field_bytes(6, SOURCE336_3040_MSSDK_LICENSE)
    out += proto_field_bytes(7, b"6.5.6.32")
    out += proto_field_bytes(8, SOURCE336_MSSDK_VERSION)
    out += proto_field_varint(9, 0x08121200)
    out += proto_field_bytes(10, bytes.fromhex("4081000000000000"))
    out += proto_field_varint(12, timestamp_base)
    out += proto_field_bytes(13, raw13)
    out += proto_field_bytes(14, sm3(query)[:6])
    out += proto_field_bytes(
        15,
        source336_3040_field15_message(
            field1=1_004, field2=12, field3=2, field5=2_221_243_644
        ),
    )
    out += proto_field_bytes(16, b"A9wc4sIzhYaDXS9btdyBd7QR5")
    out += proto_field_varint(17, timestamp_base)
    out += proto_field_bytes(20, b"none")
    out += proto_field_varint(21, 624)
    out += proto_field_bytes(
        23, source336_3040_nested_report_message_accepted881(url, timestamp_base)
    )
    out += proto_field_bytes(
        24,
        source336_3040_metrics_json(
            sts=32_251,
            fkd=616_091_946,
            pd=-1_691_704_523,
            lp="2|520830913191|522126584745|2089179275852|129984460294688",
            fl=source336_3040_metrics_fl_from_words(
                fl2=792_258_699,
                fl4=3_238_562_437,
                fl5=438_905_606,
                fl6=3_817_201_890,
                ladon_raw=ladon_raw,
            ),
            do=0,
            tk=True,
        ),
    )
    if len(out) > SOURCE336_ALLOC_SIZE:
        raise ValueError(f"source336 payload too large: {len(out)}")
    return bytes(out) + (b"\x00" * (SOURCE336_ALLOC_SIZE - len(out))), len(out)


def x_medusa_3040_full_mget_accepted881(
    url: str,
    *,
    khronos: int,
    rand2: int = 0x79813FCA,
    rand3: int = 0x1AB094D1,
    rand4: int = 0x3460F886,
    field13: bytes = bytes.fromhex("65a328e4bb1ed9fbcde952c463f3a70e2e73fab2"),
    ladon_raw: bytes = bytes.fromhex("d2da60f1"),
) -> str:
    """Server-accepted 6.5.6.32 full/mget X-Medusa profile.

    This is pure Python and uses the recovered 881-byte source336 family.  The
    head9 suffix for this family is built by
    ``medusa3040_head9_from_query_rand4_byte(..., field13[0])``.
    """
    source336, payload_size = source336_container_alloc_3040_accepted881(
        url,
        rand2=rand2,
        khronos=khronos,
        field13=field13,
        ladon_raw=ladon_raw,
    )
    stage33f = medusa_source336_to_stage33f(
        source336, int(rand3), payload_size=payload_size
    )
    query = urllib.parse.urlsplit(str(url)).query
    head9 = medusa3040_head9_from_query_rand4_byte(query, rand4, bytes(field13)[0])
    copy31 = finalizer_copy_source31_from_head9_and_stage33f(head9, stage33f)
    control32 = medusa3040_control32_3892_from_random32(copy31 + b"\x00")
    stage34a = stage33f_to_stage34a_with_control(
        stage33f, head9, control32[:31], rand3=int(rand3)
    )
    post_f2 = medusa3040_f2_scatter(
        stage34a, medusa3040_f2_recover_slot10(stage34a, 19), 19
    )
    raw = (
        medusa3040_prefix20(int(khronos))
        + ((int(rand3) & 0xFFFF).to_bytes(2, "little"))
        + b"\x00\x01"
        + control32[31:32]
        + post_f2
    )
    return b64(raw)


LEGACY_CODE0_3040_KHRONOS = 1_778_923_030

LEGACY_CODE0_3040_RAND3 = 0x1F5011F6

LEGACY_CODE0_3040_HEAD9 = bytes.fromhex("8a3776177f01b90658")

LEGACY_CODE0_3040_STAGE33F = base64.b64decode(
    "ynaGszWCFmPQ2T13uwlc6aaIInv5/FX3M1f+KYQqtEUzZjEa0nWnPNw941Pfbe55uUDvE1Sb4y7Vn6iWBmiRRN4HWXkCBxe4BEYPeVmS1NmnZ5fW17vMC/e68XqJEFSaAGdrWjNhC8/803AlFcTd7KLjeM6oF4CrQLjXV0qRGRFqhdIpRSi1ZBTDv1jIhsN5FJOMBbllP7vLJ4KiJ3634DICr30/o+MCggZ7KvZHtrhErA8TteCmA+rfLOjXLsJu9FcqyPQ6JLid10BcHwXFnXcqD0r45XTPX772Z6KM1I6mBi6zkL+B/dmnjOUGcHOmH6kJ7zb+ecMOHfVshXxJeWod8IHjTfQmclFlM2fxvxj+MNFvtAR3bqPxLGJ4fCn4o43C4mhU0QWje8y7SAfaqkJoA2DniCbGOtBf23tb5Qqg3wR1YSuPQ6ZQADkERNsBt5sAkuY116W7v5IJMSG4uQV/f8CUzYix/riCrqC+ElWu6pkixhUVDRvuomtHcCEDE9bsqF35y4uCyJvuRi81yAlwS7TkVQcpoK20IlhMtQWY5x3C0Y+F4eBIi/I+uWeYtY+IcTs5tq6SDacK4RSCtU542pNmmRn+5g65Xg1P8P3DS0ZUHPEVm9OaIA6II0PSlE6ekBQc6gTQgvi13EWcI30drt3rVOq81J/4zpWQlu8wSCoXtLyvbqhPA8UwOzuZRJgrVpJAjVq8nQdpKd6PCg44ZY3L9brUVUUi4c2jc3d6YopS0C0BqeJkO04yyiQWGz/8HE+62W5jtWM4KYwKohgGN7Xwcs66ymkgDqyE91VCsQspmqD1ROWPjBhPv4ggNQ6b2H5PCiNZhym7j95jGX3W4NEN3+8M+zfixVd6fqVHFtzRolL+Z6CUhLlC38baf+8dh/P0gPNKlTun6rat7JSPcdTlTGec/DwIJc811CCCY3CCxvahJUFwWrpnjo9QugJD0gFr6v64bymzci+p3MJlYPAkDmjmCs44Znuc6g0fcmZP79kxiXt1BlBomYAvCX3HQLmMzCVX/AS5UixZYeOV18gH+7VqhlnwI+iqwD/jlCJ54hNjdDNJZToMEtdWeH5/UiGQdVKht7Dt9ZV5xgGSciTzQjyzSjy1tcYnKbyxevgZaHs4Qk0qa2mYuJiKxzsRgdM+H4f3PvMikbVIGhAxqPpJiEQ/JeViyU8gvyJcCvUO//1/sv/9/vIA"
)


def medusa3040_raw_legacy_code0() -> bytes:
    """Pure-Python assembly of the server-accepted 3040/full-mget profile."""
    copy31 = finalizer_copy_source31_from_head9_and_stage33f(
        LEGACY_CODE0_3040_HEAD9,
        LEGACY_CODE0_3040_STAGE33F,
    )
    control32 = medusa3040_control32_3892_legacy41_from_random32(copy31 + b"\x00")
    stage34a = stage33f_to_stage34a_with_control(
        LEGACY_CODE0_3040_STAGE33F,
        LEGACY_CODE0_3040_HEAD9,
        control32[:31],
        rand3=LEGACY_CODE0_3040_RAND3,
    )
    post_f2 = medusa3040_f2_scatter(
        stage34a, medusa3040_f2_recover_slot10(stage34a, 19), 19
    )
    return (
        medusa3040_prefix20(LEGACY_CODE0_3040_KHRONOS)
        + (LEGACY_CODE0_3040_RAND3 & 0xFFFF).to_bytes(2, "little")
        + b"\x00\x01"
        + control32[31:32]
        + post_f2
    )


def x_medusa_3040_full_mget_legacy_code0() -> str:
    return b64(medusa3040_raw_legacy_code0())


def proto_field_fixed32(field: int, value: int | bytes) -> bytes:
    if isinstance(value, bytes):
        if len(value) != 4:
            raise ValueError("fixed32 bytes must be exactly 4 bytes")
        data = value
    else:
        data = (value & 0xFFFFFFFF).to_bytes(4, "little")
    return proto_key(field, 5) + data


def _gf256_mul_aes(x: int, k: int) -> int:
    x &= 0xFF
    k &= 0xFF
    out = 0
    while k:
        if k & 1:
            out ^= x
        x = (((x << 1) & 0xFF) ^ (0x1B if x & 0x80 else 0)) & 0xFF
        k >>= 1
    return out & 0xFF


def medusa_reverse_source_prefix_from_src_a(src_a: bytes) -> bytes:
    """Return top-level protobuf field 10, used as reverse_source[0:8].

    3040 allocation traces show:
      reverse_source = src_a.field10(8 bytes) || stage33f/control output
    Older drafts used eight zero bytes here; that does not match current app
    output.
    """
    i = 0
    while i < len(src_a):
        key, i = _proto_read_varint(src_a, i)
        field_no, wire_type = key >> 3, key & 7
        if wire_type == 0:
            _v, i = _proto_read_varint(src_a, i)
        elif wire_type == 1:
            i += 8
        elif wire_type == 2:
            ln, i = _proto_read_varint(src_a, i)
            value = src_a[i : i + ln]
            i += ln
            if field_no == 10:
                if len(value) != 8:
                    raise ValueError("src_a field10 must be 8 bytes")
                return value
        elif wire_type == 5:
            i += 4
        else:
            raise ValueError(f"unsupported protobuf wire type {wire_type}")
    raise ValueError("src_a field10 not found")


def _rol8(value: int, amount: int) -> int:
    value &= 0xFF
    amount &= 7
    return ((value << amount) & 0xFF) | (value >> (8 - amount))


def medusa_stage336_ring32_from_rand3(
    rand3: int, sign_key32: bytes = SIGN_KEY32_3040
) -> bytes:
    """3040 stage336 slot6 ring.

    Verified against live allocation traces: the stage336 first pass consumes
    bytes `[0,1], [4,5], ... [28,29]` from
    `SM3(sign_key32 || uint32_le(rand3) || sign_key32)`.
    """
    if len(sign_key32) != 32:
        raise ValueError("sign_key32 must be exactly 32 bytes")
    return sm3(sign_key32 + u32le(rand3) + sign_key32)


def medusa_stage336_first_pass(
    source336: bytes,
    ring32: bytes,
    *,
    payload_size: int | None = None,
) -> bytes:
    payload_len = (
        len(source336.rstrip(b"\x00")) if payload_size is None else int(payload_size)
    )
    if payload_len <= 0:
        raise ValueError("payload_size must be positive")
    if len(ring32) < 32:
        raise ValueError("ring32 must be at least 32 bytes")
    out = bytearray(payload_len)
    for index in range(payload_len):
        source_a = ring32[(index * 4) & 31]
        source_b = ring32[((index * 4) + 1) & 31]
        proto_mix = _rol8(source336[index], 4)
        first_mix = (~(((proto_mix + source_a) & 0xFF) ^ source_b)) & 0xFF
        value = (~(((source_b + _rol8(first_mix, 3)) & 0xFF) ^ source_a)) & 0xFF
        out[payload_len - 1 - index] = value
    return bytes(out)


def medusa_stage336_second_pass(first_pass: bytes) -> bytes:
    raw = bytes(first_pass)
    n = len(raw)
    if n < 3:
        raise ValueError("first_pass too short")
    out = bytearray(raw)
    initial_mix = (~(raw[n - 1] ^ raw[n - 2])) & 0xFF
    out[0] = (raw[0] + initial_mix) & 0xFF
    out[1] = (((raw[-1] ^ out[0]) ^ 0xFE) + raw[1]) & 0xFF
    for offset in range(2, n - 1):
        value = (
            ~((_rol8(out[offset - 1], 3) ^ out[offset - 2]) ^ (offset & 0xFF))
        ) & 0xFF
        out[offset] = (value + raw[offset]) & 0xFF
    out[n - 1] = raw[n - 1] ^ out[n - 2]
    accumulator = (out[0] ^ out[1]) & 0xFF
    for offset in range(1, n):
        accumulator = (accumulator + out[offset]) & 0xFF
    out[0] = accumulator
    return bytes(out)


def medusa_source336_to_stage33f(
    src_a: bytes, d71bc_rand: int, payload_size: int | None = None
) -> bytes:
    """Current 3040 `source336 -> stage33f` transform, pure Python.

    This replaces the older `block_d71bc_encode` assumption for NovelFM 3040
    full/mget.  Live traces show:
      stage33e = src_a.field10 || stage336(src_a, SM3(key3040||rand3||key3040))
      stage33f = reverse(stage33e) xor key4(high16(rand3)) || 00
    """
    src = bytes(src_a)
    payload_len = (
        len(src.rstrip(b"\x00")) if payload_size is None else int(payload_size)
    )
    if payload_len < 0 or payload_len > len(src):
        raise ValueError("payload_size out of source336 buffer range")
    source = src[:payload_len]
    prefix8 = medusa_reverse_source_prefix_from_src_a(source)
    ring32 = medusa_stage336_ring32_from_rand3(d71bc_rand)
    stage336 = medusa_stage336_second_pass(
        medusa_stage336_first_pass(source, ring32, payload_size=payload_len)
    )
    key4 = medusa_reverse_key4_from_d71bc_rand(d71bc_rand)
    return reverse_xor(prefix8 + stage336, key4) + b"\x00"


def medusa_tail2_hash(tail2: bytes) -> int:
    """还原 tail2 -> helper_ret 的小 VM hash。

    这个 helper 用于生成 reverse-xor 的 4 字节 key；输入就是
    X-Medusa raw[20:22] 那两个随机低字节。
    """
    if len(tail2) != 2:
        raise ValueError("tail2 must be 2 bytes")
    state = 0
    for i, b in enumerate(tail2):
        if i & 1:
            t = (((state << 11) & 0xFFFFFFFF) | b) & 0xFFFFFFFF
            t ^= (state & 0xFFFFFFFF) >> 5
            t ^= state & 0xFFFFFFFF
            state = (~t) & 0xFFFFFFFF
        else:
            t = (((state << 7) & 0xFFFFFFFF) ^ b) & 0xFFFFFFFF
            t ^= (state & 0xFFFFFFFF) >> 3
            state = (state ^ t) & 0xFFFFFFFF
    return state


def medusa_reverse_key4_from_high2(high2: bytes) -> bytes:
    """Current 3040 reverse-xor key: hash the high 16 bits of d71bc_rand.

    Allocation traces confirm `key4 == medusa_tail2_hash(high2).to_bytes(4,
    "big")`; e.g. high2 `6e3e` -> `fffc8fac`.
    """
    if len(high2) != 2:
        raise ValueError("high2 must be 2 bytes")
    return medusa_tail2_hash(high2).to_bytes(4, "big")


def medusa_reverse_key4_from_d71bc_rand(d71bc_rand: int) -> bytes:
    return medusa_reverse_key4_from_high2(u32le(d71bc_rand)[2:])


orjson = None

API_HOST = "https://api.novelfm.com"

DEFAULT_UA = "com.xs.fm/656 (Linux; U; Android 9; zh_CN; SM-S9260; Build/PQ3A.190605.02261134;tt-ok/3.12.13.17)"

FULL_MGET_SIGNED_URL = (
    f"{API_HOST}/novelfm/playerapi/full/mget/v1/?device_platform=android&os=android&ssmix=a&_rticket=1783204359936"
    "&cdid=7634657e-a134-47cf-9ac3-c38ea9923097&channel=54157680a&aid=3040&app_name=novel_fm&version_code=656"
    "&version_name=6.5.6.32&manifest_version_code=656&update_version_code=65632&resolution=1440*2560&dpi=640"
    "&device_type=SM-S9260&device_brand=Samsung&language=zh&os_api=28&os_version=9&ac=wifi&device_id=3001028083774489"
    "&iid=1395712309393850&comment_tag_c=5&vip_state=0&host_abi=arm64-v8a&category_style=1&need_personal_recommend=1"
    "&ab_sdk_version=90111254%2C90975474%2C16797554%2C91986083%2C90126074%2C91986082%2C91008840%2C91281044%2C92120672%2C90110758%2C90174492%2C5711286%2C16963142%2C17225371%2C90114353%2C90098780%2C92100130%2C91347266%2C90952506%2C90614667%2C91801013%2C91763052%2C91763051%2C91763050%2C91787063%2C90661280%2C91633046%2C90609513%2C92319500"
    "&rom_version=PQ3A.190605.02261134+release-keys&klink_egdi=AAK_uq0vE8PrXz2HmNU9hVK7t9H-AFvbvPlsZSPYH3E9haMKxm0o-Yqm"
)


CAPTURED_CODE0_SIGNED_URL = (
    f"{API_HOST}/novelfm/playerapi/full/mget/v1/?device_platform=android&os=android&ssmix=a"
    "&_rticket=1778923033155&cdid=5b00d94e-eaa2-42fa-8095-6e994728a48f&channel=vivo_3040_64&aid=3040"
    "&app_name=novel_fm&version_code=644&version_name=6.4.4.32&manifest_version_code=644&update_version_code=64432"
    "&resolution=1440*2560&dpi=640&device_type=SM-S9260&device_brand=Samsung&language=zh&os_api=28&os_version=9"
    "&ac=wifi&device_id=3001028083774489&iid=3313243055211242&comment_tag_c=5&vip_state=0&host_abi=arm64-v8a"
    "&category_style=1&need_personal_recommend=1"
    "&ab_sdk_version=90975474%2C91016290%2C91847784%2C91008840%2C91281044%2C92120672%2C90110758%2C91273322"
    "%2C91799786%2C90174492%2C91225968%2C5711286%2C90098780%2C91279070%2C90952506%2C90614667%2C91801013"
    "%2C91787063%2C90661280%2C91633046%2C91766414%2C92280103%2C91294212%2C92280104%2C90609513%2C92280105"
    "&rom_version=PQ3A.190605.02261134+release-keys"
)


APP_COMMON_HEADERS = {
    "User-Agent": DEFAULT_UA,
    "Accept": "application/json; charset=utf-8,application/x-protobuf",
    "Accept-Encoding": "gzip",
    "X-Xs-From-Web": "0",
    "Content-Type": "application/json; charset=utf-8",
}

DEFAULT_QUERY = {
    "device_platform": "android",
    "os": "android",
    "ssmix": "a",
    "channel": "54157680a",
    "aid": "3040",
    "app_name": "novel_fm",
    "cdid": "7634657e-a134-47cf-9ac3-c38ea9923097",
    "version_code": "656",
    "version_name": "6.5.6.32",
    "manifest_version_code": "656",
    "update_version_code": "65632",
    "resolution": "1440*2560",
    "dpi": "640",
    "device_type": "SM-S9260",
    "device_brand": "Samsung",
    "language": "zh",
    "os_api": "28",
    "os_version": "9",
    "ac": "wifi",
    "device_id": "3001028083774489",
    "iid": "1395712309393850",
    "comment_tag_c": "5",
    "vip_state": "0",
    "host_abi": "arm64-v8a",
    "category_style": "1",
    "need_personal_recommend": "1",
}

# ===== 番茄畅听正文加密参数 =====
DHP = int(
    "ffffffffffffffffc90fdaa22168c234c4c6628b80dc1cd129024e088a67cc74020bbea63b139b22514a08798e3404ddef9519b3cd3a431b302b0a6df25f14374fe1356d6d51c245e485b576625e7ec6f44c42e9a637ed6b0bff5cb6f406b7edee386bfb5a899fa5ae9f24117c4b1fe649286651ece45b3dc2007cb8a163bf0598da48361c55d39a69163fa8fd24cf5f83655d23dca3ad961c62f356208552bb9ed529077096966d670c354e4abc9804f1746c08ca237327ffffffffffffffff",
    16,
)

DHG = 2

DHAES_TOKEN = base64.b64decode("rCXGfd2POMGzeiNIgo4iLg==")

# ===== AES/CBC 正文解密 =====


def _pkcs7_pad(data: bytes) -> bytes:
    padding = 16 - len(data) % 16
    return data + bytes([padding]) * padding


def _pkcs7_unpad(data: bytes) -> bytes:
    padding = data[-1]
    if padding < 1 or padding > 16 or data[-padding:] != bytes([padding]) * padding:
        raise ValueError("无效的 PKCS7 填充")
    return data[:-padding]


def aes_cbc_encrypt(data: bytes, key: bytes, iv: bytes) -> bytes:
    if PYCRYPTODOME_AES is None:
        raise RuntimeError("缺少 PyCryptodome 依赖，无法加密正文请求")
    return PYCRYPTODOME_AES.new(key, PYCRYPTODOME_AES.MODE_CBC, iv).encrypt(
        _pkcs7_pad(data)
    )


def aes_cbc_decrypt(data: bytes, key: bytes, iv: bytes) -> bytes:
    if PYCRYPTODOME_AES is None:
        raise RuntimeError("缺少 PyCryptodome 依赖，无法解密正文")
    plaintext = PYCRYPTODOME_AES.new(key, PYCRYPTODOME_AES.MODE_CBC, iv).decrypt(data)
    return _pkcs7_unpad(plaintext)


def aes_cbc_decrypt_fast(data: bytes, key: bytes, iv: bytes) -> bytes:
    """使用 PyCryptodome 执行 AES/CBC 正文解密。"""
    return aes_cbc_decrypt(data, key, iv)


def java_bigint_bytes(n: int) -> bytes:
    if n == 0:
        return b"\x00"
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\x00" + b if b[0] & 0x80 else b


def strip_leading_zero_to_32(b: bytes) -> bytes:
    i = 0
    while i < len(b) and b[i] == 0:
        i += 1
    if i + 31 >= len(b):
        i = max(0, len(b) - 32)
    key = b[i : i + 32]
    if len(key) != 32:
        raise ValueError("bad shared key length")
    return key


def _获取DH私钥位数() -> int:
    """限制临时 DH 私钥位数，减少正文请求前的本地幂运算耗时。"""
    try:
        位数 = int(os.environ.get("FANQIE_DH_PRIVATE_BITS", "128"))
    except (TypeError, ValueError):
        位数 = 128
    return max(128, min(2048, 位数))


DH_PRIVATE_BITS = _获取DH私钥位数()


def make_encrypt_context() -> Tuple[int, str]:
    x = secrets.randbits(DH_PRIVATE_BITS) | (1 << (DH_PRIVATE_BITS - 1)) | 1
    y = pow(DHG, x, DHP)
    yb = java_bigint_bytes(y)
    iv = os.urandom(16)
    enc = aes_cbc_encrypt(yb, DHAES_TOKEN, iv)
    return x, base64.b64encode(iv + enc).decode()


def decrypt_content(content_b64: str, server_y_b64: str, client_x: int) -> str:
    iv = content_b64.encode("utf-8")[:16]
    ciphertext = base64.b64decode(content_b64)
    server_y = int.from_bytes(base64.b64decode(server_y_b64), "big")
    shared = (
        int(gmpy2.powmod(server_y, client_x, DHP))
        if gmpy2 is not None
        else pow(server_y, client_x, DHP)
    )
    aes_key = strip_leading_zero_to_32(java_bigint_bytes(shared))
    plaintext = aes_cbc_decrypt_fast(ciphertext, aes_key, iv)
    return plaintext[16:].decode("utf-8", "replace")


# ===== HTTP/2 正文请求 =====
FULL_MGET_TRANSPORT = os.environ.get("FANQIE_FULL_MGET_TRANSPORT", "auto").lower()

if FULL_MGET_TRANSPORT not in {"auto", "http1", "http2"}:
    FULL_MGET_TRANSPORT = "auto"

FULL_MGET_HTTP_REUSE = os.environ.get(
    "FANQIE_FULL_MGET_HTTP_REUSE", "1"
).strip().lower() not in {"0", "false", "off", "no"}

try:
    FULL_MGET_HTTP_REUSE_MAX_REQUESTS = max(
        1, int(os.environ.get("FANQIE_FULL_MGET_HTTP_REUSE_MAX_REQUESTS", "80"))
    )
except Exception:
    FULL_MGET_HTTP_REUSE_MAX_REQUESTS = 80

_H2_THREAD_LOCAL = threading.local()


def _h2_frame(
    frame_type: int, flags: int, stream_id: int, payload: bytes = b""
) -> bytes:
    return (
        len(payload).to_bytes(3, "big")
        + bytes([frame_type & 0xFF, flags & 0xFF])
        + struct.pack(">I", stream_id & 0x7FFFFFFF)
        + payload
    )


def _h2_recv_exact(sock: ssl.SSLSocket, size: int) -> bytes:
    parts = []
    while size:
        chunk = sock.recv(size)
        if not chunk:
            raise EOFError("HTTP/2 connection closed before response completed")
        parts.append(chunk)
        size -= len(chunk)
    return b"".join(parts)


def _hpack_int(value: int, prefix_bits: int, prefix: int = 0) -> bytes:
    limit = (1 << prefix_bits) - 1
    if value < limit:
        return bytes([prefix | value])
    out = bytearray([prefix | limit])
    value -= limit
    while value >= 128:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def _hpack_string(value: str | bytes) -> bytes:
    raw = value.encode("utf-8") if isinstance(value, str) else bytes(value)
    # High bit remains clear: sending literal strings avoids a Huffman table.
    return _hpack_int(len(raw), 7) + raw


def _hpack_literal_header(name: str, value: str) -> bytes:
    # Literal Header Field without Indexing, new-name representation.
    return _hpack_int(0, 4) + _hpack_string(name.lower()) + _hpack_string(value)


def _http2_post_bytes(
    url: str, headers: Dict[str, str], data: bytes, timeout: int = 60
) -> bytes:
    """Issue one HTTPS HTTP/2 POST and return its raw response body."""
    split = urllib.parse.urlsplit(url)
    if split.scheme != "https" or not split.hostname:
        raise ValueError("HTTP/2 transport only supports absolute HTTPS URLs")
    host = split.hostname
    port = split.port or 443
    path = (split.path or "/") + (("?" + split.query) if split.query else "")
    tcp: Optional[socket.socket] = None
    sock: Optional[ssl.SSLSocket] = None
    try:
        context = ssl.create_default_context()
        context.set_alpn_protocols(["h2"])
        tcp = socket.create_connection((host, port), timeout=timeout)
        sock = context.wrap_socket(tcp, server_hostname=host)
        tcp = None
        sock.settimeout(timeout)
        if sock.selected_alpn_protocol() != "h2":
            raise RuntimeError("server did not negotiate HTTP/2")

        sock.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n")
        # A larger per-stream receive window prevents a 64 KiB pause on
        # multi-chapter responses.  HTTP/2 also has a separate connection
        # window; if it stays at the default 65 KiB the server must wait for a
        # round-trip every few DATA frames, which makes 1000+ chapter mget
        # responses look much slower than the App/Cronet capture.  Open both
        # windows up-front, then still replenish credits as frames are read.
        h2_window = 16 * 1024 * 1024
        sock.sendall(_h2_frame(4, 0, 0, struct.pack(">HI", 4, h2_window)))
        sock.sendall(_h2_frame(8, 0, 0, struct.pack(">I", h2_window - 65535)))

        pairs = [
            (":method", "POST"),
            (":scheme", "https"),
            (":authority", split.netloc),
            (":path", path),
        ]
        seen = set()
        forbidden = {
            "connection",
            "host",
            "keep-alive",
            "proxy-connection",
            "transfer-encoding",
            "upgrade",
        }
        for key, value in headers.items():
            name = key.lower()
            if name in forbidden or name.startswith(":"):
                continue
            seen.add(name)
            pairs.append((name, str(value)))
        if "content-length" not in seen:
            pairs.append(("content-length", str(len(data))))
        block = b"".join(_hpack_literal_header(name, value) for name, value in pairs)
        if len(block) > 16_384:
            raise ValueError("HTTP/2 header block exceeds supported frame size")
        sock.sendall(_h2_frame(1, 0x04 | (0x01 if not data else 0), 1, block))
        for offset in range(0, len(data), 16_384):
            chunk = data[offset : offset + 16_384]
            flags = 0x01 if offset + len(chunk) == len(data) else 0
            sock.sendall(_h2_frame(0, flags, 1, chunk))

        response = bytearray()
        while True:
            header = _h2_recv_exact(sock, 9)
            payload_size = int.from_bytes(header[:3], "big")
            frame_type = header[3]
            flags = header[4]
            stream_id = struct.unpack(">I", header[5:9])[0] & 0x7FFFFFFF
            payload = _h2_recv_exact(sock, payload_size)
            if frame_type == 4:  # SETTINGS
                if not (flags & 0x01):
                    sock.sendall(_h2_frame(4, 0x01, 0))
                continue
            if frame_type == 6:  # PING
                if not (flags & 0x01):
                    sock.sendall(_h2_frame(6, 0x01, 0, payload))
                continue
            if frame_type == 0 and stream_id == 1:  # DATA
                flow_bytes = len(payload)
                if flags & 0x08:  # PADDED
                    if not payload:
                        raise RuntimeError("invalid padded HTTP/2 DATA frame")
                    pad_len = payload[0]
                    if pad_len >= len(payload):
                        raise RuntimeError("invalid HTTP/2 DATA padding")
                    payload = payload[1 : len(payload) - pad_len]
                response.extend(payload)
                if flow_bytes:
                    increment = struct.pack(">I", flow_bytes)
                    sock.sendall(_h2_frame(8, 0, 0, increment))
                    sock.sendall(_h2_frame(8, 0, 1, increment))
                if flags & 0x01:
                    return bytes(response)
                continue
            if frame_type == 1 and stream_id == 1 and (flags & 0x01):
                return bytes(response)
            if frame_type == 3 and stream_id == 1:
                code = int.from_bytes(payload[:4], "big") if len(payload) >= 4 else -1
                raise RuntimeError(f"HTTP/2 RST_STREAM code={code}")
            if frame_type == 7:
                raise RuntimeError("HTTP/2 GOAWAY received")
    finally:
        if sock is not None:
            sock.close()
        elif tcp is not None:
            tcp.close()


class _ReusableHttp2Connection:
    """线程内复用的简易 HTTP/2 连接，用于分批下载时减少 TLS 握手耗时。"""

    def __init__(self, host: str, port: int, timeout: int = 60):
        self.host = host
        self.port = port
        self.sock: Optional[ssl.SSLSocket] = None
        self.next_stream_id = 1
        self.request_count = 0
        self._connect(timeout)

    @property
    def key(self) -> Tuple[str, int]:
        return (self.host, self.port)

    @property
    def closed(self) -> bool:
        return self.sock is None

    def close(self) -> None:
        sock = self.sock
        self.sock = None
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    def __del__(self):
        self.close()

    def _connect(self, timeout: int = 60) -> None:
        self.close()
        context = ssl.create_default_context()
        context.set_alpn_protocols(["h2"])
        tcp: Optional[socket.socket] = None
        try:
            tcp = socket.create_connection((self.host, self.port), timeout=timeout)
            sock = context.wrap_socket(tcp, server_hostname=self.host)
            tcp = None
            sock.settimeout(timeout)
            if sock.selected_alpn_protocol() != "h2":
                sock.close()
                raise RuntimeError("server did not negotiate HTTP/2")
            h2_window = 16 * 1024 * 1024
            sock.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n")
            sock.sendall(_h2_frame(4, 0, 0, struct.pack(">HI", 4, h2_window)))
            sock.sendall(_h2_frame(8, 0, 0, struct.pack(">I", h2_window - 65535)))
            self.sock = sock
            self.next_stream_id = 1
            self.request_count = 0
        finally:
            if tcp is not None:
                try:
                    tcp.close()
                except Exception:
                    pass

    def post_bytes(
        self, url: str, headers: Dict[str, str], data: bytes, timeout: int = 60
    ) -> bytes:
        split = urllib.parse.urlsplit(url)
        if split.scheme != "https" or not split.hostname:
            raise ValueError("HTTP/2 transport only supports absolute HTTPS URLs")
        port = split.port or 443
        if (split.hostname, port) != self.key:
            raise ValueError("HTTP/2 reusable connection host changed")
        if self.closed or self.next_stream_id >= 0x7FFFFFF0:
            self._connect(timeout)
        sock = self.sock
        if sock is None:
            raise RuntimeError("HTTP/2 reusable connection is closed")
        sock.settimeout(timeout)
        stream_id = self.next_stream_id
        self.next_stream_id += 2
        self.request_count += 1
        path = (split.path or "/") + (("?" + split.query) if split.query else "")

        pairs = [
            (":method", "POST"),
            (":scheme", "https"),
            (":authority", split.netloc),
            (":path", path),
        ]
        seen = set()
        forbidden = {
            "connection",
            "host",
            "keep-alive",
            "proxy-connection",
            "transfer-encoding",
            "upgrade",
        }
        for key, value in headers.items():
            name = key.lower()
            if name in forbidden or name.startswith(":"):
                continue
            seen.add(name)
            pairs.append((name, str(value)))
        if "content-length" not in seen:
            pairs.append(("content-length", str(len(data))))
        block = b"".join(_hpack_literal_header(name, value) for name, value in pairs)
        if len(block) > 16_384:
            raise ValueError("HTTP/2 header block exceeds supported frame size")

        try:
            sock.sendall(
                _h2_frame(1, 0x04 | (0x01 if not data else 0), stream_id, block)
            )
            for offset in range(0, len(data), 16_384):
                chunk = data[offset : offset + 16_384]
                flags = 0x01 if offset + len(chunk) == len(data) else 0
                sock.sendall(_h2_frame(0, flags, stream_id, chunk))

            response = bytearray()
            while True:
                header = _h2_recv_exact(sock, 9)
                payload_size = int.from_bytes(header[:3], "big")
                frame_type = header[3]
                flags = header[4]
                frame_stream_id = struct.unpack(">I", header[5:9])[0] & 0x7FFFFFFF
                payload = _h2_recv_exact(sock, payload_size)
                if frame_type == 4:  # SETTINGS
                    if not (flags & 0x01):
                        sock.sendall(_h2_frame(4, 0x01, 0))
                    continue
                if frame_type == 6:  # PING
                    if not (flags & 0x01):
                        sock.sendall(_h2_frame(6, 0x01, 0, payload))
                    continue
                if frame_type == 0 and frame_stream_id == stream_id:  # DATA
                    flow_bytes = len(payload)
                    if flags & 0x08:  # PADDED
                        if not payload:
                            raise RuntimeError("invalid padded HTTP/2 DATA frame")
                        pad_len = payload[0]
                        if pad_len >= len(payload):
                            raise RuntimeError("invalid HTTP/2 DATA padding")
                        payload = payload[1 : len(payload) - pad_len]
                    response.extend(payload)
                    if flow_bytes:
                        increment = struct.pack(">I", flow_bytes)
                        sock.sendall(_h2_frame(8, 0, 0, increment))
                        sock.sendall(_h2_frame(8, 0, stream_id, increment))
                    if flags & 0x01:
                        return bytes(response)
                    continue
                if frame_type == 1 and frame_stream_id == stream_id and (flags & 0x01):
                    return bytes(response)
                if frame_type == 3 and frame_stream_id == stream_id:
                    code = (
                        int.from_bytes(payload[:4], "big") if len(payload) >= 4 else -1
                    )
                    raise RuntimeError(f"HTTP/2 RST_STREAM code={code}")
                if frame_type == 7:
                    raise RuntimeError("HTTP/2 GOAWAY received")
        except Exception:
            self.close()
            raise


def _close_thread_h2_connection() -> None:
    conn = getattr(_H2_THREAD_LOCAL, "conn", None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass
        try:
            delattr(_H2_THREAD_LOCAL, "conn")
        except Exception:
            pass


def _get_thread_h2_connection(url: str, timeout: int = 60) -> _ReusableHttp2Connection:
    split = urllib.parse.urlsplit(url)
    if split.scheme != "https" or not split.hostname:
        raise ValueError("HTTP/2 transport only supports absolute HTTPS URLs")
    key = (split.hostname, split.port or 443)
    conn = getattr(_H2_THREAD_LOCAL, "conn", None)
    if (
        conn is None
        or getattr(conn, "closed", True)
        or getattr(conn, "key", None) != key
        or getattr(conn, "request_count", 0) >= FULL_MGET_HTTP_REUSE_MAX_REQUESTS
    ):
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        conn = _ReusableHttp2Connection(key[0], key[1], timeout)
        _H2_THREAD_LOCAL.conn = conn
    return conn


def _http2_post_bytes_reused(
    url: str, headers: Dict[str, str], data: bytes, timeout: int = 60
) -> bytes:
    last: Optional[BaseException] = None
    for _attempt in range(2):
        try:
            conn = _get_thread_h2_connection(url, timeout)
            return conn.post_bytes(url, headers, data, timeout)
        except Exception as e:
            last = e
            _close_thread_h2_connection()
    raise last  # type: ignore[misc]


def full_mget_http_json(
    url: str, headers: Dict[str, str], data: bytes, timeout: int = 60, retries: int = 3
) -> Any:
    """Use HTTP/2 for full/mget when available, then fall back to urllib."""
    if FULL_MGET_TRANSPORT in {"auto", "http2"}:
        try:
            raw = (
                _http2_post_bytes_reused(url, headers, data, timeout)
                if FULL_MGET_HTTP_REUSE
                else _http2_post_bytes(url, headers, data, timeout)
            )
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            if not raw:
                return {}
            return (
                orjson.loads(raw)
                if orjson is not None
                else json.loads(raw.decode("utf-8", "replace"))
            )
        except Exception:
            if FULL_MGET_TRANSPORT == "http2":
                raise
    return http_json_bytes(url, "POST", headers, data, timeout=timeout, retries=retries)


def _open_with_retries(
    req: urllib.request.Request,
    timeout: int = 30,
    retries: int = 3,
    backoff: float = 0.8,
) -> bytes:
    last: Optional[BaseException] = None
    for attempt in range(1, max(1, retries) + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                return raw
        except Exception as e:
            last = e
            if attempt >= max(1, retries):
                break
            time.sleep(backoff * attempt)
    raise last  # type: ignore[misc]


def http_json(
    url: str,
    method="GET",
    headers: Optional[Dict[str, str]] = None,
    body: Any = None,
    timeout=30,
    retries: int = 3,
) -> Any:
    data = None
    h = dict(headers or {})
    if body is not None:
        data = (
            orjson.dumps(body)
            if orjson is not None
            else json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode(
                "utf-8"
            )
        )
        h.setdefault("Content-Type", "application/json; charset=utf-8")
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    raw = _open_with_retries(req, timeout=timeout, retries=retries)
    if not raw:
        return {}
    return (
        orjson.loads(raw)
        if orjson is not None
        else json.loads(raw.decode("utf-8", "replace"))
    )


def json_body_bytes(body: Any) -> bytes:
    return (
        orjson.dumps(body)
        if orjson is not None
        else json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )


def http_json_bytes(
    url: str,
    method="POST",
    headers: Optional[Dict[str, str]] = None,
    data: bytes = b"",
    timeout=30,
    retries: int = 3,
) -> Any:
    h = dict(headers or {})
    h.setdefault("Content-Type", "application/json; charset=utf-8")
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    raw = _open_with_retries(req, timeout=timeout, retries=retries)
    if not raw:
        return {}
    return (
        orjson.loads(raw)
        if orjson is not None
        else json.loads(raw.decode("utf-8", "replace"))
    )


# ===== 番茄小说 App 公开搜索（1967；与畅听 3040 身份和签名隔离）=====
# 签名/TTEncrypt 适配自用户提供的 fanqie_standalone.py；
# Jees996/fanqie-novel-downloader，MIT，Copyright (c) 2026 xian lee。
# 完整许可见 LICENSE；只移植搜索闭包，不读取参考项目的设备/账号缓存。
_番茄阅读版本 = "74132"
_番茄阅读版本名 = "7.4.1.32"
_番茄阅读渠道 = "xiaomi_1967_64"
_番茄阅读签名密钥 = bytes.fromhex(
    "ac1adaae95a7af94a5114ab3b3a97dd80050aa0a39314c40528caec95256c28c"
)
_番茄阅读TT盐 = base64.b64decode(
    "TdTC5rgxYgkOUrPHpnM7pByyRiuCmrWKGWs521cXdST0m69/COjWjSanLjfBqVovHwWlGJKu8pSXMrYqOKrdWA=="
)
_番茄阅读搜索状态 = globals().get("_番茄阅读搜索状态", {})
# klink_egdi 是设备侧的会话令牌，服务端把它计入签名 query。缺这一项时搜索接口
# 会返回 HTTP 200 空响应而不是报错，因此必须随参数一起发送。
_番茄阅读KLINK = "AALCP8nqsXRa_lBZzlLq4q9v878cJUWR8PWmIFJ1CkiXhQLR8-e01J_J"


class 番茄小说搜索错误(RuntimeError):
    protocol = "1967-common-tab-v3"
    空响应诊断 = ""

    def __init__(
        self, category: str, *, stage: str = "search", http_status: int = 0,
        code: int | None = None, retryable: bool = False,
        reason: str = "unknown", response_bytes: int | None = None,
    ):
        super().__init__(category)
        self.category = category
        self.stage = stage
        self.http_status = http_status
        self.code = code
        self.retryable = retryable
        self.reason = reason if reason in {
            "empty_body", "json_decode", "invalid_encoding", "root_type",
            "json_depth_invalid", "code_missing", "code_type_invalid", "business_code",
            "tabs_type", "target_tab_missing", "target_tab_duplicate", "tab_data_type",
            "has_more_type", "next_offset_type", "next_offset_not_advanced",
            "passback_type", "search_id_type",
            "book_items_invalid", "guest_identity_invalid", "response_too_large",
            "http_error", "timeout", "tls_error", "network_error",
            "deadline_exceeded", "guest_cooldown",
        } else "unknown"
        self.response_bytes = (
            response_bytes if type(response_bytes) is int and response_bytes >= 0 else None
        )

    @classmethod
    def 空响应(cls, 阶段: str, 响应: Any) -> 番茄小说搜索错误:
        # iter_chunked 结束后才调用；不再读流，不把响应对象或原始头带出本次请求。
        错误 = cls(
            "invalid_response", stage=阶段, http_status=响应.status,
            reason="empty_body", response_bytes=0,
        )
        头 = getattr(响应, "headers", {})
        长度 = 头.get("Content-Length", "")
        声明长度 = int(长度) if re.fullmatch(r"[0-9]{1,19}", 长度) else None
        编码 = 头.get("Content-Encoding", "identity").strip().lower()
        if 编码 not in {"identity", "gzip", "deflate", "br", "zstd"}:
            编码 = "other"
        传输 = 头.get("Transfer-Encoding", "").strip().lower()
        if 传输:
            传输 = "chunked" if 传输 == "chunked" else "other"
        else:
            传输 = "length" if 声明长度 is not None else "unspecified"
        # 旧版 aiohttp 不提供解压前计数。不能拿解压后的 0 或声明长度代替实测值。
        原始字节数 = getattr(响应.content, "total_raw_bytes", None)
        if type(原始字节数) is not int or 原始字节数 < 0:
            原始字节数 = None
        错误.空响应诊断 = (
            f", raw_bytes={原始字节数}, content_length={声明长度}"
            f", content_encoding={编码}, transfer={传输}"
        )
        return 错误


def _番茄阅读数字(值: Any) -> int | None:
    if type(值) is int:
        return 值
    if isinstance(值, str) and re.fullmatch(r"-?[0-9]{1,12}", 值):
        return int(值)
    return None


_番茄阅读MASK64 = (1 << 64) - 1


def _番茄阅读_rol64(value: int, shift: int) -> int:
    return ((value << shift) | (value >> (64 - shift))) & _番茄阅读MASK64


def _番茄阅读_ror64(value: int, shift: int) -> int:
    return ((value << (64 - shift)) | (value >> shift)) & _番茄阅读MASK64


def _番茄阅读_simon_key_expand(key: tuple[int, int, int, int]) -> list[int]:
    z4 = 0x3DC94C3A046D678B
    expanded = list(key)
    for index in range(4, 72):
        value = _番茄阅读_ror64(expanded[index - 1], 3)
        value ^= expanded[index - 3]
        value ^= _番茄阅读_ror64(value, 1)
        bit = (z4 >> ((index - 4) % 62)) & 1
        expanded.append((~expanded[index - 4] & _番茄阅读MASK64) ^ value ^ bit ^ 3)
    return expanded


def _番茄阅读_simon_encrypt(plaintext: tuple[int, int], key: tuple[int, int, int, int]) -> tuple[int, int]:
    round_keys = _番茄阅读_simon_key_expand(key)
    x, y = plaintext[0] & _番茄阅读MASK64, plaintext[1] & _番茄阅读MASK64
    for round_key in round_keys:
        previous_y = y
        f_value = _番茄阅读_rol64(y, 1) & _番茄阅读_rol64(y, 8)
        y = (x ^ f_value ^ _番茄阅读_rol64(y, 2) ^ round_key) & _番茄阅读MASK64
        x = previous_y
    return x, y


def _番茄阅读_speck_key_schedule(key: bytes) -> list[int]:
    keys = [int.from_bytes(key[0:8], "little")]
    values = [
        int.from_bytes(key[index * 8:(index + 1) * 8], "little")
        for index in range(1, len(key) // 8)
    ]
    for index in range(33):
        rotated = ((values[index] << 56) | (values[index] >> 8)) & _番茄阅读MASK64
        new_value = (index ^ ((rotated + keys[index]) & _番茄阅读MASK64)) & _番茄阅读MASK64
        key_rotated = ((keys[index] >> 61) | (keys[index] << 3)) & _番茄阅读MASK64
        values.append(new_value)
        keys.append((new_value ^ key_rotated) & _番茄阅读MASK64)
    return keys


def _番茄阅读_speck_encrypt(key: bytes, plaintext: bytes) -> bytes:
    pad = 16 - len(plaintext) % 16
    padded = plaintext + bytes([pad]) * pad
    round_keys = _番茄阅读_speck_key_schedule(key)
    result = bytearray()
    for offset in range(0, len(padded), 16):
        y = int.from_bytes(padded[offset:offset + 8], "little")
        x = int.from_bytes(padded[offset + 8:offset + 16], "little")
        for round_key in round_keys:
            x = (round_key ^ ((((x << 56) | (x >> 8)) & _番茄阅读MASK64) + y) & _番茄阅读MASK64) & _番茄阅读MASK64
            y = (x ^ (((y >> 61) | (y << 3)) & _番茄阅读MASK64)) & _番茄阅读MASK64
        result += y.to_bytes(8, "little") + x.to_bytes(8, "little")
    return bytes(result)


def _番茄阅读Argus(查询: str, 时间戳: int) -> str:
    参数 = dict(urllib.parse.parse_qsl(查询, keep_blank_values=True))
    低随机, 高随机 = bytes.fromhex("f281"), bytes.fromhex("616f")
    报文 = b"".join((
        proto_field_varint(1, 0x20200929 * 2),
        proto_field_varint(2, 2), proto_field_varint(3, secrets.randbits(31)),
        proto_field_bytes(4, "1967"),
        proto_field_bytes(5, 参数.get("device_id", "")),
        proto_field_bytes(6, "1611921764"),
        proto_field_bytes(7, 参数.get("version_name", "")),
        proto_field_bytes(8, "v04.04.05-ov-android"),
        proto_field_varint(9, 134744640), proto_field_bytes(10, bytes(8)),
        proto_field_varint(11, 0), proto_field_varint(12, 时间戳 * 2),
        # GET 没有正文时先取 MD5(empty)，再做 SM3；不能用 16 个零字节替代。
        proto_field_bytes(13, sm3(hashlib.md5(b"").digest())[:6]),
        proto_field_bytes(14, sm3(查询.encode("utf-8") if 查询 else bytes(16))[:6]),
        proto_field_bytes(15, b"".join((
            proto_field_varint(1, 1), proto_field_varint(2, 1),
            proto_field_varint(3, 1), proto_field_varint(7, 3348294860),
        ))),
        proto_field_bytes(16, ""), proto_field_bytes(20, "none"),
        proto_field_varint(21, 738),
        proto_field_bytes(23, b"".join((
            proto_field_bytes(1, "NX551J"), proto_field_varint(2, 8196),
            proto_field_varint(4, 2162219008),
        ))),
        proto_field_varint(25, 2),
    ))
    报文 = _pkcs7_pad(报文)
    摘要 = sm3(_番茄阅读签名密钥 + 低随机 + 高随机 + _番茄阅读签名密钥)
    密钥 = tuple(int.from_bytes(摘要[i:i + 8], "little") for i in range(0, 32, 8))
    密文 = bytearray()
    for i in range(0, len(报文), 16):
        低, 高 = _番茄阅读_simon_encrypt((
            int.from_bytes(报文[i:i + 8], "little"),
            int.from_bytes(报文[i + 8:i + 16], "little"),
        ), 密钥)
        密文.extend(低.to_bytes(8, "little") + 高.to_bytes(8, "little"))
    数据 = bytearray(bytes.fromhex("f2f7fcfff2f7fcff") + 密文)
    for i in range(8, len(数据)):
        数据[i] ^= 数据[i % 8]
    数据.reverse()
    数据 = bytes.fromhex("a66ead9f7701d00c18") + 数据 + 高随机
    return b64(低随机 + aes_cbc_encrypt(
        数据, hashlib.md5(_番茄阅读签名密钥[:16]).digest(),
        hashlib.md5(_番茄阅读签名密钥[16:]).digest(),
    ))


def _番茄阅读搜索请求头(url: str) -> dict[str, str]:
    毫秒 = int(time.time() * 1000)
    时间戳 = 毫秒 // 1000
    随机 = secrets.token_bytes(4)
    密钥 = hashlib.md5(随机 + b"1967").hexdigest().encode("ascii")
    return {
        # App 侧的完整头集合。只发签名头时服务端同样返回 HTTP 200 空响应，
        # 因此这些静态头必须一起带上。
        "User-Agent": (
            f"com.dragon.read/{_番茄阅读版本} (Linux; U; Android 15; "
            "zh_CN_#Hans; NCO-AL00; Build/V417IR;tt-ok/3.12.13.20)"
        ),
        "Accept": "application/json; charset=utf-8,application/x-protobuf",
        "Accept-Encoding": "gzip",
        "Authorization": "Bearer", "lc": "101", "sdk-version": "2",
        "passport-sdk-version": "5051452",
        "x-tt-store-region": "cn-gd", "x-tt-store-region-src": "did",
        "X-Xs-From-Web": "0",
        "x-vc-bdturing-sdk-version": "4.0.3.cn",
        "x-argus": _番茄阅读Argus(urllib.parse.urlsplit(url).query, 时间戳),
        "x-ladon": b64(随机 + _番茄阅读_speck_encrypt(
            密钥, f"{时间戳}-1611921764-1967".encode("ascii"),
        )),
        "x-khronos": str(时间戳), "x-ss-req-ticket": str(毫秒),
    }


def _番茄阅读注册正文() -> dict[str, Any]:
    # 独立匿名客户端模板，不采集宿主信息或读取模拟器/参考项目的设备身份。
    return {
        "magic_tag": "ss_app_log",
        "header": {
            "display_name": "番茄免费小说", "aid": 1967,
            "channel": _番茄阅读渠道, "package": "com.dragon.read",
            "sdk_version": "3.7.0-rc.25-fanqie-xiaoshuo", "sdk_target_version": 29,
            "git_hash": "711d1a7", "density_dpi": 240, "display_density": "hdpi",
            "resolution": "720x1280", "language": "zh", "timezone": 8,
            "access": "wifi", "not_request_sender": 0, "region": "CN",
            "tz_name": "Asia/Shanghai", "tz_offset": 28800, "sim_region": "cn",
            "sim_serial_number": [], "oaid_may_support": False,
            "device_platform": "android",
            "custom": {"host_bit": 64, "dragon_device_type": 0},
            "pre_installed_channel": "", "is_system_app": 0,
            "sdk_flavor": "china", "guest_mode": 0, "os": "Android",
            "os_version": "12", "os_api": 31,
            "device_model": "Pixel 6", "device_brand": "google",
            "device_manufacturer": "google", "cpu_abi": "arm64-v8a",
            "release_build": secrets.token_hex(4),
            "cdid": _番茄阅读UUID(), "sig_hash": "a4a27c2633195374c15651ffc3c4a497",
            "openudid": secrets.token_hex(10), "clientudid": _番茄阅读UUID(),
            "req_id": _番茄阅读UUID(), "rom": secrets.token_hex(7).upper(),
        },
        "_gen_time": int(time.time() * 1000),
    }


def _番茄阅读UUID() -> str:
    import uuid
    return str(uuid.uuid4())


async def _番茄阅读搜索JSON(
    session: Any, url: str, headers: dict[str, str], 截止时间: float,
    *, 注册正文: bytes | None = None, 响应诊断: dict[str, int] | None = None,
    响应头截止: float | None = None,
) -> dict[str, Any]:
    阶段 = "guest_register" if 注册正文 is not None else "search"
    剩余 = 截止时间 - asyncio.get_running_loop().time()
    if 剩余 <= 0:
        raise 番茄小说搜索错误("search_timeout", stage=阶段, reason="deadline_exceeded")
    方法 = session.post if 注册正文 is not None else session.get
    参数 = {"data": 注册正文} if 注册正文 is not None else {}
    状态, 字节数 = 0, 0
    from yarl import URL
    # 综合页搜索一次约 460 KB，注册约 1–3 秒；4 秒上限会让慢连接在读完响应体前
    # 被截断，表现为 HTTP 200 但 0 字节。放宽到 15 秒，仍受调用方绝对截止时间约束。
    单次上限 = min(15.0, 剩余)
    try:
        async with asyncio.timeout_at(响应头截止) as 计时, 方法(
            URL(url, encoded=True), headers=headers, allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=单次上限), **参数,
        ) as 响应:
            if 响应头截止 is not None:
                # 畅听只在等待连接和响应头时预留重试时间，读响应体可用完本轮预算。
                计时.reschedule(截止时间)
            状态 = 响应.status
            if 状态 != 200:
                raise 番茄小说搜索错误(
                    "http_error", stage=阶段, http_status=状态, reason="http_error",
                    response_bytes=字节数,
                    retryable=阶段 == "search" and 状态 in {408, 500, 502, 503, 504},
                )
            原文 = bytearray()
            async for 块 in 响应.content.iter_chunked(16384):
                原文.extend(块)
                字节数 = len(原文)
                if 字节数 > 2 * 1024 * 1024:
                    raise 番茄小说搜索错误(
                        "response_too_large", stage=阶段, http_status=状态,
                        reason="response_too_large", response_bytes=字节数,
                    )
            if not 原文:
                raise 番茄小说搜索错误.空响应(阶段, 响应)
            try:
                data = json.loads(原文)
            except (ValueError, UnicodeError, RecursionError) as 异常:
                原因 = (
                    "invalid_encoding" if isinstance(异常, UnicodeError) else
                    "json_depth_invalid" if isinstance(异常, RecursionError) else "json_decode"
                )
                raise 番茄小说搜索错误(
                    "invalid_response", stage=阶段, http_status=状态,
                    reason=原因, response_bytes=字节数,
                ) from None
            if not isinstance(data, dict):
                raise 番茄小说搜索错误(
                    "invalid_response", stage=阶段, http_status=状态,
                    reason="root_type", response_bytes=字节数,
                )
            if 响应诊断 is not None:
                响应诊断["response_bytes"] = 字节数
            return data
    except asyncio.TimeoutError:
        raise 番茄小说搜索错误(
            "timeout", stage=阶段, http_status=状态, reason="timeout",
            response_bytes=字节数, retryable=阶段 == "search",
        ) from None
    except aiohttp.ClientSSLError:
        raise 番茄小说搜索错误(
            "tls_error", stage=阶段, http_status=状态,
            reason="tls_error", response_bytes=字节数,
        ) from None
    except (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError):
        raise 番茄小说搜索错误(
            "network_error", stage=阶段, http_status=状态, reason="network_error",
            response_bytes=字节数, retryable=阶段 == "search",
        ) from None


async def _取得番茄阅读游客(session: Any, 截止时间: float) -> dict[str, str]:
    循环 = asyncio.get_running_loop()
    for 旧循环 in list(_番茄阅读搜索状态):
        if 旧循环.is_closed():
            _番茄阅读搜索状态.pop(旧循环, None)
    状态 = _番茄阅读搜索状态.setdefault(循环, {
        "lock": asyncio.Lock(), "device": None, "cooldown": 0.0,
    })
    # 兼容同进程重载前只有 search_lock 的旧搜索状态。
    状态.setdefault("lock", asyncio.Lock())
    状态.setdefault("device", None)
    状态.setdefault("cooldown", 0.0)
    # 不启动后台注册任务：等待者取消不影响持锁者，持锁者取消不会迟到发布身份。
    async with asyncio.timeout_at(截止时间):
        async with 状态["lock"]:
            if 状态["device"] is not None:
                return dict(状态["device"])
            if 循环.time() < 状态["cooldown"]:
                raise 番茄小说搜索错误("guest_cooldown", stage="guest_register", reason="guest_cooldown")
            状态["cooldown"] = 循环.time() + 60.0
            正文 = _番茄阅读注册正文()
            原文 = json.dumps(正文, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            随机 = secrets.token_bytes(32)
            摘要 = hashlib.sha512(hashlib.sha512(随机).digest() + _番茄阅读TT盐).digest()
            压缩 = gzip.compress(原文, mtime=0)
            密文 = b"tc\x05\x10\x00\x00" + 随机 + aes_cbc_encrypt(
                hashlib.sha512(压缩).digest() + 压缩, 摘要[:16], 摘要[16:32],
            )
            响应诊断 = {}
            data = await _番茄阅读搜索JSON(
                session, "https://i.snssdk.com/service/2/device_register/?tt_data=a",
                {"User-Agent": "okhttp/4.10.0", "Accept-Encoding": "gzip",
                 "Content-Type": "application/octet-stream; tt-data=a"},
                截止时间, 注册正文=密文, 响应诊断=响应诊断,
            )
            设备 = {}
            for 字段 in ("device_id", "install_id"):
                值 = data.get(字段 + "_str")
                if not isinstance(值, str) or not re.fullmatch(r"[1-9][0-9]{0,24}", 值):
                    raise 番茄小说搜索错误(
                        "invalid_response", stage="guest_register", http_status=200,
                        code=_番茄阅读数字(data.get("code")), reason="guest_identity_invalid",
                        response_bytes=响应诊断.get("response_bytes"),
                    )
                设备[字段] = 值
            for 字段 in ("cdid", "device_model", "device_brand", "os_version", "os_api"):
                设备[字段] = str(正文["header"][字段])
            状态["device"] = dict(设备)
            状态["cooldown"] = 0.0
            return 设备


def _解析番茄阅读搜索页(
    data: Any, 偏移: int, *, 响应字节数: int | None = None,
) -> dict[str, Any]:
    code = None

    def 无效响应(原因: str) -> 番茄小说搜索错误:
        return 番茄小说搜索错误(
            "invalid_response", http_status=200, code=code,
            reason=原因, response_bytes=响应字节数,
        )

    if not isinstance(data, dict):
        raise 无效响应("root_type")
    code = _番茄阅读数字(data.get("code"))
    if code is None:
        raise 无效响应("code_missing" if "code" not in data else "code_type_invalid")
    if code != 0:
        raise 番茄小说搜索错误(
            "search_rejected", http_status=200, code=code, retryable=code == 5000,
            reason="business_code", response_bytes=响应字节数,
        )
    tabs = data.get("search_tabs")
    if not isinstance(tabs, list):
        raise 无效响应("tabs_type")
    # 7.4.1.32 的 SearchTabType：Common=1，Book=3。只取本次请求的综合页。
    当前页 = [
        tab for tab in tabs if isinstance(tab, dict)
        and _番茄阅读数字(tab.get("tab_type")) == 1
    ]
    if not 当前页:
        raise 无效响应("target_tab_missing")
    if len(当前页) != 1:
        raise 无效响应("target_tab_duplicate")
    tab = 当前页[0]
    if not isinstance(tab.get("data"), list):
        raise 无效响应("tab_data_type")
    还有 = tab.get("has_more")
    if type(还有) is not bool:
        raise 无效响应("has_more_type")
    # next_offset 是位置；passback 和 search_id 是当前查询的回传字符串，不做数值运算。
    下一偏移 = _番茄阅读数字(tab.get("next_offset"))
    回传参数 = tab.get("passback", "")
    搜索ID = tab.get("search_id", "")
    if 还有:
        if 下一偏移 is None:
            raise 无效响应("next_offset_type")
        if 下一偏移 <= 偏移:
            raise 无效响应("next_offset_not_advanced")
        if not isinstance(回传参数, str) or len(回传参数) > 8192:
            raise 无效响应("passback_type")
        if not isinstance(搜索ID, str) or len(搜索ID) > 512:
            raise 无效响应("search_id_type")
    if tab["data"] and not any(isinstance(卡片, dict) and 卡片 for 卡片 in tab["data"]):
        raise 无效响应("book_items_invalid")
    # 综合页有多种展示样式，只看明确的逐书数据，不以单一 show_type 排除其余书卡。
    书籍 = []
    无效书目 = False
    for 卡片 in tab["data"]:
        if not isinstance(卡片, dict):
            continue
        明细 = 卡片.get("book_data")
        if 明细 is None:
            continue
        if isinstance(明细, dict):
            明细 = [明细]
        if not isinstance(明细, list):
            无效书目 = True
            continue
        for 项 in 明细:
            if not isinstance(项, dict):
                无效书目 = True
                continue
            if 项.get("post_data"):
                continue
            编号 = 项.get("book_id")
            if type(编号) is int:
                编号 = str(编号)
            if not isinstance(编号, str) or not re.fullmatch(r"[1-9][0-9]{7,31}", 编号):
                无效书目 = True
                continue
            # book_data 是逐书数据；外层可能是作者/系列卡，不能用其泛 ID 覆盖书号。
            书名 = next((
                值.strip() for 值 in (项.get("book_name"), 项.get("title"), 项.get("original_book_name"))
                if isinstance(值, str) and 值.strip()
            ), "")
            if not 书名:
                无效书目 = True
                continue
            书籍.append({"book": {**项, "book_id": 编号, "book_name": 书名}})
    if not 书籍 and 无效书目:
        raise 无效响应("book_items_invalid")
    return {"code": 0, "data": {
        "search_data": 书籍, "has_more": 还有, "next_offset": 下一偏移,
        "passback": 回传参数 if 还有 else "", "search_id": 搜索ID if 还有 else "",
    }}


def _番茄阅读搜索参数(
    设备: dict[str, str], 关键词: str, 偏移: int, 每批: int,
) -> dict[str, str]:
    """构造 App 综合页搜索的完整参数表。

    服务端按完整 query 校验签名：参数缺一项或顺序变动都会返回 HTTP 200 空响应
    （不是报错）。早期版本只发 22 个参数，服务端收紧了要求后全部空响应；
    这里补齐 App 实际发送的 81 个字段。顺序与抓包一致，device_* 取自当前游客。
    """
    参数: dict[str, str] = {
        "query": 关键词, "last_search_page_query": 关键词,
        "bookshelf_search_plan": "4", "live_room_id": "0", "user_is_login": "0",
        "bookstore_tab": "2", "biz_config_ctx_infos": "",
        "clicked_content": "page_search_button", "report_info": "",
        "use_lynx": "false", "tab_type": "1", "last_book_consume_time": "0",
        "product_id": "0", "line_words_num": "0", "tab_name": "store",
        "last_consume_interval": "0", "pad_column_cover": "0",
        "only_feed": "false", "from_rs": "false", "only_large_card": "false",
        "count": str(每批), "search_source": "1", "search_source_id": "clks###",
        "use_correct": "false", "last_search_page_interval": "3642",
        "seed_product_id": "0", "from_half_screen": "false",
        "is_first_enter_search": "false", "device_platform": "android",
        "os": "android", "ssmix": "a", "channel": _番茄阅读渠道,
        "aid": "1967", "app_name": "novelapp",
        "version_code": _番茄阅读版本, "version_name": _番茄阅读版本名,
        "manifest_version_code": _番茄阅读版本,
        "update_version_code": _番茄阅读版本,
        "resolution": "1920*1080", "dpi": "280",
        "device_type": 设备["device_model"], "device_brand": 设备["device_brand"],
        "language": "zh", "os_api": 设备["os_api"], "os_version": 设备["os_version"],
        "ac": "wifi", "normal_session_cnt_in_day": "0", "gender": "2",
        "cold_start_session_cnt_in_day": "0", "host_abi": "arm64-v8a",
        "dragon_device_type": "phone", "sys_mini_window": "0",
        "pv_player": _番茄阅读版本, "app_mini_window": "0",
        "compliance_status": "0", "har_status": "0",
        "cold_start_session_cnt_in_life": "2", "charging": "1",
        "normal_session_cnt_in_life": "4", "is_power_save_mode": "0",
        "app_dark_mode": "1", "screen_brightness": "21", "battery_pct": "87",
        "down_speed": "60000", "sys_dark_mode": "1",
        "need_personal_recommend": "1", "player_so_load": "1",
        "font_scale": "100", "is_android_pad_screen": "1", "network_type": "4",
        "rom_version": "V417IR+release-keys", "current_volume": "100",
        "iid": 设备["install_id"], "device_id": 设备["device_id"],
        "cdid": 设备["cdid"],
        "klink_egdi": _番茄阅读KLINK,
        "client_ab_info": '{"middle_style_from_video":false,'
                          '"result_style_from_video":false}',
        "offset": str(偏移),
    }
    # 会话标识每次注册后随机生成，保持同一游客在一轮搜索内稳定即可。
    参数["normal_session_id"] = 设备.get("session_id") or _番茄阅读UUID() + "#1"
    参数["cold_start_session_id"] = 设备.get("cold_session_id") or _番茄阅读UUID()
    return 参数


async def _番茄阅读搜索一次(
    session: Any, 设备: dict[str, str], 关键词: str, 偏移: int, 每批: int,
    截止时间: float, 回传参数: str, 搜索ID: str,
) -> dict[str, Any]:
    循环 = asyncio.get_running_loop()
    搜索锁 = _番茄阅读搜索状态[循环].setdefault("search_lock", asyncio.Lock())
    参数 = _番茄阅读搜索参数(设备, 关键词, 偏移, 每批)
    if 偏移 and 回传参数:
        参数["passback"] = 回传参数
    if 偏移 and 搜索ID:
        参数["search_id"] = 搜索ID
    url = "https://reading.snssdk.com/reading/bookapi/search/tab/v?" + urllib.parse.urlencode(参数)
    响应诊断 = {}
    # 一个游客同一时刻只发送一页。排队计入调用方截止时间，取锁后才生成请求头。
    async with asyncio.timeout_at(截止时间):
        async with 搜索锁:
            if 循环.time() >= 截止时间:
                raise asyncio.TimeoutError
            data = await _番茄阅读搜索JSON(
                session, url, _番茄阅读搜索请求头(url), 截止时间, 响应诊断=响应诊断,
            )
    return _解析番茄阅读搜索页(data, 偏移, 响应字节数=响应诊断.get("response_bytes"))


# 综合页一次返回 300–600 KB，单次请求约 1.8 秒，几乎全花在传输上。
# 同一关键词在短时间内的重复查询（翻页、连点、多平台聚合重入）没必要重发。
_番茄阅读页缓存秒数 = 90.0
_番茄阅读页缓存上限 = 64
_番茄阅读页缓存: dict[tuple[str, int, int], tuple[float, dict[str, Any]]] = {}


def _页缓存取值(关键词: str, 偏移: int, 每批: int) -> dict[str, Any] | None:
    键 = (关键词, 偏移, 每批)
    项 = _番茄阅读页缓存.get(键)
    if 项 is None:
        return None
    写入时刻, 数据 = 项
    if time.monotonic() - 写入时刻 > _番茄阅读页缓存秒数:
        _番茄阅读页缓存.pop(键, None)
        return None
    return 数据


def _页缓存写入(关键词: str, 偏移: int, 每批: int, 数据: dict[str, Any]) -> None:
    if len(_番茄阅读页缓存) >= _番茄阅读页缓存上限:
        最旧 = sorted(_番茄阅读页缓存.items(), key=lambda kv: kv[1][0])
        for 键, _ in 最旧[: max(1, _番茄阅读页缓存上限 // 4)]:
            _番茄阅读页缓存.pop(键, None)
    _番茄阅读页缓存[(关键词, 偏移, 每批)] = (time.monotonic(), 数据)


def _丢弃番茄阅读游客() -> None:
    """清掉当前循环缓存的游客，下次搜索会重新注册。

    服务端按设备维度限流：被拉黑的 device_id 会持续返回 HTTP 200 空响应。
    缓存不清的话，一次命中就再也搜不出来。设备换了，页缓存也跟着失效。
    """
    try:
        循环 = asyncio.get_running_loop()
    except RuntimeError:
        return
    状态 = _番茄阅读搜索状态.get(循环)
    if 状态:
        状态["device"] = None
        状态["cooldown"] = 0.0
    _番茄阅读页缓存.clear()


async def 异步获取番茄小说搜索页(
    session: Any, 关键词: str, 偏移: int, 每批: int, 截止时间: float,
    *, 回传参数: str = "", 搜索ID: str = "",
) -> dict[str, Any]:
    缓存命中 = _页缓存取值(关键词, 偏移, 每批)
    if 缓存命中 is not None:
        return 缓存命中

    设备 = await _取得番茄阅读游客(session, 截止时间)
    try:
        结果 = await _番茄阅读搜索一次(
            session, 设备, 关键词, 偏移, 每批, 截止时间, 回传参数, 搜索ID,
        )
    except 番茄小说搜索错误 as 异常:
        # 空响应是设备被拉黑的典型表现。换一台游客重试一次；仍失败就照常抛出。
        if 异常.reason != "empty_body":
            raise
        _丢弃番茄阅读游客()
        剩余 = 截止时间 - asyncio.get_running_loop().time()
        if 剩余 <= 0:
            raise
        新设备 = await _取得番茄阅读游客(session, 截止时间)
        结果 = await _番茄阅读搜索一次(
            session, 新设备, 关键词, 偏移, 每批, 截止时间, 回传参数, 搜索ID,
        )
    _页缓存写入(关键词, 偏移, 每批, 结果)
    return 结果


def make_url(path: str, query: Dict[str, str], *, host: str = API_HOST) -> str:
    q = dict(DEFAULT_QUERY)
    q["_rticket"] = str(int(time.time() * 1000))
    q.update(query)
    if not path.startswith("/"):
        path = "/" + path
    return host + path + "?" + urllib.parse.urlencode(q)


def make_app_headers(
    url: str, body_bytes: bytes = b"", sign_mode: str = "auto"
) -> Dict[str, str]:
    """构造番茄畅听 App 接口的纯 Python 签名请求头。"""
    mode = (sign_mode or "auto").lower()
    if mode not in {"auto", "pure3040", "legacy3040"}:
        raise ValueError("签名模式必须为 auto、pure3040 或 legacy3040")
    headers = dict(APP_COMMON_HEADERS)
    if mode == "legacy3040":
        headers.update(build_pure3040_legacy_headers(url, body_bytes))
    else:
        headers.update(build_pure3040_headers(url, body_bytes, khronos=1_783_204_357))
    return headers


def signed_app_json(
    path: str,
    body: Any = None,
    query: Optional[Dict[str, str]] = None,
    *,
    method: str = "POST",
    sign_mode: str = "auto",
    timeout: int = 60,
    host: str = API_HOST,
    unsigned_fallback: bool = True,
) -> Any:
    """Request an App RPC JSON endpoint with pure-Python signing."""
    url = make_url(path, query or {}, host=host)
    method = method.upper()
    body_bytes = b"" if body is None else json_body_bytes(body)
    try:
        return http_json_bytes(
            url,
            method,
            make_app_headers(url, body_bytes, sign_mode),
            body_bytes,
            timeout=timeout,
        )
    except Exception:
        if not unsigned_fallback:
            raise
        # Some business endpoints do not enforce metasec; keep an unsigned fallback.
        h = {
            k: v
            for k, v in APP_COMMON_HEADERS.items()
            if method != "GET" or k.lower() != "content-type"
        }
        if body is None:
            return http_json(url, method, h, None, timeout=timeout)
        return http_json_bytes(url, method, h, body_bytes, timeout=timeout)


async def 异步签名番茄JSON(
    client: Any,
    path: str,
    body: Any = None,
    query: Optional[Dict[str, str]] = None,
    *,
    method: str = "POST",
    sign_mode: str = "auto",
    unsigned_fallback: bool = True,
) -> Dict[str, Any]:
    """使用复用异步会话请求番茄 App RPC，并保留必要的无签名兼容分支。"""
    url = make_url(path, query or {})
    method = method.upper()
    body_bytes = b"" if body is None else json_body_bytes(body)
    try:
        return await 异步番茄JSON请求(
            client,
            url,
            method=method,
            headers=make_app_headers(url, body_bytes, sign_mode),
            content=body_bytes,
            retries=2,
        )
    except Exception:
        if not unsigned_fallback:
            raise
        headers = {
            key: value
            for key, value in APP_COMMON_HEADERS.items()
            if method != "GET" or key.lower() != "content-type"
        }
        return await 异步番茄JSON请求(
            client,
            url,
            method=method,
            headers=headers,
            content=body_bytes,
            retries=2,
        )


def resolve_book_id(value: str) -> str:
    """从 book_id、番茄小说链接、App schema/share 文本中提取 book_id。

    现有正文接口本质只需要 book_id + item_id 列表；不同频道（看书/短篇/
    出版物/故事等）只要仍是书籍详情页或 schema 里的 book_id，都走同一套
    full/mget 下载链。
    """
    text = (value or "").strip()
    if not text:
        raise ValueError("empty book id/url")
    if re.fullmatch(r"\d{8,}", text):
        return text
    # 常见 App/schema/share 参数：book_id=、bookId=、bookid=
    m = re.search(r"(?i)(?:book[_-]?id|bookId)=([0-9]{8,})", text)
    if m:
        return m.group(1)
    # 公开页：https://fanqienovel.com/page/<book_id>
    m = re.search(r"fanqienovel\.com/(?:page|book|reader)/([0-9]{8,})", text)
    if m:
        return m.group(1)
    # 有些分享文本里只暴露 /page/数字 或 aweme schema 内的 page%2F数字
    m = re.search(r"(?:/|%2[fF])(?:page|book|reader)(?:/|%2[fF])([0-9]{8,})", text)
    if m:
        return m.group(1)
    # 分享页中的视频 ID、设备号和日志号也可能是长数字，只接受明确书籍字段/路径。
    raise ValueError(f"无法从输入提取 book_id: {value!r}")


def _u32le(n: int) -> bytes:
    return int(n & 0xFFFFFFFF).to_bytes(4, "little")


def _ror64(value: int, count: int) -> int:
    value &= 0xFFFFFFFFFFFFFFFF
    count &= 63
    return ((value >> count) | (value << (64 - count))) & 0xFFFFFFFFFFFFFFFF


def _helios3040_encrypt_block(hash_table: List[int], block16: bytes) -> bytes:
    data0 = int.from_bytes(block16[:8], "little")
    data1 = int.from_bytes(block16[8:], "little")
    for i in range(0x22):
        data1 = (
            hash_table[i] ^ ((data0 + _ror64(data1, 8)) & 0xFFFFFFFFFFFFFFFF)
        ) & 0xFFFFFFFFFFFFFFFF
        data0 = (data1 ^ _ror64(data0, 61)) & 0xFFFFFFFFFFFFFFFF
    return data0.to_bytes(8, "little") + data1.to_bytes(8, "little")


def x_helios_3040(khronos: int, rand32: Optional[int] = None) -> str:
    """纯 Python 生成 3040 / app 6.5.6.32 的 X-Helios。

    已用 out/medusa_oracle_batch.jsonl 八组样本校验：
      base64(uint32_le(rand) || enc(pkcs7(f"{khronos}-1532254240-3040")))
    """
    if rand32 is None:
        rand32 = secrets.randbits(32)
    rand32 &= 0xFFFFFFFF
    md5 = hashlib.md5(_u32le(rand32) + b"3040").digest()
    hex_table = b"0123456789abcdef"
    keybuf = bytearray(32)
    for i, v in enumerate(md5):
        keybuf[2 * i] = hex_table[v >> 4]
        keybuf[2 * i + 1] = hex_table[v & 15]
    words = [int.from_bytes(keybuf[i : i + 8], "little") for i in range(0, 32, 8)]
    hash_table = [words[0]]
    b0, b8 = words[0], words[1]
    q = words[2:]
    for i in range(0x22):
        x = ((_ror64(b8, 8) + b0) ^ i) & 0xFFFFFFFFFFFFFFFF
        q.append(x)
        x = (x ^ _ror64(b0, 61)) & 0xFFFFFFFFFFFFFFFF
        hash_table.append(x)
        b0 = x
        b8 = q.pop(0)
    raw = f"{int(khronos)}-1532254240-3040".encode("ascii")
    pad = 16 - len(raw) % 16
    raw += bytes([pad]) * pad
    enc = b"".join(
        _helios3040_encrypt_block(hash_table, raw[i : i + 16])
        for i in range(0, len(raw), 16)
    )
    return base64.b64encode(_u32le(rand32) + enc).decode()


def _pure3040_rand31() -> int:
    return secrets.randbelow(0x80000000)


def build_pure3040_656_url(epoch_ms: int) -> str:
    # Use the 6.5.6.32 full/mget query profile that matches the
    # recovered accepted881 Medusa source family. The fully current 891-byte
    # family is body-bound; downloader defaults to this known code=0 profile.
    _ = epoch_ms
    return FULL_MGET_SIGNED_URL


def build_pure3040_headers(
    url: str, body_bytes: bytes, *, khronos: int | None = None
) -> Dict[str, str]:
    """纯 Python 生成 3040 full/mget metasec 头。

    使用本项目内的 stage336 -> stage33f -> stage34a/control32(3892) 管线；
    不再调用外部项目、App、adb、frida 或 so。
    """
    # 6.5.6.32 / aid=3040 的 accepted881 profile。实测 top_rand 只进入
    # X-Helios；X-Medusa 由 recovered source336 family 在 Python 内生成。
    if khronos is None:
        khronos = int(time.time())
    top_rand = _pure3040_rand31()
    # Server-accepted 6.5.6.32 / full/mget 881-byte Medusa profile.  These
    # values are not copied headers: X-Medusa is assembled in pure Python from
    # the recovered source336 family for the paired URL/khronos profile.
    ladon_raw = bytes.fromhex("d2da60f1")
    return {
        "X-Khronos": str(khronos),
        # App full/mget sends an empty X-SS-STUB for this request family.
        "X-SS-STUB": "",
        "X-Argus": x_argus(khronos),
        # 当前 App 返回的 X-Ladon 是 4 字节短串；同一 raw 值也进入
        # source336.metrics.fl 最后一项。这里先保持 Medusa 内外一致。
        "X-Ladon": base64.b64encode(ladon_raw).decode(),
        "X-Helios": x_helios_3040(khronos, top_rand),
        "X-Medusa": x_medusa_3040_full_mget_accepted881(
            url,
            khronos=khronos,
            ladon_raw=ladon_raw,
        ),
    }


def build_pure3040_legacy_headers(url: str, body_bytes: bytes) -> Dict[str, str]:
    """旧 6.4.4.32 code=0 profile：保留为可用基线/自动兜底。"""
    return {
        "X-Khronos": str(LEGACY_CODE0_3040_KHRONOS),
        "X-Argus": x_argus(LEGACY_CODE0_3040_KHRONOS),
        "X-Helios": x_helios_3040(LEGACY_CODE0_3040_KHRONOS, 0x64C6140C),
        "X-Medusa": x_medusa_3040_full_mget_legacy_code0(),
    }


def full_mget_request_options(
    body_bytes: bytes, sign_mode: str = "auto"
) -> List[Tuple[str, Dict[str, str], str]]:
    """按签名模式生成正文接口请求候选项。"""
    mode = (sign_mode or "auto").lower()
    if mode not in {"auto", "pure3040", "legacy3040"}:
        raise ValueError("签名模式必须为 auto、pure3040 或 legacy3040")

    options: List[Tuple[str, Dict[str, str], str]] = []
    if mode in {"auto", "pure3040"}:
        url = build_pure3040_656_url(int(time.time() * 1000))
        headers = {
            **APP_COMMON_HEADERS,
            **build_pure3040_headers(url, body_bytes, khronos=1_783_204_357),
        }
        options.append(("畅听3040", headers, url))
    if mode in {"auto", "legacy3040"}:
        url = CAPTURED_CODE0_SIGNED_URL
        headers = {
            **APP_COMMON_HEADERS,
            **build_pure3040_legacy_headers(url, body_bytes),
        }
        options.append(("畅听旧签名", headers, url))
    return options


def 创建番茄正文HTTP客户端(并发数: int) -> Any:
    """创建支持 HTTP/2 多路复用的正文会话。"""
    if httpx is None:
        raise RuntimeError("番茄小说缺少 httpx 依赖")
    并发数 = max(1, int(并发数 or 1))
    return httpx.AsyncClient(
        http2=FULL_MGET_TRANSPORT != "http1",
        follow_redirects=True,
        limits=httpx.Limits(
            max_connections=并发数,
            max_keepalive_connections=并发数,
            keepalive_expiry=30.0,
        ),
        timeout=httpx.Timeout(60.0, connect=15.0),
    )


async def 异步番茄JSON请求(
    client: Any,
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    content: bytes = b"",
    retries: int = 2,
) -> Dict[str, Any]:
    """在复用会话中请求并解析 JSON，网络重试不占用解密线程。"""
    latest_error: BaseException | None = None
    for attempt in range(1, max(1, retries) + 1):
        try:
            response = await client.request(
                method,
                url,
                headers=headers,
                content=content if content else None,
            )
            response.raise_for_status()
            data = response.json()
            return data if isinstance(data, dict) else {}
        except Exception as exc:
            latest_error = exc
            if attempt < max(1, retries):
                await asyncio.sleep(0.2 * attempt)
    raise RuntimeError("番茄小说正文请求失败") from latest_error


async def 异步full_mget(
    client: Any,
    book_id: str,
    item_ids: List[str],
    sign_mode: str = "auto",
) -> Tuple[Dict[str, Any], int]:
    """使用 HTTP/2 异步会话拉取一批畅听正文。"""
    client_x, request_key = await _平台同步调用(make_encrypt_context)
    request_body = {
        "item_ids": [str(item_id) for item_id in item_ids],
        "book_id": NOVELFM_REQUEST_BOOK_ID,
        "key": request_key,
        "need_stt": False,
        "scene": 3,
        "tone_id": 91,
    }
    body_bytes = json_body_bytes(request_body)
    last_response: Dict[str, Any] = {}
    request_options = await _平台同步调用(
        full_mget_request_options,
        body_bytes,
        sign_mode,
    )
    for index, (mode, headers, url) in enumerate(request_options):
        data = await 异步番茄JSON请求(
            client,
            url,
            method="POST",
            headers=headers,
            content=body_bytes,
            retries=2,
        )
        last_response = data if isinstance(data, dict) else {}
        if (
            last_response.get("code") == 6000
            and index < len(request_options) - 1
            and mode not in {"fixed", "pure3040-legacy"}
        ):
            logger.debug("番茄小说正文签名已失效，继续尝试下一个内置签名")
            continue
        return last_response, client_x
    return last_response, client_x


def html_to_text(doc: str) -> str:
    doc = re.sub(r"(?is)<(script|style).*?>.*?</\1>", "", doc)
    paras = re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", doc)
    if paras:
        lines = []
        for p in paras:
            p = re.sub(r"(?is)<br\s*/?>", "\n", p)
            p = re.sub(r"(?is)<[^>]+>", "", p)
            p = html.unescape(p).strip()
            if p:
                lines.append(p)
        return "\n\n".join(lines).strip() + "\n"
    text = re.sub(r"(?is)<br\s*/?>", "\n", doc)
    text = re.sub(r"(?is)</p\s*>", "\n\n", text)
    text = re.sub(r"(?is)<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(text)).strip() + "\n"


def batches(xs: List[str], n: int):
    for i in range(0, len(xs), n):
        yield xs[i : i + n]


def book_detail(book_id: str) -> Dict[str, Any]:
    data = http_json(
        make_url("/novelfm/bookapi/detail/v1/", {"book_id": book_id}),
        headers={"User-Agent": DEFAULT_UA, "Accept-Encoding": "gzip"},
    )
    return data.get("data") or {}


async def 异步获取番茄书籍详情(client: Any, book_id: str) -> Dict[str, Any]:
    url = make_url("/novelfm/bookapi/detail/v1/", {"book_id": str(book_id)})
    latest_error: BaseException | None = None
    for attempt in range(1, 4):
        try:
            data = await 异步番茄JSON请求(
                client,
                url,
                headers={"User-Agent": DEFAULT_UA, "Accept-Encoding": "gzip"},
                retries=1,
            )
            detail = data.get("data") if isinstance(data, dict) else None
            code = data.get("code") if isinstance(data, dict) else None
            if (
                code in (None, 0, "0")
                and isinstance(detail, dict)
                and (detail.get("book_name") or detail.get("title"))
            ):
                if detail.get("author") or detail.get("author_name"):
                    return detail
            latest_error = RuntimeError(f"详情业务响应无效：code={code}")
        except Exception as exc:
            latest_error = exc
        if attempt < 3:
            await asyncio.sleep(0.2 * attempt)
    raise RuntimeError("番茄小说详情请求失败") from latest_error


def 标准化番茄书籍比对文本(值: Any) -> str:
    文本 = unicodedata.normalize("NFKC", html.unescape(str(值 or ""))).strip().casefold()
    return re.sub(
        r"[\s\-_/\\|·•【】\[\]（）()《》<>\"'“”‘’：:，,。.!！?？~～]+", "", 文本
    )


def 提取番茄搜索书籍行(行: Any) -> list[Dict[str, Any]]:
    if not isinstance(行, dict):
        return []
    书籍列表 = 行.get("books")
    if isinstance(书籍列表, list):
        return [书籍 for 书籍 in 书籍列表 if isinstance(书籍, dict)]
    for 字段 in ("book", "book_info"):
        书籍 = 行.get(字段)
        if isinstance(书籍, dict):
            return [书籍]
    return [行]


_番茄畅听搜索路径 = "/novelfm/bookmall/search/page/v1/"


class 番茄畅听搜索错误(RuntimeError):
    """畅听单次搜索的受控诊断，不借用阅读 App 的业务码含义。"""

    空响应诊断 = ""

    def __init__(
        self, category: str, *, http_status: int = 0, code: int | None = None,
        retryable: bool = False, reason: str = "unknown",
        response_bytes: int | None = None, attempts: int = 1,
    ):
        super().__init__(category)
        self.category = category
        self.stage = "search"
        self.http_status = http_status
        self.code = code
        self.retryable = retryable
        self.reason = reason if reason in {
            "empty_body", "json_decode", "invalid_encoding", "root_type",
            "json_depth_invalid", "code_missing", "code_type_invalid", "business_code",
            "data_type", "search_data_type", "search_id_type", "has_more_type", "next_offset_type",
            "next_offset_not_advanced", "book_items_invalid", "response_too_large",
            "http_error", "timeout", "tls_error", "network_error", "deadline_exceeded",
        } else "unknown"
        self.response_bytes = (
            response_bytes if type(response_bytes) is int and response_bytes >= 0 else None
        )
        self.attempts = attempts


def _解析番茄畅听搜索页(
    响应: Any, 偏移: int, *, 响应字节数: int | None = None,
) -> dict[str, Any]:
    """畅听分页位于 data；只展开逐书资料，不把分类/作者卡 ID 当书号。"""
    code = None

    def 无效响应(原因: str) -> 番茄畅听搜索错误:
        return 番茄畅听搜索错误(
            "invalid_response", http_status=200, code=code,
            reason=原因, response_bytes=响应字节数,
        )

    if not isinstance(响应, dict):
        raise 无效响应("root_type")
    code = _番茄阅读数字(响应.get("code"))
    if code is None:
        raise 无效响应("code_missing" if "code" not in 响应 else "code_type_invalid")
    if code != 0:
        raise 番茄畅听搜索错误(
            "search_rejected", http_status=200, code=code,
            reason="business_code", response_bytes=响应字节数,
        )
    数据 = 响应.get("data")
    if not isinstance(数据, dict):
        raise 无效响应("data_type")
    行列表 = 数据.get("search_data")
    if not isinstance(行列表, list):
        raise 无效响应("search_data_type")
    搜索ID = 数据.get("search_id")
    if 搜索ID is not None and not isinstance(搜索ID, str):
        raise 无效响应("search_id_type")
    还有 = 数据.get("has_more")
    下一偏移 = _番茄阅读数字(数据.get("next_offset"))
    if type(还有) is not bool:
        raise 无效响应("has_more_type")
    if 还有 and 下一偏移 is None:
        raise 无效响应("next_offset_type")
    if 还有 and 下一偏移 <= 偏移:
        raise 无效响应("next_offset_not_advanced")
    书籍 = []
    无效书目 = False
    for 行 in 行列表:
        if not isinstance(行, dict) or not 行:
            无效书目 = True
            continue
        if "books" in 行:
            明细 = 行["books"]
        elif "book" in 行 or "book_info" in 行:
            明细 = [行.get("book") or 行.get("book_info")]
        elif "book_name" in 行 or "title" in 行:
            明细 = [行]
        elif isinstance(行.get("cell_slices"), list) or isinstance(行.get("query_list"), list):
            # 已观察的作者/分类、音乐与搜索词推荐卡没有逐书 books 资料。
            continue
        else:
            无效书目 = True
            continue
        if not isinstance(明细, list) or not 明细:
            无效书目 = True
            continue
        for 项 in 明细:
            if not isinstance(项, dict):
                无效书目 = True
                continue
            编号 = 项.get("book_id")
            if type(编号) is int:
                编号 = str(编号)
            标题 = 项.get("book_name") or 项.get("title")
            if (
                not isinstance(编号, str) or not re.fullmatch(r"[1-9][0-9]{7,31}", 编号)
                or not isinstance(标题, str) or not 标题.strip()
            ):
                无效书目 = True
                continue
            书籍.append({"book": {**项, "book_id": 编号}})
    if not 书籍 and 无效书目:
        raise 无效响应("book_items_invalid")
    return {"code": 0, "data": {
        "search_data": 书籍, "has_more": 还有, "next_offset": 下一偏移,
        "search_id": 搜索ID,
    }}


async def 搜索番茄畅听小说(
    session: Any, 关键词: str, *, 偏移: int = 0, 每批: int = 30,
    截止时间: float | None = None, 搜索ID: str = "",
) -> dict[str, Any]:
    """沿用 v6.1.520 的畅听公开 GET 入口，分页共用绝对截止时间。"""
    循环 = asyncio.get_running_loop()
    截止 = min(循环.time() + 10.0, 截止时间) if 截止时间 is not None else 循环.time() + 10.0
    参数 = {
        "query": 关键词, "offset": 偏移, "limit": 每批,
        "aid": 3040, "app_name": "novel_fm", "version_code": 656, "version_name": "6.5.6.32",
    }
    if 偏移 and 搜索ID:
        参数["search_id"] = 搜索ID
    url = API_HOST + _番茄畅听搜索路径 + "?" + urllib.parse.urlencode(参数)
    for 尝试 in range(1, 4):
        现在 = 循环.time()
        剩余 = 截止 - 现在
        if 剩余 <= 0:
            raise 番茄畅听搜索错误(
                "search_timeout", reason="deadline_exceeded", attempts=尝试 - 1,
            )
        等待 = 0.2 * 尝试
        响应头截止 = 截止
        # 扣除退避后能给两次请求各留至少 1.5 秒时，才拆分等待响应头的时间。
        if 尝试 < 3 and 剩余 - 等待 >= 3.0:
            响应头截止 = 现在 + (剩余 - 等待) / 2
        诊断 = {}
        try:
            try:
                响应 = await _番茄阅读搜索JSON(
                    session, url, {"Accept": "application/json"}, 截止,
                    响应诊断=诊断, 响应头截止=响应头截止,
                )
            except 番茄小说搜索错误 as 异常:
                错误 = 番茄畅听搜索错误(
                    异常.category, http_status=异常.http_status, code=异常.code,
                    retryable=异常.retryable, reason=异常.reason,
                    response_bytes=异常.response_bytes, attempts=尝试,
                )
                错误.空响应诊断 = 异常.空响应诊断
                raise 错误 from None
            return _解析番茄畅听搜索页(
                响应, 偏移, 响应字节数=诊断.get("response_bytes"),
            )
        except 番茄畅听搜索错误 as 异常:
            异常.attempts = 尝试
            if not 异常.retryable or 尝试 >= 3:
                raise
            if 截止 - 循环.time() < 等待 + 1.0:
                raise
            await asyncio.sleep(等待)
    raise 番茄畅听搜索错误("search_timeout", reason="deadline_exceeded", attempts=3)


_番茄字数搜索路径 = _番茄畅听搜索路径
_番茄字数补查候选上限 = 3


def _番茄详情字数(详情: Dict[str, Any]) -> int:
    return 提取有效番茄字数(
        详情.get("word_number"), 详情.get("word_count"), 详情.get("words"),
    )


def _番茄作者署名(详情: Dict[str, Any]) -> str:
    return html.unescape(str(详情.get("author") or 详情.get("author_name") or "")).strip()


def _番茄书籍身份(详情: Dict[str, Any]) -> tuple[str, str]:
    作者 = re.sub(r"\s+著$", "", _番茄作者署名(详情))
    return (
        标准化番茄书籍比对文本(详情.get("book_name") or 详情.get("title")),
        标准化番茄书籍比对文本(作者),
    )


def _番茄有效书籍编号(值: Any, 当前编号: str = "") -> str:
    编号 = str(值 or "").strip()
    return 编号 if re.fullmatch(r"[0-9]{8,32}", 编号) and 编号 != 当前编号 else ""


def _番茄有效创作状态(详情: Dict[str, Any]) -> bool:
    return str(详情.get("creation_status")) in {"0", "1", "3"}


def _番茄展示元数据已完整(详情: Dict[str, Any]) -> bool:
    return _番茄详情字数(详情) > 0 and (
        _番茄有效创作状态(详情) or 提取番茄末章状态标签(详情) != "未知"
    )


def _番茄关联资料为文字书(资料: Any) -> bool:
    if not isinstance(资料, dict):
        return False
    类型 = str(资料.get("genre_type") if 资料.get("genre_type") is not None else "").strip()
    return 类型 == "0" or (not 类型 and str(资料.get("is_ebook")) == "1")


def 是否番茄非文字作品(书籍编号: str, 资料: Any) -> bool:
    """只识别已核实的 901 非电子书。普通畅听副本也可能标为零字数。"""
    return (
        isinstance(资料, dict)
        and bool(书籍编号)
        and _番茄有效书籍编号(资料.get("book_id")) == 书籍编号
        and _番茄阅读数字(资料.get("genre_type")) == 901
        and _番茄阅读数字(资料.get("genre")) == 901
        and _番茄阅读数字(资料.get("is_ebook")) == 0
        and _番茄阅读数字(资料.get("word_number")) == 0
        and not _番茄详情字数(资料)
    )


def _番茄目录展示资料(
    书籍编号: str, 详情: Dict[str, Any], 响应: Any
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    if not isinstance(响应, dict) or str(响应.get("code")) != "0":
        return {}, {}
    数据 = 响应.get("data")
    自身 = 数据.get("book_info") if isinstance(数据, dict) else None
    if not isinstance(自身, dict) or str(自身.get("book_id") or "").strip() != 书籍编号:
        return {}, {}
    原编号 = str(详情.get("book_id") or "").strip()
    if 原编号 and 原编号 != 书籍编号:
        return {}, {}
    原身份, 新身份 = _番茄书籍身份(详情), _番茄书籍身份(自身)
    if any(原 and 原 not in {"未知", "unknown"} and 原 != 新 for 原, 新 in zip(原身份, 新身份)):
        return {}, {}
    额外 = 数据.get("page_extra_info")
    return 自身, 额外 if isinstance(额外, dict) else {}


def 番茄目录为非文字作品(书籍编号: str, 响应: Any) -> bool:
    自身, _ = _番茄目录展示资料(书籍编号, {}, 响应)
    return 是否番茄非文字作品(书籍编号, 自身)


def _番茄目录缺少展示资料(响应: Any, 书籍编号: str) -> bool:
    数据 = 响应.get("data") if isinstance(响应, dict) else None
    return (
        isinstance(响应, dict) and str(响应.get("code")) == "0"
        and isinstance(数据, dict) and not 数据.get("book_info")
        and _番茄目录展示章数(响应, 书籍编号) > 0
    )


def _合并番茄自身展示元数据(详情: Dict[str, Any], 自身: Dict[str, Any]) -> Dict[str, Any]:
    结果 = dict(详情)
    for 字段 in (
        "book_id", "book_name", "title", "author", "author_name", "creation_status",
        "genre_type", "genre", "type", "is_ebook", "is_real_person", "have_stt",
        "chapter_number", "serial_count", "last_chapter_title",
    ):
        if 结果.get(字段) in (None, "") and 自身.get(字段) not in (None, ""):
            结果[字段] = 自身[字段]
    if not _番茄有效创作状态(结果) and _番茄有效创作状态(自身):
        结果["creation_status"] = 自身["creation_status"]
    if not _番茄详情字数(结果) and _番茄详情字数(自身):
        结果["word_number"] = _番茄详情字数(自身)
    elif 结果.get("word_number") in (None, "") and _番茄阅读数字(自身.get("word_number")) == 0:
        # 详情缺失时保留同书目录明确给出的零值，不能把缺失字数当成零。
        结果["word_number"] = 0
    if 提取番茄末章状态标签(结果) == "未知" and 提取番茄末章状态标签(自身) != "未知":
        结果["last_chapter_title"] = 自身["last_chapter_title"]
    return 结果


def _番茄关联小说资料(
    书籍编号: str, 详情: Dict[str, Any], 自身: Dict[str, Any], 额外: Dict[str, Any]
) -> tuple[str, Dict[str, Any]]:
    if str(详情.get("book_id") or 书籍编号).strip() != 书籍编号:
        return "", {}
    映射 = 自身.get("related_ids_map") or 详情.get("related_ids_map")
    文字书号 = 映射.get("tts") if isinstance(映射, dict) else None
    嵌套列表 = [自身.get("related_novel_info"), 详情.get("related_novel_info")]
    候选 = [
        额外.get("related_novel_book_id"), 自身.get("related_novel_bookid"),
        文字书号[0] if isinstance(文字书号, list) and 文字书号 else None,
        详情.get("related_novel_bookid"),
        *(资料.get("book_id") for 资料 in 嵌套列表 if isinstance(资料, dict)),
    ]
    关联编号 = next((编号 for 值 in 候选 if (编号 := _番茄有效书籍编号(值, 书籍编号))), "")
    if not 关联编号:
        return "", {}
    嵌套 = next((资料 for 资料 in 嵌套列表 if isinstance(资料, dict)
                 and str(资料.get("book_id") or "").strip() == 关联编号), {})
    return 关联编号, 嵌套


def _番茄目录展示章数(响应: Any, 书籍编号: str) -> int:
    项目 = 解析番茄目录项目(响应, 书籍编号)
    数据 = 响应.get("data") if isinstance(响应, dict) else None
    原目录 = 数据.get("item_list") if isinstance(数据, dict) else None
    if isinstance(原目录, list):
        项目 = unique_item_ids([
            *项目, *(项.get("item_id") if isinstance(项, dict) else 项 for 项 in 原目录)
        ], 书籍编号)
    return len(项目)


def _番茄关联资料可核验(资料: Any) -> bool:
    if not isinstance(资料, dict):
        return False
    return (
        _番茄关联资料为文字书(资料) and _番茄详情字数(资料) > 0
        and _番茄详情章节数(资料) > 0
        and all(值 and 值 not in {"未知", "unknown"} for 值 in _番茄书籍身份(资料))
    )


def _合并番茄关联版本展示元数据(
    详情: Dict[str, Any], 关联编号: str, 关联资料: Any, 目录章数: int
) -> Dict[str, Any]:
    结果 = dict(详情)
    if not isinstance(关联资料, dict) or str(关联资料.get("book_id") or "").strip() != 关联编号:
        return 结果
    身份 = _番茄书籍身份(结果)
    if (not _番茄关联资料为文字书(关联资料)
            or not all(值 and 值 not in {"未知", "unknown"} for 值 in 身份)
            or _番茄书籍身份(关联资料) != 身份
            or 目录章数 <= 0 or _番茄详情章节数(关联资料) != 目录章数):
        return 结果
    if (not _番茄有效创作状态(结果) and _番茄有效创作状态(关联资料)
            and 提取番茄末章状态标签(结果) == "未知"):
        结果["creation_status"] = 关联资料["creation_status"]
    字数 = _番茄详情字数(关联资料)
    if 字数 > 0 and not _番茄详情字数(结果):
        结果["word_number"] = 字数
    return 结果


def 补全番茄书籍展示元数据(
    book_id: str, 详情: Dict[str, Any], 目录响应: Any = None
) -> Dict[str, Any]:
    """复用官方目录补齐当前书；关联资料须核对同署名、同标题及有效章数。"""
    书籍编号 = str(book_id or "").strip()
    结果 = dict(详情) if isinstance(详情, dict) else {}
    结果["_番茄展示补查完成"] = False
    if _番茄展示元数据已完整(结果) or 是否番茄非文字作品(书籍编号, 结果):
        结果["_番茄展示补查完成"] = True
        return 结果
    if not _番茄有效书籍编号(书籍编号):
        return 结果
    if 目录响应 is None:
        目录响应 = {}
        try:
            resolve_directory(书籍编号, 目录响应容器=目录响应)
        except Exception as 异常:
            logger.debug("番茄展示目录补全失败：错误类型=%s", type(异常).__name__)
    目录章数 = _番茄目录展示章数(目录响应, 书籍编号)
    自身, 额外 = _番茄目录展示资料(书籍编号, 结果, 目录响应)
    if _番茄目录缺少展示资料(目录响应, 书籍编号):
        try:
            _, 展示响应 = app_directory_items(书籍编号, version=1)
            自身, 额外 = _番茄目录展示资料(书籍编号, 结果, 展示响应)
        except Exception as 异常:
            logger.debug("番茄目录展示资料兼容读取失败：错误类型=%s", type(异常).__name__)
    结果 = _合并番茄自身展示元数据(结果, 自身)
    if not 自身 or 是否番茄非文字作品(书籍编号, 结果):
        return 结果
    关联编号, 关联资料 = _番茄关联小说资料(书籍编号, 结果, 自身, 额外)
    if 关联编号 and not _番茄展示元数据已完整(结果):
        if not _番茄关联资料可核验(关联资料):
            try:
                关联资料 = book_detail(关联编号)
            except Exception as 异常:
                logger.debug("番茄关联小说资料补全失败：错误类型=%s", type(异常).__name__)
                return 结果
        if (not isinstance(关联资料, dict)
                or str(关联资料.get("book_id") or "").strip() != 关联编号
                or not all(_番茄书籍身份(关联资料))):
            return 结果
        结果 = _合并番茄关联版本展示元数据(结果, 关联编号, 关联资料, 目录章数)
    结果["_番茄展示补查完成"] = True
    return 结果


async def 异步补全番茄书籍展示元数据(
    client: Any, book_id: str, 详情: Dict[str, Any], 目录响应: Any = None
) -> Dict[str, Any]:
    """目录和关联详情共用八秒预算，取消保持向上传递。"""
    书籍编号 = str(book_id or "").strip()
    结果 = dict(详情) if isinstance(详情, dict) else {}
    结果["_番茄展示补查完成"] = False
    if _番茄展示元数据已完整(结果) or 是否番茄非文字作品(书籍编号, 结果):
        结果["_番茄展示补查完成"] = True
        return 结果
    if not _番茄有效书籍编号(书籍编号):
        return 结果

    async def 补全() -> Dict[str, Any]:
        nonlocal 结果
        响应 = 目录响应
        if 响应 is None:
            响应 = {}
            try:
                await 异步解析番茄目录(client, 书籍编号, 目录响应容器=响应)
            except Exception as 异常:
                logger.debug("番茄展示目录补全失败：错误类型=%s", type(异常).__name__)
        目录章数 = _番茄目录展示章数(响应, 书籍编号)
        自身, 额外 = _番茄目录展示资料(书籍编号, 结果, 响应)
        if _番茄目录缺少展示资料(响应, 书籍编号):
            try:
                _, 展示响应 = await 异步获取番茄目录项目(client, 书籍编号, version=1)
                自身, 额外 = _番茄目录展示资料(书籍编号, 结果, 展示响应)
            except Exception as 异常:
                logger.debug("番茄目录展示资料兼容读取失败：错误类型=%s", type(异常).__name__)
        结果 = _合并番茄自身展示元数据(结果, 自身)
        if not 自身 or 是否番茄非文字作品(书籍编号, 结果):
            return 结果
        关联编号, 关联资料 = _番茄关联小说资料(书籍编号, 结果, 自身, 额外)
        if 关联编号 and not _番茄展示元数据已完整(结果):
            if not _番茄关联资料可核验(关联资料):
                关联资料 = await 异步获取番茄书籍详情(client, 关联编号)
            if (not isinstance(关联资料, dict)
                    or str(关联资料.get("book_id") or "").strip() != 关联编号
                    or not all(_番茄书籍身份(关联资料))):
                return 结果
            结果 = _合并番茄关联版本展示元数据(结果, 关联编号, 关联资料, 目录章数)
        结果["_番茄展示补查完成"] = True
        return 结果

    try:
        return await asyncio.wait_for(补全(), timeout=8.0)
    except Exception as 异常:
        logger.debug("番茄展示元数据补全失败：错误类型=%s", type(异常).__name__)
        return 结果


def _番茄字数查询词(详情: Dict[str, Any]) -> tuple[str, ...]:
    标题 = str(详情.get("book_name") or 详情.get("title") or "").strip()
    规范标题, 作者 = _番茄书籍身份(详情)
    if not 规范标题 or 作者 in {"", "未知", "unknown"} or _番茄详情字数(详情):
        return ()
    return tuple(dict.fromkeys((规范标题, 标题)))


def _番茄详情章节数(详情: Dict[str, Any]) -> int:
    return 提取有效番茄字数(详情.get("chapter_number"), 详情.get("serial_count"))


def _番茄字数候选(响应: Any, 身份: tuple[str, str], 书籍编号: str) -> list[tuple[str, int, int]]:
    if not isinstance(响应, dict) or str(响应.get("code")) != "0":
        return []
    数据 = 响应.get("data")
    行列表 = 数据.get("search_data") if isinstance(数据, dict) else None
    if not isinstance(行列表, list):
        return []
    候选 = {}
    for 行 in 行列表:
        for 书籍 in 提取番茄搜索书籍行(行):
            编号 = str(书籍.get("book_id") or 书籍.get("id") or "").strip()
            if re.fullmatch(r"[0-9]{8,32}", 编号) and _番茄书籍身份(书籍) == 身份:
                # 只有明确指向当前书号的 App 搜索字段可以直接补齐当前详情。
                同号字数 = _番茄详情字数(书籍) if str(书籍.get("book_id")) == str(书籍编号) else 0
                候选.setdefault(编号, (_番茄详情章节数(书籍), 同号字数))
    return [
        (编号, *候选[编号])
        for 编号 in sorted(候选, key=lambda 编号: 编号 != str(书籍编号))
    ]


def _核验番茄字数详情(详情: Any, 身份: tuple[str, str], 书籍编号: str) -> int:
    if not isinstance(详情, dict) or _番茄书籍身份(详情) != 身份:
        return 0
    返回编号 = str(详情.get("book_id") or "").strip()
    if 返回编号 and 返回编号 != 书籍编号:
        return 0
    return _番茄详情字数(详情)


def _番茄字数目录指纹(标题列表: Iterable[str]) -> tuple[str, ...]:
    """统一畅听合并标题与阅读分卷目录，保留分组和正文顺序。"""
    标题列表 = [unicodedata.normalize("NFKC", 标题).strip() for 标题 in 标题列表]
    畅听条目 = [
        re.fullmatch(
            r"([^-]+)-([0-9]{2})-(第[0-9一二三四五六七八九十百千零〇]+卷\s+[^-]+|附录)-(.+)",
            标题,
        )
        for 标题 in 标题列表
    ]
    if 畅听条目 and all(畅听条目):
        前缀 = 畅听条目[0].group(1)
        if all(项.group(1) == 前缀 and int(项.group(2)) == 序号 for 序号, 项 in enumerate(畅听条目, 1)):
            展开标题 = []
            当前分组 = ""
            分段标题 = ""
            下一段 = 1
            for 项 in 畅听条目:
                分组, 章节 = 项.group(3, 4)
                if 分组 != 当前分组:
                    展开标题.append(分组)
                    当前分组 = 分组
                    分段标题 = ""
                    下一段 = 1
                分段 = re.fullmatch(r"(.+?)([0-9]{2})", 章节) if 分组 == "附录" else None
                if 分段 and 分段.group(1) == 分段标题 and int(分段.group(2)) == 下一段:
                    下一段 += 1
                    if 下一段 == 3:
                        展开标题[-1] = 分段标题
                    continue
                分段标题 = 分段.group(1) if 分段 and 分段.group(2) == "01" else ""
                下一段 = 2 if 分段标题 else 1
                展开标题.append(章节)
            标题列表 = 展开标题
    指纹 = []
    for 标题 in 标题列表:
        文本 = 标准化番茄书籍比对文本(标题)
        if not 文本 or 文本 == "第0章":
            return ()
        if 文本 in {"书封页", "封面", "版权", "版权信息", "版权信息页", "版权页", "扉页", "目录"}:
            continue
        指纹.append(文本)
    # 默认生成的“第N章”不能作为证明同一版本的依据。
    if len({标题 for 标题 in 指纹 if not re.fullmatch(r"第[0-9一二三四五六七八九十百千零〇]+章", 标题)}) < 3:
        return ()
    return tuple(指纹)


def _番茄字数详情已确认(
    详情: Dict[str, Any], 搜索章数: int, 目标章数: int, 目标署名: str,
) -> bool:
    详情章数 = _番茄详情章节数(详情)
    return (
        标准化番茄书籍比对文本(_番茄作者署名(详情)) == 标准化番茄书籍比对文本(目标署名)
        and 目标章数 > 0 and 详情章数 > 0
        and abs(详情章数 - 目标章数) <= 1
        and (not 搜索章数 or abs(搜索章数 - 详情章数) <= 1)
    )


def 获取番茄同书精确字数(
    书籍编号: str,
    详情: Dict[str, Any],
    章节数: int = 0,
    目录标题: Iterable[str] = (),
) -> int:
    """在番茄 App 搜索和详情中查找可核验的精确总字数。"""
    身份 = _番茄书籍身份(详情)
    指纹 = _番茄字数目录指纹(目录标题)
    已查编号: set[str] = set()
    核验字数: set[int] = set()
    for 查询词 in _番茄字数查询词(详情):
        if len(已查编号) >= _番茄字数补查候选上限:
            break
        try:
            响应 = signed_app_json(
                _番茄字数搜索路径,
                query={"query": 查询词, "offset": "0", "limit": "20"},
                method="GET", timeout=12,
            )
        except Exception as 异常:
            logger.debug("番茄字数搜索失败：错误类型=%s", type(异常).__name__)
            continue
        for 编号, 搜索章数, 同号字数 in _番茄字数候选(响应, 身份, 书籍编号):
            if 同号字数:
                return 同号字数
            if 编号 in 已查编号:
                continue
            if len(已查编号) >= _番茄字数补查候选上限:
                break
            已查编号.add(编号)
            try:
                候选详情 = book_detail(编号)
                字数 = _核验番茄字数详情(候选详情, 身份, 编号)
                if not 字数:
                    continue
                if 编号 == str(书籍编号):
                    return 字数
                if not _番茄字数详情已确认(候选详情, 搜索章数, 章节数, _番茄作者署名(详情)):
                    if not 指纹:
                        continue
                    项目 = resolve_directory(编号)
                    元数据 = 读取番茄目录元数据(编号, 项目)
                    标题 = (获取番茄目录标题(元数据.get(章节编号) or {}, 0) for 章节编号 in 项目)
                    if _番茄字数目录指纹(标题) != 指纹:
                        continue
                核验字数.add(字数)
            except Exception as 异常:
                logger.debug("番茄字数候选核验失败：错误类型=%s", type(异常).__name__)
        if 核验字数:
            break
    return next(iter(核验字数)) if len(核验字数) == 1 else 0


async def 异步获取番茄同书精确字数(
    client: Any,
    书籍编号: str,
    详情: Dict[str, Any],
    章节数: int = 0,
    目录标题: Iterable[str] = (),
) -> int:
    身份 = _番茄书籍身份(详情)
    指纹 = _番茄字数目录指纹(目录标题)
    已查编号: set[str] = set()
    核验字数: set[int] = set()
    循环 = asyncio.get_running_loop()
    截止时间 = 循环.time() + 40

    async def 限时请求(请求):
        return await asyncio.wait_for(请求, timeout=max(0, min(12, 截止时间 - 循环.time())))

    for 查询词 in _番茄字数查询词(详情):
        if len(已查编号) >= _番茄字数补查候选上限 or 循环.time() >= 截止时间:
            break
        try:
            响应 = await 限时请求(
                异步签名番茄JSON(
                    client, _番茄字数搜索路径,
                    query={"query": 查询词, "offset": "0", "limit": "20"},
                    method="GET",
                ),
            )
        except Exception as 异常:
            logger.debug("番茄字数搜索失败：错误类型=%s", type(异常).__name__)
            continue
        for 编号, 搜索章数, 同号字数 in _番茄字数候选(响应, 身份, 书籍编号):
            if 同号字数:
                return 同号字数
            if 编号 in 已查编号:
                continue
            if len(已查编号) >= _番茄字数补查候选上限:
                break
            已查编号.add(编号)
            try:
                候选详情 = await 限时请求(异步获取番茄书籍详情(client, 编号))
                字数 = _核验番茄字数详情(候选详情, 身份, 编号)
                if not 字数:
                    continue
                if 编号 == str(书籍编号):
                    return 字数
                if not _番茄字数详情已确认(候选详情, 搜索章数, 章节数, _番茄作者署名(详情)):
                    if not 指纹:
                        continue
                    项目 = await 限时请求(异步解析番茄目录(client, 编号))
                    元数据 = await 限时请求(异步读取番茄目录元数据(client, 编号, 项目))
                    标题 = (获取番茄目录标题(元数据.get(章节编号) or {}, 0) for 章节编号 in 项目)
                    if _番茄字数目录指纹(标题) != 指纹:
                        continue
                核验字数.add(字数)
            except Exception as 异常:
                logger.debug("番茄字数候选核验失败：错误类型=%s", type(异常).__name__)
        if 核验字数:
            break
    return next(iter(核验字数)) if len(核验字数) == 1 else 0


def unique_item_ids(ids: Iterable[Any], book_id: str = "") -> List[str]:
    out = []
    seen = set()
    for x in ids:
        s = str(x).strip()
        if not re.fullmatch(r"\d{8,}", s):
            continue
        if book_id and s == str(book_id):
            continue
        if s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out


def resolve_directory(
    book_id: str, *, 目录响应容器: Dict[str, Any] | None = None
) -> List[str]:
    """通过番茄畅听目录接口获取章节 ID。"""
    last_error: Exception | None = None
    for version in (2, 1):
        try:
            item_ids, _response = app_directory_items(
                book_id, version=version, sign_mode="auto"
            )
            if item_ids:
                if 目录响应容器 is not None:
                    目录响应容器.update(_response)
                return item_ids
        except Exception as error:
            last_error = error
    if last_error is not None:
        raise RuntimeError("番茄畅听目录接口请求失败") from last_error
    raise RuntimeError("番茄畅听目录接口未返回章节")


def directory_infos(
    book_id: str, item_ids: List[str], sign_mode: str = "auto"
) -> Dict[str, Dict[str, Any]]:
    """通过番茄畅听目录元数据接口批量读取章节标题和状态。"""
    body = {
        "book_id": str(book_id),
        "item_ids": [str(item_id) for item_id in item_ids],
        "page_scene": 6,
    }
    data = signed_app_json(
        "/novelfm/bookapi/directory/all_infos/v1/", body, sign_mode=sign_mode
    )
    rows = (data.get("data") if isinstance(data, dict) else None) or []
    return {
        str(row.get("item_id")): row
        for row in rows
        if isinstance(row, dict) and row.get("item_id")
    }


def 读取番茄目录元数据(书籍编号: str, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    """读取章节元数据；失败只写日志，不影响正文下载。"""
    元数据: Dict[str, Dict[str, Any]] = {}
    for 批次 in batches(item_ids, 500):
        try:
            元数据.update(directory_infos(书籍编号, list(批次), sign_mode="auto"))
        except Exception as 异常:
            logger.warning(
                f"番茄小说目录元数据获取失败：书籍编号={书籍编号}, "
                f"范围={len(元数据) + 1}-{len(元数据) + len(批次)}, 错误={限制番茄日志文本(str(异常), 200)}"
            )
            break
    return 元数据


def 获取番茄目录标题(元数据: Dict[str, Any], 序号: int) -> str:
    """从目录元数据提取真实章节标题，避免全部回退成“第N章”。"""
    通用标题 = {"目录", "章节目录", "正文", "内容"}
    for 字段 in ("origin_chapter_title", "chapter_title", "title", "name"):
        标题 = 清理番茄网页文本(元数据.get(字段) if isinstance(元数据, dict) else "")
        if 标题 and 标题 not in 通用标题:
            return 标题
    return f"第{序号}章"


def app_directory_items(
    book_id: str, *, page_scene: int = 6, version: int = 2, sign_mode: str = "auto"
) -> Tuple[List[str], Dict[str, Any]]:
    """Try App directory item_id endpoints and return raw response for comparison."""
    path = (
        "/novelfm/bookapi/directory/all_items_v2/v1/"
        if version == 2
        else "/novelfm/bookapi/directory/all_items/v1/"
    )
    query = {"book_id": str(book_id), "page_scene": str(page_scene)}
    data = signed_app_json(path, None, query, method="GET", sign_mode=sign_mode)
    ids: List[Any] = []
    if isinstance(data, dict):
        d = data.get("data")
        candidates = [d, data]
        for obj in candidates:
            if isinstance(obj, dict):
                for key in ("item_ids", "itemIds", "chapter_ids", "chapterIds", "ids"):
                    v = obj.get(key)
                    if isinstance(v, list):
                        ids.extend(v)
                for key in (
                    "items",
                    "chapters",
                    "list",
                    "chapter_list",
                    "item_data_list",
                    "item_list",
                    "data_list",
                ):
                    v = obj.get(key)
                    if isinstance(v, list):
                        ids.extend(
                            it.get("item_id") or it.get("itemId") or it.get("id")
                            for it in v
                            if isinstance(it, dict)
                        )
            elif isinstance(obj, list):
                ids.extend(
                    (it.get("item_id") or it.get("itemId") or it.get("id"))
                    if isinstance(it, dict)
                    else it
                    for it in obj
                )
    return unique_item_ids(ids, book_id), data if isinstance(data, dict) else {
        "raw": data
    }


def 解析番茄目录项目(data: Any, book_id: str) -> List[str]:
    ids: List[Any] = []
    if isinstance(data, dict):
        payload = data.get("data")
        candidates = [payload, data]
        for obj in candidates:
            if isinstance(obj, dict):
                for key in ("item_ids", "itemIds", "chapter_ids", "chapterIds", "ids"):
                    value = obj.get(key)
                    if isinstance(value, list):
                        ids.extend(value)
                for key in (
                    "items",
                    "chapters",
                    "list",
                    "chapter_list",
                    "item_data_list",
                    "item_list",
                    "data_list",
                ):
                    value = obj.get(key)
                    if not isinstance(value, list):
                        continue
                    ids.extend(
                        item.get("item_id") or item.get("itemId") or item.get("id")
                        for item in value
                        if isinstance(item, dict)
                    )
            elif isinstance(obj, list):
                ids.extend(
                    (item.get("item_id") or item.get("itemId") or item.get("id"))
                    if isinstance(item, dict)
                    else item
                    for item in obj
                )
    return unique_item_ids(ids, book_id)


async def 异步获取番茄目录项目(
    client: Any,
    book_id: str,
    *,
    page_scene: int = 6,
    version: int = 2,
    sign_mode: str = "auto",
) -> Tuple[List[str], Dict[str, Any]]:
    path = (
        "/novelfm/bookapi/directory/all_items_v2/v1/"
        if version == 2
        else "/novelfm/bookapi/directory/all_items/v1/"
    )
    data = await 异步签名番茄JSON(
        client,
        path,
        None,
        {"book_id": str(book_id), "page_scene": str(page_scene)},
        method="GET",
        sign_mode=sign_mode,
    )
    return 解析番茄目录项目(data, book_id), data if isinstance(data, dict) else {
        "raw": data
    }


async def 异步解析番茄目录(
    client: Any,
    book_id: str,
    *,
    目录响应容器: Dict[str, Any] | None = None,
) -> List[str]:
    latest_error: BaseException | None = None
    for version in (2, 1):
        try:
            item_ids, _response = await 异步获取番茄目录项目(
                client, book_id, version=version
            )
            if item_ids:
                if 目录响应容器 is not None:
                    目录响应容器.update(_response)
                return item_ids
        except Exception as exc:
            latest_error = exc
    if latest_error is not None:
        raise RuntimeError("番茄畅听目录接口请求失败") from latest_error
    raise RuntimeError("番茄畅听目录接口未返回章节")


async def 异步读取番茄目录元数据(
    client: Any,
    book_id: str,
    item_ids: List[str],
) -> Dict[str, Dict[str, Any]]:
    chunks = [list(chunk) for chunk in batches(item_ids, 500)]
    gate = asyncio.Semaphore(max(1, min(番茄正文最大动态并发数, len(chunks))))

    async def 请求一批(chunk: List[str]) -> Dict[str, Dict[str, Any]]:
        async with gate:
            data = await 异步签名番茄JSON(
                client,
                "/novelfm/bookapi/directory/all_infos/v1/",
                {
                    "book_id": str(book_id),
                    "item_ids": [str(item_id) for item_id in chunk],
                    "page_scene": 6,
                },
            )
        rows = data.get("data") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            return {}
        return {
            str(row.get("item_id")): row
            for row in rows
            if isinstance(row, dict) and row.get("item_id")
        }

    metadata: Dict[str, Dict[str, Any]] = {}
    for index, result in enumerate(
        await asyncio.gather(
            *(请求一批(chunk) for chunk in chunks), return_exceptions=True
        )
    ):
        if isinstance(result, Exception):
            logger.warning(
                f"番茄小说目录元数据获取失败：书籍编号={book_id}, 批次={index + 1}, "
                f"错误={type(result).__name__}"
            )
            continue
        metadata.update(result)
    return metadata


# ===== 番茄阅读正文补拉 =====
# 番茄畅听正文偶尔会返回 code=0 但单章正文为空；另有部分书在畅听/TTS
# 记录失效后仍可通过番茄阅读正文接口读取。该补拉只在畅听正文不可用或缺
# 章节时启用，返回结构会转换成 full/mget 的 item_infos 形态。
番茄阅读API地址 = "https://api5-normal-sinfonlinec.fqnovel.com"
番茄阅读请求书籍编号 = (
    os.environ.get("FANQIE_NOVELAPP_REQUEST_BOOK_ID", "7320841644486446142").strip()
    or "7320841644486446142"
)
番茄阅读设备ID = "375350790467434"
番茄阅读安装ID = "375350790471530"
番茄阅读渠道 = "43536163a"
番茄阅读版本号 = "70132"
番茄阅读版本名 = "7.0.1.32"
番茄阅读设备型号 = "P30"
番茄阅读设备品牌 = "realme"
番茄阅读系统API = "30"
番茄阅读系统版本 = "10"
番茄阅读分辨率 = "1280*720"
番茄阅读DPI = "240"
番茄阅读ROM版本 = "JZUM.440813.61127057+release-keys"
番茄阅读CDID = "f4a80914-8137-4604-9e95-18946143c295"
番茄阅读UA = (
    "com.dragon.read.oversea.gp/70132 (Linux; U; Android 10; zh_CN; P30; "
    "Build/JZUM.440813.61127057;tt-ok/3.12.13.4-tiktok)"
)
番茄阅读注册AES密钥 = bytes.fromhex("ac25c67ddd8f38c1b37a2348828e222e")
番茄阅读ArgusAES密钥 = bytes.fromhex("d31e3718288a1027baab59f146a09a9c")
番茄阅读ArgusAES向量 = bytes.fromhex("ea180a0336ed352fcd24e4d50018ae54")
番茄阅读Argus掩码 = bytes.fromhex("f2f7fcfff2f7fcff")
番茄阅读Argus魔数 = bytes.fromhex("a66ead9f7701d00c18")
番茄阅读正文单次上限 = 30
番茄阅读注册密钥缓存: Dict[int, bytes] = {}
番茄阅读注册密钥异步锁: asyncio.Lock | None = None


def _番茄阅读URL编码值(键: str, 值: Any) -> str:
    文本 = str(值)
    if 键 in {"book_id", "device_type", "resolution", "rom_version"}:
        return urllib.parse.quote_plus(文本, safe="*")
    return 文本


def 构造番茄阅读查询(
    额外参数: Iterable[Tuple[str, Any]] = (), *, 毫秒时间戳: Optional[int] = None
) -> str:
    if 毫秒时间戳 is None:
        毫秒时间戳 = int(time.time() * 1000)
    参数: List[Tuple[str, Any]] = [
        ("iid", 番茄阅读安装ID),
        ("device_id", 番茄阅读设备ID),
        ("ac", "wifi"),
        ("channel", 番茄阅读渠道),
        ("aid", "1967"),
        ("app_name", "novelapp"),
        ("version_code", 番茄阅读版本号),
        ("version_name", 番茄阅读版本名),
        ("device_platform", "android"),
        ("os", "android"),
        ("ssmix", "a"),
        ("device_type", 番茄阅读设备型号),
        ("device_brand", 番茄阅读设备品牌),
        ("language", "zh"),
        ("os_api", 番茄阅读系统API),
        ("os_version", 番茄阅读系统版本),
        ("manifest_version_code", 番茄阅读版本号),
        ("resolution", 番茄阅读分辨率),
        ("dpi", 番茄阅读DPI),
        ("update_version_code", 番茄阅读版本号),
        ("_rticket", str(int(毫秒时间戳))),
        ("host_abi", "arm64-v8a"),
        ("dragon_device_type", "pad"),
        ("pv_player", 番茄阅读版本号),
        ("compliance_status", "0"),
        ("need_personal_recommend", "1"),
        ("player_so_load", "1"),
        ("is_android_pad_screen", "1"),
        ("rom_version", 番茄阅读ROM版本),
        ("cdid", 番茄阅读CDID),
    ]
    参数.extend((str(键), 值) for 键, 值 in 额外参数)
    return "&".join(f"{键}={_番茄阅读URL编码值(键, 值)}" for 键, 值 in 参数)


def _生成番茄阅读Simon密钥() -> List[int]:
    初始值 = bytes.fromhex(
        "fc78e0a9657a0c748ce51559903ccf03510e51d3cff232d71343e88a321c5304"
    )
    掩码 = 0xFFFFFFFFFFFFFFFF
    密钥 = [int.from_bytes(初始值[i : i + 8], "little") for i in range(0, 32, 8)]
    种子 = 0x03DC94C3A046D678B
    for 序号 in range(4, 72):
        临时值 = _ror64(密钥[序号 - 1], 3) ^ 密钥[序号 - 3]
        位序号 = (((0xFC if 序号 < 0x42 else 0xBE) + 序号) & 0xFF) & 63
        z值 = ((~2 if ((种子 >> 位序号) & 1) else ~3) & 掩码) ^ 密钥[序号 - 4]
        密钥.append((_ror64(临时值, 1) ^ 临时值 ^ z值) & 掩码)
    return 密钥


番茄阅读Simon密钥 = _生成番茄阅读Simon密钥()


def _番茄阅读Simon加密(数据: bytes) -> bytes:
    if len(数据) % 16:
        raise ValueError("番茄阅读 Simon 输入必须按 16 字节对齐")
    掩码 = 0xFFFFFFFFFFFFFFFF
    输出 = bytearray()
    for 偏移 in range(0, len(数据), 16):
        左 = int.from_bytes(数据[偏移 : 偏移 + 8], "little")
        右 = int.from_bytes(数据[偏移 + 8 : 偏移 + 16], "little")
        for 密钥 in 番茄阅读Simon密钥:
            左, 右 = (
                右,
                (左 ^ _ror64(右, 62) ^ (_ror64(右, 56) & _ror64(右, 63)) ^ 密钥) & 掩码,
            )
        输出.extend(左.to_bytes(8, "little"))
        输出.extend(右.to_bytes(8, "little"))
    return bytes(输出)


def _番茄阅读半区反转交换(数据: bytes) -> bytes:
    输出 = bytearray(数据)
    半长 = len(输出) // 2
    后半起点 = len(输出) - 半长
    for 左 in range(半长):
        右 = 后半起点 + (半长 - 1 - 左)
        输出[左], 输出[右] = 输出[右], 输出[左]
    return bytes(输出)


def 生成番茄阅读XArgus(
    原始查询: str, 秒时间戳: int, *, 随机值: Optional[int] = None
) -> str:
    if 随机值 is None:
        随机值 = secrets.randbits(31)
    pv = lambda 字段, 值: proto_key(字段, 0) + proto_varint(int(值))
    pb = lambda 字段, 值: proto_field_bytes(字段, 值)
    嵌套 = (
        pb(1, 番茄阅读设备型号)
        + pb(2, 番茄阅读系统版本)
        + pb(3, b"googleplay")
        + pv(4, 0x50000000)
    )
    载荷 = b"".join(
        (
            pv(1, 0x40401252),
            pv(2, 2),
            pv(3, int(随机值) & 0x7FFFFFFF),
            pb(4, b"1967"),
            pb(5, 番茄阅读设备ID.encode()),
            pb(6, b"1611921764"),
            pb(7, 番茄阅读版本名.encode()),
            pb(8, b"v04.04.05-ov-android"),
            pv(9, 0x08080A40),
            pb(10, b"\x00" * 8),
            pv(11, 0),
            pv(12, int(秒时间戳) * 2),
            pb(13, sm3(b"\x00" * 16)[:6]),
            pb(14, sm3(原始查询.encode())[:6]),
            pv(20, 738),
            pb(23, 嵌套),
        )
    )
    加密后 = _番茄阅读Simon加密(_pkcs7_pad(载荷))
    异或后 = bytes(值 ^ 番茄阅读Argus掩码[序号 & 7] for 序号, 值 in enumerate(加密后))
    帧 = 番茄阅读Argus魔数 + _番茄阅读半区反转交换(番茄阅读Argus掩码 + 异或后) + b"ao"
    return base64.b64encode(
        b"\xf2\x81" + aes_cbc_encrypt(帧, 番茄阅读ArgusAES密钥, 番茄阅读ArgusAES向量)
    ).decode()


def 生成番茄阅读Ladon(秒时间戳: int, *, 随机前缀: Optional[bytes] = None) -> str:
    if 随机前缀 is None:
        随机前缀 = secrets.token_bytes(4)
    if len(随机前缀) != 4:
        raise ValueError("番茄阅读 Ladon 随机前缀必须是 4 字节")
    掩码 = 0xFFFFFFFFFFFFFFFF
    md5十六进制 = hashlib.md5(随机前缀 + b"1967").hexdigest().encode()
    表 = bytearray(288)
    表[:32] = md5十六进制
    队列 = [int.from_bytes(表[序号 : 序号 + 8], "little") for 序号 in range(0, 32, 8)]
    第一, 第二 = 队列[0], 队列[1]
    队列 = 队列[2:]
    for 序号 in range(0x22):
        值 = ((_ror64(第二, 8) + 第一) ^ 序号) & 掩码
        队列.append(值)
        值 ^= _ror64(第一, 0x3D)
        值 &= 掩码
        表[(序号 + 1) * 8 : (序号 + 2) * 8] = 值.to_bytes(8, "little")
        第一 = 值
        第二 = 队列.pop(0)
    原始 = _pkcs7_pad(f"{int(秒时间戳)}-1611921764-3019".encode())
    加密结果 = bytearray()
    for 偏移 in range(0, len(原始), 16):
        左 = int.from_bytes(原始[偏移 : 偏移 + 8], "little")
        右 = int.from_bytes(原始[偏移 + 8 : 偏移 + 16], "little")
        for 序号 in range(0x22):
            密钥 = int.from_bytes(表[序号 * 8 : 序号 * 8 + 8], "little")
            右 = (密钥 ^ (左 + _ror64(右, 8))) & 掩码
            左 = (右 ^ _ror64(左, 0x3D)) & 掩码
        加密结果.extend(左.to_bytes(8, "little"))
        加密结果.extend(右.to_bytes(8, "little"))
    return base64.b64encode(随机前缀 + bytes(加密结果)).decode()


def 构造番茄阅读请求头(
    原始查询: str, 毫秒时间戳: int, *, 内容类型: Optional[str] = None
) -> Dict[str, str]:
    秒时间戳 = int(time.time())
    请求头 = {
        "Accept-Encoding": "gzip",
        "Accept": "application/json; charset=utf-8,application/x-protobuf",
        "X-Xs-From-Web": "0",
        "X-SS-REQ-TICKET": str(int(毫秒时间戳)),
        "X-Reading-Request": f"{int(毫秒时间戳)}-{secrets.randbelow(2_000_000_000)}",
        "X-VC-BDTuring-SDK-Version": "3.7.2.cn",
        "LC": "101",
        "SDK-Version": "2",
        "Passport-SDK-Version": "50564",
        "X-TT-Store-Region": "cn-zj",
        "X-TT-Store-Region-Src": "did",
        "User-Agent": 番茄阅读UA,
        "Cookie": f"store-region=cn-zj; store-region-src=did; install_id={番茄阅读安装ID};",
        "X-Khronos": str(秒时间戳),
        "X-Argus": 生成番茄阅读XArgus(原始查询, 秒时间戳),
        "X-Ladon": 生成番茄阅读Ladon(秒时间戳),
        "X-Helios": 生成番茄阅读Ladon(秒时间戳),
    }
    if 内容类型:
        请求头["Content-Type"] = 内容类型
    return 请求头


class FanqieReaderError(RuntimeError):
    """只保留受控阶段、分类和数字状态，不保留上游正文或密钥。"""

    def __init__(
        self,
        stage: str,
        category: str,
        *,
        code: Any = None,
        http_status: Any = None,
        error_type: str = "",
        attempts: int = 1,
    ):
        self.stage = stage
        self.category = category
        self.code = _番茄数字错误码(code)
        self.http_status = _番茄数字错误码(http_status)
        self.error_type = (
            error_type if re.fullmatch(r"[A-Za-z0-9_.]{1,100}", error_type) else ""
        )
        self.attempts = attempts
        super().__init__(category)

    def __str__(self) -> str:
        return (
            f"stage={self.stage}, category={self.category}, code={self.code}, "
            f"http_status={self.http_status}, error_type={self.error_type}, attempts={self.attempts}"
        )


def _番茄数字错误码(value: Any) -> int | None:
    if type(value) is int and abs(value) <= 2**63 - 1:
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,18}", value):
        return int(value)
    return None


def _番茄阅读错误(exc: Exception, stage: str) -> FanqieReaderError:
    chain = [exc]
    for _ in range(4):
        cause = chain[-1].__cause__
        if not isinstance(cause, Exception) or any(cause is item for item in chain):
            break
        chain.append(cause)
    for cause in chain:
        if isinstance(cause, FanqieReaderError):
            return cause
    selected = chain[-1]
    status = None
    category = "processing_error"
    # httpx会将httpcore/OSError放入cause；不能只检查最深层而丢掉外层语义。
    for cause in chain:
        status = _番茄数字错误码(
            getattr(getattr(cause, "response", None), "status_code", None)
        )
        if isinstance(cause, urllib.error.HTTPError):
            status = _番茄数字错误码(cause.code)
        if status is not None:
            selected, category = cause, "http_error"
            break
    if status is None:
        checks = (
            ("invalid_base64", lambda error: isinstance(error, binascii.Error)),
            ("invalid_json", lambda error: isinstance(error, json.JSONDecodeError)),
            ("invalid_encoding", lambda error: isinstance(error, UnicodeError)),
            (
                "timeout",
                lambda error: (
                    isinstance(error, (TimeoutError, socket.timeout))
                    or (httpx and isinstance(error, httpx.TimeoutException))
                ),
            ),
            (
                "connection_error",
                lambda error: (
                    isinstance(error, (ConnectionError, urllib.error.URLError))
                    or (httpx and isinstance(error, httpx.NetworkError))
                ),
            ),
            (
                "invalid_payload",
                lambda error: isinstance(
                    error, (ValueError, gzip.BadGzipFile, EOFError, zlib.error)
                ),
            ),
        )
        for candidate_category, matches in checks:
            matched = next((cause for cause in chain if matches(cause)), None)
            if matched is not None:
                selected, category = matched, candidate_category
                break
    return FanqieReaderError(
        stage,
        category,
        http_status=status,
        error_type=f"{type(selected).__module__}.{type(selected).__name__}",
    )


def _番茄阅读网络可重试(error: FanqieReaderError) -> bool:
    return error.category in {"timeout", "connection_error"} or (
        error.category == "http_error"
        and error.http_status in {408, 500, 502, 503, 504}
    )


def _番茄阅读章节可重试(error: FanqieReaderError) -> bool:
    # 密钥失败是共享前置条件；业务拒绝、权限、限流和已耗尽的网络预算不再重放。
    return (
        error.code is None
        and error.http_status is None
        and (
            error.stage
            in {"chapter_content_decode", "chapter_decrypt", "chapter_decompress"}
            and error.category
            in {"invalid_base64", "invalid_payload", "invalid_encoding"}
            or error.stage == "chapter_response"
            and error.category == "missing_content"
        )
    )


def _解析番茄阅读注册密钥(response: Dict[str, Any], 需要版本: int) -> bytes:
    code = _番茄数字错误码(response.get("code"))
    if code != 0:
        raise FanqieReaderError(
            "register_key_response",
            "business_error" if code is not None else "invalid_response",
            code=code,
        )
    data = response.get("data")
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("key"), str)
        or not data["key"]
    ):
        raise FanqieReaderError("register_key_response", "invalid_response")
    try:
        raw = base64.b64decode(data["key"])
    except Exception as exc:
        raise _番茄阅读错误(exc, "register_key_decode") from None
    if len(raw) < 32:
        raise FanqieReaderError("register_key_decode", "invalid_payload")
    try:
        plaintext = aes_cbc_decrypt(raw[16:], 番茄阅读注册AES密钥, raw[:16])
        version = int(data.get("keyver") or 0)
    except Exception as exc:
        raise _番茄阅读错误(exc, "register_key_decrypt") from None
    if len(plaintext) < 16:
        raise FanqieReaderError("register_key_decrypt", "invalid_payload")
    key = plaintext[:16]
    if version:
        番茄阅读注册密钥缓存[version] = key
    if 需要版本:
        番茄阅读注册密钥缓存[需要版本] = key
    return key


def 请求番茄阅读JSON(
    路径: str,
    额外参数: Iterable[Tuple[str, Any]] = (),
    *,
    method: str = "GET",
    body: Any = None,
) -> Dict[str, Any]:
    毫秒时间戳 = int(time.time() * 1000)
    原始查询 = 构造番茄阅读查询(额外参数, 毫秒时间戳=毫秒时间戳)
    地址 = f"{番茄阅读API地址}{路径}?{原始查询}"
    请求体 = b"" if body is None else json_body_bytes(body)
    请求头 = 构造番茄阅读请求头(
        原始查询, 毫秒时间戳, 内容类型="application/json" if body is not None else None
    )
    stage = (
        "register_key_request"
        if 路径 == "/reading/crypt/registerkey"
        else "chapter_request"
    )
    for attempt in range(2):
        try:
            response = http_json_bytes(
                地址, method, 请求头, 请求体, timeout=60, retries=1
            )
            if not isinstance(response, dict):
                raise FanqieReaderError(stage, "invalid_response")
            return response
        except Exception as exc:
            error = _番茄阅读错误(exc, stage)
            error.attempts = max(error.attempts, attempt + 1)
            if attempt == 0 and _番茄阅读网络可重试(error):
                time.sleep(0.2)
                continue
            raise error from None


def _获取番茄阅读注册密钥异步锁() -> asyncio.Lock:
    global 番茄阅读注册密钥异步锁
    if 番茄阅读注册密钥异步锁 is None:
        番茄阅读注册密钥异步锁 = asyncio.Lock()
    return 番茄阅读注册密钥异步锁


async def 异步请求番茄阅读JSON(
    client: Any,
    路径: str,
    额外参数: Iterable[Tuple[str, Any]] = (),
    *,
    method: str = "GET",
    body: Any = None,
) -> Dict[str, Any]:
    毫秒时间戳 = int(time.time() * 1000)
    原始查询 = 构造番茄阅读查询(额外参数, 毫秒时间戳=毫秒时间戳)
    地址 = f"{番茄阅读API地址}{路径}?{原始查询}"
    请求体 = b"" if body is None else json_body_bytes(body)
    请求头 = 构造番茄阅读请求头(
        原始查询,
        毫秒时间戳,
        内容类型="application/json" if body is not None else None,
    )
    stage = (
        "register_key_request"
        if 路径 == "/reading/crypt/registerkey"
        else "chapter_request"
    )
    for attempt in range(2):
        try:
            response = await 异步番茄JSON请求(
                client,
                地址,
                method=method,
                headers=请求头,
                content=请求体,
                retries=1,
            )
            return response
        except Exception as exc:
            error = _番茄阅读错误(exc, stage)
            error.attempts = max(error.attempts, attempt + 1)
            if attempt == 0 and _番茄阅读网络可重试(error):
                await asyncio.sleep(0.2)
                continue
            raise error from None


def 获取番茄阅读注册密钥(需要版本: int = 0) -> bytes:
    if 需要版本 and 需要版本 in 番茄阅读注册密钥缓存:
        return 番茄阅读注册密钥缓存[需要版本]
    iv = secrets.token_bytes(16)
    载荷 = struct.pack("<QQ", int(番茄阅读设备ID), 0)
    content = base64.b64encode(
        iv + aes_cbc_encrypt(载荷, 番茄阅读注册AES密钥, iv)
    ).decode()
    响应 = 请求番茄阅读JSON(
        "/reading/crypt/registerkey",
        method="POST",
        body={"content": content, "keyver": 1},
    )
    return _解析番茄阅读注册密钥(响应, 需要版本)


async def 异步获取番茄阅读注册密钥(client: Any, 需要版本: int = 0) -> bytes:
    if 需要版本 and 需要版本 in 番茄阅读注册密钥缓存:
        return 番茄阅读注册密钥缓存[需要版本]
    async with _获取番茄阅读注册密钥异步锁():
        if 需要版本 and 需要版本 in 番茄阅读注册密钥缓存:
            return 番茄阅读注册密钥缓存[需要版本]
        iv = secrets.token_bytes(16)
        payload = struct.pack("<QQ", int(番茄阅读设备ID), 0)
        encrypted = aes_cbc_encrypt(payload, 番茄阅读注册AES密钥, iv)
        content = base64.b64encode(iv + encrypted).decode()
        response = await 异步请求番茄阅读JSON(
            client,
            "/reading/crypt/registerkey",
            method="POST",
            body={"content": content, "keyver": 1},
        )
        return await _平台同步调用(_解析番茄阅读注册密钥, response, 需要版本)


def 解密番茄阅读正文(content: str, 密钥: bytes) -> str:
    try:
        raw = base64.b64decode(content)
    except Exception as exc:
        raise _番茄阅读错误(exc, "chapter_content_decode") from None
    if len(raw) < 32:
        raise FanqieReaderError("chapter_content_decode", "invalid_payload")
    try:
        明文 = aes_cbc_decrypt(raw[16:], 密钥[:16], raw[:16])
    except Exception as exc:
        raise _番茄阅读错误(exc, "chapter_decrypt") from None
    try:
        if 明文[:2] == b"\x1f\x8b":
            明文 = gzip.decompress(明文)
        elif 明文[:1] == b"\x78":
            try:
                明文 = zlib.decompress(明文)
            except zlib.error:
                pass
        return 明文.decode("utf-8", "replace")
    except Exception as exc:
        raise _番茄阅读错误(exc, "chapter_decompress") from None


def 请求番茄阅读原始正文(item_ids: List[str]) -> Dict[str, Any]:
    """使用固定阅读 App 书籍上下文读取原始章节响应。"""
    ids = [str(item_id).strip() for item_id in item_ids if str(item_id).strip()]
    if len(ids) > 番茄阅读正文单次上限:
        raise ValueError("番茄阅读原始正文请求超过单次章节上限")
    if not ids:
        return {"code": 0, "message": "", "data": {}}
    return 请求番茄阅读JSON(
        "/reading/reader/batch_full/v",
        (
            ("item_ids", ",".join(ids)),
            ("key_register_ts", "0"),
            ("book_id", 番茄阅读请求书籍编号),
            ("req_type", "0"),
        ),
    )


async def 异步请求番茄阅读原始正文(client: Any, item_ids: List[str]) -> Dict[str, Any]:
    """通过当前 HTTP/2 会话请求阅读 App 的缺章补拉接口。"""
    ids = [str(item_id).strip() for item_id in item_ids if str(item_id).strip()]
    if len(ids) > 番茄阅读正文单次上限:
        raise ValueError("番茄阅读原始正文请求超过单次章节上限")
    if not ids:
        return {"code": 0, "message": "", "data": {}}
    return await 异步请求番茄阅读JSON(
        client,
        "/reading/reader/batch_full/v",
        (
            ("item_ids", ",".join(ids)),
            ("key_register_ts", "0"),
            ("book_id", 番茄阅读请求书籍编号),
            ("req_type", "0"),
        ),
    )


def 解析番茄阅读章节书籍编号(章节编号: str) -> Tuple[str, Dict[str, Any]]:
    """将 /reader/ 中的章节 ID 解析为真实书籍 ID，仅走阅读 App 正文接口。"""
    候选章节编号 = str(章节编号 or "").strip()
    if not re.fullmatch(r"\d{8,}", 候选章节编号):
        raise RuntimeError("番茄阅读章节编号无效")

    响应 = 请求番茄阅读原始正文([候选章节编号])
    if 响应.get("code") != 0:
        raise RuntimeError("番茄阅读正文接口未返回章节")
    原始章节 = 响应.get("data") or {}
    if not isinstance(原始章节, dict):
        raise RuntimeError("番茄阅读正文响应格式错误")
    章节信息 = 原始章节.get(候选章节编号)
    if not isinstance(章节信息, dict):
        raise RuntimeError("番茄阅读正文未返回目标章节")
    书籍元数据 = 章节信息.get("novel_data")
    if not isinstance(书籍元数据, dict):
        raise RuntimeError("番茄阅读正文未返回书籍信息")
    真实书籍编号 = str(书籍元数据.get("book_id") or "").strip()
    if not re.fullmatch(r"\d{8,}", 真实书籍编号):
        raise RuntimeError("番茄阅读正文未返回有效书籍编号")
    return 真实书籍编号, 书籍元数据


async def 异步解析番茄阅读章节书籍编号(
    client: Any,
    章节编号: str,
) -> Tuple[str, Dict[str, Any]]:
    candidate_id = str(章节编号 or "").strip()
    if not re.fullmatch(r"\d{8,}", candidate_id):
        raise RuntimeError("番茄阅读章节编号无效")
    response = await 异步请求番茄阅读原始正文(client, [candidate_id])
    if response.get("code") != 0:
        raise RuntimeError("番茄阅读正文接口未返回章节")
    raw_items = response.get("data") or {}
    if not isinstance(raw_items, dict):
        raise RuntimeError("番茄阅读正文响应格式错误")
    item = raw_items.get(candidate_id)
    if not isinstance(item, dict):
        raise RuntimeError("番茄阅读正文未返回目标章节")
    metadata = item.get("novel_data")
    if not isinstance(metadata, dict):
        raise RuntimeError("番茄阅读正文未返回书籍信息")
    book_id = str(metadata.get("book_id") or "").strip()
    if not re.fullmatch(r"\d{8,}", book_id):
        raise RuntimeError("番茄阅读正文未返回有效书籍编号")
    return book_id, metadata


def _番茄阅读分组数据(response: Dict[str, Any]) -> Dict[str, Any]:
    code = _番茄数字错误码(response.get("code"))
    if code != 0:
        raise FanqieReaderError(
            "chapter_response",
            "business_error" if code is not None else "invalid_response",
            code=code,
        )
    data = response.get("data")
    if not isinstance(data, dict):
        raise FanqieReaderError("chapter_response", "invalid_response")
    return data


def _番茄阅读章节数据(items: Dict[str, Any], item_id: str) -> Dict[str, Any]:
    item = items.get(item_id)
    if not isinstance(item, dict):
        raise FanqieReaderError("chapter_response", "missing_content")
    code = _番茄数字错误码(item.get("code"))
    if code is not None and code != 0:
        raise FanqieReaderError("chapter_response", "business_error", code=code)
    if not isinstance(item.get("content"), str) or not item["content"]:
        raise FanqieReaderError("chapter_response", "missing_content")
    return item


def _构造番茄阅读补拉响应(
    infos: Dict[str, Any], errors: Dict[str, FanqieReaderError]
) -> Dict[str, Any]:
    # 错误与成功项并存；非零业务码不转成正常空结果，不触发外层缺章拆分。
    code = next(
        (error.code for error in errors.values() if error.code is not None),
        -1 if errors else 0,
    )
    return {
        "code": code,
        "message": "",
        "data": {"item_infos": infos},
        "item_errors": errors,
        "source": "novelapp_reader_batch_full",
        "request_book_id": 番茄阅读请求书籍编号,
    }


def 读取番茄阅读正文(书籍编号: str, item_ids: List[str]) -> Dict[str, Any]:
    """分组与单章失败独立保存；仅补请求一次可恢复的缺章/格式异常。"""
    infos: Dict[str, Any] = {}
    errors: Dict[str, FanqieReaderError] = {}
    keys: Dict[int, bytes | FanqieReaderError] = {}
    for part in batches([str(item_id) for item_id in item_ids], 番茄阅读正文单次上限):
        pending = list(part)
        for attempt in range(2):
            try:
                items = _番茄阅读分组数据(请求番茄阅读原始正文(pending))
            except Exception as exc:
                error = _番茄阅读错误(exc, "chapter_request")
                errors.update((item_id, error) for item_id in pending)
                break
            retry_ids = []
            for item_id in pending:
                try:
                    item = _番茄阅读章节数据(items, item_id)
                    try:
                        version = int(item.get("key_version") or 0)
                    except Exception as exc:
                        raise _番茄阅读错误(exc, "chapter_response") from None
                    if version not in keys:
                        try:
                            keys[version] = 获取番茄阅读注册密钥(version)
                        except Exception as exc:
                            keys[version] = _番茄阅读错误(exc, "register_key_request")
                    key = keys[version]
                    if isinstance(key, FanqieReaderError):
                        raise key
                    info = dict(item)
                    info["content"] = 解密番茄阅读正文(item["content"], key)
                    info["crypt_status"] = 0
                    info.setdefault("title", "")
                    infos[item_id] = info
                    errors.pop(item_id, None)
                except Exception as exc:
                    error = _番茄阅读错误(exc, "chapter_decrypt")
                    error.attempts = max(error.attempts, attempt + 1)
                    errors[item_id] = error
                    if attempt == 0 and _番茄阅读章节可重试(error):
                        retry_ids.append(item_id)
            if not retry_ids:
                break
            pending = retry_ids
            time.sleep(0.2)
    return _构造番茄阅读补拉响应(infos, errors)


async def _收齐番茄补拉任务(coroutines: Iterable[Any]) -> list:
    """普通失败收齐为结果；任一取消向上传播并回收全部兄弟任务。"""
    tasks = [asyncio.create_task(coroutine) for coroutine in coroutines]
    try:
        pending = set(tasks)
        while pending:
            done, pending = await asyncio.wait(
                pending, return_when=asyncio.FIRST_COMPLETED
            )
            if any(task.cancelled() for task in done):
                raise asyncio.CancelledError()
        return await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


async def 异步读取番茄阅读正文(
    client: Any, 书籍编号: str, item_ids: List[str]
) -> Dict[str, Any]:
    """收齐各组和各章结果，密钥请求在本次补拉内按版本共享成功或失败。"""
    parts = [
        list(part)
        for part in batches(
            [str(item_id) for item_id in item_ids], 番茄阅读正文单次上限
        )
    ]
    gate = asyncio.Semaphore(max(1, min(番茄正文最大动态并发数, len(parts))))
    decrypt_gate = asyncio.Semaphore(max(1, min(64, (os.cpu_count() or 4) * 2)))
    key_tasks: Dict[int, asyncio.Task] = {}

    async def 获取共享密钥(version: int) -> bytes:
        if version not in key_tasks:
            key_tasks[version] = asyncio.create_task(
                异步获取番茄阅读注册密钥(client, version)
            )
        try:
            return await asyncio.shield(key_tasks[version])
        except Exception as exc:
            raise _番茄阅读错误(exc, "register_key_request") from None

    async def 解密章节(
        item_id: str, items: Dict[str, Any]
    ) -> tuple[str, Dict[str, Any] | FanqieReaderError]:
        try:
            item = _番茄阅读章节数据(items, item_id)
            try:
                version = int(item.get("key_version") or 0)
            except Exception as exc:
                raise _番茄阅读错误(exc, "chapter_response") from None
            key = await 获取共享密钥(version)
            async with decrypt_gate:
                plaintext = await _平台同步调用(
                    解密番茄阅读正文, item["content"], key
                )
            info = dict(item)
            info["content"] = plaintext
            info["crypt_status"] = 0
            info.setdefault("title", "")
            return item_id, info
        except Exception as exc:
            return item_id, _番茄阅读错误(exc, "chapter_decrypt")

    async def 读取分段(
        part: List[str],
    ) -> tuple[Dict[str, Any], Dict[str, FanqieReaderError]]:
        infos: Dict[str, Any] = {}
        errors: Dict[str, FanqieReaderError] = {}
        pending = part
        async with gate:
            for attempt in range(2):
                try:
                    items = _番茄阅读分组数据(
                        await 异步请求番茄阅读原始正文(client, pending)
                    )
                except Exception as exc:
                    error = _番茄阅读错误(exc, "chapter_request")
                    errors.update((item_id, error) for item_id in pending)
                    break
                retry_ids = []
                decrypted = await _收齐番茄补拉任务(
                    解密章节(item_id, items) for item_id in pending
                )
                for item_id, outcome in zip(pending, decrypted):
                    if isinstance(outcome, Exception):
                        result = _番茄阅读错误(outcome, "chapter_decrypt")
                    else:
                        _returned_id, result = outcome
                    if isinstance(result, FanqieReaderError):
                        result.attempts = max(result.attempts, attempt + 1)
                        errors[item_id] = result
                        if attempt == 0 and _番茄阅读章节可重试(result):
                            retry_ids.append(item_id)
                    else:
                        infos[item_id] = result
                        errors.pop(item_id, None)
                if not retry_ids:
                    break
                pending = retry_ids
                await asyncio.sleep(0.2)
        return infos, errors

    try:
        results = await _收齐番茄补拉任务(读取分段(part) for part in parts)
        infos: Dict[str, Any] = {}
        errors: Dict[str, FanqieReaderError] = {}
        for part, result in zip(parts, results):
            if isinstance(result, BaseException):
                if not isinstance(result, Exception):
                    raise result
                error = _番茄阅读错误(result, "chapter_request")
                errors.update((item_id, error) for item_id in part)
            else:
                part_infos, part_errors = result
                infos.update(part_infos)
                errors.update(part_errors)
        return _构造番茄阅读补拉响应(infos, errors)
    finally:
        for task in key_tasks.values():
            if not task.done():
                task.cancel()
        if key_tasks:
            await asyncio.gather(*key_tasks.values(), return_exceptions=True)


def _记录番茄阅读补拉结果(
    书籍编号: str, item_ids: List[str], 原因: str, response: Dict[str, Any]
) -> None:
    infos = (response.get("data") or {}).get("item_infos") or {}
    errors = response.get("item_errors") or {}
    if errors:
        counts: Dict[tuple, int] = {}
        for error in errors.values():
            fields = (
                error.stage,
                error.category,
                error.code,
                error.http_status,
                error.error_type,
                error.attempts,
            )
            counts[fields] = counts.get(fields, 0) + 1
        # 同类失败合并，一次补拉至多八类明细，不逐章刷日志。
        for fields, count in list(counts.items())[:8]:
            stage, category, code, status, error_type, attempts = fields
            logger.warning(
                f"番茄小说正文补拉失败汇总：书籍编号={书籍编号}, 原因={原因}, "
                f"stage={stage}, category={category}, code={code}, http_status={status}, "
                f"error_type={error_type}, attempts={attempts}, 数量={count}, 成功={len(infos)}/{len(item_ids)}"
            )
    else:
        logger.debug(
            f"番茄小说正文补拉成功：书籍编号={书籍编号}, 原因={原因}, 成功={len(infos)}/{len(item_ids)}"
        )


def 尝试番茄阅读正文补拉(
    书籍编号: str, item_ids: List[str], 原因: str
) -> Optional[Dict[str, Any]]:
    try:
        response = 读取番茄阅读正文(书籍编号, item_ids)
        _记录番茄阅读补拉结果(书籍编号, item_ids, 原因, response)
        return response
    except Exception as exc:
        logger.warning(
            f"番茄小说正文补拉失败：书籍编号={书籍编号}, 错误={_番茄阅读错误(exc, 'fallback')}"
        )
        return None


async def 异步尝试番茄阅读正文补拉(
    client: Any, 书籍编号: str, item_ids: List[str], 原因: str
) -> Optional[Dict[str, Any]]:
    try:
        response = await 异步读取番茄阅读正文(client, 书籍编号, item_ids)
        _记录番茄阅读补拉结果(书籍编号, item_ids, 原因, response)
        return response
    except Exception as exc:
        logger.warning(
            f"番茄小说正文补拉失败：书籍编号={书籍编号}, 错误={_番茄阅读错误(exc, 'fallback')}"
        )
        return None


def _番茄补拉批次结果(response: Dict[str, Any], batch: List[str]) -> list:
    infos = (response.get("data") or {}).get("item_infos") or {}
    errors = response.get("item_errors") or {}
    return [
        (item_id, infos[str(item_id)], 0, None)
        if str(item_id) in infos
        else (
            item_id,
            None,
            None,
            errors.get(str(item_id))
            or FanqieReaderError("chapter_response", "missing_content"),
        )
        for item_id in batch
    ]


# ===== 正文下载 =====
def full_mget(
    book_id: str, item_ids: List[str], sign_mode: str = "auto"
) -> Tuple[Dict[str, Any], int]:
    """按章节 ID 批量请求正文，使用稳定的畅听请求上下文。"""
    client_x, request_key = make_encrypt_context()
    request_body = {
        "item_ids": [str(item_id) for item_id in item_ids],
        "book_id": NOVELFM_REQUEST_BOOK_ID,
        "key": request_key,
        "need_stt": False,
        "scene": 3,
        "tone_id": 91,
    }
    body_bytes = json_body_bytes(request_body)
    last_response: Dict[str, Any] = {}
    request_options = full_mget_request_options(body_bytes, sign_mode)
    for index, (mode, headers, url) in enumerate(request_options):
        data = full_mget_http_json(url, headers, body_bytes, timeout=60)
        last_response = data if isinstance(data, dict) else {}
        if (
            last_response.get("code") == 6000
            and index < len(request_options) - 1
            and mode not in {"fixed", "pure3040-legacy"}
        ):
            logger.debug("番茄小说正文签名已失效，继续尝试下一个内置签名")
            continue
        return last_response, client_x
    return last_response, client_x


class FullMgetBusinessError(RuntimeError):
    """明确业务拒绝时停止拆分，避免放大请求；不表示书籍永久下架。"""

    pass


def _full_mget_response_message(resp: Dict[str, Any]) -> str:
    return str(
        resp.get("message")
        or resp.get("msg")
        or resp.get("err_msg")
        or resp.get("error")
        or ""
    )


def _is_full_mget_non_split_error(resp: Dict[str, Any]) -> bool:
    code = resp.get("code")
    msg = _full_mget_response_message(resp)
    if code in {1021001, 1021002, 1021003}:
        return True
    return any(
        key in msg for key in ("该书不存在", "停止合作", "付费", "请去书城阅读新书")
    )


def download_batch(
    book_id: str, batch: List[str], allow_split: bool = True, sign_mode: str = "auto"
) -> List[Tuple[str, Optional[Dict[str, Any]], Optional[int], Optional[BaseException]]]:
    try:
        resp, x = full_mget(book_id, batch, sign_mode)
        if resp.get("code") != 0:
            if _is_full_mget_non_split_error(resp):
                补拉响应 = 尝试番茄阅读正文补拉(
                    book_id,
                    batch,
                    f"full_mget code={_番茄数字错误码(resp.get('code'))}",
                )
                if 补拉响应:
                    return _番茄补拉批次结果(补拉响应, batch)
                raise FullMgetBusinessError(
                    f"full_mget 业务拒绝: code={_番茄数字错误码(resp.get('code'))}"
                )
            raise RuntimeError(
                f"full_mget 响应失败: code={_番茄数字错误码(resp.get('code'))}"
            )
        infos = (resp.get("data") or {}).get("item_infos") or {}
        if allow_split and len(batch) > 1 and len(infos) < len(batch):
            mid = max(1, len(batch) // 2)
            return download_batch(
                book_id, batch[:mid], True, sign_mode
            ) + download_batch(book_id, batch[mid:], True, sign_mode)
        if len(batch) == 1 and len(infos) < len(batch):
            补拉响应 = 尝试番茄阅读正文补拉(
                book_id, batch, "full_mget missing item_info"
            )
            if 补拉响应:
                return _番茄补拉批次结果(补拉响应, batch)
        return [(item_id, infos.get(str(item_id)), x, None) for item_id in batch]
    except Exception as e:
        if isinstance(e, FullMgetBusinessError):
            return [(item_id, None, None, e) for item_id in batch]
        if allow_split and len(batch) > 1:
            mid = max(1, len(batch) // 2)
            return download_batch(
                book_id, batch[:mid], True, sign_mode
            ) + download_batch(book_id, batch[mid:], True, sign_mode)
        return [(item_id, None, None, e) for item_id in batch]


async def 异步下载番茄正文批次(
    client: Any,
    request_gate: asyncio.Semaphore,
    book_id: str,
    batch: List[str],
    *,
    allow_split: bool = True,
    sign_mode: str = "auto",
) -> List[Tuple[str, Optional[Dict[str, Any]], Optional[int], Optional[BaseException]]]:
    """异步拉取正文；缺章时只拆分失败范围并继续复用同一 HTTP/2 会话。"""
    try:
        async with request_gate:
            response, client_x = await 异步full_mget(client, book_id, batch, sign_mode)
        if response.get("code") != 0:
            if _is_full_mget_non_split_error(response):
                fallback = await 异步尝试番茄阅读正文补拉(
                    client,
                    book_id,
                    batch,
                    f"full_mget code={_番茄数字错误码(response.get('code'))}",
                )
                if fallback:
                    return _番茄补拉批次结果(fallback, batch)
                raise FullMgetBusinessError(
                    f"full_mget 业务拒绝: code={_番茄数字错误码(response.get('code'))}"
                )
            raise RuntimeError("full_mget 响应失败")

        infos = (response.get("data") or {}).get("item_infos") or {}
        if allow_split and len(batch) > 1 and len(infos) < len(batch):
            midpoint = max(1, len(batch) // 2)
            first, second = await asyncio.gather(
                异步下载番茄正文批次(
                    client, request_gate, book_id, batch[:midpoint], sign_mode=sign_mode
                ),
                异步下载番茄正文批次(
                    client, request_gate, book_id, batch[midpoint:], sign_mode=sign_mode
                ),
            )
            return first + second
        if len(batch) == 1 and len(infos) < 1:
            fallback = await 异步尝试番茄阅读正文补拉(
                client,
                book_id,
                batch,
                "full_mget missing item_info",
            )
            if fallback:
                return _番茄补拉批次结果(fallback, batch)
        return [(item_id, infos.get(str(item_id)), client_x, None) for item_id in batch]
    except Exception as exc:
        if isinstance(exc, FullMgetBusinessError):
            return [(item_id, None, None, exc) for item_id in batch]
        if allow_split and len(batch) > 1:
            midpoint = max(1, len(batch) // 2)
            first, second = await asyncio.gather(
                异步下载番茄正文批次(
                    client, request_gate, book_id, batch[:midpoint], sign_mode=sign_mode
                ),
                异步下载番茄正文批次(
                    client, request_gate, book_id, batch[midpoint:], sign_mode=sign_mode
                ),
            )
            return first + second
        return [(item_id, None, None, exc) for item_id in batch]


def decrypt_item_worker(args: Tuple[int, str, Dict[str, Any], int]) -> Dict[str, Any]:
    index, item_id, info, x = args
    try:
        content = info.get("content") or ""
        server_key = info.get("key") or ""
        chapter_html = (
            decrypt_content(content, server_key, x)
            if info.get("crypt_status") == 1
            and content
            and server_key
            and x is not None
            else content
        )
        title = 获取番茄章节标题(info, index, chapter_html)
        text = html_to_text(chapter_html)
        return {
            "index": index,
            "item_id": item_id,
            "title": title,
            "text": text,
            "error": None,
        }
    except Exception as e:
        return {
            "index": index,
            "item_id": item_id,
            "title": f"第{index}章",
            "text": "",
            "error": str(e),
        }


def 获取番茄章节标题(正文信息: Dict[str, Any], 序号: int, 正文HTML: Any = "") -> str:
    """忽略“目录”等通用响应标题，优先保留真实章节标题。"""
    小说数据 = (
        正文信息.get("novel_data")
        if isinstance(正文信息.get("novel_data"), dict)
        else {}
    )
    候选标题 = (
        正文信息.get("chapter_title"),
        正文信息.get("chapterTitle"),
        正文信息.get("origin_chapter_title"),
        小说数据.get("chapter_title"),
        小说数据.get("chapterTitle"),
        小说数据.get("origin_chapter_title"),
        小说数据.get("title"),
        正文信息.get("title"),
        正文信息.get("name"),
        小说数据.get("name"),
    )
    通用标题 = {"目录", "章节目录", "正文", "内容"}
    for 候选标题文本 in 候选标题:
        标题 = html.unescape(re.sub(r"<[^>]+>", "", str(候选标题文本 or ""))).strip()
        if 标题 and 标题 not in 通用标题:
            return 标题

    标题匹配 = re.search(r"(?is)<h[1-3][^>]*>(.*?)</h[1-3]>", str(正文HTML or ""))
    if 标题匹配:
        标题 = html.unescape(re.sub(r"<[^>]+>", "", 标题匹配.group(1))).strip()
        if 标题 and 标题 not in 通用标题:
            return 标题
    return f"第{序号}章"


def 番茄章节信息返回成功(正文信息: Dict[str, Any]) -> bool:
    """只要接口明确返回该章节且章节 code 为 0，就视为成功；正文为空可能是审核中章节。"""
    if not isinstance(正文信息, dict) or not 正文信息:
        return False
    章节代码 = 正文信息.get("code")
    if 章节代码 in (None, "", 0, "0"):
        return True
    try:
        return int(章节代码) == 0
    except (TypeError, ValueError):
        return False


def fetch_batch_worker(args: Tuple[int, int, str, List[str], str]) -> Dict[str, Any]:
    bi, start_index, book_id, batch, sign_mode = args
    t0 = time.perf_counter()
    results = download_batch(book_id, batch, allow_split=True, sign_mode=sign_mode)
    ok = sum(1 for _item_id, info, _x, err in results if info and not err)
    fatal_error = next(
        (
            err
            for _item_id, _info, _x, err in results
            if isinstance(err, FullMgetBusinessError)
        ),
        None,
    )
    return {
        "batch": bi,
        "start": start_index,
        "end": start_index + len(batch) - 1,
        "count": len(batch),
        "ok": ok,
        "fatal_error": str(fatal_error) if fatal_error else "",
        "elapsed": time.perf_counter() - t0,
        "results": results,
    }


番茄正文最大批量章节数 = 1500

番茄正文最大动态并发数 = 5

# 畅听正文解密使用独立线程池，避免受 asyncio 默认线程池上限影响。
番茄解密最大动态并发数 = max(1, os.cpu_count() or 1)

# 每个正文下载流程包含 0% 起始行，因此最多再输出 4 个进度节点。
番茄进度日志分段数 = 4


番茄小说缓存目录 = 文件缓存工具.小说缓存目录

番茄文件声明 = "声明：本文件由机器人自动整理生成，仅供个人学习交流和临时阅读使用。内容版权归原作者及相关平台所有，请勿用于商业用途或二次传播。如喜欢本书，请支持正版。"

番茄下载失败提示 = "下载失败 请重试"

番茄文件发送失败提示 = "文件发送失败，请稍后再试"

番茄域名正则 = re.compile(
    r"fanqienovel\.com|changdunovel\.com|fqnovel\.com|novelfm\.com", re.I
)

番茄长读短链正则 = re.compile(
    r"https?://(?:www\.)?(?:changdunovel\.com/t|m\.novelfm\.com/s)/[A-Za-z0-9_-]+/?",
    re.I,
)

番茄链接正则 = re.compile(r"https?://[^\s'\"<>，。]+", re.I)

番茄短篇详情地址 = (
    "https://api5-normal-sinfonlinec.fqnovel.com/reading/ugc/postdata/detail/v1/"
)


def 计算番茄正文批量参数(章节总数: int) -> tuple[int, int]:
    章节总数 = max(0, int(章节总数 or 0))
    if 章节总数 <= 0:
        return 0, 1
    批量章节数 = min(章节总数, max(1, 番茄正文最大批量章节数))
    批次数 = (章节总数 + 批量章节数 - 1) // 批量章节数
    动态并发数 = max(1, min(番茄正文最大动态并发数, 批次数))
    return 批量章节数, 动态并发数


def 获取番茄小说回复流(event: Any, 命令文本: str, 配置: Any = None):
    来源 = 提取直接番茄链接参数(命令文本) or 提取事件番茄链接(event)
    if 来源 is not None:
        # 只绑定本条标准单书分享，不从卡片、其他链接或事件原文借书名。
        推荐 = re.fullmatch(
            r"推荐一部好书\s*《([^《》<>\x00-\x1f]{1,80})》\s*(https?://\S+)",
            str(命令文本 or "").strip(), re.I,
        )
        书名 = 推荐[1].strip() if 推荐 and 推荐[2] == 来源 and "://" not in 推荐[1] else ""
        return 生成番茄下载回复流(event, 来源, 配置, 分享书名=书名)
    输入文本 = (
        命令文本,
        读取番茄字段(event, "message_str"),
        读取番茄字段(event, "raw_message"),
    )
    if any(是否番茄关键词搜索页链接(文本) for 文本 in 输入文本):
        return 番茄关键词搜索页提示回复流()
    return None


async def 番茄关键词搜索页提示回复流():
    yield "这是番茄搜索页链接，不是书籍详情页。请发送小说详情链接，或从找书结果中选择。"


async def 是否番茄一章短篇来源(命令文本: Any) -> bool:
    """识别短篇分享；短链需展开后才能区分普通书籍和短篇。"""
    文本 = str(命令文本 or "")
    if 提取番茄短篇编号(文本) or re.search(r"short-story-share|一章短篇", 文本, re.I):
        return True
    来源 = 提取直接番茄链接参数(文本)
    if not 来源 or not 番茄长读短链正则.search(来源):
        return False
    展开来源 = await 展开番茄短链(来源)
    return bool(提取番茄短篇编号(展开来源))


async def _查询番茄分享同名书(书名: str) -> str:
    """仅给出用户可确认的同名候选。搜索结果不能证明原短链指向哪本书。"""
    async with aiohttp.ClientSession() as session:
        结果 = await 搜索番茄畅听小说(session, 书名)
    候选 = {
        (书籍["book_id"], _番茄作者署名(书籍))
        for 行 in 结果["data"]["search_data"]
        for 书籍 in 提取番茄搜索书籍行(行)
        if html.unescape(书籍.get("book_name") or 书籍.get("title") or "").strip() == 书名
    }
    if len(候选) != 1:
        return ""
    编号, 作者 = 候选.pop()
    显示文字 = f"《{书名}》 · {作者}"
    # QQ 指令的 show 最多 100 字，不能截掉供用户核对的作者。
    if (not 作者 or 作者.casefold() in {"未知", "unknown"} or len(显示文字) > 100
            or not _番茄有效书籍编号(编号)):
        return ""
    async with 创建番茄正文HTTP客户端(1) as 客户端:
        详情 = await 异步获取番茄书籍详情(客户端, 编号)
    if (
        str(详情.get("book_id")) != 编号 or not _番茄关联资料为文字书(详情)
        or html.unescape(详情.get("book_name") or 详情.get("title") or "").strip() != 书名
        or _番茄作者署名(详情) != 作者
    ):
        return ""
    链接 = f"https://fanqienovel.com/page/{编号}"
    return 生成小说文字指令(链接, 显示文字)


async def _番茄短链不可用提示(书名: str, 剩余时间: float) -> str:
    提示 = "这条番茄分享链接暂不可用。"
    if not 书名:
        return 提示 + "请重新分享，或发送小说详情链接。"
    if 剩余时间 > 0:
        try:
            同名书 = await asyncio.wait_for(_查询番茄分享同名书(书名), min(6.0, 剩余时间))
            if 同名书:
                return 提示 + f"找到同名书，核对作者后可点击书名，发送链接下载。\n{同名书}"
        except Exception as 异常:
            logger.debug("番茄短链同名书查询失败：错误类型=%s", type(异常).__name__)
    return 提示 + 生成小说文字指令(f"番茄找书名 {书名}", "点击按书名查找") + "，或重新分享。"


async def 生成番茄下载回复流(
    event: Any,
    来源: str,
    配置: Any = None,
    找书候选: dict[str, Any] | None = None,
    *,
    分享书名: str = "",
):
    try:
        解析来源 = str(来源 or "").strip()
        if not 解析来源:
            yield "没有识别到番茄小说链接"
            return

        if 是否番茄短剧分享链接(解析来源):
            yield "这是番茄短剧视频链接，请发送小说详情或章节链接"
            return
        书籍编号 = 提取番茄书籍编号(解析来源)
        短篇编号 = 提取番茄短篇编号(解析来源)
        if not 书籍编号 and not 短篇编号 and 番茄长读短链正则.search(解析来源):
            截止 = time.monotonic() + 20
            解析来源 = await 展开番茄短链(解析来源)
            if 解析来源 is None:
                yield await _番茄短链不可用提示(分享书名, 截止 - time.monotonic())
                return
            if 是否番茄短剧分享链接(解析来源):
                yield "这是番茄短剧视频链接，请发送小说详情或章节链接"
                return
            书籍编号 = 提取番茄书籍编号(解析来源)
            短篇编号 = 提取番茄短篇编号(解析来源)
        if not 书籍编号 and not 短篇编号:
            yield "没有识别到番茄小说链接"
            return

        async with 创建番茄正文HTTP客户端(番茄正文最大动态并发数) as HTTP客户端:
            if 短篇编号:
                准备结果 = await 异步准备番茄短篇下载数据(
                    HTTP客户端, 解析来源, 短篇编号
                )
            else:
                准备结果 = await 异步准备番茄下载数据(HTTP客户端, 书籍编号, 找书候选)
            书籍编号 = str(准备结果.get("book_id") or 书籍编号 or "")
            if 准备结果.get("reason") == "non_text":
                yield "该作品暂无可下载的小说正文，请发送番茄小说文字版链接"
                return
            书籍信息 = 准备结果.get("book_info") or 默认番茄书籍信息(书籍编号)
            目录 = 准备结果.get("chapters") or []
            if not 目录:
                logger.warning(
                    f"番茄小说下载失败：书籍编号={书籍编号}, 错误=没有获取到章节目录"
                )
                yield 番茄下载失败提示
                return

            logger.info(
                f"番茄小说开始下载：书籍编号={书籍编号}, 书名={书籍信息.get('title')}, "
                f"作者={书籍信息.get('author')}, 章节数={len(目录)}"
            )
            yield 格式化番茄下载提示(书籍信息, len(目录))

            章节结果列表 = await 异步下载番茄全部章节(书籍编号, 目录, HTTP客户端)
        成功章节列表 = [项目 for 项目 in 章节结果列表 if 项目.get("success")]
        if len(成功章节列表) < len(目录):
            logger.warning(
                f"番茄小说下载失败：书籍编号={书籍编号}, "
                f"成功={len(成功章节列表)}, 总数={len(目录)}, 错误=章节正文不完整"
            )
            yield 番茄下载失败提示
            return

        文件名, 文件内容 = await _平台同步调用(生成番茄小说文件内容,书籍编号, 书籍信息, 目录, 章节结果列表)
        logger.info(
            f"番茄小说章节下载完成：书籍编号={书籍编号}, 书名={书籍信息.get('title')}, "
            f"成功={len(成功章节列表)}, 总数={len(目录)}, 文件大小={len(文件内容)}"
        )
        发送结果 = await 准备发送番茄文本文件(
            event,
            文件名,
            文件内容,
            配置,
            书名=书籍信息.get("title"),
            作者=书籍信息.get("author"),
        )
        if 发送结果.get("sent"):
            启动番茄百度后台上传并清理源文件(
                配置, 发送结果.get("source_cache_path"), 文件名
            )
            return
        降级文本 = str(发送结果.get("fallback_text") or "")
        if 降级文本:
            try:
                yield 降级文本
            finally:
                启动番茄百度后台上传并清理源文件(
                    配置, 发送结果.get("source_cache_path"), 文件名
                )
            return
        if not 发送结果.get("sent"):
            yield 番茄文件发送失败提示
    except Exception as 异常:
        logger.warning(
            f"番茄小说下载失败：来源={限制番茄日志文本(来源, 300)}, 错误={异常}"
        )
        yield 番茄下载失败提示


def 准备番茄下载数据同步(
    书籍编号: str,
    找书候选: dict[str, Any] | None = None,
) -> dict[str, Any]:
    原始书籍编号 = str(书籍编号 or "").strip()
    直接正文书籍元数据: dict[str, Any] = {}
    目录响应: Dict[str, Any] = {}
    try:
        item_ids = resolve_directory(原始书籍编号, 目录响应容器=目录响应)
    except Exception as 目录异常:
        try:
            真实书籍编号, 直接正文书籍元数据 = 解析番茄阅读章节书籍编号(原始书籍编号)
            if 真实书籍编号 == 原始书籍编号:
                raise RuntimeError("番茄阅读章节未映射到其他书籍编号")
            item_ids = resolve_directory(真实书籍编号, 目录响应容器=目录响应)
            书籍编号 = 真实书籍编号
            logger.debug(f"番茄小说目录回退成功：来源=阅读正文, 章节数={len(item_ids)}")
        except Exception as 直接正文异常:
            logger.warning(
                f"番茄畅听目录获取失败：书籍编号={原始书籍编号}, "
                f"错误={限制番茄日志文本(str(目录异常), 200)}, "
                f"直接正文错误={限制番茄日志文本(str(直接正文异常), 200)}"
            )
            raise 目录异常 from 直接正文异常

    详情: dict[str, Any] = {}
    try:
        详情 = book_detail(书籍编号)
    except Exception as 异常:
        logger.warning(f"番茄小说详情请求失败：书籍编号={书籍编号}, 错误={异常}")
    if not 详情 and 直接正文书籍元数据:
        详情 = 直接正文书籍元数据
    详情 = 补全番茄书籍展示元数据(书籍编号, 详情, 目录响应)
    if 是否番茄非文字作品(str(书籍编号), 详情):
        return {"book_id": str(书籍编号), "chapters": [], "reason": "non_text"}

    目录元数据 = 读取番茄目录元数据(书籍编号, item_ids)
    目录 = [
        {
            "id": str(item_id),
            "title": 获取番茄目录标题(目录元数据.get(str(item_id)) or {}, 序号),
            "index": 序号,
        }
        for 序号, item_id in enumerate(item_ids, start=1)
        if str(item_id or "").strip()
    ]
    书籍信息 = 规范化番茄书籍信息(书籍编号, 详情, len(目录))
    候选信息 = 找书候选 if isinstance(找书候选, dict) else {}
    详情字数 = _番茄详情字数(详情)
    候选字数 = 提取有效番茄字数(
        候选信息.get("word_count"),
        候选信息.get("word_number"),
        候选信息.get("words"),
    )
    if 详情字数 <= 0 and 候选字数 > 0 and str(候选信息.get("book_id")) == str(书籍编号):
        书籍信息["word_count"] = 格式化番茄字数(候选字数)
        详情字数 = 候选字数
    if 详情字数 <= 0:
        精确字数 = 获取番茄同书精确字数(
            书籍编号, 详情, len(目录),
            (获取番茄目录标题(目录元数据.get(章节["id"]) or {}, 0) for 章节 in 目录),
        )
        if 精确字数 > 0:
            书籍信息["word_count"] = 格式化番茄字数(精确字数)
    return {"book_id": 书籍编号, "book_info": 书籍信息, "chapters": 目录}


def 准备番茄短篇下载数据同步(来源: str, 短篇编号: str) -> dict[str, Any]:
    """读取短篇分享详情，并将关联章节交给统一正文下载链路。"""
    链接参数 = urllib.parse.parse_qs(urllib.parse.urlsplit(str(来源 or "")).query)

    def 读取参数(名称: str, 默认值: str = "") -> str:
        值列表 = 链接参数.get(名称) or []
        return str(值列表[0] if 值列表 else 默认值).strip()

    请求参数 = {
        "post_id": str(短篇编号),
        "forum_book_id": 读取参数("forum_book_id", "0"),
        "service_id": 读取参数("service_id", "0"),
        "source_type": 读取参数("source_type", "28"),
        "aid": 读取参数("aid", "1967"),
        "update_version_code": 读取参数("update_version_code", "72732"),
    }
    请求头 = {
        "User-Agent": DEFAULT_UA,
        "Accept": "application/json, text/plain, */*",
    }
    分享码 = 读取参数("share_code")
    if 分享码:
        请求头["share-code"] = 分享码
    阅读进度 = 读取参数("percent")
    if 阅读进度:
        请求头["percent"] = 阅读进度

    响应 = http_json(
        f"{番茄短篇详情地址}?{urllib.parse.urlencode(请求参数)}",
        headers=请求头,
        timeout=30,
        retries=2,
    )
    详情 = (响应 or {}).get("data") if isinstance(响应, dict) else None
    if not isinstance(详情, dict) or (响应 or {}).get("code") != 0:
        raise RuntimeError("番茄短篇详情接口未返回可下载内容")

    书籍编号 = str(详情.get("relate_book_id") or "").strip()
    章节编号 = str(详情.get("relate_item_id") or "").strip()
    if not re.fullmatch(r"\d{8,}", 书籍编号) or not re.fullmatch(r"\d{8,}", 章节编号):
        raise RuntimeError("番茄短篇详情未返回关联章节")

    作者信息 = 详情.get("user_info") if isinstance(详情.get("user_info"), dict) else {}
    标题 = 清理番茄网页文本(详情.get("title") or f"番茄短篇{短篇编号}")
    书籍信息 = {
        "book_id": 书籍编号,
        "title": 标题,
        "author": 清理番茄网页文本(作者信息.get("user_name") or "未知"),
        "status": "完结",
        "word_count": 格式化番茄字数(
            详情.get("total_word_num") or 详情.get("truncate_word_num") or ""
        ),
        "chapter_count": 1,
        "intro": "",
    }
    return {
        "book_id": 书籍编号,
        "book_info": 书籍信息,
        "chapters": [{"id": 章节编号, "title": 标题 or "第1章", "index": 1}],
    }


async def 异步准备番茄下载数据(
    client: Any,
    书籍编号: str,
    找书候选: dict[str, Any] | None = None,
) -> dict[str, Any]:
    original_id = str(书籍编号 or "").strip()
    reader_metadata: dict[str, Any] = {}
    directory_response: Dict[str, Any] = {}
    try:
        item_ids = await 异步解析番茄目录(client, original_id, 目录响应容器=directory_response)
    except Exception as directory_error:
        try:
            real_book_id, reader_metadata = await 异步解析番茄阅读章节书籍编号(
                client, original_id
            )
            if real_book_id == original_id:
                raise RuntimeError("番茄阅读章节未映射到其他书籍编号")
            item_ids = await 异步解析番茄目录(client, real_book_id, 目录响应容器=directory_response)
            书籍编号 = real_book_id
            logger.debug(f"番茄小说目录回退成功：来源=阅读正文, 章节数={len(item_ids)}")
        except Exception as reader_error:
            logger.warning(
                f"番茄畅听目录获取失败：书籍编号={original_id}, "
                f"错误={type(directory_error).__name__}, 直接正文错误={type(reader_error).__name__}"
            )
            raise directory_error from reader_error

    detail: dict[str, Any] = {}
    try:
        detail = await 异步获取番茄书籍详情(client, str(书籍编号))
    except Exception as exc:
        logger.warning(
            f"番茄小说详情请求失败：书籍编号={书籍编号}, 错误={type(exc).__name__}"
        )
    if not detail and reader_metadata:
        detail = reader_metadata
    detail = await 异步补全番茄书籍展示元数据(client, str(书籍编号), detail, directory_response)
    if 是否番茄非文字作品(str(书籍编号), detail):
        return {"book_id": str(书籍编号), "chapters": [], "reason": "non_text"}
    if (
        not detail
        or not (detail.get("book_name") or detail.get("title"))
        or not (detail.get("author") or detail.get("author_name"))
    ):
        logger.warning(f"番茄小说详情不完整：书籍编号={书籍编号}")
        raise RuntimeError("番茄小说详情不完整")

    metadata = await 异步读取番茄目录元数据(client, str(书籍编号), item_ids)
    catalog = [
        {
            "id": str(item_id),
            "title": 获取番茄目录标题(metadata.get(str(item_id)) or {}, index),
            "index": index,
        }
        for index, item_id in enumerate(item_ids, start=1)
        if str(item_id or "").strip()
    ]
    book_info = 规范化番茄书籍信息(str(书籍编号), detail, len(catalog))
    candidate = 找书候选 if isinstance(找书候选, dict) else {}
    detail_words = _番茄详情字数(detail)
    candidate_words = 提取有效番茄字数(
        candidate.get("word_count"),
        candidate.get("word_number"),
        candidate.get("words"),
    )
    if detail_words <= 0 and candidate_words > 0 and str(candidate.get("book_id")) == str(书籍编号):
        book_info["word_count"] = 格式化番茄字数(candidate_words)
        detail_words = candidate_words
    if detail_words <= 0:
        exact_words = await 异步获取番茄同书精确字数(
            client, str(书籍编号), detail, len(catalog),
            (获取番茄目录标题(metadata.get(chapter["id"]) or {}, 0) for chapter in catalog),
        )
        if exact_words > 0:
            book_info["word_count"] = 格式化番茄字数(exact_words)
    return {"book_id": str(书籍编号), "book_info": book_info, "chapters": catalog}


async def 异步准备番茄短篇下载数据(
    client: Any,
    来源: str,
    短篇编号: str,
) -> dict[str, Any]:
    link_params = urllib.parse.parse_qs(urllib.parse.urlsplit(str(来源 or "")).query)

    def 读取参数(name: str, default: str = "") -> str:
        values = link_params.get(name) or []
        return str(values[0] if values else default).strip()

    params = {
        "post_id": str(短篇编号),
        "forum_book_id": 读取参数("forum_book_id", "0"),
        "service_id": 读取参数("service_id", "0"),
        "source_type": 读取参数("source_type", "28"),
        "aid": 读取参数("aid", "1967"),
        "update_version_code": 读取参数("update_version_code", "72732"),
    }
    headers = {"User-Agent": DEFAULT_UA, "Accept": "application/json, text/plain, */*"}
    share_code = 读取参数("share_code")
    if share_code:
        headers["share-code"] = share_code
    percent = 读取参数("percent")
    if percent:
        headers["percent"] = percent
    response = await 异步番茄JSON请求(
        client,
        f"{番茄短篇详情地址}?{urllib.parse.urlencode(params)}",
        headers=headers,
        retries=2,
    )
    detail = response.get("data") if isinstance(response, dict) else None
    if not isinstance(detail, dict) or response.get("code") != 0:
        raise RuntimeError("番茄短篇详情接口未返回可下载内容")
    book_id = str(detail.get("relate_book_id") or "").strip()
    chapter_id = str(detail.get("relate_item_id") or "").strip()
    if not re.fullmatch(r"\d{8,}", book_id) or not re.fullmatch(r"\d{8,}", chapter_id):
        raise RuntimeError("番茄短篇详情未返回关联章节")
    author_info = (
        detail.get("user_info") if isinstance(detail.get("user_info"), dict) else {}
    )
    title = 清理番茄网页文本(detail.get("title") or f"番茄短篇{短篇编号}")
    return {
        "book_id": book_id,
        "book_info": {
            "book_id": book_id,
            "title": title,
            "author": 清理番茄网页文本(author_info.get("user_name") or "未知"),
            "status": "完结",
            "word_count": 格式化番茄字数(
                detail.get("total_word_num") or detail.get("truncate_word_num") or ""
            ),
            "chapter_count": 1,
            "intro": "",
        },
        "chapters": [{"id": chapter_id, "title": title or "第1章", "index": 1}],
    }


async def 异步下载番茄全部章节(
    书籍编号: str,
    目录: list[dict[str, Any]],
    HTTP客户端: Any = None,
) -> list[dict[str, Any]]:
    item_ids = [
        str(章节.get("id") or "").strip()
        for 章节 in 目录
        if str(章节.get("id") or "").strip()
    ]
    if not item_ids:
        return []
    总数 = len(item_ids)
    批量章节数, 动态并发数 = 计算番茄正文批量参数(总数)
    任务列表: list[tuple[int, int, str, list[str], str]] = []
    起始序号 = 1
    for 批次序号, 批次 in enumerate(batches(item_ids, 批量章节数), start=1):
        任务列表.append((批次序号, 起始序号, 书籍编号, list(批次), "auto"))
        起始序号 += len(批次)

    已完成 = 0
    下次进度 = max(1, (总数 + 番茄进度日志分段数 - 1) // 番茄进度日志分段数)
    结果按序号: dict[int, dict[str, Any]] = {}
    logger.info(
        f"番茄小说章节进度：书籍编号={书籍编号}, 已处理=0/{总数}, "
        f"处理百分比=0%, 成功=0, 失败=0, 批次数={len(任务列表)}, 批量章节数={批量章节数}, "
        f"并发数={动态并发数}, 解密并发数={min(番茄解密最大动态并发数, 总数)}, "
        f"HTTP会话复用={'开启' if FULL_MGET_HTTP_REUSE else 'off'}"
    )

    请求信号量 = asyncio.Semaphore(max(1, 动态并发数))
    解密并发数 = max(1, min(番茄解密最大动态并发数, 总数))
    解密信号量 = asyncio.Semaphore(解密并发数)
    解密执行器 = ThreadPoolExecutor(
        max_workers=解密并发数,
        thread_name_prefix="fanqie-decrypt",
    )

    async def 解密章节(参数: tuple[int, str, dict[str, Any], int]) -> dict[str, Any]:
        async with 解密信号量:
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(解密执行器, decrypt_item_worker, 参数)

    async def 请求批次(任务: tuple[int, int, str, list[str], str]) -> dict[str, Any]:
        批次序号, 起始序号, 请求书籍编号, 批次章节, 签名模式 = 任务
        started_at = time.perf_counter()
        results = await 异步下载番茄正文批次(
            HTTP客户端,
            请求信号量,
            请求书籍编号,
            批次章节,
            allow_split=True,
            sign_mode=签名模式,
        )
        ok = sum(1 for _item_id, info, _x, error in results if info and not error)
        fatal_error = next(
            (
                error
                for _item_id, _info, _x, error in results
                if isinstance(error, FullMgetBusinessError)
            ),
            None,
        )
        解密输入: list[tuple[int, str, dict[str, Any], int] | None] = []
        for 偏移, (item_id, 正文信息, 解密参数, 错误) in enumerate(results):
            if 错误 or not 正文信息:
                解密输入.append(None)
                continue
            解密输入.append(
                (
                    起始序号 + 偏移,
                    item_id,
                    正文信息,
                    解密参数 if 解密参数 is not None else 0,
                )
            )
        # HTTP 批次结束即提交解密，解密期间其他批次仍可继续占用 HTTP 连接。
        解密结果列表 = await asyncio.gather(
            *(解密章节(参数) for 参数 in 解密输入 if 参数 is not None)
        )
        return {
            "batch": 批次序号,
            "start": 起始序号,
            "end": 起始序号 + len(批次章节) - 1,
            "count": len(批次章节),
            "ok": ok,
            "fatal_error": str(fatal_error) if fatal_error else "",
            "elapsed": time.perf_counter() - started_at,
            "results": results,
            "decrypted_results": 解密结果列表,
        }

    async with AsyncExitStack() as stack:
        async def 关闭解密执行器() -> None:
            await _平台同步调用(
                解密执行器.shutdown,
                wait=True,
                cancel_futures=True,
            )

        stack.push_async_callback(关闭解密执行器)
        if HTTP客户端 is None:
            HTTP客户端 = await stack.enter_async_context(
                创建番茄正文HTTP客户端(动态并发数)
            )
        # 每个请求任务在收到批次后立即解密；gather 只等待全部结果，
        # 不再出现“所有 HTTP 请求完成后才开始解密”的串行屏障。
        批次结果列表 = await asyncio.gather(*(请求批次(任务) for 任务 in 任务列表))
        for 批次结果 in 批次结果列表:
            批次起始 = int(批次结果.get("start") or 1)
            批次数量 = int(批次结果.get("count") or 0)
            批次成功 = 0
            if 批次结果.get("fatal_error"):
                logger.warning(
                    f"番茄小说正文业务错误，停止拆分重试：书籍编号={书籍编号}, "
                    f"范围={批次起始}-{批次结果.get('end')}, 错误={限制番茄日志文本(str(批次结果.get('fatal_error')), 200)}"
                )
            原始结果 = list(批次结果.get("results") or [])
            解密结果列表 = list(批次结果.get("decrypted_results") or [])
            解密结果迭代器 = iter(解密结果列表)
            for 偏移, (item_id, 正文信息, _解密参数, 错误) in enumerate(原始结果):
                序号 = 批次起始 + 偏移
                原章节 = (
                    目录[序号 - 1]
                    if 0 <= 序号 - 1 < len(目录)
                    else {"title": f"第{序号}章"}
                )
                if 错误 or not 正文信息:
                    结果按序号[序号] = {
                        "index": 序号,
                        "id": item_id,
                        "title": 原章节.get("title") or f"第{序号}章",
                        "content": "",
                        "success": False,
                        "error": str(错误 or "no item_info"),
                    }
                    continue
                解密结果 = next(解密结果迭代器)
                解密标题 = 清理番茄网页文本(解密结果.get("title") or "")
                原目录标题 = 清理番茄网页文本(原章节.get("title") or "")
                if 解密标题 == f"第{序号}章" and 原目录标题 and 原目录标题 != 解密标题:
                    标题 = 原目录标题
                else:
                    标题 = 清理番茄网页文本(解密标题 or 原目录标题 or f"第{序号}章")
                正文 = 规范化番茄正文(解密结果.get("text") or "")
                成功 = (not 解密结果.get("error")) and 番茄章节信息返回成功(正文信息)
                if 成功:
                    批次成功 += 1
                    if not 正文.strip():
                        logger.debug(
                            f"番茄小说章节正文为空但接口返回成功，保留章节标题：书籍编号={书籍编号}, "
                            f"章节={序号}, 章节编号={item_id}, 书名={限制番茄日志文本(标题, 80)}"
                        )
                结果按序号[序号] = {
                    "index": 序号,
                    "id": item_id,
                    "title": 标题,
                    "content": 正文,
                    "success": 成功,
                    "error": 解密结果.get("error") or "",
                }
            已完成 += 批次数量
            if 已完成 >= 下次进度 or 已完成 >= 总数:
                百分比 = int(min(100, 已完成 * 100 / max(1, 总数)))
                当前成功 = sum(1 for 项目 in 结果按序号.values() if 项目.get("success"))
                logger.info(
                    f"番茄小说章节进度：书籍编号={书籍编号}, 已处理={min(已完成, 总数)}/{总数}, "
                    f"处理百分比={百分比}%, 成功={当前成功}, 失败={min(已完成, 总数) - 当前成功}, "
                    f"本批成功={批次成功}/{批次数量}"
                )
                下次进度 += max(
                    1,
                    (总数 + 番茄进度日志分段数 - 1) // 番茄进度日志分段数,
                )

    章节结果列表: list[dict[str, Any]] = []
    for 序号, 章节 in enumerate(目录, start=1):
        结果 = 结果按序号.get(序号)
        if 结果 is None:
            结果 = {
                "index": 序号,
                "id": 章节.get("id"),
                "title": 章节.get("title") or f"第{序号}章",
                "content": "",
                "success": False,
                "error": "missing result",
            }
        章节结果列表.append(结果)
    return 章节结果列表


def 提取有效番茄字数(*候选值: Any) -> int:
    """只接受接口给出的原始正整数总字数，展示用的“万字”值不作为精确数据。"""
    for 候选 in 候选值:
        if isinstance(候选, bool):
            continue
        if isinstance(候选, int) and 候选 > 0:
            return 候选
        if isinstance(候选, float) and 候选.is_integer() and 候选 > 0:
            return int(候选)
        文本 = str(候选 or "").strip().replace(",", "").replace(" ", "")
        if not 文本:
            continue
        匹配 = re.fullmatch(r"(\d+)(?:字)?", 文本)
        if not 匹配:
            continue
        try:
            字数 = int(匹配.group(1))
        except (TypeError, ValueError):
            continue
        if 字数 > 0:
            return 字数
    return 0


def 规范化番茄书籍信息(
    书籍编号: str, 详情: dict[str, Any], 章节数: int
) -> dict[str, Any]:
    详情 = 详情 if isinstance(详情, dict) else {}
    字数 = _番茄详情字数(详情)
    return {
        "book_id": 书籍编号,
        "title": 清理番茄网页文本(
            详情.get("book_name") or 详情.get("title") or f"番茄小说{书籍编号}"
        ),
        "author": 清理番茄网页文本(
            详情.get("author") or 详情.get("author_name") or "未知"
        ),
        "status": 获取番茄状态文本(详情),
        "word_count": 格式化番茄字数(字数),
        "chapter_count": 安全番茄整数(
            详情.get("chapter_number") or 详情.get("serial_count") or 章节数, 章节数
        ),
        "intro": 清理番茄网页文本(
            详情.get("abstract")
            or 详情.get("sub_abstract")
            or 详情.get("description")
            or ""
        ),
    }


def 默认番茄书籍信息(书籍编号: str) -> dict[str, Any]:
    return {
        "book_id": 书籍编号,
        "title": f"番茄小说{书籍编号}",
        "author": "未知",
        "status": "连载",
        "word_count": "未知",
        "chapter_count": 0,
        "intro": "",
    }


def 提取番茄末章状态标签(详情: dict[str, Any]) -> str:
    """仅认末章末尾的明确标签，不从普通章名推断完结。"""
    章名 = unicodedata.normalize("NFKC", 清理番茄网页文本(详情.get("last_chapter_title")))
    标签 = re.search(r"[（(【\[]((?:已)?完结|连载中)[）)】\]]$", 章名)
    if not 标签:
        return "未知"
    return "连载" if 标签.group(1) == "连载中" else "完结"


def 获取番茄状态文本(详情: dict[str, Any]) -> str:
    末章状态 = 提取番茄末章状态标签(详情)
    if 末章状态 != "未知":
        return 末章状态
    文本 = " ".join(
        str(详情.get(字段) or "")
        for 字段 in (
            "status",
            "status_text",
            "book_status_text",
            "creation_status_text",
        )
    ).casefold()
    if any(关键词 in 文本 for 关键词 in ("未完结", "尚未完结", "未完本")):
        return "连载"
    if any(
        关键词 in 文本
        for 关键词 in (
            "完结",
            "已完结",
            "完本",
            "终章",
            "大结局",
            "finished",
            "completed",
        )
    ):
        return "完结"
    if any(关键词 in 文本 for 关键词 in ("连载", "更新中", "ongoing", "serial")):
        return "连载"
    原始创作状态 = 详情.get("creation_status")
    if 原始创作状态 in (None, ""):
        原始创作状态 = 详情.get("status")
    创作状态 = str(原始创作状态 if 原始创作状态 is not None else "").strip().lower()
    if 创作状态 in ("0", "2"):
        return "完结"
    if 创作状态 in ("1", "3", "4"):
        return "连载"
    return "连载"


def 格式化番茄下载提示(书籍信息: dict[str, Any], 章节数: int) -> str:
    return "\n".join(
        [
            f"书名：{书籍信息.get('title') or '未知'}",
            f"作者：{书籍信息.get('author') or '未知'}",
            f"状态：{书籍信息.get('status') or '连载'}",
            f"章节：{章节数} 章",
            f"字数：{书籍信息.get('word_count') or '未知'}",
            "",
            "正在下载中请稍等.....",
        ]
    )


def 生成番茄小说文件内容(
    书籍编号: str,
    书籍信息: dict[str, Any],
    目录: list[dict[str, Any]],
    章节结果列表: list[dict[str, Any]],
) -> tuple[str, bytes]:
    文件名 = 生成番茄小说文件名(书籍编号, 书籍信息)
    内容列表 = [
        番茄文件声明,
        "",
        f"名称：{书籍信息.get('title') or f'番茄小说{书籍编号}'}",
        f"作者：{书籍信息.get('author') or '未知'}",
        f"状态：{书籍信息.get('status') or '连载'}",
        f"字数：{书籍信息.get('word_count') or '未知'}",
        f"书籍ID：{书籍编号}",
        f"章节数：{len(目录)}",
        "",
    ]
    简介 = str(书籍信息.get("intro") or "").strip()
    if 简介:
        内容列表.extend(["简介：", 简介, ""])
    for 章节 in 章节结果列表:
        if not 章节.get("success"):
            continue
        标题 = str(章节.get("title") or f"第{章节.get('index')}章")
        正文 = 去除章节正文重复标题(标题, 章节.get("content"))
        内容列表.append(标题)
        内容列表.append("")
        if 正文:
            内容列表.append(正文)
        内容列表.append("")
    return 文件名, 编码番茄TXT内容(内容列表)


def 生成番茄小说文件名(书籍编号: str, 书籍信息: dict[str, Any]) -> str:
    状态 = str(书籍信息.get("status") or "连载")
    书名 = 清理番茄文件名(书籍信息.get("title") or f"番茄小说{书籍编号}")
    作者 = 清理番茄文件名(书籍信息.get("author") or "未知")
    return f"[{状态}]书名：{书名} 作者：{作者}.txt"


def 编码番茄TXT内容(内容列表: list[str]) -> bytes:
    文本 = "\n".join(str(行) for 行 in 内容列表)
    文本 = 文本.replace("\r\n", "\n").replace("\r", "\n")
    return 文本.replace("\n", "\r\n").encode("utf-8")


async def 准备发送番茄文本文件(
    event: Any,
    文件名: str,
    文件内容: bytes,
    配置: Any = None,
    *,
    书名: Any = "",
    作者: Any = "",
) -> dict[str, Any]:
    logger.debug(f"番茄小说准备上传：文件={文件名}, 大小={len(文件内容)}")
    with 交付计时.阶段("写入缓存"):
        缓存路径 = await _平台缓存调用(写入番茄下载缓存文件, 文件名, 文件内容)
    logger.debug(f"番茄小说写入下载缓存：文件={缓存路径}, 大小={len(文件内容)}")
    if 小说网盘 is None:
        删除番茄缓存文件(缓存路径)
        return {
            "sent": False,
            "fallback_text": "",
            "source_cache_path": None,
            "error": "小说网盘模块未加载",
        }
    try:
        with 交付计时.阶段("网盘处理合计"):
            网盘结果 = await 小说网盘.上传小说并获取分享链接(配置, 缓存路径, 文件名)
        网盘名称 = str(网盘结果.get("provider") or "小说网盘")
        交付计时.设置网盘(网盘名称)
        if not 网盘结果.get("success"):
            logger.warning(
                f"番茄小说主网盘上传失败：网盘={网盘名称}, 文件={文件名}, 错误={网盘结果.get('error')}"
            )
            删除番茄缓存文件(缓存路径)
            return {
                "sent": False,
                "fallback_text": "",
                "source_cache_path": None,
                "error": str(网盘结果.get("error") or "小说网盘未启用"),
            }
        with 交付计时.阶段("QQ发送"):
            完成结果 = await 小说网盘.发送小说下载结果(
                event, 书名, 作者, 网盘结果
            )
        if 完成结果.get("sent"):
            logger.debug(
                f"番茄小说主网盘上传并发送完成按钮成功：网盘={网盘名称}, 文件={文件名}"
            )
            return {
                "sent": True,
                "fallback_text": "",
                "source_cache_path": 缓存路径,
                "error": "",
            }
        降级文本 = str(完成结果.get("fallback_text") or "")
        if 降级文本:
            return {
                "sent": False,
                "fallback_text": 降级文本,
                "source_cache_path": 缓存路径,
                "error": str(完成结果.get("error") or ""),
            }
        删除番茄缓存文件(缓存路径)
        return {
            "sent": False,
            "fallback_text": "",
            "source_cache_path": None,
            "error": str(完成结果.get("error") or "完成按钮发送失败"),
        }
    except Exception as 异常:
        logger.warning(
            f"番茄小说主网盘上传或完成消息发送失败：文件={文件名}, 错误={异常}"
        )
        删除番茄缓存文件(缓存路径)
        return {
            "sent": False,
            "fallback_text": "",
            "source_cache_path": None,
            "error": str(异常),
        }


def 启动番茄百度后台上传并清理源文件(
    配置: Any, 源缓存路径: Any, 文件名: str, 发送缓存路径: Any = None
) -> None:
    if not 源缓存路径:
        return

    async def 执行上传并清理() -> None:
        try:
            if 百度网盘 is not None:
                百度结果 = await 百度网盘.后台上传小说文件(配置, 源缓存路径, 文件名)
                if 百度结果.get("success"):
                    logger.debug(
                        f"番茄小说百度网盘后台上传成功：文件={文件名}, 文件编号={百度结果.get('file_id')}"
                    )
                elif 百度结果.get("skipped"):
                    logger.debug(
                        f"番茄小说百度网盘后台上传按状态规则跳过：文件={文件名}"
                    )
                elif 百度结果.get("enabled"):
                    logger.warning(
                        f"番茄小说百度网盘后台上传失败，不影响QQ发送：文件={文件名}, 错误={百度结果.get('error')}"
                    )
        except Exception as 异常:
            logger.warning(
                f"番茄小说百度网盘后台上传异常，不影响QQ发送：文件={文件名}, 错误={异常}"
            )
        finally:
            if str(源缓存路径) != str(发送缓存路径 or ""):
                删除番茄缓存文件(源缓存路径)

    try:
        asyncio.create_task(执行上传并清理())
    except RuntimeError:
        if str(源缓存路径) != str(发送缓存路径 or ""):
            删除番茄缓存文件(源缓存路径)


def 删除番茄缓存文件(缓存路径: Any) -> None:
    if not 缓存路径:
        return
    if not 文件缓存工具.删除小说缓存文件(缓存路径):
        logger.debug(f"番茄小说下载缓存仍在等待续传：文件={缓存路径}")
        return
    try:
        logger.debug(f"番茄小说下载缓存文件已删除：文件={缓存路径}")
    except Exception as 异常:
        logger.warning(f"番茄小说下载缓存文件删除失败：文件={缓存路径}, 错误={异常}")


def 写入番茄下载缓存文件(文件名: str, 文件内容: bytes) -> Path:
    for _缓存写入重试 in range(1000):
        try:
            番茄小说缓存目录.mkdir(parents=True, exist_ok=True)
            缓存路径 = 生成不冲突番茄缓存路径(文件名)
            文件缓存工具.独占写入小说缓存(缓存路径, 文件内容)
            文件缓存工具.标记小说缓存正在使用(缓存路径)
            return 缓存路径
        except 文件缓存工具.小说缓存文件已存在:
            continue
    raise RuntimeError("小说缓存文件名冲突")


def 生成不冲突番茄缓存路径(文件名: str) -> Path:
    安全文件名 = Path(清理番茄文件名(文件名)).name or "番茄小说.txt"
    if not 安全文件名.lower().endswith(".txt"):
        安全文件名 = f"{安全文件名}.txt"
    缓存路径 = 番茄小说缓存目录 / 安全文件名
    if not 缓存路径.exists():
        return 缓存路径
    后缀 = 缓存路径.suffix
    主名 = 缓存路径.stem
    for 序号 in range(1, 1000):
        候选路径 = 番茄小说缓存目录 / f"{主名}_{序号}{后缀}"
        if not 候选路径.exists():
            return 候选路径
    raise RuntimeError("小说缓存目录中同名文件过多")


def _番茄短链返回未找到(页面: bytes | bytearray) -> bool:
    # 只检查完整的小型错误对象，网页、无效 JSON 和推荐区里的 404 均不算。
    if len(页面) > 1024:
        return False
    try:
        return json.loads(页面) == {"message": "404 not found"}
    except (ValueError, RecursionError):
        return False


async def 展开番茄短链(来源: str) -> str | None:
    """仅在原短链明确返回未找到时返回 None，其他失败仍返回原地址。"""
    文本 = str(来源 or "").strip()
    if aiohttp is None:
        return 文本
    当前链接 = 文本
    官方短链 = 番茄长读短链正则.fullmatch(re.split(r"[?#]", 文本, maxsplit=1)[0]) is not None
    截止时间 = time.monotonic() + 20
    阶段 = "request"
    状态 = None
    原因 = "book_id_missing"
    错误类型 = "none"
    已访问: set[str] = set()
    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=20), headers={"User-Agent": DEFAULT_UA}
        ) as session:
            for _ in range(10):
                if 当前链接 in 已访问:
                    原因 = "redirect_loop"
                    break
                已访问.add(当前链接)
                剩余时间 = 截止时间 - time.monotonic()
                if 剩余时间 <= 0:
                    raise asyncio.TimeoutError
                阶段 = "request"
                状态 = None
                async with session.get(
                    当前链接,
                    allow_redirects=False,
                    timeout=aiohttp.ClientTimeout(total=剩余时间),
                ) as 响应:
                    状态 = 响应.status
                    if 状态 in {301, 302, 303, 307, 308}:
                        阶段 = "redirect"
                        位置 = 响应.headers.get("Location")
                        if not 位置:
                            原因 = "redirect_location_missing"
                            break
                        下一链接 = urllib.parse.urljoin(str(响应.url), 位置)
                        网址 = urllib.parse.urlsplit(下一链接)
                        主机 = (网址.hostname or "").lower()
                        if 网址.scheme not in {"http", "https"} or not any(
                            主机 == 域名 or 主机.endswith("." + 域名)
                            for 域名 in (
                                "fanqienovel.com", "changdunovel.com",
                                "fqnovel.com", "novelfm.com",
                            )
                        ):
                            原因 = "redirect_url_invalid"
                            break
                        # 官方 302 已明确短剧类型时，交给下载入口提示，不扫描视频页面。
                        if 是否番茄短剧分享链接(下一链接):
                            return 下一链接
                        # 官方 302 的 Location 已带编号，不必等待分享落地页加载。
                        if 提取番茄书籍编号(下一链接) or 提取番茄短篇编号(下一链接):
                            return 下一链接
                        当前链接 = 下一链接
                        continue
                    if 官方短链 and len(已访问) == 1 and 状态 in {404, 410}:
                        原因 = "short_link_not_found"
                        break
                    if 状态 >= 400:
                        原因 = "http_error"
                        break
                    最终链接 = str(响应.url)
                    if 是否番茄短剧分享链接(最终链接):
                        return 最终链接
                    if 提取番茄书籍编号(最终链接) or 提取番茄短篇编号(最终链接):
                        return 最终链接
                    阶段 = "read"
                    页面字节 = bytearray()
                    async for 数据块 in 响应.content.iter_chunked(65536):
                        页面字节.extend(数据块)
                        if len(页面字节) > 1024 * 1024:
                            原因 = "page_too_large"
                            break
                    else:
                        if (官方短链 and len(已访问) == 1 and 状态 == 200
                                and _番茄短链返回未找到(页面字节)):
                            原因 = "short_link_not_found"
                            break
                        页面文本 = 页面字节.decode(响应.charset or "utf-8", errors="ignore")
                        页面链接 = 提取番茄链接(页面文本)
                        if 页面链接:
                            return 页面链接
                        原因 = "book_id_missing"
                    break
            else:
                原因 = "redirect_limit"
    except asyncio.CancelledError:
        raise
    except Exception as 异常:
        错误类型 = type(异常).__name__
        if isinstance(异常, asyncio.TimeoutError):
            原因 = "timeout"
        elif isinstance(异常, aiohttp.ClientSSLError):
            原因 = "tls_error"
        elif isinstance(异常, aiohttp.ClientConnectionError):
            原因 = "connection_error"
        elif isinstance(异常, aiohttp.ClientPayloadError):
            原因 = "payload_error"
        else:
            原因 = "request_error"
    if 原因 == "short_link_not_found":
        logger.info("番茄短链暂不可用：原因=%s, HTTP状态=%s", 原因, 状态)
        return None
    logger.warning(
        f"番茄短链解析失败：阶段={阶段}, 原因={原因}, HTTP状态={状态 or 'none'}, "
        f"错误类型={错误类型}, 跳转次数={max(0, len(已访问) - 1)}"
    )
    return 文本


def 提取直接番茄链接参数(命令文本: str) -> str | None:
    文本 = str(命令文本 or "").strip()
    if not 文本:
        return None
    # 用户消息只从分享链接或卡片中识别来源；纯数字书籍 ID 仅由找书结果内部传递。
    return 提取番茄链接(文本) or None


def 提取事件番茄链接(event: Any) -> str | None:
    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        if 对象 is None:
            continue
        for 字段名 in ("message_str", "raw_message", "message"):
            链接 = 提取番茄链接(读取番茄字段(对象, 字段名))
            if 链接:
                return 链接
    return None


def 提取番茄链接(值: Any) -> str:
    if 值 is None:
        return ""
    if isinstance(值, (list, tuple, set)):
        for 子值 in 值:
            链接 = 提取番茄链接(子值)
            if 链接:
                return 链接
        return ""
    if isinstance(值, dict):
        for 子值 in 值.values():
            链接 = 提取番茄链接(子值)
            if 链接:
                return 链接
        return ""
    文本 = str(值)
    for 匹配 in 番茄链接正则.finditer(文本):
        链接 = 匹配.group(0).rstrip("`，。；;、")
        if 番茄域名正则.search(链接) and (
            提取番茄书籍编号(链接)
            or 提取番茄短篇编号(链接)
            or 番茄长读短链正则.search(链接)
            or 是否番茄短剧分享链接(链接)
        ):
            return 链接
    if 番茄域名正则.search(文本) and (提取番茄书籍编号(文本) or 提取番茄短篇编号(文本)):
        return 文本
    return ""


def 提取番茄书籍编号(文本: Any) -> str:
    原文 = str(文本 or "").strip()
    if not 原文:
        return ""
    if 是否番茄关键词搜索页链接(原文):
        return ""
    try:
        return resolve_book_id(原文)
    except ValueError:
        return ""


def 是否番茄短剧分享链接(文本: Any) -> bool:
    """仅识别官方已核实的短剧落地路径与 series 参数，不按泛视频字段猜类型。"""
    for 匹配 in 番茄链接正则.finditer(str(文本 or "")):
        try:
            地址 = urllib.parse.urlsplit(html.unescape(匹配.group(0)))
            主机 = (地址.hostname or "").lower().rstrip(".")
            if not (主机 == "changdunovel.com" or 主机.endswith(".changdunovel.com")):
                continue
            if 地址.path.rstrip("/") != "/ug/pages/video-list-share-novel":
                continue
            查询 = urllib.parse.parse_qs(地址.query)
            # 有明确小说/一章短篇字段的分享仍走既有下载流程。
            if any(
                re.fullmatch(r"\d{8,}", 值)
                for 键, 值列表 in 查询.items()
                if 键.lower() in {"book_id", "book-id", "bookid", "post_id", "post-id", "postid"}
                for 值 in 值列表
            ):
                continue
            if any(re.fullmatch(r"\d{8,}", 值) for 值 in 查询.get("video_series_id", [])):
                return True
        except ValueError:
            continue
    return False


def 是否番茄关键词搜索页链接(文本: Any) -> bool:
    for 匹配 in 番茄链接正则.finditer(str(文本 or "")):
        try:
            地址 = urllib.parse.urlsplit(匹配.group(0))
            主机 = (地址.hostname or "").lower().rstrip(".")
            if not (主机 == "fanqienovel.com" or 主机.endswith(".fanqienovel.com")):
                continue
            路径段 = [段 for 段 in 地址.path.split("/") if 段]
            if not 路径段 or 路径段[0].lower() != "keyword":
                continue
            查询 = urllib.parse.parse_qs(地址.query)
            if any(
                re.fullmatch(r"\d{8,}", str(值 or ""))
                for 字段, 数值 in 查询.items()
                if str(字段).lower() in {"book_id", "book-id", "bookid"}
                for 值 in 数值
            ):
                continue
            return True
        except ValueError:
            continue
    return False


def 提取番茄短篇编号(文本: Any) -> str:
    原文 = str(文本 or "").strip()
    if not 原文:
        return ""
    匹配 = re.search(r"(?:post[_-]?id|postId)=([0-9]{8,})", 原文, re.I)
    return 匹配.group(1) if 匹配 else ""


def 规范化番茄正文(正文: Any) -> str:
    文本 = str(正文 or "").replace("\r\n", "\n").replace("\r", "\n")
    文本 = re.sub(r"\n{3,}", "\n\n", 文本).strip()
    return 文本


def 格式化番茄字数(值: Any) -> str:
    return 格式化小说字数(提取有效番茄字数(值))


def 清理番茄网页文本(文本: Any) -> str:
    文本 = re.sub(r"<[^>]+>", "", str(文本 or ""))
    return html.unescape(文本).strip()


def 清理番茄文件名(文件名: Any) -> str:
    文本 = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(文件名 or "")).strip(" .")
    return 文本[:80] or "番茄小说"


def 安全番茄整数(值: Any, 默认值: int = 0) -> int:
    try:
        return int(float(str(值).strip()))
    except Exception:
        return 默认值


def 限制番茄日志文本(值: Any, 最大长度: int = 300) -> str:
    文本 = str(值 or "")
    return 文本 if len(文本) <= 最大长度 else 文本[:最大长度] + "..."


def 读取番茄字段(对象: Any, 字段名: str) -> Any:
    if 对象 is None:
        return None
    if isinstance(对象, dict):
        return 对象.get(字段名)
    return getattr(对象, 字段名, None)
