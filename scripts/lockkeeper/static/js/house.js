/* Lockkeeper lock house: the house by the water, drawn as SVG strings. Classic script, defines House.
 * World units: the ground floor, quay, jetty and Ramone's deck stand at y = 890, the upper floors at 720 and 550.
 * Each part is its own still picture (House.sky, House.moon, House.back, House.boat), so nothing here moves and the browser can keep it.
 * Anything that moves is drawn by weather.js (canvas) or scene.js (crew, crates, lift, signs).
 * env is skyEnv() from sky.js: ph (dawn, day, dusk, night), wx, heavy, wind, lit, waxing, xmas. */
(function (g) {
  'use strict';
  const INK = '#0c0b14';
  let gid = 0, defs = '', EV = { ph: 'night', wx: 'clear', lit: 1, waxing: true, xmas: false }, GK = 1;
  const at = (o) => Object.entries(o || {}).map(([k, v]) => ` ${k}="${v}"`).join('');
  const line = (w) => (w ? ` stroke="${INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"` : '');
  const R = (x, y, w, h, f, r = 0, s = 2, o) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}"${line(s)}${at(o)}/>`;
  const C = (x, y, r, f, s = 2, o) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"${line(s)}${at(o)}/>`;
  const E = (x, y, a, b, f, s = 2, o) => `<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="${f}"${line(s)}${at(o)}/>`;
  const P = (d, f, s = 2, o) => `<path d="${d}" fill="${f}"${line(s)}${at(o)}/>`;
  const L = (d, c, w = 2, o) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"${at(o)}/>`;
  const LL = (d, c, w = 3) => L(d, INK, w + 3.4) + L(d, c, w); // an outlined stroke
  const G = (x, y, s, o) => `<g transform="translate(${x} ${y})"${at(o)}>${s}</g>`;
  const T = (x, y, t, z, f, a = 'start', o) => `<text x="${x}" y="${y}" font-size="${z}" fill="${f}" text-anchor="${a}"${at(o)}>${t}</text>`;
  const N = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
  const lin = (a, b, h) => { const id = 'hg' + (++gid); defs += `<linearGradient id="${id}" x1="0" y1="0" x2="${h ? 1 : 0}" y2="${h ? 0 : 1}"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`; return `url(#${id})`; };
  const fade = (c, a, b, h) => { const id = 'hg' + (++gid); defs += `<linearGradient id="${id}" x1="0" y1="0" x2="${h ? 1 : 0}" y2="${h ? 0 : 1}"><stop offset="0" stop-color="${c}" stop-opacity="${a}"/><stop offset="1" stop-color="${c}" stop-opacity="${b}"/></linearGradient>`; return `url(#${id})`; };
  let glowOf = {};
  const glow = (x, y, r, c = '#ffc266', a = 0.6, ry) => { if (!glowOf[c]) { glowOf[c] = 'hg' + (++gid); defs += `<radialGradient id="${glowOf[c]}"><stop offset="0" stop-color="${c}" stop-opacity=".9"/><stop offset=".35" stop-color="${c}" stop-opacity=".38"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></radialGradient>`; } return `<ellipse cx="${x}" cy="${y}" rx="${r}" ry="${ry || r}" fill="url(#${glowOf[c]})" opacity="${(a * GK).toFixed(2)}" style="mix-blend-mode:screen"/>`; };
  let seed = 11; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;

  /* ---------- light and weather ---------- */
  const PAL = {
    night: { sky: ['#0a1030', '#3b4c8c'], bank: ['#202c5c', '#182148'], town: '#121a3c', water: ['#27407f', '#0c1638'], win: ['#152250', '#4a5a96'], far: '#1b2547', wet: '#22386f', stone: ['#76788f', '#4a4c66'], glow: 1, stars: 1 },
    dawn: { sky: ['#39488c', '#f7b98e'], bank: ['#7d6f9e', '#574f82'], town: '#403d6e', water: ['#8d86b8', '#33437c'], win: ['#5a62a0', '#f4b48a'], far: '#51497a', wet: '#7d7bb0', stone: ['#9a93a6', '#625f7c'], glow: 0.8, stars: 0.3 },
    day: { sky: ['#4b9fe2', '#d3ecfb'], bank: ['#8dbd9d', '#659c83'], town: '#7e93b4', water: ['#5eaadb', '#28689f'], win: ['#6cb6ef', '#d3ecfb'], far: '#6f9f93', wet: '#5fa7d6', stone: ['#b4b3bf', '#84839a'], glow: 0.38, stars: 0 },
    dusk: { sky: ['#2c2b68', '#f1905f'], bank: ['#5b4478', '#3e315f'], town: '#2c2650', water: ['#7a5f94', '#1f2858'], win: ['#4a4a8a', '#f09a66'], far: '#3f3363', wet: '#6a5a92', stone: ['#89809a', '#554f6e'], glow: 0.85, stars: 0.3 } };
  const GREY = { night: '#232a42', dawn: '#77728f', day: '#8f9db0', dusk: '#544f6c' }, MURK = { clear: 0, cloud: 0.45, rain: 0.68, snow: 0.55, fog: 0.72, storm: 0.86 };
  const blend = (a, b, t) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(a.substr(i, 2), 16) * (1 - t) + parseInt(b.substr(i, 2), 16) * t).toString(16).padStart(2, '0')).join('');
  const dull = (c, k = 1) => (Array.isArray(c) ? c.map((x) => dull(x, k)) : blend(c, GREY[EV.ph], MURK[EV.wx] * k));
  const pal = () => PAL[EV.ph];
  /* the moon as it really is tonight. A new moon stays as a faint disc, because Atlas loves it. A drawing choice only: the words say "new" */
  const moonDisc = (x, y, r, a = 1) => { const f = EV.lit, id = 'hc' + (++gid), rx = (Math.abs(1 - 2 * f) * r).toFixed(2), day = EV.ph === 'day', lit = `M0,${-r} A${r},${r} 0 0 1 0,${r} A${rx},${r} 0 0 ${f > 0.5 ? 1 : 0} 0,${-r}Z`;
    defs += `<clipPath id="${id}"><path d="${lit}"/></clipPath>`; const sea = (cx, cy, k) => C((cx * r).toFixed(1), (cy * r).toFixed(1), (k * r).toFixed(1), day ? '#d5e3f0' : '#e6d29c', 0, { opacity: 0.6 });
    return `<g transform="translate(${x} ${y}) rotate(${EV.waxing ? -18 : 18}) scale(${EV.waxing ? 1 : -1} 1)" opacity="${a}">${C(0, 0, r, day ? '#ffffff' : '#c9d4ff', 0, { opacity: day ? 0.2 : 0.17 })}${f > 0.01 ? P(lit, day ? '#f7fbff' : '#fff2cf', 0) + `<g clip-path="url(#${id})">${sea(-0.32, -0.3, 0.19) + sea(0.3, 0.26, 0.25) + sea(0.16, -0.52, 0.12) + sea(-0.3, 0.42, 0.11) + sea(0.52, -0.16, 0.1)}</g>` : ''}</g>`; };
  const moonShine = () => (0.2 + 0.8 * EV.lit) * (1 - MURK[EV.wx] * 0.75);
  const moonSeen = () => Math.max(0.42, 1 - MURK[EV.wx] * 0.7) * (EV.ph === 'day' ? 0.8 : 1);
  /* weather on a pane of glass */
  const onGlass = (x, y, w, h) => (EV.wx === 'rain' || EV.wx === 'storm' ? N(Math.round(w * h / 230), () => L(`M${(x + rnd() * w).toFixed(1)},${(y + rnd() * h * 0.85).toFixed(1)} l-1.2,${(4 + rnd() * 5).toFixed(1)}`, '#dbe8ff', 1, { opacity: 0.55 })) : EV.wx === 'snow' ? N(Math.round(w * h / 170), () => C((x + rnd() * w).toFixed(1), (y + rnd() * h).toFixed(1), (0.8 + rnd() * 0.9).toFixed(1), '#fff', 0, { opacity: 0.9 })) + E(x + w * 0.3, y + h, w * 0.36, 4, '#fff', 0) + E(x + w * 0.75, y + h, w * 0.3, 3, '#fff', 0) : EV.wx === 'fog' ? R(x, y, w, h, '#e4e9f2', 0, 0, { opacity: EV.ph === 'day' ? 0.5 : 0.2 }) : '');

  /* ---------- things used in more than one room ---------- */
  const crate = (x, y, c, bad) => G(x, y, R(-14, -23, 28, 23, c, 2.5) + R(-14, -23, 28, 6, '#ffffff', 2, 0, { opacity: 0.28 }) + R(4, -17, 10, 17, '#000', 0, 0, { opacity: 0.16 }) + R(-3, -23, 6, 23, '#f7efd9', 0, 0) + R(-14, -23, 28, 23, 'none', 2.5) + (bad ? `<g class="pulse">${C(12, -25, 7.5, '#ff5a4a')}${T(12, -20.8, '!', 12, '#fff', 'middle', { 'font-weight': 700 })}</g>` : ''));
  const lampHang = (x, y0, len, c, gl) => L(`M${x},${y0} V${y0 + len}`, INK, 2.4) + P(`M${x - 17},${y0 + len + 13} Q${x - 15},${y0 + len} ${x},${y0 + len - 2} Q${x + 15},${y0 + len} ${x + 17},${y0 + len + 13}Z`, c) + E(x, y0 + len + 13, 8, 3.6, '#fff1c4', 0) + glow(x, y0 + len + 26, 95, gl || '#ffc266', 0.62, 78);
  const books = (x, y, n, h, pal) => { let s = '', k = x; for (let i = 0; i < n; i++) { const w = 5 + rnd() * 4, t = h * (0.72 + rnd() * 0.28); s += R(k.toFixed(1), (y - t).toFixed(1), w.toFixed(1), t.toFixed(1), pal[i % pal.length], 0.8, 1.2); k += w + 0.6; } return s; };
  const pot = (x, y, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})">` + P('M0,-12 C-3,-30 -20,-30 -20,-40 C-8,-42 -2,-30 0,-20 C-2,-40 -8,-48 -2,-58 C8,-50 6,-36 2,-20 C6,-32 14,-40 22,-36 C22,-26 8,-26 2,-12Z', '#4f9a5c') + P('M-11,-15 H11 L8,0 H-8Z', '#c9673c') + R(-12.500, -17, 25, 5, '#dc7d4c', 1.5) + '</g>';
  const picture = (x, y, w, h, bg, art, f = '#8a5a34') => R(x, y, w, h, f, 2) + `<svg x="${x + 4}" y="${y + 4}" width="${w - 8}" height="${h - 8}" viewBox="0 0 40 40" preserveAspectRatio="xMidYMid slice"><rect x="-40" y="-40" width="120" height="120" fill="${bg}"/>${art}</svg>`;
  const nightView = (x, y, w, h, moon) => { // what you see out of a window: sky, far bank, water
    const id = 'hc' + (++gid), q = pal(), sk = dull(q.win), night = EV.ph === 'night', clear = EV.wx === 'clear' || EV.wx === 'cloud'; defs += `<clipPath id="${id}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3"/></clipPath>`; const b = y + h * 0.7;
    let s = R(x, y, w, h, lin(sk[0], sk[1]), 3, 0) + N(Math.round(w / 9), () => C((x + rnd() * w).toFixed(1), (y + rnd() * h * 0.5).toFixed(1), 0.9, '#fff', 0, { opacity: q.stars && clear ? 0.8 * q.stars : 0 }));
    if (moon && EV.ph !== 'day') s += moonDisc((x + w * moon).toFixed(1), (y + h * 0.27).toFixed(1), 11, moonSeen().toFixed(2)) + glow(x + w * moon, y + h * 0.27, 40, '#fff2cf', 0.5 * moonShine());
    if (EV.ph === 'day' && clear) s += `<g opacity=".85">${E(x + w * 0.34, y + h * 0.3, w * 0.14, h * 0.07, '#fff', 0) + E(x + w * 0.42, y + h * 0.24, w * 0.09, h * 0.07, '#fff', 0)}</g>`;
    s += P(`M${x},${b} ${N(Math.ceil(w / 17), (i) => `v${i % 2 ? 7 : -7 - (i * 5) % 9} h9 v${i % 2 ? -7 : 7 + (i * 5) % 9} h8 `)} V${b + 4} H${x}Z`, dull(q.far, 0.7), 0) + N(Math.round(w / 15), () => R((x + rnd() * w).toFixed(1), (b - 7 + rnd() * 5).toFixed(1), 2.4, 2.8, '#ffd27a', 0, 0, { opacity: EV.ph === 'day' ? 0 : 1 }));
    s += R(x, b + 2, w, h * 0.3, dull(q.wet, 0.7), 0, 0) + N(Math.round(w / 12), () => { const a = x + rnd() * w, c = b + 5 + rnd() * h * 0.22; return L(`M${a.toFixed(1)},${c.toFixed(1)} h${(4 + rnd() * 10).toFixed(1)}`, night ? '#a9c4f5' : '#eef6ff', 1, { opacity: 0.5 }); });
    return `<g clip-path="url(#${id})">${s}${onGlass(x, y, w, h)}</g>`; };
  const win = (x, y, w, h, o = {}) => { const f = o.frame || '#f0e4cc'; let s = nightView(x, y, w, h, o.moon); s += R(x, y, w, h, 'none', 3, 7) + `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="3" fill="none" stroke="${f}" stroke-width="3.6"/>`; const nx = o.nx || 2, ny = o.ny || 2;
    for (let i = 1; i < nx; i++) s += LL(`M${x + w * i / nx},${y + 2} V${y + h - 2}`, f, 1.6); for (let i = 1; i < ny; i++) s += LL(`M${x + 2},${y + h * i / ny} H${x + w - 2}`, f, 1.6);
    s += R(x - 7, y + h, w + 14, 6, f, 2);
    if (o.curtain) s += P(`M${x - 9},${y - 6} H${x + 12} Q${x + 11},${y + h * 0.5} ${x - 1},${y + h * 0.72} Q${x + 4},${y + h} ${x - 1},${y + h + 5} H${x - 9}Z`, o.curtain) + P(`M${x + w + 9},${y - 6} H${x + w - 12} Q${x + w - 11},${y + h * 0.5} ${x + w + 1},${y + h * 0.72} Q${x + w - 4},${y + h} ${x + w + 1},${y + h + 5} H${x + w + 9}Z`, o.curtain) + LL(`M${x - 14},${y - 7} H${x + w + 14}`, '#a8763f', 2.4);
    return s; };

  /* ---------- a room: wall, skirting, floor. inner(w, h) draws upward from the floor at 0 ---------- */
  function room(id, x, floor, w, h, c, inner) {
    const cp = 'hc' + (++gid); defs += `<clipPath id="${cp}"><rect x="0" y="${-h}" width="${w}" height="${h + 1}"/></clipPath>`;
    let s = R(0, -h, w, h, lin(c.a, c.b), 0, 0);
    if (c.stripe) s += N(Math.ceil(w / 22), (i) => R(i * 22, -h, 11, h, c.stripe, 0, 0, { opacity: 0.35 }));
    if (c.brick) s += N(Math.ceil(h / 13), (r) => N(Math.ceil(w / 30) + 1, (i) => (rnd() > 0.55 ? R(i * 30 - (r % 2) * 15, -r * 13 - 13, 28, 11, c.brick, 1.5, 0, { opacity: (0.18 + rnd() * 0.3).toFixed(2) }) : '')));
    if (c.dots) s += N(Math.ceil(h / 22), (r) => N(Math.ceil(w / 22), (i) => P(`M${i * 22 + (r % 2) * 11 + 5},${-r * 22 - 14} l3,-4 l3,4 l-3,4z`, c.dots, 0, { opacity: 0.4 })));
    if (c.wood) s += N(Math.ceil(w / 24), (i) => L(`M${i * 24},${-h} V0`, INK, 1.4, { opacity: 0.35 }));
    if (c.tile) s += R(0, -62, w, 62, c.tile, 0, 0) + N(4, (r) => L(`M0,${-62 + r * 15.5} H${w}`, '#00000040', 1)) + N(Math.ceil(w / 20), (i) => L(`M${i * 20},-62 V0`, '#00000030', 1));
    if (c.panel) s += R(0, -50, w, 50, c.panel, 0, 0) + N(Math.ceil(w / 30), (i) => R(i * 30 + 4, -42, 22, 34, '#000', 2, 0, { opacity: 0.14 })) + LL(`M0,-51 H${w}`, c.rail || c.panel, 2.4);
    s += R(0, -5, w, 5, c.skirt || '#5a3a24', 0, 0);
    s += inner(w, h);
    s += R(0, -h, w, 26, fade('#05040c', 0.55, 0), 0, 0) + R(0, -h, 16, h, fade('#05040c', 0.4, 0, 1), 0, 0) + R(w - 16, -h, 16, h, fade('#05040c', 0, 0.4, 1), 0, 0);
    return `<g transform="translate(${x} ${floor})" data-part="${id}"><g clip-path="url(#${cp})">${s}</g></g>`;
  }

  /* ---------- the rooms ---------- */
  let WOOD, WOODD;
  const bench = (x, w, h) => R(x + 8, -h + 8, 10, h - 8, WOODD) + R(x + w - 18, -h + 8, 10, h - 8, WOODD) + L(`M${x + 14},-16 H${x + w - 14}`, INK, 7) + L(`M${x + 14},-16 H${x + w - 14}`, '#6d4326', 3.4) + R(x, -h, w, 10, WOOD, 2.5);

  const workshop = (d) => (w, h) => {
    let s = R(20, -132, 96, 58, '#3b2a22', 3) + N(3, (i) => L(`M20,${-118 + i * 15} H116`, '#00000050', 1));
    s += LL('M34,-122 V-92', '#d8dce6', 3) + C(34, -124, 6, '#d8dce6') + P('M31,-131 h6 v7 h-6z', '#3b2a22', 1) + LL('M56,-122 V-90', '#c98d50', 4) + R(47, -127, 19, 9, '#8f98ab', 2) + P('M78,-126 h20 v5 l-20,9z', '#d8dce6') + R(98, -128, 10, 12, '#d6593b', 3) + LL('M80,-98 q14,-9 27,0', '#e7b34d', 3);
    s += win(150, -128, 84, 56, { moon: 0, curtain: '#d6593b' });
    s += bench(14, 206, 50) + R(28, -80, 42, 28, '#1a2233', 3) + R(32, -76, 34, 20, '#0f3b33', 1, 0) + L('M36,-71 h14 M36,-66 h22 M36,-61 h10', '#5be08d', 2) + R(46, -53, 6, 4, '#1a2233', 0, 0) + glow(49, -66, 46, '#5be08d', 0.35);
    s += R(80, -60, 12, 11, '#f3eee2', 2) + L('M92,-57 q5,2 0,6', '#f3eee2', 2) + (d.letters ? G(108, -52, R(-13, -14, 26, 15, '#fbf3df', 1.500) + L('M-12,-13 L0,-4 L12,-13', '#b59f78', 1.4) + C(0, -5, 3, '#d63f35', 1)) : '');
    s += R(224, -30, 40, 30, WOODD, 2) + N(3, (i) => L(`M226,${-22 + i * 8} H262`, '#00000055', 1.4)) + LL('M252,-30 l10,-26', '#c98d50', 3);
    return s + lampHang(88, -h, 24, '#d6593b') + glow(200, -40, 70, '#ffb35c', 0.35); };

  const testing = (d) => (w, h) => {
    let s = R(20, -134, 40, 52, '#f6eed8', 2) + R(32, -138, 16, 7, '#8f98ab', 2) + N(4, (i) => C(29, -121 + i * 10, 3, i < 3 ? '#44c07a' : '#f0a93c', 1) + L(`M36,${-121 + i * 10} H54`, '#8c7f68', 2));
    s += C(96, -112, 23, '#22314f') + C(96, -112, 18, '#fbf4e2', 1.4) + N(7, (i) => { const a = Math.PI * (0.8 + i * 0.233); return L(`M${(96 + Math.cos(a) * 13).toFixed(1)},${(-112 + Math.sin(a) * 13).toFixed(1)} L${(96 + Math.cos(a) * 16).toFixed(1)},${(-112 + Math.sin(a) * 16).toFixed(1)}`, INK, 1.6); }) + LL('M96,-112 L105,-122', '#e0523f', 1.8);
    s += R(130, -132, 108, 17, '#1c2740', 8) + N(6, (i) => C(142 + i * 17, -123.5, 4.6, ['#48d183', '#48d183', '#48d183', '#ffb43a', '#3a4662', '#3a4662'][i], 1.2, 0));
    s += L('M150,-115 V-96 H186 V-80', INK, 6) + L('M150,-115 V-96 H186 V-80', '#5fa8d8', 2.6);
    s += bench(16, 228, 46) + R(146, -88, 66, 42, lin('#e2e8f2', '#97a5bd'), 5) + R(153, -81, 34, 21, '#0e2142', 3) + L('M157,-70 l6,0 l3,-7 l5,12 l4,-8 l8,0', '#61b7ff', 2) + C(199, -76, 4.6, '#ff6152', 1.5) + C(199, -63, 4.6, '#48d183', 1.5) + R(158, -55, 30, 4, '#33415f', 2, 0) + glow(170, -70, 60, '#61b7ff', 0.4);
    s += R(222, -58, 14, 12, '#ffd44d', 2) + LL('M20,-46 v-14 h12', '#8f98ab', 3);
    return s + lampHang(62, -h, 14, '#3f8fd0', '#bfe2ff'); };

  const parcels = () => (w, h) => {
    let s = R(14, -128, 84, 84, WOODD, 3) + N(3, (r) => N(3, (i) => R(18 + i * 26.5, -124 + r * 27, 23, 23, '#3a2417', 1.5, 1.2) + ((i + r) % 3 ? R(21 + i * 26.5, -114 + r * 27, 16, 13, ['#d9a566', '#c98d50', '#e6c08a'][(i + r) % 3], 1, 1.2) + L(`M${29 + i * 26.5},${-114 + r * 27} v13`, '#f7efd9', 1.6) : '')));
    s += bench(10, 96, 34) + R(22, -48, 26, 14, '#8f98ab', 2) + R(18, -53, 34, 5, '#c6cedd', 2) + C(35, -41, 4.5, '#fbf4e2', 1.2);
    // coat hooks, boots and a sack truck by the open side door
    s += win(112, -122, 44, 40, { moon: 0 }) + LL('M116,-66 H176', '#a8763f', 4) + LL('M126,-64 v5 M146,-64 v5 M166,-64 v5', '#c9a23a', 2) + P('M117,-60 q9,-6 18,0 l4,34 h-26z', '#4f9a5c') + P('M158,-60 q8,-5 16,0 l2,20 h-20z', '#e8b04a') + LL('M146,-59 q-7,14 0,20', '#d6593b', 4);
    s += LL('M190,-70 L176,-4 H156', '#8f98ab', 3.4) + C(176, -6, 7, '#2a2536') + C(176, -6, 2.500, '#8f98ab', 0);
    return s + lampHang(60, -h, 10, '#4f9a5c'); };

  const kitchen = () => (w, h) => {
    let s = win(28, -128, 62, 50, { curtain: '#e8b04a', nx: 2 });
    s += LL('M112,-104 H216', '#a8763f', 4) + N(5, (i) => R(118 + i * 13, -117, 9, 11, ['#d6593b', '#f3eee2', '#5fa8d8', '#e8b04a', '#f3eee2'][i], 2, 1.4)) + G(200, -106, P('M-8,0 q-2,-13 8,-13 q10,0 8,13z', '#d6593b') + L('M8,-9 q7,0 6,6', INK, 2)) + N(4, (i) => L(`M${122 + i * 13},-102 v5`, INK, 1.4) + P(`M${117 + i * 13},-97 h10 v7 q0,3 -5,3 q-5,0 -5,-3z`, ['#5fa8d8', '#e8b04a', '#d6593b', '#8fc79a'][i], 1.4));
    // stove with a kettle on
    s += R(166, -52, 50, 52, '#d95b45', 4) + R(172, -36, 38, 26, '#2a1a1c', 3) + E(191, -19, 13, 6, '#ffb03a', 0) + glow(191, -20, 46, '#ff9a3a', 0.7) + N(3, (i) => C(178 + i * 13, -44, 2.6, '#f7efd9', 1)) + R(163, -56, 56, 5, '#8c3527', 2) + P('M176,-56 q-2,-17 13,-17 q15,0 13,17z', '#aeb9cc') + LL('M181,-71 q8,-10 16,0', '#5b4636', 2.4) + P('M202,-66 l10,-7 l1,4 l-9,9z', '#aeb9cc', 1.6) + N(3, (i) => L(`M${212 + i * 2},${-78 - i * 9} q5,-4 0,-9`, '#fff', 2.4, { opacity: 0.5 - i * 0.12, class: 'steam' }));
    // table and sofa bench
    s += E(82, -1, 76, 6, '#a63f3a', 0, { opacity: 0.55 });
    s += R(16, -58, 92, 38, '#2f7f83', 12) + R(12, -32, 100, 22, '#3b989b', 9) + R(8, -46, 16, 38, '#2f7f83', 7) + R(100, -46, 16, 38, '#2f7f83', 7) + R(18, -10, 6, 10, WOODD) + R(98, -10, 6, 10, WOODD) + R(29, -52, 22, 20, '#e8b04a', 5, 2, { transform: 'rotate(-9 40 -42)' });
    s += E(140, -31, 24, 5.5, WOOD) + LL('M140,-26 V-4 M130,-2 H150', '#6d4326', 3.4) + P('M130,-33 v-9 h10 v9 q-5,2.500 -10,0z', '#f3eee2', 1.6) + E(150, -35, 8, 2.6, '#f3eee2', 1.4) + C(148, -38, 3, '#d99a4f', 1.2) + C(153, -38, 3, '#b8743a', 1.2);
    return s + lampHang(140, -h, 26, '#e8b04a') + pot(222, -56, 0.42); };

  const office = (d) => (w, h) => {
    // the biggest window in the house, looking straight out over the water
    let s = win(98, -138, 110, 82, { moon: 0.8, nx: 3, ny: 2, curtain: '#5a3f9c', frame: '#e9d7b4' });
    // his posters, two each side of the window
    s += [[10, -143, -1], [48, -140, 1], [222, -142, 0.5], [260, -140, -1]].map(([x, y, t], i) => `<g transform="rotate(${t} ${x + 16} ${y + 23})">${R(x, y, 33, 48, '#1c1a26', 1.5)}${g.Posters.svg(i, x + 2.500, y + 2.500, 28, 43)}</g>`).join('');
    // shelf: console, little speaker, a win cup
    s += G(0, 10, LL('M238,-84 H290', '#a8763f', 4) + R(242, -95, 25, 8, '#20202c', 2) + L('M245,-91 h9', '#61d5ff', 1.8) + P('M277,-86 v-4 q-6,-2 -6,-9 h12 q0,7 -6,9', '#ffd44d', 1.6));
    // desk: two screens, keyboard, headphones on a stand, controller
    s += E(150, -1, 120, 6, '#3f2f73', 0, { opacity: 0.7 }) + bench(76, 178, 46);
    s += R(124, -86, 56, 33, '#14131d', 3) + R(128, -82, 48, 25, lin('#2b1a5a', '#0c5d78'), 1, 0) + P('M128,-57 l12,-13 l9,7 l11,-12 l16,18z', '#ff7ab0', 0, { opacity: 0.85 }) + C(166, -75, 4, '#ffe58f', 0) + R(148, -53, 8, 7, '#14131d', 0);
    s += `<g transform="translate(184 -84)">${P('M0,0 L30,4 V29 L0,31Z', '#14131d') + P('M3,4 L27,7 V26 L3,27Z', '#10263f', 0) + L('M6,11 l14,1.500 M6,16 l9,0.700 M6,21 l16,-0.500', '#61d5ff', 1.8)}</g>` + R(192, -53, 7, 7, '#14131d', 0);
    s += R(128, -50, 40, 4.500, '#e9e4f2', 1.500, 1.3) + LL('M106,-46 V-74', '#8f98ab', 2.4) + LL('M94,-64 V-72 Q94,-83 106,-83 Q118,-83 118,-72 V-64', '#e04f6e', 3) + R(90, -70, 8, 15, '#2a2536', 3.500) + R(114, -70, 8, 15, '#2a2536', 3.500);
    s += G(222, -46, P('M-12,-2 q0,-10 8,-9 h8 q8,-1 8,9 q-1,5 -5,1 l-3,-3 h-8 l-3,3 q-4,4 -5,-1z', '#f3eee2', 1.6) + C(5, -7, 1.6, '#e04f6e', 0) + L('M-7,-6 h4 M-5,-8 v4', INK, 1.3));
    s += glow(152, -66, 74, '#b06bff', 0.6) + glow(200, -66, 40, '#61d5ff', 0.35) + L('M84,-35 H246', '#c07bff', 2.4) + glow(165, -28, 100, '#b06bff', 0.35, 26);
    // his chair, turned to the room
    s += G(-92, 0, LL('M150,-22 V-5 M136,-2 L150,-8 L164,-2', '#4a4658', 3) + R(131, -27, 38, 9, '#e04f6e', 4) + P('M134,-28 Q130,-62 140,-66 H160 Q170,-62 166,-28Z', '#2a2536') + P('M141,-31 Q138,-58 145,-61 H155 Q162,-58 159,-31Z', '#e04f6e', 1.2) + R(141, -73, 18, 9, '#2a2536', 4));
    // the in-tray by the stairs: anything that needs a yes lands here
    s += R(258, -30, 38, 30, WOODD, 2) + L('M262,-20 h30 M262,-10 h30', '#00000060', 1.4);
    return s + lampHang(150, -h, 6, '#5a3f9c') + glow(60, -100, 60, '#ffb35c', 0.3); };

  const library = () => (w, h) => {
    const pal = ['#d6593b', '#e8b04a', '#5fa8d8', '#8fc79a', '#b58ae0', '#f3eee2'];
    let s = R(10, -146, 66, 146, WOODD, 3) + N(5, (i) => R(15, -141 + i * 28, 56, 24, '#2b1a12', 1, 1) + books(17, -117 + i * 28, 7, 21, pal.slice(i % 3).concat(pal)));
    s += win(98, -126, 46, 52, { curtain: '#8d4fb8', moon: 0 }) + R(158, -132, 42, 46, '#c79255', 2) + R(163, -127, 15, 17, '#fbf3df', 0.5, 1, { transform: 'rotate(-5 170 -119)' }) + R(181, -122, 14, 16, '#ffd9ea', 0.5, 1, { transform: 'rotate(5 188 -114)' }) + R(166, -106, 16, 14, '#d8ecff', 0.5, 1) + L('M171,-125 L188,-120 L174,-104', '#d63f35', 1.4);
    s += bench(110, 92, 40) + R(172, -66, 5, 26, '#c9a23a') + P('M160,-64 q0,-14 14,-14 q14,0 14,14z', '#4f9a5c') + glow(174, -52, 62, '#ffd890', 0.8) + R(122, -45, 24, 5, '#fbf3df', 1, 1.2) + P('M192,-40 v-9 h7 v9z', '#33415f', 1.4) + LL('M196,-49 l4,-13', '#f3eee2', 1.6) + E(92, -1, 70, 5, '#6c3d94', 0, { opacity: 0.6 });
    return s; };

  const clock = (hm) => (w, h) => {
    let s = `<g opacity=".85">${gear(46, -112, 25, 11, '#c08a2e')}${gear(83, -132, 15, 8, '#8f98ab')}${gear(172, -122, 20, 9, '#a8652a')}</g>`;
    s += LL(`M108,${-h} V-86`, '#c9a23a', 2.4) + ``;
    s += R(14, -66, 40, 66, WOODD, 3) + N(4, (i) => R(18, -61 + i * 15, 32, 12, '#a86d3c', 1.500, 1.2) + C(34, -55 + i * 15, 1.8, '#ffd44d', 0));
    s += R(152, -88, 48, 46, '#fbf3df', 2) + R(152, -88, 48, 10, '#d6593b', 2) + N(3, (r) => N(5, (i) => R(156 + i * 8.4, -74 + r * 10, 6, 6, (i + r) % 4 ? '#d9ceb4' : '#48d183', 1, 0)));
    s += bench(142, 60, 34) + R(150, -46, 14, 12, '#d6593b', 6) + C(157, -40, 4, '#fbf4e2', 1.2) + E(100, -1, 60, 5, '#8a5a1e', 0, { opacity: 0.6 });
    return s + glow(110, -80, 105, '#ffc266', 0.7, 80); };
  function gear(x, y, r, n, c) { let d = ''; for (let i = 0; i < n * 2; i++) { const a = i / n * Math.PI, q = i % 2 ? r : r * 0.8, b = a + Math.PI / n * 0.85; d += `${i ? 'L' : 'M'}${(x + Math.cos(a) * q).toFixed(1)},${(y + Math.sin(a) * q).toFixed(1)} L${(x + Math.cos(b) * q).toFixed(1)},${(y + Math.sin(b) * q).toFixed(1)} `; } return P(d + 'Z', c) + C(x, y, r * 0.32, '#2b1a12', 1.6); }

  const lookout = (d) => (w, h) => {
    // rafters
    let s = N(5, (i) => LL(`M${40 + i * 105},${-h} V${-h + 14}`, '#6d4326', 8)) + LL(`M0,${-h + 14} H${w}`, '#7d4d2c', 7);
    // old drafts, gathering dust
    s += LL('M16,-60 H112', '#a8763f', 4) + N(Math.min(5, d.dusty || 0), (i) => crate([34, 65, 96, 40, 74][i], i < 3 ? -62 : 0, ['#8c93a6', '#9a8f86', '#7f8a94', '#8c8577', '#87909c'][i])) + (d.dusty ? L('M20,-88 Q30,-80 44,-90 M78,-88 Q92,-78 108,-90', '#ffffff', 1.2, { opacity: 0.4 }) : '');
    // round window and telescope
    s += C(172, -92, 32, '#e9d7b4') + C(172, -92, 26, lin(...dull(pal().win))) + N(8, () => C((154 + rnd() * 36).toFixed(1), (-108 + rnd() * 26).toFixed(1), 1.1, '#fff', 0)) + LL('M172,-118 V-66 M146,-92 H198', '#e9d7b4', 1.8);
    s += LL('M206,-46 L192,0 M206,-46 L222,0 M206,-46 V-4', '#6d4326', 3) + `<g transform="rotate(-24 206 -50)">${R(168, -58, 58, 15, '#c9a23a', 3) + R(160, -61, 14, 21, '#e8c55c', 3) + R(226, -55, 14, 9, '#8f6a22', 2)}</g>`;
    // the estate map: one lamp for each part of the estate
    s += R(252, -128, 200, 96, '#6d4326', 4) + R(258, -122, 188, 84, lin('#f4e6c3', '#dcc592'), 2, 1.2) + P('M258,-66 Q300,-84 340,-68 T446,-78 V-38 H258Z', '#9cc4d4', 0) + L('M300,-96 L352,-104 L404,-94 L386,-62 L318,-64 L300,-96 M352,-104 L318,-64 M404,-94 L318,-64', '#8d6f45', 1.8, { 'stroke-dasharray': '4 4' });
    s += [[300, -96, 'sites'], [352, -104, 'services'], [404, -94, 'your PC'], [386, -62, 'Forge'], [318, -64, 'backups']].map(([x, y, t], i) => { const st = d.estate[i] || 'unknown'; const c = { ok: '#35b36b', warn: '#f0a93c', bad: '#e0523f', unknown: '#8f98ab' }[st]; return C(x, y, 7, c) + C(x - 2, y - 2, 2, '#fff', 0, { opacity: 0.7 }) + T(x, y + 19, t, 11, '#3a2a18', 'middle', { stroke: 'none', 'font-weight': 600 }); }).join('');
    return s + glow(350, -110, 120, '#ffc266', 0.25, 60) + lampHang(130, -h + 14, 6, '#8d6f45') + R(352 - 26, -140, 52, 9, '#c9a23a', 4) + pot(238, 0, 0.6); };

  function stairs() { // the shaft runs through all three floors, so jobs have one way up and one way down
    let s = R(760, 390, 230, 500, lin('#a9744c', '#b98256'), 0, 0) + N(9, (i) => R(760 + i * 26, 390, 13, 500, '#c79468', 0, 0, { opacity: 0.4 }));
    s += picture(856, 580, 34, 40, '#22566b', '<path d="M-10,28 h60 v20 h-60z" fill="#58b7c9"/><path d="M8,28 h24 l-4,6 h-16z" fill="#d6593b"/><path d="M20,10 v17 h-10z" fill="#fbf3df"/>') + picture(792, 412, 40, 34, '#4f9a5c', '<circle cx="20" cy="18" r="10" fill="#ffd44d"/><path d="M-10,30 q30,-14 60,0 v20 h-60z" fill="#2f6a40"/>');
    s += win(850, 750, 46, 50, { moon: 0 }) + glow(806, 770, 80, '#ffc266', 0.5) + glow(880, 600, 80, '#ffc266', 0.45) + glow(850, 460, 90, '#ffc266', 0.45);
    s += [[776, 640], [776, 812], [906, 468]].map(([x, y]) => P(`M${x - 8},${y} h16 l-3,-15 h-10z`, '#ffe1a0', 1.8) + LL(`M${x},${y} v7`, '#c9a23a', 2.4) + glow(x, y - 6, 62, '#ffc266', 0.7)).join('') + G(782, 890, LL('M0,0 V-20', '#7d4d2c', 3)) + pot(780, 890, 0.9) + pot(903, 550, 0.8);
    // lift shaft
    s += R(930, 394, 54, 496, '#221a26', 2) + L('M944,410 V890 M970,410 V890', '#4b4153', 2) + C(957, 408, 10, '#8f98ab') + C(957, 408, 3, INK, 0);
    return s; }
  function flight(top) { // climbs from the lift side up to the left, 170 high
    let s = '', n = 11, x0 = 918, dx = 134 / n, dy = 170 / n, y0 = top + 170, d = `M${x0},${y0}`;
    for (let i = 0; i < n; i++) { d += ` v${-dy.toFixed(2)} h${-dx.toFixed(2)}`; } s += P(`${d} l0,13 L${x0 - 14},${y0} Z`, WOODD, 2.2);
    for (let i = 0; i < n; i++) s += R((x0 - dx * (i + 1) - 2).toFixed(1), (y0 - dy * (i + 1)).toFixed(1), (dx + 4).toFixed(1), 4, '#c98d50', 1, 1.2);
    return s; }
  function rail(top) { const y0 = top + 170; let s = ''; for (let i = 0; i <= 5; i++) { const x = 914 - i * 25.600, y = y0 - 10 - i * 32.5; s += LL(`M${x},${y} v-36`, '#d9a566', 2); } return s + LL(`M916,${y0 - 47} L786,${top - 48 + 36 - 36}`, '#d9a566', 4) + C(916, y0 - 49, 5, '#ffd44d'); }

  /* ---------- outside ---------- */
  function sky() { // stars only. The moon and the clouds are their own layers
    const q = pal(), sk = dull(q.sky), k = q.stars * (EV.wx === 'clear' ? 1 : EV.wx === 'cloud' ? 0.5 : EV.wx === 'snow' ? 0.15 : 0), low = EV.wx === 'clear' ? 1 : EV.wx === 'cloud' ? 0.35 : 0;
    let s = R(-500, -400, 2900, 1600, lin(sk[0], sk[1]), 0, 0) + (k ? N(190, () => C((-480 + rnd() * 2840).toFixed(0), (-200 + rnd() * 840).toFixed(0), (0.7 + rnd() * 1.3).toFixed(1), '#e6ecff', 0, { opacity: ((0.35 + rnd() * 0.6) * k).toFixed(2) })) : '');
    if (low && EV.ph !== 'night') { const [x, y, c, a] = { day: [118, 268, '#ffe08a', 0.8], dawn: [176, 590, '#ffb27a', 1], dusk: [1330, 770, '#ff8a50', 1] }[EV.ph]; GK = 1; s += glow(x, y, EV.ph === 'day' ? 190 : 420, c, a * low, EV.ph === 'day' ? 190 : 260) + C(x, y, 40, EV.ph === 'day' ? '#fff0b0' : '#ffd9a0', 0, { opacity: low }); }
    return s; }
  function bank() {
    const q = pal(), k = 0.8;
    let s = P('M-560,820 Q-300,760 -60,840 Q160,740 380,790 T820,770 T1240,800 T1560,760 T2000,800 T2460,790 V940 H-560Z', dull(q.bank[0], k), 0) + P('M-560,860 Q-300,820 -60,880 Q240,826 520,850 T1100,840 T1500,850 T2000,832 T2460,846 V940 H-560Z', dull(q.bank[1], k), 0), x = 1196; const lit = EV.ph === 'day' ? 0.25 : 0.9;
    while (x < 2400) { const w = 24 + rnd() * 26, h = 26 + rnd() * 50, y = 905 - h; s += rnd() > 0.45 ? P(`M${x.toFixed(0)},${y.toFixed(0)} l${(w / 2).toFixed(1)},-14 l${(w / 2).toFixed(1)},14 v${h.toFixed(0)} h${-w.toFixed(1)}z`, dull(q.town, k), 0) : R(x.toFixed(0), y.toFixed(0), w.toFixed(1), h.toFixed(1), dull(q.town, k), 0, 0); for (let i = 0; i < 4; i++) if (rnd() > 0.35) s += R((x + 4 + rnd() * (w - 11)).toFixed(1), (y + 5 + rnd() * (h - 18)).toFixed(1), 4, 5, rnd() > 0.3 ? '#ffcf73' : '#ff9d5c', 0, 0, { opacity: lit }); x += w + rnd() * 9; }
    return s; }
  function water() { const w = dull(pal().water, 0.8); return R(-500, 900, 2900, 500, lin(w[0], w[1]), 0, 0) + glow(700, 960, 520, '#ffb35c', 0.35, 70); }

  function quay() {
    let s = R(-500, 900, 1736, 66, lin(...pal().stone), 0) + N(5, (r) => N(44, (i) => (rnd() > 0.35 ? R(i * 29 - (r % 2) * 14 - 10, 903 + r * 12.500, 27, 10.500, '#a3a5bb', 3, 0, { opacity: (0.08 + rnd() * 0.22).toFixed(2) }) : '')));
    s += R(-500, 890, 1742, 13, lin(blend(pal().stone[0], '#ffffff', 0.35), pal().stone[0]), 2) + N(30, (i) => L(`M${i * 42 + 10},892 v9`, '#5b5b73', 1.4));
    s += N(4, (i) => C([70, 420, 800, 1150][i], 940, 9, '#2c2c3e', 2) + C([70, 420, 800, 1150][i], 940, 4.500, '#6a6c84', 0)) + P('M-500,966 H1242 v10 q-40,8 -90,0 t-190,2 t-240,-2 t-260,3 t-230,-3 t-742,0z', '#2f5a4a', 0, { opacity: 0.7 });
    return s; }

  function shellBack() { // roof and tower, behind the rooms
    const roof = lin('#a8503f', '#6f2f35'), slate = lin('#5a5f94', '#383a68');
    let s = R(300, 262, 44, 110, lin('#a8604a', '#7a3f38'), 2) + N(6, (r) => L(`M302,${278 + r * 14} H342`, '#00000040', 1.2)) + R(294, 254, 56, 12, '#8c4a3e', 2) + N(3, (i) => R(300 + i * 16, 240, 11, 15, '#c9673c', 1.500, 1.8));
    // mansard roof
    s += P('M198,556 L262,392 Q268,380 280,374 L330,352 H930 L1006,374 V556Z', roof, 3);
    for (let r = 0; r < 12; r++) { const y = 372 + r * 16, k = Math.max(0, (y - 380) / 170), x = 266 - k * 62; s += L(`M${x.toFixed(0)},${y} ${N(Math.ceil((1000 - x) / 20), () => 'q10,11 20,0 ')}`, '#00000038', 1.500); }
    s += LL('M322,350 H938', '#d98a5c', 5) + P('M560,392 V336 L624,282 L688,336 V392Z', lin('#e9d7b4', '#c4a97c'), 2.600) + P('M546,346 L624,274 L702,346 L690,350 L624,292 L558,350Z', '#a8503f', 2.600) + C(624, 340, 19, '#6d4326') + C(624, 340, 14, '#ffd98a', 1.6) + LL('M624,327 V353 M611,340 H637', '#6d4326', 1.4) + glow(624, 340, 60, '#ffc266', 0.7);
    // tower: base wall and roof
    s += R(978, 372, 234, 190, lin('#c9b48f', '#a8906c'), 0, 3);
    s += P('M966,376 Q1050,330 1084,238 Q1088,228 1096,228 Q1104,228 1108,238 Q1142,330 1226,376Z', slate, 3);
    for (let r = 0; r < 6; r++) { const y = 354 - r * 20, k = (376 - y) / 150, w = 128 * Math.pow(1 - k, 1.35) + 4; s += L(`M${(1096 - w).toFixed(0)},${y} ${N(Math.max(1, Math.round(w * 2 / 16)), () => `q${(w / Math.max(1, Math.round(w * 2 / 16))).toFixed(1)},9 ${(2 * w / Math.max(1, Math.round(w * 2 / 16))).toFixed(1)},0 `)}`, '#00000040', 1.500); }
    s += R(960, 372, 272, 12, '#e9d7b4', 4, 2.4);
    return s; }
  function towerClock(health) {
    const c = { ok: '#5fe09a', warn: '#ffb43a', bad: '#ff5f4f', unknown: '#a9b1c4' }[health];
    let s = C(1096, 318, 38, '#6d4326', 3) + C(1096, 318, 32, '#fff3d2') + glow(1096, 318, 96, '#ffdf9a', 0.6) + N(12, (i) => { const a = i * Math.PI / 6; return L(`M${(1096 + Math.cos(a) * 27).toFixed(1)},${(318 + Math.sin(a) * 27).toFixed(1)} L${(1096 + Math.cos(a) * 30.5).toFixed(1)},${(318 + Math.sin(a) * 30.5).toFixed(1)}`, INK, i % 3 ? 1.6 : 3); });
    // the house's own health: the lantern at the very top
    s += '<g transform="translate(0 88)">' + LL('M1096,142 V128', '#c9a23a', 3) + R(1084, 98, 24, 30, '#2a2030', 4) + R(1088, 102, 16, 22, c, 2, 0) + P('M1080,99 L1096,84 L1112,99Z', '#c9a23a') + glow(1096, 113, 80, c, 0.85) + '</g>';
    return s; }
  function frame() { // floors, walls, doorways: drawn over the room edges
    const beam = lin('#8f5b35', '#5f3a22'), wall = lin('#e4cfa4', '#bfa477');
    let s = '';
    const slab = (x, y, w) => R(x, y, w, 10, beam, 0, 2.2) + L(`M${x + 2},${y + 2.500} H${x + w - 2}`, '#e2a871', 1.600, { opacity: 0.8 });
    s += slab(226, 720, 978) + slab(270, 550, 934) + slab(226, 890, 978);
    s += R(214, 552, 16, 340, wall, 0, 2.6) + R(1200, 384, 16, 420 - 36 - 20, wall, 0, 2.600) + R(1200, 742, 16, 24, wall, 0, 2.600) + LL('M1203,768 V888', '#a8763f', 3);
    // doorways: solid above, open below
    const door = (x, floor, h) => R(x - 5, floor - h, 10, h - 116, wall, 0, 2) + LL(`M${x},${floor - 116} V${floor - 2}`, '#a8763f', 2.600) + R(x - 9, floor - 120, 18, 7, '#a8763f', 2, 2);
    s += door(500, 890, 160) + door(760, 890, 160) + door(990, 890, 160) + door(460, 720, 160) + door(760, 720, 160) + door(990, 720, 160) + door(760, 550, 158) + door(990, 550, 166);
    // gutters, brackets and flower boxes
    s += P('M196,548 H232 V562 H204 Q196,560 196,548Z', '#e9d7b4', 2.4) + LL('M208,562 V884', '#8f98ab', 4);
    return s; }
  function outside() { // the front garden, the team board, the goods door
    let s = '';
    s += P('M1196,768 H1262 L1272,786 H1196Z', '#d6593b', 2.4) + N(4, (i) => P(`M${1200 + i * 18},769 h9 l1.500,16 h-9z`, '#fbf3df', 0)) + P('M1196,786 q9,9 19,0 q9,9 19,0 q9,9 19,0 q9,9 19,0', '#d6593b', 2);
    s += L('M1212,700 Q1222,640 1212,580 T1214,460', '#2f6a40', 4) + N(26, (i) => { const y = 704 - i * 10, x = 1212 + Math.sin(i * 0.9) * 7 + (i % 2 ? 6 : -4); return E(x.toFixed(1), y, 7, 5, i % 3 ? '#4f9a5c' : '#3c7f4b', 1.4, { transform: `rotate(${i % 2 ? 35 : -35} ${x.toFixed(1)} ${y})` }); });
    // garden: tree with lights, letter box, bench
    s += pine(46, 890, 1.12);
    return s; }
  function pine(x, y, k) { const cols = ['#ff6a5a', '#ffd44d', '#6fd39a', '#7fc0ff']; let s = R(-7, -22, 14, 22, '#6d4326') + P('M0,-168 L-30,-116 H-18 L-44,-70 H-28 L-56,-20 H56 L28,-70 H44 L18,-116 H30Z', lin('#3f8f5a', '#1f5b3c'), 2.600); if (EV.xmas) { [[-12, -120], [10, -132], [-24, -84], [4, -96], [26, -82], [-38, -36], [-12, -52], [16, -46], [40, -32], [0, -28]].forEach(([a, b], i) => { s += C(a, b, 4, cols[i % 4], 1.2) + glow(a, b, 14, cols[i % 4], 0.6); }); s += P('M0,-184 l4.500,10 l11,1 l-8,7.500 l2.500,11 l-10,-6 l-10,6 l2.500,-11 l-8,-7.500 l11,-1z', '#ffd44d', 1.8) + glow(0, -170, 34, '#ffd44d', 0.8); } return `<g transform="translate(${x} ${y}) scale(${k})">${s}</g>`; }
  function board(d) { // the still part. scene.js writes the numbers
    return LL('M112,890 V800 M200,890 V800', '#7d4d2c', 6) + P('M92,716 L156,692 L220,716Z', '#a8503f', 2.400) + R(98, 714, 116, 100, '#7d4d2c', 3, 2.400) + R(104, 720, 104, 88, '#fbf3df', 2, 1.4); }
  function boardText(d) {
    const row = (y, c, n, t) => C(114, y - 5, 5.500, c, 1.4) + T(126, y, t, 13.500, '#33271a', 'start', { 'font-weight': 600 }) + T(204, y, n, 17, '#33271a', 'end', { 'font-weight': 700 });
    return T(156, 737, d.title, 13, '#8a5a34', 'middle', { 'font-weight': 600 }) + row(758, '#f0a93c', d.working, 'Working') + row(778, '#e0523f', d.stuck, 'Stuck') + row(798, '#35b36b', d.waiting, 'For you'); }
  const BULBS = []; // where the Christmas bulbs hang, so weather.js can make them twinkle
  function lights() { // bulbs along the eaves, then out over the water. They hand over to the low lamps on the jetty
    const cols = ['#ff6a5a', '#ffd44d', '#6fd39a', '#7fc0ff']; let s = ''; BULBS.length = 0;
    const run = (pts, step) => { let k = 0; for (let i = 0; i < pts.length - 1; i++) { const [a, b] = pts[i], [c, e] = pts[i + 1], len = Math.hypot(c - a, e - b), sag = len * 0.09, n = Math.max(2, Math.round(len / step)); s += L(`M${a},${b} Q${(a + c) / 2},${(b + e) / 2 + sag * 2} ${c},${e}`, '#1b1626', 2); for (let j = 0; j < n; j++) { const t = j / n, x = (1 - t) * (1 - t) * a + 2 * t * (1 - t) * (a + c) / 2 + t * t * c, y = (1 - t) * (1 - t) * b + 2 * t * (1 - t) * ((b + e) / 2 + sag * 2) + t * t * e + 3.5; s += C(x.toFixed(1), y.toFixed(1), 3.8, cols[k % 4], 1) + glow(x.toFixed(1), y.toFixed(1), 13, cols[k % 4], 0.55); BULBS.push([x, y, cols[k % 4]]); k++; } } };
    run([[204, 552], [264, 392], [330, 354], [440, 352], [548, 348], [624, 278], [700, 348], [820, 352], [930, 352]], 25); run([[1216, 760], [1330, 745], [1424, 792]], 24);
    return s; }
  function jetty() {
    let s = N(5, (i) => R(1262 + i * 62, 898, 11, 70, WOODD) + E(1267.500 + i * 62, 968, 13, 3, '#9db9f2', 0, { opacity: 0.35 })) + R(1236, 890, 226, 10, WOOD, 1, 2.200) + N(14, (i) => L(`M${1248 + i * 16},891 v8`, '#5f3a22', 1.4));
    return s; }
  function boat() { // the crates stand behind this, on deck
    let s = '';
    s += R(1388, 896, 48, 34, '#d6593b', 3) + R(1394, 903, 14, 12, '#ffdf9a', 6, 1.6) + R(1415, 903, 14, 12, '#ffdf9a', 6, 1.600) + R(1383, 889, 58, 8, '#8c3527', 3) + R(1424, 872, 7, 18, '#2a2030', 1.500) + glow(1402, 912, 46, '#ffc266', 0.8);
    s += P('M1258,926 H1462 Q1458,962 1430,966 H1296 Q1268,962 1258,926Z', lin('#2f7f83', '#184a56'), 2.600) + R(1254, 922, 212, 8, '#f0a93c', 3);
    s += LL('M1272,922 V884', '#7d4d2c', 3) + R(1264, 868, 16, 18, '#ffdf9a', 3) + glow(1272, 877, 58, '#ffc266', 0.8) + L('M1262,926 Q1250,930 1240,898', '#d9a566', 2.4);
    return s; }

  /* Ramone's corner, from his own words: one low lamp, a worn chair, a seat for Atlas, the things he keeps, and the view.
     340 wide inside, floor at 0, drawn upward. The side facing the water is open */
  function view(x, y, w, h) { // the still water, which is what the room is for. Whatever the weather, it stays outside
    const id = 'hc' + (++gid), b = y + h * 0.5, m = x + w * 0.68, day = EV.ph === 'day', q = { night: [['#16245a', '#7a6fae'], '#2b3468', ['#5a62a6', '#1b2c66']], dawn: [['#5560a0', '#f7bb90'], '#6a5f90', ['#b59ab8', '#4c5a94']], day: [['#63b1ee', '#d9effc'], '#7fb096', ['#8cc6ea', '#3a7fb6']], dusk: [['#3a3a80', '#f39a68'], '#4a3b70', ['#a97a98', '#2b3468']] }[EV.ph], sk = dull(q[0]), wt = dull(q[2], 0.8); defs += `<clipPath id="${id}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="4"/></clipPath>`;
    let s = R(x, y, w, h * 0.52, lin(sk[0], sk[1]), 0, 0) + (day || MURK[EV.wx] > 0.5 ? '' : N(26, () => C((x + rnd() * w).toFixed(1), (y + rnd() * h * 0.34).toFixed(1), (0.5 + rnd() * 0.7).toFixed(1), '#fff', 0, { opacity: 0.85 * pal().stars })));
    s += glow(m, y + h * 0.24, 62, '#ffe9b8', 0.75 * moonShine() * (day ? 0.3 : 1)) + moonDisc(m, y + h * 0.24, 12, moonSeen().toFixed(2));
    if (EV.wx === 'cloud' || (day && EV.wx === 'clear')) s += E(x + w * 0.3, y + h * 0.2, 22, 5, '#fff', 0, { opacity: day ? 0.8 : 0.22 }) + E(x + w * 0.36, y + h * 0.15, 13, 5, '#fff', 0, { opacity: day ? 0.8 : 0.22 });
    s += P(`M${x},${b} V${b - 9} Q${x + w * 0.18},${b - 25} ${x + w * 0.4},${b - 9} T${x + w * 0.78},${b - 8} T${x + w},${b - 14} V${b + 1}Z`, dull(q[1], 0.7), 0) + N(9, () => R((x + 6 + rnd() * w * 0.9).toFixed(1), (b - 5 + rnd() * 2).toFixed(1), 2, 2.200, '#ffcf73', 0, 0, { opacity: day ? 0 : 1 }));
    s += R(x, b, w, h * 0.52, lin(wt[0], wt[1]), 0, 0) + glow(m, b + h * 0.22, 26, '#ffe9b8', 0.7 * moonShine(), h * 0.34);
    for (let i = 0; i < 11; i++) { const z = 7 + i * 2.300 + rnd() * 6; s += L(`M${(m - z / 2 + rnd() * 4 - 2).toFixed(1)},${(b + 3 + i * h * 0.043).toFixed(1)} h${z.toFixed(1)}`, '#fff0c4', 1.700, { opacity: ((0.95 - i * 0.045) * Math.max(0.25, moonShine()) * (day ? 0.5 : 1)).toFixed(2) }); }
    s += N(20, () => L(`M${(x + rnd() * w).toFixed(1)},${(b + 4 + rnd() * h * 0.44).toFixed(1)} h${(5 + rnd() * 14).toFixed(1)}`, day ? '#f1f9ff' : '#c4cff8', 1, { opacity: 0.4 }));
    return `<g clip-path="url(#${id})">${s}${onGlass(x, y, w, h)}</g>`; }
  function den(d) {
    const was = GK; GK = Math.max(GK, 0.85); // his lamp stays the warm heart of the room, day or night
    const h = 188, lampC = { ok: '#5fae95', alert: '#ff6b5a', unknown: '#8f98ab' }[d.alarm], wood = lin('#a56b40', '#734628'), oak = '#c98d50';
    let s = R(0, -h, 340, h, lin('#5a3b31', '#7d5140'), 0, 0) + N(9, (i) => L(`M0,${-20 - i * 21} H340`, INK, 1.300, { opacity: 0.26 }));
    // the view
    s += view(84, -143, 214, 100) + R(84, -143, 214, 100, 'none', 4, 8) + `<rect x="84" y="-143" width="214" height="100" rx="4" fill="none" stroke="${oak}" stroke-width="4.4"/>` + LL('M152,-140 V-46', oak, 1.800) + R(76, -44, 230, 7, oak, 2);
    // the broken things, kept: dusted, spaced out, each in its own place
    s += LL('M80,-153 H302', '#a8703f', 4) + LL('M98,-151 v5 M284,-151 v5', '#a8703f', 2.400);
    s += R(90, -177, 32, 22, '#8a5636', 4) + C(100, -166, 6.500, '#e2bf88', 1.300) + L('M97,-168 h6 M97,-165 h6', '#7d4d2c', 1) + C(115, -170, 2.300, '#c9a23a', 1) + L('M112,-177 l3,5 l-3,4 l3,5', INK, 1.200);
    s += C(145, -166, 10, '#c9a23a') + C(145, -166, 7, '#fbf4e2', 1.200) + L('M141,-171 l4,4 l-2,3 l4,3', '#8a7a5a', 1) + C(137.500, -176.500, 3, '#c9a23a', 1.300);
    s += P('M168,-155 v-13 q0,-8 9,-8 q9,0 9,8 v13z', '#6f9cb8') + C(173.500, -167, 2.200, '#ffe08a', 1) + L('M179,-169 l3.500,3.500 M182.500,-169 l-3.500,3.500', INK, 1.200);
    s += R(207, -176, 28, 21, '#6b6472', 4) + R(210.500, -172.500, 17, 14, '#22304a', 2, 1.200) + L('M216,-172 l3,5 l-4,3 l5,5', '#a9bfe0', 0.900) + C(231.500, -169, 1.300, '#e2bf88', 0) + C(231.500, -164, 1.300, '#e2bf88', 0);
    s += R(253, -160, 11, 5, '#5d5868', 1, 1.300) + P('M255,-160 C250,-165 250,-175 258.500,-175 C267,-175 267,-165 262,-160Z', '#9fb4d0', 1.500, { opacity: 0.9 }) + L('M256,-171 l3,3 l-2,3 l4,2', INK, 0.900);
    s += P('M276,-155 v-14 h13 v14z', '#c2613a', 1.600) + L('M289,-165 q5,1 1,6', '#c2613a', 2) + L('M279,-169 l2,5 l-2,4', INK, 1);
    // one small photo of everyone
    s += `<g transform="rotate(-2 45 -126)">${R(30, -137, 30, 21, '#efe2c4', 1, 1.500)}${R(32.500, -134.500, 25, 14, '#51648a', 0.5, 0)}${['#dd6b45', '#ffd44d', '#4f9a5c', '#2a2036', '#8d4fb8'].map((c, i) => R(34 + i * 4.500, -126 - (i % 2), 3.800, 5.500, c, 1.500, 0) + C(35.900 + i * 4.500, -127.500 - (i % 2), 1.600, '#d9a77f', 0)).join('')}</g>`;
    // the lamp, low in the corner
    s += E(168, -1, 142, 6.500, '#7a3b34', 0, { opacity: 0.8 }) + E(168, -1, 112, 4.300, '#c98d50', 0, { opacity: 0.25 });
    s += LL('M14,-26 L12,0 M42,-26 L44,0', '#6d4326', 3.600) + R(6, -31, 44, 7, wood, 2) + P('M22,-31 q-3,-11 6,-12 q9,1 6,12z', '#5f8a86') + R(26.500, -47, 3, 5, '#c9a23a', 0, 1) + P('M12,-46 L19,-70 H37 L44,-46Z', '#ffc873') + L('M16,-50 H40', '#fff0c4', 1.600, { opacity: 0.8 });
    // the House alarm, on the sill. It only speaks up when something is wrong
    s += (d.alarm === 'alert' ? glow(290, -52, 46, lampC, 0.9) : '') + R(283, -48, 14, 4, '#3b2a1c', 1, 1.300) + P('M284.500,-48 V-53 Q284.500,-60 290,-60 Q295.500,-60 295.500,-53 V-48Z', lampC, 1.500); // scene.js makes it pulse
    const seat = (x, a, b, c, k) => `<g transform="translate(${x} 0) scale(${k || 1})">${R(-29, -9, 6, 9, '#4a2e1e') + R(12, -9, 6, 9, '#4a2e1e') + P('M-36,-12 Q-44,-66 -30,-74 Q-16,-78 -13,-60 L-10,-12Z', a) + R(-32, -25, 54, 17, b, 6) + P('M-34,-8 V-34 Q-34,-42 -26,-42 H8 Q16,-42 16,-35 Q16,-29 8,-29 H-20 V-8Z', a)}${c || ''}</g>`;
    // his chair: old leather, worn pale where he rests, a blanket over the back
    s += seat(103, '#8a5236', '#a0643f', L('M-6,-39 H8 M-12,-21 H12', '#d09a68', 2.400, { opacity: 0.8 }) + C(-28, -20, 1.300, '#5f3520', 0) + C(-28, -13, 1.300, '#5f3520', 0) + P('M-39,-52 Q-42,-76 -28,-77 Q-14,-78 -13,-58 L-12,-46 L-18,-43 L-24,-47 L-31,-42Z', '#4f7f74') + L('M-37,-63 Q-26,-66 -14,-62 M-29,-76 L-27,-46 M-20,-76 L-18,-45', '#e8cf9a', 1.500), 1.22);
    // the seat beside him, kept for Atlas: headphones over the back, a mug already poured
    s += seat(218, '#6d4a8c', '#8761a8', R(-24, -42, 20, 18, '#e8b04a', 4, 1.800, { transform: 'rotate(-10 -14 -33)' }) + LL('M-39,-62 Q-40,-82 -27,-82 Q-14,-82 -14,-62', '#e04f6e', 3) + R(-44, -66, 9, 15, '#2a2536', 3.500) + R(-18, -66, 9, 15, '#2a2536', 3.500));
    s += R(149, -23, 26, 5, wood, 2) + LL('M162,-18 V-2 M155,-1 H169', '#6d4326', 2.800) + P('M157,-23 v-9 h10 v9z', '#e8b04a', 1.600) + L('M167,-30 q6,1.500 0,6', '#e8b04a', 1.900) + N(2, (i) => L(`M${160 + i * 4},${-36 - i * 2} q3,-3 0,-7`, '#fff', 1.500, { opacity: 0.45, class: 'steam' }));
    // amber from the corner, moonlight from the water, and the shadows he asked for in between
    s += glow(28, -56, 165, '#ff9f45', 0.95, 120) + glow(28, -58, 62, '#ffd58a', 0.9) + glow(80, -3, 120, '#ffb35c', 0.5, 16) + P('M306,-37 H176 L214,0 H340 V-37Z', fade('#ffe9b8', 0.16, 0.02), 0);
    s += R(0, -h, 340, 30, fade('#0a0812', 0.45, 0), 0, 0) + R(240, -h, 100, h, fade('#0b0d22', 0, 0.34, 1), 0, 0);
    GK = was; return s; }

  function hut(d) { // sound and looked after, set out over the water
    const roof = lin('#565d86', '#343957'), plank = lin('#a56b44', '#6f452e'), cp = 'hc' + (++gid); defs += `<clipPath id="${cp}"><rect x="1474" y="702" width="336" height="188"/></clipPath>`;
    let s = N(6, (i) => LL(`M${1485 + i * 64},898 V${972 + (i % 2) * 5}`, '#6d4730', 8) + E(1485 + i * 64, 974, 14, 3, '#9db9f2', 0, { opacity: 0.3 }));
    s += P('M1440,712 L1634,592 Q1642,587 1650,592 L1844,712 L1838,718 H1446Z', roof, 3);
    for (let r = 0; r < 6; r++) { const y = 612 + r * 17, a = 1642 - (y - 586) * 1.55, b = 1642 + (y - 586) * 1.55, k = Math.max(1, Math.round((b - a) / 22)), q = (b - a) / k; s += L(`M${a.toFixed(0)},${y} ${N(k, () => `q${(q / 2).toFixed(1)},9 ${q.toFixed(1)},0 `)}`, INK, 1.500, { opacity: 0.34 }); }
    s += `<g clip-path="url(#${cp})"><g transform="translate(1472 890)">${den(d)}</g></g>`;
    s += R(1460, 704, 14, 60, plank, 0, 2.400) + LL('M1467,764 V890', '#c98d50', 3) + LL('M1814,708 V890', '#a56b44', 6) + LL('M1811,736 L1786,710', '#a56b44', 4) + R(1454, 700, 376, 9, '#a56b44', 1.500, 2.400);
    s += R(1450, 890, 430, 10, lin('#a56b44', '#734628'), 1, 2.200) + N(26, (i) => L(`M${1462 + i * 16.500},891 v8`, '#4a2e1e', 1.400));
    s += glow(1530, 944, 130, '#ffa24a', 0.42, 44);
    s += LL('M1846,888 L1874,790', '#a8763f', 2.400) + L('M1874,790 Q1882,860 1879,948', '#cfd6ee', 1, { opacity: 0.7 }) + C(1879, 950, 3.500, '#d6593b', 1.200);
    return s; }
  function path() { // low lamps from the goods door, fading out before his step
    return [[1246, 1], [1312, 0.85], [1378, 0.6]].map(([x, k]) => LL(`M${x},890 V868`, '#6d4326', 3) + R(x - 5, 856, 10, 13, '#ffd894', 2.500, 1.600) + glow(x, 863, 40, '#ffb35c', 0.95 * k) + E(x, 893, 22, 3, '#ffd894', 0, { opacity: 0.34 * k })).join(''); }
  const rowboat = () => P('M1672,974 H1804 Q1796,1002 1774,1004 H1702 Q1680,1002 1672,974Z', lin('#5a4a52', '#352c38'), 2.600) + R(1668, 970, 140, 7, '#7a6468', 3) + L('M1702,985 L1652,962 M1762,985 L1824,966', INK, 6) + L('M1702,985 L1652,962 M1762,985 L1824,966', '#8d7468', 2.600) + L('M1678,972 Q1662,940 1668,902', '#a8936f', 1.800);

  /* snow that has settled: soft caps on everything that faces the sky */
  function settled() {
    const cap = (d, w = 9) => L(d, '#aebbd8', w + 2.5) + L(d, '#f7faff', w); let s = cap('M322,347 H548 M700,347 H936', 9) + cap('M546,344 L624,272 L702,344', 9) + cap('M200,548 L262,392 Q268,379 330,352', 8) + cap('M296,253 H348', 7) + cap('M970,373 Q1050,330 1083,246 M1222,373 Q1142,330 1109,246', 7) + cap('M1200,768 H1262', 6);
    s += cap('M1446,709 L1634,590 Q1642,585 1650,590 L1838,709', 9) + cap('M94,714 L156,690 L218,714', 6) + cap('M-500,889 H1238', 5) + cap('M1240,889 H1456 M1818,889 H1878', 4);
    s += [[46, 702, 0], [15, 759, 1], [77, 759, 1], [-2, 811, 1], [94, 811, 1], [-16, 866, 1], [108, 866, 1]].map(([x, y, k]) => E(x, y, k ? 13 : 7, 4.5, '#f7faff', 0)).join('');
    return s; }

  /* ---------- signs ---------- */
  let ruler = null; const wide = (t, k) => { ruler = ruler || document.createElement('canvas').getContext('2d'); ruler.font = `${k} 13.5px ui-rounded,"SF Pro Rounded",Nunito,"Segoe UI",system-ui,sans-serif`; return ruler.measureText(t).width; };
  function sign(cx, y, name, dot, text, o = {}) { // one line on the beam under the room, so the walls stay clear. k makes it bigger on small screens, up to the width of the room
    const u = (t) => t.replace(/&\w+;/g, '&'), a = wide(u(name), 600), b = text ? wide(u(text), 500) + 7 : 0, w = a + b + 31, k = Math.min(o.k || 1, Math.max(1, (o.max || 999) / w)), x = -w / 2;
    return `<g class="sign" transform="translate(${cx} ${y}) scale(${k.toFixed(3)})">${R(x, 0, w, 21, '#2b1b13', 5, 1.8) + R(x + 2, 2, w - 4, 17, 'none', 3.5, 0, { style: 'stroke:#c98d50;stroke-width:1' }) + C(x + 12, 10.5, 4.5, dot, 1.2, o.pulse ? { class: 'pulse' } : 0)}<text x="${x + 21}" y="15.2" font-size="13.5" fill="#ffd894" font-weight="600">${name}${text ? `<tspan dx="7" fill="#fff6e3" font-weight="500">${text}</tspan>` : ''}</text></g>`; }

  /* ---------- the parts, each a complete picture with its own gradients ---------- */
  function part(env, f) { EV = env; GK = Math.min(1.15, pal().glow * (EV.xmas ? 1.12 : 1)); defs = ''; glowOf = {}; seed = 11; WOOD = lin('#b67a45', '#87532c'); WOODD = lin('#7d4d2c', '#54321d'); const s = f(); return `<defs>${defs}</defs>${s}`; }
  const back = (env, d) => part(env, () => {
    let s = bank() + water() + shellBack();
    s += R(216, 552, 1000, 200, '#241812', 0, 0) + R(216, 740, 984, 160, '#241812', 0, 0) + R(284, 384, 700, 170, '#241812', 0, 0);
    s += stairs();
    s += room('workshop', 230, 890, 270, 160, { a: '#8c4a36', b: '#a85d3f', brick: '#e08a5c' }, workshop(d));
    s += room('testing', 500, 890, 260, 160, { a: '#2f5f80', b: '#3a7492', tile: '#cfe3ea' }, testing(d));
    s += room('parcels', 990, 890, 210, 160, { a: '#3f6a4a', b: '#4d7d55', wood: 1 }, parcels(d));
    s += room('kitchen', 230, 720, 230, 160, { a: '#d9b06a', b: '#e0bd7e', dots: '#b9803a', panel: '#8fb79a', rail: '#f3eee2' }, kitchen(d));
    s += room('office', 460, 720, 300, 160, { a: '#332a63', b: '#46387f', stripe: '#5a4a9c' }, office(d));
    s += room('library', 990, 720, 210, 160, { a: '#6a3860', b: '#7f466d', stripe: '#8c5280', panel: '#5a2f45' }, library(d));
    s += room('lookout', 284, 550, 476, 158, { a: '#6d4a33', b: '#86593a', wood: 1 }, lookout(d));
    s += room('clock', 990, 550, 210, 166, { a: '#7a4f28', b: '#986433', panel: '#6a4122', rail: '#c98d50' }, clock());
    s += frame() + flight(720) + flight(550) + towerClock(d.health) + quay() + jetty() + path() + hut(d) + outside() + board() + LL('M1424,890 V788', '#6d4326', 5);
    if (EV.xmas) s += lights(); else BULBS.length = 0;
    return s + rail(720) + rail(550) + (EV.wx === 'snow' || EV.xcap ? settled() : ''); });
  const moonShineFor = (env) => { EV = env; return moonShine(); };
  g.House = { back, sky: (env) => part(env, sky), moon: (env, r) => part(env, () => { GK = 1; return glow(0, 0, r * 4.2, '#ffeec2', (0.62 * moonShine() * (EV.ph === 'day' ? 0.35 : 1)).toFixed(2)) + moonDisc(0, 0, r, moonSeen().toFixed(2)); }),
    boat: (env) => part(env, boat), rowboat: (env) => part(env, rowboat), sign, boardText, crate, bulbs: BULBS, shine: moonShineFor, pal: (env) => { EV = env; return { lines: { night: '#9db9f2', dawn: '#ffe3d2', day: '#eaf6ff', dusk: '#ffc9ae' }[EV.ph], glow: pal().glow }; } };
})(window);
