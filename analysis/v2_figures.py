"""APA-style figures for the corrected SocVer232 / SV2 analysis."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIG = ROOT / "results" / "v2" / "figures"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 9,
    "axes.labelsize": 9, "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 300, "savefig.dpi": 300, "savefig.bbox": "tight",
    "legend.frameon": False, "axes.linewidth": 0.8,
})
DARK, LIGHT, GREY = "#1a1a1a", "#7f7f7f", "#bdbdbd"
SEQ = ["first", "middle", "last"]
SEQ_LABEL = {"first": "Inconsistent round first", "middle": "Inconsistent round middle",
             "last": "Inconsistent round last"}


def ci95(x: pd.Series) -> float:
    x = x.dropna()
    return stats.t.ppf(0.975, max(len(x) - 1, 1)) * x.std(ddof=1) / np.sqrt(len(x))


def fig1_trajectory(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    control = P[P["ver_source"] == "none"]
    rounds = [0, 1, 3, 5]
    cols = [f"srt_t{r}" for r in rounds]
    ctrl_m = [control[c].mean() for c in cols]

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), sharey=True)
    fig.subplots_adjust(wspace=0.12)
    for ax, seq in zip(axes, SEQ):
        inc = {"first": 1, "middle": 3, "last": 5}[seq]
        ax.axvspan(rounds.index(inc) - 0.32, rounds.index(inc) + 0.32, color=GREY, alpha=0.30, lw=0)
        for ver, marker, colour, ls in [("yes", "o", DARK, "-"), ("no", "s", LIGHT, "-")]:
            g = social[(social["verification"] == ver) & (social["sequence"] == seq)]
            m = [g[c].mean() for c in cols]
            e = [ci95(g[c]) for c in cols]
            ax.errorbar(range(4), m, yerr=e, marker=marker, color=colour, ls=ls,
                        ms=4, lw=1.4, capsize=2.5,
                        label="Verification" if ver == "yes" else "No verification")
        ax.plot(range(4), ctrl_m, marker="^", color=DARK, ls=":", ms=3.5, lw=1.0,
                label="No-feedback control")
        ax.set_xticks(range(4)); ax.set_xticklabels(["Pre", "R1", "R3", "R5"])
        ax.set_title(SEQ_LABEL[seq]); ax.set_ylim(0, 100); ax.set_xlabel("Measurement")
    axes[0].set_ylabel("Shared reality (0–100)")
    axes[0].legend(loc="upper left", fontsize=7.5)
    fig.savefig(FIG / "figure1_trajectory.png"); plt.close(fig)


def fig2_dprime(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.8), sharey=True)
    for ax, dv, title in [(axes[0], "dprime_chosen", "Chosen applicant"),
                          (axes[1], "dprime_notchosen", "Non-chosen applicant")]:
        x = np.arange(3); w = 0.36
        for i, (ver, colour, lab) in enumerate([("yes", DARK, "Verification"),
                                                ("no", LIGHT, "No verification")]):
            g = social[social["verification"] == ver]
            m = [g[g["sequence"] == s][dv].mean() for s in SEQ]
            e = [ci95(g[g["sequence"] == s][dv]) for s in SEQ]
            ax.bar(x + (i - 0.5) * w, m, w, yerr=e, color=colour, edgecolor=DARK,
                   linewidth=0.6, capsize=2.5, label=lab)
        ax.axhline(0, color=DARK, lw=0.8)
        ax.set_xticks(x); ax.set_xticklabels(["First", "Middle", "Last"])
        ax.set_xlabel("Position of the inconsistent round"); ax.set_title(title)
    axes[0].set_ylabel("Discriminability (d′)")
    axes[0].legend(loc="upper right", fontsize=7.5)
    fig.savefig(FIG / "figure2_dprime.png"); plt.close(fig)


def fig3_endorsement(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    cells = [("p_chosen_pos", "Chosen\npositive"), ("p_chosen_neg", "Chosen\nnegative"),
             ("p_notchosen_pos", "Non-chosen\npositive"), ("p_notchosen_neg", "Non-chosen\nnegative")]
    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    x = np.arange(4); w = 0.36
    for i, (ver, colour, lab) in enumerate([("yes", DARK, "Verification"), ("no", LIGHT, "No verification")]):
        g = social[social["verification"] == ver]
        m = [g[c].mean() for c, _ in cells]
        e = [ci95(g[c]) for c, _ in cells]
        ax.bar(x + (i - 0.5) * w, m, w, yerr=e, color=colour, edgecolor=DARK,
               linewidth=0.6, capsize=2.5, label=lab)
    ax.axhline(0.5, color=DARK, ls=":", lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels([l for _, l in cells], fontsize=8)
    ax.set_ylabel("Proportion of “yes” responses"); ax.set_ylim(0, 1)
    ax.legend(fontsize=7.5, loc="upper right")
    fig.savefig(FIG / "figure3_endorsement.png"); plt.close(fig)


def fig4_correction(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8))
    fig.subplots_adjust(wspace=0.42)
    ax = axes[0]
    x = np.arange(2); w = 0.36
    for i, (ver, colour, lab) in enumerate([("yes", DARK, "Verification"), ("no", LIGHT, "No verification")]):
        g = social[social["verification"] == ver]
        m = [g["dprime_overall"].mean(), g["dprime_overall_all5"].mean()]
        e = [ci95(g["dprime_overall"]), ci95(g["dprime_overall_all5"])]
        ax.bar(x + (i - 0.5) * w, m, w, yerr=e, color=colour, edgecolor=DARK,
               linewidth=0.6, capsize=2.5, label=lab)
    ax.set_xticks(x)
    ax.set_xticklabels(["Four consistent\nrounds (corrected)", "All five\nrounds"], fontsize=8)
    ax.set_ylabel("Discriminability (d′)"); ax.legend(fontsize=7.5)
    ax.set_title("Overall consolidation index")

    ax = axes[1]
    T = pd.read_csv(PROC / "v2_trials.csv")
    T = T[T["response_id"].isin(social["response_id"])]
    gap = (T.groupby(["response_id", "consistent_round"])
           .apply(lambda g: g.loc[g["choice_consistent"] == 1, "yes"].mean()
                  - g.loc[g["choice_consistent"] == 0, "yes"].mean(), include_groups=False)
           .rename("gap").reset_index()
           .merge(social[["response_id", "verification"]], on="response_id"))
    x = np.arange(2)
    for i, (ver, colour, lab) in enumerate([("yes", DARK, "Verification"), ("no", LIGHT, "No verification")]):
        g = gap[gap["verification"] == ver]
        m = [g[g["consistent_round"]]["gap"].mean(), g[~g["consistent_round"]]["gap"].mean()]
        e = [ci95(g[g["consistent_round"]]["gap"]), ci95(g[~g["consistent_round"]]["gap"])]
        ax.bar(x + (i - 0.5) * w, m, w, yerr=e, color=colour, edgecolor=DARK,
               linewidth=0.6, capsize=2.5, label=lab)
    ax.set_xticks(x)
    ax.set_xticklabels(["Four consistent\nrounds (retained)", "Inconsistent\nround (dropped)"], fontsize=8)
    ax.set_ylabel("Choice-consistency gap"); ax.set_title("Trials that the correction removes")
    fig.savefig(FIG / "figure4_correction.png"); plt.close(fig)


def fig5_source(P: pd.DataFrame) -> None:
    mid = P[(P["sequence"] == "middle") & (P["ver_source"] != "none")]
    ctrl = P[P["ver_source"] == "none"]
    labels, means, errs, colours = [], [], [], []
    for src, srcname in [("social", "Social"), ("informational", "Informational")]:
        for ver, vername, col in [("yes", "verification", DARK), ("no", "no verification", LIGHT)]:
            g = mid[(mid["ver_source"] == src) & (mid["verification"] == ver)]
            labels.append(f"{srcname}\n{vername}")
            means.append(g["dprime_overall_drop3"].mean()); errs.append(ci95(g["dprime_overall_drop3"]))
            colours.append(col)
    labels.append("No-feedback\ncontrol")
    means.append(ctrl["dprime_overall_drop3"].mean()); errs.append(ci95(ctrl["dprime_overall_drop3"]))
    colours.append(GREY)

    fig, ax = plt.subplots(figsize=(5.2, 2.9))
    ax.bar(range(5), means, 0.62, yerr=errs, color=colours, edgecolor=DARK, linewidth=0.6, capsize=3)
    ax.axhline(ctrl["dprime_overall_drop3"].mean(), color=DARK, ls=":", lw=0.9)
    ax.set_xticks(range(5)); ax.set_xticklabels(labels, fontsize=7.5)
    ax.set_ylabel("Discriminability (d′)")
    fig.savefig(FIG / "figure5_source.png"); plt.close(fig)


def fig6_scatter(P: pd.DataFrame) -> None:
    social = P[P["ver_source"] == "social"]
    fig, ax = plt.subplots(figsize=(4.4, 3.0))
    rng = np.random.default_rng(7)
    for ver, marker, colour, lab in [("yes", "o", DARK, "Verification"), ("no", "s", LIGHT, "No verification")]:
        g = social[social["verification"] == ver]
        ax.scatter(g["srt"] + rng.normal(0, 0.05, len(g)), g["dprime_overall"],
                   s=11, marker=marker, facecolor="none", edgecolor=colour, linewidth=0.7, label=lab)
    f = social[["srt", "dprime_overall"]].dropna()
    b, a = np.polyfit(f["srt"], f["dprime_overall"], 1)
    xs = np.linspace(f["srt"].min(), f["srt"].max(), 50)
    ax.plot(xs, a + b * xs, color=DARK, lw=1.3)
    ax.set_xlabel("Shared reality with the partner (SR-T, 1–7)")
    ax.set_ylabel("Discriminability (d′)"); ax.legend(fontsize=7.5, loc="upper left")
    fig.savefig(FIG / "figure6_scatter.png"); plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    P = pd.read_csv(PROC / "v2_participants.csv")
    fig1_trajectory(P); fig2_dprime(P); fig3_endorsement(P)
    fig4_correction(P); fig5_source(P); fig6_scatter(P)
    print("figures written to", FIG)
