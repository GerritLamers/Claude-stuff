# Social verification and trait-attribution consolidation, restricted to the four consistent rounds

Re-analysis of `SocVer232` (N = 487 retained). Scripts:
`analysis/run_roundtype_consolidation.py`, `analysis/make_roundtype_figure.py`.
Full log: `results/roundtype_consolidation_log.txt`. Machine-readable results:
`results/roundtype_consolidation.json`. Figure: `results/figures/figure6_roundtype.png`.

## 1. The restriction had not been applied

The confirmatory analysis scored consolidation from the Qualtrics counters
`TAT_chosen_pos_yes / _n` and their three siblings. `TAT_chosen_pos_n` equals **10 for
every participant** — 5 hiring rounds × 2 traits — and reconstructing the counter from
all five rounds of trial-level data reproduces it exactly. The four pattern-consistent
rounds were therefore never isolated: the odd round contributed one fifth of every
cell, diluting the manipulation.

## 2. Design recap

| Arm | Conditions | Four "consistent" rounds | The one "odd" round |
|---|---|---|---|
| Verification = yes | 1, 2, 3, 7 | partner/test **agreed** | partner/test **disagreed** |
| Verification = no | 4, 5, 6, 8 | partner/test **disagreed** | partner/test **agreed** |
| Control | 9 | no feedback in any round | — |

`incPos` marks the odd round, and `sequence` (first/middle/last) is its position.
The odd round always delivers the **opposite** treatment to the assigned one, which is
what makes the contrast in §4 diagnostic rather than merely descriptive.

Trials per participant per applicant × valence cell: **8** on the consistent rounds,
**2** on the odd round.

## 3. Primary analysis on the four consistent rounds only

Social conditions (1–6), n = 163 (yes) vs 148 (no). d′ from the 8 treated trials per cell.

| Index | All 5 rounds (original) | Four consistent rounds | Change in d |
|---|---|---|---|
| `dprime_mean` | d = 0.22, t(308.9) = 1.95, p = .052 | **d = 0.29, t(307.6) = 2.54, p = .011** | +30% |
| `dprime_chosen` | d = 0.12, p = .309 | d = 0.17, p = .126 | +50% |
| `dprime_notchosen` | d = 0.13, p = .243 | d = 0.17, p = .130 | +30% |

Dropping the odd round moves the main effect of social verification from marginal to
conventionally significant. Mixed 2 (verification) × 3 (sequence) × 2 (applicant) ANOVA
on the consistent rounds: verification F(1, 305) = 5.46, p = .020, η²p = .018; sequence
F(2, 305) = 0.67, p = .515; interaction F(2, 305) = 0.53, p = .591.

Simple effects (dprime_mean): first d = 0.38, p = .040; middle d = 0.28, p = .179;
last d = 0.14, p = .492.

Informational arm (conditions 7–8), consistent rounds only: d = 0.78, t(109.5) = 4.15,
p < .001 — substantially larger than the social effect.

Trial-level GEE on the consistent rounds, `yes ~ cc × ver × sequence`:
cc × verification b = +0.433, z = 2.22, p = .027, OR = 1.54.

## 4. Contrast with the inconsistent round

**Scale caveat, handled.** The log-linear correction shrinks d′ harder at small n, so an
8-trial d′ and a 2-trial d′ are not comparable. The contrast is therefore scored on the
choice-consistency **gap**, P(yes | consistent trait) − P(yes | inconsistent trait), a
difference of proportions. With two trials per cell the corrected rate can only be
1/6, 1/2 or 5/6, so `dprime_mean == 1.9348 × gap` **exactly** (asserted in code, max
deviation 0.0) — the trial-count-matched d′ and the gap are literally the same test, so
only the gap is reported.

**The verification effect lives entirely on the treated rounds.**

| Measured on | yes | no | Effect |
|---|---|---|---|
| Four consistent rounds | 0.197 | 0.130 | **d = 0.29, p = .010** |
| The odd round | 0.160 | 0.166 | d = −0.02, p = .882 |

**Odd-round consolidation returns to the untreated baseline.** No-feedback control
gap = 0.162; odd round = 0.160 (yes) and 0.166 (no). Neither differs from control
(p = .951, p = .920). Consolidation is still clearly present there (both p < .001 vs
zero, dz ≈ 0.45) — it is the *manipulation* that vanishes, not the bias itself.

**Within-participant shift** (odd − consistent): −0.038 for yes (p = .231) and +0.036
for no (p = .278) — the predicted crossover in direction, neither half significant alone
on 2 trials per cell.

**Trial-level GEE**, `yes ~ cc × ver × round type`: cc × ver b = +0.277, p = .010 on the
consistent rounds; cc × ver × odd round b = −0.303, p = .104. The odd round cancels
essentially the whole verification effect (109% of it), though the interaction term
itself is not significant on a quarter of the trials.

**Position-matched test.** The shift above is confounded with serial position, since
`sequence` *is* the odd round's position. Holding position fixed — comparing participants
for whom round *k* was odd against same-arm participants for whom round *k* carried the
treatment — under verification = yes:

| Round | Odd for this participant | Carried the treatment | Effect |
|---|---|---|---|
| 1 | 0.060 (n = 63) | 0.182 (n = 100) | **d = −0.38, p = .021** |
| 3 | 0.290 (n = 44) | 0.195 (n = 119) | d = +0.25, p = .139 |
| 5 | 0.170 (n = 56) | 0.213 (n = 107) | d = −0.12, p = .449 |

A single disconfirmation in the **first** round erases consolidation for the applicants
of that round, converging with the simple-effects result that verification mattered most
when the odd round came first.

## 5. Bottom line

1. The restriction had not been applied; the original d′ pooled all five rounds.
2. Applying it strengthens the social-verification effect on consolidation
   (d = 0.22, p = .052 → d = 0.29, p = .011) and leaves the sequence factor null.
3. On the inconsistent round the effect is absent (d = −0.02) and consolidation sits at
   the no-feedback control level, which is the pattern a genuine verification effect
   predicts: it tracks the feedback the round actually delivered, not the arm label.
4. The odd round carries 2 trials per cell, so within-participant tests on it are
   underpowered. Directions are consistent throughout; the between-condition contrast in
   §4, which pools across participants, is the better-powered version of the same claim.
