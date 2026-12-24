/* Crew: reusable character module for the lock house. Original art, no dependencies.
 *
 *   const c = Crew.create('sparks', { style: 'ink', palette: { main: '#3d8ef0' }, scale: 1 });
 *   parent.appendChild(c.el);
 *   c.setPos(x, floorY); c.setFacing(1); c.setState('walk'); c.moving = 1;
 *   each frame: c.tick(dtSeconds);
 *
 * States: idle, walk, sit, type, carry, sleep, celebrate, hand (hand a crate over).
 * Styles: paper, ink, lamp. Palette keys: main, under, accent, trim, skin, hair, hat.
 */
(function (g) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var uid = 0;
  var DEG = 180 / Math.PI;
  var STATES = ['idle', 'walk', 'sit', 'type', 'carry', 'sleep', 'celebrate', 'hand'];
  var EXTRA_STATES = ['work']; // standing at a bench with hands busy

  function mk(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    if (attrs) for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function h2r(h) { h = h.replace('#', ''); if (h.length === 3) h = h.split('').map(function (c) { return c + c; }).join(''); var n = parseInt(h, 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function r2h(r, g2, b) { return '#' + [r, g2, b].map(function (v) { return Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0'); }).join(''); }
  function shade(h, a) { var c = h2r(h); return a < 0 ? r2h(c[0] * (1 + a), c[1] * (1 + a), c[2] * (1 + a)) : r2h(c[0] + (255 - c[0]) * a, c[1] + (255 - c[1]) * a, c[2] + (255 - c[2]) * a); }

  var STYLES = {
    paper: { label: 'Paper cut', head: 1.2, torso: 0.9, leg: 0.82, arm: 0.92, limb: 1.25, wid: 1.1, shade: 'flat', outline: null, ow: 0 },
    ink: { label: 'Ink', head: 1.02, torso: 1, leg: 1, arm: 1, limb: 1, wid: 1, shade: 'cel', outline: '#12111a', ow: 2.2 },
    mix: { label: 'Mix', head: 1.04, torso: 1, leg: 1, arm: 1, limb: 1.02, wid: 1, shade: 'cel', outline: '#0d0d16', ow: 2.3 },
    lamp: { label: 'Lamplight', head: 0.84, torso: 1.04, leg: 1.2, arm: 1.08, limb: 0.92, wid: 0.95, shade: 'soft', outline: null, ow: 0 }
  };

  var KINDS = {
    claude: { label: 'Claude', role: 'builder', build: { w: 1, h: 1 }, hat: 'tuft', body: 'apron',
      pal: { main: '#e8795a', under: '#f6e3c8', accent: '#f8dca6', trim: '#8a3f2b', skin: '#f1c9a5', hair: '#3b2a24' } },
    sparks: { label: 'Sparks', role: 'tests', build: { w: 1.22, h: 0.93, head: 1.02 }, hat: 'hardhat', body: 'overalls',
      pal: { main: '#3d8ef0', under: '#e6edf8', accent: '#ffd23f', trim: '#1d4f9c', skin: '#e8b894', hair: '#2b2118' } },
    bumper: { label: 'Bumper', role: 'routine updates', build: { w: 1.2, h: 0.9 }, hat: 'cap', body: 'vest', pack: true,
      pal: { main: '#3fc46d', under: '#e9efe6', accent: '#f4f1e2', trim: '#1d7a41', skin: '#c98d65', hair: '#241a14' } },
    tick: { label: 'Tick', role: 'scheduled jobs', build: { w: 0.8, h: 1.14 }, hat: 'tophat', body: 'coat', clock: true,
      pal: { main: '#f2c230', under: '#fff7d6', accent: '#fffbe8', trim: '#5a4408', skin: '#f0cfae', hair: '#4b3320', hat: '#2a2210' } },
    quill: { label: 'Quill', role: 'reporter', build: { w: 1.05, h: 1 }, hat: 'wizard', body: 'robe',
      pal: { main: '#9a63e0', under: '#e9dcff', accent: '#ffe9a8', trim: '#4f2a8e', skin: '#e3b79a', hair: '#d8d3e6' } },
    ramone: { label: 'Ramone', role: 'assistant', build: { w: 1.06, h: 1 }, hat: 'beanie', body: 'hoodie', phones: true, glasses: true, alarm: true,
      pal: { main: '#f59e1b', under: '#ffe2ad', accent: '#2b2f3a', trim: '#a35e00', skin: '#a8714a', hair: '#17120f', hat: '#2b2f3a' } }
  };

  function dims(st, cfg) {
    var b = cfg.build || {}, w = b.w || 1, h = b.h || 1;
    return {
      headR: 13 * st.head * (b.head || 1) * Math.sqrt(h), torso: 26 * st.torso * h, tw: 20 * st.wid * w,
      thigh: 18 * st.leg * h, shin: 18 * st.leg * h, upper: 15 * st.arm * h, fore: 14 * st.arm * h,
      limb: 7.4 * st.limb * Math.sqrt(w), legW: 9 * st.limb * Math.sqrt(w)
    };
  }

  /* ---------- poses ---------- */
  var KEYS = ['lean', 'tilt', 'shN', 'elN', 'shF', 'elF', 'hipN', 'knN', 'hipF', 'knF', 'hop'];
  function mix(a, b, t) { var o = {}; KEYS.forEach(function (k) { o[k] = a[k] + (b[k] - a[k]) * t; }); return o; }
  var sin = Math.sin, cos = Math.cos, max = Math.max, abs = Math.abs;
  function poseIdle(t) {
    return { lean: 0.03 + 0.012 * sin(t * 1.7), tilt: 0.04 * sin(t * 0.6), shN: 0.09 + 0.03 * sin(t * 1.9), elN: 0.18, shF: 0.05 + 0.03 * sin(t * 1.9 + 1), elF: 0.2, hipN: 0.05, knN: 0.07, hipF: -0.04, knF: 0.06, hop: 0 };
  }
  function poseSit(t) {
    return { lean: 0.04 + 0.01 * sin(t * 1.5), tilt: 0.03 * sin(t * 0.7), shN: 0.35, elN: 1.2, shF: 0.3, elF: 1.2, hipN: 1.45, knN: 1.45, hipF: 1.38, knF: 1.3, hop: 0 };
  }
  function poseWalk(c, t, carry) {
    var s = sin(c.phase), co = cos(c.phase), A = carry ? 0.44 : 0.58;
    var w = { lean: carry ? -0.05 : 0.08, tilt: -0.03, hipN: A * s, hipF: -A * s, knN: 0.12 + 0.95 * max(0, co), knF: 0.12 + 0.95 * max(0, -co),
      shN: -0.8 * A * s + 0.1, elN: 0.25 + 0.5 * max(0, -s), shF: 0.8 * A * s + 0.05, elF: 0.25 + 0.5 * max(0, s), hop: 0 };
    var p = mix(poseIdle(t), w, c.mv);
    if (carry) { p.shN = p.shF = 1.3; p.elN = p.elF = 0.42; p.lean = -0.04 * c.mv + 0.02; }
    return p;
  }
  function targetPose(c, t) {
    switch (c.state) {
      case 'walk': return poseWalk(c, t, false);
      case 'carry': return poseWalk(c, t, true);
      case 'sit': return poseSit(t);
      case 'type': var k = sin(t * 12) * 0.07, k2 = sin(t * 9 + 1.7) * 0.07, p = poseSit(t);
        p.lean = 0.1 + 0.012 * sin(t * 1.1); p.tilt = 0.14 + 0.03 * sin(t * 0.8); p.shN = 0.95 + k; p.elN = 1.05 + k2 * 1.5; p.shF = 0.9 + k2; p.elF = 1.1 + k; return p;
      case 'sleep': var q = poseSit(t); q.lean = 0.3 + 0.025 * sin(t * 1.3); q.tilt = 0.4 + 0.03 * sin(t * 1.3); q.shN = 0.25; q.elN = 1.0; q.shF = 0.2; q.elF = 1.1; return q;
      case 'celebrate': var b = abs(sin(t * 6.2)), cp = poseIdle(t);
        cp.lean = -0.05; cp.tilt = -0.1; cp.shN = 2.7 + 0.3 * sin(t * 12); cp.elN = 0.3; cp.shF = 2.6 + 0.3 * sin(t * 12 + 2); cp.elF = 0.3;
        cp.hipN = 0.2 + 0.25 * b; cp.knN = 0.2 + 0.6 * b; cp.hipF = -0.1; cp.knF = 0.2 + 0.5 * b; cp.hop = b * 10; return cp;
      case 'work': var wp = poseIdle(t); wp.lean = 0.12 + 0.01 * sin(t * 1.2); wp.tilt = 0.12; wp.shN = 0.8 + 0.05 * sin(t * 9); wp.elN = 1.0 + 0.1 * sin(t * 11); wp.shF = 0.75 + 0.05 * sin(t * 8 + 1); wp.elF = 1.05; return wp;
      case 'hand': var hp = poseWalk(c, t, false); hp.shN = 1.45; hp.elN = 0.1; hp.shF = 1.4; hp.elF = 0.1; hp.lean = 0.07; return hp;
      default: return poseIdle(t);
    }
  }
  function fk(D, P) {
    var dp = function (h, k) { return D.thigh * cos(h) + D.shin * cos(h - k); };
    var ph = max(dp(P.hipN, P.knN), dp(P.hipF, P.knF)) + 4;
    var sy = D.torso - 5, l = P.lean, sx = sy * sin(l), sh = sy * cos(l);
    var arm = function (s, e) { var a = s + l, b = a + e; return { x: sx + D.upper * sin(a) + D.fore * sin(b), y: sh - D.upper * cos(a) - D.fore * cos(b) }; };
    return { ph: ph, handN: arm(P.shN, P.elN), handF: arm(P.shF, P.elF), head: { x: (D.torso + D.headR) * sin(l), y: (D.torso + D.headR) * cos(l) } };
  }

  /* ---------- build ---------- */
  function build(c) {
    var st = STYLES[c.styleName], cfg = KINDS[c.kind], D = dims(st, cfg), R = D.headR, pal = c.pal;
    c.D = D; c.cfg = cfg; c.st = st;
    while (c.el.firstChild) c.el.removeChild(c.el.firstChild);
    var id = 'cw' + (++uid) + '_', defs = mk('defs', null, c.el), grads = {}, gn = 0;
    function fill(col) {
      if (st.shade === 'flat') return col;
      if (grads[col]) return grads[col];
      var gid = id + (gn++), lg = mk('linearGradient', { id: gid, x1: 0, y1: 0, x2: 1, y2: 0 }, defs);
      var stops = st.shade === 'cel' ? [[0, shade(col, -0.3)], [0.4, shade(col, -0.3)], [0.4, col], [1, col]] : [[0, shade(col, -0.4)], [0.5, col], [1, shade(col, 0.2)]];
      stops.forEach(function (s) { mk('stop', { offset: s[0], 'stop-color': s[1] }, lg); });
      return (grads[col] = 'url(#' + gid + ')');
    }
    var sa = st.outline ? { stroke: st.outline, 'stroke-width': st.ow, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' } : (st.shade === 'flat' ? { stroke: 'rgba(255,255,255,.2)', 'stroke-width': 1 } : {});
    function shape(parent, tag, attrs, col, noStroke) {
      var a = Object.assign({}, attrs, { fill: col === 'none' ? 'none' : fill(col) });
      if (!noStroke) Object.assign(a, sa);
      return mk(tag, a, parent);
    }
    function plain(parent, tag, attrs) { return mk(tag, attrs, parent); }
    var far = function (col) { return shade(col, -0.22); };

    c.shadow = mk('ellipse', { cx: 0, cy: 0, rx: 17, ry: 3.6, fill: '#000', opacity: st.shade === 'soft' ? 0.5 : 0.35 }, c.el);
    c.fxg = mk('g', null, c.el);
    c.root = mk('g', null, c.el);
    if (st.shade === 'flat') {
      var f = mk('filter', { id: id + 'f', x: '-30%', y: '-30%', width: '170%', height: '170%' }, defs);
      mk('feDropShadow', { dx: 1.6, dy: 2.4, stdDeviation: 0, 'flood-color': '#000', 'flood-opacity': 0.4 }, f);
      c.root.setAttribute('filter', 'url(#' + id + 'f)');
    }
    var pv = mk('g', null, c.root); c.pelvis = pv;
    var robe = cfg.body === 'robe';
    function makeLeg(col, shoeCol, isFar) {
      var hip = mk('g', null, pv), lw = D.legW * (robe ? 1.7 : 1);
      shape(hip, 'rect', { x: -lw / 2, y: -lw * 0.4, width: lw, height: D.thigh + lw * 0.8, rx: lw / 2 }, col);
      var sh = mk('g', null, hip);
      shape(sh, 'rect', { x: -lw / 2 * (robe ? 1.1 : 0.92), y: -lw * 0.4, width: lw * (robe ? 1.1 : 0.92), height: D.shin + lw * 0.4, rx: lw / 2 }, col);
      var ft = mk('g', null, sh);
      shape(ft, 'rect', { x: -4, y: D.shin - 3, width: 15, height: 7, rx: 3.2 }, shoeCol);
      return { hip: hip, shin: sh, foot: ft, off: D.thigh, shinLen: D.shin };
    }
    var legCol = cfg.body === 'overalls' ? pal.main : (cfg.body === 'robe' ? shade(pal.main, -0.1) : (cfg.body === 'coat' ? shade(pal.trim, 0.1) : shade(pal.main, -0.35)));
    if (cfg.body === 'hoodie') legCol = '#3a3f52';
    if (cfg.body === 'apron') legCol = '#4a4f66';
    if (cfg.body === 'vest') legCol = '#4a5263';
    var shoe = cfg.body === 'robe' ? pal.accent : shade(pal.trim, -0.1);
    c.legF = makeLeg(far(legCol), far(shoe), true);
    c.legN = makeLeg(legCol, shoe, false);
    c.torso = mk('g', null, pv);
    var tg = c.torso, tw = D.tw, T = D.torso;
    // far arm
    function makeArm(col, handCol, parent, cuff) {
      var sg = mk('g', { }, parent), lw = D.limb * (cfg.body === 'robe' ? 1.25 : 1);
      shape(sg, 'rect', { x: -lw / 2, y: -lw * 0.45, width: lw, height: D.upper + lw * 0.8, rx: lw / 2 }, col);
      var eg = mk('g', null, sg);
      shape(eg, 'rect', { x: -lw * 0.46, y: -lw * 0.4, width: lw * 0.92, height: D.fore + lw * 0.3, rx: lw / 2 }, col);
      if (cuff) shape(eg, 'rect', { x: -lw * 0.55, y: D.fore - lw * 0.55, width: lw * 1.1, height: lw * 0.55, rx: 2 }, cuff);
      shape(eg, 'circle', { cx: 0, cy: D.fore + 1.2, r: lw * 0.55 }, handCol);
      return { sh: sg, el: eg, up: D.upper };
    }
    var shy = -T + 5;
    var armFg = mk('g', { transform: 'translate(0,' + shy + ')' }, tg);
    var sleeve = cfg.body === 'overalls' || cfg.body === 'apron' || cfg.body === 'robe' || cfg.body === 'vest' ? (cfg.body === 'overalls' || cfg.body === 'vest' ? pal.under : pal.main) : pal.main;
    if (cfg.body === 'apron') sleeve = pal.main;
    c.armF = makeArm(far(sleeve), far(pal.skin), armFg, cfg.body === 'robe' ? far(pal.accent) : null);
    // backpack for bumper
    if (cfg.pack) {
      var pk = mk('g', null, tg);
      shape(pk, 'rect', { x: -tw / 2 - 11, y: -T + 2, width: 14, height: T * 0.82, rx: 4 }, pal.trim);
      shape(pk, 'rect', { x: -tw / 2 - 8, y: -T + 6, width: 8, height: 5, rx: 2 }, pal.accent);
    }
    // robe cape
    if (cfg.body === 'robe') {
      c.cape = mk('g', { transform: 'translate(' + (-tw / 2 + 2) + ',' + (-T + 4) + ')' }, tg);
      shape(c.cape, 'path', { d: 'M0,0 L-12,' + (T + D.thigh * 0.9) + ' L8,' + (T + D.thigh * 0.8) + ' Z' }, shade(pal.main, -0.35));
    }
    // body
    var tcol = (cfg.body === 'overalls' || cfg.body === 'vest') ? pal.under : pal.main;
    if (cfg.body === 'apron') tcol = pal.main;
    shape(tg, 'rect', { x: -tw / 2, y: -T, width: tw, height: T + 3, rx: Math.min(8, tw / 2.2) }, tcol);
    switch (cfg.body) {
      case 'apron':
        shape(tg, 'rect', { x: -tw * 0.3, y: -T * 0.68, width: tw * 0.62, height: T * 0.7, rx: 3 }, pal.accent);
        var ax = tw * 0.01, ay = -T * 0.38;
        [0, 60, 120].forEach(function (a) { var r = a / DEG; plain(tg, 'line', { x1: ax - 4.2 * cos(r), y1: ay - 4.2 * sin(r), x2: ax + 4.2 * cos(r), y2: ay + 4.2 * sin(r), stroke: pal.trim, 'stroke-width': 1.8, 'stroke-linecap': 'round' }); });
        shape(tg, 'rect', { x: -tw / 2 - 1, y: -T * 0.18, width: tw + 2, height: 4.5, rx: 2 }, pal.trim);
        break;
      case 'overalls':
        shape(tg, 'rect', { x: -tw * 0.34, y: -T * 0.62, width: tw * 0.68, height: T * 0.66, rx: 3 }, pal.main);
        shape(tg, 'rect', { x: -tw * 0.28, y: -T + 1, width: 4, height: T * 0.4, rx: 1.5 }, pal.main);
        shape(tg, 'rect', { x: tw * 0.14, y: -T + 1, width: 4, height: T * 0.4, rx: 1.5 }, pal.main);
        shape(tg, 'rect', { x: -tw * 0.14, y: -T * 0.5, width: tw * 0.3, height: T * 0.2, rx: 2 }, pal.trim);
        plain(tg, 'circle', { cx: -tw * 0.26, cy: -T * 0.58, r: 1.5, fill: pal.accent });
        plain(tg, 'circle', { cx: tw * 0.26, cy: -T * 0.58, r: 1.5, fill: pal.accent });
        break;
      case 'vest':
        shape(tg, 'rect', { x: -tw / 2, y: -T * 0.78, width: tw, height: T * 0.78, rx: 3 }, pal.main);
        plain(tg, 'rect', { x: -tw / 2, y: -T * 0.5, width: tw, height: 3.2, fill: pal.accent });
        plain(tg, 'rect', { x: -tw / 2, y: -T * 0.28, width: tw, height: 3.2, fill: pal.accent });
        break;
      case 'coat':
        shape(tg, 'path', { d: 'M' + (-tw * 0.18) + ',' + (-T) + ' L0,' + (-T * 0.45) + ' L' + (tw * 0.18) + ',' + (-T) + ' Z' }, pal.under);
        shape(tg, 'rect', { x: -tw / 2, y: -T * 0.22, width: tw, height: T * 0.24 + 3, rx: 3 }, shade(pal.main, -0.2));
        shape(tg, 'circle', { cx: tw * 0.12, cy: -T * 0.48, r: 6.6 }, pal.accent);
        plain(tg, 'line', { x1: tw * 0.12, y1: -T * 0.48, x2: tw * 0.12, y2: -T * 0.48 - 4.2, stroke: pal.trim, 'stroke-width': 1.4, 'stroke-linecap': 'round' });
        c.tickHand = plain(tg, 'line', { x1: tw * 0.12, y1: -T * 0.48, x2: tw * 0.12 + 3.6, y2: -T * 0.48, stroke: pal.trim, 'stroke-width': 1.4, 'stroke-linecap': 'round' });
        shape(tg, 'path', { d: 'M' + (-tw * 0.1) + ',' + (-T + 3) + ' l-4,-3 l0,7 z M' + (tw * 0.1) + ',' + (-T + 3) + ' l4,-3 l0,7 z' }, pal.trim);
        break;
      case 'robe':
        shape(tg, 'path', { d: 'M' + (-tw * 0.4) + ',' + (-T) + ' L0,' + (-T * 0.62) + ' L' + (tw * 0.4) + ',' + (-T) + ' Z' }, pal.accent);
        shape(tg, 'rect', { x: -tw / 2, y: -T * 0.2, width: tw, height: 4, rx: 2 }, pal.accent);
        c.flap = mk('g', { transform: 'translate(0,' + (-T * 0.16) + ')' }, tg);
        shape(c.flap, 'path', { d: 'M' + (-tw * 0.36) + ',0 L' + (tw * 0.36) + ',0 L' + (tw * 0.5) + ',' + (D.thigh * 1.1) + ' L' + (-tw * 0.5) + ',' + (D.thigh * 1.1) + ' Z' }, pal.main);
        plain(c.flap, 'circle', { cx: 0, cy: D.thigh * 0.55, r: 2.4, fill: pal.accent });
        break;
      case 'hoodie':
        shape(tg, 'rect', { x: -tw * 0.32, y: -T * 0.34, width: tw * 0.64, height: T * 0.3, rx: 4 }, shade(pal.main, -0.18));
        plain(tg, 'line', { x1: tw * 0.16, y1: -T + 3, x2: tw * 0.16, y2: -T * 0.36, stroke: shade(pal.trim, -0.1), 'stroke-width': 1.3 });
        plain(tg, 'circle', { cx: tw * 0.05, cy: -T * 0.78, r: 1.4, fill: pal.accent });
        plain(tg, 'circle', { cx: tw * 0.27, cy: -T * 0.78, r: 1.4, fill: pal.accent });
        break;
    }
    // head
    var hg = mk('g', { transform: 'translate(0,' + (-T + 2) + ')' }, tg); c.headG = hg;
    var hh = mk('g', { transform: 'translate(0,' + (-R * 0.95) + ')' }, hg);
    if (cfg.body === 'hoodie') shape(hh, 'circle', { cx: -R * 0.55, cy: R * 0.7, r: R * 0.62 }, shade(pal.main, -0.25));
    shape(hg, 'rect', { x: -3, y: -4, width: 6, height: 7 }, shade(pal.skin, -0.12), true);
    var cid = id + 'c';
    var cp = mk('clipPath', { id: cid }, defs); mk('ellipse', { cx: 0, cy: 0, rx: R, ry: R * 0.98 }, cp);
    plain(hh, 'ellipse', { cx: -R * 0.05, cy: 0, rx: R, ry: R * 0.98, fill: 'none' });
    shape(hh, 'circle', { cx: -R * 0.85, cy: R * 0.1, r: R * 0.2 }, shade(pal.skin, -0.1));
    shape(hh, 'ellipse', { cx: 0, cy: 0, rx: R, ry: R * 0.98 }, pal.skin);
    var hair = mk('g', { 'clip-path': 'url(#' + cid + ')' }, hh);
    if (cfg.hat !== 'tophat' || true) plain(hair, 'ellipse', { cx: -R * 0.3, cy: -R * 0.74, rx: R * 1.14, ry: R * 0.76, fill: fill(pal.hair) });
    if (cfg.hat === 'wizard') plain(hair, 'rect', { x: -R * 1.1, y: -R * 0.2, width: R * 0.55, height: R * 1.4, fill: fill(pal.hair) });
    // face
    var ey = R * 0.06, er = Math.max(1.7, R * 0.115);
    c.eyes = mk('g', null, hh);
    [R * 0.16, R * 0.62].forEach(function (ex) { plain(c.eyes, 'ellipse', { cx: ex, cy: ey, rx: er, ry: er * 1.25, fill: '#1b1722' }); if (c.styleName === 'lamp' || c.styleName === 'ink' || c.styleName === 'mix') plain(c.eyes, 'circle', { cx: ex + er * 0.35, cy: ey - er * 0.45, r: er * 0.38, fill: '#fff' }); });
    c.eyesShut = mk('g', { display: 'none' }, hh);
    [R * 0.16, R * 0.62].forEach(function (ex) { plain(c.eyesShut, 'path', { d: 'M' + (ex - er * 1.2) + ',' + ey + ' q' + (er * 1.2) + ',' + (er * 1.1) + ' ' + (er * 2.4) + ',0', stroke: '#1b1722', 'stroke-width': 1.5, fill: 'none', 'stroke-linecap': 'round' }); });
    c.mouths = {
      smile: plain(hh, 'path', { d: 'M' + (R * 0.36) + ',' + (R * 0.5) + ' q' + (R * 0.17) + ',' + (R * 0.2) + ' ' + (R * 0.36) + ',0', stroke: '#2a1a1a', 'stroke-width': 1.5, fill: 'none', 'stroke-linecap': 'round' }),
      flat: plain(hh, 'path', { d: 'M' + (R * 0.4) + ',' + (R * 0.55) + ' l' + (R * 0.3) + ',0', stroke: '#2a1a1a', 'stroke-width': 1.5, fill: 'none', 'stroke-linecap': 'round', display: 'none' }),
      open: plain(hh, 'ellipse', { cx: R * 0.55, cy: R * 0.56, rx: R * 0.17, ry: R * 0.2, fill: '#3a1218', display: 'none' })
    };
    shape(hh, 'circle', { cx: R * 0.98, cy: R * 0.2, r: R * 0.15 }, shade(pal.skin, -0.06));
    if (cfg.glasses) {
      [R * 0.16, R * 0.62].forEach(function (ex) { plain(hh, 'circle', { cx: ex, cy: ey, r: R * 0.25, fill: 'rgba(255,255,255,.12)', stroke: '#1b1722', 'stroke-width': 1.4 }); });
      plain(hh, 'line', { x1: R * 0.4, y1: ey, x2: R * 0.38, y2: ey, stroke: '#1b1722', 'stroke-width': 1.4 });
    }
    // hats
    var hc = pal.hat || pal.main;
    switch (cfg.hat) {
      case 'tuft':
        shape(hh, 'path', { d: 'M' + (-R * 0.4) + ',' + (-R * 0.8) + ' L' + (-R * 0.2) + ',' + (-R * 1.55) + ' L' + (-R * 0.02) + ',' + (-R * 0.95) + ' L' + (R * 0.22) + ',' + (-R * 1.7) + ' L' + (R * 0.34) + ',' + (-R * 0.9) + ' L' + (R * 0.62) + ',' + (-R * 1.35) + ' L' + (R * 0.6) + ',' + (-R * 0.62) + ' Z' }, pal.hair);
        plain(hh, 'line', { x1: -R * 0.25, y1: -R * 0.55, x2: R * 0.35, y2: -R * 0.78, stroke: pal.main, 'stroke-width': 2.6, 'stroke-linecap': 'round' });
        break;
      case 'hardhat':
        shape(hh, 'path', { d: 'M' + (-R * 1.1) + ',' + (-R * 0.2) + ' A' + (R * 1.1) + ',' + (R * 1.0) + ' 0 0 1 ' + (R * 1.1) + ',' + (-R * 0.2) + ' Z' }, pal.accent);
        shape(hh, 'rect', { x: -R * 1.2, y: -R * 0.3, width: R * 3.0, height: R * 0.22, rx: R * 0.11 }, shade(pal.accent, -0.12));
        plain(hh, 'rect', { x: -R * 0.08, y: -R * 1.18, width: R * 0.26, height: R * 0.7, rx: 2, fill: shade(pal.accent, -0.2) });
        c.hatLamp = plain(hh, 'circle', { cx: R * 1.02, cy: -R * 0.56, r: R * 0.22, fill: '#fff8c4', stroke: st.outline || 'none', 'stroke-width': st.ow ? 1.4 : 0 });
        break;
      case 'cap':
        shape(hh, 'path', { d: 'M' + (-R * 1.05) + ',' + (-R * 0.18) + ' A' + (R * 1.05) + ',' + (R * 0.98) + ' 0 0 1 ' + (R * 1.05) + ',' + (-R * 0.18) + ' Z' }, pal.main);
        shape(hh, 'path', { d: 'M' + (R * 0.4) + ',' + (-R * 0.3) + ' L' + (R * 1.9) + ',' + (-R * 0.14) + ' Q' + (R * 1.8) + ',' + (-R * 0.0) + ' ' + (R * 0.5) + ',' + (-R * 0.14) + ' Z' }, shade(pal.main, -0.18));
        plain(hh, 'circle', { cx: 0, cy: -R * 1.0, r: 2.2, fill: pal.accent });
        break;
      case 'tophat':
        shape(hh, 'rect', { x: -R * 0.82, y: -R * 2.35, width: R * 1.64, height: R * 1.6, rx: 3 }, hc);
        plain(hh, 'rect', { x: -R * 0.82, y: -R * 1.1, width: R * 1.64, height: R * 0.3, fill: pal.main });
        shape(hh, 'ellipse', { cx: 0, cy: -R * 0.78, rx: R * 1.4, ry: R * 0.2 }, hc);
        break;
      case 'wizard':
        shape(hh, 'path', { d: 'M' + (-R * 1.1) + ',' + (-R * 0.55) + ' L' + (R * 1.1) + ',' + (-R * 0.55) + ' Q' + (R * 0.5) + ',' + (-R * 1.5) + ' ' + (R * 0.1) + ',' + (-R * 2.1) + ' Q' + (-R * 0.25) + ',' + (-R * 2.75) + ' ' + (-R * 1.05) + ',' + (-R * 2.5) + ' Q' + (-R * 0.4) + ',' + (-R * 2.2) + ' ' + (-R * 0.5) + ',' + (-R * 1.6) + ' Q' + (-R * 0.6) + ',' + (-R * 1.0) + ' ' + (-R * 1.1) + ',' + (-R * 0.55) + ' Z' }, pal.main);
        shape(hh, 'ellipse', { cx: 0, cy: -R * 0.55, rx: R * 1.55, ry: R * 0.2 }, shade(pal.main, -0.15));
        plain(hh, 'rect', { x: -R * 0.9, y: -R * 0.85, width: R * 1.8, height: R * 0.22, fill: pal.accent });
        plain(hh, 'circle', { cx: R * 0.15, cy: -R * 1.4, r: R * 0.17, fill: pal.accent });
        break;
      case 'beanie':
        shape(hh, 'path', { d: 'M' + (-R * 1.06) + ',' + (-R * 0.08) + ' A' + (R * 1.06) + ',' + (R * 1.06) + ' 0 0 1 ' + (R * 1.06) + ',' + (-R * 0.08) + ' Z' }, hc);
        shape(hh, 'rect', { x: -R * 1.1, y: -R * 0.42, width: R * 2.2, height: R * 0.34, rx: 3 }, pal.main);
        shape(hh, 'circle', { cx: -R * 0.05, cy: -R * 1.12, r: R * 0.2 }, pal.main);
        break;
    }
    if (cfg.phones) {
      plain(hh, 'path', { d: 'M' + (-R * 0.1) + ',' + (R * 0.1) + ' Q' + (-R * 0.05) + ',' + (-R * 1.5) + ' ' + (R * 0.05) + ',' + (-R * 1.2), stroke: '#15171f', 'stroke-width': 2.4, fill: 'none', display: 'none' });
      shape(hh, 'circle', { cx: -R * 0.1, cy: R * 0.22, r: R * 0.42 }, '#1c1f2a');
      plain(hh, 'circle', { cx: -R * 0.1, cy: R * 0.22, r: R * 0.26, fill: pal.main });
    }
    // near arm
    var armNg = mk('g', { transform: 'translate(0,' + shy + ')' }, tg);
    c.armN = makeArm(sleeve, pal.skin, armNg, cfg.body === 'robe' ? pal.accent : (cfg.body === 'overalls' || cfg.body === 'vest' ? pal.accent : null));
    c.armFg = armFg; c.armNg = armNg;
    // ramone alarm beacon
    if (cfg.alarm) {
      c.beacon = mk('g', { transform: 'translate(' + (tw * 0.12) + ',' + (-T - 1) + ')' }, tg);
      c.halo = plain(c.beacon, 'circle', { cx: 0, cy: -5, r: 15, fill: '#ffb020', opacity: 0 });
      shape(c.beacon, 'rect', { x: -4.5, y: -2, width: 9, height: 3.4, rx: 1.4 }, '#3a3f52');
      c.dome = shape(c.beacon, 'path', { d: 'M-4,-2 a4,4.4 0 0 1 8,0 Z' }, '#8a5a12');
    }
    // zzz layer (not mirrored)
    c.zz = mk('g', { opacity: 0 }, c.fxg);
    [0, 1, 2].forEach(function (i) { var tx = mk('text', { x: i * 7, y: -i * 9, 'font-family': 'Georgia,serif', 'font-weight': 700, 'font-size': 9 + i * 2.5, fill: '#cfd8ff' }, c.zz); tx.textContent = 'z'; });
    c.nearHand = c.armN; c.hasBuilt = true;
  }

  function setNode(n, tr) { n.setAttribute('transform', tr); }

  function apply(c) {
    var D = c.D, P = c.P, F = fk(D, P);
    c.ph = F.ph; c.fk = F;
    var fx = c.faceX;
    setNode(c.root, 'translate(' + c.x + ',' + c.y + ') scale(' + (fx * c.scale) + ',' + c.scale + ')');
    setNode(c.pelvis, 'translate(0,' + (-(F.ph + P.hop)) + ')');
    [['legN', 'hipN', 'knN'], ['legF', 'hipF', 'knF']].forEach(function (r) {
      var L = c[r[0]], h = P[r[1]], k = P[r[2]];
      setNode(L.hip, 'rotate(' + (-h * DEG) + ')');
      setNode(L.shin, 'translate(0,' + D.thigh + ') rotate(' + (k * DEG) + ')');
      setNode(L.foot, 'translate(0,' + D.shin + ') rotate(' + ((h - k) * DEG) + ') translate(0,' + (-D.shin) + ')');
    });
    setNode(c.torso, 'rotate(' + (P.lean * DEG) + ')');
    setNode(c.headG, 'translate(0,' + (-D.torso + 2) + ') rotate(' + (P.tilt * DEG) + ')');
    setNode(c.armN.sh, 'rotate(' + (-P.shN * DEG) + ')'); setNode(c.armN.el, 'translate(0,' + D.upper + ') rotate(' + (-P.elN * DEG) + ')');
    setNode(c.armF.sh, 'rotate(' + (-P.shF * DEG) + ')'); setNode(c.armF.el, 'translate(0,' + D.upper + ') rotate(' + (-P.elF * DEG) + ')');
    setNode(c.armNg, 'translate(0,' + (-D.torso + 5) + ')'); setNode(c.armFg, 'translate(0,' + (-D.torso + 5) + ')');
    if (c.flap) setNode(c.flap, 'translate(0,' + (-D.torso * 0.16) + ') rotate(' + (-c.sway * 22 - P.hipN * 6) + ' 0 0)');
    if (c.cape) setNode(c.cape, 'translate(' + (-D.tw / 2 + 2) + ',' + (-D.torso + 4) + ') rotate(' + (c.sway * 16 + 4) + ')');
    c.shadow.setAttribute('cx', c.x); c.shadow.setAttribute('cy', c.y + 1);
    var sh = 1 - Math.min(0.5, P.hop / 24);
    c.shadow.setAttribute('rx', 17 * c.scale * sh); c.shadow.setAttribute('ry', 3.6 * c.scale * sh);
    setNode(c.fxg, 'translate(' + c.x + ',' + c.y + ')');
  }

  function create(kind, opts) {
    opts = opts || {};
    var cfg = KINDS[kind];
    if (!cfg) throw new Error('Unknown crew kind ' + kind);
    var c = {
      kind: kind, label: cfg.label, role: cfg.role, el: mk('g', { class: 'crew crew-' + kind }),
      pal: Object.assign({}, cfg.pal, opts.palette), styleName: opts.style || 'paper', scale: opts.scale || 1,
      x: 0, y: 0, facing: 1, faceX: 1, state: 'idle', moving: 0, mv: 0, phase: 0, time: Math.random() * 10, blink: 2 + Math.random() * 3, alarm: 0, alarmOn: false,
      P: null, hasBuilt: false, sway: 0, lastX: 0
    };
    c.setPos = function (x, y) { c.x = x; c.y = y; };
    c.setFacing = function (f) { c.facing = f < 0 ? -1 : 1; };
    c.setState = function (s) { if (STATES.indexOf(s) < 0 && EXTRA_STATES.indexOf(s) < 0) throw new Error('Unknown state ' + s); c.state = s; face(c); };
    c.setStyle = function (n) { c.styleName = n; build(c); face(c); apply(c); };
    c.setPalette = function (p) { Object.assign(c.pal, p); build(c); face(c); apply(c); };
    c.setAlarm = function (on) { c.alarmOn = !!on; };
    c.walkSpeed = function () { var D = c.D, A = c.state === 'carry' ? 0.44 : 0.58, T = c.state === 'carry' ? 1.25 : 1.1; return 4 * (D.thigh + D.shin) * 0.78 * sin(A) / T * c.scale; };
    c.holdPoint = function () {
      var hn = c.fk.handN, hf = c.fk.handF, hx = (hn.x + hf.x) / 2, hy = (hn.y + hf.y) / 2;
      return { x: c.x + c.facing * (hx - 2) * c.scale, y: c.y - (c.ph + c.P.hop + hy - 7) * c.scale };
    };
    c.headPoint = function () { var f = c.fk; return { x: c.x + c.facing * f.head.x * c.scale, y: c.y - (c.ph + c.P.hop + f.head.y + c.D.headR * 0.4) * c.scale }; };
    c.tick = function (dt, frozen) {
      if (!frozen) c.time += dt;
      var t = c.time;
      c.mv += (c.moving - c.mv) * (1 - Math.exp(-dt * 8));
      if (!frozen) c.phase += dt * 2 * Math.PI / (c.state === 'carry' ? 1.25 : 1.1) * c.mv;
      c.faceX += (c.facing - c.faceX) * (1 - Math.exp(-dt * 14));
      if (abs(c.faceX - c.facing) < 0.02) c.faceX = c.facing;
      var tp = targetPose(c, t), k = 1 - Math.exp(-dt * (frozen ? 60 : 13));
      if (!c.P) c.P = tp; else KEYS.forEach(function (key) { c.P[key] += (tp[key] - c.P[key]) * k; });
      c.sway += ((c.mv * 0.5 * (frozen ? 0 : sin(c.phase * 2)) ) - c.sway) * (1 - Math.exp(-dt * 6));
      if (!frozen) { c.blink -= dt; if (c.blink < 0) { c.blink = 2.5 + Math.random() * 3.5; c.blinkT = 0.12; } if (c.blinkT > 0) c.blinkT -= dt; }
      var shut = c.state === 'sleep' || c.forceShut || c.blinkT > 0;
      c.eyes.setAttribute('display', shut ? 'none' : 'inline'); c.eyesShut.setAttribute('display', shut ? 'inline' : 'none');
      if (c.beacon) {
        c.alarm += ((c.alarmOn ? 1 : 0) - c.alarm) * (1 - Math.exp(-dt * 10));
        var pulse = c.alarmOn ? 0.55 + 0.45 * sin(t * 9) : 0;
        c.halo.setAttribute('opacity', (c.alarm * (frozen ? 0.6 : pulse) * 0.7).toFixed(3));
        c.dome.setAttribute('fill', c.alarmOn ? (pulse > 0.55 ? '#ffd45a' : '#ff9a1f') : '#8a5a12');
      }
      if (c.tickHand) { var a = t * 0.4; c.tickHand.setAttribute('x2', (c.D.tw * 0.12 + 3.6 * cos(a)).toFixed(2)); c.tickHand.setAttribute('y2', (-c.D.torso * 0.48 + 3.6 * sin(a)).toFixed(2)); }
      if (c.hatLamp && c.state === 'celebrate') c.hatLamp.setAttribute('fill', '#fff');
      var z = (c.state === 'sleep' || c.forceShut) ? 1 : 0, zo = +c.zz.getAttribute('opacity') || 0;
      c.zz.setAttribute('opacity', (zo + (z - zo) * 0.1).toFixed(3));
      if (z) { var hp = c.headPoint(), f = (t * 0.5) % 1; setNode(c.zz, 'translate(' + (hp.x - c.x + c.facing * 12) + ',' + (hp.y - c.y - 12 - f * 10) + ')'); }
      apply(c);
    };
    build(c); face(c);
    c.tick(0.016, true);
    return c;
  }

  function face(c) {
    var m = c.mouths; if (!m) return;
    var open = c.state === 'celebrate', flat = c.state === 'type' || c.state === 'carry' || c.state === 'sleep';
    m.smile.setAttribute('display', !open && !flat ? 'inline' : 'none');
    m.flat.setAttribute('display', flat ? 'inline' : 'none');
    m.open.setAttribute('display', open ? 'inline' : 'none');
  }

  function measure(styleName, kind, state) {
    var st = STYLES[styleName], cfg = KINDS[kind], D = dims(st, cfg);
    var fake = { state: state, mv: 0, phase: 0 }, P = targetPose(fake, 0), F = fk(D, P);
    return { ph: F.ph, handUp: F.ph + P.hop + (F.handN.y + F.handF.y) / 2, handFwd: (F.handN.x + F.handF.x) / 2, seat: F.ph, D: D };
  }

  function makeCrate(styleName, col, scale) {
    var st = STYLES[styleName], g2 = mk('g', null), s = scale || 1;
    var inner = mk('g', { transform: 'scale(' + s + ')' }, g2);
    var W = 24, H = 20;
    var a = st.outline ? { stroke: st.outline, 'stroke-width': 2, 'stroke-linejoin': 'round' } : { stroke: 'rgba(255,255,255,.25)', 'stroke-width': 1 };
    if (st.shade === 'flat') mk('rect', { x: -W / 2 + 1.6, y: -H / 2 + 2.4, width: W, height: H, rx: 3, fill: '#000', opacity: 0.35 }, inner);
    mk('rect', Object.assign({ x: -W / 2, y: -H / 2, width: W, height: H, rx: 3, fill: col }, a), inner);
    if (st.shade !== 'flat') mk('rect', { x: -W / 2 + (st.shade === 'cel' ? W * 0.62 : 0), y: -H / 2, width: st.shade === 'cel' ? W * 0.38 : W, height: H, rx: 3, fill: st.shade === 'cel' ? shade(col, -0.25) : 'rgba(0,0,0,.18)' }, inner);
    mk('rect', { x: -W / 2, y: -H / 2, width: W, height: 5, rx: 2, fill: shade(col, 0.28), opacity: 0.9 }, inner);
    mk('rect', { x: -2.4, y: -H / 2, width: 4.8, height: H, fill: '#f6efd8', opacity: 0.9 }, inner);
    if (st.outline) mk('rect', { x: -W / 2, y: -H / 2, width: W, height: H, rx: 3, fill: 'none', stroke: st.outline, 'stroke-width': 2 }, inner);
    return g2;
  }

  /* Static markup of one pose, for pages that draw characters as strings. Origin is the feet, facing right. */
  function snapshot(kind, state, o) {
    o = o || {};
    var c = create(kind, { style: o.style || 'mix', palette: o.palette, scale: o.scale || 1 });
    c.setPos(0, 0); c.facing = 1; c.faceX = 1; c.setState(state); c.forceShut = !!o.closed;
    if (o.alarm) c.setAlarm(true);
    if (state === 'walk' || state === 'carry') { c.moving = 1; c.mv = 1; c.phase = 1.1; }
    for (var i = 0; i < 40; i++) { c.tick(0.05, true); if (c.moving) c.mv = 1; }
    c.zz.setAttribute('opacity', o.closed || state === 'sleep' ? 1 : 0);
    var HAT = { tuft: 16, hardhat: 8, cap: 8, tophat: 32, wizard: 46, beanie: 10 }[c.cfg.hat] || 8;
    var top = (c.ph + c.D.torso + c.D.headR * 2 + HAT) * c.scale, hp = c.holdPoint();
    var out = { svg: c.el.innerHTML, top: top, hold: { x: hp.x, y: hp.y }, ph: c.ph * c.scale };
    return out;
  }

  g.Crew = { create: create, snapshot: snapshot, STATES: STATES, EXTRA_STATES: EXTRA_STATES, KINDS: KINDS, STYLES: STYLES, measure: measure, makeCrate: makeCrate, shade: shade, version: '1.0' };
})(typeof window !== 'undefined' ? window : this);
