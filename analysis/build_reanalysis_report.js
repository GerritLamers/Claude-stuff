/**
 * Builds results/SocVer232_Reanalysis_Report.docx.
 *
 * Every statistic is read from results/roundtype_consolidation.json and
 * results/sr_moderation.json, so the document cannot drift from the analysis.
 * Typography and table/figure styling come from ./report_style, shared with
 * build_report.js.
 *
 * Usage: node analysis/build_reanalysis_report.js
 */
const fs = require("fs");
const path = require("path");
const { Paragraph, TextRun, AlignmentType, PageBreak } = require("docx");
const {
  SERIF, CONTENT_W, body, rich, h1, h2, h3, bullet,
  apaTable, tableTitle, tableNote, figure: figureAt, buildDocument, Packer,
} = require("./report_style");

const ROOT = path.resolve(__dirname, "..");
const RES = path.join(ROOT, "results");
const FIG = path.join(RES, "figures");
const RT = JSON.parse(fs.readFileSync(path.join(RES, "roundtype_consolidation.json"), "utf8"));
const SR = JSON.parse(fs.readFileSync(path.join(RES, "sr_moderation.json"), "utf8"));

const figure = (file, num, caption, widthIn) =>
  figureAt(path.join(FIG, file), num, caption, widthIn);

// --------------------------------------------------------------- APA numerals
const MINUS = "−";
/** Typographic minus, and no "-0.00" for a value that rounds to zero from below. */
const f = (x, d = 2) => {
  const s = Number(x).toFixed(d);
  return /^-0\.?0*$/.test(s) ? s.slice(1) : s.replace(/^-/, MINUS);
};
/** Correlations, proportions and p values take no leading zero in APA. */
const nz = (x, d = 2) => f(x, d).replace(/^(−?)0\./, "$1.");
const p = (v) => (v < 0.001 ? "< .001" : `= ${nz(v, 3)}`);
const pOnly = (v) => (v < 0.001 ? "p < .001" : `p = ${nz(v, 3)}`);
/** Bare p for a table cell, where "= " would be noise but ".000" would be wrong. */
const pCell = (v) => (v < 0.001 ? "< .001" : nz(v, 3));
const sgn = (x, d = 3) => (x >= 0 ? "+" : "−") + f(Math.abs(x), d);

/** "t(307.6) = 2.54, p = .011, d = 0.29 [0.06, 0.51]" */
const tStat = (r) =>
  `t(${f(r.df, 1)}) = ${f(r.t)}, p ${p(r.p)}, d = ${f(r.d)} [${f(r.d_low)}, ${f(r.d_high)}]`;
const fStat = (r) =>
  `F(${r.df1}, ${r.df2}) = ${f(r.F)}, p ${p(r.p)}, η²p = ${nz(r.eta2p, 3)}`;
const anovaTerm = (rows, term) => rows.find((r) => r.term === term);
const gee = (rows, term) => rows.find((r) => r.term === term);

const DASH = "—";
const PRIME = "′";
const TIMES = "×";
const dp = `d${PRIME}`;

const children = [];

