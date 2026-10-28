from collections.abc import Sequence
from datetime import datetime, timedelta
from fractions import Fraction

from moira.core.exceptions import ValidationError
from moira.models import Contingent, NBSContingent
from moira.repositories.contingent import ContingentRepository

from .base import ContingentPhaseService, ContingentValueService
from .time import as_utc


def _parent_id(contingent: Contingent) -> int | None:
    # Org- and ResearchUnits share the OrgUnit id space as parent
    unit = contingent.associated_unit
    return unit.parent_id if unit is not None else None


class RepositoryContingentValueService(ContingentValueService):
    def __init__(self, repository: ContingentRepository):
        self.repository = repository

    def absolute_values(self, contingents: Sequence[Contingent]) -> dict[int, int]:
        # the contingents active at one point in time, shared by all with the same key
        active_cache: dict[tuple[int, datetime], list[Contingent]] = {}

        values: dict[int, int] = {}
        for contingent in contingents:
            if contingent.id is None:
                continue
            at = as_utc(contingent.start_date)
            key = (contingent.nbs_contingent_id, at)
            if key not in active_cache:
                active_cache[key] = self.repository.find_active(
                    nbs_contingent_id=contingent.nbs_contingent_id, at=at
                )
            values[contingent.id] = self._absolute_value(
                contingent=contingent, active=active_cache[key]
            )
        return values

    @staticmethod
    def _absolute_value(contingent: Contingent, active: list[Contingent]) -> int:
        # See the description in models/contingent.py:
        #     NBSContingent.value * fraction(root OrgUnit) * ... * fraction(unit)
        # with fraction = relative_share / sum(relative_share of all siblings).
        # Siblings are the contingents active at the start of this one with the same parent.
        by_org_unit = {c.org_unit_id: c for c in active if c.org_unit_id is not None}

        value = Fraction(contingent.nbs_contingent.value)
        node: Contingent | None = contingent
        while node is not None:
            parent_id = _parent_id(node)
            total = sum(c.relative_share for c in active if _parent_id(c) == parent_id)
            value *= Fraction(node.relative_share, total)

            if parent_id is None:
                break
            node = by_org_unit.get(parent_id)
            if node is None:
                # a unit below an OrgUnit without a share at that time gets nothing
                return 0
        return value.numerator // value.denominator


class RepositoryContingentPhaseService(ContingentPhaseService):
    def __init__(self, repository: ContingentRepository):
        self.repository = repository

    def assign(
        self,
        nbs_contingent: NBSContingent,
        org_unit_id: int | None,
        research_unit_id: int | None,
        relative_share: int,
        now: datetime,
    ) -> Contingent:
        now = as_utc(now)
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow = today + timedelta(days=1)
        nbs_start = as_utc(nbs_contingent.start_date)
        nbs_end = as_utc(nbs_contingent.end_date)
        assert nbs_contingent.id is not None

        phases = self.repository.find_by(
            nbs_contingent_id=nbs_contingent.id,
            org_unit_id=org_unit_id,
            research_unit_id=research_unit_id,
        )

        # A phase that has not started yet (e.g. created earlier today) is not history,
        # so correcting it must not create yet another overlapping phase.
        pending = next((c for c in phases if as_utc(c.start_date) > now), None)
        if pending is not None:
            pending.relative_share = relative_share
            return self.repository.save(entity=pending)

        running = next(
            (c for c in phases if as_utc(c.start_date) <= now < as_utc(c.end_date)),
            None,
        )

        # The first phase starts today, every further one starts after the running one
        # (end exclusive, so there is neither a gap nor an overlap).
        start = tomorrow if running is not None else max(today, nbs_start)
        if start >= nbs_end:
            raise ValidationError("NBSContingent ends before the new phase would start")

        phase = Contingent(
            nbs_contingent_id=nbs_contingent.id,
            org_unit_id=org_unit_id,
            research_unit_id=research_unit_id,
            start_date=start,
            end_date=nbs_end,
            relative_share=relative_share,
        )
        if running is None:
            return self.repository.save_all([phase])[0]

        running.end_date = start
        return self.repository.save_all([running, phase])[1]
