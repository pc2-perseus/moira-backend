import json
from argparse import ArgumentParser, Namespace
from datetime import UTC, datetime, timedelta

from moira.cli import Command
from moira.schemas import Token
from moira.services import JWTService, SettingsService


class TokenCommand(Command):
    description = "Generate a Moira JWT"

    @staticmethod
    def configure_parser(parser: ArgumentParser) -> None:
        parser.add_argument("--subject", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--email", required=True)
        # a token acts either for NBS users or for a single Betreiberstandort
        scope = parser.add_mutually_exclusive_group(required=True)
        scope.add_argument(
            "--nbs-access",
            type=json.loads,
            help='NBS-to-provider grants as JSON, e.g. {"01": ["01", "02"]}',
        )
        parser.add_argument(
            "--authorised-project-ids",
            type=json.loads,
            help=(
                "Restrict NBS access to project subtrees as JSON, "
                'e.g. {"01": ["123123"]}; requires --nbs-access'
            ),
        )
        scope.add_argument(
            "--betreiberstandort",
            help="Code (id_for_cid) of the Betreiberstandort the token acts for",
        )

    def execute(self, arguments: Namespace) -> None:
        if arguments.authorised_project_ids and not arguments.nbs_access:
            raise SystemExit("--authorised-project-ids requires --nbs-access")
        settings: SettingsService = self.container.settings_service()
        now = datetime.now(UTC)
        token = Token(
            sub=arguments.subject.strip(),
            name=arguments.name.strip(),
            email=arguments.email.strip(),
            nbs_access=arguments.nbs_access or {},
            authorised_project_ids=arguments.authorised_project_ids or {},
            betreiberstandort=(arguments.betreiberstandort or "").strip() or None,
            iat=now,
            exp=now + timedelta(days=settings.get(env="SERVICE_TOKEN_LIFETIME_DAYS")),
            auth_time=int(now.timestamp()),
        )
        jwt_service: JWTService = self.container.jwt_service()
        print(jwt_service.create_jwt(token=token))


if __name__ == "__main__":
    TokenCommand.main()
