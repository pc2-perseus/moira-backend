from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI

from moira.features.api_keys.auth import get_api_key_scope
from moira.features.org_units.router_api import router as api_orgunits_router
from moira.features.org_units.router_frontend import router as frontend_orgunits_router
from moira.features.security.router import router as security_router
from moira.features.security.user import get_user_scope
from moira.internal.database import create_datamodel
from moira.internal.settings import Settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # create database and models
    create_datamodel()
    yield


app = FastAPI(lifespan=lifespan, root_path=Settings().root_path)
# include subrouter
app.include_router(security_router)

frontend_router = APIRouter(prefix="/frontend", dependencies=[Depends(get_user_scope)])
frontend_router.include_router(frontend_orgunits_router)
app.include_router(frontend_router)

api_router = APIRouter(prefix="/api", dependencies=[Depends(get_api_key_scope)])
api_router.include_router(api_orgunits_router)
app.include_router(api_router)


@app.get("/")
def read_root():
    return {"Hello": "World"}
