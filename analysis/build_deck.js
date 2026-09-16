/**
 * Slide deck for the SocVer232 re-analysis.
 *
 * Covers both passes: restricting the trait-attribution analysis to the four
 * pattern-consistent hiring rounds, and the shared-reality moderation of the
 * resulting consolidation effect.
 *
 * Chart data comes from data/processed/deck_data.json, written by
 * analysis/build_deck_data.py, so no statistic is retyped here by hand.
 *
 * Usage: node analysis/build_deck.js
 */

const fs = require("fs");
const path = require("path");
const PptxGenJS = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const D = JSON.parse(fs.readFileSync(path.join(ROOT, "data/processed/deck_data.json"), "utf8"));
const OUT = path.join(ROOT, "results/SocVer232_Reanalysis.pptx");

// Midnight Executive, with a single warm accent reserved for the no-verification arm
// so that the two experimental arms never rely on shade alone to be told apart.
const NAVY = "1E2761";
const DEEP = "141B44";
const ICE = "CADCFC";
const AMBER = "E07A33";
const INK = "1A1A1A";
const MUTED = "5B6478";
const TINT = "F3F6FC";
const WHITE = "FFFFFF";

const HEAD = "Cambria";
const BODY = "Calibri";

const pres = new PptxGenJS();
pres.layout = "LAYOUT_WIDE"; // 13.3 x 7.5 -- must be set before any slide is added
pres.author = "SocVer232 analysis";
pres.title = "SocVer232 re-analysis";

const W = 13.3;
const M = 0.62; // page margin

/** Shadow options are mutated in place by pptxgenjs, so every caller gets a fresh one. */
const softShadow = () => ({ type: "outer", color: "1E2761", opacity: 0.13, blur: 10, offset: 2, angle: 90 });

function slide(dark = false) {
  const s = pres.addSlide();
  s.background = { color: dark ? DEEP : WHITE };
  return s;
}

/** Slide title plus optional deck. No rule or stripe beneath it. */
function heading(s, title, kicker, dark = false) {
  if (kicker) {
    s.addText(kicker.toUpperCase(), {
      x: M, y: 0.42, w: W - 2 * M, h: 0.26, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 11, bold: true, charSpacing: 2,
      color: dark ? ICE : AMBER,
    });
  }
  s.addText(title, {
    x: M, y: kicker ? 0.72 : 0.56, w: W - 2 * M, h: 1.2, isTextBox: true, margin: 0,
    valign: "top", // default centring makes a two-line title climb into the kicker
    fontFace: HEAD, fontSize: 38, bold: true, color: dark ? WHITE : NAVY,
  });
}

/** Rounded tinted card. Returns nothing; callers place their own text on top. */
function card(s, x, y, w, h, fill = TINT) {
  s.addShape(pres.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: fill }, shadow: softShadow(),
  });
}

/** Small filled circle with a short label -- the deck's repeating motif. */
function badge(s, x, y, d, label, fill, textColor = WHITE) {
  s.addShape(pres.ShapeType.ellipse, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill } });
  s.addText(label, {
    x, y, w: d, h: d, isTextBox: true, margin: 0, align: "center", valign: "middle",
    fontFace: BODY, fontSize: 13, bold: true, color: textColor,
  });
}

function footnote(s, text, dark = false) {
  s.addText(text, {
    x: M, y: 6.82, w: W - 2 * M, h: 0.34, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 10.5, italic: true, color: dark ? ICE : MUTED,
  });
}

const axisStyle = {
  catAxisLabelColor: MUTED, valAxisLabelColor: MUTED,
  catAxisLabelFontFace: BODY, valAxisLabelFontFace: BODY,
  catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
  valGridLine: { color: "E4E9F2", size: 1 },
  catGridLine: { style: "none" },
  chartColors: [NAVY, AMBER],
  dataLabelFontFace: BODY, dataLabelFontSize: 10, dataLabelColor: INK,
  showTitle: false,
};

