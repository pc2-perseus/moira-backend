import asyncio
from abc import ABC, abstractmethod
from argparse import ArgumentParser, Namespace

from dependency_injector.providers import Resource
from pydantic import ValidationError

from moira.container import Container


class Command(ABC):
    description: str

    def __init__(self, container: Container):
        self.container = container

    @classmethod
    def main(cls) -> None:
        parser = ArgumentParser(description=cls.description)
        cls.configure_parser(parser=parser)
        arguments = parser.parse_args()
        command = cls(container=Container())
        try:
            asyncio.run(command._run(arguments=arguments))
        except ValidationError as error:
            parser.error(str(error))

    @staticmethod
    def configure_parser(parser: ArgumentParser) -> None:
        """Add command-specific arguments."""

    @abstractmethod
    def execute(self, arguments: Namespace) -> None:
        pass

    async def _run(self, arguments: Namespace) -> None:
        try:
            self.container.settings_service()
            try:
                await self.container.init_resources(Resource)
                self.execute(arguments=arguments)
            finally:
                await self.container.shutdown_resources(Resource)
        finally:
            self.container.unwire()
