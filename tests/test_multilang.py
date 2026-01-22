import unittest

from src.services.summarizer import group_segments, validate_summary_json_schema_multilang


class TestMultilangSummarizer(unittest.TestCase):
    def test_language_segment_grouping(self):
        segments = [
            {"start": 0.0, "end": 1.0, "lang": "it", "text": "Prima parte"},
            {"start": 1.0, "end": 2.0, "lang": "it", "text": "continua"},
            {"start": 2.0, "end": 3.0, "lang": "en", "text": "First part"},
            {"start": 3.0, "end": 4.0, "lang": "en", "text": "continues"},
            {"start": 4.0, "end": 5.0, "lang": "it", "text": "Ritorno"},
        ]
        grouped = group_segments(segments)
        self.assertEqual(len(grouped), 3)
        self.assertEqual(grouped[0]["lang"], "it")
        self.assertIn("Prima parte", grouped[0]["text"])
        self.assertIn("continua", grouped[0]["text"])
        self.assertEqual(grouped[1]["lang"], "en")
        self.assertEqual(grouped[2]["lang"], "it")

    def test_summary_json_schema_multilang(self):
        summary = {
            "it": {
                "title": "Titolo",
                "outline": ["Punto 1"],
                "key_points": ["Chiave 1"],
                "definitions": [{"term": "Termine", "definition": "Definizione"}],
                "tables": [{"caption": "Tabella", "headers": ["A"], "rows": [["1"]]}],
                "questions": ["Domanda?"],
            },
            "en": {
                "title": "Title",
                "outline": ["Point 1"],
                "key_points": ["Key 1"],
                "definitions": [{"term": "Term", "definition": "Definition"}],
                "tables": [{"caption": "Table", "headers": ["A"], "rows": [["1"]]}],
                "questions": ["Question?"],
            },
            "meta": {"it_present": True, "en_present": True, "ordering": ["it", "en"]},
        }
        self.assertTrue(validate_summary_json_schema_multilang(summary))


if __name__ == "__main__":
    unittest.main()
