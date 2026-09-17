/**
 * Shared APA typography and table/figure helpers for the SocVer232 Word reports.
 *
 * Extracted from build_report.js so that build_report.js and
 * build_reanalysis_report.js render identically rather than drifting apart.
 * `figure` takes an absolute PNG path; every other export is unchanged.
 */
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow,
  TableCell, WidthType, BorderStyle, ImageRun, PageOrientation,
} = require("docx");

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
function figure(absPath, num, caption, widthIn) {
  const data = fs.readFileSync(absPath);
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

/** US Letter, 1" margins, serif default -- the page setup both reports share. */
function buildDocument({ title, description, children }) {
  return new Document({
    creator: "SocVer232 analysis pipeline",
    title,
    description,
    styles: { default: { document: { run: { font: SERIF, size: 22 } } } },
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
}

module.exports = {
  SERIF, CONTENT_W, NONE, RULE,
  body, rich, h1, h2, h3, bullet,
  cellPara, apaTable, tableTitle, tableNote, figure,
  buildDocument, Packer,
};
