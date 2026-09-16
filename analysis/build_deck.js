/**
 * Builds results/SocVer232_Deck.pptx - a presentation of the SocVer232 results,
 * drawn from results/SocVer232_Report.docx and reusing the figures in
 * results/figures/.
 *
 * Note on figure filenames: figure4_endorsement.png is Figure 3 of the report and
 * figure3_conditions.png is Figure 4. The names are historical; build_report.js
 * maps them the same way.
 */
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const RES = path.join(ROOT, "results");
const FIG = path.join(RES, "figures");
const fig = (f) => path.join(FIG, f);

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.author = "SocVer232 analysis pipeline";
pres.title = "Social Verification, Sequence Position, and Impression Consolidation";

// ---- Palette (drawn from the report's own figures) ----
const INK = "16233F";   // deep navy - dominant dark
const INK2 = "24355C";  // lifted navy for cards on dark
const BLUE = "1F6FD0";  // verification series in every figure
const ORANGE = "E2622C";// no-verification series
const GREEN = "0E9F6E"; // no-feedback control series
const TINT = "F1F5FA";  // light card fill
const RULE = "D5DEEA";  // hairline
const TEXT = "2B3550";  // body text on light
const MUTED = "687892"; // captions / secondary

const HF = "Cambria";   // headers
const BF = "Calibri";   // body

const M = 0.62;         // slide margin
const W = 13.33;
const CW = W - 2 * M;   // content width = 12.09

// ---------- helpers ----------

function lightSlide() {
  const s = pres.addSlide();
  s.background = { color: "FFFFFF" };
  return s;
}

// Standard header: small kicker label + big title. No accent rules.
function header(s, kicker, title, opts = {}) {
  const dark = opts.dark || false;
  let y = 0.44;
  if (kicker) {
    s.addText(kicker.toUpperCase(), {
      x: M, y: y, w: CW, h: 0.26,
      fontFace: BF, fontSize: 11, bold: true, charSpacing: 1.6,
      color: dark ? "8FB6E8" : BLUE, isTextBox: true, margin: 0,
    });
    y += 0.34;
  }
  s.addText(title, {
    x: M, y: y, w: opts.tw || CW, h: opts.th || 0.62,
    fontFace: HF, fontSize: opts.ts || 31, bold: true,
    color: dark ? "FFFFFF" : INK, isTextBox: true, margin: 0,
    valign: "top",
  });
  return y + (opts.th || 0.62) + 0.20;
}

// One-line "so what" sentence under the title.
function takeaway(s, y, text, color, h) {
  const hh = h || 0.44;
  s.addText(text, {
    x: M, y: y, w: CW, h: hh,
    fontFace: BF, fontSize: 15, italic: true,
    color: color || MUTED, isTextBox: true, margin: 0, valign: "top",
  });
  return y + hh + 0.12;
}

// Figure on a rounded hairline frame, centred horizontally.
function figure(s, file, ratio, y, maxH, caption) {
  const pad = 0.16;
  let h = maxH, w = h * ratio;
  if (w > CW - 2 * pad) { w = CW - 2 * pad; h = w / ratio; }
  const fw = w + 2 * pad, fh = h + 2 * pad;
  const fx = (W - fw) / 2;
  s.addShape(pres.ShapeType.roundRect, {
    x: fx, y: y, w: fw, h: fh, rectRadius: 0.06,
    fill: { color: "FFFFFF" }, line: { color: RULE, width: 1 },
  });
  s.addImage({ path: file, x: fx + pad, y: y + pad, w: w, h: h });
  if (caption) {
    s.addText(caption, {
      x: M, y: y + fh + 0.10, w: CW, h: 0.34,
      fontFace: BF, fontSize: 10.5, color: MUTED,
      isTextBox: true, margin: 0, valign: "top",
    });
  }
  return y + fh + 0.10;
}

// Numbered chip + heading + body — the repeating motif.
function chipRow(s, n, x, y, w, head, bodyTxt, color) {
  const c = color || BLUE;
  s.addShape(pres.ShapeType.roundRect, {
    x: x, y: y, w: 0.42, h: 0.42, rectRadius: 0.22,
    fill: { color: c }, line: { color: c, width: 1 },
  });
  s.addText(String(n), {
    x: x, y: y, w: 0.42, h: 0.42,
    fontFace: BF, fontSize: 14, bold: true, color: "FFFFFF",
    align: "center", valign: "middle", isTextBox: true, margin: 0,
  });
  s.addText(head, {
    x: x + 0.58, y: y - 0.01, w: w - 0.58, h: 0.30,
    fontFace: BF, fontSize: 14.5, bold: true, color: INK,
    isTextBox: true, margin: 0, valign: "top",
  });
  s.addText(bodyTxt, {
    x: x + 0.58, y: y + 0.30, w: w - 0.58, h: 0.80,
    fontFace: BF, fontSize: 12.5, color: TEXT,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.05,
  });
}

// Stat callout card: big number + label.
function statCard(s, x, y, w, h, value, label, sub, accent) {
  const c = accent || BLUE;
  s.addShape(pres.ShapeType.roundRect, {
    x: x, y: y, w: w, h: h, rectRadius: 0.05,
    fill: { color: TINT }, line: { color: RULE, width: 1 },
  });
  s.addText(value, {
    x: x + 0.22, y: y + 0.16, w: w - 0.44, h: 0.62,
    fontFace: HF, fontSize: 32, bold: true, color: c,
    isTextBox: true, margin: 0, valign: "middle",
  });
  s.addText(label, {
    x: x + 0.22, y: y + 0.80, w: w - 0.44, h: 0.30,
    fontFace: BF, fontSize: 12.5, bold: true, color: INK,
    isTextBox: true, margin: 0, valign: "top",
  });
  if (sub) {
    s.addText(sub, {
      x: x + 0.22, y: y + 1.08, w: w - 0.44, h: h - 1.18,
      fontFace: BF, fontSize: 11, color: MUTED,
      isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.05,
    });
  }
}

