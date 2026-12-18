"""Closed-form and geometry checks for the isolated beam kernel."""

from dataclasses import replace
import math

import pytest

from frame_geometry import Section, ModelError
from frame_models import base_model, new_beam, new_coil
from simple_beam import solve_beam, reactions
from simple_geometry import BeamSections

E = 29.0e6
GROSS = Section(7.58, 0.0, 0.0, 59.0, 0.0, 0.0, -4.0, 4.0, -3.0, 3.0)


def manual(x):
    return GROSS, None


def test_independent_eighteen_load_span():
    feet = [
        0.521,
        0.866,
        1.21,
        1.55,
        1.90,
        2.24,
        2.59,
        2.93,
        3.28,
        3.62,
        3.97,
        4.31,
        4.66,
        5.00,
        5.34,
        5.69,
        6.03,
        6.38,
    ]
    loads = [(x * 12, 14511 / 18) for x in feet]
    data = solve_beam(0.0, 82.8, 0.0, 82.8, E, loads, [], manual)
    assert data["left"] == pytest.approx(7257.019, abs=0.1)
    assert data["right"] == pytest.approx(7253.981, abs=0.1)
    peaks = data["peaks"]
    assert peaks["M"]["M"] == pytest.approx(13780.47 * 12, abs=1.0)
    assert peaks["stress"]["stress"] == pytest.approx(11211.23, abs=5.0)
    assert peaks["v"]["v"] == pytest.approx(0.068951, abs=0.0001)
    for x, force in loads:
        l, r = [v for v in data["rows"] if v["x"] == x]
        assert l["side"] == "left" and r["side"] == "right"
        assert l["V"] - r["V"] == pytest.approx(force)
        assert l["M"] == r["M"]
        assert l["theta"] == r["theta"]
        assert l["v"] == r["v"]


@pytest.mark.parametrize("refinement", [1, 2])
@pytest.mark.parametrize(
    "width,t,yc,r,span,load,free,distance,sigma",
    [
        (6.0, 0.25, 4.5, 1.75, 96.0, 570.0, True, 0.04101991613, 44493.8817254),
        (3.0, 0.125, 3.0, 2.8, 48.0, 15.5, False, 0.46006022952, 44865.3593231),
    ],
)
def test_peak_bending_away_from_peak_moment(
    width, t, yc, r, span, load, free, distance, sigma, refinement
):
    # Independent two-rectangle benchmarks, as derived in test_frame_peaks.
    m = base_model()
    b = new_beam()
    b["length"] = span
    b["components"][0].update(h=3.0, w=width, t=t, flip_y=free)
    m["beams"] = [b]
    m["coils"] = [dict(new_coil(), x=span / 2, y=yc, r=r)]
    shape = BeamSections(m, "B1", free=free)
    data = solve_beam(
        0.0,
        span,
        0.0,
        span,
        E,
        [(span / 2, load)],
        [],
        shape.at,
        shape.breaks,
        free=free,
        refinement=refinement,
    )
    peaks = data["peaks"]
    assert peaks["M"]["x"] == span / 2
    assert peaks["stress"]["stress"] == pytest.approx(sigma, rel=1.0e-8)
    assert abs(peaks["stress"]["x"] - span / 2) == pytest.approx(distance, abs=1.0e-6)
    for sign in [-1, 1]:
        assert any(abs(row["x"] - span / 2 - sign * distance) < 1.0e-6 for row in data["rows"])
    if not free:
        assert peaks["v"]["v"] == pytest.approx(0.22018818, abs=1.0e-7)


def test_discontinuous_section_and_load_at_same_station():
    def step(x, side):
        if x < 4 or (x == 4 and side == -1):
            return replace(GROSS, A=2.0, I=3.0), None
        return GROSS, None

    data = solve_beam(0.0, 10.0, 0.0, 10.0, E, [(4.0, 10.0), (6.0, 200.0)], [], step, [4.0])
    l, r = [v for v in data["rows"] if v["x"] == 4]
    assert (l["V"], l["I"], r["V"], r["I"]) == (86.0, 3.0, 76.0, 59.0)
    assert l["M"] == r["M"] and l["v"] == r["v"] and l["theta"] == r["theta"]
    assert data["peaks"]["V"]["x"] == 6
    assert data["peaks"]["shear"]["shear"] == 43
    assert data["peaks"]["M"]["x"] == 6
    assert data["peaks"]["stress"] == l


def test_negative_support_reaction_and_loaded_overhang():
    # A beam-level hold-down reaction is algebraically valid. The frame
    # lifting check separately rejects downward reactions at lift-only pins.
    length, overhang, P = 10.0, 4.0, 250.0
    data = solve_beam(-10.0, 4.0, -10.0, 0.0, E, [(4.0, P)], [], manual)
    assert (data["left"], data["right"]) == (-100.0, 350.0)
    assert data["peaks"]["M"]["M"] == -P * overhang
    assert data["peaks"]["v"]["x"] == 4
    assert data["peaks"]["v"]["v"] == pytest.approx(P * overhang**2 * (length + overhang) / (3 * E * 59))
    assert any(
        abs(row["x"] + length - length / math.sqrt(3)) < 1.0e-8 and row["v"] < 0 for row in data["rows"]
    )
    for row in data["rows"]:
        if row["x"] in (-10.0, 0.0):
            assert abs(row["v"]) < 1.0e-11


