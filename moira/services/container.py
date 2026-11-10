from collections.abc import Callable
from datetime import datetime

from dependency_injector.containers import DeclarativeContainer
from dependency_injector.providers import (
    Callable as ProviderCallable,
)
from dependency_injector.providers import (
    ContextLocalSingleton,
    Factory,
    Object,
    Provider,
    Singleton,
)
from starlette.requests import Request

from moira.schemas import User
from moira.services import (
    EntitlementService,
    JWTService,
    KeycloakService,
    LoginService,
    RequestService,
    Security,
    SettingsService,
    TransactionService,
)
from moira.services.contingent.time import utc_now
from moira.services.jwt.pyjwt import PyJWTService
from moira.services.keycloak.keycloak import KeycloakOpenIDService
from moira.services.oidc.keycloak import (
    HPCNRWEntitlementService,
    KeycloakOIDCLoginService,
    OIDCTransactionService,
)
from moira.services.request.starlette import StarletteRequestService
from moira.services.security.jwt import JwtSecurity
from moira.services.settings.pydantic import PydanticSettingsService


class Container(DeclarativeContainer):
    settings: Provider[SettingsService] = Singleton(PydanticSettingsService)
    jwt: Provider[JWTService] = Singleton(PyJWTService, settings=settings)
    clock: Provider[Callable[[], datetime]] = Object(utc_now)

    request: ContextLocalSingleton[RequestService] = ContextLocalSingleton(
        StarletteRequestService
    )
    current_request: Provider[Request] = ProviderCallable(
        lambda request: request.get(), request=request
    )

    security: ContextLocalSingleton[Security] = ContextLocalSingleton(
        JwtSecurity, jwt_service=jwt, request=current_request
    )
    current_user: Provider[User] = ProviderCallable(
        lambda security: security.get_user(), security=security
    )

    # Keycloak
    transactions: Provider[TransactionService] = Singleton(
        OIDCTransactionService, settings=settings
    )
    keycloak: Provider[KeycloakService] = Factory(
        KeycloakOpenIDService, settings=settings
    )
    entitlements: Provider[EntitlementService] = Factory(HPCNRWEntitlementService)
    login: Provider[LoginService] = Factory(
        KeycloakOIDCLoginService,
        settings=settings,
        jwt_service=jwt,
        transactions=transactions,
        keycloak=keycloak,
        entitlements=entitlements,
    )
