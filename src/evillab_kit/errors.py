"""Expected application errors whose messages are safe to return to clients."""

from starlette.requests import Request
from starlette.responses import JSONResponse


class DomainError(Exception):
    """A rejected operation with a public message."""


class NotFound(DomainError):
    """The requested resource was not found."""


class AccessDenied(DomainError):
    """The caller lacks permission for this operation."""


class Conflict(DomainError):
    """The operation conflicts with the current state."""


class InvalidInput(DomainError):
    """The input violates an application constraint."""


def domain_error_response(_request: Request, exc: Exception) -> JSONResponse:
    """Handle DomainError subclasses in Starlette or FastAPI."""
    match exc:
        case NotFound():
            status = 404
        case AccessDenied():
            status = 403
        case Conflict():
            status = 409
        case InvalidInput():
            status = 422
        case DomainError():
            status = 400
        case _:
            raise exc
    return JSONResponse({"detail": str(exc)}, status_code=status)
