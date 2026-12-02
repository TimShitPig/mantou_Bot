"""Reader API decorators recovered from the saved Android 11.17 default path.

The context belongs to this client. Empty canvas cache and absent advertising
settings use the APK defaults; they do not describe another App's saved state.
Device IDs, DNS observations, page history and SDK tokens are not fabricated.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections.abc import Mapping
from collections import deque
import base64
import re
from types import MappingProxyType
import unicodedata
import threading
from urllib.parse import urlsplit
import uuid

from .runtime_user_agent import UserAgentProvider
from .runtime_network import NetworkTypeProvider
from .runtime_app_metadata import AppMetadataProvider
from .runtime_fingerprint import FingerprintHeaderProvider
from .runtime_identity import CloudIDProvider, AuthorizationProvider
from .runtime_device_info import DeviceInfoHeaderProvider


def _java_int(value: str) -> int:
    # Integer.parseInt iterates UTF-16 chars, accepts an ASCII sign and BMP
    # radix-10 digits, rejects whitespace and checks the signed 32-bit range.
    negative = value.startswith("-")
    digits = value[1:] if value.startswith(("-", "+")) else value
    if not digits:
        raise ValueError("invalid canvas version component")
    result = 0
    limit = 2147483648 if negative else 2147483647
    for char in digits:
        if ord(char) > 0xFFFF:
            raise ValueError("invalid canvas version component")
        try:
            digit = unicodedata.decimal(char)
        except ValueError:
            raise ValueError("invalid canvas version component") from None
        result = result * 10 + digit
        if result > limit:
            raise ValueError("canvas version component overflows Java int")
    return -result if negative else result


def _version_parts(value: str) -> list[str]:
    parts = value.split(".")
    # String.split(regex) drops trailing empty components.
    while parts and parts[-1] == "":
        parts.pop()
    return parts


def _compare_versions(left: str, right: str) -> int:
    for a, b in zip(_version_parts(left), _version_parts(right)):
        first, second = _java_int(a), _java_int(b)
        if first != second:
            return (first > second) - (first < second)
    # The APK compares only the shared prefix, not semantic versions.
    return 0


def format_ad_header(canvas_version: str | None = None, ad_preference: bool = False) -> str:
    if canvas_version is not None and not isinstance(canvas_version, str):
        raise TypeError("canvas_version must be a string or None")
    if type(ad_preference) is not bool:
        raise TypeError("ad_preference must be bool")
    if not canvas_version:
        version = "1.0"
    else:
        version = "5.1" if _compare_versions("5.1", canvas_version) > 0 else canvas_version
    return f"canvas_version:v={version};setting:cad={int(ad_preference)}"


def _valid_value(value):
    if not isinstance(value, str) or any(ord(c) < 32 and c != "\t" or ord(c) > 126 for c in value):
        raise ValueError("invalid API header value")


def _java_long(value: str) -> int:
    negative = value.startswith("-")
    digits = value[1:] if value.startswith(("-", "+")) else value
    if not digits:
        raise ValueError("invalid Java long")
    result = 0
    limit = 1 << 63 if negative else (1 << 63) - 1
    for char in digits:
        if ord(char) > 0xFFFF:
            raise ValueError("invalid Java long")
        try:
            digit = unicodedata.decimal(char)
        except ValueError:
            raise ValueError("invalid Java long") from None
        result = result * 10 + digit
        if result > limit:
            raise ValueError("Java long overflow")
    return -result if negative else result


def client_ip_to_long(client_ip: str | None) -> int:
    """Execute the recovered f7.a rules, including nonstandard IPv4 inputs.

    The APK parses four Java longs and shifts/adds with signed 64-bit wrapping.
    It does not validate each component as an octet. A strict IPv4 parser would
    change its behavior. This is for observed DNS client_ip, never source_ip.
    """
    if client_ip is not None and not isinstance(client_ip, str):
        raise TypeError("DNS client_ip must be a string or None")
    if not client_ip:
        return 0
    parts = _version_parts(client_ip)
    if len(parts) != 4:
        return 0
    try:
        a, b, c, d = (_java_long(part) for part in parts)
    except ValueError:
        return 0
    result = (a << 24) + (b << 16) + (c << 8) + d
    return (result + (1 << 63)) % (1 << 64) - (1 << 63)


class DnsClientIpCache:
    """In-memory equivalent of DNS e.q/c/d/e/f, with explicit observations.

    Empty events leave the cache alone. Every nonempty event updates the raw
    last value and converted long, even when conversion returns zero. IPv4 and
    IPv6 observations share that last long; there is no invented TTL/fallback.
    """
    def __init__(self):
        self._lock = threading.RLock()
        self._last = self._ipv4 = self._ipv6 = None
        self._long = 0
        self._observations = 0

    @property
    def last_client_ip_long(self) -> int:
        with self._lock:
            return self._long

    def _metadata(self):
        return {"has_client_ip": bool(self._last), "has_ipv4_observation": bool(self._ipv4),
                "has_ipv6_observation": bool(self._ipv6), "x_client_ri_available": self._long > 0,
                "observation_count": self._observations}

    def metadata(self) -> dict:
        """Return flags/counts only, without the observed IP or its numeric form."""
        with self._lock:
            return self._metadata()

    def record(self, client_ip: str | None, *, is_ipv6: bool = False) -> dict:
        if client_ip is not None and not isinstance(client_ip, str):
            raise TypeError("DNS client_ip must be a string or None")
        if type(is_ipv6) is not bool:
            raise TypeError("is_ipv6 must be bool")
        with self._lock:
            if client_ip:
                converted = client_ip_to_long(client_ip)
                self._last, self._long = client_ip, converted
                if is_ipv6:
                    self._ipv6 = client_ip
                else:
                    self._ipv4 = client_ip
                self._observations += 1
            return {"updated": bool(client_ip), **self._metadata()}


# Android's DNS provider holds static process state. Contexts use this cache
# by default; callers with a separate provider can explicitly supply its cache.
_DEFAULT_DNS_CLIENT_IP_CACHE = DnsClientIpCache()


SUGER_FIELD_ORDER = ("UDID", "ANDROID_ID", "VERCODEOFHMS", "VERCODEOFAG", "OAID_MSA", "OAID", "OAID_H",
    "COORD_LAT", "COORD_LNG", "COORD_TIMESTAMP", "LBS", "LBS_LENGTH", "LBS_TS", "X-AD-IPV4", "ALISUTS", "ALISBTS")
_SUGER_INPUTS = frozenset(SUGER_FIELD_ORDER) - {"LBS_LENGTH"}
_DOUBLE_TEXT = re.compile(r"(?:-?(?:[0-9]+\.[0-9]+(?:E-?[0-9]+)?|Infinity)|NaN)\Z")


def _java_string(value: str) -> str:
    # Canonicalize an explicit UTF-16 surrogate pair to its Unicode scalar;
    # preserve unpaired units for Java's later UTF-8 replacement behavior.
    return value.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass")


def _suger_object_text(value):
    if value is None:
        return None
    if isinstance(value, str):
        return _java_string(value)
    if type(value) is bool:
        return "true" if value else "false"
    if type(value) is int and -(1 << 63) <= value < (1 << 63):
        return str(value)
    raise TypeError("SUGER values require explicit Java text, bool or signed long")


def _suger_present(value):
    text = _suger_object_text(value)
    return text is not None and text != "" and text.lower() != "null"


def _suger_long(value, name):
    if type(value) is not int or not -(1 << 63) <= value < (1 << 63):
        raise TypeError(name + " must be an explicit signed long timestamp")


@dataclass(frozen=True)
class SugerState:
    """Explicit outputs of this client's enabled device/advertising providers.

    OAID values must already satisfy their provider feature gates. Coordinates
    are cached Java Double.toString text, with their original seconds timestamp;
    LBS_TS is the original milliseconds timestamp. No float conversion, current
    timestamp, device discovery or JNI token collection is inferred here.
    """
    values: Mapping = field(default_factory=dict, repr=False)
    app_mode: int = 0
    privacy_enabled: bool | None = None
    privacy_config_error: bool = False
    ad_ipv4_cache: str | None = field(default="0.0.0.0", repr=False)

    def __post_init__(self):
        if not isinstance(self.values, Mapping):
            raise TypeError("SUGER values must be an explicit mapping")
        copied = dict(self.values)
        if any(name not in _SUGER_INPUTS for name in copied):
            raise ValueError("unknown or derived SUGER input field")
        for value in copied.values():
            _suger_object_text(value)
        if type(self.app_mode) is not int or not -(1 << 31) <= self.app_mode < (1 << 31):
            raise TypeError("app_mode must be a Java int")
        if self.privacy_enabled is not None and type(self.privacy_enabled) is not bool:
            raise TypeError("privacy_enabled must be bool or None")
        if type(self.privacy_config_error) is not bool:
            raise TypeError("privacy_config_error must be bool")
        if self.ad_ipv4_cache is not None and not isinstance(self.ad_ipv4_cache, str):
            raise TypeError("ad_ipv4_cache must be explicit text or None")
        coords = ("COORD_LAT", "COORD_LNG", "COORD_TIMESTAMP")
        if any(name in copied and copied[name] is not None for name in coords):
            for name in coords[:2]:
                value = copied.get(name)
                if not isinstance(value, str) or not _DOUBLE_TEXT.fullmatch(value):
                    raise ValueError("coordinates require both cached Java Double.toString values")
            _suger_long(copied.get("COORD_TIMESTAMP"), "COORD_TIMESTAMP")
        lbs = copied.get("LBS")
        if lbs is not None and not isinstance(lbs, str):
            raise TypeError("LBS must be explicit text or None")
        if lbs:
            _suger_long(copied.get("LBS_TS"), "LBS_TS")
        for name in ("X-AD-IPV4", "ALISUTS", "ALISBTS"):
            if copied.get(name) is not None and not isinstance(copied[name], str):
                raise TypeError(name + " must be explicit text or None")
        object.__setattr__(self, "values", MappingProxyType(copied))


def _suger_privacy_blocked(state):
    # Absent configuration is false; the APK's config exception path is true.
    return state.app_mode == 1 and (state.privacy_config_error or state.privacy_enabled is True)


def _suger_raw(state):
    values = state.values
    selected = {name: values.get(name) for name in SUGER_FIELD_ORDER[:7]}
    lat, lng = values.get("COORD_LAT"), values.get("COORD_LNG")
    if lat is not None and lng is not None and (float(lat) != 0.0 or float(lng) != 0.0):
        for name in ("COORD_LAT", "COORD_LNG", "COORD_TIMESTAMP"):
            selected[name] = values[name]
    lbs = values.get("LBS")
    if lbs:
        selected["LBS"] = lbs
        selected["LBS_LENGTH"] = len(lbs.encode("utf-16-le", "surrogatepass")) // 2
        selected["LBS_TS"] = values["LBS_TS"]
    ipv4 = values.get("X-AD-IPV4", "0.0.0.0")
    if ipv4 == "0.0.0.0":
        ipv4 = state.ad_ipv4_cache
    if ipv4 != "0.0.0.0":
        selected["X-AD-IPV4"] = ipv4
    for name in ("ALISUTS", "ALISBTS"):
        value = values.get(name)
        if value is not None and value != "" and value != "-1":
            selected[name] = value
    return ";".join(name + "=" + _suger_object_text(selected[name])
                    for name in SUGER_FIELD_ORDER if name in selected and _suger_present(selected[name]))


class SugerProvider:
    """Memory-only explicit state and the APK's raw-string/Base64 cache."""
    def __init__(self, state: SugerState | None = None):
        self._lock = threading.RLock()
        self._state = None
        self._cloud_id = None
        self._raw = self._encoded = None
        self._encode_count = self._cache_hits = 0
        self.set_state(state)

    def __repr__(self):
        return "SugerProvider(explicit_state=" + str(self._state is not None) + ")"

    def set_state(self, state: SugerState | None):
        if state is not None and not isinstance(state, SugerState):
            raise TypeError("SUGER state must be SugerState or None")
        with self._lock:
            self._state = state

    def remember_cloud_id(self, cloud_id: str | None):
        if cloud_id is not None and not isinstance(cloud_id, str):
            raise TypeError("CloudID must be actual provider text or None")
        with self._lock:
            if not self._cloud_id and cloud_id:
                self._cloud_id = _java_string(cloud_id)

    def value(self, *, cloud_id: str | None = None) -> str | None:
        with self._lock:
            state = self._state
            if state is None or _suger_privacy_blocked(state):
                return None
            # The collector only reaches IdProvider after its privacy gate.
            # An existing nonempty request header never calls this collector.
            self.remember_cloud_id(cloud_id)
            if "UDID" not in state.values and self._cloud_id:
                values = {"UDID": self._cloud_id, **state.values}
                state = SugerState(values, state.app_mode, state.privacy_enabled,
                                   state.privacy_config_error, state.ad_ipv4_cache)
            raw = _suger_raw(state)
            if raw == self._raw:
                self._cache_hits += 1
                return self._encoded
            self._raw = raw
            self._encoded = base64.b64encode(raw.encode("utf-8", "replace")).decode("ascii")
            self._encode_count += 1
            return self._encoded

    def metadata(self):
        with self._lock:
            return {"has_explicit_state": self._state is not None,
                    "privacy_blocked": self._state is not None and _suger_privacy_blocked(self._state),
                    "has_cloud_id": bool(self._cloud_id), "has_encoded_value": bool(self._encoded),
                    "encode_count": self._encode_count, "cache_hits": self._cache_hits}


