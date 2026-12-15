# FILE : make_walkthrough.py
# PROJECT : Conveyor Parts and Revision Checker
# PROGRAMMER : Ayushkumar Rakholiya
# FIRST VERSION : 2026-12-12
# DESCRIPTION :
# Render the scenario overview and captioned video using Pillow and FFmpeg.

"""Render a captioned offline fixture walkthrough using Pillow and FFmpeg."""

import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from make_preview import ROOT, projected_geometry, demo_states


# ---------------------------------------------------------
# FUNCTION : font
# DESCRIPTION :
# Load a Windows Segoe UI font for image captions.
# PARAMETERS :
# size - Font size in pixels.
# bold - Whether to load the bold face; defaults to False.
# RETURNS : A Pillow TrueType font object.
# ---------------------------------------------------------
def font(size, bold=False):
    return ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf", size)


# ---------------------------------------------------------
# FUNCTION : frame
# DESCRIPTION :
# Draw the conveyor, bracket balances, and captions for one walkthrough image.
# PARAMETERS :
# state - Scenario key supplied by the caller; currently unused.
# title - Main heading displayed above the conveyor.
# subtitle - Explanatory caption beneath the heading.
# result - Reconciliation result used for balances and readiness.
# RETURNS : A 1280-by-720 RGB Pillow image.
# ---------------------------------------------------------
def frame(state, title, subtitle, result):
    im = Image.new("RGB", (1280, 720), "#f4f3ed")
    d = ImageDraw.Draw(im)

    # ---------------------------------------------------------
    # FUNCTION : label
    # DESCRIPTION :
    # Draw caption text on the enclosing walkthrough image.
    # PARAMETERS :
    # x - Horizontal text position in pixels.
    # y - Vertical text position in pixels.
    # s - Caption text to render.
    # size - Font size in pixels.
    # bold - Whether to use bold text; defaults to False.
    # color - Text fill color; defaults to #193c40.
    # RETURNS : None.
    # ---------------------------------------------------------
    def label(x, y, s, size, bold=False, color="#193c40"):
        d.text((x, y), s, font=font(size, bold), fill=color)

    label(55, 33, "CV-01   /   RELEASE R1", 18, True)
    label(930, 36, "OFFLINE FIXTURE WALKTHROUGH", 16)
    d.line((55, 78, 1225, 78), fill="#aebbb5")
    label(55, 98, title, 43, True)
    label(55, 162, subtitle, 25)
    d.rounded_rectangle((55, 233, 785, 573), radius=12, fill="#e3e9e3")
    for _, part, points, color in projected_geometry():
        p = [(85 + x, 245 + y) for x, y in points]
        d.polygon(p, fill=color, outline="#ba6b13" if part == "BRK-400" else None)
    line = result["lines"][-1]
    label(825, 249, "BRK-400", 34, True)
    label(825, 305, "Released revision       C", 23)
    label(825, 349, "Required quantity       4", 23)
    label(825, 393, f"Available at C             {line['available']}", 23)
    label(825, 437, "Available at B             4", 23)
    label(
        825,
        499,
        "Ready" if line["ready"] else f"Short {line['shortage']} brackets",
        28,
        True,
    )
    count = sum(row["ready"] for row in result["lines"])
    label(55, 610, f"{count} of 4 part lines ready", 26, True)
    label(
        55,
        660,
        "Original OpenUSD fixture  /  SQLite inventory  /  Python reconciliation",
        19,
    )
    return im


if __name__ == "__main__":
    states = demo_states()
    beats = [
        (
            "initial",
            "Can assembly start?",
            "The station needs four brackets. Inventory has four on the shelf.",
        ),
        (
            "initial",
            "Check the revision",
            "All four mounting positions require C. All four brackets on hand are B.",
        ),
        (
            "partial",
            "Receive two C brackets",
            "Two positions can now be covered. The assembly still needs two more.",
        ),
        (
            "received",
            "Complete the receipt",
            "Four revision-C brackets cover the released design. The B stock stays unchanged.",
        ),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        for i, (state, title, caption) in enumerate(beats):
            im = frame(state, title, caption, states[state])
            im.save(Path(tmp) / f"{i}.png")
            if i == 1:
                im.save(ROOT / "Conveyor-Overview.png")
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-framerate",
                "1/15",
                "-i",
                str(Path(tmp) / "%d.png"),
                "-vf",
                "fps=24,format=yuv420p",
                "-t",
                "60",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-movflags",
                "+faststart",
                str(ROOT / "Conveyor-Walkthrough.mp4"),
            ],
            check=True,
        )
