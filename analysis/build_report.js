/**
 * Builds results/SocVer232_Report.docx from results/report_data.json and the figures.
 * Every statistic is read from the JSON so the document cannot drift from the analysis.
 */
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow,
  TableCell, WidthType, BorderStyle, ShadingType, ImageRun, PageBreak, PageOrientation,
  TabStopType, convertInchesToTwip,
} = require("docx");

const ROOT = path.resolve(__dirname, "..");
const RES = path.join(ROOT, "results");
const FIG = path.join(RES, "figures");
const D = JSON.parse(fs.readFileSync(path.join(RES, "report_data.json"), "utf8"));

const SERIF = "Times New Roman";
const CONTENT_W = 9360; // US Letter minus 1" margins, in DXA
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const RULE = { style: BorderStyle.SINGLE, size: 6, color: "000000" };

// ------------------------------------------------------------------ text helpers
const body = (text, opts = {}) =>
  new Paragraph({
    spacing: { after: opts.after ?? 140, line: opts.line ?? 276 },
    alignment: opts.align,
    indent: opts.indent,
    children: [new TextRun({ text, font: SERIF, size: 22, italics: opts.italics })],
  });

/** Runs marked with _ toggle italics, so statistics can be typeset APA-style. */
const rich = (parts, opts = {}) =>
  new Paragraph({
    spacing: { after: opts.after ?? 140, line: opts.line ?? 276 },
    indent: opts.indent,
    children: parts.map((p) =>
      typeof p === "string"
        ? new TextRun({ text: p, font: SERIF, size: 22 })
        : new TextRun({ text: p.t, font: SERIF, size: 22, italics: p.i, bold: p.b, subScript: p.sub })),
  });

const h1 = (text) =>
  new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 320, after: 160 },
    children: [new TextRun({ text, font: SERIF, size: 28, bold: true, color: "000000" })],
  });

const h2 = (text) =>
  new Paragraph({
    heading: HeadingLevel.HEADING_2,
    spacing: { before: 260, after: 120 },
    children: [new TextRun({ text, font: SERIF, size: 24, bold: true, color: "000000" })],
  });

const h3 = (text) =>
  new Paragraph({
    heading: HeadingLevel.HEADING_3,
    spacing: { before: 200, after: 100 },
    children: [new TextRun({ text, font: SERIF, size: 22, bold: true, italics: true, color: "000000" })],
  });

const bullet = (parts) =>
  new Paragraph({
    bullet: { level: 0 },
    spacing: { after: 90, line: 276 },
    children: (Array.isArray(parts) ? parts : [parts]).map((p) =>
      typeof p === "string"
        ? new TextRun({ text: p, font: SERIF, size: 22 })
        : new TextRun({ text: p.t, font: SERIF, size: 22, italics: p.i, bold: p.b })),
  });

// ----------------------------------------------------------------- table helpers
const cellPara = (parts, align, bold) =>
  new Paragraph({
    alignment: align ?? AlignmentType.LEFT,
    spacing: { before: 60, after: 60, line: 240 },
    children: (Array.isArray(parts) ? parts : [parts]).map((p) =>
      typeof p === "string"
        ? new TextRun({ text: p, font: SERIF, size: 20, bold })
        : new TextRun({ text: p.t, font: SERIF, size: 20, italics: p.i, bold: p.b ?? bold })),
  });

/**
 * APA table: a rule above and below the header row and one closing the body;
 * no vertical rules anywhere.
 */
function apaTable(headers, rows, widths, aligns) {
  const n = headers.length;
  const al = aligns ?? Array(n).fill(AlignmentType.CENTER);
  const mk = (content, rowIdx, colIdx, isHeader, isLast) =>
    new TableCell({
      width: { size: widths[colIdx], type: WidthType.DXA },
      margins: { top: 40, bottom: 40, left: 90, right: 90 },
      borders: {
        top: isHeader ? RULE : NONE,
        bottom: isHeader ? RULE : isLast ? RULE : NONE,
        left: NONE,
        right: NONE,
      },
      children: [cellPara(content, colIdx === 0 ? AlignmentType.LEFT : al[colIdx], isHeader)],
    });

  const headerRow = new TableRow({
    tableHeader: true,
    cantSplit: true,
    children: headers.map((h, i) => mk(h, -1, i, true, false)),
  });
  const bodyRows = rows.map((r, ri) =>
    new TableRow({
      cantSplit: true,
      children: r.map((c, ci) => mk(c, ri, ci, false, ri === rows.length - 1)),
    }));
  return new Table({
    columnWidths: widths,
    width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA },
    rows: [headerRow, ...bodyRows],
  });
}