// Plain card with a header and body lines.
function card(s, x, y, w, h, head, lines, accent, opts = {}) {
  const c = accent || BLUE;
  s.addShape(pres.ShapeType.roundRect, {
    x: x, y: y, w: w, h: h, rectRadius: 0.05,
    fill: { color: opts.fill || TINT }, line: { color: opts.line || RULE, width: 1 },
  });
  s.addText(head, {
    x: x + 0.24, y: y + 0.18, w: w - 0.48, h: 0.32,
    fontFace: BF, fontSize: 13.5, bold: true, color: c,
    isTextBox: true, margin: 0, valign: "top",
  });
  s.addText(lines, {
    x: x + 0.24, y: y + 0.56, w: w - 0.48, h: h - 0.74,
    fontFace: BF, fontSize: opts.size || 12.5, color: opts.color || TEXT,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12,
  });
}

function bullets(items, size, color) {
  return items.map((t, i) => ({
    text: t,
    options: {
      bullet: { code: "2022" }, fontFace: BF, fontSize: size || 13.5,
      color: color || TEXT, paraSpaceAfter: 7,
      breakLine: i !== items.length - 1,
    },
  }));
}

function tbl(s, rows, x, y, w, colW, opts = {}) {
  s.addTable(rows, {
    x: x, y: y, w: w, colW: colW,
    border: { type: "solid", pt: 0.75, color: RULE },
    fontFace: BF, fontSize: opts.size || 11.5, color: TEXT,
    valign: "middle", autoPage: false,
    rowH: opts.rowH || 0.30,
  });
}

function hdrCell(t, o = {}) {
  return { text: t, options: Object.assign({ bold: true, color: "FFFFFF", fill: { color: INK }, fontSize: 11, align: o.align || "left" }, o.extra || {}) };
}

// ============================================================
// 1. TITLE
// ============================================================
{
  const s = pres.addSlide();
  s.background = { color: INK };

  s.addText("STUDY SOCVER232  ·  DATA REPORT AND RESULTS", {
    x: M, y: 1.42, w: CW, h: 0.3,
    fontFace: BF, fontSize: 12, bold: true, charSpacing: 2.2,
    color: "8FB6E8", isTextBox: true, margin: 0,
  });

  s.addText("Social Verification,\nSequence Position, and\nImpression Consolidation", {
    x: M, y: 1.90, w: 9.6, h: 2.65,
    fontFace: HF, fontSize: 40, bold: true, color: "FFFFFF",
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.06,
  });

  s.addText("Does agreement from a partner harden the impression you have already formed?", {
    x: M, y: 4.72, w: 9.2, h: 0.5,
    fontFace: BF, fontSize: 16, italic: true, color: "C3D5EE",
    isTextBox: true, margin: 0, valign: "top",
  });

  // stat strip
  const stats = [
    ["487", "participants analysed"],
    ["9", "experimental conditions"],
    ["5", "hiring rounds each"],
    ["40", "trait-attribution trials"],
  ];
  let sx = M;
  stats.forEach(([v, l]) => {
    s.addText(v, {
      x: sx, y: 5.62, w: 2.9, h: 0.52,
      fontFace: HF, fontSize: 30, bold: true, color: BLUE,
      isTextBox: true, margin: 0, valign: "middle",
    });
    s.addText(l, {
      x: sx, y: 6.14, w: 2.9, h: 0.30,
      fontFace: BF, fontSize: 11.5, color: "9FB3CE",
      isTextBox: true, margin: 0, valign: "top",
    });
    sx += 3.02;
  });

  s.addText("Analyses prepared 15 September 2026", {
    x: M, y: 6.72, w: CW, h: 0.30,
    fontFace: BF, fontSize: 11, color: "6E82A0",
    isTextBox: true, margin: 0,
  });

  s.addNotes("Study SocVer232. N = 487 after exclusions. The deck follows the report: design and sample first, then results in the order of Section 2, then the open questions for write-up.");
}

// ============================================================
// 2. THE QUESTION
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "The question", "Three things the study set out to test");

  s.addText("Participants completed a five-round hiring task with a putative partner, “Alex”. In each round they chose between two applicants and then saw whether Alex had chosen the same one. Afterwards they described both applicants on a 40-trial trait task. The question is whether agreement from Alex hardens the impression they had already formed.",
    { x: M, y: y, w: CW, h: 0.92, fontFace: BF, fontSize: 14, color: TEXT, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.14 });
  y += 1.12;

  const cw = (CW - 2 * 0.34) / 3;
  const qs = [
    ["Does agreement matter?", "Alex agreed in four of five rounds, or in only one. Does that change how sharply participants distinguish the applicant they picked from the one they rejected?", BLUE],
    ["Does timing matter?", "The one round that broke the pattern was placed first, third, or last. Does a disagreement early in the session land differently from one at the end?", ORANGE],
    ["Must it be a person?", "Two extra arms replaced Alex's choice with an impersonal “performance test”. Does the effect need a social source at all?", GREEN],
  ];
  qs.forEach(([h, b, c], i) => {
    const x = M + i * (cw + 0.34);
    s.addShape(pres.ShapeType.roundRect, {
      x: x, y: y, w: cw, h: 2.62, rectRadius: 0.05,
      fill: { color: TINT }, line: { color: RULE, width: 1 },
    });
    s.addShape(pres.ShapeType.roundRect, {
      x: x + 0.26, y: y + 0.26, w: 0.44, h: 0.44, rectRadius: 0.22,
      fill: { color: c }, line: { color: c, width: 1 },
    });
    s.addText(String(i + 1), {
      x: x + 0.26, y: y + 0.26, w: 0.44, h: 0.44,
      fontFace: BF, fontSize: 15, bold: true, color: "FFFFFF",
      align: "center", valign: "middle", isTextBox: true, margin: 0,
    });
    s.addText(h, {
      x: x + 0.26, y: y + 0.84, w: cw - 0.52, h: 0.34,
      fontFace: BF, fontSize: 15, bold: true, color: INK,
      isTextBox: true, margin: 0, valign: "top",
    });
    s.addText(b, {
      x: x + 0.26, y: y + 1.22, w: cw - 0.52, h: 1.20,
      fontFace: BF, fontSize: 12.5, color: TEXT,
      isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.1,
    });
  });

  s.addNotes("The primary test is a 2 (social verification) x 3 (sequence position) between-subjects factorial, with applicant type as a within-subjects factor. The informational arms and the no-feedback control enter as comparison arms.");
}

