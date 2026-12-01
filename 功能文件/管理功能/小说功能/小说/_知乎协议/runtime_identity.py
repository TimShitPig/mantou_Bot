"""Original CloudID and authorization algorithms over explicit state adapters.

No identifier or credential is generated or collected. Callbacks represent
Android holder/context/storage and account/config observations. Java Error
adapters must derive from BaseException, outside Python's Exception family.
"""
from __future__ import annotations

from dataclasses import dataclass, field


class NullCloudIDStateError(RuntimeError):
    """Global invokes CloudIDHelper.n on a null r() result (Java NPE)."""


@dataclass
class CloudIDState:
    """Raw CloudIDHelper.a string; null/empty and whitespace stay distinct."""
    cached_value: str | None = field(default=None, repr=False)

    def __post_init__(self):
        if self.cached_value is not None and not isinstance(self.cached_value, str):
            raise TypeError('cached_value must be observed text or None')


class CloudIDProvider:
    """Global's r -> application context -> n(context) ordinary-request path.

    holder_provider() supplies CloudIDState or None. context_provider() supplies
    an opaque explicit Android context; storage_loader(context) models w.b. A
    null holder still permits the context read before the null-instance failure.
    n checks the field, conditionally assigns the raw loader result, then reads
    the field again. No lock, trimming, fallback, TTL or exception catch is added.
    The holder initializer and storage implementation are separate boundaries.
    """
    def __init__(self, *, holder_provider, context_provider, storage_loader):
        for name, callback in (('holder_provider', holder_provider),
                               ('context_provider', context_provider),
                               ('storage_loader', storage_loader)):
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        self._holder = holder_provider
        self._context = context_provider
        self._load = storage_loader

    def get(self) -> str | None:
        state = self._holder()
        context = self._context()
        if state is None:
            raise NullCloudIDStateError('CloudID holder is null')
        if not isinstance(state, CloudIDState):
            raise TypeError('holder_provider must return CloudIDState or None')
        cached = state.cached_value
        if cached is None or cached == '':
            state.cached_value = self._load(context)
        return state.cached_value

    def __repr__(self):
        return 'CloudIDProvider()'


def _java_nullable_string(value):
    if value is None:
        return 'null'
    if not isinstance(value, str):
        raise TypeError('string observation must be text or None')
    return value


class AuthorizationProvider:
    """Original unpatched Global.getAuthorization with its Exception boundary.

    account_service_provider() returns an opaque service or None;
    current_account_provider(service) returns an opaque account or None;
    access_token_provider(account) returns raw token text or None;
    app_client_provider() reads the explicit public app-client string or None.
    Missing service/account selects oauth. A present account always selects
    Bearer, even with an empty/null token. No token trimming or caching occurs.
    Protected source offsets [0x3a,0xcc) catch Exception, not Java Error. The
    fallback's own config read is outside that protection and may fail outward.
    """
    def __init__(self, *, account_service_provider, current_account_provider,
                 access_token_provider, app_client_provider):
        callbacks = (('account_service_provider', account_service_provider),
                     ('current_account_provider', current_account_provider),
                     ('access_token_provider', access_token_provider),
                     ('app_client_provider', app_client_provider))
        for name, callback in callbacks:
            if not callable(callback):
                raise TypeError(name + ' must be callable')
        self._service = account_service_provider
        self._account = current_account_provider
        self._token = access_token_provider
        self._client = app_client_provider

    def _oauth(self):
        return 'oauth ' + _java_nullable_string(self._client())

    def get(self) -> str:
        try:
            service = self._service()
            if service is None:
                return self._oauth()
            account = self._account(service)
            if account is None:
                return self._oauth()
            return 'Bearer ' + _java_nullable_string(self._token(account))
        except Exception:
            return self._oauth()

    def __repr__(self):
        return 'AuthorizationProvider()'
