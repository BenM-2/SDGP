"""
@Author:        Ben Marples, George Dawson
@Date:          09/12/2026
@Name:          main.py
@Description:   Entry point for the package
"""
from . import *

from .logs import logger
from .config.config import Config as io

lg = logger.logging

def run():
    logger = lg
    st = io("/config")

    readHandler = st.load
    writeHandler = st.save

    settings = {}

    if __name__ == "__main__":
        logger.info(f"Logging started: {logger=}")

        logger.info("Reading settings file")
        file = readHandler()

        print(file)

        if not file: # sets default 
            logger.debug("Settings file empty, generating defaults")

        settings = readHandler()

        logger.debug("Starting GUI")

        gui.run()


run()