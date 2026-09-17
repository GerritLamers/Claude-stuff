"""
Was the trait-attribution consolidation effect moderated by shared reality?

Builds on run_roundtype_consolidation.py: the dependent variable is consolidation
scored on the FOUR pattern-consistent hiring rounds only (the rounds that actually
carried the assigned verification treatment), with the inconsistent (odd) round
analysed separately for contrast.

The moderator is `srt_scale`, the five-item SR-T scale administered at the end of
the study (Cronbach's alpha = .98). Everything primary runs on that measure. The
other shared-reality readings are kept as a secondary family:

    srt_T0        slider taken after greeting the partner, BEFORE round 1
    srt_T1/T3/T5  sliders taken after rounds 1, 3 and 5
    srt_end       final single-item slider
    epistemic_trust, relational_motivation   post-task scales

One caveat, stated once and then not repeated. srt_scale is measured after the
manipulation and is strongly moved by it (Section A), so its within-arm variance
is partly the participant's own response to the treatment. The interaction
coefficient is still estimable and unbiased -- it is exactly the difference
between the two within-arm slopes, which are reported alongside every test -- but
conditioning on a post-treatment variable means a significant interaction cannot
by itself establish that shared reality *causes* the effect to differ. Section F
runs the mediation model, which is the other way to read a post-task measure, so
both readings are on the table.

Sections:
  A  the moderator: reliability, timing, and how far the manipulation moves it
  B  PRIMARY. srt_scale x verification on consolidation, consistent rounds
  C  the same moderation on the inconsistent (odd) round, and on the shift
     between round types
  D  the no-feedback control arm, where nothing was manipulated
  E  the other shared-reality measures, Holm-corrected across the family
  F  mediation, re-run on the corrected DV

Outputs: results/sr_moderation.json and a printed APA-style log.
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
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor

from stats_helpers import apa_p, cohens_d

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"

# Ordered by when they were taken. Only the first precedes the manipulation.
PRIMARY_MOD = "srt_scale"          # five-item SR-T, administered at the end
MODERATORS = ["srt_scale", "srt_end", "srt_T0", "srt_T1", "srt_T3", "srt_T5",
              "epistemic_trust", "relational_motivation"]
SECONDARY = [m for m in MODERATORS if m != PRIMARY_MOD]
PRE_MANIPULATION = ["srt_T0"]
DVS = ["dprime_mean", "gap"]


def section(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def sub(title: str) -> None:
    print(f"\n--- {title} ---")


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Consolidation scored by round type, joined to the participant-level moderators."""
    cons = pd.read_csv(PROC / "consolidation_by_roundtype.csv")
    parts = pd.read_csv(PROC / "participants.csv", low_memory=False)
    keep = ["ResponseId"] + MODERATORS + ["confidence", "believed_source", "manip_check"]
    merged = cons.merge(parts[keep], on="ResponseId", how="left", validate="many_to_one")
    trials = pd.read_csv(PROC / "trials.csv")
    trials["round_type"] = np.where(
        trials["inc_pos"].isna(), "control",
        np.where(trials["hiringTrial"] == trials["inc_pos"], "odd", "consistent"))
    trials = trials.merge(parts[keep], on="ResponseId", how="left", validate="many_to_one")
    return merged, trials


