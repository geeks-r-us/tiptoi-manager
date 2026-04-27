import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tiptoi_manager.core.library_service import LibraryService
from tiptoi_manager.core.models import Title
from tiptoi_manager.infra.sqlite_repo import SQLiteRepository


class LibraryServiceTest(unittest.TestCase):
    def test_import_title_from_device_copies_file_and_records_download(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = SQLiteRepository(root / "app.sqlite3")
            title = repo.upsert_title(
                Title(
                    external_key="demo",
                    name="Demo",
                    category="Bücher",
                    file_name="demo.gme",
                    download_url="https://cdn.ravensburger.de/db/applications/demo.gme",
                    source_url="https://www.ravensburger.de/1/product.html",
                )
            )
            device = root / "TIPTOI"
            device.mkdir()
            (device / "demo.gme").write_bytes(b"from-pen")
            service = LibraryService(repo, root / "downloads")

            download = service.import_title_from_device(title, device)

            self.assertEqual((root / "downloads" / "demo.gme").read_bytes(), b"from-pen")
            self.assertEqual(download.file_size, len(b"from-pen"))
            self.assertIn(title.id, service.downloaded_title_ids())


if __name__ == "__main__":
    unittest.main()
