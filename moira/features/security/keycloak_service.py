from keycloak import KeycloakOpenID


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
