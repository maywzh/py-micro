import json
import io
from typing import Any, Dict, Optional, Union
from ...codec.codec import BaseCodec


class ServerRequest:
    """JSON-RPC server request structure"""
    
    def __init__(self):
        self.id: Optional[Union[str, int]] = None
        self.params: Optional[bytes] = None
        self.method: str = ""
    
    def reset(self):
        """Reset request fields"""
        self.method = ""
        self.params = None
        self.id = None


class ServerResponse:
    """JSON-RPC server response structure"""
    
    def __init__(self):
        self.id: Optional[Union[str, int]] = None
        self.result: Any = None
        self.error: Optional[str] = None


class ServerCodec(BaseCodec):
    """JSON-RPC server codec implementation"""
    
    def __init__(self, conn: io.IOBase):
        super().__init__(conn)
        self.req = ServerRequest()
        self.resp = ServerResponse()
    
    def read_header(self, message):
        """Read JSON-RPC request header"""
        self.req.reset()
        
        try:
            # Read line from connection
            line = self.conn.readline()
            if not line:
                raise EOFError("Connection closed")
            
            # Parse JSON request
            request_data = json.loads(line.decode('utf-8'))
            
            # Extract request fields
            self.req.method = request_data.get('method', '')
            self.req.id = request_data.get('id')
            
            # Store raw params for later processing
            params = request_data.get('params')
            if params is not None:
                self.req.params = json.dumps(params).encode('utf-8')
            
            # Set message fields
            message.method = self.req.method
            message.id = str(self.req.id) if self.req.id is not None else ""
            
            return None
            
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            return f"JSON decode error: {e}"
        except Exception as e:
            return f"Read header error: {e}"
    
    def read_body(self, body):
        """Read JSON-RPC request body"""
        if body is None:
            return None
        
        if self.req.params is None:
            return None
        
        try:
            # Unmarshal params as array with single element
            params_array = [body]
            params_data = json.loads(self.req.params.decode('utf-8'))
            
            # If params is a list, use first element
            if isinstance(params_data, list) and len(params_data) > 0:
                # Copy data to body object
                if hasattr(body, '__dict__'):
                    if isinstance(params_data[0], dict):
                        for key, value in params_data[0].items():
                            setattr(body, key, value)
                else:
                    # For simple types, just assign
                    body = params_data[0]
            elif isinstance(params_data, dict):
                # If params is a dict, copy to body
                if hasattr(body, '__dict__'):
                    for key, value in params_data.items():
                        setattr(body, key, value)
            
            return None
            
        except (json.JSONDecodeError, AttributeError) as e:
            return f"Read body error: {e}"
    
    def write(self, message, body):
        """Write JSON-RPC response"""
        try:
            # Prepare response
            response = {
                'id': message.id,
                'result': body,
                'error': message.error if message.error else None
            }
            
            # Encode and write response
            response_data = json.dumps(response).encode('utf-8')
            response_data += b'\n'  # Add newline for line-based protocol
            
            self.conn.write(response_data)
            self.conn.flush()
            
            return None
            
        except Exception as e:
            return f"Write error: {e}"


def new_server_codec(conn: io.IOBase) -> ServerCodec:
    """Create a new JSON-RPC server codec"""
    return ServerCodec(conn)