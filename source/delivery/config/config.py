"""Configuration loading for the project.

This module reads every supported config file in a directory and exposes the
values through one simple interface, regardless of the file format.

How it works
------------
1. A *backend* knows how to read ONE file format (JSON, TOML, INI) and turn it
   into a plain Python dict.
2. The ``Config`` class scans a directory, picks the right backend for each
   file based on its extension, and stores the result.
3. Each file's name (without extension) becomes a top-level "namespace", so
   files can never overwrite each other's keys.

Example
-------
Given this directory::

    config/
        app.json     -> {"debug": true}
        db.toml      -> host = "localhost"
                        port = 5432
        legacy.ini   -> [paths]
                        logs = /var/log

You can read values with dotted keys::

    config = Config("config/").load()

    config.get("app.debug")              # True
    config.get("db.host")                # "localhost"
    config.get("db.timeout", 30)         # 30 (default, key is missing)
    config.require("db.port")            # 5432, or raises ConfigError
    config.get("legacy.paths.logs")      # "/var/log"

Adding a new file format
------------------------
Subclass ``ConfigBackend``, set ``extensions``, implement ``load``, then
register it::

    class YamlBackend(ConfigBackend):
        extensions = (".yaml", ".yml")

        def load(self, path: Path) -> ConfigData:
            ...

    config = Config("config/")
    config.register_backend(YamlBackend())

Requirements
------------
Python 3.11+ (for the standard library ``tomllib``). On older versions,
install ``tomli`` and change the import to ``import tomli as tomllib``.
"""

from __future__ import annotations

import configparser
import json
import tomllib
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar

# A parsed config file: keys are strings, values can be anything the format
# supports (strings, numbers, booleans, lists, nested dicts, ...).
ConfigData = dict[str, Any]

# Unique marker used to tell "key is missing" apart from "key is set to None".
_MISSING = object()


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #


class ConfigError(Exception):
    """Raised when configuration cannot be loaded or a required key is missing."""


# --------------------------------------------------------------------------- #
# Backends: one class per file format
# --------------------------------------------------------------------------- #


class ConfigBackend(ABC):
    """Base class for all file-format backends.

    A backend has exactly one job: read a single file and return its contents
    as a dict. It does not know about directories, namespaces or lookups; that
    is the ``Config`` class's job.

    Attributes:
        extensions: File extensions this backend handles, lowercase and
            including the dot, e.g. ``(".json",)``.
    """

    extensions: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def load(self, path: Path) -> ConfigData:
        """Read ``path`` and return its contents as a dict.

        Args:
            path: Location of the file to read.

        Returns:
            The parsed contents of the file.

        Raises:
            Exception: Any parsing or IO error. ``Config.load`` wraps these
                in a ``ConfigError`` that includes the file name.
        """


class JsonBackend(ConfigBackend):
    """Reads ``.json`` files. The top level of the file must be an object."""

    extensions = (".json",)

    def load(self, path: Path) -> ConfigData:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError("top level of a JSON config must be an object ({...})")
        return data


class TomlBackend(ConfigBackend):
    """Reads ``.toml`` files."""

    extensions = (".toml",)

    def load(self, path: Path) -> ConfigData:
        # tomllib requires the file to be opened in binary mode.
        with path.open("rb") as file:
            return tomllib.load(file)


class IniBackend(ConfigBackend):
    """Reads ``.ini`` and ``.cfg`` files.

    Each ``[section]`` becomes a nested dict. Unlike JSON and TOML, INI has no
    types: every value comes back as a string (``"5432"``, not ``5432``).
    Convert values where you use them, e.g. ``int(config.get("db.port"))``.
    """

    extensions = (".ini", ".cfg")

    def load(self, path: Path) -> ConfigData:
        # interpolation=None stops "%" in values being treated as a variable.
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(path, encoding="utf-8")

        return {name: dict(parser[name]) for name in parser.sections()}


# --------------------------------------------------------------------------- #
# Config: the public interface the rest of the project uses
# --------------------------------------------------------------------------- #


