from typing import Any, Optional
from ...client import Request, RequestOption, RequestOptions
from ...codec import Codec, Writer


class grpcRequest(Request):
    """GRPC request implementation."""
    
    def __init__(self, service: str, method: str, request: Any, content_type: str, opts: RequestOptions):
        self.service_name = service
        self.method_name = method
        self.content_type_value = content_type
        self.request_body = request
        self.opts = opts
        self.codec_writer: Optional[Codec] = None
    
    def content_type(self) -> str:
        """Get the content type of the request."""
        return self.content_type_value
    
    def service(self) -> str:
        """Get the service name."""
        return self.service_name
    
    def method(self) -> str:
        """Get the method name."""
        return self.method_name
    
    def endpoint(self) -> str:
        """Get the endpoint (same as method for gRPC)."""
        return self.method_name
    
    def codec(self) -> Optional[Writer]:
        """Get the codec writer."""
        return self.codec_writer
    
    def body(self) -> Any:
        """Get the request body."""
        return self.request_body
    
    def stream(self) -> bool:
        """Check if this is a streaming request."""
        return self.opts.stream


def method_to_grpc(service: str, method: str) -> str:
    """Convert service.Struct.Method to /service.Struct/Method format.
    
    service Struct.Method /service.Struct/Method.
    """
    # no method or already grpc method
    if len(method) == 0 or method[0] == '/':
        return method
    
    # assume method is Foo.Bar
    m_parts = method.split('.')
    if len(m_parts) != 2:
        return method
    
    if len(service) == 0:
        return f"/{m_parts[0]}/{m_parts[1]}"
    
    # return /pkg.Foo/Bar
    return f"/{service}.{m_parts[0]}/{m_parts[1]}"


def new_grpc_request(service: str, method: str, request: Any, content_type: str, *req_opts: RequestOption) -> Request:
    """Create a new GRPC request."""
    opts = RequestOptions()
    
    # Apply options
    for opt in req_opts:
        opt(opts)
    
    # set the content-type specified
    if len(opts.content_type) > 0:
        content_type = opts.content_type
    
    return grpcRequest(service, method, request, content_type, opts)