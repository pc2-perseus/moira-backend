from typing import Annotated

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from sqlmodel import Session

from moira.features.api_keys.service import ApiKeyService
from moira.internal.database import get_database_session

API_KEY_HEADER_NAME = "X-API-Key"

api_key_header = APIKeyHeader(name=API_KEY_HEADER_NAME, auto_error=False)


class ApiKeyScope(BaseModel):
    api_key_id: int
    betreiberstandort_id: int  # the database ID of the Betreiberstandort


def get_api_key_scope(
    plain_key: Annotated[str | None, Security(api_key_header)],
    database_session: Annotated[Session, Depends(get_database_session)],
) -> ApiKeyScope:
    if not plain_key:
        raise HTTPException(status_code=401, detail="API key missing")

    api_key = ApiKeyService(database_session).get_valid_api_key(plain_key)
    if api_key is None:
        # same answer for unknown, expired and revoked keys
        raise HTTPException(status_code=401, detail="Invalid API key")

    # the key comes from the DB, so its IDs are set
    assert api_key.id is not None

    return ApiKeyScope(
        api_key_id=api_key.id, betreiberstandort_id=api_key.betreiberstandort_id
    )
