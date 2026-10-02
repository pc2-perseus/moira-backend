from pydantic.v1 import BaseSettings


class Settings(BaseSettings):
    jwt_secret_key: str = "REPLACE_ME"

    keycloak_server_url: str = "http://localhost:8080"
    keycloak_realm_name: str = "Moira"
    keycloak_client_id: str = "moira-backend"
    keycloak_client_secret: str = "moira-dev-secret"
