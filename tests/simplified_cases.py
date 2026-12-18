"""Acceptance fixtures. These are never loaded into the project UI."""

from frame_models import base_model, new_beam, set_section_type
from simple_config import new_config, seat
from sasol_model import sasol_model, holes


def sasol(free=False):
    m = sasol_model()
    s = new_config(m)
    m["analysis"].update(method="simplified", simple=s)
    s.update(stations="Two stations by CG", cg=180.13108773144086, frame_weight=155.2, free=free)
    for row, X in zip(s["coordinates"], (50.5, 307.453125)):
        row["X"] = X
    for b in s["beams"].values():
        b.update(a=1.6875, b=55.0625)
    s["beams"]["B2"]["holes"] = holes()
    return m


def constant():
    m = base_model()
    m["loading"].update(coil_weight=14511.0, frames=1)
    b = new_beam()
    b.update(length=82.8)
    set_section_type(b, "Custom properties")
    b["manual"].update(A=7.58, I=59.0, ctop=4.0, cbottom=4.0, width=6.0)
    m["beams"] = [b]
    s = new_config(m)
    s["weight_source"] = "Included in package"
    m["analysis"].update(method="simplified", simple=s)
    for i, x in enumerate(
        [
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
            5.0,
            5.34,
            5.69,
            6.03,
            6.38,
        ],
        1,
    ):
        s["seats"][f"M{i}"] = seat("B1", x * 12)
    return m
