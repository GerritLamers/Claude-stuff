"""
Full analysis suite for the SocVer232 / SV2 experiment, corrected dependent variable.

Everything is written to results/v2/analyses.json so that the report builder never
recomputes a number.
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

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats_helpers import (cohens_d, cohens_dz, descriptives, mixed_2level,
                           partial_eta_sq, type3_anova)
from v2_origin import build as build_origin

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = ROOT / "results" / "v2"
RNG = np.random.default_rng(20260917)

SEQ = ["first", "middle", "last"]


def welch(a: pd.Series, b: pd.Series) -> dict:
    a, b = a.dropna().to_numpy(float), b.dropna().to_numpy(float)
    t, p = stats.ttest_ind(a, b, equal_var=False)
    df = (a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) ** 2 / (
        (a.var(ddof=1) / len(a)) ** 2 / (len(a) - 1) + (b.var(ddof=1) / len(b)) ** 2 / (len(b) - 1)
    )
    d = cohens_d(a, b)
    return dict(t=float(t), df=float(df), p=float(p), p_one=float(p / 2 if t > 0 else 1 - p / 2),
                m1=float(a.mean()), sd1=float(a.std(ddof=1)), n1=int(len(a)),
                m2=float(b.mean()), sd2=float(b.std(ddof=1)), n2=int(len(b)),
                d=d["d"], d_low=d["ci_low"], d_high=d["ci_high"])


def paired(x: pd.Series, y: pd.Series) -> dict:
    f = pd.concat([x, y], axis=1).dropna()
    a, b = f.iloc[:, 0].to_numpy(float), f.iloc[:, 1].to_numpy(float)
    t, p = stats.ttest_rel(a, b)
    dz = cohens_dz(a - b)
    return dict(t=float(t), df=int(len(a) - 1), p=float(p), n=int(len(a)),
                m1=float(a.mean()), sd1=float(a.std(ddof=1)),
                m2=float(b.mean()), sd2=float(b.std(ddof=1)),
                dz=dz["dz"], dz_low=dz["ci_low"], dz_high=dz["ci_high"])


def _one_sample(x: pd.Series) -> dict:
    v = x.dropna().to_numpy(float)
    t, p = stats.ttest_1samp(v, 0)
    dz = cohens_dz(v)
    return dict(t=float(t), df=int(len(v) - 1), p=float(p), m=float(v.mean()),
                sd=float(v.std(ddof=1)), dz=dz["dz"], dz_low=dz["ci_low"], dz_high=dz["ci_high"])


def anova_records(tbl: pd.DataFrame) -> list[dict]:
    from stats_helpers import clean_term
    return [dict(term=clean_term(r.term), df1=int(r.df1), df2=int(r.df2), F=float(r.F),
                 p=float(r.p), eta2p=float(r.eta2p), ci_low=float(r.ci_low), ci_high=float(r.ci_high))
            for r in tbl.itertuples() if r.term != "Intercept"]


def holm(pvals: list[float]) -> list[float]:
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * pvals[idx]
        run = max(run, val)
        adj[idx] = min(run, 1.0)
    return adj.tolist()


def corr_ci(x: pd.Series, y: pd.Series) -> dict:
    f = pd.concat([x, y], axis=1).dropna()
    a, b = f.iloc[:, 0], f.iloc[:, 1]
    r, p = stats.pearsonr(a, b)
    n = len(f)
    z = np.arctanh(r)
    se = 1 / np.sqrt(n - 3)
    lo, hi = np.tanh(z - 1.96 * se), np.tanh(z + 1.96 * se)
    return dict(r=float(r), p=float(p), n=int(n), ci_low=float(lo), ci_high=float(hi))


# =============================================================================== main
def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    P = pd.read_csv(PROC / "v2_participants.csv")
    T = pd.read_csv(PROC / "v2_trials.csv")
    T = T[T["response_id"].isin(P["response_id"])]
    cascade = pd.read_csv(PROC / "v2_exclusions.csv")
    scales = pd.read_csv(PROC / "v2_scales.csv")

    for col, cats in [("verification", ["yes", "no", "control"]), ("sequence", SEQ + ["none"]),
                      ("ver_source", ["social", "informational", "none"])]:
        P[col] = pd.Categorical(P[col], categories=cats)

    social = P[P["ver_source"] == "social"].copy()
    info = P[P["ver_source"] == "informational"].copy()
    control = P[P["ver_source"] == "none"].copy()
    middle = P[(P["sequence"] == "middle") & (P["ver_source"] != "none")].copy()

    R: dict = {}

    # ---------------------------------------------------------------- 1. sample
    R["exclusions"] = cascade.to_dict("records")
    R["scales"] = scales.to_dict("records")
    R["n_total"] = int(len(P))
    R["cells"] = (P.groupby(["ver_source", "verification", "sequence"], observed=True)
                  .size().reset_index(name="n").to_dict("records"))
    R["demographics"] = dict(
        age_m=float(P["age"].mean()), age_sd=float(P["age"].std(ddof=1)),
        age_min=float(P["age"].min()), age_max=float(P["age"].max()),
        gender=P["gender"].value_counts().to_dict(),
        education=P["education"].value_counts().to_dict(),
        hiring_experience_n=int(P["hiring_experience"].sum()),
        believed_n=int(P["believed"].sum()),
        mobile_n=int(P["mobile"].sum()),
        duration_median=float(P["duration_min"].median()),
        duration_iqr=[float(P["duration_min"].quantile(.25)), float(P["duration_min"].quantile(.75))],
    )

    # ------------------------------------------------------- 2. participant origin
    origin = build_origin(P)
    origin.to_csv(PROC / "v2_origin.csv", index=False)
    ct = pd.crosstab(origin["origin_indicator"], origin["verification"])
    chi2, pchi, dfchi, _ = stats.chi2_contingency(ct.values)
    R["origin"] = dict(
        form=origin["form"].value_counts().to_dict(),
        register=origin["register"].value_counts().to_dict(),
        indicator=origin["origin_indicator"].value_counts().to_dict(),
        provenance=origin.loc[origin["provenance"] != "", "provenance"].value_counts().to_dict(),
        uk_examples=origin.loc[origin["uk_marker"] != "", "nickname"].tolist(),
        us_examples=origin.loc[origin["us_marker"] != "", "nickname"].tolist(),
        british_tokens=sorted({t for s in origin["british_tokens"] for t in str(s).split("; ") if t}),
        american_tokens=sorted({t for s in origin["american_tokens"] for t in str(s).split("; ") if t}),
        by_condition_chi2=dict(chi2=float(chi2), df=int(dfchi), p=float(pchi)),
        n_diagnostic=int((origin["origin_indicator"] != "undetermined").sum()),
        collection_window=[str(P["recorded"].min()), str(P["recorded"].max())],
    )
    # Does the (weak) origin indicator move the DV?
    sub = P.assign(ind=origin["origin_indicator"].values)
    sub = sub[sub["ind"].isin(["British/Irish", "North American", "non-Anglophone name provenance"])]
    if sub["ind"].nunique() > 1:
        groups = [g["dprime_overall"].dropna() for _, g in sub.groupby("ind")]
        f, pf = stats.f_oneway(*groups)
        R["origin"]["dv_oneway"] = dict(F=float(f), p=float(pf),
                                        df1=len(groups) - 1, df2=int(len(sub) - len(groups)),
                                        means={k: float(g["dprime_overall"].mean())
                                               for k, g in sub.groupby("ind")})

    # ------------------------------------------------- 3. manipulation check
    R["manipulation"] = dict(
        social=welch(social.loc[social["verification"] == "yes", "manip_recall"],
                     social.loc[social["verification"] == "no", "manip_recall"]),
        informational=welch(info.loc[info["verification"] == "yes", "manip_recall_info"],
                            info.loc[info["verification"] == "no", "manip_recall_info"]),
    )

    # --------------------------------------------- 4. shared reality & relational
    R["selfreport"] = {}
    for key, col in [("srt", "srt"), ("trust", "trust"), ("relmot", "relmot"),
                     ("slider_final", "srt_slider_final"), ("confidence", "confidence")]:
        R["selfreport"][key] = welch(social.loc[social["verification"] == "yes", col],
                                     social.loc[social["verification"] == "no", col])
    R["selfreport_anova"] = {}
    for key, col in [("srt", "srt"), ("trust", "trust"), ("relmot", "relmot"),
                     ("slider_final", "srt_slider_final"), ("confidence", "confidence")]:
        tbl, _ = type3_anova(social.rename(columns={col: "_dv"}),
                             "_dv ~ C(verification, Sum) * C(sequence, Sum)")
        R["selfreport_anova"][key] = anova_records(tbl)

    # ------------------------------------------ 5. shared-reality trajectory
    traj = social.melt(id_vars=["response_id", "verification", "sequence", "inc_pos"],
                       value_vars=["srt_t0", "srt_t1", "srt_t3", "srt_t5"],
                       var_name="timepoint", value_name="slider")
    traj["round"] = traj["timepoint"].str.extract(r"t(\d)").astype(int)
    R["trajectory"] = dict(
        means=descriptives(traj, "slider", ["verification", "sequence", "round"]).to_dict("records"),
        control=descriptives(control.melt(id_vars=["response_id"],
                                          value_vars=["srt_t0", "srt_t1", "srt_t3", "srt_t5"],
                                          var_name="timepoint", value_name="slider")
                             .assign(round=lambda d: d["timepoint"].str.extract(r"t(\d)").astype(int)),
                             "slider", ["round"]).to_dict("records"),
    )
    # Reading taken right after the odd round vs the mean of the other post-round readings.
    rows = []
    for _, r in social.iterrows():
        post = {1: r["srt_t1"], 3: r["srt_t3"], 5: r["srt_t5"]}
        odd = int(r["inc_pos"])
        others = [v for k, v in post.items() if k != odd]
        rows.append(dict(verification=r["verification"], odd=post[odd], rest=float(np.nanmean(others))))
    odd_df = pd.DataFrame(rows)
    R["trajectory"]["odd_round"] = {
        v: paired(g["odd"], g["rest"]) for v, g in odd_df.groupby("verification", observed=True)
    }
    R["trajectory"]["control_stability"] = paired(control["srt_t5"], control["srt_t0"])

    # ================================================== 6. PRIMARY: consolidation
    def primary(dv_chosen: str, dv_notchosen: str, frame: pd.DataFrame) -> dict:
        res = mixed_2level(frame, dv_chosen, dv_notchosen, ["verification", "sequence"])
        return dict(table=anova_records(res["table"]), data=res["data"])

    prim = primary("dprime_chosen", "dprime_notchosen", social)
    R["primary_anova"] = prim["table"]
    R["primary_desc"] = descriptives(social, "dprime_overall", ["verification", "sequence"]).to_dict("records")
    R["primary_desc_chosen"] = descriptives(social, "dprime_chosen", ["verification", "sequence"]).to_dict("records")
    R["primary_desc_notchosen"] = descriptives(social, "dprime_notchosen", ["verification", "sequence"]).to_dict("records")
    R["within_applicant"] = paired(social["dprime_chosen"], social["dprime_notchosen"])
    R["verification_overall"] = welch(social.loc[social["verification"] == "yes", "dprime_overall"],
                                      social.loc[social["verification"] == "no", "dprime_overall"])
    R["verification_chosen"] = welch(social.loc[social["verification"] == "yes", "dprime_chosen"],
                                     social.loc[social["verification"] == "no", "dprime_chosen"])
    R["verification_notchosen"] = welch(social.loc[social["verification"] == "yes", "dprime_notchosen"],
                                        social.loc[social["verification"] == "no", "dprime_notchosen"])
    R["verification_gap"] = welch(social.loc[social["verification"] == "yes", "gap"],
                                  social.loc[social["verification"] == "no", "gap"])

    # endorsement rates for the four cells
    R["endorsement"] = {
        f"{v}_{c}": dict(
            m=float(social.loc[social["verification"] == v, f"p_{c}"].mean()),
            sd=float(social.loc[social["verification"] == v, f"p_{c}"].std(ddof=1)))
        for v in ["yes", "no"]
        for c in ["chosen_pos", "chosen_neg", "notchosen_pos", "notchosen_neg"]
    }

    # ------------------------------- 7. the inconsistent round analysed in its own right
    inc = {}
    inc["desc"] = descriptives(social, "dprime_overall_inc", ["verification"]).to_dict("records")
    inc["desc_seq"] = descriptives(social, "dprime_overall_inc",
                                   ["verification", "sequence"]).to_dict("records")
    inc["desc_gap"] = descriptives(social, "gap_inc", ["verification"]).to_dict("records")
    inc["within_applicant"] = paired(social["dprime_chosen_inc"], social["dprime_notchosen_inc"])
    inc["gap_vs_zero"] = _one_sample(social["gap_inc"])
    inc["verification_dprime"] = welch(social.loc[social["verification"] == "yes", "dprime_overall_inc"],
                                       social.loc[social["verification"] == "no", "dprime_overall_inc"])
    inc["verification_gap"] = welch(social.loc[social["verification"] == "yes", "gap_inc"],
                                    social.loc[social["verification"] == "no", "gap_inc"])
    tbl, _ = type3_anova(social.rename(columns={"dprime_overall_inc": "_dv"}),
                         "_dv ~ C(verification, Sum) * C(sequence, Sum)")
    inc["anova"] = anova_records(tbl)
    inc["desc_seq_pooled"] = descriptives(social, "dprime_overall_inc", ["sequence"]).to_dict("records")
    inc["seq_contrasts"] = {
        f"{a}_vs_{b}": welch(social.loc[social["sequence"] == a, "dprime_overall_inc"],
                             social.loc[social["sequence"] == b, "dprime_overall_inc"])
        for a, b in [("middle", "first"), ("last", "first"), ("middle", "last")]}

    # Round type x condition. Under verification the consistent rounds are the agreeing
    # ones and the inconsistent round is the disagreement; under no verification the
    # mapping reverses. A crossover therefore means that the feedback of a given round
    # governs how the applicants seen in THAT round are later described.
    rt = social[["response_id", "verification", "sequence", "gap", "gap_inc",
                 "dprime_overall", "dprime_overall_inc"]].dropna()
    inc["roundtype_anova_gap"] = anova_records(
        mixed_2level(rt, "gap", "gap_inc", ["verification"])["table"])
    inc["roundtype_anova_dprime"] = anova_records(
        mixed_2level(rt, "dprime_overall", "dprime_overall_inc", ["verification"])["table"])
    inc["roundtype_simple"] = {
        v: paired(g["gap"], g["gap_inc"]) for v, g in rt.groupby("verification", observed=True)}
    # Re-expressed as the feedback the round itself carried.
    agree = pd.concat([rt.loc[rt["verification"] == "yes", "gap"],
                       rt.loc[rt["verification"] == "no", "gap_inc"]])
    disagree = pd.concat([rt.loc[rt["verification"] == "yes", "gap_inc"],
                          rt.loc[rt["verification"] == "no", "gap"]])
    inc["by_round_feedback"] = dict(
        agree_m=float(agree.mean()), agree_sd=float(agree.std(ddof=1)), agree_n=int(len(agree)),
        disagree_m=float(disagree.mean()), disagree_sd=float(disagree.std(ddof=1)),
        disagree_n=int(len(disagree)))

    # Trial-level model on the inconsistent round alone.
    tr_i = T[(~T["consistent_round"]) & T["response_id"].isin(social["response_id"])].merge(
        social[["response_id", "verification"]], on="response_id")
    for frame in (tr_i,):
        frame["chosen_c"] = np.where(frame["chosen"], 0.5, -0.5)
        frame["valence_c"] = np.where(frame["valence"] == "positive", 0.5, -0.5)
        frame["ver_c"] = np.where(frame["verification"] == "yes", 0.5, -0.5)
    g_i = smf.gee("yes ~ chosen_c * valence_c * ver_c", groups="response_id", data=tr_i,
                  family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
    inc["gee"] = [dict(term=t, b=float(g_i.params[t]), se=float(g_i.bse[t]), z=float(g_i.tvalues[t]),
                       p=float(g_i.pvalues[t]), or_=float(np.exp(g_i.params[t])),
                       ci_low=float(np.exp(g_i.conf_int().loc[t, 0])),
                       ci_high=float(np.exp(g_i.conf_int().loc[t, 1])))
                  for t in g_i.params.index]

    # Trial-level model on all social trials, with the feedback of the round itself as a
    # predictor alongside the condition, separating a local from a global account.
    tr_all = T[T["response_id"].isin(social["response_id"])].merge(
        social[["response_id", "verification"]], on="response_id")
    tr_all["chosen_c"] = np.where(tr_all["chosen"], 0.5, -0.5)
    tr_all["valence_c"] = np.where(tr_all["valence"] == "positive", 0.5, -0.5)
    tr_all["ver_c"] = np.where(tr_all["verification"] == "yes", 0.5, -0.5)
    tr_all["agree_c"] = np.where(tr_all["ver_trial"] == "Y", 0.5, -0.5)
    g_a = smf.gee("yes ~ chosen_c * valence_c * (ver_c + agree_c)", groups="response_id",
                  data=tr_all, family=sm.families.Binomial(),
                  cov_struct=sm.cov_struct.Exchangeable()).fit()
    inc["gee_roundfeedback"] = [
        dict(term=t, b=float(g_a.params[t]), se=float(g_a.bse[t]), z=float(g_a.tvalues[t]),
             p=float(g_a.pvalues[t]), or_=float(np.exp(g_a.params[t])),
             ci_low=float(np.exp(g_a.conf_int().loc[t, 0])),
             ci_high=float(np.exp(g_a.conf_int().loc[t, 1])))
        for t in g_a.params.index]
    inc["n_trials_inc"] = int(len(tr_i))
    inc["latency"] = paired(social["rt_chosen_inc"], social["rt_notchosen_inc"])
    R["inconsistent"] = inc

    # ------------------------------------------------- 8. trial-level logistic GEE
    tr = T[T["consistent_round"] & T["response_id"].isin(social["response_id"])].merge(
        social[["response_id", "verification", "sequence"]], on="response_id")
    tr["chosen_c"] = np.where(tr["chosen"], 0.5, -0.5)
    tr["valence_c"] = np.where(tr["valence"] == "positive", 0.5, -0.5)
    tr["ver_c"] = np.where(tr["verification"] == "yes", 0.5, -0.5)
    gee = smf.gee("yes ~ chosen_c * valence_c * ver_c", groups="response_id", data=tr,
                  family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
    R["gee"] = [dict(term=t, b=float(gee.params[t]), se=float(gee.bse[t]), z=float(gee.tvalues[t]),
                     p=float(gee.pvalues[t]), or_=float(np.exp(gee.params[t])),
                     ci_low=float(np.exp(gee.conf_int().loc[t, 0])),
                     ci_high=float(np.exp(gee.conf_int().loc[t, 1])))
                for t in gee.params.index]

    # ------------------------------------------------------------- 9. latencies
    R["latency_desc"] = descriptives(social, "rt_overall", ["verification"]).to_dict("records")
    lat = mixed_2level(social, "rt_chosen", "rt_notchosen", ["verification", "sequence"])
    R["latency_anova"] = anova_records(lat["table"])
    R["latency_applicant"] = paired(social["rt_chosen"], social["rt_notchosen"])
    R["latency_consistency"] = paired(social["rt_consistent"], social["rt_inconsistent"])
    R["latency_trim_pct"] = float(100 * (1 - T["rt_keep"].mean()))

    # ------------------------------------------- 10. social vs informational
    mid = middle.copy()
    tbl, _ = type3_anova(mid.rename(columns={"dprime_overall": "_dv"}),
                         "_dv ~ C(verification, Sum) * C(ver_source, Sum)")
    R["source_anova"] = anova_records(tbl)
    R["source_desc"] = descriptives(mid, "dprime_overall", ["ver_source", "verification"]).to_dict("records")
    R["source_simple"] = dict(
        social=welch(mid.loc[(mid["ver_source"] == "social") & (mid["verification"] == "yes"), "dprime_overall"],
                     mid.loc[(mid["ver_source"] == "social") & (mid["verification"] == "no"), "dprime_overall"]),
        informational=welch(
            mid.loc[(mid["ver_source"] == "informational") & (mid["verification"] == "yes"), "dprime_overall"],
            mid.loc[(mid["ver_source"] == "informational") & (mid["verification"] == "no"), "dprime_overall"]),
    )

    # ------------------------------------------------------- 11. no-feedback control
    ctrl_dv = "dprime_overall_drop3"
    R["control"] = dict(
        m=float(control[ctrl_dv].mean()), sd=float(control[ctrl_dv].std(ddof=1)), n=int(len(control)),
        vs_zero=_one_sample(control[ctrl_dv]),
        contrasts={
            f"{src}_{v}": welch(mid.loc[(mid["ver_source"] == src) & (mid["verification"] == v), ctrl_dv],
                                control[ctrl_dv])
            for src in ["social", "informational"] for v in ["yes", "no"]},
    )
    allc = P.copy()
    f, pf = stats.f_oneway(*[g[ctrl_dv].dropna() for _, g in allc.groupby("condition")])
    R["control"]["omnibus"] = dict(F=float(f), p=float(pf), df1=int(allc["condition"].nunique() - 1),
                                   df2=int(len(allc) - allc["condition"].nunique()),
                                   **partial_eta_sq(f, allc["condition"].nunique() - 1,
                                                    len(allc) - allc["condition"].nunique()))

    # ------------------------------------------- 12. association with shared reality
    pairs = [("dprime_overall", "srt"), ("dprime_overall", "trust"), ("dprime_overall", "relmot"),
             ("dprime_overall", "srt_slider_final"), ("dprime_overall", "confidence"),
             ("dprime_chosen", "srt"), ("dprime_notchosen", "srt")]
    cors = [dict(x=a, y=b, **corr_ci(social[a], social[b])) for a, b in pairs]
    for c, padj in zip(cors, holm([c["p"] for c in cors])):
        c["p_holm"] = padj
    R["correlations"] = cors
    R["correlations_srt_within"] = {
        v: dict(**corr_ci(g["dprime_overall"], g["srt"]))
        for v, g in social.groupby("verification", observed=True)
    }

    # mediation: verification -> SR-T -> d'
    med = social.dropna(subset=["srt", "dprime_overall"]).copy()
    med["X"] = (med["verification"] == "yes").astype(float)
    a_path = smf.ols("srt ~ X", med).fit()
    b_path = smf.ols("dprime_overall ~ srt + X", med).fit()
    boot = []
    idx = np.arange(len(med))
    for _ in range(5000):
        s = med.iloc[RNG.choice(idx, len(idx), replace=True)]
        try:
            aa = smf.ols("srt ~ X", s).fit().params["X"]
            bb = smf.ols("dprime_overall ~ srt + X", s).fit().params["srt"]
            boot.append(aa * bb)
        except Exception:
            continue
    R["mediation"] = dict(
        a=float(a_path.params["X"]), a_p=float(a_path.pvalues["X"]),
        b=float(b_path.params["srt"]), b_p=float(b_path.pvalues["srt"]),
        c_prime=float(b_path.params["X"]), c_prime_p=float(b_path.pvalues["X"]),
        c=float(smf.ols("dprime_overall ~ X", med).fit().params["X"]),
        indirect=float(np.mean(boot)),
        ci_low=float(np.percentile(boot, 2.5)), ci_high=float(np.percentile(boot, 97.5)),
        n_boot=len(boot),
    )

    # ----------------------------------------------------- 13. robustness checks
    rob: dict = {}
    bel = social[social["believed"]]
    rob["believers"] = dict(n=int(len(bel)), pct=float(100 * social["believed"].mean()),
                            test=welch(bel.loc[bel["verification"] == "yes", "dprime_overall"],
                                       bel.loc[bel["verification"] == "no", "dprime_overall"]))
    tbl, _ = type3_anova(social.assign(_dv=social["dprime_overall"], bel=social["believed"].astype(str)),
                         "_dv ~ C(verification, Sum) * C(bel, Sum)")
    rob["belief_moderation"] = anova_records(tbl)

    tbl, _ = type3_anova(social.assign(_dv=social["dprime_overall"], exp=social["hiring_experience"].astype(str)),
                         "_dv ~ C(verification, Sum) * C(exp, Sum)")
    rob["experience_moderation"] = anova_records(tbl)
    noexp = social[social["hiring_experience"] == 0]
    rob["experience_excluded"] = welch(noexp.loc[noexp["verification"] == "yes", "dprime_overall"],
                                       noexp.loc[noexp["verification"] == "no", "dprime_overall"])
    rob["experience_desc"] = descriptives(social, "dprime_overall", ["hiring_experience"]).to_dict("records")

    from stats_helpers import drop_unused
    cov = smf.ols("dprime_overall ~ C(verification, Sum) + C(sequence, Sum) + age "
                  "+ C(gender) + hiring_experience + mobile", drop_unused(social)).fit()
    tblc = sm.stats.anova_lm(cov, typ=3).rename(columns={"PR(>F)": "p"})
    row = tblc.loc["C(verification, Sum)"]
    rob["covariate_adjusted"] = dict(F=float(row["F"]), df1=int(row["df"]), df2=int(cov.df_resid),
                                     p=float(row["p"]),
                                     **partial_eta_sq(float(row["F"]), int(row["df"]), int(cov.df_resid)))

    # attrition across conditions, computed on the raw export
    rawdf = pd.read_csv(ROOT / "data" / "raw" / "SocVer232_real.csv", dtype=str,
                        keep_default_na=False, low_memory=False).iloc[2:]
    rawdf = rawdf[(rawdf["Status"] == "IP Address") & (rawdf["condition"].str.strip() != "")]
    att = pd.crosstab(rawdf["condition"], rawdf["Finished"])
    chi2, pa, dfa, _ = stats.chi2_contingency(att.values)
    rob["attrition"] = dict(chi2=float(chi2), df=int(dfa), p=float(pa),
                            table=att.reset_index().to_dict("records"))

    resid = mixed_2level(social, "dprime_chosen", "dprime_notchosen", ["verification", "sequence"])["between_model"].resid
    sw, swp = stats.shapiro(resid)
    lev = stats.levene(*[g["dprime_overall"].dropna() for _, g in
                         social.groupby(["verification", "sequence"], observed=True)])
    rob["assumptions"] = dict(shapiro_w=float(sw), shapiro_p=float(swp),
                              levene_w=float(lev.statistic), levene_p=float(lev.pvalue),
                              skew=float(stats.skew(resid)), kurtosis=float(stats.kurtosis(resid)))

    n1 = int((social["verification"] == "yes").sum()); n2 = int((social["verification"] == "no").sum())
    df_t = n1 + n2 - 2
    crit = stats.t.ppf(0.975, df_t)
    grid = np.arange(0.01, 1.501, 0.001)
    power = np.array([stats.nct.sf(crit, df_t, d / np.sqrt(1 / n1 + 1 / n2)) for d in grid])
    rob["sensitivity_d80"] = float(grid[np.argmax(power >= 0.80)])
    rob["sensitivity_n"] = [n1, n2]
    R["robustness"] = rob

    with open(OUT / "analyses.json", "w") as fh:
        json.dump(R, fh, indent=1, default=float)
    print("wrote", OUT / "analyses.json")
    for k in ["verification_overall", "within_applicant"]:
        print(k, {kk: round(vv, 3) for kk, vv in R[k].items() if isinstance(vv, (int, float))})
    print("primary ANOVA:")
    for r in R["primary_anova"]:
        print(f"  {r['term']:<45} F({r['df1']},{r['df2']})={r['F']:.2f} p={r['p']:.3f} eta2p={r['eta2p']:.3f}")


if __name__ == "__main__":
    main()
