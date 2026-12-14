"""Read-only collection of basic host and Python information."""

from __future__ import annotations

import os
import platform
import sys


def collect_system_info() -> dict[str, str]:
    """Return basic system details without requiring elevated permissions."""
    processor = platform.processor().strip()
    if not processor:
        processor = os.environ.get("PROCESSOR_IDENTIFIER", "").strip()

    return {
        "operating_system": platform.system() or "Unknown",
        "operating_system_version": platform.version() or platform.release() or "Unknown",
        "architecture": platform.machine() or platform.architecture()[0] or "Unknown",
        "python_version": platform.python_version() or sys.version.split()[0],
        "processor": processor or "Not available",
    }
