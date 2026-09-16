"""
Assemble the numbers the slide deck needs into data/processed/deck_data.json.

Everything is read from the analysis outputs or recomputed from the processed data,
so no statistic is retyped by hand into analysis/build_deck.js.

Usage: python analysis/build_deck_data.py   (then: node analysis/build_deck.js)
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"

MODERATORS = ["srt_scale", "srt_end", "srt_T0", "srt_T1", "srt_T3", "srt_T5",
              "epistemic_trust", "relational_motivation"]
FAMILY_LABELS = {
    "srt_scale": "SR-T scale (5 items)", "srt_end": "Final SR slider",
    "srt_T0": "SR slider, baseline", "srt_T1": "SR slider, after round 1",
    "srt_T3": "SR slider, after round 3", "srt_T5": "SR slider, after round 5",
    "epistemic_trust": "Epistemic trust", "relational_motivation": "Relational motivation",
}
DPRIME_LABELS = {"dprime_mean": "d′ mean", "dprime_chosen": "d′ chosen",
                 "dprime_notchosen": "d′ not-chosen"}


def z(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std(ddof=1)


def main() -> None:
    roundtype = json.loads((RES / "roundtype_consolidation.json").read_text())
    cons = pd.read_csv(PROC / "consolidation_by_roundtype.csv")
    rounds = pd.read_csv(PROC / "consolidation_by_round.csv")
    parts = pd.read_csv(PROC / "participants.csv", low_memory=False)

    data = cons.merge(parts[["ResponseId"] + MODERATORS], on="ResponseId",
                      how="left", validate="many_to_one")
    soc = data[data["ver_source"] == "social"]
    soc_cons = soc[soc["round_type"] == "consistent"]
    ctrl = data[data["ver_source"] == "none"]

    out: dict = {"family_labels": FAMILY_LABELS}

    # --- Slide 5: effect sizes before and after the restriction ------------------
    keys = list(DPRIME_LABELS)
    out["effect_labels"] = [DPRIME_LABELS[k] for k in keys]
    out["effect_all5"] = [round(roundtype["effect_size_shift"][k]["d_all5"], 3) for k in keys]
    out["effect_consistent"] = [round(roundtype["effect_size_shift"][k]["d_consistent"], 3)
                                for k in keys]

    # --- Slide 6: the gap by arm and round type, against the control baseline ----
    out["gaps"] = {
        ver: {rt: round(float(soc[(soc["verification"] == ver)
                                  & (soc["round_type"] == rt)]["gap"].mean()), 4)
              for rt in ("consistent", "odd")}
        for ver in ("yes", "no")
    }
    out["gaps"]["control"] = round(float(ctrl["gap"].mean()), 4)

    # --- Slide 7: position-matched, same round for both sides -------------------
    r_soc = rounds[rounds["ver_source"] == "social"]
    out["position_matched"] = {
        ver: {str(k): {rt: round(float(r_soc[(r_soc["verification"] == ver)
                                             & (r_soc["hiringTrial"] == k)
                                             & (r_soc["round_type"] == rt)]["gap"].mean()), 4)
                       for rt in ("odd", "consistent")}
              for k in (1, 3, 5)}
        for ver in ("yes", "no")
    }

    # --- Slide 8: within-arm fitted lines, drawn only where each arm has data ----
    grid = list(range(1, 8))
    fit = {"grid": grid}
    for ver in ("yes", "no"):
        arm = soc_cons[soc_cons["verification"] == ver].dropna(
            subset=["srt_scale", "dprime_mean"])
        model = smf.ols("dprime_mean ~ srt_scale", arm).fit()
        lo, hi = float(arm["srt_scale"].min()), float(arm["srt_scale"].max())
        # None outside the observed range: a fitted line has no business being
        # extrapolated into a region of the scale the arm never occupied.
        fit[ver] = dict(
            y=[round(float(model.params["Intercept"]
                           + model.params["srt_scale"] * x), 3) if lo <= x <= hi else None
               for x in grid],
            slope=round(float(model.params["srt_scale"]), 4),
            p=round(float(model.pvalues["srt_scale"]), 4),
            rng=[lo, hi], n=int(len(arm)),
        )
    out["srt_fit"] = fit

    # --- Slide 9: standardised interaction across the measure family ------------
    family = []
    for m in MODERATORS:
        d = soc_cons.dropna(subset=["dprime_mean", m]).copy()
        d["_y"], d["_m"] = z(d["dprime_mean"]), z(d[m])
        d["ver_e"] = np.where(d["verification"] == "yes", 0.5, -0.5)
        model = smf.ols("_y ~ ver_e * _m + C(sequence)", d).fit()
        ci = model.conf_int().loc["ver_e:_m"]
        family.append(dict(m=m, b=round(float(model.params["ver_e:_m"]), 3),
                           lo=round(float(ci[0]), 3), hi=round(float(ci[1]), 3),
                           p=round(float(model.pvalues["ver_e:_m"]), 4)))
    # Ascending, because a horizontal bar chart draws the first category at the bottom.
    out["family"] = sorted(family, key=lambda f: f["b"])

    path = PROC / "deck_data.json"
    path.write_text(json.dumps(out, indent=1))
    print(f"Saved -> {path}")
    for k, v in out["srt_fit"].items():
        if k != "grid":
            print(f"  srt_fit[{k}]: slope = {v['slope']:+.4f}, p = {v['p']:.4f}, "
                  f"range {v['rng']}, n = {v['n']}")


if __name__ == "__main__":
    main()