// ============================================================
// 3. DESIGN / CONDITIONS
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "Design", "Nine conditions, unevenly filled");

  const lw = 5.05;
  s.addText([
    { text: "The core factorial\n", options: { fontFace: BF, fontSize: 14, bold: true, color: INK, breakLine: true } },
    { text: "2 (social verification: yes / no) × 3 (position of the inconsistent round: first / middle / last), between subjects. Applicant type (chosen / non-chosen) is within subjects.\n\n", options: { fontFace: BF, fontSize: 12.5, color: TEXT, breakLine: true } },
    { text: "The comparison arms\n", options: { fontFace: BF, fontSize: 14, bold: true, color: INK, breakLine: true } },
    { text: "Two informational arms replaced the partner with a “performance test”, run only at the middle position. A ninth condition gave no feedback of any kind, fixing the baseline rate of consolidation.", options: { fontFace: BF, fontSize: 12.5, color: TEXT } },
  ], { x: M, y: y, w: lw, h: 2.5, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12 });

  card(s, M, y + 2.34, lw, 1.76,
    "Why the cells are uneven",
    "Assignment was randomised at entry rather than balanced to a fixed cell size, and attrition then differed across conditions — dropout concentrated in the no-verification arms. All factorial models therefore use Type III sums of squares.",
    ORANGE, { size: 12 });

  const tx = M + lw + 0.44;
  const tw = CW - lw - 0.44;
  s.addText("Cell sizes in the final sample", {
    x: tx, y: y - 0.04, w: tw, h: 0.3,
    fontFace: BF, fontSize: 13, bold: true, color: INK, isTextBox: true, margin: 0,
  });

  const rows = [[
    hdrCell("Feedback source"), hdrCell("Verification"), hdrCell("Inconsistent round"), hdrCell("n", { align: "right" }),
  ]];
  const data = [
    ["Social", "Verification", "First", "63", BLUE],
    ["Social", "Verification", "Middle", "44", BLUE],
    ["Social", "Verification", "Last", "56", BLUE],
    ["Social", "No verification", "First", "49", ORANGE],
    ["Social", "No verification", "Middle", "54", ORANGE],
    ["Social", "No verification", "Last", "45", ORANGE],
    ["Informational", "Verification", "Middle", "58", BLUE],
    ["Informational", "No verification", "Middle", "54", ORANGE],
    ["No-feedback control", "—", "—", "64", GREEN],
  ];
  data.forEach(([a, b, c, n, col], i) => {
    const fill = i % 2 ? { color: "FFFFFF" } : { color: TINT };
    rows.push([
      { text: a, options: { fill: fill } },
      { text: b, options: { fill: fill, color: col, bold: true } },
      { text: c, options: { fill: fill } },
      { text: n, options: { fill: fill, align: "right", bold: true, color: INK } },
    ]);
  });
  tbl(s, rows, tx, y + 0.32, tw, [2.05, 1.72, 1.65, 0.68], { rowH: 0.315, size: 11 });

  s.addText("Social n = 311  ·  Informational n = 112  ·  Control n = 64", {
    x: tx, y: y + 0.32 + 3.15 + 0.10, w: tw, h: 0.28,
    fontFace: BF, fontSize: 10.5, color: MUTED, isTextBox: true, margin: 0,
  });

  s.addNotes("Cell sizes range from 44 to 64 rather than sitting at a planned ~55. Randomisation at entry plus condition-dependent attrition explains it; Type III sums of squares handle the imbalance.");
}

// ============================================================
// 4. SAMPLE
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "Sample", "558 responses in, 487 analysed");

  const lw = 6.15;
  s.addText("Exclusions were applied in this order:", {
    x: M, y: y, w: lw, h: 0.3,
    fontFace: BF, fontSize: 13, bold: true, color: INK, isTextBox: true, margin: 0,
  });

  const rows = [[hdrCell("Step"), hdrCell("n remaining", { align: "right" }), hdrCell("n removed", { align: "right" })]];
  const ex = [
    ["Raw responses in export", "558", "—"],
    ["Completed the survey", "504", "54"],
    ["Trait-attribution data present", "492", "12"],
    ["Passed both attention checks", "488", "4"],
    ["Unique Prolific ID", "488", "0"],
    ["Plausible completion time (3–90 min)", "487", "1"],
  ];
  ex.forEach(([a, b, c], i) => {
    const last = i === ex.length - 1;
    const fill = last ? { color: "E3EDFA" } : (i % 2 ? { color: "FFFFFF" } : { color: TINT });
    rows.push([
      { text: a, options: { fill: fill, bold: last, color: last ? INK : TEXT } },
      { text: b, options: { fill: fill, align: "right", bold: true, color: last ? BLUE : INK } },
      { text: c, options: { fill: fill, align: "right", color: MUTED } },
    ]);
  });
  tbl(s, rows, M, y + 0.36, lw, [3.35, 1.45, 1.35], { rowH: 0.34, size: 11.5 });

  s.addText("Suspicion about the partner was not used as an exclusion criterion; it is examined as a robustness check.", {
    x: M, y: y + 0.36 + 2.38 + 0.12, w: lw, h: 0.44,
    fontFace: BF, fontSize: 10.5, color: MUTED, isTextBox: true, margin: 0, valign: "top",
  });

  const rx = M + lw + 0.46;
  const rw = CW - lw - 0.46;
  const cw2 = (rw - 0.30) / 2;
  statCard(s, rx, y + 0.02, cw2, 1.62, "40.0", "Mean age", "SD = 13.5 years", BLUE);
  statCard(s, rx + cw2 + 0.30, y + 0.02, cw2, 1.62, "10.8", "Median completion", "minutes", BLUE);
  statCard(s, rx, y + 1.84, cw2, 1.62, "272 / 209", "Female / male", "plus 6 non-binary or undisclosed", ORANGE);
  statCard(s, rx + cw2 + 0.30, y + 1.84, cw2, 1.62, "223", "Had hiring experience", "screened out by the source paper", ORANGE);

  s.addNotes("482 of 487 reported English as a first language. The hiring-experience subgroup matters because the source paper screened those participants out; Section 2.11 shows excluding them changes nothing.");
}

