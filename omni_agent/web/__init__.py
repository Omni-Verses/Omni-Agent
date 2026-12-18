"""Local web interface (``omni-agent web``); see ``server.py`` and docs/web.md."""
from .server import WebApp, make_server, serve

__all__ = ["WebApp", "make_server", "serve"]
