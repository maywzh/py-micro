"""gRPC server error handling."""

from typing import Optional

import grpc
from grpc import StatusCode

from ...errors import Error

# HTTP status codes
HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409
HTTP_PRECONDITION_FAILED = 412
HTTP_REQUEST_TIMEOUT = 408
HTTP_INTERNAL_SERVER_ERROR = 500
HTTP_NOT_IMPLEMENTED = 501
HTTP_SERVICE_UNAVAILABLE = 503


def micro_error(err: Optional[Error]) -> 'StatusCode':
    """Convert micro error to gRPC status code."""
    if not grpc or not StatusCode:
        # Fallback when grpc is not available
        return 2  # UNKNOWN
    
    if err is None:
        return StatusCode.OK
    
    # Map HTTP status codes to gRPC status codes
    code_mapping = {
        HTTP_OK: StatusCode.OK,
        HTTP_BAD_REQUEST: StatusCode.INVALID_ARGUMENT,
        HTTP_REQUEST_TIMEOUT: StatusCode.DEADLINE_EXCEEDED,
        HTTP_NOT_FOUND: StatusCode.NOT_FOUND,
        HTTP_CONFLICT: StatusCode.ALREADY_EXISTS,
        HTTP_FORBIDDEN: StatusCode.PERMISSION_DENIED,
        HTTP_UNAUTHORIZED: StatusCode.UNAUTHENTICATED,
        HTTP_PRECONDITION_FAILED: StatusCode.FAILED_PRECONDITION,
        HTTP_NOT_IMPLEMENTED: StatusCode.UNIMPLEMENTED,
        HTTP_INTERNAL_SERVER_ERROR: StatusCode.INTERNAL,
        HTTP_SERVICE_UNAVAILABLE: StatusCode.UNAVAILABLE,
    }
    
    return code_mapping.get(err.code, StatusCode.UNKNOWN)


# Go-style alias
microError = micro_error