def test_uniform_total_and_shifted_datum():
    P, L = 1200.0, 80.0
    data = solve_beam(-20.0, 60.0, -20.0, 60.0, E, [], [(-20.0, 60.0, P)], manual)
    assert data["left"] == data["right"] == P / 2
    peaks = data["peaks"]
    assert peaks["M"]["M"] == pytest.approx(P * L / 8)
    assert peaks["M"]["x"] == pytest.approx(20.0)
    assert peaks["v"]["v"] == pytest.approx(5 * P * L**3 / (384 * E * 59))
    assert peaks["v"]["x"] == pytest.approx(20.0)
    assert data["force_error"] == data["moment_error"] == 0.0


def test_unequal_signed_loads_and_partial_overlapping_distributions():
    points = [(6.0, 90.0), (23.0, 140.0), (27.0, -30.0)]
    uniforms = [(1.0, 10.0, 50.0), (8.0, 27.0, 39.0), (10.0, 15.0, -13.0)]
    a, b = 2.0, 25.0
    l, r = reactions(a, b, points, uniforms)
    out = solve_beam(-1.0, 30.0, a, b, E, points, uniforms, manual)
    assert r == pytest.approx((4 * 90 + 21 * 140 - 25 * 30 + 3.5 * 50 + 15.5 * 39 - 10.5 * 13) / (b - a))
    assert r + l == pytest.approx(276.0)

    # Superposed independent Macaulay formulas, evaluated along both overhangs.
    def cut(x, n):
        return (
            l * max(0.0, x - a) ** n
            + r * max(0.0, x - b) ** n
            - sum(P * max(0.0, x - at) ** n for at, P in points)
            - sum(
                P * (max(0.0, x - y) ** (n + 1) - max(0.0, x - z) ** (n + 1)) / ((n + 1) * (z - y))
                for y, z, P in uniforms
            )
        )

    for row in out["rows"]:
        x = row["x"]
        assert row["M"] == pytest.approx(cut(x, 1), abs=1.0e-9)
        v = (cut(a, 3) + (x - a) / (b - a) * (cut(b, 3) - cut(a, 3)) - cut(x, 3)) / (6 * E * 59)
        assert row["v"] == pytest.approx(v, abs=1.0e-12)


@pytest.mark.parametrize("key", ["I", "A", "ymax"])
def test_nonpositive_section_is_never_replaced_with_gross_material(key):
    broken = replace(GROSS, **{key: 0.0})

    def invalid(x):
        return (broken if x == 4.0 else GROSS), None

    with pytest.raises(ModelError):
        solve_beam(0.0, 10.0, 0.0, 10.0, E, [(5.0, 20.0)], [], invalid, [4.0])


@pytest.mark.parametrize(
    "a,b,points,uniforms",
    [
        (0.0, 0.0, [], []),
        (-1.0, 10.0, [], []),
        (1.0, 11.0, [], []),
        (8.0, 2.0, [], []),
        (1.0, 9.0, [(11.0, 90.0)], []),
        (0.0, 10.0, [(5.0, math.nan)], []),
        (0.0, 10.0, [], [(4.0, 4.0, 80.0)]),
        (2.0, 8.0, [], [(-1.0, 9.0, 20.0)]),
    ],
)
def test_reject_invalid_supports_and_loads(a, b, points, uniforms):
    with pytest.raises(ModelError):
        solve_beam(0.0, 10.0, a, b, E, points, uniforms, manual)


def test_machine_coincident_support_and_point_have_one_force_jump():
    data = solve_beam(0.0, 3.0, 0.3, 2.0, E, [(0.1 + 0.2, 1000.0), (1.15, 100.0)], [], manual)
    assert abs(data["peaks"]["V"]["V"]) == pytest.approx(50.0)
    assert [r["side"] for r in data["rows"] if abs(r["x"] - 0.3) < 1.0e-9] == ["left", "right"]


@pytest.mark.parametrize("product", [-6.0, 6.0])
def test_manual_free_lateral_stress_is_an_envelope_bound(product):
    # Asymmetric extents ensure a sign error in Izy changes the corner.
    s = Section(7.0, 1.0, -2.0, 20.0, 15.0, product, -1.0, 4.0, -6.0, -1.0)
    out = solve_beam(0.0, 10.0, 0.0, 10.0, E, [(5.0, 100.0)], [], lambda x: (s, None), free=True)
    peak = out["peaks"]["stress"]

    def stress(y, z):
        return -250 * (15 * y - product * z) / (20 * 15 - product**2)

    envelope = [stress(y, z) for y in (-2.0, 3.0) for z in (-4.0, 1.0)]
    assert peak["stress_signed"] == pytest.approx(max(envelope, key=abs))
    assert peak["stress"] == pytest.approx(abs(stress(peak["critical_y"], peak["critical_z"])))
    assert peak["Ieff"] == pytest.approx(17.6)
    assert out["peaks"]["v"]["v"] == pytest.approx(100 * 10**3 / (48 * E * 17.6))


def test_singular_lateral_stiffness_is_rejected():
    s = replace(GROSS, Iyy=59.0, Izy=59.0)
    with pytest.raises(ModelError):
        solve_beam(0.0, 10.0, 0.0, 10.0, E, [(5.0, 10.0)], [], lambda x: (s, None), free=True)