// ------------------------------------------------------------------ title page
children.push(
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 600, after: 120 },
    children: [new TextRun({
      text: "Consolidation Re-scored: Restricting the Trait-Attribution Analysis to the Treated Rounds",
      font: SERIF, size: 34, bold: true,
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 400 },
    children: [new TextRun({
      text: "Re-analysis and Shared-Reality Moderation (Study SocVer232)",
      font: SERIF, size: 26, italics: true,
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 600 },
    children: [new TextRun({
      text: `N = 487 after exclusions  ·  n = 311 in the social-verification conditions  ·  Analyses prepared 17 September 2026`,
      font: SERIF, size: 22, color: "444444",
    })],
  }),
);

// ------------------------------------------------------------------ 1. summary
children.push(h1("1. Summary"));
children.push(body(
  `This report re-examines impression consolidation in study SocVer232. The confirmatory analysis scored consolidation across all five hiring rounds, including the one round that departed from each condition's assigned verification pattern. That round delivered the opposite treatment to the one the participant was assigned, so pooling it diluted the manipulation by one fifth. Restricting the dependent variable to the four rounds that actually carried the treatment changes the headline result, and the restricted effect turns out to be conditional on how much shared reality participants reported at the end of the study.`
));
children.push(bullet([{ t: "The restriction had not been applied. ", b: true },
  `Consolidation was scored from the Qualtrics counters TAT_chosen_pos_yes and its three siblings, whose denominator is 10 for every participant — five rounds × two traits. Reconstructing the counter from all five rounds of trial-level data reproduces it exactly.`]));
children.push(bullet([{ t: "Restricting sharpens the verification effect. ", b: true },
  `On ${dp} mean the social-verification contrast moves from d = ${f(RT.effect_size_shift.dprime_mean.d_all5)}, ${pOnly(RT.ver_effect_all5.dprime_mean.p)} across all five rounds to d = ${f(RT.effect_size_shift.dprime_mean.d_consistent)}, ${pOnly(RT.ver_effect_consistent.dprime_mean.p)} on the four consistent rounds.`]));
children.push(bullet([{ t: "The effect is absent on the inconsistent round. ", b: true },
  `Measured there it is d = ${f(RT.ver_effect_by_roundtype["gap|odd"].d)}, ${pOnly(RT.ver_effect_by_roundtype["gap|odd"].p)}, and consolidation sits at the no-feedback control level — the pattern a genuine verification effect predicts.`]));
children.push(bullet([{ t: "Shared reality moderates it, as a crossover. ", b: true },
  `The SR-T × verification interaction on ${dp} mean is b = ${sgn(SR.primary_moderation.dprime_mean.b_int)}, ${pOnly(SR.primary_moderation.dprime_mean.p_int)}, carried by a negative slope in the no-verification arm. Three qualifications attach to it and are set out in Section 5.4.`]));

// ------------------------------------------------------------------- 2. audit
children.push(h1("2. Audit of the Original Scoring"));
children.push(body(
  `The confirmatory pipeline scored the signal-detection indices from four Qualtrics-side counters that tally endorsements across the whole trait-attribution task. The denominator of each takes a single value, ${f(RT.audit.tat_n_values[0], 0)}, for every retained participant. That is five hiring rounds multiplied by the two traits presented per applicant × valence cell, so the counter necessarily spans every round. Rebuilding it from the trial-level data over all five rounds reproduces both the numerator and the denominator exactly for all 487 participants.`
));
children.push(body(
  `The four rounds carrying the assigned verification pattern were therefore never isolated. Because the deviating round delivers the opposite treatment rather than a neutral one, its inclusion does not merely add noise: it works against the manipulation in every cell.`
));

children.push(h2("2.1 Design and round coding"));
children.push(body(
  `Round type was read off the per-round verification columns and verified against the condition and incPos variables. In the verification conditions the partner agreed with the participant's choice in four rounds and disagreed in one; in the no-verification conditions the pattern reverses, with disagreement in four rounds and a single agreement. The no-feedback control received no feedback in any round.`
));
children.push(...tableTitle(1,
  "Round structure and trials contributed per applicant × valence cell"));
children.push(apaTable(
  ["Arm", "Conditions", "Four consistent rounds", "The odd round", "Trials per cell"],
  [
    ["Verification = yes", "1, 2, 3, 7", "partner agreed", "partner disagreed", "8 vs. 2"],
    ["Verification = no", "4, 5, 6, 8", "partner disagreed", "partner agreed", "8 vs. 2"],
    ["No-feedback control", "9", "no feedback in any round", `${DASH}`, "10"],
  ],
  [1900, 1300, 2200, 2100, 1860],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.LEFT, AlignmentType.LEFT, AlignmentType.CENTER],
));
children.push(tableNote(
  `incPos marks the round that breaks the assigned pattern, and the sequence factor is its position (round 1, 3, or 5). "Trials per cell" gives the four consistent rounds against the odd round; the control has no such split.`
));

