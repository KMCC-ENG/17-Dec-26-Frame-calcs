"""Project files and the integrated lug navigation workflow."""
from copy import deepcopy
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

import projects
from calculation_data import capture, restore
from lug_engine import new_model

KIND = "lifting_lug"

APP = Path(__file__).resolve().parents[1] / "app.py"


class ProjectFiles(unittest.TestCase):
    def setUp(self):
        self.project = projects.new_project("Assembly A")
        self.model = new_model()

    def test_draft_round_trip_is_isolated(self):
        unchanged = deepcopy(self.model)
        project, ident = projects.put(self.project, KIND, "North end", self.model)
        self.model.clear()
        self.assertFalse(self.project["calculations"])
        recovered = projects.decode(projects.encode(project))
        self.assertEqual(project, recovered)
        row = projects.get_record(recovered, ident)
        self.assertEqual(row["inputs"], unchanged)
        self.assertEqual(set(row), {"id", "kind", "name", "inputs"})
        session = {}
        restore(KIND, row["inputs"], session)
        self.assertTrue(session["lug_project_recalculate"])
        copy = capture(KIND, session)
        copy.clear()
        self.assertEqual(session["lug_model"], unchanged)
        session["lug_model"].clear()
        self.assertEqual(row["inputs"], unchanged)
        restore(KIND, None, session)
        self.assertFalse(session["lug_project_recalculate"])
        self.assertEqual(session["lug_model"], new_model())

    def test_save_as_rename_and_delete(self):
        project, first = projects.put(self.project, KIND, "First", self.model)
        with self.assertRaises(ValueError):
            projects.put(project, KIND, " FIRST ", self.model)
        named, same = projects.put(project, KIND, "Updated", self.model, first)
        self.assertEqual(first, same)
        new_name = projects.suggest_copy(named, projects.get_record(named, first))
        self.assertEqual(new_name, "Updated (copy)")
        result, second = projects.put(named, KIND, new_name, self.model)
        self.assertNotEqual(first, second)
        self.assertEqual(projects.delete(result, second), named)
        self.assertEqual(len(result["calculations"]), 2)
        self.assertEqual(projects.get_record(project, first)["name"], "First")

    def test_reject_wrong_or_damaged_files(self):
        project, _ = projects.put(self.project, KIND, "North end", self.model)
        raw = projects.encode(project)
        bad = [
            b"{}", b"\xff", raw[:-5], b'{"name":"A","name":"B"}',
            raw.replace(b'"inputs":', b'"result":"PASS","inputs":'),
            raw.replace(b'"lifting_lug"', b'"shipping_frame"'),
            raw.replace(b'"inputs":', b'"invalid":NaN,"inputs":'),
            raw.replace(projects.SCHEMA.encode(), b"engineering-calculators/project/999"),
        ]
        duplicate = deepcopy(project)
        duplicate["calculations"].append(deepcopy(duplicate["calculations"][0]))
        bad.append(projects.encode(duplicate))
        malformed = deepcopy(project)
        malformed["calculations"][0]["inputs"] = ["missing model"]
        bad.append(projects.encode(malformed))
        for data in bad:
            with self.subTest(data=data[:60]):
                with self.assertRaises(ValueError):
                    projects.decode(data)

    def test_names_and_windows_filenames(self):
        for value in ("", "  ", "A\nB", "X" * 101, 1, None):
            with self.assertRaises(ValueError):
                projects.new_project(value)
        self.assertEqual(projects.filename(projects.new_project("A/B")), "A_B.project.json")
        self.assertEqual(projects.filename(projects.new_project("LPT2")), "_LPT2.project.json")
        self.assertEqual(projects.filename(projects.new_project("A:04")), "A_04.project.json")


    def test_legacy_file_is_lug_only_and_merge_is_atomic(self):
        cg,_ = projects.put(self.project, "coil_cg", "Check", capture("coil_cg", {}))
        bad = projects.encode(dict(cg, schema=projects.LUG_SCHEMA))
        with self.assertRaises(ValueError):
            projects.decode(bad)
        with self.assertRaises(ValueError):
            projects.import_lugs(self.project, projects.encode(cg))
        p,_ = projects.put(self.project, KIND, "Check", self.model)
        p,_ = projects.put(p, KIND, "Check (copy)", self.model)
        original = projects.encode(p)
        imported = projects.import_lugs(p,projects.encode(dict(p, schema=projects.LUG_SCHEMA)))
        self.assertEqual(len(imported["calculations"]),4)
        self.assertEqual(projects.decode(projects.encode(imported)), imported)
        p2 = deepcopy(p)
        p2["calculations"][1]["inputs"]["result"]="PASS"
        with self.assertRaises(ValueError):
            projects.import_lugs(p, projects.encode(p2))
        self.assertEqual(original,projects.encode(p))


class ProjectNavigation(unittest.TestCase):
    def click(self, key):
        self.ui.button(key=key).click().run()
        self.assertFalse(self.ui.exception, [e.message for e in self.ui.exception])

    def setUp(self):
        self.ui = AppTest.from_file(str(APP), default_timeout=40).run()
        self.click("suite_disclaimer_ok")
        self.ui.text_input(key="suite_project_name").set_value("Shop package A")
        self.click("suite_create")
        self.assertEqual(self.ui.session_state.suite_project["calculations"], [])

    def test_save_reopen_duplicate_rename_delete(self):
        self.click("open_lifting_lug")
        self.ui.text_input(key="editing_name").set_value("North")
        self.click("suite_save")
        self.assertEqual(self.ui.session_state.suite_view, KIND)
        first = self.ui.session_state.editing_id
        self.click("suite_save_as")
        self.ui.text_input(key="editing_copy").set_value("South")
        self.click("suite_save_copy")
        second = self.ui.session_state.editing_id
        self.assertNotEqual(first, second)
        self.click("suite_home")
        self.click("file_" + first)
        self.assertEqual(self.ui.text_input(key="editing_name").value, "North")
        self.click("suite_home")
        self.click("duplicate_" + first)
        self.click("suite_confirm")
        rows = self.ui.session_state.suite_project["calculations"]
        self.assertEqual(len(rows), 3)
        third = rows[-1]["id"]
        self.click("rename_" + third)
        self.ui.text_input(key="suite_new_name").set_value("South")
        self.click("suite_confirm")
        self.assertTrue(self.ui.error)
        self.ui.text_input(key="suite_new_name").set_value("Backup")
        self.click("suite_confirm")
        self.click("delete_" + second)
        self.click("suite_cancel")
        self.click("delete_" + second)
        self.click("suite_confirm")
        rows = self.ui.session_state.suite_project["calculations"]
        self.assertEqual([item["name"] for item in rows], ["North", "Backup"])

    def test_dirty_guard_and_project_switch(self):
        self.click("open_lifting_lug")
        self.ui.text_input(key="editing_name").set_value("Unfinished")
        self.click("suite_home")
        self.click("suite_edit")
        self.assertEqual(self.ui.text_input(key="editing_name").value, "Unfinished")
        self.click("suite_home")
        self.click("suite_discard")
        self.assertFalse(self.ui.session_state.suite_project["calculations"])
        self.click("suite_projects")
        self.click("suite_stay")
        self.assertEqual(self.ui.session_state.suite_project["name"], "Shop package A")
        self.click("suite_projects")
        self.click("suite_close_confirm")
        self.assertTrue(self.ui.session_state.suite_disclaimer_accepted)
        self.assertNotIn("suite_project", self.ui.session_state)
        self.assertNotIn("lug_model", self.ui.session_state)


if __name__ == "__main__":
    unittest.main()
