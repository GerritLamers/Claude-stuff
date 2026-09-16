# Was consolidation moderated by shared reality?

Moderator: **`srt_scale`**, the five-item SR-T administered at the end (α = .98).
DV: consolidation on the **four pattern-consistent hiring rounds** (per the round-type
re-analysis), social conditions, n = 163 (verification yes) vs 148 (no).

Scripts: `analysis/run_sr_moderation.py`, `analysis/make_sr_moderation_figure.py`.
Log: `results/sr_moderation_log.txt`. JSON: `results/sr_moderation.json`.
Figure: `results/figures/figure7_sr_moderation.png`.

## Answer: yes, and it is a crossover

Model `dv ~ verification × srt_scale + sequence`, verification effect-coded, moderator
grand-mean centred.

| DV | Interaction b | 95% CI | t(305) | p |
|---|---|---|---|---|
| `dprime_mean` | **+0.215** (SE 0.083) | [+0.053, +0.378] | +2.60 | **.010** |
| `gap` | +0.064 (SE 0.028) | [+0.010, +0.119] | +2.31 | .022 |

The interaction is a difference between two within-arm slopes that run in **opposite**
directions:

| Arm | Slope of d′ on SR-T | p | r |
|---|---|---|---|
| Verification = yes | +0.103 (SE 0.066) | .119 | +.123 |
| Verification = no | **−0.104** (SE 0.049) | **.034** | **−.175** |

Among participants whose partner **disagreed** on four of five rounds, the more shared
reality they still reported, the **less** they consolidated. Among verified participants
the slope is flat-to-slightly-positive. The disconfirmed arm carries the effect.

Trial-level GEE (raw binary endorsements, clustered on participant) agrees:
`cc × verification × SR-T` b = +0.464, z = 2.06, **p = .040**.

Johnson–Neyman: the verification effect on consolidation is significant only **above
SR-T ≈ 4.4**, which is 51% of participants. Below that the two arms are indistinguishable.

## Two things that qualify it

**Power.** The standardised interaction is β = +0.575 [+0.141, +1.010], partial r = .147.
With n = 311, 80% power detects partial r ≥ .159 — the observed effect sits just under
that floor. Significant, but on the edge of what this design resolves.

**Post-treatment measurement.** SR-T is taken after the manipulation and is moved by it
by d = 3.29 (r(verification, SR-T) = .855). The interaction coefficient is still
estimable and unbiased — it is exactly the difference of the two within-arm slopes above,
and VIF on the crossed term is 4.28, which inflates the SE but does not bias the estimate.
What it cannot do on its own is establish that shared reality *causes* the effect to
differ, because the within-arm variance partly reflects each participant's own reaction
to the treatment. Both readings are reported below.

## The contrast with the inconsistent round

The verification effect is absent on the odd round, so its moderation should be too — and
it is: **b = +0.054, p = .510** (`dprime_mean`). The moderation lives exactly where the
effect lives.

Moderation of the within-participant shift, gap(odd) − gap(consistent): b = −0.036,
p = .446. Shared reality does not predict how much the deviating round pulls consolidation
down.

## Where it sits in the measure family

DV = `dprime_mean`, consistent rounds, Holm-adjusted across all eight measures:

| Measure | Timing | b | p | p (Holm) |
|---|---|---|---|---|
| **SR-T scale (5 items)** | post | **+0.215** | **.010** | .068 |
| Final SR slider | post | +0.010 | .014 | .085 |
| Epistemic trust | post | +0.262 | **< .001** | **.002** |
| SR slider, after round 1 | post | +0.007 | .054 | .272 |
| SR slider, after round 5 | post | +0.007 | .083 | .333 |
| Relational motivation | post | +0.044 | .477 | 1.000 |
| SR slider, after round 3 | post | +0.002 | .611 | 1.000 |
| SR slider, baseline (T0) | **pre** | +0.002 | .448 | 1.000 |

Every post-manipulation measure points the same way, and each one is driven by the same
negative slope in the no-verification arm (r = −.14 to −.33). Epistemic trust is the
strongest and the only one surviving Holm outright; SR-T does not survive correction
across the full family of eight (p_holm = .068), which is worth stating if the family is
treated as one set of tests rather than SR-T being pre-specified.

The **baseline** slider — the one measure taken before the manipulation (t = 0.21,
p = .837 between arms) — shows nothing: b = +0.002, p = .448, partial r = .043, well under
the .159 detection floor. Pre-existing felt alignment does not predict who consolidates.

## Control arm and mediation

**No-feedback control** (condition 9, n = 64, nothing manipulated): `dprime_mean ~ SR-T`
r(62) = +.183, p = .148; all sixteen control correlations have Holm p = 1.000. Absent a
manipulation there is no detectable SR-T/consolidation association at all.

**Mediation** (the other reading of a post-task measure): null throughout. For SR-T,
a = +3.172 (p < .001) but b = −0.014 (p = .734), indirect ab = −0.044, bootstrap 95% CI
[−0.336, +0.239]. Same for the final slider, epistemic trust and relational motivation —
every indirect CI spans zero, and every b-path is near zero or slightly negative. Shared
reality does not carry the effect; the direct path stays significant (c′ = +0.308,
p = .002 with epistemic trust in the model).

## Bottom line

Consolidation **was** moderated by end-of-study shared reality, b = +0.215, p = .010,
confirmed at trial level (p = .040) and absent on the inconsistent round as it should be.
The effect is a crossover carried by the disconfirmed arm, where feeling aligned with a
partner who kept disagreeing went with *less* choice-supportive attribution — the
opposite of a "shared reality amplifies consolidation" account, and closer to deference:
those who disagreed and felt no alignment dug in.

Three caveats travel with it: the effect is just below this design's 80% detection floor,
it does not survive Holm across the eight-measure family, and SR-T is post-treatment so
the interaction is descriptive rather than causal. The baseline slider, which is free of
that last problem, shows nothing — so whatever this is, it is not a pre-existing trait
difference.
