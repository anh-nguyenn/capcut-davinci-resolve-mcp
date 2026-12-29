"""vlogkit: toolkit and MCP server for editing vlogs in DaVinci Resolve or CapCut."""
from importlib.metadata import version as _version, PackageNotFoundError as _NotFound
try:
    __version__ = _version("vlogkit")
except _NotFound:                        # run from a source tree that was never installed
    __version__ = "0+unknown"
