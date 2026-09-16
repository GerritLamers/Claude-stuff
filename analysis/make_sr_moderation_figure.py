"""
Figure for the shared-reality moderation analysis: does the five-item SR-T score
condition the verification effect on trait-attribution consolidation?

Follows the conventions in make_figures.py: sans-serif faces, no top/right spines,
recessive grid, 95% CI bands, and a second cue beyond colour on every series.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIG = ROOT / "results" / "figures"

PRIMARY_MOD = "srt_scale"
MODERATORS = ["srt_scale", "srt_end", "srt_T0", "srt_T1", "srt_T3", "srt_T5",
              "epistemic_trust", "relational_motivation"]
LABEL = {"srt_scale": "SR-T scale (5 items)", "srt_end": "Final SR slider",
         "srt_T0": "SR slider, baseline", "srt_T1": "SR slider, after round 1",
         "srt_T3": "SR slider, after round 3", "srt_T5": "SR slider, after round 5",
         "epistemic_trust": "Epistemic trust", "relational_motivation": "Relational motivation"}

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


def fitted_band(d: pd.DataFrame, x: str, y: str, grid: np.ndarray):
    """OLS fit with a 95% mean-prediction band, evaluated on `grid`."""
    model = smf.ols(f"{y} ~ {x}", d).fit()
    pred = model.get_prediction(pd.DataFrame({x: grid})).summary_frame(alpha=0.05)
    return pred["mean"].to_numpy(), pred["mean_ci_lower"].to_numpy(), pred["mean_ci_upper"].to_numpy()


def scatter_panel(ax, data: pd.DataFrame, title: str, rng: np.random.Generator) -> None:
    grid = np.linspace(1, 7, 60)
    for ver, colour, marker, ls in (("yes", BLUE, "o", "-"), ("no", ORANGE, "s", "--")):
        arm = data[data["verification"] == ver].dropna(subset=[PRIMARY_MOD, "dprime_mean"])
        # The moderator is a 7-point scale, so raw points stack; jitter x only.
        jitter = rng.uniform(-0.12, 0.12, len(arm))
        ax.scatter(arm[PRIMARY_MOD] + jitter, arm["dprime_mean"], s=9, alpha=0.30,
                   color=colour, marker=marker, linewidths=0)
        fit, lo, hi = fitted_band(arm, PRIMARY_MOD, "dprime_mean", grid)
        ax.plot(grid, fit, color=colour, lw=1.9, ls=ls, label=f"Verification: {ver}")
        ax.fill_between(grid, lo, hi, color=colour, alpha=0.15, linewidth=0)
    ax.set_xlabel("SR-T scale (1–7)")
    ax.set_ylabel("Consolidation (d′)")
    ax.set_xlim(0.6, 7.4)
    ax.set_title(title, loc="left", color=INK)


def main() -> Path:
    rng = np.random.default_rng(20260916)
    cons = pd.read_csv(PROC / "consolidation_by_roundtype.csv")
    parts = pd.read_csv(PROC / "participants.csv", low_memory=False)
    data = cons.merge(parts[["ResponseId"] + MODERATORS], on="ResponseId",
                      how="left", validate="many_to_one")
    soc = data[data["ver_source"] == "social"]

    fig, axes = plt.subplots(1, 3, figsize=(11.2, 3.7))

    scatter_panel(axes[0], soc[soc["round_type"] == "consistent"],
                  "A  Four consistent rounds", rng)
    axes[0].legend(loc="upper left")
    scatter_panel(axes[1], soc[soc["round_type"] == "odd"],
                  "B  Inconsistent (odd) round", rng)

    # ---- Panel C: standardised interaction across the measure family ----------
    ax = axes[2]
    src = soc[soc["round_type"] == "consistent"]
    betas, los, his = [], [], []
    for m in MODERATORS:
        d = src.dropna(subset=["dprime_mean", m]).copy()
        z = lambda s: (s - s.mean()) / s.std(ddof=1)  # noqa: E731
        d["_y"], d["_m"] = z(d["dprime_mean"]), z(d[m])
        d["ver_e"] = np.where(d["verification"] == "yes", 0.5, -0.5)
        model = smf.ols("_y ~ ver_e * _m + C(sequence)", d).fit()
        ci = model.conf_int().loc["ver_e:_m"]
        betas.append(model.params["ver_e:_m"]); los.append(ci[0]); his.append(ci[1])

    order = np.arange(len(MODERATORS))[::-1]
    for i, m in zip(order, MODERATORS):
        primary = m == PRIMARY_MOD
        colour = BLUE if primary else INK2
        ax.plot([los[MODERATORS.index(m)], his[MODERATORS.index(m)]], [i, i],
                color=colour, lw=2.4 if primary else 1.2, solid_capstyle="round")
        ax.plot(betas[MODERATORS.index(m)], i, marker="D" if primary else "o",
                ms=7 if primary else 5, color=colour, zorder=3)
    ax.axvline(0, color=INK2, lw=0.9, ls=":")
    ax.set_yticks(order, [LABEL[m] for m in MODERATORS])
    # The primary measure has the widest CI; give it room rather than clipping it.
    span = max(his) - min(los)
    ax.set_xlim(min(los) - 0.06 * span, max(his) + 0.06 * span)
    ax.set_xlabel("Standardised interaction\n(verification × moderator)")
    ax.set_title("C  Across the measure family", loc="left", color=INK)
    ax.tick_params(axis="y", length=0)

    for ax in axes[:2]:
        ax.yaxis.grid(True, zorder=0); ax.set_axisbelow(True)
    axes[2].xaxis.grid(True, zorder=0); axes[2].set_axisbelow(True)

    FIG.mkdir(parents=True, exist_ok=True)
    out = FIG / "figure7_sr_moderation.png"
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    print(f"Saved -> {out}")
    return out


if __name__ == "__main__":
    main()
