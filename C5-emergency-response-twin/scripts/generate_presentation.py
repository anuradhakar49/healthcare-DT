#!/usr/bin/env python3
"""Generate a polished, grid-aligned Emergency Response Twin presentation."""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "presentation" / "assets"
OUT = ROOT / "presentation" / "Emergency_Response_Twin.pptx"
SCRIPT_MD = ROOT / "presentation" / "PRESENTATION_SCRIPT.md"

SLIDE_SCRIPTS: list[str] = []

# ── Colors ────────────────────────────────────────────────────────────────
NAVY = RGBColor(0x1D, 0x35, 0x57)
INK = RGBColor(0x2B, 0x2D, 0x42)
SLATE = RGBColor(0x6C, 0x75, 0x7D)
MIST = RGBColor(0xF1, 0xF3, 0xF5)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CORAL = RGBColor(0xFF, 0x4D, 0x6D)
TEAL = RGBColor(0x3E, 0xE0, 0xC6)
SKY = RGBColor(0x58, 0xA6, 0xFF)
GOLD = RGBColor(0xE8, 0xB8, 0x4A)
SOFT_BLUE = RGBColor(0xE8, 0xF1, 0xF8)
CYAN = RGBColor(0x3E, 0xE0, 0xC6)
BG = RGBColor(0x06, 0x0B, 0x12)
PANEL = RGBColor(0x0E, 0x16, 0x21)
PANEL_2 = RGBColor(0x13, 0x1E, 0x2B)
TEXT = RGBColor(0xF1, 0xF5, 0xF9)
MUTED = RGBColor(0x8B, 0x9B, 0xB0)
GRID = RGBColor(0x20, 0x31, 0x43)

C = dict(
    navy="#1B3147", coral="#FF4D6D", teal="#3EE0C6", sky="#58A6FF",
    gold="#E8B84A", mist="#131E2B", ink="#F1F5F9", slate="#8B9BB0",
    text="#F1F5F9", muted="#8B9BB0", bg="#060B12", panel="#0E1621",
    cyan="#3EE0C6", red="#FF4D6D", amber="#E8B84A",
)

# ── Slide grid (13.333 × 7.5 in) ─────────────────────────────────────────
SW, SH = 13.333, 7.5
ML, MR, MT = 0.75, 0.75, 0.55
CW = SW - ML - MR          # 11.833 content width
GAP = 0.28
COL3 = (CW - 2 * GAP) / 3  # 3 equal columns
COL2 = (CW - GAP) / 2
HDR_Y, SUB_Y, BODY_Y = 1.02, 1.68, 2.28
FOOT_Y = 7.08

W, H = Inches(SW), Inches(SH)
TOTAL = 22  # updated in build()


# ── Layout helpers ────────────────────────────────────────────────────────

def i(x: float) -> Inches:
    return Inches(x)


def col_x(n: int, cols: int = 3) -> float:
    w = (CW - (cols - 1) * GAP) / cols if cols > 1 else CW
    return ML + n * (w + GAP)


def col_w(cols: int = 3) -> float:
    return (CW - (cols - 1) * GAP) / cols if cols > 1 else CW


# ── Asset generation ──────────────────────────────────────────────────────

def _ecg_signal(st_mm: float = 0, n: int = 1800, fs: int = 360) -> np.ndarray:
    t = np.arange(n) / fs
    sig = np.zeros(n)
    rr = 0.85
    beat_t = 0.3
    while beat_t < t[-1]:
        for qrs_t in [beat_t]:
            p_t = qrs_t - 0.16
            st = qrs_t + 0.08
            t_t = qrs_t + 0.24
            for mu, sig_w, amp in [(p_t, 0.025, 0.12), (qrs_t, 0.022, 1.0), (t_t, 0.055, -0.22)]:
                mask = (t >= mu - 0.08) & (t <= mu + 0.08)
                sig[mask] += amp * np.exp(-0.5 * ((t[mask] - mu) / sig_w) ** 2)
            if st_mm > 0:
                j = qrs_t + 0.05
                st_mask = (t >= j) & (t <= t_t - 0.04)
                sig[st_mask] += st_mm * 0.08 * np.clip((t[st_mask] - j) / 0.03, 0, 1)
        beat_t += rr + np.random.uniform(-0.04, 0.04)
    return sig / (np.max(np.abs(sig)) + 1e-6)


def save_plt(fig, name: str, w_in: float, h_in: float, dpi: int = 180) -> Path:
    ASSETS.mkdir(parents=True, exist_ok=True)
    fig.set_size_inches(w_in, h_in)
    fig.patch.set_facecolor(C["bg"])
    for ax in fig.axes:
        ax.set_facecolor(C["bg"])
        ax.tick_params(colors=C["muted"])
        ax.xaxis.label.set_color(C["muted"])
        ax.yaxis.label.set_color(C["muted"])
        for spine in ax.spines.values():
            spine.set_color("#203143")
    path = ASSETS / name
    fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.06, facecolor=C["bg"], edgecolor="none")
    plt.close(fig)
    return path


def make_ecg_image(name: str, st_mm: float, label: str, color: str) -> Path:
    fig, ax = plt.subplots()
    sig = _ecg_signal(st_mm)
    t = np.arange(len(sig)) / 360
    ax.plot(t, sig, color=color, lw=1.6)
    ax.fill_between(t, sig, alpha=0.12, color=color)
    ax.set_xlim(0, t[-1])
    ax.set_ylim(-0.5, 1.5)
    ax.axis("off")
    ax.set_facecolor("#0b1017")
    fig.patch.set_facecolor("#0b1017")
    ax.text(0.02, 0.92, label, transform=ax.transAxes, color="white", fontsize=11, fontweight="bold")
    ax.text(0.98, 0.92, "Lead II · 360 Hz", transform=ax.transAxes, color="#8b9bb0", fontsize=9, ha="right")
    return save_plt(fig, name, 6.5, 1.6)


def make_hero() -> Path:
    fig, ax = plt.subplots()
    grad = np.linspace(0, 1, 512).reshape(-1, 1)
    cmap = plt.cm.colors.LinearSegmentedColormap.from_list("h", ["#0a1628", "#1D3557", "#264773", "#457B9D"])
    ax.imshow(grad, aspect="auto", cmap=cmap, extent=[0, 1, 0, 1], origin="lower")
    t = np.linspace(0, 14, 1200)
    y = 0.08 + 0.02 * np.sin(2 * np.pi * 0.7 * t)
    for b in np.arange(0.8, 14, 1.0):
        m = (t > b - 0.04) & (t < b + 0.22)
        y[m] += 0.18 * np.exp(-((t[m] - b) ** 2) / 0.003)
    ax.plot(t / 14, y, color="#E63946", alpha=0.55, lw=2.8)
    ax.plot(t / 14, y - 0.04, color="#3ee0c6", alpha=0.25, lw=1.2)
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    return save_plt(fig, "hero_bg.png", SW, SH, dpi=150)


