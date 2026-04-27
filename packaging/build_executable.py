#!/usr/bin/env python
"""Build the native tiptoi Manager executable for the current platform."""

from __future__ import annotations

import argparse
import importlib.util
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build tiptoi Manager with PyInstaller for the current operating system. "
            "Run this script once on Linux, macOS, and Windows to create all platform artifacts."
        )
    )
    parser.add_argument(
        "--keep-output",
        action="store_true",
        help="Vorhandene dist/build-Ausgaben vor dem Build nicht löschen.",
    )
    parser.add_argument(
        "--log-level",
        default="WARN",
        choices=["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"],
        help="PyInstaller-Loglevel.",
    )
    args = parser.parse_args(argv)

    if importlib.util.find_spec("PyInstaller") is None:
        print(
            "PyInstaller ist nicht installiert. Installiere die Build-Abhängigkeiten mit:\n"
            '  python -m pip install -e ".[dev]"',
            file=sys.stderr,
        )
        return 2

    repo_root = Path(__file__).resolve().parents[1]
    spec_path = repo_root / "packaging" / "tiptoi-manager.spec"
    target_platform = _target_platform()
    dist_dir = repo_root / "dist" / target_platform
    build_dir = repo_root / "build" / target_platform

    if not args.keep_output:
        shutil.rmtree(dist_dir, ignore_errors=True)
        shutil.rmtree(build_dir, ignore_errors=True)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--log-level",
        args.log_level,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(build_dir),
        str(spec_path),
    ]
    print("Baue tiptoi Manager für", target_platform)
    print(" ".join(command))

    try:
        subprocess.run(command, cwd=repo_root, check=True)
    except subprocess.CalledProcessError as exc:
        return exc.returncode

    print("\nFertig. Startbares Artefakt:")
    for artifact in _expected_artifacts(dist_dir, target_platform):
        print(f"  {artifact}")
    return 0


def _target_platform() -> str:
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    if system == "windows":
        return "windows"
    if system == "linux":
        return "linux"
    return system or "unknown"


def _expected_artifacts(dist_dir: Path, target_platform: str) -> list[Path]:
    if target_platform == "windows":
        return [dist_dir / "tiptoi-manager" / "tiptoi-manager.exe"]
    if target_platform == "macos":
        return [dist_dir / "tiptoi-manager.app"]
    return [dist_dir / "tiptoi-manager" / "tiptoi-manager"]


if __name__ == "__main__":
    raise SystemExit(main())
