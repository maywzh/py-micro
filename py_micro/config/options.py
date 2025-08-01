"""Configuration options for py-micro."""

from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import dataclass, field

# Forward declarations to avoid circular imports
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .source import Source
    from .reader import Reader
    from .loader import Loader
    from .encoder import Encoder
    from .secrets import Secrets
else:
    Source = 'Source'
    Reader = 'Reader'
    Loader = 'Loader'
    Encoder = 'Encoder'
    Secrets = 'Secrets'


@dataclass
class ConfigOptions:
    """Configuration options."""
    
    # Core options
    sources: List[Source] = field(default_factory=list)
    reader: Optional[Reader] = None
    loader: Optional[Loader] = None
    encoder: Optional[Encoder] = None
    secrets: Optional[Secrets] = None
    
    # Behavior options
    poll_interval: float = 60.0  # seconds
    watch_enabled: bool = True
    auto_reload: bool = True
    fail_fast: bool = False
    
    # Validation options
    validate_on_load: bool = True
    strict_mode: bool = False
    
    # Caching options
    cache_enabled: bool = True
    cache_ttl: float = 300.0  # seconds
    
    # Security options
    encryption_enabled: bool = False
    encryption_key: Optional[bytes] = None
    
    # Logging options
    log_changes: bool = True
    log_level: str = "INFO"
    logger: Optional[Any] = None
    
    # Context options
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Additional fields needed by Config class
    source_options: Dict[str, Any] = field(default_factory=dict)
    reader_options: Dict[str, Any] = field(default_factory=dict)
    loader_options: Dict[str, Any] = field(default_factory=dict)
    encoder_options: Dict[str, Any] = field(default_factory=dict)
    merger: Union[str, Any] = 'deep'
    merger_options: Dict[str, Any] = field(default_factory=dict)
    validators: List[Union[str, Any]] = field(default_factory=list)
    validator_options: Dict[str, Any] = field(default_factory=dict)
    transformers: List[Union[str, Any]] = field(default_factory=list)
    transformer_options: Dict[str, Any] = field(default_factory=dict)
    watch_interval: float = 1.0
    watch_debounce: float = 0.1
    ignore_missing: bool = True
    continue_on_error: bool = True
    async_load: bool = True
    max_concurrent: int = 10
    load_timeout: float = 30.0


@dataclass
class SourceOptions:
    """Source configuration options."""
    
    # Common options
    name: str = ""
    prefix: str = ""
    strip_prefix: bool = False
    
    # File source options
    path: str = ""
    format: str = "json"
    
    # Environment source options
    env_prefix: str = ""
    env_separator: str = "_"
    
    # CLI source options
    cli_prefix: str = ""
    cli_separator: str = "."
    
    # Remote source options
    url: str = ""
    headers: Dict[str, str] = field(default_factory=dict)
    timeout: float = 30.0
    
    # Watch options
    watch_enabled: bool = True
    poll_interval: float = 60.0
    
    # Context options
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReaderOptions:
    """Reader configuration options."""
    
    # Encoding options
    encoding: str = "utf-8"
    
    # Merge options
    merge_strategy: str = "override"  # override, merge, append
    
    # Preprocessing options
    preprocessors: List[Callable[[bytes], bytes]] = field(default_factory=list)
    
    # Validation options
    validate_format: bool = True
    
    # Context options
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LoaderOptions:
    """Loader configuration options."""
    
    # Source options
    sources: List[Source] = field(default_factory=list)
    
    # Loading options
    load_timeout: float = 30.0
    retry_attempts: int = 3
    retry_delay: float = 1.0
    
    # Sync options
    sync_enabled: bool = True
    sync_interval: float = 60.0
    
    # Watch options
    watch_enabled: bool = True
    
    # Context options
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EncoderOptions:
    """Encoder configuration options."""
    
    # Format options
    format: str = "json"
    indent: Optional[int] = None
    
    # JSON options
    json_ensure_ascii: bool = False
    json_sort_keys: bool = False
    
    # YAML options
    yaml_default_flow_style: bool = False
    yaml_allow_unicode: bool = True
    
    # TOML options
    toml_preserve_inline_tables: bool = True
    
    # Context options
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SecretsOptions:
    """Secrets configuration options."""
    
    # Encryption options
    algorithm: str = "AES-256-GCM"
    key_derivation: str = "PBKDF2"
    
    # Key options
    key: Optional[bytes] = None
    key_file: str = ""
    passphrase: str = ""
    
    # Security options
    secure_memory: bool = True
    auto_clear: bool = True
    
    # Context options
    context: Dict[str, Any] = field(default_factory=dict)


# Option setting functions
def with_sources(*sources: Source) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration sources."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.sources.extend(sources)
        return opts
    return _option


def with_reader(reader: Reader) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration reader."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.reader = reader
        return opts
    return _option


def with_loader(loader: Loader) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration loader."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.loader = loader
        return opts
    return _option


def with_encoder(encoder: Encoder) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration encoder."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.encoder = encoder
        return opts
    return _option


def with_secrets(secrets: Secrets) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set secrets manager."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.secrets = secrets
        return opts
    return _option


