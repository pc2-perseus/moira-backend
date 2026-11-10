from urllib.parse import urlparse

from dependency_injector.wiring import inject
from fastapi import APIRouter, Request
from starlette.responses import RedirectResponse

from moira.api import Depends
from moira.api.cookie import (
    COOKIE_OIDC_MAX_AGE,
    COOKIE_OIDC_NAME,
    remove_jwt_cookie,
    set_jwt_cookie,
)
from moira.container import Container
from moira.schemas import User, UserResponse
from moira.services import (
    JWTService,
    LoginService,
    SettingsService,
)

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/login", response_class=RedirectResponse, status_code=307)
@inject
def login(
    keycloak_idp_hint="caai",
    login_service: LoginService = Depends(Container.services.login),
    settings: SettingsService = Depends(Container.services.settings),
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
    request: Request,
    state: str,
    code: str = "",
    error: str = "",
    error_description: str = "",
    login_service: LoginService = Depends(Container.services.login),
    settings: SettingsService = Depends(Container.services.settings),
    jwt_service: JWTService = Depends(Container.services.jwt),
) -> RedirectResponse:
    token = login_service.complete(
        raw_cookie=request.cookies.get(COOKIE_OIDC_NAME),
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


@router.get("/me")
@inject
def me(
    user: User = Depends(Container.services.current_user),
) -> UserResponse:
    return UserResponse(user=user)


@router.post("/logout", response_class=RedirectResponse, status_code=303)
@router.get("/logout", response_class=RedirectResponse, status_code=303)
@inject
def logout(
    login_service: LoginService = Depends(Container.services.login),
) -> RedirectResponse:
    response = RedirectResponse(url=login_service.logout_url(), status_code=303)
    remove_jwt_cookie(response)
    return response