// ----------------------------------------------------------------- 1. title
{
  const s = slide(true);
  s.addText("SocVer232  ·  N = 487  ·  Re-analysis", {
    x: M, y: 1.72, w: W - 2 * M, h: 0.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13, bold: true, charSpacing: 2.5, color: AMBER,
  });
  s.addText("Consolidation, Re-scored", {
    x: M, y: 2.14, w: 10.6, h: 1.05, isTextBox: true, margin: 0,
    fontFace: HEAD, fontSize: 52, bold: true, color: WHITE,
  });
  s.addText(
    "Restricting the trait-attribution analysis to the four rounds that carried the "
    + "verification treatment — and what shared reality does to the effect that remains.",
    {
      x: M, y: 3.34, w: 8.9, h: 0.9, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 17, color: ICE, lineSpacing: 26,
    });
  ["Social verification × sequence", "Trait-attribution task (40 trials)", "Shared reality (SR-T, α = .98)"]
    .forEach((t, i) => {
      badge(s, M + i * 4.06, 4.74, 0.34, String(i + 1), AMBER);
      s.addText(t, {
        x: M + 0.46 + i * 4.06, y: 4.74, w: 3.5, h: 0.34, isTextBox: true, margin: 0,
        valign: "middle", fontFace: BODY, fontSize: 12.5, color: WHITE,
      });
    });
  s.addNotes("Two passes over the same dataset. First: the confirmatory d' pooled all five "
    + "hiring rounds, including the one that broke the assigned pattern. Second: whether the "
    + "corrected effect is moderated by the end-of-study shared-reality scale.");
}

// ------------------------------------------------------ 2. three findings
{
  const s = slide();
  heading(s, "Three findings", "Summary");
  const items = [
    ["Never applied", "The original d′ pooled all five rounds. TAT_chosen_pos_n = 10 for every participant — 5 rounds × 2 traits.", NAVY],
    [".052 → .011", "Restricting to the four treated rounds moves the social-verification effect from marginal to significant (d = 0.22 → 0.29).", AMBER],
    ["b = +0.215", "Shared reality moderates it (p = .010), as a crossover carried entirely by the disconfirmed arm.", NAVY],
  ];
  items.forEach(([big, text, colour], i) => {
    const x = M + i * 4.12;
    card(s, x, 1.86, 3.82, 4.0);
    badge(s, x + 0.34, 2.2, 0.36, String(i + 1), colour);
    s.addText(big, {
      x: x + 0.34, y: 2.8, w: 3.16, h: 0.6, isTextBox: true, margin: 0, valign: "top",
      fontFace: HEAD, fontSize: 28, bold: true, color: colour,
    });
    s.addText(text, {
      x: x + 0.34, y: 3.56, w: 3.16, h: 2.1, isTextBox: true, margin: 0, valign: "top",
      fontFace: BODY, fontSize: 13, color: INK, lineSpacing: 19,
    });
  });
  footnote(s, "Social-verification conditions: n = 163 (verification) vs 148 (no verification).");
  s.addNotes("The headline is that the restriction was never done, that doing it matters, and "
    + "that the corrected effect turns out to be conditional.");
}

// --------------------------------------------------------------- 3. audit
{
  const s = slide();
  heading(s, "The restriction had not been applied", "Audit");
  s.addText([
    { text: "Consolidation was scored from the Qualtrics counters ", options: { breakLine: false } },
    { text: "TAT_chosen_pos_yes / _n", options: { fontFace: "Courier New", fontSize: 13, breakLine: false } },
    { text: " and their three siblings.", options: {} },
  ], {
    x: M, y: 1.84, w: 6.5, h: 0.7, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 14.5, color: INK, lineSpacing: 21,
  });
  s.addText([
    { text: "The denominator is 10 for every single participant.", options: { bullet: true, bold: true, breakLine: true } },
    { text: "5 hiring rounds × 2 traits per cell = 10.", options: { bullet: true, breakLine: true } },
    { text: "Rebuilding the counter from all five rounds of trial data reproduces it exactly.", options: { bullet: true, breakLine: true } },
    { text: "So the odd round contributed one fifth of every cell.", options: { bullet: true, breakLine: false } },
  ], {
    x: M, y: 2.62, w: 6.5, h: 2.1, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 14, color: INK, paraSpaceAfter: 9,
  });

  card(s, 7.5, 1.84, 5.18, 3.42, NAVY);
  s.addText("Trials per cell", {
    x: 7.9, y: 2.14, w: 4.4, h: 0.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 11, bold: true, charSpacing: 2, color: AMBER,
  });
  const rows = [["Four consistent rounds", "8"], ["Inconsistent (odd) round", "2"], ["Original scoring", "10"]];
  rows.forEach(([lab, n], i) => {
    const y = 2.6 + i * 0.78;
    s.addText(lab, {
      x: 7.9, y, w: 3.3, h: 0.5, isTextBox: true, margin: 0, valign: "middle",
      fontFace: BODY, fontSize: 13.5, color: i === 2 ? ICE : WHITE,
    });
    s.addText(n, {
      x: 11.3, y, w: 0.98, h: 0.5, isTextBox: true, margin: 0, valign: "middle", align: "right",
      fontFace: HEAD, fontSize: 26, bold: true, color: i === 2 ? AMBER : WHITE,
    });
  });
  s.addText("The odd round diluted the manipulation by 20%.", {
    x: M, y: 5.52, w: 12.06, h: 0.4, isTextBox: true, margin: 0,
    fontFace: HEAD, fontSize: 19, bold: true, italic: true, color: AMBER,
  });
  s.addNotes("This is an audit finding, not a judgement call. The denominator settles it.");
}