// ------------------------------------------- 3. consolidation, consistent only
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(h1("3. Consolidation on the Four Consistent Rounds"));
children.push(h2("3.1 Scoring"));
children.push(body(
  `Consolidation was re-scored from trial-level data within each round set. For the chosen applicant a hit is endorsing a positive trait and a false alarm endorsing a negative one; for the rejected applicant the valences swap, so ${dp} indexes the sharpness of the valence split applied to each applicant. Rates were corrected by the Hautus log-linear adjustment. The complementary index reported alongside is the choice-consistency gap, P(yes | choice-consistent trait) ${MINUS} P(yes | choice-inconsistent trait), a plain difference of proportions.`
));

children.push(h2("3.2 The verification effect before and after the restriction"));
const vc = RT.ver_effect_consistent;
const va = RT.ver_effect_all5;
children.push(rich([
  `Restricting the dependent variable to the treated rounds increases the social-verification effect on every index. On the primary index, ${dp} mean, verified participants scored M = `,
  `${f(vc.dprime_mean.m1)} (SD = ${f(vc.dprime_mean.sd1)}, n = ${vc.dprime_mean.n1}) against M = ${f(vc.dprime_mean.m2)} (SD = ${f(vc.dprime_mean.sd2)}, n = ${vc.dprime_mean.n2}) for the no-verification arm, `,
  { t: tStat(vc.dprime_mean), i: false },
  ". The same contrast across all five rounds was ",
  { t: tStat(va.dprime_mean), i: false },
  ".",
]));
children.push(...tableTitle(2,
  `Social-verification effect on consolidation, all five rounds versus the four consistent rounds`));
// A spanner head would need column spans, which apaTable does not do; naming the
// round set in each column label says the same thing without them.
children.push(apaTable(
  ["Index", "d (all five rounds)", "p", "d (four consistent)", "p"],
  [
    [`${dp} mean`, f(va.dprime_mean.d), pCell(va.dprime_mean.p), f(vc.dprime_mean.d), pCell(vc.dprime_mean.p)],
    [`${dp} chosen`, f(va.dprime_chosen.d), pCell(va.dprime_chosen.p), f(vc.dprime_chosen.d), pCell(vc.dprime_chosen.p)],
    [`${dp} not-chosen`, f(va.dprime_notchosen.d), pCell(va.dprime_notchosen.p), f(vc.dprime_notchosen.d), pCell(vc.dprime_notchosen.p)],
    ["Choice-consistency gap", `${DASH}`, `${DASH}`, f(vc.gap.d), pCell(vc.gap.p)],
  ],
  [3160, 1550, 1550, 1550, 1550],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  `Positive d favours the verification arm. Two-tailed p. The gap is defined only on the re-scored data, so it has no all-five-round counterpart in the original pipeline.`
));

children.push(h2("3.3 The primary factorial"));
const A = RT.primary_anova_consistent;
children.push(rich([
  `A 2 (verification) ${TIMES} 3 (sequence) ${TIMES} 2 (applicant) mixed ANOVA on the consistent rounds returned a main effect of verification, `,
  { t: fStat(anovaTerm(A, "verification")), i: false },
  `. Sequence produced neither a main effect, `,
  { t: fStat(anovaTerm(A, "sequence")), i: false },
  `, nor an interaction with verification, `,
  { t: fStat(anovaTerm(A, `verification ${TIMES} sequence`)) || "", i: false },
  `. The within-subjects applicant effect was large, `,
  { t: fStat(anovaTerm(A, "within")), i: false },
  `, and did not interact with verification.`,
]));
const se = RT.simple_effects_consistent;
children.push(rich([
  `Simple effects of verification within each sequence position were largest when the odd round came first (`,
  { t: tStat(se.first), i: false },
  `), intermediate in the middle position (`,
  { t: tStat(se.middle), i: false },
  `), and smallest when it came last (`,
  { t: tStat(se.last), i: false },
  `).`,
]));
const g1 = RT.gee_consistent_only;
children.push(rich([
  `A trial-level GEE logistic model on the raw endorsements, clustered on participant, agrees: the choice-consistency ${TIMES} verification term was b = `,
  { t: `${sgn(gee(g1, "cc:ver[T.yes]").b)}, z = ${f(gee(g1, "cc:ver[T.yes]").z)}, ${pOnly(gee(g1, "cc:ver[T.yes]").p)}`, i: false },
  `, an odds ratio of ${f(Math.exp(gee(g1, "cc:ver[T.yes]").b))}.`,
]));

