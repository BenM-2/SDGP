"""
:Author:        Ben Marples, George Dawson
:Date:          09/12/2026
:Name:          main.py
:Description:   Entry point for the package
"""
from . import *

from .logs import logger
from .config.config import Config as io
from .gui.gui import Gui

from typing import Any
import os

lg = logger.logging

filenames = [
    'config',
    'gui'
]

def run() -> bool:
    logger = lg

    st = io("config").load()
    readHandler = st.get
    writeHandler = st.save

    def _ensure_settings(filename: str) -> Any | None:
        return (filename if os.path.isfile(f"{st.directory}/{filename}") else None)

    logger.info(f"Logging started: {logger=}")

    logger.info("Reading config.toml file")
    toml = readHandler('config')

    logger.info("Reading gui.json file")
    json = readHandler("gui")

    toml = _ensure_settings("config.toml")
    json = _ensure_settings("gui.json")

    if not toml: # checks to make sure the settings file exists
        lg.info("config.toml does not exist, creating now... ")
        with open(f"{st.directory}/config.toml", 'x+') as toml_h:
            toml_h.close()

    if not json:
        lg.info("gui.json does not exist, creating now... ")
        with open(f"{st.directory}/gui.json", 'x+') as json_h:
            json_h.write("{}")

            json_h.close()

    # after checking files

    return True


if __name__ == "__main__":
    if run():
        gui = Gui()
        gui.mainloop()