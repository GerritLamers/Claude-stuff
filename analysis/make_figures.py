"""
Publication figures for the SocVer232 report.

APA conventions: sans-serif faces, no top/right spines, recessive grid, error bars
are 95% CIs, and every series carries a second cue (marker shape or line style) so
identity never rests on colour alone. Categorical hues are the validated
blue/orange/aqua triple, assigned in fixed order.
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
SEQ_ORDER = ["first", "middle", "last"]
SEQ_LABEL = {"first": "Round 1 (first)", "middle": "Round 3 (middle)", "last": "Round 5 (last)"}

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


def ci95(series: pd.Series) -> float:
    s = series.dropna()
    if len(s) < 2:
        return np.nan
    return stats.t.ppf(0.975, len(s) - 1) * s.std(ddof=1) / np.sqrt(len(s))


def load():
    p = pd.read_csv(PROC / "participants.csv", low_memory=False)
    t = pd.read_csv(PROC / "trials.csv", low_memory=False)
    return p, t


# ------------------------------------------------------------------ Figure 1
def fig_trajectory(p: pd.DataFrame) -> Path:
    traj = p[p["srt_T0"].notna()].copy()
    long = traj.melt(
        id_vars=["ResponseId", "verification", "sequence", "inc_pos"],
        value_vars=["srt_T0", "srt_T1", "srt_T3", "srt_T5"],
        var_name="tp", value_name="srt")
    long["round"] = long["tp"].str.replace("srt_T", "").astype(int)

    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.9), sharey=True)
    rounds = [0, 1, 3, 5]
    ctrl = long[long["verification"] == "control"].groupby("round")["srt"].mean()

    for ax, seq in zip(axes, SEQ_ORDER):
        inc = {"first": 1, "middle": 3, "last": 5}[seq]
        for ver, colour, marker, ls, label in [
            ("yes", BLUE, "o", "-", "Verification"),
            ("no", ORANGE, "s", "--", "No verification"),
        ]:
            sub = long[(long["verification"] == ver) & (long["sequence"] == seq)]
            g = sub.groupby("round")["srt"]
            m, e = g.mean().reindex(rounds), g.apply(ci95).reindex(rounds)
            ax.errorbar(range(len(rounds)), m, yerr=e, color=colour, marker=marker,
                        linestyle=ls, linewidth=2, markersize=5, capsize=2.5,
                        elinewidth=0.9, label=label, zorder=3,
                        markeredgecolor="white", markeredgewidth=0.8)
        ax.plot(range(len(rounds)), ctrl.reindex(rounds), color=AQUA, linestyle=":",
                linewidth=2, marker="^", markersize=4.5, label="No-feedback control",
                zorder=2, markeredgecolor="white", markeredgewidth=0.8)

        ax.axvline(rounds.index(inc), color=GRID, linewidth=8, zorder=0)
        ax.set_xticks(range(len(rounds)))
        ax.set_xticklabels(["Pre", "R1", "R3", "R5"])
        ax.set_title(f"Inconsistent: round {inc}", color=INK)
        ax.set_xlabel("Measurement point")
        ax.grid(axis="y", zorder=0)
        ax.set_ylim(0, 100)

    axes[0].set_ylabel("Shared reality (0–100)")
    handles, labels = axes[0].get_legend_handles_labels()
    order = [labels.index(l) for l in ["Verification", "No verification", "No-feedback control"]]
    axes[0].legend([handles[i] for i in order], [labels[i] for i in order],
                   loc="lower left", fontsize=7.2)
    fig.tight_layout()
    out = FIG / "figure1_trajectory.png"
    fig.savefig(out); plt.close(fig)
    return out


# ------------------------------------------------------------------ Figure 2
def fig_dprime(p: pd.DataFrame) -> Path:
    soc = p[p["ver_source"] == "social"]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.2), sharey=True)
    width = 0.34
    x = np.arange(len(SEQ_ORDER))

    for ax, (dv, title) in zip(axes, [
        ("dprime_chosen", "Chosen applicant"),
        ("dprime_notchosen", "Non-chosen applicant"),
    ]):
        for i, (ver, colour, label, hatch) in enumerate([
            ("yes", BLUE, "Verification", ""),
            ("no", ORANGE, "No verification", "///"),
        ]):
            sub = soc[soc["verification"] == ver]
            g = sub.groupby("sequence")["dprime"[:0] + dv]
            m = g.mean().reindex(SEQ_ORDER)
            e = g.apply(ci95).reindex(SEQ_ORDER)
            ax.bar(x + (i - 0.5) * width, m, width * 0.92, yerr=e, capsize=3,
                   color=colour, edgecolor="white", linewidth=1.2, label=label,
                   hatch=hatch, error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
        ax.axhline(0, color=INK2, linewidth=0.8, zorder=2)
        ax.set_xticks(x)
        ax.set_xticklabels([SEQ_LABEL[s].split(" (")[1][:-1].capitalize() for s in SEQ_ORDER])
        ax.set_xlabel("Position of inconsistent round")
        ax.set_title(title, color=INK)
        ax.grid(axis="y", zorder=0)

    axes[0].set_ylabel("Discriminability $d'$")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=8,
               bbox_to_anchor=(0.5, 1.06))
    fig.tight_layout()
    out = FIG / "figure2_dprime.png"
    fig.savefig(out); plt.close(fig)
    return out


# ------------------------------------------------------------------ Figure 3
def fig_conditions(p: pd.DataFrame) -> Path:
    order = [
        ("social", "yes", "Social\nverification"),
        ("social", "no", "Social\nno verification"),
        ("informational", "yes", "Informational\nverification"),
        ("informational", "no", "Informational\nno verification"),
        ("none", "control", "No-feedback\ncontrol"),
    ]
    # Informational arms exist only at the middle position, so restrict the social
    # arms to that position too; this keeps the comparison like-for-like.
    rows = []
    for src, ver, label in order:
        if src == "none":
            sub = p[p["verification"] == "control"]
        else:
            sub = p[(p["ver_source"] == src) & (p["verification"] == ver)
                    & (p["sequence"] == "middle")]
        rows.append(dict(label=label, m=sub["dprime_mean"].mean(),
                         e=ci95(sub["dprime_mean"]), n=len(sub)))
    df = pd.DataFrame(rows)

    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    colours = [BLUE, ORANGE, BLUE, ORANGE, AQUA]
    hatches = ["", "///", "", "///", "..."]
    df["label"] = df.apply(lambda r: f"{r['label']}\n(n = {r['n']})", axis=1)
    bars = ax.bar(df["label"], df["m"], 0.62, yerr=df["e"], capsize=3,
                  color=colours, edgecolor="white", linewidth=1.2, hatch=hatches,
                  error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    for bar, row in zip(bars, df.itertuples()):
        ax.text(bar.get_x() + bar.get_width() / 2, row.m + row.e + 0.03,
                f"{row.m:.2f}".replace("0.", "."), ha="center", va="bottom",
                fontsize=7.5, color=INK)
    ax.set_ylabel("Overall consolidation $d'$")
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.grid(axis="y", zorder=0)
    ax.set_ylim(0, max(df["m"] + df["e"]) * 1.25)
    ax.tick_params(axis="x", labelsize=7.5)
    fig.tight_layout()
    out = FIG / "figure3_conditions.png"
    fig.savefig(out); plt.close(fig)
    return out


# ------------------------------------------------------------------ Figure 4
def fig_endorsement(trials: pd.DataFrame) -> Path:
    tr = trials[trials["ver_source"] == "social"]
    per = (tr.groupby(["ResponseId", "verification", "applicant", "valence"],
                      observed=True)["yes"].mean().reset_index())
    fig, ax = plt.subplots(figsize=(5.6, 3.2))
    cats = [("chosen", "positive"), ("chosen", "negative"),
            ("notchosen", "positive"), ("notchosen", "negative")]
    labels = ["Chosen\npositive", "Chosen\nnegative", "Non-chosen\npositive",
              "Non-chosen\nnegative"]
    x = np.arange(len(cats)); width = 0.34
    for i, (ver, colour, label, hatch) in enumerate([
        ("yes", BLUE, "Verification", ""),
        ("no", ORANGE, "No verification", "///"),
    ]):
        m, e = [], []
        for app, val in cats:
            s = per[(per["verification"] == ver) & (per["applicant"] == app)
                    & (per["valence"] == val)]["yes"]
            m.append(s.mean()); e.append(ci95(s))
        ax.bar(x + (i - 0.5) * width, m, width * 0.92, yerr=e, capsize=3,
               color=colour, edgecolor="white", linewidth=1.2, label=label,
               hatch=hatch, error_kw=dict(elinewidth=0.9, ecolor=INK2), zorder=3)
    ax.axhline(0.5, color=INK2, linewidth=0.8, linestyle=":", zorder=2)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=7.5)
    ax.set_ylabel("Proportion of “yes” responses")
    ax.set_ylim(0, 1)
    ax.legend(loc="upper right", fontsize=7.5)
    ax.grid(axis="y", zorder=0)
    fig.tight_layout()
    out = FIG / "figure4_endorsement.png"
    fig.savefig(out); plt.close(fig)
    return out


# ------------------------------------------------------------------ Figure 5
def fig_scatter(p: pd.DataFrame) -> Path:
    soc = p[(p["ver_source"] == "social")].dropna(subset=["srt_scale", "dprime_mean"])
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for ver, colour, marker, label in [
        ("yes", BLUE, "o", "Verification"),
        ("no", ORANGE, "s", "No verification"),
    ]:
        sub = soc[soc["verification"] == ver]
        rng = np.random.default_rng(7)
        jitter = rng.normal(0, 0.045, len(sub))
        ax.scatter(sub["srt_scale"] + jitter, sub["dprime_mean"], s=15, color=colour,
                   marker=marker, alpha=0.5, linewidths=0, label=label, zorder=3)
    # One regression line across the full sample: the association is the estimand,
    # not a per-group slope.
    xs = np.linspace(soc["srt_scale"].min(), soc["srt_scale"].max(), 100)
    slope, intercept, r, pv, _ = stats.linregress(soc["srt_scale"], soc["dprime_mean"])
    ax.plot(xs, intercept + slope * xs, color=INK, linewidth=1.8, zorder=4)
    ax.text(0.03, 0.96, f"r = {r:.2f}".replace("0.", ".") +
            (", p < .001" if pv < 0.001 else f", p = {pv:.3f}".replace("0.", ".")),
            transform=ax.transAxes, va="top", fontsize=8, color=INK)
    ax.set_xlabel("Shared reality with partner (SR-T, 1–7)")
    ax.set_ylabel("Overall consolidation $d'$")
    ax.legend(loc="lower right", fontsize=7.5)
    ax.grid(zorder=0)
    fig.tight_layout()
    out = FIG / "figure5_scatter.png"
    fig.savefig(out); plt.close(fig)
    return out


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    p, trials = load()
    for fn in (fig_trajectory, fig_dprime, fig_conditions):
        print("wrote", fn(p).name)
    print("wrote", fig_endorsement(trials).name)
    print("wrote", fig_scatter(p).name)


if __name__ == "__main__":
    main()
