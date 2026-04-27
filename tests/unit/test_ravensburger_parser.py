import unittest

from tiptoi_manager.infra.ravensburger_parser import RavensburgerParser


class RavensburgerParserTest(unittest.TestCase):
    def test_parser_extracts_gme_links_with_category(self):
        html = """
        <html>
          <body>
            <h2>Audiodateien tiptoi® Spiele</h2>
            <a href="/files/Meine%20Datei.gme">tiptoi® Audiodatei Mein Spiel Download</a>
            <a href="/files/manual.pdf">PDF</a>
          </body>
        </html>
        """

        titles = RavensburgerParser().parse_catalog(html, "https://service.ravensburger.de/start")

        self.assertEqual(len(titles), 1)
        self.assertEqual(titles[0].file_name, "Meine Datei.gme")
        self.assertEqual(titles[0].category, "Spiele")
        self.assertEqual(titles[0].download_url, "https://service.ravensburger.de/files/Meine%20Datei.gme")
        self.assertEqual(titles[0].name, "Mein Spiel")

    def test_parser_marks_wissen_und_quizzen(self):
        html = """
        <h2>Spiele</h2>
        <a href="https://service.ravensburger.de/files/wq.gme">Wissen & Quizzen: Dinosaurier</a>
        """

        title = RavensburgerParser().parse_catalog(html, "https://service.ravensburger.de/start")[0]

        self.assertEqual(title.series, "Wissen & Quizzen")
        self.assertEqual(title.special_rule, "wissen_und_quizzen")

    def test_parser_extracts_detail_page_image_download(self):
        html = """
        <h1>tiptoi® Audiodatei Abenteuer Großwerden: Liv geht aufs Töpfchen 49301</h1>
        <a href="https://ravensburger.cloud/tiptoi/db/applications/Liv.gme">
          <img alt="Produktbild des tiptoi Buches Abenteuer Großwerden: Liv geht aufs Töpfchen. Bitte hier klicken für den Audiodatei-Download." src="/product.png" />
        </a>
        """

        titles = RavensburgerParser().parse_catalog(
            html,
            "https://service.ravensburger.de/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien/"
            "Audiodateien_tiptoi%C2%AE_B%C3%BCcher/"
            "tiptoi%C2%AE_Audiodatei_Abenteuer_Gro%C3%9Fwerden%3A_Liv_geht_aufs_T%C3%B6pfchen_49301",
        )

        self.assertEqual(len(titles), 1)
        self.assertEqual(titles[0].name, "Abenteuer Großwerden: Liv geht aufs Töpfchen 49301")
        self.assertEqual(titles[0].category, "Bücher")
        self.assertEqual(titles[0].file_name, "Liv.gme")
        self.assertEqual(titles[0].download_url, "https://ravensburger.cloud/tiptoi/db/applications/Liv.gme")
        self.assertEqual(
            titles[0].image_url,
            "https://service.ravensburger.de/product.png",
        )

    def test_parser_extracts_audio_detail_links_from_index(self):
        html = """
        <a href="/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien/Audiodateien_tiptoi%C2%AE_B%C3%BCcher">Bücher</a>
        <a href="/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien/Audiodateien_tiptoi%C2%AE_B%C3%BCcher/tiptoi%C2%AE_Audiodatei_Demo_123">tiptoi® Audiodatei Demo 123</a>
        <a href="https://www.example.com/tiptoi%C2%AE_Audiodatei_Falsch">extern</a>
        """

        links = RavensburgerParser().parse_catalog_links(
            html,
            "https://service.ravensburger.de/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien",
        )

        self.assertEqual(
            links,
            [
                "https://service.ravensburger.de/tiptoi%C2%AE/tiptoi%C2%AE_Audiodateien/"
                "Audiodateien_tiptoi%C2%AE_B%C3%BCcher/tiptoi%C2%AE_Audiodatei_Demo_123"
            ],
        )


if __name__ == "__main__":
    unittest.main()