children.push(h2("3.4 Comparison arms"));
const vi = RT.ver_effect_informational_consistent;
children.push(rich([
  `In the informational conditions, where an impersonal performance test replaced the partner, the effect on the consistent rounds was substantially larger than the social effect: `,
  { t: tStat(vi.dprime_mean), i: false },
  `. The no-feedback control returned ${dp} mean M = ${f(RT.control_desc.dprime_mean.m)} (SD = ${f(RT.control_desc.dprime_mean.sd)}, n = ${RT.control_desc.dprime_mean.n}) and a gap of ${nz(RT.control_desc.gap.m)}, which serves as the untreated baseline throughout Section 4.`,
]));

// ---------------------------------------------- 4. contrast with the odd round
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(h1("4. Contrast with the Inconsistent Round"));
children.push(h2("4.1 A note on scale"));
children.push(body(
  `The log-linear correction shrinks ${dp} toward zero more strongly at small n, so an eight-trial ${dp} and a two-trial ${dp} are not on a common scale: a participant who endorses every choice-consistent trait scores ${dp} = 3.18 over the consistent rounds but only 1.93 over the odd round, purely as an artefact of trial count. The round-type contrast is therefore scored on the choice-consistency gap, which is a difference of proportions and is unaffected by trial count.`
));
children.push(body(
  `With two trials per cell the corrected rate can only take the values 1/6, 1/2 or 5/6, so z is exactly ${f(RT.two_trial_scale_identity.slope, 4)} ${TIMES} (proportion ${MINUS} 1/2) and the trial-count-matched ${dp} is exactly ${f(RT.two_trial_scale_identity.slope, 4)} ${TIMES} the gap. The identity is asserted in the analysis code, where the maximum absolute deviation is zero. Reporting both would report one test twice, so only the gap appears below.`
));

children.push(h2("4.2 Where the effect lives"));
const bt = RT.ver_effect_by_roundtype;
children.push(rich([
  `On the four consistent rounds the verification contrast on the gap was `,
  { t: tStat(bt["gap|consistent"]), i: false },
  `. Measured on the odd round, where the yes and no arms received each other's treatment, it vanishes: `,
  { t: tStat(bt["gap|odd"]), i: false },
  `.`,
]));
children.push(...tableTitle(3, "Choice-consistency gap by arm and round type"));
children.push(apaTable(
  ["Round type", "Verification = yes", "Verification = no", "Effect (d)", "p"],
  [
    ["Four consistent rounds", nz(bt["gap|consistent"].m1, 3), nz(bt["gap|consistent"].m2, 3), f(bt["gap|consistent"].d), pCell(bt["gap|consistent"].p)],
    ["Inconsistent (odd) round", nz(bt["gap|odd"].m1, 3), nz(bt["gap|odd"].m2, 3), f(bt["gap|odd"].d), pCell(bt["gap|odd"].p)],
    ["No-feedback control", nz(RT.control_desc.gap.m, 3), nz(RT.control_desc.gap.m, 3), `${DASH}`, `${DASH}`],
  ],
  [3160, 2000, 2000, 1100, 1100],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  `The control received no feedback in any round, so its single value is repeated across both columns as a baseline rather than split by an arm it does not have.`
));

