from __future__ import annotations
import logging
import os
import sys

FORMAT = "%(asctime)s %(levelname)s %(name)s : %(message)s"


# Affiche les logs datés dans la console, au niveau choisi par LOG_LEVEL.
def setup_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=level, format=FORMAT, stream=sys.stdout)
    logging.getLogger("cassandra").setLevel(logging.WARNING)