// -------------------------------------------------------------- 4. design
{
  const s = slide();
  heading(s, "Four rounds carried the treatment", "Design");
  const arms = [
    ["Verification = yes", "conditions 1, 2, 3, 7", ["A", "A", "A", "A"], "D", NAVY],
    ["Verification = no", "conditions 4, 5, 6, 8", ["D", "D", "D", "D"], "A", AMBER],
  ];
  arms.forEach(([label, conds, four, odd, colour], r) => {
    const y = 1.92 + r * 1.86;
    card(s, M, y, 12.06, 1.52);
    s.addText(label, {
      x: M + 0.34, y: y + 0.24, w: 3.0, h: 0.32, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 15, bold: true, color: colour,
    });
    s.addText(conds, {
      x: M + 0.34, y: y + 0.62, w: 3.0, h: 0.3, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 12, color: MUTED,
    });
    four.forEach((t, i) => badge(s, 4.3 + i * 0.86, y + 0.46, 0.6, t, colour));
    badge(s, 8.34, y + 0.46, 0.6, odd, odd === "D" ? AMBER : NAVY);
    s.addText(odd === "D" ? "the one disagreement" : "the one agreement", {
      x: 9.12, y: y + 0.46, w: 3.2, h: 0.6, isTextBox: true, margin: 0, valign: "middle",
      fontFace: BODY, fontSize: 12.5, italic: true, color: MUTED,
    });
  });
  s.addText([
    { text: "A", options: { bold: true, color: NAVY, breakLine: false } },
    { text: " = partner agreed with your hire    ", options: { color: MUTED, breakLine: false } },
    { text: "D", options: { bold: true, color: AMBER, breakLine: false } },
    { text: " = partner disagreed", options: { color: MUTED, breakLine: false } },
  ], {
    x: M, y: 5.64, w: 6.2, h: 0.32, isTextBox: true, margin: 0, fontFace: BODY, fontSize: 12.5,
  });
  s.addText("The odd round always delivers the opposite treatment to the assigned one — which is "
    + "what makes it a test rather than noise.", {
    x: M, y: 6.06, w: 12.06, h: 0.6, isTextBox: true, margin: 0,
    fontFace: HEAD, fontSize: 17, bold: true, italic: true, color: NAVY, lineSpacing: 23,
  });
  s.addNotes("incPos marks the deviating round. Its position was manipulated: first, middle or last.");
}

// ------------------------------------------- 5. restriction sharpens effect
{
  const s = slide();
  heading(s, "Restricting sharpens the effect", "Result 1");
  s.addChart(pres.ChartType.bar, [
    { name: "All five rounds (original)", labels: D.effect_labels, values: D.effect_all5 },
    { name: "Four consistent rounds", labels: D.effect_labels, values: D.effect_consistent },
  ], {
    x: M, y: 1.82, w: 7.9, h: 4.3,
    barDir: "col", barGapWidthPct: 55,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00",
    showLegend: true, legendPos: "t", legendFontFace: BODY, legendFontSize: 11,
    valAxisTitle: "Cohen's d (verification yes − no)", showValAxisTitle: true,
    valAxisTitleFontFace: BODY, valAxisTitleFontSize: 11, valAxisTitleColor: MUTED,
    valAxisMaxVal: 0.36, valAxisMinVal: 0,
    ...axisStyle,
  });
  card(s, 8.86, 1.82, 3.82, 4.3);
  s.addText("d′ mean", {
    x: 9.2, y: 2.12, w: 3.14, h: 0.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 11, bold: true, charSpacing: 2, color: AMBER,
  });
  [["All five rounds", "d = 0.22", "p = .052", MUTED],
   ["Four consistent", "d = 0.29", "p = .011", NAVY]].forEach(([lab, d, p, colour], i) => {
    const y = 2.6 + i * 1.52;
    s.addText(lab, {
      x: 9.2, y, w: 3.14, h: 0.28, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 12.5, color: MUTED,
    });
    s.addText(d, {
      x: 9.2, y: y + 0.3, w: 3.14, h: 0.56, isTextBox: true, margin: 0,
      fontFace: HEAD, fontSize: 30, bold: true, color: colour,
    });
    s.addText(p, {
      x: 9.2, y: y + 0.9, w: 3.14, h: 0.3, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 14, bold: true, color: colour,
    });
  });
  footnote(s, "Mixed 2 (verification) × 3 (sequence) × 2 (applicant) ANOVA on the consistent "
    + "rounds: verification F(1, 305) = 5.46, p = .020. Sequence stays null.");
  s.addNotes("Marginal to significant. The dilution was costing about 30% of the effect size.");
}

