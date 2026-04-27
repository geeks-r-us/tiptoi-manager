"""Linux removable-media discovery."""

from __future__ import annotations

import os
from pathlib import Path

from tiptoi_manager.core.models import DeviceCandidate
from tiptoi_manager.platform.device_locator import DirectoryScanningLocator


class LinuxDeviceLocator(DirectoryScanningLocator):
    def __init__(self) -> None:
        user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
        roots = [
            Path("/media") / user,
            Path("/run/media") / user,
            Path("/mnt"),
        ]
        super().__init__(roots)

    def _discover(self):
        yield from super()._discover()
        yield from self._pyudev_candidates()

    def _pyudev_candidates(self):
        try:
            import pyudev
        except ImportError:
            return
        context = pyudev.Context()
        for device in context.list_devices(subsystem="block", DEVTYPE="partition"):
            mount_path = _mount_path_for_device(device.device_node)
            if mount_path is None:
                continue
            candidate = self._candidate_for(mount_path)
            yield DeviceCandidate(
                path=candidate.path,
                label=device.get("ID_FS_LABEL") or candidate.label,
                writable=candidate.writable,
                confidence=candidate.confidence + 10,
                reason=f"{candidate.reason}, udev-Wechseldatenträger",
            )


def _mount_path_for_device(device_node: str | None) -> Path | None:
    if not device_node:
        return None
    try:
        with Path("/proc/mounts").open("r", encoding="utf-8") as handle:
            for line in handle:
                parts = line.split()
                if len(parts) >= 2 and parts[0] == device_node:
                    return Path(parts[1].replace("\\040", " "))
    except OSError:
        return None
    return None