// ============================================================
// 5. THE MEASURE
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "The measure", "What “impression consolidation” means here");

  s.addText("After the hiring rounds, each participant saw 40 trials: one trait word beneath one applicant's photograph, answered yes or no. Ten trials for each pairing of applicant (chosen, non-chosen) and trait valence (positive, negative).",
    { x: M, y: y, w: CW, h: 0.62, fontFace: BF, fontSize: 14, color: TEXT, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12 });
  y += 0.84;

  const cw3 = (CW - 0.34) / 2;
  card(s, M, y, cw3, 1.86, "d′ for the chosen applicant",
    "How much more readily a participant says yes to good traits than to bad ones, for the applicant they picked.\n\nHigher = a warmer, sharper impression.",
    BLUE, { size: 12.5 });
  card(s, M + cw3 + 0.34, y, cw3, 1.86, "d′ for the non-chosen applicant",
    "The same gap, reversed: how much more readily they say yes to bad traits than to good ones, for the applicant they rejected.\n\nHigher = a cooler, sharper impression.",
    ORANGE, { size: 12.5 });
  y += 2.08;

  card(s, M, y, CW, 1.52, "The overall consolidation index",
    "The average of the two scores above. Higher values mean the participant described the two applicants in more sharply choice-consistent terms. Rates of 0 and 1 are common with only 10 trials per cell, so hit and false-alarm rates were corrected with the Hautus (1995) log-linear rule before the z transform — without it those scores would be undefined.",
    INK, { size: 12.5, fill: "FFFFFF", line: RULE });

  s.addNotes("A second coding, with the chosen applicant as target within each trait valence, is algebraically identical once averaged (max discrepancy < 1e-15). Both partitions are reported in the paper.");
}

// ============================================================
// 6. SECTION DIVIDER — RESULTS
// ============================================================
{
  const s = pres.addSlide();
  s.background = { color: INK };
  s.addText("RESULTS", {
    x: M, y: 2.30, w: CW, h: 0.34,
    fontFace: BF, fontSize: 13, bold: true, charSpacing: 3.0, color: "8FB6E8",
    isTextBox: true, margin: 0,
  });
  s.addText("Seven findings", {
    x: M, y: 2.72, w: CW, h: 1.0,
    fontFace: HF, fontSize: 46, bold: true, color: "FFFFFF",
    isTextBox: true, margin: 0, valign: "top",
  });
  s.addText("The manipulations landed hard on how participants felt. They moved how participants described the applicants far less — and the biggest mover was not the one the theory predicted.",
    { x: M, y: 3.86, w: 9.4, h: 0.9, fontFace: BF, fontSize: 16, color: "C3D5EE", isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.14 });

  s.addNotes("Sections 2.1 through 2.11 of the report.");
}

// ============================================================
// 7. MANIPULATION CHECKS + RELATIONAL MEASURES
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.1 – 2.2  Manipulation checks", "The manipulations worked, and worked hard");
  y = takeaway(s, y, "Participants recalled the agreement rate almost perfectly, and verification moved every relational measure by more than a full standard deviation.", null, 0.78);

  const rows = [[
    hdrCell("Measure"), hdrCell("Verification\nM (SD)", { align: "right" }),
    hdrCell("No verification\nM (SD)", { align: "right" }),
    hdrCell("t", { align: "right" }), hdrCell("p", { align: "right" }),
    hdrCell("d [95% CI]", { align: "right" }),
  ]];
  const d3 = [
    ["Shared reality (SR-T, 1–7)", "5.50 (0.88)", "2.33 (1.05)", "28.75", "< .001", "3.29 [2.95, 3.63]"],
    ["Epistemic trust (1–7)", "5.44 (1.02)", "3.62 (1.21)", "14.27", "< .001", "1.63 [1.38, 1.89]"],
    ["Relational motivation (1–7)", "4.85 (1.21)", "3.51 (1.35)", "9.21", "< .001", "1.05 [0.81, 1.29]"],
    ["Final shared-reality slider (0–100)", "77.98 (16.51)", "26.42 (21.42)", "23.60", "< .001", "2.71 [2.40, 3.02]"],
  ];
  d3.forEach((r, i) => {
    const fill = i % 2 ? { color: "FFFFFF" } : { color: TINT };
    rows.push([
      { text: r[0], options: { fill: fill, bold: true, color: INK } },
      { text: r[1], options: { fill: fill, align: "right", color: BLUE, bold: true } },
      { text: r[2], options: { fill: fill, align: "right", color: ORANGE, bold: true } },
      { text: r[3], options: { fill: fill, align: "right" } },
      { text: r[4], options: { fill: fill, align: "right" } },
      { text: r[5], options: { fill: fill, align: "right" } },
    ]);
  });
  tbl(s, rows, M, y, CW, [3.35, 1.72, 1.86, 1.06, 1.06, 3.04], { rowH: 0.42, size: 11.5 });
  const ty = y + 0.42 * 5 + 0.16;

  s.addText("Social conditions only (n = 311). Welch's t.", {
    x: M, y: ty, w: CW, h: 0.26, fontFace: BF, fontSize: 10.5, color: MUTED, isTextBox: true, margin: 0,
  });

  const cw4 = (CW - 0.34) / 2;
  card(s, M, ty + 0.38, cw4, 1.34, "Recall of the partner's agreement",
    "3.84 agreeing rounds out of five under verification against 1.25 without it, t(294.2) = 46.46, p < .001, d = 5.31.",
    BLUE, { size: 12.5 });
  card(s, M + cw4 + 0.34, ty + 0.38, cw4, 1.34, "Where sequence position mattered",
    "It qualified shared reality and epistemic trust, F(2, 305) = 4.62, p = .011, η²p = .029, but not relational motivation, p = .283.",
    ORANGE, { size: 12.5 });

  s.addNotes("The informational conditions showed the same recall pattern for the performance test, 3.52 vs 1.87 rounds, d = 1.59. Both manipulations were delivered as intended.");
}