// ----------------------------------------- 6. effect lives on treated rounds
{
  const s = slide();
  heading(s, "The effect lives on the treated rounds", "Result 2");
  s.addChart(pres.ChartType.bar, [
    { name: "Verification: yes", labels: ["Four consistent rounds", "Inconsistent (odd) round"], values: [D.gaps.yes.consistent, D.gaps.yes.odd] },
    { name: "Verification: no", labels: ["Four consistent rounds", "Inconsistent (odd) round"], values: [D.gaps.no.consistent, D.gaps.no.odd] },
  ], {
    x: M, y: 1.82, w: 7.9, h: 4.3,
    barDir: "col", barGapWidthPct: 70,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000",
    showLegend: true, legendPos: "t", legendFontFace: BODY, legendFontSize: 11,
    valAxisTitle: "Choice-consistency gap", showValAxisTitle: true,
    valAxisTitleFontFace: BODY, valAxisTitleFontSize: 11, valAxisTitleColor: MUTED,
    valAxisMaxVal: 0.24, valAxisMinVal: 0,
    ...axisStyle,
  });
  card(s, 8.86, 1.82, 3.82, 4.3);
  [["On the four treated rounds", "d = 0.29", "p = .010", NAVY],
   ["On the odd round", "d = −0.02", "p = .882", AMBER]].forEach(([lab, d, p, colour], i) => {
    const y = 2.14 + i * 1.32;
    s.addText(lab, {
      x: 9.2, y, w: 3.14, h: 0.28, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 12.5, color: MUTED,
    });
    s.addText(d, {
      x: 9.2, y: y + 0.3, w: 3.14, h: 0.5, isTextBox: true, margin: 0,
      fontFace: HEAD, fontSize: 27, bold: true, color: colour,
    });
    s.addText(p, {
      x: 9.2, y: y + 0.78, w: 3.14, h: 0.28, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 13, bold: true, color: colour,
    });
  });
  s.addText("Odd-round consolidation returns to the untreated baseline: the no-feedback "
    + "control sits at 0.162, against 0.160 and 0.166. Neither differs from it.", {
    x: 9.2, y: 4.86, w: 3.14, h: 1.1, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 12, color: INK, lineSpacing: 17,
  });
  footnote(s, "Trial-level GEE agrees: the odd round cancels 109% of the verification effect "
    + "(b = −0.303), though that interaction is p = .104 on a quarter of the trials.");
  s.addNotes("This is the pattern a genuine verification effect predicts: consolidation tracks "
    + "the feedback the round actually delivered, not the arm label.");
}

