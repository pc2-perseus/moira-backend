from typing import Annotated

from fastapi import APIRouter, Depends, Request
from starlette.responses import RedirectResponse

from moira.features.security.keycloak_service import KeycloakService
from moira.internal.settings import Settings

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
    return RedirectResponse(
        url=keycloak.auth_url(
            "http://localhost:9090/security/callback", keycloak_idp_hint
        )
    )


@router.get("/callback")
def login_callback(request: Request):
    print(request)
    return {"message": "Hello World"}
