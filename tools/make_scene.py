# FILE : make_scene.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Generate matching USDA geometry and a portable occurrence manifest for CV-01.

"""Generate the USDA stage and the corresponding portable demo manifest."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "exts/ayush.conveyor.checker/data"
STEEL = (0.37, 0.48, 0.54)
TEAL = (0.03, 0.42, 0.47)
DARK = (0.07, 0.10, 0.13)
GOLD = (0.94, 0.48, 0.10)


# ---------------------------------------------------------
# FUNCTION : box
# DESCRIPTION :
# Format a colored unit-cube prim with translation and scale transforms.
# PARAMETERS :
# name - Cube prim name within its component.
# position - Local center coordinates in meters.
# size - Axis lengths in meters applied to the unit cube.
# color - RGB display color with channels from zero to one.
# RETURNS : USDA text defining one cube.
# ---------------------------------------------------------
def box(name, position, size, color):
    return f"""        def Cube "{name}"
        {{
            double size = 1
            double3 xformOp:translate = {position}
            float3 xformOp:scale = {size}
            uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
            color3f[] primvars:displayColor = [{color}]
        }}"""


# ---------------------------------------------------------
# FUNCTION : generate
# DESCRIPTION :
# Build the CV-01 fixture geometry and its matching component manifest.
# PARAMETERS : None
# RETURNS : A pair containing USDA text and the portable scene dictionary.
# ---------------------------------------------------------
def generate():
    blocks, occurrences = [], []

    # ---------------------------------------------------------
    # FUNCTION : component
    # DESCRIPTION :
    # Append a component transform and matching occurrence to the enclosing fixture.
    # PARAMETERS :
    # name - Component prim name under /Conveyor.
    # part - Released part identifier.
    # rev - Modeled revision identifier.
    # pos - Component translation in meters.
    # shapes - USDA strings for the component cube geometry.
    # RETURNS : None; updates the enclosing blocks and occurrences lists.
    # ---------------------------------------------------------
    def component(name, part, rev, pos, shapes):
        path = "/Conveyor/" + name
        # Record the same component root used by Kit selection and the portable checker.
        occurrences.append(dict(path=path, part=part, rev=rev))
        geometry = "\n".join(shapes)
        blocks.append(f"""    def Xform "{name}"
    {{
        custom string checker:part = "{part}"
        custom string checker:revision = "{rev}"
        double3 xformOp:translate = {pos}
        uniform token[] xformOpOrder = ["xformOp:translate"]
{geometry}
    }}""")

    base = [box("Belt", (0, 0, 1), (4, 1, 0.14), DARK)]
    for i, y in enumerate((-0.55, 0.55)):
        base.append(box(f"Rail{i}", (0, y, 0.91), (4.2, 0.09, 0.18), STEEL))
        for j, x in enumerate((-1.65, 1.65)):
            base.append(box(f"Leg{i}{j}", (x, y, 0.45), (0.14, 0.14, 0.9), STEEL))
    for i in range(14):
        base.append(
            box(f"Tread{i}", (-1.82 + i * 0.28, 0, 1.075), (0.014, 0.98, 0.012), STEEL)
        )
    component("Base", "BASE-100", "A", (0, 0, 0), base)
    component(
        "Drive",
        "MTR-200",
        "B",
        (1.72, -0.76, 0.83),
        [
            box("Housing", (0, 0, 0), (0.48, 0.32, 0.36), TEAL),
            box("Gearbox", (0.30, 0, 0), (0.18, 0.31, 0.30), STEEL),
        ],
    )
    for i, x in enumerate((-1, 1)):
        component(
            f"Sensor{i+1}",
            "SNS-300",
            "A",
            (x, -0.64, 1.29),
            [
                box("Body", (0, 0, 0), (0.19, 0.14, 0.15), TEAL),
                box("Lens", (0, 0.075, 0), (0.07, 0.016, 0.07), GOLD),
            ],
        )
        for j, y in enumerate((-0.64, 0.64)):
            component(
                f"Bracket{i*2+j+1}",
                "BRK-400",
                "C",
                (x, y, 1.04),
                [
                    box("Foot", (0, 0, 0), (0.25, 0.18, 0.05), GOLD),
                    box("Upright", (0, 0, 0.10), (0.09, 0.06, 0.20), GOLD),
                ],
            )
    stage = """#usda 1.0
(
    defaultPrim = "Conveyor"
    metersPerUnit = 1
    upAxis = "Z"
)
def Xform "Conveyor"
{
    custom string checker:assembly = "CV-01"
    custom string checker:release = "R1"
""" + "\n".join(blocks) + "\n}\n"
    return stage, dict(assembly="CV-01", release="R1", occurrences=occurrences)


if __name__ == "__main__":
    scene, manifest = generate()
    (DATA / "conveyor.usda").write_text(scene, encoding="utf-8")
    (DATA / "scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
