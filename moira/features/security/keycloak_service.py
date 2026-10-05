from urllib.parse import urlencode

from keycloak import KeycloakOpenID
from keycloak.pkce_utils import generate_code_challenge


class KeycloakService:
    server_url: str
    realm_name: str
    client_id: str
    client_secret: str

    _keycloak_openid: KeycloakOpenID

    def __init__(self, server_url, realm_name, client_id, client_secret):
        self.server_url = server_url
        self.realm_name = realm_name
        self.client_id = client_id
        self.client_secret = client_secret

        self._keycloak_openid = KeycloakOpenID(
            server_url, realm_name, client_id, client_secret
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
