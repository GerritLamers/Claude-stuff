"""
Indirect profiling of participants' national/linguistic background.

The export carries no country field: Prolific's demographic file was not merged, and the
only participant-generated text is a self-chosen nickname, a one-line greeting to the
partner, and two open suspicion probes. This module extracts what those afford, using
three independent, fully transparent indicators, and quantifies how far they actually get.

    1. Orthographic register. British-only vs American-only spellings in the free text
       (realise/realize, behaviour/behavior, ...). Orthography is the single most
       diagnostic cue available for UK vs US, but it needs the participant to have
       written a word that differs between the two standards.
    2. Nickname morphology. British hypocoristics are morphologically distinctive:
       the -zza pattern (Lozza, Shazza), clipped -z forms (Caz, Baz, Gaz), and clipped
       surname + -o/-a (Stevo, Jacko, Macca) are productive in British English and
       effectively absent from American practice; kinship terms also differ across
       varieties (mum/nan vs mom/grandma). Matching is against a closed, curated list
       rather than a loose suffix pattern, because a bare "-o" rule also catches
       ordinary words (potato, hippo) and non-British names (Pedro).
    3. Name provenance. Given names and hypocoristics whose form points to a
       non-Anglophone naming tradition (Iberian, South Asian, West African, Turkish,
       Slavic, Greek, Germanic/Nordic, Francophone, Italian).

Every rule is listed below so that a reader can audit and revise it. Indicators are
deliberately conservative: a nickname is flagged only when its form is diagnostic, and
everything else is scored 'not diagnostic' rather than being forced into a category.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------- orthographic register
# Restricted to true spelling-variant pairs plus kinship terms that differ across
# varieties. Words that merely feel colloquial (guy, dude, awesome) are excluded:
# they are not orthographically diagnostic and would manufacture false precision.
BRITISH_SPELLING = r"""\b(
 realis\w* | recognis\w* | organis\w* | apologis\w* | analys\w* | criticis\w* | summaris\w* |
 behaviour\w* | favourit\w* | colour\w* | honour\w* | labour\w* | neighbour\w* | humour\w* |
 rumour\w* | flavour\w* | endeavour\w* | savour\w* |
 whilst | amongst | maths | mum | mummy | nan | programme | centre | litre | metre | theatre |
 practise | defence | offence | licence | aeroplane | grey | sceptic\w* | judgement |
 learnt | spelt | dreamt | burnt | cosy | queue | fortnight | aluminium | storey
)\b"""

AMERICAN_SPELLING = r"""\b(
 realiz\w* | recogniz\w* | organiz\w* | apologiz\w* | analyz\w* | criticiz\w* | summariz\w* |
 behavior\w* | favorit\w* | color\w* | honor\w* | labor\w* | neighbor\w* | humor\w* |
 rumor\w* | flavor\w* | endeavor\w* | savor\w* |
 math | mom | mommy | grandma | center | liter | meter | theater |
 defense | offense | license | airplane | gray | skeptic\w* | judgment |
 spelled | cozy | aluminum | gotten
)\b"""

# ------------------------------------------------------------------ nickname morphology
# British/Irish hypocoristic morphology and variety-specific kinship terms.
UK_HYPOCORISTICS = {
    # -zza / clipped -z forms, and clipped surname + -o/-a: productive in British English
    # and effectively absent from American naming practice.
    "lozza", "bazza", "gazza", "shazza", "chazza", "dazza", "kazza", "mazza", "tazza",
    "caz", "baz", "gaz", "shaz", "daz", "kaz", "chaz", "maz", "taz",
    "stevo", "jacko", "macca", "adge", "tills", "robbo", "danno", "jonno", "waz",
}
UK_KINSHIP = {"mum", "mummy", "nan", "nana", "grandad"}
UK_RHYMING = {"loobylou", "lindylou"}

US_KINSHIP = {"mom", "mommy", "grandma"}
US_POPCULTURE = {"rickybobby", "datemike", "tater", "zztop", "zz top", "rainbowbrite"}

# Given names/hypocoristics that point to a non-Anglophone naming tradition. Only forms
# with an unambiguous provenance are listed; names that are also ordinary in British or
# American English (Cora, Mimi, Sol, Rey, Milan) are deliberately omitted.
NAME_PROVENANCE = {
    "iberian": ["guille", "pepe", "navegante", "spanglisher"],
    "south_asian": ["anoop", "alka", "jatti", "malik"],
    "west_african": ["olu", "folah", "opeboss"],
    "turkish_arabic": ["eren", "hani"],
    "slavic": ["nikita"],
    "greek": ["themis"],
    "germanic_nordic": ["ralf", "anette"],
    "francophone": ["colette", "stromae"],
}

# Form classes for the nickname itself.
INITIALS = re.compile(r"^[a-z]{1,4}[\.\s]?$|^[a-z]\.?[a-z]\.?[a-z]?\.?$")
HANDLE = re.compile(r"\d|_")


def _norm(x: object) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return ""
    return re.sub(r"\s+", " ", str(x).strip().lower())


def classify_nickname(nick: str) -> dict:
    n = _norm(nick)
    out = dict(nickname=nick, form="personal name / hypocoristic",
               uk_marker="", us_marker="", provenance="")
    if not n:
        out["form"] = "missing"
        return out
    if HANDLE.search(n):
        out["form"] = "alphanumeric handle"
    elif INITIALS.match(n) and len(n.replace(".", "").replace(" ", "")) <= 3:
        out["form"] = "initials"
    elif n in {"me", "anon", "nameless", "partner", "misc", "one", "iamme",
               "partnernicknametime", "elder sister", "minister", "gardener"}:
        out["form"] = "non-name placeholder"
    elif n in {"panda", "pizza", "potato", "rabbit", "raven", "blossom", "sunshine", "honey",
               "watermelon", "hippo", "muskrat", "sparrow", "peach", "berry", "fern", "violet",
               "rose", "lily", "blue_tiger", "pink unicorn", "snoopy", "batman", "woof",
               "princess", "starry", "sun", "mint", "moonie", "spore", "wires", "seven"}:
        out["form"] = "common noun / persona"

    stem = n.replace(" ", "").replace("'", "")
    if stem in UK_HYPOCORISTICS:
        out["uk_marker"] = "British hypocoristic morphology"
    elif stem in UK_RHYMING:
        out["uk_marker"] = "British rhyming nickname"
    elif any(re.search(rf"\b{w}\b", n) for w in UK_KINSHIP) or stem.endswith(("mum", "mummy")):
        out["uk_marker"] = "British kinship term"
    if stem in US_POPCULTURE or re.sub(r"\d+$", "", stem) in US_POPCULTURE:
        out["us_marker"] = "reference to US-specific popular culture"
    elif any(re.search(rf"\b{w}\b", n) for w in US_KINSHIP) or stem.endswith(("mom", "mommy")):
        out["us_marker"] = "American kinship term"
    for region, names in NAME_PROVENANCE.items():
        if n in names:
            out["provenance"] = region
            break
    return out


def orthography(text: str) -> dict:
    t = _norm(text)
    br = re.findall(BRITISH_SPELLING, t, flags=re.X)
    am = re.findall(AMERICAN_SPELLING, t, flags=re.X)
    if br and not am:
        reg = "British"
    elif am and not br:
        reg = "American"
    elif br and am:
        reg = "mixed"
    else:
        reg = "no diagnostic token"
    return dict(n_british=len(br), n_american=len(am), register=reg,
                british_tokens="; ".join(sorted(set(br))), american_tokens="; ".join(sorted(set(am))))


def build(participants: pd.DataFrame) -> pd.DataFrame:
    nick = pd.DataFrame([classify_nickname(x) for x in participants["nickname"]])
    text = participants["free_text"].fillna("") + " " + participants["greeting"].fillna("")
    orth = pd.DataFrame([orthography(x) for x in text])
    out = pd.concat(
        [participants[["response_id", "verification", "ver_source", "sequence"]].reset_index(drop=True),
         nick.reset_index(drop=True), orth.reset_index(drop=True)], axis=1
    )
    # A single summary indicator, used only descriptively.
    def summarise(r: pd.Series) -> str:
        if r["provenance"]:
            return "non-Anglophone name provenance"
        if r["register"] == "British" or r["uk_marker"]:
            return "British/Irish"
        if r["register"] == "American" or r["us_marker"]:
            return "North American"
        return "undetermined"
    out["origin_indicator"] = out.apply(summarise, axis=1)
    return out


if __name__ == "__main__":
    p = pd.read_csv(ROOT / "data" / "processed" / "v2_participants.csv")
    o = build(p)
    o.to_csv(ROOT / "data" / "processed" / "v2_origin.csv", index=False)
    print(o["form"].value_counts().to_string())
    print()
    print(o["register"].value_counts().to_string())
    print()
    print(o["origin_indicator"].value_counts().to_string())
    print()
    print(o.loc[o["provenance"] != "", "provenance"].value_counts().to_string())
    print()
    print(o.loc[o["uk_marker"] != "", ["nickname", "uk_marker"]].to_string(index=False))
    print()
    print(o.loc[o["us_marker"] != "", ["nickname", "us_marker"]].to_string(index=False))
