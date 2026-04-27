import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tiptoi_manager.core.catalog_service import CatalogService
from tiptoi_manager.core.models import Title
from tiptoi_manager.infra.ravensburger_parser import RavensburgerParser
from tiptoi_manager.infra.sqlite_repo import SQLiteRepository


class FakeHttpClient:
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get_text(self, url):
        self.requested.append(url)
        return self.pages[url]


class FakeCatalogProvider:
    source_name = "fake-api"

    def fetch_titles(self, language="de_DE"):
        return [
            Title(
                external_key="api:1:file",
                name="API Titel",
                category="Bücher",
                image_url="https://cdn.ravensburger.de/images/produktseiten/210/1.jpg",
                file_name="api.gme",
                download_url="https://cdn.ravensburger.de/db/applications/api.gme",
                source_url="https://www.ravensburger.de/1/product.html",
            )
        ]


class CatalogServiceTest(unittest.TestCase):
    def test_refresh_uses_api_provider_by_default(self):
        with TemporaryDirectory() as tmp:
            repo = SQLiteRepository(Path(tmp) / "catalog.sqlite3")
            service = CatalogService(
                repository=repo,
                parser=RavensburgerParser(),
                catalog_provider=FakeCatalogProvider(),
            )

            result = service.refresh()
            titles = repo.list_titles()

            self.assertEqual(result.source_url, "fake-api/de_DE")
            self.assertEqual(result.imported, 1)
            self.assertEqual(titles[0].name, "API Titel")
            self.assertEqual(
                titles[0].image_url,
                "https://cdn.ravensburger.de/images/produktseiten/210/1.jpg",
            )

    def test_refresh_crawls_detail_pages_from_index(self):
        with TemporaryDirectory() as tmp:
            index_url = "https://service.ravensburger.de/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien"
            detail_url = (
                "https://service.ravensburger.de/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien/"
                "Audiodateien_tiptoi%C2%AE_B%C3%BCcher/tiptoi%C2%AE_Audiodatei_Demo_123"
            )
            pages = {
                index_url: f'<a href="{detail_url}">tiptoi® Audiodatei Demo 123</a>',
                detail_url: """
                <h1>tiptoi® Audiodatei Demo 123</h1>
                <a href="https://ravensburger.cloud/tiptoi/db/applications/Demo.gme">
                  <img alt="Produktbild des Demo" src="https://service.ravensburger.de/demo.png" />
                </a>
            """,
            }
            http_client = FakeHttpClient(pages)
            repo = SQLiteRepository(Path(tmp) / "catalog.sqlite3")
            service = CatalogService(
                repository=repo,
                parser=RavensburgerParser(),
                http_client=http_client,
                source_url=index_url,
            )

            result = service.refresh()
            titles = repo.list_titles()

            self.assertEqual(result.imported, 1)
            self.assertEqual(result.total, 1)
            self.assertEqual(len(titles), 1)
            self.assertEqual(titles[0].file_name, "Demo.gme")
            self.assertEqual(
                titles[0].download_url,
                "https://ravensburger.cloud/tiptoi/db/applications/Demo.gme",
            )
            self.assertEqual(titles[0].image_url, "https://service.ravensburger.de/demo.png")
            self.assertEqual(set(pages), set(http_client.requested))

    def test_ensure_title_stores_known_system_title(self):
        with TemporaryDirectory() as tmp:
            repo = SQLiteRepository(Path(tmp) / "catalog.sqlite3")
            service = CatalogService(repository=repo, parser=RavensburgerParser())
            title = Title(
                name="WissenManage",
                category="System",
                file_name="WissenManage.gme",
                download_url="https://cdn.ravensburger.de/db/applications/WissenManage.gme",
                source_url="https://service.ravensburger.de",
            )

            stored = service.ensure_title(title)

            self.assertIsNotNone(stored.id)
            self.assertEqual(
                service.get_title_by_file_name("wissenmanage.gme").download_url,
                "https://cdn.ravensburger.de/db/applications/WissenManage.gme",
            )


if __name__ == "__main__":
    unittest.main()
