"""
Feasibility / analysis script for the SV2 social-verification x sequence experiment.

Design (conditions 1-9, from the `condition`/`ver`/`verSource`/`incPos` columns):
    1-6: 2 (social verification: yes/no) x 3 (inconsistency position: first/middle/last)
    7-8: informational verification (yes/no), inconsistency at middle position only
    9:   true control, no verification/feedback at all

DV: Trait Attribution Task (TAT). Participants give yes/no responses to positive and
negative traits for both the chosen and non-chosen applicant. Following the exploratory
"choice-consistency" discriminability analysis in Masi et al. (2026, JESP), Section 7.1.3,
sensitivity (d') is computed separately per participant for the chosen and the non-chosen
applicant:

    d'_chosen    = z(HitRate)  - z(FARate),  Hit = "yes" to a POSITIVE trait on the chosen
                                              applicant, FA = "yes" to a NEGATIVE trait on
                                              the chosen applicant
    d'_notchosen = z(HitRate)  - z(FARate),  Hit = "yes" to a NEGATIVE trait on the
                                              non-chosen applicant, FA = "yes" to a POSITIVE
                                              trait on the non-chosen applicant

Higher d' = stronger choice-consistent (positive-to-chosen / negative-to-rejected) trait
attribution, i.e. more impression consolidation.

Hit/FA rates are corrected with the Hautus (1995) log-linear rule ((yes+0.5)/(n+1)) before
the z-transform, since with only 10 trials per cell, 0/10 and 10/10 rates are common and
z(0)/z(1) are undefined. This is the same correction used by default in the R `psycho`
package (Makowski, 2018), which the source paper used for its own d' computations.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pingouin as pg
import statsmodels.formula.api as smf
from scipy.stats import norm

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "SV2_qualtrics_export.csv"

CONDITION_MAP = {
    1: dict(verification="yes", ver_source="social", sequence="first"),
    2: dict(verification="yes", ver_source="social", sequence="middle"),
    3: dict(verification="yes", ver_source="social", sequence="last"),
    4: dict(verification="no", ver_source="social", sequence="first"),
    5: dict(verification="no", ver_source="social", sequence="middle"),
    6: dict(verification="no", ver_source="social", sequence="last"),
    7: dict(verification="yes", ver_source="informational", sequence="middle"),
    8: dict(verification="no", ver_source="informational", sequence="middle"),
    9: dict(verification="none", ver_source="none", sequence="none"),
}


def load_data(path: Path = DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, skiprows=[1, 2])
    return df


def apply_exclusions(df: pd.DataFrame) -> pd.DataFrame:
    n0 = len(df)
    df = df[df["Finished"] == True]  # noqa: E712
    df = df[df["AttentionCheck2"] == "Strongly agree"]
    df = df[df["Q_Suspicion2"].isin(["Yes, completely", "Mostly yes"])]
    print(f"Exclusions: {n0} -> {len(df)} participants retained "
          f"(unfinished, failed attention check, or did not believe the partner was real).")
    return df.copy()


def map_conditions(df: pd.DataFrame) -> pd.DataFrame:
    cond = df["condition"].map(CONDITION_MAP).apply(pd.Series)
    return pd.concat([df.reset_index(drop=True), cond.reset_index(drop=True)], axis=1)


def loglinear_rate(yes: pd.Series, n: pd.Series) -> pd.Series:
    return (yes + 0.5) / (n + 1)


def compute_dprime(df: pd.DataFrame) -> pd.DataFrame:
    hit_chosen = loglinear_rate(df["TAT_chosen_pos_yes"], df["TAT_chosen_pos_n"])
    fa_chosen = loglinear_rate(df["TAT_chosen_neg_yes"], df["TAT_chosen_neg_n"])
    hit_notchosen = loglinear_rate(df["TAT_notchosen_neg_yes"], df["TAT_notchosen_neg_n"])
    fa_notchosen = loglinear_rate(df["TAT_notchosen_pos_yes"], df["TAT_notchosen_pos_n"])

    df = df.copy()
    df["dprime_chosen"] = norm.ppf(hit_chosen) - norm.ppf(fa_chosen)
    df["dprime_notchosen"] = norm.ppf(hit_notchosen) - norm.ppf(fa_notchosen)
    return df


def to_long(df: pd.DataFrame, subject_col: str = "ResponseId") -> pd.DataFrame:
    long_df = df.melt(
        id_vars=[subject_col, "condition", "verification", "ver_source", "sequence"],
        value_vars=["dprime_chosen", "dprime_notchosen"],
        var_name="applicant",
        value_name="dprime",
    )
    long_df["applicant"] = long_df["applicant"].map(
        {"dprime_chosen": "chosen", "dprime_notchosen": "notchosen"}
    )
    return long_df.dropna(subset=["dprime"])


def run_primary_model(long_df: pd.DataFrame) -> None:
    """Core 2 (social verification) x 3 (sequence) x 2 (applicant, within) design."""
    core = long_df[
        (long_df["ver_source"] == "social") & (long_df["sequence"] != "none")
    ].copy()
    print("\n=== Cell sizes: primary 2 (verification) x 3 (sequence) design ===")
    print(
        core.drop_duplicates("ResponseId")
        .groupby(["verification", "sequence"])
        .size()
        .unstack(fill_value=0)
    )
    if core["ResponseId"].nunique() < 12:
        print("Too few participants for a stable model fit; skipping mixedlm (feasibility "
              "note only).")
        return
    core["sequence"] = pd.Categorical(core["sequence"], categories=["first", "middle", "last"])
    model = smf.mixedlm(
        "dprime ~ C(verification) * C(sequence) * C(applicant)",
        data=core,
        groups=core["ResponseId"],
    )
    result = model.fit()
    print("\n=== Primary model: dprime ~ verification * sequence * applicant (mixedlm) ===")
    print(result.summary())


def run_source_comparison(long_df: pd.DataFrame) -> None:
    """Social vs. informational verification, at the shared middle position (conds 2,5,7,8)."""
    sub = long_df[(long_df["sequence"] == "middle") & (long_df["ver_source"] != "none")].copy()
    print("\n=== Cell sizes: verification-source comparison (middle position only) ===")
    print(
        sub.drop_duplicates("ResponseId")
        .groupby(["verification", "ver_source"])
        .size()
        .unstack(fill_value=0)
    )
    if sub["ResponseId"].nunique() < 8:
        print("Too few participants for a stable model fit; skipping mixedlm (feasibility "
              "note only).")
        return
    model = smf.mixedlm(
        "dprime ~ C(verification) * C(ver_source) * C(applicant)",
        data=sub,
        groups=sub["ResponseId"],
    )
    result = model.fit()
    print("\n=== Verification-source model: dprime ~ verification * ver_source * applicant ===")
    print(result.summary())


def run_control_comparison(long_df: pd.DataFrame) -> None:
    """Condition 9 (no verification/feedback at all) vs. every other condition, pooled."""
    df = long_df.copy()
    df["is_control"] = np.where(df["condition"] == 9, "control", "manipulated")
    print("\n=== Cell sizes: control (cond. 9) vs. all manipulated conditions ===")
    print(df.drop_duplicates("ResponseId").groupby("is_control").size())
    n_control = df.loc[df["is_control"] == "control", "ResponseId"].nunique()
    if n_control < 3 or df["ResponseId"].nunique() - n_control < 3:
        print("Too few participants in one of the arms for a stable model fit; skipping "
              "(feasibility note only).")
        return
    aov = pg.mixed_anova(
        data=df, dv="dprime", within="applicant", subject="ResponseId", between="is_control"
    )
    print("\n=== Control comparison: dprime ~ is_control x applicant (mixed ANOVA) ===")
    print(aov)


def descriptive_table(df: pd.DataFrame) -> None:
    print("\n=== Descriptives: d' by condition and applicant ===")
    desc = df.groupby("condition")[["dprime_chosen", "dprime_notchosen"]].agg(["mean", "std", "count"])
    print(desc)


def main() -> None:
    df = load_data()
    df = apply_exclusions(df)
    if df.empty:
        print("\nNo participants survived exclusions - nothing further to analyze.")
        sys.exit(0)
    df = map_conditions(df)
    df = compute_dprime(df)
    descriptive_table(df)
    long_df = to_long(df)
    run_primary_model(long_df)
    run_source_comparison(long_df)
    run_control_comparison(long_df)


if __name__ == "__main__":
    main()
