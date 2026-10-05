import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from itsdangerous import URLSafeTimedSerializer
from keycloak.pkce_utils import generate_code_verifier
from starlette.responses import RedirectResponse

from moira.features.security.keycloak_service import KeycloakService
from moira.internal.settings import Settings

COOKIE_NAME = "oidc_data"
COOKIE_MAX_AGE = 300  # 5 minutes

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


@router.get("/login")
def login(
    keycloak: Annotated[KeycloakService, Depends(generate_keycloak_service)],
    keycloak_idp_hint="caai",
):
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
        key=COOKIE_NAME,
        value=signer.dumps(
            {"state": state, "nonce": nonce, "code_verifier": code_verifier}
        ),
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        secure=True,
        samesite="lax",
        path=Settings().oidc_callback_url,  # the cookie is only needed in callback
    )

    return response


@router.get("/callback")
def login_callback(request: Request, code: str, state: str):
    raw_cookie = request.cookies.get(COOKIE_NAME)
    if not raw_cookie:
        raise HTTPException(status_code=400, detail="Invalid cookie data")
    print("---DEBUG---")
    print(raw_cookie)

    return {"message": "Hello World"}
