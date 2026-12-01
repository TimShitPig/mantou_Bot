"""Source-ordered cached x-at-df-if reads over explicit Android adapters.

This reads an already supplied encrypted cache snapshot. It does not collect
device information, construct payloads or infer a remote URL configuration.
"""
from __future__ import annotations

from dataclasses import dataclass, field


class NullDeviceInfoStateError(RuntimeError):
    """Original device.e.f result is null at the d() invocation boundary."""


class NullAtomicReferenceError(RuntimeError):
    """Original device.e.f instance field is null before AtomicReference.get."""


class InvalidDeviceSnapshotError(TypeError):
    """Original AtomicReference result fails its String check-cast."""


class NullDeviceBytesError(RuntimeError):
    """Explicit getBytes adapter returned null before array-length."""


@dataclass
class DeviceInfoState:
    """Opaque instance f:AtomicReference observation; no cache initialization."""
    atomic_reference: object = field(default=None, repr=False)


def android_utf8_bytes(value: str) -> bytes:
    """Android UTF-8 String encoding, combining UTF-16 pairs, replacing lone units.

    The replacement byte for a malformed surrogate is '?' (0x3f). A valid
    supplied high/low pair first becomes one scalar, not two replacements.
    """
    if not isinstance(value, str):
        raise TypeError('UTF8 input must be nonnull text')
    text = str.encode(value, 'utf-16-le', 'surrogatepass').decode('utf-16-le', 'surrogatepass')
    return text.encode('utf-8', 'replace')


def _limit_message(length, limit):
    # Exact original format string; ASCII decimal default. A caller with an
    # Android non-ASCII-digit locale supplies the String.format adapter below.
    return '数据大小超过限制: %d bytes > %d bytes，返回空字符串' % (length, limit)


class CachedDeviceInfoProvider:
    """device.e.f/d/e$b.a default branch, with exactly one AtomicReference get.

    holder_provider() supplies DeviceInfoState or None. snapshot_provider(ref)
    models AtomicReference.get and returns raw text/None. logger(level,tag,text)
    models app.j.e or app.j.j; its result is ignored. utf8_encoder(text) can bind
    Android getBytes; limit_message_formatter(length,limit) can bind the exact
    Android String.format locale. Defaults use Android UTF8 and ASCII decimals.
    No exception is caught, and no output is cached or reread within a call.
    """
    def __init__(self, *, holder_provider, snapshot_provider, logger,
                 utf8_encoder=None, limit_message_formatter=None):
        for name, callback in (('holder_provider', holder_provider),
                               ('snapshot_provider', snapshot_provider), ('logger', logger)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        for name, callback in (('utf8_encoder', utf8_encoder),
                               ('limit_message_formatter', limit_message_formatter)):
            if callback is not None and not callable(callback):
                raise TypeError(name + ' must be callable or None')
        self._holder = holder_provider
        self._snapshot = snapshot_provider
        self._logger = logger
        self._encode = android_utf8_bytes if utf8_encoder is None else utf8_encoder
        self._format_limit = _limit_message if limit_message_formatter is None else limit_message_formatter

    def get(self) -> str:
        state = self._holder()
        if state is None:
            raise NullDeviceInfoStateError('device info holder is null')
        if not isinstance(state, DeviceInfoState):
            raise TypeError('holder_provider must return DeviceInfoState or None')
        reference = state.atomic_reference
        if reference is None:
            raise NullAtomicReferenceError('device info AtomicReference is null')
        snapshot = self._snapshot(reference)
        if snapshot is not None and not isinstance(snapshot, str):
            raise InvalidDeviceSnapshotError('device snapshot is not a String')
        if snapshot is None or str.__len__(snapshot) == 0:
            self._logger('e', 'DeviceCollectorManager', 'cachedEncryptedData is empty')
            return ''
        encoded = self._encode(snapshot)
        if encoded is None:
            raise NullDeviceBytesError('device snapshot bytes are null')
        if not isinstance(encoded, (bytes, bytearray)):
            raise TypeError('utf8_encoder must return bytes or bytearray')
        length = bytes.__len__(encoded) if isinstance(encoded, bytes) else bytearray.__len__(encoded)
        if length > 2000:
            message = self._format_limit(length, 2000)
            self._logger('j', 'DeviceCollectorManager', message)
            return ''
        return snapshot

    def __repr__(self):
        return 'CachedDeviceInfoProvider()'


class DeviceInfoHeaderProvider:
    """Explicit URL/debug/log boundaries around the original cached getter.

    URL matching and debug state are supplied observations, not inferred from
    the host or treated as recovered configuration algorithms. Global invokes
    matches_url first, cached_value unconditionally second, and only then uses
    the original-header/nonempty gates to decide whether to query debug/log.
    """
    def __init__(self, *, cached_provider, url_predicate, debug_enabled_provider, logger):
        if not isinstance(cached_provider, CachedDeviceInfoProvider):
            raise TypeError('cached_provider must be CachedDeviceInfoProvider')
        for name, callback in (('url_predicate', url_predicate),
                               ('debug_enabled_provider', debug_enabled_provider), ('logger', logger)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        self._cached = cached_provider
        self._predicate = url_predicate
        self._debug = debug_enabled_provider
        self._logger = logger

    def matches_url(self, url: str) -> bool:
        if not isinstance(url, str):
            raise TypeError('url must be explicit HttpUrl.toString text')
        matched = self._predicate(url)
        if type(matched) is not bool:
            raise TypeError('url_predicate must return bool')
        return matched

    def cached_value(self) -> str:
        return self._cached.get()

    def debug_enabled(self) -> bool:
        enabled = self._debug()
        if type(enabled) is not bool:
            raise TypeError('debug_enabled_provider must return bool')
        return enabled

    def log_header(self, value: str):
        """插件端固定关闭设备请求头日志；任何调试开关都不输出原值。"""
        return None

    def __repr__(self):
        return 'DeviceInfoHeaderProvider()'
