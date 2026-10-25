from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from dependency_injector.providers import Resource
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from moira.api import router
from moira.api.middleware import (
    DatabaseMiddleware,
    RenewSessionMiddleware,
    RequestMiddleware,
)
from moira.container import Container


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    container: Container = app.state.container
    try:
        container.wire()
        await container.init_resources(Resource)
        yield
    finally:
        try:
            await container.shutdown_resources(Resource)
        finally:
            container.unwire()


container = Container()

settings = container.settings_service()
frontend_url = urlsplit(settings.get(env="FRONTEND_URL"))

app = FastAPI(lifespan=lifespan)
app.state.container = container

app.add_middleware(DatabaseMiddleware, session=container.session)
app.add_middleware(RenewSessionMiddleware)
app.add_middleware(RequestMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[f"{frontend_url.scheme}://{frontend_url.netloc}"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
