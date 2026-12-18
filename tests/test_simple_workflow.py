"""End-to-end force accounting and state regressions for the two frame methods."""

import copy
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from frame_models import two_layer_example, load_model, model_json, reset_tab
from simple_config import new_config, sync, seat
from simple_analysis import build_plan, solve_plan, cg_snapshot
from simplified_cases import sasol, constant
from field_checks import shown, enter
from verification.check_simplified import comparisons


@pytest.mark.parametrize("refined", [False, True])
def test_reference_values(refined):
    assert len(comparisons(refined)) >= 57


def test_relative_partial_selection_retains_whole_frame_load_and_pins():
    m = sasol()
    m["loading"]["factor"] = 1.5
    s = m["analysis"]["simple"]
    s["distribution"] = "Relative shares"
    m["coils"][0]["share"] = 3
    full = build_plan(m)["stations"][1]
    s["beams"]["B2"]["selected"] = False
    plan = build_plan(m)
    partial = plan["stations"][1]
    assert full["pins"] == partial["pins"]
    assert partial["beams"][0] == full["beams"][0]
    P = 3350.30809231 / 10 * 1.5
    assert [q["force"] for q in partial["beams"][0]["forces"]] == pytest.approx([3 * P, P, P, P])
    assert sum(q["force"] for q in partial["beams"][1]["forces"]) == pytest.approx(4 * P)
    assert any("outside" in w for w in plan["warnings"])
    assert len(solve_plan(m, plan)) == 2


def test_explicit_extra_weight_requires_decision_and_cannot_be_pooled_twice():
    m = sasol()
    q = m["analysis"]["simple"]
    m["loads"] = [dict(id="F1", name="BOM", beam="B1", kind="Point", x=7.0, value=-155.2)]
    sync(m, q)
    with pytest.raises(ValueError, match="Review F1"):
        build_plan(m)
    q["extra"]["F1"]["role"] = "Frame weight"
    with pytest.raises(ValueError, match="duplicate"):
        build_plan(m)
    q["weight_source"] = "From beam loads"
    pooled = build_plan(m)["stations"]
    assert pooled[1]["total"] == pytest.approx(3350.30809)
    q["weight_source"] = "Enter frame weight"
    q["extra"]["F1"]["role"] = "Already counted"
    assert build_plan(m)["stations"] == pooled
    assert m["loads"][0]["value"] == -155.2


def test_direct_forces_exclude_loading_and_automatic_weight():
    m = constant()
    s = m["analysis"]["simple"]
    m["loading"].update(coil_weight=150000.0, self_weight=True, factor=2.0)
    s.update(distribution="Direct forces", weight_source="Included in seat forces")
    for q in s["seats"].values():
        q["force"] = 10.0
    plan = build_plan(m)
    assert plan["stations"][0]["total"] == 360.0
    s.update(weight_source="Enter frame weight", frame_weight=36.0)
    assert build_plan(m)["stations"][0]["total"] == 432.0


def test_uniform_total_converted_once_on_top_of_seat_weight():
    m = constant()
    m["loads"] = [
        dict(id="F1", name="Added weight", beam="B1", kind="Uniform", x=0.0, end=82.8, value=-100.0),
        dict(id="F2", name="Uplift", beam="B1", kind="Point", x=0.0, value=10.0),
    ]
    s = m["analysis"]["simple"]
    sync(m, s)
    for q in s["extra"].values():
        q["role"] = "Additional"
    out = solve_plan(m, build_plan(m))[0]
    assert out["left"] == pytest.approx(7257.018865 + 40)
    assert out["right"] == pytest.approx(7253.981135 + 50)


def test_cg_snapshot_and_flooded_moment():
    m = sasol()
    data = dict(
        cg_tube_weight=100.0,
        cg_tube_length=100.0,
        cg_weight_ids=[2],
        cg_weight_2_kind="Point weight",
        cg_weight_2_name="End",
        cg_weight_2_magnitude=100.0,
        cg_weight_2_position=150.0,
    )
    weight, cg = cg_snapshot(data)
    assert (weight, cg) == (200.0, 100.0)
    m["loading"]["coil_weight"] = weight
    s = m["analysis"]["simple"]
    s.update(cg=cg, include_water=True, water=100.0, water_cg=250.0)
    s["coordinates"][0]["X"] = 50.0
    s["coordinates"][1]["X"] = 300.0
    assert [q["coil"] for q in build_plan(m)["stations"]] == pytest.approx([180.0, 120.0])
    s["include_water"] = False
    assert [q["coil"] for q in build_plan(m)["stations"]] == pytest.approx([160.0, 40.0])


