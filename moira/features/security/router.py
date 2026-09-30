from fastapi import APIRouter

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/login")
def login():
    return {"message": "Hello World"}