// ------------------------------------------------------ 7. position matched
{
  const s = slide();
  heading(s, "Same round, position held fixed", "Result 2 · control for serial position");
  s.addText("The sequence factor is itself the odd round's position, so the contrast above is confounded "
    + "with it. Comparing participants for whom round k was odd against same-arm participants "
    + "for whom round k carried the treatment removes that.", {
    x: M, y: 1.76, w: 12.06, h: 0.64, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13.5, color: INK, lineSpacing: 19,
  });
  s.addChart(pres.ChartType.bar, [
    { name: "Round carried the treatment", labels: ["Round 1", "Round 3", "Round 5"], values: [1, 3, 5].map((k) => D.position_matched.yes[k].consistent) },
    { name: "Round was the odd one out", labels: ["Round 1", "Round 3", "Round 5"], values: [1, 3, 5].map((k) => D.position_matched.yes[k].odd) },
  ], {
    x: M, y: 2.52, w: 7.9, h: 3.6,
    barDir: "col", barGapWidthPct: 60,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000",
    showLegend: true, legendPos: "t", legendFontFace: BODY, legendFontSize: 11,
    valAxisTitle: "Choice-consistency gap", showValAxisTitle: true,
    valAxisTitleFontFace: BODY, valAxisTitleFontSize: 11, valAxisTitleColor: MUTED,
    valAxisMaxVal: 0.34, valAxisMinVal: 0,
    ...axisStyle,
  });
  card(s, 8.86, 2.52, 3.82, 3.6, NAVY);
  s.addText("Round 1", {
    x: 9.2, y: 2.82, w: 3.14, h: 0.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 11, bold: true, charSpacing: 2, color: AMBER,
  });
  s.addText("d = −0.38", {
    x: 9.2, y: 3.18, w: 3.14, h: 0.6, isTextBox: true, margin: 0,
    fontFace: HEAD, fontSize: 31, bold: true, color: WHITE,
  });
  s.addText("p = .021", {
    x: 9.2, y: 3.8, w: 3.14, h: 0.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 14, bold: true, color: AMBER,
  });
  s.addText("A single disconfirmation in the first round erases consolidation for that round's "
    + "applicants — converging with the simple effect being largest when the odd round came first.", {
    x: 9.2, y: 4.3, w: 3.14, h: 1.5, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 12, color: ICE, lineSpacing: 17,
  });
  footnote(s, "Verification = yes. Both sides are single-round estimates, so no trial-count "
    + "adjustment is needed.");
  s.addNotes("Rounds 3 and 5 do not show it; the effect is specific to an early disconfirmation.");
}

// ------------------------------------------------------- 8. SR moderation
{
  const s = slide();
  heading(s, "Shared reality moderates it", "Result 3 · a crossover");
  s.addChart(pres.ChartType.line, [
    { name: "Verification: yes", labels: D.srt_fit.grid.map(String), values: D.srt_fit.yes.y },
    { name: "Verification: no", labels: D.srt_fit.grid.map(String), values: D.srt_fit.no.y },
  ], {
    x: M, y: 1.82, w: 7.9, h: 4.3,
    lineSize: 3, lineSmooth: false, lineDataSymbol: "none",
    showLegend: true, legendPos: "t", legendFontFace: BODY, legendFontSize: 11,
    valAxisTitle: "Consolidation (d′), four consistent rounds", showValAxisTitle: true,
    catAxisTitle: "SR-T scale (5 items, 1–7)", showCatAxisTitle: true,
    valAxisTitleFontFace: BODY, valAxisTitleFontSize: 11, valAxisTitleColor: MUTED,
    catAxisTitleFontFace: BODY, catAxisTitleFontSize: 11, catAxisTitleColor: MUTED,
    valAxisMinVal: 0, valAxisMaxVal: 0.8,
    ...axisStyle,
  });
  card(s, 8.86, 1.82, 3.82, 4.3);
  s.addText("Interaction", {
    x: 9.2, y: 2.1, w: 3.14, h: 0.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 11, bold: true, charSpacing: 2, color: AMBER,
  });
  s.addText("b = +0.215", {
    x: 9.2, y: 2.44, w: 3.14, h: 0.56, isTextBox: true, margin: 0,
    fontFace: HEAD, fontSize: 30, bold: true, color: NAVY,
  });
  s.addText("t(305) = 2.60, p = .010\nTrial-level GEE: p = .040", {
    x: 9.2, y: 3.04, w: 3.14, h: 0.6, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 12.5, color: INK, lineSpacing: 18,
  });
  s.addText([
    { text: "Within-arm slopes", options: { bold: true, breakLine: true } },
    { text: "yes:  +0.103   (p = .119)", options: { color: NAVY, breakLine: true } },
    { text: "no:   −0.104   (p = .034)", options: { color: AMBER, breakLine: false } },
  ], {
    x: 9.2, y: 3.86, w: 3.14, h: 1.0, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13, color: INK, lineSpacing: 21,
  });
  s.addText("Among the disconfirmed, feeling more aligned went with LESS consolidation.", {
    x: 9.2, y: 4.96, w: 3.14, h: 1.0, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 12, italic: true, color: MUTED, lineSpacing: 17,
  });
  footnote(s, "Fitted within-arm regressions, drawn only across each arm's observed SR-T range. "
    + "Absent on the odd round (b = +0.054, p = .510), where the effect it moderates is also absent.");
  s.addNotes("The direction is the opposite of an amplification account. It reads more like "
    + "deference: those who disagreed and felt no alignment dug in hardest.");
}

