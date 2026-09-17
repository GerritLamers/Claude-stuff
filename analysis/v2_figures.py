"""
Figures for the SV2 corrected analysis.

Styling follows the established scheme for this study: the blue/orange/aqua categorical
triple assigned in fixed order (verification / no verification / no-feedback control),
sans-serif faces, no top or right spines, a recessive y grid, and a second cue on every
series (marker shape, line style, or hatch) so that identity never rests on colour alone.
Error bars are 95% confidence intervals throughout.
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
FIG = ROOT / "results" / "v2" / "figures"

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d8d7d2"
SEQ = ["first", "middle", "last"]
SEQ_TICK = {"first": "First", "middle": "Middle", "last": "Last"}
ROUND_OF = {"first": 1, "middle": 3, "last": 5}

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

VER = [("yes", BLUE, "Verification", ""), ("no", ORANGE, "No verification", "///")]


def ci95(series: pd.Series) -> float:
    s = series.dropna()
    if len(s) < 2:
        return np.nan
    return stats.t.ppf(0.975, len(s) - 1) * s.std(ddof=1) / np.sqrt(len(s))


def grouped_bars(ax, x, frames, dv, width=0.34, labels=True):
    """Two verification series of bars, styled in the house scheme."""
    for i, (ver, colour, label, hatch) in enumerate(VER):
        m = [frames[(ver, k)][dv].mean() for k in x]
        e = [ci95(frames[(ver, k)][dv]) for k in x]
        ax.bar(np.arange(len(x)) + (i - 0.5) * width, m, width * 0.92, yerr=e, capsize=3,
               color=colour, edgecolor="white", linewidth=1.2, hatch=hatch,
               label=label if labels else None,
               error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    ax.grid(axis="y", zorder=0)


# ------------------------------------------------------------------------- Figure 1
def fig1_trajectory(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    control = P[P["ver_source"] == "none"]
    rounds = [0, 1, 3, 5]
    cols = [f"srt_t{r}" for r in rounds]
    ctrl_m = [control[c].mean() for c in cols]

    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.9), sharey=True)
    for ax, seq in zip(axes, SEQ):
        ax.axvline(rounds.index(ROUND_OF[seq]), color=GRID, linewidth=8, zorder=0)
        for ver, colour, label, ls, marker in [("yes", BLUE, "Verification", "-", "o"),
                                               ("no", ORANGE, "No verification", "--", "s")]:
            g = social[(social["verification"] == ver) & (social["sequence"] == seq)]
            ax.errorbar(range(4), [g[c].mean() for c in cols], yerr=[ci95(g[c]) for c in cols],
                        color=colour, marker=marker, linestyle=ls, linewidth=2, markersize=5,
                        capsize=2.5, elinewidth=0.9, label=label, zorder=3,
                        markeredgecolor="white", markeredgewidth=0.8)
        ax.plot(range(4), ctrl_m, color=AQUA, linestyle=":", linewidth=2, marker="^",
                markersize=4.5, label="No-feedback control", zorder=2,
                markeredgecolor="white", markeredgewidth=0.8)
        ax.set_xticks(range(4)); ax.set_xticklabels(["Pre", "R1", "R3", "R5"])
        ax.set_title(f"Inconsistent: round {ROUND_OF[seq]}", color=INK)
        ax.set_xlabel("Measurement point")
        ax.grid(axis="y", zorder=0); ax.set_ylim(0, 100)
    axes[0].set_ylabel("Shared reality (0–100)")
    axes[0].legend(loc="lower left", fontsize=7.2)
    fig.tight_layout()
    fig.savefig(FIG / "figure1_trajectory.png"); plt.close(fig)


# ------------------------------------------------------------------------- Figure 2
def fig2_dprime(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.2), sharey=True)
    for ax, dv, title in [(axes[0], "dprime_chosen", "Chosen applicant"),
                          (axes[1], "dprime_notchosen", "Non-chosen applicant")]:
        frames = {(v, s): social[(social["verification"] == v) & (social["sequence"] == s)]
                  for v, _, _, _ in VER for s in SEQ}
        grouped_bars(ax, SEQ, frames, dv)
        ax.axhline(0, color=INK2, linewidth=0.8, zorder=2)
        ax.set_xticks(range(3)); ax.set_xticklabels([SEQ_TICK[s] for s in SEQ])
        ax.set_xlabel("Position of inconsistent round")
        ax.set_title(title, color=INK)
    axes[0].set_ylabel("Discriminability $d'$")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=8, bbox_to_anchor=(0.5, 1.06))
    fig.tight_layout()
    fig.savefig(FIG / "figure2_dprime.png"); plt.close(fig)


# ------------------------------------------------------------------------- Figure 3
def fig3_endorsement(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    cells = [("p_chosen_pos", "Chosen\npositive"), ("p_chosen_neg", "Chosen\nnegative"),
             ("p_notchosen_pos", "Non-chosen\npositive"), ("p_notchosen_neg", "Non-chosen\nnegative")]
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    x = np.arange(4); width = 0.34
    for i, (ver, colour, label, hatch) in enumerate(VER):
        g = social[social["verification"] == ver]
        ax.bar(x + (i - 0.5) * width, [g[c].mean() for c, _ in cells],
               width * 0.92, yerr=[ci95(g[c]) for c, _ in cells], capsize=3,
               color=colour, edgecolor="white", linewidth=1.2, hatch=hatch, label=label,
               error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    ax.axhline(0.5, color=INK2, linewidth=0.8, linestyle=":", zorder=2)
    ax.set_xticks(x); ax.set_xticklabels([l for _, l in cells], fontsize=7.5)
    ax.set_ylabel("Proportion of “yes” responses"); ax.set_ylim(0, 1)
    ax.legend(loc="upper right", fontsize=7.5); ax.grid(axis="y", zorder=0)
    fig.tight_layout()
    fig.savefig(FIG / "figure3_endorsement.png"); plt.close(fig)


# ------------------------------------------------------------------------- Figure 4
def fig4_inconsistent(P: pd.DataFrame) -> None:
    """The inconsistent round in its own right."""
    social = P[P["ver_source"] == "social"]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 3.0))

    # (a) consolidation within the inconsistent round, by condition
    ax = axes[0]
    cats = ["dprime_chosen_inc", "dprime_notchosen_inc"]
    frames = {(v, c): social[social["verification"] == v] for v, _, _, _ in VER for c in cats}
    for i, (ver, colour, label, hatch) in enumerate(VER):
        g = social[social["verification"] == ver]
        ax.bar(np.arange(2) + (i - 0.5) * 0.34, [g[c].mean() for c in cats], 0.34 * 0.92,
               yerr=[ci95(g[c]) for c in cats], capsize=3, color=colour, edgecolor="white",
               linewidth=1.2, hatch=hatch, label=label,
               error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    ax.axhline(0, color=INK2, linewidth=0.8, zorder=2)
    ax.set_xticks(range(2)); ax.set_xticklabels(["Chosen", "Non-chosen"])
    ax.set_ylabel("Discriminability $d'$")
    ax.set_title("(a) Within the inconsistent round", color=INK, fontsize=8.5)
    ax.legend(loc="lower left", fontsize=7.2); ax.grid(axis="y", zorder=0)

    # (b) serial position of the inconsistent round
    ax = axes[1]
    m = [social[social["sequence"] == s]["dprime_overall_inc"].mean() for s in SEQ]
    e = [ci95(social[social["sequence"] == s]["dprime_overall_inc"]) for s in SEQ]
    bars = ax.bar(range(3), m, 0.6, yerr=e, capsize=3, color=AQUA, edgecolor="white",
                  linewidth=1.2, error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    for bar, mm, ee in zip(bars, m, e):
        ax.text(bar.get_x() + bar.get_width() / 2, mm + ee + 0.02, f"{mm:.2f}".replace("0.", "."),
                ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(range(3)); ax.set_xticklabels(["Round 1", "Round 3", "Round 5"])
    ax.set_xlabel("Serial position of that round")
    ax.set_ylabel("Discriminability $d'$")
    ax.set_title("(b) Serial position", color=INK, fontsize=8.5)
    ax.grid(axis="y", zorder=0)

    # (c) choice-consistency gap: consistent rounds vs the inconsistent round
    ax = axes[2]
    for i, (ver, colour, label, hatch) in enumerate(VER):
        g = social[social["verification"] == ver]
        ax.bar(np.arange(2) + (i - 0.5) * 0.34, [g["gap"].mean(), g["gap_inc"].mean()],
               0.34 * 0.92, yerr=[ci95(g["gap"]), ci95(g["gap_inc"])], capsize=3,
               color=colour, edgecolor="white", linewidth=1.2, hatch=hatch, label=label,
               error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    ax.set_xticks(range(2))
    ax.set_xticklabels(["Consistent\nrounds", "Inconsistent\nround"], fontsize=7.5)
    ax.set_ylabel("Choice-consistency gap")
    ax.set_title("(c) Round type × condition", color=INK, fontsize=8.5)
    ax.grid(axis="y", zorder=0)
    fig.tight_layout()
    fig.savefig(FIG / "figure4_inconsistent.png"); plt.close(fig)


# ------------------------------------------------------------------------- Figure 5
def fig5_source(P: pd.DataFrame) -> None:
    order = [("social", "yes", "Social\nverification", BLUE, ""),
             ("social", "no", "Social\nno verification", ORANGE, "///"),
             ("informational", "yes", "Informational\nverification", BLUE, ""),
             ("informational", "no", "Informational\nno verification", ORANGE, "///"),
             ("none", "control", "No-feedback\ncontrol", AQUA, "...")]
    rows = []
    for src, ver, label, colour, hatch in order:
        sub = (P[P["verification"] == "control"] if src == "none" else
               P[(P["ver_source"] == src) & (P["verification"] == ver) & (P["sequence"] == "middle")])
        rows.append(dict(label=f"{label}\n(n = {len(sub)})", m=sub["dprime_overall_drop3"].mean(),
                         e=ci95(sub["dprime_overall_drop3"]), colour=colour, hatch=hatch))
    df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    bars = ax.bar(df["label"], df["m"], 0.62, yerr=df["e"], capsize=3, color=df["colour"],
                  edgecolor="white", linewidth=1.2, hatch=df["hatch"],
                  error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    for bar, row in zip(bars, df.itertuples()):
        ax.text(bar.get_x() + bar.get_width() / 2, row.m + row.e + 0.03,
                f"{row.m:.2f}".replace("0.", "."), ha="center", va="bottom",
                fontsize=7.5, color=INK)
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_ylabel("Overall consolidation $d'$")
    ax.set_ylim(0, float((df["m"] + df["e"]).max()) * 1.25)
    ax.tick_params(axis="x", labelsize=7.5); ax.grid(axis="y", zorder=0)
    fig.tight_layout()
    fig.savefig(FIG / "figure5_source.png"); plt.close(fig)


# ------------------------------------------------------------------------- Figure 6
def fig6_scatter(P: pd.DataFrame) -> None:
    soc = P[P["ver_source"] == "social"].dropna(subset=["srt", "dprime_overall"])
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    rng = np.random.default_rng(7)
    for ver, colour, marker, label in [("yes", BLUE, "o", "Verification"),
                                       ("no", ORANGE, "s", "No verification")]:
        sub = soc[soc["verification"] == ver]
        ax.scatter(sub["srt"] + rng.normal(0, 0.045, len(sub)), sub["dprime_overall"],
                   s=15, color=colour, marker=marker, alpha=0.5, linewidths=0,
                   label=label, zorder=3)
    slope, intercept, r, pval, _ = stats.linregress(soc["srt"], soc["dprime_overall"])
    xs = np.linspace(soc["srt"].min(), soc["srt"].max(), 100)
    ax.plot(xs, intercept + slope * xs, color=INK, linewidth=1.8, zorder=4)
    ax.text(0.03, 0.96, f"r = {r:.2f}".replace("0.", ".") +
            (", p < .001" if pval < 0.001 else f", p = {pval:.3f}".replace("0.", ".")),
            transform=ax.transAxes, va="top", fontsize=8, color=INK)
    ax.set_xlabel("Shared reality with partner (SR-T, 1–7)")
    ax.set_ylabel("Overall consolidation $d'$")
    ax.legend(loc="lower right", fontsize=7.5); ax.grid(zorder=0)
    fig.tight_layout()
    fig.savefig(FIG / "figure6_scatter.png"); plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    P = pd.read_csv(PROC / "v2_participants.csv")
    fig1_trajectory(P); fig2_dprime(P); fig3_endorsement(P)
    fig4_inconsistent(P); fig5_source(P); fig6_scatter(P)
    print("figures written to", FIG)