def make_ui_dashboard() -> Path:
    """Mock command-center screenshot matching app dark theme."""
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), C["bg"])
    d = ImageDraw.Draw(img)

    def rect(x0, y0, x1, y1, fill, outline=None):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=outline or fill)

    rect(0, 0, w, 52, C["panel"])
    d.text((20, 16), "EMERGENCY RESPONSE TWIN", fill=C["cyan"])
    d.text((280, 18), "07:42", fill="white")
    d.text((360, 20), "ECG STREAMING", fill=C["amber"])
    rect(280, 38, 680, 41, "#243044")
    rect(280, 38, 280 + int(400 * 0.35), 41, C["cyan"])

    # Split scenes
    rect(16, 60, 620, 420, C["panel"])
    rect(644, 60, 1264, 420, C["panel"])
    d.text((30, 72), "AMBULANCE TWIN", fill=C["cyan"])
    d.text((660, 72), "HOSPITAL COMMAND", fill=C["cyan"])

    # Ambulance: heart glow
    cx, cy = 310, 250
    for r, a in [(90, 30), (70, 60), (50, 100)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 77, 109, a) if a > 50 else C["panel"])
    d.polygon([(cx, cy - 55), (cx + 48, cy - 10), (cx + 38, cy + 45), (cx, cy + 28), (cx - 38, cy + 45), (cx - 48, cy - 10)], fill=C["red"])
    d.text((240, 360), "STEMI · HR 112 · Risk 0.78", fill=C["amber"])

    # ECG strip bottom of ambulance panel
    rect(30, 380, 600, 410, "#0b1017")
    sig = _ecg_signal(2.5)
    pts = [(30 + i * 570 / len(sig), 405 - v * 18) for i, v in enumerate(sig[::4])]
    d.line(pts, fill=C["cyan"], width=2)

    # Hospital beds
    for i in range(6):
        bx = 670 + (i % 3) * 190
        by = 110 + (i // 3) * 130
        col = C["teal"] if i == 2 else "#243044"
        rect(bx, by, bx + 160, by + 90, col)
        d.text((bx + 12, by + 10), f"ICU-{i+1:02d}", fill="white")
        d.text((bx + 12, by + 38), "RESERVED" if i == 2 else "occupied" if i < 4 else "free", fill=C["amber"] if i == 2 else "#8b9bb0")

    d.text((660, 360), "→ Riverside Institute · ETA 18 min", fill=C["amber"])
    rect(660, 382, 900, 400, C["teal"])
    d.text((670, 386), "CATH LAB HELD", fill="white")

    # Bottom panels
    rect(16, 440, 420, 700, C["panel"])
    rect(436, 440, 840, 700, C["panel"])
    rect(856, 440, 1264, 700, C["panel"])
    d.text((30, 452), "VITALS", fill=C["cyan"])
    for i, (k, v) in enumerate([("HR", "112"), ("SpO₂", "94%"), ("BP", "98/62"), ("ST", "2.8 mm")]):
        d.text((30, 490 + i * 42), f"{k}  {v}", fill="white")
    d.text((450, 452), "D2B COMPARISON", fill=C["cyan"])
    rect(450, 500, 620, 530, "#243044")
    rect(450, 500, 520, 530, C["teal"])
    d.text((450, 545), "Standard 89 min", fill="#8b9bb0")
    d.text((450, 575), "Twin 32 min", fill=C["teal"])
    d.text((450, 620), "57 min saved", fill=C["red"])
    d.text((870, 452), "HOSPITALS", fill=C["cyan"])
    d.text((870, 490), "St. Mary's — cath BUSY", fill=C["red"])
    d.text((870, 520), "Riverside — accepting PCI", fill=C["teal"])

    path = ASSETS / "ui_dashboard.png"
    ASSETS.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=95)
    return path


def _grad_fill(img: Image.Image, top: tuple, bottom: tuple):
    d = ImageDraw.Draw(img)
    w, h = img.size
    for y in range(h):
        t = y / max(h - 1, 1)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=col)


def make_photo_collage(name: str, kind: str) -> Path:
    """Rich illustrated photo-style panels."""
    w, h = 1200, 750
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)

    if kind == "ambulance":
        _grad_fill(img, (15, 35, 75), (45, 85, 130))
        d.rectangle([0, h - 180, w, h], fill=(35, 45, 55))
        d.rectangle([90, 280, 920, 560], fill="#d62828", outline="white", width=4)
        d.rectangle([140, 220, 860, 340], fill="#f8f9fa", outline="#dee2e6", width=2)
        d.rectangle([720, 245, 820, 330], fill="#3ee0c6")
        d.text((170, 248), "EMS UNIT 7  ·  PRE-HOSPITAL", fill=C["navy"])
        d.ellipse([360, 520, 470, 630], fill="#212529", outline="#495057", width=3)
        d.ellipse([560, 520, 670, 630], fill="#212529", outline="#495057", width=3)
        d.line([(960, 420), (1100, 360), (1150, 390)], fill="#ffd166", width=8)
        d.text((60, 55), "Pre-hospital phase", fill="white")
        d.text((60, 95), "ECG streaming en route to hospital", fill="#3ee0c6")
        d.rectangle([60, 620, 420, 700], outline="#3ee0c6", width=2)
        d.text((80, 645), "Lead II live  ·  360 Hz", fill="white")
    elif kind == "hospital":
        _grad_fill(img, (245, 248, 252), (210, 220, 230))
        for i in range(6):
            bx = 80 + i * 185
            d.rectangle([bx, 130, bx + 150, 520], fill="#e9ecef", outline="#adb5bd", width=2)
            d.rectangle([bx + 15, 330, bx + 135, 500], fill="white", outline=C["teal"] if i == 2 else "#ced4da", width=3)
            if i == 2:
                d.rectangle([bx + 15, 330, bx + 135, 370], fill=C["teal"])
                d.text((bx + 28, 342), "HELD", fill="white")
        d.rectangle([0, 580, w, h], fill=C["navy"])
        d.text((60, 620), "ICU Ward  ·  Cath Lab Level 2  ·  Riverside Institute", fill="white")
        d.text((60, 665), "Bed pre-allocated before ambulance arrival", fill="#a8dadc")
    elif kind == "team":
        _grad_fill(img, (230, 240, 255), (200, 215, 235))
        d.ellipse([380, 90, 820, 480], fill="#cfe2ff", outline=C["sky"], width=5)
        d.rectangle([250, 430, 950, 620], fill="white", outline="#ced4da", width=2)
        d.text((290, 470), "Interventional cardiology team paged", fill=C["navy"])
        d.text((290, 520), "Cath lab ready  ·  Door-to-balloon target: 32 min", fill=C["teal"])
        d.rectangle([250, 650, 520, 710], fill=C["coral"])
        d.text((280, 668), "PCI PATHWAY ACTIVE", fill="white")
    else:  # heart
        _grad_fill(img, (25, 20, 35), (60, 25, 40))
        cx, cy = w // 2, h // 2 - 20
        for r in (220, 170, 120):
            col = (180, 30 + (220 - r) // 4, 50 + (220 - r) // 3)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
        d.polygon([(cx, cy - 150), (cx + 125, cy - 30), (cx + 95, cy + 110),
                   (cx, cy + 70), (cx - 95, cy + 110), (cx - 125, cy - 30)], fill="#ff4d6d")
        d.text((420, 620), "Digital cardiac twin  ·  live BPM & risk", fill="white")

    img = img.filter(ImageFilter.GaussianBlur(radius=0.3))
    path = ASSETS / name
    img.save(path, quality=95)
    return path


def make_d2b_chart() -> Path:
    fig, ax = plt.subplots()
    labels = ["Door-to-balloon", "FMC-to-balloon"]
    std, twin = [89, 110], [32, 53]
    x = np.arange(2)
    w = 0.34
    ax.bar(x - w / 2, std, w, label="Standard", color="#CBD5E1", edgecolor="white", lw=2)
    ax.bar(x + w / 2, twin, w, label="Twin protocol", color=C["teal"], edgecolor="white", lw=2)
    for xi, v in zip(x - w / 2, std):
        ax.text(xi, v + 2, f"{v}", ha="center", fontweight="bold", fontsize=13, color=C["ink"])
    for xi, v in zip(x + w / 2, twin):
        ax.text(xi, v + 2, f"{v}", ha="center", fontweight="bold", fontsize=13, color=C["teal"])
    ax.set_xticks(x, labels, fontsize=12)
    ax.set_ylabel("Minutes", fontsize=11)
    ax.set_ylim(0, 125)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=11, labelcolor=C["muted"])
    ax.set_title("TIME TO REPERFUSION", fontsize=14, fontweight="bold", color=C["text"], pad=10)
    return save_plt(fig, "d2b_chart.png", 5.4, 3.2)


