"""
Assemble every number the Word report needs into results/report_data.json.

Keeping this separate from the document builder means each statistic in the report
traces back to an analysis output rather than being retyped.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
PROC = ROOT / "data" / "processed"
SEQ_ORDER = ["first", "middle", "last"]


def p_apa(p: float) -> str:
    if p < 0.001:
        return "p < .001"
    return "p = " + f"{p:.3f}"[1:] if p < 1 else f"p = {p:.3f}"


def num(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}"


def nolead(x: float, d: int = 2) -> str:
    s = f"{x:.{d}f}"
    if s.startswith("0."):
        return s[1:]
    if s.startswith("-0."):
        return "-" + s[2:]
    return s


def f_str(row: dict) -> str:
    """'F(1, 305) = 3.57, p = .060, etap2 = .012, 90% CI [.000, .039]'"""
    return (f"F({row['df1']}, {row['df2']}) = {num(row['F'])}, {p_apa(row['p'])}, "
            f"η²p = {nolead(row['eta2p'], 3)}, 90% CI "
            f"[{nolead(row['ci_low'], 3)}, {nolead(row['ci_high'], 3)}]")


def t_str(row: dict) -> str:
    return (f"t({num(row['df'], 1)}) = {num(row['t'])}, {p_apa(row['p'])}, "
            f"d = {num(row['d'])}, 95% CI [{num(row['d_low'])}, {num(row['d_high'])}]")


def find(rows: list[dict], term: str) -> dict:
    for r in rows:
        if r["term"] == term:
            return r
    raise KeyError(f"{term} not in {[r['term'] for r in rows]}")


def main() -> None:
    conf = json.load(open(RES / "confirmatory.json"))
    expl = json.load(open(RES / "exploratory.json"))
    parts = pd.read_csv(PROC / "participants.csv", low_memory=False)
    excl = pd.read_csv(PROC / "exclusion_log.csv")
    alphas = pd.read_csv(PROC / "scale_alphas.csv", index_col=0)["alpha"].to_dict()

    soc = parts[parts["ver_source"] == "social"]
    out: dict = {}

    # ------------------------------------------------------------------ sample
    demo = conf["demographics"]
    out["n_final"] = int(conf["n_total"])
    out["exclusions"] = excl.to_dict("records")
    out["age_m"], out["age_sd"] = num(demo["age_m"], 1), num(demo["age_sd"], 1)
    out["gender"] = demo["gender"]
    out["education"] = demo["education"]
    out["duration_median"] = num(demo["duration_median"], 1)
    out["recruit_yes"] = int(demo["recruit_experience"].get("Yes", 0))
    out["english_yes"] = int(demo["english_first"].get("Yes", 0))
    out["believed_n"] = int(demo["believed_source"])
    out["believed_pct"] = num(100 * demo["believed_source"] / conf["n_total"], 1)
    out["alphas"] = {k: nolead(v, 2) for k, v in alphas.items()}

    cells = []
    for (src, ver, seq), n in parts.groupby(
            ["ver_source", "verification", "sequence"], observed=True).size().items():
        cells.append(dict(source=src, verification=ver, sequence=seq, n=int(n)))
    out["cells"] = cells
    out["n_social"] = int(len(soc))
    out["n_info"] = int((parts["ver_source"] == "informational").sum())
    out["n_control"] = int((parts["verification"] == "control").sum())

    # ------------------------------------------------------ manipulation checks
    out["mc_social"] = t_str(conf["manip_check_social"])
    out["mc_social_means"] = (num(conf["manip_check_social"]["m1"]),
                              num(conf["manip_check_social"]["m2"]))
    out["mc_info"] = t_str(conf["manip_check_info"])
    out["mc_info_means"] = (num(conf["manip_check_info"]["m1"]),
                            num(conf["manip_check_info"]["m2"]))

    # ------------------------------------------------------------ shared reality
    sr_rows = []
    for key, label in [("srt_scale", "Shared reality (SR-T, 1–7)"),
                       ("epistemic_trust", "Epistemic trust (1–7)"),
                       ("relational_motivation", "Relational motivation (1–7)"),
                       ("srt_end", "Final shared-reality slider (0–100)")]:
        tt = conf[f"{key}_ttest"]
        sr_rows.append(dict(
            measure=label,
            ver_m=num(tt["m1"]), ver_sd=num(tt["sd1"]),
            nov_m=num(tt["m2"]), nov_sd=num(tt["sd2"]),
            t=num(tt["t"]), df=num(tt["df"], 1), p=p_apa(tt["p"]),
            d=num(tt["d"]), ci=f"[{num(tt['d_low'])}, {num(tt['d_high'])}]",
            text=t_str(tt)))
    out["shared_reality_table"] = sr_rows
    out["srt_anova_inter"] = f_str(find(conf["srt_scale_anova"], "verification × sequence"))
    out["trust_anova_inter"] = f_str(find(conf["epistemic_trust_anova"], "verification × sequence"))
    out["relmot_anova_inter"] = f_str(find(conf["relational_motivation_anova"], "verification × sequence"))

    # ----------------------------------------------------------- trajectory (E1)
    out["traj_means"] = expl["trajectory_means"]
    for ver in ["yes", "no"]:
        s = expl[f"odd_round_shift_{ver}"]
        out[f"odd_shift_{ver}"] = dict(
            inc=num(s["m_inconsistent"], 1), cons=num(s["m_consistent"], 1),
            text=(f"t({s['df']}) = {num(s['t'])}, {p_apa(s['p'])}, dz = {num(s['dz'])}, "
                  f"95% CI [{num(s['dz_low'])}, {num(s['dz_high'])}]"))
    cd = expl["control_drift"]
    out["control_drift"] = f"t({cd['df']}) = {num(cd['t'])}, {p_apa(cd['p'])}"
    out["control_traj"] = expl["control_trajectory"]

    # ------------------------------------------------------------- primary (TAT)
    pa = conf["primary_anova"]
    out["primary_rows"] = [
        dict(effect="Social verification", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "verification")]] + [
        dict(effect="Sequence position", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "sequence")]] + [
        dict(effect="Verification × Sequence", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "verification × sequence")]] + [
        dict(effect="Applicant (within)", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "within")]] + [
        dict(effect="Applicant × Verification", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "within × verification")]] + [
        dict(effect="Applicant × Sequence", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "within × sequence")]] + [
        dict(effect="Applicant × Verification × Sequence", **{k: r[k] for k in ("df1", "df2", "F", "p", "eta2p", "ci_low", "ci_high")})
        for r in [find(pa, "within × verification × sequence")]]
    for row in out["primary_rows"]:
        row["F_s"] = num(row["F"])
        row["p_s"] = p_apa(row["p"])
        row["eta_s"] = nolead(row["eta2p"], 3)
        row["ci_s"] = f"[{nolead(row['ci_low'], 3)}, {nolead(row['ci_high'], 3)}]"
        row["df_s"] = f"{row['df1']}, {row['df2']}"

    out["primary_ver"] = f_str(find(pa, "verification"))
    out["primary_seq"] = f_str(find(pa, "sequence"))
    out["primary_inter"] = f_str(find(pa, "verification × sequence"))
    out["primary_within"] = f_str(find(pa, "within"))
    out["primary_within_ver"] = f_str(find(pa, "within × verification"))
    out["primary_within_seq"] = f_str(find(pa, "within × sequence"))
    out["primary_within_3way"] = f_str(find(pa, "within × verification × sequence"))

    aw = conf["applicant_within"]
    out["applicant_within"] = dict(
        chosen=num(aw["m_chosen"]), chosen_sd=num(aw["sd_chosen"]),
        notchosen=num(aw["m_notchosen"]), notchosen_sd=num(aw["sd_notchosen"]),
        text=(f"t({aw['df']}) = {num(aw['t'])}, {p_apa(aw['p'])}, dz = {num(aw['dz'])}, "
              f"95% CI [{num(aw['ci_low'])}, {num(aw['ci_high'])}]"))

    ve = conf["ver_effect_dprime_mean"]
    out["ver_effect_mean"] = dict(
        ver_m=num(ve["m1"]), ver_sd=num(ve["sd1"]), n1=ve["n1"],
        nov_m=num(ve["m2"]), nov_sd=num(ve["sd2"]), n2=ve["n2"],
        text=t_str(ve), p_one=p_apa(ve["p_one_tailed"]))
    out["ver_effect_chosen"] = t_str(conf["ver_effect_dprime_chosen"])
    out["ver_effect_notchosen"] = t_str(conf["ver_effect_dprime_notchosen"])
    out["ver_effect_positive"] = t_str(conf["ver_effect_dprime_positive"])
    out["ver_effect_negative"] = t_str(conf["ver_effect_dprime_negative"])
    out["mde"] = num(conf["sensitivity_mde_d"])

    va = conf["primary_anova_valence"]
    out["valence_within"] = f_str(find(va, "within"))
    out["valence_within_seq"] = f_str(find(va, "within × sequence"))

    asm = conf["assumptions"]
    out["assumptions"] = (f"Shapiro–Wilk W = {num(asm['shapiro_w'], 3)}, "
                          f"{p_apa(asm['shapiro_p'])}; Levene's W = {num(asm['levene_w'], 3)}, "
                          f"{p_apa(asm['levene_p'])}; skew = {num(asm['skew'])}, "
                          f"kurtosis = {num(asm['kurtosis'])}")

    # descriptive cell table for d'
    desc_rows = []
    grouped = soc.groupby(["verification", "sequence"], observed=True)
    for (ver, seq), g in grouped:
        desc_rows.append(dict(
            verification="Verification" if ver == "yes" else "No verification",
            sequence=seq.capitalize(), n=int(len(g)),
            chosen=num(g["dprime_chosen"].mean()), chosen_sd=num(g["dprime_chosen"].std()),
            notchosen=num(g["dprime_notchosen"].mean()), notchosen_sd=num(g["dprime_notchosen"].std()),
            overall=num(g["dprime_mean"].mean()), overall_sd=num(g["dprime_mean"].std())))
    order = {"First": 0, "Middle": 1, "Last": 2}
    desc_rows.sort(key=lambda r: (r["verification"] != "Verification", order[r["sequence"]]))
    out["dprime_desc_table"] = desc_rows

    # planned contrasts on sequence
    out["seq_contrasts"] = {
        k.split("|")[1]: t_str(v) for k, v in conf["sequence_contrasts"].items()
        if k.startswith("dprime_mean|")}
    out["simple_effects"] = {
        k.split("|")[1]: t_str(v) for k, v in conf["simple_effects"].items()
        if k.startswith("dprime_mean|")}

    # --------------------------------------------------------- trial level (E4)
    gee = expl["trial_gee_or"]
    def gee_str(name):
        g = gee[name]
        return (f"b = {num(g['b'])}, SE = {num(g['se'])}, z = {num(g['z'])}, "
                f"{p_apa(g['p'])}, OR = {num(g['odds_ratio'])}")
    out["gee_consistency"] = gee_str("chosen_i:pos")
    out["gee_threeway"] = gee_str("chosen_i:pos:ver_i")
    out["gee_pos"] = gee_str("pos")
    out["gee_chosen"] = gee_str("chosen_i")
    cg = expl["consistency_gap"]
    out["consistency_gap"] = dict(ver=nolead(cg["m1"], 3), nov=nolead(cg["m2"], 3),
                                  text=t_str(cg))

    # ------------------------------------------------------- source & control
    sa = expl["source_anova"]
    out["source_ver"] = f_str(find(sa, "verification"))
    out["source_src"] = f_str(find(sa, "ver_source"))
    out["source_inter"] = f_str(find(sa, "verification × ver_source"))
    out["source_simple_social"] = t_str(expl["source_simple"]["social"])
    out["source_simple_info"] = t_str(expl["source_simple"]["informational"])
    out["source_desc"] = expl["source_desc"]
    out["confidence_ver"] = f_str(find(expl["confidence_source_anova"], "verification"))

    out["control_contrasts"] = {k: t_str(v) for k, v in expl["control_contrasts"].items()}
    out["omnibus_condition"] = f_str(expl["omnibus_condition"][0])
    ctrl = parts[parts["verification"] == "control"]
    out["control_dprime"] = dict(m=num(ctrl["dprime_mean"].mean()),
                                 sd=num(ctrl["dprime_mean"].std()), n=int(len(ctrl)))

    # --------------------------------------------------------------- latencies
    la = expl["latency_anova"]
    out["lat_within"] = f_str(find(la, "within"))
    out["lat_ver"] = f_str(find(la, "verification"))
    out["lat_within_ver"] = f_str(find(la, "within × verification"))
    lc = expl["latency_consistency"]
    out["lat_consistency"] = (f"M = {num(lc['m_consistent'], 0)} ms vs "
                              f"{num(lc['m_inconsistent'], 0)} ms, t({lc['df']}) = "
                              f"{num(lc['t'])}, {p_apa(lc['p'])}, dz = {num(lc['dz'])}")
    trials = pd.read_csv(PROC / "trials.csv", low_memory=False)
    tsoc = trials[trials["ver_source"] == "social"]
    clean = tsoc[~tsoc["rt_outlier"]]
    out["rt_chosen"] = num(clean[clean["applicant"] == "chosen"]["rt"].mean(), 0)
    out["rt_notchosen"] = num(clean[clean["applicant"] == "notchosen"]["rt"].mean(), 0)
    out["rt_trim_pct"] = num(100 * (1 - len(clean) / len(tsoc)), 1)

    # ------------------------------------------------------ correlations & med
    out["correlations"] = [
        dict(pair=f"{r['a']} – {r['b']}", r=nolead(r["r"], 3), n=r["n"],
             ci=f"[{nolead(r['ci_low'], 3)}, {nolead(r['ci_high'], 3)}]",
             p=p_apa(r["p"]), p_adj=p_apa(r["p_adj"]))
        for r in expl["correlations"]]
    med = expl["mediation"]
    out["mediation"] = dict(
        a=num(med["a"], 3), b=num(med["b"], 3), c=num(med["c"], 3),
        c_prime=num(med["c_prime"], 3), ab=num(med["ab"], 3),
        ci=f"[{num(med['ci_low'], 3)}, {num(med['ci_high'], 3)}]", n=med["n"])

    # ------------------------------------------------------------- robustness
    out["robust_believers"] = t_str(expl["robust_believers"])
    out["robust_norecruit"] = t_str(expl["robust_norecruit"])
    out["robust_covariate"] = f_str(find(expl["robust_covariate"], "verification"))
    out["robust_susp_mod"] = f_str(find(expl["robust_suspicion_mod"], "verification × believed_source"))
    out["robust_susp_ver"] = f_str(find(expl["robust_suspicion_mod"], "verification"))
    att = expl["attrition"]
    out["attrition"] = f"χ²({att['df']}) = {num(att['chi2'])}, {p_apa(att['p'])}"

    # yes-rates for the endorsement figure narrative
    per = tsoc.groupby(["applicant", "valence"])["yes"].mean()
    out["yes_rates"] = {f"{a}_{v}": nolead(x, 2) for (a, v), x in per.items()}

    with open(RES / "report_data.json", "w") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print(f"Wrote {RES / 'report_data.json'} with {len(out)} entries")


if __name__ == "__main__":
    main()
