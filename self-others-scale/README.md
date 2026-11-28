# Self and Others Scale (SOS): prototype

A pictorial, drag-and-drop measure of **shared reality** with the closest person in four
relationship categories. It is inspired by the Inclusion of Other in the Self (IOS) scale (Aron, Aron &
Smollan, 1992) and built for online studies such as Prolific.

* Black and white, on a plain background, with no dependencies. It works on desktop and touch screens.
* Participants see only a square with a **Self** circle in the middle. They never see numbers.
* In four steps, one circle appears in a corner of the square. The participant drags it towards Self:

| Quadrant     | Category                          | Circle label     |
|--------------|-----------------------------------|------------------|
| top-left     | partner or people you live with   | Partner / Home   |
| top-right    | friends                           | Friend           |
| bottom-left  | family                            | Family           |
| bottom-right | work or other                     | Work / Other     |

Earlier circles stay visible but can't be dragged. Each circle can only move within its own quadrant.

Theoretical background (related instruments, what is new, and the main threat to validity): [`BACKGROUND.md`](BACKGROUND.md).

## Files

| File                    | What it is                                                                            |
|-------------------------|---------------------------------------------------------------------------------------|
| `index.html`            | Ready-to-use study page: instructions → measure → save → redirect to Prolific        |
| `self-others-scale.js`  | The measure itself. You can embed it in any page, including Qualtrics                 |

## Try it

Open `index.html` in a browser. Add `?debug=1` to the URL to see the live scores under the square
and the full data at the end, with CSV/JSON download buttons. Debug output is never shown
without that flag.

## Scoring

The square is 400 × 400 units, and every circle has a radius of 44. A circle starts in its corner,
at distance `d_max = √2 × 148 ≈ 209.3` from the centre of Self.

```
score    = 100 × (1 − d / d_max)                    0 = left in the corner, 100 = fully on Self
distance = d / d_max                                0 … 1 (unrounded relative distance)
overlap  = shared area / area of one circle         0 … 1 (IOS-style, for comparison)
```

`d` is the straight-line distance between the centres of the two circles. A circle can't leave its
quadrant, so `d ≤ d_max` always holds and the score stays within 0–100. Because the score is a
plain Euclidean distance, two placements that look equally close to Self get the same score,
whatever their direction. The raw `x`/`y` positions are stored too, so you can compute other
scorings later.

## Data

Every participant produces one record. `index.html` saves it as a **CSV row** (default) or as
**JSON**. `<cat>` is `partner`, `friends`, `family` or `work`.

| Column                       | Meaning                                                                 |
|------------------------------|-------------------------------------------------------------------------|
| `PROLIFIC_PID`, `STUDY_ID`, `SESSION_ID` | Taken from the study URL                                    |
| `SOS_<cat>`                  | **Shared-reality score 0–100** (empty if "no one in this category")     |
| `SOS_<cat>_na`               | 1 = participant ticked "I have no one in this category"                 |
| `SOS_<cat>_distance`         | Relative distance to Self, 0–1 (4 decimals)                             |
| `SOS_<cat>_overlap`          | Proportion of circle overlap with Self, 0–1                             |
| `SOS_<cat>_x`, `SOS_<cat>_y` | Final circle centre in square units (Self = 200, 200; y points down)    |
| `SOS_<cat>_position`         | Presentation position (1–4)                                             |
| `SOS_<cat>_rt`               | Total time on this step in ms (summed over visits when going Back)     |
| `SOS_<cat>_first_touch`      | ms from first showing the circle until it was first touched             |
| `SOS_<cat>_drags`            | Number of drag (pointer) interactions                                   |
| `SOS_<cat>_keys`             | Number of arrow-key moves                                               |
| `SOS_<cat>_visits`           | How often the step was shown (more than 1 = went Back)                  |
| `SOS_<cat>_input`            | `mouse`, `touch`, `pen`, `keyboard` or `mixed`                          |
| `SOS_mean`                   | Mean score over the categories that apply                               |
| `SOS_n_na`                   | Number of categories marked "no one"                                    |
| `SOS_order`                  | Presentation order of the categories                                    |
| `SOS_square_px`              | On-screen width of the square in CSS pixels (a possible covariate)      |
| `SOS_duration`, `SOS_version`| Total time on the measure (ms) and prototype version                    |

The JSON format also contains the user agent, the viewport and all settings.

## Running it on Prolific

1. **Host the folder**. Any static web host works, such as GitHub Pages, Netlify, your university server or
   Pavlovia. With GitHub Pages on this repository, the URL is
   `https://<user>.github.io/<repo>/self-others-scale/`.
