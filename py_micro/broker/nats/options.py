"""NATS broker options for py-micro.

This module provides NATS-specific options that can be used
to configure the NATS broker behavior.
"""

from typing import Any, Dict
from .. import broker


class OptionsKey:
    """Key for NATS options."""
    pass


class DrainConnectionKey:
    """Key for drain connection option."""
    pass


def Options(opts: Dict[str, Any]) -> broker.Option:
    """Set NATS client options.
    
    Args:
        opts: NATS client options dictionary
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        options['nats_options'] = opts
    
    return set_option


def DrainConnection() -> broker.Option:
    """Enable connection draining on close.
    
    When enabled, the broker will drain the connection
    instead of immediately closing it, allowing pending
    messages to be processed.
    
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        options['drain_connection'] = True
    
    return set_option


def Servers(servers: list) -> broker.Option:
    """Set NATS server addresses.
    
    Args:
        servers: List of NATS server URLs
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        options['addrs'] = servers
    
    return set_option


def Name(name: str) -> broker.Option:
    """Set NATS client name.
    
    Args:
        name: Client name for identification
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['name'] = name
    
    return set_option


def MaxReconnectAttempts(attempts: int) -> broker.Option:
    """Set maximum reconnection attempts.
    
    Args:
        attempts: Maximum number of reconnection attempts
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['max_reconnect_attempts'] = attempts
    
    return set_option


def ReconnectTimeWait(seconds: float) -> broker.Option:
    """Set reconnection wait time.
    
    Args:
        seconds: Time to wait between reconnection attempts
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['reconnect_time_wait'] = seconds
    
    return set_option


def Token(token: str) -> broker.Option:
    """Set NATS authentication token.
    
    Args:
        token: Authentication token
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['token'] = token
    
    return set_option


def UserCredentials(creds_file: str) -> broker.Option:
    """Set NATS user credentials file.
    
    Args:
        creds_file: Path to credentials file
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['user_credentials'] = creds_file
    
    return set_option


def UserJWT(jwt_cb, sig_cb) -> broker.Option:
    """Set NATS JWT authentication.
    
    Args:
        jwt_cb: JWT callback function
        sig_cb: Signature callback function
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['user_jwt_cb'] = jwt_cb
        options['nats_options']['signature_cb'] = sig_cb
    
    return set_option


def NKey(nkey_file: str) -> broker.Option:
    """Set NATS NKey authentication.
    
    Args:
        nkey_file: Path to NKey file
        
    Returns:
        Broker option function
    """
    def set_option(options: Dict[str, Any]) -> None:
        if 'nats_options' not in options:
            options['nats_options'] = {}
        options['nats_options']['nkeys_seed'] = nkey_file
    
    return set_option