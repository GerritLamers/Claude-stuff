"""
Figure for the round-type re-analysis: consolidation on the four pattern-consistent
hiring rounds versus the single inconsistent (odd) round.

Follows the conventions in make_figures.py: sans-serif faces, no top/right spines,
recessive grid, 95% CI error bars, and a second cue beyond colour on every series.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIG = ROOT / "results" / "figures"

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d8d7d2"

mpl.rcParams.update({
    "figure.dpi": 300, "savefig.dpi": 300,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "axes.edgecolor": INK2, "axes.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": INK2, "ytick.color": INK2,
    "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 8, "legend.frameon": False,
    "grid.color": GRID, "grid.linewidth": 0.6,
    "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def ci95(s: pd.Series) -> float:
    s = s.dropna()
    return np.nan if len(s) < 2 else stats.t.ppf(0.975, len(s) - 1) * s.std(ddof=1) / np.sqrt(len(s))


def main() -> Path:
    pooled = pd.read_csv(PROC / "consolidation_by_roundtype.csv")
    rounds = pd.read_csv(PROC / "consolidation_by_round.csv")
    soc = pooled[pooled["ver_source"] == "social"]
    ctrl_gap = pooled.loc[pooled["ver_source"] == "none", "gap"]

    fig, axes = plt.subplots(1, 3, figsize=(10.2, 3.5))
    styles = {"yes": (BLUE, "o", "-"), "no": (ORANGE, "s", "--")}

    # ---- Panel A: gap by round type and verification --------------------------
    ax = axes[0]
    xs = np.array([0, 1])
    for ver, (colour, marker, ls) in styles.items():
        cell = soc[soc["verification"] == ver]
        means = [cell.loc[cell["round_type"] == rt, "gap"].mean() for rt in ("consistent", "odd")]
        errs = [ci95(cell.loc[cell["round_type"] == rt, "gap"]) for rt in ("consistent", "odd")]
        ax.errorbar(xs, means, yerr=errs, color=colour, marker=marker, linestyle=ls,
                    capsize=3, lw=1.6, ms=6, label=f"Verification: {ver}")
    ax.axhline(ctrl_gap.mean(), color=AQUA, lw=1.2, ls=":", zorder=0)
    ax.axhspan(ctrl_gap.mean() - ci95(ctrl_gap), ctrl_gap.mean() + ci95(ctrl_gap),
               color=AQUA, alpha=0.12, zorder=0)
    # Sits to the right of the odd-round markers, clear of their error bars.
    ax.text(1.28, ctrl_gap.mean(), "No-feedback\ncontrol", color=AQUA, fontsize=7.5,
            va="center", ha="left")
    ax.set_xticks(xs, ["Four consistent\nrounds", "Inconsistent\n(odd) round"])
    ax.set_xlim(-0.35, 1.95)
    ax.set_ylabel("Choice-consistency gap")
    ax.set_title("A  Consolidation by round type", loc="left", color=INK)
    ax.legend(loc="lower left")

    # ---- Panel B: verification effect measured on each round type -------------
    ax = axes[1]
    labels, diffs, errs = [], [], []
    for rt, label in (("consistent", "Four consistent\nrounds"), ("odd", "Inconsistent\n(odd) round")):
        a = soc.loc[(soc["round_type"] == rt) & (soc["verification"] == "yes"), "gap"]
        b = soc.loc[(soc["round_type"] == rt) & (soc["verification"] == "no"), "gap"]
        se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
        labels.append(label)
        diffs.append(a.mean() - b.mean())
        errs.append(stats.t.ppf(0.975, len(a) + len(b) - 2) * se)
    ax.bar(labels, diffs, yerr=errs, capsize=4, width=0.55,
           color=[BLUE, "#9bb8d8"], edgecolor=INK2, linewidth=0.7)
    ax.axhline(0, color=INK2, lw=0.9)
    ax.set_ylabel("Verification effect on the gap\n(yes − no)")
    ax.set_title("B  Where the effect lives", loc="left", color=INK)

    # ---- Panel C: position-matched, same round, odd vs consistent -------------
    ax = axes[2]
    r_soc = rounds[rounds["ver_source"] == "social"]
    width, positions = 0.36, np.arange(3)
    for offset, (rt, colour, hatch) in zip((-width / 2, width / 2),
                                           (("consistent", "#9bb8d8", None),
                                            ("odd", ORANGE, "//"))):
        means, errs = [], []
        for k in (1, 3, 5):
            cell = r_soc[(r_soc["hiringTrial"] == k) & (r_soc["round_type"] == rt)
                         & (r_soc["verification"] == "yes")]["gap"]
            means.append(cell.mean()); errs.append(ci95(cell))
        ax.bar(positions + offset, means, width, yerr=errs, capsize=3, color=colour,
               edgecolor=INK2, linewidth=0.7, hatch=hatch,
               label="Round carried the treatment" if rt == "consistent"
                     else "Round was the odd one out")
    ax.set_xticks(positions, ["Round 1", "Round 3", "Round 5"])
    ax.axhline(0, color=INK2, lw=0.9)
    ax.set_ylabel("Choice-consistency gap")
    ax.set_title("C  Same round, position matched\n(verification = yes)", loc="left", color=INK)
    # Headroom first, so the legend clears the tallest bar and its whisker.
    ax.set_ylim(top=ax.get_ylim()[1] * 1.38)
    ax.legend(loc="upper left", ncol=1)

    for ax in axes:
        ax.yaxis.grid(True, zorder=0)
        ax.set_axisbelow(True)

    FIG.mkdir(parents=True, exist_ok=True)
    out = FIG / "figure6_roundtype.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved -> {out}")
    return out


if __name__ == "__main__":
    main()
