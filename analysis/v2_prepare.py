"""
Data preparation for the SocVer232 / SV2 social-verification experiment (corrected DV).

Two things distinguish this preparation from any earlier one:

1.  The dependent variable is rebuilt from the TRIAL-LEVEL trait-attribution record
    (``TAT_results``) rather than from the pre-aggregated ``TAT_*_yes`` counters, and it
    is restricted to the FOUR hiring rounds whose feedback was CONSISTENT with the
    assigned condition. The single inconsistent round (``incPos``) contributes eight
    attribution trials -- two per applicant-type x valence cell -- that carry feedback of
    the opposite sign to the manipulation. Those trials are dropped from the main index
    and scored separately (suffix ``_inc``), so that the round can be analysed in its
    own right.

2.  Only participants who report English as their first language are retained.
    Prior recruitment experience is NOT an exclusion criterion here; it is carried
    forward and analysed as a moderator.

Outputs (data/processed/):
    v2_participants.csv  one row per retained participant
    v2_trials.csv        one row per retained attribution trial
    v2_exclusions.csv    the exclusion cascade
    v2_scales.csv        reliability of the multi-item scales
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "SocVer232_real.csv"
OUT = ROOT / "data" / "processed"

# condition -> design cell. Read off the survey flow and verified against
# ver / verSource / verSeq / incPos for every retained response.
CONDITION_MAP = {
    1: dict(verification="yes", ver_source="social", sequence="first", inc_pos=1.0),
    2: dict(verification="yes", ver_source="social", sequence="middle", inc_pos=3.0),
    3: dict(verification="yes", ver_source="social", sequence="last", inc_pos=5.0),
    4: dict(verification="no", ver_source="social", sequence="first", inc_pos=1.0),
    5: dict(verification="no", ver_source="social", sequence="middle", inc_pos=3.0),
    6: dict(verification="no", ver_source="social", sequence="last", inc_pos=5.0),
    7: dict(verification="yes", ver_source="informational", sequence="middle", inc_pos=3.0),
    8: dict(verification="no", ver_source="informational", sequence="middle", inc_pos=3.0),
    9: dict(verification="control", ver_source="none", sequence="none", inc_pos=np.nan),
}

SCALES = {
    "srt": ["SR-T_1", "SR-T_2", "SR-T_3", "SR-T_4", "SR-T_5"],
    "trust": ["Q22_1", "Q22_2", "Q22_3"],
    "relmot": ["Q23_1", "Q23_2", "Q23_3"],
}

BELIEVED = ("Yes, completely", "Mostly yes")


# --------------------------------------------------------------------------- utilities
def likert(s: pd.Series) -> pd.Series:
    """Qualtrics labels carry the scale value in parentheses: 'Agree (6)' -> 6."""
    return pd.to_numeric(s.astype("string").str.extract(r"\((\d)\)", expand=False), errors="coerce")


def numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype("string").str.replace(r"\s*\(.*\)", "", regex=True), errors="coerce")


def cronbach_alpha(frame: pd.DataFrame) -> float:
    frame = frame.astype(float).dropna()
    k = frame.shape[1]
    return (k / (k - 1)) * (1 - frame.var(axis=0, ddof=1).sum() / frame.sum(axis=1).var(ddof=1))


def omega_total(frame: pd.DataFrame) -> float:
    """McDonald's omega from a single-factor solution (principal-axis loadings)."""
    frame = frame.astype(float).dropna()
    corr = np.corrcoef(frame.values, rowvar=False)
    vals, vecs = np.linalg.eigh(corr)
    load = vecs[:, -1] * np.sqrt(max(vals[-1], 0))
    if load.sum() < 0:
        load = -load
    uniq = 1 - load**2
    return float(load.sum() ** 2 / (load.sum() ** 2 + uniq.sum()))