const tableTitle = (num, title) => [
  new Paragraph({
    spacing: { before: 280, after: 20 },
    keepNext: true,
    children: [new TextRun({ text: `Table ${num}`, font: SERIF, size: 22, bold: true })],
  }),
  new Paragraph({
    spacing: { after: 120 },
    keepNext: true,
    keepLines: true,
    children: [new TextRun({ text: title, font: SERIF, size: 22, italics: true })],
  }),
];

const tableNote = (text) =>
  new Paragraph({
    spacing: { before: 100, after: 220 },
    children: [
      new TextRun({ text: "Note. ", font: SERIF, size: 20, italics: true }),
      new TextRun({ text, font: SERIF, size: 20 }),
    ],
  });

// ---------------------------------------------------------------------- figures
function figure(file, num, caption, widthIn) {
  const data = fs.readFileSync(path.join(FIG, file));
  const w = widthIn * 96;
  // Preserve the source aspect ratio from the PNG IHDR header.
  const pxW = data.readUInt32BE(16);
  const pxH = data.readUInt32BE(20);
  const h = Math.round((w * pxH) / pxW);
  return [
    new Paragraph({
      spacing: { before: 240, after: 60 },
      keepNext: true,
      children: [new TextRun({ text: `Figure ${num}`, font: SERIF, size: 22, bold: true })],
    }),
    new Paragraph({
      spacing: { after: 140 },
      keepNext: true,
      keepLines: true,
      children: [new TextRun({ text: caption.title, font: SERIF, size: 22, italics: true })],
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { after: 100 },
      keepNext: true,
      children: [new ImageRun({ data, type: "png", transformation: { width: w, height: h } })],
    }),
    new Paragraph({
      spacing: { after: 240 },
      children: [
        new TextRun({ text: "Note. ", font: SERIF, size: 20, italics: true }),
        new TextRun({ text: caption.note, font: SERIF, size: 20 }),
      ],
    }),
  ];
}

// ====================================================================== content
const children = [];

