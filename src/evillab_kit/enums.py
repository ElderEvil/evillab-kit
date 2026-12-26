"""Reusable enum bases."""

from enum import StrEnum


class CaseInsensitiveEnum(StrEnum):
    """StrEnum whose lookup accepts any case of the member value."""

    @classmethod
    def _missing_(cls, value: object):
        """Resolve ``value`` case-insensitively; ``None`` when it matches no member."""
        if not isinstance(value, str):
            return None
        for member in cls:
            if member.lower() == value.lower():
                return member
        return None
