"""Unit tests for the deterministic date logic (no model needed).

Run:  python -m unittest discover -s tests -v
"""
import datetime as dt
import unittest

from pantrysight.dates import analyse, apply_correction, detect_cutoff, find_dates

REF = dt.date(2026, 12, 20)


class DateParsingTests(unittest.TestCase):
    def test_label_on_previous_line(self):
        r = analyse("Oat Drink\nBEST BEFORE\n14/03/2027", REF)
        self.assertEqual((r.status, r.chosen["iso"], r.chosen["date_type"]), ("ok", "2027-03-14", "best_before"))

    def test_packed_on_is_ignored(self):
        r = analyse("Packed on\n12/12/2026\nUse by\n26/12/2026\nLot\nGY-4417", REF)
        self.assertEqual(r.chosen["iso"], "2026-12-26")
        self.assertEqual(r.chosen["date_type"], "use_by")

    def test_prod_iso_distractor(self):
        r = analyse("PROD 2026-05-02\nBEST BEFORE 2027-05-02", REF)
        self.assertEqual(r.chosen["iso"], "2027-05-02")

    def test_month_year_stamp(self):
        r = analyse("Best before end:\n06 2027\nL0412 08:31", REF)
        self.assertEqual((r.status, r.chosen["iso"], r.chosen["precision"]), ("ok", "2027-06-30", "month"))

    def test_ambiguous_numeric_date_asks(self):
        r = analyse("EXP 03/04/27", REF)
        self.assertEqual(r.status, "needs_confirmation")
        self.assertEqual(r.chosen["alternatives"], ["2027-03-04"])

    def test_unambiguous_when_day_over_12(self):
        r = analyse("EXP 14/03/27", REF)
        self.assertEqual((r.status, r.chosen["iso"]), ("ok", "2027-03-14"))

    def test_month_first_setting(self):
        r = analyse("EXP 03/14/27", REF, day_first=False)
        self.assertEqual(r.chosen["iso"], "2027-03-14")

    def test_missing_year_is_inferred(self):
        r = analyse("USE BY 18 DEC", REF)
        self.assertEqual((r.status, r.chosen["iso"]), ("expired", "2026-12-18"))
        self.assertTrue(r.chosen["inferred_year"])

    def test_missing_year_wraps_into_next_year(self):
        r = analyse("USE BY 05 JAN", REF)
        self.assertEqual(r.chosen["iso"], "2027-01-05")

    def test_text_month_use_soon(self):
        r = analyse("BEST BEFORE\n22 DEC 2026", REF)
        self.assertEqual((r.status, r.days_left), ("use_soon", 2))

    def test_cutoff_date_asks_for_another_photo(self):
        self.assertEqual(detect_cutoff("BEST BEFORE 09/\nLOT 0J-9921"), "09/")
        r = analyse("SUNRISE\nBEST BEFORE 09/\nLOT 0J-9921", REF)
        self.assertEqual(r.status, "needs_confirmation")

    def test_no_date(self):
        r = analyse("Golden\nCORN FLAKES\nSee side of pack for date", REF)
        self.assertEqual(r.status, "no_date_found")

    def test_storage_temperature_is_not_a_date(self):
        self.assertEqual(find_dates("keep refrigerated 2-6°C", REF), [])

    def test_invalid_date_rejected(self):
        r = analyse("BEST BEFORE 31/02/2027", REF)
        self.assertEqual(r.status, "no_date_found")

    def test_correction(self):
        r = apply_correction("2027-01-09", REF)
        self.assertEqual((r.status, r.days_left), ("ok", 20))
        self.assertTrue(r.chosen["corrected_by_person"])


if __name__ == "__main__":
    unittest.main()
