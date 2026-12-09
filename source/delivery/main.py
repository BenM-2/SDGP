"""
@Author:        Ben Marples, George Dawson
@Date:          09/12/2026
@Name:          main.py
@Description:   Entry point for the package
"""
from . import *
from .gui import gui

from configparser import ConfigParser

    #  Initialse Config
config = ConfigParser()
print(config.read("config.ini"))
config.sections()
print(f"version = {config['VERSION']["version"]}")


if __name__ == "__main__":
    # Gui start
    app = gui.Gui(responsive_window=True)
    app.mainloop()

