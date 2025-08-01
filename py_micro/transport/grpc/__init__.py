"""gRPC transport implementation for py-micro."""

from .handler import MicroTransport
from .socket import GRPCTransportClient, GRPCTransportSocket
from .proto import Message, TransportStub, TransportServicer, add_TransportServicer_to_server

import asyncio
import grpc
from grpc import aio
from typing import Any, Dict, Optional, Callable, AsyncIterator
from dataclasses import dataclass
import json
from datetime import datetime
import uuid
from abc import ABC, abstractmethod

from . import Transport, TransportMessage, TransportOptions


@dataclass
class GRPCOptions(TransportOptions):
    """gRPC transport options."""
    max_send_message_length: int = 4 * 1024 * 1024  # 4MB
    max_receive_message_length: int = 4 * 1024 * 1024  # 4MB
    keepalive_time_ms: int = 30000
    keepalive_timeout_ms: int = 5000
    keepalive_permit_without_calls: bool = True
    http2_max_pings_without_data: int = 0
    http2_min_time_between_pings_ms: int = 10000
    http2_min_ping_interval_without_data_ms: int = 300000


class GRPCTransport(Transport):
    """gRPC transport implementation."""
    
    def __init__(self) -> None:
        """Initialize gRPC transport."""
        self.options: Optional[GRPCOptions] = None
        self.server: Optional[aio.Server] = None
        self.channel: Optional[aio.Channel] = None
        self.stub: Optional[Any] = None
        self._message_handler: Optional[Callable[[TransportMessage], None]] = None
    
    async def init(self, options: TransportOptions) -> None:
        """Initialize gRPC transport."""
        if isinstance(options, GRPCOptions):
            self.options = options
        else:
            # Convert to GRPCOptions
            self.options = GRPCOptions(
                host=options.host,
                port=options.port,
                secure=options.secure,
                cert_file=options.cert_file,
                key_file=options.key_file,
                ca_file=options.ca_file,
                timeout=options.timeout,
                max_connections=options.max_connections,
                buffer_size=options.buffer_size
            )
    
    async def connect(self) -> None:
        """Connect to gRPC server."""
        if not self.options:
            raise ValueError("Transport not initialized")
        
        # Create channel options
        channel_options = [
            ('grpc.max_send_message_length', self.options.max_send_message_length),
            ('grpc.max_receive_message_length', self.options.max_receive_message_length),
            ('grpc.keepalive_time_ms', self.options.keepalive_time_ms),
            ('grpc.keepalive_timeout_ms', self.options.keepalive_timeout_ms),
            ('grpc.keepalive_permit_without_calls', self.options.keepalive_permit_without_calls),
            ('grpc.http2.max_pings_without_data', self.options.http2_max_pings_without_data),
            ('grpc.http2.min_time_between_pings_ms', self.options.http2_min_time_between_pings_ms),
            ('grpc.http2.min_ping_interval_without_data_ms', self.options.http2_min_ping_interval_without_data_ms),
        ]
        
        target = f"{self.options.host}:{self.options.port}"
        
        if self.options.secure:
            if self.options.cert_file and self.options.key_file:
                # Load client certificates
                with open(self.options.cert_file, 'rb') as f:
                    cert_data = f.read()
                with open(self.options.key_file, 'rb') as f:
                    key_data = f.read()
                
                ca_data = None
                if self.options.ca_file:
                    with open(self.options.ca_file, 'rb') as f:
                        ca_data = f.read()
                
                credentials = grpc.ssl_channel_credentials(
                    root_certificates=ca_data,
                    private_key=key_data,
                    certificate_chain=cert_data
                )
            else:
                credentials = grpc.ssl_channel_credentials()
            
            self.channel = aio.secure_channel(target, credentials, options=channel_options)
        else:
            self.channel = aio.insecure_channel(target, options=channel_options)
        
        # Create stub (this would be generated from protobuf)
        # For now, we'll use a simple message service
        # self.stub = TransportServiceStub(self.channel)
    
    async def disconnect(self) -> None:
        """Disconnect from gRPC server."""
        if self.channel:
            await self.channel.close()
    
    async def send(self, message: TransportMessage) -> None:
        """Send message over gRPC."""
        if not self.channel or not self.stub:
            raise ValueError("Not connected")
        
        # Convert to gRPC message format
        grpc_message = {
            'id': message.id,
            'topic': message.topic,
            'body': message.body.decode('utf-8'),
            'headers': message.headers,
            'timestamp': message.timestamp.isoformat(),
            'source': message.source,
            'destination': message.destination
        }
        
        # Send via gRPC stub
        # await self.stub.SendMessage(grpc_message)
        
        # For now, just log the message
        print(f"Sending gRPC message: {grpc_message}")
    
    async def receive(self) -> TransportMessage:
        """Receive message from gRPC."""
        if not self.channel or not self.stub:
            raise ValueError("Not connected")
        
        # This would be implemented with gRPC streaming
        # For now, create a dummy message
        return TransportMessage(
            id=str(uuid.uuid4()),
            topic="test",
            body=b"test message",
            headers={},
            timestamp=datetime.now(),
            source="grpc-server",
            destination="grpc-client"
        )
    
    async def close(self) -> None:
        """Close gRPC transport."""
        await self.disconnect()
        if self.server:
            await self.server.stop(grace=5)
    
    async def start_server(self, handler: Callable[[TransportMessage], None]) -> None:
        """Start gRPC server."""
        if not self.options:
            raise ValueError("Transport not initialized")
        
        self._message_handler = handler
        
        # Create server
        self.server = aio.server(options=[
            ('grpc.max_send_message_length', self.options.max_send_message_length),
            ('grpc.max_receive_message_length', self.options.max_receive_message_length),
            ('grpc.keepalive_time_ms', self.options.keepalive_time_ms),
            ('grpc.keepalive_timeout_ms', self.options.keepalive_timeout_ms),
        ])
        
        # Add service (this would be generated from protobuf)
        # transport_pb2_grpc.add_TransportServiceServicer_to_server(
        #     TransportServicer(handler), self.server
        # )
        
        # Configure TLS if needed
        if self.options.secure:
            if self.options.cert_file and self.options.key_file:
                with open(self.options.cert_file, 'rb') as f:
                    cert_data = f.read()
                with open(self.options.key_file, 'rb') as f:
                    key_data = f.read()
                
                server_credentials = grpc.ssl_server_credentials(
                    [(key_data, cert_data)]
                )
                
                listen_addr = f"{self.options.host}:{self.options.port}"
                self.server.add_secure_port(listen_addr, server_credentials)
            else:
                raise ValueError("TLS enabled but no certificate files provided")
        else:
            listen_addr = f"{self.options.host}:{self.options.port}"
            self.server.add_insecure_port(listen_addr)
        
        # Start server
        await self.server.start()
        print(f"gRPC server started on {self.options.host}:{self.options.port}")
        
        # Wait for termination
        await self.server.wait_for_termination()


