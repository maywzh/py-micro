"""gRPC error handling and conversion utilities.

This module provides error conversion between gRPC status codes and micro errors,
corresponding to go-micro/client/grpc/error.go.
"""

import http
from typing import Any, Optional

import grpc
from grpc import StatusCode

from ...errors import Error as MicroError, new_error, parse_error


def micro_error(err: Optional[Exception]) -> Optional[Exception]:
    """Convert gRPC errors to micro errors.
    
    This function corresponds to the microError function in go-micro/client/grpc/error.go.
    It converts gRPC status errors to micro errors with appropriate HTTP status codes.
    
    Args:
        err: The error to convert. Can be None, a MicroError, or a gRPC error.
        
    Returns:
        The converted error, or None if no error was provided.
    """
    # No error
    if err is None:
        return None
    
    # Already a micro error
    if isinstance(err, MicroError):
        return err
    
    # Handle gRPC errors - try to extract status first
    status_obj = None
    if grpc:
        try:
            # Try to get status from gRPC error
            if hasattr(grpc, 'status') and hasattr(grpc.status, 'from_call'):
                status_obj = grpc.status.from_call(err)
            elif hasattr(err, 'code') and hasattr(err, 'details'):
                # Direct gRPC RpcError
                status_obj = err
        except Exception:
            pass
    
    if status_obj is not None:
        try:
            # Get status code and message
            if hasattr(status_obj, 'code') and callable(status_obj.code):
                status_code = status_obj.code()
            else:
                status_code = getattr(status_obj, 'code', StatusCode.UNKNOWN)
            
            if hasattr(status_obj, 'details') and callable(status_obj.details):
                message = status_obj.details()
            else:
                message = getattr(status_obj, 'details', str(err))
            
            # Return first error from details (if available)
            # Note: In Python gRPC, details are typically strings, not error objects
            # So we skip the details[0].(error) conversion from Go version
            
            # Try to decode micro *errors.Error
            if message:
                try:
                    parsed_error = parse_error(message)
                    if parsed_error and parsed_error.code > 0:
                        return parsed_error  # actually a micro error
                except Exception:
                    # Not a micro error, continue
                    pass
            
            # Fallback: create new micro error
            http_status = micro_status_from_grpc_code(status_code)
            return new_error(
                id="go.micro.client",
                detail=message or "gRPC error",
                code=http_status
            )
            
        except Exception:
            # Fallback for any issues with gRPC error handling
            pass
    
    # Handle other gRPC-like errors (e.g., from grpcio-status)
    if hasattr(err, 'code') and callable(getattr(err, 'code')):
        try:
            status_code = err.code()
            message = str(err)
            http_status = micro_status_from_grpc_code(status_code)
            
            return new_error(
                id="go.micro.client",
                detail=message,
                code=http_status
            )
        except Exception:
            pass
    
    # Fallback: return original error
    return err


def micro_status_from_grpc_code(code: Any) -> int:
    """Convert gRPC status code to HTTP status code.
    
    This function corresponds to the microStatusFromGrpcCode function in
    go-micro/client/grpc/error.go.
    
    Args:
        code: The gRPC status code (can be StatusCode enum or integer).
        
    Returns:
        The corresponding HTTP status code as integer (matching Go's int32).
    """
    # Handle both enum values and integer codes
    if hasattr(code, 'value'):
        code_value = code.value[0] if isinstance(code.value, tuple) else code.value
    else:
        code_value = int(code) if code is not None else StatusCode.UNKNOWN
    
    # Map gRPC status codes to HTTP status codes (matching Go implementation exactly)
    if code_value == StatusCode.OK:
        return http.HTTPStatus.OK.value
    elif code_value == StatusCode.INVALID_ARGUMENT:
        return http.HTTPStatus.BAD_REQUEST.value
    elif code_value == StatusCode.DEADLINE_EXCEEDED:
        return http.HTTPStatus.REQUEST_TIMEOUT.value
    elif code_value == StatusCode.NOT_FOUND:
        return http.HTTPStatus.NOT_FOUND.value
    elif code_value == StatusCode.ALREADY_EXISTS:
        return http.HTTPStatus.CONFLICT.value
    elif code_value == StatusCode.PERMISSION_DENIED:
        return http.HTTPStatus.FORBIDDEN.value
    elif code_value == StatusCode.UNAUTHENTICATED:
        return http.HTTPStatus.UNAUTHORIZED.value
    elif code_value == StatusCode.FAILED_PRECONDITION:
        return http.HTTPStatus.PRECONDITION_FAILED.value
    elif code_value == StatusCode.UNIMPLEMENTED:
        return http.HTTPStatus.NOT_IMPLEMENTED.value
    elif code_value == StatusCode.INTERNAL:
        return http.HTTPStatus.INTERNAL_SERVER_ERROR.value
    elif code_value == StatusCode.UNAVAILABLE:
        return http.HTTPStatus.SERVICE_UNAVAILABLE.value
    else:
        # Default case - matches Go's fallback
        return http.HTTPStatus.INTERNAL_SERVER_ERROR.value


# Additional utility functions for error handling

def is_grpc_error(err: Exception) -> bool:
    """Check if an error is a gRPC error.
    
    Args:
        err: The error to check.
        
    Returns:
        True if the error is a gRPC error, False otherwise.
    """
    if grpc and hasattr(err, 'code') and hasattr(err, 'details'):
        return True
    
    # Check for grpcio-status errors
    if hasattr(err, 'code') and callable(getattr(err, 'code')):
        return True
    
    return False


def extract_grpc_status(err: Exception) -> tuple[Optional[Any], Optional[str]]:
    """Extract gRPC status code and message from an error.
    
    Args:
        err: The error to extract information from.
        
    Returns:
        A tuple of (status_code, message). Both can be None if extraction fails.
    """
    try:
        if grpc and hasattr(err, 'code') and hasattr(err, 'details'):
            return err.code(), err.details()
        
        if hasattr(err, 'code') and callable(getattr(err, 'code')):
            return err.code(), str(err)
    
    except Exception:
        pass
    
    return None, None


# Export main functions
__all__ = [
    'micro_error',
    'micro_status_from_grpc_code',
    'is_grpc_error',
    'extract_grpc_status',
]