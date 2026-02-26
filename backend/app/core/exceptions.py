"""
app/core/exceptions.py
-----------------------
Custom exception classes and shared HTTP error responses for UCRP.

Centralising exceptions here means:
  - Route handlers stay clean (raise, don't build HTTPException inline)
  - Error messages are consistent across the entire API
  - Easy to extend with logging hooks later
"""

from fastapi import HTTPException, status


# ── Auth Exceptions ──────────────────────────────────────────────────────────

class CredentialsException(HTTPException):
    """Raised when JWT credentials are missing or invalid."""
    def __init__(self, detail: str = "Could not validate credentials"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class TokenExpiredException(HTTPException):
    """Raised when the JWT token has expired."""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )


class InactiveUserException(HTTPException):
    """Raised when a deactivated user attempts to authenticate."""
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )


# ── Permission / RBAC Exceptions ─────────────────────────────────────────────

class PermissionDeniedException(HTTPException):
    """Raised when the user's role is insufficient for the action."""
    def __init__(self, detail: str = "You do not have permission to perform this action."):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )


class TenantMismatchException(HTTPException):
    """
    Raised when a user tries to access a resource that belongs
    to a different tenant (state/city/department).
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: resource belongs to a different tenant.",
        )


# ── Resource Exceptions ───────────────────────────────────────────────────────

class NotFoundException(HTTPException):
    """Raised when a requested resource does not exist."""
    def __init__(self, resource: str = "Resource"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource} not found.",
        )


class AlreadyExistsException(HTTPException):
    """Raised when trying to create a resource that already exists."""
    def __init__(self, resource: str = "Resource"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{resource} already exists.",
        )


# ── Validation / Business Logic Exceptions ────────────────────────────────────

class BadRequestException(HTTPException):
    """Raised for invalid request data or business-logic violations."""
    def __init__(self, detail: str = "Bad request."):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
        )


class UnprocessableException(HTTPException):
    """Raised when the request is well-formed but semantically incorrect."""
    def __init__(self, detail: str = "Unprocessable request."):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
        )


# ── Upload Exceptions ─────────────────────────────────────────────────────────

class FileTooLargeException(HTTPException):
    """Raised when an uploaded file exceeds the size limit."""
    def __init__(self, max_mb: int = 5):
        super().__init__(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds the {max_mb}MB limit.",
        )


class InvalidFileTypeException(HTTPException):
    """Raised when an uploaded file has an unsupported MIME type."""
    def __init__(self, allowed: list = None):
        allowed_str = ", ".join(allowed) if allowed else "image/jpeg, image/png, image/webp"
        super().__init__(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Invalid file type. Allowed types: {allowed_str}",
        )
