"""Shared offset pagination bounds, usable as FastAPI query dependencies."""

from typing import Annotated

from pydantic import BaseModel, Field

PageLimit = Annotated[int, Field(ge=1, le=1000)]


class Pagination(BaseModel):
    """A page of rows; 1,000 supports complete-roster dashboard fetches."""

    skip: int = Field(0, ge=0)
    limit: PageLimit = 100


class OffsetPagination(Pagination):
    """Public ``offset`` parameter name for offset-based APIs."""

    skip: int = Field(0, alias="offset", ge=0)
