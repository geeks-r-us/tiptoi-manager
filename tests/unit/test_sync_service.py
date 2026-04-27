from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tiptoi_manager.core.models import Download, DownloadStatus, Title
from tiptoi_manager.core.rules_engine import WISSEN_QUIZZEN_LINK_FILE
from tiptoi_manager.core.sync_service import SyncService


class Repo:
    def __init__(self, titles, downloads):
        self.titles = titles
        self.downloads = downloads

    def list_downloads(self):
        return self.downloads

    def list_titles(self, search=None, category=None):
        return self.titles

    def get_title_by_file_name(self, file_name):
        for title in self.titles:
            if title.file_name.casefold() == file_name.casefold():
                return title
        return None


def _title(title_id=1, file_name="demo.gme", name="Demo"):
    return Title(
        id=title_id,
        name=name,
        category="Bücher",
        file_name=file_name,
        download_url=f"https://service.ravensburger.de/{file_name}",
        source_url="https://service.ravensburger.de",
    )


def _wissen_title(title_id=2, file_name="pferde.gme"):
    return Title(
        id=title_id,
        name="Wissen & Quizzen: Pferde",
        category="Spiele",
        series="Wissen & Quizzen",
        file_name=file_name,
        download_url=f"https://service.ravensburger.de/{file_name}",
        source_url="https://service.ravensburger.de",
    )


def _download(title_id, path: Path):
    return Download(
        title_id=title_id,
        local_path=path,
        file_size=path.stat().st_size,
        sha256=None,
        downloaded_at=datetime.now(tz=UTC),
        status=DownloadStatus.COMPLETED,
    )


class SyncServiceTest(unittest.TestCase):
    def test_build_plan_installs_missing_file(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            local = tmp_path / "local"
            device = tmp_path / "device"
            local.mkdir()
            device.mkdir()
            audio = local / "demo.gme"
            audio.write_bytes(b"123")
            repo = Repo([_title()], [_download(1, audio)])

            plan = SyncService(repo).build_plan(device)

            self.assertEqual([operation.action.value for operation in plan.operations], ["install"])
            self.assertEqual(plan.operations[0].target_path, device / "demo.gme")

    def test_build_plan_does_not_delete_unknown_device_files(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            local = tmp_path / "local"
            device = tmp_path / "device"
            local.mkdir()
            device.mkdir()
            (device / "unknown.gme").write_bytes(b"keep")
            repo = Repo([], [])

            plan = SyncService(repo).build_plan(device)

            self.assertEqual(plan.operations, ())
            self.assertEqual([file.file_name for file in plan.unknown_device_files], ["unknown.gme"])

    def test_execute_plan_copies_atomically(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            local = tmp_path / "local"
            device = tmp_path / "device"
            local.mkdir()
            device.mkdir()
            audio = local / "demo.gme"
            audio.write_bytes(b"content")
            repo = Repo([_title()], [_download(1, audio)])
            service = SyncService(repo)
            plan = service.build_plan(device)

            executed = service.execute_plan(device, plan)

            self.assertEqual(len(executed), 1)
            self.assertEqual((device / "demo.gme").read_bytes(), b"content")

    def test_build_plan_installs_wissen_manage_dependency_automatically(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            local = tmp_path / "local"
            device = tmp_path / "device"
            local.mkdir()
            device.mkdir()
            audio = local / "pferde.gme"
            link_file = local / WISSEN_QUIZZEN_LINK_FILE
            audio.write_bytes(b"audio")
            link_file.write_bytes(b"link")
            titles = [
                _wissen_title(),
                _title(3, WISSEN_QUIZZEN_LINK_FILE, WISSEN_QUIZZEN_LINK_FILE),
            ]
            repo = Repo(titles, [_download(2, audio), _download(3, link_file)])

            plan = SyncService(repo).build_plan(
                device,
                selected_title_ids={2},
                include_all_downloads=False,
            )

            self.assertEqual([operation.file_name for operation in plan.operations], [
                "pferde.gme",
                WISSEN_QUIZZEN_LINK_FILE,
            ])
            self.assertEqual([operation.action.value for operation in plan.operations], [
                "install",
                "install",
            ])

            SyncService(repo).execute_plan(device, plan)

            self.assertEqual((device / "pferde.gme").read_bytes(), b"audio")
            self.assertEqual((device / WISSEN_QUIZZEN_LINK_FILE).read_bytes(), b"link")

    def test_build_plan_does_not_warn_when_wissen_manage_is_already_on_device(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            local = tmp_path / "local"
            device = tmp_path / "device"
            local.mkdir()
            device.mkdir()
            audio = local / "pferde.gme"
            audio.write_bytes(b"audio")
            (device / WISSEN_QUIZZEN_LINK_FILE).write_bytes(b"link")
            repo = Repo([_wissen_title()], [_download(2, audio)])

            plan = SyncService(repo).build_plan(device)

            self.assertEqual([operation.file_name for operation in plan.operations], ["pferde.gme"])
            self.assertEqual(plan.blocking_warnings, ())


if __name__ == "__main__":
    unittest.main()
