"""Unpatched 11.17 ai and api.util.z User-Agent state machines.

Android/configuration callbacks supply real boundary observations. The z
implementation preserves memory/preferences priority, initialization, dispatch,
wait and notify behavior without inventing a WebView UA or a host main looper.
"""
from __future__ import annotations

import threading


def _java_string(value: str | None) -> str:
    if value is not None and not isinstance(value, str):
        raise TypeError("User-Agent providers must return a string or None")
    return "null" if value is None else value


def sanitize_user_agent(value: str) -> str:
    """ai.d's [^\\x20-\\x7e] removal, without trimming printable spaces."""
    if not isinstance(value, str):
        raise TypeError("User-Agent text must be a string")
    return "".join(char for char in value if 0x20 <= ord(char) <= 0x7E)


class WebViewUserAgentProvider:
    """api.util.z.b/c/d/a/h with explicit Android service adapters.

    preferences_provider(name, mode) returns a SharedPreferences adapter with
    get_string(key, default) and edit(); its editor has put_string(key, value)
    returning the editor and apply(). default_user_agent_provider() performs the
    Android WebSettings observation. is_main_thread() and post_to_main(runnable)
    bind the original Looper/Handler boundaries; a post return value is ignored.

    The optional build_string_provider receives release/model/build_id and is
    read only for the manual fallback. None string values append Java "null".
    One instance represents one App's z static state. A supplied condition must
    implement a reentrant monitor's context manager, wait() and notify_all().
    The default Condition uses an RLock. Source has no timeout: a failed post or
    repeatedly failed WebView initialization can leave a worker waiting. This
    class preserves that behavior rather than manufacturing a successful UA.
    """

    def __init__(self, *, preferences_provider, default_user_agent_provider,
                 is_main_thread, post_to_main, build_string_provider=None,
                 cached_value=None, initialized=False, manual_fallback=False,
                 condition=None):
        for name, callback in (
            ("preferences_provider", preferences_provider),
            ("default_user_agent_provider", default_user_agent_provider),
            ("is_main_thread", is_main_thread), ("post_to_main", post_to_main),
        ):
            if not callable(callback):
                raise TypeError(name + " must be callable")
        if build_string_provider is not None and not callable(build_string_provider):
            raise TypeError("build_string_provider must be callable or None")
        if cached_value is not None and not isinstance(cached_value, str):
            raise TypeError("cached_value must be a string or None")
        for name, value in (("initialized", initialized), ("manual_fallback", manual_fallback)):
            if type(value) is not bool:
                raise TypeError(name + " must be bool")
        self._preferences = preferences_provider
        self._default_user_agent = default_user_agent_provider
        self._is_main_thread = is_main_thread
        self._post_to_main = post_to_main
        self._build_string = build_string_provider
        self._condition = condition if condition is not None else threading.Condition(threading.RLock())
        self.cached_value = cached_value
        self.initialized = initialized
        self.manual_fallback = manual_fallback

    def is_ready(self) -> bool:
        # z.c accepts an initialized empty string, unlike ai's nonempty caches.
        return self.initialized and self.cached_value is not None

    def initialize_webview(self) -> None:
        """z.h: persist before publishing memory; swallow Exception only."""
        if self.is_ready():
            return
        try:
            value = sanitize_user_agent(self._default_user_agent())
            preferences = self._preferences("zhihu_webview_settings", 0)
            preferences.edit().put_string("KEY_USER_AGENT", value).apply()
            self.cached_value = value
            self.initialized = True
        except Exception:
            # Covers only the original WebSettings/sanitize/persist/update path.
            # Partial external preference effects are not undone by the source.
            pass

    def initialize_on_main(self) -> None:
        """z.a, called by the posted y runnable; notify after z.h returns."""
        with self._condition:
            self.initialize_webview()
            self._condition.notify_all()

    def post(self, runnable) -> None:
        """z.e: invoke the Handler adapter and discard its boolean result."""
        self._post_to_main(runnable)

    def initialize(self) -> None:
        """z.d: main-thread initialization or post plus a readiness loop."""
        if self.is_ready():
            return
        with self._condition:
            if self._is_main_thread():
                self.initialize_webview()
                return
            self.post(self.initialize_on_main)
            while not self.is_ready():
                try:
                    self._condition.wait()
                except Exception:
                    # The source catches wait Exception and rechecks readiness.
                    # Java Error adapters use BaseException and still escape.
                    pass

    def get(self) -> str | None:
        if self.cached_value is not None:
            return self.cached_value
        value = self._preferences("zhihu_webview_settings", 0).get_string("KEY_USER_AGENT", None)
        if value is not None:
            return value
        if self.manual_fallback:
            if self._build_string is None:
                raise ValueError("manual fallback requires explicit Android Build strings")
            return ("Mozilla/5.0 (Linux; Android " + _java_string(self._build_string("release"))
                    + "; " + _java_string(self._build_string("model"))
                    + " Build/" + _java_string(self._build_string("build_id"))
                    + "; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 "
                    + "Chrome/57.0.1000.10 Mobile Safari/537.36")
        self.initialize()
        # z.b returns its original preference local even after successful init.
        return value

    def __call__(self) -> str | None:
        return self.get()

    def __repr__(self):
        return ("WebViewUserAgentProvider(has_cache=" + str(self.cached_value is not None)
                + ", initialized=" + str(self.initialized) + ")")


