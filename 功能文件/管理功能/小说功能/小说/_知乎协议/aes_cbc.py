"""AES-128/192/256 CBC with no padding, implemented in Python's standard library.

This is separate from the APK's fixed Bangcle byte transform. Callers supply
ordinary AES key/IV bytes and perform any protocol-specific padding outside
this module. No native crypto provider, package, APK or data file is loaded.
The implementation is for protocol interoperability, not a constant-time
cryptographic service for processing attacker-timed operations.
"""
from __future__ import annotations

from functools import lru_cache


def _multiply(left: int, right: int) -> int:
    result = 0
    while right:
        if right & 1:
            result ^= left
        left = (left << 1) ^ (0x11B if left & 0x80 else 0)
        right >>= 1
    return result & 255


def _power(value: int, exponent: int) -> int:
    result = 1
    while exponent:
        if exponent & 1:
            result = _multiply(result, value)
        value = _multiply(value, value)
        exponent >>= 1
    return result


def _substitution(value: int) -> int:
    inverse = _power(value, 254) if value else 0
    result = inverse ^ 0x63
    for shift in range(1, 5):
        result ^= ((inverse << shift) | (inverse >> (8 - shift))) & 255
    return result


_SBOX = tuple(_substitution(value) for value in range(256))
_INVERSE = tuple(_SBOX.index(value) for value in range(256))


@lru_cache(maxsize=32)
def _round_keys(key: bytes) -> tuple[tuple[int, ...], ...]:
    if len(key) not in (16, 24, 32):
        raise ValueError("AES key must be 16, 24, or 32 bytes")
    count = len(key) // 4
    rounds = count + 6
    words = [list(key[index:index + 4]) for index in range(0, len(key), 4)]
    rcon = 1
    for index in range(count, 4 * (rounds + 1)):
        word = words[-1].copy()
        if index % count == 0:
            word = [_SBOX[value] for value in word[1:] + word[:1]]
            word[0] ^= rcon
            rcon = _multiply(rcon, 2)
        elif count == 8 and index % count == 4:
            word = [_SBOX[value] for value in word]
        words.append([left ^ right for left, right in zip(words[index - count], word)])
    return tuple(tuple(value for word in words[4 * index:4 * index + 4] for value in word)
                 for index in range(rounds + 1))


def _add_key(state: list[int], key: tuple[int, ...]) -> list[int]:
    return [left ^ right for left, right in zip(state, key)]


def _mix(state: list[int], inverse: bool = False) -> list[int]:
    output = []
    for offset in range(0, 16, 4):
        column = state[offset:offset + 4]
        if inverse:
            for row in range(4):
                output.append(_multiply(column[row], 14) ^ _multiply(column[(row + 1) % 4], 11)
                              ^ _multiply(column[(row + 2) % 4], 13) ^ _multiply(column[(row + 3) % 4], 9))
        else:
            total = column[0] ^ column[1] ^ column[2] ^ column[3]
            output.extend(column[row] ^ total ^ _multiply(column[row] ^ column[(row + 1) % 4], 2)
                          for row in range(4))
    return output


def _encrypt_block(data: bytes, keys: tuple[tuple[int, ...], ...]) -> bytes:
    state = _add_key(list(data), keys[0])
    for index in range(1, len(keys)):
        state = [_SBOX[value] for value in state]
        state = [state[(position + 4 * (position % 4)) % 16] for position in range(16)]
        if index != len(keys) - 1:
            state = _mix(state)
        state = _add_key(state, keys[index])
    return bytes(state)


def _decrypt_block(data: bytes, keys: tuple[tuple[int, ...], ...]) -> bytes:
    state = _add_key(list(data), keys[-1])
    for index in range(len(keys) - 2, -1, -1):
        state = [state[(position - 4 * (position % 4)) % 16] for position in range(16)]
        state = [_INVERSE[value] for value in state]
        state = _add_key(state, keys[index])
        if index:
            state = _mix(state, inverse=True)
    return bytes(state)


def _arguments(data: bytes, key: bytes, iv: bytes) -> tuple[bytes, tuple, bytes]:
    if not all(isinstance(value, (bytes, bytearray, memoryview)) for value in (data, key, iv)):
        raise TypeError("data, key and iv must be bytes-like")
    data, key, iv = bytes(data), bytes(key), bytes(iv)
    if len(iv) != 16:
        raise ValueError("AES CBC IV must contain exactly 16 bytes")
    if len(data) % 16:
        raise ValueError("AES CBC NoPadding data must be a multiple of 16 bytes")
    return data, _round_keys(key), iv


def encrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Encrypt block-aligned bytes with ordinary AES CBC; add no padding."""
    data, keys, previous = _arguments(data, key, iv)
    output = bytearray()
    for offset in range(0, len(data), 16):
        block = bytes(left ^ right for left, right in zip(data[offset:offset + 16], previous))
        previous = _encrypt_block(block, keys)
        output.extend(previous)
    return bytes(output)


def decrypt_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Decrypt block-aligned bytes with ordinary AES CBC; remove no padding."""
    data, keys, previous = _arguments(data, key, iv)
    output = bytearray()
    for offset in range(0, len(data), 16):
        block = data[offset:offset + 16]
        decoded = _decrypt_block(block, keys)
        output.extend(left ^ right for left, right in zip(decoded, previous))
        previous = block
    return bytes(output)
