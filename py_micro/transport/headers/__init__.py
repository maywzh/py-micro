"""Headers package for internal micro global constants."""

# Message header is a header for internal message communication.
MESSAGE = "Micro-Topic"

# Request header is a message header for internal request communication.
REQUEST = "Micro-Service"

# Error header contains an error message.
ERROR = "Micro-Error"

# Endpoint header.
ENDPOINT = "Micro-Endpoint"

# Method header.
METHOD = "Micro-Method"

# ID header.
ID = "Micro-ID"

# Prefix used to prefix headers.
PREFIX = "Micro-"

# Namespace header.
NAMESPACE = "Micro-Namespace"

# Protocol header.
PROTOCOL = "Micro-Protocol"

# Target header.
TARGET = "Micro-Target"

# ContentType header.
CONTENT_TYPE = "Content-Type"

# SpanID header.
SPAN_ID = "Micro-Span-ID"

# TraceIDKey header.
TRACE_ID_KEY = "Micro-Trace-ID"

# Stream header.
STREAM = "Micro-Stream"

# Export all constants
__all__ = [
    "MESSAGE",
    "REQUEST", 
    "ERROR",
    "ENDPOINT",
    "METHOD",
    "ID",
    "PREFIX",
    "NAMESPACE",
    "PROTOCOL",
    "TARGET",
    "CONTENT_TYPE",
    "SPAN_ID",
    "TRACE_ID_KEY",
    "STREAM",
]