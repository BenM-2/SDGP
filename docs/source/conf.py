# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import sys

sys.path.insert(0, os.path.abspath("../../source"))

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = "SDGP Delivery"
copyright = "2026, Ben Marples, George Dawson, Nathan Martin, Jon Lincoln-smith, Abu Bakar"
author = "Ben Marples, George Dawson, Nathan Martin, Jon Lincoln-smith, Abu Bakar"

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx_autodoc_typehints",
]

autodoc_mock_imports = ["customtkinter", "tkinter"]
autodoc_default_options = {"ignore-module-all": True}
napoleon_use_ivar = True

templates_path = ["_templates"]
exclude_patterns = ["api/modules.rst"]

# -- Docs version (set by CI: "stable" for main, "dev" for testing) -----------

docs_version = os.environ.get("DOCS_VERSION", "dev")
site_root = "https://benm-2.github.io/SDGP"

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "furo"
html_static_path = ["_static"]

# Values available to templates (used by _templates/version-switcher.html)
html_context = {
    "docs_version": docs_version,
    "switcher_url": f"{site_root}/switcher.json",
}

# Furo's default sidebar with the version switcher under the search box
html_sidebars = {
    "**": [
        "sidebar/scroll-start.html",
        "sidebar/brand.html",
        "sidebar/search.html",
        "version-switcher.html",
        "sidebar/navigation.html",
        "sidebar/scroll-end.html",
    ]
}

# Warning banner on the testing docs only
html_theme_options = {}
if docs_version == "dev":
    html_theme_options["announcement"] = (
        "This is the <b>development</b> documentation and may be unstable. "
        f"<a href='{site_root}/stable/'>View the stable docs</a>."
    )

autodoc_default_options = {
    "members": True,
    # remove "imported-members": True
}