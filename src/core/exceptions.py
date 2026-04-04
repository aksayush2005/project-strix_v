"""
Comprehensive error handling and custom exceptions for AegisGuard++

Implements proper error responses, logging, and exception hierarchy.
"""

import logging
import traceback
from typing import Any
from fastapi import Request, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

logger = logging.getLogger(__name__)


class AegisGuardException(Exception):
    """Base exception for all AegisGuard++ application errors."""
    
    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "INTERNAL_ERROR",
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)


class ValidationException(AegisGuardException):
    """Request validation error."""
    
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="VALIDATION_ERROR",
            details=details,
        )


class AuthenticationException(AegisGuardException):
    """Authentication failure."""
    
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="AUTH_FAILED",
        )


class AuthorizationException(AegisGuardException):
    """Insufficient permissions."""
    
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
        )


class ResourceNotFoundException(AegisGuardException):
    """Resource not found."""
    
    def __init__(self, resource: str, identifier: Any):
        super().__init__(
            message=f"{resource} not found: {identifier}",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="NOT_FOUND",
            details={"resource": resource, "identifier": str(identifier)},
        )


class ConflictException(AegisGuardException):
    """Resource already exists or conflict."""
    
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
            details=details,
        )


class RateLimitException(AegisGuardException):
    """Rate limit exceeded."""
    
    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code="RATE_LIMIT_EXCEEDED",
        )


class ExternalServiceException(AegisGuardException):
    """External API/service failure."""
    
    def __init__(self, service: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=f"{service} service error: {message}",
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="EXTERNAL_SERVICE_ERROR",
            details={"service": service, **(details or {})},
        )


class InvalidOperationException(AegisGuardException):
    """Invalid operation for current state."""
    
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_OPERATION",
            details=details,
        )


def format_error_response(exc: AegisGuardException, request_id: str | None = None) -> dict[str, Any]:
    """Format error response for JSON output."""
    response = {
        "error": {
            "code": exc.error_code,
            "message": exc.message,
            "status_code": exc.status_code,
        }
    }
    
    if exc.details:
        response["error"]["details"] = exc.details
    
    if request_id:
        response["request_id"] = request_id
    
    return response


async def aegisguard_exception_handler(request: Request, exc: AegisGuardException) -> JSONResponse:
    """Handle AegisGuard++ exceptions."""
    request_id = getattr(request.state, "request_id", None)
    
    logger.warning(
        "AegisGuard exception: code=%s status=%d message=%s request_id=%s",
        exc.error_code,
        exc.status_code,
        exc.message,
        request_id,
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=format_error_response(exc, request_id),
    )


async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """Handle Pydantic validation errors."""
    request_id = getattr(request.state, "request_id", None)
    
    # Extract field-level errors
    errors = []
    for error in exc.errors():
        field = ".".join(str(x) for x in error["loc"][1:])
        errors.append({
            "field": field,
            "message": error["msg"],
            "type": error["type"],
        })
    
    logger.warning(
        "Validation error: %d field(s) invalid request_id=%s",
        len(errors),
        request_id,
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "status_code": 400,
                "details": {"fields": errors},
            },
            "request_id": request_id,
        },
    )


async def database_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Handle database errors."""
    request_id = getattr(request.state, "request_id", None)
    
    # Determine error type
    if isinstance(exc, IntegrityError):
        error_code = "INTEGRITY_ERROR"
        message = "Data integrity violation"
        status_code = status.HTTP_409_CONFLICT
    else:
        error_code = "DATABASE_ERROR"
        message = "Database operation failed"
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    logger.error(
        "Database error: code=%s request_id=%s\n%s",
        error_code,
        request_id,
        traceback.format_exc(),
    )
    
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": error_code,
                "message": message,
                "status_code": status_code,
            },
            "request_id": request_id,
        },
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    request_id = getattr(request.state, "request_id", None)
    
    logger.error(
        "Unexpected error: type=%s request_id=%s\n%s",
        type(exc).__name__,
        request_id,
        traceback.format_exc(),
    )
    
    # Don't expose internal details in production
    from src.core.config import settings
    
    if settings.app_env == "production":
        message = "Internal server error"
    else:
        message = str(exc)
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": message,
                "status_code": 500,
            },
            "request_id": request_id,
        },
    )
