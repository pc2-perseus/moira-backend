from pydantic.v1 import BaseSettings


class Settings(BaseSettings):
    jwt_secret_key: str