class UserAgentProvider:
    """Lazy ai.b construction; each instance represents one App static state.

    extra_string_provider(key, default) performs a fresh EXTRAS().getString
    observation on each call. None is a Java null string, not a request to use
    the default. Callbacks may raise Exception; the identity block alone catches
    it. BaseException (the adapter for Java Error) propagates everywhere.

    A nonempty cache is returned verbatim, with no callbacks or sanitization.
    The default get() path is the ordinary ai.a(Context) path (hybrid=False).
    Robust hot patches, WebView retrieval and startup ordering are external.
    """

    def __init__(self, *, extra_string_provider, version_name_provider,
                 base_user_agent_provider, explore_enabled_provider=None,
                 explore_version_provider=None, api_cached=None, hybrid_cached=None):
        callbacks = {
            "extra_string_provider": extra_string_provider,
            "version_name_provider": version_name_provider,
            "base_user_agent_provider": base_user_agent_provider,
        }
        for name, callback in callbacks.items():
            if not callable(callback):
                raise TypeError(name + " must be callable")
        for name, callback in (("explore_enabled_provider", explore_enabled_provider),
                               ("explore_version_provider", explore_version_provider)):
            if callback is not None and not callable(callback):
                raise TypeError(name + " must be callable or None")
        for name, value in (("api_cached", api_cached), ("hybrid_cached", hybrid_cached)):
            if value is not None and not isinstance(value, str):
                raise TypeError(name + " must be a string or None")
        self._extra = extra_string_provider
        self._version = version_name_provider
        self._base = base_user_agent_provider
        self._explore = explore_enabled_provider
        self._explore_version = explore_version_provider
        self.api_cached = api_cached
        self.hybrid_cached = hybrid_cached

    def get(self, hybrid: bool = False) -> str:
        if type(hybrid) is not bool:
            raise TypeError("hybrid must be bool")
        cached = self.hybrid_cached if hybrid else self.api_cached
        if cached is not None and cached != "":
            return cached
        parts = ["ZhihuHybrid "] if hybrid else []
        if self._explore is not None and self._explore():
            parts.append("zhihuExplore/")
            if self._explore_version is None:
                raise ValueError("enabled explore requires an explicit explore_version_provider")
            parts.append(_java_string(self._explore_version()))
            parts.append(" ")
        try:
            parts.append(_java_string(self._extra("extra_ua_app_id", "com.zhihu.android")))
            parts.append("/")
            parts.append(_java_string(self._extra("extra_ua_app_name", "Futureve")))
            parts.append("/")
            parts.append(_java_string(self._version()))
        except Exception:
            # The APK preserves whatever was already appended before failure.
            # Its fallback is outside this catch range and may itself throw.
            parts.append(_java_string(self._extra("extra_ua_app_name", "Futureve")))
            parts.append("/unknown")
        base = self._base()
        if base is not None and base != "":
            parts.append(" ")
            parts.append(_java_string(base))
        result = sanitize_user_agent("".join(parts))
        if hybrid:
            self.hybrid_cached = result
        else:
            self.api_cached = result
        return result

    def __repr__(self):
        return ("UserAgentProvider(has_api_cache=" + str(bool(self.api_cached))
                + ", has_hybrid_cache=" + str(bool(self.hybrid_cached)) + ")")
