"""Produce the two compact scientific figures used in the six-slide talk."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, Patch
from matplotlib.lines import Line2D
import pandas as pd


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)
DATA = json.loads((ROOT / "slide_data2022.json").read_text())

INK = "#23343D"
GREY = "#A8ADA9"
TEAL = "#2F766C"
BLUE = "#526F86"
RUST = "#B06A50"
RULE = "#D8DDD9"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Latin Modern Roman", "DejaVu Serif"],
    "mathtext.fontset": "cm",
    "font.size": 12,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "axes.edgecolor": RULE,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})


def save(fig, stem):
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.08)
    fig.savefig(OUT / f"{stem}.png", dpi=240, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def make_wape():
    models = ["Seasonal last year", "Tuned direct blend", "Forecast-margin network"]
    labels = ["Seasonal", "Adaptive", "Network"]
    colors = [GREY, TEAL, BLUE]
    rows = pd.DataFrame(DATA["primary_monthly_metrics"])
    rows = rows[rows.window.eq("2022 full year")].copy()
    rows["bilateral_wape_percent"] = rows.bilateral_wape * 100
    rows[["product", "window", "lag_months", "model", "bilateral_wape_percent"]].to_csv(
        OUT / "wape_2022.csv", index=False
    )

    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    fig.subplots_adjust(left=0.14, right=0.97, top=0.87, bottom=0.28)
    centers = [1.32, 0.12]
    offsets = [0.25, 0, -0.25]
    for product, center in zip(["crude", "lng"], centers):
        block = rows[rows["product"].eq(product)].set_index("model")
        for model, color, offset in zip(models, colors, offsets):
            value = float(block.loc[model, "bilateral_wape_percent"])
            y = center + offset
            ax.barh(y, value, height=0.205, color=color, edgecolor="none", zorder=3)
            ax.text(value + 1.2, y, f"{value:.2f}", va="center", ha="left", fontsize=12)
    ax.set_yticks(centers, ["Crude", "LNG"], fontsize=15)
    ax.tick_params(axis="y", length=0, pad=11)
    ax.set_xlim(0, 68)
    ax.set_ylim(-0.37, 1.81)
    ax.set_xticks([0, 20, 40, 60])
    ax.tick_params(axis="x", length=0, pad=6)
    ax.set_xlabel("Bilateral WAPE (%)", fontsize=13, labelpad=8)
    ax.grid(axis="x", color=RULE, linewidth=0.65, zorder=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.text(0, 1.12, "2022 monthly forecasts · three-month reporting delay",
            transform=ax.transAxes, fontsize=11.5, va="bottom", ha="left")
    fig.legend(handles=[Patch(facecolor=c, label=l) for c, l in zip(colors, labels)],
               loc="lower center", bbox_to_anchor=(0.53, 0.015), ncol=3,
               frameon=False, fontsize=12, handlelength=1.25,
               columnspacing=1.35, handletextpad=0.5)
    save(fig, "wape_2022")


def edge_data(product):
    rows = [x for x in DATA["observed_redirection_graph"]["edges"] if x["product"] == product]
    if product == "crude":
        order = {"India": 0, "China": 1, "USA": 2}
    else:
        order = {"France": 0, "United Kingdom": 1, "China": 2}
    return sorted(rows, key=lambda x: order[x["target"]])


def draw_panel(ax, product):
    rows = edge_data(product)
    origin = (0.14, 0.47)
    target_x = 0.84
    target_ys = [0.88, 0.47, 0.06]
    source_name = "Russia" if product == "crude" else "USA"
    target_labels = {"USA": "USA", "United Kingdom": "UK"}
    ax.set_xlim(0, 1.06)
    ax.set_ylim(-0.025, 1.04)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(0.02, 1.005, "Crude" if product == "crude" else "LNG",
            fontsize=19, ha="left", va="top", fontweight="normal")
    for row, ty in zip(rows, target_ys):
        end = (target_x, ty)
        color = TEAL if row["change_2022"] > 0 else RUST
        arrow = FancyArrowPatch(origin, end, arrowstyle="-|>", mutation_scale=14,
                                linewidth=2.1, color=color,
                                shrinkA=9, shrinkB=9,
                                connectionstyle="arc3,rad=0", zorder=2)
        ax.add_patch(arrow)
        # The volume annotation follows its edge midpoint, with enough white
        # space to preserve arrow direction and prevent collisions with nodes.
        mx = origin[0] + 0.56 * (target_x - origin[0])
        my = origin[1] + 0.56 * (ty - origin[1])
        label = f"{row['observed_2021']:.1f} → {row['observed_2022']:.1f}"
        ax.text(mx, my + 0.052, label, color=color, fontsize=14,
                ha="center", va="bottom",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6}, zorder=4)
        ax.add_patch(Circle(end, radius=0.019, facecolor=INK, edgecolor="white",
                            linewidth=0.75, zorder=5))
        ax.text(target_x + 0.045, ty, target_labels.get(row["target"], row["target"]),
                fontsize=15, ha="left", va="center")
    ax.add_patch(Circle(origin, radius=0.023, facecolor=INK, edgecolor="white",
                        linewidth=0.75, zorder=5))
    ax.text(origin[0] - 0.015, origin[1] - 0.08, source_name,
            fontsize=15, ha="center", va="top")


def make_redirection():
    pd.DataFrame(DATA["observed_redirection_graph"]["edges"]).to_csv(
        OUT / "observed_redirections_2021_2022.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.75))
    fig.subplots_adjust(left=0.025, right=0.985, top=0.87, bottom=0.15, wspace=0.12)
    for ax, product in zip(axes, ["crude", "lng"]):
        draw_panel(ax, product)
    fig.text(0.045, 0.975, "Observed annual trade, 2021 → 2022", fontsize=17,
             ha="left", va="top")
    fig.text(0.045, 0.918, "Selected country pairs · million physical liquid barrels",
             fontsize=12, ha="left", va="top")
    fig.legend(handles=[Line2D([0], [0], color=TEAL, lw=2.4, label="Increase"),
                        Line2D([0], [0], color=RUST, lw=2.4, label="Decrease")],
               loc="lower center", bbox_to_anchor=(0.5, 0.015), ncol=2,
               frameon=False, fontsize=13, handlelength=1.9, columnspacing=2.0)
    save(fig, "observed_redirections_2021_2022")

    for product in ["crude", "lng"]:
        fig, ax = plt.subplots(figsize=(5.65, 4.3))
        fig.subplots_adjust(left=0.02, right=0.98, top=0.91, bottom=0.10)
        draw_panel(ax, product)
        fig.text(0.04, 0.97, "Observed 2021 → 2022 · million liquid barrels",
                 fontsize=12, ha="left", va="top")
        save(fig, f"observed_redirections_{product}_2021_2022")


if __name__ == "__main__":
    make_wape()
    make_redirection()
    print(f"Saved vector PDFs, preview PNGs and source tables in {OUT}")