def make_metrics_panel() -> Path:
    fig, ax = plt.subplots()
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    metrics = [("57 min", "saved"), ("51.8%", "reduction"), ("100%", "ECG accuracy"), ("66.5%", "diversion")]
    colors = [C["coral"], C["teal"], C["sky"], C["navy"]]
    for i, ((val, lab), col) in enumerate(zip(metrics, colors)):
        r, c = divmod(i, 2)
        x, y = 0.26 + c * 0.48, 0.72 - r * 0.48
        rect = mpatches.FancyBboxPatch((x - 0.2, y - 0.28), 0.4, 0.36, boxstyle="round,pad=0.02,rounding_size=0.04",
                                       facecolor=C["mist"], edgecolor=col, linewidth=2)
        ax.add_patch(rect)
        ax.text(x, y + 0.04, val, ha="center", fontsize=22, fontweight="bold", color=col)
        ax.text(x, y - 0.12, lab, ha="center", fontsize=10, color=C["slate"])
    ax.text(0.5, 0.95, "IMPACT SUMMARY", ha="center", fontsize=14, fontweight="bold", color=C["text"])
    return save_plt(fig, "metrics.png", 5.4, 3.2)


def make_risk_chart() -> Path:
    fig, ax = plt.subplots()
    mins = np.arange(0, 16)
    risk = 1 - np.exp(-0.11 * mins ** 1.35)
    ax.fill_between(mins, risk, alpha=0.2, color=C["coral"])
    ax.plot(mins, risk, color=C["coral"], lw=3)
    ax.axhline(0.7, color=C["gold"], ls="--", lw=1.5)
    ax.set_xlabel("Minutes ahead", fontsize=11)
    ax.set_ylabel("Risk score", fontsize=11)
    ax.set_title("15-MIN DETERIORATION FORECAST", fontsize=13, fontweight="bold", color=C["text"])
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, 15)
    ax.set_ylim(0, 1.05)
    return save_plt(fig, "risk_curve.png", 5.4, 2.8)


def make_architecture() -> Path:
    fig, ax = plt.subplots()
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 3.2)
    ax.axis("off")
    mods = [
        (0.3, "Ambulance\nECG", C["coral"]),
        (2.3, "Module A\nECG AI", C["sky"]),
        (4.3, "Module B\nPatient Twin", C["teal"]),
        (6.3, "Module C\nHospital", C["navy"]),
        (8.3, "Module D\nMetaverse", C["gold"]),
        (10.3, "Browser\nUI", C["cyan"]),
    ]
    for x, txt, col in mods:
        ax.add_patch(mpatches.FancyBboxPatch((x, 1.3), 1.6, 1.0, boxstyle="round,pad=0.06,rounding_size=0.1",
                                             facecolor=col, edgecolor="white", lw=2))
        ax.text(x + 0.8, 1.8, txt, ha="center", va="center", fontsize=9.5, fontweight="bold", color="white")
    for x in [2.0, 4.0, 6.0, 8.0, 10.0]:
        ax.annotate("", xy=(x + 0.22, 1.8), xytext=(x + 0.05, 1.8), arrowprops=dict(arrowstyle="-|>", color=C["ink"], lw=2))
    ax.add_patch(mpatches.FancyBboxPatch((0.3, 0.2), 11.2, 0.7, boxstyle="round,pad=0.04,rounding_size=0.06",
                                         facecolor=C["mist"], edgecolor=C["sky"], lw=1.5))
    ax.text(6.0, 0.55, "Module E — FastAPI WebSocket @ 8 Hz  ·  bidirectional patient ↔ hospital loop",
            ha="center", va="center", fontsize=10, fontweight="bold", color=C["text"])
    return save_plt(fig, "architecture.png", CW, 2.4)


def make_timeline() -> Path:
    fig, ax = plt.subplots()
    ax.set_xlim(0, 11.5)
    ax.set_ylim(0, 2.0)
    ax.axis("off")
    phases = ["Collapse", "Dispatch", "Scene", "ECG", "Twin", "Predict", "Hospital", "Route", "Arrival", "PCI"]
    hi = {4, 5, 6, 9}
    for i, p in enumerate(phases):
        col = C["coral"] if i in hi else C["sky"]
        cx = 0.55 + i * 1.05
        ax.add_patch(mpatches.Circle((cx, 1.15), 0.26, facecolor=col, edgecolor="white", lw=2))
        ax.text(cx, 1.15, str(i + 1), ha="center", va="center", fontsize=8.5, fontweight="bold", color="white")
        ax.text(cx, 0.55, p, ha="center", fontsize=8, color=C["ink"])
        if i < len(phases) - 1:
            ax.plot([cx + 0.28, cx + 0.77], [1.15, 1.15], color="#CBD5E1", lw=2)
    return save_plt(fig, "timeline.png", CW, 1.55)


SHOTS = ASSETS / "screenshots"


def shot_crop(src: Path, name: str, aspect: float, anchor: str = "top") -> Path:
    """Crop a screenshot to the target aspect ratio so it is never stretched."""
    img = Image.open(src)
    w, h = img.size
    target_h = int(w / aspect)
    if target_h <= h:
        top = 0 if anchor == "top" else (h - target_h) // 2
        img = img.crop((0, top, w, top + target_h))
    else:
        target_w = int(h * aspect)
        left = (w - target_w) // 2
        img = img.crop((left, 0, left + target_w, h))
    out = ASSETS / name
    img.save(out)
    return out


def make_assets() -> dict[str, Path]:
    np.random.seed(42)
    shots = {
        "shot_dash": SHOTS / "app_dashboard.png",
        "shot_impact": SHOTS / "app_impact.png",
        "shot_hospital": SHOTS / "app_hospital.png",
        "shot_reperfusion": SHOTS / "app_reperfusion.png",
    }
    missing = [k for k, v in shots.items() if not v.exists()]
    if missing:
        raise RuntimeError(f"Missing real app screenshots: {missing} — capture them first")
    crops = {
        "shot_dash_card": shot_crop(shots["shot_dash"], "crop_dash_card.png", 2.34),
        "shot_dash_grid": shot_crop(shots["shot_dash"], "crop_dash_grid.png", 2.96),
        "shot_hospital_grid": shot_crop(shots["shot_hospital"], "crop_hospital_grid.png", 2.96),
        "shot_reperfusion_grid": shot_crop(shots["shot_reperfusion"], "crop_reperfusion_grid.png", 2.96),
        "shot_impact_grid": shot_crop(shots["shot_impact"], "crop_impact_grid.png", 2.96, anchor="center"),
        "shot_dash_demo": shot_crop(shots["shot_dash"], "crop_dash_demo.png", 1.94),
        "shot_impact_demo": shot_crop(shots["shot_impact"], "crop_impact_demo.png", 1.94, anchor="center"),
    }
    return {
        **shots,
        **crops,
        "hero": make_hero(),
        "dashboard": make_ui_dashboard(),
        "ecg_stemi": make_ecg_image("ecg_stemi.png", 2.5, "STEMI — ST elevation", C["red"]),
        "ecg_nsr": make_ecg_image("ecg_nsr.png", 0, "Normal sinus rhythm", C["cyan"]),
        "photo_ambulance": make_photo_collage("photo_ambulance.png", "ambulance"),
        "photo_hospital": make_photo_collage("photo_hospital.png", "hospital"),
        "photo_team": make_photo_collage("photo_team.png", "team"),
        "photo_heart": make_photo_collage("photo_heart.png", "heart"),
        "d2b": make_d2b_chart(),
        "metrics": make_metrics_panel(),
        "risk": make_risk_chart(),
        "arch": make_architecture(),
        "timeline": make_timeline(),
    }


# ── PPTX primitives ───────────────────────────────────────────────────────

def prs_new() -> Presentation:
    p = Presentation()
    p.slide_width = W
    p.slide_height = H
    return p