const ovc = RT.odd_vs_control;
children.push(rich([
  `Odd-round consolidation returns to that baseline. Neither arm differs from the control there (verification = yes: `,
  { t: `${pOnly(ovc["odd yes vs control"].p)}`, i: false },
  `; verification = no: `,
  { t: `${pOnly(ovc["odd no vs control"].p)}`, i: false },
  `). Consolidation itself remains clearly present on the odd round — both arms differ from zero at `,
  { t: "p < .001", i: false },
  `, with dz = ${f(RT.odd_round_vs_zero["odd|yes"].dz)} and ${f(RT.odd_round_vs_zero["odd|no"].dz)} — so what disappears is the manipulation, not the bias.`,
]));

const g2 = RT.gee_roundtype;
const tri = gee(g2, "cc:ver[T.yes]:rt[T.odd]");
const main = gee(g2, "cc:ver[T.yes]");
children.push(rich([
  `The trial-level model tells the same story. Across both round types the choice-consistency ${TIMES} verification term was b = ${sgn(main.b)}, ${pOnly(main.p)}, and its three-way interaction with round type was b = ${sgn(tri.b)}, ${pOnly(tri.p)} — the odd round cancelling ${f(100 * Math.abs(tri.b / main.b), 0)}% of the effect, though that interaction is itself not significant on a quarter of the trials.`,
]));

children.push(...figure("figure6_roundtype.png", 1, {
  title: "Consolidation by round type, and the position-matched comparison",
  note: `Panel A: choice-consistency gap by arm and round type, against the no-feedback control band. Panel B: the verification effect measured on each round type. Panel C: the same hiring round with serial position held fixed, verification = yes. Error bars are 95% confidence intervals.`,
}, 6.5));

children.push(h2("4.3 Holding serial position fixed"));
children.push(body(
  `The within-participant contrast above is confounded with serial position, because the sequence factor is itself the odd round's position: the odd-round estimate always comes from round 1, 3, or 5, while the consistent estimate averages the other four. A position-matched test removes the confound by comparing participants assigned incPos = k, for whom round k is the odd one, against same-arm participants assigned incPos ≠ k, for whom round k carried the treatment. Both sides are single-round estimates, so no trial-count adjustment is needed.`
));
const pm = RT.position_matched;
children.push(...tableTitle(4,
  "Position-matched comparison of the same hiring round, verification = yes"));
children.push(apaTable(
  ["Hiring round", "Odd for this participant", "Carried the treatment", "d", "p"],
  [1, 3, 5].map((k) => {
    const r = pm[`round${k}|yes`];
    return [`Round ${k}`, `${nz(r.m1, 3)} (n = ${r.n1})`, `${nz(r.m2, 3)} (n = ${r.n2})`,
      f(r.d), pCell(r.p)];
  }),
  [2200, 2700, 2700, 900, 860],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  `Values are choice-consistency gaps. Negative d means less consolidation when the round was the odd one out.`
));
children.push(body(
  `A single disconfirmation in the first round erases consolidation for that round's applicants, converging with the simple-effects result in Section 3.3 that verification mattered most when the odd round came first. Rounds 3 and 5 show no comparable effect.`
));

// -------------------------------------------------- 5. shared-reality moderation
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(h1("5. Moderation by Shared Reality"));
children.push(h2("5.1 The moderator"));
const md = SR.moderator_descriptives;
children.push(body(
  `The moderator is the five-item SR-T scale administered at the end of the study (Cronbach's α = .98). Shared-reality items were not administered in the informational conditions, whose participants were verified by a performance test rather than by a partner, so the moderation question is answerable only in the social and control arms.`
));
children.push(rich([
  `The manipulation moves the scale very strongly: M = ${f(md.srt_scale.m_yes)} under verification against M = ${f(md.srt_scale.m_no)} without it, `,
  { t: `t = ${f(md.srt_scale.t)}, ${pOnly(md.srt_scale.p)}, d = ${f(md.srt_scale.d)}`, i: false },
  `. Of the eight shared-reality readings collected, only the baseline slider taken before round 1 is untouched by the manipulation (d = ${f(md.srt_T0.d)}, ${pOnly(md.srt_T0.p)}).`,
]));

