# Package consul encoding functions
# Corresponds to go-micro/registry/consul/encoding.go

import json
import zlib
import binascii
from typing import List, Dict, Optional, Tuple, Any

from ..registry import Endpoint

def encode(buf: bytes) -> str:
    """Corresponds to go-micro encode function"""
    try:
        # Compress with zlib
        compressed = zlib.compress(buf)
        # Encode to hex string
        return binascii.hexlify(compressed).decode('ascii')
    except Exception:
        return ""

def decode(d: str) -> Optional[bytes]:
    """Corresponds to go-micro decode function"""
    try:
        # Decode from hex string
        compressed = binascii.unhexlify(d.encode('ascii'))
        # Decompress with zlib
        return zlib.decompress(compressed)
    except Exception:
        return None

def encode_endpoints(endpoints: List[Endpoint]) -> List[str]:
    """Corresponds to go-micro encodeEndpoints function"""
    tags = []
    
    for endpoint in endpoints:
        try:
            # Convert endpoint to dict
            endpoint_dict = {
                'name': endpoint.name,
                'request': endpoint.request.__dict__ if endpoint.request else None,
                'response': endpoint.response.__dict__ if endpoint.response else None,
                'metadata': endpoint.metadata or {}
            }
            
            # Marshal to JSON
            json_bytes = json.dumps(endpoint_dict, separators=(',', ':')).encode('utf-8')
            
            # Encode and add tag
            encoded = encode(json_bytes)
            if encoded:
                tags.append(f"e-{encoded}")
        except Exception:
            continue
    
    return tags

def decode_endpoints(tags: List[str]) -> List[Endpoint]:
    """Corresponds to go-micro decodeEndpoints function"""
    endpoints = []
    
    # Use the first format you find
    ver = None
    
    for tag in tags:
        if len(tag) == 0 or tag[0] != 'e':
            continue
        
        # Check version
        if ver is not None and len(tag) > 1 and tag[1] != ver:
            continue
        
        buf = None
        
        # Old encoding was plain
        if len(tag) > 1 and tag[1] == '=':
            buf = tag[2:].encode('utf-8')
        
        # New encoding is hex
        if len(tag) > 1 and tag[1] == '-':
            decoded_bytes = decode(tag[2:])
            if decoded_bytes:
                buf = decoded_bytes
        
        if buf:
            try:
                endpoint_dict = json.loads(buf.decode('utf-8'))
                
                # Create endpoint object
                endpoint = Endpoint(
                    name=endpoint_dict.get('name', ''),
                    request=endpoint_dict.get('request'),
                    response=endpoint_dict.get('response'),
                    metadata=endpoint_dict.get('metadata', {})
                )
                
                endpoints.append(endpoint)
                
                # Set version
                if len(tag) > 1:
                    ver = tag[1]
            except Exception:
                continue
    
    return endpoints

def encode_metadata(metadata: Dict[str, str]) -> List[str]:
    """Corresponds to go-micro encodeMetadata function"""
    tags = []
    
    for key, value in metadata.items():
        try:
            # Create key-value dict
            kv_dict = {key: value}
            
            # Marshal to JSON
            json_bytes = json.dumps(kv_dict, separators=(',', ':')).encode('utf-8')
            
            # Encode and add tag
            encoded = encode(json_bytes)
            if encoded:
                tags.append(f"t-{encoded}")
        except Exception:
            continue
    
    return tags

def decode_metadata(tags: List[str]) -> Dict[str, str]:
    """Corresponds to go-micro decodeMetadata function"""
    metadata = {}
    
    ver = None
    
    for tag in tags:
        if len(tag) == 0 or tag[0] != 't':
            continue
        
        # Check version
        if ver is not None and len(tag) > 1 and tag[1] != ver:
            continue
        
        buf = None
        
        # Old encoding was plain
        if len(tag) > 1 and tag[1] == '=':
            buf = tag[2:].encode('utf-8')
        
        # New encoding is hex
        if len(tag) > 1 and tag[1] == '-':
            decoded_bytes = decode(tag[2:])
            if decoded_bytes:
                buf = decoded_bytes
        
        if buf:
            try:
                kv_dict = json.loads(buf.decode('utf-8'))
                
                # Add to metadata
                for key, value in kv_dict.items():
                    metadata[key] = value
                
                # Set version
                if len(tag) > 1:
                    ver = tag[1]
            except Exception:
                continue
    
    return metadata

def encode_version(version: str) -> List[str]:
    """Corresponds to go-micro encodeVersion function"""
    try:
        encoded = encode(version.encode('utf-8'))
        if encoded:
            return [f"v-{encoded}"]
    except Exception:
        pass
    
    return []

def decode_version(tags: List[str]) -> Tuple[str, bool]:
    """Corresponds to go-micro decodeVersion function"""
    for tag in tags:
        if len(tag) < 2 or tag[0] != 'v':
            continue
        
        # Old encoding was plain
        if tag[1] == '=':
            return tag[2:], True
        
        # New encoding is hex
        if tag[1] == '-':
            decoded_bytes = decode(tag[2:])
            if decoded_bytes:
                try:
                    return decoded_bytes.decode('utf-8'), True
                except Exception:
                    continue
    
    return "", False