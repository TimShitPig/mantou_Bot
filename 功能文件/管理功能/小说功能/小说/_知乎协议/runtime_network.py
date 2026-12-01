"""Explicit saved-11.17 network observations, with no Android discovery.

The service callbacks supply correctly typed service objects or None. They also
own the original application lookup/service-cast boundary: failures there must
escape, rather than being converted to an unavailable network. NetworkInfo
objects expose the original getter results; the provider does not invent them.
"""
from __future__ import annotations

import threading

__all__ = ["NetworkTypeProvider"]


class NetworkTypeProvider:
    """Recover mj.a.c, m9.i and i9.d/a/b using explicit boundary bindings.

    outer_connectivity_service() and phone_service() include their application
    lookup and service cast. inner_context_provider() supplies the application
    context for m9.i; inner_connectivity_service(context) includes its service
    cast. A callback may return None or propagate its own failure. No callback
    executes in the constructor.

    Managers provide get_active_network_info(). A returned NetworkInfo provides
    is_available(), is_connected(), get_type() and get_subtype(). Getter results
    correspond to the Java return types. The three manager caches are separate;
    their initial values may come from other source callers. None remains
    eligible for acquisition on a later get().
    """

    def __init__(self, outer_connectivity_service, phone_service,
                 inner_context_provider, inner_connectivity_service, *,
                 outer_manager=None, phone_manager=None, inner_manager=None):
        for name, binding in (
            ("outer_connectivity_service", outer_connectivity_service),
            ("phone_service", phone_service),
            ("inner_context_provider", inner_context_provider),
            ("inner_connectivity_service", inner_connectivity_service),
        ):
            if not callable(binding):
                raise TypeError(name + " must be callable")
        self._outer_connectivity_service = outer_connectivity_service
        self._phone_service = phone_service
        self._inner_context_provider = inner_context_provider
        self._inner_connectivity_service = inner_connectivity_service
        self.outer_manager = outer_manager
        self.phone_manager = phone_manager
        self.inner_manager = inner_manager
        self._inner_lock = threading.RLock()

    @staticmethod
    def _active_network_info(manager):
        """Only this Android getter has a swallowing Exception boundary."""
        try:
            return manager.get_active_network_info()
        except Exception:
            return None

    def _get_inner_manager(self, context):
        # i9.b's monitor finally unlocks and rethrows. A Python context manager
        # provides the same unwind behavior; service failures are not caught.
        if self.inner_manager is None:
            with self._inner_lock:
                if self.inner_manager is None:
                    self.inner_manager = self._inner_connectivity_service(context)
        return self.inner_manager

    def _classify(self, context):
        """Original i9.d integer result, preserving repeated getter calls."""
        if context is None:
            return 0
        manager = self._get_inner_manager(context)
        if manager is None:
            return 0
        info = self._active_network_info(manager)
        if info is None or not info.is_available() or not info.is_connected():
            return 0
        if info.get_type() == 1:
            return 1
        if info.get_type() == 0:
            subtype = info.get_subtype()
            if subtype == 20:
                return 7
            if subtype in (1, 2, 4, 7, 11):
                return 2
            if subtype in (3, 5, 6, 8, 9, 10, 12, 14, 15):
                return 3
            if subtype == 13:
                return 4
            return 5
        if info.get_type() == 9:
            return 6
        return 0

    def get(self):
        """Return the source's WiFi/2G/3G/4G/5G/unknown string."""
        if self.outer_manager is None:
            self.outer_manager = self._outer_connectivity_service()
        if self.outer_manager is None:
            return "unknown"
        info = self._active_network_info(self.outer_manager)
        if info is None:
            return "unknown"
        # Source takes this shortcut before any availability/connectivity or
        # TelephonyManager check. Other outer types all reach the same branch.
        if info.get_type() == 1:
            return "WiFi"
        if self.phone_manager is None:
            self.phone_manager = self._phone_service()
        if self.phone_manager is None:
            return "unknown"
        code = self._classify(self._inner_context_provider())
        return {2: "2G", 3: "3G", 4: "4G", 7: "5G"}.get(code, "unknown")
