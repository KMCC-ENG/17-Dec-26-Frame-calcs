"""Run with a local server. Exercise actual browser state and downloads."""

from check_simplified import reference_project
from pathlib import Path
import argparse
import json
import tempfile
from playwright.sync_api import sync_playwright, expect
from projects import encode, put
from calculation_data import capture


def check(page, url, directory):
    page.set_default_timeout(30000)
    expect.set_options(timeout=30000)

    def press(key):
        page.locator(".st-key-" + key + " button").first.click()

    def field(key):
        return page.locator(".st-key-" + key + " input").first

    def select(key, value):
        page.locator(".st-key-" + key + ' [role="combobox"]').first.click()
        page.get_by_role("option", name=value, exact=True).click()

    def tab(name):
        page.get_by_role("tab", name=name, exact=True).first.click()

    def wait(label):
        expect(page.get_by_text(label, exact=False).first).to_be_visible()

    def get(key):
        with page.expect_download() as event:
            press(key)
        d = event.value
        path = directory / d.suggested_filename
        d.save_as(path)
        return path.read_bytes()

    def start(doc):
        page.goto(url)
        page.get_by_role("button", name="OK", exact=True).click()
        field("suite_project_upload").set_input_files(
            {"name": "Test.project.json", "mimeType": "application/json", "buffer": encode(doc)}
        )
        press("suite_load")
        expect(page.locator(".st-key-open_lifting_lug")).to_be_visible()
        assert "Changes to download" not in page.locator("body").inner_text()

    doc = reference_project()
    for kind in ["coil_cg", "tube_load", "lifting_lug"]:
        doc, _ = put(doc, kind, kind, capture(kind, {}))
    start(doc)
    row = doc["calculations"][0]
    press("file_" + row["id"])
    wait("Simplified beam results")
    wait("71,550.56")
    tab("Analysis")
    expect(field("sf_iso_frame_weight__text")).to_have_value("155.2")
    select("sf_sb_post_station", "B")
    tab("Calculations")
    wait("Calculation worksheet")
    wait("Critical sections")
    html = get("sf_sb_out_0").decode()
    for token in ["71,550.56", "78,870.12", "Critical sections", "FAIL", "Item 3"]:
        assert token in html, token
    assert b"B1" in get("sf_sb_out_1")
    assert b"B2" in get("sf_sb_out_2")
    assert b"FAIL" in get("sf_sb_out_3")
    downloaded = json.loads(get("sf_sb_out_4"))
    if downloaded != row["inputs"]:
        import difflib

        out = lambda x: json.dumps(x, sort_keys=True, indent=2).splitlines()
        raise AssertionError("\n".join(difflib.unified_diff(out(row["inputs"]), out(downloaded))))
    select("sf_method", "Detailed Frame Analysis")
    expect(field("sf_mesh")).to_be_visible()
    expect(page.get_by_text("Simplified beam results")).to_have_count(0)
    select("sf_method", "Simplified Beam Analysis")
    wait("Loads and support lines")
    expect(field("sf_iso_frame_weight__text")).to_have_value("155.2")
    press("sf_calculate")
    wait("Simplified beam results")
    wait("71,550.56")
    v = field("sf_iso_frame_weight__text")
    v.fill("155-1/4")
    v.press("Tab")
    expect(v).to_have_value("155.25")
    wait("Loads and support lines")
    expect(page.get_by_text("Simplified beam results")).to_have_count(0)
    press("suite_save")
    wait("Saved in project")
    press("suite_home")
    doc2 = json.loads(get("suite_download"))
    row["inputs"]["analysis"]["simple"]["frame_weight"] = 155.25
    assert doc == doc2
    start(doc2)
    for i, value in [(0, "71,551."), (1, "11,211.23")]:
        press("file_" + doc2["calculations"][i]["id"])
        wait("Simplified beam results")
        wait(value)
        press("suite_home")
        expect(page.locator(".st-key-open_lifting_lug")).to_be_visible()
    print(
        "Passed. All four calculator types in one file, both reference cases, method switching, a fractional edit, stale result clearing, frame JSON, three CSV exports, print report, save, download and reload."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8501")
    p.add_argument("--chromium")
    args = p.parse_args()
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as temp:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(viewport={"width": 1550, "height": 1040})
        try:
            check(page, args.url, Path(temp))
        except Exception:
            print(page.locator("body").inner_text()[:4000])
            raise
        finally:
            browser.close()
