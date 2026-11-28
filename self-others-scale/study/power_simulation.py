#!/usr/bin/env python3
"""
Power simulation for the SOS validation study (numpy only).

Assumed population correlations are educated guesses (see STUDY_PLAN.md, section 8).
Change them below and re-run:  python3 power_simulation.py
"""
import math
import numpy as np

rng = np.random.default_rng(20261128)
REPS = 4000
N_PER_CONDITION = 300


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def mvn(n, r_sos_srg, r_sos_ios, r_srg_ios):
    cov = np.array([[1, r_sos_srg, r_sos_ios], [r_sos_srg, 1, r_srg_ios], [r_sos_ios, r_srg_ios, 1]])
    return rng.multivariate_normal(np.zeros(3), cov, size=n)


def ols_t(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    df = X.shape[0] - X.shape[1]
    s2 = resid @ resid / df
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    return beta / se


def steiger_z(r12, r13, r23, n):
    """Meng, Rosenthal & Rubin (1992) test of r12 vs r13 (shared variable 1)."""
    z12, z13 = np.arctanh(r12), np.arctanh(r13)
    rm2 = (r12 ** 2 + r13 ** 2) / 2
    f = min((1 - r23) / (2 * (1 - rm2)), 1)
    h = (1 - f * rm2) / (1 - rm2)
    return (z12 - z13) * np.sqrt((n - 3) / (2 * (1 - r23) * h))


# Assumptions -------------------------------------------------------------------
SR = dict(r_sos_srg=.55, r_sos_ios=.40, r_srg_ios=.60)       # SR instruction
NEUTRAL = dict(r_sos_srg=.40, r_sos_ios=.55, r_srg_ios=.60)  # neutral ("pictures you and this person")

print('n per condition = %d, %d simulated studies per test\n' % (N_PER_CONDITION, REPS))

# H1: minimal detectable correlation (two-sided alpha .05, power .80)
r_min = math.tanh((1.959964 + 0.841621) / math.sqrt(N_PER_CONDITION - 3))
print('Smallest correlation detectable with 80%% power (n = %d): r = %.3f' % (N_PER_CONDITION, r_min))

SCENARIOS = {
    'expected': (SR, NEUTRAL),
    'small':    (dict(r_sos_srg=.50, r_sos_ios=.44, r_srg_ios=.60),
                 dict(r_sos_srg=.44, r_sos_ios=.50, r_srg_ios=.60)),
}
for name, (sr, neutral) in SCENARIOS.items():
    print('\nScenario "%s": SR cond. r(SOS,SR-G)=%.2f, r(SOS,IOS)=%.2f; neutral cond. %.2f / %.2f; r(SR-G,IOS)=.60'
          % (name, sr['r_sos_srg'], sr['r_sos_ios'], neutral['r_sos_srg'], neutral['r_sos_ios']))
    # H2: within SR condition, r(SOS,SR-G) > r(SOS,IOS)  (one target person)
    hits = hits_b = 0
    for _ in range(REPS):
        d = mvn(N_PER_CONDITION, **sr)
        c = np.corrcoef(d.T)
        hits += steiger_z(c[0, 1], c[0, 2], c[1, 2], N_PER_CONDITION) > 1.959964
        X = np.column_stack([np.ones(N_PER_CONDITION), d[:, 1], d[:, 2]])
        hits_b += abs(ols_t(X, d[:, 0])[1]) > 1.959964
    print('  H2  r(SOS,SR-G) > r(SOS,IOS), one person (Steiger):        power = %.2f' % (hits / REPS))
    print('  H2b SR-G -> SOS controlling IOS, one person:               power = %.2f' % (hits_b / REPS))
    # H3: instruction moderates the SR-G association: SOS ~ (SRG + IOS) * condition
    for label, k_persons in (('one person', 1), ('three persons, ICC .30', 3)):
        hits = 0
        for _ in range(REPS // 2):
            rows = []
            for cond, a in ((1, sr), (0, neutral)):
                for _p in range(k_persons):
                    d = mvn(N_PER_CONDITION, **a)
                    rows.append(np.column_stack([d, np.full(N_PER_CONDITION, cond),
                                                 np.arange(N_PER_CONDITION) + 10_000 * cond]))
            d = np.vstack(rows)
            if k_persons > 1:  # participant-level random intercept in SOS (ICC .30)
                ids, inv = np.unique(d[:, 4], return_inverse=True)
                d[:, 0] = d[:, 0] + rng.normal(0, math.sqrt(.30 / .70), len(ids))[inv]
            cond = d[:, 3] - .5
            X = np.column_stack([np.ones(len(d)), d[:, 1], d[:, 2], cond, d[:, 1] * cond, d[:, 2] * cond])
            t = ols_t(X, d[:, 0])
            deff = 1 + (k_persons - 1) * .30  # conservative design-effect correction for clustering
            hits += abs(t[4] / math.sqrt(deff)) > 1.959964
        print('  H3  SR-G x condition (%s):%s power = %.2f' % (label, ' ' * (24 - len(label)), hits / (REPS // 2)))

print()
# H6: incremental validity, Delta R2 = .02 for one added predictor
for n in (N_PER_CONDITION, 2 * N_PER_CONDITION):
    lam = .02 / (1 - .25) * n  # f2 = dR2 / (1 - R2_full), R2_full assumed .25
    print('H6  Delta R2 = .02 (R2 full = .25), n = %d:                    power = %.2f'
          % (n, phi(math.sqrt(lam) - 1.959964)))

# H7: precision of the test-retest correlation
for n in (300, 400):
    for r in (.6, .7, .8):
        se = 1 / math.sqrt(n - 3)
        lo, hi = math.tanh(math.atanh(r) - 1.96 * se), math.tanh(math.atanh(r) + 1.96 * se)
        print('H7  retest r = %.1f, n = %d: 95%% CI [%.2f, %.2f]' % (r, n, lo, hi))
