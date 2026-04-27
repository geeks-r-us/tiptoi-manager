"""macOS external-volume discovery."""

from __future__ import annotations

from pathlib import Path

from tiptoi_manager.platform.device_locator import DirectoryScanningLocator


class MacOSDeviceLocator(DirectoryScanningLocator):
    def __init__(self) -> None:
        super().__init__([Path("/Volumes")])

