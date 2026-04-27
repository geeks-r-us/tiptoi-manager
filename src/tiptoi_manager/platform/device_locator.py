"""Cross-platform device discovery facade."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable
from pathlib import Path

from tiptoi_manager.core.models import DeviceCandidate


class DeviceLocator:
    def discover(self) -> list[DeviceCandidate]:
        return sorted(self._discover(), key=lambda candidate: candidate.confidence, reverse=True)

    def _discover(self) -> Iterable[DeviceCandidate]:
        raise NotImplementedError


class DirectoryScanningLocator(DeviceLocator):
    def __init__(self, roots: Iterable[Path]) -> None:
        self.roots = tuple(roots)

    def _discover(self) -> Iterable[DeviceCandidate]:
        seen: set[Path] = set()
        for root in self.roots:
            if not root.exists() or not root.is_dir():
                continue
            candidates = [root]
            try:
                candidates.extend(child for child in root.iterdir() if child.is_dir())
            except OSError:
                continue
            for path in candidates:
                try:
                    resolved = path.resolve()
                except OSError:
                    continue
                if resolved in seen:
                    continue
                seen.add(resolved)
                yield self._candidate_for(resolved)

    def _candidate_for(self, path: Path) -> DeviceCandidate:
        name = path.name or str(path)
        lower_name = name.casefold()
        confidence = 20
        reasons: list[str] = []
        if "tiptoi" in lower_name or "ravensburger" in lower_name:
            confidence += 50
            reasons.append("Name passt zu tiptoi/Ravensburger")
        try:
            gme_files = list(path.glob("*.gme"))
            if gme_files:
                confidence += 30
                reasons.append("enthält .gme-Dateien")
        except OSError:
            pass
        writable = os.access(path, os.W_OK)
        if writable:
            confidence += 5
            reasons.append("beschreibbar")
        else:
            reasons.append("nicht beschreibbar")
        return DeviceCandidate(
            path=path,
            label=name,
            writable=writable,
            confidence=confidence,
            reason=", ".join(reasons) or "Wechseldatenträger-Kandidat",
        )


def get_device_locator() -> DeviceLocator:
    if sys.platform == "win32":
        from .windows.device_locator import WindowsDeviceLocator

        return WindowsDeviceLocator()
    if sys.platform == "darwin":
        from .macos.device_locator import MacOSDeviceLocator

        return MacOSDeviceLocator()
    from .linux.device_locator import LinuxDeviceLocator

    return LinuxDeviceLocator()

