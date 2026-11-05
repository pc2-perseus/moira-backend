from sqlmodel import Session

from moira.models import ResearchUnitToBetreiberStandort


class ResearchUnitToBetreiberStandortRepository:
    def __init__(self, session: Session):
        self.session = session

    def find(
        self, *, research_unit_id: int, betreiberstandort_id: int
    ) -> ResearchUnitToBetreiberStandort | None:
        return self.session.get(
            ResearchUnitToBetreiberStandort,
            (research_unit_id, betreiberstandort_id),
        )

    def set_cid(
        self, *, research_unit_id: int, betreiberstandort_id: int, cid: str | None
    ) -> None:
        link = self.find(
            research_unit_id=research_unit_id,
            betreiberstandort_id=betreiberstandort_id,
        )
        if cid is None:
            if link is not None:
                self.session.delete(link)
        elif link is None:
            self.session.add(
                ResearchUnitToBetreiberStandort(
                    research_unit_id=research_unit_id,
                    betreiberstandort_id=betreiberstandort_id,
                    cid=cid,
                )
            )
        else:
            link.cid = cid
        self.session.commit()
