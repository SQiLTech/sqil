"""Unit tests verifying role precedence, seniority priority, and word-boundary regex precision."""

import unittest
import yaml
from src.classifier import TaxonomyMatcher


class TestTaxonomyMatcher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open("config.yaml", encoding="utf-8") as f:
            cls.matcher = TaxonomyMatcher(yaml.safe_load(f))

    def test_role_specificity_precedence(self):
        self.assertEqual(self.matcher.classify_role("Senior Data Engineer - Cloud"), "Data Engineer")
        self.assertEqual(self.matcher.classify_role("Machine Learning Engineer (NLP)"), "Machine Learning / AI Engineer")
        self.assertEqual(self.matcher.classify_role("SDE II - Distributed Systems"), "Software Engineer")
        self.assertIsNone(self.matcher.classify_role("Registered Nurse - Emergency"))

    def test_experience_tier_priority(self):
        self.assertEqual(self.matcher.classify_experience("2027 Summer Vacationer - Data Analytics"), "internship")
        self.assertEqual(self.matcher.classify_experience("Graduate Software Engineer"), "junior")
        self.assertEqual(self.matcher.classify_experience("Principal Cloud Architect"), "senior")
        self.assertEqual(self.matcher.classify_experience("Data Analyst"), "mid_unspecified")

    def test_word_boundary_skill_precision(self):
        desc = "Design REST APIs at Google scale using Python, PostgreSQL, and Docker."
        found = {name for name, _ in self.matcher.extract_skills("Backend Engineer", desc)}
        self.assertIn("Python", found)
        self.assertIn("PostgreSQL", found)
        self.assertIn("Docker", found)
        self.assertIn("REST APIs", found)
        self.assertNotIn("R", found)
        self.assertNotIn("Go", found)


if __name__ == "__main__":
    unittest.main()
