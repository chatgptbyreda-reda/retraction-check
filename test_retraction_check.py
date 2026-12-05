import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import retraction_check


RETRACTED_CROSSREF = {
    "title": ["RETRACTED: Something that was withdrawn"],
    "updated-by": [
        {
            "type": "retraction",
            "DOI": "10.1234/notice.1",
            "source": "retraction-watch",
            "updated": {"date-parts": [[2010, 2, 6]]},
        }
    ],
}

CLEAN_CROSSREF = {"title": ["A paper nobody has complained about"]}


class StatusTests(unittest.TestCase):
    def test_retraction_notice_wins(self):
        status, notices, title, details = retraction_check.classify(
            RETRACTED_CROSSREF, {"is_retracted": True}
        )
        self.assertEqual(status, "RETRACTED")
        self.assertEqual(notices[0]["date"], "2010-02-06")
        self.assertEqual(notices[0]["doi"], "10.1234/notice.1")
        self.assertIn("RETRACTED", title)

    def test_openalex_flag_alone_is_enough(self):
        status, _, _, _ = retraction_check.classify(CLEAN_CROSSREF, {"is_retracted": True})
        self.assertEqual(status, "RETRACTED")

    def test_clean_paper(self):
        status, notices, _, _ = retraction_check.classify(CLEAN_CROSSREF, {"is_retracted": False})
        self.assertEqual(status, "CLEAR")
        self.assertEqual(notices, [])

    def test_expression_of_concern_is_not_a_retraction(self):
        work = {
            "title": ["Doubtful"],
            "updated-by": [
                {"type": "expression-of-concern", "DOI": "10.1234/eoc", "updated": {"date-parts": [[2021]]}}
            ],
        }
        status, _, _, _ = retraction_check.classify(work, {"is_retracted": False})
        self.assertEqual(status, "EXPRESSION OF CONCERN")

    def test_nothing_answered_means_unchecked(self):
        status, _, _, details = retraction_check.classify(
            None, None, "not found", "not found"
        )
        self.assertEqual(status, "UNCHECKED")
        self.assertEqual(len(details), 2)

    def test_crossref_only_still_reports_clear(self):
        status, _, _, details = retraction_check.classify(
            CLEAN_CROSSREF, None, "", "network error: timeout"
        )
        self.assertEqual(status, "CLEAR")
        self.assertTrue(any("OpenAlex" in line for line in details))

    def test_date_formatting(self):
        self.assertEqual(retraction_check.format_date([2010, 2, 6]), "2010-02-06")
        self.assertEqual(retraction_check.format_date([2021]), "2021")
        self.assertEqual(retraction_check.format_date([]), "")


class DoiTests(unittest.TestCase):
    def test_extracts_and_dedupes(self):
        text = "see 10.1016/S0140-6736(97)11096-0. and 10.1126/science.1225829, also 10.1126/SCIENCE.1225829"
        self.assertEqual(
            retraction_check.find_dois(text),
            ["10.1016/S0140-6736(97)11096-0", "10.1126/science.1225829"],
        )


if __name__ == "__main__":
    unittest.main()
