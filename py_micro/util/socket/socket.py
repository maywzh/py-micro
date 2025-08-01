"""Package socket provides a pseudo socket"""

import asyncio
from typing import Optional
from queue import Queue, Empty
import threading


# Fallback Message class if transport module is not available
from py_micro.transport import Message


class Socket:
    """Socket is our pseudo socket for transport.Socket."""
    
    def __init__(self, socket_id: str):
        """
        Initialize a new socket.
        
        Args:
            socket_id: Unique identifier for the socket
        """
        self.id = socket_id
        self._closed = threading.Event()
        self._send = Queue(maxsize=128)
        self._recv = Queue(maxsize=128)
        self._remote = "remote"
        self._local = "local"
    
    def set_local(self, local: str) -> None:
        """
        Set the local address.
        
        Args:
            local: Local address string
        """
        self._local = local
    
    def set_remote(self, remote: str) -> None:
        """
        Set the remote address.
        
        Args:
            remote: Remote address string
        """
        self._remote = remote
    
    def accept(self, message: Message) -> bool:
        """
        Accept passes a message to the socket which will be processed by the call to recv.
        
        Args:
            message: Message to accept
            
        Returns:
            True if message was accepted, False if socket is closed
        """
        if self._closed.is_set():
            return False
        
        try:
            self._recv.put_nowait(message)
            return True
        except:
            return False
    
    def process(self, message: Message) -> bool:
        """
        Process takes the next message off the send queue created by a call to send.
        
        Args:
            message: Message object to populate with the next message
            
        Returns:
            True if message was processed, False if socket is closed and no messages
        """
        if self._closed.is_set():
            # Try to drain one message
            try:
                msg = self._send.get_nowait()
                message.header = msg.header
                message.body = msg.body
                return True
            except Empty:
                return False
        
        try:
            msg = self._send.get_nowait()
            message.header = msg.header
            message.body = msg.body
            return True
        except Empty:
            return False
    
    def remote(self) -> str:
        """
        Get the remote address.
        
        Returns:
            Remote address string
        """
        return self._remote
    
    def local(self) -> str:
        """
        Get the local address.
        
        Returns:
            Local address string
        """
        return self._local
    
    def send(self, message: Message) -> bool:
        """
        Send a message.
        
        Args:
            message: Message to send
            
        Returns:
            True if message was sent, False if socket is closed
        """
        if self._closed.is_set():
            return False
        
        try:
            self._send.put_nowait(message)
            return True
        except:
            return False
    
    def recv(self, message: Message) -> bool:
        """
        Receive a message.
        
        Args:
            message: Message object to populate with received message
            
        Returns:
            True if message was received, False if socket is closed
        """
        if self._closed.is_set():
            return False
        
        try:
            msg = self._recv.get_nowait()
            message.header = msg.header
            message.body = msg.body
            return True
        except Empty:
            return False
    
    def close(self) -> None:
        """
        Close the socket.
        """
        if not self._closed.is_set():
            self._closed.set()
    
    def is_closed(self) -> bool:
        """
        Check if the socket is closed.
        
        Returns:
            True if socket is closed, False otherwise
        """
        return self._closed.is_set()


def new(socket_id: str) -> Socket:
    """
    New returns a new pseudo socket which can be used in the place of a transport socket.
    Messages are sent to the socket via accept and receives from the socket via process.
    set_local/set_remote should be called before using the socket.
    
    Args:
        socket_id: Unique identifier for the socket
        
    Returns:
        New Socket instance
    """
    return Socket(socket_id)