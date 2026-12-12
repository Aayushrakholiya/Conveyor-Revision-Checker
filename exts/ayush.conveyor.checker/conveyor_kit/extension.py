import asyncio
import json
from pathlib import Path
from urllib.request import urlopen

import omni.ext
import omni.ui as ui
import omni.usd
from checker_core import reconcile

DATA = Path(__file__).resolve().parents[1] / "data"


def read_inventory():
    with urlopen("http://127.0.0.1:8765/inventory", timeout=3) as response:
        return json.load(response)


def attribute(prim, name):
    attr = prim.GetAttribute("checker:" + name)
    return attr.Get() if attr else None


def read_scene(stage):
    root = stage.GetDefaultPrim()
    if not root:
        raise ValueError("Open a conveyor stage with a default prim")
    occurrences = []
    for prim in stage.Traverse():
        part = attribute(prim, "part")
        if part is not None:
            occurrences.append(dict(part=part, rev=attribute(prim, "revision"), path=str(prim.GetPath())))
    return dict(assembly=attribute(root, "assembly"), release=attribute(root, "release"),
                occurrences=occurrences)


class ConveyorExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        self.ctx = omni.usd.get_context()
        self.window = ui.Window("Conveyor parts", width=650, height=420)
        self.task = None
        self.open_task = None
        self.result = None
        self.selected = ""
        self.stamp = ""
        self.stamped_stage = None
        self.status = "Open the sample conveyor to begin."
        self.subscription = self.ctx.get_stage_event_stream().create_subscription_to_pop(self.event)
        self.draw()

    def event(self, event):
        if event.type == int(omni.usd.StageEventType.OPENED):
            self.selected = ""
            self.refresh()
        elif event.type == int(omni.usd.StageEventType.CLOSING):
            if self.task:
                self.task.cancel()
            self.result = None
            self.stamp = ""
            self.stamped_stage = None
            self.status = "Stage closing"
            self.draw()
        elif event.type == int(omni.usd.StageEventType.SELECTION_CHANGED) and self.result:
            paths = self.ctx.get_selection().get_selected_prim_paths()
            self.selected = next((row["part"] for row in self.result["lines"]
                                  if any(p == root or p.startswith(root + "/")
                                         for p in paths for root in row["paths"])), "")
            self.draw()

    def open_sample(self):
        if self.open_task is None or self.open_task.done():
            self.open_task = asyncio.ensure_future(self.ctx.open_stage_async(str(DATA / "conveyor.usda")))

    def refresh(self):
        if self.task:
            self.task.cancel()
        self.result = None
        self.status = "Checking release and inventory..."
        self.draw()
        self.task = asyncio.ensure_future(self.check())

    async def check(self):
        stage = self.ctx.get_stage()
        if self.stamped_stage != stage:
            self.stamp = ""
            self.stamped_stage = stage
        try:
            if not stage:
                raise ValueError("Open the sample conveyor first")
            scene = read_scene(stage)
            release = json.loads((DATA / "release.json").read_text())
            try:
                snap = await asyncio.get_running_loop().run_in_executor(None, read_inventory)
                result = reconcile(release, scene, snap)
            except (OSError, ValueError, KeyError, TypeError):
                result = reconcile(release, scene)
                snap = None
            if self.ctx.get_stage() != stage:
                return
            self.result = result
            count = sum(row["ready"] for row in result["lines"])
            if snap is None:
                self.status = "Inventory unavailable" + (" | last success " + self.stamp if self.stamp else "")
            else:
                self.stamp = snap["as_of"]
                state = "Ready" if result["ready"] else "Needs review"
                self.status = f"{state} | {count}/{len(result['lines'])} lines ready | {self.stamp}"
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.status = "Data error: " + str(exc)
        self.draw()

    def draw(self):
        with self.window.frame:
            with ui.VStack(spacing=5):
                with ui.HStack(height=30):
                    ui.Button("Open sample CV-01", clicked_fn=self.open_sample)
                    ui.Button("Refresh inventory", clicked_fn=self.refresh)
                ui.Label("Released design: CV-01 / R1", height=22)
                ui.Label(self.status, height=26)
                if self.result:
                    for error in self.result["errors"]:
                        ui.Label(error, height=22)
                    for row in self.result["lines"]:
                        with ui.HStack(height=30):
                            ui.Button(row["part"], width=110, clicked_fn=lambda r=row: self.select(r))
                            avail = row["available"]
                            detail = "Unknown" if avail is None else str(avail)
                            ui.Label(f"Rev {row['rev']}   Need {row['required']}   Available {detail}")
                            label = "Ready" if row["ready"] else "Review"
                            if row["shortage"]:
                                label = f"Short {row['shortage']}"
                            ui.Label(label, width=80)
                        if row["part"] == self.selected:
                            other = ", ".join(f"{q} x {r}" for r,q in row["other"].items()) or "none"
                            ui.Label(f"Other revisions: {other}   |   {len(row['paths'])} positions", height=22)
                        for issue in row["issues"]:
                            ui.Label(issue, height=20)

    def select(self, row):
        self.selected = row["part"]
        self.ctx.get_selection().set_selected_prim_paths(row["paths"], True)
        self.draw()

    def on_shutdown(self):
        self.subscription = None
        for task in (self.task, self.open_task):
            if task:
                task.cancel()
        self.window.destroy()
        self.window = None