def test_three_station_distribution_requires_shares_and_warns_for_imbalance():
    m = sasol()
    m["loading"]["frames"] = 3
    s = m["analysis"]["simple"]
    sync(m, s)
    with pytest.raises(ValueError, match="to 2"):
        build_plan(m)
    s["stations"] = "Specified shares"
    s["coordinates"] = [dict(X=x, share=f) for x, f in [(0.0, 0.2), (10.0, 0.4), (20.0, 0.4)]]
    plan = build_plan(m)
    assert sum(q["coil"] for q in plan["stations"]) == pytest.approx(m["loading"]["coil_weight"])
    assert any("balance" in q for q in plan["warnings"])
    s["coordinates"][1]["share"] = 0.5
    with pytest.raises(ValueError, match="add to 1"):
        build_plan(m)


@pytest.mark.parametrize(
    "issue",
    ["stale", "missing", "duplicate", "inverted", "negative", "negative_pin", "bad_cut", "nonfinite"],
)
def test_invalid_inputs_do_not_leave_a_valid_solution(issue):
    m = sasol()
    s = m["analysis"]["simple"]
    if issue == "stale":
        s["seats"]["C1"]["beam"] = "B99"
    if issue == "missing":
        s["seats"]["C1"]["beam"] = None
    if issue == "duplicate":
        s["seats"]["M1"] = seat("B1", 9.5)
    if issue == "inverted":
        s["beams"]["B1"]["b"] = 1.0
    if issue == "negative":
        s["cg"] = 20.0
    if issue == "negative_pin":
        s.update(pins="Enter lift lines", left_pin=0.0, right_pin=1.0)
    if issue == "bad_cut":
        s["seats"]["C1"]["radius"] = 10.0
    if issue == "nonfinite":
        s["frame_weight"] = float("nan")
    with pytest.raises(ValueError):
        solve_plan(m, build_plan(m))


def test_keeps_detailed_design_independent_in_both_directions():
    m = two_layer_example()
    original = copy.deepcopy(m)
    m["analysis"].update(method="simplified", simple=new_config(m))
    s = m["analysis"]["simple"]
    assert s["weight_source"] == "From geometry"
    plan = build_plan(m)
    st = plan["stations"][0]
    assert st["frame"] > 0 and st["total"] == pytest.approx(1000 + st["frame"])
    assert [q["selected"] for q in st["beams"]] == [True]
    assert len(solve_plan(m, plan)) == 1
    m["analysis"].pop("method")
    m["analysis"].pop("simple")
    assert m == original
    assert "method" not in load_model(model_json(m))["analysis"]


def test_reset_and_reuse_of_ids_clears_old_references():
    m = sasol()
    s = m["analysis"]["simple"]
    s["seats"]["M1"] = seat("B1", 15.0)
    reset_tab(m, "Design")
    assert not s["beams"] and list(s["seats"]) == ["M1"]
    assert s["seats"]["M1"]["beam"] is None


def test_ui_switch_retains_all_models_and_refreshes_results():
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "shipping_frame_calculator.py"), default_timeout=90
    )
    m = two_layer_example()
    app.session_state.sf_model = copy.deepcopy(m)
    app.run()
    app.button(key="sf_calculate").click().run()
    old = app.session_state.sf_solution.checks["total_downward"]
    app.selectbox(key="sf_method").select("Simplified Beam Analysis").run()
    assert not app.exception and "sf_solution" not in app.session_state
    enter(app, "sf_iso_beam_B1_a", "1-1/4").run()
    app.button(key="sf_calculate").click().run()
    assert len(app.session_state.sf_iso_result_values) == 1
    assert app.session_state.sf_model["analysis"]["simple"]["beams"]["B1"]["a"] == 1.25
    app.selectbox(key="sf_method").select("Detailed Frame Analysis").run()
    assert "sf_iso_result_values" not in app.session_state
    app.button(key="sf_calculate").click().run()
    assert app.session_state.sf_solution.checks["total_downward"] == old
    app.selectbox(key="sf_method").select("Simplified Beam Analysis").run()
    assert shown(app, "sf_iso_beam_B1_a") == 1.25
    assert app.session_state.sf_model["beams"] == m["beams"]
    assert not app.exception


