import json
import io
from typing import Any, Dict, Optional, Union
from ...codec.codec import BaseCodec


class ClientRequest:
    """JSON-RPC client request structure"""
    
    def __init__(self):
        self.id: Optional[Union[str, int]] = None
        self.method: str = ""
        self.params: Any = None


class ClientResponse:
    """JSON-RPC client response structure"""
    
    def __init__(self):
        self.id: Optional[Union[str, int]] = None
        self.result: Any = None
        self.error: Optional[str] = None


class ClientCodec(BaseCodec):
    """JSON-RPC client codec implementation"""
    
    def __init__(self, conn: io.IOBase):
        super().__init__(conn)
        self.pending: Dict[str, str] = {}  # Map request ID to method name
        self.resp = ClientResponse()
    
    def read_header(self, message):
        """Read JSON-RPC response header"""
        try:
            # Read line from connection
            line = self.conn.readline()
            if not line:
                raise EOFError("Connection closed")
            
            # Parse JSON response
            response_data = json.loads(line.decode('utf-8'))
            
            # Extract response fields
            self.resp.id = response_data.get('id')
            self.resp.result = response_data.get('result')
            self.resp.error = response_data.get('error')
            
            # Set message fields
            message.id = str(self.resp.id) if self.resp.id is not None else ""
            
            # Look up method name from pending requests
            if message.id in self.pending:
                message.method = self.pending[message.id]
                del self.pending[message.id]
            else:
                message.method = ""
            
            # Set error if present
            if self.resp.error:
                message.error = str(self.resp.error)
            else:
                message.error = ""
            
            return None
            
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            return f"JSON decode error: {e}"
        except Exception as e:
            return f"Read header error: {e}"
    
    def read_body(self, body):
        """Read JSON-RPC response body"""
        if body is None:
            return None
        
        if self.resp.result is None:
            return None
        
        try:
            # Copy result data to body object
            if hasattr(body, '__dict__'):
                if isinstance(self.resp.result, dict):
                    for key, value in self.resp.result.items():
                        setattr(body, key, value)
                else:
                    # For simple types, assign directly if possible
                    if hasattr(body, 'value'):
                        setattr(body, 'value', self.resp.result)
            else:
                # For simple types, just assign
                body = self.resp.result
            
            return None
            
        except AttributeError as e:
            return f"Read body error: {e}"
    
    def write(self, message, body):
        """Write JSON-RPC request"""
        try:
            # Prepare request
            request = {
                'id': message.id,
                'method': message.method,
                'params': [body] if body is not None else None
            }
            
            # Store pending request for response mapping
            if message.id:
                self.pending[message.id] = message.method
            
            # Encode and write request
            request_data = json.dumps(request).encode('utf-8')
            request_data += b'\n'  # Add newline for line-based protocol
            
            self.conn.write(request_data)
            self.conn.flush()
            
            return None
            
        except Exception as e:
            return f"Write error: {e}"


def new_client_codec(conn: io.IOBase) -> ClientCodec:
    """Create a new JSON-RPC client codec"""
    return ClientCodec(conn)