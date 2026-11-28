/*!
 * Self and Others Scale (SOS), prototype v0.1.0
 *
 * A drag-and-drop pictorial measure of shared reality with the closest person
 * in four relationship categories (partner / household, friends, family,
 * work / other). Inspired by the Inclusion of Other in the Self (IOS) scale
 * (Aron, Aron & Smollan, 1992).
 *
 * Participants see only a black-and-white square with a "Self" circle in the
 * middle. In four steps, a circle appears in one corner of the square and the
 * participant drags it towards Self. The score is the relative distance to
 * Self, rescaled so the corner start position is 0 and full overlap with Self
 * is 100. Participants never see any numbers.
 *
 * No dependencies. Usage:
 *   var scale = SelfOthersScale.create(document.getElementById('task'), {
 *     onComplete: function (data) { ... }
 *   });
 */
(function (global) {
  'use strict';

  var VERSION = '0.1.0';
  var SVG_NS = 'http://www.w3.org/2000/svg';

  // ---- Geometry (SVG user units; the square is SIZE x SIZE) ---------------
  var SIZE = 400;               // side of the square
  var C = SIZE / 2;             // centre of the square = centre of Self
  var R = 44;                   // radius of every circle (Self and others)
  var PAD = 8;                  // gap between a corner circle and the square's edge
  var SPAN = C - (PAD + R);     // per-axis distance from a corner start to the centre
  var DMAX = Math.SQRT2 * SPAN; // centre-to-centre distance at the start = score 0

  // Direction of each quadrant as [x sign, y sign] (SVG y points down).
  var QUADRANTS = { tl: [-1, -1], tr: [1, -1], bl: [-1, 1], br: [1, 1] };

  var DEFAULT_CATEGORIES = [
    {
      id: 'partner', quadrant: 'tl', label: ['Partner /', 'Home'],
      prompt: 'Think of your partner, or the person you live with who is closest to you.'
    },
    {
      id: 'friends', quadrant: 'tr', label: ['Friend'],
      prompt: 'Think of the friend who is closest to you.'
    },
    {
      id: 'family', quadrant: 'bl', label: ['Family'],
      prompt: 'Think of the family member who is closest to you.'
    },
    {
      id: 'work', quadrant: 'br', label: ['Work /', 'Other'],
      prompt: 'Think of the person from work, or another part of your life, who is closest to you.'
    }
  ];

  var DEFAULT_TEXT = {
    selfLabel: 'Self',
    counter: 'Person {n} of {total}',
    instruction: 'Drag the circle towards Self to show how much you and this person ' +
      'share the same thoughts, feelings and view of the world. ' +
      'The closer to Self, the more you share. The circles may overlap.',
    notApplicable: 'I have no one in this category',
    back: 'Back',
    next: 'Next',
    finish: 'Finish',
    moveFirst: 'Please drag the circle to the place that fits best.'
  };

  var DEFAULTS = {
    categories: null,            // null = DEFAULT_CATEGORIES
    order: 'fixed',              // 'fixed', 'random', or an array of category ids
    constrainToDiagonal: false,  // true = circle can only slide along the corner-Self diagonal
    showPrevious: true,          // keep earlier placed circles visible (not draggable)
    allowBack: true,             // show a Back button
    allowNotApplicable: true,    // show the "no one in this category" checkbox
    requireMove: true,           // participant must touch/drag the circle before Next
    debug: false,                // show live scores (for researchers only, never participants)
    text: null,                  // override any entry of DEFAULT_TEXT
    onComplete: null             // function (data) called once after the last step
  };

  // ---- Helpers --------------------------------------------------------------
  function assign(target) {
    for (var i = 1; i < arguments.length; i++) {
      var src = arguments[i];
      if (src) for (var k in src) if (Object.prototype.hasOwnProperty.call(src, k)) target[k] = src[k];
    }
    return target;
  }
  function clamp(v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; }
  function round(v, digits) { var f = Math.pow(10, digits); return Math.round(v * f) / f; }
  function now() { return (global.performance && performance.now) ? performance.now() : Date.now(); }
  function fmt(s, vars) { return String(s).replace(/\{(\w+)\}/g, function (m, k) { return k in vars ? vars[k] : m; }); }
  function shuffle(a) {
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function svgEl(tag, attrs, parent) {
    var e = document.createElementNS(SVG_NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function htmlEl(tag, className, parent, text) {
    var e = document.createElement(tag);
    if (className) e.className = className;
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  // Proportion of a circle's area covered by another circle of the same radius
  // at centre-to-centre distance d (0 = no overlap, 1 = identical circles).
  function overlapProportion(d) {
    if (d >= 2 * R) return 0;
    var a = 2 * R * R * Math.acos(d / (2 * R)) - (d / 2) * Math.sqrt(4 * R * R - d * d);
    return a / (Math.PI * R * R);
  }

  // Score 0..100 from the centre-to-centre distance d (in SVG units).
  function scoreFromDistance(d) { return 100 * (1 - Math.min(d / DMAX, 1)); }

  // ---- Styles (scoped with the sos- prefix so the scale can live inside other pages) ----
  var CSS = [
    '.sos-root{font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#000;background:#fff;max-width:560px;margin:0 auto;text-align:center;box-sizing:border-box;touch-action:manipulation}',
    '.sos-root *{box-sizing:border-box}',
    '.sos-counter{font-size:14px;margin:0 0 10px;letter-spacing:.02em}',
    '.sos-prompt{font-size:18px;font-weight:600;line-height:1.4;margin:0 0 6px}',
    '.sos-instruction{font-size:16px;line-height:1.45;margin:0 0 16px}',
    '.sos-stage{width:100%;max-width:440px;margin:0 auto}',
    '.sos-svg{display:block;width:100%;height:auto;touch-action:none;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}',
    '.sos-svg text{font-family:inherit;pointer-events:none}',
    '.sos-other{outline:none}',
    '.sos-other.sos-active{cursor:grab}',
    '.sos-other.sos-dragging{cursor:grabbing}',
    '.sos-other.sos-active:focus-visible .sos-ring{stroke-dasharray:6 4}',
    '.sos-na{display:inline-flex;gap:8px;align-items:center;margin:14px 0 0;font-size:15px;cursor:pointer}',
    '.sos-na input{width:18px;height:18px;margin:0;accent-color:#000;cursor:pointer}',
    '.sos-msg{min-height:1.5em;margin:8px 0 0;font-size:15px;font-weight:600}',
    '.sos-nav{display:flex;justify-content:space-between;gap:12px;margin:10px auto 0;max-width:440px}',
    '.sos-root .sos-btn{font:inherit;font-size:16px;padding:10px 28px;border:2px solid #000;background:#fff;color:#000;border-radius:4px;cursor:pointer;min-width:110px}',
    '.sos-root .sos-btn:hover,.sos-root .sos-btn:focus-visible{background:#000;color:#fff;outline:none}',
    '.sos-root .sos-btn[disabled]{opacity:.4;cursor:default}',
    '.sos-root .sos-btn-next{margin-left:auto}',
    '.sos-hidden{visibility:hidden}',
    '.sos-debug{font:12px/1.5 ui-monospace,Menlo,Consolas,monospace;margin:14px auto 0;max-width:440px;text-align:left;white-space:pre;border:1px dashed #000;padding:6px 8px}'
  ].join('\n');

  function injectStyles() {
    if (document.getElementById('sos-styles')) return;
    var s = document.createElement('style');
    s.id = 'sos-styles';
    s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  // ---- The scale ------------------------------------------------------------
  function create(container, options) {
    if (typeof container === 'string') container = document.querySelector(container);
    if (!container) throw new Error('SelfOthersScale: container element not found');
    options = options || {};
    injectStyles();

    var o = assign({}, DEFAULTS, options);
    var text = assign({}, DEFAULT_TEXT, options.text);
    var cats = (o.categories || DEFAULT_CATEGORIES).map(function (c) {
      if (!QUADRANTS[c.quadrant]) throw new Error('SelfOthersScale: unknown quadrant "' + c.quadrant + '"');
      return assign({}, c, { label: [].concat(c.label || c.id) });
    });

    var order = cats.map(function (c, i) { return i; });
    if (o.order === 'random') shuffle(order);
    else if (Array.isArray(o.order)) {
      order = o.order.map(function (id) {
        for (var i = 0; i < cats.length; i++) if (cats[i].id === id) return i;
        throw new Error('SelfOthersScale: unknown category id in order: ' + id);
      });
    }

    var items = cats.map(function (c) {
      var q = QUADRANTS[c.quadrant];
      var sx = C + q[0] * SPAN, sy = C + q[1] * SPAN;
      return {
        cat: c, q: q, startX: sx, startY: sy, x: sx, y: sy,
        touched: false, na: false, nDrags: 0, nKeys: 0, input: null,
        rtMs: 0, visits: 0, firstShownAt: null, firstTouchMs: null, g: null, labelEl: null
      };
    });

    var step = 0, stepStart = 0, startedAt = new Date(), finished = false, drag = null;

    // ---- DOM ----
    var root = htmlEl('div', 'sos-root', null);
    var elCounter = htmlEl('p', 'sos-counter', root);
    var elPrompt = htmlEl('p', 'sos-prompt', root);
    var elInstr = htmlEl('p', 'sos-instruction', root, text.instruction);
    var stage = htmlEl('div', 'sos-stage', root);

    var svg = svgEl('svg', {
      'class': 'sos-svg', viewBox: '0 0 ' + SIZE + ' ' + SIZE,
      role: 'group', 'aria-label': 'Square with a circle labelled ' + text.selfLabel + ' in the middle'
    }, stage);
    svgEl('rect', { x: 1, y: 1, width: SIZE - 2, height: SIZE - 2, fill: '#fff', stroke: '#000', 'stroke-width': 2 }, svg);
    // Quadrant dividers: from the middle of each side up to the Self circle.
    [[C, 0, C, C - R], [C, C + R, C, SIZE], [0, C, C - R, C], [C + R, C, SIZE, C]].forEach(function (l) {
      svgEl('line', { x1: l[0], y1: l[1], x2: l[2], y2: l[3], stroke: '#000', 'stroke-width': 1 }, svg);
    });
    var others = svgEl('g', {}, svg);
    var selfG = svgEl('g', { 'pointer-events': 'none' }, svg);
    svgEl('circle', { cx: C, cy: C, r: R, fill: 'none', stroke: '#000', 'stroke-width': 2 }, selfG);
    var selfText = svgEl('text', { x: C, y: C + 5, 'text-anchor': 'middle', 'font-size': 14, fill: '#000' }, selfG);
    selfText.textContent = text.selfLabel;
    var selfBox = { ok: false };

    var naWrap = htmlEl('label', 'sos-na', root);
    var naBox = htmlEl('input', null, naWrap); naBox.type = 'checkbox';
    htmlEl('span', null, naWrap, text.notApplicable);
    var elMsg = htmlEl('p', 'sos-msg', root); elMsg.setAttribute('role', 'alert');
    var nav = htmlEl('div', 'sos-nav', root);
    var btnBack = htmlEl('button', 'sos-btn sos-btn-back', nav, text.back); btnBack.type = 'button';
    var btnNext = htmlEl('button', 'sos-btn sos-btn-next', nav, text.next); btnNext.type = 'button';
    var elDebug = o.debug ? htmlEl('div', 'sos-debug', root) : null;

    items.forEach(function (it) { buildCircle(it); });
    container.appendChild(root);

    function buildCircle(it) {
      var g = svgEl('g', { 'class': 'sos-other', tabindex: '-1', role: 'img', 'aria-label': it.cat.label.join(' ') }, others);
      // pointer-events="all" makes the transparent inside of the circle draggable.
      svgEl('circle', { 'class': 'sos-ring', cx: 0, cy: 0, r: R, fill: 'none', stroke: '#000', 'stroke-width': 2, 'pointer-events': 'all' }, g);
      var t = svgEl('text', { 'text-anchor': 'middle', 'font-size': 12, fill: '#000' }, g);
      var lh = 14, n = it.cat.label.length;
      it.cat.label.forEach(function (line, i) {
        var ts = svgEl('tspan', { x: 0, y: round((i - (n - 1) / 2) * lh + 4.2, 2) }, t);
        ts.textContent = line;
      });
      it.g = g; it.labelEl = t; it.box = null;

      g.addEventListener('pointerdown', function (e) {
        if (!isActive(it)) return;
        if (e.pointerType === 'mouse' && e.button !== 0) return;
        var p = toSvgPoint(e); if (!p) return;
        e.preventDefault();
        drag = { it: it, id: e.pointerId, dx: it.x - p.x, dy: it.y - p.y };
        try { g.setPointerCapture(e.pointerId); } catch (err) { /* not supported */ }
        it.nDrags++;
        markTouched(it, e.pointerType || 'mouse');
        g.classList.add('sos-dragging');
      });
      g.addEventListener('pointermove', function (e) {
        if (!drag || drag.it !== it || e.pointerId !== drag.id) return;
        var p = toSvgPoint(e); if (!p) return;
        e.preventDefault();
        moveTo(it, p.x + drag.dx, p.y + drag.dy);
      });
      var endDrag = function (e) {
        if (!drag || drag.it !== it || e.pointerId !== drag.id) return;
        drag = null;
        g.classList.remove('sos-dragging');
      };
      g.addEventListener('pointerup', endDrag);
      g.addEventListener('pointercancel', endDrag);
      g.addEventListener('lostpointercapture', endDrag);

      // Keyboard access: arrow keys move the focused circle (Shift = bigger steps).
      g.addEventListener('keydown', function (e) {
        if (!isActive(it)) return;
        var s = e.shiftKey ? 10 : 2, dx = 0, dy = 0;
        switch (e.key) {
          case 'ArrowLeft': dx = -s; break;
          case 'ArrowRight': dx = s; break;
          case 'ArrowUp': dy = -s; break;
          case 'ArrowDown': dy = s; break;
          default: return;
        }
        e.preventDefault();
        it.nKeys++;
        markTouched(it, 'keyboard');
        moveTo(it, it.x + dx, it.y + dy);
      });
    }

    function toSvgPoint(e) {
      var m = svg.getScreenCTM(); if (!m) return null;
      var pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY;
      return pt.matrixTransform(m.inverse());
    }

    function isActive(it) { return !finished && it === items[order[step]] && !it.na; }

    function markTouched(it, input) {
      if (!it.touched) it.firstTouchMs = Math.round(now() - it.firstShownAt);
      it.touched = true;
      it.input = it.input && it.input !== input ? 'mixed' : input;
      setMsg('');
    }

    // Keep the circle inside its own quadrant (or on its diagonal).
    function constrain(it, x, y) {
      var cx = it.startX, cy = it.startY;
      if (o.constrainToDiagonal) {
        var vx = C - cx, vy = C - cy;
        var t = clamp(((x - cx) * vx + (y - cy) * vy) / (vx * vx + vy * vy), 0, 1);
        return [cx + t * vx, cy + t * vy];
      }
      return [clamp(x, Math.min(cx, C), Math.max(cx, C)), clamp(y, Math.min(cy, C), Math.max(cy, C))];
    }

    function moveTo(it, x, y) {
      var p = constrain(it, x, y);
      it.x = p[0]; it.y = p[1];
      place(it);
      updateDebug();
    }

    // Bounding box of a text element in its own coordinates (measured once it is rendered).
    function measure(textEl, lines, fontSize) {
      var b = null;
      try { b = textEl.getBBox(); } catch (err) { /* not rendered yet */ }
      if (b && b.width > 0) return { w: b.width, h: b.height, cx: b.x + b.width / 2, cy: b.y + b.height / 2, ok: true };
      var longest = Math.max.apply(null, lines.map(function (l) { return l.length; }));
      return { w: longest * fontSize * 0.6, h: lines.length * fontSize * 1.2, cx: 0, cy: 0, ok: false };
    }

    function place(it) {
      it.g.setAttribute('transform', 'translate(' + round(it.x, 2) + ' ' + round(it.y, 2) + ')');
      if (!it.box || !it.box.ok) it.box = measure(it.labelEl, it.cat.label, 12);
      if (!selfBox.ok) selfBox = measure(selfText, [text.selfLabel], 14);
      var b = it.box;
      // Label centred in its circle, unless that would collide with the "Self" label:
      // then it moves just outside the circle, into its own quadrant, so that all
      // labels stay readable even when circles fully overlap Self.
      var lx = it.x, ly = it.y, ax = 0, ay = 0;
      var collides = Math.abs(lx - (selfBox.cx)) < (b.w + selfBox.w) / 2 + 4 &&
                     Math.abs(ly - (selfBox.cy)) < (b.h + selfBox.h) / 2 + 3;
      if (collides) {
        // Per-axis offset a so the label's nearest corner lies just outside the circle:
        // (a - w/2)^2 + (a - h/2)^2 = D^2
        var D = R + 5, w = b.w, h = b.h;
        var a = ((w + h) + Math.sqrt((w + h) * (w + h) - 8 * ((w * w + h * h) / 4 - D * D))) / 4;
        ax = it.q[0] * a; ay = it.q[1] * a;
      }
      it.labelEl.setAttribute('transform', 'translate(' + round(ax - b.cx, 2) + ' ' + round(ay - b.cy, 2) + ')');
    }

    function setMsg(s) { elMsg.textContent = s; }

    function render() {
      var cur = items[order[step]];
      elCounter.textContent = fmt(text.counter, { n: step + 1, total: order.length });
      elPrompt.textContent = cur.cat.prompt || '';
      naWrap.style.display = o.allowNotApplicable ? '' : 'none';
      naBox.checked = cur.na;
      btnBack.classList.toggle('sos-hidden', !o.allowBack || step === 0);
      btnBack.disabled = !o.allowBack || step === 0;
      btnNext.textContent = step === order.length - 1 ? text.finish : text.next;
      setMsg('');

      order.forEach(function (idx, pos) {
        var it = items[idx];
        var visible = !it.na && (pos === step || (pos < step && o.showPrevious));
        it.g.style.display = visible ? '' : 'none';
        it.g.classList.toggle('sos-active', pos === step);
        it.g.setAttribute('tabindex', pos === step ? '0' : '-1');
        it.g.setAttribute('aria-hidden', visible ? 'false' : 'true');
        it.g.querySelector('.sos-ring').setAttribute('stroke-width', pos === step ? 2.5 : 1.5);
        if (pos === step) it.g.setAttribute('aria-label', it.cat.label.join(' ') + '. Drag, or use the arrow keys, to move this circle.');
        place(it);
      });
      others.appendChild(cur.g); // active circle on top
      updateDebug();
    }

    function enterStep() {
      var it = items[order[step]];
      stepStart = now();
      if (it.firstShownAt == null) it.firstShownAt = stepStart;
      it.visits++;
      render();
    }

    function leaveStep() {
      items[order[step]].rtMs += now() - stepStart;
      drag = null;
    }

    naBox.addEventListener('change', function () {
      var it = items[order[step]];
      it.na = naBox.checked;
      render();
    });

    btnBack.addEventListener('click', function () {
      if (finished || step === 0) return;
      leaveStep(); step--; enterStep();
    });

    btnNext.addEventListener('click', function () {
      if (finished) return;
      var it = items[order[step]];
      if (o.requireMove && !it.na && !it.touched) { setMsg(text.moveFirst); return; }
      leaveStep();
      if (step < order.length - 1) { step++; enterStep(); } else finish();
    });

    function finish() {
      finished = true;
      btnNext.disabled = btnBack.disabled = naBox.disabled = true;
      items.forEach(function (it) { it.g.classList.remove('sos-active'); it.g.setAttribute('tabindex', '-1'); });
      var data = getData();
      if (typeof o.onComplete === 'function') o.onComplete(data);
    }

    function itemResult(it, i) {
      var d = Math.sqrt((it.x - C) * (it.x - C) + (it.y - C) * (it.y - C));
      var na = it.na;
      return {
        category: it.cat.id,
        quadrant: it.cat.quadrant,
        position: order.indexOf(i) + 1,
        not_applicable: na,
        score: na ? null : Math.round(scoreFromDistance(d)),
        distance: na ? null : round(Math.min(d / DMAX, 1), 4),
        overlap: na ? null : round(overlapProportion(d), 4),
        x: na ? null : round(it.x, 2),
        y: na ? null : round(it.y, 2),
        rt_ms: Math.round(it.rtMs),
        first_touch_ms: it.firstTouchMs,
        n_drags: it.nDrags,
        n_key_moves: it.nKeys,
        n_visits: it.visits,
        input: it.input
      };
    }

    function getData() {
      var responses = items.map(itemResult);
      var scores = {}, sum = 0, n = 0;
      responses.forEach(function (r) {
        scores[r.category] = r.score;
        if (r.score != null) { sum += r.score; n++; }
      });
      var rect = svg.getBoundingClientRect();
      var end = new Date();
      return {
        measure: 'Self and Others Scale (SOS)',
        version: VERSION,
        started_at: startedAt.toISOString(),
        finished_at: end.toISOString(),
        duration_ms: end - startedAt,
        order: order.map(function (i) { return cats[i].id; }),
        scores: scores,
        mean_score: n ? round(sum / n, 2) : null,
        n_not_applicable: responses.length - n,
        responses: responses,
        geometry: {
          square: SIZE, circle_radius: R, start_distance: round(DMAX, 3),
          rendered_square_px: round(rect.width, 1)
        },
        settings: {
          order: Array.isArray(o.order) ? 'custom' : o.order,
          constrain_to_diagonal: !!o.constrainToDiagonal,
          show_previous: !!o.showPrevious,
          allow_back: !!o.allowBack,
          allow_not_applicable: !!o.allowNotApplicable,
          require_move: !!o.requireMove
        }
      };
    }

    function updateDebug() {
      if (!elDebug) return;
      elDebug.textContent = 'DEBUG (not shown to participants)\n' + order.map(function (idx) {
        var r = itemResult(items[idx], idx);
        return (r.category + '        ').slice(0, 9) + (r.not_applicable ? 'n/a' :
          'score ' + ('  ' + r.score).slice(-3) + '   overlap ' + r.overlap.toFixed(2) +
          '   touched ' + (items[idx].touched ? 'yes' : 'no'));
      }).join('\n');
    }

    enterStep();

    return {
      getData: getData,
      destroy: function () { finished = true; if (root.parentNode) root.parentNode.removeChild(root); },
      element: root
    };
  }

  // ---- Export helpers --------------------------------------------------------
  // One flat record (e.g. for Qualtrics embedded data or a one-row-per-person CSV).
  function toFlat(data, prefix) {
    prefix = prefix || 'SOS';
    var f = {};
    function v(x) { return x == null ? '' : x; }
    data.responses.forEach(function (r) {
      var p = prefix + '_' + r.category;
      f[p] = v(r.score);
      f[p + '_na'] = r.not_applicable ? 1 : 0;
      f[p + '_distance'] = v(r.distance);
      f[p + '_overlap'] = v(r.overlap);
      f[p + '_x'] = v(r.x);
      f[p + '_y'] = v(r.y);
      f[p + '_position'] = r.position;
      f[p + '_rt'] = r.rt_ms;
      f[p + '_first_touch'] = v(r.first_touch_ms);
      f[p + '_drags'] = r.n_drags;
      f[p + '_keys'] = r.n_key_moves;
      f[p + '_visits'] = r.n_visits;
      f[p + '_input'] = v(r.input);
    });
    f[prefix + '_mean'] = v(data.mean_score);
    f[prefix + '_n_na'] = data.n_not_applicable;
    f[prefix + '_order'] = data.order.join(' ');
    f[prefix + '_square_px'] = data.geometry.rendered_square_px;
    f[prefix + '_duration'] = data.duration_ms;
    f[prefix + '_version'] = data.version;
    return f;
  }

  // CSV text from one or more flat records (header taken from the first record).
  function toCSV(records) {
    records = [].concat(records);
    var cols = Object.keys(records[0]);
    function cell(x) {
      var s = x == null ? '' : String(x);
      return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    }
    return [cols.join(',')].concat(records.map(function (r) {
      return cols.map(function (c) { return cell(r[c]); }).join(',');
    })).join('\n') + '\n';
  }

  global.SelfOthersScale = {
    version: VERSION,
    create: create,
    toFlat: toFlat,
    toCSV: toCSV,
    defaults: { categories: DEFAULT_CATEGORIES, text: DEFAULT_TEXT, options: DEFAULTS },
    geometry: { size: SIZE, radius: R, startDistance: DMAX },
    _scoreFromDistance: scoreFromDistance,
    _overlapProportion: overlapProportion
  };
})(typeof window !== 'undefined' ? window : this);
