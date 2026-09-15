"""Shared statistical utilities: APA formatting, effect sizes with CIs, Type III ANOVA."""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import optimize, stats


# --------------------------------------------------------------------------- formatting
def apa_p(p: float) -> str:
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "p = n/a"
    if p < 0.001:
        return "p < .001"
    return f"p = {p:.3f}".replace("0.", ".", 1)


def fmt(x: float, digits: int = 2) -> str:
    """APA number: no leading zero for quantities bounded by 1 is handled by callers."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/a"
    return f"{x:.{digits}f}"


def fmt_nolead(x: float, digits: int = 2) -> str:
    s = f"{x:.{digits}f}"
    return s.replace("0.", ".", 1) if s.startswith("0.") else s.replace("-0.", "-.", 1)


# ------------------------------------------------------------------------- effect sizes
def _ncp_ci(f_stat: float, df1: int, df2: int, conf: float = 0.90) -> tuple[float, float]:
    """Confidence limits for the noncentrality parameter of a noncentral F."""
    alpha = (1 - conf) / 2

    def lower_eq(ncp):
        return stats.ncf.cdf(f_stat, df1, df2, ncp) - (1 - alpha)

    def upper_eq(ncp):
        return stats.ncf.cdf(f_stat, df1, df2, ncp) - alpha

    def solve(func):
        lo, hi = 0.0, 10.0
        if func(lo) < 0:
            return 0.0
        while func(hi) > 0 and hi < 1e6:
            hi *= 2
        try:
            return optimize.brentq(func, lo, hi)
        except ValueError:
            return 0.0

    return solve(lower_eq), solve(upper_eq)


def partial_eta_sq(f_stat: float, df1: int, df2: int, conf: float = 0.90) -> dict:
    """Partial eta-squared with a noncentral-F confidence interval."""
    eta = (f_stat * df1) / (f_stat * df1 + df2)
    lo_ncp, hi_ncp = _ncp_ci(f_stat, df1, df2, conf)
    to_eta = lambda ncp: ncp / (ncp + df1 + df2 + 1)  # noqa: E731
    return dict(eta2p=eta, ci_low=to_eta(lo_ncp), ci_high=to_eta(hi_ncp))


def cohens_d(x: np.ndarray, y: np.ndarray, conf: float = 0.95) -> dict:
    """Independent-samples Cohen's d with a noncentral-t confidence interval."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    x, y = x[~np.isnan(x)], y[~np.isnan(y)]
    n1, n2 = len(x), len(y)
    s_pool = np.sqrt(((n1 - 1) * x.var(ddof=1) + (n2 - 1) * y.var(ddof=1)) / (n1 + n2 - 2))
    d = (x.mean() - y.mean()) / s_pool
    df = n1 + n2 - 2
    se_factor = np.sqrt(1 / n1 + 1 / n2)
    t_obs = d / se_factor
    alpha = (1 - conf) / 2

    def solve(target):
        def eq(ncp):
            return stats.nct.cdf(t_obs, df, ncp) - target

        lo, hi = t_obs - 20, t_obs + 20
        try:
            return optimize.brentq(eq, lo, hi)
        except ValueError:
            return np.nan

    lo_ncp, hi_ncp = solve(1 - alpha), solve(alpha)
    if np.isnan(lo_ncp) or np.isnan(hi_ncp):
        se = np.sqrt((n1 + n2) / (n1 * n2) + d**2 / (2 * (n1 + n2)))
        z = stats.norm.ppf(1 - alpha)
        return dict(d=d, ci_low=d - z * se, ci_high=d + z * se, n1=n1, n2=n2)
    return dict(d=d, ci_low=lo_ncp * se_factor, ci_high=hi_ncp * se_factor, n1=n1, n2=n2)


