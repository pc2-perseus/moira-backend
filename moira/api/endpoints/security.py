from typing import Annotated
from urllib.parse import urlparse

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException
from fastapi import Security as FastAPISecurity
from fastapi.security import HTTPAuthorizationCredentials
from starlette.responses import RedirectResponse

from moira.api.cookie import (
    COOKIE_OIDC_MAX_AGE,
    COOKIE_OIDC_NAME,
    remove_jwt_cookie,
    set_jwt_cookie,
)
from moira.api.header import jwt_bearer, jwt_cookie
from moira.container import Container
from moira.core.exceptions import (
    ForbiddenError,
    InvalidOperationError,
    UnauthorizedError,
)
from moira.schemas import UserResponse
from moira.services import (
    JWTService,
    LoginService,
    RequestService,
    Security,
    SettingsService,
)

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/login", response_class=RedirectResponse, status_code=307)
@inject
def login(
    login_service: Annotated[LoginService, Depends(Provide[Container.login_service])],
    settings: Annotated[SettingsService, Depends(Provide[Container.settings_service])],
    keycloak_idp_hint="caai",
) -> RedirectResponse:
    url, cookie = login_service.start(idp_hint=keycloak_idp_hint)
    response = RedirectResponse(url=url)
    response.set_cookie(
        key=COOKIE_OIDC_NAME,
        value=cookie,
        max_age=COOKIE_OIDC_MAX_AGE,
        httponly=True,
        secure=True,
        samesite="lax",
        path=urlparse(settings.get(env="OIDC_CALLBACK_URL")).path,
    )
    return response


@router.get("/callback", response_class=RedirectResponse, status_code=307)
@inject
def login_callback(
    request_service: Annotated[
        RequestService, Depends(Provide[Container.request_service])
    ],
    login_service: Annotated[LoginService, Depends(Provide[Container.login_service])],
    settings: Annotated[SettingsService, Depends(Provide[Container.settings_service])],
    jwt_service: Annotated[JWTService, Depends(Provide[Container.jwt_service])],
    state: str,
    code: str = "",
    error: str = "",
    error_description: str = "",
) -> RedirectResponse:
    try:
        token = login_service.complete(
            raw_cookie=request_service.get().cookies.get(COOKIE_OIDC_NAME),
            state=state,
            code=code,
            error=error,
            error_description=error_description,
        )
        response = RedirectResponse(url=settings.get(env="FRONTEND_URL"))
        response.delete_cookie(
            key=COOKIE_OIDC_NAME,
            path=urlparse(settings.get(env="OIDC_CALLBACK_URL")).path,
        )
        set_jwt_cookie(response, token, jwt_service.decode_jwt(token=token).exp)
        return response
    except InvalidOperationError as exception:
        raise HTTPException(status_code=400, detail=str(exception)) from exception
    except ForbiddenError as exception:
        raise HTTPException(status_code=403, detail=str(exception)) from exception


@router.get("/me")
@inject
def me(
    security: Annotated[Security, Depends(Provide[Container.security])],
    _bearer: Annotated[
        HTTPAuthorizationCredentials | None, FastAPISecurity(jwt_bearer)
    ],
    _cookie: Annotated[str | None, FastAPISecurity(jwt_cookie)],
) -> UserResponse:
    try:
        user = security.get_user()
        return UserResponse(user=user)
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error


@router.post("/logout", response_class=RedirectResponse, status_code=303)
@router.get("/logout", response_class=RedirectResponse, status_code=303)
@inject
def logout(
    login_service: Annotated[LoginService, Depends(Provide[Container.login_service])],
) -> RedirectResponse:
    response = RedirectResponse(url=login_service.logout_url(), status_code=303)
    remove_jwt_cookie(response)
    return response
