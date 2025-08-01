from typing import Any, Dict, Optional
from ...codec import Codec, Reader
from ...codec.bytes import Frame

import grpc


class response:
    """GRPC response implementation."""
    
    def __init__(self, conn: Any, stream: Any, codec: Any, gcodec: Codec):
        self.conn = conn
        self.stream = stream
        self.codec_encoding = codec  # encoding.Codec
        self.gcodec = gcodec  # codec.Codec
    
    def codec(self) -> Reader:
        """Read the response."""
        return self.gcodec
    
    def header(self) -> Dict[str, str]:
        """Read the header."""
        try:
            if not self.stream or not hasattr(self.stream, 'initial_metadata'):
                return {}
            
            md = self.stream.initial_metadata()
            if not md:
                return {}
            
            hdr = {}
            for k, v in md:
                if isinstance(v, (list, tuple)):
                    hdr[k] = ','.join(str(val) for val in v)
                else:
                    hdr[k] = str(v)
            
            return hdr
            
        except Exception:
            return {}
    
    def read(self) -> bytes:
        """Read the undecoded response."""
        try:
            f = Frame()
            if self.gcodec and hasattr(self.gcodec, 'read_body'):
                err = self.gcodec.read_body(f)
                if err:
                    raise err
                return f.data if hasattr(f, 'data') else b''
            else:
                return b''
        except Exception as e:
            raise e