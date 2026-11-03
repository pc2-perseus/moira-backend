"""
Import base data (Betreiberstandorte, NBS and their allowed combinations) from a YAML file.

Example file:

    betreiberstandorte:
      - {id_for_cid: "01", name: "Standort Alpha", short_code: "ALPHA"}
    nbs:
      - id_for_cid: "01"
        name: "Universität Siegen"
        short_code: "UNI-SI"
        authorised_project_id: "000001"   # optional, 6-digit project part of a CID
        betreiberstandorte: ["01"]

Existing entries (matched by id_for_cid) get their name, short_code and (for NBS)
authorised_project_id updated; a missing authorised_project_id clears it.
Missing links are added; nothing is ever deleted. Everything runs in one transaction.

Run with `uv run python -m moira.cli.seed --file stammdaten.yaml [--dry-run]`.
"""

from argparse import ArgumentParser, Namespace
from collections import Counter
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlmodel import Session, select

from moira.cli import Command
from moira.models import NBS, BetreiberStandort, NBSToBetreiberStandort
from moira.schemas.project_id import ProjectId

IdForCid = Annotated[str, Field(pattern=r"^\d{2}$")]
Name = Annotated[str, Field(min_length=1, max_length=255)]
ShortCode = Annotated[str, Field(min_length=1, max_length=64)]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_for_cid: IdForCid
    name: Name
    short_code: ShortCode


class BetreiberStandortEntry(_Entry):
    pass


class NBSEntry(_Entry):
    authorised_project_id: ProjectId | None = None
    betreiberstandorte: list[IdForCid] = []


class SeedData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    betreiberstandorte: list[BetreiberStandortEntry] = []
    nbs: list[NBSEntry] = []

    @model_validator(mode="after")
    def check_references(self) -> Self:
        for label, entries in [
            ("betreiberstandorte", self.betreiberstandorte),
            ("nbs", self.nbs),
        ]:
            duplicates = [
                code
                for code, count in Counter(e.id_for_cid for e in entries).items()
                if count > 1
            ]
            if duplicates:
                raise ValueError(f"duplicate id_for_cid in {label}: {duplicates}")
        known = {e.id_for_cid for e in self.betreiberstandorte}
        for entry in self.nbs:
            unknown = set(entry.betreiberstandorte) - known
            if unknown:
                raise ValueError(
                    f"NBS {entry.id_for_cid} references unknown "
                    f"Betreiberstandorte: {sorted(unknown)}"
                )
        return self


def load_seed_data(path: Path) -> SeedData:
    with path.open(encoding="utf-8") as file:
        raw = yaml.safe_load(file)
    return SeedData.model_validate(raw or {})


def apply_seed_data(session: Session, data: SeedData) -> Counter[str]:
    """Upsert everything, returns counts of created/updated/linked entries."""
    stats: Counter[str] = Counter()

    standorte: dict[str, BetreiberStandort] = {}
    for entry in data.betreiberstandorte:
        existing = session.exec(
            select(BetreiberStandort).where(
                BetreiberStandort.id_for_cid == entry.id_for_cid
            )
        ).first()
        if existing is None:
            existing = BetreiberStandort(**entry.model_dump())
            session.add(existing)
            stats["betreiberstandorte created"] += 1
        elif (existing.name, existing.short_code) != (entry.name, entry.short_code):
            existing.name = entry.name
            existing.short_code = entry.short_code
            stats["betreiberstandorte updated"] += 1
        session.flush()
        standorte[entry.id_for_cid] = existing

    for entry in data.nbs:
        nbs = session.exec(
            select(NBS).where(NBS.id_for_cid == entry.id_for_cid)
        ).first()
        if nbs is None:
            nbs = NBS(
                id_for_cid=entry.id_for_cid,
                name=entry.name,
                short_code=entry.short_code,
                authorised_project_id=entry.authorised_project_id,
            )
            session.add(nbs)
            stats["nbs created"] += 1
        elif (nbs.name, nbs.short_code, nbs.authorised_project_id) != (
            entry.name,
            entry.short_code,
            entry.authorised_project_id,
        ):
            nbs.name = entry.name
            nbs.short_code = entry.short_code
            nbs.authorised_project_id = entry.authorised_project_id
            stats["nbs updated"] += 1
        session.flush()
        assert nbs.id is not None

        for code in entry.betreiberstandorte:
            standort_id = standorte[code].id
            assert standort_id is not None
            if session.get(NBSToBetreiberStandort, (nbs.id, standort_id)) is None:
                session.add(
                    NBSToBetreiberStandort(
                        nbs_id=nbs.id, betreiberstandort_id=standort_id
                    )
                )
                stats["links created"] += 1
        session.flush()

    return stats


class SeedCommand(Command):
    description = "Import Betreiberstandorte, NBS and their links from a YAML file"

    @staticmethod
    def configure_parser(parser: ArgumentParser) -> None:
        parser.add_argument("--file", type=Path, required=True, help="YAML file")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="validate and report changes, but roll them back",
        )

    def execute(self, arguments: Namespace) -> None:
        data = load_seed_data(arguments.file)
        with self.container.session_factory() as session:
            stats = apply_seed_data(session=session, data=data)
            if arguments.dry_run:
                session.rollback()
            else:
                session.commit()
        prefix = "[dry run] " if arguments.dry_run else ""
        for key, count in sorted(stats.items()):
            print(f"{prefix}{key}: {count}")
        if not stats:
            print(f"{prefix}no changes")


if __name__ == "__main__":
    SeedCommand.main()
