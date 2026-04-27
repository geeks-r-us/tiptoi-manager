import unittest

from tiptoi_manager.infra.ravensburger_api import titles_from_catalog


class RavensburgerApiTest(unittest.TestCase):
    def test_titles_from_catalog_maps_game_files_and_images(self):
        catalog = {
            "products": [
                {
                    "id": "32918",
                    "name": "tiptoi® Unsere Jahreszeiten",
                    "categories": ["Bücher"],
                    "series": "Wieso? Weshalb? Warum?",
                    "images": [
                        {
                            "tags": ["search"],
                            "url": "https://cdn.ravensburger.de/images/produktseiten/70/32918.jpg",
                            "dimension": "70",
                        },
                        {
                            "tags": ["thumb"],
                            "url": "https://cdn.ravensburger.de/images/produktseiten/210/32918.jpg",
                            "dimension": "210",
                        },
                    ],
                    "shopUrl": "https://www.ravensburger.de/32918/product.html",
                    "gameFiles": [
                        {
                            "id": "77",
                            "url": "https://cdn.ravensburger.de/db/applications/WWW%20Jahreszeiten.gme",
                            "version": "20181129",
                            "modifiedAt": "2019-02-20T09:18:22Z",
                            "fileName": "WWW Jahreszeiten.gme",
                        }
                    ],
                }
            ]
        }

        titles = titles_from_catalog(catalog, language="de_DE")

        self.assertEqual(len(titles), 1)
        self.assertEqual(titles[0].external_key, "ravensburger-api:32918:77")
        self.assertEqual(titles[0].name, "tiptoi® Unsere Jahreszeiten")
        self.assertEqual(titles[0].category, "Bücher")
        self.assertEqual(titles[0].series, "Wieso? Weshalb? Warum?")
        self.assertEqual(titles[0].file_name, "WWW Jahreszeiten.gme")
        self.assertEqual(
            titles[0].download_url,
            "https://cdn.ravensburger.de/db/applications/WWW%20Jahreszeiten.gme",
        )
        self.assertEqual(
            titles[0].image_url,
            "https://cdn.ravensburger.de/images/produktseiten/210/32918.jpg",
        )

    def test_titles_from_catalog_ignores_non_gme_audio(self):
        catalog = {
            "products": [
                {
                    "id": "1",
                    "name": "Hörbuch",
                    "categories": ["Audio"],
                    "gameFiles": [
                        {
                            "id": "a",
                            "url": "https://cdn.ravensburger.de/db/Audio-Files/1/audio.zip",
                            "fileName": "audio.zip",
                        }
                    ],
                }
            ]
        }

        self.assertEqual(titles_from_catalog(catalog), [])


if __name__ == "__main__":
    unittest.main()
