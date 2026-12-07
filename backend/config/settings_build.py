"""Used only for collectstatic during the Docker build (no secrets needed)."""
import os

os.environ.setdefault("DEBUG", "1")
from .settings import *  # noqa: E402,F401,F403
