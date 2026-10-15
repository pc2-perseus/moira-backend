import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlmodel import Session, select

from moira.features.api_keys.datamodel import ApiKey
from moira.internal.settings import Settings

KEY_PREFIX = "moira_"


class CreatedApiKey(BaseModel):
    api_key: ApiKey
    # the plain key, it cannot be recovered later
    plain_key: str

    model_config = {"arbitrary_types_allowed": True}


def hash_key(plain_key: str) -> str:
    return hashlib.sha256(plain_key.encode()).hexdigest()


def _as_utc(value: datetime) -> datetime:
    # SQLite drops the timezone
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class ApiKeyService:
    _database_session: Session

    def __init__(self, db_session: Session):
        self._database_session = db_session

    def create_api_key(
        self,
        name: str,
        betreiberstandort_id: int,
        now: datetime | None = None,
    ) -> CreatedApiKey:
        now = now or datetime.now(UTC)
        plain_key = KEY_PREFIX + secrets.token_urlsafe(32)

        api_key = ApiKey(
            name=name,
            key_hash=hash_key(plain_key),
            key_prefix=plain_key[: len(KEY_PREFIX) + 4],
            betreiberstandort_id=betreiberstandort_id,
            created_at=now,
            expires_at=now + timedelta(days=Settings().api_key_lifetime_days),
        )
        self._database_session.add(api_key)
        self._database_session.commit()
        self._database_session.refresh(api_key)
        return CreatedApiKey(api_key=api_key, plain_key=plain_key)

    def get_valid_api_key(
        self, plain_key: str, now: datetime | None = None
    ) -> ApiKey | None:
        """Returns the key if it exists, is not expired and not revoked."""
        now = now or datetime.now(UTC)
        api_key = self._database_session.exec(
            select(ApiKey).where(ApiKey.key_hash == hash_key(plain_key))
        ).first()

        if api_key is None or api_key.revoked_at is not None:
            return None
        if _as_utc(api_key.expires_at) <= now:
            return None
        return api_key

    def revoke_api_key(self, api_key: ApiKey, now: datetime | None = None) -> ApiKey:
        api_key.revoked_at = now or datetime.now(UTC)
        self._database_session.add(api_key)
        self._database_session.commit()
        self._database_session.refresh(api_key)
        return api_key
