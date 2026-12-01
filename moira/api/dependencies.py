from typing import Any

from dependency_injector.providers import Provider
from dependency_injector.wiring import Provide
from fastapi import Depends as FastAPIDepends


def Depends(provider: Provider[Any]) -> Any:
    """Inject a value, or pass provider.provider to inject the provider itself."""
    return FastAPIDepends(Provide[provider])
