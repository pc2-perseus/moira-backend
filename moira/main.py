from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from moira.features.api_keys.auth import get_api_key_scope
from moira.features.nbs.router import router as nbs_router
from moira.features.nbs.router_admin import router as admin_nbs_router
from moira.features.org_units.router import router as orgunits_router
from moira.features.research_units.router import router as researchunits_router
from moira.features.security.router import router as security_router
from moira.features.security.user import get_current_user
from moira.internal.database import create_datamodel
from moira.internal.settings import Settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # create database and models
    create_datamodel()
    yield


settings = Settings()
app = FastAPI(lifespan=lifespan, root_path=settings.root_path)
frontend_url = urlsplit(settings.frontend_url)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[f"{frontend_url.scheme}://{frontend_url.netloc}"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# include subrouter
app.include_router(security_router)

session_router = APIRouter(dependencies=[Depends(get_current_user)])
session_router.include_router(nbs_router)
session_router.include_router(orgunits_router)
session_router.include_router(researchunits_router)
app.include_router(session_router)

admin_router = APIRouter(prefix="/admin", dependencies=[Depends(get_api_key_scope)])
admin_router.include_router(admin_nbs_router)
app.include_router(admin_router)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"Hello": "World"}
