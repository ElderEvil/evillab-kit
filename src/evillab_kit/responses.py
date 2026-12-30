"""Generic response schemas for common API patterns."""

from typing import Any

from pydantic import BaseModel

#: OpenAPI response declaration for an operation whose wire body is always JSON ``null`` -- a 200
#: action acknowledgement with no payload. Not a Pydantic model because nothing can serialize a
#: top-level ``null`` through ``response_model`` without changing the body.
NULL_BODY_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"content": {"application/json": {"schema": {"anyOf": [{"type": "null"}]}}}}
}


class MessageResponse(BaseModel):
    """Generic message response."""

    msg: str


class CountResponse(BaseModel):
    """Generic count response."""

    count: int


class Page[T](BaseModel):
    """One page of results with the total matching count before pagination."""

    data: list[T]
    count: int
