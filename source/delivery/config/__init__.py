"""Configuration package.

Loads and saves project settings from JSON, TOML and INI files in a
directory, and exposes them through one dotted-key interface.

Example:
    from delivery.config import Config

    settings = Config("config/").load()
    settings.get("db.host")
"""

# Standard library
# (none needed)

# Third-party libraries
# (none needed; tomli-w is only imported inside TomlBackend when saving)

# Internal dependencies
from .config import (
    Config,
    ConfigBackend,
    ConfigData,
    ConfigError,
    IniBackend,
    JsonBackend,
    TomlBackend,
)

__all__ = [
    "Config",
    "ConfigBackend",
    "ConfigData",
    "ConfigError",
    "IniBackend",
    "JsonBackend",
    "TomlBackend",
]