// ============================================================
// 8. FIGURE 1 — TRAJECTORY
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.3  The shared-reality trajectory", "Shared reality tracks the round just seen");
  y = takeaway(s, y, "The odd round registered sharply the moment it happened — about a 25-point swing — then returned toward the prevailing pattern.");

  y = figure(s, fig("figure1_trajectory.png"), 2.59, y, 2.90,
    "Shaded bands mark the round whose feedback departed from the prevailing pattern. Error bars are 95% CIs. Pre = before round 1.");

  const cw5 = (CW - 2 * 0.30) / 3;
  const notes = [
    ["Under verification", "Shared reality fell from 78.2 after agreeing rounds to 52.9 after the single disagreeing round, dz = −0.92.", BLUE],
    ["Under no verification", "The mirror image: it rose from 30.2 to 53.0 after the single agreeing round, dz = 0.99.", ORANGE],
    ["No-feedback control", "No movement across the session, 52.8 to 55.6, p = .135. The divergence is the feedback, not the task.", GREEN],
  ];
  notes.forEach(([h, b, c], i) => {
    const x = M + i * (cw5 + 0.30);
    s.addText(h, {
      x: x, y: y + 0.52, w: cw5, h: 0.26,
      fontFace: BF, fontSize: 12.5, bold: true, color: c, isTextBox: true, margin: 0,
    });
    s.addText(b, {
      x: x, y: y + 0.80, w: cw5, h: 0.70,
      fontFace: BF, fontSize: 11.5, color: TEXT, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.08,
    });
  });

  s.addNotes("This slide sets up the sequence-position null later: participants clearly noticed the odd round in the moment, which makes the absence of any downstream effect on trait attribution the interesting result.");
}

// ============================================================
// 9. THE CORE EFFECT
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.4  Primary analysis", "Choosing an applicant is enough");
  y = takeaway(s, y, "The single largest effect in the study is not the manipulation at all — it is the act of having chosen.");

  const cw6 = (CW - 3 * 0.28) / 4;
  statCard(s, M + 0 * (cw6 + 0.28), y, cw6, 1.86, "+2.11", "d′, chosen applicant", "SD = 1.01", BLUE);
  statCard(s, M + 1 * (cw6 + 0.28), y, cw6, 1.86, "−1.06", "d′, non-chosen applicant", "SD = 1.27", ORANGE);
  statCard(s, M + 2 * (cw6 + 0.28), y, cw6, 1.86, ".736", "η²p for applicant type", "F(1, 305) = 852.11, p < .001", INK);
  statCard(s, M + 3 * (cw6 + 0.28), y, cw6, 1.86, "0.51", "d′ with no feedback", "n = 64, already well above zero", GREEN);
  y += 2.10;

  card(s, M, y, CW, 1.58, "What this means",
    "Participants drew a sharp line between the applicant they picked and the one they rejected, dz = 1.68, 95% CI [1.51, 1.85]. The no-feedback control shows this needs no partner and no performance information at all: choosing an applicant is by itself sufficient to produce choice-consistent description. Everything the manipulations do, they do on top of this.",
    INK, { size: 13, fill: "FFFFFF", line: RULE });

  s.addNotes("eta-squared partial of .736 for applicant type dwarfs every between-subjects effect in the design. Frame the manipulation effects as modulations of an already-large baseline.");
}

// ============================================================
// 10. NOT DEROGATION — FIGURE 3
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.4  What the effect is not", "The rejected applicant is described less warmly, not badly");

  const fw = 7.55;
  const figH = fw / 1.767;
  const pad = 0.16;
  s.addShape(pres.ShapeType.roundRect, {
    x: M, y: y + 0.06, w: fw + 2 * pad, h: figH + 2 * pad, rectRadius: 0.06,
    fill: { color: "FFFFFF" }, line: { color: RULE, width: 1 },
  });
  s.addImage({ path: fig("figure4_endorsement.png"), x: M + pad, y: y + 0.06 + pad, w: fw, h: figH });
  s.addText("Proportion of “yes” responses by applicant type, trait valence, and verification condition. The dotted line marks chance. Error bars are 95% CIs.", {
    x: M, y: y + 0.06 + figH + 2 * pad + 0.10, w: fw + 2 * pad, h: 0.46,
    fontFace: BF, fontSize: 10.5, color: MUTED, isTextBox: true, margin: 0, valign: "top",
  });

  const rx = M + fw + 2 * pad + 0.40;
  const rw = W - M - rx;

  s.addText("Endorsement rates", {
    x: rx, y: y + 0.06, w: rw, h: 0.30,
    fontFace: BF, fontSize: 14, bold: true, color: INK, isTextBox: true, margin: 0,
  });
  const rates = [
    ["Chosen applicant", ".86 positive  ·  .16 negative", BLUE],
    ["Non-chosen applicant", ".67 positive  ·  .30 negative", ORANGE],
  ];
  let ry = y + 0.44;
  rates.forEach(([h, b, c]) => {
    s.addShape(pres.ShapeType.roundRect, {
      x: rx, y: ry, w: rw, h: 0.86, rectRadius: 0.05,
      fill: { color: TINT }, line: { color: RULE, width: 1 },
    });
    s.addText(h, { x: rx + 0.20, y: ry + 0.12, w: rw - 0.40, h: 0.26, fontFace: BF, fontSize: 12.5, bold: true, color: c, isTextBox: true, margin: 0 });
    s.addText(b, { x: rx + 0.20, y: ry + 0.40, w: rw - 0.40, h: 0.32, fontFace: BF, fontSize: 13, color: TEXT, isTextBox: true, margin: 0 });
    ry += 1.02;
  });

  s.addText("Positive traits were still endorsed for the rejected applicant well above chance. The negative d′ does not mean he was disliked — only that he was described less glowingly than the applicant who was picked.\n\nConsolidation in this paradigm is a gradient of relative favourability, not the manufacture of a villain.", {
    x: rx, y: ry + 0.16, w: rw, h: 2.30,
    fontFace: BF, fontSize: 12.5, color: TEXT, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12,
  });

  s.addNotes("Worth stating explicitly in the write-up, because a negative d-prime reads as derogation if the coding is not explained.");
}