def slide_blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def set_bg(slide, color=BG):
    if color in (WHITE, MIST, NAVY, CORAL):
        color = BG
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def shape(slide, l, t, w, h, fill, rounded=True, line=None, lw=1):
    if fill == WHITE:
        fill = PANEL
    elif fill in (MIST, SOFT_BLUE):
        fill = PANEL_2
    if line in (RGBColor(0xE2, 0xE8, 0xF0), MIST):
        line = GRID
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(kind, i(l), i(t), i(w), i(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    else:
        s.line.fill.background()
    return s


def text(slide, l, t, w, h, content, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    if color in (INK, NAVY):
        color = TEXT
    elif color == SLATE:
        color = MUTED
    tb = slide.shapes.add_textbox(i(l), i(t), i(w), i(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.text = content
    p.font.size = Pt(size)
    p.font.color.rgb = color
    p.font.bold = bold
    p.font.name = "Aptos"
    p.alignment = align
    return tb


def bullet_list(slide, l, t, w, h, items, size=15, color=INK, gap=6):
    if color in (INK, NAVY):
        color = TEXT
    elif color == SLATE:
        color = MUTED
    tb = slide.shapes.add_textbox(i(l), i(t), i(w), i(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for n, item in enumerate(items):
        p = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
        p.text = f"•  {item}"
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.font.name = "Aptos"
        p.space_after = Pt(gap)
    return tb


def picture(slide, path: Path, l, t, w, h):
    slide.shapes.add_picture(str(path), i(l), i(t), i(w), i(h))


def slide_chrome(slide, tag: str, title: str, subtitle: str | None = None):
    set_bg(slide, BG)
    shape(slide, ML, MT + 0.02, 0.08, 0.32, TEAL, rounded=False)
    text(slide, ML + 0.18, MT, 2.8, 0.28, tag.upper(), size=10, color=TEAL, bold=True)
    text(slide, SW - MR - 2.5, MT, 2.5, 0.28, "EMERGENCY RESPONSE TWIN", size=8, color=MUTED, bold=True, align=PP_ALIGN.RIGHT)
    text(slide, ML, HDR_Y, CW, 0.62, title, size=29, color=TEXT, bold=True)
    if subtitle:
        text(slide, ML, SUB_Y, CW, 0.42, subtitle, size=13, color=MUTED)
    shape(slide, ML, FOOT_Y - 0.02, CW, 0.012, GRID, rounded=False)


def footer(slide, n: int, total: int | None = None):
    t = total or TOTAL
    text(slide, ML, FOOT_Y, 2.5, 0.25, "DIGITAL HEALTH · 2026", size=8, color=MUTED)
    text(slide, SW - MR - 0.7, FOOT_Y, 0.7, 0.25, f"{n:02d} / {t:02d}", size=9, color=TEAL, bold=True, align=PP_ALIGN.RIGHT)


def load_slide_scripts(path: Path = SCRIPT_MD) -> list[str]:
    """Parse PRESENTATION_SCRIPT.md into one script string per slide."""
    import re

    text = path.read_text(encoding="utf-8")
    chunks = re.findall(
        r"## Slide \d+ —[^\n]+\n\n(.*?)(?=\n---|\Z)",
        text,
        flags=re.DOTALL,
    )
    scripts: list[str] = []
    for chunk in chunks[:22]:
        body = chunk.strip()
        body = re.sub(r"\*\*([^*]+)\*\*", r"\1", body)
        body = re.sub(r"\*([^*]+)\*", r"\1", body)
        body = re.sub(r"`([^`]+)`", r"\1", body)
        scripts.append(body)
    if len(scripts) != 22:
        raise RuntimeError(f"Expected 22 slide scripts, found {len(scripts)} in {path}")
    return scripts


def notes(slide, content: str):
    """Speaker notes — View → Notes in PowerPoint, or Presenter View."""
    ns = slide.notes_slide
    tf = ns.notes_text_frame
    tf.clear()
    tf.text = content


def sn(slide, n: int):
    """Attach full read-aloud script from PRESENTATION_SCRIPT.md."""
    notes(slide, SLIDE_SCRIPTS[n - 1])


def two_col(slide, left_items, right_items, y=BODY_Y, h=4.5, size=13):
    cw2 = col_w(2)
    shape(slide, ML, y, cw2, h, MIST)
    shape(slide, col_x(1, 2), y, cw2, h, WHITE, line=RGBColor(0xE2, 0xE8, 0xF0), lw=1)
    bullet_list(slide, ML + 0.2, y + 0.15, cw2 - 0.35, h - 0.3, left_items, size=size)
    bullet_list(slide, col_x(1, 2) + 0.2, y + 0.15, cw2 - 0.35, h - 0.3, right_items, size=size)


def col_header(slide, x, y, w, label, color=NAVY):
    text(slide, x, y, w, 0.28, label, size=11, color=color, bold=True)


# ── Slides ────────────────────────────────────────────────────────────────

def s01_title(prs, a):
    s = slide_blank(prs)
    set_bg(s, BG)
    shape(s, 0, 0, 0.14, SH, TEAL, rounded=False)
    text(s, ML, 0.62, 3.5, 0.28, "PRE-HOSPITAL CARDIAC DIGITAL TWIN", size=10, color=TEAL, bold=True)
    text(s, ML, 1.42, 5.3, 1.55, "Emergency\nResponse Twin", size=40, color=TEXT, bold=True)
    text(s, ML, 3.15, 5.0, 0.9, "The hospital starts preparing\nbefore the patient arrives.", size=20, color=MUTED)
    shape(s, ML, 4.45, 4.8, 0.03, GRID, rounded=False)
    text(s, ML, 4.72, 4.9, 0.75, "LIVE ECG  →  AI FORECAST  →  RESOURCE ACTION", size=11, color=GOLD, bold=True)
    text(s, ML, 5.92, 5.2, 0.3, "LIKHITA YERRA  ·  REMI UTTEJITHA ALLAM", size=10, color=TEAL, bold=True)
    text(s, ML, 6.35, 4.8, 0.28, "DIGITAL HEALTH STUDIO  ·  AUGUST 2026", size=9, color=MUTED)
    shape(s, 6.35, 0.62, 6.25, 5.92, PANEL, line=GRID, lw=1)
    picture(s, a["shot_dash"], 6.47, 0.74, 6.01, 3.62)
    picture(s, a["shot_impact_grid"], 6.47, 4.5, 6.01, 2.03)
    shape(s, 6.62, 4.22, 2.2, 0.44, CORAL)
    text(s, 6.74, 4.29, 2.0, 0.28, "57 MINUTES SAVED", size=11, color=WHITE, bold=True)
    sn(s, 1)


def s02_agenda(prs, n=2):
    s = slide_blank(prs)
    slide_chrome(s, "Overview", "One patient. Two twins. One faster pathway.")
    items = [
        ("01", "WHY", "The clinical delay"),
        ("02", "WHAT", "The twin concept"),
        ("03", "HOW", "Modules A–E"),
        ("04", "LIVE", "The running system"),
        ("05", "IMPACT", "89 → 32 minutes"),
        ("06", "NEXT", "Validation roadmap"),
    ]
    cw3 = col_w(3)
    for idx, (num, label, desc) in enumerate(items):
        r, c = divmod(idx, 3)
        x = col_x(c, 3)
        y = BODY_Y + r * 1.72
        shape(s, x, y, cw3, 1.42, PANEL, line=GRID)
        text(s, x + 0.18, y + 0.17, 0.55, 0.35, num, size=18, color=TEAL, bold=True)
        text(s, x + 0.82, y + 0.18, cw3 - 1.0, 0.3, label, size=11, color=GOLD, bold=True)
        text(s, x + 0.82, y + 0.55, cw3 - 1.0, 0.55, desc, size=15, color=TEXT, bold=True)
    text(s, ML, 6.27, CW, 0.38, "A complete collapse-to-PCI simulation in approximately three minutes.", size=13, color=MUTED, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def s03_clinical(prs, a, n=3):
    s = slide_blank(prs)
    set_bg(s, MIST)
    slide_chrome(s, "Clinical context", "Key medical terms — know these before presenting")
    cw2 = col_w(2)
    shape(s, ML, BODY_Y, cw2, 4.45, WHITE)
    bullet_list(s, ML + 0.2, BODY_Y + 0.15, cw2 - 0.35, 4.1, [
        "STEMI = heart attack with ST elevation on ECG — blocked artery, needs urgent PCI",
        "ECG = electrical trace of heart; paramedics attach monitor in ambulance",
        "PCI / Cath lab = catheter procedure to open blocked artery ('balloon')",
        "Door-to-balloon (D2B) = minutes from hospital arrival to balloon — target < 90 min",
        "FMC-to-balloon = minutes from first paramedic contact to balloon — full chain",
    ], size=13)
    x2 = col_x(1, 2)
    shape(s, x2, BODY_Y, cw2, 4.45, WHITE, line=CORAL, lw=2)
    picture(s, a["photo_heart"], x2 + 0.12, BODY_Y + 0.12, cw2 - 0.24, 1.6)
    bullet_list(s, x2 + 0.2, BODY_Y + 1.9, cw2 - 0.4, 2.4, [
        "Heart muscle dies every minute artery stays blocked",
        "Today: hospital only starts preparing after patient arrives",
        "Our system: hospital prepares during ambulance ride",
        "Goal: overlap transport with hospital prep → shorter D2B",
    ], size=13)
    footer(s, n)
    sn(s, n)


def s02_problem(prs, a, n=4):
    s = slide_blank(prs)
    set_bg(s, MIST)
    slide_chrome(s, "Problem", "Today's workflow is serial — not parallel",
                 "Ambulance, ED, and cath lab operate as separate silos")
    cw3 = col_w(3)
    shape(s, ML, BODY_Y, cw3, 4.35, WHITE, line=RGBColor(0xE2, 0xE8, 0xF0), lw=1)
    text(s, ML + 0.2, BODY_Y + 0.15, cw3 - 0.4, 0.35, "Standard protocol — 89 min D2B", size=12, color=SLATE, bold=True)
    bullet_list(s, ML + 0.2, BODY_Y + 0.55, cw3 - 0.4, 3.5, [
        "1. Ambulance monitors alone",
        "2. Arrival → ED triage",
        "3. Repeat ECG at hospital",
        "4. Call cardiology team",
        "5. Find cath lab + ICU bed",
        "6. Balloon inflation",
    ], size=12)
    x2 = col_x(1, 3)
    bullet_list(s, x2, BODY_Y, cw3, 4.35, [
        "Ambulance has ECG — hospital can't see it live",
        "Nearest PCI may have busy cath lab",
        "Diversion happens late, after arrival",
        "No prediction of deterioration en route",
        "No shared visual picture for staff",
    ], size=14)
    x3 = col_x(2, 3)
    shape(s, x3, BODY_Y, cw3, 4.35, WHITE, line=RGBColor(0xE2, 0xE8, 0xF0), lw=1)
    picture(s, a["photo_ambulance"], x3 + 0.1, BODY_Y + 0.1, cw3 - 0.2, 4.15)
    footer(s, n)
    sn(s, n)


def s05_what_is_twin(prs, n=5):
    s = slide_blank(prs)
    slide_chrome(s, "Concept", "What is a digital twin?")
    two_col(s,
            ["Patient digital twin",
             "Software copy of ONE patient from live ECG + vitals",
             "Updates: heart rate, BP, ST elevation, SpO₂",
             "Predicts next 15 minutes — VF risk? BP crash?",
             "Like a virtual patient running ahead of real time"],
            ["Hospital digital twin",
             "Software copy of hospital RESOURCES",
             "Tracks ICU beds, cath labs, cardiologists on call",
             "Decides: accept, reserve bed, hold lab, or divert",
             "Like a live capacity dashboard for the whole network"],
            size=13)
    text(s, ML, 6.75, CW, 0.35, "Metaverse = 3D browser view of BOTH twins so paramedics and hospital share one picture", size=12, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def s03_solution(prs, a, n=6):
    s = slide_blank(prs)
    slide_chrome(s, "Solution", "Emergency Response Twin — what we built")
    cw3 = col_w(3)
    cards = [
        (a["photo_heart"], "Module B: Patient twin", "ECG → classify rhythm → forecast 15-min risk trajectory", TEAL),
        (a["photo_hospital"], "Module C: Hospital twin", "Reserve ICU, hold cath lab, page cardiologist, divert if full", SKY),
        (a["shot_dash_card"], "Module D: Metaverse UI", "3D ambulance heart + hospital bed board in one browser tab", CORAL),
    ]
    for idx, (pic, title, desc, col) in enumerate(cards):
        x = col_x(idx, 3)
        shape(s, x, BODY_Y, cw3, 3.2, WHITE, line=col, lw=2)
        picture(s, pic, x + 0.12, BODY_Y + 0.12, cw3 - 0.24, 1.55)
        text(s, x + 0.18, BODY_Y + 1.78, cw3 - 0.36, 0.38, title, size=15, color=NAVY, bold=True)
        text(s, x + 0.18, BODY_Y + 2.22, cw3 - 0.36, 0.85, desc, size=12, color=SLATE)
    shape(s, ML, BODY_Y + 3.35, CW, 1.45, SOFT_BLUE)
    bullet_list(s, ML + 0.25, BODY_Y + 3.5, CW - 0.5, 1.2, [
        "Bidirectional: patient risk → hospital action  AND  hospital capacity → ambulance routing/ETA",
        "Not just another ECG classifier — hospital optimization during the pre-hospital phase",
    ], size=13)
    footer(s, n)
    sn(s, n)


def s04_arch(prs, a, n=7):
    s = slide_blank(prs)
    slide_chrome(s, "Architecture", "Five modules + Module E integration")
    picture(s, a["arch"], ML, BODY_Y, CW, 2.1)
    bullet_list(s, ML, BODY_Y + 2.25, CW, 2.3, [
        "A — ECG Intelligence: 1-D CNN + rules classify 6 rhythms from 5 s Lead-II @ 360 Hz",
        "B — Digital Twin Engine: vitals + deterioration simulation + 15-min risk forecast",
        "C — Hospital Simulation: 3 hospitals, bed/lab allocation, diversion logic",
        "D — Metaverse: React + Three.js 3D ambulance + hospital command floor",
        "E — Integration: FastAPI + WebSocket @ 8 Hz, TwinLoop orchestrates collapse→PCI timeline",
    ], size=12)
    footer(s, n)
    sn(s, n)


def s05_ecg(prs, a, n=8):
    s = slide_blank(prs)
    slide_chrome(s, "Module A", "ECG Intelligence — reading the heart monitor",
                 "Hybrid deep learning + clinical rules")
    cw2 = col_w(2)
    shape(s, ML, BODY_Y, cw2, 4.48, PANEL, line=GRID)
    picture(s, a["ecg_stemi"], ML + 0.14, BODY_Y + 0.14, cw2 - 0.28, 1.62)
    text(s, ML + 0.22, BODY_Y + 1.98, cw2 - 0.44, 0.35, "5 SECONDS · LEAD II · 360 HZ", size=10, color=GOLD, bold=True)
    bullet_list(s, ML + 0.18, BODY_Y + 2.48, cw2 - 0.36, 1.65, [
        "1,800 waveform samples per inference",
        "Six rhythm classes + confidence",
        "Clinical features extracted in parallel",
    ], size=13, gap=10)
    x2 = col_x(1, 2)
    shape(s, x2, BODY_Y, cw2, 4.48, PANEL, line=TEAL, lw=2)
    text(s, x2 + 0.24, BODY_Y + 0.22, cw2 - 0.48, 0.34, "HYBRID INFERENCE", size=11, color=TEAL, bold=True)
    stages = [
        ("01", "CNN", "Learns morphology from raw waveform"),
        ("02", "RULES", "Checks ST, QRS and R–R irregularity"),
        ("03", "FUSION", "Blends confidence into one decision"),
    ]
    for idx, (num, label, desc) in enumerate(stages):
        y = BODY_Y + 0.82 + idx * 1.08
        shape(s, x2 + 0.24, y, 0.54, 0.54, PANEL_2, line=GRID)
        text(s, x2 + 0.24, y + 0.12, 0.54, 0.24, num, size=10, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
        text(s, x2 + 0.95, y, 1.2, 0.3, label, size=13, color=TEXT, bold=True)
        text(s, x2 + 0.95, y + 0.36, cw2 - 1.3, 0.42, desc, size=11, color=MUTED)
    shape(s, x2 + 0.24, BODY_Y + 4.0, cw2 - 0.48, 0.34, TEAL)
    text(s, x2 + 0.24, BODY_Y + 4.06, cw2 - 0.48, 0.24, "100% SYNTHETIC HOLD-OUT · REAL-DATA VALIDATION NEXT", size=9, color=BG, bold=True, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def s09_ecg_technical(prs, n=9):
    s = slide_blank(prs)
    slide_chrome(s, "Technical", "Module A — CNN architecture (examiner backup)")
    two_col(s,
            ["ECGCNN (PyTorch) — backend/app/ml/model.py",
             "Conv1d 1→32 (k=15) → BN → ReLU → MaxPool",
             "Conv1d 32→64 (k=11) → BN → ReLU → MaxPool",
             "Conv1d 64→128 (k=7) → BN → ReLU → MaxPool",
             "Conv1d 128→256 (k=5) → BN → ReLU → AdaptivePool(16)",
             "Flatten → Linear 4096→256 → Dropout 0.4 → Linear 256→6",
             "Training: Adam, synthetic dataset, models/ecg_cnn.pt"],
            ["Rule features — extract_features()",
             "Heart rate from R-R peaks (scipy find_peaks)",
             "QRS duration (ms), ST elevation at J-point (mm)",
             "RR irregularity = std/mean of beat intervals",
             "Spectral entropy — frequency chaos measure",
             "rule_classify() applies clinical thresholds",
             "Hybrid inference blends CNN + rule probabilities",
             "Target: ≥85% on real MIT-BIH data"],
            y=BODY_Y, h=4.55, size=11)
    footer(s, n)
    sn(s, n)


def s06_twin(prs, a, n=10):
    s = slide_blank(prs)
    slide_chrome(s, "Module B", "Digital Twin Engine — predicting the next 15 minutes")
    cw2 = col_w(2)
    picture(s, a["risk"], ML, BODY_Y, cw2, 2.5)
    bullet_list(s, ML, BODY_Y + 2.6, cw2, 1.9, [
        "State: rhythm, HR, BP, SpO₂, ST elevation (mm), QRS duration",
        "Simulates deterioration between ticks (ODE / hazard model)",
        "STEMI path: ST↑ HR↑ BP↓ SpO₂↓ as ischemia progresses",
        "Risk labels: stable | STEMI | arrhythmic emergency",
        "15-min trajectory sent to hospital before ambulance leaves",
    ], size=12)
    x2 = col_x(1, 2)
    shape(s, x2, BODY_Y, cw2, 4.5, PANEL, line=GRID)
    text(s, x2 + 0.25, BODY_Y + 0.22, cw2 - 0.5, 0.34, "THE TWIN RUNS AHEAD OF THE PATIENT", size=11, color=TEAL, bold=True)
    metrics = [
        ("NOW", "STEMI", "Live classification"),
        ("+05", "0.68", "Worsening risk"),
        ("+10", "0.79", "Arrhythmia risk"),
        ("+15", "0.88", "Predicted danger"),
    ]
    for idx, (when, value, label) in enumerate(metrics):
        y = BODY_Y + 0.82 + idx * 0.82
        text(s, x2 + 0.25, y, 0.72, 0.3, when, size=11, color=GOLD, bold=True)
        text(s, x2 + 1.08, y - 0.03, 1.15, 0.38, value, size=18, color=TEXT, bold=True)
        text(s, x2 + 2.32, y + 0.02, cw2 - 2.6, 0.32, label, size=11, color=MUTED)
        shape(s, x2 + 0.25, y + 0.48, cw2 - 0.5, 0.015, GRID, rounded=False)
    text(s, x2 + 0.25, BODY_Y + 4.12, cw2 - 0.5, 0.3, "8 HZ WEBSOCKET · 15-MINUTE FORECAST", size=9, color=TEAL, bold=True)
    footer(s, n)
    sn(s, n)


def s07_hospital(prs, a, n=11):
    s = slide_blank(prs)
    set_bg(s, MIST)
    slide_chrome(s, "Module C", "Hospital operational twin",
                 "Pre-allocate beds, cath labs, and staff — or divert when saturated")
    cw3 = col_w(3)
    hospitals = [
        ("St. Mary's", "Nearest PCI", "1 cath lab — BUSY", "4 ICU beds", CORAL, True),
        ("Riverside", "Backup PCI", "2 labs — open", "6 ICU beds", TEAL, False),
        ("County General", "Non-PCI", "No cath lab", "3 ICU beds", SKY, False),
    ]
    for idx, (name, role, cath, icu, col, busy) in enumerate(hospitals):
        x = col_x(idx, 3)
        shape(s, x, BODY_Y, cw3, 3.55, WHITE, line=col, lw=3 if busy else 1)
        if busy:
            shape(s, x + cw3 - 1.35, BODY_Y + 0.12, 1.2, 0.28, CORAL)
            text(s, x + cw3 - 1.35, BODY_Y + 0.14, 1.2, 0.24, "DIVERT", size=8, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 0.18, BODY_Y + 0.35, cw3 - 0.36, 0.38, name, size=16, color=NAVY, bold=True)
        text(s, x + 0.18, BODY_Y + 0.78, cw3 - 0.36, 0.28, role, size=11, color=SLATE)
        text(s, x + 0.18, BODY_Y + 1.2, cw3 - 0.36, 0.32, cath, size=13, color=col, bold=True)
        text(s, x + 0.18, BODY_Y + 1.6, cw3 - 0.36, 0.28, icu, size=12, color=INK)
    shape(s, ML, BODY_Y + 3.75, CW, 0.75, PANEL_2, line=GRID)
    text(s, ML + 0.22, BODY_Y + 3.94, CW - 0.44, 0.34,
         "STEMI → PAGE CARDIOLOGY  ·  RESERVE ICU  ·  HOLD CATH LAB  ·  DIVERT IF SATURATED",
         size=11, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def s12_integration(prs, n=12):
    s = slide_blank(prs)
    slide_chrome(s, "Module E", "Integration — API, WebSocket & data flow")
    two_col(s,
            ["Backend (Python / FastAPI)",
             "TwinLoop = single source of truth (loop.py)",
             "Ticks @ 8 Hz: ECG analyze → twin step → hospital react",
             "REST endpoints:",
             "  GET /api/scenarios — list demo cases",
             "  POST /api/command — start/pause/speed/reset",
             "  GET /api/snapshot — current state",
             "WebSocket /ws — streams Tick JSON to browser",
             "Pydantic schemas validate all messages (schemas.py)"],
            ["Tick JSON (what UI receives each frame)",
             "sim_time_s, phase, narrative — story clock",
             "patient.rhythm, vitals, classification, deterioration",
             "ecg[] — waveform for live strip chart",
             "hospitals[] — bed/cath occupancy per facility",
             "allocation — bed_id, cath_lab_id, diverted flag",
             "ambulance — GPS, ETA, destination name",
             "metrics — D2B standard vs twin comparison",
             "Frontend: useTwin.ts hook connects to /ws"],
            y=BODY_Y, h=4.55, size=11)
    footer(s, n)
    sn(s, n)


def s08_metaverse(prs, a, n=13):
    s = slide_blank(prs)
    set_bg(s, NAVY)
    shape(s, ML, MT, 1.45, 0.30, CORAL)
    text(s, ML + 0.12, MT + 0.04, 1.3, 0.24, "MODULE D", size=9, color=WHITE, bold=True)
    text(s, ML, HDR_Y, CW, 0.62, "Metaverse command center", size=30, color=WHITE, bold=True)
    text(s, ML, SUB_Y, CW, 0.42, "React + Three.js  ·  split ambulance / hospital views  ·  one URL demo", size=14, color=RGBColor(0xA8, 0xD4, 0xE6))
    shape(s, ML - 0.06, BODY_Y + 0.04, 7.12, 4.32, RGBColor(0x0B, 0x10, 0x17))
    picture(s, a["shot_dash"], ML, BODY_Y + 0.1, 7.0, 4.2)
    bullet_list(s, ML + 7.2, BODY_Y, 4.6, 4.45, [
        "React 18 + TypeScript + Vite",
        "Three.js + React Three Fiber",
        "Ambulance: 3D heart mesh, BPM + risk color",
        "Hospital: ICU bed board, cath hold",
        "HUD: vitals, ECG strip, D2B bars",
        "Views: split / ambulance / hospital",
        "Space=pause, R=reset",
        "localhost:5173",
    ], size=12, color=RGBColor(0xE2, 0xE8, 0xF0))
    footer(s, n)
    sn(s, n)


def s_live_shots(prs, a, n=14):
    s = slide_blank(prs)
    set_bg(s, RGBColor(0x0B, 0x10, 0x17))
    shape(s, ML, MT, 1.45, 0.30, TEAL)
    text(s, ML + 0.12, MT + 0.04, 1.3, 0.24, "LIVE SYSTEM", size=9, color=WHITE, bold=True)
    text(s, ML, HDR_Y, CW, 0.62, "Real screenshots — the system running", size=30, color=WHITE, bold=True)
    text(s, ML, SUB_Y, CW, 0.42, "Evolving STEMI scenario at 12× · captured from localhost:5173", size=14, color=RGBColor(0x8B, 0x9B, 0xB0))
    cw2 = col_w(2)
    ph = 1.95  # matches the 2.96 crop aspect (cw2 / ph)
    cells = [
        (a["shot_dash_grid"], "STEMI detected 98% · VF hazard 81%"),
        (a["shot_hospital_grid"], "Hospital command · bed reserved pre-arrival"),
        (a["shot_reperfusion_grid"], "Post-PCI reperfusion · back to sinus rhythm"),
        (a["shot_impact_grid"], "Impact panel · 57 min saved (51.8%)"),
    ]
    for idx, (pic, cap) in enumerate(cells):
        r, c = divmod(idx, 2)
        x = col_x(c, 2)
        y = BODY_Y + r * (ph + 0.42)
        picture(s, pic, x, y, cw2, ph)
        text(s, x, y + ph + 0.04, cw2, 0.3, cap, size=11, color=CYAN, bold=True)
    footer(s, n)
    sn(s, n)


def s14_tech_stack(prs, n=14):
    s = slide_blank(prs)
    slide_chrome(s, "Tech stack", "Complete technology list")
    cw3 = col_w(3)
    stacks = [
        ("Backend / ML", TEAL, ["Python 3.12, FastAPI, Uvicorn", "PyTorch 1-D CNN", "NumPy, SciPy, scikit-learn", "Pydantic v2, joblib scaler", "Synthetic ECG @ 360 Hz"]),
        ("Frontend / 3D", SKY, ["React 18, TypeScript, Vite", "Three.js, R3F, Drei", "WebSocket (useTwin.ts)", "IBM Plex fonts, dark UI"]),
        ("Eval / deploy", CORAL, ["train.py → models/ecg_cnn.pt", "evaluate.py → Monte Carlo D2B", "scripts/dev.sh one-command start", "Optional MIT-BIH via wfdb"]),
    ]
    for idx, (title, col, items) in enumerate(stacks):
        x = col_x(idx, 3)
        shape(s, x, BODY_Y, cw3, 4.35, WHITE, line=col, lw=2)
        text(s, x + 0.18, BODY_Y + 0.18, cw3 - 0.36, 0.35, title, size=15, color=col, bold=True)
        bullet_list(s, x + 0.15, BODY_Y + 0.6, cw3 - 0.3, 3.6, items, size=12)
    text(s, ML, 6.72, CW, 0.55, "Quick start: ./scripts/dev.sh → localhost:5173   ·   Code: github.com/LikhitaYerra/emergency-response-twin", size=12, color=NAVY, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def s09_workflow(prs, a, n=15):
    s = slide_blank(prs)
    slide_chrome(s, "Workflow", "Step-by-step demo timeline (36 min @ 12× ≈ 3 min)")
    picture(s, a["timeline"], ML, BODY_Y, CW, 1.25)
    steps = [
        ("T+0", "Collapse", "Patient down, 911 called"),
        ("T+7", "ECG + Twin", "Lead II streams → STEMI detected → twin initialized"),
        ("T+8", "Hospital", "St. Mary's busy → divert Riverside, bed reserved"),
        ("T+10", "En route", "Ambulance heading to Riverside, ETA on UI"),
        ("T+36", "PCI", "Arrival + balloon. D2B panel: 89 vs 32 min"),
    ]
    y = BODY_Y + 1.45
    for time, phase, desc in steps:
        text(s, ML, y, 0.7, 0.28, time, size=11, color=CORAL, bold=True)
        text(s, ML + 0.75, y, 2.2, 0.28, phase, size=12, color=NAVY, bold=True)
        text(s, ML + 3.1, y, 8.5, 0.28, desc, size=11, color=SLATE)
        y += 0.55
    shape(s, ML, BODY_Y + 3.83, CW, 0.72, PANEL_2, line=TEAL)
    text(s, ML + 0.22, BODY_Y + 4.03, CW - 0.44, 0.3,
         "KEY MOMENT  ·  T+07–08  ·  STEMI DETECTED → DIVERSION BANNER → BED RESERVED",
         size=10, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def s10_results(prs, a, n=16):
    s = slide_blank(prs)
    slide_chrome(s, "Results", "The twin turns travel time into preparation time",
                 "Simulation result · not a clinical trial")
    shape(s, ML, BODY_Y, 3.45, 4.42, PANEL, line=CORAL, lw=2)
    text(s, ML + 0.25, BODY_Y + 0.28, 2.95, 0.32, "TIME SAVED", size=11, color=GOLD, bold=True)
    text(s, ML + 0.25, BODY_Y + 0.78, 2.95, 1.05, "57", size=54, color=TEAL, bold=True)
    text(s, ML + 0.25, BODY_Y + 1.82, 2.95, 0.45, "MINUTES", size=18, color=TEXT, bold=True)
    shape(s, ML + 0.25, BODY_Y + 2.55, 2.95, 0.02, GRID, rounded=False)
    text(s, ML + 0.25, BODY_Y + 2.83, 2.95, 0.32, "DOOR → BALLOON", size=10, color=MUTED, bold=True)
    text(s, ML + 0.25, BODY_Y + 3.24, 2.95, 0.55, "89 → 32 min", size=22, color=TEXT, bold=True)
    text(s, ML + 0.25, BODY_Y + 3.9, 2.95, 0.3, "64% REDUCTION", size=10, color=CORAL, bold=True)
    picture(s, a["shot_impact_grid"], ML + 3.72, BODY_Y, 8.11, 2.74)
    cards = [
        ("85 → 32", "MONTE CARLO MEAN D2B"),
        ("n = 200", "RANDOM CAPACITY RUNS"),
        ("66.5%", "PHYSIOLOGY-AWARE DIVERSION"),
    ]
    card_w = (8.11 - 2 * GAP) / 3
    for idx, (value, label) in enumerate(cards):
        x = ML + 3.72 + idx * (card_w + GAP)
        shape(s, x, BODY_Y + 3.02, card_w, 1.4, PANEL, line=GRID)
        text(s, x + 0.15, BODY_Y + 3.25, card_w - 0.3, 0.45, value, size=20, color=TEXT, bold=True)
        text(s, x + 0.15, BODY_Y + 3.82, card_w - 0.3, 0.34, label, size=8, color=MUTED, bold=True)
    footer(s, n)
    sn(s, n)


def s11_scenarios(prs, a, n=17):
    s = slide_blank(prs)
    set_bg(s, MIST)
    slide_chrome(s, "Scenarios", "Three pathways — when to use each")
    rows = [
        ("01", "Evolving STEMI", CORAL, "DEFAULT DEMO. Cath lab busy → divert. Full PCI + D2B savings.", a["ecg_stemi"]),
        ("02", "VF arrest", NAVY, "VF detected instantly. Arrhythmic emergency. Fastest activation.", a["ecg_stemi"]),
        ("03", "Unstable AFib", TEAL, "AFib + low BP. ICU bed only — no cath lab. Shows flexible logic.", a["ecg_nsr"]),
    ]
    row_h = 1.25
    for idx, (num, title, col, desc, pic) in enumerate(rows):
        y = BODY_Y + idx * (row_h + 0.15)
        shape(s, ML, y, CW, row_h, WHITE, line=col, lw=2)
        text(s, ML + 0.18, y + 0.12, 0.45, 0.4, num, size=18, color=col, bold=True)
        text(s, ML + 0.65, y + 0.1, 2.8, 0.35, title, size=16, color=NAVY, bold=True)
        text(s, ML + 3.6, y + 0.12, CW - 6.2, 0.95, desc, size=11, color=SLATE)
        picture(s, pic, ML + CW - 2.35, y + 0.1, 2.15, row_h - 0.2)
    footer(s, n)
    sn(s, n)


def s12_demo(prs, a, n=18):
    s = slide_blank(prs)
    set_bg(s, CORAL)
    cw2 = col_w(2)
    text(s, ML, 0.8, cw2, 0.6, "Live demo cheat sheet", size=30, color=WHITE, bold=True)
    steps = [
        ("Setup", "Run ./scripts/dev.sh → open localhost:5173"),
        ("Select", "Scenario: Evolving STEMI · Speed: 12×"),
        ("Start", "Press Start — clock begins at collapse"),
        ("At ~07:00", "SAY: 'ECG streaming — rhythm is STEMI'"),
        ("Diversion", "SAY: 'St. Mary's full — diverted to Riverside'"),
        ("Split view", "SAY: 'Heart twin + hospital bed reserved'"),
        ("At PCI", "SAY: 'D2B dropped from 89 to 32 min'"),
    ]
    y = 1.55
    for idx, (action, say) in enumerate(steps, 1):
        shape(s, ML, y, 0.4, 0.4, WHITE)
        text(s, ML, y + 0.05, 0.4, 0.3, str(idx), size=13, color=CORAL, bold=True, align=PP_ALIGN.CENTER)
        text(s, ML + 0.5, y + 0.02, 2.0, 0.28, action, size=12, color=WHITE, bold=True)
        text(s, ML + 0.5, y + 0.28, cw2 - 0.65, 0.28, say, size=11, color=RGBColor(0xFF, 0xE5, 0xE5))
        y += 0.58
    text(s, ML, 6.55, cw2, 0.3, "Space=pause · R=reset · Keep this slide open on phone as backup", size=10, color=RGBColor(0xFF, 0xE5, 0xE5))
    x2 = col_x(1, 2)
    shape(s, x2, 0.75, cw2, 6.15, WHITE, lw=2, line=WHITE)
    sw_img = cw2 - 0.2
    sh_img = sw_img / 1.94
    picture(s, a["shot_dash_demo"], x2 + 0.1, 0.88, sw_img, sh_img)
    picture(s, a["shot_impact_demo"], x2 + 0.1, 0.88 + sh_img + 0.12, sw_img, sh_img)
    footer(s, n)
    sn(s, n)


def s19_glossary(prs, n=19):
    s = slide_blank(prs)
    slide_chrome(s, "Glossary", "Key terms for Q&A")
    terms = [
        ("STEMI", "Heart attack — ST elevation on ECG, needs urgent PCI"),
        ("PCI / Cath lab", "Catheter procedure to open blocked artery"),
        ("D2B", "Door-to-balloon time — arrival to artery open"),
        ("Digital twin", "Live computer model mirroring patient or hospital"),
        ("Diversion", "Reroute ambulance when nearest hospital is full"),
        ("1-D CNN", "Neural network for ECG time-series classification"),
        ("WebSocket", "Real-time browser↔server connection"),
        ("VF", "Ventricular fibrillation — lethal arrhythmia, needs shock+PCI"),
        ("Metaverse", "Here: 3D browser command center, not VR"),
        ("FMC", "First medical contact — when paramedics reach patient"),
    ]
    cw2 = col_w(2)
    mid = 5
    for i, (term, defn) in enumerate(terms[:mid]):
        y = BODY_Y + i * 0.72
        text(s, ML, y, 1.8, 0.28, term, size=12, color=NAVY, bold=True)
        text(s, ML + 1.9, y, cw2 - 2.0, 0.55, defn, size=11, color=SLATE)
    for i, (term, defn) in enumerate(terms[mid:]):
        y = BODY_Y + i * 0.72
        x = col_x(1, 2)
        text(s, x, y, 1.8, 0.28, term, size=12, color=NAVY, bold=True)
        text(s, x + 1.9, y, cw2 - 2.0, 0.55, defn, size=11, color=SLATE)
    footer(s, n)
    sn(s, n)


def s13_next(prs, a, n=20):
    s = slide_blank(prs)
    slide_chrome(s, "Wrap-up", "Contribution, limitations & next steps")
    two_col(s,
            ["What we contribute",
             "Pre-hospital patient + hospital twin loop",
             "Diversion driven by live physiology, not just GPS",
             "Shared immersive metaverse for operational awareness",
             "Working end-to-end prototype — IEEE EMBC paper target"],
            ["Limitations & next steps",
             "Synthetic ECG — need MIT-BIH / PTB-XL fine-tuning",
             "Hospital occupancy simulated, not from real EHR",
             "Decision support tool — not autonomous clinical device",
             "Generalize to stroke, trauma, sepsis pathways"],
            y=BODY_Y, h=3.4, size=12)
    picture(s, a["photo_team"], ML, BODY_Y + 3.55, 4.0, 1.2)
    text(s, ML + 4.2, BODY_Y + 3.75, CW - 4.5, 0.8,
         "Decision-support tool showing what's possible when ambulance and hospital share one twin loop.",
         size=13, color=NAVY, bold=True)
    footer(s, n)
    sn(s, n)


def s14_close(prs, n=21):
    s = slide_blank(prs)
    set_bg(s, NAVY)
    text(s, ML, 2.35, CW, 0.85, "Thank you", size=48, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    text(s, ML, 3.35, CW, 0.75,
         "Emergency Response Twin — physiology and hospital capacity,\njoined before the patient reaches the door.",
         size=18, color=RGBColor(0xA8, 0xD4, 0xE6), align=PP_ALIGN.CENTER)
    shape(s, SW / 2 - 2.45, 4.65, 4.9, 1.05, TEAL)
    text(s, SW / 2 - 2.45, 4.82, 4.9, 0.75, "Questions?\nDemo → localhost:5173", size=15, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    text(s, ML, 6.15, CW, 0.35, "Code & docs: github.com/LikhitaYerra/emergency-response-twin", size=13, color=CYAN, align=PP_ALIGN.CENTER)
    footer(s, n)
    sn(s, n)


def build():
    global TOTAL, SLIDE_SCRIPTS
    TOTAL = 22
    SLIDE_SCRIPTS = load_slide_scripts()
    print("Generating assets…")
    assets = make_assets()
    print("Building slides…")
    prs = prs_new()
    s01_title(prs, assets)
    s02_agenda(prs)
    s03_clinical(prs, assets)
    s02_problem(prs, assets)
    s05_what_is_twin(prs)
    s03_solution(prs, assets)
    s04_arch(prs, assets)
    s05_ecg(prs, assets)
    s09_ecg_technical(prs)
    s06_twin(prs, assets)
    s07_hospital(prs, assets)
    s12_integration(prs)
    s08_metaverse(prs, assets)
    s_live_shots(prs, assets, n=14)
    s14_tech_stack(prs, n=15)
    s09_workflow(prs, assets, n=16)
    s10_results(prs, assets, n=17)
    s11_scenarios(prs, assets, n=18)
    s12_demo(prs, assets, n=19)
    s19_glossary(prs, n=20)
    s13_next(prs, assets, n=21)
    s14_close(prs, n=22)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    print(f"Saved {OUT} ({len(prs.slides)} slides + speaker notes on every slide)")


if __name__ == "__main__":
    build()
