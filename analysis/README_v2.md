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
   matched the assigned condition; the eight attribution trials belonging to the single
   inconsistent round are dropped. Those applicants were not subject to the manipulation
   under test, and the trials carry no verification signal (see
   `correction.dropped_trials_verification` in `analyses.json`). Both scorings are
   computed, so the comparison can be inspected: `dprime_*` is the corrected index,
   `dprime_*_all5` the all-round index, and `dprime_*_drop3` a trial-count-matched score
   used wherever the no-feedback control enters a contrast.
2. **The sample is restricted to first-language English speakers** (5 participants
   removed). Prior recruitment experience is retained and analysed as a moderator.

## Participant origin

`v2_origin.py` profiles national/linguistic background from nickname morphology, name
provenance and UK/US orthography. It classifies about one participant in ten and is
descriptive only. Merging `PROLIFIC_PID` against the study's Prolific demographic
download is the route that actually settles country of residence.
