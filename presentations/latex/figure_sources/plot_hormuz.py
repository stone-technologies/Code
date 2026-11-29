"""Render the observed Hormuz throughput series for the presentation.

The CSV retains physical quantities. This figure indexes each commodity
separately to Q4 2025 = 100, so unlike cargo units are never added.

Source: EIA Global Energy Security Data, released 16 November 2026.
https://www.eia.gov/outlooks/steo/report/energysecurity/article.php
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
SOURCE = ROOT / "hormuz_2026_throughput.csv"

with SOURCE.open(newline="", encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))

quarters = [row["quarter"] for row in rows]
assert quarters == ["2025Q4", "2026Q1", "2026Q2", "2026Q3"]

raw_crude = np.array(
    [float(row["crude_condensate_million_bbl_day"]) for row in rows]
)
raw_lng = np.array([float(row["lng_billion_cubic_feet_day"]) for row in rows])
crude = raw_crude / raw_crude[0] * 100
lng = raw_lng / raw_lng[0] * 100
assert np.allclose(crude, [100, 68.5534591195, 23.8993710692, 45.9119496855])
assert np.allclose(lng, [100, 70.4761904762, 7.6190476190, 13.3333333333])

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Liberation Serif", "STIXGeneral", "DejaVu Serif"],
        "font.size": 17,
        "axes.unicode_minus": True,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    }
)

TEAL = "#28605C"
RUST = "#AD5A42"
INK = "#282B2A"
MUTED = "#69706D"
GRID = "#E0E3E1"

fig, ax = plt.subplots(figsize=(8.8, 4.7))
fig.subplots_adjust(left=0.085, right=0.99, bottom=0.16, top=0.88)
x = np.arange(4)

ax.set_xlim(-0.10, 4.45)
ax.set_ylim(-1, 106)
ax.set_axisbelow(True)
ax.set_yticks([0, 25, 50, 75, 100])
ax.hlines([0, 25, 50, 75, 100], -0.1, 3.02, color=GRID, linewidth=0.7, zorder=0)
ax.set_xticks(x, ["Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"])
ax.tick_params(axis="both", length=0, colors=MUTED, labelsize=17, pad=10)

for spine in ax.spines.values():
    spine.set_visible(False)

ax.plot(
    x,
    crude,
    color=TEAL,
    linewidth=2.5,
    marker="o",
    markersize=6.5,
    markerfacecolor="white",
    markeredgewidth=1.8,
    solid_capstyle="round",
    zorder=3,
)
ax.plot(
    x,
    lng,
    color=RUST,
    linewidth=2.4,
    linestyle=(0, (4.5, 2.5)),
    marker="s",
    markersize=5.4,
    markerfacecolor="white",
    markeredgewidth=1.5,
    dash_capstyle="round",
    zorder=4,
)

fig.text(0.085, 0.965, "Hormuz throughput", color=INK, fontsize=20, va="top")
fig.text(
    0.085,
    0.906,
    "Index, Q4 2025 = 100",
    color=MUTED,
    fontsize=16,
    va="top",
)

# Direct labels identify both the series and the change from the reference quarter.
ax.text(3.17, crude[-1] + 3.0, "Crude + condensate", color=TEAL, fontsize=17, va="center")
ax.text(3.17, crude[-1] - 8.2, "−54%", color=TEAL, fontsize=24, va="center")
ax.text(3.17, lng[-1] + 4.3, "LNG", color=RUST, fontsize=17, va="center")
ax.text(3.17, lng[-1] - 6.9, "−87%", color=RUST, fontsize=24, va="center")

FIGURES.mkdir(parents=True, exist_ok=True)
metadata = {
    "Title": "Strait of Hormuz throughput, Q4 2025 to Q3 2026",
    "Subject": "Each commodity indexed independently to Q4 2025 = 100",
    "Creator": "",
    "Producer": "",
    "Author": "",
    "Keywords": "EIA, Hormuz, crude, condensate, LNG, 2026",
}
fig.savefig(FIGURES / "hormuz_throughput.pdf", metadata=metadata)
fig.savefig(FIGURES / "hormuz_throughput.png", dpi=240)
plt.close(fig)

for extension in ("pdf", "png"):
    print(FIGURES / f"hormuz_throughput.{extension}")