def test_manual_seat_entry_without_coils_and_18_positions():
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "shipping_frame_calculator.py"), default_timeout=90
    )
    m = constant()
    values = ",".join(str(x["x"]) for x in m["analysis"]["simple"]["seats"].values())
    m["analysis"]["simple"]["seats"] = {}
    app.session_state.sf_model = m
    app.run()
    app.text_input(key="sf_iso_positions").set_value(values).run()
    app.button(key="sf_iso_add_seats").click().run()
    assert not app.exception and not app.error
    assert len(app.session_state.sf_model["analysis"]["simple"]["seats"]) == 18
    app.button(key="sf_calculate").click().run()
    assert app.session_state.sf_iso_result_values[0]["peaks"]["stress"]["stress"] == pytest.approx(
        11211.2283
    )
    app.button(key="sf_iso_seat_M5_delete").click().run()
    assert len(app.session_state.sf_model["analysis"]["simple"]["seats"]) == 17
    assert "sf_iso_result_values" not in app.session_state


def test_holes_remain_distinct_and_removal_does_not_overwrite_the_next_hole():
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "shipping_frame_calculator.py"), default_timeout=90
    )
    app.session_state.sf_model = sasol()
    app.run()
    original = copy.deepcopy(app.session_state.sf_model["analysis"]["simple"]["beams"]["B2"]["holes"])
    app.button(key="sf_iso_beam_B2_hole_0_copy").click().run()
    app.button(key="sf_iso_beam_B2_hole_0_delete").click().run()
    assert (
        app.session_state.sf_model["analysis"]["simple"]["beams"]["B2"]["holes"]
        == original[1:] + original[:1]
    )
    assert not app.exception and not app.error


def test_snapshot_import_from_cg_only_after_click_and_unchanged_source():
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "shipping_frame_calculator.py"), default_timeout=90
    )
    data = dict(cg_tube_weight=1360.0, cg_tube_length=248.0, cg_weight_ids=[])
    source = {"calculations": [{"id": "a", "kind": "coil_cg", "name": "CG", "inputs": data}]}
    app.session_state.suite_project = copy.deepcopy(source)
    app.session_state.sf_model = sasol()
    app.run()
    assert shown(app, "sf_load_W") == pytest.approx(6333.3034)
    app.button(key="sf_iso_copy").click().run()
    assert shown(app, "sf_load_W") == 1360.0
    assert shown(app, "sf_iso_cg") == 124.0
    assert app.session_state.suite_project == source
    assert not app.exception and not app.error


def test_geometry_weight_sum_includes_ignored_member_rod_and_blocks():
    from frame_models import block_example

    m = block_example()
    m["analysis"].update(method="simplified", simple=new_config(m))
    w = build_plan(m)["stations"][0]["frame"]
    m["rods"] = []
    w_no_rods = build_plan(m)["stations"][0]["frame"]
    assert w > w_no_rods
    m["blocks"] = []
    assert w_no_rods - build_plan(m)["stations"][0]["frame"] == pytest.approx(16 * 0.2836)


def test_direct_one_seat_at_each_end_plus_overhang_and_mismatched_cg():
    m = constant()
    s = m["analysis"]["simple"]
    s.update(distribution="Direct forces", weight_source="Included in seat forces")
    s["beams"]["B1"].update(a=5.0, b=75.0)
    s["seats"] = {"M1": dict(seat("B1", 0.0), force=100.0), "M2": dict(seat("B1", 82.8), force=200.0)}
    p = build_plan(m)
    r = solve_plan(m, p)[0]
    assert r["left"] + r["right"] == pytest.approx(300.0)
    assert r["peaks"]["M"]["M"] == pytest.approx(-1560.0)
