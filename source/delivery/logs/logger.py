"""Custom logging setup for the delivery project.

Overview
--------
The project uses Python's built-in logger hierarchy:

    delivery                  <- parent logger, owns all three output handlers
    |-- delivery.algorithm    <- one child logger per section of the project
    |-- delivery.config
    |-- delivery.gui
    `-- ...

Every section asks for its own child logger with ``get_logger("section")``.
Child loggers do not have handlers of their own. They pass (propagate) each
record up to the parent, and the parent writes it to every output stream:

    1. Log file : time - level - logger.function - message
    2. stdout   : level - logger.function - message
    3. GUI      : level - logger.function - message (same as stdout)

Because each section has its own logger, its level can be tuned on its own,
for example ``get_logger("route_parsing").setLevel(logging.WARNING)``.

Typical usage
-------------
In ``main.py``, once at startup::

    from delivery.logs import setup_logging, add_gui_handler

    setup_logging("delivery.log")
    gui_handler = add_gui_handler(gui.append_log_line)  # after the GUI exists

In any other module::

    from delivery.logs import get_logger

    log = get_logger("algorithm")
    log.info("Precompute finished in %.2fs", elapsed)

Note:
    Keep this package named ``logs`` (not ``logging``), otherwise it would
    shadow the standard library module of the same name.
"""

import logging
import sys
from pathlib import Path
from typing import Callable

# Name of the parent logger. Every section logger is a child of this one,
# which is what lets a single set of handlers serve the whole project.
ROOT_NAME: str = "delivery"

# Log file lines include a timestamp, e.g.
#   2026-12-09 14:02:11,431 - WARNING - delivery.algorithm.floyd_warshall - Unreachable sector 4
FILE_FORMAT: str = "%(asctime)s - %(levelname)s - %(name)s.%(funcName)s - %(message)s"

# stdout and GUI lines have no timestamp, e.g.
#   WARNING - delivery.algorithm.floyd_warshall - Unreachable sector 4
CONSOLE_FORMAT: str = "%(levelname)s - %(name)s.%(funcName)s - %(message)s"


class CallbackHandler(logging.Handler):
    """A logging handler that hands each formatted log line to a function.

    The logging module only ships handlers for files, streams, sockets and so
    on. This handler is the bridge to anything else, such as a GUI text box:
    whenever a record is logged, it is formatted into a string and passed to
    ``callback``.

    Attributes:
        _callback: Function that receives one fully formatted log line.
    """

    def __init__(self, callback: Callable[[str], None], level: int = logging.NOTSET) -> None:
        """Create the handler.

        Args:
            callback: Function called with one formatted log line per record.
                It must accept a single ``str`` argument.
            level: Minimum level this handler accepts. ``NOTSET`` (the
                default) accepts everything that reaches it.
        """
        super().__init__(level)
        self._callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        """Format ``record`` and pass the resulting line to the callback.

        The logging module calls this automatically. If the callback raises
        (for example because the GUI widget was destroyed), the error is
        reported through ``handleError`` instead of crashing the program that
        was just trying to log something.

        Args:
            record: The log record to output.
        """
        try:
            line = self.format(record)
            self._callback(line)
        except Exception:
            self.handleError(record)


def setup_logging(
    log_file: str | Path = "delivery.log",
    level: int = logging.DEBUG,
    console_level: int = logging.INFO,
) -> logging.Logger:
    """Configure the parent logger with the file and stdout outputs.

    Call this once, as early as possible in ``main.py``. Calling it again is
    harmless: if the parent logger already has handlers, it is returned
    unchanged, so outputs are never duplicated.

    The GUI output is not set up here because the GUI usually does not exist
    yet at startup. Add it later with :func:`add_gui_handler`.

    Args:
        log_file: Path of the log file. It is created if missing and appended
            to if it already exists.
        level: Lowest level the parent logger lets through at all. The log
            file receives everything at or above this level.
        console_level: Lowest level shown on stdout. Usually higher than
            ``level`` so the console stays readable while the file keeps the
            full detail.

    Returns:
        The configured parent logger (named ``"delivery"``).
    """
    parent = logging.getLogger(ROOT_NAME)

    # Already configured, so do nothing (prevents duplicate lines).
    if parent.handlers:
        return parent

    parent.setLevel(level)

    # Stop records from also bubbling up to Python's global root logger,
    # which could print every line a second time.
    parent.propagate = False

    parent.addHandler(_make_file_handler(log_file))
    parent.addHandler(_make_console_handler(console_level))

    return parent


def add_gui_handler(callback: Callable[[str], None], level: int = logging.INFO) -> CallbackHandler:
    """Attach the GUI output to the parent logger.

    Call this after the GUI has been built. The GUI receives the same text as
    stdout (level - logger.function - message).

    Keep the returned handler so it can be detached with
    :func:`remove_gui_handler` when the GUI closes.

    Note:
        If logs can be produced from worker threads, ``callback`` must be
        thread safe. For Qt, emit a signal from the callback. For Tkinter,
        put the line on a ``queue.Queue`` and read it with ``after()``.

    Args:
        callback: Function that receives one formatted log line, for example
            a method that appends text to a log widget.
        level: Lowest level shown in the GUI.

    Returns:
        The handler that was attached.
    """
    handler = CallbackHandler(callback, level)
    handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))
    logging.getLogger(ROOT_NAME).addHandler(handler)
    return handler


def remove_gui_handler(handler: CallbackHandler) -> None:
    """Detach a GUI handler previously added with :func:`add_gui_handler`.

    Call this when the GUI window closes, otherwise later log calls would try
    to write into a widget that no longer exists.

    Args:
        handler: The handler returned by :func:`add_gui_handler`.
    """
    logging.getLogger(ROOT_NAME).removeHandler(handler)


def get_logger(section: str) -> logging.Logger:
    """Get the logger for one section of the project.

    The returned logger is a child of the parent logger, so everything it
    logs automatically goes to the file, stdout and GUI outputs. Calling this
    twice with the same name returns the same logger object.

    Args:
        section: Short section name, such as ``"algorithm"`` or
            ``"route_parsing"``. It becomes the logger name
            ``"delivery.<section>"`` and appears in every log line.

    Returns:
        The logger for that section.
    """
    return logging.getLogger(f"{ROOT_NAME}.{section}")


def _make_file_handler(log_file: str | Path) -> logging.Handler:
    """Build the handler that writes timestamped lines to the log file.

    It has no level of its own, so the file records everything the parent
    logger lets through.

    Args:
        log_file: Path of the log file.

    Returns:
        A configured file handler.
    """
    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setFormatter(logging.Formatter(FILE_FORMAT))
    return handler


def _make_console_handler(level: int) -> logging.Handler:
    """Build the handler that writes lines to stdout.

    Args:
        level: Lowest level shown on stdout.

    Returns:
        A configured stdout handler.
    """
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))
    return handler