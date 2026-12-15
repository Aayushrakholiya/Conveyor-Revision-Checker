# FILE : make_preview.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Project sample geometry and embed reconciliation scenarios into the offline HTML demo.

"""Export a portable interactive preview of the fixture and checker results."""

import ast
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check import EXT, load_inputs, reconcile
from service.inventory import SCENARIOS, seed, snapshot


# ---------------------------------------------------------
# FUNCTION : projected_geometry
# DESCRIPTION :
# Project the generated fixture boxes into shaded isometric preview polygons.
# PARAMETERS : None
# RETURNS : Depth-sorted tuples of depth, part identifier, pixel points, and hex color.
# ---------------------------------------------------------
def projected_geometry():
    """Project axis-aligned boxes from our generated USDA fixture for the offline preview."""
    scene = (EXT / "data/conveyor.usda").read_text()
    shapes = []
    # This parser targets the generated fixture layout, not arbitrary USDA files.
    for block in scene.split('    def Xform "')[1:]:
        part = re.search(r'checker:part = "(.*?)"', block)[1]
        occurrence, *boxes = block.split('def Cube "')
        origin = ast.literal_eval(re.search(r"translate = (\(.*?\))", occurrence)[1])
        for box in boxes:
            # ---------------------------------------------------------
            # FUNCTION : triple
            # DESCRIPTION :
            # Extract a parenthesized transform tuple from the current cube block.
            # PARAMETERS :
            # name - USDA transform suffix, such as translate or scale.
            # RETURNS : The parsed numeric tuple.
            # ---------------------------------------------------------
            def triple(name):
                return ast.literal_eval(re.search(name + r" = (\(.*?\))", box)[1])

            center = [a + b for a, b in zip(origin, triple("translate"))]
            size = triple("scale")
            color = ast.literal_eval(re.search(r"displayColor = \[(.*?)\]", box)[1])
            x, y, z = center
            depth = -x * 0.35 - y * 0.75 + z * 0.5
            for face, shade in [
                ([(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)], 0.72),
                ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], 0.84),
                ([(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], 1),
            ]:
                points = []
                for vertex in face:
                    a, b, c = [
                        v + (n - 0.5) * s for v, n, s in zip(center, vertex, size)
                    ]
                    points.append(
                        (
                            round(345 + a * 124 - b * 62, 1),
                            round(248 - a * 19 - b * 50 - c * 100, 1),
                        )
                    )
                rgb = tuple(round(255 * v * shade) for v in color)
                shapes.append((depth, part, points, "#%02x%02x%02x" % rgb))
    # Draw lower-depth faces first so nearer geometry covers them.
    return sorted(shapes, key=lambda shape: shape[0])


# ---------------------------------------------------------
# FUNCTION : demo_states
# DESCRIPTION :
# Compute receipt scenarios in a temporary database plus an unavailable-inventory case.
# PARAMETERS : None
# RETURNS : Reconciliation results keyed by initial, partial, received, and offline.
# ---------------------------------------------------------
def demo_states():
    release, scene = load_inputs()
    states = {}
    with TemporaryDirectory() as folder:
        db = Path(folder) / "preview.sqlite"
        for key in SCENARIOS:
            seed(key, db)
            states[key] = reconcile(release, scene, snapshot(db))
    states["offline"] = reconcile(release, scene)
    return states


if __name__ == "__main__":
    polygons = []
    for _, part, points, color in projected_geometry():
        coords = " ".join(f"{x},{y}" for x, y in points)
        polygons.append(
            f'<polygon data-part="{part}" points="{coords}" fill="{color}"/>'
        )
    template = (ROOT / "tools/preview-template.html").read_text(encoding="utf-8")
    html = template.replace("<!--geometry-->", "".join(polygons)).replace(
        "/*results*/null", json.dumps(demo_states())
    )
    (ROOT / "Conveyor-Demo.html").write_text(html, encoding="utf-8")
