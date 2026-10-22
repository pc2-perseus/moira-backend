from dataclasses import dataclass

from sqlmodel import Session, col, select

from moira.features.nbs.datamodel import NBS
from moira.features.nbs.responsemodel import NBSRead
from moira.features.org_units.datamodel import OrgUnit
from moira.features.org_units.responsemodel import OrgUnitRead
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.research_units.responsemodel import ResearchUnitRead


@dataclass
class Hierarchy:
    nbs: list[NBSRead]
    org_units: dict[int, OrgUnitRead]


def build_hierarchy(session: Session, sites: list[NBS]) -> Hierarchy:
    roots = {
        site.id: NBSRead(
            id=site.id,
            name=site.name,
            short_code=site.short_code,
            id_for_cid=site.id_for_cid,
        )
        for site in sites
    }
    if not roots:
        return Hierarchy(nbs=[], org_units={})

    records = {
        org.id: org
        for org in session.exec(
            select(OrgUnit).where(col(OrgUnit.nbs_id).in_(roots))
        ).all()
    }
    nodes = {
        org.id: OrgUnitRead(
            id=org.id,
            name=org.name,
            short_code=org.short_code,
            nbs_id=org.nbs_id,
        )
        for org in records.values()
    }
    for org in records.values():
        parent = records.get(org.parent_id)
        target = (
            nodes[parent.id]
            if parent is not None and parent.nbs_id == org.nbs_id
            else roots[org.nbs_id]
        )
        # Existing bad links must not cause recursive responses or lose units.
        visited = {org.id}
        ancestor = parent
        while ancestor is not None and ancestor.nbs_id == org.nbs_id:
            if ancestor.id in visited:
                target = roots[org.nbs_id]
                break
            visited.add(ancestor.id)
            ancestor = records.get(ancestor.parent_id)
        target.org_units.append(nodes[org.id])

    for research in session.exec(
        select(ResearchUnit).where(col(ResearchUnit.nbs_id).in_(roots))
    ).all():
        parent = nodes.get(research.parent_id)
        if parent is None or parent.nbs_id != research.nbs_id:
            raise ValueError(
                f"Research unit {research.id} requires a parent in its NBS; run the research-parent migration"
            )
        parent.research_units.append(ResearchUnitRead.model_validate(research))

    for node in [*roots.values(), *nodes.values()]:
        node.org_units.sort(key=lambda entry: (entry.name.casefold(), entry.id))
    for node in nodes.values():
        node.research_units.sort(key=lambda entry: (entry.name.casefold(), entry.id))

    return Hierarchy(
        nbs=sorted(roots.values(), key=lambda entry: (entry.name.casefold(), entry.id)),
        org_units=nodes,
    )
