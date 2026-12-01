from typing import Annotated

from pydantic import Field

# Authorization group ID: the project part of a CID, e.g. "000001" in "01-02-000001".
GroupId = Annotated[str, Field(pattern=r"^\d{6}$")]
