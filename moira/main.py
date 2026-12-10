from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from dependency_injector.providers import Resource
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from moira.api import router
from moira.api.exception import (
    forbidden_handler,
    invalid_operation_handler,
    not_found_handler,
    unauthorized_handler,
    validation_handler,
)
from moira.api.middleware import (
    DatabaseMiddleware,
    RenewSessionMiddleware,
    RequestMiddleware,
)
from moira.container import Container
from moira.core.exceptions import (
    ForbiddenError,
    InvalidOperationError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    container: Container = app.state.container
    try:
        container.wire()
        container.init_resources(Resource)
        yield
    finally:
        try:
            container.shutdown_resources(Resource)
        finally:
            container.unwire()


container = Container()

settings = container.services.settings()
frontend_url = urlsplit(settings.get(env="FRONTEND_URL"))

app = FastAPI(
    version="1.0.0",
    lifespan=lifespan,
    exception_handlers={
        UnauthorizedError: unauthorized_handler,
        ForbiddenError: forbidden_handler,
        NotFoundError: not_found_handler,
        InvalidOperationError: invalid_operation_handler,
        ValidationError: validation_handler,
    },
)
app.state.container = container

app.add_middleware(DatabaseMiddleware, session=container.db.session)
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
