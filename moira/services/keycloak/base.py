from abc import ABC, abstractmethod


class KeycloakService(ABC):
    @abstractmethod
    def auth_url(
        self,
        redirect_uri: str,
        idp_hint: str,
        state: str = "",
        nonce: str = "",
        code_verifier: str = "",
    ) -> str:
        pass

    @abstractmethod
    def get_token(self, code: str, code_verifier: str, redirect_uri: str) -> dict:
        pass

    @abstractmethod
    def get_decoded_claims(self, token: str, nonce: str) -> dict:
        pass

    @abstractmethod
    def get_logout_url(self, post_logout_redirect_uri: str, id_token: str = "") -> str:
        pass
