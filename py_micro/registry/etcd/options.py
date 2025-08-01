# Package etcd options
# This file corresponds to go-micro/registry/etcd/options.go

from typing import Any, Dict, Optional
from ..options import Option

class AuthKey:
    """Context key for auth credentials"""
    pass

class LogConfigKey:
    """Context key for log config"""
    pass

class AuthCreds:
    """Authentication credentials"""
    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password

def Auth(username: str, password: str) -> Option:
    """Auth allows you to specify username/password."""
    def _auth_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[AuthKey] = AuthCreds(username, password)
    return _auth_option

def LogConfig(config: Dict[str, Any]) -> Option:
    """LogConfig allows you to set etcd log config."""
    def _log_config_option(options):
        if not hasattr(options, 'context'):
            options.context = {}
        options.context[LogConfigKey] = config
    return _log_config_option