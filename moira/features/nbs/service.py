from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, col, select

from moira.features.betreiberstandorte.datamodel import BetreiberStandort
from moira.features.nbs.datamodel import NBS
from moira.features.nbs.responsemodel import NBSRead
from moira.internal.database import get_database_session
from moira.internal.hierarchy import build_hierarchy
from moira.internal.links import NBSToBetreiberStandort


def nbs_ids_for_betreiberstandort(betreiberstandort_id: int):
    # NBS which have a relation to the Betreiberstandort
    return select(NBSToBetreiberStandort.nbs_id).where(
        NBSToBetreiberStandort.betreiberstandort_id == betreiberstandort_id
    )


class NBSService:
    _database_session: Session

    def __init__(self, db_session: Session):
        self._database_session = db_session

    def get_nbs(self, id: int) -> NBS | None:
        nbs = self._database_session.exec(select(NBS).where(NBS.id == id))
        return nbs.first()

    def _with_providers(
        self,
        sites: list[NBSRead],
        allowed: Callable[[NBSRead, BetreiberStandort], bool],
    ) -> list[NBSRead]:
        if not sites:
            return sites
        by_id = {site.id: site for site in sites}
        providers = self._database_session.exec(
            select(NBSToBetreiberStandort.nbs_id, BetreiberStandort)
            .join(
                BetreiberStandort,
                col(BetreiberStandort.id)
                == NBSToBetreiberStandort.betreiberstandort_id,
            )
            .where(col(NBSToBetreiberStandort.nbs_id).in_(by_id))
        ).all()
        for nbs_id, provider in providers:
            site = by_id[nbs_id]
            if allowed(site, provider):
                site.betreiberstandorte.append(provider)
        for site in sites:
            site.betreiberstandorte.sort(
                key=lambda provider: (provider.name.casefold(), provider.id)
            )
        return sites

    def get_nbs_for_user_access(self, access: dict[str, list[str]]) -> list[NBSRead]:
        sites = self._database_session.exec(
            select(NBS)
            .where(col(NBS.id_for_cid).in_(access))
            .order_by(NBS.name, NBS.id)
        ).all()
        return self._with_providers(
            build_hierarchy(self._database_session, sites).nbs,
            lambda site, provider: provider.id_for_cid in access[site.id_for_cid],
        )

    def get_nbs_for_betreiberstandort(self, betreiberstandort_id: int) -> list[NBSRead]:
        nbs = self._database_session.exec(
            select(NBS).where(
                col(NBS.id).in_(nbs_ids_for_betreiberstandort(betreiberstandort_id))
            )
        )
        return self._with_providers(
            build_hierarchy(self._database_session, nbs.all()).nbs,
            lambda site, provider: provider.id == betreiberstandort_id,
        )

    def get_nbs_by_id_for_betreiberstandort(
        self, id: int, betreiberstandort_id: int
    ) -> NBSRead | None:
        nbs = self._database_session.exec(
            select(NBS).where(
                NBS.id == id,
                col(NBS.id).in_(nbs_ids_for_betreiberstandort(betreiberstandort_id)),
            )
        )
        site = nbs.first()
        if site is None:
            return None
        return self._with_providers(
            build_hierarchy(self._database_session, [site]).nbs,
            lambda site, provider: provider.id == betreiberstandort_id,
        )[0]


def generate_nbs_service(
    db_session: Annotated[Session, Depends(get_database_session)],
) -> NBSService:
    return NBSService(db_session)
