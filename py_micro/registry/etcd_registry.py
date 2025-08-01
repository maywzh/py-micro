# Package etcd registry
# This file provides a convenient import for etcd registry

from .etcd.etcd import EtcdRegistry, new_etcd_registry

# Default registry instance
DefaultRegistry = new_etcd_registry()

# Alias for compatibility
NewEtcdRegistry = new_etcd_registry