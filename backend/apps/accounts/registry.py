from collections.abc import Callable

_profile_providers: dict[str, Callable] = {}


def register_profile_provider(role: str, provider: Callable) -> None:
    _profile_providers[role] = provider


def get_profile(user, request=None) -> dict | None:
    provider = _profile_providers.get(user.role)
    return provider(user, request=request) if provider else None
