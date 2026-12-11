"""
:Author:        Ben Marples, George Dawson
:Date:          09/12/2026
:Name:          main.py
:Description:   Entry point for the package
"""
from . import *

from .logs import logger
from .config.config import Config as io

lg = logger.logging

filenames = [
    'config',
    'gui'
]

def run():
    logger = lg

    st = io("config").load()
    readHandler = st.get
    writeHandler = st.save

    lg.debug("Reading config.toml")

    settings = {}

    if __name__ == "__main__":
        logger.info(f"Logging started: {logger=}")

        logger.info("Reading config.toml file")
        toml = readHandler('config')

        logger.info("Reading gui.json file")
        json = readHandler("gui")

        print(toml)
        print(json)


run()