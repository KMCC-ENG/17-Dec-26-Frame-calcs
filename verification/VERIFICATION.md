# Engineering Calculators Phase 3 · 18 December 2026

## Results

| Check | Outcome |
| --- | --- |
| Python tests | 446 tests and 105 subtests passed. |
| Simplified method | [All 57 numerical comparisons](SIMPLIFIED_ACCEPTANCE.md) passed at each of two refinement levels. |
| Detailed method | [Nine Phase 2 cases](DETAILED_REGRESSION.md) reproduced 3,427 measurements exactly. Repeating with stored inactive simplified inputs gave the same results. |
| Independent statics | 64 spans with 320 applied forces passed. |
| Section editor | Fraction entry, rejected values, unfinished drawing updates and design isolation passed. |
| Browser | Both workflows passed on the extracted deployment archive in Chromium on Linux. The Windows launcher was retained and has not been tested on Windows. |
| Legacy lug data | The browser opened an existing standalone project, imported two records, printed a report to HTML and reopened a combined project with both original input records intact. |

Files with the current run logs are python_checks.txt, browser_checks.txt, detailed_checks.txt, detailed_inactive_checks.txt, span_checks.txt and sketcher_checks.txt. The earlier PHASE1.md, PHASE2.md, verification.json and formula_checks.txt are historical. The manifest covers the distributed files except the manifest itself.

## Reopen the two reference cases

Choose **Open a saved project** on the first screen. Upload **Beam_Method_Checks.project.json** from this folder. These optional verification inputs are never preloaded by the app. The project contains two simplified calculations. Opening either row recalculates the results.

- **Variable section · two stations** uses the supplied two-frame Sasol test geometry. Select station B and Planar, then select the Calculations tab to view either rail. B1 is Item 2 and B2 is Item 3. In this numerical comparison the B1 beam has a hypothetical 0.25 in offset and a hypothetical one-end torsional restraint. They illustrate sensitivity only. The member elevations are schematic for isolated beams.
- **Constant section · 18 seats** uses the supplied KFR positions in inches and the unrounded load per seat. The combined weight already includes the frame. The full-precision moment gives 11,211.23 psi. The reference report used a rounded moment for its 11,227 psi result.

These two isolated-beam fixtures intentionally lack full connection and bearing models. They are unsuitable as detailed contact models. The detailed comparisons instead use the original contact fixtures. Neither these tests nor an individual PASS qualifies an assembly for lifting.

## Reproduce the checks

Use the full release and follow the [installation guide](../README.md). Run these commands in the folder containing app.py.

```sh
python -m pip install pytest
python -m pytest -q
python verification/check_simplified.py
python verification/check_detailed.py
python verification/check_detailed.py --inactive
python verification/check_spans.py
```

The following optional checks require Node.js or Playwright. Keep the app running locally on port 8501 for the browser checks.

```sh
npm --prefix tests install
npm --prefix tests test
python -m pip install playwright
python -m playwright install chromium
python verification/check_browser.py
python verification/check_methods_browser.py
```

The test environment used Python 3.12.16 and Streamlit 1.68.0. The frame engine, frame geometry, contact, equilibrium, tube load and CG modules match the Phase 2 archive byte for byte. The lug engine, visualization and export modules match the standalone v1.0 archive byte for byte.
