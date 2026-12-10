from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .nbs_contingent import UTCDatetime


class ContingentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nbs_contingent_id: int
    org_unit_id: int | None
    research_unit_id: int | None
    start_date: UTCDatetime
    end_date: UTCDatetime
    # weight among the siblings, see the description in models/contingent.py
    relative_share: int
    # calculated on every read, in the unit of the resource (never stored)
    absolute_value: int


class ContingentsResponse(BaseModel):
    contingents: list[ContingentRead] = Field(serialization_alias="contingents")


class ContingentResponse(BaseModel):
    contingent: ContingentRead = Field(serialization_alias="contingent")


# The timeframe is not part of the request: the API starts the new phase and ends the
# running one on its own.
class ContingentRequestModel(BaseModel):
    nbs_contingent_id: int = Field(gt=0)
    org_unit_id: int | None = Field(default=None, gt=0)
    research_unit_id: int | None = Field(default=None, gt=0)
    relative_share: int = Field(ge=1, le=100_000)

    @model_validator(mode="after")
    def exactly_one_unit(self) -> Self:
        if (self.org_unit_id is None) == (self.research_unit_id is None):
            raise ValueError(
                "exactly one of org_unit_id and research_unit_id is needed"
            )
        return self
