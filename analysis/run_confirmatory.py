"""Confirmatory analyses: manipulation checks, primary 2 x 3 x 2 design, shared reality."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from stats_helpers import (
    apa_p, clean_term, cohens_d, cohens_dz, descriptives, fmt,
    mixed_2level, partial_eta_sq, type3_anova,
)

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"
SEQ_ORDER = ["first", "middle", "last"]


def load() -> pd.DataFrame:
    p = pd.read_csv(PROC / "participants.csv", low_memory=False)
    p["sequence"] = pd.Categorical(p["sequence"], categories=SEQ_ORDER + ["none"])
    return p


def social(p: pd.DataFrame) -> pd.DataFrame:
    """The core 2 x 3 factorial: social verification conditions only."""
    out = p[p["ver_source"] == "social"].copy()
    # Unused categorical levels would add all-zero columns to the design matrix and
    # silently inflate the numerator df, so drop them after subsetting.
    out["sequence"] = out["sequence"].cat.remove_unused_categories()
    return out


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def report_anova(table: pd.DataFrame, label: str, drop_intercept: bool = True) -> list[dict]:
    print(f"\n--- {label} ---")
    out = []
    if drop_intercept:
        table = table[table["term"] != "Intercept"]
    for _, r in table.iterrows():
        line = (
            f"  {clean_term(r['term']):<38s} F({r['df1']}, {r['df2']}) = {r['F']:6.2f}, "
            f"{apa_p(r['p'])}, eta2p = {r['eta2p']:.3f} "
            f"[{r['ci_low']:.3f}, {r['ci_high']:.3f}]"
        )
        print(line)
        out.append(
            dict(term=clean_term(r["term"]), df1=int(r["df1"]), df2=int(r["df2"]),
                 F=float(r["F"]), p=float(r["p"]), eta2p=float(r["eta2p"]),
                 ci_low=float(r["ci_low"]), ci_high=float(r["ci_high"]))
        )
    return out


def ttest_report(a: np.ndarray, b: np.ndarray, label: str) -> dict:
    a = np.asarray(a, float); a = a[~np.isnan(a)]
    b = np.asarray(b, float); b = b[~np.isnan(b)]
    t, p = stats.ttest_ind(a, b, equal_var=False)
    df = stats.ttest_ind(a, b, equal_var=False).df
    d = cohens_d(a, b)
    print(f"  {label}: M1 = {a.mean():.2f} (SD = {a.std(ddof=1):.2f}, n = {len(a)}), "
          f"M2 = {b.mean():.2f} (SD = {b.std(ddof=1):.2f}, n = {len(b)}), "
          f"t({df:.1f}) = {t:.2f}, {apa_p(p)}, d = {d['d']:.2f} "
          f"[{d['ci_low']:.2f}, {d['ci_high']:.2f}]")
    return dict(label=label, m1=a.mean(), sd1=a.std(ddof=1), n1=len(a),
                m2=b.mean(), sd2=b.std(ddof=1), n2=len(b), t=float(t), df=float(df),
                p=float(p), d=d["d"], d_low=d["ci_low"], d_high=d["ci_high"])


def main() -> None:
    RES.mkdir(exist_ok=True)
    p = load()
    soc = social(p)
    results: dict = {}

    # ---------------------------------------------------------------- 1. Sample
    section("1. SAMPLE AND CELL SIZES")
    cells = p.groupby(["ver_source", "verification", "sequence"], observed=True).size()
    print(cells.to_string())
    results["cell_sizes"] = {str(k): int(v) for k, v in cells.items()}
    results["n_total"] = int(len(p))
    results["demographics"] = dict(
        age_m=float(p["age"].mean()), age_sd=float(p["age"].std()),
        gender=p["gender"].value_counts().to_dict(),
        education=p["education"].value_counts().to_dict(),
        english_first=p["english_first"].value_counts().to_dict(),
        recruit_experience=p["recruit_experience"].value_counts().to_dict(),
        duration_median=float(p["duration_min"].median()),
        believed_source=int(p["believed_source"].sum()),
    )

    # ------------------------------------------------- 2. Manipulation checks
    section("2. MANIPULATION CHECKS")
    print("\nRecalled number of agreeing rounds (0-5), by condition:")
    mc = descriptives(p[p["verification"] != "control"], "manip_check",
                      ["ver_source", "verification"])
    print(mc.to_string(index=False))
    results["manip_check_desc"] = mc.to_dict("records")

    print("\nSocial conditions:")
    ver_mc = soc.loc[soc["verification"] == "yes", "manip_check"]
    nov_mc = soc.loc[soc["verification"] == "no", "manip_check"]
    results["manip_check_social"] = ttest_report(ver_mc, nov_mc, "verification vs none")

    info = p[p["ver_source"] == "informational"]
    print("Informational conditions:")
    results["manip_check_info"] = ttest_report(
        info.loc[info["verification"] == "yes", "manip_check"],
        info.loc[info["verification"] == "no", "manip_check"],
        "verification vs none",
    )

    # Did the manipulation check vary by sequence position? (It should not.)
    tbl, _ = type3_anova(soc.dropna(subset=["manip_check"]),
                         "manip_check ~ C(verification, Sum) * C(sequence, Sum)")
    results["manip_check_anova"] = report_anova(tbl, "Manipulation check: 2 x 3 ANOVA")

    # --------------------------------------- 3. Shared reality (social + control)
    section("3. SHARED REALITY AND RELATED CONSTRUCTS (social conditions)")
    for dv in ["srt_scale", "epistemic_trust", "relational_motivation"]:
        print(f"\n{dv}:")
        results[f"{dv}_ttest"] = ttest_report(
            soc.loc[soc["verification"] == "yes", dv],
            soc.loc[soc["verification"] == "no", dv],
            "verification vs none",
        )
        tbl, _ = type3_anova(soc.dropna(subset=[dv]),
                             f"{dv} ~ C(verification, Sum) * C(sequence, Sum)")
        results[f"{dv}_anova"] = report_anova(tbl, f"{dv}: 2 (verification) x 3 (sequence)")
        results[f"{dv}_desc"] = descriptives(soc, dv, ["verification", "sequence"]).to_dict("records")

    print("\nFinal shared-reality slider (0-100):")
    results["srt_end_ttest"] = ttest_report(
        soc.loc[soc["verification"] == "yes", "srt_end"],
        soc.loc[soc["verification"] == "no", "srt_end"],
        "verification vs none",
    )
    tbl, _ = type3_anova(soc.dropna(subset=["srt_end"]),
                         "srt_end ~ C(verification, Sum) * C(sequence, Sum)")
    results["srt_end_anova"] = report_anova(tbl, "Final slider: 2 x 3")

    # ------------------------------------------------- 4. PRIMARY: TAT d-prime
    section("4. PRIMARY ANALYSIS: 2 (verification) x 3 (sequence) x 2 (applicant)")
    print("\nDescriptives for d-prime by cell:")
    desc = (
        soc.groupby(["verification", "sequence"], observed=True)[
            ["dprime_chosen", "dprime_notchosen", "dprime_mean", "differentiation"]
        ].agg(["mean", "std", "count"]).round(3)
    )
    print(desc.to_string())
    results["dprime_desc"] = descriptives(soc, "dprime_chosen", ["verification", "sequence"]).to_dict("records")
    results["dprime_desc_nc"] = descriptives(soc, "dprime_notchosen", ["verification", "sequence"]).to_dict("records")

    mixed = mixed_2level(soc, "dprime_chosen", "dprime_notchosen",
                         ["verification", "sequence"])
    results["primary_anova"] = report_anova(
        mixed["table"], "Mixed ANOVA on d' (within factor = applicant)"
    )

    print("\nWithin-subject applicant effect (chosen vs non-chosen d'):")
    dz = cohens_dz(soc["dprime_chosen"] - soc["dprime_notchosen"])
    t_w, p_w = stats.ttest_rel(soc["dprime_chosen"], soc["dprime_notchosen"])
    print(f"  chosen M = {soc['dprime_chosen'].mean():.2f} (SD = {soc['dprime_chosen'].std():.2f}), "
          f"non-chosen M = {soc['dprime_notchosen'].mean():.2f} (SD = {soc['dprime_notchosen'].std():.2f}), "
          f"t({len(soc)-1}) = {t_w:.2f}, {apa_p(p_w)}, dz = {dz['dz']:.2f} "
          f"[{dz['ci_low']:.2f}, {dz['ci_high']:.2f}]")
    results["applicant_within"] = dict(
        m_chosen=float(soc["dprime_chosen"].mean()), sd_chosen=float(soc["dprime_chosen"].std()),
        m_notchosen=float(soc["dprime_notchosen"].mean()), sd_notchosen=float(soc["dprime_notchosen"].std()),
        t=float(t_w), df=int(len(soc) - 1), p=float(p_w), **{k: float(v) for k, v in dz.items()})

    # The two SDT codings (within-applicant vs across-applicant) average to the same
    # overall index, so the complementary partition uses trait valence as the within
    # factor rather than applicant. Verified numerically below.
    equivalence = float(np.abs(soc["dprime_mean"] - soc["differentiation"]).max())
    print(f"\nCoding equivalence check (max |dprime_mean - differentiation|): {equivalence:.2e}")
    results["coding_equivalence_max_abs_diff"] = equivalence

    mixed_val = mixed_2level(soc, "dprime_positive", "dprime_negative",
                             ["verification", "sequence"])
    results["primary_anova_valence"] = report_anova(
        mixed_val["table"], "Complementary mixed ANOVA on d' (within factor = trait valence)"
    )

    print("\nMain effect of social verification on each index:")
    for dv in ["dprime_mean", "dprime_chosen", "dprime_notchosen",
               "dprime_positive", "dprime_negative"]:
        res = ttest_report(
            soc.loc[soc["verification"] == "yes", dv],
            soc.loc[soc["verification"] == "no", dv], dv)
        # The source paper used one-tailed tests from Experiment 2 onward, given a
        # directional hypothesis. Reported alongside, never instead of, the two-tailed test.
        res["p_one_tailed"] = res["p"] / 2 if res["t"] > 0 else 1 - res["p"] / 2
        print(f"      (one-tailed {apa_p(res['p_one_tailed'])})")
        results[f"ver_effect_{dv}"] = res

    # -------------------------------------------------------- assumption checks
    print("\nAssumption checks for the primary between-subjects model:")
    from scipy.stats import levene, shapiro
    model = type3_anova(soc, "dprime_mean ~ C(verification, Sum) * C(sequence, Sum)")[1]
    resid = model.resid
    w, p_sw = shapiro(resid)
    groups = [g["dprime_mean"].values for _, g in soc.groupby(["verification", "sequence"], observed=True)]
    lev_w, lev_p = levene(*groups)
    print(f"  Shapiro-Wilk on residuals: W = {w:.3f}, {apa_p(p_sw)}")
    print(f"  Levene's test of equal variances: W = {lev_w:.3f}, {apa_p(lev_p)}")
    print(f"  Residual skew = {stats.skew(resid):.2f}, kurtosis = {stats.kurtosis(resid):.2f}")
    results["assumptions"] = dict(shapiro_w=float(w), shapiro_p=float(p_sw),
                                 levene_w=float(lev_w), levene_p=float(lev_p),
                                 skew=float(stats.skew(resid)), kurtosis=float(stats.kurtosis(resid)))

    # Sensitivity: smallest effect detectable at 80% power with the realised n.
    from statsmodels.stats.power import TTestIndPower
    n_yes = int((soc["verification"] == "yes").sum())
    n_no = int((soc["verification"] == "no").sum())
    mde = float(np.ravel(TTestIndPower().solve_power(
        effect_size=None, nobs1=n_yes, alpha=0.05, power=0.80,
        ratio=n_no / n_yes, alternative="two-sided"))[0])
    print(f"\n  Sensitivity: with n = {n_yes} vs {n_no}, 80% power detects d >= {mde:.2f} (two-tailed).")
    results["sensitivity_mde_d"] = float(mde)

    # Sequence: omnibus + planned contrasts on the differentiation index
    section("5. SEQUENCE EFFECTS")
    for dv in ["dprime_mean", "dprime_chosen", "dprime_notchosen"]:
        tbl, _ = type3_anova(soc.dropna(subset=[dv]),
                             f"{dv} ~ C(verification, Sum) * C(sequence, Sum)")
        results[f"seq_anova_{dv}"] = report_anova(tbl, f"{dv}: 2 x 3 between-subjects")

    print("\nPlanned contrasts on sequence (collapsing over verification):")
    contrasts = {
        "first vs last (primacy vs recency)": ("first", "last"),
        "first vs middle": ("first", "middle"),
        "middle vs last": ("middle", "last"),
    }
    seq_res = {}
    for dv in ["dprime_mean"]:
        print(f"\n  DV = {dv}")
        for label, (a, b) in contrasts.items():
            seq_res[f"{dv}|{label}"] = ttest_report(
                soc.loc[soc["sequence"] == a, dv], soc.loc[soc["sequence"] == b, dv],
                f"    {label}")
    results["sequence_contrasts"] = seq_res

    # Simple effects of verification within each sequence position
    print("\nSimple effects of verification within each sequence position:")
    simple = {}
    for dv in ["dprime_mean"]:
        print(f"\n  DV = {dv}")
        for s in SEQ_ORDER:
            sub = soc[soc["sequence"] == s]
            simple[f"{dv}|{s}"] = ttest_report(
                sub.loc[sub["verification"] == "yes", dv],
                sub.loc[sub["verification"] == "no", dv], f"    {s}")
    results["simple_effects"] = simple

    with open(RES / "confirmatory.json", "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    print(f"\nSaved -> {RES / 'confirmatory.json'}")


if __name__ == "__main__":
    main()
