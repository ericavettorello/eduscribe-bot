import unittest

from src.services.summarizer import build_business_english_components, detect_translation_pairs, validate_business_english_output


class TestBusinessEnglish(unittest.TestCase):
    def test_english_full_list_preserves_segments(self):
        segments = [
            {"start": 0.0, "end": 1.0, "lang": "en", "text": "Market share"},
            {"start": 1.0, "end": 2.0, "lang": "it", "text": "Quota di mercato"},
            {"start": 2.0, "end": 3.0, "lang": "en", "text": "Value proposition"},
        ]
        components = build_business_english_components(segments)
        self.assertEqual(components["english_full_list"], ["Market share", "Value proposition"])

    def test_translation_pairs_include_timecodes(self):
        segments = [
            {"start": 10.0, "end": 12.0, "lang": "en", "text": "Gross margin"},
            {"start": 12.2, "end": 14.0, "lang": "it", "text": "significa margine lordo"},
        ]
        pairs = detect_translation_pairs(segments)
        self.assertEqual(len(pairs), 1)
        pair = pairs[0]
        self.assertIn("en_start", pair)
        self.assertIn("en_end", pair)
        self.assertIn("it_start", pair)
        self.assertIn("it_end", pair)

    def test_italian_summary_language_validation(self):
        business = {
            "italian_summary": {
                "key_points": ["Questo e' un riassunto in italiano"],
            }
        }
        self.assertTrue(validate_business_english_output(business))

        business_bad = {
            "italian_summary": {
                "key_points": ["this is a summary in english with the and of"],
            }
        }
        self.assertFalse(validate_business_english_output(business_bad))


if __name__ == "__main__":
    unittest.main()
