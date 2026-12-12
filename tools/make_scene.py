"""Generate the USDA stage and the corresponding portable demo manifest."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "exts/ayush.conveyor.checker/data"
STEEL = (.37, .48, .54)
TEAL = (.03, .42, .47)
DARK = (.07, .10, .13)
GOLD = (.94, .48, .10)


def box(name, position, size, color):
    return f'''        def Cube "{name}"
        {{
            double size = 1
            double3 xformOp:translate = {position}
            float3 xformOp:scale = {size}
            uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]
            color3f[] primvars:displayColor = [{color}]
        }}'''


def generate():
    blocks, occurrences = [], []

    def component(name, part, rev, pos, shapes):
        path = "/Conveyor/" + name
        occurrences.append(dict(path=path, part=part, rev=rev))
        geometry = "\n".join(shapes)
        blocks.append(f'''    def Xform "{name}"
    {{
        custom string checker:part = "{part}"
        custom string checker:revision = "{rev}"
        double3 xformOp:translate = {pos}
        uniform token[] xformOpOrder = ["xformOp:translate"]
{geometry}
    }}''')

    base = [box("Belt", (0,0,1), (4,1,.14), DARK)]
    for i,y in enumerate((-.55,.55)):
        base.append(box(f"Rail{i}", (0,y,.91), (4.2,.09,.18), STEEL))
        for j,x in enumerate((-1.65,1.65)):
            base.append(box(f"Leg{i}{j}", (x,y,.45), (.14,.14,.9), STEEL))
    for i in range(14):
        base.append(box(f"Tread{i}", (-1.82 + i*.28,0,1.075), (.014,.98,.012), STEEL))
    component("Base","BASE-100","A",(0,0,0),base)
    component("Drive","MTR-200","B",(1.72,-.76,.83),
              [box("Housing",(0,0,0),(.48,.32,.36),TEAL),
               box("Gearbox",(.30,0,0),(.18,.31,.30),STEEL)])
    for i,x in enumerate((-1,1)):
        component(f"Sensor{i+1}","SNS-300","A",(x,-.64,1.29),
                  [box("Body",(0,0,0),(.19,.14,.15),TEAL),
                   box("Lens",(0,.075,0),(.07,.016,.07),GOLD)])
        for j,y in enumerate((-.64,.64)):
            component(f"Bracket{i*2+j+1}","BRK-400","C",(x,y,1.04),
                      [box("Foot",(0,0,0),(.25,.18,.05),GOLD),
                       box("Upright",(0,0,.10),(.09,.06,.20),GOLD)])
    stage = '''#usda 1.0
(
    defaultPrim = "Conveyor"
    metersPerUnit = 1
    upAxis = "Z"
)
def Xform "Conveyor"
{
    custom string checker:assembly = "CV-01"
    custom string checker:release = "R1"
''' + "\n".join(blocks) + "\n}\n"
    return stage, dict(assembly="CV-01",release="R1",occurrences=occurrences)


if __name__ == "__main__":
    scene, manifest = generate()
    (DATA/"conveyor.usda").write_text(scene, encoding="utf-8")
    (DATA/"scene.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
