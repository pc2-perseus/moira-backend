import secrets
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from keycloak.pkce_utils import generate_code_verifier
from starlette.responses import RedirectResponse

from moira.features.security.entitlements import (
    get_staff_entitlements,
    has_allowed_entitlements,
    parse_entitlements,
)
from moira.features.security.jwt import create_jwt, remove_jwt_cookie, set_jwt_cookie
from moira.features.security.keycloak_service import KeycloakService
from moira.features.security.responsemodel import UserResponse
from moira.features.security.user import User, get_current_user
from moira.internal.settings import Settings

COOKIE_OIDC_NAME = "oidc_data"
COOKIE_OIDC_MAX_AGE = 300  # 5 minutes

# used to sign the cookie
signer = URLSafeTimedSerializer(Settings().jwt_secret_key, salt="oidc-login")

router = APIRouter(prefix="/security", tags=["Security"])


def generate_keycloak_service() -> KeycloakService:
    settings = Settings()
    return KeycloakService(
        server_url=settings.keycloak_server_url,
        realm_name=settings.keycloak_realm_name,
        client_id=settings.keycloak_client_id,
        client_secret=settings.keycloak_client_secret,
    )


@router.get("/login", response_class=RedirectResponse, status_code=307)
def login(
    keycloak: Annotated[KeycloakService, Depends(generate_keycloak_service)],
    keycloak_idp_hint="caai",
) -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    code_verifier = generate_code_verifier()

    response = RedirectResponse(
        url=keycloak.auth_url(
            redirect_uri=Settings().oidc_callback_url,
            idp_hint=keycloak_idp_hint,
            state=state,
            nonce=nonce,
            code_verifier=code_verifier,
        )
    )

    # safe state, nonce and verifier in a signed cookie
    response.set_cookie(
        key=COOKIE_OIDC_NAME,
        value=signer.dumps(
            {"state": state, "nonce": nonce, "code_verifier": code_verifier}
        ),
        max_age=COOKIE_OIDC_MAX_AGE,
        httponly=True,
        secure=True,
        samesite="lax",
        path=urlparse(
            Settings().oidc_callback_url
        ).path,  # the cookie is only needed in callback
    )

    return response


@router.get("/callback", response_class=RedirectResponse, status_code=307)
def login_callback(
    request: Request,
    keycloak: Annotated[KeycloakService, Depends(generate_keycloak_service)],
    state: str,
    code: str = "",
    error: str = "",
    error_description: str = "",
) -> RedirectResponse:
    # if Keycloak returns an error, throw it
    if error != "":
        raise HTTPException(status_code=400, detail=f"{error}: {error_description}")

    cookie_data = _load_cookie_data(request)

    if not secrets.compare_digest(state, cookie_data["state"]):
        raise HTTPException(400, "State mismatch")

    token = keycloak.get_token(
        redirect_uri=Settings().oidc_callback_url,
        code=code,
        code_verifier=cookie_data["code_verifier"],
    )

    claims = keycloak.get_decoded_claims(token["id_token"], nonce=cookie_data["nonce"])

    raw_entitlements = claims.get("eduperson_entitlement")

    if raw_entitlements and type(raw_entitlements) == list:
        entitlements = parse_entitlements(raw_entitlements)
    else:
        entitlements = None

    if entitlements is None or not has_allowed_entitlements(entitlements):
        raise HTTPException(status_code=403, detail="Not allowed")

    # get every entitlement where the user has the staff role
    staff_entitlements = get_staff_entitlements(entitlements)

    jwt = create_jwt(
        sub=claims["sub"],
        name=f"{claims['given_name']} {claims['family_name']}",
        email=claims["email"],
        nbs_access={
            nbs: sorted(
                {ent.betreiberstandort for ent in staff_entitlements if ent.nbs == nbs}
            )
            for nbs in sorted({ent.nbs for ent in staff_entitlements})
        },
    )

    response = RedirectResponse(url=Settings().frontend_url)

    # delete old OIDC cookie
    response.delete_cookie(
        key=COOKIE_OIDC_NAME, path=urlparse(Settings().oidc_callback_url).path
    )

    # add JWT as cookie
    set_jwt_cookie(response, jwt)

    return response


@router.get("/me")
def me(user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
    return UserResponse(user=user)


@router.post("/logout", response_class=RedirectResponse, status_code=303)
@router.get("/logout", response_class=RedirectResponse, status_code=303)
def logout(
    keycloak: Annotated[KeycloakService, Depends(generate_keycloak_service)],
) -> RedirectResponse:
    # get Keycloak logout URL
    keycloak_logout_url = keycloak.get_logout_url(
        post_logout_redirect_uri=Settings().frontend_url
    )
    response = RedirectResponse(url=keycloak_logout_url, status_code=303)

    # delete JWT cookie
    remove_jwt_cookie(response)

    return response


def _load_cookie_data(request: Request) -> dict:
    raw_cookie = request.cookies.get(COOKIE_OIDC_NAME)
    if not raw_cookie:
        raise HTTPException(status_code=400, detail="Invalid cookie data")

    try:
        return signer.loads(raw_cookie, max_age=COOKIE_OIDC_MAX_AGE)
    except SignatureExpired:
        raise HTTPException(status_code=400, detail="Login expired")
    except BadSignature:
        raise HTTPException(status_code=400, detail="Invalid login transaction")
