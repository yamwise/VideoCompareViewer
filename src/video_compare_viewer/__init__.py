"""VideoCompareViewer public API."""

from .manifest import ScanError, scan_root, write_manifest

__all__ = ["ScanError", "scan_root", "write_manifest"]
__version__ = "0.1.0"