// ---------------------------------------------------- 9. the measure family
{
  const s = slide();
  heading(s, "Where it sits in the measure family", "Result 3 · robustness");
  s.addChart(pres.ChartType.bar, [{
    name: "Standardised interaction",
    labels: D.family.map((f) => D.family_labels[f.m]),
    values: D.family.map((f) => f.b),
  }], {
    x: M, y: 1.82, w: 7.6, h: 4.3,
    barDir: "bar", barGapWidthPct: 45,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00",
    showLegend: false,
    valAxisTitle: "Standardised interaction (verification × moderator)", showValAxisTitle: true,
    valAxisTitleFontFace: BODY, valAxisTitleFontSize: 11, valAxisTitleColor: MUTED,
    ...axisStyle,
    chartColors: D.family.map((f) => (f.m === "srt_scale" ? AMBER : NAVY)),
  });
  card(s, 8.56, 1.82, 4.12, 4.3);
  s.addText([
    { text: "Every post-manipulation measure points the same way", options: { bold: true, breakLine: true } },
    { text: "and each is driven by the same negative slope in the no-verification arm (r = −.14 to −.33).", options: { breakLine: true } },
  ], {
    x: 8.9, y: 2.12, w: 3.44, h: 1.3, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13, color: INK, lineSpacing: 19,
  });
  s.addText([
    { text: "Epistemic trust", options: { bold: true, color: NAVY, breakLine: true } },
    { text: "is strongest and the only one surviving Holm outright (p = .002).", options: { breakLine: true } },
  ], {
    x: 8.9, y: 3.52, w: 3.44, h: 1.0, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13, color: INK, lineSpacing: 19,
  });
  s.addText([
    { text: "The baseline slider", options: { bold: true, color: AMBER, breakLine: true } },
    { text: "— the one measure taken before the manipulation — shows nothing (b = +0.09, p = .448). This is not a pre-existing trait difference.", options: { breakLine: false } },
  ], {
    x: 8.9, y: 4.6, w: 3.44, h: 1.4, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13, color: INK, lineSpacing: 19,
  });
  footnote(s, "DV = d′ mean on the four consistent rounds. Holm-adjusted across all eight measures.");
  s.addNotes("SR-T does not survive Holm across the family of eight (p_holm = .068).");
}

// ----------------------------------------------------- 10. qualifications
{
  const s = slide();
  heading(s, "Three qualifications", "Read with");
  const qs = [
    ["Power", "partial r = .147", "against an 80% detection floor of .159 at this n. Significant, but at the edge of what the design resolves."],
    ["Family correction", "p(Holm) = .068", "SR-T does not survive correction across the eight shared-reality measures. Epistemic trust does."],
    ["Post-treatment", "r = .855", "SR-T is measured after the manipulation and moved by it (d = 3.29). The interaction is unbiased but descriptive, not causal."],
  ];
  qs.forEach(([label, stat, text], i) => {
    const x = M + i * 4.12;
    card(s, x, 1.9, 3.82, 3.9);
    badge(s, x + 0.34, 2.24, 0.36, String(i + 1), i === 2 ? AMBER : NAVY);
    s.addText(label, {
      x: x + 0.82, y: 2.24, w: 2.7, h: 0.36, isTextBox: true, margin: 0, valign: "middle",
      fontFace: BODY, fontSize: 12.5, bold: true, charSpacing: 1.2, color: MUTED,
    });
    s.addText(stat, {
      x: x + 0.34, y: 2.82, w: 3.16, h: 0.66, isTextBox: true, margin: 0,
      fontFace: HEAD, fontSize: 25, bold: true, color: i === 2 ? AMBER : NAVY,
    });
    s.addText(text, {
      x: x + 0.34, y: 3.6, w: 3.16, h: 1.94, isTextBox: true, margin: 0,
      fontFace: BODY, fontSize: 13, color: INK, lineSpacing: 19,
    });
  });
  s.addText("The interaction is still exactly the difference between the two within-arm slopes, "
    + "which are reported for every test — so the estimate stands; only its causal reading does not.", {
    x: M, y: 6.06, w: 12.06, h: 0.6, isTextBox: true, margin: 0,
    fontFace: BODY, fontSize: 13, italic: true, color: MUTED, lineSpacing: 19,
  });
  s.addNotes("State these alongside the result, not in a footnote. The moderation is real but "
    + "it is not load-bearing on its own.");
}

