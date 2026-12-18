"""Numerical two-rail regression fixture. No job identifiers or proprietary drawings."""
from frame_models import base_model, new_beam, new_coil, new_pin


def sasol_model():
    m = base_model()
    m["loading"].update(coil_weight=6333.303402750004, frames=2, self_weight=False, factor=1.)
    for i, (elev, xs) in enumerate((
        (10., (9.5, 20.25, 31., 41.75)),
        (0., (14.875, 25.625, 36.375, 47.125)),
    ), 1):
        b = new_beam(i)
        b.update(length=56.75, y=elev, name=f"Item {i + 1}")
        b["components"][0].update(t=.5, rotation=0)
        m["beams"].append(b)
        for x in xs:
            c = new_coil(len(m["coils"]) + 1)
            c.update(x=x, y=elev + 3.375, r=2.125, lower=b["id"])
            m["coils"].append(c)
    for i, x in enumerate((-1.75, 58.5), 1):
        p = new_pin(i)
        p.update(x=x)
        m["pins"].append(p)
    return m


def holes():
    return [dict(x=x, y=2., diameter=.8125, z=.25, t=.5)
            for x in (.875, 2.5, 54.25, 55.875)]
