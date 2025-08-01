from typing import Optional
from urllib.parse import urlparse
import requests
from requests.adapters import HTTPAdapter

from py_micro.selector import Strategy, random_strategy

from .options import Options


class RoundTripper(HTTPAdapter):
    """Custom HTTP adapter that uses service registry for routing."""
    
    def __init__(self, rt=None, st=None, opts=None):
        super().__init__()
        self.rt = rt or requests.adapters.HTTPAdapter()
        self.st = st or random_strategy
        self.opts = opts or Options()
    
    def send(self, request, **kwargs):
        """Send HTTP request using service registry.
        
        Args:
            request: HTTP request object
            **kwargs: Additional arguments
            
        Returns:
            Response: HTTP response
        """
        if not self.opts.registry:
            # Fallback to default behavior
            return super().send(request, **kwargs)
        
        try:
            # Parse the URL to get the service name
            parsed_url = urlparse(request.url)
            service_name = parsed_url.netloc
            
            # Get service from registry
            services = self.opts.registry.get_service(service_name)
            if not services:
                raise Exception(f"Service {service_name} not found")
            
            # Use strategy to select a service instance
            next_service = self.st(services)
            
            # Rudimentary retry 3 times
            for i in range(3):
                try:
                    service_instance = next_service()
                    if not service_instance:
                        continue
                    
                    # Update request URL with service address
                    request.url = request.url.replace(service_name, service_instance.address)
                    
                    # Send request
                    response = self.rt.send(request, **kwargs)
                    if response:
                        return response
                        
                except Exception as e:
                    if i == 2:  # Last attempt
                        continue
            
            raise Exception("failed request")
            
        except Exception:
            raise Exception("failed request")