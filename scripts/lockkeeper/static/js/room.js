/* Ramone's corner of the lock house. Same size and floor line as the other rooms (265 x 260, floor at 214).
 * RamoneRoom({ lit, label }) returns SVG markup: lit is 'ok', 'alert' or 'unknown' for the House alarm lamp. */
(function (g) {
  'use strict';
  var I = '#0b0a12', id = 0;
  function P(d, f, w, x) { return '<path d="' + d + '" fill="' + f + '"' + (w ? ' stroke="' + I + '" stroke-width="' + w + '" stroke-linejoin="round" stroke-linecap="round"' : '') + ' ' + (x || '') + '/>'; }
  function R(x, y, w, h, f, r, s, e) { return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="' + (r || 0) + '" fill="' + f + '"' + (s ? ' stroke="' + I + '" stroke-width="' + s + '"' : '') + ' ' + (e || '') + '/>'; }
  function C(x, y, r, f, s, e) { return '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + f + '"' + (s ? ' stroke="' + I + '" stroke-width="' + s + '"' : '') + ' ' + (e || '') + '/>'; }
  function L(d, c, w, e) { return '<path d="' + d + '" fill="none" stroke="' + c + '" stroke-width="' + w + '" stroke-linecap="round" stroke-linejoin="round" ' + (e || '') + '/>'; }
  function room(o) {
    o = o || {}; var u = 'rr' + (++id), s = '', lamp = o.lit === 'alert' ? '#ff6b5a' : o.lit === 'ok' ? '#7fe3c2' : '#6b6f78', k, right = o.right || 265;
    s += '<defs><radialGradient id="' + u + 'a"><stop offset="0" stop-color="#ffcf7a" stop-opacity=".62"/><stop offset="1" stop-color="#ffcf7a" stop-opacity="0"/></radialGradient>'
      + '<radialGradient id="' + u + 'l"><stop offset="0" stop-color="' + lamp + '" stop-opacity=".55"/><stop offset="1" stop-color="' + lamp + '" stop-opacity="0"/></radialGradient>'
      + '<linearGradient id="' + u + 'b" x1="0" y1="0" x2=".7" y2="1"><stop offset="0" stop-color="#ffcf7a" stop-opacity=".34"/><stop offset="1" stop-color="#ffcf7a" stop-opacity="0"/></linearGradient>'
      + '<linearGradient id="' + u + 'd" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#05060d" stop-opacity="0"/><stop offset="1" stop-color="#05060d" stop-opacity=".72"/></linearGradient>'
      + '<linearGradient id="' + u + 's" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f1833"/><stop offset="1" stop-color="#27304f"/></linearGradient><clipPath id="' + u + 'w"><rect x="30" y="58" width="62" height="58"/></clipPath></defs>';
    // the window: a streetlight on a rainy night
    s += '<g clip-path="url(#' + u + 'w)">' + R(30, 58, 62, 58, 'url(#' + u + 's)') + P('M30,116 V100 h12 v-8 h10 v12 h14 v-16 h12 v10 h14 V116Z', '#0c1226')
      + C(47, 76, 25, 'url(#' + u + 'a)') + L('M58,118 V72 Q58,66 50,67', '#070912', 3) + P('M42,68 h12 l2,5 h-16z', '#070912') + R(43, 73, 10, 3, '#fff0c0', 1);
    for (k = 0; k < 9; k++) s += L('M' + (34 + k * 7) + ',' + (56 + (k * 13) % 22) + ' l-3,11 m-2,12 l-3,11', '#a9c2ee', 0.9, 'opacity=".6" class="rain" style="animation-delay:-' + (k * 0.17).toFixed(2) + 's"');
    s += '</g>' + R(30, 58, 62, 58, 'none', 2, 2.6) + L('M61,58 V116 M30,86 H92', I, 2.2) + R(26, 115, 70, 6, '#4a3322', 2, 1.8);
    s += P('M32,121 L92,121 L142,214 L52,214Z', 'url(#' + u + 'b)');
    // the dark end of the room
    s += R(120, 6, right - 120, 208, 'url(#' + u + 'd)');
    // table with a crack, mended with a line of light; the House alarm stands on it
    s += R(38, 170, 7, 43, '#4b3220', 1, 1.8) + P('M106,170 h7 l3,43 h-7z', '#4b3220', 1.8) + L('M44,196 H108', I, 5) + L('M44,196 H108', '#5d3f28', 2.2) + R(30, 160, 94, 11, '#8a5c38', 3, 2) + R(32, 161.5, 90, 3, '#b27d4e', 1.5);
    s += L('M71,160.5 l4,3.4 l-3,2.6 l4,4.2', I, 2.6) + L('M71,160.5 l4,3.4 l-3,2.6 l4,4.2', '#ffe08a', 1);
    s += R(40, 150, 24, 5, '#7a3a2a', 1, 1.5) + R(43, 145, 22, 5, '#2f5f73', 1, 1.5) + R(41, 155, 26, 5, '#b48b4a', 1, 1.5);
    s += C(104, 138, 24, 'url(#' + u + 'l)', 0, o.lit === 'alert' ? 'class="pulse"' : '') + R(94, 154, 20, 6, '#3b2a1c', 1.5, 1.8) + P('M96,154 V146 Q96,134 104,134 Q112,134 112,146 V154Z', lamp, 1.8, o.lit === 'alert' ? 'class="pulse"' : '') + L('M100,148 Q100,139 104,138', '#ffffff', 1.4, 'opacity=".6"');
    if (o.label !== false) s += '<text x="77" y="184" font-size="' + (o.fs || 9.5) + '" fill="#e8e8e0" text-anchor="middle" font-family="IBM Plex Mono,monospace" font-weight="500" stroke="#080c16" stroke-width="3" paint-order="stroke" stroke-linejoin="round">House alarm</text>';
    // a bulb that blew years ago and was left hanging
    s += L('M186,6 V70', I, 3) + L('M186,6 V70', '#3b3848', 1.2) + R(182.5, 68, 7, 7, '#5d5868', 1, 1.5) + P('M182,75 C176,80 178,90 186,90 C194,90 196,80 190,75Z', '#2c3350', 1.6) + L('M184,77 l1,6 M188,77 l-0.5,4', '#7f8aa8', 0.8) + L('M181,86 l5,-3 l-1,-3 l6,-1', '#8fa3c4', 0.7);
    // the pile of broken things
    s += P('M196,214 L200,196 L228,190 L264,184 L' + right + ',214Z', '#15131d', 0);
    s += R(214, 164, 48, 42, '#5b5563', 5, 2) + R(219, 169, 32, 28, '#141a26', 4, 1.6) + L('M228,170 l5,9 l-5,5 l8,12 M233,179 l10,-4 M228,184 l-8,3', '#8fa3c4', 1) + C(256.5, 174, 1.9, '#2b2733') + C(256.5, 181, 1.9, '#2b2733');
    s += P('M224,164 L232,138 L250,140 L254,164Z', '#3f3a4a', 2) + C(240, 152, 7.5, '#1a1722', 1.6) + C(240, 152, 3, '#4e4859') + L('M233,146 l13,13', '#0b0a12', 1.4);
    s += L('M247,140 L254,116 L238,106', I, 5) + L('M247,140 L254,116 L238,106', '#8a7a5a', 2.4) + P('M242,98 L227,103 L231,117 L245,110Z', '#8c4a2a', 1.8);
    s += P('M196,206 l34,-8 l3,9 l-34,8z', '#6a6473', 1.8) + L('M202,207 l24,-5.5 M203,210.5 l24,-5.5', '#2b2733', 1.4, 'stroke-dasharray="2.4 1.8"');
    s += C(250, 206, 8.5, '#6e4a30', 1.8) + C(250, 206, 3, '#1a1722', 1.2) + L('M250,197.5 v5 M250,209 v5.5 M241.5,206 h5 M253,206 h5', '#3a2618', 1.4) + L('M212,213 q-10,-5 -14,1 t-14,-1', I, 3.4) + L('M212,213 q-10,-5 -14,1 t-14,-1', '#a5431d', 1.5);
    return '<g>' + s + '</g>';
  }
  /* his chair: one leg of its own, the rest held up by what was lying around. x is where he sits. */
  function chair(x) {
    var s = '', X = function (v) { return x + v; };
    s += P('M' + X(17) + ',192 L' + X(23) + ',192 L' + X(28) + ',142 Q' + X(28.5) + ',138 ' + X(25) + ',138 Q' + X(22) + ',138 ' + X(21) + ',142Z', '#6d4528', 2) + L('M' + X(20) + ',178 L' + X(24.5) + ',150', '#9a6a40', 1.4);
    s += P('M' + X(-7) + ',194 h6 l-2,20 h-5z', '#6d4528', 2);
    s += R(X(4), 207, 24, 7, '#2f5f73', 1, 1.8) + R(X(7), 201, 19, 6, '#7a3a2a', 1, 1.8) + R(X(5), 196, 22, 5.4, '#4d4759', 1, 1.8) + R(X(9), 203, 5, 2, '#e8c98a', 0);
    s += R(X(-9), 190, 34, 6.5, '#8a5c38', 2.5, 2) + R(X(-7), 191.2, 30, 1.8, '#b27d4e', 1);
    return s;
  }
  g.RamoneRoom = { room: room, chair: chair };
})(typeof window !== 'undefined' ? window : this);
