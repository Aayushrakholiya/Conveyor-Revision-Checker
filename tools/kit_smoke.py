# FILE : kit_smoke.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Check sample stage occurrences and bracket selection inside the Kit Script Editor.

"""Run in the Kit Script Editor with the sample scene open and extension enabled."""

import omni.usd
from conveyor_kit.extension import read_scene

context = omni.usd.get_context()
scene = read_scene(context.get_stage())
brackets = [x["path"] for x in scene["occurrences"] if x["part"] == "BRK-400"]
assert scene["assembly"] == "CV-01" and len(scene["occurrences"]) == 8
assert len(brackets) == 4
context.get_selection().set_selected_prim_paths(brackets, True)
assert set(context.get_selection().get_selected_prim_paths()) == set(brackets)
print("CV-01 smoke check passed. Four bracket roots selected.")