// ============================================================
// 11. VERIFICATION EFFECT — MEASURE MATTERS
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.4 / 2.6  Social verification", "Verification helps — but only modestly");
  y = takeaway(s, y, "Same data, same direction, two different answers — compressing 40 trials into a single d′ score costs enough precision to move the effect across the conventional threshold.", null, 0.78);

  const cw7 = (CW - 0.36) / 2;
  const H = 2.32;

  // Card A
  s.addShape(pres.ShapeType.roundRect, { x: M, y: y, w: cw7, h: H, rectRadius: 0.05, fill: { color: TINT }, line: { color: RULE, width: 1 } });
  s.addText("Compressed into d′", { x: M + 0.26, y: y + 0.18, w: cw7 - 0.52, h: 0.30, fontFace: BF, fontSize: 13.5, bold: true, color: ORANGE, isTextBox: true, margin: 0 });
  s.addText("d = 0.22", { x: M + 0.26, y: y + 0.52, w: cw7 - 0.52, h: 0.62, fontFace: HF, fontSize: 34, bold: true, color: INK, isTextBox: true, margin: 0, valign: "middle" });
  s.addText("M = 0.59 (n = 163) vs M = 0.45 (n = 148)\np = .052 two-tailed  ·  p = .026 one-tailed\nF(1, 305) = 3.57, p = .060, η²p = .012", { x: M + 0.26, y: y + 1.22, w: cw7 - 0.52, h: 0.96, fontFace: BF, fontSize: 12, color: TEXT, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12 });

  // Card B
  const bx = M + cw7 + 0.36;
  s.addShape(pres.ShapeType.roundRect, { x: bx, y: y, w: cw7, h: H, rectRadius: 0.05, fill: { color: "E3EDFA" }, line: { color: BLUE, width: 1 } });
  s.addText("Modelled at trial level", { x: bx + 0.26, y: y + 0.18, w: cw7 - 0.52, h: 0.30, fontFace: BF, fontSize: 13.5, bold: true, color: BLUE, isTextBox: true, margin: 0 });
  s.addText("OR = 1.86", { x: bx + 0.26, y: y + 0.52, w: cw7 - 0.52, h: 0.62, fontFace: HF, fontSize: 34, bold: true, color: INK, isTextBox: true, margin: 0, valign: "middle" });
  s.addText("Logistic GEE on all 40 trials, clustered on participant\nb = 0.62, SE = 0.27, z = 2.30, p = .021\nChoice-consistency gap .190 vs .137, p = .025", { x: bx + 0.26, y: y + 1.22, w: cw7 - 0.52, h: 0.96, fontFace: BF, fontSize: 12, color: TEXT, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12 });

  y += H + 0.30;

  card(s, M, y, CW, 1.56, "How to read this",
    "The odds of a choice-consistent attribution were about 1.9 times higher under verification than without it. The d′ index and the trial-level model describe the same pattern; the trial-level model simply uses the data more efficiently. At d = 0.22 the effect also sits close to the d = 0.28 reported for the corresponding effect in Experiment 2 of Masi et al. (2026) — a near-replication this sample was not quite powered to resolve two-tailed, rather than a failure to find the effect.",
    INK, { size: 12.5, fill: "FFFFFF", line: RULE });

  s.addNotes("Sensitivity: the between-subjects verification contrast had 80% power to detect d >= 0.32 two-tailed. The observed 0.22 is below that, which is why the compressed test is underpowered here.");
}

// ============================================================
// 12. SEQUENCE POSITION NULL — FIGURE 2
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.5  Sequence position", "Where the odd round fell made no difference");

  y = figure(s, fig("figure2_dprime.png"), 2.038, y + 0.02, 2.62,
    "Discriminability for chosen and non-chosen applicants, by verification condition and sequence position. Error bars are 95% CIs.");

  y += 0.36;
  const cw8 = (CW - 0.36) / 2;
  card(s, M, y, cw8, 1.88, "No effect, and no primacy or recency",
    "Main effect F(2, 305) = 0.25, p = .782  ·  interaction with verification F(2, 305) = 0.19, p = .824  ·  three-way F(2, 305) = 0.48, p = .620.\nFirst vs last d = −0.08  ·  first vs middle d = 0.02  ·  middle vs last d = −0.10.",
    ORANGE, { size: 11.5 });
  card(s, M + cw8 + 0.36, y, cw8, 1.88, "Why this null is informative",
    "Participants registered the odd round vividly at the time it occurred — shared reality moved about 25 points and returned. That disruption left no trace on how the applicants were later described. The trait task appears to record the cumulative balance of agreement across the session, not the order in which it arrived.",
    BLUE, { size: 11.5 });

  s.addNotes("One qualification: with trait valence as the within-subjects factor, the valence x sequence interaction reached significance, F(2,305) = 3.30, p = .038 - position shifted which side of the index carried the effect, against a constant total.");
}