2. **Set up saving**. A static page can't store data by itself, so pick one option in the
   `CONFIG` block at the top of `index.html`:
   * `datapipeExperimentID`: [DataPipe](https://pipe.jspsych.org) (free) writes one file per
     participant to your OSF project. Create an experiment there and paste its ID.
   * `dataEndpoint`: your own URL that accepts a JSON `POST`.

   The page tries to save up to 3 times. If every attempt fails, participants see a "Try again" button.
3. **Prolific study URL**. Paste the hosted URL and let Prolific add its parameters:
   `https://…/self-others-scale/index.html?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}`
4. **Completion code**. Paste it into `prolificCompletionCode`. Participants are redirected to
   `https://app.prolific.com/submissions/complete?cc=<code>` automatically.
5. **Pilot it** with `?debug=1`. Debug files get a `debug_` prefix and don't redirect.

## Validation study (Qualtrics + Prolific)

`study/` contains a complete validation study: a protocol with hypotheses, analysis plan and power simulation
(`STUDY_PLAN.md`), importable Qualtrics surveys for both waves (`qualtrics/*.qsf`, with the SOS built in), the
full participant-facing text (`SURVEY_TEXT.md`), a click-through preview of the whole study
(`preview/SOS_study_preview.html`), a codebook, and setup instructions (`QUALTRICS_SETUP.md`).
Everything is generated by `study/build_qualtrics.py`.

## Using it inside Qualtrics (or any other page)

```js
// Qualtrics: add to a "Text / Graphic" question (Question → JavaScript).
// Host self-others-scale.js somewhere first, and declare the SOS_* fields you want
// as Embedded Data in the Survey Flow *before* this block.
Qualtrics.SurveyEngine.addOnload(function () {
  var q = this;
  q.hideNextButton();
  var host = document.createElement('div');
  q.getQuestionContainer().appendChild(host);
  var s = document.createElement('script');
  s.src = 'https://YOUR-HOST/self-others-scale/self-others-scale.js';
  s.onload = function () {
    SelfOthersScale.create(host, {
      onComplete: function (data) {
        var flat = SelfOthersScale.toFlat(data);
        Object.keys(flat).forEach(function (k) {
          Qualtrics.SurveyEngine.setEmbeddedData(k, flat[k]);
        });
        Qualtrics.SurveyEngine.setEmbeddedData('SOS_json', JSON.stringify(data));
        q.clickNextButton();
      }
    });
  };
  document.head.appendChild(s);
});
```

The Qualtrics snippet hasn't been tested inside Qualtrics yet. Run a preview before using it.

In any other page:

```html
<div id="sos"></div>
<script src="self-others-scale.js"></script>
<script>
  SelfOthersScale.create('#sos', { onComplete: function (data) { /* save data */ } });
</script>
```

## Options

| Option                | Default   | Meaning                                                                 |
|-----------------------|-----------|-------------------------------------------------------------------------|
| `order`               | `'fixed'` | `'fixed'`, `'random'`, or an array of ids, e.g. `['family','partner','work','friends']` |
| `constrainToDiagonal` | `false`   | `true`: circles slide only along the line from their corner to Self (1-D, closest to IOS) |
| `showPrevious`        | `true`    | Keep earlier circles visible while placing the next one                 |
| `allowBack`           | `true`    | Show a Back button                                                      |
| `allowNotApplicable`  | `true`    | Show "I have no one in this category"                                   |
| `requireMove`         | `true`    | The circle must be touched before Next. A single click counts, so a score of 0 is still possible |
| `debug`               | `false`   | Show live scores (researcher only)                                      |
| `categories`          | 4 above   | `[{id, quadrant, label: ['line 1','line 2'], prompt}]`, with `quadrant` one of `tl`, `tr`, `bl`, `br` |
| `text`                | English   | Override any wording: `selfLabel`, `counter`, `instruction`, `notApplicable`, `back`, `next`, `finish`, `moveFirst` |
| `onComplete`          | none      | `function (data)`, called once after the last step                     |

All wording, including category labels and prompts, can be replaced, for example for a translation. Keyboard
users can Tab to the circle and move it with the arrow keys (hold Shift for larger steps).

## Design decisions to review before data collection

These are prototype choices, not validated ones:

* **Instruction wording**. The default asks how much participants "share the same thoughts, feelings
  and view of the world" with the person (a shared-reality framing). Adjust it to your theory, or to the
  IOS "closeness" wording for a validation study.
* **Category overlap**. Someone who lives with a parent fits both *partner / people you live with*
  and *family*. You may want to say "family members you don't live with".
* **Start position**. Circles start in the corner, which is score 0, and must be touched before Next.
  This avoids silent default answers, but it may anchor responses low.
* **Earlier circles stay visible**. This invites relative judgements between categories. Use
  `showPrevious: false` for independent judgements.
* **Free 2-D vs diagonal movement**. Free movement is more natural to drag. The diagonal mode makes the
  response strictly one-dimensional.
