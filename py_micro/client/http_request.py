"""HTTP request helpers for py-micro client."""

from typing import Optional, Dict, Any

class HttpRequest:
    def __init__(self, method: str, url: str, params: Optional[Dict[str, str]] = None, data: Any = None, json_data: Any = None):
        self.method = method
        self.url = url
        self.params = params
        self.data = data
        self.json_data = json_data

def create_get_request(url: str, params: Optional[Dict[str, str]] = None) -> HttpRequest:
    return HttpRequest(method="GET", url=url, params=params)

def create_post_request(url: str, data: Any = None, json_data: Any = None) -> HttpRequest:
    return HttpRequest(method="POST", url=url, data=data, json_data=json_data)