// ============================================================
// 13. SOURCE OF VERIFICATION — FIGURE 4
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.7 / 2.8  Source of the feedback", "Impersonal disconfirmation is the strongest mover");

  const fw = 7.05;
  const figH = fw / 1.895;
  const pad = 0.16;
  s.addShape(pres.ShapeType.roundRect, {
    x: M, y: y + 0.04, w: fw + 2 * pad, h: figH + 2 * pad, rectRadius: 0.06,
    fill: { color: "FFFFFF" }, line: { color: RULE, width: 1 },
  });
  s.addImage({ path: fig("figure3_conditions.png"), x: M + pad, y: y + 0.04 + pad, w: fw, h: figH });
  s.addText("All arms restricted to the middle sequence position so they are comparable. Error bars are 95% CIs.", {
    x: M, y: y + 0.04 + figH + 2 * pad + 0.10, w: fw + 2 * pad, h: 0.46,
    fontFace: BF, fontSize: 10.5, color: MUTED, isTextBox: true, margin: 0, valign: "top",
  });

  const rx = M + fw + 2 * pad + 0.42;
  const rw = W - M - rx;
  let ry = y + 0.04;

  card(s, rx, ry, rw, 1.62, "Verification works either way",
    "F(1, 206) = 12.72, p < .001 for verification, with no main effect of source (p = .383) and no interaction (p = .139). The data do not establish that the two sources differ.",
    BLUE, { size: 12 });
  ry += 1.78;

  card(s, rx, ry, rw, 1.72, "Only one arm beat the baseline — downward",
    "Participants told an objective test had favoured the applicant they rejected fell below the no-feedback control, d = −0.52, p = .006. Being contradicted by a person did not.",
    ORANGE, { size: 12 });
  ry += 1.88;

  s.addText("Most of the spread across the nine conditions, F(8, 478) = 2.39, p = .016, comes not from verification building impressions up but from impersonal disconfirmation tearing them down.", {
    x: rx, y: ry, w: rw, h: 1.0,
    fontFace: BF, fontSize: 12.5, italic: true, color: INK, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.12,
  });

  s.addNotes("Caveat for the write-up: the informational arms exist only at the middle position and the interaction is not significant, so the apparent superiority of impersonal feedback is a lead for a dedicated study, not a conclusion.");
}

// ============================================================
// 14. MEDIATION — FIGURE 5
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.10  Mechanism", "Shared reality did not carry the effect");
  y = takeaway(s, y, "Verification produced a strong feeling of alignment and a weak consolidation effect — but not in the same people.");

  const fw = 5.85;
  const figH = fw / 1.541;
  const pad = 0.16;
  s.addShape(pres.ShapeType.roundRect, {
    x: M, y: y, w: fw + 2 * pad, h: figH + 2 * pad, rectRadius: 0.06,
    fill: { color: "FFFFFF" }, line: { color: RULE, width: 1 },
  });
  s.addImage({ path: fig("figure5_scatter.png"), x: M + pad, y: y + pad, w: fw, h: figH });
  s.addText("Social conditions only. The separation along the x-axis is the verification manipulation; there is no matching separation along the y-axis.", {
    x: M, y: y + figH + 2 * pad + 0.08, w: fw + 2 * pad, h: 0.44,
    fontFace: BF, fontSize: 10.5, color: MUTED, isTextBox: true, margin: 0, valign: "top",
  });

  const rx = M + fw + 2 * pad + 0.42;
  const rw = W - M - rx;

  s.addText("Correlations with overall d′ (n = 311)", {
    x: rx, y: y, w: rw, h: 0.30,
    fontFace: BF, fontSize: 13, bold: true, color: INK, isTextBox: true, margin: 0,
  });
  const rows = [[hdrCell("Measure"), hdrCell("r", { align: "right" }), hdrCell("p (Holm)", { align: "right" })]];
  const cors = [
    ["Shared reality (SR-T)", ".069", "1.000"],
    ["Epistemic trust", "−.035", "1.000"],
    ["Relational motivation", "−.062", "1.000"],
    ["Final slider", ".035", "1.000"],
    ["Decision confidence", ".018", "1.000"],
  ];
  cors.forEach((r, i) => {
    const fill = i % 2 ? { color: "FFFFFF" } : { color: TINT };
    rows.push([
      { text: r[0], options: { fill: fill } },
      { text: r[1], options: { fill: fill, align: "right", bold: true, color: INK } },
      { text: r[2], options: { fill: fill, align: "right", color: MUTED } },
    ]);
  });
  tbl(s, rows, rx, y + 0.36, rw, [2.95, 1.05, 1.28], { rowH: 0.30, size: 11.5 });

  card(s, rx, y + 0.36 + 1.80 + 0.22, rw, 2.32, "The mediation test agrees",
    "Verification strongly predicted shared reality (a = 3.172), but shared reality did not predict consolidation with verification in the model (b = −0.032). The bootstrapped indirect effect spanned zero: ab = −0.101, 95% CI [−0.391, 0.163], 5,000 resamples.\n\nThe source paper reported r = .23. This is the sharpest divergence in the dataset.",
    ORANGE, { size: 11.5 });

  s.addNotes("The felt sense of shared reality looks like a parallel consequence of agreement rather than the route through which agreement shapes impressions. Expect this to be the most contested claim in the write-up.");
}

