from fastapi import FastAPI

from moira.features.security.router import router as security_router

app = FastAPI()

# include subrouter
app.include_router(security_router)


@app.get("/")
def read_root():
    return {"Hello": "World"}
