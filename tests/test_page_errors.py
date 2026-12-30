import json

import pytest
from pydantic import BaseModel, ValidationError
from starlette.requests import Request

from evillab_kit import AccessDenied, Conflict, DomainError, InvalidInput, NotFound, Page, domain_error_response


class Item(BaseModel):
    name: str


class MissingItem(NotFound):
    pass


def test_page() -> None:
    page = Page[Item].model_validate({"data": [{"name": "first"}], "count": 21})
    assert page.data[0].name == "first"
    assert page.model_dump() == {"data": [{"name": "first"}], "count": 21}
    assert Page[Item](data=[], count=21).count == 21
    with pytest.raises(ValidationError):
        Page[Item].model_validate({"data": [{}], "count": 1})


@pytest.mark.parametrize(
    ("error", "status"),
    [(DomainError, 400), (MissingItem, 404), (AccessDenied, 403), (Conflict, 409), (InvalidInput, 422)],
)
def test_domain_error(error, status) -> None:
    response = domain_error_response(Request({"type": "http"}), error("public"))
    assert response.status_code == status
    assert json.loads(bytes(response.body)) == {"detail": "public"}


def test_unexpected_error_is_not_serialized() -> None:
    with pytest.raises(RuntimeError):
        domain_error_response(Request({"type": "http"}), RuntimeError("internal"))
