"""
Re-analysis of social verification (yes/no) x trait-attribution consolidation,
restricted to the four *pattern-consistent* hiring rounds, and contrasted with
the single inconsistent ("odd") round.

Why this script exists
----------------------
The confirmatory pipeline (run_confirmatory.py, Section 4) scored consolidation
from the Qualtrics-side aggregates TAT_chosen_pos_yes / _n and friends. Those
counters run over all 40 trait-attribution trials, i.e. over all FIVE hiring
rounds. TAT_chosen_pos_n == 10 for every participant, which is 5 rounds x 2
traits. The odd round was therefore pooled in with the four rounds that carried
the assigned verification treatment, diluting the manipulation by 1/5.

Round coding (read off t1..t5_verification, verified against condition/incPos):
    verification = yes  (conditions 1, 2, 3, 7): 4 rounds agree, 1 round disagrees
    verification = no   (conditions 4, 5, 6, 8): 4 rounds disagree, 1 round agrees
    control      (condition 9):                  no feedback in any round
In both treated arms incPos marks the round that breaks the assigned pattern, so
"pattern-consistent rounds" = the four rounds that actually delivered the
manipulation, and the "odd round" is the single deviation. Note that the odd
round delivers the *opposite* treatment to the one the participant was assigned,
which is what makes the contrast in Section C informative.

Trial counts per participant:
    pattern-consistent rounds: 4 rounds x 2 traits =  8 trials per applicant x valence cell
    odd round:                 1 round  x 2 traits =  2 trials per applicant x valence cell

A note on comparing d' across round types
-----------------------------------------
The Hautus log-linear correction (y + 0.5) / (n + 1) shrinks d' toward zero more
strongly when n is small, so an 8-trial d' and a 2-trial d' are NOT on a common
scale: a participant who endorses every choice-consistent trait scores d' = 3.18
over the consistent rounds but only d' = 1.93 over the odd round, purely as an
artefact of trial count. Two precautions follow.

  1. The re-run of the primary design (Section B) uses the pooled 8-trial d'.
     Trial count is constant across every cell there, so the shrinkage is a
     constant and cannot masquerade as an effect.
  2. The round-type contrast (Section C) is scored on the endorsement gap,
     P(yes | choice-consistent trait) - P(yes | choice-inconsistent trait). It is
     a difference of proportions, so it is on the same scale at any trial count.
     With two trials per cell the corrected rate can only be 1/6, 1/2 or 5/6, so
     z is exactly 1.9348 * (proportion - 1/2) and the trial-count-matched d' is
     exactly 1.9348 * gap (asserted in the code below). Reporting both would be
     reporting one test twice, so the gap is reported and its d' equivalent given
     as a rescaling.

Section D re-tests the contrast on the raw binary responses with a GEE logistic
model, which involves no aggregation or correction at all and is the one
genuinely independent check.

Outputs: results/roundtype_consolidation.json, tidy per-participant scores in
data/processed/, and a printed APA-style log.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from scipy.stats import norm

from stats_helpers import (
    apa_p, clean_term, cohens_d, cohens_dz, descriptives, mixed_2level, type3_anova,
)

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"
SEQ_ORDER = ["first", "middle", "last"]

DPRIME_COLS = ["dprime_chosen", "dprime_notchosen", "dprime_mean"]
# z(5/6) - z(1/6): the full width of the corrected d' scale when a cell holds 2 trials.
TWO_TRIAL_SLOPE = 2 * norm.ppf(2.5 / 3)


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def sub(title: str) -> None:
    print(f"\n--- {title} ---")


def loglinear(yes: float, n: float) -> float:
    return (yes + 0.5) / (n + 1)


def seq_cat(s: pd.Series) -> pd.Categorical:
    """Sequence as an ordered categorical with only the levels actually present.

    Retained unused levels make the design matrix rank-deficient, which inflates
    numerator df in OLS and yields NaN standard errors in GEE.
    """
    return pd.Categorical(s.astype(object), categories=[c for c in SEQ_ORDER if c in set(s)])


def load_trials() -> pd.DataFrame:
    tr = pd.read_csv(PROC / "trials.csv")
    tr["round_type"] = np.where(
        tr["inc_pos"].isna(), "control",
        np.where(tr["hiringTrial"] == tr["inc_pos"], "odd", "consistent"),
    )
    return tr


def sdt_from_counts(g: pd.DataFrame) -> pd.Series:
    """Signal-detection indices for one participant x round-set, choice-consistency coding.

    Hit/false-alarm pairs are taken within each applicant: for the chosen applicant a
    'hit' is endorsing a positive trait and a false alarm endorsing a negative one; for
    the rejected applicant the valences swap. d' is therefore the sharpness of the
    valence split the participant applies to that applicant.
    """
    def count(chosen: bool, valence: str) -> tuple[float, float]:
        cell = g[(g["chosen"] == chosen) & (g["valence"] == valence)]
        return float(cell["yes"].sum()), float(len(cell))

    cp_y, cp_n = count(True, "positive")
    cn_y, cn_n = count(True, "negative")
    np_y, np_n = count(False, "positive")
    nn_y, nn_n = count(False, "negative")
    if min(cp_n, cn_n, np_n, nn_n) == 0:
        return pd.Series(dtype=float)

    hit_c, fa_c = loglinear(cp_y, cp_n), loglinear(cn_y, cn_n)
    hit_nc, fa_nc = loglinear(nn_y, nn_n), loglinear(np_y, np_n)
    d_c = norm.ppf(hit_c) - norm.ppf(fa_c)
    d_nc = norm.ppf(hit_nc) - norm.ppf(fa_nc)

    cc_rate = (cp_y + nn_y) / (cp_n + nn_n)
    ic_rate = (cn_y + np_y) / (cn_n + np_n)

    return pd.Series({
        "dprime_chosen": d_c,
        "dprime_notchosen": d_nc,
        "dprime_mean": (d_c + d_nc) / 2,
        "criterion_chosen": -0.5 * (norm.ppf(hit_c) + norm.ppf(fa_c)),
        "criterion_notchosen": -0.5 * (norm.ppf(hit_nc) + norm.ppf(fa_nc)),
        "cc_rate": cc_rate,
        "ic_rate": ic_rate,
        "gap": cc_rate - ic_rate,
        "n_trials": float(len(g)),
    })


def score(tr: pd.DataFrame, extra_keys: list[str]) -> pd.DataFrame:
    keys = ["ResponseId", "condition", "verification", "ver_source", "sequence"] + extra_keys
    out = tr.groupby(keys, observed=True).apply(sdt_from_counts, include_groups=False)
    return out.reset_index()


def report_anova(table: pd.DataFrame, label: str, drop_intercept: bool = True) -> list[dict]:
    sub(label)
    rows = []
    if drop_intercept:
        table = table[table["term"] != "Intercept"]
    for _, r in table.iterrows():
        name = "grand mean (round-type shift)" if r["term"] == "Intercept" else clean_term(r["term"])
        print(f"  {name:<40s} F({r['df1']}, {r['df2']}) = {r['F']:6.2f}, "
              f"{apa_p(r['p'])}, eta2p = {r['eta2p']:.3f} "
              f"[{r['ci_low']:.3f}, {r['ci_high']:.3f}]")
        rows.append(dict(term=name, df1=int(r["df1"]), df2=int(r["df2"]),
                         F=float(r["F"]), p=float(r["p"]), eta2p=float(r["eta2p"]),
                         ci_low=float(r["ci_low"]), ci_high=float(r["ci_high"])))
    return rows


def ttest_report(a, b, label: str, indent: str = "  ",
                 names: tuple[str, str] = ("yes", "no")) -> dict:
    a = np.asarray(a, float); a = a[~np.isnan(a)]
    b = np.asarray(b, float); b = b[~np.isnan(b)]
    res = stats.ttest_ind(a, b, equal_var=False)
    d = cohens_d(a, b)
    p_one = res.pvalue / 2 if res.statistic > 0 else 1 - res.pvalue / 2
    print(f"{indent}{label}: {names[0]} M = {a.mean():.3f} (SD = {a.std(ddof=1):.3f}, n = {len(a)}), "
          f"{names[1]} M = {b.mean():.3f} (SD = {b.std(ddof=1):.3f}, n = {len(b)}), "
          f"t({res.df:.1f}) = {res.statistic:.2f}, {apa_p(res.pvalue)} "
          f"(one-tailed {apa_p(p_one)}), d = {d['d']:.2f} "
          f"[{d['ci_low']:.2f}, {d['ci_high']:.2f}]")
    return dict(label=label, m1=float(a.mean()), sd1=float(a.std(ddof=1)), n1=int(len(a)),
                m2=float(b.mean()), sd2=float(b.std(ddof=1)), n2=int(len(b)),
                t=float(res.statistic), df=float(res.df), p=float(res.pvalue),
                p_one_tailed=float(p_one), d=d["d"], d_low=d["ci_low"], d_high=d["ci_high"])


def paired_report(x, y, label: str, indent: str = "  ") -> dict:
    x = np.asarray(x, float); y = np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    res = stats.ttest_rel(x, y)
    dz = cohens_dz(x - y)
    print(f"{indent}{label}: odd M = {x.mean():.3f} (SD = {x.std(ddof=1):.3f}), "
          f"consistent M = {y.mean():.3f} (SD = {y.std(ddof=1):.3f}), "
          f"diff = {(x - y).mean():+.3f}, t({len(x) - 1}) = {res.statistic:.2f}, "
          f"{apa_p(res.pvalue)}, dz = {dz['dz']:.2f} [{dz['ci_low']:.2f}, {dz['ci_high']:.2f}]")
    return dict(label=label, n=int(len(x)), m_odd=float(x.mean()), sd_odd=float(x.std(ddof=1)),
                m_consistent=float(y.mean()), sd_consistent=float(y.std(ddof=1)),
                m_diff=float((x - y).mean()), t=float(res.statistic), df=int(len(x) - 1),
                p=float(res.pvalue), dz=dz["dz"], dz_low=dz["ci_low"], dz_high=dz["ci_high"])


def one_sample(x, label: str, indent: str = "    ") -> dict:
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    res = stats.ttest_1samp(x, 0)
    dz = cohens_dz(x)
    print(f"{indent}{label:<24s} M = {x.mean():.3f} (SD = {x.std(ddof=1):.3f}, n = {len(x)}), "
          f"t({len(x) - 1}) = {res.statistic:.2f}, {apa_p(res.pvalue)}, "
          f"dz = {dz['dz']:.2f} [{dz['ci_low']:.2f}, {dz['ci_high']:.2f}]")
    return dict(label=label, n=int(len(x)), m=float(x.mean()), sd=float(x.std(ddof=1)),
                t=float(res.statistic), df=int(len(x) - 1), p=float(res.pvalue),
                dz=dz["dz"], dz_low=dz["ci_low"], dz_high=dz["ci_high"])


def gee_logistic(data: pd.DataFrame, formula: str, label: str) -> list[dict]:
    """Population-averaged trial-level logistic model, clustered on participant.

    Preferred over any aggregated index for the odd round: it uses the raw binary
    responses, so the two-trial cells contribute their actual information rather
    than a heavily corrected point estimate.
    """
    sub(label)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = smf.gee(formula, groups="ResponseId", data=data,
                        family=sm.families.Binomial(),
                        cov_struct=sm.cov_struct.Exchangeable()).fit()
    rows = []
    for term in model.params.index:
        b, se, z, p = (model.params[term], model.bse[term],
                       model.tvalues[term], model.pvalues[term])
        print(f"  {term:<44s} b = {b:+.3f} (SE = {se:.3f}), z = {z:+.2f}, {apa_p(p)}, "
              f"OR = {np.exp(b):.2f}")
        rows.append(dict(term=term, b=float(b), se=float(se), z=float(z), p=float(p),
                         odds_ratio=float(np.exp(b))))
    return rows


def main() -> None:
    RES.mkdir(exist_ok=True)
    results: dict = {}
    trials = load_trials()
    participants = pd.read_csv(PROC / "participants.csv", low_memory=False)

    # ================================================================== A. audit
    section("A. AUDIT: DID THE ORIGINAL CONSOLIDATION ANALYSIS EXCLUDE THE ODD ROUND?")
    n_per_cell = sorted(participants["TAT_chosen_pos_n"].dropna().unique())
    recon = (trials[trials["chosen"] & (trials["valence"] == "positive")]
             .groupby("ResponseId")["yes"].agg(["sum", "count"]))
    check = participants.set_index("ResponseId")[
        ["TAT_chosen_pos_yes", "TAT_chosen_pos_n"]].join(recon)
    matches = bool((check["sum"] == check["TAT_chosen_pos_yes"]).all()
                   and (check["count"] == check["TAT_chosen_pos_n"]).all())
    print(f"\n  Denominator TAT_chosen_pos_n takes the value(s): {n_per_cell}")
    print("  5 hiring rounds x 2 traits = 10, so the counter spans every round.")
    print(f"  Reconstructing it from all 5 rounds of trial data reproduces it exactly: {matches}")
    print("\n  VERDICT: the confirmatory d' was computed over all five rounds. The four")
    print("  pattern-consistent rounds were NOT isolated; the odd round contributed 1/5")
    print("  of every cell. Everything below re-runs the analysis with that fixed.")
    results["audit"] = dict(tat_n_values=[float(v) for v in n_per_cell],
                            reconstruction_matches_all5=matches,
                            original_restricted_to_consistent=False)

    counts = (trials.groupby(["round_type", "applicant", "valence"], observed=True).size()
              / trials.groupby("round_type", observed=True)["ResponseId"].nunique())
    print("\n  Trials per participant per cell, by round type:")
    print("    " + counts.round(2).to_string().replace("\n", "\n    "))
    results["trials_per_cell"] = {str(k): float(v) for k, v in counts.items()}

    # ============================================== scoring for everything below
    pooled = score(trials, ["round_type"])
    rounds = score(trials, ["hiringTrial", "round_type"])

    soc = pooled[pooled["ver_source"] == "social"]
    soc_cons = soc[soc["round_type"] == "consistent"].copy()
    soc_cons["sequence"] = seq_cat(soc_cons["sequence"])
    soc_odd = soc[soc["round_type"] == "odd"]

    info = pooled[pooled["ver_source"] == "informational"]
    info_cons = info[info["round_type"] == "consistent"]
    info_odd = info[info["round_type"] == "odd"]
    ctrl = pooled[pooled["ver_source"] == "none"]

    # ================================= B. primary design, consistent rounds only
    section("B. PRIMARY DESIGN RE-RUN ON THE FOUR PATTERN-CONSISTENT ROUNDS ONLY")
    print("\n  Social-verification conditions (1-6), 2 (verification) x 3 (sequence) x 2 (applicant).")
    print("  d' scored from the 8 trials per applicant x valence cell that carried the treatment.")

    sub("Descriptives, consistent rounds only")
    desc = (soc_cons.groupby(["verification", "sequence"], observed=True)[DPRIME_COLS + ["gap"]]
            .agg(["mean", "std", "count"]).round(3))
    print(desc.to_string())
    results["consistent_desc"] = descriptives(
        soc_cons, "dprime_mean", ["verification", "sequence"]).to_dict("records")

    mixed = mixed_2level(soc_cons, "dprime_chosen", "dprime_notchosen",
                         ["verification", "sequence"])
    results["primary_anova_consistent"] = report_anova(
        mixed["table"], "Mixed ANOVA on d', consistent rounds (within factor = applicant)")

    sub("Main effect of social verification, consistent rounds only")
    results["ver_effect_consistent"] = {
        dv: ttest_report(soc_cons.loc[soc_cons["verification"] == "yes", dv],
                         soc_cons.loc[soc_cons["verification"] == "no", dv], dv)
        for dv in DPRIME_COLS + ["gap", "cc_rate", "ic_rate"]
    }

    sub("Same test on all five rounds (the original scoring), for comparison")
    orig = participants[participants["ver_source"] == "social"]
    results["ver_effect_all5"] = {
        dv: ttest_report(orig.loc[orig["verification"] == "yes", dv],
                         orig.loc[orig["verification"] == "no", dv], dv)
        for dv in DPRIME_COLS
    }

    sub("Effect-size shift from dropping the odd round (d, verification yes - no)")
    shift = {}
    for dv in DPRIME_COLS:
        a = results["ver_effect_all5"][dv]["d"]
        b = results["ver_effect_consistent"][dv]["d"]
        print(f"  {dv:<20s} all 5 rounds d = {a:+.3f}   consistent only d = {b:+.3f}   "
              f"change = {b - a:+.3f} ({100 * (b - a) / abs(a):+.1f}%)")
        shift[dv] = dict(d_all5=a, d_consistent=b, change=b - a)
    results["effect_size_shift"] = shift

    sub("Sequence contrasts on dprime_mean, consistent rounds (collapsing over verification)")
    results["sequence_contrasts_consistent"] = {
        f"{a} vs {b}": ttest_report(soc_cons.loc[soc_cons["sequence"] == a, "dprime_mean"],
                                    soc_cons.loc[soc_cons["sequence"] == b, "dprime_mean"],
                                    f"{a} vs {b}", names=(a, b))
        for a, b in [("first", "last"), ("first", "middle"), ("middle", "last")]
    }

    sub("Simple effects of verification within each sequence position, consistent rounds")
    results["simple_effects_consistent"] = {}
    for s in SEQ_ORDER:
        cell = soc_cons[soc_cons["sequence"] == s]
        results["simple_effects_consistent"][s] = ttest_report(
            cell.loc[cell["verification"] == "yes", "dprime_mean"],
            cell.loc[cell["verification"] == "no", "dprime_mean"], s)

    sub("Informational verification conditions (7-8), consistent rounds only")
    results["ver_effect_informational_consistent"] = {
        dv: ttest_report(info_cons.loc[info_cons["verification"] == "yes", dv],
                         info_cons.loc[info_cons["verification"] == "no", dv], dv)
        for dv in DPRIME_COLS + ["gap"]
    }

    sub("No-feedback control (condition 9); all five of its rounds are untreated")
    for dv in DPRIME_COLS + ["gap"]:
        v = ctrl[dv]
        print(f"  {dv:<20s} M = {v.mean():.3f} (SD = {v.std(ddof=1):.3f}, n = {len(v)})")
    results["control_desc"] = {dv: dict(m=float(ctrl[dv].mean()),
                                        sd=float(ctrl[dv].std(ddof=1)), n=int(len(ctrl)))
                               for dv in DPRIME_COLS + ["gap"]}

    # ======================================== C. contrast with the odd round
    section("C. CONTRAST: CONSOLIDATION ON THE INCONSISTENT (ODD) ROUND")
    print("\n  Round type is within-participant: each treated participant contributes one")
    print("  estimate from the four pattern-consistent rounds and one from the odd round.")
    print("  The odd round delivers the OPPOSITE treatment to the assigned one: it is the")
    print("  disconfirming round when verification = yes, and the single confirming round")
    print("  when verification = no. A crossover is therefore the prediction.")

    # Scale identity: at 2 trials per cell the corrected rate is 1/6, 1/2 or 5/6, so
    # z is linear in the proportion and d' is a fixed multiple of the gap. Asserted
    # rather than described, so the claim cannot drift away from the code.
    per_round_max_dev = float(
        (rounds["dprime_mean"] - TWO_TRIAL_SLOPE * rounds["gap"]).abs().max())
    assert per_round_max_dev < 1e-12, per_round_max_dev
    print(f"\n  Scale identity check: within a single round, dprime_mean == "
          f"{TWO_TRIAL_SLOPE:.4f} x gap (max deviation {per_round_max_dev:.1e}).")
    print("  The trial-count-matched d' is therefore the endorsement gap rescaled, and")
    print("  the two would be the same test. The gap is reported below; multiply by")
    print(f"  {TWO_TRIAL_SLOPE:.4f} for the d' equivalent.")
    results["two_trial_scale_identity"] = dict(slope=float(TWO_TRIAL_SLOPE),
                                               max_abs_deviation=per_round_max_dev)

    treated = pooled[pooled["ver_source"].isin(["social", "informational"])]
    wide = (treated.pivot_table(index=["ResponseId", "verification", "ver_source", "sequence"],
                                columns="round_type", values=["gap", "cc_rate", "ic_rate"],
                                observed=True).dropna())
    wide.columns = [f"{a}__{b}" for a, b in wide.columns]
    wide = wide.reset_index()
    w_soc = wide[wide["ver_source"] == "social"].copy()
    w_soc["sequence"] = seq_cat(w_soc["sequence"])

    sub("Within-participant: odd round vs the four consistent rounds (social)")
    results["roundtype_within"] = {}
    for ver in ["yes", "no"]:
        cell = w_soc[w_soc["verification"] == ver]
        print(f"\n  verification = {ver} (n = {len(cell)}):")
        for dv in ["gap", "cc_rate", "ic_rate"]:
            r = paired_report(cell[f"{dv}__odd"], cell[f"{dv}__consistent"], dv, indent="    ")
            if dv == "gap":
                print(f"      d' equivalent: odd {r['m_odd'] * TWO_TRIAL_SLOPE:.3f} vs "
                      f"consistent {r['m_consistent'] * TWO_TRIAL_SLOPE:.3f}")
            results["roundtype_within"][f"{dv}|{ver}"] = r

    w_soc["_shift"] = w_soc["gap__odd"] - w_soc["gap__consistent"]
    tbl, _ = type3_anova(w_soc, "_shift ~ C(verification, Sum) * C(sequence, Sum)")
    results["roundtype_shift_anova"] = report_anova(
        tbl, "Round-type shift in the gap (odd - consistent) ~ verification x sequence",
        drop_intercept=False)

    sub("Is consolidation present at all on the odd round? (gap vs 0)")
    results["odd_round_vs_zero"] = {}
    for ver in ["yes", "no"]:
        cell = w_soc[w_soc["verification"] == ver]
        print(f"  verification = {ver}:")
        results["odd_round_vs_zero"][f"odd|{ver}"] = one_sample(cell["gap__odd"], "odd round")
        results["odd_round_vs_zero"][f"consistent|{ver}"] = one_sample(
            cell["gap__consistent"], "consistent rounds")

    sub("Odd-round consolidation benchmarked against the no-feedback control")
    print("  The control never received feedback, so its gap is the untreated baseline.")
    print("  The gap is a difference of proportions, so it is comparable across trial counts.")
    results["odd_vs_control"] = {}
    for ver in ["yes", "no"]:
        results["odd_vs_control"][f"odd {ver} vs control"] = ttest_report(
            soc_odd.loc[soc_odd["verification"] == ver, "gap"], ctrl["gap"],
            f"odd round, verification = {ver}, vs control",
            names=(f"odd-{ver}", "control"))
    for ver in ["yes", "no"]:
        results["odd_vs_control"][f"consistent {ver} vs control"] = ttest_report(
            soc_cons.loc[soc_cons["verification"] == ver, "gap"], ctrl["gap"],
            f"consistent rounds, verification = {ver}, vs control",
            names=(f"cons-{ver}", "control"))

    sub("Crossover test: the verification effect measured on each round type")
    print("  On the consistent rounds the yes group got confirmation and the no group")
    print("  disconfirmation; on the odd round those roles swap. If verification drives")
    print("  consolidation, the between-condition difference should shrink or reverse.")
    results["ver_effect_by_roundtype"] = {}
    for dv in ["gap"]:
        results["ver_effect_by_roundtype"][f"{dv}|consistent"] = ttest_report(
            soc_cons.loc[soc_cons["verification"] == "yes", dv],
            soc_cons.loc[soc_cons["verification"] == "no", dv], f"{dv}, consistent rounds")
        results["ver_effect_by_roundtype"][f"{dv}|odd"] = ttest_report(
            soc_odd.loc[soc_odd["verification"] == "yes", dv],
            soc_odd.loc[soc_odd["verification"] == "no", dv], f"{dv}, odd round")
    print("\n  Informational conditions, same crossover:")
    results["ver_effect_by_roundtype"]["gap|consistent_info"] = ttest_report(
        info_cons.loc[info_cons["verification"] == "yes", "gap"],
        info_cons.loc[info_cons["verification"] == "no", "gap"], "gap, consistent rounds",
        indent="    ")
    results["ver_effect_by_roundtype"]["gap|odd_info"] = ttest_report(
        info_odd.loc[info_odd["verification"] == "yes", "gap"],
        info_odd.loc[info_odd["verification"] == "no", "gap"], "gap, odd round", indent="    ")

    sub("Position-matched test: the same hiring round, odd for some participants")
    print("  The shift above is confounded with serial position, because `sequence` IS the")
    print("  position of the odd round: the odd-round estimate always comes from round 1, 3")
    print("  or 5, while the consistent estimate averages the other four. This test removes")
    print("  the confound by holding position fixed. For round k and verification group v,")
    print("  it compares participants assigned inc_pos = k (for whom round k is the odd one)")
    print("  against participants in the same group assigned inc_pos != k (for whom round k")
    print("  carried the assigned treatment). Both sides are single-round, 2-trials-per-cell")
    print("  estimates, so they need no trial-count adjustment.")
    r_soc = rounds[rounds["ver_source"] == "social"]
    results["position_matched"] = {}
    for ver in ["yes", "no"]:
        print(f"\n  verification = {ver}:")
        for k in (1, 3, 5):
            at_k = r_soc[(r_soc["verification"] == ver) & (r_soc["hiringTrial"] == k)]
            results["position_matched"][f"round{k}|{ver}"] = ttest_report(
                at_k.loc[at_k["round_type"] == "odd", "gap"],
                at_k.loc[at_k["round_type"] == "consistent", "gap"],
                f"round {k}", indent="    ", names=("odd", "consistent"))

    sub("Consolidation by serial position of the hiring round and by round type")
    serial = (rounds[rounds["ver_source"] == "social"]
              .groupby(["hiringTrial", "round_type", "verification"], observed=True)["gap"]
              .agg(["mean", "std", "count"]).round(3))
    print(serial.to_string())
    results["serial_by_roundtype"] = serial.reset_index().to_dict("records")

    # ---- D. trial-level GEE ----------------------------------------------------
    section("D. TRIAL-LEVEL CONFIRMATION (GEE LOGISTIC, CLUSTERED ON PARTICIPANT)")
    print("\n  Models the raw yes/no endorsements, so the two-trial odd-round cells")
    print("  contribute their actual information instead of a corrected point estimate.")
    print("  This is the one check that shares no machinery with the aggregated indices.")
    tr_soc = trials[trials["ver_source"] == "social"].copy()
    tr_soc["cc"] = tr_soc["choice_consistent"]
    tr_soc["ver"] = pd.Categorical(tr_soc["verification"], categories=["no", "yes"])
    tr_soc["rt"] = pd.Categorical(tr_soc["round_type"], categories=["consistent", "odd"])
    tr_soc["seq"] = seq_cat(tr_soc["sequence"])

    results["gee_consistent_only"] = gee_logistic(
        tr_soc[tr_soc["round_type"] == "consistent"],
        "yes ~ cc * ver * seq",
        "Consistent rounds only: yes ~ choice-consistency x verification x sequence")
    print("  The cc:ver term is the manipulation effect on consolidation.")

    results["gee_roundtype"] = gee_logistic(
        tr_soc, "yes ~ cc * ver * rt",
        "Both round types: yes ~ choice-consistency x verification x round type")
    print("  cc:ver[T.yes] is the verification effect on the consistent rounds;")
    print("  cc:ver[T.yes]:rt[T.odd] is how much of it the odd round undoes.")

    with open(RES / "roundtype_consolidation.json", "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    pooled.to_csv(PROC / "consolidation_by_roundtype.csv", index=False)
    rounds.to_csv(PROC / "consolidation_by_round.csv", index=False)
    print(f"\nSaved -> {RES / 'roundtype_consolidation.json'}")
    print(f"Saved -> {PROC / 'consolidation_by_roundtype.csv'}")
    print(f"Saved -> {PROC / 'consolidation_by_round.csv'}")


if __name__ == "__main__":
    main()
