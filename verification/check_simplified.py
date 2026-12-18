"""Check unrounded results against the two supplied numerical benchmarks."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import projects
from frame_models import load_model, model_json
from simplified_cases import sasol, constant
from simple_analysis import build_plan, solve_plan
from simple_report import _checks


def reference_designs():
    a = sasol(True)
    b = constant()
    settings = a["analysis"]["simple"]
    settings["beams"]["B1"]["torsion"].update(
        model="Open angle", restraint="Left end only", t=0.5, J=0.15625
    )
    for ident, seat in settings["seats"].items():
        if seat["beam"] == "B1":
            seat["offset"] = 0.25
    return a, b


def reference_project():
    doc = projects.new_project("Beam method verification")
    for name, m in zip(
        ["Variable section · two stations", "Constant section · 18 seats"], reference_designs()
    ):
        doc, _ = projects.put(doc, "shipping_frame", name, load_model(model_json(m)))
    return projects.decode(projects.encode(doc))


def comparisons(refine=False):
    a, b = [r["inputs"] for r in reference_project()["calculations"]]
    for m in (a, b):
        m["analysis"]["method"] = "detailed"
        restored = load_model(model_json(m))
        restored["analysis"]["method"] = "simplified"
        m["analysis"]["method"] = "simplified"
        if restored != m:
            raise AssertionError("Inputs changed after method selection and design round trip.")
        m["analysis"]["simple"]["refine"] = refine
    plan = build_plan(a)
    cases = {(r["station"], r["beam"], r["mode"]): r for r in solve_plan(a, plan)}
    rows = []

    def check(case, key, ref, value, tol):
        if not abs(value - ref) <= tol:
            raise AssertionError(f"{case}, {key} expected {ref} and got {value}")
        rows.append((case, key, ref, value, tol))

    for i, (name, w, t, p) in enumerate(
        [("A", 3138.19531, 3293.39531, 411.674414), ("B", 3195.10809, 3350.30809, 418.788512)]
    ):
        st = plan["stations"][i]
        check(name, "Coil share, lbf", w, st["coil"], 0.1)
        check(name, "Total, lbf", t, st["total"], 0.1)
        check(name, "Each seat, lbf", p, st["beams"][0]["forces"][0]["force"], 0.001)
        for beam in st["beams"]:
            assert len(beam["forces"]) == 4 and all(abs(f["force"] - p) < 0.001 for f in beam["forces"])
    for k, ref in [("left", 1678.63), ("right", 1671.68)]:
        check("B", "Physical pin " + k + ", lbf", ref, st["pins"][k], 0.1)
    for bid, label, values in [
        ("B1", "Item 2", (923.8847, 751.2693, 31.0, 86.31, -332.48, 492.74, 0.219699, 30.14948)),
        ("B2", "Item 3", (755.1924, 919.9616, 25.625, 336.4, -82.38, 490.65, 0.21987, 26.52014)),
    ]:
        left, right, x, vl, vr, tau, v, xv = values
        r = cases["B", bid, "Planar"]
        p = r["peaks"]
        case = "B · " + label
        root = p["stress"]
        for k, ref in [
            ("A", 1.875),
            ("I", 0.166015625),
            ("ctop", 0.875),
            ("Stop", 0.189732143),
            ("Sbottom", 0.442708333),
        ]:
            check(case, k + " (in-based)", ref, root[k], 1e-8)
        check(
            case, "Centroid from underside, in", 0.375, root["yc"] - (10 if bid == "B1" else 0), 1.0e-8
        )
        check(case, "Net height, in", 1.25, root["ctop"] + root["cbottom"], 1.0e-8)
        check(case, "Left support, lbf", left, r["left"], 0.1)
        check(case, "Right support, lbf", right, r["right"], 0.1)
        check(case, "Critical seat x, in", x, root["x"], 0.01)
        for side, ref in [("left", vl), ("right", vr)]:
            vcut = next(pt["V"] for pt in r["rows"] if abs(pt["x"] - x) < 1e-8 and pt["side"] == side)
            check(case, "Shear to " + side + ", lbf", ref, vcut, 0.1)
        check(case, "Peak moment, lbf·in", 13575.44, p["M"]["M"], 1.0)
        check(case, "Planar stress, psi", 71550.56, root["stress"], 5.0)
        check(
            case,
            "Free lateral stress, psi",
            78870.12,
            cases["B", bid, "Free lateral"]["peaks"]["stress"]["stress"],
            5.0,
        )
        check(case, "Average shear, psi", tau, p["shear"]["shear"], 5.0)
        check(case, "Deflection, in", v, p["v"]["v"], 0.0001)
        check(case, "Deflection peak x, in", xv, p["v"]["x"], 0.01)
        bending = next(_checks(plan, r))
        check(case, "Bending utilization", 4.87845, bending[3], 0.0001)
        assert bending[4] == "FAIL"
        first = cases["A", bid, "Planar"]["peaks"]
        check("A · " + label, "Peak moment, lbf·in", 13344.83, first["M"]["M"], 1.0)
        check("A · " + label, "Planar stress, psi", 70335.11, first["stress"]["stress"], 5.0)
    torque = cases["B", "B1", "Planar"]["torsion"]
    check("Illustrative only", "Torque, lbf·in", 418.79, torque["applied"], 0.01)
    check("Illustrative only", "Angle estimate, psi", 1340, torque["stress"], 5.0)
    assert torque["status"] == "Sensitivity only"
    case = "18 seats"
    r = solve_plan(b, build_plan(b))[0]
    check(case, "Left support, lbf", 7257.019, r["left"], 0.1)
    check(case, "Right support, lbf", 7253.981, r["right"], 0.1)
    check(case, "Peak moment, lbf·ft", 13780.47, r["peaks"]["M"]["M"] / 12, 1 / 12)
    check(case, "Planar stress, psi", 11211.23, r["peaks"]["stress"]["stress"], 5.0)
    check(case, "Deflection, in", 0.068951, r["peaks"]["v"]["v"], 0.0001)
    return rows


if __name__ == "__main__":
    a, b = comparisons(), comparisons(True)
    print("# Simplified Beam Analysis · acceptance checks\n")
    print(
        f"All {len(a)} comparisons passed at each of two refinement levels. The two numerical cases use the inputs and targets in the supplied method specification. Results below use the full-precision calculation before display rounding. The comparison includes project and individual frame JSON round trips.\n"
    )
    print("## Variable section and constant section\n")
    print(
        "A and B identify the two Sasol frame stations. Item 2 is the upper beam and Item 3 is the lower beam. Both B rails fail the specified bending comparison. The 0.25 in offset and one-end restraint on Item 2 are hypothetical. The angle estimate establishes no torsional capacity. The second case uses the 18 KFR positions converted from feet to inches.\n"
    )
    print("| Case | Quantity | Reference | Calculated | Refined | Tolerance |")
    print("|---|---|---:|---:|---:|---:|")
    for (case, key, ref, v, tol), (_, _, _, w, _) in zip(a, b):
        assert abs(v - w) <= tol
        print(f"| {case} | {key} | {ref:.10g} | {v:.10g} | {w:.10g} | {tol:.5g} |")
    print("\n## Interpretation\n")
    print(
        "The KFR bending result uses the calculated moment before rounding. Using the rounded report moment of 13,800 lbf·ft gives a different stress. Each example checks a defined calculation method. The results do not verify any actual lift.\n"
    )
    print(
        "Run `python verification/check_simplified.py` to repeat these checks. The standard test suite also checks unequal shares, partial beam selection, overhangs, local cuts, force duplication and separate stress peaks."
    )
