"""Compare the detailed frame solver with saved Phase 2 numerical outputs.

Run from the application folder with python verification/check_detailed.py.
Optional --phase2 ZIP replays the original verified release in place of the
current version. Adding --record writes a fresh reference to stdout only.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = Path(__file__).with_name("detailed_phase2.json")
SHA256 = "203361ae9231dd2f227650a93ffe21c3c978fc26f69b6bb0da6d1cabc9c2e0a3"
FIXTURES = ("two_layer_frame", "four_layer_illustrative",
            "partial_length_welded", "frame_with_blocks")
ABSOLUTE = {"psi": 0.005, "lbf": .001, "lbf.in": .01, "in": 1.e-8}


def cases(read):
    for name in FIXTURES:
        raw = read(f"tests/fixtures/{name}.json")
        yield name + "/planar", json.loads(raw)
        data = json.loads(raw)
        data["analysis"].update(coupled_bending=True, free_lateral=True)
        yield name + "/free", data
    # Asymmetric additional forces, individual coil shares, lateral restraints.
    data = json.loads(read("tests/fixtures/two_layer_frame.json"))
    data["loading"].update(equal_frames=False, frame_share=.61, factor=1.18)
    data["coils"][1]["share"] = 1.5
    data["loads"] = [
        dict(id="F1", name="Point", beam="B1", kind="Point", x=5.5, value=-68.),
        dict(id="F2", name="Uniform", beam="B2", kind="Uniform", x=9., end=29., value=-112.),
    ]
    data["analysis"].update(
        timoshenko=False, coupled_bending=True, free_lateral=False,
        lateral_constraints=[
            dict(id=f"L{i}", kind="Displacement", x=x, beam=beam)
            for i, (x, beam) in enumerate(((4., "B1"), (24., "B1"), (45., "B1"),
                                           (4., "B2"), (45., "B2")), 1)])
    yield "two_layer_frame/braced", data


def readings(result):
    values = {}
    for key in ("total_downward", "coil_load_per_frame", "vertical_residual"):
        values[key + " lbf"] = result.checks[key]
    values["moment_residual lbf.in"] = result.checks["moment_residual"]
    for row in result.reactions:
        values[row["id"] + " reaction lbf"] = row["force"]
    for row in result.lateral_reactions:
        values[row["id"] + " lateral lbf"] = row["reaction"]
    for rod in result.rods:
        values[rod["id"] + " tension lbf"] = rod["tension"]
        values[rod["id"] + " stress psi"] = rod["stress"]
    for j, row in enumerate(result.forces):
        key = f"{j} {row['kind']} {row['label']}"
        values[key + " force lbf"] = row["force"]
        values[key + " gap in"] = row["gap"]
    for bid, beam in result.beam_results.items():
        values[bid + " stress psi"] = beam["peak_stress"]["stress"]
        values[bid + " moment lbf.in"] = abs(beam["peak_moment"]["M"])
        values[bid + " movement in"] = abs(beam["peak_deflection"]["v"])
        if "peak_lateral_deflection" in beam:
            values[bid + " lateral in"] = abs(beam["peak_lateral_deflection"]["w"])
            values[bid + " lateral moment lbf.in"] = abs(beam["peak_lateral_moment"]["lateral_M"])
        for field, unit in [("V", "lbf"), ("stress_top", "psi"), ("stress_bottom", "psi")]:
            seq = [s[field] for s in beam["samples"]]
            values[f"{bid} max {field} {unit}"] = max(seq)
            values[f"{bid} min {field} {unit}"] = min(seq)
    return {key: float(v) for key, v in values.items()}


def run(read, inactive=False):
    import projects
    from calculation_data import restore
    from frame_engine import solve_frame
    from frame_models import load_model, model_json

    output = {}
    for label, source in cases(read):
        if inactive:
            # Keep a distinct, unfinished isolated-beam setup in each design.
            # It must round trip without affecting the detailed boundary conditions.
            from simple_config import new_config
            options = new_config(source)
            options.update(factor_y=4., shear=1.e4, free=True)
            options["beams"]["B1"].update(a=0.75, b=30.25, selected=False)
            source["analysis"].update(method="detailed", simple=options)
        model = load_model(model_json(source))
        project, ident = projects.put(projects.new_project("Frame"), "shipping_frame", label, model)
        saved = projects.decode(projects.encode(project))
        state = {}
        restore("shipping_frame", projects.get_record(saved, ident)["inputs"], state)
        if state["sf_model"] != source:
            raise ValueError(f"{label} changed after design or project round trip.")
        output[label] = readings(solve_frame(state["sf_model"]))
    return output


def compare(current, reference):
    if current.keys() != reference.keys():
        raise ValueError("Detailed analysis cases changed.")
    largest = dict.fromkeys(ABSOLUTE, 0.)
    count = 0
    print("Case                                  Values   Phase 2 peak psi    New peak psi")
    for label, values in current.items():
        expected = reference[label]
        if expected.keys() != values.keys():
            raise ValueError(f"{label} has a different set of measurements.")
        for key, value in values.items():
            unit = key.split()[-1]
            delta = abs(value - expected[key])
            if not math.isfinite(delta) or delta > ABSOLUTE[unit]:
                raise ValueError(f"{label} {key}: {value} vs {expected[key]}")
            largest[unit] = max(largest[unit], delta)
            count += 1
        keys = [k for k in values if k.startswith("B") and k.endswith(" stress psi")]
        print(f"{label:37s} {len(values):6d}  {max(expected[k] for k in keys):17.6f}"
              f"  {max(values[k] for k in keys):14.6f}")
    print(f"Passed {len(current)} detailed cases, {count} comparisons and all design and project round trips.")
    print("Largest absolute differences by unit")
    for unit in ABSOLUTE:
        print(f"  {unit:8s} {largest[unit]:.10g}  (tolerance {ABSOLUTE[unit]:g})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--phase2", type=Path)
    group.add_argument("--inactive", action="store_true",
                       help="Save inactive simplified options alongside detailed settings.")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.phase2:
        if hashlib.sha256(args.phase2.read_bytes()).hexdigest() != SHA256:
            parser.error("The ZIP must match the Phase 2 release SHA-256.")
        sys.path.insert(0, str(args.phase2.resolve() / "Engineering_Calculators"))
        with ZipFile(args.phase2) as archive:
            results = run(lambda path: archive.read("Engineering_Calculators/" + path))
    else:
        if args.record:
            parser.error("Only the original Phase 2 release can supply the baseline.")
        sys.path.insert(0, str(ROOT))
        results = run(lambda path: (ROOT / path).read_bytes(), inactive=args.inactive)
    if args.record:
        print(json.dumps(dict(sha256=SHA256, cases=results), indent=2, allow_nan=False))
        return
    reference = json.loads(REFERENCE.read_bytes())
    if reference["sha256"] != SHA256:
        parser.error("Incorrect reference archive identity.")
    compare(results, reference["cases"])


if __name__ == "__main__":
    main()
