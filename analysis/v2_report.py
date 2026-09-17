"""Builds the APA-7 Word report for the corrected SocVer232 / SV2 analysis."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.run import Run

SERIF = "Times New Roman"
BODY_PT = 11      # 22 half-points, as in the established report style
SMALL_PT = 10     # tables and notes
META = RGBColor(0x44, 0x44, 0x44)

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results" / "v2"
FIG = RES / "figures"
R = json.load(open(RES / "analyses.json"))
P = pd.read_csv(ROOT / "data" / "processed" / "v2_participants.csv")

SEQ_LABEL = {"first": "First", "middle": "Middle", "last": "Last"}


# --------------------------------------------------------------------- number formatting
def f2(x, d=2):
    return f"{float(x):.{d}f}"


def nolead(x, d=2):
    s = f"{float(x):.{d}f}"
    return s.replace("0.", ".", 1) if s.startswith("0.") else s.replace("-0.", "-.", 1)


def pv(p):
    return "< .001" if float(p) < 0.001 else "= " + nolead(p, 3)


def ci(lo, hi, d=2, lead=True):
    g = f2 if lead else nolead
    return f"[{g(lo, d)}, {g(hi, d)}]"


# ------------------------------------------------------------------------- docx helpers
def style_doc(doc: Document) -> None:
    st = doc.styles["Normal"]
    st.font.name = SERIF
    st.font.size = Pt(BODY_PT)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), SERIF)
    pf = st.paragraph_format
    pf.line_spacing = 1.15
    pf.space_after = Pt(7)
    pf.space_before = Pt(0)
    for s in doc.sections:
        s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Inches(1)


def page_numbers(doc: Document) -> None:
    for section in doc.sections:
        p = section.header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = p.add_run()
        for instr in ("begin", "text", "separate", "end"):
            el = OxmlElement("w:fldChar") if instr != "text" else OxmlElement("w:instrText")
            if instr == "text":
                el.set(qn("xml:space"), "preserve")
                el.text = " PAGE "
            else:
                el.set(qn("w:fldCharType"), instr)
            run._r.append(el)
        p.runs[0].font.name = SERIF
        p.runs[0].font.size = Pt(12)


def head(doc: Document, text: str, level: int) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt({1: 16, 2: 13, 3: 10}[level])
    p.paragraph_format.space_after = Pt({1: 8, 2: 6, 3: 5}[level])
    r = p.add_run(text)
    r.bold = True
    r.italic = level >= 3
    r.font.name = SERIF
    r.font.size = Pt({1: 14, 2: 12, 3: 11}[level])


def para(doc: Document, parts, indent: bool = False, space_after: int = 7):
    """parts: a string, or a list of (text, style) where style in {'', 'i', 'b'}."""
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Inches(0.5)
    p.paragraph_format.space_after = Pt(space_after)
    if isinstance(parts, str):
        parts = [(parts, "")]
    for text, sty in parts:
        r = p.add_run(text)
        r.italic = "i" in sty
        r.bold = "b" in sty
        r.font.name = SERIF
        r.font.size = Pt(BODY_PT)
    return p


def bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text, style="List Bullet")
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(5)
    for r in p.runs:
        r.font.name = SERIF
        r.font.size = Pt(BODY_PT)


def _border(cell, edge: str, sz: int = 6) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:color"), "000000")
    borders.append(el)


def apa_table(doc: Document, number: int, title: str, header: list[str],
              rows: list[list[str]], note: str = "", widths=None,
              italic_header_rows: list[int] | None = None) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run(f"Table {number}")
    r.bold = True
    r.font.name = SERIF; r.font.size = Pt(BODY_PT)
    p2 = doc.add_paragraph()
    r2 = p2.add_run(title)
    r2.italic = True
    r2.font.name = SERIF; r2.font.size = Pt(BODY_PT)

    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(h)
        run.bold = False
        run.font.name = SERIF; run.font.size = Pt(SMALL_PT)
        hdr[i].paragraphs[0].paragraph_format.line_spacing = 1.0
        hdr[i].paragraphs[0].paragraph_format.space_after = Pt(2)
        _border(hdr[i], "top"); _border(hdr[i], "bottom")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            run.font.name = SERIF; run.font.size = Pt(SMALL_PT)
            cells[i].paragraphs[0].paragraph_format.line_spacing = 1.0
            cells[i].paragraphs[0].paragraph_format.space_after = Pt(2)
    for c in t.rows[-1].cells:
        _border(c, "bottom")
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    if note:
        pn = doc.add_paragraph()
        pn.paragraph_format.space_before = Pt(4)
        pn.paragraph_format.line_spacing = 1.0
        rn = pn.add_run("Note. ")
        rn.italic = True
        rn.font.name = SERIF; rn.font.size = Pt(SMALL_PT)
        rn2 = pn.add_run(note)
        rn2.font.name = SERIF; rn2.font.size = Pt(SMALL_PT)


def figure(doc: Document, number: int, title: str, path: Path, note: str = "",
           width: float = 6.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run(f"Figure {number}")
    r.bold = True
    r.font.name = SERIF; r.font.size = Pt(BODY_PT)
    p2 = doc.add_paragraph()
    r2 = p2.add_run(title)
    r2.italic = True
    r2.font.name = SERIF; r2.font.size = Pt(BODY_PT)
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.line_spacing = 1.0
    pic.add_run().add_picture(str(path), width=Inches(width))
    if note:
        pn = doc.add_paragraph()
        pn.paragraph_format.line_spacing = 1.0
        rn = pn.add_run("Note. ")
        rn.italic = True
        rn.font.name = SERIF; rn.font.size = Pt(SMALL_PT)
        rn2 = pn.add_run(note)
        rn2.font.name = SERIF; rn2.font.size = Pt(SMALL_PT)


# ------------------------------------------------------------------ inline stat writers
def t_stat(d: dict, one_tailed: bool = False) -> list[tuple[str, str]]:
    plabel = "p" if not one_tailed else "p"
    return [("t", "i"), (f"({f2(d['df'], 2)}) = {f2(d['t'])}, ", ""), (plabel, "i"),
            (f" {pv(d['p_one'] if one_tailed else d['p'])}, ", ""), ("d", "i"),
            (f" = {f2(d['d'])}, 95% CI {ci(d['d_low'], d['d_high'])}", "")]


def f_stat(rec: dict) -> list[tuple[str, str]]:
    return [("F", "i"), (f"({rec['df1']}, {rec['df2']}) = {f2(rec['F'])}, ", ""), ("p", "i"),
            (f" {pv(rec['p'])}, ", ""), ("η", "i"), ("2p", ""),
            (f" = {nolead(rec['eta2p'], 3)}, 90% CI {ci(rec['ci_low'], rec['ci_high'], 3, False)}", "")]


def eta_run(p, value, lo, hi):
    r = p.add_run("η"); r.italic = True; r.font.name = SERIF; r.font.size = Pt(12)
    r2 = p.add_run("2"); r2.font.superscript = True; r2.font.size = Pt(12)
    r3 = p.add_run("p"); r3.font.subscript = True; r3.italic = True; r3.font.size = Pt(12)
    r4 = p.add_run(f" = {nolead(value, 3)}, 90% CI {ci(lo, hi, 3, False)}")
    r4.font.name = SERIF; r4.font.size = Pt(12)


def stat_para(doc: Document, lead: str, rec: dict, kind: str = "F", tail: str = "",
              one_tailed: bool = False) -> None:
    p = doc.add_paragraph()

    def add(txt, it=False, sup=False, sub=False):
        r = p.add_run(txt)
        r.italic = it; r.font.superscript = sup; r.font.subscript = sub
        r.font.name = SERIF; r.font.size = Pt(BODY_PT)
    add(lead)
    if kind == "F":
        add("F", True); add(f"({rec['df1']}, {rec['df2']}) = {f2(rec['F'])}, ")
        add("p", True); add(f" {pv(rec['p'])}, ")
        add("η", True); add("2", sup=True); add("p", sub=True)
        add(f" = {nolead(rec['eta2p'], 3)}, 90% CI {ci(rec['ci_low'], rec['ci_high'], 3, False)}")
    elif kind == "t":
        add("t", True); add(f"({f2(rec['df'], 2)}) = {f2(rec['t'])}, ")
        add("p", True)
        add(f" {pv(rec['p_one'] if one_tailed else rec['p'])}, ")
        add("d", True); add(f" = {f2(rec['d'])}, 95% CI {ci(rec['d_low'], rec['d_high'])}")
    elif kind == "dz":
        add("t", True); add(f"({rec['df']}) = {f2(rec['t'])}, ")
        add("p", True); add(f" {pv(rec['p'])}, ")
        add("d", True); add("z", sub=True)
        add(f" = {f2(rec['dz'])}, 95% CI {ci(rec['dz_low'], rec['dz_high'])}")
    add(tail)


def rich(doc: Document, parts, indent: bool = False):
    """One paragraph mixing prose and inline statistics.

    parts: list of str (plain prose), ("i", text) for italics, or
    ("F"|"t"|"t1"|"dz", record) for a formatted test statistic.
    """
    p = doc.add_paragraph()

    def add(txt, it=False, sup=False, sub=False):
        r = p.add_run(txt)
        r.italic = it; r.font.superscript = sup; r.font.subscript = sub
        r.font.name = SERIF; r.font.size = Pt(BODY_PT)

    for item in parts:
        if isinstance(item, str):
            add(item); continue
        kind, rec = item
        if kind == "i":
            add(rec, it=True)
        elif kind == "F":
            add("F", True); add(f"({rec['df1']}, {rec['df2']}) = {f2(rec['F'])}, ")
            add("p", True); add(f" {pv(rec['p'])}, ")
            add("\u03b7", True); add("2", sup=True); add("p", sub=True)
            add(f" = {nolead(rec['eta2p'], 3)}, 90% CI {ci(rec['ci_low'], rec['ci_high'], 3, False)}")
        elif kind in ("t", "t1"):
            add("t", True); add(f"({f2(rec['df'], 2)}) = {f2(rec['t'])}, ")
            add("p", True); add(f" {pv(rec['p_one'] if kind == 't1' else rec['p'])}, ")
            add("d", True); add(f" = {f2(rec['d'])}, 95% CI {ci(rec['d_low'], rec['d_high'])}")
        elif kind == "dz":
            add("t", True); add(f"({rec['df']}) = {f2(rec['t'])}, ")
            add("p", True); add(f" {pv(rec['p'])}, ")
            add("d", True); add("z", sub=True)
            add(f" = {f2(rec['dz'])}, 95% CI {ci(rec['dz_low'], rec['dz_high'])}")
    return p


# ------------------------------------------------- APA italics for statistical symbols
SYMBOL = re.compile(r"(?<![A-Za-z\u2032])(SD|SE|OR|Mdn|M|N|n|p|t|F|r|d|z|b|df)(?=\s*[=<>\u2264\u2265])")
HEADER_SYMBOLS = {"M", "SD", "SE", "OR", "n", "N", "p", "t", "F", "r", "b", "z", "d", "df", "Mdn"}
HEADER_TOKEN = re.compile(r"(?<![A-Za-z])(SD|SE|OR|Mdn|M|N|n|p|t|F|r|d|z|b|df)(?![A-Za-z])")


def _italicise_paragraph(p, pattern=None) -> None:
    pattern = pattern or SYMBOL
    for run in list(p.runs):
        if run.italic or not run.text:
            continue
        parts, last = [], 0
        for m in pattern.finditer(run.text):
            parts.append((run.text[last:m.start()], False))
            parts.append((m.group(0), True))
            last = m.end()
        if not parts:
            continue
        parts.append((run.text[last:], False))
        run.text = parts[0][0]
        anchor = run
        for text, ital in parts[1:]:
            if not text:
                continue
            new = copy.deepcopy(run._r)
            anchor._r.addnext(new)
            nr = Run(new, p)
            nr.text = text
            nr.italic = ital
            nr.font.name = SERIF
            nr.font.size = run.font.size
            anchor = nr


def italicise_symbols(doc: Document) -> None:
    """APA 7 sets statistical symbols in italics. Applied as a final pass so that the
    prose above can be written as plain f-strings."""
    for p in doc.paragraphs:
        _italicise_paragraph(p)
    for t in doc.tables:
        for row_i, row in enumerate(t.rows):
            for cell in row.cells:
                for p in cell.paragraphs:
                    if row_i == 0:
                        txt = p.text.strip()
                        base = txt.split(" ")[0].rstrip("\u2032")
                        if txt in HEADER_SYMBOLS or base in HEADER_SYMBOLS:
                            sym = txt if txt in HEADER_SYMBOLS else base
                            rest = txt[len(sym):]
                            for run in p.runs:
                                run.text = ""
                            r0 = p.runs[-1]
                            r0.text = sym
                            r0.italic = True
                            r0.font.name = SERIF
                            r0.font.size = Pt(SMALL_PT)
                            if rest:
                                r1 = p.add_run(rest)
                                r1.font.name = SERIF
                                r1.font.size = Pt(SMALL_PT)
                            continue
                        if p.text.strip() == "\u03b72p":
                            for run in p.runs:
                                run.text = ""
                            r0 = p.runs[-1]
                            r0.text = "\u03b7"; r0.italic = True
                            r0.font.name = SERIF; r0.font.size = Pt(SMALL_PT)
                            r1 = p.add_run("2"); r1.font.superscript = True; r1.font.size = Pt(SMALL_PT)
                            r2 = p.add_run("p"); r2.font.subscript = True; r2.italic = True
                            r2.font.size = Pt(SMALL_PT)
                            continue
                        _italicise_paragraph(p, HEADER_TOKEN)
                        continue
                    _italicise_paragraph(p)


def get(records: list[dict], term: str) -> dict:
    for r in records:
        if r["term"] == term:
            return r
    raise KeyError(term)


# ============================================================================== content
def build() -> Path:
    doc = Document()
    style_doc(doc)
    page_numbers(doc)

    d = R["demographics"]
    soc_yes = 162; soc_no = 145

    # ------------------------------------------------------------------ header block
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("Social Verification, Sequence Position, and Impression Consolidation")
    r.bold = True; r.font.name = SERIF; r.font.size = Pt(17)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("Data Report and Results (Study SV2)")
    r.italic = True; r.font.name = SERIF; r.font.size = Pt(13)
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run(f"N = {R['n_total']} after exclusions  \u00b7  Analyses prepared 17 September 2026")
    r.font.name = SERIF; r.font.size = Pt(BODY_PT); r.font.color.rgb = META

    # ---------------------------------------------------------------- framing paragraphs
    para(doc, "This report presents the analysis of an online experiment in which "
              "participants made a series of hiring decisions and received feedback about "
              "a partner's decisions. The experiment asks whether having one's choices "
              "verified by another party consolidates the impressions formed of the "
              "people who were chosen and rejected, whether the timing of a departure "
              "from the prevailing feedback pattern matters, and whether the effect "
              "depends on the feedback coming from a person rather than from an "
              "impersonal source. Impression consolidation is indexed with "
              "signal-detection discriminability in a speeded trait-attribution task, "
              "following the choice-consistency coding of Masi et al. (2026).")
    para(doc, "Two features of the analysis should be stated at the outset. First, the "
              "dependent variable is computed only from the four hiring rounds whose "
              "feedback was consistent with the participant's assigned condition; the "
              "single round that departed from that pattern is excluded, because the "
              "applicants seen in it were not subject to the manipulation under test. "
              "Second, the sample is restricted to participants who reported English as "
              "their first language. Prior recruitment experience was not an exclusion "
              "criterion; it is retained and examined as a moderator.")

    # ====================================================================== 1. METHOD
    head(doc, "1. Data report", 1)
    head(doc, "1.1 Design", 2)
    para(doc, "Participants completed a five-round hiring task with a putative partner, "
              "“Alex”. In each round they chose between two applicants and then saw "
              "feedback. The study crossed two manipulations and added two comparison arms.")
    bullet(doc, "Social verification (yes vs. no). Under verification the partner chose the "
                "same applicant as the participant in four of the five rounds; under no "
                "verification the partner agreed in only one round.")
    bullet(doc, "Sequence position (first, middle, last). The single round that departed from "
                "the prevailing pattern — the disagreeing round under verification, the "
                "agreeing round under no verification — was placed at round 1, 3, or 5.")
    bullet(doc, "Informational verification (yes vs. no). Two further conditions replaced the "
                "partner's choice with the outcome of an impersonal “performance test”, run "
                "only at the middle position, to ask whether the effect requires a social source.")
    bullet(doc, "No-feedback control. A ninth condition ran the same hiring task with no "
                "partner feedback and no performance feedback of any kind.")
    para(doc, "The primary test is therefore a 2 (social verification) × 3 (sequence position) "
              "between-subjects factorial, with the two informational arms and the no-feedback "
              "control entering as comparison arms. Applicant type (chosen vs. non-chosen) is a "
              "within-subjects factor on the dependent variable. Cell sizes appear in Table 2. "
              "They are unequal because assignment was randomised at entry and attrition "
              "differed across conditions, so all factorial models use Type III sums of squares.")

    rows = []
    for c in R["cells"]:
        src = {"social": "Social", "informational": "Informational", "none": "No feedback"}[c["ver_source"]]
        ver = {"yes": "Verification", "no": "No verification", "control": "—"}[c["verification"]]
        seq = SEQ_LABEL.get(c["sequence"], "—")
        rows.append([src, ver, seq, c["n"]])
    apa_table(doc, 2, "Cell sizes in the final sample",
              ["Feedback source", "Verification", "Inconsistent round", "n"], rows,
              note=f"Social conditions n = {soc_yes + soc_no}; informational conditions n = 111; "
                   f"no-feedback control n = 64.",
              widths=[1.7, 1.7, 1.8, 0.8])

    head(doc, "1.2 Participants and exclusions", 2)
    exc = R["exclusions"]
    para(doc, f"The export contained {int(exc[0]['n_remaining'])} responses. Exclusions were "
              f"applied in the order shown in Table 1, leaving a final sample of "
              f"N = {R['n_total']}. Participants averaged {f2(d['age_m'], 1)} years of age "
              f"(SD = {f2(d['age_sd'], 1)}, range {int(d['age_min'])}–{int(d['age_max'])}); "
              f"{d['gender'].get('Female', 0)} identified as female, "
              f"{d['gender'].get('Male', 0)} as male, and "
              f"{d['gender'].get('Non-binary / third gender', 0) + d['gender'].get('Prefer not to say', 0)} "
              f"as non-binary or preferred not to say. "
              f"{d['hiring_experience_n']} participants reported prior recruitment or hiring "
              f"experience. The median completion time was {f2(d['duration_median'], 1)} minutes "
              f"(IQR {f2(d['duration_iqr'][0], 1)}–{f2(d['duration_iqr'][1], 1)}).")

    apa_table(doc, 1, "Exclusion cascade",
              ["Step", "n remaining", "n removed"],
              [[e["step"], int(e["n_remaining"]),
                "—" if pd.isna(e["n_removed"]) else int(e["n_removed"])] for e in exc],
              note="Attention check 2 required selecting “Strongly agree” and attention check 3 "
                   "required selecting “Disagree”. Suspicion about the partner was not used as an "
                   "exclusion criterion; it is examined as a robustness check. Prior recruitment "
                   "experience was likewise not an exclusion criterion.",
              widths=[3.6, 1.4, 1.2])

    head(doc, "1.3 Measures", 2)
    head(doc, "Trait attribution task", 3)
    para(doc, "After the hiring rounds participants completed 40 trials in which a single "
              "trait word appeared beneath one applicant's photograph and they answered "
              "“yes” or “no” as to whether the trait described that applicant. Trials were "
              "fully crossed within each hiring round: each of the ten applicants seen in "
              "the task contributed four trials, one for each combination of trait valence "
              "(positive, negative) and trait pair. Traits were drawn from ten "
              "positive–negative pairs of recruitment-relevant attributes (e.g., "
              "competent–incompetent, reliable–unreliable). Response latency was recorded on "
              "every trial.")
    head(doc, "Self-report measures", 3)
    sc = {s["scale"]: s for s in R["scales"]}
    para(doc, f"Shared reality with the partner was measured with the five-item SR-T scale "
              f"(α = {nolead(sc['srt']['alpha'], 2)}, ω = {nolead(sc['srt']['omega'], 2)}), "
              f"epistemic trust with three items "
              f"(α = {nolead(sc['trust']['alpha'], 2)}, ω = {nolead(sc['trust']['omega'], 2)}), "
              f"and relational motivation with three items "
              f"(α = {nolead(sc['relmot']['alpha'], 2)}, ω = {nolead(sc['relmot']['omega'], 2)}), "
              f"all on 1–7 agreement scales. A single-item shared-reality slider (0–100) was "
              f"administered before the first round and again after rounds 1, 3, and 5, "
              f"yielding a within-task trajectory, plus once more at the end of the session. "
              f"Decision confidence was recorded on a 0–100 slider. A manipulation check asked "
              f"participants how many rounds the partner (or the performance test) had agreed "
              f"with them.")
    para(doc, "The repeated shared-reality slider was administered only in the social and "
              "control conditions; the informational conditions received a structurally "
              "matched filler item, because there is no partner with whom to share a reality. "
              "Comparisons involving shared reality are therefore restricted to the social "
              "and control arms.")

    head(doc, "1.4 Construction of the dependent variable", 2)
    para(doc, "Impression consolidation was indexed with signal-detection discriminability "
              "(d′), following the choice-consistency coding used by Masi et al. (2026). The "
              "index was computed from the trial-level attribution record rather than from "
              "summary counters, so that individual trials could be selected.")
    para(doc, "Only the four hiring rounds whose feedback matched the assigned condition "
              "contribute to the index. The remaining round — the disagreeing round under "
              "verification, the agreeing round under no verification — delivered feedback of "
              "the opposite sign to the manipulation, so the two applicants seen in it were "
              "not subject to the treatment whose effect is being estimated. Retaining their "
              "eight attribution trials would mix treated and untreated observations within "
              "each participant's score. The restriction leaves 32 of the 40 trials, eight in "
              "each applicant-type × valence cell. The eight excluded trials are scored on the "
              "same definitions and analysed in their own right in Section 2.7. The no-feedback "
              "control has no inconsistent "
              "round; for contrasts involving the control, a trial-count-matched score that "
              "drops round 3 for every arm is used instead, so that cell size is not "
              "confounded with condition.", )
    para(doc, "Discriminability was computed separately for each applicant type:", indent=False)
    for line in ["d′chosen = z(“yes” to a positive trait about the chosen applicant) "
                 "− z(“yes” to a negative trait about the chosen applicant)",
                 "d′non-chosen = z(“yes” to a negative trait about the non-chosen applicant) "
                 "− z(“yes” to a positive trait about the non-chosen applicant)"]:
        pp = doc.add_paragraph(); pp.paragraph_format.left_indent = Inches(0.5)
        rr = pp.add_run(line); rr.font.name = SERIF; rr.font.size = Pt(11)
    para(doc, "Higher values indicate more choice-consistent attribution. Hit and false-alarm "
              "rates were corrected with the Hautus (1995) log-linear rule before the z "
              "transform, because with eight trials per cell rates of 0 and 1 are frequent and "
              "their z scores are undefined. An overall consolidation index was formed by "
              "averaging the two applicant-specific scores. A second partition, in which the "
              "chosen applicant is the target and the non-chosen applicant the distractor "
              "within each trait valence, yields the same overall index and differs only in "
              "how it is decomposed.")

    head(doc, "1.5 Analytic approach", 2)
    para(doc, "The primary model is a mixed-design analysis of variance with social "
              "verification and sequence position as between-subjects factors and applicant "
              "type as a two-level within-subjects factor. Because the within-subjects factor "
              "has exactly two levels, the design was fitted as an exact decomposition: a Type "
              "III analysis of the participant mean of the two levels supplies the "
              "between-subjects effects, and a Type III analysis of their difference supplies "
              "the within-subjects effects, with the intercept of that second model testing "
              "the within-subjects main effect. Sphericity is not at issue with two levels.")
    ass = R["robustness"]["assumptions"]
    para(doc, f"Effect sizes are partial eta-squared with noncentral-F 90% confidence intervals "
              f"and Cohen's d with noncentral-t 95% confidence intervals. Welch's correction is "
              f"used for all two-group comparisons. Trial-level analyses use logistic "
              f"generalised estimating equations with an exchangeable working correlation "
              f"clustered on participant. Latency analyses trim outliers within participant by "
              f"the interquartile-range rule before averaging "
              f"({f2(R['latency_trim_pct'], 1)}% of trials removed). Tests of the directional "
              f"verification hypothesis are reported two-tailed. Assumption checks for the "
              f"primary model: Shapiro–Wilk W = {nolead(ass['shapiro_w'], 3)}, "
              f"p {pv(ass['shapiro_p'])}; Levene's W = {f2(ass['levene_w'])}, "
              f"p = {nolead(ass['levene_p'], 3)}; skew = {f2(ass['skew'])}, "
              f"kurtosis = {f2(ass['kurtosis'])}. The residual distribution is mildly "
              f"right-skewed but variances are homogeneous, and F tests of this design are "
              f"robust to departures of this magnitude at these cell sizes.")
    para(doc, f"Sensitivity: with the realised cell sizes "
              f"(n = {R['robustness']['sensitivity_n'][0]} vs. "
              f"{R['robustness']['sensitivity_n'][1]}), the between-subjects verification "
              f"contrast had 80% power to detect d ≥ {f2(R['robustness']['sensitivity_d80'])} "
              f"(two-tailed, α = .05). Effects materially smaller than this were not detectable "
              f"with confidence in this sample.")

    # ===================================================================== 2. RESULTS
    head(doc, "2. Results", 1)

    # ------------------------------------------------- 2.1 participant background
    head(doc, "2.1 What can be established about participants' background", 2)
    o = R["origin"]
    para(doc, f"The export carries no country field, and Prolific's demographic file was not "
              f"merged into it, so nationality cannot be read off directly. The only "
              f"participant-generated text is a self-chosen nickname, a one-line greeting to "
              f"the partner, and two open suspicion probes. Three indirect indicators were "
              f"extracted from these, each applied conservatively so that a participant is "
              f"classified only when the evidence is diagnostic (Table 3).")
    para(doc, f"Orthographic register was the most promising cue in principle and the least "
              f"informative in practice. Only {o['register'].get('British', 0)} participants "
              f"wrote a British-only spelling and {o['register'].get('American', 0)} an "
              f"American-only spelling; the remaining "
              f"{o['register']['no diagnostic token']} produced no token that differs between "
              f"the two standards, because the free-text answers are short. Nickname "
              f"morphology was more productive: {len(o['uk_examples'])} nicknames carry "
              f"British hypocoristic morphology or a British kinship term (e.g., Lozza, Caz, "
              f"Macca, Stevo, Jacko, Pugmum, Nan), against {len(o['us_examples'])} that "
              f"reference specifically North American popular culture. A further "
              f"{sum(o['provenance'].values())} nicknames are given names whose form points to "
              f"a non-Anglophone naming tradition (South Asian, Iberian, West African, "
              f"Turkish or Arabic, Germanic or Nordic, Francophone, Slavic, Greek).")
    para(doc, f"Taken together the three indicators classify "
              f"{o['n_diagnostic']} of {R['n_total']} participants "
              f"({f2(100 * o['n_diagnostic'] / R['n_total'], 1)}%). Among those, "
              f"British and Irish markers outnumber North American ones by "
              f"{o['indicator'].get('British/Irish', 0)} to "
              f"{o['indicator'].get('North American', 0)}, which is consistent with a sample "
              f"drawn predominantly from the United Kingdom, but the figure rests on 31 "
              f"observations and cannot carry weight on its own. The indicator was unrelated "
              f"to experimental condition, χ2({o['by_condition_chi2']['df']}) = "
              f"{f2(o['by_condition_chi2']['chi2'])}, p = "
              f"{nolead(o['by_condition_chi2']['p'], 3)}, as randomisation requires.")
    para(doc, "Two further routes were considered and rejected. Submission time of day can in "
              "principle separate longitudes, but the entire sample was collected inside a "
              "single 58-minute window, so it carries no information here. Non-ASCII "
              "characters and diacritics, which sometimes betray a keyboard locale, did not "
              "occur. The definitive route is not textual at all: the Prolific participant "
              "identifiers are present in the export, and merging them against the study's "
              "Prolific demographic download would supply country of residence and nationality "
              "for every participant directly. That merge is recommended before any claim "
              "about national composition is made.")

    rows = [["Nickname carries British hypocoristic or kinship morphology", len(o["uk_examples"]),
             "Lozza, Caz, Macca, Stevo, Jacko, Pugmum, Nan"],
            ["Nickname references North American popular culture", len(o["us_examples"]),
             "RickyBobby, DateMike, Tater, ZZ Top, RainbowBrite"],
            ["Nickname of non-Anglophone provenance", sum(o["provenance"].values()),
             "South Asian 4, Iberian 4, West African 3, other 8"],
            ["British-only spelling in free text", o["register"].get("British", 0),
             ", ".join(o["british_tokens"][:5])],
            ["American-only spelling in free text", o["register"].get("American", 0),
             ", ".join(o["american_tokens"][:5])],
            ["No diagnostic marker of any kind", R["n_total"] - o["n_diagnostic"], "—"]]
    apa_table(doc, 3, "Indirect indicators of participants' linguistic background",
              ["Indicator", "n", "Examples"], rows,
              note="Indicators are not mutually exclusive; the final row counts participants "
                   "carrying none of them. Nickname form: personal name or hypocoristic "
                   f"{o['form'].get('personal name / hypocoristic', 0)}, initials "
                   f"{o['form'].get('initials', 0)}, common noun or persona "
                   f"{o['form'].get('common noun / persona', 0)}, alphanumeric handle "
                   f"{o['form'].get('alphanumeric handle', 0)}, placeholder "
                   f"{o['form'].get('non-name placeholder', 0)}.",
              widths=[3.0, 0.6, 2.6])

    # ------------------------------------------------------- 2.2 manipulation checks
    head(doc, "2.2 Manipulation checks", 2)
    m = R["manipulation"]["social"]; mi = R["manipulation"]["informational"]
    stat_para(doc, "Participants accurately recalled how often their partner had agreed with "
                   f"them. In the social conditions, those who received verification reported a "
                   f"mean of {f2(m['m1'])} agreeing rounds out of five, against {f2(m['m2'])} "
                   f"for those who did not, ", m, "t", tail=".")
    stat_para(doc, f"The informational conditions showed the same pattern for the performance "
                   f"test, {f2(mi['m1'])} versus {f2(mi['m2'])} rounds, ", mi, "t",
              tail=". Both manipulations were delivered as intended.")

    # -------------------------------------------------------------- 2.3 self-report
    head(doc, "2.3 Shared reality and related constructs", 2)
    para(doc, "Social verification produced very large effects on every relational measure "
              "(Table 4). Participants whose partner agreed with them reported far greater "
              "shared reality, greater epistemic trust in the partner's judgement, and greater "
              "motivation to work with the partner again. Verification also raised confidence "
              "in their own hiring decisions, though by a much smaller margin.")
    rows = []
    for key, label in [("srt", "Shared reality (SR-T, 1–7)"), ("trust", "Epistemic trust (1–7)"),
                       ("relmot", "Relational motivation (1–7)"),
                       ("slider_final", "Final shared-reality slider (0–100)"),
                       ("confidence", "Decision confidence (0–100)")]:
        s = R["selfreport"][key]
        rows.append([label, f"{f2(s['m1'])} ({f2(s['sd1'])})", f"{f2(s['m2'])} ({f2(s['sd2'])})",
                     f2(s["t"]), pv(s["p"]).replace("= ", ""),
                     f"{f2(s['d'])} {ci(s['d_low'], s['d_high'])}"])
    apa_table(doc, 4, "Self-report measures as a function of social verification",
              ["Measure", "Verification M (SD)", "No verification M (SD)", "t", "p", "d [95% CI]"],
              rows, note=f"Social conditions only (n = {soc_yes + soc_no}). Welch's t.",
              widths=[1.9, 1.2, 1.2, 0.55, 0.6, 1.2])

    sa = R["selfreport_anova"]
    p_srt = get(sa["srt"], "verification × sequence")
    p_tr = get(sa["trust"], "verification × sequence")
    p_rm = get(sa["relmot"], "verification × sequence")
    rich(doc, ["Sequence position qualified two of these effects. The verification × sequence "
               "interaction was significant for shared reality, ", ("F", p_srt),
               ", and for epistemic trust, ", ("F", p_tr), ", but not for relational motivation, ",
               ("F", p_rm), ". Both interactions are modest in size and reflect the trajectory "
               "described next: where the odd round fell determines how much of the session "
               "participants spent in agreement or disagreement before reporting."])

    # --------------------------------------------------------------- 2.4 trajectory
    head(doc, "2.4 The shared-reality trajectory across rounds", 2)
    oy = R["trajectory"]["odd_round"]["yes"]; on = R["trajectory"]["odd_round"]["no"]
    cs = R["trajectory"]["control_stability"]
    para(doc, "The repeated slider makes the manipulation visible as it unfolds (Figure 1). "
              "Shared reality tracked the feedback of the round that had just been seen, moving "
              "sharply in the direction of that round's content and then returning toward the "
              "prevailing pattern.")
    rich(doc, [f"Averaged within participant, the reading taken immediately after the odd round "
               f"differed markedly from readings taken after the other rounds. Under "
               f"verification, shared reality fell from {f2(oy['m2'], 1)} after agreeing rounds "
               f"to {f2(oy['m1'], 1)} after the single disagreeing round, ", ("dz", oy),
               f". Under no verification the mirror image held: shared reality rose from "
               f"{f2(on['m2'], 1)} to {f2(on['m1'], 1)} after the single agreeing round, ",
               ("dz", on), "."])
    rich(doc, [f"The no-feedback control provides the counterfactual. Without any feedback, "
               f"shared reality did not move across the session ({f2(cs['m2'], 1)} before the "
               f"first round versus {f2(cs['m1'], 1)} after the fifth), ", ("dz", cs),
               ". The divergence in the other conditions is therefore attributable to the "
               "feedback rather than to the passage of the task."])
    figure(doc, 1, "Shared reality across the five hiring rounds, by verification condition "
                   "and position of the inconsistent round",
           FIG / "figure1_trajectory.png", width=6.5,
           note="Shaded bands mark the round whose feedback departed from the prevailing "
                "pattern. Error bars are 95% confidence intervals. The no-feedback control is "
                "repeated in each panel as a common reference. Pre = before round 1; R1, R3, "
                "R5 = immediately after those rounds.")

    # ------------------------------------------------------ 2.5 primary consolidation
    head(doc, "2.5 Primary analysis: impression consolidation", 2)
    para(doc, "Descriptive statistics for the trait-attribution task appear in Table 5 and the "
              "primary model in Table 6.")
    dsc = {(r["verification"], r["sequence"]): r for r in R["primary_desc"]}
    dch = {(r["verification"], r["sequence"]): r for r in R["primary_desc_chosen"]}
    dnc = {(r["verification"], r["sequence"]): r for r in R["primary_desc_notchosen"]}
    rows = []
    for ver, vlab in [("yes", "Verification"), ("no", "No verification")]:
        for seq in ["first", "middle", "last"]:
            k = (ver, seq)
            rows.append([vlab, SEQ_LABEL[seq], int(dsc[k]["count"]),
                         f"{f2(dch[k]['mean'])} ({f2(dch[k]['std'])})",
                         f"{f2(dnc[k]['mean'])} ({f2(dnc[k]['std'])})",
                         f"{f2(dsc[k]['mean'])} ({f2(dsc[k]['std'])})"])
    apa_table(doc, 5, "Discriminability (d′) in the trait attribution task, by condition",
              ["Verification", "Inconsistent round", "n", "Chosen M (SD)",
               "Non-chosen M (SD)", "Overall M (SD)"], rows,
              note="Higher values indicate more choice-consistent trait attribution. The overall "
                   "index is the mean of the chosen and non-chosen scores. Social conditions only; "
                   "four consistent rounds.",
              widths=[1.2, 1.3, 0.5, 1.15, 1.15, 1.15])

    rows = []
    label_map = {"verification": "Social verification", "sequence": "Sequence position",
                 "verification × sequence": "Verification × Sequence",
                 "within": "Applicant (within)",
                 "within × verification": "Applicant × Verification",
                 "within × sequence": "Applicant × Sequence",
                 "within × verification × sequence": "Applicant × Verification × Sequence"}
    for rec in R["primary_anova"]:
        rows.append([label_map.get(rec["term"], rec["term"]), f"{rec['df1']}, {rec['df2']}",
                     f2(rec["F"]), pv(rec["p"]).replace("= ", ""), nolead(rec["eta2p"], 3),
                     ci(rec["ci_low"], rec["ci_high"], 3, False)])
    apa_table(doc, 6, "Mixed analysis of variance on discriminability",
              ["Effect", "df", "F", "p", "η2p", "90% CI"], rows,
              note="Applicant type (chosen vs. non-chosen) is the within-subjects factor. Social "
                   "conditions only. Type III sums of squares.",
              widths=[2.4, 0.85, 0.6, 0.65, 0.6, 1.1])

    head(doc, "The consolidation effect itself", 3)
    wa = R["within_applicant"]; e = R["endorsement"]
    wrec = get(R["primary_anova"], "within")
    rich(doc, [f"Participants drew a sharp distinction between the applicant they had chosen "
               f"and the one they had rejected. Discriminability was strongly positive for the "
               f"chosen applicant (M = {f2(wa['m1'])}, SD = {f2(wa['sd1'])}) and negative for "
               f"the non-chosen applicant (M = {f2(wa['m2'])}, SD = {f2(wa['sd2'])}), ",
               ("F", wrec), "; the same contrast within participants gave ", ("dz", wa), "."])
    para(doc, f"The negative value for the rejected applicant deserves comment, because it "
              f"shows what the effect is and is not. Under verification, participants endorsed "
              f"positive traits about the applicant they rejected at a rate of "
              f"{nolead(e['yes_notchosen_pos']['m'])} and negative traits at only "
              f"{nolead(e['yes_notchosen_neg']['m'])} (Figure 3). The rejected applicant was not "
              f"derogated; he was simply described less glowingly than the chosen applicant, who "
              f"drew positive endorsements at {nolead(e['yes_chosen_pos']['m'])} and negative "
              f"endorsements at {nolead(e['yes_chosen_neg']['m'])}. Consolidation in this "
              f"paradigm is a gradient of relative favourability, not the manufacture of a villain.")

    head(doc, "Effect of social verification", 3)
    vo = R["verification_overall"]; vrec = get(R["primary_anova"], "verification")
    rich(doc, ["Social verification increased consolidation, ", ("F", vrec),
               f". On the overall index, verified participants scored M = {f2(vo['m1'])} "
               f"(SD = {f2(vo['sd1'])}, n = {vo['n1']}) against M = {f2(vo['m2'])} "
               f"(SD = {f2(vo['sd2'])}, n = {vo['n2']}), ", ("t", vo),
               ". The magnitude of this effect is squarely in the small-to-medium range "
               "reported for this paradigm."])
    vch = R["verification_chosen"]; vnc = R["verification_notchosen"]
    inter = get(R["primary_anova"], "within × verification")
    rich(doc, ["Neither applicant-specific score reached significance on its own (chosen, ",
               ("t", vch), "; non-chosen, ", ("t", vnc), "), which is expected given that each "
               "carries half the relevant information. The applicant × verification interaction "
               "was null, ", ("F", inter), ": verification shifted the chosen and rejected "
               "applicants together rather than pulling them apart."])
    figure(doc, 2, "Discriminability for chosen and non-chosen applicants, by verification "
                   "condition and sequence position",
           FIG / "figure2_dprime.png", width=5.9,
           note="Error bars are 95% confidence intervals. Positive values indicate "
                "choice-consistent attribution; the negative values for the non-chosen "
                "applicant indicate that positive traits were still endorsed more often than "
                "negative ones for the rejected candidate.")
    figure(doc, 3, "Proportion of “yes” responses by applicant type, trait valence, and "
                   "verification condition",
           FIG / "figure3_endorsement.png", width=4.4,
           note="Error bars are 95% confidence intervals. The dotted line marks chance "
                "endorsement. Social conditions only. Positive traits were endorsed for the "
                "non-chosen applicant well above 50%, indicating relative rather than absolute "
                "devaluation.")

    # ------------------------------------------------------------ 2.6 sequence position
    head(doc, "2.6 Sequence position", 2)
    srec = get(R["primary_anova"], "sequence")
    irec = get(R["primary_anova"], "verification × sequence")
    trec = get(R["primary_anova"], "within × verification × sequence")
    rich(doc, ["Where the inconsistent round fell made no difference to consolidation. The main "
               "effect of sequence position was null, ", ("F", srec), ", as was its interaction "
               "with verification, ", ("F", irec), ", and the three-way interaction with "
               "applicant type, ", ("F", trec), "."])
    para(doc, "This null is informative rather than merely absent. The trajectory data establish "
              "that participants registered the odd round vividly at the moment it occurred — "
              "shared reality moved by roughly 25 points and returned. That momentary disruption "
              "left no trace on how applicants were subsequently described. What the trait "
              "attribution task appears to record is the cumulative balance of agreement across "
              "the session, not the order in which it arrived.")
    para(doc, "One qualification belongs here. This null concerns the index built from the four "
              "consistent rounds, in which each participant contributes applicants drawn from "
              "several serial positions, so position is averaged over. When the analysis is "
              "narrowed to the single round whose position was actually manipulated, a "
              "serial-position effect does appear; Section 2.7 reports it.")

    # ------------------------------------------- 2.7 the inconsistent round on its own
    head(doc, "2.7 The inconsistent round", 2)
    ic = R["inconsistent"]
    para(doc, "The round whose feedback departed from the prevailing pattern is excluded from "
              "the index above, but it is informative in its own right. Its two applicants were "
              "seen under feedback of the opposite sign to the condition the participant was "
              "assigned to, so it provides a within-study comparison in which the hiring choice "
              "is held constant and the feedback is reversed. Eight attribution trials per "
              "participant bear on it, two in each applicant-type × valence cell; the "
              "discriminability index is correspondingly coarse, so it is read alongside the "
              "proportion-based choice-consistency gap and the trial-level model.")

    head(doc, "Consolidation occurs in that round too", 3)
    rich(doc, [f"Participants distinguished the applicant they chose in that round from the one "
               f"they rejected just as they did elsewhere: d′ was "
               f"{f2(ic['within_applicant']['m1'])} for the chosen applicant and "
               f"{f2(ic['within_applicant']['m2'])} for the non-chosen applicant, ",
               ("dz", ic["within_applicant"]), ". The choice-consistency gap was ",
               ("i", "M"), f" = {nolead(ic['gap_vs_zero']['m'], 3)} "
               f"(SD = {nolead(ic['gap_vs_zero']['sd'], 3)}), reliably above zero, ",
               ("dz", ic["gap_vs_zero"]), ". Choosing an applicant consolidates the impression "
               "of that applicant whatever the partner then says."])
    rich(doc, [f"Latencies behaved the same way: responses about the applicant chosen in that "
               f"round were faster ({f2(ic['latency']['m1'], 0)} ms) than responses about the "
               f"one rejected in it ({f2(ic['latency']['m2'], 0)} ms), ", ("dz", ic["latency"]),
               "."])

    head(doc, "The verification manipulation does not reach it", 3)
    rich(doc, ["What the round does not show is any effect of the assigned condition. "
               "Discriminability for its applicants was ",
               ("i", "M"), f" = {f2(ic['verification_dprime']['m1'])} under verification against ",
               ("i", "M"), f" = {f2(ic['verification_dprime']['m2'])} under no verification, ",
               ("t", ic["verification_dprime"]), ", and the factorial model returns the same "
               "null, ", ("F", get(ic["anova"], "verification")),
               ". This is what the exclusion of these trials from the main index assumes, and it "
               "is worth stating as a result rather than only as an assumption: the applicants "
               "whom the manipulation did not touch show no trace of it."])

    head(doc, "Serial position", 3)
    sq = {r["sequence"]: r for r in ic["desc_seq_pooled"]}
    sc = ic["seq_contrasts"]
    rich(doc, ["Because the inconsistent round sat at position 1, 3, or 5 by random assignment, "
               "and because its feedback was of the same kind wherever it sat, its applicants "
               "supply a clean serial-position comparison. Position mattered, ",
               ("F", get(ic["anova"], "sequence")),
               f". Consolidation was weakest for the applicants seen in round 1 "
               f"(M = {f2(sq['first']['mean'])}, SD = {f2(sq['first']['std'])}, "
               f"n = {int(sq['first']['count'])}), strongest for those seen in round 3 "
               f"(M = {f2(sq['middle']['mean'])}, SD = {f2(sq['middle']['std'])}, "
               f"n = {int(sq['middle']['count'])}), and intermediate in round 5 "
               f"(M = {f2(sq['last']['mean'])}, SD = {f2(sq['last']['std'])}, "
               f"n = {int(sq['last']['count'])})."])
    rich(doc, ["The reliable contrast is round 3 against round 1, ", ("t", sc["middle_vs_first"]),
               "; round 5 against round 1 fell short, ", ("t", sc["last_vs_first"]),
               ", and round 3 against round 5 was null, ", ("t", sc["middle_vs_last"]),
               ". The condition × position interaction was not significant, ",
               ("F", get(ic["anova"], "verification × sequence")),
               ". The pattern is a primacy disadvantage rather than a recency advantage: "
               "applicants met in the very first round, before any pattern of feedback had been "
               "established and with the longest interval before the attribution task, were "
               "described least consistently with the choice made about them."])

    head(doc, "Round-level feedback versus condition", 3)
    rt_i = ic["roundtype_simple"]
    brf = ic["by_round_feedback"]
    para(doc, "Comparing the inconsistent round with the four consistent rounds within the same "
              "participant puts two accounts against each other. On a global account, what "
              "matters is the overall balance of agreement across the session, so consolidation "
              "should follow the assigned condition and be the same for both kinds of round. On "
              "a local account, what matters is the feedback attached to each round, so the two "
              "kinds of round should differ in opposite directions in the two conditions — "
              "because under verification the consistent rounds are the agreeing ones, whereas "
              "under no verification it is the inconsistent round that carries the agreement.")
    rich(doc, ["The data lean towards the local account without establishing it. The "
               "descriptive crossover is present (Figure 4c): under verification the gap was ",
               ("i", "M"), f" = {nolead(rt_i['yes']['m1'], 3)} on the consistent rounds against ",
               ("i", "M"), f" = {nolead(rt_i['yes']['m2'], 3)} on the inconsistent one, ",
               ("dz", rt_i["yes"]), ", while under no verification it ran the other way, ",
               ("i", "M"), f" = {nolead(rt_i['no']['m1'], 3)} against ", ("i", "M"),
               f" = {nolead(rt_i['no']['m2'], 3)}, ", ("dz", rt_i["no"]),
               ". Re-expressed by the feedback the round itself carried, rounds on which the "
               "participant was agreed with produced a gap of ", ("i", "M"),
               f" = {nolead(brf['agree_m'], 3)} and rounds on which they were contradicted ",
               ("i", "M"), f" = {nolead(brf['disagree_m'], 3)}."])
    rich(doc, ["The interaction that would license the local reading did not reach significance, ",
               ("F", get(ic["roundtype_anova_gap"], "within × verification")),
               ", and neither did the round-type main effect, ",
               ("F", get(ic["roundtype_anova_gap"], "within")),
               ". A trial-level model carrying both predictors is equally equivocal: the "
               "three-way term for the assigned condition gave ",
               ("i", "OR"),
               f" = {f2([g for g in ic['gee_roundfeedback'] if g['term'] == 'chosen_c:valence_c:ver_c'][0]['or_'])}, ",
               ("i", "p"),
               f" = {nolead([g for g in ic['gee_roundfeedback'] if g['term'] == 'chosen_c:valence_c:ver_c'][0]['p'], 3)}, "
               f"and the term for the feedback of the round itself ", ("i", "OR"),
               f" = {f2([g for g in ic['gee_roundfeedback'] if g['term'] == 'chosen_c:valence_c:agree_c'][0]['or_'])}, ",
               ("i", "p"),
               f" = {nolead([g for g in ic['gee_roundfeedback'] if g['term'] == 'chosen_c:valence_c:agree_c'][0]['p'], 3)}. "
               f"The two predictors are partly confounded by construction — four of five rounds "
               f"always match the condition — so this design cannot separate them cleanly. "
               f"Doing so would require varying the number of deviating rounds."])

    rich(doc, ["Within the inconsistent round taken alone, the trial-level model confirms strong "
               "choice-consistency, ", ("i", "OR"),
               f" = {f2([g for g in ic['gee'] if g['term'] == 'chosen_c:valence_c'][0]['or_'])}, ",
               ("i", "p"), " < .001, and no moderation by condition, ", ("i", "OR"),
               f" = {f2([g for g in ic['gee'] if g['term'] == 'chosen_c:valence_c:ver_c'][0]['or_'])}, ",
               ("i", "p"),
               f" = {nolead([g for g in ic['gee'] if g['term'] == 'chosen_c:valence_c:ver_c'][0]['p'], 3)} "
               f"({ic['n_trials_inc']:,} trials)."])

    rows = []
    for ver, vlab in [("yes", "Verification"), ("no", "No verification")]:
        dd = [r for r in ic["desc"] if r["verification"] == ver][0]
        gg = [r for r in ic["desc_gap"] if r["verification"] == ver][0]
        rows.append([vlab, int(dd["count"]), f"{f2(dd['mean'])} ({f2(dd['std'])})",
                     f"{nolead(gg['mean'], 3)} ({nolead(gg['std'], 3)})"])
    for seq, slab in [("first", "Round 1"), ("middle", "Round 3"), ("last", "Round 5")]:
        dd = sq[seq]
        rows.append([f"Serial position: {slab}", int(dd["count"]),
                     f"{f2(dd['mean'])} ({f2(dd['std'])})", "—"])
    apa_table(doc, 7, "The inconsistent round: discriminability and choice-consistency gap",
              ["Grouping", "n", "d′ M (SD)", "Gap M (SD)"], rows,
              note="Social conditions only; scored from the eight attribution trials belonging to "
                   "the inconsistent round. The upper block splits by assigned condition, the "
                   "lower block by the serial position that round occupied. The gap is the "
                   "endorsement rate for choice-consistent traits minus the rate for "
                   "choice-inconsistent traits.",
              widths=[2.2, 0.6, 1.5, 1.5])

    figure(doc, 4, "The inconsistent round analysed separately",
           FIG / "figure4_inconsistent.png", width=6.5,
           note="(a) Discriminability for the applicants seen in the inconsistent round, by "
                "assigned condition. (b) The same index by the serial position that round "
                "occupied. (c) The choice-consistency gap on the four consistent rounds and on "
                "the inconsistent round, by condition. Error bars are 95% confidence intervals. "
                "Social conditions only.")

    # ------------------------------------------------------------ 2.8 trial-level model
    head(doc, "2.8 Trial-level analysis", 2)
    para(doc, "Collapsing 32 trials into two discriminability scores discards information. A "
              "logistic model fitted to the trials themselves, clustered on participant, "
              "recovers the effect more precisely (Table 8).")
    gee = {g["term"]: g for g in R["gee"]}
    labels = {"Intercept": "Intercept", "chosen_c": "Applicant (chosen)",
              "valence_c": "Trait valence (positive)", "ver_c": "Verification",
              "chosen_c:valence_c": "Applicant × Valence",
              "chosen_c:ver_c": "Applicant × Verification",
              "valence_c:ver_c": "Valence × Verification",
              "chosen_c:valence_c:ver_c": "Applicant × Valence × Verification"}
    rows = [[labels[t], f2(g["b"]), f2(g["se"]), f2(g["z"]), pv(g["p"]).replace("= ", ""),
             f2(g["or_"]), ci(g["ci_low"], g["ci_high"])]
            for t, g in gee.items()]
    apa_table(doc, 8, "Logistic generalised estimating equation on trial-level “yes” responses",
              ["Effect", "b", "SE", "z", "p", "OR", "95% CI"], rows,
              note="Exchangeable working correlation clustered on participant; 9,824 trials from "
                   "307 participants in the social conditions, four consistent rounds. Predictors "
                   "are centred contrast codes (±0.5). The Applicant × Valence interaction is the "
                   "choice-consistency effect; its moderation by verification is the effect of "
                   "interest.",
              widths=[2.0, 0.65, 0.6, 0.6, 0.65, 0.6, 1.1])
    three = gee["chosen_c:valence_c:ver_c"]; two = gee["chosen_c:valence_c"]
    para(doc, [("The choice-consistency effect — the applicant × valence interaction — was "
                "large, ", ""), ("b", "i"), (f" = {f2(two['b'])}, ", ""), ("SE", "i"),
               (f" = {f2(two['se'])}, ", ""), ("z", "i"), (f" = {f2(two['z'])}, ", ""),
               ("p", "i"), (f" {pv(two['p'])}, ", ""), ("OR", "i"),
               (f" = {f2(two['or_'])}. Critically, it was moderated by verification, ", ""),
               ("b", "i"), (f" = {f2(three['b'])}, ", ""), ("SE", "i"),
               (f" = {f2(three['se'])}, ", ""), ("z", "i"), (f" = {f2(three['z'])}, ", ""),
               ("p", "i"), (f" {pv(three['p'])}, ", ""), ("OR", "i"),
               (f" = {f2(three['or_'])}, 95% CI {ci(three['ci_low'], three['ci_high'])}: the odds "
                f"of a choice-consistent attribution were about "
                f"{f2(three['or_'], 1)} times higher under verification than without it.", "")])

    # ------------------------------------------------------------------ 2.9 latencies
    head(doc, "2.9 Response latencies", 2)
    la = R["latency_applicant"]; lc = R["latency_consistency"]
    lw = get(R["latency_anova"], "within"); lv = get(R["latency_anova"], "verification")
    lvi = get(R["latency_anova"], "within × verification")
    rich(doc, [f"After trimming {f2(R['latency_trim_pct'], 1)}% of trials as within-participant "
               f"outliers, participants responded faster about the applicant they had chosen "
               f"(M = {f2(la['m1'], 0)} ms) than about the one they had rejected "
               f"(M = {f2(la['m2'], 0)} ms), ", ("F", lw), "; within participants, ", ("dz", la),
               ". Information about the chosen candidate is more readily available."])
    rich(doc, ["Verification had no main effect on latency, ", ("F", lv), ", and its interaction "
               "with applicant type was at most marginal, ", ("F", lvi),
               f". Choice-consistent and choice-inconsistent attributions were made equally "
               f"quickly, M = {f2(lc['m1'], 0)} ms versus {f2(lc['m2'], 0)} ms, ", ("dz", lc),
               ". Whatever verification does to the content of impressions, it does not "
               "measurably change how quickly they are retrieved in this task."])

    # -------------------------------------------------- 2.10 social vs informational
    head(doc, "2.10 Social versus informational verification", 2)
    sa_v = get(R["source_anova"], "verification")
    sa_s = get(R["source_anova"], "ver_source")
    sa_i = get(R["source_anova"], "verification × ver_source")
    ss = R["source_simple"]
    para(doc, "The informational arms ask whether the source of agreement matters. Restricting "
              "all four arms to the middle position, so that the comparison is like for like, "
              "verification raised consolidation regardless of where it came from.")
    rich(doc, ["The main effect of verification was clear, ", ("F", sa_v), ", with no main "
               "effect of source, ", ("F", sa_s), ", and an interaction that did not reach the "
               "conventional threshold, ", ("F", sa_i), "."])
    rich(doc, ["The simple effects nevertheless run in an unexpected direction: verification from "
               "the impersonal performance test produced a clear effect, ",
               ("t", ss["informational"]), ", whereas verification from the human partner did not "
               "reach significance in this subset, ", ("t", ss["social"]),
               ". An objective-seeming confirmation was at least as effective as a person's "
               "agreement, and descriptively more so. Because the informational arms exist only "
               "at the middle position and the interaction is not significant, this is a lead for "
               "a dedicated study rather than a conclusion."])

    # ------------------------------------------------------------- 2.11 control arm
    head(doc, "2.11 The no-feedback control", 2)
    ct = R["control"]
    rich(doc, [f"The control condition establishes that consolidation does not require feedback "
               f"at all: with no partner and no performance information, discriminability was "
               f"M = {f2(ct['m'])} (SD = {f2(ct['sd'])}, n = {ct['n']}), reliably above zero, ",
               ("dz", ct["vs_zero"]), ". Choosing an applicant is by itself sufficient to produce "
               "choice-consistent description."])
    cc = ct["contrasts"]
    rich(doc, ["Against that baseline, neither social arm differed reliably (verification, ",
               ("t", cc["social_yes"]), "; no verification, ", ("t", cc["social_no"]),
               "), and informational verification did not differ either, ",
               ("t", cc["informational_yes"]), "."])
    rich(doc, ["The exception is informational disconfirmation: participants told that the "
               "performance test had favoured the applicant they rejected fell below the "
               "no-feedback baseline, ", ("t", cc["informational_no"]),
               ". The omnibus test across all nine conditions was significant, ",
               ("F", ct["omnibus"]), "."])
    para(doc, "Read together, these contrasts locate much of the spread across conditions not in "
              "verification building impressions up but in impersonal disconfirmation tearing "
              "them down. Being contradicted by an ostensibly objective test undermined "
              "consolidation relative to receiving no information at all, whereas being "
              "contradicted by a person did not.")
    figure(doc, 5, "Overall consolidation by feedback source, with the no-feedback control",
           FIG / "figure5_source.png", width=5.1,
           note="Social and informational arms are restricted to the middle sequence position "
                "and all arms are scored on a trial-count-matched basis, so that they are "
                "comparable. The dotted line marks the control mean. Error bars are 95% "
                "confidence intervals.")

    # ---------------------------------------------- 2.12 association with shared reality
    head(doc, "2.12 Is consolidation driven by felt shared reality?", 2)
    para(doc, "The theoretical account behind this paradigm holds that verification consolidates "
              "impressions because it creates a sense of shared reality with the partner. This "
              "sample does not support that mechanism (Table 9).")
    name = {"dprime_overall": "Overall d′", "dprime_chosen": "d′ chosen",
            "dprime_notchosen": "d′ non-chosen", "srt": "Shared reality (SR-T)",
            "trust": "Epistemic trust", "relmot": "Relational motivation",
            "srt_slider_final": "Final slider", "confidence": "Decision confidence"}
    rows = [[f"{name[c['x']]} – {name[c['y']]}",
             f"{nolead(c['r'], 3)} {ci(c['ci_low'], c['ci_high'], 3, False)}", c["n"],
             nolead(c["p"], 3), nolead(c["p_holm"], 3)] for c in R["correlations"]]
    apa_table(doc, 9, "Correlations between consolidation and the relational measures",
              ["Variables", "r [95% CI]", "n", "p", "p (Holm)"], rows,
              note="Social conditions only. Holm correction applied across the seven tests shown.",
              widths=[2.3, 1.8, 0.5, 0.7, 0.9])
    med = R["mediation"]
    cs_srt = [c for c in R["correlations"] if c["x"] == "dprime_overall" and c["y"] == "srt"][0]
    para(doc, [("Every correlation between consolidation and the relational measures is small, "
                "and none survives correction. The largest, between overall consolidation and "
                "shared reality, is ", ""), ("r", "i"),
               (f" = {nolead(cs_srt['r'], 3)}, 95% CI "
                f"{ci(cs_srt['ci_low'], cs_srt['ci_high'], 3, False)}, ", ""), ("p", "i"),
               (f" = {nolead(cs_srt['p'], 3)}. A formal mediation test tells the same story: "
                f"verification strongly predicted shared reality (a = {f2(med['a'], 3)}), but "
                f"shared reality did not predict consolidation once verification was in the "
                f"model (b = {f2(med['b'], 3)}), and the bootstrapped indirect effect spanned "
                f"zero (ab = {f2(med['indirect'], 3)}, 95% CI "
                f"{ci(med['ci_low'], med['ci_high'], 3)}, {med['n_boot']:,} resamples).", "")])
    w = R["correlations_srt_within"]
    para(doc, [("The two manipulated outcomes move together at the level of condition means "
                "while being uncorrelated across individuals. Within the verification arm the "
                "association was ", ""), ("r", "i"),
               (f" = {nolead(w['yes']['r'], 3)}, ", ""), ("p", "i"),
               (f" = {nolead(w['yes']['p'], 3)}; within the no-verification arm it was, if "
                f"anything, negative, ", ""), ("r", "i"),
               (f" = {nolead(w['no']['r'], 3)}, ", ""), ("p", "i"),
               (f" = {nolead(w['no']['p'], 3)}. Verification produces both a strong feeling of "
                f"alignment and a modest consolidation effect, but the participants who felt "
                f"most aligned were not the ones whose impressions consolidated most. On this "
                f"evidence the felt sense of shared reality is a parallel consequence of "
                f"agreement rather than the route through which agreement shapes impressions.", "")])
    figure(doc, 6, "Overall consolidation as a function of self-reported shared reality",
           FIG / "figure6_scatter.png", width=4.3,
           note="Social conditions only. Points are jittered horizontally to reduce "
                "overplotting. The regression line is fitted across the full social sample; the "
                "clear separation along the x-axis reflects the verification manipulation, which "
                "is not accompanied by separation along the y-axis.")

    # ---------------------------------------------------------------- 2.13 robustness
    head(doc, "2.13 Robustness and data-quality checks", 2)
    rb = R["robustness"]
    head(doc, "Suspicion about the partner", 3)
    rich(doc, [f"Only {rb['believers']['n']} participants in the social arms "
               f"({f2(rb['believers']['pct'], 1)}%) said they believed the partner was genuine. "
               f"Following the source paradigm, suspicion was not an exclusion criterion. "
               f"Restricting the analysis to believers leaves the verification effect in the same "
               f"direction and descriptively larger, ", ("t", rb["believers"]["test"]),
               "; the subsample is small, so this is not a powerful test. Belief did not moderate "
               "the effect, ", ("F", get(rb["belief_moderation"], "verification × bel")),
               ". The low credibility rate is nonetheless the most serious limitation of the "
               "dataset and is likely to attenuate every effect reported here."])

    head(doc, "Prior recruitment experience", 3)
    ed = {int(r["hiring_experience"]): r for r in rb["experience_desc"]}
    rich(doc, [f"A substantial minority ({d['hiring_experience_n']} participants) reported hiring "
               f"experience. Consolidation did not differ between those with and without it "
               f"(M = {f2(ed[1]['mean'])} vs. {f2(ed[0]['mean'])}), ",
               ("F", get(rb["experience_moderation"], "exp")), ", and experience did not moderate "
               "the verification effect, ",
               ("F", get(rb["experience_moderation"], "verification × exp")),
               ". Excluding these participants altogether leaves the effect in place, ",
               ("t", rb["experience_excluded"]),
               ". Retaining them is therefore not consequential for any conclusion drawn here."])

    head(doc, "Covariate adjustment and differential attrition", 3)
    rich(doc, ["The verification effect survives adjustment for age, gender, prior hiring "
               "experience and device type, ", ("F", rb["covariate_adjusted"]), "."])
    att = rb["attrition"]
    nover = sum(r["False"] for r in att["table"] if r["condition"] in ("4", "5", "6"))
    nver = sum(r["False"] for r in att["table"] if r["condition"] in ("1", "2", "3"))
    para(doc, [("Dropout did not differ reliably across the nine conditions, χ", ""),
               ("2", ""), (f"({att['df']}) = {f2(att['chi2'])}, ", ""), ("p", "i"),
               (f" = {nolead(att['p'], 3)}, but it was numerically concentrated in the "
                f"no-verification social arms ({nover} incomplete responses across those three "
                f"cells, against {nver} across the three verification cells). Persistent "
                f"disagreement from a partner may have driven some participants to abandon the "
                f"study, which would leave the retained no-verification participants a somewhat "
                f"more tolerant group — a selection that would, if anything, work against the "
                f"verification effect reported above.", "")])

    # ===================================================================== 3. SUMMARY
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    head(doc, "3. Summary of findings", 1)
    for b in [
        "The manipulations worked. Recall of partner agreement separated the conditions almost "
        "perfectly, and social verification produced very large effects on shared reality, "
        "epistemic trust, and relational motivation.",
        "Choosing an applicant consolidates the impression, with or without feedback. "
        "Discriminability was far higher for chosen than rejected applicants in every condition, "
        "including the no-feedback control, and chosen applicants were also described faster.",
        "The rejected applicant is not derogated. Positive traits were still endorsed for him "
        "well above chance. Consolidation here is relative favourability, not devaluation.",
        f"Social verification raises consolidation. The effect is significant on the "
        f"consolidation index, F(1, 301) = {f2(get(R['primary_anova'], 'verification')['F'])}, "
        f"p = {nolead(get(R['primary_anova'], 'verification')['p'], 3)}, d = "
        f"{f2(R['verification_overall']['d'])}, and at trial level, OR = "
        f"{f2(R['gee'][-1]['or_'])}, p = {nolead(R['gee'][-1]['p'], 3)}. Its magnitude matches "
        f"the small-to-medium effects reported for this paradigm.",
        f"The inconsistent round confirms the boundary of the effect. Its applicants were "
        f"consolidated just as strongly on the choice itself (gap "
        f"M = {nolead(R['inconsistent']['gap_vs_zero']['m'], 3)}, "
        f"p < .001), but the assigned condition left no mark on them, "
        f"d = {f2(R['inconsistent']['verification_dprime']['d'])}, "
        f"p = {nolead(R['inconsistent']['verification_dprime']['p'], 3)}. The manipulation "
        f"reaches the rounds it was delivered on, and only those.",
        f"Serial position matters within that round. Applicants met in round 1 were consolidated "
        f"least (d′ = {f2([r for r in R['inconsistent']['desc_seq_pooled'] if r['sequence'] == 'first'][0]['mean'])}) "
        f"and those met in round 3 most "
        f"(d′ = {f2([r for r in R['inconsistent']['desc_seq_pooled'] if r['sequence'] == 'middle'][0]['mean'])}), "
        f"F(2, 301) = {f2(get(R['inconsistent']['anova'], 'sequence')['F'])}, "
        f"p = {nolead(get(R['inconsistent']['anova'], 'sequence')['p'], 3)} — a primacy "
        f"disadvantage that the pooled index cannot show.",
        "Sequence position does not matter. No main effect, no interaction — even though the "
        "repeated slider shows that participants registered the odd round strongly at the time. "
        "The task appears to integrate the balance of agreement, not its order.",
        "Impersonal disconfirmation is the strongest mover. Being told an objective test "
        "contradicted one's choice pushed consolidation below the no-feedback baseline "
        f"(d = {f2(R['control']['contrasts']['informational_no']['d'])}). Being contradicted by "
        "a person did not.",
        "Shared reality did not mediate the effect. Correlations between consolidation and every "
        "relational measure were near zero and the indirect effect spanned zero.",
    ]:
        bullet(doc, b)

    head(doc, "3.1 Points to weigh before writing this up", 2)
    for b in [
        f"Only {f2(rb['believers']['pct'], 1)}% of participants in the social arms believed the "
        f"partner was real. This is the dataset's central vulnerability and should be addressed "
        f"directly, whether by reporting the believer subsample alongside the full sample or by "
        f"strengthening the cover story in any follow-up.",
        "National composition cannot be established from the data as exported. Merging the "
        "Prolific identifiers against the study's Prolific demographic download would settle it "
        "in one step; the textual indicators reported here classify only about one participant "
        "in ten and should not be relied on.",
        "The sequence null is clean and well-powered for anything but small effects, and paired "
        "with the trajectory data it makes a genuine point about how episodic disagreement is "
        "integrated. It is a publishable null rather than a failed manipulation.",
        "Whether consolidation follows the feedback of each individual round or the balance "
        "across the session cannot be settled here: the two predictors are confounded by design, "
        "because four of the five rounds always match the condition. A follow-up varying the "
        "number of deviating rounds would separate them.",
        "The informational-versus-social comparison was not designed as a full factorial — the "
        "informational arms exist only at the middle position — so the apparent superiority of "
        "impersonal feedback is a lead for a dedicated study, not a conclusion.",
        "Differential attrition means the surviving no-verification participants are a selected "
        "group. Worth reporting transparently.",
    ]:
        bullet(doc, b)

    # =================================================================== 4. REFERENCES
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    head(doc, "References", 1)
    refs = [
        "Hautus, M. J. (1995). Corrections for extreme proportions and their biasing effects on "
        "estimated values of d′. Behavior Research Methods, Instruments, & Computers, 27(1), "
        "46–51. https://doi.org/10.3758/BF03203619",
        "Hardin, C. D., & Higgins, E. T. (1996). Shared reality: How social verification makes "
        "the subjective objective. In R. M. Sorrentino & E. T. Higgins (Eds.), Handbook of "
        "motivation and cognition: The interpersonal context (Vol. 3, pp. 28–84). Guilford Press.",
        "Macmillan, N. A., & Creelman, C. D. (2005). Detection theory: A user's guide (2nd ed.). "
        "Lawrence Erlbaum Associates.",
        "Masi, M., Lamers, G., & Echterhoff, G. (2026). “If you agree with me, it must be true”: "
        "Social verification creates shared reality and consolidates impressions. Journal of "
        "Experimental Social Psychology, 124, 104887. https://doi.org/10.1016/j.jesp.2026.104887",
        "Rossignac-Milon, M., Bolger, N., Zee, K. S., Boothby, E. J., & Higgins, E. T. (2024). "
        "Merged minds: Generalized shared reality in dyadic relationships. Journal of Personality "
        "and Social Psychology, 120(4), 882–911.",
    ]
    for r_ in refs:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Inches(-0.5)
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.space_after = Pt(6)
        run = p.add_run(r_)
        run.font.name = SERIF; run.font.size = Pt(12)

    italicise_symbols(doc)

    out = RES / "SV2_Corrected_Analysis_Report.docx"
    doc.save(out)
    return out


if __name__ == "__main__":
    print("wrote", build())
