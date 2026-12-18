#!/usr/bin/env python3
"""Extract Mermaid blocks from docs/WORKFLOW_MERMAID.md and render PNGs via mermaid-cli."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "WORKFLOW_MERMAID.md"
OUT_DIR = ROOT / "docs" / "diagrams"
MMD_DIR = OUT_DIR / "source"


def extract_diagrams(text: str) -> list[tuple[str, str]]:
    """Return (slug, mermaid_source) pairs from markdown."""
    pattern = re.compile(
        r"^##\s+\d+\.\s+(.+?)\s*\n\n```mermaid\n(.*?)```",
        re.MULTILINE | re.DOTALL,
    )
    diagrams: list[tuple[str, str]] = []
    for title, body in pattern.findall(text):
        slug = re.sub(r"[^\w]+", "_", title.lower()).strip("_")
        slug = re.sub(r"_+", "_", slug)[:60]
        diagrams.append((slug, body.strip()))
    return diagrams


def main() -> int:
    if not SOURCE.exists():
        print(f"Missing {SOURCE}", file=sys.stderr)
        return 1

    text = SOURCE.read_text(encoding="utf-8")
    diagrams = extract_diagrams(text)
    if not diagrams:
        print("No mermaid blocks found.", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MMD_DIR.mkdir(parents=True, exist_ok=True)

    config = OUT_DIR / "mermaid-config.json"
    config.write_text(
        """{
  "theme": "dark",
  "themeVariables": {
    "primaryColor": "#2a9d8f",
    "primaryTextColor": "#ffffff",
    "primaryBorderColor": "#1d3557",
    "lineColor": "#a8dadc",
    "secondaryColor": "#457b9d",
    "tertiaryColor": "#1d3557",
    "background": "#0d1b2a",
    "mainBkg": "#1b263b",
    "secondBkg": "#415a77",
    "fontFamily": "Inter, Segoe UI, Helvetica, Arial, sans-serif"
  },
  "flowchart": { "curve": "basis", "padding": 18 },
  "sequence": { "mirrorActors": false }
}
""",
        encoding="utf-8",
    )

    ok, fail = 0, 0
    for i, (slug, body) in enumerate(diagrams, start=1):
        mmd_path = MMD_DIR / f"{i:02d}_{slug}.mmd"
        png_path = OUT_DIR / f"{i:02d}_{slug}.png"
        mmd_path.write_text(body + "\n", encoding="utf-8")

        # Wider canvas for tall/complex diagrams
        width = "2400" if i in (3, 6, 9) else "1800"
        height = "1600" if i in (3, 6, 9) else "1200"

        cmd = [
            "npx",
            "--yes",
            "@mermaid-js/mermaid-cli",
            "-i",
            str(mmd_path),
            "-o",
            str(png_path),
            "-c",
            str(config),
            "-b",
            "transparent",
            "-w",
            width,
            "-H",
            height,
            "-s",
            "2",
        ]
        print(f"Rendering {png_path.name} ...")
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if result.returncode == 0 and png_path.exists():
            ok += 1
            print(f"  OK ({png_path.stat().st_size // 1024} KB)")
        else:
            fail += 1
            print(f"  FAILED: {result.stderr.strip() or result.stdout.strip()}", file=sys.stderr)

    print(f"\nDone: {ok} rendered, {fail} failed → {OUT_DIR}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
