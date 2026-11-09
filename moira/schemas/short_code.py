from typing import Annotated

from pydantic import Field

# Short code of an OrgUnit or ResearchUnit: 1-10 characters, letters a-z only.
UnitShortCode = Annotated[str, Field(min_length=1, max_length=10, pattern=r"^[a-z]+$")]