def moderation(data: pd.DataFrame, dv: str, mod: str, label: str,
               with_sequence: bool = True, verbose: bool = True) -> dict:
    """OLS moderation: dv ~ verification x moderator, verification effect-coded +/- 0.5.

    Effect coding puts the moderator's main effect at the average of the two arms
    rather than inside one of them, so the printed slope means what it looks like.
    """
    d = data.dropna(subset=[dv, mod]).copy()
    d["ver_e"] = np.where(d["verification"] == "yes", 0.5, -0.5)
    d["mod_c"] = d[mod] - d[mod].mean()
    formula = f"{dv} ~ ver_e * mod_c" + (" + C(sequence)" if with_sequence else "")
    model = smf.ols(formula, d).fit()

    b_int = model.params["ver_e:mod_c"]
    se_int = model.bse["ver_e:mod_c"]
    p_int = model.pvalues["ver_e:mod_c"]
    ci = model.conf_int().loc["ver_e:mod_c"]

    # Within-arm slopes, fitted separately. These survive collinearity in the crossed
    # term and are what the interaction is a difference between.
    slopes = {}
    for ver in ["yes", "no"]:
        arm = d[d["verification"] == ver]
        m = smf.ols(f"{dv} ~ mod_c", arm).fit()
        r, p_r = stats.pearsonr(arm[mod], arm[dv])
        slopes[ver] = dict(b=float(m.params["mod_c"]), se=float(m.bse["mod_c"]),
                           p=float(m.pvalues["mod_c"]), r=float(r), p_r=float(p_r),
                           n=int(len(arm)))

    if verbose:
        print(f"  {label}")
        print(f"    interaction  b = {b_int:+.4f} (SE = {se_int:.4f}), "
              f"t({int(model.df_resid)}) = {b_int / se_int:+.2f}, {apa_p(p_int)}, "
              f"95% CI [{ci[0]:+.4f}, {ci[1]:+.4f}]")
        for ver in ["yes", "no"]:
            s = slopes[ver]
            print(f"    slope | verification = {ver:<3s}  b = {s['b']:+.4f} "
                  f"(SE = {s['se']:.4f}), {apa_p(s['p'])}, r({s['n'] - 2}) = {s['r']:+.3f}")

    return dict(dv=dv, moderator=mod, n=int(len(d)), b_int=float(b_int), se_int=float(se_int),
                t_int=float(b_int / se_int), p_int=float(p_int), df=int(model.df_resid),
                ci_low=float(ci[0]), ci_high=float(ci[1]),
                r2=float(model.rsquared), slopes=slopes)


def interaction_sensitivity(data: pd.DataFrame, dv: str, mod: str) -> dict:
    """Standardised interaction with a CI, plus the smallest one this n could detect.

    A non-significant interaction is only informative if the design could have caught
    an effect worth caring about, so the null is reported against the minimum
    detectable partial correlation at 80% power rather than on its own.
    """
    d = data.dropna(subset=[dv, mod]).copy()
    z = lambda s: (s - s.mean()) / s.std(ddof=1)  # noqa: E731
    d["_y"], d["_m"] = z(d[dv]), z(d[mod])
    d["ver_e"] = np.where(d["verification"] == "yes", 0.5, -0.5)
    model = smf.ols("_y ~ ver_e * _m + C(sequence)", d).fit()
    beta = model.params["ver_e:_m"]
    ci = model.conf_int().loc["ver_e:_m"]
    df = int(model.df_resid)

    # Partial correlation of the interaction term, from its own t.
    t = model.tvalues["ver_e:_m"]
    partial_r = t / np.sqrt(t**2 + df)

    # Smallest partial r detectable at 80% power, two-sided alpha = .05.
    from scipy.optimize import brentq
    def power_at(r: float) -> float:
        ncp = r / np.sqrt(1 - r**2) * np.sqrt(df)
        crit = stats.t.ppf(0.975, df)
        return (1 - stats.nct.cdf(crit, df, ncp)) + stats.nct.cdf(-crit, df, ncp) - 0.80
    mde_r = float(brentq(power_at, 1e-6, 0.99))

    print(f"    standardised interaction beta = {beta:+.4f} "
          f"[{ci[0]:+.4f}, {ci[1]:+.4f}], partial r = {partial_r:+.3f}")
    print(f"    with n = {len(d)}, 80% power detects partial r >= {mde_r:.3f}; the observed "
          f"effect is {'below' if abs(partial_r) < mde_r else 'above'} that floor.")
    return dict(dv=dv, moderator=mod, n=int(len(d)), beta=float(beta),
                ci_low=float(ci[0]), ci_high=float(ci[1]),
                partial_r=float(partial_r), mde_partial_r=mde_r)