def cohens_dz(diff: np.ndarray, conf: float = 0.95) -> dict:
    """Paired-samples Cohen's dz with a noncentral-t confidence interval."""
    diff = np.asarray(diff, dtype=float)
    diff = diff[~np.isnan(diff)]
    n = len(diff)
    dz = diff.mean() / diff.std(ddof=1)
    df = n - 1
    t_obs = dz * np.sqrt(n)
    alpha = (1 - conf) / 2

    def solve(target):
        def eq(ncp):
            return stats.nct.cdf(t_obs, df, ncp) - target

        span = 20.0
        while span < 400:  # widen until the root is bracketed
            lo, hi = t_obs - span, t_obs + span
            if eq(lo) * eq(hi) < 0:
                try:
                    return optimize.brentq(eq, lo, hi)
                except ValueError:
                    break
            span *= 2
        return np.nan

    lo_ncp, hi_ncp = solve(1 - alpha), solve(alpha)
    if np.isnan(lo_ncp) or np.isnan(hi_ncp):
        se = np.sqrt(1 / n + dz**2 / (2 * n))
        z = stats.norm.ppf(1 - alpha)
        return dict(dz=dz, ci_low=dz - z * se, ci_high=dz + z * se, n=n)
    return dict(dz=dz, ci_low=lo_ncp / np.sqrt(n), ci_high=hi_ncp / np.sqrt(n), n=n)


# ------------------------------------------------------------------------------- ANOVA
def drop_unused(data: pd.DataFrame) -> pd.DataFrame:
    """Categoricals keep unused levels after subsetting, which makes the design matrix
    rank-deficient and inflates numerator df. Always run before fitting."""
    out = data.copy()
    for col in out.columns:
        if isinstance(out[col].dtype, pd.CategoricalDtype):
            out[col] = out[col].cat.remove_unused_categories()
    return out


def type3_anova(data: pd.DataFrame, formula: str) -> pd.DataFrame:
    """Type III ANOVA with sum-to-zero contrasts (correct for unbalanced factorials)."""
    data = drop_unused(data)
    model = smf.ols(formula, data=data).fit()
    if np.linalg.matrix_rank(model.model.exog) < model.model.exog.shape[1]:
        raise ValueError(f"Rank-deficient design matrix for: {formula}")
    table = sm.stats.anova_lm(model, typ=3)
    table = table.rename(columns={"PR(>F)": "p"})
    df_resid = model.df_resid
    rows = []
    for term in table.index:
        if term in ("Residual",):
            continue
        f_stat, p_val = table.loc[term, "F"], table.loc[term, "p"]
        df1 = table.loc[term, "df"]
        if np.isnan(f_stat):
            continue
        eff = partial_eta_sq(f_stat, int(df1), int(df_resid))
        rows.append(
            dict(term=term, df1=int(df1), df2=int(df_resid), F=f_stat, p=p_val, **eff)
        )
    return pd.DataFrame(rows), model


def mixed_2level(
    data: pd.DataFrame, level_a: str, level_b: str, between: list[str]
) -> dict:
    """
    Exact decomposition of a mixed ANOVA with a two-level within-subject factor.

    The between-subject portion is a Type III ANOVA on the participant mean of the two
    levels; the within-subject portion is a Type III ANOVA on their difference, where the
    intercept tests the within-factor main effect and each between term tests its
    interaction with the within factor. With only two levels sphericity is not at issue.
    """
    work = data.copy()
    work["_mean"] = work[[level_a, level_b]].mean(axis=1)
    work["_diff"] = work[level_a] - work[level_b]
    rhs = " * ".join(f"C({b}, Sum)" for b in between)

    between_tbl, between_model = type3_anova(work, f"_mean ~ {rhs}")
    within_tbl, within_model = type3_anova(work, f"_diff ~ {rhs}")

    between_tbl = between_tbl[between_tbl["term"] != "Intercept"].copy()
    within_tbl = within_tbl.copy()
    within_tbl["term"] = within_tbl["term"].replace({"Intercept": "within"})
    within_tbl["term"] = within_tbl["term"].apply(
        lambda t: "within" if t == "within" else f"within:{t}"
    )
    combined = pd.concat([between_tbl, within_tbl], ignore_index=True)
    return dict(table=combined, data=work, between_model=between_model, within_model=within_model)


def clean_term(term: str) -> str:
    """'C(verification, Sum):C(sequence, Sum)' -> 'verification x sequence'."""
    import re

    term = re.sub(r"C\(([^,\)]+)(?:, Sum)?\)", r"\1", term)
    return term.replace(":", " × ")


def descriptives(data: pd.DataFrame, dv: str, by: list[str]) -> pd.DataFrame:
    grouped = data.groupby(by, dropna=False)[dv].agg(["count", "mean", "std"])
    grouped["se"] = grouped["std"] / np.sqrt(grouped["count"])
    ci = grouped.apply(
        lambda r: stats.t.ppf(0.975, max(r["count"] - 1, 1)) * r["se"], axis=1
    )
    grouped["ci95"] = ci
    return grouped.reset_index()
