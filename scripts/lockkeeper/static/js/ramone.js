/* Ramone: a hand-shaped rig for one character. Load after crew.js.
 *
 * It answers to the same calls as every other crew member (Crew.create, Crew.snapshot, setState, setPos,
 * setFacing, tick, walkSpeed, holdPoint), so the page does not need to know he is built differently.
 *
 * Why a separate rig: the shared one turns rounded rectangles around joints. Here the feet and hands are
 * placed first and the limbs are solved to reach them, then clothes are drawn as shapes over the result.
 * That is what lets him put his hands in his pockets or rest his elbows on his knees.
 *
 * Units match the crew: feet at 0,0, facing right, about 104 tall. */
(function (g) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg', uid = 0;
  var sin = Math.sin, cos = Math.cos, PI = Math.PI, max = Math.max, min = Math.min;
  var COL = {
    ink: '#0b0a12', rim: '#d6a066',
    skin: '#96623f', skinD: '#5a3626', skinL: '#c08a5e',
    coat: '#3b3336', coatD: '#1e1a21', coatL: '#75635b', fade: '#5b4d4b', lining: '#7d3a20', liningD: '#4f2214', patch: '#6b4a33', thread: '#c9a37a',
    shirt: '#403c46', shirtD: '#2a2730',
    jean: '#323b55', jeanD: '#1e2439', boot: '#6b4733', bootD: '#3f2a1f', sole: '#a98660',
    scarf: '#c05a2a', scarfD: '#7f3518', scarfL: '#db8350',
    glow: '#f4cd8a', glowHot: '#fbe6bd', brass: '#a9783a', chain: '#c79c5e', paper: '#e9e0cd', filter: '#c07d42'
  };
  var THIGH = 21.5, SHIN = 20.5, UP = 16.5, FORE = 16.5, ANK = 7;

  /* ---------- small drawing toolbox ---------- */
  function mk(tag, a, p) { var e = document.createElementNS(NS, tag); for (var k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; }
  function n(v) { return Math.round(v * 100) / 100; }
  function frame(ox, oy, a) { var c = cos(a), s = sin(a); return function (x, y) { return [ox + x * c - y * s, oy + x * s + y * c]; }; }
  function put(d, f) { return d.replace(/(-?[\d.]+),(-?[\d.]+)/g, function (_, x, y) { var p = f(+x, +y); return n(p[0]) + ',' + n(p[1]); }); }
  function pt(p) { return n(p[0]) + ',' + n(p[1]); }
  function oval(x, y, rx, ry) { var k = 0.5523, a = rx * k, b = ry * k; return 'M' + n(x - rx) + ',' + n(y) + ' C' + [[x - rx, y - b], [x - a, y - ry], [x, y - ry]].map(pt).join(' ') + ' C' + [[x + a, y - ry], [x + rx, y - b], [x + rx, y]].map(pt).join(' ') + ' C' + [[x + rx, y + b], [x + a, y + ry], [x, y + ry]].map(pt).join(' ') + ' C' + [[x - a, y + ry], [x - rx, y + b], [x - rx, y]].map(pt).join(' ') + 'Z'; }
  function mid(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; }
  /* where the elbow or knee goes so that a limb of two fixed lengths reaches its target */
  function solve(a, b, l1, l2, side) {
    var dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 0.01, m = l1 + l2 - 0.15;
    if (d > m) { b = [a[0] + dx / d * m, a[1] + dy / d * m]; dx = b[0] - a[0]; dy = b[1] - a[1]; d = m; }
    var q = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(max(0, l1 * l1 - q * q)) * side;
    return { a: a, j: [a[0] + dx / d * q + dy / d * h, a[1] + dy / d * q - dx / d * h], b: b };
  }
  function spine(L, soft) {
    var m1 = mid(L.a, L.j, 1 - soft), m2 = mid(L.j, L.b, soft), o = [L.a, mid(L.a, m1, 0.5), m1];
    [0.25, 0.5, 0.75].forEach(function (t) { o.push(mid(mid(m1, L.j, t), mid(L.j, m2, t), t)); });
    o.push(m2, mid(m2, L.b, 0.5), L.b); return o;
  }
  function smooth(ps, first) {
    var s = (first || 'M') + pt(ps[0]);
    for (var i = 1; i < ps.length - 1; i++) s += ' Q' + pt(ps[i]) + ' ' + pt(mid(ps[i], ps[i + 1], 0.5));
    return s + ' L' + pt(ps[ps.length - 1]);
  }
  /* a tapering sleeve or trouser leg. lo and hi pick a slice across its width, so the same call draws the shadow side */
  function tube(ps, ws, lo, hi, cap) {
    var A = [], B = [], N = ps.length;
    ps.forEach(function (p, i) {
      var q = ps[max(0, i - 1)], r = ps[min(N - 1, i + 1)], dx = r[0] - q[0], dy = r[1] - q[1], d = Math.hypot(dx, dy) || 1;
      var t = i / (N - 1) * (ws.length - 1), k = min(ws.length - 2, Math.floor(t)), w = ws[k] + (ws[k + 1] - ws[k]) * (t - k);
      A.push([p[0] - dy / d * w * lo, p[1] + dx / d * w * lo]); B.push([p[0] - dy / d * w * hi, p[1] + dx / d * w * hi]);
    });
    var r = n(Math.hypot(A[0][0] - B[0][0], A[0][1] - B[0][1]) / 2), a0 = pt(A[0]); // cap rounds off the shoulder end
    return smooth(A) + ' ' + smooth(B.reverse(), 'L') + (cap ? ' A' + r + ' ' + r + ' 0 0 1 ' + a0 : '') + 'Z';
  }

  /* ---------- poses: where the body, hands and feet are ---------- */
  var BASE = { px: 0, py: -48, lean: -0.05, sk: 0, hd: 0, look: 0, dip: 0, hnx: 0, hny: 0, hfx: 0, hfy: 0, pn: 1, pf: 1, fnx: -5.5, fny: 0, fna: 0, ffx: 7, ffy: 0, ffa: 0, lid: 0.3, eye: 0.75, watch: 0.6, held: 0, mouth: 0, touch: 0, fade: 1, bend: 0 };
  function pose(o) { var p = Object.assign({}, BASE, o); return p; }
  function pockets(p) {
    var T = frame(p.px, p.py, p.lean);
    if (p.pn > 0.99) { var a = T(-10.5, 3); p.hnx = a[0]; p.hny = a[1]; }
    if (p.pf > 0.99) { var b = T(10.5, 2); p.hfx = b[0]; p.hfy = b[1]; }
    return p;
  }
  function ease(t) { t = max(0, min(1, t)); return t * t * (3 - 2 * t); }
  function foot(ph, S) { // one foot through one stride
    ph = ((ph % 1) + 1) % 1;
    if (ph < 0.6) { var u = ph / 0.6, e = max(0, (u - 0.62) / 0.38), hl = max(0, 1 - u / 0.16); return [S - 2 * S * u + e * 2, -e * e * 4.6, -hl * 0.3 + e * e * 0.62]; }
    var v = (ph - 0.6) / 0.4, k = ease(v); return [-S + 2 * S * k, -4.6 * (1 - v) * (1 - v) - 4.2 * sin(v * PI), 0.62 * (1 - k) - 0.3 * k];
  }
  function target(c, t) {
    var br = sin(t * 1.35), p;
    switch (c.state) {
      case 'walk': case 'carry': {
        var f = c.phase / (2 * PI), a = foot(f, 14.5), b = foot(f + 0.5, 14.5), m = c.mv;
        p = pose({ py: -47.5 + m * (1.9 - 1.0 * cos(f * 4 * PI)), lean: -0.07, sk: 0.03 - 0.1 * m * sin(f * 2 * PI) + 0.1 * m, hd: 0.03 * sin(f * 4 * PI) * m, look: 0.35, dip: 0.02, lid: 0.32,
          fnx: -5 * (1 - m) + (a[0] - 2) * m, fny: a[1] * m, fna: a[2] * m, ffx: 7 * (1 - m) + (b[0] + 3) * m, ffy: b[1] * m, ffa: b[2] * m });
        if (c.state === 'carry') { p.pn = p.pf = 0; p.lean = -0.1; p.hnx = 17; p.hny = -57; p.hfx = 23; p.hfy = -58; }
        return pockets(p);
      }
      case 'sit': case 'type': case 'sleep': {
        var z = c.state === 'sleep';
        p = pose({ px: -13, py: -27.5, lean: (z ? 0.74 : 0.62) + 0.012 * br, sk: 0.5, hd: z ? 0.36 : 0.03 + 0.03 * sin(t * 0.33), look: z ? 0.1 : 0.45 + 0.45 * sin(t * 0.47), lid: z ? 1 : 0.34, eye: z ? 0 : 0.85,
          pn: 0, pf: 0, hnx: 20, hny: -32 + 0.3 * br, hfx: 23, hfy: -32.6 + 0.3 * br, fnx: 6, ffx: 14, watch: z ? 0.25 : 0.95, held: 1, bend: 1 });
        return p;
      }
      case 'rest': // at ease in his own armchair: sat back, legs out towards the fire, watch loose in his hand
        return pose({ px: -16, py: -28, lean: -0.1 + 0.012 * br, sk: 0.3, hd: 0.05 + 0.03 * sin(t * 0.33), look: 0.5 + 0.35 * sin(t * 0.3), lid: 0.4, eye: 0.8, pn: 0, pf: 0, hnx: 3, hny: -37 + 0.4 * br, hfx: 13, hfy: -34.5 + 0.2 * br, fnx: 12, ffx: 22, ffa: -0.12, watch: 0.8, held: 1, bend: 1, mouth: 0.8 });
      case 'work': { // busy: the watch is open in his palm and he reads its light
        p = pose({ lean: 0.03 + 0.01 * br, hd: 0.17 + 0.02 * sin(t * 0.8), look: 0.55, lid: 0.42, eye: 1, watch: 1.15 + 0.15 * sin(t * 2.6), held: 1, pn: 0, hnx: 17, hny: -60 + 0.6 * br });
        return pockets(p);
      }
      case 'break': { // stare, then a slow touch, as if to feel how it feels
        var u = c.once ? min(c.since, 5.2) : c.since % 8, r = ease((u - 2.1) / 1.5) * (1 - ease((u - 6.4) / 1.1));
        p = pose({ px: r * 4, lean: 0.05 + 0.15 * r, hd: 0.1 + 0.06 * r, look: 0.75, lid: 0.12 + 0.24 * r, eye: 1.1, watch: 0.5 + 0.7 * r, touch: r > 0.96 ? 1 : 0, pf: 1 - min(1, r * 5), fnx: -8 - 2 * r, ffx: 9 + 3 * r });
        p.pf = 1; pockets(p); p.pf = 1 - min(1, r * 5); var q = frame(p.px, p.py, p.lean)(10.5, 2); p.hfx = q[0] + (43 - q[0]) * r; p.hfy = q[1] + (-54 - q[1]) * r - 6 * sin(r * PI);
        return p;
      }
      case 'celebrate': { // one nod, like he expected it
        var w = c.once ? min(c.since, 3) : c.since % 3.4, d = ease((w - 0.55) / 0.3) * (1 - ease((w - 1.15) / 0.5));
        p = pose({ lean: -0.07 + 0.03 * d, hd: 0.34 * d, dip: d, look: 0.4, lid: 0.3 + 0.7 * d, eye: 0.9, watch: 0.7 + 0.5 * ease((w - 1.2) / 0.5) * (1 - ease((w - 2.2) / 0.8)), mouth: ease((w - 0.9) / 0.5) });
        return pockets(p);
      }
      case 'hand': p = pose({ lean: 0.06, look: 0.7, pf: 0, hfx: 40, hfy: -62, watch: 0.8 }); return pockets(p);
      case 'off': p = pose({ lean: 0.03, hd: 0.26, lid: 1, eye: 0, watch: 0, fade: 0.36 }); return pockets(p);
      default: { // idle: still body, moving eyes, always scanning the room
        var s = sin(t * 0.42), lk = Math.sign(s) * ease(min(1, Math.abs(s) * 2.2));
        p = pose({ lean: -0.05 + 0.008 * br, py: -48 + 0.35 * br, look: 0.25 + 0.75 * lk, hd: 0.02 * lk });
        return pockets(p);
      }
    }
  }

  /* ---------- build ---------- */
  function build(c) {
    var id = 'rmn' + (++uid), df = mk('defs', {}, c.el);
    [['e', COL.glow, 0.75], ['w', '#eda352', 0.55]].forEach(function (r) {
      var q = mk('radialGradient', { id: id + r[0] }, df); mk('stop', { offset: 0, 'stop-color': r[1], 'stop-opacity': r[2] }, q); mk('stop', { offset: 0.35, 'stop-color': r[1], 'stop-opacity': r[2] * 0.4 }, q); mk('stop', { offset: 1, 'stop-color': r[1], 'stop-opacity': 0 }, q);
    });
    c.shadow = mk('ellipse', { rx: 20, ry: 3.8, fill: '#000', opacity: 0.42 }, c.el);
    c.root = mk('g', {}, c.el);
    c.aura = mk('circle', { r: 30, fill: 'url(#' + id + 'w)' }, c.root);
    c.body = mk('g', {}, c.root);
    c.rim = mk('path', { fill: COL.rim, stroke: COL.rim, opacity: 0.85, 'stroke-width': 3.5, 'stroke-linejoin': 'round' }, c.body);
    c.sil = mk('path', { fill: COL.ink, stroke: COL.ink, 'stroke-width': 3.8, 'stroke-linejoin': 'round' }, c.body);
    c.e = {};
    var S = function (name, fill, sw, extra) { c.e[name] = mk('path', Object.assign({ fill: fill, stroke: sw ? COL.ink : 'none', 'stroke-width': sw || 0, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, extra), c.body); };
    var L = function (name, col, w) { S(name, 'none', w, { stroke: col }); };
    S('tail', COL.scarfD, 1); S('tailL', COL.scarf); L('tailF', COL.scarfL, 0.9);
    S('armF', COL.coatD, 1); S('handF', COL.skinD, 1);
    S('lining', COL.liningD, 1);
    S('legF', COL.jeanD, 1); S('bootF', COL.bootD, 1); S('soleF', '#8a6a48', 0.8);
    c.nearLeg = mk('g', {}, c.body); var bodyG = c.body; c.body = c.nearLeg;
    S('legN', COL.jean, 1); S('legNs', COL.jeanD); L('legNk', '#56648a', 0.9); S('bootN', COL.boot, 1); S('bootNs', COL.bootD); S('soleN', COL.sole, 0.8); L('lace', '#d8b48a', 0.8);
    c.body = bodyG;
    S('shirt', COL.shirt, 1); S('shirtS', COL.shirtD); S('belt', '#5a3a26', 0.8);
    S('colF', COL.coatD, 1); S('panF', COL.coatD, 1); S('lapF', COL.lining, 0.9);
    S('panN', COL.coat, 1.1); S('panNs', COL.coatD); S('lapN', COL.lining, 0.9); L('seam', COL.coatD, 1.1); S('fadeB', COL.fade); S('pkt', '#443a3b', 0.9); L('worn', COL.coatL, 1); S('patch', COL.patch, 0.8); L('stitch', COL.thread, 0.75); S('btn', '#8a7a6a', 0.7); L('rip', '#8a98bd', 0.9); L('lit', COL.coatL, 1); L('trace', COL.glow, 0.9);
    S('cig', COL.paper, 0.6); S('cigF', COL.filter); S('pocket', COL.coatL, 0.9);
    c.sitMark = mk('g', {}, c.body); S('flap', COL.coat); L('flapL', COL.ink, 1.1);
    L('loop', COL.ink, 2.2); L('loopL', COL.chain, 1); L('chain', COL.ink, 2.4); L('chainL', COL.chain, 1.1);
    c.eg = mk('circle', { r: 13, fill: 'url(#' + id + 'w)' }, c.body);
    S('case', COL.brass, 1.1); S('dial', COL.glow); S('dialH', COL.glowHot); L('ticks', '#5a3a1a', 0.8); L('crack', '#7a5428', 0.6); S('lidW', '#8a5a24', 0.9);
    S('ear', COL.skinD, 1); S('head', COL.skin, 1); S('headS', COL.skinD); S('stub', '#5b3626', 0, { opacity: 0.55 }); S('under', COL.glow, 0, { opacity: 0 }); S('gloss', COL.skinL); S('gloss2', '#fff0d2');
    S('shade', '#140f18', 0, { opacity: 0.84 }); L('nose', COL.skinD, 1.1); L('mouth', '#2a1412', 1.25);
    c.eh = mk('ellipse', { rx: 11, ry: 7, fill: 'url(#' + id + 'e)' }, c.body);
    S('eyeN', COL.glow); S('eyeF', COL.glow); L('lids', '#7b5a3a', 1);
    L('brow', COL.ink, 1.5); L('scarO', COL.skinD, 1.7); L('scar', COL.glow, 0.7);
    L('wireO', COL.ink, 2); L('wire', '#7a6248', 0.9); S('port', '#7a6248', 0.7);
    S('scB', COL.scarfD, 1); S('scA', COL.scarf, 1.1); S('scS', COL.scarfD); L('scL', COL.scarfL, 1.1); S('scE', COL.scarf, 1.1); S('scEs', COL.scarfD); L('scEf', COL.scarfD, 0.9); S('col', COL.coat, 1.1); S('colS', COL.coatD); L('colL', COL.coatL, 1);
    S('armN', COL.coat, 1.3); S('armNs', COL.coatD); S('armNf', COL.fade); L('armNl', COL.coatD, 1); S('elb', COL.patch, 0.8); L('elbS', COL.thread, 0.75); S('cuff', COL.lining, 0.9); S('handN', COL.skin, 1); L('fing', COL.skinD, 0.8);
    c.eg2 = mk('circle', { r: 9, fill: 'url(#' + id + 'e)', opacity: 0 }, c.body);
    c.bits = []; for (var i = 0; i < 9; i++) c.bits.push(mk('rect', { width: 3.2, height: 3.2, x: -1.6, y: -1.6, fill: i % 3 ? COL.scarf : COL.glow }, c.root));
  }

  var HEAD = 'M-10.6,-3.4 C-10.8,-10.6 -5.2,-14.6 1.2,-14.5 C7.8,-14.4 11.9,-10.2 12.1,-4.8 C12.2,-3.4 11.5,-2.2 11.7,-0.8 C11.9,1.4 12.1,2.8 11.6,5 C11.1,7.6 10.4,9.8 8.8,11.6 C7.2,13.3 4.4,13.6 2.4,13 C-1,12 -4.4,9.4 -6.2,6.4 C-9,4.6 -10.5,0.6 -10.6,-3.4Z';
  function draw(c) {
    var p = c.P, E = c.e, sil = [], frozen = c.frozen;
    function set(k, d) { E[k].setAttribute('d', d); }
    function part(k, d) { set(k, d); sil.push(d); }
    var T = frame(p.px, p.py, p.lean), K = frame(p.px, p.py, p.sk + p.lean * 0.12), Kf = frame(p.px, p.py, p.sk * 0.6 + p.lean * 0.12);
    // legs
    function leg(k, hx, fx, fy, fa) {
      var L = solve(frame(p.px, p.py, p.lean * 0.3)(hx, 1), [fx - sin(fa) * 0, fy - ANK], THIGH, SHIN, 1), s = spine(L, 0.34), W = [5.9, 5.6, 4.9, 4.6, 4.7];
      var B = frame(L.b[0], L.b[1], fa);
      part('leg' + k, tube(s, W, -1, 1));
      part('boot' + k, put('M-4.6,-5.4 C-1.6,-6.6 2.2,-6.6 4.8,-5.2 L5,-1.2 C8.4,-0.6 11.6,0.6 12,3.6 L12.1,5 L-5.2,5 C-5.6,1.6 -4.8,-2.2 -4.6,-5.4Z', B));
      part('sole' + k, put('M-5.6,4.4 L12.4,4.4 L12.2,7 L6,7 L5.4,6.2 L2.6,6.2 L2,7 L-5.4,7Z', B));
      return { L: L, s: s, W: W, B: B };
    }
    leg('F', 4.2, p.ffx, p.ffy, p.ffa);
    var ln = leg('N', -3.6, p.fnx, p.fny, p.fna);
    set('legNs', tube(ln.s, ln.W, 0.25, 1)); set('bootNs', put('M-4.6,-5.4 L-0.6,-6.2 L-1,1 C0,3 3,3.6 6,4.4 L-5.2,4.8 C-5.6,1.6 -4.8,-2.2 -4.6,-5.4Z', ln.B));
    set('lace', put('M1.2,-3.6 L4.4,-3.2 M1.6,-1.4 L5,-0.8', ln.B));
    var kn = ln.L.j, kd = mid(ln.L.j, ln.L.b, 0.16); set('legNk', 'M' + pt([kn[0] + 0.6, kn[1] - 1.6]) + ' L' + pt([kd[0] + 2.9, kd[1] - 1.2]) + ' M' + pt([kn[0] + 0.4, kn[1] + 1.4]) + ' L' + pt([kd[0] + 2.4, kd[1] + 1.2]));
    var sat = p.bend > 0.5, hp0 = frame(p.px, p.py, 0.12); ['flap', 'flapL'].forEach(function (k) { E[k].setAttribute('display', sat ? 'inline' : 'none'); });
    if (sat) { c.e.flap.setAttribute('opacity', n(ease((p.bend - 0.5) * 3))); c.e.flapL.setAttribute('opacity', n(ease((p.bend - 0.5) * 3))); set('flap', put('M-10,-9 L3,-8 C6,-4 6,3 3.6,8.6 L-9,8.4 C-12,3 -12,-4 -10,-9Z', hp0)); set('flapL', put('M4.4,-6 C6.2,-2 5.8,4 3.6,8.6 L-4,8.8', hp0)); }
    var home = p.bend > 0.5 ? c.sitMark : E.shirt; if (c.nearLeg.nextSibling !== home) c.body.insertBefore(c.nearLeg, home);
    // coat
    part('lining', put('M-11,-6 L11,-6 ', T) + 'L' + [K(13.5, 20), K(9, 21.6), K(4, 20.4), K(-2, 22), K(-10, 21)].map(pt).join(' L') + 'Z');
    var body = put('M-8,-30 L9,-30 L10,-4 L9.4,2.6 L-7,2.6 L-9,-6Z', T); part('shirt', body);
    set('shirtS', put('M-2,-30 L2.6,-30 L2,-14 L4,2.4 L-3,2.4Z', T)); set('belt', put('M-7,-0.6 L9.8,-1 L9.6,2.8 L-7,3Z', T));
    part('colF', put('M7,-31 C9.4,-37 12.6,-41 15.6,-40.4 C18,-37.6 17.8,-32 16,-28Z', T));
    part('panF', put('M6,-32 C11,-33 17.6,-31.4 18.8,-26.4 C18.8,-18 14.6,-8 13.4,-1', T) + ' L' + [Kf(16, 12), Kf(16.8, 20.4), Kf(14.6, 21), Kf(13.4, 23), Kf(11.4, 20.8), Kf(9.4, 22.4)].map(pt).join(' L') + ' L' + pt(T(9.6, -4)) + ' L' + pt(T(7.6, -18)) + 'Z');
    set('lapF', 'M' + pt(T(6.4, -30)) + ' L' + pt(T(9, -29)) + ' L' + pt(T(9.4, -18)) + ' L' + pt(T(11, -4)) + ' L' + pt(Kf(11, 20.4)) + ' L' + pt(Kf(9.4, 22)) + ' L' + pt(T(9.6, -4)) + ' L' + pt(T(7.6, -18)) + 'Z');
    part('panN', put('M-3,-33 C-10,-34.6 -19.4,-33 -20.4,-26.4 C-20.2,-18 -15,-9 -13.4,-1', T) + ' C' + [K(-14.6, 6), K(-16.4, 13), K(-18.6, 21.4)].map(pt).join(' ') + ' L' + [K(-16.4, 23.4), K(-14.4, 21.8), K(-11.8, 24.6), K(-9.6, 22.8), K(-6.4, 24.2), K(-4.4, 22), K(-1.8, 23.6), K(1.6, 21.8)].map(pt).join(' L') + ' C' + [K(1.4, 12), T(1.4, 2), T(1.6, -8)].map(pt).join(' ') + ' L' + pt(T(2.4, -22)) + 'Z');
    set('panNs', put('M-20.4,-26.4 C-20.2,-18 -15,-9 -13.4,-1', T) + ' C' + [K(-14.6, 6), K(-16.4, 13), K(-18.6, 21.4)].map(pt).join(' ') + ' L' + [K(-16.4, 23.4), K(-14.4, 21.8), K(-11.8, 24.6)].map(pt).join(' L') + ' C' + [K(-9.4, 14), T(-9.4, 4), T(-8.2, -6)].map(pt).join(' ') + ' C' + [T(-7.4, -14), T(-10, -22), T(-13, -28)].map(pt).join(' ') + 'Z');
    set('lapN', 'M' + pt(T(2.4, -25)) + ' L' + pt(T(0.6, -24)) + ' L' + pt(T(0, -8)) + ' C' + [T(-0.2, 2), K(-0.2, 12), K(-0.2, 22.2)].map(pt).join(' ') + ' L' + pt(K(1.6, 21.8)) + ' C' + [K(1.4, 12), T(1.4, 2), T(1.6, -8)].map(pt).join(' ') + 'Z');
    // a coat that has seen every corner: creases, faded cloth, a patch, a big saggy pocket, one button gone
    set('seam', 'M' + pt(T(-5.4, -24)) + ' Q' + pt(T(-3.6, -20)) + ' ' + pt(T(-4.6, -17.6)) + ' M' + pt(T(-6.6, -4)) + ' Q' + pt(T(-3.4, -5.6)) + ' ' + pt(T(-1.4, -4)) + ' M' + pt(T(-5.6, -1.4)) + ' L' + pt(T(-2.6, -2.2)) + ' M' + pt(K(-2.6, 14.6)) + ' Q' + pt(K(-3.6, 18)) + ' ' + pt(K(-2.8, 21)));
    set('fadeB', 'M' + pt(T(-7.4, -31)) + ' C' + [T(-4, -31.6), T(-2, -30), T(0.4, -27)].map(pt).join(' ') + ' C' + [T(-2, -26.4), T(-5, -27), T(-8, -28.4)].map(pt).join(' ') + 'Z M' + [K(-4.2, 19.4), K(-1, 18), K(-0.6, 21.8), K(-1.8, 23), K(-4.2, 21.4)].map(pt).join(' L') + 'Z');
    set('pkt', 'M' + pt(K(-12.4, 4.6)) + ' L' + pt(K(-2.6, 3.4)) + ' L' + pt(K(-2.4, 6.6)) + ' L' + pt(K(-12.6, 8)) + 'Z');
    set('worn', 'M' + pt(K(-17.6, 20.8)) + ' L' + pt(K(-16.4, 22.2)) + ' M' + pt(K(-11.8, 23.4)) + ' L' + pt(K(-10, 21.8)) + ' M' + pt(K(-6.4, 23)) + ' L' + pt(K(-5, 21.4)) + ' M' + pt(K(-12, 7.4)) + ' L' + pt(K(-8.4, 6.9)) + ' M' + pt(K(-5.6, 6.6)) + ' L' + pt(K(-3, 6.2)) + ' M' + pt(T(-0.9, -14)) + ' L' + pt(T(-1, -10)) + ' M' + pt(K(-1.2, 9)) + ' L' + pt(K(-1.2, 12)));
    set('patch', 'M' + [K(-9.8, 11.6), K(-3.6, 11), K(-3.2, 17), K(-9.4, 17.8)].map(pt).join(' L') + 'Z');
    set('stitch', [[-8.4, 10.6, -8.3, 12.4], [-6, 10.4, -5.9, 12.2], [-4.2, 13, -2.4, 12.8], [-4, 15.4, -2.2, 15.2], [-5.4, 16.4, -5.3, 18.2], [-7.8, 16.8, -7.7, 18.6], [-10.6, 13.6, -8.8, 13.4], [-10.4, 16, -8.6, 15.8]].map(function (q) { return 'M' + pt(K(q[0], q[1])) + ' L' + pt(K(q[2], q[3])); }).join(' ') + ' M' + pt(T(-1.8, -2)) + ' l1,1.8');
    set('btn', put(oval(-1.9, -17.4, 1.2, 1.2) + ' ' + oval(-2, -9.6, 1.2, 1.2), T));
    set('lit', 'M' + pt(T(0.6, -20)) + ' L' + pt(T(0.7, -14)));
    set('trace', 'M' + pt(T(-1.8, -23.4)) + ' l0.1,0'); E.trace.setAttribute('display', 'none');
    // the cigarette he never lights: chest pocket, one end showing
    var cg = T; set('cig', put('M-6.4,-14.2 L-4.6,-20.6 L-2.5,-20 L-4.2,-13.8Z', cg)); set('cigF', put('M-5.4,-17.8 L-4.6,-20.6 L-2.5,-20 L-3.3,-17.2Z', cg)); set('pocket', put('M-8.4,-15.4 L-1.8,-14 L-2.1,-11.8 L-8.6,-13.2Z', cg));
    // arms
    var AW = [6.2, 6, 5.4, 5.1, 5];
    var aN = solve(T(-14.4, -26), [p.hnx, p.hny], UP, FORE, -1), aF = solve(T(13, -26), [p.hfx, p.hfy], UP, FORE, max(-1, min(1, p.pf * 2 - 1)));
    var sF = spine(aF, 0.32), sN = spine(aN, 0.32);
    part('armF', tube(sF, AW, -0.92, 0.92, 1));
    var fa = Math.atan2(aF.b[1] - aF.j[1], aF.b[0] - aF.j[0]), na = Math.atan2(aN.b[1] - aN.j[1], aN.b[0] - aN.j[0]);
    var HF = frame(aF.b[0], aF.b[1], fa), HN = frame(aN.b[0], aN.b[1], na);
    var hand = 'M-1.4,-3 C1.4,-4 5.4,-3.7 6.6,-2 C7.6,-0.5 7.2,2 5.4,3 C3,4 0,3.6 -1.4,2.8Z';
    E.handF.setAttribute('display', p.pf > 0.9 ? 'none' : 'inline'); if (p.pf <= 0.9) part('handF', put(hand, HF));
    part('armN', tube(sN, AW, -1, 1, 1)); set('armNs', tube(sN, AW, 0.2, 0.98, 1)); set('armNf', tube(sN.slice(0, 3), [4.6, 4.2, 3], -0.86, 0.1, 1));
    var EJ = frame(mid(aN.j, spine(aN, 0.32)[4], 0.7)[0], mid(aN.j, spine(aN, 0.32)[4], 0.7)[1], Math.atan2(aN.b[1] - aN.a[1], aN.b[0] - aN.a[0])); set('elb', put('M-4,-1.6 L3.6,-2 L4,3.4 L-3.6,3.8Z', EJ)); set('elbS', put('M-2.4,-2.6 L-2.3,-0.8 M1,-2.8 L1.1,-1 M3,0.6 L4.8,0.5 M-4.8,1 L-3,0.9 M-1.6,2.8 L-1.5,4.6 M1.8,2.6 L1.9,4.4', EJ));
    set('armNl', smooth(sN.slice(5).map(function (q) { return [q[0] + 0.8, q[1] - 0.6]; })));
    var showN = p.pn <= 0.9; ['handN', 'fing'].forEach(function (k) { E[k].setAttribute('display', showN ? 'inline' : 'none'); });
    set('cuff', put(showN ? 'M-2.6,-5.4 L0.4,-5.1 L-0.4,-2 L0.6,0.4 L-0.2,2.6 L0.4,5.1 L-2.6,5.4Z' : 'M-0.4,-6 L1.8,-6 L1.2,-2 L2,1 L1.4,3 L1.8,6 L-0.4,6Z', HN));
    if (showN) { part('handN', put(hand, HN)); set('fing', put('M3.4,-0.8 L7,-0.6 M3.2,1.2 L6.6,1.4', HN)); }
    // the watch: hangs at the hip, or sits in his palm
    var hip = T(5.6, 1), sw = p.sk * 1.6 + (frozen ? 0 : 0.05 * sin(c.time * 1.9)), hang = [hip[0] + sin(-sw) * 15 + 1.6, hip[1] + cos(sw) * 15], w0;
    var up = ease((-p.hny - 40) / 16) * p.held, dang = [HN(5, 0)[0] + 1.5 - sw * 2, HN(5, 0)[1] + 13], palm = mid(dang, HN(5.4, -5.6), up);
    w0 = mid(hang, palm, p.held); c.watchAt = w0;
    var C = frame(w0[0], w0[1], -sw * 0.6 * (1 - up) + 0.2 * up), cs = mid(hip, HN(4.4, 1.5), p.held * (1 - up)), top = C(0, -9.6);
    var cd = 'M' + pt(cs) + ' Q' + pt([(cs[0] + top[0]) / 2 + 1 + 3 * up, (cs[1] + top[1]) / 2 + 0.5 + 8.5 * up]) + ' ' + pt(top);
    set('chain', cd); set('chainL', cd);
    part('case', put(oval(0, 0, 5.9, 5.9) + ' M-1.5,-5.6 L-1.5,-7.6 L1.5,-7.6 L1.5,-5.6Z ' + oval(0, -9, 1.9, 1.7), C)); set('dial', put(oval(0, 0, 4.6, 4.6), C)); set('dialH', put(oval(0, 0, 2.5, 2.5), C)); set('lidW', put('M5.4,-3.2 C9.4,-5.4 11.4,-1.6 10.4,2 C9.4,5 6.4,4.8 5.4,2.8Z', C));
    var tk = ''; for (var h = 0; h < 12; h++) { var ha = h * PI / 6, r0 = h % 3 ? 3.5 : 2.9; tk += 'M' + n(sin(ha) * r0) + ',' + n(-cos(ha) * r0) + ' L' + n(sin(ha) * 4.1) + ',' + n(-cos(ha) * 4.1) + ' '; } set('ticks', put(tk, C)); set('crack', put('M4,2 L2.4,1.6 L2,2.6 L0.8,2.4 M2,2.6 L2.2,4', C));
    var lp = 'M' + pt(hip) + ' Q' + pt(T(3.6, 8)) + ' ' + pt(K(0.4, 3.4)); set('loop', lp); set('loopL', lp);
    var wg = min(1, p.watch); E.dial.setAttribute('opacity', n(0.18 + 0.82 * wg)); E.dialH.setAttribute('opacity', n(wg)); 
    c.eg.setAttribute('cx', n(w0[0])); c.eg.setAttribute('cy', n(w0[1])); c.eg.setAttribute('opacity', n(wg)); c.eg.setAttribute('r', n(12 + 8 * p.watch));
    c.aura.setAttribute('cx', n(w0[0])); c.aura.setAttribute('cy', n(w0[1])); c.aura.setAttribute('r', n(30 + 24 * p.watch)); c.aura.setAttribute('opacity', n(0.5 * p.watch));
    // head: features slide across the skull to turn it
    var nk = T(2.6, -33), H0 = frame(nk[0] + 1 + p.dip * 1.6 + p.lean * 4, nk[1] - 13 + p.dip * 2.4, p.hd), H = function (x, y) { return H0(x * 0.95, y * 0.95); }, lk = (p.look - 0.4) * 2.3;
    var F = function (x, y) { return H(x + lk * (1 - 0.35 * Math.abs(x - 3) / 9), y); };
    part('head', put(HEAD, H)); part('ear', put(oval(-7.2 + 0, 1.4, 2.5, 3.3), function (x, y) { return H(x - lk * 0.5, y); }));
    set('headS', put('M-10.6,-3.4 C-10.8,-9.6 -6.4,-13.8 -0.6,-14.4 C-4.6,-10 -5,-5 -3.4,-1 C-1.6,4 1.4,8.8 6.6,13 C4.4,13.5 3.4,13.3 2.4,13 C-1,12 -4.4,9.4 -6.2,6.4 C-9,4.6 -10.5,0.6 -10.6,-3.4Z', H));
    set('stub', put('M-2.6,5.4 C0,8.4 2,6.2 5,5.8 C8,5.6 10,6 11.4,5.4 C11,7.8 10.3,9.9 8.8,11.6 C7.2,13.3 4.4,13.6 2.4,13 C-0.4,12.2 -2.8,10.2 -4.4,8.2Z', H));
    set('under', put('M-1,9.6 C2,12 7,11.6 11.2,6.4 C10.9,8.4 10.2,10.2 8.8,11.6 C7.2,13.3 4.4,13.6 2.4,13 C1,12.6 -0.6,11.4 -1,9.6Z', H)); E.under.setAttribute('opacity', n(max(0, p.held * wg * 0.5)));
    set('gloss', put('M1.4,-13.4 C6.6,-13.4 10.6,-10 10.9,-5.6 C9,-9.2 5.6,-11.6 1.4,-13.4Z', H)); set('gloss2', put('M3.4,-11.6 C5.4,-11 7,-10 8,-8.6 C6,-9 4.4,-10 3.4,-11.6Z', H));
    set('shade', put('M-3.4,-2.8 C0,-4 9.4,-4 12.1,-2.9 C12,0 12,1.4 11,2.5 C9.6,3.4 7.4,3 6.4,1 C5.6,0.6 5,0.7 4.4,1.2 C3.2,3.6 -0.4,3.9 -2,2.2 C-3.2,0.8 -3.4,-1 -3.4,-2.8Z', function (x, y) { return x > 11 ? H(x - 0.4, y) : F(x, y); }));
    set('nose', put('M6.4,1.6 C7,3.2 8.4,4.6 8.2,5.4 C7.6,6 6.4,6 5.8,5.6', F));
    set('mouth', put('M3.2,' + n(8.8 - p.mouth * 0.2) + ' L6,8.9 L9.2,' + n(8.7 - p.mouth * 1.5), F));
    var op = max(0, 1 - max(p.lid, c.blinkT > 0 ? 1 : 0)), hh = 2.6 * op;
    function eye(x, w) { return put('M' + n(x - w) + ',' + n(1.4 - hh) + ' L' + n(x + w) + ',' + n(1.2 - hh) + ' C' + n(x + w) + ',1.5 ' + n(x + w * 0.5) + ',1.8 ' + n(x) + ',1.8 C' + n(x - w * 0.5) + ',1.8 ' + n(x - w) + ',1.6 ' + n(x - w) + ',' + n(1.4 - hh) + 'Z', F); }
    var on = op > 0.08 && p.eye > 0.02; ['eyeN', 'eyeF'].forEach(function (k) { E[k].setAttribute('display', on ? 'inline' : 'none'); }); E.lids.setAttribute('display', on ? 'none' : 'inline');
    if (on) { set('eyeN', eye(0.9, 2.3)); set('eyeF', eye(8.6, 1.9)); } else set('lids', put('M-1.2,0.8 L3,1 M7,0.9 L10.4,0.8', F));
    var ec = F(4.4, 0.4); c.eh.setAttribute('cx', n(ec[0])); c.eh.setAttribute('cy', n(ec[1])); c.eh.setAttribute('opacity', n(on ? min(1, p.eye) * 0.45 : 0));
    set('brow', put('M-3.4,-2.9 L3.8,-3.8 M6.9,-3.9 L11.4,-3.2', F));
    var sc = put('M4.6,-12.6 L3.6,-9.4 L5.4,-7.6 L4.6,-4.2 M5.4,-7.6 L8,-6.6', F); set('scarO', sc); set('scar', sc); E.scar.setAttribute('opacity', n(min(1, 0.35 + p.eye * 0.65)));
    var wr = 'M' + pt(H(-8.4, -1.4)) + ' C' + [H(-12, 0), H(-12.6, 5), T(-9, -34)].map(pt).join(' '); set('wireO', wr); set('wire', wr); set('port', put(oval(-8.4, -1.6, 1.3, 1.3), H));
    // scarf: wrap, a short end on the chest, a long end behind that comes apart into scraps
    part('scB', put('M-9.6,-32.6 C-10,-38 -4,-40 3,-39.8 C10,-39.6 13.6,-37 13,-32.4 C9,-29 -5,-28.6 -9.6,-32.6Z', T));
    part('scA', put('M-10.6,-31.4 C-8.6,-36.6 -1,-33.6 4,-34 C9,-34.4 12.6,-36.6 13.8,-33 C14.6,-28.6 9,-25.4 3,-25.4 C-4,-25.4 -10.4,-27 -10.6,-31.4Z', T));
    set('scS', put('M-10.6,-31.4 C-9,-28.6 -3,-27.4 3,-27.6 C8,-27.8 12,-29.6 13.9,-32 C14,-28 8.6,-25.4 3,-25.4 C-4,-25.4 -10.4,-27 -10.6,-31.4Z', T)); set('scL', put('M-7,-33 C-3,-32.4 1,-31.4 5,-32 M7.6,-32.6 L10.6,-33.6', T));
    var es = frame(T(4.6, -27.4)[0], T(4.6, -27.4)[1], p.lean * 0.45 + p.sk * 0.7);
    part('scE', put('M-3.4,-0.6 L3.6,-0.8 L4.6,13 L2.6,12.2 L1.4,14.2 L-0.2,12.6 L-2,14 L-3,12.4Z', es)); set('scEs', put('M-3.4,-0.6 L-0.8,-0.6 L-1,12.8 L-2,14 L-3,12.4Z', es)); set('scEf', put('M-2.4,9.4 L4,9.2', es));
    part('col', put('M-15.4,-28.6 C-16.4,-36 -14.6,-42.6 -10.6,-44 C-7.4,-42 -5.4,-36.6 -0.4,-31.4 C-3,-28 -9,-26.6 -15.4,-28.6Z', T)); set('colS', put('M-15.4,-28.6 C-16.4,-36 -14.6,-42.6 -10.6,-44 C-11.8,-38 -11,-32 -7,-27.8 C-9.6,-27.4 -12.6,-27.7 -15.4,-28.6Z', T)); set('colL', put('M-9.6,-42 C-8,-39.6 -6,-36 -3,-32.8', T));
    var a0 = T(-9.4, -31), ps = [a0], ang = PI - 0.62 - 0.42 * min(1, c.flow) + p.lean * 0.3; // behind and down, lifted by movement
    for (var i = 1; i < 7; i++) { ang += (i < 3 ? -0.2 : -0.06) * (1 - 0.75 * c.flow) + (frozen ? 0.05 * (i % 2 ? 1 : -1) : 0.13 * sin(c.wave - i * 0.95)); var q = ps[i - 1]; ps.push([q[0] + cos(ang) * 5.2, q[1] - sin(ang) * -5.2 * 1]); }
    c.scarf = ps.map(function (q) { return [q[0] - a0[0], q[1] - a0[1]]; });
    var TW = [3.6, 4.4, 4.2, 3.7, 3.1]; part('tail', tube(ps, TW, -1, 1)); set('tailL', tube(ps, TW, -0.95, 0.15)); var e5 = ps[5], e4 = ps[4]; set('tailF', 'M' + pt([e4[0] - 0.4, e4[1] - 2.6]) + ' L' + pt([e4[0] + 0.6, e4[1] + 2.6]) + ' M' + pt([e5[0] - 0.2, e5[1] - 2]) + ' L' + pt([e5[0] + 0.7, e5[1] + 2]));
    var tip = ps[6], hem = K(-17, 20);
    c.bits.forEach(function (b, i) {
      var life = ((frozen ? 0.13 * i : c.time * (0.2 + 0.03 * (i % 4))) + i * 0.37) % 1, o = i % 3 === 2 ? hem : tip, s = (1.35 - life) * (i % 2 ? 1 : 0.75);
      b.setAttribute('transform', 'translate(' + n(o[0] - 1 - life * (13 + 9 * c.flow) - (i % 4)) + ',' + n(o[1] + 2 - life * 17 + 3 * sin(i * 2 + life * 5) - (i % 3)) + ') rotate(' + n(life * 90 + i * 30) + ') scale(' + n(s) + ')');
      b.setAttribute('opacity', n(min(1, life * 6) * (1 - life) * p.fade));
    });
    c.eg2.setAttribute('opacity', n(p.touch * (0.75 + 0.25 * sin(c.time * 5)))); var ft = HF(6, 0); c.eg2.setAttribute('cx', n(ft[0])); c.eg2.setAttribute('cy', n(ft[1]));
    var all = sil.join(' '); c.sil.setAttribute('d', all); c.rim.setAttribute('d', all);
    c.rim.setAttribute('transform', 'translate(1.15,-0.8)'); c.body.setAttribute('opacity', n(p.fade));
    c.root.setAttribute('transform', 'translate(' + n(c.x) + ',' + n(c.y) + ') scale(' + n((c.faceX < 0 ? -1 : 1) * max(0.5, Math.abs(c.faceX)) * c.scale) + ',' + c.scale + ')');
    c.shadow.setAttribute('cx', n(c.x + c.facing * p.px * c.scale + (0))); c.shadow.setAttribute('cy', n(c.y + 1)); c.shadow.setAttribute('rx', n(20 * c.scale)); c.shadow.setAttribute('ry', n(3.8 * c.scale));
  }

  var STATES = ['idle', 'walk', 'sit', 'type', 'carry', 'sleep', 'celebrate', 'hand', 'work', 'break', 'off', 'rest'];
  function create(kind, o) {
    o = o || {};
    var c = { kind: 'ramone', label: 'Ramone', role: 'assistant', el: mk('g', { 'class': 'crew crew-ramone' }), scale: o.scale || 1, x: 0, y: 0, facing: 1, faceX: 1, state: 'idle', since: 0, once: !!o.once, moving: 0, mv: 0, phase: 0, flow: 0, wave: Math.random() * 6, age: 9, off: null, time: Math.random() * 20, blink: 3, blinkT: 0, P: null, D: { torso: 33, headR: 13, thigh: THIGH, shin: SHIN }, cfg: { hat: 'none' }, ph: 47 };
    build(c);
    c.setPos = function (x, y) { c.x = x; c.y = y; };
    c.setFacing = function (f) { c.facing = f < 0 ? -1 : 1; };
    c.setState = function (s) { if (STATES.indexOf(s) < 0) throw new Error('Unknown state ' + s); if (s !== c.state) { c.state = s; c.since = 0; c.fresh = true; } };
    Object.defineProperty(c, 'forceShut', { get: function () { return !!c.shut; }, set: function (v) { if (!!v !== !!c.shut) { c.shut = !!v; c.fresh = true; } } });
    c.setAlarm = c.setStyle = c.setPalette = function () {};
    c.walkSpeed = function () { return 2 * 14.5 / (0.6 * 1.3) * c.scale; };
    c.holdPoint = function () { return { x: c.x + c.facing * 23 * c.scale, y: c.y - 62 * c.scale }; };
    c.headPoint = function () { return { x: c.x, y: c.y - 104 * c.scale }; };
    c.tick = function (dt, frozen) {
      c.frozen = !!frozen;
      if (!frozen) { c.time += dt; c.since += dt; c.blink -= dt; if (c.blink < 0) { c.blink = 4 + Math.random() * 4; c.blinkT = 0.13; } if (c.blinkT > 0) c.blinkT -= dt; } else c.blinkT = 0;
      c.mv += (c.moving - c.mv) * (1 - Math.exp(-dt * 7)); c.flow += (c.mv - c.flow) * (1 - Math.exp(-dt * 3));
      if (!frozen) c.wave += dt * (1.7 + 2.6 * c.flow); // its own clock: time times a changing speed would make the scarf thrash
      if (!frozen) c.phase += dt * 2 * PI / 1.3 * c.mv;
      c.faceX += (c.facing - c.faceX) * (1 - Math.exp(-dt * 11)); if (Math.abs(c.faceX - c.facing) < 0.02) c.faceX = c.facing;
      var g2 = target(c, c.time);
      if (c.forceShut && c.state !== 'off') { g2.lid = 1; g2.eye = 0; g2.watch = 0.15; g2.hd = 0.2; }
      if (c.fresh && c.P) { c.off = {}; for (var q in g2) c.off[q] = c.P[q] - g2[q]; c.age = 0; }
      c.fresh = false; c.age += frozen ? 1 : dt;
      if (c.off) { var x = c.age * 8.5, w = (1 + x) * Math.exp(-x); if (w < 0.004) c.off = null; else for (var q2 in g2) g2[q2] += c.off[q2] * w; }
      c.P = g2;
      draw(c);
    };
    c.tick(0.016, true); return c;
  }
  function snapshot(kind, state, o) {
    o = o || {}; var c = create('ramone', { scale: o.scale || 1 }); c.time = o.time == null ? 3.2 : o.time; c.since = { 'break': 4.6, celebrate: 0.98 }[state] || 0; c.forceShut = !!o.closed; c.setState(state); c.since = { 'break': 4.6, celebrate: 0.98 }[state] || 0;
    if (state === 'walk' || state === 'carry') { c.moving = 1; c.mv = 1; c.flow = 1; c.phase = o.phase == null ? 0.35 : o.phase; }
    c.P = null; c.tick(0.05, true); var hp = c.holdPoint();
    return { svg: c.el.innerHTML, top: (state === 'sit' || state === 'sleep' ? 82 : 106) * c.scale, hold: { x: hp.x, y: hp.y }, ph: 47 * c.scale };
  }

  if (g.Crew) {
    var oc = g.Crew.create, os = g.Crew.snapshot;
    g.Crew.create = function (k, o) { return k === 'ramone' ? create(k, o) : oc(k, o); };
    g.Crew.snapshot = function (k, s, o) { return k === 'ramone' ? snapshot(k, s, o) : os(k, s, o); };
  }
  g.Ink = { mk: mk, n: n, frame: frame, put: put, pt: pt, oval: oval, mid: mid, solve: solve, spine: spine, smooth: smooth, tube: tube, ease: ease, foot: foot };
  g.Ramone = { create: create, snapshot: snapshot, COL: COL, STATES: STATES };
})(typeof window !== 'undefined' ? window : this);
