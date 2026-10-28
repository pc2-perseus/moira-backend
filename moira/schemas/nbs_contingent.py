from datetime import UTC
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

# timezone information is required and every value is normalized to UTC
UTCDatetime = Annotated[AwareDatetime, AfterValidator(lambda v: v.astimezone(UTC))]


class NBSContingentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nbs_id: int
    betreiberstandort_id: int
    resource_id: int
    value: int
    start_date: UTCDatetime
    end_date: UTCDatetime


class NBSContingentsResponse(BaseModel):
    nbs_contingents: list[NBSContingentRead] = Field(
        serialization_alias="nbs_contingents"
    )


class NBSContingentResponse(BaseModel):
    nbs_contingent: NBSContingentRead = Field(serialization_alias="nbs_contingent")


class NBSContingentRequestModel(BaseModel):
    nbs_id: int = Field(gt=0)
    resource_id: int = Field(gt=0)
    value: int = Field(gt=0)
    start_date: UTCDatetime
    end_date: UTCDatetime

    @model_validator(mode="after")
    def end_after_start(self) -> Self:
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        return self
