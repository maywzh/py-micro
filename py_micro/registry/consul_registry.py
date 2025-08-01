# Package consul registry
# This file provides a convenient import for consul registry

from .consul.consul import ConsulRegistry, new_consul_registry

# Default registry instance
DefaultRegistry = new_consul_registry()

# Alias for compatibility
NewConsulRegistry = new_consul_registry