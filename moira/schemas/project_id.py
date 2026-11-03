from typing import Annotated

from pydantic import Field

# The project part of a CID (<betreiberstandort>-<nbs>-<project>), e.g. "000001".
ProjectId = Annotated[str, Field(pattern=r"^\d{6}$")]