def johnson_neyman(data: pd.DataFrame, dv: str, mod: str) -> dict:
    """Values of the moderator at which the verification effect turns significant.

    With verification dummy-coded, the simple effect at moderator value s is
    b_ver + b_int * s, whose variance is quadratic in s; setting t^2 = t_crit^2
    gives a quadratic whose roots bound the non-significant region.
    """
    d = data.dropna(subset=[dv, mod]).copy()
    d["ver_i"] = (d["verification"] == "yes").astype(float)
    d["mod_c"] = d[mod] - d[mod].mean()
    model = smf.ols(f"{dv} ~ ver_i * mod_c", d).fit()

    b1, b3 = model.params["ver_i"], model.params["ver_i:mod_c"]
    cov = model.cov_params()
    v11, v33 = cov.loc["ver_i", "ver_i"], cov.loc["ver_i:mod_c", "ver_i:mod_c"]
    v13 = cov.loc["ver_i", "ver_i:mod_c"]
    tc2 = stats.t.ppf(0.975, model.df_resid) ** 2

    # (b1 + b3 s)^2 = tc2 (v11 + 2 s v13 + s^2 v33)
    a = b3**2 - tc2 * v33
    b = 2 * (b1 * b3 - tc2 * v13)
    c = b1**2 - tc2 * v11
    disc = b**2 - 4 * a * c
    if a == 0 or disc < 0:
        return dict(moderator=mod, dv=dv, roots=None, mean=float(d[mod].mean()),
                    lo=float(d[mod].min()), hi=float(d[mod].max()))
    r1, r2 = sorted(((-b - np.sqrt(disc)) / (2 * a), (-b + np.sqrt(disc)) / (2 * a)))
    return dict(moderator=mod, dv=dv, roots=[float(r1 + d[mod].mean()), float(r2 + d[mod].mean())],
                mean=float(d[mod].mean()), lo=float(d[mod].min()), hi=float(d[mod].max()),
                pct_below=float((d[mod] < r1 + d[mod].mean()).mean()),
                pct_above=float((d[mod] > r2 + d[mod].mean()).mean()))


def vif_report(data: pd.DataFrame, dv: str, mod: str) -> dict:
    d = data.dropna(subset=[dv, mod]).copy()
    d["ver_i"] = (d["verification"] == "yes").astype(float)
    d["mod_c"] = d[mod] - d[mod].mean()
    d["x"] = d["ver_i"] * d["mod_c"]
    X = sm.add_constant(d[["ver_i", "mod_c", "x"]]).to_numpy(float)
    vifs = {name: float(variance_inflation_factor(X, i + 1))
            for i, name in enumerate(["verification", "moderator", "interaction"])}
    r_vm = float(np.corrcoef(d["ver_i"], d[mod])[0, 1])
    return dict(moderator=mod, vif=vifs, r_verification_moderator=r_vm)


def bootstrap_mediation(d: pd.DataFrame, dv: str, med: str, seed: int = 20260916,
                        n_boot: int = 5000) -> dict:
    """Percentile bootstrap of the indirect effect, closed-form least squares per draw."""
    work = d.dropna(subset=[dv, med]).copy()
    work["ver_i"] = (work["verification"] == "yes").astype(float)
    a_model = smf.ols(f"{med} ~ ver_i", work).fit()
    b_model = smf.ols(f"{dv} ~ ver_i + {med}", work).fit()
    c_model = smf.ols(f"{dv} ~ ver_i", work).fit()
    a, b = a_model.params["ver_i"], b_model.params[med]

    rng = np.random.default_rng(seed)
    v = work["ver_i"].to_numpy(float)
    m = work[med].to_numpy(float)
    y = work[dv].to_numpy(float)
    n = len(work)
    boot = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        vi, mi, yi = v[idx], m[idx], y[idx]
        xa = np.column_stack([np.ones(n), vi])
        xb = np.column_stack([np.ones(n), vi, mi])
        try:
            aa = np.linalg.lstsq(xa, mi, rcond=None)[0][1]
            bb = np.linalg.lstsq(xb, yi, rcond=None)[0][2]
        except np.linalg.LinAlgError:
            continue
        boot.append(aa * bb)
    boot = np.asarray(boot)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    print(f"    a (ver -> {med}) = {a:+.3f}, {apa_p(a_model.pvalues['ver_i'])};  "
          f"b ({med} -> {dv} | ver) = {b:+.4f}, {apa_p(b_model.pvalues[med])}")
    print(f"    c (total) = {c_model.params['ver_i']:+.4f}, "
          f"{apa_p(c_model.pvalues['ver_i'])};  c' (direct) = {b_model.params['ver_i']:+.4f}, "
          f"{apa_p(b_model.pvalues['ver_i'])}")
    print(f"    indirect ab = {a * b:+.4f}, bootstrap 95% CI [{lo:+.4f}, {hi:+.4f}] "
          f"({len(boot)} resamples)")
    return dict(dv=dv, mediator=med, n=int(n), a=float(a), b=float(b),
                p_a=float(a_model.pvalues["ver_i"]), p_b=float(b_model.pvalues[med]),
                c=float(c_model.params["ver_i"]), p_c=float(c_model.pvalues["ver_i"]),
                c_prime=float(b_model.params["ver_i"]),
                p_c_prime=float(b_model.pvalues["ver_i"]),
                ab=float(a * b), ci_low=float(lo), ci_high=float(hi))


