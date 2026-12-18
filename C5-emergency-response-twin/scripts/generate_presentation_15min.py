#!/usr/bin/env python3
"""Generate the focused 15-minute Emergency Response Twin deck."""

from __future__ import annotations

import re
from pathlib import Path

import generate_presentation as gp

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "presentation" / "PRESENTATION_SCRIPT_15MIN.md"
OUT = ROOT / "presentation" / "Emergency_Response_Twin_15min.pptx"


def load_scripts() -> list[str]:
    content = SCRIPT.read_text(encoding="utf-8")
    chunks = re.findall(
        r"## Slide \d+ —[^\n]+\n\n(.*?)(?=\n---|\Z)",
        content,
        flags=re.DOTALL,
    )
    scripts = []
    for chunk in chunks:
        body = re.sub(r"\*\*([^*]+)\*\*", r"\1", chunk.strip())
        body = re.sub(r"`([^`]+)`", r"\1", body)
        scripts.append(body)
    if len(scripts) != 12:
        raise RuntimeError(f"Expected 12 scripts, found {len(scripts)}")
    return scripts


def build() -> None:
    gp.TOTAL = 12
    gp.SLIDE_SCRIPTS = load_scripts()
    assets = gp.make_assets()
    prs = gp.prs_new()

    gp.s01_title(prs, assets)
    gp.s02_problem(prs, assets, n=2)
    gp.s05_what_is_twin(prs, n=3)
    gp.s03_solution(prs, assets, n=4)
    gp.s04_arch(prs, assets, n=5)
    gp.s05_ecg(prs, assets, n=6)
    gp.s06_twin(prs, assets, n=7)
    gp.s07_hospital(prs, assets, n=8)
    gp.s_live_shots(prs, assets, n=9)
    gp.s09_workflow(prs, assets, n=10)
    gp.s10_results(prs, assets, n=11)
    gp.s14_close(prs, n=12)

    prs.save(OUT)
    print(f"Saved {OUT} ({len(prs.slides)} slides, timed notes included)")


if __name__ == "__main__":
    build()
