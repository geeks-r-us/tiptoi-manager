"""Windows removable-drive discovery."""

from __future__ import annotations

import ctypes
from pathlib import Path

from tiptoi_manager.platform.device_locator import DirectoryScanningLocator

DRIVE_REMOVABLE = 2
DRIVE_FIXED = 3


class WindowsDeviceLocator(DirectoryScanningLocator):
    def __init__(self) -> None:
        roots = [Path(f"{letter}:\\") for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
        super().__init__(roots)

    def _discover(self):
        for candidate in super()._discover():
            drive_type = _drive_type(candidate.path)
            if drive_type in {DRIVE_REMOVABLE, DRIVE_FIXED}:
                bonus = 25 if drive_type == DRIVE_REMOVABLE else 0
                yield type(candidate)(
                    path=candidate.path,
                    label=candidate.label,
                    writable=candidate.writable,
                    confidence=candidate.confidence + bonus,
                    reason=(
                        candidate.reason + ", Wechseldatenträger"
                        if drive_type == DRIVE_REMOVABLE
                        else candidate.reason
                    ),
                )


def _drive_type(path: Path) -> int:
    try:
        return int(ctypes.windll.kernel32.GetDriveTypeW(str(path)))
    except Exception:
        return 0