def gee_logistic(data: pd.DataFrame, formula: str, label: str) -> list[dict]:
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
        print(f"  {term:<34s} b = {b:+.4f} (SE = {se:.4f}), z = {z:+.2f}, {apa_p(p)}")
        rows.append(dict(term=term, b=float(b), se=float(se), z=float(z), p=float(p)))
    return rows


def main() -> None:
    RES.mkdir(exist_ok=True)
    results: dict = {}
    cons, trials = load()

    soc = cons[cons["ver_source"] == "social"]
    soc_cons = soc[soc["round_type"] == "consistent"].copy()
    soc_odd = soc[soc["round_type"] == "odd"].copy()
    info_cons = cons[(cons["ver_source"] == "informational")
                     & (cons["round_type"] == "consistent")].copy()
    ctrl = cons[cons["ver_source"] == "none"].copy()

    # ================================================== A. the moderator
    section(f"A. THE MODERATOR: {PRIMARY_MOD} (FIVE-ITEM SR-T, ADMINISTERED AT THE END)")
    alphas = pd.read_csv(PROC / "scale_alphas.csv", index_col=0)
    print(f"\n  Cronbach's alpha = {alphas.loc[PRIMARY_MOD, 'alpha']:.3f} "
          f"(n = {soc_cons[PRIMARY_MOD].notna().sum()} in the social conditions).")
    print("\n  How far the manipulation moves each shared-reality measure:\n")
    print(f"  {'measure':<24s}{'M(yes)':>9s}{'M(no)':>9s}{'t':>8s}{'p':>10s}{'d':>8s}   timing")
    elig = {}
    for m in MODERATORS:
        a = soc_cons.loc[soc_cons["verification"] == "yes", m].dropna()
        b = soc_cons.loc[soc_cons["verification"] == "no", m].dropna()
        r = stats.ttest_ind(a, b, equal_var=False)
        dd = cohens_d(a.to_numpy(), b.to_numpy())["d"]
        timing = "pre-manipulation" if m in PRE_MANIPULATION else "post-manipulation"
        star = " <- primary" if m == PRIMARY_MOD else ""
        print(f"  {m:<24s}{a.mean():9.2f}{b.mean():9.2f}{r.statistic:8.2f}"
              f"{r.pvalue:10.4f}{dd:8.2f}   {timing}{star}")
        elig[m] = dict(m_yes=float(a.mean()), m_no=float(b.mean()), t=float(r.statistic),
                       p=float(r.pvalue), d=float(dd), pre_manipulation=m in PRE_MANIPULATION)
    results["moderator_descriptives"] = elig
    print(f"\n  r(verification, {PRIMARY_MOD}) = "
          f"{vif_report(soc_cons, 'dprime_mean', PRIMARY_MOD)['r_verification_moderator']:.3f}. "
          f"See the module docstring for what\n  that does and does not permit; the "
          f"within-arm slopes reported throughout are the part\n  of each interaction that "
          f"stays interpretable.")

    print("\n  Shared-reality items were not administered in the informational conditions")
    print(f"  (non-missing values across all eight measures: "
          f"{int(info_cons[MODERATORS].notna().to_numpy().sum())}). Those participants were")
    print("  verified by a performance test rather than by Alex, so 'on the same page with")
    print("  Alex' has no referent, and no informational comparison is reported below.")
    results["informational_moderator_coverage"] = int(
        info_cons[MODERATORS].notna().to_numpy().sum())

    # ============================================== B. PRIMARY moderation
    section(f"B. PRIMARY: {PRIMARY_MOD} x VERIFICATION ON CONSOLIDATION "
            "(FOUR CONSISTENT ROUNDS)")
    print("\n  Social conditions. Model: dv ~ verification x srt_scale + sequence,")
    print("  verification effect-coded +/- 0.5, srt_scale grand-mean centred.\n")
    results["primary_moderation"] = {}
    for dv in DVS:
        results["primary_moderation"][dv] = moderation(
            soc_cons, dv, PRIMARY_MOD, f"DV = {dv}, consistent rounds")
        print()

    sub("Standardised effect and sensitivity")
    results["primary_sensitivity"] = {}
    for dv in DVS:
        print(f"  DV = {dv}")
        results["primary_sensitivity"][dv] = interaction_sensitivity(
            soc_cons, dv, PRIMARY_MOD)

    sub(f"Johnson-Neyman region for the verification effect across {PRIMARY_MOD}")
    print("  Caveat: a JN region can appear even with a flat interaction, because the")
    print("  simple effect it tracks is dominated by the verification main effect.")
    for dv in DVS:
        jn = johnson_neyman(soc_cons, dv, PRIMARY_MOD)
        results.setdefault("johnson_neyman", {})[dv] = jn
        if jn["roots"] is None:
            print(f"  {dv}: no crossing point; the verification effect does not change sign "
                  f"or significance\n    across the observed range "
                  f"[{jn['lo']:.2f}, {jn['hi']:.2f}].")
        else:
            print(f"  {dv}: boundaries at {PRIMARY_MOD} = {jn['roots'][0]:.2f} and "
                  f"{jn['roots'][1]:.2f} (observed range\n    [{jn['lo']:.2f}, {jn['hi']:.2f}], "
                  f"M = {jn['mean']:.2f}); {100 * jn['pct_below']:.1f}% of participants below "
                  f"the lower bound, {100 * jn['pct_above']:.1f}% above the upper.")

    sub("Trial-level check (GEE logistic, clustered on participant)")
    print("  Consolidation appears here as the choice-consistency slope (cc), so the")
    print("  moderation term is cc x verification x srt_scale.")
    tr = trials[(trials["ver_source"] == "social")
                & (trials["round_type"] == "consistent")].copy()
    tr["cc"] = tr["choice_consistent"]
    tr["ver"] = pd.Categorical(tr["verification"], categories=["no", "yes"])
    results["gee_moderation"] = {}
    for m in [PRIMARY_MOD, "srt_T0"]:
        d = tr.dropna(subset=[m]).copy()
        d["mod_c"] = (d[m] - d[m].mean()) / d[m].std()
        results["gee_moderation"][m] = gee_logistic(
            d, "yes ~ cc * ver * mod_c", f"moderator = {m} (standardised)")

    # ====================================== C. contrast with the odd round
    section("C. THE SAME MODERATION ON THE INCONSISTENT (ODD) ROUND")
    print("\n  The odd round delivered the opposite treatment to the assigned one, and")
    print("  Section B of run_roundtype_consolidation.py showed the verification effect")
    print("  is absent there. If srt_scale moderates that effect, the moderation should")
    print("  be absent on the odd round too.\n")
    results["moderation_odd"] = {}
    for dv in DVS:
        results["moderation_odd"][dv] = moderation(
            soc_odd, dv, PRIMARY_MOD, f"DV = {dv}, odd round")
        print()

    sub("Moderation of the within-participant shift, gap(odd) - gap(consistent)")
    wide = soc.pivot_table(index=["ResponseId", "verification", "sequence"],
                           columns="round_type", values="gap").dropna().reset_index()
    wide = wide.merge(soc_cons[["ResponseId"] + MODERATORS], on="ResponseId", how="left")
    wide["shift"] = wide["odd"] - wide["consistent"]
    results["shift_moderation_primary"] = moderation(
        wide, "shift", PRIMARY_MOD, f"moderator = {PRIMARY_MOD}")

    # ================================================ D. the control arm
    section("D. THE NO-FEEDBACK CONTROL ARM")
    print("\n  Condition 9 received no partner feedback, so nothing was manipulated and the")
    print("  srt_scale/consolidation association can be read straight off, free of any")
    print(f"  post-treatment concern. All five of its rounds are untreated (n = {len(ctrl)}).\n")
    raw_p, pairs = [], []
    for dv in DVS:
        for m in MODERATORS:
            d = ctrl[[dv, m]].dropna()
            if len(d) < 10:
                continue
            r, pv = stats.pearsonr(d[dv], d[m])
            z, se = np.arctanh(r), 1 / np.sqrt(len(d) - 3)
            pairs.append(dict(dv=dv, moderator=m, r=float(r), p=float(pv), n=int(len(d)),
                              ci_low=float(np.tanh(z - 1.96 * se)),
                              ci_high=float(np.tanh(z + 1.96 * se))))
            raw_p.append(pv)
    adj = multipletests(raw_p, method="holm")[1]
    for row, pa in zip(pairs, adj):
        row["p_holm"] = float(pa)
        star = " <- primary" if row["moderator"] == PRIMARY_MOD else ""
        print(f"  {row['dv']:<12s} ~ {row['moderator']:<24s} r({row['n'] - 2}) = {row['r']:+.3f} "
              f"[{row['ci_low']:+.3f}, {row['ci_high']:+.3f}], {apa_p(row['p'])}, "
              f"p_holm = {pa:.3f}{star}")
    results["control_correlations"] = pairs

    # ================================ E. the rest of the measure family
    section("E. THE OTHER SHARED-REALITY MEASURES")
    print("\n  Run so the primary result can be placed in its family rather than read")
    print("  alone. DV = dprime_mean on the four consistent rounds; Holm-adjusted across")
    print("  all eight measures.\n")
    print(f"  {'measure':<24s}{'r(ver, mod)':>13s}{'VIF ver':>10s}{'VIF mod':>10s}{'VIF int':>10s}")
    results["collinearity"] = {}
    for m in MODERATORS:
        v = vif_report(soc_cons, "dprime_mean", m)
        results["collinearity"][m] = v
        print(f"  {m:<24s}{v['r_verification_moderator']:>13.3f}"
              f"{v['vif']['verification']:>10.2f}{v['vif']['moderator']:>10.2f}"
              f"{v['vif']['interaction']:>10.2f}")
    print()

    rows, raw_p = [], []
    for m in MODERATORS:
        r = moderation(soc_cons, "dprime_mean", m, f"moderator = {m}")
        rows.append(r); raw_p.append(r["p_int"])
        print()
    adj = multipletests(raw_p, method="holm")[1]
    print("  Holm-adjusted interaction p-values:")
    for r, pa in zip(rows, adj):
        r["p_int_holm"] = float(pa)
        star = "  <- primary" if r["moderator"] == PRIMARY_MOD else ""
        print(f"    {r['moderator']:<24s} b = {r['b_int']:+.4f}, {apa_p(r['p_int'])}, "
              f"p_holm = {pa:.3f}{star}")
    results["family_moderation"] = rows

    sub("Same family, DV = the within-participant shift gap(odd) - gap(consistent)")
    rows, raw_p = [], []
    for m in MODERATORS:
        r = moderation(wide, "shift", m, f"moderator = {m}", verbose=False)
        rows.append(r); raw_p.append(r["p_int"])
    adj = multipletests(raw_p, method="holm")[1]
    for r, pa in zip(rows, adj):
        r["p_int_holm"] = float(pa)
        star = "  <- primary" if r["moderator"] == PRIMARY_MOD else ""
        print(f"    {r['moderator']:<24s} b = {r['b_int']:+.5f}, {apa_p(r['p_int'])}, "
              f"p_holm = {pa:.3f}{star}")
    results["shift_moderation_family"] = rows

    # =================================================== F. mediation
    section("F. MEDIATION, THE OTHER READING OF A POST-TASK MEASURE")
    print("\n  If shared reality carries the verification effect rather than conditioning")
    print("  it, the question is mediation. Re-run on consolidation scored from the four")
    print("  consistent rounds (the published version used all five).\n")
    results["mediation"] = {}
    for med in [PRIMARY_MOD, "srt_end", "epistemic_trust", "relational_motivation"]:
        print(f"  mediator = {med}")
        results["mediation"][med] = bootstrap_mediation(soc_cons, "dprime_mean", med)
        print()

    sub("For comparison: the same mediation on the diluted all-five-round DV")
    parts = pd.read_csv(PROC / "participants.csv", low_memory=False)
    old = parts[parts["ver_source"] == "social"].copy()
    print(f"  mediator = {PRIMARY_MOD}")
    results["mediation_all5"] = bootstrap_mediation(old, "dprime_mean", PRIMARY_MOD)

    with open(RES / "sr_moderation.json", "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    print(f"\nSaved -> {RES / 'sr_moderation.json'}")


if __name__ == "__main__":
    main()
