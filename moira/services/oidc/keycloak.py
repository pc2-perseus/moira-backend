import re
import secrets
from datetime import UTC, datetime, timedelta

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from keycloak.pkce_utils import generate_code_verifier

from moira.core.exceptions import (
    ForbiddenError,
    InvalidOperationError,
)
from moira.schemas import Entitlement, Token
from moira.services import (
    EntitlementService,
    JWTService,
    KeycloakService,
    LoginService,
    SettingsService,
    TransactionService,
)
from moira.services.oidc import OIDC_TRANSACTION_MAX_AGE

STAFF_RID = "10000043-3"
PROJECT_PI_RID = "10000041-7"
PROJECT_PC_RID = "10000042-5"
PROJECT_MANAGER_RIDS = frozenset({PROJECT_PI_RID, PROJECT_PC_RID})

# Group names match the Entitlement fields; CID parts retain leading zeroes.
ENTITLEMENT_PATTERN = re.compile(
    r"urn:geant:dfn\.de:idm\.nrw:(?P<site>[^:]+):contextrole"
    r":rid=(?P<rid>[0-9]{8}-[0-9])"
    r":rname=(?P<rname>[^:]+)"
    r":cid=(?P<cid>(?P<betreiberstandort>[0-9]{2})-(?P<nbs>[0-9]{2})-(?P<project>[0-9]{6}))"
    r":cname=(?P<cname>[^#]+)"
    r"(?:#(?P<authority>.+))?"
)


class KeycloakOIDCLoginService(LoginService):
    def __init__(
        self,
        settings: SettingsService,
        jwt_service: JWTService,
        transactions: TransactionService,
        keycloak: KeycloakService,
        entitlements: EntitlementService,
    ):
        self.settings = settings
        self.jwt_service = jwt_service
        self.transactions = transactions
        self.keycloak = keycloak
        self.entitlements = entitlements

    def start(self, idp_hint: str) -> tuple[str, str]:
        transaction = self.transactions.create()
        url = self.keycloak.auth_url(
            redirect_uri=self.settings.get(env="OIDC_CALLBACK_URL"),
            idp_hint=idp_hint,
            **transaction,
        )
        return url, self.transactions.dump(data=transaction)

    def complete(
        self,
        raw_cookie: str | None,
        state: str,
        code: str,
        error: str,
        error_description: str,
    ) -> str:
        if error:
            raise InvalidOperationError(f"{error}: {error_description}")
        transaction = self.transactions.load(raw_cookie=raw_cookie)
        if not secrets.compare_digest(state, transaction["state"]):
            raise InvalidOperationError("State mismatch")
        token = self.keycloak.get_token(
            redirect_uri=self.settings.get(env="OIDC_CALLBACK_URL"),
            code=code,
            code_verifier=transaction["code_verifier"],
        )
        claims = self.keycloak.get_decoded_claims(
            token=token["id_token"], nonce=transaction["nonce"]
        )
        raw_entitlements = claims.get("eduperson_entitlement")
        entitlements = (
            self.entitlements.parse_entitlements(entitlements=raw_entitlements)
            if isinstance(raw_entitlements, list)
            else None
        )
        if entitlements is None or not self.entitlements.has_allowed_entitlements(
            entitlements=entitlements
        ):
            raise ForbiddenError("Not allowed")
        now = datetime.now(UTC)
        renew_until = now + timedelta(
            seconds=self.settings.get(env="SESSION_MAX_SECONDS")
        )
        return self.jwt_service.create_jwt(
            token=Token(
                sub=claims["sub"],
                name=f"{claims['given_name']} {claims['family_name']}",
                email=claims["email"],
                nbs_access=self.entitlements.get_nbs_access(entitlements=entitlements),
                authorised_project_ids=self.entitlements.get_authorised_project_ids(
                    entitlements=entitlements
                ),
                iat=now,
                exp=now
                + timedelta(seconds=self.settings.get(env="JWT_LIFETIME_SECONDS")),
                auth_time=int(now.timestamp()),
                renew_until=renew_until,
            )
        )

    def logout_url(self) -> str:
        return self.keycloak.get_logout_url(
            post_logout_redirect_uri=self.settings.get(env="FRONTEND_URL")
        )


class OIDCTransactionService(TransactionService):
    def __init__(self, settings: SettingsService):
        self.signer = URLSafeTimedSerializer(
            settings.get(env="JWT_SECRET_KEY"), salt="oidc-login"
        )

    def create(self) -> dict[str, str]:
        return {
            "state": secrets.token_urlsafe(32),
            "nonce": secrets.token_urlsafe(32),
            "code_verifier": generate_code_verifier(),
        }

    def dump(self, data: dict[str, str]) -> str:
        return self.signer.dumps(data)

    def load(self, raw_cookie: str | None) -> dict[str, str]:
        if not raw_cookie:
            raise InvalidOperationError("Invalid cookie data")
        try:
            return self.signer.loads(raw_cookie, max_age=OIDC_TRANSACTION_MAX_AGE)
        except SignatureExpired as error:
            raise InvalidOperationError("Login expired") from error
        except BadSignature as error:
            raise InvalidOperationError("Invalid login transaction") from error


class HPCNRWEntitlementService(EntitlementService):
    def parse_entitlement(self, entitlement: str) -> Entitlement | None:
        match = ENTITLEMENT_PATTERN.fullmatch(entitlement)
        if match is None:
            return None
        return Entitlement(**match.groupdict())

    def parse_entitlements(self, entitlements: list) -> list[Entitlement]:
        parsed_entitlements = []
        for entitlement in entitlements:
            parsed = self.parse_entitlement(entitlement=entitlement)
            if parsed:
                parsed_entitlements.append(parsed)
        return parsed_entitlements

    def has_allowed_entitlements(self, entitlements: list[Entitlement]) -> bool:
        return any(
            entitlement.rid == STAFF_RID or entitlement.rid in PROJECT_MANAGER_RIDS
            for entitlement in entitlements
        )

    def get_staff_entitlements(
        self, entitlements: list[Entitlement]
    ) -> list[Entitlement]:
        return [
            entitlement for entitlement in entitlements if entitlement.rid == STAFF_RID
        ]

    def get_project_entitlements(
        self, entitlements: list[Entitlement]
    ) -> list[Entitlement]:
        return [
            entitlement
            for entitlement in entitlements
            if entitlement.rid in PROJECT_MANAGER_RIDS
        ]

    def get_nbs_access(self, entitlements: list[Entitlement]) -> dict[str, list[str]]:
        granting = [
            *self.get_staff_entitlements(entitlements=entitlements),
            *self.get_project_entitlements(entitlements=entitlements),
        ]
        return {
            nbs: sorted({ent.betreiberstandort for ent in granting if ent.nbs == nbs})
            for nbs in sorted({ent.nbs for ent in granting})
        }

    def get_authorised_project_ids(
        self, entitlements: list[Entitlement]
    ) -> dict[str, list[str]]:
        # staff has full access to an NBS, which wins over any project restriction
        staff_nbs = {
            ent.nbs for ent in self.get_staff_entitlements(entitlements=entitlements)
        }
        projects = self.get_project_entitlements(entitlements=entitlements)
        return {
            nbs: sorted({ent.project for ent in projects if ent.nbs == nbs})
            for nbs in sorted({ent.nbs for ent in projects} - staff_nbs)
        }
