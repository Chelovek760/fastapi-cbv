"""Class-based tools for FastMCP servers and local providers."""

from importlib.metadata import PackageNotFoundError, version

from fastmcp_cbv_router.cbv import cbv

try:
    __version__ = version("fastmcp-cbv-router")
except PackageNotFoundError:  # pragma: no cover - source checkout without install
    __version__ = "0.0.0.dev0"

__all__ = ["__version__", "cbv"]
