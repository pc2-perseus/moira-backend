from collections.abc import Callable
from datetime import datetime

from dependency_injector.containers import DeclarativeContainer
from dependency_injector.providers import (
    Object,
    Provider,
    Singleton,
)

from moira.services import (
    SettingsService,
)
from moira.services.contingent.time import utc_now
from moira.services.settings.pydantic import PydanticSettingsService


class Container(DeclarativeContainer):
    settings: Provider[SettingsService] = Singleton(PydanticSettingsService)
    clock: Provider[Callable[[], datetime]] = Object(utc_now)
