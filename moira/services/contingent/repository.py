from collections.abc import Sequence
from datetime import datetime, timedelta
from fractions import Fraction

from moira.core.exceptions import ValidationError
from moira.models import Contingent, NBSContingent
from moira.repositories.contingent import ContingentRepository
from moira.services.audit.recorder import record_assignment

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

        all_contingents = self.repository.find_by(nbs_contingent_id=nbs_contingent.id)
        phases = [
            c
            for c in all_contingents
            if c.org_unit_id == org_unit_id and c.research_unit_id == research_unit_id
        ]

        # A phase that has not started yet (e.g. created earlier today) is not history,
        # so correcting it must not create yet another overlapping phase. The affected
        # contingents of other units were already moved on by the first request.
        pending = next((c for c in phases if as_utc(c.start_date) > now), None)
        if pending is not None:
            self._audit(
                "CONTINGENT_ASSIGN",
                nbs_contingent,
                pending,
                old_share=pending.relative_share,
                new_share=relative_share,
                effective_from=pending.start_date,
            )
            pending.relative_share = relative_share
            return self.repository.save(entity=pending)

        running = next(
            (c for c in phases if as_utc(c.start_date) <= now < as_utc(c.end_date)),
            None,
        )

        # New phases start tomorrow at the earliest. Further edits before they start
        # update the pending phase above instead of creating another one.
        start = max(tomorrow, nbs_start)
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
        self._audit(
            "CONTINGENT_ASSIGN",
            nbs_contingent,
            phase,
            old_share=running.relative_share if running is not None else None,
            new_share=relative_share,
            effective_from=start,
        )
        changed: list[Contingent] = []
        if running is not None:
            running.end_date = start
            changed.append(running)

        # A changed share (or a new unit) changes the fractions of the siblings and with
        # them the absolute values below them. Their relative shares stay as they are, but
        # as a contingent is calculated at its start they need a new phase from the moment
        # the new phase starts.
        changed.extend(
            self._continue_affected(
                all_contingents=all_contingents,
                unit_parent_id=self.repository.unit_parent_id(
                    org_unit_id=org_unit_id, research_unit_id=research_unit_id
                ),
                org_unit_id=org_unit_id,
                research_unit_id=research_unit_id,
                now=now,
                start=start,
                end=nbs_end,
            )
        )
        return self.repository.save_all([*changed, phase])[-1]

    def remove(
        self,
        nbs_contingent: NBSContingent,
        org_unit_id: int | None,
        research_unit_id: int | None,
        now: datetime,
    ) -> None:
        now = as_utc(now)
        tomorrow = (now + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        start = max(tomorrow, as_utc(nbs_contingent.start_date))
        assert nbs_contingent.id is not None

        all_contingents = self.repository.find_by(nbs_contingent_id=nbs_contingent.id)
        phases = [
            c
            for c in all_contingents
            if c.org_unit_id == org_unit_id and c.research_unit_id == research_unit_id
        ]
        pending = [c for c in phases if as_utc(c.start_date) > now]
        running = next(
            (c for c in phases if as_utc(c.start_date) <= now < as_utc(c.end_date)),
            None,
        )
        changed: list[Contingent] = []
        if running is not None and as_utc(running.end_date) > start:
            running.end_date = start
            changed.append(running)
        if not pending and not changed:
            return

        old_share = (
            pending[0].relative_share
            if pending
            else running.relative_share
            if running is not None
            else None
        )
        self._audit(
            "CONTINGENT_REMOVE",
            nbs_contingent,
            Contingent(
                nbs_contingent_id=nbs_contingent.id,
                org_unit_id=org_unit_id,
                research_unit_id=research_unit_id,
                start_date=start,
                end_date=as_utc(nbs_contingent.end_date),
                relative_share=0,
            ),
            old_share=old_share,
            new_share=None,
            effective_from=start,
        )
        changed.extend(
            self._continue_affected(
                all_contingents=all_contingents,
                unit_parent_id=self.repository.unit_parent_id(
                    org_unit_id=org_unit_id, research_unit_id=research_unit_id
                ),
                org_unit_id=org_unit_id,
                research_unit_id=research_unit_id,
                now=now,
                start=start,
                end=as_utc(nbs_contingent.end_date),
            )
        )
        self.repository.save_all(changed, deleted=pending)

    def _audit(
        self,
        action: str,
        nbs_contingent: NBSContingent,
        unit: Contingent,
        *,
        old_share: int | None,
        new_share: int | None,
        effective_from: datetime,
    ) -> None:
        assert nbs_contingent.id is not None
        record_assignment(
            self.repository.session,
            action,
            nbs_contingent_id=nbs_contingent.id,
            org_unit_id=unit.org_unit_id,
            research_unit_id=unit.research_unit_id,
            old_share=old_share,
            new_share=new_share,
            effective_from=effective_from,
        )

    @staticmethod
    def _continue_affected(
        all_contingents: list[Contingent],
        unit_parent_id: int | None,
        org_unit_id: int | None,
        research_unit_id: int | None,
        now: datetime,
        start: datetime,
        end: datetime,
    ) -> list[Contingent]:
        """
        Ends the running contingents of the siblings of a unit and of everything below
        the unit and its siblings at `start` and returns the old and the continued phases.
        Contingents that started at `start` themselves are consistent already, because
        every contingent is calculated with the ones active at its start.
        """
        if start >= end:
            return []

        def is_unit(c: Contingent) -> bool:
            return (
                c.org_unit_id == org_unit_id and c.research_unit_id == research_unit_id
            )

        running = [
            c
            for c in all_contingents
            if as_utc(c.start_date) <= now < as_utc(c.end_date)
            and as_utc(c.start_date) < start
            # A phase ending here without a continuation was explicitly removed.
            and as_utc(c.end_date) > start
            and not is_unit(c)
        ]
        # units that already got a phase starting later need nothing more
        moved_on = {
            (c.org_unit_id, c.research_unit_id)
            for c in all_contingents
            if as_utc(c.start_date) > now
        }

        affected = {id(c) for c in running if _parent_id(c) == unit_parent_id}
        # org units whose children are affected: the siblings and the unit itself
        org_ids = {c.org_unit_id for c in running if id(c) in affected} - {None}
        if org_unit_id is not None:
            org_ids.add(org_unit_id)

        changed = True
        while changed:
            changed = False
            for c in running:
                if id(c) not in affected and _parent_id(c) in org_ids:
                    affected.add(id(c))
                    changed = True
                    if c.org_unit_id is not None:
                        org_ids.add(c.org_unit_id)

        result: list[Contingent] = []
        for c in running:
            if id(c) not in affected or (c.org_unit_id, c.research_unit_id) in moved_on:
                continue
            c.end_date = start
            result.extend(
                [
                    c,
                    Contingent(
                        nbs_contingent_id=c.nbs_contingent_id,
                        org_unit_id=c.org_unit_id,
                        research_unit_id=c.research_unit_id,
                        start_date=start,
                        end_date=end,
                        relative_share=c.relative_share,
                    ),
                ]
            )
        return result