class NullPageIdError(RuntimeError):
    """A nonempty lookup reached a stored null ID, like String.equals on null."""


class PageContext:
    """Mutable page-ID reference corresponding to Za page.a's b/c/o field."""
    def __init__(self, page_id: str | None = None):
        self._lock = threading.RLock()
        self.page_id = page_id

    @property
    def page_id(self) -> str | None:
        with self._lock:
            return self._page_id

    @page_id.setter
    def page_id(self, value: str | None):
        if value is not None and not isinstance(value, str):
            raise TypeError("page_id must be actual page-event text or None")
        with self._lock:
            self._page_id = _java_string(value) if value is not None else None

    def set_page_id(self, value: str | None):
        self.page_id = value

    def __repr__(self):
        return "PageContext(has_page_id=" + str(bool(self.page_id)) + ")"


class RecentPageQueue:
    """Za's ten-entry page-link queue, retaining object references and repeats.

    This models addZaPage/getRecentPage only. The separate twenty-entry page
    cache, weak-page APIs and complete analytics lifecycle are not inferred.
    """
    CAPACITY = 10

    def __init__(self):
        self._lock = threading.RLock()
        self._pages = deque()
        self._recorded = 0

    def _metadata(self):
        recent = self._pages[-1] if self._pages else None
        return {"capacity": self.CAPACITY, "page_count": len(self._pages),
                "recorded_events": self._recorded, "has_recent_page": recent is not None,
                "has_recent_page_id": recent is not None and bool(recent.page_id)}

    def metadata(self) -> dict:
        """Flags and counts only; no page IDs or object identifiers."""
        with self._lock:
            return self._metadata()

    def add_page(self, page: PageContext | None) -> dict:
        if page is not None and not isinstance(page, PageContext):
            raise TypeError("page must be PageContext or None")
        with self._lock:
            updated = page is not None and bool(page.page_id)
            if updated:
                if len(self._pages) >= self.CAPACITY:
                    self._pages.popleft()
                self._pages.append(page)
                self._recorded += 1
            return {"updated": updated, **self._metadata()}

    def get_recent_page(self, query: str | None = None) -> PageContext | None:
        if query is not None and not isinstance(query, str):
            raise TypeError("page lookup must be text or None")
        query = _java_string(query) if query is not None else None
        with self._lock:
            if not self._pages:
                return None
            if not query:
                return self._pages[-1]
            for page in reversed(self._pages):
                stored = page.page_id
                if stored is None:
                    # Original getRecentPage calls stored.c().equals(query),
                    # unlike getRecentOffWeakPage. Do not silently skip null.
                    raise NullPageIdError("stored page_id is null during nonempty lookup")
                if stored == query:
                    return page
            return None


