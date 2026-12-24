/* The rest of the lock house crew: Claude, Sparks, Bumper, Tick and Quill. Load after crew.js and ramone.js.
 *
 * Each one has their own skeleton, clothes, face and way of moving, drawn with the same tools as Ramone (Ink):
 * hands and feet are placed first, limbs are solved to reach them, clothes are shapes over the result.
 * They answer to the same calls as before (Crew.create, Crew.snapshot, setState, tick), so the page does not change.
 * Units: feet at 0,0, facing right. */
(function (g) {
  'use strict';
  var I = g.Ink, mk = I.mk, n = I.n, frame = I.frame, put = I.put, pt = I.pt, oval = I.oval, mid = I.mid, tube = I.tube, ease = I.ease, shade = g.Crew.shade;
  var sin = Math.sin, cos = Math.cos, PI = Math.PI, max = Math.max, min = Math.min, abs = Math.abs, uid = 0;
  var INK = '#0b0a12', RIM = '#ffcf7a';
  var MEMBERS = {};

  /* ---------- shared poses. d is the member's skeleton; each member then adds their own habits ---------- */
  function base(d) { return { px: 0, py: -d.stand, lean: 0, sk: 0, hd: 0, look: 0.3, hop: 0, fnx: d.feet[0], fny: 0, fna: 0, ffx: d.feet[1], ffy: 0, ffa: 0, hnx: 0, hny: 0, hfx: 0, hfy: 0, lid: 0, smile: 0.6, open: 0, brow: 0, sit: 0, prop: 0, x1: 0, x2: 0 }; }
  function hang(d, p, k, a, reach) { // a hand hanging from its shoulder, swung forward by a
    var s = frame(p.px, p.py - p.hop, p.lean).apply(null, d.sh[k === 'n' ? 0 : 1]), L = (d.up + d.fore) * (reach || 0.94);
    p['h' + k + 'x'] = s[0] + sin(a) * L; p['h' + k + 'y'] = s[1] + cos(a) * L; return p;
  }
  function shared(c, t, d) {
    var p = base(d), br = sin(t * d.breath), f = c.phase / (2 * PI), m = c.mv;
    switch (c.state) {
      case 'walk': case 'carry': {
        var a = I.foot(f, d.stride), b = I.foot(f + 0.5, d.stride);
        p.py = -d.stand + m * (d.dipw - d.bob * cos(f * 4 * PI)); p.lean = d.walkLean * m; p.sk = 0.1 * m + 0.07 * m * sin(f * 4 * PI);
        p.fnx = d.feet[0] * (1 - m) + (a[0] + d.feet[0] * 0.3) * m; p.fny = a[1] * m; p.fna = a[2] * m; p.ffx = d.feet[1] * (1 - m) + (b[0] + d.feet[1] * 0.4) * m; p.ffy = b[1] * m; p.ffa = b[2] * m;
        var s = sin(f * 2 * PI + 0.6); hang(d, p, 'n', 0.12 - d.swing * s * m, 0.9); hang(d, p, 'f', 0.12 + d.swing * s * m, 0.9);
        if (c.state === 'carry') both(d, p, 0.62);
        break;
      }
      case 'sit': case 'type': case 'sleep': {
        var z = c.state === 'sleep'; p.sit = 1; p.px = -7; p.py = -25.5; p.lean = (z ? 0.24 : 0.04) + 0.012 * br; p.sk = 0; p.hd = z ? 0.34 + 0.03 * br : 0.03 * br; p.lid = z ? 1 : 0;
        p.fnx = -7 + d.thigh * 0.95; p.ffx = p.fnx + 6; p.fny = p.ffy = min(0, -(25.5 - d.shin - d.ank - 1)); p.smile = z ? 0.2 : 0.6;
        p.hnx = -7 + d.thigh * 0.8; p.hny = -33; p.hfx = -4 + d.thigh * 0.95; p.hfy = -33.5;
        if (c.state === 'type') { p.hnx += 5 + sin(t * 11); p.hny = -41 + sin(t * 13); p.hfx += 6; p.hfy = -41 + sin(t * 12 + 2); }
        break;
      }
      case 'hand': p.lean = 0.08; both(d, p, 0.6); p.smile = 0.9; break;
      default: p.lean = 0.01 * br; p.py += 0.35 * br; p.look = 0.3 + 0.4 * sin(t * 0.5); hang(d, p, 'n', 0.06 + 0.02 * br, 0.95); hang(d, p, 'f', 0.1 - 0.02 * br, 0.95);
    }
    if (c.state === 'off') { p.lid = 1; p.hd = 0.2; p.smile = 0.1; }
    return p;
  }
  function both(d, p, h) { var y = p.py + d.sh[0][1] * h; p.hnx = d.hold; p.hfx = d.hold + 5; p.hny = y; p.hfy = y - 0.6; }

  /* Between two poses a hand swings round its shoulder. Moving it in a straight line would drag it through the shoulder and whip the elbow. */
  function polar(p, d) { ['n', 'f'].forEach(function (k, i) { var s = frame(p.px, p.py - p.hop, p.lean).apply(null, d.sh[i]), x = p['h' + k + 'x'] - s[0], y = p['h' + k + 'y'] - s[1], a = Math.atan2(x, y); p['a' + k] = a < -1.6 ? a + 2 * PI : a; p['r' + k] = max(8, Math.hypot(x, y)); }); }
  function unpolar(p, d) { ['n', 'f'].forEach(function (k, i) { var s = frame(p.px, p.py - p.hop, p.lean).apply(null, d.sh[i]); p['h' + k + 'x'] = s[0] + sin(p['a' + k]) * p['r' + k]; p['h' + k + 'y'] = s[1] + cos(p['a' + k]) * p['r' + k]; }); }

  /* ---------- the machinery every member shares ---------- */
  function create(kind, o) {
    o = o || {}; var M = MEMBERS[kind], d = M.d, id = 'cst' + (++uid);
    var c = { kind: kind, label: M.label, role: M.role, el: mk('g', { 'class': 'crew crew-' + kind }), pal: Object.assign({}, M.pal, o.palette), scale: o.scale || 1, x: 0, y: 0, facing: 1, faceX: 1, state: 'idle', since: 0, moving: 0, mv: 0, flow: 0, phase: 0, wave: Math.random() * 6, time: Math.random() * 20, blink: 2 + Math.random() * 3, blinkT: 0, age: 9, off: null, P: null, e: {}, D: { torso: -d.neck, headR: d.headR, thigh: d.thigh, shin: d.shin }, cfg: { hat: 'none' }, ph: d.stand, states: STATES, once: !!o.once };
    var P = c.pal; P.mainD = shade(P.main, -0.34); P.mainL = shade(P.main, 0.28); P.skinD = shade(P.skin, -0.28); P.hairD = shade(P.hair, -0.35);
    c.shadow = mk('ellipse', { rx: d.shadow, ry: 3.8, fill: '#000', opacity: 0.4 }, c.el);
    c.root = mk('g', {}, c.el);
    c.rim = mk('path', { fill: RIM, stroke: RIM, 'stroke-width': 3.6, 'stroke-linejoin': 'round', transform: 'translate(1.1,-0.8)' }, c.root);
    c.sil = mk('path', { fill: INK, stroke: INK, 'stroke-width': 3.8, 'stroke-linejoin': 'round' }, c.root);
    var A = { P: P, id: id, g: c.root,
      s: function (name, fill, w, x) { c.e[name] = mk('path', Object.assign({ fill: fill, stroke: w ? INK : 'none', 'stroke-width': w || 0, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, x), A.g); },
      l: function (name, col, w, x) { c.e[name] = mk('path', Object.assign({ fill: 'none', stroke: col, 'stroke-width': w, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, x), A.g); },
      glow: function (name, col, r) { var q = mk('radialGradient', { id: id + name }, mk('defs', {}, c.el)); mk('stop', { offset: 0, 'stop-color': col, 'stop-opacity': 0.75 }, q); mk('stop', { offset: 1, 'stop-color': col, 'stop-opacity': 0 }, q); c[name] = mk('circle', { r: r, fill: 'url(#' + id + name + ')' }, A.g); },
      limb: function (k, col, colD, w) { A.s(k, col, w || 1); A.s(k + 's', colD); } };
    M.build(A, c);
    c.zz = mk('g', { display: 'none' }, c.el); [0, 1, 2].forEach(function (i) { mk('text', { 'font-family': 'Georgia,serif', 'font-weight': 700, 'font-size': 9 + i * 2.5, fill: '#cfd8ff' }, c.zz).textContent = 'z'; });
    c.setPos = function (x, y) { c.x = x; c.y = y; }; c.setFacing = function (f) { c.facing = f < 0 ? -1 : 1; };
    c.setState = function (s) { if (STATES.indexOf(s) < 0) throw new Error('Unknown state ' + s); if (s !== c.state) { c.state = s; c.since = 0; c.fresh = true; } };
    c.setAlarm = c.setStyle = c.setPalette = function () {};
    Object.defineProperty(c, 'forceShut', { get: function () { return !!c.shut; }, set: function (v) { if (!!v !== !!c.shut) { c.shut = !!v; c.fresh = true; } } });
    c.walkSpeed = function () { return 2 * d.stride / (0.6 * d.cycle) * c.scale; };
    c.holdPoint = function () { return { x: c.x + c.facing * (d.hold + 8) * c.scale, y: c.y + (c.P.hny - 5) * c.scale }; };
    c.headPoint = function () { return { x: c.x, y: c.y - d.top * c.scale }; };
    c.tick = function (dt, frozen) {
      c.frozen = !!frozen;
      if (!frozen) { c.time += dt; c.since += dt; c.blink -= dt; if (c.blink < 0) { c.blink = 2.4 + Math.random() * 3.5; c.blinkT = 0.12; } if (c.blinkT > 0) c.blinkT -= dt; } else c.blinkT = 0;
      c.mv += (c.moving - c.mv) * (1 - Math.exp(-dt * 8)); c.flow += (c.mv - c.flow) * (1 - Math.exp(-dt * 3.5));
      if (!frozen) { c.phase += dt * 2 * PI / d.cycle * c.mv; c.wave += dt * (1.7 + 2.6 * c.flow); }
      c.faceX += (c.facing - c.faceX) * (1 - Math.exp(-dt * 12)); if (abs(c.faceX - c.facing) < 0.02) c.faceX = c.facing;
      var q, p = shared(c, c.time, d); p = M.pose(c, c.time, p, d) || p;
      if (c.shut) { p.lid = 1; p.hd += 0.16; p.smile = 0.2; }
      if (c.nod) { p.hd += 0.07 * sin(c.time * 5.6); p.py += 0.5 * sin(c.time * 5.6 + 0.6); } // keeping time with the music
      polar(p, d);
      if (c.fresh && c.P) { c.off = {}; for (q in p) c.off[q] = c.P[q] - p[q]; c.age = 0; }
      c.fresh = false; c.age += frozen ? 1 : dt;
      if (c.off) { var x = c.age * 9.5, w = (1 + x) * Math.exp(-x); if (w < 0.004) c.off = null; else for (q in p) p[q] += c.off[q] * w; }
      unpolar(p, d); c.P = p; draw(c, M, d);
    };
    c.tick(0.016, true); return c;
  }
  function draw(c, M, d) {
    var p = c.P, E = c.e, sil = [], y0 = p.py - p.hop;
    var A = { c: c, p: p, d: d, t: c.time, T: frame(p.px, y0, p.lean), K: frame(p.px, y0, p.sk + p.lean * 0.15), H: null, shutEye: max(p.lid, c.blinkT > 0 ? 1 : 0),
      set: function (k, s) { E[k].setAttribute('d', s); }, part: function (k, s) { E[k].setAttribute('d', s); sil.push(s); },
      show: function (ks, on) { ks.split(' ').forEach(function (k) { E[k].setAttribute('display', on ? 'inline' : 'none'); }); },
      leg: function (k, shoe, W) {
        var far = k === 'F', fx = far ? p.ffx : p.fnx, fy = (far ? p.ffy : p.fny) - p.hop * (far ? 0.75 : 1), fa = far ? p.ffa : p.fna;
        var L = I.solve(frame(p.px, y0, p.lean * 0.3)(d.hip[far ? 1 : 0], 1), [fx, fy - d.ank], d.thigh, d.shin, 1), s = I.spine(L, 0.34), B = frame(L.b[0], L.b[1], fa);
        A.part('leg' + k, tube(s, W || d.legW, -1, 1)); if (E['leg' + k + 's']) A.set('leg' + k + 's', tube(s, W || d.legW, 0.25, 0.98));
        A.part('shoe' + k, put(shoe, B)); return { L: L, s: s, B: B };
      },
      arm: function (k, W) {
        var far = k === 'F', L = I.solve(A.T.apply(null, d.sh[far ? 1 : 0]), far ? [p.hfx, p.hfy] : [p.hnx, p.hny], d.up, d.fore, -1), s = I.spine(L, 0.48);
        W = W || d.armW; A.part('arm' + k, tube(s, W, -1, 1, 1)); if (E['arm' + k + 's']) A.set('arm' + k + 's', tube(s, W, 0.2, 0.98, 1));
        return { L: L, s: s, H: frame(L.b[0], L.b[1], Math.atan2(L.b[1] - L.j[1], L.b[0] - L.j[0])) };
      },
      head: function (nx, ny, up, k) { var a = A.T(nx, ny), h = frame(a[0], a[1], p.hd + p.lean * 0.35), z = k || 1; A.H = function (x, y) { return h(x * z, y * z - up); }; var s = (p.look - 0.3) * 2.2; A.F = function (x, y) { return A.H(x + s * (1 - 0.3 * abs(x - 4) / 9), y); }; return A.H; },
      eyes: function (a, b, y, rx, ry, col) { // two eyes with a glint, or two lids
        var o = 1 - A.shutEye; A.show('eye glint', o > 0.15); A.show('lids', o <= 0.15);
        A.set('eye', put(oval(a, y, rx, ry * max(0.15, o)) + ' ' + oval(b, y, rx * 0.92, ry * max(0.15, o)), A.F)); A.set('glint', put(oval(a + rx * 0.35, y - ry * 0.4, rx * 0.36, rx * 0.4) + ' ' + oval(b + rx * 0.35, y - ry * 0.4, rx * 0.36, rx * 0.4), A.F));
        A.set('lids', put('M' + n(a - rx * 1.2) + ',' + n(y) + ' Q' + n(a) + ',' + n(y + ry * 0.8) + ' ' + n(a + rx * 1.2) + ',' + n(y) + ' M' + n(b - rx * 1.1) + ',' + n(y) + ' Q' + n(b) + ',' + n(y + ry * 0.8) + ' ' + n(b + rx * 1.1) + ',' + n(y), A.F));
      } };
    M.draw(A, c);
    var all = sil.join(' '); c.sil.setAttribute('d', all); c.rim.setAttribute('d', all);
    var k = c.scale; c.root.setAttribute('transform', 'translate(' + n(c.x) + ',' + n(c.y) + ') scale(' + n((c.faceX < 0 ? -1 : 1) * max(0.5, abs(c.faceX)) * k) + ',' + k + ')');
    c.shadow.setAttribute('cx', n(c.x + c.facing * (p.px + (p.sit ? 7 * p.sit : 0)) * k)); c.shadow.setAttribute('cy', n(c.y + 1)); c.shadow.setAttribute('rx', n(d.shadow * k * (1 - min(0.4, p.hop / 30)))); c.shadow.setAttribute('ry', n(3.8 * k));
    var z = c.state === 'sleep' || c.shut; c.zz.setAttribute('display', z ? 'inline' : 'none');
    if (z) { var h = A.H(8, -14); [].forEach.call(c.zz.childNodes, function (e, i) { var u = c.frozen ? 0.2 + i * 0.3 : (c.time * 0.32 + i / 3) % 1; e.setAttribute('x', n(c.x + c.facing * h[0] * k + (6 + u * 16) * k)); e.setAttribute('y', n(c.y + (h[1] - u * 24) * k)); e.setAttribute('opacity', n(min(1, u * 5) * (1 - u) * 1.3)); }); }
  }
  var STATES = ['idle', 'walk', 'sit', 'type', 'carry', 'sleep', 'celebrate', 'hand', 'work', 'off'];
  function snapshot(kind, state, o) {
    o = o || {}; var c = create(kind, { scale: o.scale || 1, palette: o.palette }); c.time = o.time == null ? 2.1 : o.time; c.wave = 1; c.forceShut = !!o.closed; Object.assign(c, o.has); c.setState(state); c.since = { celebrate: 0.62 }[state] || 0.4;
    if (state === 'walk' || state === 'carry') { c.moving = c.mv = c.flow = 1; c.phase = o.phase == null ? 0.35 : o.phase; }
    c.P = null; c.fresh = false; c.off = null; c.tick(0.05, true); var hp = c.holdPoint(), d = MEMBERS[kind].d;
    return { svg: c.el.innerHTML, top: (d.top - (c.P.sit ? max(0, d.stand - 25) : 0)) * c.scale, hold: { x: hp.x, y: hp.y }, ph: d.stand * c.scale };
  }
  var HAND = 'M-1.4,-3 C1.4,-4 5.4,-3.7 6.6,-2 C7.6,-0.5 7.2,2 5.4,3 C3,4 0,3.6 -1.4,2.8Z', FIST = 'M-1.6,-3.4 C1.6,-4.6 6,-4.2 6.6,-1.4 C7.2,1.6 5.6,4 2.6,4.2 C0.4,4.4 -1.4,3.8 -1.6,3Z';

  /* ================= Claude: the builder. Quick, springy, hair like a struck spark, always mid-idea ================= */
  MEMBERS.claude = { label: 'Claude', role: 'builder',
    pal: { main: '#e8795a', under: '#fbeedb', trim: '#8a3f2b', skin: '#f1c9a5', hair: '#4a2a22' },
    d: { stand: 41, neck: -30, headR: 12, thigh: 18.5, shin: 17.5, ank: 6, up: 14.5, fore: 14.5, hip: [-3.6, 3.8], sh: [[-9.6, -24.6], [8.6, -24.6]], feet: [-5, 6], legW: [5.2, 4.9, 4.4, 4.2, 4.4], armW: [4.9, 4.7, 4.3, 4, 3.8], stride: 13.5, cycle: 0.86, dipw: 2.6, bob: 1.5, walkLean: 0.13, swing: 0.62, breath: 2.1, hold: 17, shadow: 17, top: 110 },
    pose: function (c, t, p, d) {
      if (c.state === 'work') { var u = (t * 1.9) % 1, k = u < 0.55 ? ease(u / 0.55) : 1 - ease((u - 0.55) / 0.16); // up slowly, down fast
        p.lean = 0.13 - 0.04 * k; p.hd = 0.14; p.look = 0.7; p.prop = 1; p.x1 = -0.95 * k + 0.42; p.hnx = 19 - 3 * k; p.hny = -50 - 11 * k; p.hfx = 24; p.hfy = -44; p.smile = 0.75; p.brow = 0.4; }
      else if (c.state === 'celebrate') { var j = abs(sin(t * 5.4)); p.hop = 11 * j; p.py += 3 * (1 - j); p.lean = -0.04; p.hd = -0.12; hang(d, p, 'n', 3.62 + 0.16 * sin(t * 10.8), 0.97); hang(d, p, 'f', 2.6 - 0.18 * sin(t * 10.8), 0.97); p.open = 1; p.smile = 1; p.fnx -= 3 * j; p.fna = 0.5 * j; p.ffa = 0.3 * j; }
      else if (c.state === 'idle') { var b = ease(sin(t * 0.7) * 3 - 1.6); p.fna = -0.22 * b * abs(sin(t * 7)); p.hd = -0.03 + 0.05 * sin(t * 0.9); }
      return p;
    },
    build: function (A, c) {
      var P = A.P; A.limb('armF', P.mainD, shade(P.main, -0.5)); A.s('cufF', shade(P.under, -0.25), 0.9); A.s('foreF', P.skinD, 1); A.s('handF', P.skinD, 1);
      A.limb('legF', '#343b58', '#272d45'); A.s('turnF', '#7d88ad', 0.8); A.s('shoeF', shade(P.main, -0.4), 1); A.s('toeF', '#cfc7ba', 0.8);
      A.limb('legN', '#4d577d', '#343b58'); A.s('turnN', '#97a3c8', 0.8); A.s('shoeN', P.main, 1); A.s('toeN', '#f7f0e4', 0.8); A.l('lace', '#fff', 0.8);
      A.s('body', P.main, 1.1); A.s('bodyS', P.mainD); A.s('neck', P.skinD, 0.9); A.s('collar', P.under, 0.9);
      A.s('apron', '#d9a45f', 1.1); A.s('apronS', '#a8743a'); A.l('strap', INK, 3.4); A.l('strap2', '#a8743a', 1.9); A.s('pocket', '#b98245', 0.9); A.s('ruler', '#f3e3b3', 0.8); A.s('pen', '#6fb8f0', 0.8); A.l('mark', P.under, 1.7);
      A.s('hairB', P.hairD, 1); A.s('ear', P.skinD, 1); A.s('head', P.skin, 1.1); A.s('headS', shade(P.skin, -0.16)); A.s('blush', P.main, 0, { opacity: 0.45 }); A.l('freck', shade(P.skin, -0.34), 0.9);
      A.s('eye', '#2a1620'); A.s('glint', '#fff'); A.l('lids', '#2a1620', 1.3); A.l('nose', P.skinD, 1.1); A.l('mouth', '#5a1f22', 1.3); A.s('mouthO', '#6e1f28', 1); A.l('brow', P.hair, 1.8);
      A.s('hair', P.hair, 1.1); A.l('hairL', shade(P.hair, 0.3), 1.1); A.s('pencil', '#ffd23f', 0.9); A.s('pencilT', '#f3d9b0', 0.7);
      A.l('hamH', INK, 4.2); A.l('hamW', '#b27d4e', 2.3); A.s('hamT', '#c3cddd', 1.1); A.s('hamS', '#8792a8');
      A.limb('armN', P.main, P.mainD, 1.2); A.s('foreN', P.skin, 1); A.s('cufN', P.under, 0.9); A.s('handN', P.skin, 1);
    },
    draw: function (A, c) {
      var T = A.T, K = A.K, p = A.p, shoe = 'M-4.6,-3.4 C-2,-4.6 2,-4.6 4,-3.4 C6.4,-1.2 10,-0.6 11,2.6 L11,6 L-5,6 C-5.6,2.6 -5.2,-1 -4.6,-3.4Z', toe = 'M6.6,-0.4 C9.4,0.2 11,1.6 11,3.4 L11,6 L-5,6 L-5,4 L6.4,4Z';
      var F = A.leg('F', shoe), N = A.leg('N', shoe); [['F', F], ['N', N]].forEach(function (q) { A.set('toe' + q[0], put(toe, q[1].B)); A.part('turn' + q[0], put('M-5,-5.8 L4.8,-5.8 L4.6,-2.6 L-4.8,-2.6Z', q[1].B)); }); A.set('lace', put('M1.4,-1.6 L4.4,-2.4 M3,0 L5.8,-0.8', N.B));
      A.part('body', put('M-7,-29.6 C-11.6,-29 -12.6,-24 -11.6,-16 C-10.8,-9 -11,-3 -10.6,4.4 L9.6,4.4 C10.4,-3 10.6,-9 11.2,-16 C11.8,-24 10.6,-29 6.8,-29.6Z', T)); A.set('bodyS', put('M-7,-29.6 C-11.6,-29 -12.6,-24 -11.6,-16 C-10.8,-9 -11,-3 -10.6,4.4 L-5,4.4 C-6,-6 -6.4,-18 -4,-29.6Z', T));
      A.set('neck', put('M-3,-34 L5,-34 L5.4,-27 L-2.6,-27Z', T)); A.set('collar', put('M-6.4,-30.4 C-3,-26.4 5,-26.4 7.6,-30.4 L8.2,-27.6 C5,-23.2 -3.4,-23.2 -7.2,-27.6Z', T));
      A.part('apron', put('M-3.6,-19 L8.4,-19 C8.8,-12 10,-6 10.4,-1 ', T) + 'L' + [K(11.4, 11.6), K(-7.6, 12.4)].map(pt).join(' L') + ' ' + put('L-7.4,-1 C-6,-6 -4.2,-12 -3.6,-19Z', T)); A.set('apronS', put('M-3.6,-19 L-0.8,-19 C-1.4,-10 -2.8,-4 -2.8,0 ', T) + 'L' + [K(-2.8, 12), K(-7.6, 12.4)].map(pt).join(' L') + ' ' + put('L-7.4,-1 C-6,-6 -4.2,-12 -3.6,-19Z', T));
      var st = put('M-3,-18.6 L-4.4,-27 M7.8,-18.6 L7.4,-27', T); A.set('strap', st); A.set('strap2', st);
      A.set('ruler', put('M-2.6,1 L-1.6,-5 L0.8,-4.6 L0.2,1.4Z', K)); A.set('pen', put('M5,1 L5.4,-4 L7,-4 L6.8,1Z', K)); A.set('pocket', put('M-4.6,0 L9.2,-0.4 L9.4,7 L-4.6,7.6Z M2.2,-0.2 L2.4,7.2', K));
      var m = T(2.6, -11.4), mk2 = ''; [0, 1, 2, 3].forEach(function (i) { var a = i * PI / 4 + 0.2 + p.lean; mk2 += 'M' + pt([m[0] - cos(a) * 3.8, m[1] - sin(a) * 3.8]) + ' L' + pt([m[0] + cos(a) * 3.8, m[1] + sin(a) * 3.8]) + ' '; }); A.set('mark', mk2);
      var H = A.head(1.6, -31, 10.4), fl = (c.frozen ? 0 : 0.5 * sin(c.wave * 1.3)) - c.flow * 1.6;
      A.set('hairB', put('M-9,-10 L-12,-2 L-10,4.6 L-5.6,7 L-3,-2Z', H));
      A.part('head', put('M-10.4,-2 C-11,-9.6 -5,-13 1,-13 C8,-13 11.6,-8.4 11.7,-3 C11.8,-1.2 11.4,0.2 11.6,1.8 C11.8,5.4 10.2,9 7.4,10.8 C5,12.2 1.4,12 -1.8,10.4 C-5.8,8.2 -8.6,5.4 -9.6,2Z', H)); A.set('headS', put('M-10.4,-2 C-10,-7 -8,-10.4 -5,-11.8 C-7,-4 -4,5 3,11.6 C1.2,11.6 -0.4,11.2 -1.8,10.4 C-5.8,8.2 -8.6,5.4 -9.6,2Z', H)); A.set('ear', put(oval(-7.4, 1.4, 2.7, 3.2), H));
      A.eyes(2, 8.7, 0, 1.9, 2.7); A.set('blush', put(oval(-0.6, 4.8, 2.2, 1.3) + ' ' + oval(10, 4.6, 1.3, 1.2), A.F)); A.set('freck', put('M3.9,4 L4,4 M7.5,4.1 L7.6,4.1 M2.4,3 L2.5,3', A.F)); A.set('nose', put('M5.6,2 C6.8,2.6 6.9,3.6 5.8,3.8', A.F));
      A.show('mouthO', p.open > 0.4); A.show('mouth', p.open <= 0.4); A.set('mouthO', put('M2.6,5.8 L9,5.6 C9,10 3.4,10.6 2.6,5.8Z', A.F)); A.set('mouth', put('M2.8,' + n(7.4 - p.smile * 1.4) + ' Q5.8,' + n(7.4 + p.smile * 2.2) + ' 8.8,' + n(7.2 - p.smile * 1.5), A.F));
      A.set('brow', put('M0,' + n(-4.6 + p.brow * 0.4) + ' L4,' + n(-5.2 + p.brow * 1.4) + ' M7.2,' + n(-5.3 + p.brow * 1.4) + ' L10.6,' + n(-4.8 + p.brow * 0.4), A.F));
      var W = function (x, y) { return H(x + fl * max(0, (-y - 8) / 10), y); };
      A.part('hair', put('M11.6,-5.6 L15.6,-11.6 L9.6,-11.8 L10.8,-19.6 L3.8,-14.6 L0,-22.6 L-3.6,-14.8 L-11,-19 L-9.8,-11.4 L-16.6,-10.6 L-11.8,-4.8 L-14.2,0.4 L-9.4,0.8 L-8,-2.8 C-6.4,-5.8 -2,-6.4 1.6,-7.2 C5.4,-8 8.6,-7.6 11.6,-5.6Z', W)); A.set('hairL', put('M1.6,-10.4 L0.6,-16.6 M5.6,-10.8 L8.4,-14.8 M-4,-10 L-7.8,-14.4', W));
      A.set('pencil', put('M-14.6,3.4 L-5.4,-1.6 L-4.5,0.2 L-13.7,5.2Z', H)); A.set('pencilT', put('M-5.4,-1.6 L-2.2,-2.3 L-4.5,0.2Z', H));
      var s = [4.1, 3.9, 3.7], f = A.arm('F'), a = A.arm('N'); // rolled sleeves: bare forearms
      [['F', f], ['N', a]].forEach(function (q) { var L = q[1].L, e = mid(L.j, L.b, 0.3), m2 = mid(L.j, L.b, 0.65); A.part('fore' + q[0], tube([e, m2, L.b], s, -1, 1)); A.set('cuf' + q[0], put('M' + n(A.d.fore * -0.8) + ',-4.6 L' + n(A.d.fore * -0.56) + ',-4.5 L' + n(A.d.fore * -0.56) + ',4.5 L' + n(A.d.fore * -0.8) + ',4.6Z', q[1].H)); A.part('hand' + q[0], put(p.prop > 0.5 || p.open > 0.4 ? FIST : HAND, q[1].H)); });
      var on = p.prop > 0.4; A.show('hamH hamW hamT hamS', on); if (on) { var h = a.H(3, 0), G = frame(h[0], h[1], p.x1); var hd = put('M-3,0 L14,0', G); A.set('hamH', hd); A.set('hamW', hd); A.part('hamT', put('M11.6,-6 L17,-6 L17.6,6.4 L11,6.4Z', G)); A.set('hamS', put('M11.6,-6 L13.4,-6 L13,6.4 L11,6.4Z', G)); }
    } };

  /* ================= Sparks: the tester. Half as tall, twice as wide, goggles, a wrench as big as an arm ================= */
  MEMBERS.sparks = { label: 'Sparks', role: 'tests',
    pal: { main: '#3d8ef0', under: '#eef3fb', accent: '#ffd23f', skin: '#e8b894', hair: '#6b3a22' },
    d: { stand: 28, neck: -26, headR: 13, thigh: 11.5, shin: 10.5, ank: 7, up: 12.5, fore: 12.5, hip: [-7, 7], sh: [[-14.4, -19.6], [13.4, -19.6]], feet: [-9, 9], legW: [7.4, 7, 6.4, 6.2, 6.4], armW: [6.4, 6.2, 5.6, 5.2, 5], stride: 9, cycle: 0.92, dipw: 0.6, bob: 1.6, walkLean: 0.03, swing: 0.34, breath: 1.8, hold: 18, shadow: 23, top: 86 },
    pose: function (c, t, p, d) {
      p.x1 = -2.62; p.prop = 1;
      if (c.state === 'walk') { p.lean += 0.09 * c.mv * sin(c.phase + 0.3); p.hd = -0.05 * sin(c.phase + 0.3); p.hnx = 5; p.hny = p.py - 11; }
      else if (c.state === 'work') { var u = (t * 1.05) % 1, k = u < 0.62 ? ease(u / 0.62) : 1 - ease((u - 0.62) / 0.38); p.lean = 0.1 + 0.06 * k; p.look = 0.7; p.hnx = 15 + 3 * k; p.hny = -44 + 7 * k; p.hfx = 21 + 2 * k; p.hfy = -43 + 5 * k; p.x1 = -0.95 + 0.75 * k; p.x2 = u < 0.62 && u > 0.12 ? 1 : 0; p.smile = 0.9; }
      else if (c.state === 'celebrate') { var j = abs(sin(t * 4.6)); p.hop = 6 * j; p.py += 2.4 * (1 - j); p.lean = 0.08 * sin(t * 4.6); hang(d, p, 'n', 3.35, 0.98); hang(d, p, 'f', 2.5 + 0.2 * sin(t * 9), 0.95); p.x1 = -1.7 + 0.25 * sin(t * 9.2); p.open = 1; p.smile = 1; }
      else if (c.state === 'idle' || c.state === 'off') { p.hnx = 9.5; p.hny = -25; p.x1 = 1.5; p.hfx = 19; p.hfy = p.py - 3; p.lean += 0.02; }
      else p.prop = 0;
      return p;
    },
    build: function (A, c) {
      var P = A.P, G = '#c98d4a', GD = '#8d5d2b'; A.limb('armF', shade(P.under, -0.22), shade(P.under, -0.4)); A.s('handF', GD, 1);
      A.limb('legF', P.mainD, shade(P.main, -0.5)); A.s('shoeF', '#3b2f38', 1); A.s('soleF', '#8a7a62', 0.8);
      A.limb('legN', P.main, P.mainD); A.s('shoeN', '#5a4652', 1); A.s('capN', '#9aa3b5', 0.9); A.s('soleN', '#d8c39a', 0.8);
      A.s('body', P.under, 1.1); A.s('bodyS', shade(P.under, -0.2)); A.s('bib', P.main, 1.1); A.s('bibS', P.mainD); A.l('strap', INK, 6); A.l('strap2', P.main, 4.2); A.s('btn', P.accent, 0.8); A.s('pock', P.mainD, 0.9); A.l('gauge', '#7fe3c2', 1.3); A.s('belt', '#5a3a26', 0.9); A.s('buck', P.accent, 0.8);
      A.s('ear', P.skinD, 1); A.s('head', P.skin, 1.1); A.s('headS', shade(P.skin, -0.16)); A.s('blush', '#e2604a', 0, { opacity: 0.4 }); A.s('side', P.hair, 1);
      A.l('gst', '#3a2a24', 3.2); A.s('gog', '#b9793a', 1.1); A.s('lens', '#8fe6ff', 0.9); A.s('lensS', '#4bb0dd'); A.s('eye', '#152033'); A.s('glint', '#fff'); A.l('lids', '#152033', 1.4); A.s('lensG', '#ffffff', 0, { opacity: 0.8 });
      A.s('nose', shade(P.skin, -0.1), 0.9); A.s('grin', '#7a2430', 1); A.s('teeth', '#fff', 0.6);
      A.s('hat', P.accent, 1.1); A.s('hatS', shade(P.accent, -0.25)); A.s('ridge', shade(P.accent, 0.35), 0.9); A.s('brim', shade(P.accent, -0.1), 1); A.glow('lampG', '#fff3b8', 13); A.s('lamp', '#fffbe0', 1.1);
      A.l('wh', INK, 7.4); A.l('wh2', '#9fabc2', 5); A.l('wh3', '#dfe6f2', 1.2); A.s('wt', '#b7c2d6', 1.2); A.s('wtS', '#7f8ba3');
      A.limb('armN', P.under, shade(P.under, -0.22), 1.2); A.s('handN', G, 1.1); A.s('cufN', GD, 0.9); A.l('fing', GD, 0.9); A.l('zap', '#fff2b0', 1.5);
    },
    draw: function (A, c) {
      var T = A.T, p = A.p, shoe = 'M-6,-4 C-2,-5.4 3,-5.4 5.4,-4 L5.8,-1 C9.6,-1 13,0.8 13.2,5 L-6.4,5 C-6.8,2 -6.6,-1.6 -6,-4Z', sole = 'M-7,4.4 L13.6,4.4 L13.4,7 L-6.8,7Z';
      ['F', 'N'].forEach(function (k) { var L = A.leg(k, shoe); A.part('sole' + k, put(sole, L.B)); if (k === 'N') A.set('capN', put('M7,-0.6 C10.4,-0.4 13,1.2 13.2,4.4 L7.4,4.4Z', L.B)); });
      A.part('body', put('M-11,-25.6 C-17.4,-24.6 -19.4,-15 -18.6,-6 C-18.2,-1 -16.4,3 -14.6,5.4 L14.6,5.4 C16.8,2 18.4,-2 18.6,-7 C19,-16 17,-24.6 11,-25.6Z', T)); A.set('bodyS', put('M-11,-25.6 C-17.4,-24.6 -19.4,-15 -18.6,-6 L-12,-6 C-12.8,-14 -12,-20 -8,-25.6Z', T));
      A.part('bib', put('M-7.4,-17.6 L11.4,-17.6 L12.4,-8.4 C15,-8.4 17.4,-9 18.5,-9.4 C18.8,-3 17,3 14.8,6.8 L-14.8,6.8 C-17,3.6 -18.8,-3 -18.6,-9.2 C-15,-8 -11.6,-8 -9,-8.4Z', T)); A.set('bibS', put('M-7.4,-17.6 L-3.4,-17.6 C-4.4,-9 -6.4,-2 -6,6.8 L-14.8,6.8 C-17,3.6 -18.8,-3 -18.6,-9.2 C-15,-8 -11.6,-8 -9,-8.4Z', T));
      var st = put('M-5.4,-16.6 L-8.6,-25 M9.4,-16.6 L10.4,-25', T); A.set('strap', st); A.set('strap2', st); A.set('btn', put(oval(-5.2, -15.8, 1.7, 1.7) + ' ' + oval(9.4, -15.8, 1.7, 1.7), T)); A.set('pock', put('M-2.4,-13 L7.6,-13 L7.2,-5.4 L-2,-5.4Z', T)); var g2 = c.frozen ? 0 : sin(c.time * 6) * 1.2; A.set('gauge', put('M-0.6,-9 L1.4,-9 L2.4,' + n(-11 - g2) + ' L3.8,' + n(-7.2 + g2) + ' L4.8,-9 L6.2,-9', T));
      A.set('belt', put('M-17.4,-2.4 C-8,1 9,1 17.8,-2.6 L17,1 C8,4.4 -8,4.4 -16.6,1Z', T)); A.set('buck', put('M0,-0.8 L6,-1 L6,3.6 L0,3.8Z', T));
      var H = A.head(1.5, -25, 8.6), F = A.F;
      A.part('head', put('M-12,-3 C-12,-10 -6,-13 1.6,-13 C9.6,-13 13.6,-8.6 13.6,-3 C15,0 15,5 12.4,8 C9.6,11 5,11.8 1,11.4 C-6,11 -11.6,8 -12.8,3 C-13.2,1 -12.6,-1 -12,-3Z', H)); A.set('headS', put('M-12,-3 C-11.8,-6 -10.6,-8.6 -8.6,-10.4 C-10,-2 -7,7 1,11.4 C-6,11 -11.6,8 -12.8,3 C-13.2,1 -12.6,-1 -12,-3Z', H)); A.set('ear', put(oval(-10, 2, 2.8, 3.2), H));
      A.set('side', put('M-12.4,-5 L-6.4,-5 C-6.6,-2 -8,0.6 -10.4,2 L-12.6,-0.6Z', H)); A.set('blush', put(oval(-3.4, 5.4, 2.8, 1.8) + ' ' + oval(12, 5, 1.6, 1.6), F));
      A.set('gst', put('M-12,-1.6 L-3,-1.4', H)); A.set('gog', put(oval(1.2, -0.8, 5.6, 5.2) + ' ' + oval(10.4, -0.8, 4.4, 4.8), F)); A.set('lens', put(oval(1.2, -0.8, 4, 3.8) + ' ' + oval(10.4, -0.8, 3, 3.5), F)); A.set('lensS', put('M-2.6,0 C-2,3 4,3.4 5.1,0 C3,1.4 -0.6,1.6 -2.6,0Z M7.6,0 C8,3 12.4,3.2 13.3,0 C11.6,1.2 9,1.4 7.6,0Z', F));
      A.eyes(2.2, 10.6, -0.7, 1.6, 1.9); A.set('lensG', put('M-1.6,-2.4 L0.6,-3.8 L1.4,-3.2 L-1,-1.2Z M8,-2.4 L9.4,-3.6 L10,-3 L8.4,-1.4Z', F)); A.part('nose', put(oval(7.2, 4, 2.6, 2.1), F));
      var w = 0.6 + p.open * 0.8 + p.smile * 0.2; A.set('grin', put('M0,6.2 C3,7.2 9,7.2 12,5.8 C11.6,' + n(8 + w * 2) + ' 1.4,' + n(8.6 + w * 2) + ' 0,6.2Z', F)); A.set('teeth', put('M1.4,6.6 C4,7.3 9,7.2 11.2,6.2 L10.8,7.8 C8,8.8 4,8.8 2,8.2Z', F));
      A.part('hat', put('M-13.4,-5.6 C-13.4,-15.4 -6,-19.6 1.4,-19.6 C9,-19.6 15,-15 15,-5.6Z', H)); A.set('hatS', put('M-13.4,-5.6 C-13.4,-12 -10.4,-16.2 -6,-18 C-8.4,-13 -8.6,-9 -8,-5.6Z', H)); A.set('ridge', put('M-2.6,-20.6 L4,-20.8 L5.4,-7 L-1.2,-7Z', H)); A.part('brim', put('M-14.8,-7.2 L15,-7.4 C18.6,-7.2 20.6,-6 20.2,-4.2 L-14.8,-4Z', H)); A.part('lamp', put(oval(11.6, -11.6, 4, 4), H)); var lp = H(12, -11.6); c.lampG.setAttribute('cx', n(lp[0])); c.lampG.setAttribute('cy', n(lp[1])); c.lampG.setAttribute('opacity', A.shutEye > 0.5 && p.lid > 0.5 ? 0 : 0.85);
      A.arm('F'); var af = A.arm('F'); A.part('handF', put('M-2,-4.6 C2,-5.6 7,-5 7.6,-1.4 C8.2,2.4 6,5.2 2.6,5.4 C0,5.6 -2,5 -2,4Z', af.H));
      var a = A.arm('N'); A.part('handN', put('M-2,-4.6 C2,-5.8 7.4,-5.2 8,-1.4 C8.6,2.4 6.4,5.4 2.6,5.6 C0,5.8 -2,5 -2,4Z', a.H)); A.set('cufN', put('M-4.4,-6 L-1,-5.8 L-1,5.8 L-4.4,6Z', a.H)); A.set('fing', put('M4,-2 L8,-1.8 M4,0.8 L8,0.8', a.H));
      var on = p.prop > 0.4; A.show('wh wh2 wh3 wt wtS', on); A.show('zap', on && p.x2 > 0.4);
      if (on) { var h = a.H(3.4, 0), G = frame(h[0], h[1], p.x1), sh = put('M-7,0 L21,0', G); A.set('wh', sh); A.set('wh2', sh); A.set('wh3', put('M-5,-1.3 L18,-1.3', G)); A.part('wt', put('M19,-5 C22,-8.6 27,-8.4 30.6,-6 L26.4,-2.6 L26.4,2.6 L30.6,6 C27,8.4 22,8.6 19,5Z', G)); A.set('wtS', put('M19,5 C22,8.6 27,8.4 30.6,6 L26.4,2.6 C24,3 21,2.6 19,1Z', G));
        if (p.x2 > 0.4) { var z = '', q = G(27, 0), sd = Math.floor(c.time * 14); for (var i = 0; i < 5; i++) { var r = (sd * 1.7 + i * 1.3) % (2 * PI), l = 4 + ((sd * 7 + i * 5) % 6); z += 'M' + pt([q[0] + cos(r) * 5, q[1] + sin(r) * 5]) + ' L' + pt([q[0] + cos(r) * (5 + l), q[1] + sin(r) * (5 + l)]) + ' '; } A.set('zap', z); } }
    } };

  /* ================= Bumper: the delivery. The biggest and the softest, beard, shorts, a pack like a small building ================= */
  MEMBERS.bumper = { label: 'Bumper', role: 'routine updates',
    pal: { main: '#3fc46d', under: '#efe7d2', accent: '#fff3b0', trim: '#1d7a41', skin: '#c98d65', hair: '#8a4726' },
    d: { stand: 34, neck: -37, headR: 12, thigh: 14.5, shin: 14, ank: 6.5, up: 16, fore: 15.5, hip: [-8, 7.4], sh: [[-14, -29], [13, -29]], feet: [-9.5, 10], legW: [8.6, 8, 6, 5, 4.8], armW: [6.8, 6.6, 6, 5.4, 5], stride: 11, cycle: 1.12, dipw: 0.9, bob: 1.8, walkLean: 0.09, swing: 0.3, breath: 1.4, hold: 19, shadow: 25, top: 102 },
    pose: function (c, t, p, d) {
      p.x1 = 0.5 * sin(t * 1.4 + 0.8);
      if (c.state === 'walk') { var s = sin(c.phase * 2 + 0.9); p.lean += 0.045 * c.mv * sin(c.phase); p.x1 = 1.9 * s * c.mv; p.hnx = 2 + p.lean * 18; p.hny = p.py - 17; hang(d, p, 'f', 0.12 + 0.35 * c.mv * sin(c.phase), 0.9); }
      else if (c.state === 'work') { both(d, p, 0.62); p.hny += 0.8 * sin(t * 2.4); p.hfy = p.hny - 0.6; p.lean = -0.05 + 0.02 * sin(t * 2.4); p.prop = 1; p.x2 = 0; p.look = 0.75; p.hd = 0.08; }
      else if (c.state === 'celebrate') { var u = (t * 0.85) % 1, up = 4 * u * (1 - u); p.prop = 1; p.x2 = 32 * up; both(d, p, 0.8); p.hny -= 7 * (1 - up) - 3; p.hfy = p.hny; p.hd = -0.22 * up; p.py += 2.6 * (1 - up); p.open = 1; p.smile = 1; }
      else if (c.state === 'idle' || c.state === 'off') { p.hnx = 2; p.hny = p.py - 17 + 0.4 * sin(t * 1.4); p.hd += 0.05 * sin(t * 0.8); }
      return p;
    },
    build: function (A, c) {
      var P = A.P; A.s('bag', '#9a6a3c', 1.2); A.s('bagS', '#6d4524'); A.s('roll', '#d8604a', 1.1); A.l('rollL', '#a43f30', 1.4); A.s('flap', '#c08a52', 1); A.s('bagP', '#7c5230', 1); A.s('bagB', P.accent, 0.8);
      A.limb('armF', shade(P.under, -0.24), shade(P.under, -0.4)); A.s('handF', P.skinD, 1);
      A.limb('legF', P.skinD, shade(P.skin, -0.42)); A.s('sockF', shade(P.under, -0.25), 0.9); A.s('shoeF', '#4c3022', 1); A.s('shortF', '#6b5a3c', 1);
      A.limb('legN', P.skin, P.skinD); A.s('sockN', P.under, 0.9); A.l('sockL', P.main, 1.4); A.s('shoeN', '#7a5138', 1); A.s('soleN', '#d9b98a', 0.8); A.s('soleF', '#8a6a48', 0.8); A.l('lace', P.accent, 0.9);
      A.s('short', '#94804f', 1.1); A.s('shortS', '#6b5a3c');
      A.s('body', P.under, 1.1); A.s('vest', P.main, 1.1); A.s('vestS', P.mainD); A.l('zip', P.mainD, 1.3); A.s('tape', P.accent, 0.7); A.l('tapeL', '#ffffff', 0.9, { opacity: 0.7 }); A.l('strap', INK, 6.4); A.l('strap2', '#7c5230', 4.4);
      A.s('ear', P.skinD, 1); A.s('head', P.skin, 1.1); A.s('headS', shade(P.skin, -0.18)); A.s('blush', '#d9583f', 0, { opacity: 0.4 }); A.s('beard', P.hair, 1.1); A.s('beardS', P.hairD); A.l('beardL', shade(P.hair, 0.3), 1);
      A.s('eye', '#1f1218'); A.s('glint', '#fff'); A.l('lids', '#1f1218', 1.4); A.l('brow', P.hair, 2.2); A.s('mouthO', '#6e1f28', 0.9); A.l('mouth', '#3d1a12', 1.3); A.s('nose', shade(P.skin, -0.12), 1);
      A.s('cap', P.main, 1.1); A.s('capS', P.mainD); A.s('peak', P.trim, 1.1); A.s('badge', P.accent, 0.8);
      A.s('box', '#d6a05c', 1.3); A.s('boxT', '#ebc385', 1); A.s('boxS', '#a87338'); A.s('tp', P.accent, 0.7);
      A.limb('armN', P.under, shade(P.under, -0.22), 1.2); A.s('cufN', P.main, 0.9); A.s('handN', P.skin, 1); A.l('fing', P.skinD, 0.9);
    },
    draw: function (A, c) {
      var T = A.T, K = A.K, p = A.p, bx = p.x1, B = function (x, y) { return T(x - bx * 0.3, y + bx); };
      A.part('bag', put('M-14,-33 C-20,-35 -34,-34 -36,-29 C-38,-20 -37.6,-6 -35,-1 C-31,2 -20,2 -14,0Z', B)); A.set('bagS', put('M-36,-29 C-38,-20 -37.6,-6 -35,-1 C-33,1 -29,1.4 -26,1.4 C-30,-8 -30,-22 -29,-33.6 C-32.6,-33 -35.4,-31.6 -36,-29Z', B)); A.part('roll', put('M-13,-42 C-20,-43.6 -30,-43.6 -35,-42 C-38.4,-40 -38.4,-35 -35,-33.4 C-30,-32 -20,-32 -13,-33.6Z', B)); A.set('rollL', put('M-31,-43 L-31,-32.8 M-20,-43 L-20,-32.8', B)); A.set('flap', put('M-14,-31.6 L-34.6,-31 C-36,-26 -35.4,-21 -33.4,-19 L-14,-20Z', B)); A.set('bagP', put('M-17,-14 L-32,-14 L-31.6,-3 L-17,-3Z', B)); A.set('bagB', put('M-26,-21 L-22,-21 L-22,-17 L-26,-17Z', B));
      var shoe = 'M-5.6,-4 C-2,-5 2.6,-5 4.8,-3.8 L5.2,-0.8 C9,-0.6 12,1 12.2,4.6 L-6,4.6 C-6.4,1.6 -6.2,-1.6 -5.6,-4Z', sole = 'M-6.6,4 L12.6,4 L12.4,6.6 L-6.4,6.6Z';
      ['F', 'N'].forEach(function (k) { var L = A.leg(k, shoe); A.part('sole' + k, put(sole, L.B)); A.part('sock' + k, put('M-5.2,-10 L5,-10 L5,-3 L-5.4,-3Z', L.B)); var q = L.L, e = mid(q.a, q.j, 0.92), f = mid(q.a, q.j, 0.5); if (k === 'F') A.part('shortF', tube([q.a, f, e], [9.4, 9.2, 9], -1, 1)); else { A.set('sockL', put('M-4.6,-8 L4.4,-8 M-4.6,-5.6 L4.4,-5.6', L.B)); A.set('lace', put('M1.6,-2.2 L5,-2.6 M2.4,-0.2 L6,-0.6', L.B)); A.part('short', tube([q.a, f, e], [9.6, 9.4, 9.2], -1, 1)); A.set('shortS', tube([q.a, f, e], [9.6, 9.4, 9.2], 0.3, 0.98)); } });
      A.part('body', put('M-9.6,-36.6 C-17,-35 -20.6,-24 -21,-12 C-21.2,-3 -19,3 -15.6,6 L15.4,6 C20,3 22.6,-4 22.4,-12 C22,-24 17,-35 9.4,-36.6Z', T));
      A.part('vest', put('M-8.6,-36.8 C-16,-34.6 -20.6,-24 -21,-12 C-21.2,-5 -19.8,0 -18.4,2.4 L18.6,2.4 C21.4,-1 22.6,-6 22.4,-12 C22,-24 16.6,-34.6 8.6,-36.8 L4,-29Z', T)); A.set('vestS', put('M-8.6,-36.8 C-16,-34.6 -20.6,-24 -21,-12 C-21.2,-5 -19.8,0 -18.4,2.4 L-10,2.4 C-13,-8 -12,-22 -4.6,-33Z', T)); A.set('zip', put('M4,-29 C7,-20 7.4,-8 6.6,2.2', T));
      A.set('tape', put('M-20.6,-15.6 C-8,-11.4 10,-11.4 22.2,-15.6 L22.4,-10.6 C10,-6.4 -8,-6.4 -21,-10.6Z', T)); A.set('tapeL', put('M-15,-12 C-6,-10 8,-10 17,-12', T));
      var st = put('M-7,-35 C-11,-28 -11.6,-18 -13.6,-8', T); A.set('strap', st); A.set('strap2', st);
      var H = A.head(2, -37, 7.6), F = A.F;
      A.part('head', put('M-10.6,-3 C-10.8,-10 -5,-13 1.4,-13 C8.4,-13 12,-8.8 12.2,-3 C12.6,1 12.2,5 10,8 L-7,8 C-9.6,4.6 -10.6,1 -10.6,-3Z', H)); A.set('headS', put('M-10.6,-3 C-10.4,-7 -8.8,-10 -6.4,-11.4 C-8,-4 -6.6,2 -4,7.6 L-7,8 C-9.6,4.6 -10.6,1 -10.6,-3Z', H)); A.set('ear', put(oval(-7.6, 0.6, 2.8, 3.2), H));
      A.part('beard', put('M-8.8,-1 C-6.4,1.4 -5,3.4 -2.4,3.4 C0,3.4 2,2.4 5.8,2.6 C9,2.4 10.6,3 12.4,0.8 C14,6 13.4,12 9.6,15.6 C7.6,17 6.4,15.8 5,17.4 C3.4,16.4 1.6,17.6 0,16 C-5.6,14.4 -9.6,8 -8.8,-1Z', H)); A.set('beardS', put('M-8.8,-1 C-6.6,1.4 -5.4,3.2 -3.4,3.4 C-4,8 -2,13 2,16.6 C1.2,16.8 0.6,16.6 0,16 C-5.6,14.4 -9.6,8 -8.8,-1Z', H)); A.set('beardL', put('M2,10.6 L2.8,13.4 M7,10.4 L7,13.2', H));
      A.eyes(1.8, 8.8, -2, 1.7, 2.2); A.set('blush', put(oval(-1.6, 1.6, 2, 1.1) + ' ' + oval(11, 1.4, 1.1, 1), F)); A.set('brow', put('M-0.6,-5.6 L3.8,-6.2 M7,-6.2 L10.8,-5.6', F));
      A.show('mouthO', p.open > 0.4); A.show('mouth', p.open <= 0.4); A.set('mouthO', put('M2.4,5.6 L9.2,5.4 C9,9.6 3,10 2.4,5.6Z', F)); A.set('mouth', put('M3,6.4 Q6,' + n(6.6 + p.smile * 2.4) + ' 9,6.2', F)); A.part('nose', put(oval(6.2, 1.6, 2.7, 2.3), F));
      A.part('cap', put('M-11.6,-6 C-11.6,-15.6 -5,-18.4 1.6,-18.4 C9,-18.4 13,-14.6 13,-6.4 C5,-8.4 -4,-8.4 -11.6,-6Z', H)); A.set('capS', put('M-11.6,-6 C-11.6,-12.4 -9,-15.8 -5.4,-17.2 C-7.4,-13 -7.4,-10 -6.8,-7.2Z', H)); A.part('peak', put('M3,-8.4 C8,-8.8 12,-8.4 15.4,-7.4 C19,-6.6 21,-5 20.4,-3.6 C15,-5.4 9,-6 3.4,-5.6Z', H)); A.set('badge', put('M1.6,-15.6 L7.6,-15 L7.2,-10.4 L1.4,-10.8Z', H));
      var af = A.arm('F'); A.part('handF', put(HAND, af.H));
      var on = p.prop > 0.4; A.show('box boxT boxS tp', on); if (on) { var q = [(p.hnx + p.hfx) / 2 + 5, (p.hny + p.hfy) / 2 - 6 - p.x2], G = frame(q[0], q[1], p.lean * 0.5 + p.x2 * 0.02); A.part('box', put('M-12,-10 L12,-10 L12,9 L-12,9Z', G)); A.set('boxT', put('M-12,-10 L12,-10 L12,-5.6 L-12,-5.6Z', G)); A.set('boxS', put('M-12,-5.6 L-7,-5.6 L-7,9 L-12,9Z', G)); A.set('tp', put('M-2.4,-10 L2.4,-10 L2.4,-1 L-2.4,-1Z', G)); }
      var a = A.arm('N'); A.set('cufN', put('M-3.4,-5.8 L-0.4,-5.6 L-0.4,5.6 L-3.4,5.8Z', a.H)); A.part('handN', put(FIST, a.H)); A.set('fing', put('M3.6,-1.2 L7,-1 M3.6,1.2 L6.6,1.2', a.H));
    } };

  /* ================= Tick: the clock. All leg and hat, moves to the second, real time on his chest, a key in his back ================= */
  MEMBERS.tick = { label: 'Tick', role: 'scheduled jobs',
    pal: { main: '#f2c230', under: '#fff7d6', trim: '#5a4408', skin: '#f0cfae', hair: '#4b3320', hat: '#2a2233' },
    d: { stand: 49, neck: -31, headR: 11, thigh: 22.5, shin: 21.5, ank: 5, up: 17, fore: 17, hip: [-2.8, 3], sh: [[-8, -25.6], [7.4, -25.6]], feet: [-3.4, 5], legW: [4.6, 4.2, 3.6, 3.3, 3.4], armW: [4, 3.8, 3.4, 3.1, 3], stride: 14, cycle: 1.2, dipw: 2.4, bob: 0.9, walkLean: -0.03, swing: 0.42, breath: 1.2, hold: 18, shadow: 15, top: 127 },
    pose: function (c, t, p, d) {
      var sec = Math.floor(t), snap = ease((t - sec) * 7), beat = (sec % 2 ? 1 : -1) * (2 * snap - 1); // one crisp move a second, like a second hand
      p.x1 = c.frozen ? 0.6 : (sec + snap) * PI / 4; p.x2 = 0; p.smile = 0.3;
      if (c.state === 'idle' || c.state === 'off') { p.look = 0.3 + 0.5 * beat; p.fna = -0.26 * max(0, 1 - (t - sec) * 5) * (c.state === 'idle' ? 1 : 0); p.hfx = -7; p.hfy = p.py - 3; }
      else if (c.state === 'walk') { p.hd = 0.035 * beat; p.hfx = -7 + p.lean * 10; p.hfy = p.py - 3; }
      else if (c.state === 'work') { p.look = 0.7; p.hd = 0.05 + 0.05 * beat; p.lean = 0.03; p.hnx = 21 + 2 * beat; p.hny = p.py - 24; p.prop = 1; p.hfx = 13; p.hfy = p.py - 7; p.brow = 0.6; }
      else if (c.state === 'celebrate') { var u = c.frozen ? 0.5 : (t * 0.42) % 1, k = ease(u * 5) * (1 - ease((u - 0.74) * 5)); p.x2 = k; hang(d, p, 'n', 0.06 + 2.75 * k, 0.95); p.lean = 0.16 * sin(max(0, min(1, (u - 0.25) * 2.4)) * PI); p.hd = p.lean * 0.5; p.hfx = -7; p.hfy = p.py - 3; p.smile = 1; }
      return p;
    },
    build: function (A, c) {
      var P = A.P; A.l('keyS', INK, 3.4); A.l('keyS2', '#c98f3c', 1.6); A.s('key', '#e0b368', 1.1);
      A.s('tailF', shade(P.main, -0.5), 1); A.limb('legF', '#2c2433', '#1f1826'); A.s('shoeF', '#1c1620', 1); A.s('spatF', '#cfc4a6', 0.8);
      A.limb('legN', '#4a3d55', '#2f2638'); A.l('pin', '#6a5a78', 0.8); A.s('shoeN', '#2a2233', 1); A.s('spatN', P.under, 0.8);
      A.limb('armF', P.mainD, shade(P.main, -0.5)); A.s('handF', '#d9d2c4', 1);
      A.s('tail', P.main, 1.1); A.s('tailS', P.mainD); A.s('body', P.main, 1.1); A.s('bodyS', P.mainD); A.s('vest', '#3d3247', 1); A.s('shirt', P.under, 0.8); A.l('lap', shade(P.main, -0.5), 1.1); A.s('bow', '#c0392b', 0.9);
      A.s('clk', '#c98f3c', 1.1); A.s('dial', '#fffbe8', 0.8); A.l('marks', '#6a4a1a', 0.8); A.l('hour', '#1d1622', 1.6); A.l('minute', '#1d1622', 1.1); A.l('second', '#d23b2b', 0.8);
      A.s('ear', P.skinD, 1); A.s('head', P.skin, 1.1); A.s('headS', shade(P.skin, -0.16)); A.s('hairS', P.hair, 0.9);
      A.s('eye', '#2a1a16'); A.s('glint', '#fff'); A.l('lids', '#2a1a16', 1.2); A.l('mono', '#c98f3c', 1.3); A.l('monoC', '#e0b368', 0.8); A.l('brow', P.hair, 1.6); A.s('nose', shade(P.skin, -0.12), 0.75); A.s('mous', P.hair, 1); A.l('mouth', '#6e2a24', 1.1);
      A.s('pate', P.hair, 1); A.s('hat', P.hat, 1.1); A.s('hatS', shade(P.hat, -0.4)); A.l('hatL', shade(P.hat, 0.3), 1.3); A.s('band', P.main, 0.9); A.s('brim', P.hat, 1.1);
      A.limb('armN', P.main, P.mainD, 1.2); A.s('cufN', P.under, 0.9); A.s('handN', '#fff', 1); A.s('point', '#fff', 1);
    },
    draw: function (A, c) {
      var T = A.T, K = A.K, p = A.p, w = c.frozen ? 0.3 : sin(c.wave), sw = -c.flow * 3 + 0.8 * w * (0.4 + c.flow);
      var kq = T(-12.6, -14), kh = 5.4 * abs(cos(p.x1)) + 1; A.set('keyS', put('M-8,-14 L-13,-14', T)); A.set('keyS2', put('M-8,-14 L-13,-14', T)); A.part('key', 'M' + pt([kq[0], kq[1]]) + ' ' + put('C-15,' + n(-14 - kh * 1.5) + ' -20,' + n(-14 - kh * 1.4) + ' -19.6,' + n(-14 - kh * 0.4) + ' C-19.4,-14 -18,-14 -16.4,-14 C-18,-14 -19.4,-14 -19.6,' + n(-14 + kh * 0.4) + ' C-20,' + n(-14 + kh * 1.4) + ' -15,' + n(-14 + kh * 1.5) + ' -12.6,-14Z', T));
      var sit = p.sit, Q = function (x, y) { return K(x + sw * y / 22 - sit * y * 0.35, y * (1 - 0.35 * sit)); };
      A.part('tailF', 'M' + pt(T(2, -2)) + ' L' + [Q(1, 14), Q(-5, 26), Q(-8, 22), Q(-7, 0)].map(pt).join(' L') + 'Z');
      var shoe = 'M-4,-3 C-1.6,-3.8 1.6,-3.8 3.4,-3 C5,-0.8 10,-0.4 12.4,2.2 C13,3.4 12.6,5 12,5 L-4.4,5 C-4.8,2.4 -4.6,-0.6 -4,-3Z', spat = 'M-4.4,-3.4 L3.8,-3.4 L5.4,-0.4 L2,1.4 L-4.4,1Z';
      ['F', 'N'].forEach(function (k) { var L = A.leg(k, shoe); A.set('spat' + k, put(spat, L.B)); if (k === 'N') A.set('pin', I.smooth(L.s.map(function (q) { return [q[0] + 1.6, q[1] - 0.2 * p.sit]; }))); });
      var af = A.arm('F'); A.part('handF', put(HAND, af.H)); A.show('armF armFs handF', true);
      A.part('body', put('M-5.4,-30.6 C-9.6,-30 -10.6,-26 -9.8,-18 C-9.2,-12 -8,-6 -8.6,1 L8,1 C7.6,-6 8.8,-12 9.4,-18 C10,-26 8.8,-30 5.6,-30.6Z', T)); A.set('bodyS', put('M-5.4,-30.6 C-9.6,-30 -10.6,-26 -9.8,-18 C-9.2,-12 -8,-6 -8.6,1 L-4,1 C-5,-8 -6.4,-20 -3,-30.6Z', T));
      A.part('tail', 'M' + pt(T(-8.6, -3)) + ' L' + pt(T(0, -1)) + ' C' + [Q(-1, 8), Q(-4, 18), Q(-7, 29)].map(pt).join(' ') + ' L' + pt(Q(-12, 25)) + ' C' + [Q(-11, 14), Q(-9.6, 6), T(-8.6, -3)].map(pt).join(' ') + 'Z'); A.set('tailS', 'M' + pt(T(-8.6, -3)) + ' L' + pt(T(-4.6, -2)) + ' C' + [Q(-6, 8), Q(-7, 16), Q(-9.6, 26.6)].map(pt).join(' ') + ' L' + pt(Q(-12, 25)) + ' C' + [Q(-11, 14), Q(-9.6, 6), T(-8.6, -3)].map(pt).join(' ') + 'Z');
      A.set('vest', put('M-2.6,-30 L7,-30 L8,-14 L7.6,0.6 L4.4,3.4 L1,0.8 L-3,1 L-2.4,-14Z', T)); A.set('shirt', put('M-1.4,-30.4 L6.2,-30.4 L2.8,-20Z', T)); A.set('lap', put('M-2.8,-30 L-1.6,-21 L-2.6,-1 M7.2,-30 L7.6,-21', T));
      var C = frame(T(2.8, -12.4)[0], T(2.8, -12.4)[1], p.lean); A.part('clk', put(oval(0, 0, 8, 8), C)); A.set('dial', put(oval(0, 0, 6.4, 6.4), C)); var mk1 = ''; for (var i = 0; i < 12; i++) { var a0 = i * PI / 6; mk1 += 'M' + n(sin(a0) * 5.6) + ',' + n(-cos(a0) * 5.6) + ' L' + n(sin(a0) * (i % 3 ? 5 : 4.2)) + ',' + n(-cos(a0) * (i % 3 ? 5 : 4.2)) + ' '; } A.set('marks', put(mk1, C));
      var now = new Date(), mi = now.getMinutes(), hr = now.getHours() % 12 + mi / 60, sc = c.frozen ? now.getSeconds() : now.getSeconds() - 1 + ease(now.getMilliseconds() / 160); // the actual time where you are
      [['hour', hr / 12, 3], ['minute', mi / 60, 4.8], ['second', sc / 60, 5.2]].forEach(function (h) { var a = h[1] * 2 * PI; A.set(h[0], put('M0,0 L' + n(sin(a) * h[2]) + ',' + n(-cos(a) * h[2]), C)); });
      A.set('bow', put('M2.4,-29 L-2.8,-32 L-2.8,-25.6Z M2.4,-29 L7.6,-32 L7.6,-25.6Z ' + oval(2.4, -28.9, 1.4, 1.5), T));
      var H = A.head(1.4, -31, 11, 0.98), F = A.F;
      A.part('head', put('M-8.2,-3 C-8.4,-11 -4,-14 1,-14 C7,-14 9.4,-9.6 9.4,-4 C9.6,2 9.4,7 7.4,10.4 C5.8,12.6 2.6,12.6 0.6,11.4 C-3.4,9 -7,4.6 -8.2,-3Z', H)); A.set('headS', put('M-8.2,-3 C-8.2,-8 -6.6,-11.4 -4,-13 C-5.6,-4 -3,5 3,12.2 C2.2,12.2 1.2,11.8 0.6,11.4 C-3.4,9 -7,4.6 -8.2,-3Z', H)); A.set('ear', put(oval(-6, 0, 2.2, 3), H)); A.set('hairS', put('M-8.6,-8 L-4,-8 L-4.4,-2 L-6,1.4 L-8.4,-2.6Z', H));
      A.eyes(1.2, 7.2, -2, 1.3, 1.9); A.set('mono', put(oval(7.3, -1.9, 3.1, 3.4), F)); A.set('monoC', put('M9.6,0.8 C11,6 8,14 5,19', H)); A.set('brow', put('M-1.2,' + n(-6.4 - p.brow) + ' Q1,' + n(-7.8 - p.brow) + ' 3.4,-6.4 M5.6,-6.8 Q7.8,' + n(-8 - p.brow) + ' 9.4,-6.4', F));
      A.set('mouth', put('M2.6,8.6 Q4.6,' + n(8.6 + p.smile * 1.6) + ' 6.6,8.4', F)); A.part('mous', put('M4.6,4.4 C2.6,3.6 0,5.4 -1.4,6.8 C-2.8,8 -4.6,7 -4.2,5 C-5.8,7.6 -3.6,10 -1,9 C1.4,8.2 3,7.4 4.8,7 C6.4,7.6 8.4,8.4 10.4,8.6 C13,8.8 14.4,6.4 13,4.4 C13.2,6.2 11.6,7 10.4,6 C9,4.6 6.6,3.6 4.6,4.4Z', F)); A.part('nose', put('M5,-0.2 C7,0.6 9.4,2.6 8.6,4.4 C7.4,5.8 4.6,5.6 4.2,4Z', F));
      A.set('pate', put('M-8.4,-6 C-8.2,-12.4 -4,-14.8 1,-14.8 C6,-14.8 9,-12 9.4,-8.4 C5,-11 -3,-10.6 -8.4,-6Z', H));
      var a = A.arm('N'); A.part('cufN', put('M-2.6,-4 L0,-3.8 L0,3.8 L-2.6,4Z', a.H)); A.part('handN', put(p.prop > 0.5 || p.x2 > 0.3 ? FIST : HAND, a.H)); A.show('point', p.prop > 0.5); if (p.prop > 0.5) { var h0 = a.H(4, 0), U = frame(h0[0], h0[1], 0.2 * (p.hnx - 21)); A.part('point', put('M-1.8,0 L-1.6,-9.4 C-1.4,-11 1.2,-11 1.4,-9.4 L1.8,0Z', U)); }
      var hl = H(0.8, -9.4), hr2 = a.H(4, 1), hx = p.x2, at = mid(hl, [hr2[0] + 9, hr2[1] - 1], ease(hx)), J = frame(at[0], at[1], p.hd + p.lean * 0.35 - 0.06 + 0.35 * hx);
      A.part('hat', put('M-8.6,0 L-9.6,-23 C-4,-25 5,-25 10.4,-23 L9.2,0Z', J)); A.set('hatS', put('M-8.6,0 L-9.6,-23 C-7.6,-23.8 -6,-24 -4.4,-24.2 L-4,0Z', J)); A.set('hatL', put('M6.8,-20 L6.2,-9', J)); A.set('band', put('M-8.8,-6.6 C-3,-5 4,-5 9.4,-6.6 L9.2,-1 L-8.6,-1Z', J)); A.part('brim', put('M-14,0.4 C-13,-2 -9,-1.4 0,-1.4 C9,-1.4 14,-2 15,0.2 C12,3.4 -11,3.6 -14,0.4Z', J));
    } };

  /* ================= Quill: the writer. Tiny, no visible feet, more hat than person, a feather taller than the desk ================= */
  MEMBERS.quill = { label: 'Quill', role: 'reporter',
    pal: { main: '#9a63e0', under: '#e9dcff', accent: '#ffe9a8', trim: '#4f2a8e', skin: '#e3b79a', hair: '#ece8f6' },
    d: { stand: 27, neck: -28, headR: 11, thigh: 10, shin: 10, ank: 5, up: 12.5, fore: 12, hip: [-4, 4], sh: [[-8.4, -20.6], [8, -20.6]], feet: [-4, 6], legW: [4, 4, 4, 4, 4], armW: [4.4, 5, 5.8, 6.8, 7.8], stride: 7, cycle: 0.72, dipw: 0, bob: 0.7, walkLean: 0.08, swing: 0.2, breath: 1.6, hold: 16, shadow: 19, top: 112 },
    pose: function (c, t, p, d) {
      p.x1 = 0.5 + 0.03 * sin(t * 1.3); p.prop = 1; p.x2 = 0;
      var hold = function (x, y) { p.hnx = x; p.hny = p.py + y; };
      if (c.state === 'idle' || c.state === 'off') { hold(14, -8 + 0.4 * sin(t * 1.6)); p.hfx = 9; p.hfy = p.py - 8; p.hd = 0.04 * sin(t * 0.7); }
      else if (c.state === 'walk') { hold(14, -10); p.hfx = 10; p.hfy = p.py - 9; p.x1 = 0.5 - 0.1 * c.mv; }
      else if (c.state === 'work') { var u = (t * 0.55) % 1, r = u < 0.86 ? u / 0.86 : 1 - ease((u - 0.86) / 0.14); p.x2 = 1; p.look = 0.55 + 0.3 * r; p.hd = 0.18; p.lean = 0.07; p.hfx = 23; p.hfy = -33; p.hnx = 11 + 9 * r; p.hny = -39 + 1.5 * sin(t * 15) * (u < 0.86 ? 1 : 0); p.x1 = 0.5 + 0.07 * sin(t * 15) + 0.1 * r; }
      else if (c.state === 'celebrate') { var a = c.frozen ? 0.4 : t * 5; p.hop = 3 * abs(sin(t * 5)); hold(15 + 4 * cos(a), -27 + 4 * sin(a)); p.x1 = 0.62 + 0.25 * cos(a); p.hfx = 15; p.hfy = p.py - 27; p.open = 1; p.smile = 1; p.hd = -0.08; }
      else p.prop = 0;
      return p;
    },
    build: function (A, c) {
      var P = A.P; A.s('braidB', shade(P.hair, -0.2), 1); A.s('legF', INK); A.s('legN', INK); A.s('shoeF', '#7a5a2a', 1); A.s('shoeN', '#d9a441', 1);
      A.limb('armF', P.mainD, shade(P.main, -0.5)); A.s('trimF', shade(P.accent, -0.3), 0.8); A.s('handF', P.skinD, 1);
      A.s('robe', P.main, 1.2); A.s('robeS', P.mainD); A.s('inner', P.trim, 0.9); A.l('fold', P.mainD, 1.3); A.s('hem', P.accent, 0.8); A.l('gold', P.accent, 1.5); A.s('star', P.accent); A.s('clasp', '#e0a93a', 0.9); A.s('cape', shade(P.main, 0.12), 1.1); A.s('capeS', P.mainD);
      A.s('hairB', P.hair, 1); A.s('ear', P.skinD, 0.9); A.s('head', P.skin, 1.1); A.s('headS', shade(P.skin, -0.16)); A.s('blush', '#d0607a', 0, { opacity: 0.4 });
      A.s('gl', '#f4f0ff', 0, { opacity: 0.55 }); A.s('eye', '#2a1a3a'); A.s('glint', '#fff'); A.l('lids', '#2a1a3a', 1.2); A.l('glass', '#e0a93a', 1.2); A.l('mouth', '#5a2438', 1.2); A.s('mouthO', '#5a2438', 0.8); A.s('nose', shade(P.skin, -0.1), 0.75); A.s('hair', P.hair, 1); A.l('hairL', shade(P.hair, -0.22), 1);
      A.s('hat', P.main, 1.2); A.s('hatS', P.mainD); A.s('band', P.accent, 0.9); A.l('hatF', P.mainD, 1.3); A.s('brim', shade(P.main, -0.12), 1.2); A.s('hstar', P.accent, 0.7);
      A.s('page', '#f6efd8', 1.1); A.s('pageC', '#d8caa2', 0.9); A.l('ink', '#6a5a8a', 1);
      A.limb('armN', P.main, P.mainD, 1.2); A.s('trimN', P.accent, 0.8);
      A.s('fea', '#fff', 1.1); A.s('feaS', '#cdbcf2'); A.l('feaL', '#8a6ad0', 1); A.s('nib', '#e0a93a', 0.8); A.s('handN', P.skin, 1); A.s('inkS', '#4b3a78');
      A.l('swirl', P.accent, 1.4);
    },
    draw: function (A, c) {
      var T = A.T, p = A.p, w = c.frozen ? 0.4 : sin(c.wave), w2 = c.frozen ? -0.3 : sin(c.wave - 1.4), f = c.flow, s = p.sit, y0 = p.py - p.hop;
      var shoe = 'M-3.4,-1 C0,-2 5,-1.6 8,1 C10,2.8 9.4,5 8,5 L-3.8,5Z'; A.leg('F', shoe); A.leg('N', shoe);
      var G = function (x, y) { return [p.px + x, y - p.hop * 0.9]; }, bk = -f * 4.6 - 0.9 * w * (0.6 + f), kn = 17 * s; // the hem trails behind when gliding; the lap pushes it out when seated
      A.part('braidB', put('M-7,-30 C-13,-24 -15,-14 -13,-6 L-9.4,-4 L-7,-8 C-8,-16 -5,-24 -1,-29Z', T));
      var af = A.arm('F'); A.set('trimF', put('M-2.4,-8.4 L0.6,-8.6 L0.6,8.6 L-2.4,8.4Z', af.H)); A.part('handF', put(HAND, af.H));
      var hem = [G(-20 + bk, -3.4 + 0.8 * w), G(-10 + bk * 0.5, -1.6 + 0.6 * w2), G(2, -3 - 0.6 * w), G(17 + kn * 0.45 - f * 2, -2.4 + 0.6 * w2)];
      var L1 = ' C' + [T(-13, -14), G(-15 + bk * 0.4, -14), hem[0]].map(pt).join(' '), R1 = 'C' + [G(15 + kn * 0.8 - f, -14 - 9 * s), T(11 + kn * 0.5, -10 + 4 * s), T(8, -27)].map(pt).join(' ') + 'Z';
      A.part('robe', 'M' + pt(T(-7, -27)) + L1 + ' Q' + pt(G(-15 + bk * 0.8, 0.6)) + ' ' + pt(hem[1]) + ' Q' + pt(G(-3, 0.8)) + ' ' + pt(hem[2]) + ' Q' + pt(G(10, 0.8)) + ' ' + pt(hem[3]) + ' ' + R1);
      A.set('robeS', 'M' + pt(T(-7, -27)) + L1 + ' Q' + pt(G(-15 + bk * 0.8, 0.6)) + ' ' + pt(hem[1]) + ' C' + [G(-9, -14), T(-8, -12), T(-3, -27)].map(pt).join(' ') + 'Z');
      A.set('inner', 'M' + pt(T(2, -24)) + ' L' + pt(T(5.4, -24)) + ' C' + [T(8 + kn * 0.4, -8 + 2 * s), G(10 + kn * 0.7, -12 - 6 * s), G(11 + kn * 0.45, -3)].map(pt).join(' ') + ' L' + pt(G(4 + kn * 0.3, -2.4)) + ' C' + [G(5 + kn * 0.6, -12 - 6 * s), T(3 + kn * 0.35, -8 + 2 * s), T(2, -24)].map(pt).join(' ') + 'Z');
      A.set('gold', 'M' + pt(T(2, -24)) + ' C' + [T(3 + kn * 0.35, -8 + 2 * s), G(5 + kn * 0.6, -12 - 6 * s), G(4 + kn * 0.3, -2.4)].map(pt).join(' ') + ' M' + pt(T(5.4, -24)) + ' C' + [T(8 + kn * 0.4, -8 + 2 * s), G(10 + kn * 0.7, -12 - 6 * s), G(11 + kn * 0.45, -3)].map(pt).join(' '));
      A.set('fold', 'M' + pt(T(-4, -8)) + ' Q' + pt(G(-4, -14)) + ' ' + pt(G(-4 + bk * 0.3, -4))); A.set('hem', 'M' + pt(hem[0]) + ' Q' + pt(G(-15 + bk * 0.8, 0.6)) + ' ' + pt(hem[1]) + ' Q' + pt(G(-3, 0.8)) + ' ' + pt(hem[2]) + ' L' + pt(G(2, -5.6)) + ' Q' + pt(G(-3, -2)) + ' ' + pt(G(-10 + bk * 0.5, -4.6)) + ' Q' + pt(G(-15 + bk * 0.8, -2.2)) + ' ' + pt([hem[0][0] + 0.6, hem[0][1] - 3]) + 'Z');
      A.part('cape', put('M-6,-29 C-12,-27.6 -14.4,-21 -14.4,-15 C-9,-12.4 -4,-13.4 0,-15 C3,-12.8 9,-12.6 12.4,-15 C12.4,-21 11,-27.6 7,-29Z', T)); A.set('capeS', put('M-6,-29 C-12,-27.6 -14.4,-21 -14.4,-15 C-12.4,-13.8 -10.4,-13.6 -8.4,-13.6 C-9,-20 -7,-26 -3,-29Z', T));
      var H = A.head(1.2, -27.6, 8.4), F = A.F;
      A.part('hairB', put('M-9.6,-6 C-14,2 -14,10 -10.6,15.6 L-7.4,12.6 L-5,16 L-2.6,8 L-1,-4Z', H));
      A.part('head', put('M-9,-3 C-9,-10 -4,-12 1,-12 C7,-12 10.2,-8 10.4,-3 C10.8,2 10,6.6 7,9 C4.6,10.6 1.6,10.4 -1.4,9 C-5.4,7 -8.4,3 -9,-3Z', H)); A.set('headS', put('M-9,-3 C-9,-6 -8,-9 -6,-10.4 C-7,-2 -4,5 2.4,10 C1.2,10 0,9.6 -1.4,9 C-5.4,7 -8.4,3 -9,-3Z', H)); A.set('ear', put(oval(-6.4, 0.6, 2.1, 2.7), H));
      A.set('blush', put(oval(-1, 4.6, 2, 1.2) + ' ' + oval(9, 4.4, 1.1, 1.1), F)); A.set('gl', put(oval(1.4, 0, 3.7, 3.7) + ' ' + oval(8.4, 0, 2.9, 3.5), F)); A.eyes(1.9, 8.4, 0.2, 1.5, 2.1); A.set('glass', put(oval(1.4, 0, 3.7, 3.7) + ' ' + oval(8.4, 0, 2.9, 3.5) + ' M-2.4,-0.6 L-6,-1', F));
      A.show('mouthO', p.open > 0.4); A.show('mouth', p.open <= 0.4); A.set('mouthO', put('M3,6 L7.4,5.8 C7.4,8.6 3.4,9 3,6Z', F)); A.set('mouth', put('M2.8,6.6 Q5,' + n(6.6 + p.smile * 1.8) + ' 7.6,6.2', F)); A.part('nose', put('M4.6,0.4 C7,1.6 10,2.8 9.2,4.6 C8.2,5.8 5.4,5 4.4,4Z', F));
      A.set('hair', put('M-9.8,-7 C-4,-9 4,-8.6 9.6,-7.4 C6,-6 3.4,-5.4 0.6,-5.2 C-2.6,-4.8 -4.6,-3 -5.4,0 C-6,4 -7,8 -9,11.6 C-11.6,6 -11.6,-1 -9.8,-7Z', H)); A.set('hairL', put('M-8.6,-3 C-9.4,1 -9.4,4 -8.8,7', H));
      var fl = 1.2 * w2 * (0.6 + f) - f * 3.4, W = function (x, y) { var u = max(0, (-y - 8) / 26); return H(x + fl * u * u * 2, y); };
      A.part('hat', put('M-11.6,-7.4 C-9,-15 -7,-21 -6,-27 C-5.4,-32 -9,-36 -15.6,-35.6 C-10,-41 -0.4,-40.6 3.2,-34 C6,-27 9,-16 12.8,-7.6Z', W)); A.set('hatS', put('M-11.6,-7.4 C-9,-15 -7,-21 -6,-27 C-5.4,-32 -9,-36 -15.6,-35.6 C-12,-37.6 -5,-37 -2.4,-32 C-1.4,-24 -4.4,-14 -5,-7.4Z', W)); A.set('hatF', put('M-3.6,-27.6 L2,-29.4 M-3,-24 L0.4,-24.8', W)); A.set('band', put('M-10.4,-11.4 C-4,-9.6 5,-9.8 11.2,-12 L12.8,-7.4 L-11.6,-7.2Z', W));
      A.part('brim', put('M-20,-6.4 C-16,-10.4 -8,-9.2 1,-9.2 C10,-9.2 17,-11 22,-7.6 C17,-3.4 -14,-2.2 -20,-6.4Z', H)); A.set('hstar', put('M3,-23.4 L4.2,-20.4 L7.4,-20 L5,-18 L5.8,-14.8 L3,-16.6 L0.2,-14.8 L1,-18 L-1.4,-20 L1.8,-20.4Z', W));
      A.set('clasp', put(oval(3.4, -24.6, 2.4, 2.4), T)); A.set('star', put('M-9,-18.6 l0.8,1.6 l1.8,0.2 l-1.4,1.2 l0.4,1.8 l-1.6,-1 l-1.6,1 l0.4,-1.8 l-1.4,-1.2 l1.8,-0.2Z'.replace(/l/g, 'l'), function (x, y) { return [x, y]; })); c.e.star.setAttribute('display', 'none');
      var pg = p.x2 > 0.4; A.show('page pageC ink', pg); if (pg) { var N = frame(p.hfx + 1, p.hfy - 3, 0.05); A.part('page', put('M-9,-11 L11,-11 L10.4,8 C10,14 12,17 8,20 L-8,18 C-11,14 -8.6,8 -9,-11Z', N)); A.part('pageC', put('M-10.6,-13.4 L12.6,-13.4 L12.6,-9.6 L-10.6,-9.6Z', N)); var q = '', r = (p.hnx - 13) / 11; [0, 1, 2, 3].forEach(function (i) { var len = i < 3 ? 13 - (i * 4) % 5 : 13 * max(0.05, min(1, r)); q += 'M-6,' + (-5 + i * 4) + ' L' + n(-6 + len) + ',' + (-5 + i * 4) + ' '; }); A.set('ink', put(q, N)); }
      var a = A.arm('N'); A.part('trimN', put('M-2.6,-8.6 L0.8,-8.8 L0.8,8.8 L-2.6,8.6Z', a.H));
      var on = p.prop > 0.4; A.show('fea feaS feaL nib', on); if (on) { var h = a.H(4, 0), Z = frame(h[0], h[1], p.x1), cv = 1.4 * w - f * 3, V = function (x, y) { var u = max(0, -y / 40); return Z(x + cv * u * u * 2, y); };
        A.part('fea', put('M-0.4,-5 C-6.6,-13 -8,-26 0,-41 C2,-43.6 4.4,-44 6.4,-43 C10,-32 9.6,-17 1.4,-5Z', V)); A.set('feaS', put('M-0.4,-5 C-6.6,-13 -8,-26 0,-41 C1,-42.4 2.2,-43 3.4,-43.4 C3,-30 2,-16 0.6,-5Z M9,-24 L4.6,-21.6 L8.4,-20.6Z', V)); A.set('feaL', put('M0.4,0 C1.8,-14 3.4,-28 4.4,-40', V)); A.part('nib', put('M-1.2,-5 L1.8,-5 L1.4,4 L0,8.4 L-1.2,4Z', V)); }
      A.part('handN', put(FIST, a.H)); A.set('inkS', put(oval(5, -1, 1.1, 0.9), a.H));
      var cel = c.state === 'celebrate'; A.show('swirl', cel); if (cel) { var z = '', m = [p.hnx + 4, p.hny - 34]; for (var i = 0; i < 6; i++) { var an = i * PI / 3 + (c.frozen ? 0 : c.time * 2), r1 = 14 + 3 * sin(c.time * 5 + i), x = m[0] + cos(an) * r1, y = m[1] + sin(an) * r1 * 0.7; z += 'M' + n(x - 1.6) + ',' + n(y) + ' L' + n(x + 1.6) + ',' + n(y) + ' M' + n(x) + ',' + n(y - 1.6) + ' L' + n(x) + ',' + n(y + 1.6) + ' '; } A.set('swirl', z); }
    } };

  var oc = g.Crew.create, os = g.Crew.snapshot;
  g.Crew.create = function (k, o) { return MEMBERS[k] ? create(k, o) : oc(k, o); };
  g.Crew.snapshot = function (k, s, o) { return MEMBERS[k] ? snapshot(k, s, o) : os(k, s, o); };
  g.Cast = { create: create, snapshot: snapshot, MEMBERS: MEMBERS, STATES: STATES };
})(typeof window !== 'undefined' ? window : this);