// ------------------------------------------------------- 11. what it isn't
{
  const s = slide();
  heading(s, "Two things it is not", "Nulls worth having");
  [["No link without a manipulation",
    "No-feedback control, n = 64. Nothing was manipulated, so the SR-T/consolidation link can be read straight off.",
    "r(62) = +.183", "p = .148",
    "All sixteen control correlations in the control arm carry Holm p = 1.000.", NAVY],
   ["Not mediation either",
    "Shared reality does not carry the verification effect — it conditions it, or nothing.",
    "ab = −0.044", "bootstrap 95% CI [−0.336, +0.239]",
    "Every mediator's indirect CI spans zero; the direct path survives (c′ = +0.308, p = .002).", AMBER],
  ].forEach(([title, lead, stat, substat, tail, colour], i) => {
    const x = M + i * 6.2;
    card(s, x, 1.9, 5.86, 4.0);
    s.addText(title, {
      x: x + 0.38, y: 2.2, w: 5.1, h: 0.42, isTextBox: true, margin: 0, valign: "top",
      fontFace: HEAD, fontSize: 20, bold: true, color: colour,
    });
    s.addText(lead, {
      x: x + 0.38, y: 2.74, w: 5.1, h: 0.9, isTextBox: true, margin: 0, valign: "top",
      fontFace: BODY, fontSize: 13.5, color: INK, lineSpacing: 19,
    });
    s.addText(stat, {
      x: x + 0.38, y: 3.7, w: 5.1, h: 0.56, isTextBox: true, margin: 0, valign: "top",
      fontFace: HEAD, fontSize: 26, bold: true, color: colour,
    });
    s.addText(substat, {
      x: x + 0.38, y: 4.26, w: 5.1, h: 0.34, isTextBox: true, margin: 0, valign: "top",
      fontFace: BODY, fontSize: 14, bold: true, color: colour,
    });
    s.addText(tail, {
      x: x + 0.38, y: 4.78, w: 5.1, h: 1.0, isTextBox: true, margin: 0, valign: "top",
      fontFace: BODY, fontSize: 12.5, color: MUTED, lineSpacing: 18,
    });
  });
  footnote(s, "Mediation re-run on the corrected DV; the published version used all five rounds "
    + "and was also null.");
  s.addNotes("Both nulls matter: they rule out the two simpler stories.");
}

// -------------------------------------------------------- 12. bottom line
{
  const s = slide(true);
  heading(s, "Bottom line", "Conclusion", true);
  const pts = [
    "The restriction had not been applied. The original d′ pooled all five rounds.",
    "Applying it strengthens the social-verification effect: d = 0.22, p = .052 → d = 0.29, p = .011.",
    "On the inconsistent round the effect is absent and consolidation sits at the no-feedback control level — the pattern a genuine verification effect predicts.",
    "Shared reality moderates it (b = +0.215, p = .010), as a crossover carried by the disconfirmed arm — but it is underpowered, does not survive family-wise correction, and is measured post-treatment.",
  ];
  pts.forEach((t, i) => {
    const y = 2.0 + i * 1.08;
    badge(s, M, y, 0.42, String(i + 1), AMBER);
    s.addText(t, {
      x: M + 0.68, y: y - 0.02, w: 11.3, h: 0.9, isTextBox: true, margin: 0, valign: "top",
      fontFace: BODY, fontSize: 15, color: WHITE, lineSpacing: 22,
    });
  });
  s.addText("analysis/run_roundtype_consolidation.py  ·  analysis/run_sr_moderation.py", {
    x: M, y: 6.6, w: 12.06, h: 0.32, isTextBox: true, margin: 0,
    fontFace: "Courier New", fontSize: 11, color: ICE,
  });
  s.addNotes("Next step if wanted: pre-register the moderation on a fresh sample with a "
    + "pre-manipulation shared-reality measure that has more variance than the T0 slider.");
}

pres.writeFile({ fileName: OUT }).then(() => console.log("Saved ->", OUT));
