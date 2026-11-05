from abc import ABC, abstractmethod

from moira.schemas import Entitlement

OIDC_TRANSACTION_MAX_AGE = 300


class LoginService(ABC):
    @abstractmethod
    def start(self, idp_hint: str) -> tuple[str, str]:
        pass

    @abstractmethod
    def complete(
        self,
        raw_cookie: str | None,
        state: str,
        code: str,
        error: str,
        error_description: str,
    ) -> str:
        pass

    @abstractmethod
    def logout_url(self) -> str:
        pass


class TransactionService(ABC):
    @abstractmethod
    def create(self) -> dict[str, str]:
        pass

    @abstractmethod
    def dump(self, data: dict[str, str]) -> str:
        pass

    @abstractmethod
    def load(self, raw_cookie: str | None) -> dict[str, str]:
        pass


class EntitlementService(ABC):
    @abstractmethod
    def parse_entitlement(self, entitlement: str) -> Entitlement | None:
        pass

    @abstractmethod
    def parse_entitlements(self, entitlements: list) -> list[Entitlement]:
        pass

    @abstractmethod
    def has_allowed_entitlements(self, entitlements: list[Entitlement]) -> bool:
        pass

    @abstractmethod
    def get_staff_entitlements(
        self, entitlements: list[Entitlement]
    ) -> list[Entitlement]:
        pass

    @abstractmethod
    def get_project_entitlements(
        self, entitlements: list[Entitlement]
    ) -> list[Entitlement]:
        """Entitlements of project PIs and PCs."""

    @abstractmethod
    def get_nbs_access(self, entitlements: list[Entitlement]) -> dict[str, list[str]]:
        """NBS code -> Betreiberstandort codes, for staff, PI and PC entitlements."""

    @abstractmethod
    def get_authorised_project_ids(
        self, entitlements: list[Entitlement]
    ) -> dict[str, list[str]]:
        """NBS code -> project IDs of PI/PC entitlements, without NBSs with staff access."""
