"""Inspect the portable scene manifest against a live ERP snapshot."""
import json
import sys
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
EXT = ROOT / "exts/ayush.conveyor.checker"
sys.path.insert(0, str(EXT))
from checker_core import reconcile


def load_inputs():
    return [json.loads((EXT/"data"/name).read_text()) for name in ("release.json","scene.json")]


def main():
    release, scene = load_inputs()
    try:
        with urlopen("http://127.0.0.1:8765/inventory", timeout=3) as response:
            result = reconcile(release, scene, json.load(response))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Inventory unavailable ({exc})")
        result = reconcile(release, scene)
    print("CV-01 / R1  |  " + ("Ready" if result["ready"] else "Needs review"))
    for line in result["lines"]:
        print("{part} rev {rev} | need {required} | available {available} | short {shortage} | other {other}".format(**line))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
