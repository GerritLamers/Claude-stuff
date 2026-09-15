"""
Data preparation for the SocVer232 social-verification x sequence experiment.

Produces two tidy files in data/processed/:
    participants.csv  - one row per retained participant, all scored DVs
    trials.csv        - one row per trait-attribution trial (40 per participant)

Design (read off the condition/ver/verSource/incPos columns, verified internally consistent):
    1-6  2 (social verification: yes/no) x 3 (position of the inconsistent round: 1/3/5)
    7-8  informational verification (yes/no), inconsistent round at position 3 only
    9    control: no partner feedback and no performance feedback at all

DV construction follows Masi et al. (2026, JESP), Section 7.1.3 ("choice-consistency"
discriminability), adapted to a task without the trait-type factor.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "SocVer232_real.csv"
OUT = ROOT / "data" / "processed"

CONDITION_MAP = {
    1: dict(verification="yes", ver_source="social", sequence="first", inc_pos=1),
    2: dict(verification="yes", ver_source="social", sequence="middle", inc_pos=3),
    3: dict(verification="yes", ver_source="social", sequence="last", inc_pos=5),
    4: dict(verification="no", ver_source="social", sequence="first", inc_pos=1),
    5: dict(verification="no", ver_source="social", sequence="middle", inc_pos=3),
    6: dict(verification="no", ver_source="social", sequence="last", inc_pos=5),
    7: dict(verification="yes", ver_source="informational", sequence="middle", inc_pos=3),
    8: dict(verification="no", ver_source="informational", sequence="middle", inc_pos=3),
    9: dict(verification="control", ver_source="none", sequence="none", inc_pos=np.nan),
}

SCALES = {
    "srt_scale": ["SR-T_1", "SR-T_2", "SR-T_3", "SR-T_4", "SR-T_5"],
    "epistemic_trust": ["Q22_1", "Q22_2", "Q22_3"],
    "relational_motivation": ["Q23_1", "Q23_2", "Q23_3"],
}

# "Mostly yes" / "Yes, completely" = believed the partner/test was genuine.
BELIEVED = ["Yes, completely", "Mostly yes"]


def likert_to_numeric(s: pd.Series) -> pd.Series:
    """Qualtrics labels carry their scale value in parentheses, e.g. 'Agree (6)'."""
    return pd.to_numeric(
        s.astype("string").str.extract(r"\((\d)\)", expand=False), errors="coerce"
    )


def manipcheck_to_numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(
        s.astype("string").str.replace(r"\s*\(.*\)", "", regex=True), errors="coerce"
    )


def cronbach_alpha(frame: pd.DataFrame) -> float:
    frame = frame.dropna()
    k = frame.shape[1]
    item_var = frame.var(axis=0, ddof=1).sum()
    total_var = frame.sum(axis=1).var(ddof=1)
    return (k / (k - 1)) * (1 - item_var / total_var)


def loglinear_rate(yes: pd.Series | float, n: pd.Series | float) -> pd.Series | float:
    """Hautus (1995) log-linear correction; required because 0/10 and 10/10 are frequent."""
    return (yes + 0.5) / (n + 1)


def load_raw() -> pd.DataFrame:
    return pd.read_csv(RAW, skiprows=[1, 2], low_memory=False)


def build_exclusions(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    log: list[dict] = []

    def step(frame: pd.DataFrame, label: str) -> pd.DataFrame:
        log.append(dict(step=label, n=len(frame)))
        return frame

    df = step(df, "Raw responses in export")
    df = step(df[df["Finished"] == True], "Completed the survey")  # noqa: E712
    df = step(df[df["TAT_results"].notna()], "Trait-attribution task data present")

    ac2 = df["AttentionCheck2"].eq("Strongly agree")
    ac3 = df["AttentionCheck3"].eq("Disagree")
    df = step(df[ac2 & ac3], "Passed both attention checks")

    df = step(df[~df["PROLIFIC_PID"].duplicated(keep="first")], "Unique Prolific ID")

    dur_min = df["Duration (in seconds)"] / 60
    df = step(df[dur_min.between(3, 90)], "Plausible completion time (3-90 min)")

    return df.copy(), log


def score_participants(df: pd.DataFrame) -> pd.DataFrame:
    cond = df["condition"].astype(int).map(CONDITION_MAP).apply(pd.Series)
    out = pd.concat([df.reset_index(drop=True), cond.reset_index(drop=True)], axis=1)

    # --- Signal-detection discriminability (choice-consistency coding) -------------
    hit_c = loglinear_rate(out["TAT_chosen_pos_yes"], out["TAT_chosen_pos_n"])
    fa_c = loglinear_rate(out["TAT_chosen_neg_yes"], out["TAT_chosen_neg_n"])
    hit_nc = loglinear_rate(out["TAT_notchosen_neg_yes"], out["TAT_notchosen_neg_n"])
    fa_nc = loglinear_rate(out["TAT_notchosen_pos_yes"], out["TAT_notchosen_pos_n"])

    out["hit_chosen"], out["fa_chosen"] = hit_c, fa_c
    out["hit_notchosen"], out["fa_notchosen"] = hit_nc, fa_nc
    out["dprime_chosen"] = norm.ppf(hit_c) - norm.ppf(fa_c)
    out["dprime_notchosen"] = norm.ppf(hit_nc) - norm.ppf(fa_nc)
    out["dprime_mean"] = out[["dprime_chosen", "dprime_notchosen"]].mean(axis=1)
    # Criterion: negative c = liberal ("yes") bias.
    out["criterion_chosen"] = -0.5 * (norm.ppf(hit_c) + norm.ppf(fa_c))
    out["criterion_notchosen"] = -0.5 * (norm.ppf(hit_nc) + norm.ppf(fa_nc))

    # Raw valence-difference scores, for readers who prefer proportions to d'.
    out["posbias_chosen"] = (out["TAT_chosen_pos_yes"] - out["TAT_chosen_neg_yes"]) / 10
    out["negbias_notchosen"] = (
        out["TAT_notchosen_neg_yes"] - out["TAT_notchosen_pos_yes"]
    ) / 10

    # Across-applicant coding (as in Masi et al. Experiments 1-3): the chosen applicant is
    # the target and the rejected one the distractor, computed within each trait valence.
    # This indexes differentiation *between* applicants rather than valence discrimination
    # *within* an applicant.
    pos_chosen = loglinear_rate(out["TAT_chosen_pos_yes"], out["TAT_chosen_pos_n"])
    pos_notchosen = loglinear_rate(out["TAT_notchosen_pos_yes"], out["TAT_notchosen_pos_n"])
    neg_notchosen = loglinear_rate(out["TAT_notchosen_neg_yes"], out["TAT_notchosen_neg_n"])
    neg_chosen = loglinear_rate(out["TAT_chosen_neg_yes"], out["TAT_chosen_neg_n"])
    out["dprime_positive"] = norm.ppf(pos_chosen) - norm.ppf(pos_notchosen)
    out["dprime_negative"] = norm.ppf(neg_notchosen) - norm.ppf(neg_chosen)
    out["differentiation"] = out[["dprime_positive", "dprime_negative"]].mean(axis=1)

    # --- Self-report scales -------------------------------------------------------
    for name, items in SCALES.items():
        numeric = out[items].apply(likert_to_numeric)
        out[name] = numeric.mean(axis=1)
        for i, col in enumerate(items, start=1):
            out[f"{name}_i{i}"] = numeric[col]

    out["confidence"] = pd.to_numeric(out["Q50_1"], errors="coerce")

    # --- Sliders ------------------------------------------------------------------
    for tp in ["T0", "T1", "T3", "T5"]:
        out[f"srt_{tp}"] = pd.to_numeric(out[f"Q_SRT_{tp}_1"], errors="coerce")
        out[f"quiet_{tp}"] = pd.to_numeric(out[f"Q_Quiet_{tp}_1"], errors="coerce")
    out["srt_end"] = pd.to_numeric(out["Q_TE_SRT_1"], errors="coerce")

    # --- Checks, suspicion, demographics -----------------------------------------
    mc_social = manipcheck_to_numeric(out["Q_ManipCheck"])
    mc_info = manipcheck_to_numeric(out["Q_ManipCheck_Info"])
    out["manip_check"] = mc_social.fillna(mc_info)
    out["believed_partner"] = out["Q_Suspicion2"].isin(BELIEVED)
    out["believed_test"] = out["Q_Suspicion2_Info"].isin(BELIEVED)
    out["believed_source"] = np.where(
        out["ver_source"] == "informational", out["believed_test"], out["believed_partner"]
    )
    out["age"] = pd.to_numeric(out["Q_Age"], errors="coerce")
    out["gender"] = out["Q_Gender"]
    out["education"] = out["Q33"]
    out["english_first"] = out["Q34"]
    out["recruit_experience"] = out["Q37"]
    out["duration_min"] = out["Duration (in seconds)"] / 60
    out["is_mobile"] = out["deviceIsMobile"]

    return out


def build_trials(participants: pd.DataFrame) -> pd.DataFrame:
    keep = [
        "ResponseId", "condition", "verification", "ver_source", "sequence", "inc_pos",
    ]
    records = []
    for _, row in participants.iterrows():
        for trial in json.loads(row["TAT_results"]):
            rec = {k: row[k] for k in keep}
            rec.update(trial)
            records.append(rec)
    trials = pd.DataFrame(records)

    trials["yes"] = (trials["response"] == "yes").astype(int)
    trials["applicant"] = np.where(trials["chosen"], "chosen", "notchosen")
    # A "choice-consistent" attribution: positive trait to the chosen applicant, or
    # negative trait to the rejected one.
    trials["choice_consistent"] = np.where(
        trials["chosen"] == (trials["valence"] == "positive"), 1, 0
    )
    trials["is_inconsistent_round"] = (
        trials["hiringTrial"] == trials["inc_pos"]
    ).astype("Int64")
    trials.loc[trials["inc_pos"].isna(), "is_inconsistent_round"] = pd.NA
    trials["round_verified"] = trials["verTrial"].map({"Y": 1, "N": 0})

    # Trial-wise latency outlier removal, IQR method within participant (as in the
    # source paper); flagged rather than dropped so analyses can choose.
    def flag(group: pd.Series) -> pd.Series:
        q1, q3 = group.quantile([0.25, 0.75])
        iqr = q3 - q1
        return (group < q1 - 1.5 * iqr) | (group > q3 + 1.5 * iqr)

    trials["rt_outlier"] = trials.groupby("ResponseId")["rt"].transform(flag)
    trials["log_rt"] = np.log(trials["rt"].clip(lower=1))
    return trials


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = load_raw()
    retained, log = build_exclusions(raw)
    participants = score_participants(retained)
    trials = build_trials(participants)

    alphas = {}
    for name, items in SCALES.items():
        numeric = participants[items].apply(likert_to_numeric)
        alphas[name] = cronbach_alpha(numeric)

    participants.to_csv(OUT / "participants.csv", index=False)
    trials.to_csv(OUT / "trials.csv", index=False)
    pd.DataFrame(log).to_csv(OUT / "exclusion_log.csv", index=False)
    pd.Series(alphas).to_csv(OUT / "scale_alphas.csv", header=["alpha"])

    print("Exclusion cascade")
    for entry in log:
        print(f"  {entry['step']:<45s} n = {entry['n']}")
    print("\nCell sizes")
    print(participants.groupby(["ver_source", "verification", "sequence"]).size())
    print("\nCronbach's alpha")
    for k, v in alphas.items():
        print(f"  {k:<24s} {v:.3f}")
    print(f"\nTrial-level rows: {len(trials)}  ({trials['ResponseId'].nunique()} participants)")
    print(f"RT outliers flagged: {trials['rt_outlier'].sum()} "
          f"({100 * trials['rt_outlier'].mean():.1f}%)")


if __name__ == "__main__":
    main()
