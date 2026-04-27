"""PyInstaller bootstrap without a module-name collision with tiptoi_manager."""

from tiptoi_manager.app import main


if __name__ == "__main__":
    raise SystemExit(main())
