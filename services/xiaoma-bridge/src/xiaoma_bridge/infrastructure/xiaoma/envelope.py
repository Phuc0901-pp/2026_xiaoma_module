"""Xiaoma v6 response envelope unwrapper & business error code mapping."""

from __future__ import annotations

from typing import Any

from xiaoma_bridge.core.exceptions import (
    AuthenticationError,
    RateLimitError,
    SchemaDriftError,
    UpstreamNotFoundError,
    UpstreamTransientError,
    ValidationError,
)


def unwrap_xiaoma_response(payload: Any, *, endpoint: str = "") -> Any:
    """Unwrap Xiaoma v6 `{error_code, msg, data, request}` envelope.

    Xiaoma error codes (API documentation.html):
    - 0: ok
    - 1000: Parameter verification failed
    - 1001: Data does not exist / query failed
    - 1005: User permission verification failed (expired/invalid token)
    - 40002: Device type error
    - 90001: Device permission verification failed
    - 90002: Device class type error
    - 90003: Rate limiter error (200 req/min/endpoint)
    """
    if not isinstance(payload, dict):
        raise SchemaDriftError(
            f"Expected JSON object envelope from {endpoint or 'xiaoma'}",
            details={"endpoint": endpoint, "type": type(payload).__name__},
        )
    if "error_code" not in payload:
        raise SchemaDriftError(
            f"Missing 'error_code' in Xiaoma response from {endpoint or 'xiaoma'}",
            details={"endpoint": endpoint, "keys": list(payload.keys())[:10]},
        )

    try:
        err_code = int(payload["error_code"])
    except (TypeError, ValueError) as exc:
        raise SchemaDriftError(
            f"Invalid 'error_code' type in {endpoint or 'xiaoma'}",
            details={"endpoint": endpoint},
        ) from exc

    msg = str(payload.get("msg", ""))
    if err_code == 0:
        return payload.get("data")
    if err_code == 1001:
        raise UpstreamNotFoundError(
            f"Xiaoma data not found ({endpoint}): {msg}",
            details={"error_code": err_code, "endpoint": endpoint},
        )
    if err_code in (1005, 90001):
        raise AuthenticationError(
            f"Xiaoma permission/token error ({err_code}): {msg}",
            details={"error_code": err_code, "endpoint": endpoint},
        )
    if err_code == 90003:
        raise RateLimitError(
            f"Xiaoma rate limit exceeded (90003): {msg}",
            details={"error_code": err_code, "endpoint": endpoint},
        )
    if err_code == 1000:
        raise ValidationError(
            f"Xiaoma parameter validation error (1000): {msg}",
            details={"error_code": err_code, "endpoint": endpoint},
        )
    if err_code in (40002, 90002):
        raise SchemaDriftError(
            f"Xiaoma device type/class error ({err_code}): {msg}",
            details={"error_code": err_code, "endpoint": endpoint},
        )
    raise UpstreamTransientError(
        f"Xiaoma upstream error ({err_code}): {msg}",
        details={"error_code": err_code, "endpoint": endpoint},
    )
