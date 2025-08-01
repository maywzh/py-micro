# Package nats registry
# This file corresponds to go-micro/registry/nats/nats_registry.go

from .nats import new_nats_registry

# Default registry instance
DefaultRegistry = new_nats_registry()