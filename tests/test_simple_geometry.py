"""Independent net-section and transition checks for the isolated beam."""

from copy import deepcopy
from math import sqrt

import pytest
from frame_geometry import Geometry, ModelError
from frame_models import (
    base_model,
    block_example,
    four_layer_example,
    new_beam,
    new_coil,
    set_section_type,
    two_layer_example,
    welded_example,
)
from simple_geometry import BeamSections
from sasol_model import holes, sasol_model


@pytest.mark.parametrize("bid, x, y0", [("B1", 31.0, 10.0), ("B2", 25.625, 0.0)])
def test_scallop_root(bid, x, y0):
    m = sasol_model()
    q = BeamSections(m, bid, holes=holes() if bid == "B2" else [])
    s, outline = q.at(x)
    assert x in q.breaks
    assert x + sqrt(2.125**2 - 0.375**2) in q.breaks
    assert s.ymax - s.ymin == pytest.approx(1.25)
    assert s.yc - y0 == pytest.approx(0.375)
    assert s.A == pytest.approx(1.875)
    assert s.I == pytest.approx(0.166015625)
    assert s.ctop == pytest.approx(0.875)
    assert s.Stop == pytest.approx(0.189732143)
    assert s.Sbottom == pytest.approx(0.442708333)
    assert outline.area == pytest.approx(s.A)
    assert s.Izy == pytest.approx(-0.234375)
    assert s.Iyy == pytest.approx(1.6015625)


def test_radius_override_including_zero_is_separate_from_tube_radius_and_other_beams():
    m = sasol_model()
    original = deepcopy(m)
    q = BeamSections(m, "B1", cuts={"C1": 0.0, "C2": 1.75})
    gross = 3 * 0.5 + 2.5 * 0.5
    assert q.at(9.5)[0].A == pytest.approx(gross)
    assert q.at(20.25)[0].A == pytest.approx(gross - 0.5 * (1.75 - 0.375))
    assert q.at(31.0)[0].A == pytest.approx(1.875)
    assert m == original
    m["beams"][0]["auto_cut"] = False
    assert BeamSections(m, "B1", cuts={"C2": 1.75}).at(20.25)[0].A == pytest.approx(gross)


def test_holes_only_when_explicit_and_local_chord_properties():
    m = sasol_model()
    b = m["beams"][1]
    b["y"] = 30.0
    b["components"][0].update(flip_z=True, dz=3.0)
    m["pins"][0].update(x=2.5, y=32.0, diameter=0.8125, beam="B2")
    gross = BeamSections(m, "B2").at(2.5)[0]
    assert gross.A == pytest.approx(2.75)
    q = BeamSections(m, "B2", holes=[dict(h, z=5.75) for h in holes()])
    for dx in (0.0, 0.3, 0.40625):
        s, net = q.at(2.5 + dx)
        chord = 2 * sqrt(0.40625**2 - dx**2)
        removed = 0.5 * chord
        area = gross.A - removed
        yc = (gross.yc * gross.A - removed * 32.0) / area
        inertia = (
            gross.I + gross.A * (gross.yc - yc) ** 2 - 0.5 * chord**3 / 12 - removed * (32.0 - yc) ** 2
        )
        assert s.A == pytest.approx(area)
        assert net.area == pytest.approx(area)
        assert s.yc == pytest.approx(yc)
        assert s.I == pytest.approx(inertia)
    assert q.breaks[1:4] == [0.46875, 0.875, 1.28125]
    assert Geometry(m).props("B2", 2.5).A == gross.A


@pytest.mark.parametrize(
    "args, reason",
    [
        (dict(cuts={"bad": 1.0}), "missing coil"),
        (dict(cuts={"C5": -1.0}), "negative"),
        (dict(cuts={"C5": 4.0}), "removed section"),
        (dict(holes=[dict(holes()[0], x=0.125)]), "beyond"),
        (dict(holes=[dict(holes()[0], z=0.3)]), "does not fit"),
        (dict(holes=[dict(holes()[0], t=0.0)]), "positive"),
        (dict(holes=[dict(holes()[0], y=2.95)]), "does not fit"),
        (dict(holes=[dict(holes()[0], x=14.875)]), "intersects a scallop"),
        (dict(holes=holes() * 2), "overlap"),
    ],
)
def test_invalid_removals(args, reason):
    with pytest.raises(ModelError, match=reason):
        BeamSections(sasol_model(), "B2", **args)


