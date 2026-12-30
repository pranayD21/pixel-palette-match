"""Render frozen confirmation results as PNG and PDF.

From the repository root:
    uv run --no-project --with matplotlib python \
        new-study/color/verification/figure/plot_speedup.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
SUMMARY = HERE.parents[1] / "confirmation" / "evidence" / "summary.json"

COMPARATORS = (
    ("published", "Published C adapter", "#155d75", "o", 3.0),
    ("rival", "Native rival", "#155d75", "o", 2.0),
    ("indexed", "Palette index", "#155d75", "o", 1.0),
    ("prune", "Prune", "#944219", "D", -0.4),
)
PANELS = (
    ("suite", "Full suite", 2),
    ("photo", "Photographs", 1),
    ("pixel-art", "Pixel art", 1),
)
INK = "#192833"
MUTED = "#485560"
THRESHOLD = "#626b72"


def main():
    results = json.loads(SUMMARY.read_text(encoding="utf-8"))["results"]
    plt.rcParams.update({"font.size": 11, "text.color": INK, "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 3, figsize=(12, 5.2), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.235, right=0.98, bottom=0.25, top=0.72, wspace=0.12)
    fig.text(0.04, 0.935, "Angular palette matcher speedup", fontsize=21, weight="bold")
    fig.text(0.04, 0.88, "Frozen CIEDE2000 confirmation · 41 paired blocks", color=MUTED)

    for ax, (group, title, gate) in zip(axes, PANELS):
        ax.set_title(f"{title}  ·  {gate}× threshold", fontsize=12, weight="bold", pad=34)
        ax.set(xlim=(0.76, 4.44), ylim=(-1.06, 3.48), xticks=[1, 2, 3, 4])
        ax.set_xticklabels(["1×", "2×", "3×", "4×"], color=MUTED)
        ax.set_yticks([])
        ax.tick_params(axis="x", length=0, pad=8)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.axhline(0.24, color="#dde2e5", lw=0.9, zorder=0)
        for threshold in (1, 2):
            active = threshold == gate
            ax.axvline(
                threshold,
                color=THRESHOLD if active else "#a8afb4",
                ls="--" if active else ":",
                lw=1.35 if active else 1,
                zorder=1,
            )

        for method, _, color, marker, y in COMPARATORS:
            median = results[method][group]["median"]
            lower = results[method][group]["lower"]
            if not 0 < lower <= median:
                raise ValueError(f"Invalid lower bound for {method}/{group}")
            ax.hlines(y, lower, median, color=color, lw=1.6, zorder=3)
            ax.plot(median, y, marker=marker, color=color, markersize=5, zorder=4)
            ax.plot(lower, y, marker="|", color=color, markersize=11, markeredgewidth=1.7, zorder=5)
            label_x = max(1.45, min(median, 3.78))
            ax.text(
                label_x, y - 0.21, f"{median:.3f} / {lower:.3f}",
                ha="center", va="top", fontsize=9.5, color=color,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
                zorder=4,
            )

    for _, label, color, _, y in COMPARATORS:
        axes[0].text(-0.05, y, label, transform=axes[0].get_yaxis_transform(),
                     ha="right", va="center", color=color, fontsize=11.5)

    label_position = axes[0].get_yaxis_transform()
    for label, y in (("Independent controls", 3.64), ("Sibling control", 0.04)):
        axes[0].text(-0.05, y, label, transform=label_position,
                     ha="right", color=MUTED, fontsize=10, weight="bold")

    legend = Line2D([], [], color=MUTED, marker="|", markersize=11, linestyle="none")
    fig.legend(
        [legend], ["Marker = median · Left cap = adjusted lower bound · Labels show median / lower bound"],
        frameon=False, loc="lower left", bbox_to_anchor=(0.03, 0.095),
        labelcolor=MUTED, fontsize=10,
    )
    fig.text(
        0.04, 0.057,
        "Speedup = comparator time / Angular time. Bounds are one-sided at 95% familywise confidence "
        "(12 comparisons).",
        color=MUTED, fontsize=9.5,
    )

    for extension in ("png", "pdf"):
        fig.savefig(HERE / f"color_confirmation_speedup.{extension}", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    main()
