"""
logger.py
---------
Central logging setup. Every module calls get_logger(__name__) instead of
print(), so log level / format / destination can be changed in one place
(e.g. to route warnings to a file, or pipe to a monitoring tool once this
runs on the weekly schedule unattended).
"""

import logging
import sys

_CONFIGURED = False


def _configure_root():
    global _CONFIGURED
    if _CONFIGURED:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    root = logging.getLogger("project_health_agent")
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    root.propagate = False
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    _configure_root()
    return logging.getLogger(f"project_health_agent.{name}")
