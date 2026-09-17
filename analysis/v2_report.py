"""Builds the APA-7 Word report for the corrected SocVer232 / SV2 analysis."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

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
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    pf = st.paragraph_format
    pf.line_spacing = 2.0
    pf.space_after = Pt(0)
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
        p.runs[0].font.name = "Times New Roman"
        p.runs[0].font.size = Pt(12)


def head(doc: Document, text: str, level: int) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level == 1 else 6)
    if level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.bold = True
    r.italic = level >= 3
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)


def para(doc: Document, parts, indent: bool = True, space_after: int = 0):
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
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
    return p


def bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(text, style="List Bullet")
    p.paragraph_format.line_spacing = 2.0
    for r in p.runs:
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)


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
    r.font.name = "Times New Roman"; r.font.size = Pt(12)
    p2 = doc.add_paragraph()
    r2 = p2.add_run(title)
    r2.italic = True
    r2.font.name = "Times New Roman"; r2.font.size = Pt(12)

    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(h)
        run.bold = False
        run.font.name = "Times New Roman"; run.font.size = Pt(10)
        hdr[i].paragraphs[0].paragraph_format.line_spacing = 1.0
        hdr[i].paragraphs[0].paragraph_format.space_after = Pt(2)
        _border(hdr[i], "top"); _border(hdr[i], "bottom")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            run.font.name = "Times New Roman"; run.font.size = Pt(10)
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
        rn.font.name = "Times New Roman"; rn.font.size = Pt(10)
        rn2 = pn.add_run(note)
        rn2.font.name = "Times New Roman"; rn2.font.size = Pt(10)


def figure(doc: Document, number: int, title: str, path: Path, note: str = "",
           width: float = 6.0) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    r = p.add_run(f"Figure {number}")
    r.bold = True
    r.font.name = "Times New Roman"; r.font.size = Pt(12)
    p2 = doc.add_paragraph()
    r2 = p2.add_run(title)
    r2.italic = True
    r2.font.name = "Times New Roman"; r2.font.size = Pt(12)
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.line_spacing = 1.0
    pic.add_run().add_picture(str(path), width=Inches(width))
    if note:
        pn = doc.add_paragraph()
        pn.paragraph_format.line_spacing = 1.0
        rn = pn.add_run("Note. ")
        rn.italic = True
        rn.font.name = "Times New Roman"; rn.font.size = Pt(10)
        rn2 = pn.add_run(note)
        rn2.font.name = "Times New Roman"; rn2.font.size = Pt(10)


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
    r = p.add_run("η"); r.italic = True; r.font.name = "Times New Roman"; r.font.size = Pt(12)
    r2 = p.add_run("2"); r2.font.superscript = True; r2.font.size = Pt(12)
    r3 = p.add_run("p"); r3.font.subscript = True; r3.italic = True; r3.font.size = Pt(12)
    r4 = p.add_run(f" = {nolead(value, 3)}, 90% CI {ci(lo, hi, 3, False)}")
    r4.font.name = "Times New Roman"; r4.font.size = Pt(12)


def stat_para(doc: Document, lead: str, rec: dict, kind: str = "F", tail: str = "",
              one_tailed: bool = False) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Inches(0.5)
    def add(txt, it=False, sup=False, sub=False):
        r = p.add_run(txt)
        r.italic = it; r.font.superscript = sup; r.font.subscript = sub
        r.font.name = "Times New Roman"; r.font.size = Pt(12)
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


def get(records: list[dict], term: str) -> dict:
    for r in records:
        if r["term"] == term:
            return r
    raise KeyError(term)
