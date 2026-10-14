from fastapi import FastAPI

from moira.features.security.router import router as security_router
from moira.internal.database import create_datamodel

app = FastAPI()

# create database and models
create_datamodel()

# include subrouter
app.include_router(security_router)


@app.get("/")
def read_root():
    return {"Hello": "World"}
