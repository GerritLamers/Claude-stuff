# Running the study in Qualtrics and Prolific

All survey files are generated from `build_qualtrics.py`. **Change texts there, not in Qualtrics**, then run
`python3 build_qualtrics.py` again and re-import. That way the Qualtrics survey, `SURVEY_TEXT.md` and `codebook.csv`
stay identical.

## 0. Click through the study without Qualtrics

Open `preview/SOS_study_preview.html` in any browser, on desktop or phone. It contains both waves with the same pages,
display logic, piped initials, picture tasks and required-answer checks as the Qualtrics files. It is generated from
the same specification. A bar at the top lets you pick the wave and the wording condition. At the end it shows the
data row the Qualtrics export would contain (same column names as `codebook.csv`). Nothing is saved or sent.

## 1. Before importing

1. Paste the **SR-G items** into `SRG_ITEMS` in `build_qualtrics.py`. The build prints a warning while
   placeholders remain.
2. Fill in the `[brackets]` in `CONSENT_T1`, `CONSENT_T2` and `DEBRIEF`.
3. `python3 build_qualtrics.py` (needs only Python 3).

## 2. Import into Qualtrics

1. **Create project → Survey → From a file** (or, inside a survey: *Tools → Import/Export → Import survey*), and
   choose `qualtrics/SOS_validation_T1.qsf`. Repeat with `SOS_validation_T2.qsf` as a separate project.
2. **Look & Feel → Layout:** choose **Flat**, **Modern** or **Classic**. The picture tasks use the standard
   Qualtrics question JavaScript API. If your account defaults to *Simple* layout and the SOS does not appear in
   preview, switch layouts.
3. **Completion code:** *Survey options → Responses/Survey termination → Redirect to a full URL*. Replace
   `REPLACE_WITH_COMPLETION_CODE` in `https://app.prolific.com/submissions/complete?cc=REPLACE_WITH_COMPLETION_CODE`
   with your Prolific code (T1 and T2 have different codes).
4. Optional: *Survey options → Progress bar*, and *Back button* (off by default; the SOS has its own Back button).

What the import contains:
* **Survey flow** (T1):
  * embedded data: `PROLIFIC_PID`, `STUDY_ID`, `SESSION_ID` from the URL; `wave` = 1; all `SOS_*` fields;
  * the randomiser that sets `SOS_wording` = `sr` / `neutral` (evenly presented);
  * the blocks (one per page).
* **Display logic:** initials questions appear only after "Yes". Per-person pages appear only for people who were named.
* **Piped text:** the initials appear in the SOS circles, in the SR-G and IOS questions, and elsewhere.
* **JavaScript:**
  * the SOS question (`sos_json`) contains the whole measure (`qualtrics/sos_question.js`), so no extra hosting is needed;
  * every IOS question draws the IOS picture (`qualtrics/ios_question.js`).

## 3. Prolific

**T1 study**
* Study URL: `https://<your-qualtrics-link>?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}`
  ("I'll use URL parameters" in Prolific adds these for you).
* Completion: "redirect", with the code you entered in Qualtrics.
* Duration about 15 min. Prescreeners: see `STUDY_PLAN.md` §3. Devices: desktop, tablet and mobile allowed.
* Mention in the description that a paid follow-up follows in about 2 weeks.

**T2 studies (14 days later)**. Create **two** Prolific studies, one per T1 condition, so that everyone sees the same
wording again:
1. From the T1 export, list the Prolific IDs of valid participants with `SOS_wording = sr` and those with
   `SOS_wording = neutral`.
2. Study "T2-A": custom allowlist = the `sr` IDs. URL = the T2 Qualtrics link +
   `?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}&SOS_wording=sr`
3. Study "T2-B": the same with the `neutral` IDs and `&SOS_wording=neutral`.

## 4. Preview checklist (desktop and phone)

Use *Preview* with `?PROLIFIC_PID=test1&SOS_wording=sr` (T2) or just *Preview* (T1):

- [ ] Answering "Yes" makes the initials box appear; "No" hides it.
- [ ] The SOS shows the intro, then one step per named person. The circles carry the initials. The Qualtrics Next
      button is hidden during the task, and the survey moves on automatically after "Finish".
- [ ] Answer "No" for one group: that group is skipped in the SOS and has no SR-G or IOS pages.
- [ ] The IOS pages show 7 pictures, and clicking a picture selects its number.
- [ ] The survey ends with the redirect to Prolific.
- [ ] **Data → Export (CSV):** `sos_json` contains JSON; `SOS_partner`, `SOS_friends`, `SOS_family`, `SOS_work`,
      `SOS_wording`, `SOS_status` = `complete` are filled; `srg_*`, `ios_*` and the questionnaires are present.
      If the `SOS_*` columns are empty but `sos_json` is filled, the embedded-data fields are missing from the
      survey flow. All values can still be recovered from `sos_json`.

## 5. If the import fails

The `.qsf` files were generated programmatically and checked for internal consistency, but they have **not yet been
imported into a real Qualtrics account**. If Qualtrics rejects a file, please send me the error message so I can
fix the generator. As a manual fallback:
1. Build the questions from `SURVEY_TEXT.md`, one block per page, using the export tags shown in backticks.
2. Make `sos_json` a *Text entry* question. Paste `qualtrics/sos_question.js` into its JavaScript, and use this question text:
   hidden spans `<span data-sos="has_partner">${q://QIDx/SelectedChoicesRecode}</span>`,
   `<span data-sos="name_partner">${q://QIDy/ChoiceTextEntryValue}</span>` (the same for friends, family, work),
   `<span data-sos="wording">${e://Field/SOS_wording}</span>`, `<span data-sos="wave">${e://Field/wave}</span>`,
   followed by `<div class="sos-mount"></div>`.
3. Paste `qualtrics/ios_question.js` into each IOS question and add `<div class="ios-figure"></div>` to its text.
4. Survey flow: embedded data (as above) → randomiser (`SOS_wording`) → blocks.