_DEFAULT_RECENT_PAGES = RecentPageQueue()


class MsIdSdkUnavailableError(RuntimeError):
    """An explicit SDK operation needs a real binding not present in Python."""


@dataclass(frozen=True)
class MsIdPolicy:
    """Explicit predicates read by gf.h/a, without inferred consent/login state."""
    runtime_flag: bool = False
    app_mode_is_3: bool = False
    optimise: bool = False

    def __post_init__(self):
        if any(type(value) is not bool for value in (self.runtime_flag, self.app_mode_is_3, self.optimise)):
            raise TypeError("MSID policy predicates must be bool")

    @property
    def blocked(self):
        return not (self.runtime_flag and self.app_mode_is_3)


class MsIdProvider:
    """gf's memory cache, explicit SDK lifecycle, and CloudID bridge cache.

    There is no implicit preference-file read, native SDK call or ID generator.
    cached_value must be actual cached/SDK data. Bindings supplied to explicit
    get_query_id operations must perform the real SDK calls in their context.
    Ordinary request headers only read cached_value; they never query the SDK.
    """
    def __init__(self, cached_value: str | None = None, cloud_id_value: str | None = None):
        self._lock = threading.RLock()
        self._init_lock = threading.RLock()
        self._cached = self._text(cached_value)
        self._cloud_id_msid = self._text(cloud_id_value)
        self._initialised = False
        self._init_attempts = self._query_attempts = self._sdk_failures = 0
        self._init_results = self._query_results = 0

    @staticmethod
    def _text(value):
        if value is not None and not isinstance(value, str):
            raise TypeError("MSID must be actual SDK/cache text or None")
        return _java_string(value) if value is not None else None

    @staticmethod
    def _policy(policy):
        if not isinstance(policy, MsIdPolicy):
            raise TypeError("MSID policy must be MsIdPolicy")
        return policy

    @staticmethod
    def _binding(value, name):
        if not callable(value):
            raise MsIdSdkUnavailableError("real MSID SDK binding unavailable: " + name)

    @property
    def cached_value(self) -> str | None:
        with self._lock:
            return self._cached

    def _bridge(self, notify_cloud_id=None):
        # gf.t fills CloudIDHelper.e only while it is empty. P stores first,
        # then posts its nonempty event; exceptions do not undo that store.
        with self._lock:
            value = self._cached
            changed = bool(value) and not self._cloud_id_msid
            if changed:
                self._cloud_id_msid = value
        if changed and notify_cloud_id is not None:
            notify_cloud_id(value)

    def initialise(self, policy: MsIdPolicy, *, initialise_sdk=None, configure_sdk=None, after_init=None) -> bool:
        policy = self._policy(policy)
        if policy.blocked:
            return False
        with self._init_lock:
            with self._lock:
                if self._initialised:
                    return True
            self._binding(initialise_sdk, "initialise_sdk")
            self._binding(configure_sdk, "configure_sdk")
            with self._lock:
                self._init_attempts += 1
            try:
                initialise_sdk(True)
                for name in ("pkglist", "cdlmt", "wifi"):
                    configure_sdk(name, "1")  # Integer return codes are ignored.
                with self._lock:
                    self._initialised = True
                if after_init is not None:
                    after_init()
                return True
            except Exception:
                with self._lock:
                    self._sdk_failures += 1
                return False

    def get_query_id(self, policy: MsIdPolicy, *, initialise_sdk=None, configure_sdk=None,
                     query_sdk=None, notify_cloud_id=None, after_init=None) -> str | None:
        policy = self._policy(policy)
        if policy.blocked:
            return ""
        value = self.cached_value
        if policy.optimise:
            return value if value else ""
        if not value:
            if not self.initialise(policy, initialise_sdk=initialise_sdk, configure_sdk=configure_sdk, after_init=after_init):
                return ""
            self._binding(query_sdk, "query_sdk")
            with self._lock:
                self._query_attempts += 1
            try:
                # Main.getQueryID's synchronous wrapper passes true, not false.
                result = self._text(query_sdk(True))
                with self._lock:
                    self._cached = result
            except Exception:
                with self._lock:
                    self._sdk_failures += 1
        # This lies outside the SDK query catch in gf.a.
        self._bridge(notify_cloud_id)
        return self.cached_value

    def sdk_init_result(self, value: str | None, *, notify_cloud_id=None, report=None) -> dict:
        value = self._text(value)
        with self._lock:
            self._cached = value
            self._init_results += 1
        self._bridge(notify_cloud_id)
        if report is not None:
            report(value)
        # gf.m has no direct ShuMengIdSp write.
        return self.metadata()

    def sdk_query_result(self, value: str | None, *, notify_cloud_id=None, report=None,
                         persist=None, callback=None) -> dict:
        value = self._text(value)
        with self._lock:
            self._cached = value
            self._query_results += 1
        self._bridge(notify_cloud_id)
        if report is not None:
            report(value)
        if persist is not None:
            persist(value)
        if callback is not None:
            callback(value)
        return self.metadata()

    def metadata(self) -> dict:
        with self._lock:
            return {"has_cached_value": bool(self._cached), "initialised": self._initialised,
                    "has_cloud_id_bridge_value": bool(self._cloud_id_msid),
                    "initialisation_attempts": self._init_attempts, "query_attempts": self._query_attempts,
                    "sdk_failures": self._sdk_failures, "init_results": self._init_results,
                    "query_results": self._query_results}

    def __repr__(self):
        return "MsIdProvider(has_cached_value=" + str(bool(self.cached_value)) + ")"