class Config:
    """Loads all supported config files from a directory and serves values.

    Every file becomes a namespace named after the file (without extension),
    so ``db.toml`` containing ``host = "x"`` is read as ``config.get("db.host")``.

    Typical use is two steps: create the object, then call ``load()``.
    Nothing is read from disk until ``load()`` is called.

    Attributes:
        directory: The folder that is scanned for config files.
    """

    def __init__(
        self,
        directory: str | Path,
        backends: list[ConfigBackend] | None = None,
    ) -> None:
        """Prepare a config handler. Does not touch the disk yet.

        Args:
            directory: Folder containing the config files.
            backends: Backends to use. Defaults to JSON, TOML and INI.
        """
        self.directory: Path = Path(directory)

        # Maps an extension (".json") to the backend that reads it.
        self._backends_by_extension: dict[str, ConfigBackend] = {}

        # Parsed contents, keyed by file name: {"db": {...}, "app": {...}}
        self._data: ConfigData = {}

        if backends is None:
            backends = [JsonBackend(), TomlBackend(), IniBackend()]
        for backend in backends:
            self.register_backend(backend)

    # -- setup ------------------------------------------------------------- #

    def register_backend(self, backend: ConfigBackend) -> None:
        """Teach this handler a new file format.

        If another backend already handles one of the same extensions, the
        new one replaces it.

        Args:
            backend: The backend to add.
        """
        for extension in backend.extensions:
            self._backends_by_extension[extension.lower()] = backend

    # -- loading ----------------------------------------------------------- #

    def load(self) -> Config:
        """Read every supported file in the directory.

        Files with unsupported extensions, and sub-directories, are ignored.
        Calling this again re-reads everything from disk (useful for reloads).

        Returns:
            ``self``, so you can write ``Config("config/").load()``.

        Raises:
            ConfigError: If the directory does not exist, a file cannot be
                parsed, or two files share the same name (e.g. ``app.json``
                and ``app.toml``).
        """
        if not self.directory.is_dir():
            raise ConfigError(f"Config directory not found: {self.directory}")

        loaded: ConfigData = {}

        for path in sorted(self.directory.iterdir()):
            backend = self._find_backend(path)
            if backend is None:
                continue  # not a file we can read, skip it

            namespace = path.stem
            if namespace in loaded:
                raise ConfigError(
                    f"Two config files share the name '{namespace}'. "
                    f"Rename {path.name} or remove the duplicate."
                )

            loaded[namespace] = self._read_file(backend, path)

        # Only replace the old data once everything loaded successfully, so a
        # failed reload never leaves a half-updated config.
        self._data = loaded
        return self

    def _find_backend(self, path: Path) -> ConfigBackend | None:
        """Return the backend for ``path``, or ``None`` if it is not supported."""
        if not path.is_file():
            return None
        return self._backends_by_extension.get(path.suffix.lower())

    @staticmethod
    def _read_file(backend: ConfigBackend, path: Path) -> ConfigData:
        """Read one file, adding the file name to any error message."""
        try:
            return backend.load(path)
        except Exception as error:
            raise ConfigError(f"Could not read {path}: {error}") from error

    # -- reading values ---------------------------------------------------- #

    def get(self, key: str, default: Any = None) -> Any:
        """Look up a value using a dotted key.

        The first part of the key is the file name, the rest walks into the
        nested data: ``"db.connection.host"`` means file ``db``, then
        ``connection``, then ``host``.

        Args:
            key: Dotted path to the value.
            default: Returned if any part of the path does not exist.

        Returns:
            The value found, or ``default``.

        Note:
            Keys that themselves contain a dot cannot be reached this way.
        """
        current: Any = self._data

        for part in key.split("."):
            if not isinstance(current, dict) or part not in current:
                return default
            current = current[part]

        return current

    def require(self, key: str) -> Any:
        """Like ``get``, but a missing key is an error instead of ``None``.

        Use this for settings the program cannot run without, so it fails
        early with a clear message.

        Args:
            key: Dotted path to the value.

        Returns:
            The value found.

        Raises:
            ConfigError: If the key does not exist.
        """
        value = self.get(key, _MISSING)
        if value is _MISSING:
            raise ConfigError(f"Missing required config key: '{key}'")
        return value

    def __repr__(self) -> str:
        files = ", ".join(self._data) or "nothing loaded"
        return f"Config(directory={str(self.directory)!r}, files=[{files}])"