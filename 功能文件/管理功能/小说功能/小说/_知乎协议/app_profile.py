"""Public reference-client metadata for the APK version analyzed in this project.

These are source constants, not a runtime hardware/device lookup. No account,
Cookie, UDID, MS-ID or fingerprint token is embedded here.
"""

import re
import time
from collections.abc import Mapping

# Software identity from the saved 11.17.0 reference package. API_VERSION is
# the default in that APK's mj.a; the existing hardware/WebView fixture stays
# explicit and is not presented as a runtime device lookup.
APP_VERSION = "11.17.0"
APP_VERSION_CODE = "41695"
API_VERSION = "3.0.93"
APP_ID = "1355"
PLATFORM_ID = "12"
APP_BUNDLE_ID = "com.zhihu.android"
# Exact reference APK CHANNEL: no channel block, so its fixed FLAVOR is used.
APP_CHANNEL = "minor"
# GlobalRequestDecorator writes these even when its device providers are absent.
# Empty values represent unavailable data; no WiFi, GPS or OAID is fabricated.
REQUEST_SIGNAL_HEADER_NAMES = ("ssidkey", "bssidkey", "longitude", "latitude", "oaid")


def raw_timezone_offset_seconds() -> int:
    """Host raw offset in seconds east of UTC, matching both SDK fields.

    This excludes daylight-saving adjustment and does not collect an Android
    timezone. Callers with explicit device_info keep control of their values.
    """
    return -time.timezone


def software_build_code(headers: Mapping[str, str]) -> str:
    """Read a declared numeric VersionCode; build type 'release' is separate."""
    za = None
    for name, value in headers.items():
        if name.lower() == "x-app-za":
            za = value
    codes = [value for part in (za or "").split("&")
             for key, separator, value in [part.partition("=")]
             if separator and key == "VersionCode"]
    if len(codes) == 1 and re.fullmatch(r"[0-9]{1,10}", codes[0]):
        return codes[0]
    return APP_VERSION_CODE


USER_AGENT = (
    f"com.zhihu.android/Futureve/{APP_VERSION} "
    "Mozilla/5.0 (Linux; Android 15; SM-A5560 Build/V417IR; wv) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 "
    "Chrome/110.0.5481.154 Mobile Safari/537.36"
)


def reference_headers() -> dict[str, str]:
    return {
        **dict.fromkeys(REQUEST_SIGNAL_HEADER_NAMES, ""),
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
        "x-api-version": API_VERSION,
        "x-app-version": APP_VERSION,
        "x-app-bundleid": APP_BUNDLE_ID,
        "x-app-build": "release",
        "x-app-flavor": APP_CHANNEL,
        "x-network-type": "WiFi",
        "x-app-za": (
            f"OS=Android&Release=15&Model=SM-A5560&VersionName={APP_VERSION}"
            f"&VersionCode={APP_VERSION_CODE}&Product={APP_BUNDLE_ID}&Width=720&Height=1280"
            "&Installer=Market&DeviceType=AndroidPhone&Brand=Samsung"
        ),
    }
