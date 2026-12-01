"""Original e.k/p/n header reads over explicit fingerprint singleton state.

This models the ordinary GlobalRequestDecorator path, not server value creation
or FingerprintSession.headers()'s separate TFraud-gated mapping. The caller must
supply observed state; no identifier, token, native SDK value or policy is made up.
"""
from __future__ import annotations

from dataclasses import dataclass, field


class NullFingerprintStateError(RuntimeError):
    """Original Global invokes p/n on a null e.k() singleton (Java NPE)."""


@dataclass
class FingerprintHeaderState:
    """Explicit mutable e.g (ruid) and e.n (sdk_data) fields, without policy.

    These are raw in-memory strings. Empty/null values remain distinct until the
    original TextUtils.isEmpty header branch. No trimming or validation occurs
    here; OkHttp performs header validation only when a nonempty value is used.
    """
    ruid: str | None = field(default=None, repr=False)
    sdk_data: str | None = field(default=None, repr=False)

    def __post_init__(self):
        for name in ("ruid", "sdk_data"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(name + " must be an observed string or None")


class FingerprintHeaderProvider:
    """Resolve e.k() separately for every p()/n() call, then read its field.

    singleton_provider() returns the explicit current FingerprintHeaderState or
    None. No singleton caching, snapshot across two headers, readiness check,
    TFraud gate or exception handler is added. Returning None reproduces the
    source's null-instance failure before subsequent header work.
    """
    def __init__(self, *, singleton_provider):
        if not callable(singleton_provider):
            raise TypeError("singleton_provider must be callable")
        self._singleton = singleton_provider

    def _state(self) -> FingerprintHeaderState:
        state = self._singleton()
        if state is None:
            raise NullFingerprintStateError("fingerprint singleton is null")
        if not isinstance(state, FingerprintHeaderState):
            raise TypeError("singleton_provider must return FingerprintHeaderState or None")
        return state

    def zst82(self) -> str | None:
        return self._state().ruid

    def zst81(self) -> str | None:
        return self._state().sdk_data

    def __repr__(self):
        return "FingerprintHeaderProvider()"
