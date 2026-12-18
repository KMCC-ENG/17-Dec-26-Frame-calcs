"""The preview, spreadsheet exports and printable worksheet use the solved values."""

import csv
import io
import unittest
from xml.etree import ElementTree as ET

from simple_analysis import build_plan, solve_plan
from simple_report import _diagram, _shear_table, chart_csv, checks_csv, force_csv, report_html
from simple_plots import chart, spark, _sampled
from simplified_cases import constant, sasol


class ReportChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = sasol(True)
        cls.plan = build_plan(cls.model)
        cls.results = solve_plan(cls.model, cls.plan)
        cls.document = report_html(cls.model, cls.plan, cls.results)
        cls.critical = next(
            r for r in cls.results if (r["station"], r["beam"], r["mode"]) == ("B", "B1", "Planar")
        )

    def test_every_station_and_reaction(self):
        forces = list(csv.DictReader(io.StringIO(force_csv(self.plan))))
        for sid in ("A", "B"):
            s = [row for row in forces if row["station"] == sid]
            weight = sum(float(p["applied_down_lbf"]) for p in s if p["scope"] == "applied")
            for scope in ("physical pin", "member"):
                self.assertAlmostEqual(
                    weight, sum(float(p["reaction_up_lbf"]) for p in s if p["scope"] == scope)
                )
        self.assertTrue("1,678.62947" in self.document, "1,678.62947")
        self.assertTrue("78,870.12" in self.document, "78,870.12")
        self.assertTrue("71,550.56" in self.document, "71,550.56")
        self.assertTrue("0.219699" in self.document, "0.219699")
        self.assertTrue("Critical sections" in self.document, "Critical sections")
        self.assertTrue("Ieff" in self.document, "Ieff")
        self.assertTrue("Unverified" in self.document, "Unverified")
        self.assertEqual(self.document.count("Remaining cross section"), len(self.results))
        self.assertNotIn("<script", self.document)

    def test_constant_section_and_html_escape(self):
        m = constant()
        m["beams"][0]["name"] = '<script>xxx</script> & "A"'
        p = build_plan(m)
        r = solve_plan(m, p)
        doc = report_html(m, p, r, project="<unsafe>", name="Design 1")
        self.assertTrue("13,780.46812" in doc, "13,780.46812")
        self.assertTrue("11,211.23" in doc, "11,211.23")
        self.assertTrue("Manual properties" in doc, "Manual properties")
        self.assertTrue("&lt;unsafe&gt;" in doc, "&lt;unsafe&gt;")
        self.assertTrue("&lt;script&gt;" in doc, "&lt;script&gt;")
        self.assertNotIn("<script>", doc)

    def test_jump_and_chart(self):
        s = self.plan["stations"][1]
        b = s["beams"][0]
        ET.fromstring(_diagram(s))
        ET.fromstring(_diagram(s, b))
        text = _shear_table(b, self.critical)
        self.assertIn("86.30", text)
        self.assertIn("-332.48", text)
        rows = list(csv.DictReader(io.StringIO(chart_csv([self.critical]))))
        self.assertEqual([p["side"] for p in rows if float(p["x"]) == 31], ["left", "right"])
        self.assertAlmostEqual(
            max(float(p["stress"]) for p in rows), self.critical["peaks"]["stress"]["stress"]
        )
        for q, peak in self.critical["peaks"].items():
            ET.fromstring(spark(self.critical["rows"], q, peak))
            fig = chart([("Item 2", self.critical)], q)
            self.assertIn(peak["x"], fig.data[0].x)
            self.assertEqual(fig.layout.annotations[0].y, peak[q])

    def test_per_check_disposition(self):
        rows = list(csv.DictReader(io.StringIO(checks_csv(self.plan, [self.critical]))))
        self.assertEqual([row["status"] for row in rows], ["FAIL", "PASS", "No limit", "Unverified"])
        self.assertAlmostEqual(float(rows[0]["utilization_ratio"]), 4.87845, places=5)
        self.assertIn("above yield", rows[0]["alert"])

    def test_plot_compression(self):
        rr = [{"x": i / 100, "M": 0.0} for i in range(10000)]
        rr[311]["M"] = 100.0
        rr[312]["M"] = -45.0
        out = _sampled(rr, "M", 100)
        self.assertLess(len(out), 500)
        self.assertIn(rr[311], out)
        self.assertIn(rr[312], out)
        self.assertEqual(out[0], rr[0])
        self.assertEqual(out[-1], rr[-1])