def with_poll_interval(interval: float) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set poll interval."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.poll_interval = interval
        return opts
    return _option


def with_watch(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable watching."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.watch_enabled = enabled
        return opts
    return _option


def with_auto_reload(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable auto reload."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.auto_reload = enabled
        return opts
    return _option


def with_fail_fast(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable fail fast."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.fail_fast = enabled
        return opts
    return _option


def with_validation(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable validation."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.validate_on_load = enabled
        return opts
    return _option


def with_strict_mode(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable strict mode."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.strict_mode = enabled
        return opts
    return _option


def with_cache(enabled: bool = True, ttl: float = 300.0) -> Callable[[ConfigOptions], ConfigOptions]:
    """Configure caching."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.cache_enabled = enabled
        opts.cache_ttl = ttl
        return opts
    return _option


def with_encryption(enabled: bool = True, key: Optional[bytes] = None) -> Callable[[ConfigOptions], ConfigOptions]:
    """Configure encryption."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.encryption_enabled = enabled
        if key is not None:
            opts.encryption_key = key
        return opts
    return _option


def with_logging(enabled: bool = True, level: str = "INFO") -> Callable[[ConfigOptions], ConfigOptions]:
    """Configure logging."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.log_changes = enabled
        opts.log_level = level
        return opts
    return _option


def with_context(**context: Any) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set context variables."""
    def _option(opts: ConfigOptions) -> ConfigOptions:
        opts.context.update(context)
        return opts
    return _option


# Source option functions
def with_source_name(name: str) -> Callable[[SourceOptions], SourceOptions]:
    """Set source name."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.name = name
        return opts
    return _option


def with_source_prefix(prefix: str, strip: bool = False) -> Callable[[SourceOptions], SourceOptions]:
    """Set source prefix."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.prefix = prefix
        opts.strip_prefix = strip
        return opts
    return _option


def with_file_path(path: str, format: str = "json") -> Callable[[SourceOptions], SourceOptions]:
    """Set file source path."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.path = path
        opts.format = format
        return opts
    return _option


def with_env_prefix(prefix: str, separator: str = "_") -> Callable[[SourceOptions], SourceOptions]:
    """Set environment variable prefix."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.env_prefix = prefix
        opts.env_separator = separator
        return opts
    return _option


def with_cli_prefix(prefix: str, separator: str = ".") -> Callable[[SourceOptions], SourceOptions]:
    """Set CLI argument prefix."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.cli_prefix = prefix
        opts.cli_separator = separator
        return opts
    return _option


def with_url(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 30.0) -> Callable[[SourceOptions], SourceOptions]:
    """Set remote URL source."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.url = url
        if headers:
            opts.headers.update(headers)
        opts.timeout = timeout
        return opts
    return _option


def with_source_watch(enabled: bool = True, interval: float = 60.0) -> Callable[[SourceOptions], SourceOptions]:
    """Configure source watching."""
    def _option(opts: SourceOptions) -> SourceOptions:
        opts.watch_enabled = enabled
        opts.poll_interval = interval
        return opts
    return _option


# Go-style option functions (capitalized names)
def WithSources(*sources: Source) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration sources (Go-style naming)."""
    return with_sources(*sources)


def WithReader(reader: Reader) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration reader (Go-style naming)."""
    return with_reader(reader)


def WithLoader(loader: Loader) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration loader (Go-style naming)."""
    return with_loader(loader)


def WithEncoder(encoder: Encoder) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set configuration encoder (Go-style naming)."""
    return with_encoder(encoder)


def WithSecrets(secrets: Secrets) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set secrets manager (Go-style naming)."""
    return with_secrets(secrets)


def WithPollInterval(interval: float) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set poll interval (Go-style naming)."""
    return with_poll_interval(interval)


def WithWatch(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable watching (Go-style naming)."""
    return with_watch(enabled)


def WithAutoReload(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable auto reload (Go-style naming)."""
    return with_auto_reload(enabled)


def WithFailFast(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable fail fast (Go-style naming)."""
    return with_fail_fast(enabled)


def WithValidation(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable validation (Go-style naming)."""
    return with_validation(enabled)


def WithStrictMode(enabled: bool = True) -> Callable[[ConfigOptions], ConfigOptions]:
    """Enable/disable strict mode (Go-style naming)."""
    return with_strict_mode(enabled)


def WithCache(enabled: bool = True, ttl: float = 300.0) -> Callable[[ConfigOptions], ConfigOptions]:
    """Configure caching (Go-style naming)."""
    return with_cache(enabled, ttl)


def WithEncryption(enabled: bool = True, key: Optional[bytes] = None) -> Callable[[ConfigOptions], ConfigOptions]:
    """Configure encryption (Go-style naming)."""
    return with_encryption(enabled, key)


def WithLogging(enabled: bool = True, level: str = "INFO") -> Callable[[ConfigOptions], ConfigOptions]:
    """Configure logging (Go-style naming)."""
    return with_logging(enabled, level)


def WithContext(**context: Any) -> Callable[[ConfigOptions], ConfigOptions]:
    """Set context variables (Go-style naming)."""
    return with_context(**context)