def loglinear(yes: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Hautus (1995) log-linear correction: indispensable with 8 trials per cell."""
    return (np.asarray(yes, float) + 0.5) / (np.asarray(n, float) + 1.0)


# ------------------------------------------------------------------------------ loading
def load_raw() -> pd.DataFrame:
    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False, low_memory=False)
    return raw.iloc[2:].reset_index(drop=True)  # rows 0-1 are Qualtrics label/ImportId headers


def exclusion_cascade(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    log: list[dict] = []

    def step(frame: pd.DataFrame, label: str, prev: int | None) -> pd.DataFrame:
        log.append(dict(step=label, n_remaining=len(frame), n_removed="" if prev is None else prev - len(frame)))
        return frame

    df = step(df, "Raw responses in export", None)
    prev = len(df)

    df = step(df[df["Status"] == "IP Address"], "Genuine responses (not preview/test)", prev); prev = len(df)
    df = step(df[df["Finished"] == "True"], "Completed the survey", prev); prev = len(df)

    def parses(x: str) -> bool:
        try:
            return len(json.loads(x)) == 40
        except Exception:
            return False

    df = step(df[df["TAT_results"].map(parses)], "Complete trait-attribution record (40 trials)", prev); prev = len(df)

    ac = df["AttentionCheck2"].eq("Strongly agree") & df["AttentionCheck3"].eq("Disagree")
    df = step(df[ac], "Passed both attention checks", prev); prev = len(df)

    df = step(df[~df["PROLIFIC_PID"].duplicated(keep="first")], "Unique Prolific ID", prev); prev = len(df)

    dur = pd.to_numeric(df["Duration (in seconds)"], errors="coerce") / 60
    df = step(df[dur.between(3, 90)], "Plausible completion time (3-90 min)", prev); prev = len(df)

    df = step(df[df["Q34"] == "Yes"], "English reported as first language", prev)

    return df.reset_index(drop=True), pd.DataFrame(log)


# --------------------------------------------------------------------- trial-level data
def build_trials(df: pd.DataFrame) -> pd.DataFrame:
    """Explode TAT_results and flag which trials belong to consistent hiring rounds."""
    rows = []
    for _, r in df.iterrows():
        inc = r["_inc_pos"]
        for t in json.loads(r["TAT_results"]):
            rows.append(
                dict(
                    response_id=r["ResponseId"],
                    trial_num=t["trialNum"],
                    face_id=t["faceID"],
                    chosen=bool(t["chosen"]),
                    hiring_trial=int(t["hiringTrial"]),
                    ver_trial=t["verTrial"],
                    trait=t["trait"],
                    valence=t["valence"],
                    pair_idx=t["pairIdx"],
                    yes=1 if t["response"] == "yes" else 0,
                    rt=float(t["rt"]),
                    # The inconsistent round is the one whose feedback contradicted the
                    # prevailing pattern. The control arm has no such round.
                    consistent_round=True if pd.isna(inc) else int(t["hiringTrial"]) != int(inc),
                )
            )
    trials = pd.DataFrame(rows)
    trials["choice_consistent"] = np.where(
        (trials["chosen"] & (trials["valence"] == "positive"))
        | (~trials["chosen"] & (trials["valence"] == "negative")),
        1, 0,
    )
    return trials


def trim_rt(trials: pd.DataFrame) -> pd.DataFrame:
    """Within-participant interquartile-range trimming, as in Masi et al. (2026)."""
    def flag(g: pd.DataFrame) -> pd.Series:
        q1, q3 = g["rt"].quantile([0.25, 0.75])
        iqr = q3 - q1
        return g["rt"].between(q1 - 1.5 * iqr, q3 + 1.5 * iqr)

    trials = trials.copy()
    trials["rt_keep"] = (
        trials.groupby("response_id", group_keys=False).apply(flag, include_groups=False).astype(bool)
    )
    return trials


# ------------------------------------------------------------------------- DV scoring
def score_sdt(trials: pd.DataFrame, suffix: str) -> pd.DataFrame:
    """Signal-detection scoring of one trial subset, choice-consistency coding."""
    cell = (
        trials.groupby(["response_id", "chosen", "valence"])["yes"]
        .agg(["sum", "count"]).reset_index()
        .pivot(index="response_id", columns=["chosen", "valence"], values=["sum", "count"])
    )
    g = lambda stat, ch, val: cell[(stat, ch, val)].to_numpy(float)  # noqa: E731

    # Chosen applicant: a positive trait is the signal, a negative trait the noise.
    hit_c = loglinear(g("sum", True, "positive"), g("count", True, "positive"))
    fa_c = loglinear(g("sum", True, "negative"), g("count", True, "negative"))
    # Non-chosen applicant: the coding mirrors, so that higher = more choice-consistent.
    hit_n = loglinear(g("sum", False, "negative"), g("count", False, "negative"))
    fa_n = loglinear(g("sum", False, "positive"), g("count", False, "positive"))

    out = pd.DataFrame(index=cell.index)
    out[f"hit_chosen{suffix}"], out[f"fa_chosen{suffix}"] = hit_c, fa_c
    out[f"hit_notchosen{suffix}"], out[f"fa_notchosen{suffix}"] = hit_n, fa_n
    out[f"dprime_chosen{suffix}"] = norm.ppf(hit_c) - norm.ppf(fa_c)
    out[f"dprime_notchosen{suffix}"] = norm.ppf(hit_n) - norm.ppf(fa_n)
    out[f"dprime_overall{suffix}"] = out[[f"dprime_chosen{suffix}", f"dprime_notchosen{suffix}"]].mean(axis=1)
    out[f"crit_chosen{suffix}"] = -0.5 * (norm.ppf(hit_c) + norm.ppf(fa_c))
    out[f"crit_notchosen{suffix}"] = -0.5 * (norm.ppf(hit_n) + norm.ppf(fa_n))

    # Second partition of the same total: chosen = target, non-chosen = distractor,
    # computed within each trait valence. The mean is algebraically identical.
    out[f"dprime_pos{suffix}"] = norm.ppf(hit_c) - norm.ppf(fa_n)
    out[f"dprime_neg{suffix}"] = norm.ppf(hit_n) - norm.ppf(fa_c)

    # Raw endorsement rates and the transparent proportion-based index.
    out[f"p_chosen_pos{suffix}"] = g("sum", True, "positive") / g("count", True, "positive")
    out[f"p_chosen_neg{suffix}"] = g("sum", True, "negative") / g("count", True, "negative")
    out[f"p_notchosen_pos{suffix}"] = g("sum", False, "positive") / g("count", False, "positive")
    out[f"p_notchosen_neg{suffix}"] = g("sum", False, "negative") / g("count", False, "negative")
    out[f"gap{suffix}"] = 0.5 * (
        (out[f"p_chosen_pos{suffix}"] - out[f"p_chosen_neg{suffix}"])
        + (out[f"p_notchosen_neg{suffix}"] - out[f"p_notchosen_pos{suffix}"])
    )
    out[f"n_trials{suffix}"] = (
        g("count", True, "positive") + g("count", True, "negative")
        + g("count", False, "positive") + g("count", False, "negative")
    )
    return out.reset_index()


def score_latencies(trials: pd.DataFrame, suffix: str) -> pd.DataFrame:
    kept = trials[trials["rt_keep"]]
    wide = kept.pivot_table(index="response_id", columns=["chosen", "valence"], values="rt", aggfunc="mean")
    out = pd.DataFrame(index=wide.index)
    out[f"rt_chosen{suffix}"] = wide[[(True, "positive"), (True, "negative")]].mean(axis=1)
    out[f"rt_notchosen{suffix}"] = wide[[(False, "positive"), (False, "negative")]].mean(axis=1)
    out[f"rt_consistent{suffix}"] = wide[[(True, "positive"), (False, "negative")]].mean(axis=1)
    out[f"rt_inconsistent{suffix}"] = wide[[(True, "negative"), (False, "positive")]].mean(axis=1)
    out[f"rt_overall{suffix}"] = kept.groupby("response_id")["rt"].mean()
    return out.reset_index()


# --------------------------------------------------------------------------------- main
def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = load_raw()
    kept, cascade = exclusion_cascade(raw)

    design = kept["condition"].astype(int).map(CONDITION_MAP).apply(pd.Series)
    kept = pd.concat([kept.reset_index(drop=True), design.reset_index(drop=True)], axis=1)
    kept["_inc_pos"] = kept["inc_pos"]

    # Internal consistency of the randomisation: verSeq must agree with the design cell.
    check = kept[kept["verSeq"] != "none"].apply(
        lambda r: [i + 1 for i, v in enumerate(r["verSeq"].split(","))
                   if v != max(set(r["verSeq"].split(",")), key=r["verSeq"].split(",").count)] == [int(r["inc_pos"])],
        axis=1,
    )
    assert check.all(), "verSeq does not match incPos for every participant"

    trials = build_trials(kept)
    trials = trim_rt(trials)

    consistent = trials[trials["consistent_round"]]
    sdt_c = score_sdt(consistent, "")           # primary: four consistent rounds
    # The inconsistent round on its own: eight trials, two per applicant-type x valence
    # cell. Coarse by construction, so it is read alongside the proportion-based index
    # and the trial-level model rather than on its own.
    sdt_inc = score_sdt(trials[~trials["consistent_round"]], "_inc")
    rt_inc = score_latencies(trials[~trials["consistent_round"]], "_inc")
    # Round 3 dropped for everyone. For the six social and two informational arms whose
    # inconsistent round is round 3 this is identical to the primary scoring; for the
    # control, which has no inconsistent round, it supplies a trial-count-matched score
    # so that control-vs-feedback contrasts are not confounded with cell size.
    sdt_d3 = score_sdt(trials[trials["hiring_trial"] != 3], "_drop3")
    rt_c = score_latencies(consistent, "")

    p = kept.rename(columns={"ResponseId": "response_id"}).copy()
    for name, items in SCALES.items():
        p[name] = p[items].apply(likert).mean(axis=1)
    p["srt_slider_final"] = numeric(p["Q_TE_SRT_1"])
    for t in ["T0", "T1", "T3", "T5"]:
        p[f"srt_{t.lower()}"] = numeric(p[f"Q_SRT_{t}_1"])
        p[f"quiet_{t.lower()}"] = numeric(p[f"Q_Quiet_{t}_1"])
    p["confidence"] = numeric(p["Q50_1"])
    p["manip_recall"] = numeric(p["Q_ManipCheck"])
    p["manip_recall_info"] = numeric(p["Q_ManipCheck_Info"])
    p["age"] = pd.to_numeric(p["Q_Age"], errors="coerce")
    p["gender"] = p["Q_Gender"]
    p["education"] = p["Q33"]
    p["hiring_experience"] = p["Q37"].map({"Yes": 1, "No": 0})
    p["believed"] = p["Q_Suspicion2"].isin(BELIEVED) | p["Q_Suspicion2_Info"].isin(BELIEVED)
    p["mobile"] = pd.to_numeric(p["deviceIsMobile"], errors="coerce")
    p["duration_min"] = pd.to_numeric(p["Duration (in seconds)"], errors="coerce") / 60
    p["nickname"] = p["Q_Nickname"].str.strip()
    p["greeting"] = p["Q_GreetPartner"].astype(str) + " " + p["participantMessage"].astype(str)
    p["free_text"] = (p["Q_Suspicion1"].astype(str) + " " + p["Q_Suspicion3"].astype(str)
                      + " " + p["participantMessage"].astype(str)).str.strip()
    p["recorded"] = pd.to_datetime(p["RecordedDate"])

    for frame in (sdt_c, sdt_inc, sdt_d3, rt_c, rt_inc):
        p = p.merge(frame, on="response_id", how="left")

    keep_cols = [
        "response_id", "PROLIFIC_PID", "condition", "verification", "ver_source", "sequence",
        "inc_pos", "verSeq", "srt", "trust", "relmot", "srt_slider_final", "srt_t0", "srt_t1",
        "srt_t3", "srt_t5", "quiet_t0", "quiet_t1", "quiet_t3", "quiet_t5", "confidence",
        "manip_recall", "manip_recall_info", "age", "gender", "education", "hiring_experience",
        "believed", "mobile", "duration_min", "nickname", "greeting", "free_text", "recorded",
    ] + [c for c in p.columns if c.startswith(("dprime", "hit_", "fa_", "crit_", "p_chosen",
                                               "p_notchosen", "gap", "rt_", "n_trials"))]
    participants = p[[c for c in keep_cols if c in p.columns]]

    scales = pd.DataFrame(
        [dict(scale=k, k_items=len(v), alpha=cronbach_alpha(p[v].apply(likert)),
              omega=omega_total(p[v].apply(likert))) for k, v in SCALES.items()]
    )

    participants.to_csv(OUT / "v2_participants.csv", index=False)
    trials.to_csv(OUT / "v2_trials.csv", index=False)
    cascade.to_csv(OUT / "v2_exclusions.csv", index=False)
    scales.to_csv(OUT / "v2_scales.csv", index=False)

    print(cascade.to_string(index=False))
    print("\nCells:")
    print(participants.groupby(["ver_source", "verification", "sequence"], dropna=False).size().to_string())
    print("\nTrials per participant (consistent rounds):", participants["n_trials"].unique())
    print("Scales:\n", scales.to_string(index=False))


if __name__ == "__main__":
    main()
