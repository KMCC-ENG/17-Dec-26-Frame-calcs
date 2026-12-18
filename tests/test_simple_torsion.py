"""Independent torque calculations and draft entry safeguards."""

import json

import pytest

from frame_models import new_beam, set_section_type
from simple_torsion import assess_torsion, default_torsion, validate_torsion


def load(x, force, offset, end=None):
    return dict(id=f"load{x}", x=x, force=force, offset=offset, end=end)


def angle(**updates):
    cfg = default_torsion()
    cfg.update(model="Open angle", t=0.5, b=3.75, restraint="Left end only")
    return {**cfg, **updates}


def test_four_equal_loads_open_angle_is_sensitivity_only():
    beam = new_beam()
    loads = [load(x, 3350.30809 / 8, 0.25) for x in (9.5, 20.25, 31.0, 41.75)]
    data = assess_torsion(angle(limit=9999), loads, beam)
    assert data["applied"] == pytest.approx(418.79, abs=0.005)
    assert data["internal"] == data["applied"]
    assert data["stress"] == pytest.approx(1340, abs=1.0)
    assert data["utilization"] is None
    assert data["status"] == "Sensitivity only"
    assert data == assess_torsion(json.loads(json.dumps(angle())), loads, beam)
    assert assess_torsion(angle(J=0.15625, b=None), loads, beam)["stress"] == data["stress"]


def test_missing_data_does_not_create_a_pass():
    beam = new_beam()
    loads = [load(8, 50, 0.5), load(10, -20, -0.75)]
    free = assess_torsion(default_torsion(), loads, beam)
    assert free["applied"] == 40
    assert free["internal"] is None and free["status"] == "Unverified"
    for cfg in (angle(t=None), angle(b=None), angle(restraint="Supplied torque", torque=10)):
        assert assess_torsion(cfg, loads, beam)["status"] == "Unverified"
    missing = assess_torsion(angle(), loads + [load(22, 15, None)], beam)
    assert missing["applied"] is None
    assert missing["status"] == "Unverified" and missing["stress"] is None


@pytest.mark.parametrize("restraint", ["Right end only", "Left end only"])
def test_cancelling_loads_still_create_internal_torque(restraint):
    cfg = angle(restraint=restraint)
    forces = [load(5, 25, 1), load(5, 75, 1), load(9, 100, -1)]
    result = assess_torsion(cfg, forces, new_beam())
    assert result["applied"] == 0
    assert result["internal"] == -100


def test_uniform_torque_and_point_jumps():
    forces = [load(5, 100, 2.0, end=25.0), load(10, -60, 1.0), load(20, -70, 1.0)]
    result = assess_torsion(angle(), forces, new_beam())
    # Torques at cuts x=5+,10-,10+,20-,20+,25- are 70,20,80,-20,50,0
    assert result["applied"] == 70
    assert result["internal"] == 80
    result = assess_torsion(angle(restraint="Right end only"), forces, new_beam())
    # Right-fixed values differ by -70 lbf·in at every cut
    assert result["internal"] == -90


def test_end_restraint_takes_coincident_load_directly():
    result = assess_torsion(angle(), [load(0, 100, 1.0)], new_beam())
    assert result["applied"] == 100 and result["internal"] == 0


def test_confirmed_closed_cell_and_external_distribution():
    cfg = dict(
        model="Closed cell",
        restraint="Supplied torque",
        basis="Two equal end reactions",
        torque=-1200,
        t=0.125,
        Am=12,
        limit=400,
    )
    forces = [load(16, 1200, 2.0)]
    beam = set_section_type(new_beam(), "HSS")
    assert assess_torsion(cfg, forces, beam)["status"] == "Unverified"
    cfg["confirmed"] = True
    assert assess_torsion(cfg, forces, new_beam())["status"] == "Unverified"
    closed = assess_torsion(cfg, forces, beam)
    assert closed["applied"] == 2400
    assert closed["internal"] == -1200
    assert closed["stress"] == 400
    assert closed["status"] == "PASS" and closed["utilization"] == 1
    assert assess_torsion(dict(cfg, limit=390), forces, beam)["status"] == "FAIL"
    assert assess_torsion(dict(cfg, limit=None), forces, beam)["status"] == "No limit"


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {"confirmed": 1},
        {"extra": 3},
        {"restraint": 2},
        {"model": "Square"},
        {"basis": 45},
        {"basis": "text\nnext"},
        {"J": float("nan")},
        {"limit": 0},
        {"t": True},
        {"t": -0.5},
        {"Am": float("inf")},
        {"Am": "5."},
    ],
)
def test_validate_torsion(bad):
    with pytest.raises(ValueError):
        validate_torsion(bad)


def test_closed_cell_excludes_web_holes_and_inflated_midline_area():
    from frame_models import base_model
    from simple_geometry import BeamSections

    beam = set_section_type(new_beam(), "HSS")
    model = dict(base_model(), beams=[beam])
    cfg = dict(
        model="Closed cell", restraint="Left end only", t=0.25, Am=14.0625, limit=500, confirmed=True
    )
    forces = [load(28, 1000, 0.25)]
    solid = BeamSections(model, beam["id"])
    perforated = BeamSections(model, beam["id"], holes=[dict(x=13, y=2, z=0.125, diameter=1, t=0.25)])
    assert assess_torsion(cfg, forces, beam, solid)["status"] == "PASS"
    assert assess_torsion(cfg, forces, beam, perforated)["status"] == "Unverified"
    assert assess_torsion(dict(cfg, Am=16), forces, beam, solid)["status"] == "Unverified"


def test_fraction_fields_and_switching_restraints():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_string(
        """
import streamlit as st
from simple_torsion import default_torsion, torsion_controls
from decimal_inputs import begin_fields
begin_fields()
st.session_state.setdefault("cfg", default_torsion())
torsion_controls(st.session_state.cfg, "sf_tw")
""",
        default_timeout=30,
    ).run()
    app.selectbox(key="sf_tw_tor_restraint").select("Left end only").run()
    app.selectbox(key="sf_tw_tor_model").select("Open angle").run()
    app.text_input(key="sf_tw_tor_t__text").input("1/2").run()
    app.text_input(key="sf_tw_tor_b__text").input("3-3/4").run()
    assert app.session_state.cfg == angle()
    app.selectbox(key="sf_tw_tor_restraint").select("Supplied torque").run()
    app.selectbox(key="sf_tw_tor_model").select("Closed cell").run()
    app.text_input(key="sf_tw_tor_torque__text").input("-1-1/4").run()
    app.text_input(key="sf_tw_tor_basis").input("External restraint analysis").run()
    assert app.session_state.cfg["torque"] == -1.25
    assert app.session_state.cfg["basis"] == "External restraint analysis"
    assert app.session_state.cfg["b"] == 3.75
    assert not app.exception and not app.error
