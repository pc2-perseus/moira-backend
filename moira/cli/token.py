import json
from argparse import ArgumentParser, Namespace
from datetime import UTC, datetime, timedelta

from moira.cli import Command
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.repositories.nbs import NBSRepository
from moira.schemas import Token
from moira.services import JWTService, SettingsService


class TokenCommand(Command):
    description = "Generate a Moira JWT"

    @staticmethod
    def configure_parser(parser: ArgumentParser) -> None:
        parser.add_argument("--subject", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--email", required=True)
        # Explicit NBS grants or an operator with grants for its assigned NBS.
        scope = parser.add_mutually_exclusive_group(required=True)
        scope.add_argument(
            "--nbs-access",
            type=json.loads,
            help='NBS-to-provider grants as JSON, e.g. {"01": ["01", "02"]}',
        )
        parser.add_argument(
            "--authorized-group-ids",
            type=json.loads,
            help=(
                "Restrict NBS access to group subtrees as JSON, "
                'e.g. {"01": ["123123"]}; requires --nbs-access'
            ),
        )
        scope.add_argument(
            "--betreiberstandort",
            help=(
                "Code (id_for_cid) of the Betreiberstandort the token acts for; "
                "includes full NBS grants for all NBS assigned to it"
            ),
        )

    def execute(self, arguments: Namespace) -> None:
        if arguments.authorized_group_ids and not arguments.nbs_access:
            raise SystemExit("--authorized-group-ids requires --nbs-access")
        betreiberstandort = (arguments.betreiberstandort or "").strip() or None
        nbs_access = arguments.nbs_access or {}
        if arguments.betreiberstandort is not None:
            with self.container.db.session_factory() as session:
                if not betreiberstandort or not BetreiberStandortRepository(
                    session
                ).find_by(codes=[betreiberstandort]):
                    raise SystemExit("Unknown Betreiberstandort")
                nbs_access = {
                    nbs.id_for_cid: [betreiberstandort]
                    for nbs in NBSRepository(session).find_by(
                        betreiberstandort_code=betreiberstandort
                    )
                }
        settings: SettingsService = self.container.services.settings()
        now = datetime.now(UTC)
        token = Token(
            sub=arguments.subject.strip(),
            name=arguments.name.strip(),
            email=arguments.email.strip(),
            nbs_access=nbs_access,
            authorized_group_ids=arguments.authorized_group_ids or {},
            betreiberstandort=betreiberstandort,
            iat=now,
            exp=now + timedelta(days=settings.get(env="SERVICE_TOKEN_LIFETIME_DAYS")),
            auth_time=int(now.timestamp()),
        )
        jwt_service: JWTService = self.container.services.jwt()
        print(jwt_service.create_jwt(token=token))


if __name__ == "__main__":
    TokenCommand.main()
