from urllib.parse import urlencode

from keycloak import KeycloakOpenID
from keycloak.pkce_utils import generate_code_challenge

from moira.services import KeycloakService, SettingsService


class KeycloakOpenIDService(KeycloakService):
    server_url: str
    realm_name: str
    client_id: str
    client_secret: str

    _keycloak_openid: KeycloakOpenID

    def __init__(self, settings: SettingsService):
        self.server_url = settings.get(env="KEYCLOAK_SERVER_URL")
        self.realm_name = settings.get(env="KEYCLOAK_REALM_NAME")
        self.client_id = settings.get(env="KEYCLOAK_CLIENT_ID")
        self.client_secret = settings.get(env="KEYCLOAK_CLIENT_SECRET")

        self._keycloak_openid = KeycloakOpenID(
            server_url=self.server_url,
            realm_name=self.realm_name,
            client_id=self.client_id,
            client_secret_key=self.client_secret,
        )

    def auth_url(
        self,
        redirect_uri: str,
        idp_hint: str,
        state: str = "",
        nonce: str = "",
        code_verifier: str = "",
    ) -> str:
        # generate code challenge and method from verifier
        code_challenge, code_challenge_method = generate_code_challenge(code_verifier)

        url = self._keycloak_openid.auth_url(
            redirect_uri=redirect_uri,
            scope="openid",
            state=state,
            nonce=nonce,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
        )

        # add the idp_hint manually because the lib do not support it
        return f"{url}&{urlencode({'kc_idp_hint': idp_hint})}"

    def get_token(self, code: str, code_verifier: str, redirect_uri: str) -> dict:
        return self._keycloak_openid.token(
            grant_type="authorization_code",
            code=code,
            code_verifier=code_verifier,
            redirect_uri=redirect_uri,
        )

    def get_decoded_claims(self, token: str, nonce: str) -> dict:
        issuer = f"{self.server_url}/realms/{self.realm_name}"

        return self._keycloak_openid.decode_token(
            token,
            check_claims={
                "iss": issuer,
                "aud": self.client_id,
                "nonce": nonce,
            },
        )

    def get_logout_url(self, post_logout_redirect_uri: str, id_token: str = "") -> str:
        logout_url = self._keycloak_openid.well_known()["end_session_endpoint"]

        parameters = {
            "client_id": self.client_id,
            "post_logout_redirect_uri": post_logout_redirect_uri,
        }

        if id_token != "":
            # if we want to get rid of the Keycloak "are you sure you want to log out" screen
            # we can save the id_token in a cookie and add it here.
            parameters["id_token_hint"] = id_token

        return f"{logout_url}?{urlencode(parameters)}"