def test_x_in_frame_datum_and_one_sided_section_at_partial_member_edges():
    m = welded_example()
    b = m["beams"][0]
    b.update(x=-2.0, auto_cut=False)
    q = BeamSections(m, "B1")
    assert q.breaks == [-2.0, 3.0, 47.0, 52.0]
    base = 3**2 - 2.5**2
    weld = 3**2 - (3 - 0.375) ** 2
    assert q.at(3.0, -1)[0].A == pytest.approx(base)
    assert q.at(3.0, 1)[0].A == pytest.approx(base + weld)
    assert q.at(47.0, -1)[0].A == pytest.approx(base + weld)
    assert q.at(47.0, 1)[0].A == pytest.approx(base)
    with pytest.raises(ModelError, match="outside"):
        q.at(52.01)
    b["components"][1]["dy"] = 3.1
    with pytest.raises(ModelError, match="disconnected"):
        BeamSections(m, "B1")


@pytest.mark.parametrize("make", [two_layer_example, four_layer_example, welded_example, block_example])
def test_shared_geometry_matches_detailed_between_all_steps(make):
    m = make()
    original = Geometry(m)
    for b in m["beams"]:
        bid = b["id"]
        q = BeamSections(m, bid)
        for a, end in zip(q.breaks, q.breaks[1:]):
            x = (a + end) / 2
            assert q.at(x)[0].data() == pytest.approx(original.props(bid, x).data(), abs=1.0e-10)


def test_rotated_angle_and_welded_pad():
    m = block_example()
    q = BeamSections(m, "B2")
    assert q.at(15.0, 1)[0].A - q.at(15.0, -1)[0].A == pytest.approx(4.0)
    b = m["beams"][0]
    b["auto_cut"] = False
    before = BeamSections(m, "B1").at(0.0)[0]
    b["components"][0]["rotation"] = 90
    after = BeamSections(m, "B1").at(0.0)[0]
    assert before.I == pytest.approx(after.Iyy)
    assert before.Izy == pytest.approx(-after.Izy)


def test_manual_planar_accepts_four_quantities_and_no_shear_area():
    m = base_model()
    b = new_beam()
    m["beams"] = [b]
    set_section_type(b, "Custom properties")
    b.update(length=82.8, manual=dict(A=7.58, I=59.0, ctop=4.0, cbottom=4.0))
    q = BeamSections(m, "B1")
    assert q.manual and q.breaks == [0.0, 82.8]
    s, outline = q.at(30.0)
    assert (s.S, s.A, outline) == (14.75, 7.58, None)
    with pytest.raises(ModelError, match="section outline"):
        BeamSections(m, "B1", holes=holes())
    with pytest.raises(ModelError, match="Iyy"):
        BeamSections(m, "B1", free=True)
    b["manual"].update(Iyy=4.0, Izy=1.0, cleft=2.0, cright=3.0)
    assert BeamSections(m, "B1", free=True).at(5.0)[0].zmin == -2.0
    b["manual"]["I"] = 500.0
    with pytest.raises(ModelError, match="inertia"):
        BeamSections(m, "B1")


def test_manual_cannot_bypass_requested_cut_and_nonpositive_properties():
    m = base_model()
    b = new_beam()
    m["beams"] = [b]
    set_section_type(b, "Custom properties")
    b["auto_cut"] = True
    m["coils"] = [new_coil()]
    with pytest.raises(ModelError, match="section outline"):
        BeamSections(m, "B1")
    b["auto_cut"] = False
    b["manual"]["A"] = 0.0
    with pytest.raises(ModelError, match="positive"):
        BeamSections(m, "B1")


def test_butt_joint_decimal_addition_does_not_invent_a_gap():
    m = base_model()
    b = new_beam()
    m["beams"] = [b]
    set_section_type(b, "Angle + angle")
    b.update(x=0.296, length=1.475)
    b["components"][0].update(length=0.835)
    b["components"][1].update(start=0.835, length=0.64, dy=0.0)
    q = BeamSections(m, "B1")
    assert q.breaks == pytest.approx([0.296, 1.131, 1.771])
    assert q.at(q.x1)[0].A > 0


def test_welded_pad_overlap_checked_with_actual_coil_radius():
    m = block_example()
    m["blocks"][0]["height"] += 0.1
    m["blocks"][0]["y"] -= 0.1
    with pytest.raises(ModelError, match="overlaps coil"):
        BeamSections(m, "B2", cuts={"C2": 0.0})
