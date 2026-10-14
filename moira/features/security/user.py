from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from jwt import InvalidTokenError
from pydantic import BaseModel
from sqlmodel import Session, col, select

from moira.features.org_units.datamodel import (
    NBS,
    BetreiberStandort,
    NBSToBetreiberStandort,
)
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
    nbs: str
    betreiberstandorte: list[str] | None


class UserScope(BaseModel):
    nbs_id: int  # the database ID of the NBS
    betreiberstandort_ids: list[int]  # the database IDs of the Betreiberstandorte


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
                nbs=payload.nbs,
                betreiberstandorte=payload.betreiberstandort,
            )
        except InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

    else:
        raise HTTPException(status_code=401, detail="User not authorized")


def get_user_scope(
    user: Annotated[User, Depends(get_current_user)],
    database_session: Annotated[Session, Depends(get_database_session)],
) -> UserScope:
    # verify that the NBS of the user is in the database
    user_nbs_statment = select(NBS).where(NBS.id_for_cid == user.nbs)
    nbs = database_session.exec(user_nbs_statment).first()
    if nbs is None:
        raise HTTPException(status_code=403)

    # at this point nbs is not none, so nbs.id is also not none because it comes directly from the DB
    assert nbs.id is not None

    # The token only holds codes (id_for_cid) and the IdP data can differ from ours.
    # Join the link table so that only Betreiberstandorte the user's NBS may use remain.
    betreiberstandorte_ids = database_session.exec(
        select(BetreiberStandort.id)
        .join(
            NBSToBetreiberStandort,
            col(NBSToBetreiberStandort.betreiberstandort_id)
            == col(BetreiberStandort.id),
        )
        .where(
            NBSToBetreiberStandort.nbs_id == nbs.id,
            col(BetreiberStandort.id_for_cid).in_(user.betreiberstandorte or []),
        )
    ).all()

    return UserScope(
        nbs_id=nbs.id,
        betreiberstandort_ids=[id for id in betreiberstandorte_ids if id is not None],
    )
