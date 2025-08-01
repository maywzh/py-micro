import json
from typing import Dict, Any, Optional
import aiohttp

from py_micro.registry.types import Registry
from py_micro.registry import DefaultRegistry
from py_micro.selector import Strategy, random_strategy
from py_micro.metadata import Metadata, new_context

from .options import Options
from .roundtripper import RoundTripper


def write(response_writer, content_type: str, status: int, body: str) -> None:
    """Write sets the status and body on a http ResponseWriter.
    
    Args:
        response_writer: HTTP response writer object
        content_type: Content type header value
        status: HTTP status code
        body: Response body
    """
    if hasattr(response_writer, 'send_response'):
        response_writer.send_response(status)
        response_writer.send_header('Content-Length', str(len(body)))
        response_writer.send_header('Content-Type', content_type)
        response_writer.end_headers()
        response_writer.wfile.write(body.encode('utf-8'))


def write_bad_request_error(response_writer, err: Exception) -> None:
    """WriteBadRequestError sets a 400 status code.
    
    Args:
        response_writer: HTTP response writer object
        err: Error to include in response
    """
    try:
        raw_body = json.dumps({"error": str(err)})
        write(response_writer, "application/json", 400, raw_body)
    except Exception as json_err:
        write_internal_server_error(response_writer, json_err)


def write_internal_server_error(response_writer, err: Exception) -> None:
    """WriteInternalServerError sets a 500 status code.
    
    Args:
        response_writer: HTTP response writer object
        err: Error to include in response
    """
    try:
        raw_body = json.dumps({"error": str(err)})
        write(response_writer, "application/json", 500, raw_body)
    except Exception:
        # Log error if logger is available
        print(f"Error writing internal server error: {err}")


def new_round_tripper(*opts) -> RoundTripper:
    """NewRoundTripper creates a new RoundTripper with options.
    
    Args:
        *opts: Option functions
        
    Returns:
        RoundTripper: Configured round tripper
    """
    options = Options(registry=DefaultRegistry)
    for opt in opts:
        opt(options)
    
    return RoundTripper(
        rt=None,  # Use default transport
        st=random_strategy,
        opts=options
    )


def request_to_context(request) -> Dict[str, Any]:
    """RequestToContext puts the request headers into context metadata.
    
    Args:
        request: HTTP request object
        
    Returns:
        Dict[str, Any]: Context with metadata
    """
    ctx = {}
    md = {}
    
    if hasattr(request, 'headers'):
        for key, value in request.headers.items():
            if isinstance(value, list):
                md[key] = ','.join(value)
            else:
                md[key] = str(value)
    
    return new_context(ctx, md)