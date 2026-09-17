# SV2 / SocVer232 — corrected analysis

Run in order from the repository root:

```bash
python3 analysis/v2_prepare.py    # exclusions, trial-level DV, scale scores
python3 analysis/v2_analyses.py   # every test -> results/v2/analyses.json
python3 analysis/v2_figures.py    # results/v2/figures/*.png
python3 analysis/v2_report.py     # results/v2/SV2_Corrected_Analysis_Report.docx
```

## Input

`data/raw/SocVer232_real.csv` — the Qualtrics export (558 responses).

Note on the file named `SV2_qualtrics_export.csv`: it holds 1 survey-preview and 50
survey-test rows, has no task data in the JavaScript-written embedded fields, and is
useful only as a schema reference. It is not analysed.

## Two specification decisions

1. **The dependent variable uses four of the five hiring rounds.** d′ is rebuilt from
   the trial-level `TAT_results` record and restricted to the rounds whose feedback
   matched the assigned condition. The eight attribution trials belonging to the single
   inconsistent round are scored separately (`dprime_*_inc`, `gap_inc`) and analysed in
   their own right rather than pooled with the rest: those applicants were not subject to
   the manipulation under test, so mixing them into one index would mix treated with
   untreated observations. `dprime_*_drop3` is a trial-count-matched score used wherever
   the no-feedback control, which has no inconsistent round, enters a contrast.

   The inconsistent round yields three results of its own (`inconsistent` in
   `analyses.json`): consolidation is just as strong there, the assigned condition has no
   effect on it, and its serial position does — applicants met in round 1 are consolidated
   least. A round-type × condition analysis puts a local against a global account of the
   effect; the two predictors are confounded by design and cannot be separated here.
2. **The sample is restricted to first-language English speakers** (5 participants
   removed). Prior recruitment experience is retained and analysed as a moderator.

## Participant origin

`v2_origin.py` profiles national/linguistic background from nickname morphology, name
provenance and UK/US orthography. It classifies about one participant in ten and is
descriptive only. Merging `PROLIFIC_PID` against the study's Prolific demographic
download is the route that actually settles country of residence.
