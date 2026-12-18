# Documentation

## Architecture & workflow

| Document | Contents |
| --- | --- |
| [WORKFLOW_SCHEMA.md](WORKFLOW_SCHEMA.md) | Full end-to-end schema: phases, timing gates, module contracts, JSON tick structure |
| [WORKFLOW_MERMAID.md](WORKFLOW_MERMAID.md) | Copy-paste Mermaid blocks with embedded PNG previews |

## Rendered diagrams

All diagrams are in [`diagrams/`](diagrams/) as high-resolution PNGs (dark med-tech theme).

| # | Diagram |
| --- | --- |
| 01 | System architecture (Modules A–E) |
| 02 | Phase state machine (STEMI timeline) |
| 03 | TwinLoop tick pipeline (125 ms) |
| 04 | Module A — ECG intelligence |
| 05 | Module B — 15-minute forecast |
| 06 | Module C — Hospital react() decision tree |
| 07 | Standard vs twin D2B timeline |
| 08 | Module D — UI rendering from Tick |
| 09 | End-to-end sequence (STEMI) |
| 10 | Bidirectional twin loop summary |

Regenerate:

```bash
python3 scripts/render_mermaid_diagrams.py
```
