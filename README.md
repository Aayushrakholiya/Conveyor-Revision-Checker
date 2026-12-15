# Conveyor Parts and Revision Checker

**Can we start assembling conveyor CV-01 today?** A planner checks the parts list and sees four brackets. The stockroom counts four brackets on the shelf. Both counts are right, but the build is still four brackets short. Engineering released revision C of part BRK-400. Every bracket on the shelf is revision B.

**Try the case yourself.** Open the [interactive HTML demo](Conveyor-Demo.html), select **BRK-400**, and step through the two deliveries. If GitHub shows the HTML source, download the file and open it in your browser. The demo is self-contained and works offline. You can also [watch the 60-second walkthrough](Conveyor-Walkthrough.mp4).

![Overview of conveyor CV-01 and its four bracket mounting positions](Conveyor-Overview.png)

## From a shelf count to a build decision

A planner needs to know whether to schedule assembly. Purchasing needs the exact revision and quantity to order. A technician needs to see where the brackets belong. The checker answers all three questions by comparing the released bill of materials, the parts placed in the 3D model, and the inventory available for each revision.

| Moment                     | Revision B on hand | Revision C on hand | Decision for CV-01                                                        |
| -------------------------- | -----------------: | -----------------: | ------------------------------------------------------------------------- |
| Before either delivery     |                  4 |                  0 | Hold. All four revision-C brackets are missing.                           |
| Two C brackets arrive      |                  4 |                  2 | Hold. Two more are needed.                                                |
| Two more C brackets arrive |                  4 |                  4 | Parts check passes. Every released line is covered and the model matches. |

Two details matter. If one bracket in the model still says B, receiving four C brackets clears the inventory shortage but leaves the model discrepancy open. If the inventory service goes offline, availability becomes **unknown**. Reporting zero in that situation could prompt someone to order parts already on the shelf.

CV-01, its geometry, and its inventory are fictional. “Ready” means the modeled components and available parts satisfy this released parts list. The prototype assumes each line requires its exact released revision.

## Why this stack?

| Choice                                   | Reason for this project                                                                                                                                                                                                                                                            |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| OpenUSD and NVIDIA Omniverse Kit         | A spreadsheet can show a shortage. An OpenUSD stage also gives each bracket placement an address in the model. The Kit extension uses those addresses to highlight all four positions when a user picks BRK-400, or select the parts-list row when a user picks bracket geometry.  |
| Python                                   | The work is reading records and comparing identifiers, revisions, and quantities. One dependency-free Python module implements those rules for both the Kit panel and the command line. A C++ build would add setup for reviewers without changing the decision the checker makes. |
| SQLite behind a local HTTP endpoint      | SQLite makes the stockroom repeatable on a laptop. An HTTP boundary lets the client experience the inventory system as a separate service, including outages. A production ERP connection would require its own adapter and credentials.                                           |
| JSON release and portable scene manifest | The released parts list supplies the requirement independently of the model. The command line uses a scene manifest generated alongside the USDA file, so the same checks can run without a Kit installation. Kit reads the open stage directly.                                   |
| Standalone HTML                          | A reviewer can explore the three inventory scenarios with just a browser. The page embeds precomputed checker results and geometry from the sample, so no server or GPU setup is required for the preview.                                                                         |

## Run the live checker on Windows

Use Python 3.12. Clone or extract the repository, then open two PowerShell terminals in the folder containing `check.py`. The built-in server and command-line checker use the Python standard library.

**1. Start the simulated stockroom in terminal 1.** Leave the server running.

```powershell
python -m service.inventory initial
python -m service.inventory serve
```

**2. Check the parts, then receive the two deliveries in terminal 2.**

```powershell
python check.py
python -m service.inventory partial
python check.py
python -m service.inventory received
python check.py
```

Follow the `BRK-400 rev C` line. Its shortage goes from **4 → 2 → 0**. The assembly status changes from `Needs review` to `Ready` after the second delivery. Each scenario replaces the demo inventory, so you can repeat any step. Run `python -m service.inventory initial` to reset.

**3. Try an outage.** Press Ctrl+C in terminal 1, then run `python check.py` again in terminal 2. Look for `Inventory unavailable`. The checker exits with code 1 when the assembly needs review and 0 when the parts check passes.

## Inspect the same case in Omniverse

1. Start the local inventory server with the initial scenario as described above. Use a Windows Kit Base Editor with `omni.ui` and `omni.usd`. If you need an editor, check the prerequisites in NVIDIA’s [Kit App Template guide](https://github.com/NVIDIA-Omniverse/kit-app-template). From the template directory, run `repo.bat template new`, choose **Application → Kit Base Editor**, then run `repo.bat build` and `repo.bat launch`.
2. Open **Window → Extensions**. Add the absolute path to this repository’s `exts` folder to the extension search paths. Find and enable **Conveyor Parts and Revision Checker**.
3. In the **Conveyor parts** panel, click **Open sample CV-01**, then **Refresh inventory**. Click **BRK-400** to highlight its four mounting positions. Click a bracket’s **Foot** geometry to select its row in the panel.
4. In terminal 2, apply the `partial` and `received` scenarios from the command-line example. Click **Refresh inventory** after each one and watch the shortage change in the panel.

## Verify or explore the implementation

Run the portable test suite from the repository root. It covers receipt scenarios, model discrepancies, malformed inventory, and the distinction between missing stock and unavailable data. The HTTP integration test needs permission to connect to localhost.

```powershell
python -m unittest discover -s tests -v
```

For the Kit smoke check, enable the extension, open CV-01, then run [kit_smoke.py](tools/kit_smoke.py) in Kit’s Script Editor. It checks the eight modeled occurrences and selects the four bracket roots. You can then check selection in the viewport by hand.

| To explore                                     | Start here                                                                          |
| ---------------------------------------------- | ----------------------------------------------------------------------------------- |
| How a part passes or fails                     | [Shared reconciliation logic](exts/ayush.conveyor.checker/checker_core/__init__.py) |
| What engineering released                      | [Released bill of materials](exts/ayush.conveyor.checker/data/release.json)         |
| How the panel connects a row to the model      | [Kit extension](exts/ayush.conveyor.checker/conveyor_kit/extension.py)              |
| What the simulated stockroom returns           | [Inventory service](service/inventory.py)                                           |
| How to regenerate the sample USDA and manifest | [Scene generator](tools/make_scene.py)                                              |

### Optional FastAPI server

To try the same inventory endpoint with FastAPI, stop the built-in server first. In the repository root, run the following commands, then use `python check.py` in the other terminal as before.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
python -m service.inventory initial
.\.venv\Scripts\python -m uvicorn service.api:app --host 127.0.0.1 --port 8765
```

Both servers expose `GET /inventory` on port 8765. The response includes a UTC timestamp, a completeness flag, and available quantities by part number and revision.