class TransportServicer:
    """gRPC transport servicer."""
    
    def __init__(self, handler: Callable[[TransportMessage], None]):
        """Initialize servicer."""
        self.handler = handler
    
    async def SendMessage(self, request, context):
        """Handle incoming message."""
        try:
            message = TransportMessage(
                id=request.id,
                topic=request.topic,
                body=request.body.encode('utf-8'),
                headers=dict(request.headers),
                timestamp=datetime.fromisoformat(request.timestamp),
                source=request.source,
                destination=request.destination
            )
            
            self.handler(message)
            
            return {"success": True, "message": "Message received"}
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Error processing message: {str(e)}")
            return {"success": False, "message": str(e)}
    
    async def StreamMessages(self, request_iterator, context):
        """Handle streaming messages."""
        async for request in request_iterator:
            try:
                message = TransportMessage(
                    id=request.id,
                    topic=request.topic,
                    body=request.body.encode('utf-8'),
                    headers=dict(request.headers),
                    timestamp=datetime.fromisoformat(request.timestamp),
                    source=request.source,
                    destination=request.destination
                )
                
                self.handler(message)
                
                yield {"success": True, "message": "Message received"}
            except Exception as e:
                yield {"success": False, "message": str(e)}


# Register gRPC transport
from . import TransportFactory
TransportFactory.register('grpc', GRPCTransport)