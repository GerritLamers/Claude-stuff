"""
Exploratory analyses:
  E1 shared-reality trajectory across the five hiring rounds
  E2 social vs informational verification
  E3 the no-feedback control arm
  E4 trial-level mixed-effects models of the attribution task
  E5 within-participant contrast of verified vs inconsistent rounds
  E6 response latencies
  E7 correlations between consolidation, shared reality and related constructs
  E8 mediation: verification -> shared reality -> consolidation
  E9 robustness: suspicion, prior recruitment experience, attrition
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from stats_helpers import (
    apa_p, clean_term, cohens_d, cohens_dz, descriptives,
    mixed_2level, partial_eta_sq, type3_anova,
)

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"
SEQ_ORDER = ["first", "middle", "last"]


def jsonable(obj):
    """Pandas to_dict can yield tuple keys (MultiIndex); JSON needs string keys."""
    if isinstance(obj, dict):
        return {"|".join(map(str, k)) if isinstance(k, tuple) else str(k): jsonable(v)
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    return obj


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def report_anova(table: pd.DataFrame, label: str) -> list[dict]:
    print(f"\n--- {label} ---")
    out = []
    for _, r in table[table["term"] != "Intercept"].iterrows():
        print(f"  {clean_term(r['term']):<40s} F({r['df1']}, {r['df2']}) = {r['F']:6.2f}, "
              f"{apa_p(r['p'])}, eta2p = {r['eta2p']:.3f} [{r['ci_low']:.3f}, {r['ci_high']:.3f}]")
        out.append(dict(term=clean_term(r["term"]), df1=int(r["df1"]), df2=int(r["df2"]),
                        F=float(r["F"]), p=float(r["p"]), eta2p=float(r["eta2p"]),
                        ci_low=float(r["ci_low"]), ci_high=float(r["ci_high"])))
    return out


def ttest_report(a, b, label: str) -> dict:
    a = np.asarray(a, float); a = a[~np.isnan(a)]
    b = np.asarray(b, float); b = b[~np.isnan(b)]
    res = stats.ttest_ind(a, b, equal_var=False)
    d = cohens_d(a, b)
    print(f"  {label}: M1 = {a.mean():.2f} (SD = {a.std(ddof=1):.2f}, n = {len(a)}), "
          f"M2 = {b.mean():.2f} (SD = {b.std(ddof=1):.2f}, n = {len(b)}), "
          f"t({res.df:.1f}) = {res.statistic:.2f}, {apa_p(res.pvalue)}, "
          f"d = {d['d']:.2f} [{d['ci_low']:.2f}, {d['ci_high']:.2f}]")
    return dict(label=label, m1=float(a.mean()), sd1=float(a.std(ddof=1)), n1=len(a),
                m2=float(b.mean()), sd2=float(b.std(ddof=1)), n2=len(b),
                t=float(res.statistic), df=float(res.df), p=float(res.pvalue),
                d=d["d"], d_low=d["ci_low"], d_high=d["ci_high"])


def load():
    p = pd.read_csv(PROC / "participants.csv", low_memory=False)
    p["sequence"] = pd.Categorical(p["sequence"], categories=SEQ_ORDER + ["none"])
    t = pd.read_csv(PROC / "trials.csv", low_memory=False)
    return p, t


def main() -> None:
    RES.mkdir(exist_ok=True)
    p, trials = load()
    soc = p[p["ver_source"] == "social"].copy()
    soc["sequence"] = soc["sequence"].cat.remove_unused_categories()
    results: dict = {}

    # ==================================================== E1 shared-reality trajectory
    section("E1. SHARED-REALITY TRAJECTORY ACROSS ROUNDS")
    traj_wide = p[p["srt_T0"].notna()].copy()
    long = traj_wide.melt(
        id_vars=["ResponseId", "condition", "verification", "sequence", "inc_pos"],
        value_vars=["srt_T0", "srt_T1", "srt_T3", "srt_T5"],
        var_name="timepoint", value_name="srt",
    )
    long["round"] = long["timepoint"].str.replace("srt_T", "").astype(int)
    print("\nMeans by condition and timepoint:")
    pivot = long.pivot_table(index=["verification", "sequence"], columns="round",
                             values="srt", aggfunc="mean", observed=True).round(1)
    print(pivot.to_string())
    results["trajectory_means"] = pivot.reset_index().to_dict("records")
    results["trajectory_desc"] = descriptives(
        long, "srt", ["verification", "sequence", "round"]).to_dict("records")

    # Is the slider at the odd round pulled toward the odd round's feedback?
    # For each participant compute the shared-reality reading taken immediately after
    # the inconsistent round, and the mean of the readings after consistent rounds.
    soc_traj = long[long["verification"] != "control"].copy()
    soc_traj["is_inc_round"] = soc_traj["round"] == soc_traj["inc_pos"]
    post = soc_traj[soc_traj["round"] > 0]
    per_sub = (
        post.groupby(["ResponseId", "verification", "sequence", "is_inc_round"], observed=True)["srt"]
        .mean().unstack("is_inc_round")
    )
    per_sub.columns = ["consistent_rounds", "inconsistent_round"]
    per_sub = per_sub.dropna().reset_index()
    print("\nShared reality after the inconsistent round vs. after consistent rounds:")
    for ver in ["yes", "no"]:
        sub = per_sub[per_sub["verification"] == ver]
        diff = sub["inconsistent_round"] - sub["consistent_rounds"]
        dz = cohens_dz(diff.values)
        t_res = stats.ttest_rel(sub["inconsistent_round"], sub["consistent_rounds"])
        print(f"  verification = {ver}: inconsistent M = {sub['inconsistent_round'].mean():.1f}, "
              f"consistent M = {sub['consistent_rounds'].mean():.1f}, "
              f"t({len(sub)-1}) = {t_res.statistic:.2f}, {apa_p(t_res.pvalue)}, "
              f"dz = {dz['dz']:.2f} [{dz['ci_low']:.2f}, {dz['ci_high']:.2f}]")
        results[f"odd_round_shift_{ver}"] = dict(
            m_inconsistent=float(sub["inconsistent_round"].mean()),
            m_consistent=float(sub["consistent_rounds"].mean()),
            t=float(t_res.statistic), df=int(len(sub) - 1), p=float(t_res.pvalue),
            dz=dz["dz"], dz_low=dz["ci_low"], dz_high=dz["ci_high"], n=int(len(sub)))

    # Growth model over the post-feedback readings.
    grow = long[(long["round"] > 0) & (long["verification"] != "control")].copy()
    grow["sequence"] = grow["sequence"].cat.remove_unused_categories()
    grow["round_c"] = grow["round"] - 3
    model = smf.mixedlm("srt ~ round_c * C(verification) * C(sequence)", grow,
                        groups=grow["ResponseId"]).fit()
    print("\nGrowth model (random intercepts), fixed effects:")
    print(model.summary().tables[1])
    results["trajectory_model"] = {
        name: dict(b=float(model.params[name]), se=float(model.bse[name]),
                   z=float(model.tvalues[name]), p=float(model.pvalues[name]))
        for name in model.params.index}

    # Did the control condition drift at all?
    ctrl = long[long["verification"] == "control"]
    ctrl_desc = ctrl.groupby("round")["srt"].agg(["mean", "std", "count"]).round(2)
    print("\nControl condition trajectory (no feedback of any kind):")
    print(ctrl_desc.to_string())
    ctrl_wide = traj_wide[traj_wide["verification"] == "control"]
    t_ctrl = stats.ttest_rel(ctrl_wide["srt_T5"], ctrl_wide["srt_T0"])
    print(f"  T5 vs T0: t({len(ctrl_wide)-1}) = {t_ctrl.statistic:.2f}, {apa_p(t_ctrl.pvalue)}")
    results["control_trajectory"] = ctrl_desc.reset_index().to_dict("records")
    results["control_drift"] = dict(t=float(t_ctrl.statistic), p=float(t_ctrl.pvalue),
                                    df=int(len(ctrl_wide) - 1))

    # ============================================ E2 social vs informational verification
    section("E2. SOCIAL VS INFORMATIONAL VERIFICATION (middle position only)")
    mid = p[(p["sequence"] == "middle") & (p["ver_source"] != "none")].copy()
    mid["sequence"] = mid["sequence"].cat.remove_unused_categories()
    print("\nCell sizes:")
    print(mid.groupby(["ver_source", "verification"], observed=True).size().to_string())
    print("\nd' (mean index) by source and verification:")
    print(descriptives(mid, "dprime_mean", ["ver_source", "verification"]).to_string(index=False))
    results["source_desc"] = descriptives(mid, "dprime_mean", ["ver_source", "verification"]).to_dict("records")

    mixed_src = mixed_2level(mid, "dprime_chosen", "dprime_notchosen",
                             ["verification", "ver_source"])
    results["source_anova"] = report_anova(
        mixed_src["table"], "2 (verification) x 2 (source) x 2 (applicant) mixed ANOVA")

    print("\nSimple effects of verification within each source:")
    src_simple = {}
    for src in ["social", "informational"]:
        sub = mid[mid["ver_source"] == src]
        src_simple[src] = ttest_report(
            sub.loc[sub["verification"] == "yes", "dprime_mean"],
            sub.loc[sub["verification"] == "no", "dprime_mean"], f"  {src}")
    results["source_simple"] = src_simple

    print("\nConfidence in own decisions by source:")
    tbl, _ = type3_anova(mid.dropna(subset=["confidence"]),
                         "confidence ~ C(verification, Sum) * C(ver_source, Sum)")
    results["confidence_source_anova"] = report_anova(tbl, "Confidence: 2 x 2")

    # ==================================================== E3 the no-feedback control
    section("E3. CONTROL CONDITION (no verification, no feedback)")
    ctrl_d = p[p["verification"] == "control"]
    print(f"\nControl d': chosen M = {ctrl_d['dprime_chosen'].mean():.2f}, "
          f"non-chosen M = {ctrl_d['dprime_notchosen'].mean():.2f}, "
          f"overall M = {ctrl_d['dprime_mean'].mean():.2f} (SD = {ctrl_d['dprime_mean'].std():.2f}, n = {len(ctrl_d)})")
    print("\nControl vs each social arm (overall consolidation index):")
    ctrl_res = {}
    for ver in ["yes", "no"]:
        ctrl_res[f"social_{ver}"] = ttest_report(
            soc.loc[soc["verification"] == ver, "dprime_mean"],
            ctrl_d["dprime_mean"], f"  social verification = {ver} vs control")
    for src_ver in [("informational", "yes"), ("informational", "no")]:
        sub = p[(p["ver_source"] == src_ver[0]) & (p["verification"] == src_ver[1])]
        ctrl_res[f"{src_ver[0]}_{src_ver[1]}"] = ttest_report(
            sub["dprime_mean"], ctrl_d["dprime_mean"],
            f"  {src_ver[0]} verification = {src_ver[1]} vs control")
    results["control_contrasts"] = ctrl_res

    print("\nOmnibus one-way ANOVA across all nine conditions:")
    tbl, _ = type3_anova(p, "dprime_mean ~ C(condition, Sum)")
    results["omnibus_condition"] = report_anova(tbl, "d' by condition (9 levels)")

    # ==================================== E4 trial-level mixed-effects models
    section("E4. TRIAL-LEVEL MIXED-EFFECTS MODELS")
    tr = trials[trials["ver_source"] == "social"].copy()
    tr["pos"] = (tr["valence"] == "positive").astype(int)
    tr["chosen_i"] = tr["chosen"].astype(int)
    tr["ver_i"] = (tr["verification"] == "yes").astype(int)
    print(f"\nN trials = {len(tr)}, participants = {tr['ResponseId'].nunique()}")
    print("Logistic GEE (exchangeable working correlation, clustered by participant):")
    print("  yes ~ chosen * valence * verification")
    import statsmodels.api as sm
    gee = smf.gee("yes ~ chosen_i * pos * ver_i", groups="ResponseId", data=tr,
                  family=sm.families.Binomial(),
                  cov_struct=sm.cov_struct.Exchangeable()).fit()
    print(gee.summary().tables[1])
    results["trial_gee_or"] = {
        name: dict(b=float(gee.params[name]), se=float(gee.bse[name]),
                   z=float(gee.tvalues[name]), p=float(gee.pvalues[name]),
                   odds_ratio=float(np.exp(gee.params[name])))
        for name in gee.params.index}

    # The consolidation effect at trial level = chosen x valence interaction; the
    # verification hypothesis is the three-way term.
    print("\nChoice-consistent endorsement rate by verification:")
    cc = tr.groupby(["ResponseId", "verification", "choice_consistent"], observed=True)["yes"].mean().unstack()
    cc.columns = ["inconsistent_trait", "consistent_trait"]
    cc = cc.reset_index()
    cc["gap"] = cc["consistent_trait"] - cc["inconsistent_trait"]
    print(cc.groupby("verification", observed=True)[["consistent_trait", "inconsistent_trait", "gap"]].mean().round(3).to_string())
    results["consistency_gap"] = ttest_report(
        cc.loc[cc["verification"] == "yes", "gap"],
        cc.loc[cc["verification"] == "no", "gap"], "choice-consistency gap: ver vs no-ver")

    # ============================ E5 verified vs inconsistent rounds, within participant
    section("E5. WITHIN-PARTICIPANT: CONSOLIDATION FOR THE ODD ROUND'S APPLICANTS")
    tr["odd"] = tr["is_inconsistent_round"].astype("float")
    per = (tr.groupby(["ResponseId", "verification", "sequence", "odd"], observed=True)
             .apply(lambda g: pd.Series({
                 "cc_rate": g["yes"].where(g["choice_consistent"] == 1).mean(),
                 "ic_rate": g["yes"].where(g["choice_consistent"] == 0).mean(),
             }), include_groups=False)
             .reset_index())
    per["gap"] = per["cc_rate"] - per["ic_rate"]
    wide = per.pivot_table(index=["ResponseId", "verification", "sequence"],
                           columns="odd", values="gap", observed=True).dropna()
    wide.columns = ["consistent_rounds", "odd_round"]
    wide = wide.reset_index()
    print("\nChoice-consistency gap for applicants from the odd round vs the other rounds:")
    for ver in ["yes", "no"]:
        sub = wide[wide["verification"] == ver]
        diff = (sub["odd_round"] - sub["consistent_rounds"]).values
        dz = cohens_dz(diff)
        t_res = stats.ttest_rel(sub["odd_round"], sub["consistent_rounds"])
        print(f"  verification = {ver}: odd M = {sub['odd_round'].mean():.3f}, "
              f"other M = {sub['consistent_rounds'].mean():.3f}, "
              f"t({len(sub)-1}) = {t_res.statistic:.2f}, {apa_p(t_res.pvalue)}, "
              f"dz = {dz['dz']:.2f} [{dz['ci_low']:.2f}, {dz['ci_high']:.2f}]")
        results[f"odd_round_consolidation_{ver}"] = dict(
            m_odd=float(sub["odd_round"].mean()), m_other=float(sub["consistent_rounds"].mean()),
            t=float(t_res.statistic), df=int(len(sub) - 1), p=float(t_res.pvalue),
            dz=dz["dz"], dz_low=dz["ci_low"], dz_high=dz["ci_high"], n=int(len(sub)))

    # Serial position of the hiring round, irrespective of the manipulation.
    print("\nChoice-consistency gap by serial position of the hiring round:")
    serial = (tr.groupby(["ResponseId", "hiringTrial"], observed=True)
                .apply(lambda g: g["yes"].where(g["choice_consistent"] == 1).mean()
                       - g["yes"].where(g["choice_consistent"] == 0).mean(),
                       include_groups=False)
                .rename("gap").reset_index())
    print(serial.groupby("hiringTrial")["gap"].agg(["mean", "std", "count"]).round(3).to_string())
    results["serial_position"] = serial.groupby("hiringTrial")["gap"].agg(
        ["mean", "std", "count"]).reset_index().to_dict("records")
    sp_model = smf.mixedlm("gap ~ C(hiringTrial)", serial, groups=serial["ResponseId"]).fit()
    print(f"  Serial-position model LRT vs intercept-only: see coefficients")
    print(sp_model.summary().tables[1])

    # ======================================================== E6 response latencies
    section("E6. RESPONSE LATENCIES")
    clean = trials[(~trials["rt_outlier"]) & (trials["ver_source"] == "social")].copy()
    print(f"\nTrials retained after within-participant IQR trimming: {len(clean)} "
          f"({100*len(clean)/len(trials[trials['ver_source']=='social']):.1f}%)")
    lat = (clean.groupby(["ResponseId", "verification", "sequence", "applicant"], observed=True)["rt"]
                .mean().reset_index())
    lat_wide = lat.pivot_table(index=["ResponseId", "verification", "sequence"],
                               columns="applicant", values="rt", observed=True).dropna().reset_index()
    lat_wide["sequence"] = pd.Categorical(lat_wide["sequence"], categories=SEQ_ORDER)
    print("\nMean RT (ms) by cell:")
    print(lat_wide.groupby(["verification", "sequence"], observed=True)[["chosen", "notchosen"]].mean().round(0).to_string())
    mixed_lat = mixed_2level(lat_wide, "chosen", "notchosen", ["verification", "sequence"])
    results["latency_anova"] = report_anova(mixed_lat["table"], "RT mixed ANOVA")
    results["latency_desc"] = lat_wide.groupby(["verification", "sequence"], observed=True)[
        ["chosen", "notchosen"]].agg(["mean", "std"]).round(1).reset_index().to_dict("records")

    # Latency by choice-consistency of the attribution
    cons_lat = (clean.groupby(["ResponseId", "verification", "choice_consistent"], observed=True)["rt"]
                     .mean().unstack().dropna())
    cons_lat.columns = ["inconsistent", "consistent"]
    cons_lat = cons_lat.reset_index()
    print("\nRT for choice-consistent vs choice-inconsistent attributions:")
    dz = cohens_dz((cons_lat["consistent"] - cons_lat["inconsistent"]).values)
    t_res = stats.ttest_rel(cons_lat["consistent"], cons_lat["inconsistent"])
    print(f"  consistent M = {cons_lat['consistent'].mean():.0f} ms, "
          f"inconsistent M = {cons_lat['inconsistent'].mean():.0f} ms, "
          f"t({len(cons_lat)-1}) = {t_res.statistic:.2f}, {apa_p(t_res.pvalue)}, dz = {dz['dz']:.2f}")
    results["latency_consistency"] = dict(
        m_consistent=float(cons_lat["consistent"].mean()),
        m_inconsistent=float(cons_lat["inconsistent"].mean()),
        t=float(t_res.statistic), df=int(len(cons_lat) - 1), p=float(t_res.pvalue), dz=dz["dz"])

    # =================================================================== E7 correlations
    section("E7. CORRELATIONS")
    corr_vars = ["dprime_mean", "dprime_chosen", "dprime_notchosen", "srt_scale",
                 "epistemic_trust", "relational_motivation", "srt_end", "confidence"]
    cmat = soc[corr_vars].corr()
    print("\nSocial conditions, Pearson r:")
    print(cmat.round(3).to_string())
    results["corr_matrix"] = cmat.round(4).to_dict()

    print("\nKey correlations with 95% CIs (Holm-adjusted across the six shared-reality tests):")
    pairs = [("dprime_mean", "srt_scale"), ("dprime_mean", "epistemic_trust"),
             ("dprime_mean", "relational_motivation"), ("dprime_mean", "srt_end"),
             ("dprime_mean", "confidence"), ("dprime_chosen", "srt_scale")]
    raw_p, rows = [], []
    for a, b in pairs:
        sub = soc[[a, b]].dropna()
        r, pv = stats.pearsonr(sub[a], sub[b])
        n = len(sub)
        z = np.arctanh(r); se = 1 / np.sqrt(n - 3)
        lo, hi = np.tanh(z - 1.96 * se), np.tanh(z + 1.96 * se)
        rows.append(dict(a=a, b=b, r=float(r), n=int(n), p=float(pv),
                         ci_low=float(lo), ci_high=float(hi)))
        raw_p.append(pv)
    from statsmodels.stats.multitest import multipletests
    adj = multipletests(raw_p, method="holm")[1]
    for row, pa in zip(rows, adj):
        row["p_adj"] = float(pa)
        print(f"  r({row['n']-2}) = {row['r']:+.3f} [{row['ci_low']:+.3f}, {row['ci_high']:+.3f}], "
              f"{apa_p(row['p'])}, p_adj = {pa:.3f}   {row['a']} ~ {row['b']}")
    results["correlations"] = rows

    # ===================================================================== E8 mediation
    section("E8. MEDIATION: verification -> shared reality -> consolidation")
    med = soc.dropna(subset=["srt_scale", "dprime_mean"]).copy()
    med["ver_i"] = (med["verification"] == "yes").astype(int)
    a_model = smf.ols("srt_scale ~ ver_i", med).fit()
    b_model = smf.ols("dprime_mean ~ ver_i + srt_scale", med).fit()
    c_model = smf.ols("dprime_mean ~ ver_i", med).fit()
    a, sa = a_model.params["ver_i"], a_model.bse["ver_i"]
    b, sb = b_model.params["srt_scale"], b_model.bse["srt_scale"]
    print(f"  a (ver -> SR-T)        = {a:.3f} (SE = {sa:.3f}), {apa_p(a_model.pvalues['ver_i'])}")
    print(f"  b (SR-T -> d' | ver)   = {b:.3f} (SE = {sb:.3f}), {apa_p(b_model.pvalues['srt_scale'])}")
    print(f"  c (total)              = {c_model.params['ver_i']:.3f}, {apa_p(c_model.pvalues['ver_i'])}")
    print(f"  c' (direct)            = {b_model.params['ver_i']:.3f}, {apa_p(b_model.pvalues['ver_i'])}")

    # Bootstrap the indirect effect with closed-form least squares rather than
    # refitting the formula interface 5000 times.
    rng = np.random.default_rng(20260915)
    ver_arr = med["ver_i"].to_numpy(float)
    srt_arr = med["srt_scale"].to_numpy(float)
    dp_arr = med["dprime_mean"].to_numpy(float)
    n_obs = len(med)
    boot = []
    for _ in range(5000):
        idx = rng.integers(0, n_obs, n_obs)
        v, s_, d_ = ver_arr[idx], srt_arr[idx], dp_arr[idx]
        xa = np.column_stack([np.ones(n_obs), v])
        xb = np.column_stack([np.ones(n_obs), v, s_])
        try:
            aa = np.linalg.lstsq(xa, s_, rcond=None)[0][1]
            bb = np.linalg.lstsq(xb, d_, rcond=None)[0][2]
        except np.linalg.LinAlgError:
            continue
        boot.append(aa * bb)
    boot = np.array(boot)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    print(f"  Indirect effect ab = {a*b:.4f}, bootstrap 95% CI [{lo:.4f}, {hi:.4f}] "
          f"({len(boot)} resamples)")
    results["mediation"] = dict(a=float(a), b=float(b), c=float(c_model.params["ver_i"]),
                                c_prime=float(b_model.params["ver_i"]), ab=float(a * b),
                                ci_low=float(lo), ci_high=float(hi), n=int(len(med)))

    # =================================================================== E9 robustness
    section("E9. ROBUSTNESS CHECKS")
    print("\n(a) Participants who believed the partner was genuine:")
    bel = soc[soc["believed_source"]]
    print(f"  n = {len(bel)} of {len(soc)}")
    if len(bel) > 20:
        results["robust_believers"] = ttest_report(
            bel.loc[bel["verification"] == "yes", "dprime_mean"],
            bel.loc[bel["verification"] == "no", "dprime_mean"], "  verification effect")

    print("\n(b) Excluding participants with prior recruitment experience:")
    norec = soc[soc["recruit_experience"] == "No"]
    results["robust_norecruit"] = ttest_report(
        norec.loc[norec["verification"] == "yes", "dprime_mean"],
        norec.loc[norec["verification"] == "no", "dprime_mean"], "  verification effect")

    print("\n(c) Recruitment experience as a covariate:")
    tbl, _ = type3_anova(soc.dropna(subset=["dprime_mean", "recruit_experience"]),
                         "dprime_mean ~ C(verification, Sum) * C(sequence, Sum) + C(recruit_experience, Sum)")
    results["robust_covariate"] = report_anova(tbl, "d' with recruitment experience covariate")

    print("\n(d) Suspicion as a moderator:")
    tbl, _ = type3_anova(soc, "dprime_mean ~ C(verification, Sum) * C(believed_source, Sum)")
    results["robust_suspicion_mod"] = report_anova(tbl, "verification x believed partner")

    print("\n(e) Differential attrition across conditions (raw export):")
    raw = pd.read_csv(ROOT / "data" / "raw" / "SocVer232_real.csv", skiprows=[1, 2], low_memory=False)
    raw["dropped"] = ~raw["ResponseId"].isin(p["ResponseId"])
    cross = pd.crosstab(raw.loc[raw["condition"].notna(), "condition"],
                        raw.loc[raw["condition"].notna(), "dropped"])
    chi2, pv, dof, _ = stats.chi2_contingency(cross)
    print(cross.to_string())
    print(f"  chi2({dof}) = {chi2:.2f}, {apa_p(pv)}")
    results["attrition"] = dict(chi2=float(chi2), df=int(dof), p=float(pv),
                                table={str(k): {str(kk): int(vv) for kk, vv in v.items()}
                                       for k, v in cross.to_dict().items()})

    with open(RES / "exploratory.json", "w") as fh:
        json.dump(jsonable(results), fh, indent=2, default=str)
    print(f"\nSaved -> {RES / 'exploratory.json'}")


if __name__ == "__main__":
    main()