_DEFAULT_MSID_PROVIDER = MsIdProvider()


@dataclass(frozen=True)
class RequestSignalState:
    """Explicit cached SPI outputs; no WiFi, location or ID is collected here.

    None models an unavailable provider/cache field. Location values are the
    provider's original strings, not coordinates converted or rounded here.
    """
    ssidkey: str | None = field(default=None, repr=False)
    bssidkey: str | None = field(default=None, repr=False)
    longitude: str | None = field(default=None, repr=False)
    latitude: str | None = field(default=None, repr=False)
    oaid: str | None = field(default=None, repr=False)

    def __post_init__(self):
        for name in ("ssidkey", "bssidkey", "longitude", "latitude", "oaid"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(name + " must be explicit provider text or None")


@dataclass(frozen=True)
class GlobalRuntimeHeaders:
    """Explicit outputs or recovered lazy ai.a(Context)/mj.a.c() providers.

    An absent state leaves this recovered subset disabled. Within a supplied
    state, None models a null provider result and fails only if that header is
    written. Providers consume explicit Android/configuration adapters rather
    than collecting host device data. Network text is distinct from Unicom's
    network_type_code. An output and provider for the same field are exclusive.
    """
    user_agent: str | None = field(default=None, repr=False)
    network_type: str | None = field(default=None, repr=False)
    user_agent_provider: UserAgentProvider | None = field(default=None, repr=False)
    network_type_provider: NetworkTypeProvider | None = field(default=None, repr=False)
    app_metadata_provider: AppMetadataProvider | None = field(default=None, repr=False)
    fingerprint_header_provider: FingerprintHeaderProvider | None = field(default=None, repr=False)
    cloud_id_provider: CloudIDProvider | None = field(default=None, repr=False)
    authorization_provider: AuthorizationProvider | None = field(default=None, repr=False)
    device_info_provider: DeviceInfoHeaderProvider | None = field(default=None, repr=False)

    def __post_init__(self):
        for name in ("user_agent", "network_type"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(name + " must be explicit provider text or None")
        if self.user_agent_provider is not None:
            if not isinstance(self.user_agent_provider, UserAgentProvider):
                raise TypeError("user_agent_provider must be UserAgentProvider or None")
            if self.user_agent is not None:
                raise ValueError("choose user_agent or user_agent_provider")
        if self.network_type_provider is not None:
            if not isinstance(self.network_type_provider, NetworkTypeProvider):
                raise TypeError("network_type_provider must be NetworkTypeProvider or None")
            if self.network_type is not None:
                raise ValueError("choose network_type or network_type_provider")
        if self.app_metadata_provider is not None and not isinstance(self.app_metadata_provider, AppMetadataProvider):
            raise TypeError("app_metadata_provider must be AppMetadataProvider or None")
        if self.fingerprint_header_provider is not None and not isinstance(self.fingerprint_header_provider, FingerprintHeaderProvider):
            raise TypeError("fingerprint_header_provider must be FingerprintHeaderProvider or None")
        if self.cloud_id_provider is not None and not isinstance(self.cloud_id_provider, CloudIDProvider):
            raise TypeError("cloud_id_provider must be CloudIDProvider or None")
        if self.authorization_provider is not None and not isinstance(self.authorization_provider, AuthorizationProvider):
            raise TypeError("authorization_provider must be AuthorizationProvider or None")
        if self.device_info_provider is not None and not isinstance(self.device_info_provider, DeviceInfoHeaderProvider):
            raise TypeError("device_info_provider must be DeviceInfoHeaderProvider or None")


class AdPreviewProvider:
    """Memory-only input corresponding to the App's static preview String."""

    def __init__(self, value: str | None = None):
        self._lock = threading.RLock()
        self._value = None
        self.update(value)

    def __repr__(self):
        with self._lock:
            return "AdPreviewProvider(value_present=" + str(self._value is not None) + ")"

    def value(self) -> str | None:
        with self._lock:
            return self._value

    def update(self, value: str | None):
        if value is not None and not isinstance(value, str):
            raise TypeError("ad preview value must be a string or None")
        with self._lock:
            # y.g stores the supplied String, without URL parsing or trimming.
            self._value = value


_DEFAULT_AD_PREVIEW_PROVIDER = AdPreviewProvider()


@dataclass(frozen=True)
class ApiRequestContext:
    """Explicit state for this client's recovered Reader providers."""
    canvas_version: str | None = None
    ad_preference: bool = False
    dns_client_ip_cache: DnsClientIpCache | None = None
    suger_provider: SugerProvider | None = None
    recent_pages: RecentPageQueue | None = None
    msid_provider: MsIdProvider | None = None
    # Explicit provider results, not a claim about another App's state.
    explore_enabled: bool = False
    unicom_free: bool = False
    network_type_code: int | None = None
    request_signals: RequestSignalState | None = field(default=None, repr=False)
    global_runtime_headers: GlobalRuntimeHeaders | None = field(default=None, repr=False)
    ad_preview_provider: AdPreviewProvider | None = field(default=None, repr=False)

    def __post_init__(self):
        _valid_value(format_ad_header(self.canvas_version, self.ad_preference))
        if self.ad_preview_provider is not None and not isinstance(self.ad_preview_provider, AdPreviewProvider):
            raise TypeError("ad_preview_provider must be AdPreviewProvider or None")
        if self.dns_client_ip_cache is not None and not isinstance(self.dns_client_ip_cache, DnsClientIpCache):
            raise TypeError("dns_client_ip_cache must be DnsClientIpCache or None")
        if self.suger_provider is not None and not isinstance(self.suger_provider, SugerProvider):
            raise TypeError("suger_provider must be SugerProvider or None")
        if self.recent_pages is not None and not isinstance(self.recent_pages, RecentPageQueue):
            raise TypeError("recent_pages must be RecentPageQueue or None")
        if self.msid_provider is not None and not isinstance(self.msid_provider, MsIdProvider):
            raise TypeError("msid_provider must be MsIdProvider or None")
        if type(self.explore_enabled) is not bool:
            raise TypeError("explore_enabled must be bool")
        if type(self.unicom_free) is not bool:
            raise TypeError("unicom_free must be bool")
        if self.network_type_code is not None:
            if type(self.network_type_code) is not int:
                raise TypeError("network_type_code must be a Java int or None")
            if not -(1 << 31) <= self.network_type_code < (1 << 31):
                raise ValueError("network_type_code is outside the Java int range")
        if self.unicom_free and self.network_type_code is None:
            raise ValueError("enabled unicom_free requires an explicit network_type_code")
        if self.request_signals is not None and not isinstance(self.request_signals, RequestSignalState):
            raise TypeError("request_signals must be RequestSignalState or None")
        if self.global_runtime_headers is not None and not isinstance(self.global_runtime_headers, GlobalRuntimeHeaders):
            raise TypeError("global_runtime_headers must be GlobalRuntimeHeaders or None")


def _dns_cache(context: ApiRequestContext) -> DnsClientIpCache:
    return context.dns_client_ip_cache if context.dns_client_ip_cache is not None else _DEFAULT_DNS_CLIENT_IP_CACHE


def _recent_pages(context: ApiRequestContext) -> RecentPageQueue:
    return context.recent_pages if context.recent_pages is not None else _DEFAULT_RECENT_PAGES


def _msid_provider(context: ApiRequestContext) -> MsIdProvider:
    return context.msid_provider if context.msid_provider is not None else _DEFAULT_MSID_PROVIDER


class ApiHeaderMap(dict):
    """String mapping plus ordered extra fields for the stdlib transport.

    Custom transports can inspect extra_header_fields. Converting to a plain
    dict loses those extra occurrences. Only the recovered append headers
    are permitted here; HTTP framing headers cannot be duplicated via this API.
    """
    def __init__(self, headers, extra_header_fields=()):
        super().__init__(headers)
        extras = []
        for name, value in extra_header_fields:
            if name not in ("X-AD", "X-B3-Traceid", "X-Client-Ri", "X-MS-ID"):
                raise ValueError("unsupported repeated API header")
            _valid_value(value)
            extras.append((name, value))
        self.extra_header_fields = tuple(extras)

    @classmethod
    def _from_ordered_fields(cls, fields):
        """Keep the legacy first-value view and the complete wire sequence."""
        result = cls({})
        fields = tuple(fields)
        seen, extras = set(), []
        for name, value in fields:
            lowered = name.lower()
            if lowered in seen:
                _valid_value(value)
                extras.append((name, value))
            else:
                result[name] = value
                seen.add(lowered)
        result.extra_header_fields = tuple(extras)
        result.wire_header_items = fields
        return result


def apply_request_signal_headers(headers, state: RequestSignalState | None = None, *, sse: bool = False):
    """Global.a's non-SSE signal writes, including its SSID-only fallback.

    The caller supplies provider results. The independent helper has no URL
    gate: the APK tests the request's SSE family tag. Only the all-zero UUID
    is specially cleared from OAID; no UUID syntax validation is invented.
    """
    if state is not None and not isinstance(state, RequestSignalState):
        raise TypeError("state must be RequestSignalState or None")
    if type(sse) is not bool:
        raise TypeError("sse must be bool")
    from .app_protocol import _ordered_header_items, SignedHeaderMap
    ordered = _ordered_header_items(headers)
    fields = list(ordered) if ordered is not None else list(headers.items()) + list(
        headers.extra_header_fields if isinstance(headers, ApiHeaderMap) else ())
    if not sse:
        if state is None:
            state = RequestSignalState()
        names = ("ssidkey", "bssidkey", "longitude", "latitude", "oaid")
        values = []
        for name in names:
            value = getattr(state, name)
            # Java String.trim removes U+0000..U+0020, not Unicode whitespace.
            value = "" if value is None else value.strip("".join(map(chr, range(33))))
            if name == "oaid" and value == "00000000-0000-0000-0000-000000000000":
                value = ""
            values.append(value)
        for name, value in zip(names, values):
            try:
                _valid_value(value)
            except ValueError:
                if name != "ssidkey":
                    raise
                value = ""
            fields = [(key, old) for key, old in fields if key.lower() != name]
            fields.append((name, value))
    if isinstance(headers, ApiHeaderMap):
        return ApiHeaderMap._from_ordered_fields(fields)
    if ordered is not None:
        return SignedHeaderMap(fields)
    return dict(fields)


def apply_global_conditional_headers(headers, context: ApiRequestContext | None = None, *, api_family: bool = True,
                                     url: str | None = None):
    """Recovered Global.c and selected Global.a writes; no helper URL test.

    Global registers Unicom for every family and explore for API-family only.
    The saved 11.17 build has DIMENSION=none and preference default=false, so
    both explicit provider switches default off. Code 0 still satisfies != 1.
    An explicit GlobalRuntimeHeaders enables Global.a's unconditional UA and
    original-request-empty network writes. An app_metadata_provider additionally
    enables the six original-request-empty metadata writes in source order.
    A fingerprint_header_provider then reads 82 and 81 separately, overwriting
    existing fields only for nonempty raw outputs, without a TFraud gate.
    A cloud_id_provider next reads the cached ordinary CloudID and overwrites
    x-udid on raw nonempty output. An authorization_provider is consulted only
    when the last original Authorization value is null/empty, after CloudID.
    A device_info_provider then evaluates the supplied URL and reads its cached
    snapshot unconditionally. URL match, an empty original x-at-df-if and a
    nonempty snapshot gate debug/log/header work, before the later signal tail.
    Inputs represent OkHttp-stored header values, before these writes.
    """
    if context is None:
        context = ApiRequestContext()
    if not isinstance(context, ApiRequestContext):
        raise TypeError("api_context must be ApiRequestContext or None")
    if type(api_family) is not bool:
        raise TypeError("api_family must be bool")
    from .app_protocol import _ordered_header_items, SignedHeaderMap
    ordered = _ordered_header_items(headers)
    fields = list(ordered) if ordered is not None else list(headers.items()) + list(
        headers.extra_header_fields if isinstance(headers, ApiHeaderMap) else ())
    original_fields = tuple(fields)
    if context.unicom_free and context.network_type_code != 1:
        fields = [(name, value) for name, value in fields if name.lower() != "x-traffic-free"]
        fields.append(("X-Traffic-Free", "unicom"))
    runtime = context.global_runtime_headers if api_family else None
    if runtime is not None:
        user_agent = (runtime.user_agent_provider.get() if runtime.user_agent_provider is not None
                      else runtime.user_agent)
        _valid_value(user_agent)
        fields = [(name, value) for name, value in fields if name.lower() != "user-agent"]
        fields.append(("User-Agent", user_agent.strip(" \t")))
    metadata = runtime.app_metadata_provider if runtime is not None else None

    def write_metadata(name, method):
        nonlocal fields
        existing = next((value for key, value in reversed(original_fields)
                         if key.lower() == name), None)
        if existing is None or existing == "":
            value = getattr(metadata, method)()
            _valid_value(value)
            fields = [(key, text) for key, text in fields if key.lower() != name]
            fields.append((name, value.strip(" \t")))

    if metadata is not None:
        write_metadata("x-api-version", "api_version")
        write_metadata("x-app-version", "app_version")
    if api_family and context.explore_enabled:
        existing = next((value for name, value in reversed(original_fields)
                         if name.lower() == "x-explore-version"), None)
        # Request.header reads the last stored value; TextUtils does not trim.
        # Ordinary Builder insertion trims separately, before this boundary.
        if existing is None or existing == "":
            fields = [(name, value) for name, value in fields if name.lower() != "x-explore-version"]
            fields.append(("x-explore-version", "1.0"))
    if metadata is not None:
        write_metadata("x-app-za", "app_za")
        write_metadata("x-app-bundleid", "bundle_id")
        write_metadata("x-app-flavor", "flavor")
        write_metadata("x-app-build", "app_build")
    if runtime is not None:
        existing = next((value for name, value in reversed(original_fields)
                         if name.lower() == "x-network-type"), None)
        if existing is None or existing == "":
            network_type = (runtime.network_type_provider.get() if runtime.network_type_provider is not None
                            else runtime.network_type)
            _valid_value(network_type)
            fields = [(name, value) for name, value in fields if name.lower() != "x-network-type"]
            fields.append(("x-network-type", network_type.strip(" \t")))
        fingerprint = runtime.fingerprint_header_provider
        if fingerprint is not None:
            for name, method in (("X-ZST-82", "zst82"), ("X-ZST-81", "zst81")):
                value = getattr(fingerprint, method)()
                # TextUtils.isEmpty checks the raw value; SP/HTAB-only strings
                # enter Builder.header and become an explicitly empty field.
                if value is not None and value != "":
                    _valid_value(value)
                    fields = [(key, text) for key, text in fields if key.lower() != name.lower()]
                    fields.append((name, value.strip(" \t")))
        if runtime.cloud_id_provider is not None:
            value = runtime.cloud_id_provider.get()
            if value is not None and value != "":
                _valid_value(value)
                fields = [(key, text) for key, text in fields if key.lower() != "x-udid"]
                fields.append(("x-udid", value.strip(" \t")))
        if runtime.authorization_provider is not None:
            existing = next((value for key, value in reversed(original_fields)
                             if key.lower() == "authorization"), None)
            if existing is None or existing == "":
                value = runtime.authorization_provider.get()
                _valid_value(value)
                fields = [(key, text) for key, text in fields if key.lower() != "authorization"]
                fields.append(("Authorization", value.strip(" \t")))
        device_info = runtime.device_info_provider
        if device_info is not None:
            existing = next((value for key, value in reversed(original_fields)
                             if key.lower() == "x-at-df-if"), None)
            matched = device_info.matches_url(url)
            value = device_info.cached_value()
            if matched and (existing is None or str.__len__(existing) == 0) and value is not None and str.__len__(value) != 0:
                if device_info.debug_enabled():
                    device_info.log_header(value)
                raw_text = "".join((value,))
                _valid_value(raw_text)
                fields = [(key, text) for key, text in fields if key.lower() != "x-at-df-if"]
                fields.append(("x-at-df-if", str.strip(raw_text, " \t")))
    if isinstance(headers, ApiHeaderMap):
        return ApiHeaderMap._from_ordered_fields(fields)
    if ordered is not None:
        return SignedHeaderMap(fields)
    return dict(fields)


def apply_page_header(url: str, headers, recent_pages: RecentPageQueue):
    """Global.b's literal host suffix and nonempty recent-page replacement.

    URLs at this boundary already follow the caller's HTTP URL canonicalization
    contract. This function neither resolves a host nor generates a page ID.
    """
    if not isinstance(recent_pages, RecentPageQueue):
        raise TypeError("recent_pages must be RecentPageQueue")
    from .app_protocol import _ordered_header_items
    result = dict(headers)
    extras = headers.extra_header_fields if isinstance(headers, ApiHeaderMap) else ()
    ordered = _ordered_header_items(headers)
    if ordered is None and isinstance(headers, ApiHeaderMap):
        ordered = tuple(headers.items()) + extras
    replaced_page = False
    host = urlsplit(url).hostname
    if host and host.endswith("zhihu.com"):
        recent = recent_pages.get_recent_page()
        page_id = recent.page_id if recent is not None else None
        if page_id:
            # TextUtils checks raw emptiness first. OkHttp validates then trims
            # SP/HTAB, so an all-whitespace ID writes an empty value.
            _valid_value(page_id)
            result = {name: value for name, value in result.items() if name.lower() != "x-page-id"}
            result["X-PAGE-ID"] = page_id.strip(" \t")
            replaced_page = True
    if ordered is not None:
        from .app_protocol import SignedHeaderMap
        fields = tuple(ordered)
        if replaced_page:
            fields = tuple((name, value) for name, value in fields
                           if name.lower() != "x-page-id")
            fields += (("X-PAGE-ID", result["X-PAGE-ID"]),)
        if isinstance(headers, ApiHeaderMap):
            carrier = ApiHeaderMap({})
            carrier.update(result)
            carrier.extra_header_fields = tuple((name, value) for name, value in extras
                if not replaced_page or name.lower() != "x-page-id")
            carrier.wire_header_items = fields
            return carrier
        return SignedHeaderMap(fields)
    return ApiHeaderMap(result, extras) if isinstance(headers, ApiHeaderMap) else result


def _launch_ad_fields(fields, context: ApiRequestContext, *,
                      default_suger_provider=None, default_cloud_id=None):
    """Apply the recovered LaunchAd header writes within its Exception catch."""
    fields = list(fields)
    try:
        preview_provider = (context.ad_preview_provider if context.ad_preview_provider is not None
                            else _DEFAULT_AD_PREVIEW_PROVIDER)
        first_preview = preview_provider.value()
        # TextUtils.isEmpty does not trim. A concurrent y.g may change the
        # String before the independent second y.c used by Builder.header.
        if first_preview is not None and first_preview != "":
            preview = preview_provider.value()
            _valid_value(preview)
            fields = [(name, value) for name, value in fields
                      if name.lower() != "x-ad-preview"]
            fields.append(("x-ad-preview", preview.strip(" \t")))
        provider = context.suger_provider if context.suger_provider is not None else default_suger_provider
        existing_suger = next((value for name, value in reversed(fields)
                               if name.lower() == "x-suger"), None)
        if isinstance(existing_suger, str):
            existing_suger = existing_suger.strip(" \t")
        if provider is not None and not existing_suger:
            suger = (provider.value() if context.suger_provider is not None
                     else provider.value(cloud_id=default_cloud_id))
            if suger:
                _valid_value(suger)
                fields = [(name, value) for name, value in fields if name.lower() != "x-suger"]
                fields.append(("X-SUGER", suger.strip(" \t")))
        ad = format_ad_header(context.canvas_version, context.ad_preference)
        fields = [(name, value) for name, value in fields if name.lower() != "x-ad"]
        fields.append(("X-AD", ad))
    except Exception:
        # The APK catches Exception around this entire stage. Keep completed
        # builder writes, skip its remaining writes, then let the next
        # AdHeaderDecorator append its independent X-AD occurrence.
        pass
    return fields


def decorate_reader_headers(url: str, headers, context: ApiRequestContext | None = None, *, default_suger_provider=None,
                            default_cloud_id: str | None = None):
    """Apply the recovered subset at this Reader API-family boundary.

    The Reader client calls this before SignInterceptor. In particular, a filled
    x-app-version participates in the signature preimage. Bootstrap clients are
    not decorated, and this stage does not encode or encrypt the request body.
    """
    if context is None:
        context = ApiRequestContext()
    if not isinstance(context, ApiRequestContext):
        raise TypeError("api_context must be ApiRequestContext or None")
    if default_suger_provider is not None and not isinstance(default_suger_provider, SugerProvider):
        raise TypeError("default_suger_provider must be SugerProvider or None")
    if default_cloud_id is not None and not isinstance(default_cloud_id, str):
        raise TypeError("default_cloud_id must be actual session text or None")
    from .app_protocol import _ordered_header_items, SignedHeaderMap
    parsed = urlsplit(url)
    api_boundary = (parsed.scheme == "https" and parsed.hostname == "api.zhihu.com"
                    and parsed.port in (None, 443))
    if api_boundary:
        ordered = _ordered_header_items(headers)
        fields = list(ordered) if ordered is not None else list(headers.items()) + list(
            headers.extra_header_fields if isinstance(headers, ApiHeaderMap) else ())
        # PAPA's u interceptor precedes Global in the saved API chain.
        fields.append(("X-B3-Traceid", uuid.uuid4().hex))
        client_ip_long = _dns_cache(context).last_client_ip_long
        if client_ip_long > 0:
            fields.append(("X-Client-Ri", str(client_ip_long)))
        headers = (SignedHeaderMap(fields) if ordered is not None and not isinstance(headers, ApiHeaderMap)
                   else ApiHeaderMap._from_ordered_fields(fields))
    global_headers = apply_global_conditional_headers(headers, context, api_family=True, url=url)
    if api_boundary:
        global_headers = apply_request_signal_headers(global_headers, context.request_signals)
    page_headers = apply_page_header(url, global_headers, _recent_pages(context))
    if not api_boundary:
        return page_headers
    ordered = _ordered_header_items(page_headers)
    fields = list(ordered) if ordered is not None else list(page_headers.items()) + list(
        page_headers.extra_header_fields if isinstance(page_headers, ApiHeaderMap) else ())
    msid = _msid_provider(context).cached_value
    if msid:
        _valid_value(msid)
        fields.append(("X-MS-ID", msid.strip(" \t")))
    fields = _launch_ad_fields(fields, context, default_suger_provider=default_suger_provider,
                               default_cloud_id=default_cloud_id)
    # The following decorator runs independently, even if LaunchAd stopped.
    fields.append(("X-AD", format_ad_header(context.canvas_version, context.ad_preference)))
    if ordered is not None and not isinstance(page_headers, ApiHeaderMap):
        return SignedHeaderMap(fields)
    return ApiHeaderMap._from_ordered_fields(fields)
