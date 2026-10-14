from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI

from moira.features.org_units.router_frontend import router as frontend_orgunits_router
from moira.features.security.router import router as security_router
from moira.features.security.user import get_user_scope
from moira.internal.database import create_datamodel


@asynccontextmanager
async def lifespan(app: FastAPI):
    # create database and models
    create_datamodel()
    yield


app = FastAPI(lifespan=lifespan)
# include subrouter
app.include_router(security_router)

frontend_router = APIRouter(prefix="/frontend", dependencies=[Depends(get_user_scope)])
frontend_router.include_router(frontend_orgunits_router)

app.include_router(frontend_router)


@app.get("/")
def read_root():
    return {"Hello": "World"}
