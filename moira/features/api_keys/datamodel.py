from datetime import datetime

from sqlmodel import Field, SQLModel


class ApiKey(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    # only the SHA-256 hash is stored, the key itself is shown once on creation
    key_hash: str = Field(unique=True, index=True)
    # first characters of the key, so that keys can be told apart in listings
    key_prefix: str
    # the key grants access to the data of exactly this Betreiberstandort
    betreiberstandort_id: int = Field(foreign_key="betreiberstandort.id", index=True)
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None
