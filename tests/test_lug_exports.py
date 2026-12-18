"""Exercise both offline exports using synthetic plate and angle cases."""
import csv
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lug_engine import calculate, new_model
from lug_export import report_html, results_csv


class ExportTests(unittest.TestCase):
    def export(self, **changes):
        m = dict(new_model(), Dh=1.5, Dactual=1.25, R=2.5, be=1.75, t=0.6,
                 load=3000, FyPin=36000, pin_verified=True, member="negligible",
                 basis="Synthetic centered loading", member_confirmed=True)
        m.update(changes)
        s = calculate(m)
        page = report_html(m, s, {"name": "A & B"}, "<img src=x>")
        rows = list(csv.reader(io.StringIO(results_csv(m, s))))
        self.assertEqual(rows[0], ["Section", "Field", "Value", "Unit"])
        self.assertTrue(all(len(row) == 4 for row in rows))
        data = {(section, key): value for section, key, value, unit in rows[1:]}
        self.assertEqual(data["Summary", "Overall status"], s["status"])
        self.assertIn('>' + s["status"] + '</b>', page)
        self.assertIn("<svg", page)
        self.assertIn("window.print()", page)
        return page, data

    def test_local_pass_then_review(self):
        page, rows = self.export()
        self.assertEqual(rows["Summary", "Overall status"], "PASS")
        self.assertIn("11,250 lbf", page)
        page, rows = self.export(pin_verified=False)
        self.assertEqual(rows["Summary", "Local checks"], "PASS")
        self.assertEqual(rows["Summary", "Overall status"], "REVIEW")
        self.assertIn(rows["Review", "Reason 1"], page)

    def test_smaller_pin_controls_at_unrounded_boundary(self):
        for load, status, display in [(8999.99, "PASS", "&lt;100.00%"),
                                      (9000, "PASS", "100.00%"),
                                      (9000.01, "FAIL", "&gt;100.00%")]:
            with self.subTest(load=load):
                page, rows = self.export(kind="angle", B=2.5, side_verified=True,
                                         Dsmall=1.0, load=load)
                self.assertEqual(float(rows["Actual pin", "Dp"]), 1.25)
                self.assertEqual(float(rows["Comparison pin", "Dp"]), 1.0)
                self.assertEqual(float(rows["Summary", "limit"]), 9000)
                self.assertEqual(rows["Summary", "Overall status"], status)
                self.assertIn("<strong>" + display + "</strong>", page)
                self.assertIn("Comparison pin", page)

    def test_combined_failure_and_signed_numeric_csv(self):
        page, rows = self.export(member="stresses", sx=-10000, sy=0, tau=0,
                                 lx=-6000, ly=0, lt=0, interaction=50)
        self.assertEqual(rows["Summary", "Local checks"], "PASS")
        self.assertEqual(rows["Summary", "Overall status"], "FAIL")
        self.assertEqual(float(rows["Combined stresses", "fx"]), -16000)
        self.assertIn("16,000 psi", page)

    def test_user_text_is_literal_in_html_and_csv(self):
        note = ' =SUM(1,2)\n<script>alert("test")</script>'
        page, rows = self.export(note=note, basis="@formula")
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&lt;img src=x&gt;", page)
        self.assertIn("A &amp; B", page)
        self.assertEqual(rows["Input", "note"], "'" + note)
        self.assertEqual(rows["Input", "basis"], "'@formula")


if __name__ == "__main__":
    unittest.main()
