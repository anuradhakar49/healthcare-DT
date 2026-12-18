#!/usr/bin/env python3
"""Build the styled HTML and PDF technical report."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "report" / "REPORT.md"
HTML_OUT = ROOT / "report" / "REPORT.html"
PDF_OUT = ROOT / "report" / "Emergency_Response_Twin_Report.pdf"
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

CSS = """
@page { size: A4; margin: 16mm 16mm 18mm; }
* { box-sizing: border-box; }
html { background: #ffffff; }
body {
  font-family: "Aptos", "Helvetica Neue", Arial, sans-serif;
  color: #172033; max-width: 180mm; margin: 0 auto;
  line-height: 1.52; font-size: 10.5pt; background: #ffffff;
}
.cover {
  min-height: 255mm; padding: 42mm 12mm 20mm;
  background: linear-gradient(145deg, #060b12 0%, #101b29 70%, #173247 100%);
  color: #f1f5f9; position: relative; page-break-after: always;
}
.cover::before {
  content: ""; position: absolute; top: 0; left: 0;
  width: 7px; height: 100%; background: #3ee0c6;
}
.cover h1 {
  margin: 0 0 8mm; font-size: 34pt; line-height: 1.03;
  color: #f8fafc; border: 0; max-width: 145mm;
}
.cover h2 {
  margin: 0 0 22mm; padding: 0; border: 0;
  color: #8b9bb0; font-size: 17pt; font-weight: 500;
}
.cover p { max-width: 145mm; margin: 4mm 0; color: #cbd5e1; font-size: 11.5pt; }
.cover p strong { color: #3ee0c6; }
.cover a { color: #e8b84a; }
.cover hr { display: none; }
h2.major { break-before: page; }
h1 {
  color: #102a43; font-size: 26pt; border-bottom: 3px solid #ff4d6d;
  padding-bottom: 3mm;
}
h2 {
  color: #102a43; font-size: 17pt; margin: 9mm 0 4mm;
  border-bottom: 1px solid #d8e1eb; padding-bottom: 2mm;
  break-after: avoid;
}
h3 { color: #137f75; font-size: 13pt; margin: 7mm 0 2mm; break-after: avoid; }
p { margin: 0 0 3.2mm; orphans: 3; widows: 3; }
li { margin-bottom: 1.4mm; }
table {
  border-collapse: collapse; width: 100%; margin: 4mm 0 6mm;
  font-size: 9.2pt; break-inside: avoid;
}
th, td { border: 1px solid #cbd5e1; padding: 2.2mm 2.7mm; text-align: left; vertical-align: top; }
th { background: #102a43; color: white; }
tr:nth-child(even) { background: #f3f7fa; }
figure {
  margin: 5mm auto 7mm; padding: 3mm;
  border: 1px solid #dce5ed; border-radius: 3mm;
  background: #f8fafc; break-inside: avoid; page-break-inside: avoid;
}
figure img {
  display: block; width: 100%; max-height: 150mm;
  object-fit: contain; border-radius: 2mm;
}
figcaption {
  margin-top: 2.5mm; color: #526275; font-size: 8.8pt;
  font-weight: 600; text-align: center;
}
code { background: #eef2f6; padding: 0.3mm 1.2mm; border-radius: 1mm; font-size: 9pt; }
pre {
  background: #ffffff; color: #102a43; border-radius: 2mm;
  border: 1px solid #b8c8d8; border-left: 4px solid #3ee0c6;
  padding: 4mm; font-size: 8.5pt; line-height: 1.4; white-space: pre-wrap;
  break-inside: avoid;
}
a { color: #176b87; overflow-wrap: anywhere; }
hr { border: 0; border-top: 1px solid #dce5ed; margin: 7mm 0; }
"""


def build_html() -> str:
    body = markdown.markdown(
        SOURCE.read_text(encoding="utf-8"),
        extensions=["tables", "fenced_code"],
    )
    body = re.sub(
        r"(<h1>Emergency Response Twin</h1>.*?<hr />)",
        r'<section class="cover">\1</section>',
        body,
        count=1,
        flags=re.DOTALL,
    )
    body = re.sub(
        r'<p><img alt="([^"]*)" src="([^"]+)" /></p>',
        r'<figure><img src="\2" alt="\1"><figcaption>\1</figcaption></figure>',
        body,
    )
    body = re.sub(
        r"<h2>((?:\d+\.)|References)(.*?)</h2>",
        r'<h2 class="major">\1\2</h2>',
        body,
    )
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Emergency Response Twin — Technical Report</title>
<style>{CSS}</style></head><body>{body}</body></html>"""
    HTML_OUT.write_text(html, encoding="utf-8")
    return html


def build_pdf() -> None:
    if not CHROME.exists():
        raise RuntimeError(f"Google Chrome not found at {CHROME}")
    url = HTML_OUT.resolve().as_uri()
    subprocess.run(
        [
            str(CHROME), "--headless", "--disable-gpu",
            "--allow-file-access-from-files", "--no-pdf-header-footer",
            f"--print-to-pdf={PDF_OUT}", url,
        ],
        check=True,
    )


if __name__ == "__main__":
    build_html()
    build_pdf()
    print(f"Saved {HTML_OUT}")
    print(f"Saved {PDF_OUT}")