// ============================================================
// 15. LATENCIES + ROBUSTNESS
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "2.9 / 2.11  Latencies and data quality", "What survives the checks — and what to worry about");

  const cw9 = (CW - 0.34) / 2;
  card(s, M, y, cw9, 1.76, "Response latencies",
    "Participants answered faster about the applicant they had chosen, 1730 ms vs 1856 ms, F(1, 305) = 64.72, p < .001, η²p = .175 — replicating the accessibility finding. Verification had no effect on latency (p = .814) and did not interact with applicant type (p = .356).",
    BLUE, { size: 12 });

  card(s, M + cw9 + 0.34, y, cw9, 1.76, "Prior hiring experience",
    "223 participants reported it, a group the source paper screened out. Excluding them leaves the verification effect unchanged, d = 0.24, and entering experience as a covariate does not alter it either, F(1, 304) = 3.57, p = .060.",
    GREEN, { size: 12 });

  y += 1.98;

  card(s, M, y, cw9, 1.90, "Suspicion — the central vulnerability",
    "Only 65 participants (13.3%) believed the partner or the performance test was genuine. Restricting to believers leaves the effect in the same direction and descriptively larger, d = 0.50, and belief did not moderate it (p = .335). The low credibility rate is likely to attenuate every effect reported here.",
    ORANGE, { size: 12 });

  card(s, M + cw9 + 0.34, y, cw9, 1.90, "Differential attrition",
    "Dropout was not uniform, χ²(8) = 16.40, p = .037, and concentrated in the no-verification social arms — 10 of 59, 10 of 64 and 10 of 55, against 2 to 4 in each verification arm. Persistent disagreement drove some participants to abandon the study; the retained no-verification participants are plausibly the more tolerant ones.",
    ORANGE, { size: 12 });

  s.addNotes("The attrition pattern is itself a finding about how aversive disconfirmation is. It also works against the verification effect, since the surviving no-verification group is selected for tolerance.");
}

// ============================================================
// 16. SUMMARY
// ============================================================
{
  const s = lightSlide();
  let y = header(s, "Summary", "Seven things this study shows");

  const cwA = (CW - 0.60) / 2;
  const items = [
    ["The manipulations worked.", "Recall separated the conditions almost perfectly, and verification produced very large effects on shared reality, trust, and relational motivation.", BLUE],
    ["Choosing consolidates, with or without feedback.", "Discriminability was far higher for chosen than rejected applicants in every condition, including the no-feedback control.", BLUE],
    ["The rejected applicant is not derogated.", "Positive traits were still endorsed for him well above chance. This is relative favourability, not devaluation.", BLUE],
    ["Social verification raises consolidation, modestly.", "Marginal on the compressed d′ index (d = 0.22, p = .052) and significant at trial level (OR = 1.86, p = .021).", ORANGE],
    ["Sequence position does not matter.", "No main effect, no interaction, no primacy or recency — even though the slider shows the odd round registered strongly at the time.", ORANGE],
    ["Impersonal disconfirmation is the strongest mover.", "An objective test contradicting one's choice pushed consolidation below baseline (d = −0.52). A person doing so did not.", ORANGE],
    ["Shared reality did not mediate the effect.", "Correlations near zero, indirect effect spanning zero — a clear divergence from the source paper.", GREEN],
  ];
  items.forEach((it, i) => {
    const col = i < 4 ? 0 : 1;
    const row = i < 4 ? i : i - 4;
    const x = M + col * (cwA + 0.60);
    const yy = y + row * 1.20;
    chipRow(s, i + 1, x, yy, cwA, it[0], it[1], it[2]);
  });

  s.addNotes("Findings 1-3 are the solid ground. Findings 4-6 are where the interpretation is contestable. Finding 7 is the theoretical headline and the sharpest departure from the source paper.");
}

// ============================================================
// 17. BEFORE WRITE-UP
// ============================================================
{
  const s = pres.addSlide();
  s.background = { color: INK };
  let y = header(s, "Next", "Five things to settle before writing up", { dark: true });
  y += 0.06;

  const cwB = (CW - 0.50) / 2;
  const pts = [
    ["Address the 13% credibility rate head-on", "Report the believer subsample alongside the full sample, or strengthen the cover story in any follow-up. This is the dataset's central vulnerability."],
    ["Fix the primary test in advance", "The verification effect is marginal two-tailed, significant one-tailed and at trial level. Pre-registering the trial-level model as primary is defensible — it uses the data more efficiently."],
    ["Report the attrition transparently", "The surviving no-verification participants are a selected group, which works against the effect reported here."],
    ["Treat the sequence null as a result", "It is clean, well powered for anything but small effects, and paired with the trajectory data makes a genuine point about how episodic disagreement is integrated. A publishable null, not a failed manipulation."],
    ["Do not over-read the informational arms", "They exist only at the middle position and the interaction is not significant. The apparent superiority of impersonal feedback is a lead for a dedicated study, not a conclusion."],
  ];
  pts.forEach((p, i) => {
    const col = i < 3 ? 0 : 1;
    const row = i < 3 ? i : i - 3;
    const x = M + col * (cwB + 0.50);
    const yy = y + row * 1.62;
    s.addShape(pres.ShapeType.roundRect, {
      x: x, y: yy, w: 0.40, h: 0.40, rectRadius: 0.20,
      fill: { color: BLUE }, line: { color: BLUE, width: 1 },
    });
    s.addText(String(i + 1), {
      x: x, y: yy, w: 0.40, h: 0.40,
      fontFace: BF, fontSize: 13.5, bold: true, color: "FFFFFF",
      align: "center", valign: "middle", isTextBox: true, margin: 0,
    });
    s.addText(p[0], {
      x: x + 0.56, y: yy - 0.02, w: cwB - 0.56, h: 0.30,
      fontFace: BF, fontSize: 14.5, bold: true, color: "FFFFFF", isTextBox: true, margin: 0, valign: "top",
    });
    s.addText(p[1], {
      x: x + 0.56, y: yy + 0.30, w: cwB - 0.56, h: 1.14,
      fontFace: BF, fontSize: 12, color: "B9CCE6", isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.1,
    });
  });

  s.addNotes("Points to weigh before writing this up, from the closing section of the report.");
}

const out = path.join(RES, "SocVer232_Deck.pptx");
pres.writeFile({ fileName: out }).then((f) => console.log("wrote", f));