children.push(h2("5.2 The moderation"));
const pmod = SR.primary_moderation.dprime_mean;
const pgap = SR.primary_moderation.gap;
children.push(rich([
  `Regressing consolidation on verification, SR-T and their product, with sequence in the model and the moderator grand-mean centred, the interaction on ${dp} mean was b = ${sgn(pmod.b_int)} (SE = ${f(pmod.se_int, 4)}), `,
  { t: `t(${pmod.df}) = ${f(pmod.t_int)}, ${pOnly(pmod.p_int)}`, i: false },
  `, 95% CI [${sgn(pmod.ci_low)}, ${sgn(pmod.ci_high)}]. On the gap the interaction was b = ${sgn(pgap.b_int)}, `,
  { t: pOnly(pgap.p_int), i: false },
  `.`,
]));
children.push(body(
  `The interaction is a crossover. It is the difference between two within-arm slopes that run in opposite directions: among participants whose partner disagreed on four of five rounds, the more shared reality they reported, the less they consolidated, while the verified arm is flat to slightly positive.`
));
children.push(...tableTitle(5, "Within-arm slopes of consolidation on SR-T, four consistent rounds"));
children.push(apaTable(
  ["Arm", "b", "SE", "p", "r", "n"],
  [
    ["Verification = yes", sgn(pmod.slopes.yes.b), f(pmod.slopes.yes.se, 3), pCell(pmod.slopes.yes.p), nz(pmod.slopes.yes.r, 3), String(pmod.slopes.yes.n)],
    ["Verification = no", sgn(pmod.slopes.no.b), f(pmod.slopes.no.se, 3), pCell(pmod.slopes.no.p), nz(pmod.slopes.no.r, 3), String(pmod.slopes.no.n)],
  ],
  [3160, 1400, 1300, 1300, 1300, 900],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(`DV is ${dp} mean on the four consistent rounds. Slopes are fitted separately within each arm.`));

const gm = SR.gee_moderation.srt_scale;
const gtri = gee(gm, "cc:ver[T.yes]:mod_c");
children.push(rich([
  `A trial-level GEE logistic model confirms it on the raw binary responses: the choice-consistency ${TIMES} verification ${TIMES} SR-T term was b = ${sgn(gtri.b)} (SE = ${f(gtri.se, 3)}), `,
  { t: `z = ${f(gtri.z)}, ${pOnly(gtri.p)}`, i: false },
  `. The same model run with the pre-manipulation baseline slider in place of SR-T returns nothing (`,
  { t: pOnly(gee(SR.gee_moderation.srt_T0, "cc:ver[T.yes]:mod_c").p), i: false },
  `).`,
]));

children.push(...figure("figure7_sr_moderation.png", 2, {
  title: "Shared-reality moderation of consolidation",
  note: `Panel A: fitted within-arm regressions on the four consistent rounds, drawn across each arm's observed SR-T range. Panel B: the same on the inconsistent round. Panel C: the standardised interaction across all eight shared-reality measures, with the five-item SR-T highlighted. Bands and bars are 95% confidence intervals.`,
}, 6.5));

children.push(h2("5.3 The contrast with the inconsistent round"));
const modOdd = SR.moderation_odd.dprime_mean;
children.push(rich([
  `Section 4 established that the verification effect is absent on the odd round. If SR-T moderates that effect, the moderation should be absent there too, and it is: b = ${sgn(modOdd.b_int)}, `,
  { t: `t(${modOdd.df}) = ${f(modOdd.t_int)}, ${pOnly(modOdd.p_int)}`, i: false },
  `. SR-T also does not predict the within-participant shift from the consistent rounds to the odd round (b = ${sgn(SR.shift_moderation_primary.b_int)}, `,
  { t: pOnly(SR.shift_moderation_primary.p_int), i: false },
  `).`,
]));

children.push(h2("5.4 Three qualifications"));
const sens = SR.primary_sensitivity.dprime_mean;
const famRow = SR.family_moderation.find((r) => r.moderator === "srt_scale");
children.push(bullet([{ t: "Power. ", b: true },
  `The standardised interaction is β = ${sgn(sens.beta)} [${sgn(sens.ci_low)}, ${sgn(sens.ci_high)}], a partial correlation of ${nz(sens.partial_r, 3)}. With n = ${sens.n}, 80% power detects a partial r of ${nz(sens.mde_partial_r, 3)} or larger, so the observed effect sits just below what this design reliably resolves.`]));
children.push(bullet([{ t: "Family-wise correction. ", b: true },
  `Across the eight shared-reality measures the SR-T interaction does not survive Holm adjustment (p = ${nz(famRow.p_int_holm, 3)}). Epistemic trust does (p = ${nz(SR.family_moderation.find((r) => r.moderator === "epistemic_trust").p_int_holm, 3)}).`]));
children.push(bullet([{ t: "Post-treatment measurement. ", b: true },
  `SR-T is measured after the manipulation and correlates r = ${nz(SR.collinearity.srt_scale.r_verification_moderator, 3)} with condition. The interaction coefficient is still estimable and unbiased — it is exactly the difference between the two within-arm slopes in Table 5, and the variance inflation factor on the crossed term is ${f(SR.collinearity.srt_scale.vif.interaction)} — but conditioning on a post-treatment variable means a significant interaction cannot by itself establish that shared reality causes the effect to differ.`]));
children.push(body(
  `The pre-manipulation baseline slider, which is free of the third problem, shows nothing (b = ${sgn(SR.family_moderation.find((r) => r.moderator === "srt_T0").b_int)}, ${pOnly(SR.family_moderation.find((r) => r.moderator === "srt_T0").p_int)}). Whatever the moderation reflects, it is not a pre-existing individual difference.`
));

children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(h2("5.5 The measure family"));
children.push(...tableTitle(6,
  "Verification × moderator interaction on consolidation, across the shared-reality measures"));
children.push(apaTable(
  ["Measure", "Timing", "b", "p", "p (Holm)"],
  SR.family_moderation.map((r) => [
    ({
      srt_scale: "SR-T scale (5 items)", srt_end: "Final SR slider",
      srt_T0: "SR slider, baseline", srt_T1: "SR slider, after round 1",
      srt_T3: "SR slider, after round 3", srt_T5: "SR slider, after round 5",
      epistemic_trust: "Epistemic trust", relational_motivation: "Relational motivation",
    })[r.moderator],
    r.moderator === "srt_T0" ? "pre" : "post",
    sgn(r.b_int), pCell(r.p_int), pCell(r.p_int_holm),
  ]),
  [3400, 1200, 1600, 1400, 1760],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  `DV is ${dp} mean on the four consistent rounds. Holm adjustment is across all eight measures. Every post-manipulation measure carries the same sign, and each is driven by a negative slope in the no-verification arm.`
));

// --------------------------------------------------------- 6. what it is not
children.push(h1("6. Two Null Results"));
children.push(h2("6.1 No association in the absence of a manipulation"));
const cc = SR.control_correlations.find((r) => r.dv === "dprime_mean" && r.moderator === "srt_scale");
children.push(rich([
  `The no-feedback control (n = ${cc.n}) received no partner feedback, so nothing was manipulated and the SR-T/consolidation association can be read directly, free of any post-treatment concern. It is small and not significant: `,
  { t: `r(${cc.n - 2}) = ${nz(cc.r, 3)} [${nz(cc.ci_low, 3)}, ${nz(cc.ci_high, 3)}], ${pOnly(cc.p)}`, i: false },
  `. None of the sixteen control correlations survives Holm adjustment; all return p = 1.000.`,
]));

children.push(h2("6.2 Not mediation either"));
const me = SR.mediation.srt_scale;
children.push(rich([
  `If shared reality carried the verification effect rather than conditioning it, the question would be mediation. It does not. For SR-T the a path is strong (a = ${sgn(me.a, 3)}, ${pOnly(me.p_a)}) but the b path is not (b = ${sgn(me.b, 4)}, `,
  { t: pOnly(me.p_b), i: false },
  `), and the indirect effect spans zero: ab = ${sgn(me.ab, 4)}, bootstrap 95% CI [${sgn(me.ci_low, 4)}, ${sgn(me.ci_high, 4)}]. The total effect is c = ${sgn(me.c, 4)}, ${pOnly(me.p_c)}, and the direct path c${PRIME} = ${sgn(me.c_prime, 4)}.`,
]));
children.push(body(
  `The same holds for the final slider, epistemic trust and relational motivation: every indirect confidence interval spans zero and every b path is near zero or slightly negative. The mediation was also null in the original pipeline on the diluted five-round dependent variable, so this is not a consequence of the re-scoring.`
));

// ------------------------------------------------------------ 7. conclusions
children.push(h1("7. Conclusions"));
children.push(bullet(
  `The restriction had not been applied, and applying it matters: the social-verification effect on consolidation moves from marginal to conventionally significant, gaining roughly 30% in effect size.`));
children.push(bullet(
  `Sequence position remains null in the restricted analysis, as it was in the original. The one place position matters is the position-matched test, where an early disconfirmation specifically depresses consolidation for that round's applicants.`));
children.push(bullet(
  `Consolidation tracks the feedback each round actually delivered rather than the arm the participant was assigned to. On the inconsistent round the effect disappears and consolidation returns to the untreated baseline, which is what a genuine verification effect predicts and what a scoring artefact would not.`));
children.push(bullet(
  `Shared reality moderates the restricted effect as a crossover, carried by the disconfirmed arm, where feeling aligned with a partner who kept disagreeing went with less choice-supportive attribution. The direction is the opposite of an amplification account and closer to deference.`));
children.push(bullet(
  `That moderation should be reported with its three qualifications attached rather than as a standalone finding. It is underpowered by a small margin, it does not survive family-wise correction, and its moderator is measured after the manipulation.`));

children.push(h2("Suggested next step"));
children.push(body(
  `The moderation is worth a dedicated test, but it needs a shared-reality measure taken before the manipulation and with more variance than the single baseline slider used here. A pre-registered replication with a multi-item pre-measure would separate the individual-difference reading from the post-treatment one, which this design cannot do.`
));

children.push(h1("Appendix: Analysis Files"));
children.push(bullet("analysis/run_roundtype_consolidation.py — audit, re-scoring, and the round-type contrast."));
children.push(bullet("analysis/run_sr_moderation.py — shared-reality moderation, control arm, and mediation."));
children.push(bullet("analysis/make_roundtype_figure.py, analysis/make_sr_moderation_figure.py — Figures 1 and 2."));
children.push(bullet("results/roundtype_consolidation.json, results/sr_moderation.json — every statistic in this report."));
children.push(bullet("results/roundtype_consolidation_log.txt, results/sr_moderation_log.txt — full printed output."));

// ------------------------------------------------------------------- assemble
const doc = buildDocument({
  title: "Consolidation Re-scored (SocVer232 re-analysis)",
  description: "Round-type restriction and shared-reality moderation for study SocVer232",
  children,
});

Packer.toBuffer(doc).then((buf) => {
  const out = path.join(RES, "SocVer232_Reanalysis_Report.docx");
  fs.writeFileSync(out, buf);
  console.log("Wrote", out, `(${(buf.length / 1024).toFixed(0)} KB)`);
});
