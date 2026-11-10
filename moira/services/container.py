from collections.abc import Callable
from datetime import datetime

from dependency_injector.containers import DeclarativeContainer
from dependency_injector.providers import (
    ContextLocalSingleton,
    Dependency,
    Factory,
    Object,
    Provider,
    Singleton,
)
from starlette.requests import Request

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
    request: Dependency[Request] = Dependency(instance_of=Request)

    settings: Provider[SettingsService] = Singleton(PydanticSettingsService)
    clock: Provider[Callable[[], datetime]] = Object(utc_now)

    request_store: ContextLocalSingleton[RequestService] = ContextLocalSingleton(
        StarletteRequestService
    )
    jwt: Provider[JWTService] = Singleton(PyJWTService, settings=settings)
    security: ContextLocalSingleton[Security] = ContextLocalSingleton(
        JwtSecurity, jwt_service=jwt, request=request
    )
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
