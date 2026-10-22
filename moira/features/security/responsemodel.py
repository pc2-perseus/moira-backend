from pydantic import BaseModel

from moira.features.security.user import User


class UserResponse(BaseModel):
    user: User