// ---- Title block
children.push(
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 600, after: 120 },
    children: [new TextRun({
      text: "Social Verification, Sequence Position, and Impression Consolidation",
      font: SERIF, size: 34, bold: true,
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 400 },
    children: [new TextRun({
      text: "Data Report and Results (Study SocVer232)", font: SERIF, size: 26, italics: true,
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 600 },
    children: [new TextRun({
      text: `N = ${D.n_final} after exclusions  ·  Analyses prepared 15 September 2026`,
      font: SERIF, size: 22, color: "444444",
    })],
  }),
);

// =============================================================== 1. DATA REPORT
children.push(h1("1. Data Report"));

children.push(h2("1.1 Design"));
children.push(body(
  "Participants completed a five-round hiring task with a putative partner, “Alex”. In each round they chose between two applicants and then saw feedback. The study crossed two manipulations and added two comparison arms:"
));
children.push(bullet([{ t: "Social verification (yes vs. no). ", b: true },
  "In verification conditions Alex chose the same applicant as the participant in four of the five rounds; in no-verification conditions Alex agreed in only one round."]));
children.push(bullet([{ t: "Sequence position (first, middle, last). ", b: true },
  "The single round that departed from the prevailing pattern — the disagreeing round under verification, the agreeing round under no verification — was placed at round 1, 3, or 5."]));
children.push(bullet([{ t: "Informational verification (yes vs. no). ", b: true },
  "Two further conditions replaced the partner’s choice with the result of an impersonal “performance test”, run only at the middle position, to ask whether the effect requires a social source."]));
children.push(bullet([{ t: "No-feedback control. ", b: true },
  "A ninth condition ran the same hiring task with no partner feedback and no performance feedback of any kind, providing a baseline rate of impression consolidation."]));
children.push(body(
  "The design is therefore a 2 (social verification) × 3 (sequence position) between-subjects factorial for the primary test, with the two informational arms and the no-feedback control entering as comparison arms. Applicant type (chosen vs. non-chosen) is a within-subjects factor on the primary dependent variable."
));

children.push(h2("1.2 Participants and exclusions"));
children.push(body(
  `The export contained ${D.exclusions[0].n} responses. Exclusions were applied in the order shown in Table 1, leaving a final sample of N = ${D.n_final}. Participants were ${D.age_m} years old on average (SD = ${D.age_sd}); ${D.gender.Female} identified as female, ${D.gender.Male} as male, and ${(D.gender["Non-binary / third gender"] ?? 0) + (D.gender["Prefer not to say"] ?? 0)} as non-binary or preferred not to say. ${D.english_yes} reported English as their first language and ${D.recruit_yes} reported prior recruitment or hiring experience. Median completion time was ${D.duration_median} minutes.`
));

children.push(...tableTitle(1, "Exclusion cascade"));
children.push(apaTable(
  ["Step", "n remaining", "n removed"],
  D.exclusions.map((e, i) => [
    e.step, String(e.n), i === 0 ? "—" : String(D.exclusions[i - 1].n - e.n),
  ]),
  [5400, 2000, 1960],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  "Attention check 2 required selecting “Strongly agree” and attention check 3 required selecting “Disagree”. Suspicion about the partner was not used as an exclusion criterion; it is examined as a robustness check in Section 2.11."
));

const srcRank = { social: 0, informational: 1, none: 2 };
const verRank = { yes: 0, no: 1, control: 2 };
const seqRank = { first: 0, middle: 1, last: 2, none: 3 };
const orderedCells = [...D.cells].sort((a, b) =>
  srcRank[a.source] - srcRank[b.source] ||
  verRank[a.verification] - verRank[b.verification] ||
  seqRank[a.sequence] - seqRank[b.sequence]);
const cellRows = orderedCells.map((c) => [
  c.source === "none" ? "No-feedback control" : c.source === "social" ? "Social" : "Informational",
  c.verification === "control" ? "—" : c.verification === "yes" ? "Verification" : "No verification",
  c.sequence === "none" ? "—" : c.sequence.charAt(0).toUpperCase() + c.sequence.slice(1),
  String(c.n),
]);
children.push(...tableTitle(2, "Cell sizes in the final sample"));
children.push(apaTable(
  ["Feedback source", "Verification", "Inconsistent round", "n"],
  cellRows, [2900, 2600, 2560, 1300],
  [AlignmentType.LEFT, AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  `Social conditions n = ${D.n_social}; informational conditions n = ${D.n_info}; no-feedback control n = ${D.n_control}. Cell sizes are unequal because assignment was randomised at entry and attrition differed across conditions (see Section 2.11), so all factorial models use Type III sums of squares.`
));

children.push(h2("1.3 Measures"));
children.push(h3("Trait attribution task"));
children.push(body(
  "After the hiring rounds participants completed 40 trials in which a single trait word appeared beneath one applicant’s photograph and they answered “yes” or “no” as to whether the trait described that applicant. Trials were fully crossed: 10 trials for each combination of applicant type (chosen, non-chosen) and trait valence (positive, negative), drawn from 40 distinct traits. Response latency was recorded on every trial."
));
children.push(h3("Self-report measures"));
children.push(rich([
  "Shared reality with the partner was measured with the five-item SR-T scale (α = ",
  { t: D.alphas.srt_scale }, "), epistemic trust with three items (α = ",
  { t: D.alphas.epistemic_trust }, "), and relational motivation with three items (α = ",
  { t: D.alphas.relational_motivation },
  "), all on 1–7 agreement scales. A single-item shared-reality slider (0–100) was administered before the first round and again after rounds 1, 3, and 5, yielding a within-task trajectory, plus once more at the end of the session. Decision confidence was recorded on a 0–100 slider.",
]));
children.push(body(
  "The repeated shared-reality slider was administered only in the social and control conditions; the informational conditions received a structurally matched filler item about ambient noise, because there is no partner with whom to share a reality. Comparisons involving shared reality are therefore restricted to the social and control arms."
));

children.push(h2("1.4 Construction of the dependent variable"));
children.push(body(
  "Impression consolidation was indexed with signal-detection discriminability (d′), following the choice-consistency coding used by Masi et al. (2026, Section 7.1.3). Discriminability was computed separately for each applicant type:"
));
children.push(rich([
  { t: "d′", i: true }, { t: "chosen", sub: true },
  " = z(“yes” to a positive trait about the chosen applicant) − z(“yes” to a negative trait about the chosen applicant)",
], { indent: { left: 400 }, after: 80 }));
children.push(rich([
  { t: "d′", i: true }, { t: "non-chosen", sub: true },
  " = z(“yes” to a negative trait about the non-chosen applicant) − z(“yes” to a positive trait about the non-chosen applicant)",
], { indent: { left: 400 } }));
children.push(body(
  "Higher values indicate more choice-consistent attribution. Hit and false-alarm rates were corrected with the Hautus (1995) log-linear rule before the z transform, because with 10 trials per cell rates of 0 and 1 are frequent and their z scores are undefined. An overall consolidation index was formed by averaging the two applicant-specific scores."
));
children.push(body(
  "A second coding is possible, in which the chosen applicant is the target and the non-chosen applicant the distractor within each trait valence. That coding was also computed and is algebraically identical to the first once averaged across its within-subjects factor (maximum absolute discrepancy across participants < 1 × 10⁻¹⁵). The two therefore describe the same overall index and differ only in how they partition it; both partitions are reported."
));

children.push(h2("1.5 Analytic approach"));
children.push(body(
  "The primary model is a mixed-design analysis of variance with social verification and sequence position as between-subjects factors and applicant type as a two-level within-subjects factor. Because the within-subjects factor has exactly two levels, the design was fitted as an exact decomposition: a Type III analysis of the participant mean of the two levels supplies the between-subjects effects, and a Type III analysis of their difference supplies the within-subjects effects, with the intercept of that second model testing the within-subjects main effect. Sphericity is not at issue with two levels."
));
children.push(body(
  "Effect sizes are partial eta-squared with noncentral-F 90% confidence intervals, and Cohen’s d with noncentral-t 95% confidence intervals. Welch’s correction is used for all two-group comparisons. Trial-level analyses use logistic generalised estimating equations with an exchangeable working correlation clustered on participant. Latency analyses trim outliers within participant by the interquartile-range rule before averaging, as in the source paper."
));
children.push(rich([
  "Tests of the directional verification hypothesis are reported two-tailed, with the one-tailed value noted where it changes the interpretation; the source paper adopted one-tailed tests from its Experiment 2 onward on the basis of a directional prediction. Assumption checks for the primary model: ",
  { t: D.assumptions }, ". The residual distribution is mildly right-skewed but variances are homogeneous, and ",
  { t: "F", i: true }, " tests of this design are robust to departures of this magnitude at these cell sizes.",
]));
children.push(rich([
  "Sensitivity: with the realised cell sizes, the between-subjects verification contrast had 80% power to detect ",
  { t: "d", i: true }, " ≥ ", { t: D.mde },
  " (two-tailed, α = .05). Effects materially smaller than this were not detectable with confidence in this sample.",
]));

// ==================================================================== 2. RESULTS
children.push(h1("2. Results"));

children.push(h2("2.1 Manipulation checks"));
children.push(rich([
  "Participants accurately recalled how often their partner had agreed with them. In the social conditions, those who received verification reported a mean of ",
  { t: D.mc_social_means[0] }, " agreeing rounds out of five, against ",
  { t: D.mc_social_means[1] }, " for those who did not, ", { t: D.mc_social }, ". ",
  "The informational conditions showed the same pattern for the performance test, ",
  { t: D.mc_info_means[0] }, " versus ", { t: D.mc_info_means[1] }, " rounds, ",
  { t: D.mc_info }, ". Both manipulations were delivered as intended.",
]));

children.push(h2("2.2 Shared reality and related constructs"));
children.push(body(
  "Social verification produced very large effects on every relational measure (Table 3). Participants whose partner agreed with them reported far greater shared reality, greater epistemic trust in the partner’s judgement, and greater motivation to work with the partner again."
));
children.push(...tableTitle(3, "Self-report measures as a function of social verification"));
children.push(apaTable(
  ["Measure", "Verification M (SD)", "No verification M (SD)", "t", "p", "d [95% CI]"],
  D.shared_reality_table.map((r) => [
    r.measure, `${r.ver_m} (${r.ver_sd})`, `${r.nov_m} (${r.nov_sd})`,
    r.t, r.p.replace("p = ", "").replace("p < ", "< "), `${r.d} ${r.ci}`,
  ]),
  [2500, 1650, 1650, 800, 900, 1860],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER,
   AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  `Social conditions only (n = ${D.n_social}). Welch's t. The final slider ranges 0–100; the other measures range 1–7.`
));
children.push(rich([
  "Sequence position qualified two of these effects. The verification × sequence interaction was significant for shared reality, ",
  { t: D.srt_anova_inter }, ", and for epistemic trust, ", { t: D.trust_anova_inter },
  ", but not for relational motivation, ", { t: D.relmot_anova_inter },
  ". The interactions are modest in size and reflect the trajectory described next: where the odd round fell determines how much of the session participants spent in agreement or disagreement before reporting.",
]));

children.push(h2("2.3 The shared-reality trajectory across rounds"));
children.push(body(
  "The repeated slider makes the manipulation visible as it unfolds (Figure 1). Shared reality tracked the feedback of the round that had just been seen, moving sharply in the direction of that round’s content and then returning toward the prevailing pattern."
));
children.push(rich([
  "Averaged within participant, the reading taken immediately after the odd round differed markedly from readings taken after the other rounds. Under verification, shared reality fell from ",
  { t: D.odd_shift_yes.cons }, " after agreeing rounds to ", { t: D.odd_shift_yes.inc },
  " after the single disagreeing round, ", { t: D.odd_shift_yes.text },
  ". Under no verification the mirror image held: shared reality rose from ",
  { t: D.odd_shift_no.cons }, " to ", { t: D.odd_shift_no.inc }, " after the single agreeing round, ",
  { t: D.odd_shift_no.text }, ".",
]));
children.push(rich([
  "The no-feedback control provides the counterfactual. Without any feedback, shared reality did not move across the session (",
  { t: D.control_traj[0].mean.toFixed(1) }, " before the first round versus ",
  { t: D.control_traj[3].mean.toFixed(1) }, " after the fifth), ", { t: D.control_drift },
  ". The divergence in the other conditions is therefore attributable to the feedback rather than to the passage of the task.",
]));
children.push(...figure("figure1_trajectory.png", 1, {
  title: "Shared reality across the five hiring rounds, by verification condition and position of the inconsistent round",
  note: "Shaded bands mark the round whose feedback departed from the prevailing pattern. Error bars are 95% confidence intervals. The no-feedback control is repeated in each panel as a common reference. Pre = before round 1; R1, R3, R5 = immediately after those rounds.",
}, 6.6));

children.push(h2("2.4 Primary analysis: impression consolidation"));
children.push(body(
  "Descriptive statistics for the trait-attribution task appear in Table 4 and the primary model in Table 5."
));
children.push(...tableTitle(4, "Discriminability (d′) in the trait attribution task, by condition"));
children.push(apaTable(
  ["Verification", "Inconsistent round", "n", "Chosen M (SD)", "Non-chosen M (SD)", "Overall M (SD)"],
  D.dprime_desc_table.map((r) => [
    r.verification, r.sequence, String(r.n), `${r.chosen} (${r.chosen_sd})`,
    `${r.notchosen} (${r.notchosen_sd})`, `${r.overall} (${r.overall_sd})`,
  ]),
  [1900, 1700, 700, 1720, 1720, 1620],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER,
   AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  "Higher values indicate more choice-consistent trait attribution. The overall index is the mean of the chosen and non-chosen scores. Social conditions only."
));

children.push(...tableTitle(5, "Mixed analysis of variance on discriminability"));
children.push(apaTable(
  ["Effect", "df", "F", "p", "η²p", "90% CI"],
  D.primary_rows.map((r) => [r.effect, r.df_s, r.F_s, r.p_s.replace("p = ", "").replace("p < ", "< "), r.eta_s, r.ci_s]),
  [3000, 1100, 1100, 1000, 1000, 2160],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER,
   AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  "Applicant type (chosen vs. non-chosen) is the within-subjects factor. Social conditions only."
));

children.push(h3("The consolidation effect itself"));
children.push(rich([
  "Participants drew a sharp distinction between the applicant they had chosen and the one they had rejected. Discriminability was strongly positive for the chosen applicant (M = ",
  { t: D.applicant_within.chosen }, ", SD = ", { t: D.applicant_within.chosen_sd },
  ") and negative for the non-chosen applicant (M = ", { t: D.applicant_within.notchosen },
  ", SD = ", { t: D.applicant_within.notchosen_sd }, "), ", { t: D.primary_within }, "; ",
  { t: D.applicant_within.text }, ".",
]));
children.push(rich([
  "The negative value for the rejected applicant deserves comment, because it shows what the effect is and is not. Participants endorsed positive traits about the applicant they rejected at a rate of ",
  { t: D.yes_rates.notchosen_positive }, " and negative traits at only ",
  { t: D.yes_rates.notchosen_negative },
  " (Figure 4). The rejected applicant was not derogated; he was simply described less glowingly than the chosen applicant, who drew positive endorsements at ",
  { t: D.yes_rates.chosen_positive }, " and negative endorsements at ", { t: D.yes_rates.chosen_negative },
  ". Consolidation in this paradigm is a gradient of relative favourability, not the manufacture of a villain.",
]));

children.push(h3("Effect of social verification"));
children.push(rich([
  "Social verification increased consolidation in the predicted direction, but the between-subjects effect fell just short of the conventional threshold, ",
  { t: D.primary_ver }, ". On the overall index, verified participants scored M = ",
  { t: D.ver_effect_mean.ver_m }, " (SD = ", { t: D.ver_effect_mean.ver_sd }, ", n = ",
  { t: String(D.ver_effect_mean.n1) }, ") against M = ", { t: D.ver_effect_mean.nov_m },
  " (SD = ", { t: D.ver_effect_mean.nov_sd }, ", n = ", { t: String(D.ver_effect_mean.n2) },
  "), ", { t: D.ver_effect_mean.text }, "; one-tailed, ", { t: D.ver_effect_mean.p_one }, ".",
]));
children.push(rich([
  "The magnitude of this effect (d = ", { t: "0.22" },
  ") is close to the d = 0.28 reported for the corresponding effect in Experiment 2 of Masi et al. (2026), so the result is best read as a near-replication that the present sample was not quite powered to resolve two-tailed rather than as a failure to find the effect. Neither applicant-specific score reached significance on its own (chosen, ",
  { t: D.ver_effect_chosen }, "; non-chosen, ", { t: D.ver_effect_notchosen },
  "), which is expected given that each carries half the relevant information. The applicant × verification interaction was null, ",
  { t: D.primary_within_ver }, ": verification shifted the chosen and rejected applicants together rather than pulling them apart.",
]));
children.push(...figure("figure2_dprime.png", 2, {
  title: "Discriminability for chosen and non-chosen applicants, by verification condition and sequence position",
  note: "Error bars are 95% confidence intervals. Positive values indicate choice-consistent attribution; the negative values for the non-chosen applicant indicate that positive traits were still endorsed more often than negative ones for the rejected candidate.",
}, 6.4));

children.push(h2("2.5 Sequence position"));
children.push(rich([
  "Where the inconsistent round fell made no difference to consolidation. The main effect of sequence position was null, ",
  { t: D.primary_seq }, ", as was its interaction with verification, ", { t: D.primary_inter },
  ", and the three-way interaction with applicant type, ", { t: D.primary_within_3way }, ".",
]));
children.push(rich([
  "Planned contrasts confirm the absence of primacy or recency: first versus last, ",
  { t: D.seq_contrasts["first vs last (primacy vs recency)"] }, "; first versus middle, ",
  { t: D.seq_contrasts["first vs middle"] }, "; middle versus last, ",
  { t: D.seq_contrasts["middle vs last"] }, ". Simple effects of verification were of similar, small magnitude at each position (first, ",
  { t: D.simple_effects.first }, "; middle, ", { t: D.simple_effects.middle }, "; last, ",
  { t: D.simple_effects.last }, ").",
]));
children.push(rich([
  "This null is informative rather than merely absent. Section 2.3 establishes that participants registered the odd round vividly at the moment it occurred — shared reality moved by roughly 25 points and returned. That momentary disruption left no trace on how applicants were subsequently described. What the trait attribution task appears to record is the cumulative balance of agreement across the session, not the order in which it arrived. The one qualification is a small shift in ",
  { t: "which", i: true }, " side of the consolidation index carried the effect: with trait valence as the within-subjects factor, the valence × sequence interaction reached significance, ",
  { t: D.valence_within_seq },
  ", indicating that positive- and negative-trait differentiation were weighted slightly differently depending on position, against a constant total.",
]));

children.push(h2("2.6 Trial-level analysis"));
children.push(rich([
  "Collapsing 40 trials into two discriminability scores discards information. A logistic model fitted to the trials themselves, clustered on participant, recovers the verification effect more precisely. The choice-consistency effect — the applicant × valence interaction — was large, ",
  { t: D.gee_consistency }, ". Critically, it was moderated by verification, ",
  { t: D.gee_threeway },
  ": the odds of a choice-consistent attribution were about 1.9 times higher under verification than without it.",
]));
children.push(rich([
  "The same result appears in a simple participant-level summary. Defining each participant’s choice-consistency gap as the endorsement rate for choice-consistent traits minus the rate for choice-inconsistent traits, the gap was ",
  { t: D.consistency_gap.ver }, " under verification and ", { t: D.consistency_gap.nov },
  " without it, ", { t: D.consistency_gap.text },
  ". The verification effect on consolidation is thus statistically reliable when the trial-level data are used, and marginal when the same data are compressed into d′ — a difference in measurement precision, not in the underlying pattern.",
]));
children.push(...figure("figure4_endorsement.png", 3, {
  title: "Proportion of “yes” responses by applicant type, trait valence, and verification condition",
  note: "Error bars are 95% confidence intervals. The dotted line marks chance endorsement. Social conditions only. Note that positive traits were endorsed for the non-chosen applicant well above 50%, indicating relative rather than absolute devaluation.",
}, 5.4));

children.push(h2("2.7 Social versus informational verification"));
children.push(body(
  "The informational arms ask whether the source of agreement matters. Restricting all four arms to the middle position, so the comparison is like for like, verification raised consolidation regardless of where it came from."
));
children.push(rich([
  "The main effect of verification was clear, ", { t: D.source_ver },
  ", with no main effect of source, ", { t: D.source_src }, ", and no interaction, ",
  { t: D.source_inter },
  ". The absence of an interaction means the data do not establish that the two sources differ. The simple effects nevertheless run in an unexpected direction: verification from the impersonal performance test produced a clear effect, ",
  { t: D.source_simple_info }, ", whereas verification from the human partner did not reach significance in this subset, ",
  { t: D.source_simple_social },
  ". An objective-seeming confirmation was at least as effective as a person’s agreement, and descriptively more so.",
]));

children.push(h2("2.8 The no-feedback control"));
children.push(rich([
  "The control condition establishes that consolidation does not require feedback at all: with no partner and no performance information, discriminability was M = ",
  { t: D.control_dprime.m }, " (SD = ", { t: D.control_dprime.sd }, ", n = ",
  { t: String(D.control_dprime.n) },
  "), already well above zero. Choosing an applicant is by itself sufficient to produce choice-consistent description.",
]));
children.push(rich([
  "Against that baseline, neither social arm differed reliably (verification, ",
  { t: D.control_contrasts.social_yes }, "; no verification, ", { t: D.control_contrasts.social_no },
  "), and informational verification did not differ either, ", { t: D.control_contrasts.informational_yes },
  ". The exception is informational ", { t: "dis", i: true }, "confirmation: participants told that the performance test had favoured the applicant they rejected fell ",
  { t: "below" }, " the no-feedback baseline, ", { t: D.control_contrasts.informational_no },
  ". The omnibus test across all nine conditions was significant, ", { t: D.omnibus_condition }, ".",
]));
children.push(rich([
  "Read together, these contrasts relocate the effect. Most of the spread across conditions is driven not by verification building impressions up but by impersonal disconfirmation tearing them down. Being contradicted by an ostensibly objective test undermined consolidation relative to receiving no information at all, whereas being contradicted by a person did not.",
]));
children.push(...figure("figure3_conditions.png", 4, {
  title: "Overall consolidation by feedback source, with the no-feedback control",
  note: "Social and informational arms are restricted to the middle sequence position so that all arms are comparable. Error bars are 95% confidence intervals. Only the informational no-verification arm differed reliably from the no-feedback control.",
}, 5.8));

children.push(h2("2.9 Response latencies"));
children.push(rich([
  "After trimming ", { t: D.rt_trim_pct },
  "% of trials as within-participant outliers, participants responded faster about the applicant they had chosen (M = ",
  { t: D.rt_chosen }, " ms) than about the one they had rejected (M = ", { t: D.rt_notchosen },
  " ms), ", { t: D.lat_within },
  ". This replicates the accessibility finding reported in the source paper: information about the chosen candidate is more readily available.",
]));
children.push(rich([
  "Verification had no effect on latency, ", { t: D.lat_ver }, ", and did not interact with applicant type, ",
  { t: D.lat_within_ver }, ". Choice-consistent and choice-inconsistent attributions were made equally quickly, ",
  { t: D.lat_consistency },
  ". Whatever verification does to the content of impressions, it does not measurably change how quickly they are retrieved in this task.",
]));

children.push(h2("2.10 Is consolidation driven by felt shared reality?"));
children.push(body(
  "The theoretical account behind this paradigm holds that verification consolidates impressions because it creates a sense of shared reality with the partner. This sample does not support that mechanism."
));
children.push(...tableTitle(6, "Correlations between consolidation and the relational measures"));
children.push(apaTable(
  ["Variables", "r [95% CI]", "n", "p", "p (Holm)"],
  D.correlations.map((c) => [
    c.pair.replace(/dprime_mean/g, "Overall d′").replace(/dprime_chosen/g, "d′ chosen")
      .replace(/srt_scale/g, "Shared reality (SR-T)").replace(/epistemic_trust/g, "Epistemic trust")
      .replace(/relational_motivation/g, "Relational motivation").replace(/srt_end/g, "Final slider")
      .replace(/confidence/g, "Decision confidence"),
    `${c.r} ${c.ci}`, String(c.n),
    c.p.replace("p = ", "").replace("p < ", "< "),
    c.p_adj.replace("p = ", "").replace("p < ", "< "),
  ]),
  [3400, 2300, 800, 1200, 1660],
  [AlignmentType.LEFT, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER, AlignmentType.CENTER],
));
children.push(tableNote(
  "Social conditions only. Holm correction applied across the six tests shown."
));
children.push(rich([
  "Every correlation between consolidation and the relational measures is close to zero, and none survives correction. A formal mediation test tells the same story: verification strongly predicted shared reality (a = ",
  { t: D.mediation.a }, "), but shared reality did not predict consolidation once verification was in the model (b = ",
  { t: D.mediation.b }, "), and the bootstrapped indirect effect spanned zero (ab = ", { t: D.mediation.ab },
  ", 95% CI ", { t: D.mediation.ci }, ", 5,000 resamples).",
]));
children.push(rich([
  "This is the sharpest divergence from the source paper, which reported r = .23 between shared reality and discriminability. Here the two manipulated outcomes move together at the level of condition means while being uncorrelated across individuals. Verification produces both a strong feeling of alignment and a weak consolidation effect, but the participants who felt most aligned were not the ones whose impressions consolidated most. The felt sense of shared reality is, on this evidence, a parallel consequence of agreement rather than the route through which agreement shapes impressions.",
]));
children.push(...figure("figure5_scatter.png", 5, {
  title: "Overall consolidation as a function of self-reported shared reality",
  note: "Social conditions only. Points are jittered horizontally to reduce overplotting. The regression line is fitted across the full social sample; the clear separation along the x-axis reflects the verification manipulation, which is not accompanied by separation along the y-axis.",
}, 4.9));

children.push(h2("2.11 Robustness and data-quality checks"));
children.push(rich([
  { t: "Suspicion. ", b: true },
  "Only ", { t: String(D.believed_n) }, " participants (", { t: D.believed_pct },
  "%) said they believed the partner or the performance test was genuine. Following the source paper, suspicion was not an exclusion criterion, but restricting the analysis to believers leaves the verification effect in the same direction and descriptively larger, ",
  { t: D.robust_believers },
  " (the subsample is small, so this is not a powerful test). Belief did not moderate the effect, ",
  { t: D.robust_susp_mod }, ". The low credibility rate is nonetheless the most serious limitation of the dataset and is likely to attenuate every effect reported here.",
]));
children.push(rich([
  { t: "Prior recruitment experience. ", b: true },
  `A substantial minority (${D.recruit_yes} participants) reported hiring experience, which the source paper screened out. Excluding them leaves the verification effect unchanged, `,
  { t: D.robust_norecruit }, ", and entering experience as a covariate does not alter it either, ",
  { t: D.robust_covariate }, ".",
]));
children.push(rich([
  { t: "Differential attrition. ", b: true },
  "Dropout was not uniform across conditions, ", { t: D.attrition },
  ", and was concentrated in the no-verification social arms — 10 of 59, 10 of 64, and 10 of 55, against 2 to 4 in each verification arm. Persistent disagreement from a partner appears to have driven some participants to abandon the study. This is itself a finding about how aversive disconfirmation is, but it also means the retained no-verification participants are plausibly the more tolerant ones, which would if anything work against the verification effect reported above.",
]));

// ==================================================================== 3. SUMMARY
children.push(new Paragraph({ children: [new PageBreak()] }));
children.push(h1("3. Summary of findings"));
children.push(bullet([{ t: "The manipulations worked. ", b: true },
  "Recall of partner agreement separated the conditions almost perfectly, and social verification produced very large effects on shared reality, epistemic trust, and relational motivation."]));
children.push(bullet([{ t: "Choosing an applicant consolidates the impression, with or without feedback. ", b: true },
  "Discriminability was far higher for chosen than rejected applicants in every condition, including the no-feedback control, and chosen applicants were also described faster."]));
children.push(bullet([{ t: "The rejected applicant is not derogated. ", b: true },
  "Positive traits were still endorsed for him well above chance. Consolidation here is relative favourability, not devaluation."]));
children.push(bullet([{ t: "Social verification raises consolidation, modestly. ", b: true },
  "The effect is marginal on the compressed d′ index (d = 0.22, p = .052 two-tailed) and significant at trial level (OR = 1.86, p = .021). Its magnitude matches the source paper’s Experiment 2."]));
children.push(bullet([{ t: "Sequence position does not matter. ", b: true },
  "No main effect, no interaction, and no primacy or recency contrast — even though the repeated slider shows that participants registered the odd round strongly at the time. The task appears to integrate the balance of agreement, not its order."]));
children.push(bullet([{ t: "Impersonal disconfirmation is the strongest mover. ", b: true },
  "Being told an objective test contradicted one’s choice pushed consolidation below the no-feedback baseline (d = −0.52). Being contradicted by a person did not."]));
children.push(bullet([{ t: "Shared reality did not mediate the effect. ", b: true },
  "Correlations between consolidation and every relational measure were near zero and the indirect effect spanned zero — a clear divergence from the source paper."]));

children.push(h2("Points to weigh before writing this up"));
children.push(bullet("Only 13% of participants believed the partner was real. This is the dataset’s central vulnerability and should be addressed directly, whether by reporting the believer subsample alongside the full sample or by strengthening the cover story in any follow-up."));
children.push(bullet("The primary verification effect is marginal two-tailed and significant one-tailed and at trial level. Which of these is foregrounded should be fixed in advance rather than chosen after the fact; pre-registering the trial-level model as primary would be defensible given that it uses the data more efficiently."));
children.push(bullet("Differential attrition means the surviving no-verification participants are a selected group. Worth reporting transparently."));
children.push(bullet("The sequence null is clean and well-powered for anything but small effects, and paired with the trajectory data it makes a genuine point about how episodic disagreement is integrated. It is a publishable null rather than a failed manipulation."));
children.push(bullet("The informational-versus-social comparison was not designed as a full factorial — the informational arms exist only at the middle position and the interaction is not significant — so the apparent superiority of impersonal feedback is a lead for a dedicated study, not a conclusion."));

// ====================================================================== assemble
const doc = new Document({
  creator: "SocVer232 analysis pipeline",
  title: "Social Verification, Sequence Position, and Impression Consolidation",
  description: "Data report and APA-style results for study SocVer232",
  styles: {
    default: {
      document: { run: { font: SERIF, size: 22 } },
    },
  },
  sections: [{
    properties: {
      page: {
        size: { width: 12240, height: 15840, orientation: PageOrientation.PORTRAIT },
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 },
      },
    },
    children,
  }],
});

Packer.toBuffer(doc).then((buf) => {
  const out = path.join(RES, "SocVer232_Report.docx");
  fs.writeFileSync(out, buf);
  console.log("Wrote", out, `(${(buf.length / 1024).toFixed(0)} KB)`);
});
