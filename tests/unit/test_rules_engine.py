import unittest

from tiptoi_manager.core.models import Title
from tiptoi_manager.core.rules_engine import (
    RulesEngine,
    WISSEN_QUIZZEN_LINK_FILE,
    WISSEN_QUIZZEN_LINK_URL,
)


class RulesEngineTest(unittest.TestCase):
    def test_wissen_und_quizzen_requires_link_file(self):
        title = Title(
            id=1,
            name="Wissen & Quizzen: Pferde",
            category="Spiele",
            series="Wissen & Quizzen",
            file_name="pferde.gme",
            download_url="https://service.ravensburger.de/pferde.gme",
            source_url="https://service.ravensburger.de",
        )

        dependencies = RulesEngine().dependencies_for(title)

        self.assertEqual(len(dependencies), 1)
        self.assertEqual(dependencies[0].required_file_name, WISSEN_QUIZZEN_LINK_FILE)

    def test_registration_warning_is_user_facing(self):
        title = Title(
            id=1,
            name="Kaufinhalt",
            category="Bücher",
            file_name="kauf.gme",
            download_url="https://service.ravensburger.de/kauf.gme",
            source_url="https://service.ravensburger.de",
            registration_required=True,
        )

        warnings = RulesEngine().content_warnings(title)

        self.assertIn("registrierungspflichtig", warnings[0])

    def test_wissen_manage_dependency_has_known_download_title(self):
        title = RulesEngine().known_dependency_title(WISSEN_QUIZZEN_LINK_FILE)

        self.assertIsNotNone(title)
        self.assertEqual(title.file_name, WISSEN_QUIZZEN_LINK_FILE)
        self.assertEqual(title.download_url, WISSEN_QUIZZEN_LINK_URL)
        self.assertFalse(RulesEngine().is_wissen_und_quizzen(title))


if __name__ == "__main__":
    unittest.main()
