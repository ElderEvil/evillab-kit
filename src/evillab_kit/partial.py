"""Partial-model decorator: clone a Pydantic model with every field optional."""

from collections.abc import Callable
from copy import deepcopy
from typing import Any, TypeVar, cast

from pydantic import BaseModel, create_model
from pydantic.fields import FieldInfo

Model = TypeVar("Model", bound=type[BaseModel])


def optional(without_fields: list[str] | None = None) -> Callable[[Model], Model]:
    """Return a decorator that creates a partial model where every field is optional.

    Args:
        without_fields: Field names to exclude from the generated model.

    Returns:
        A decorator producing a subclass of ``BaseModel`` (or of the input model when
        fields are excluded) with the same name and module.
    """
    excluded = without_fields or []

    def wrapper(model: Model) -> Model:
        def make_field_optional(field: FieldInfo, default: Any = None) -> tuple[Any, FieldInfo]:
            new = deepcopy(field)
            new.default = default
            new.default_factory = None  # Pydantic rejects a factory alongside a None default.
            new.annotation = cast("Any", field.annotation) | None
            return new.annotation, new

        field_definitions: dict[str, Any] = {
            name: make_field_optional(info) for name, info in model.model_fields.items() if name not in excluded
        }
        base: type[BaseModel] = BaseModel if excluded else model
        return cast(
            "Model",
            create_model(model.__name__, __base__=base, __module__=model.__module__, **field_definitions),
        )

    return wrapper
