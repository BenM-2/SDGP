"""Logging package for the delivery project.

Import the public functions from here rather than from ``logger`` directly:

    from delivery.logs import setup_logging, add_gui_handler, get_logger

See ``logger.py`` for a full explanation of how the logging is organised.
"""

from .logger import add_gui_handler, get_logger, remove_gui_handler, setup_logging

__all__ = ["setup_logging", "add_gui_handler", "remove_gui_handler", "get_logger"]