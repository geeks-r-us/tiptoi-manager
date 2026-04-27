from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tiptoi_manager.core.models import Download, DownloadStatus, Title
from tiptoi_manager.infra.sqlite_repo import SQLiteRepository


class SQLiteRepositoryTest(unittest.TestCase):
    def test_sqlite_repo_roundtrip_title_and_download(self):
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = SQLiteRepository(tmp_path / "app.sqlite3")
            title = repo.upsert_title(
                Title(
                    external_key="abc",
                    name="Mein Titel",
                    category="Bücher",
                    image_url="https://service.ravensburger.de/image.png",
                    file_name="mein-titel.gme",
                    download_url="https://service.ravensburger.de/mein-titel.gme",
                    source_url="https://service.ravensburger.de",
                )
            )
            download = repo.record_download(
                Download(
                    title_id=title.id,
                    local_path=tmp_path / "mein-titel.gme",
                    file_size=123,
                    sha256="hash",
                    downloaded_at=datetime.now(tz=UTC),
                    status=DownloadStatus.COMPLETED,
                )
            )

            self.assertIsNotNone(title.id)
            self.assertIsNotNone(download.id)
            self.assertEqual(repo.get_title_by_file_name("MEIN-TITEL.gme").id, title.id)
            self.assertEqual(
                repo.get_title_by_file_name("MEIN-TITEL.gme").image_url,
                "https://service.ravensburger.de/image.png",
            )
            self.assertEqual(repo.get_download_by_title_id(title.id).file_size, 123)


if __name__ == "__main__":
    unittest.main()
