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

Changing and saving settings
----------------------------
::

    config.set("db.port", 5433)    # changes the in-memory copy only
    config.save()                  # writes db.toml back to disk

``set`` only changes memory. ``save`` writes just the files that were
changed, and writes each one safely: a temporary file is written first and
then swapped in, so a crash mid-save cannot leave a half-written config file.

Saving rebuilds a file from the loaded data, so **comments and formatting in
that file are lost**. Writing TOML needs the third-party ``tomli-w`` package
(``pip install tomli-w``); JSON and INI need nothing extra.

Adding a new file format
------------------------
Subclass ``ConfigBackend``, set ``extensions``, implement ``load`` (and
``dump`` if the format should be saveable), then register it::

    class YamlBackend(ConfigBackend):
        extensions = (".yaml", ".yml")

        def load(self, path: Path) -> ConfigData:
            ...

    config = Config("config/")
    config.register_backend(YamlBackend())
"""

from __future__ import annotations

import configparser
import json
import tomllib
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar

import os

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

    def dump(self, path: Path, data: ConfigData) -> None:
        """Write ``data`` to ``path`` in this backend's format.

        Optional. Backends that cannot write can leave this alone, and
        ``Config.save`` will report that the format does not support saving.

        Args:
            path: File to write. Any existing content is overwritten.
            data: The contents to write.

        Raises:
            NotImplementedError: If this backend does not support writing.
        """
        raise NotImplementedError(f"{type(self).__name__} does not support saving")


class JsonBackend(ConfigBackend):
    """Reads ``.json`` files. The top level of the file must be an object."""

    extensions = (".json",)

    def load(self, path: Path) -> ConfigData:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError("top level of a JSON config must be an object ({...})")
        return data

    def dump(self, path: Path, data: ConfigData) -> None:
        with path.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
            file.write("\n")


class TomlBackend(ConfigBackend):
    """Reads ``.toml`` files."""

    extensions = (".toml",)

    def load(self, path: Path) -> ConfigData:
        # tomllib requires the file to be opened in binary mode.
        with path.open("rb") as file:
            return tomllib.load(file)

    def dump(self, path: Path, data: ConfigData) -> None:
        # tomllib can only read, so writing needs the tomli-w package.
        try:
            import tomli_w
        except ImportError as error:
            raise ImportError(
                "Saving TOML needs the 'tomli-w' package: pip install tomli-w"
            ) from error

        with path.open("wb") as file:
            tomli_w.dump(data, file)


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

    def dump(self, path: Path, data: ConfigData) -> None:
        parser = configparser.ConfigParser(interpolation=None)

        for section, values in data.items():
            if not isinstance(values, dict):
                raise ValueError(
                    f"'{section}' must be a [section] of key = value pairs"
                )
            parser[section] = {
                key: self._to_text(section, key, value)
                for key, value in values.items()
            }

        with path.open("w", encoding="utf-8") as file:
            parser.write(file)

    @staticmethod
    def _to_text(section: str, key: str, value: Any) -> str:
        """Convert a value to the string that INI stores."""
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, (str, int, float)):
            return str(value)
        raise ValueError(
            f"[{section}] {key}: INI can only store text, numbers and booleans"
        )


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
        """Prepare a config handler. Does not touch the disk yet. *

        Args:
            directory: Folder containing the config files.
            backends: Backends to use. Defaults to JSON, TOML and INI.

        * Will check to make sure the config directory exists, creates it of not
        """
        self.directory: Path = Path(directory)

        # checks the config/ folder exists, creates one if not
        if not self._check_configDirExists():
            os.mkdir(self.directory)

        # Maps an extension (".json") to the backend that reads it.
        self._backends_by_extension: dict[str, ConfigBackend] = {}

        # Parsed contents, keyed by file name: {"db": {...}, "app": {...}}
        self._data: ConfigData = {}

        # Which file each namespace came from: {"db": Path("config/db.toml")}
        self._sources: dict[str, Path] = {}

        # Namespaces changed with set() that have not been saved yet.
        self._dirty: set[str] = set()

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
        Calling this again re-reads everything from disk (useful for reloads)
        and discards any changes made with ``set()`` that were not saved.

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
        sources: dict[str, Path] = {}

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
            sources[namespace] = path

        # Only replace the old data once everything loaded successfully, so a
        # failed reload never leaves a half-updated config.
        self._data = loaded
        self._sources = sources
        self._dirty.clear()
        return self

    def _find_backend(self, path: Path) -> ConfigBackend | None:
        """Return the backend for ``path``, or ``None`` if it is not supported."""
        if not path.is_file():
            return None
        return self._backends_by_extension.get(path.suffix.lower())


    def _check_configDirExists(self) -> bool:
        """
        Checks config folder exists

        Returns True if it does,
        Returns False if it doesn't
        """
        folder = self.directory

        if os.path.exists(folder):
            return True

        return False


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

    # -- changing and saving values ---------------------------------------- #

    def set(self, key: str, value: Any) -> None:
        """Change a value in memory. Call ``save()`` to write it to disk.

        Uses the same dotted keys as ``get``. Missing levels below the file
        name are created, so ``set("db.pool.size", 5)`` works even if
        ``pool`` does not exist yet. The file itself must already exist
        (it must have been found by ``load()``).

        Always change values through ``set``. Editing a dict returned by
        ``get`` would not be noticed by ``save``.

        Args:
            key: Dotted path, e.g. ``"db.port"``.
            value: The new value.

        Raises:
            ConfigError: If the file part of the key is unknown, the key is
                only a file name, or the path runs through a value that is
                not a section (e.g. ``"db.port.x"`` when ``port`` is a number).
        """
        namespace, *path_parts = key.split(".")

        if namespace not in self._data:
            known = ", ".join(self._data) or "none"
            raise ConfigError(
                f"Unknown config file '{namespace}'. Loaded files: {known}"
            )
        if not path_parts:
            raise ConfigError(f"Cannot replace a whole file; use '{namespace}.<key>'")

        *parents, last = path_parts
        node: Any = self._data[namespace]

        for part in parents:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                raise ConfigError(f"Cannot set '{key}': '{part}' is not a section")

        node[last] = value
        self._dirty.add(namespace)

    @property
    def has_unsaved_changes(self) -> bool:
        """``True`` if ``set()`` has changed something that ``save()`` has not written."""
        return bool(self._dirty)

    def save(self) -> list[Path]:
        """Write every changed file back to disk.

        Only files modified with ``set()`` are written; untouched files are
        left exactly as they are. Each file is rebuilt from the loaded data,
        so comments and formatting in it are lost.

        Each file is written to a temporary ``<name>.tmp`` file first and then
        swapped into place, so a failure never leaves a half-written config.
        If one file fails, files already saved stay saved and the rest remain
        unsaved, so you can fix the problem and call ``save()`` again.

        Returns:
            The paths of the files that were written.

        Raises:
            ConfigError: If a file cannot be written, or its format does not
                support saving.
        """
        written: list[Path] = []

        for namespace in sorted(self._dirty):
            path = self._sources[namespace]
            self._write_file(path, self._data[namespace])
            self._dirty.discard(namespace)
            written.append(path)

        return written

    def _write_file(self, path: Path, data: ConfigData) -> None:
        """Write one file via a temporary file, adding the name to any error."""
        backend = self._backends_by_extension[path.suffix.lower()]
        temp_path = path.with_name(path.name + ".tmp")

        try:
            backend.dump(temp_path, data)
            temp_path.replace(path)
        except Exception as error:
            temp_path.unlink(missing_ok=True)
            raise ConfigError(f"Could not save {path}: {error}") from error

    def __repr__(self) -> str:
        files = ", ".join(self._data) or "nothing loaded"
        return f"Config(directory={str(self.directory)!r}, files=[{files}])"