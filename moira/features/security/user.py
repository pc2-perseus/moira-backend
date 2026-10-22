from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request, Response
from jwt import InvalidTokenError
from pydantic import BaseModel
from sqlmodel import Session, select

from moira.features.nbs.datamodel import NBS
from moira.features.security.jwt import (
    COOKIE_JWT_NAME,
    decode_jwt,
    renew_jwt,
    set_jwt_cookie,
)
from moira.internal.database import get_database_session


class User(BaseModel):
    name: str
    email: str
    nbs_access: dict[str, list[str]]


class UserScope(BaseModel):
    nbs_id: int  # the database ID of the NBS


def get_current_user(request: Request, response: Response) -> User:
    jwt_cookie = request.cookies.get(COOKIE_JWT_NAME)
    if jwt_cookie:
        try:
            payload = decode_jwt(jwt_cookie)

            renewed_token = renew_jwt(payload)

            # if is set the token can be renewed
            if renewed_token:
                set_jwt_cookie(response, renewed_token)

            return User(
                name=payload.name,
                email=payload.email,
                nbs_access=payload.nbs_access,
            )
        except InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

    else:
        raise HTTPException(status_code=401, detail="User not authorized")


def get_user_scope(
    user: Annotated[User, Depends(get_current_user)],
    database_session: Annotated[Session, Depends(get_database_session)],
    nbs_id: Annotated[int, Query(gt=0)],
) -> UserScope:
    user_nbs_statment = select(NBS).where(NBS.id == nbs_id)
    nbs = database_session.exec(user_nbs_statment).first()
    if nbs is None or nbs.id_for_cid not in user.nbs_access:
        raise HTTPException(status_code=403, detail="NBS not allowed")

    # at this point nbs is not none, so nbs.id is also not none because it comes directly from the DB
    assert nbs.id is not None

    return UserScope(nbs_id=nbs.id)
