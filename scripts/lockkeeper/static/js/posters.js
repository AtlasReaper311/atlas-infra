/* Lockkeeper lock house: the four posters in Atlas's office. Classic script, defines Posters for house.js. */
/* Four posters for Atlas's office. Original designs: a mood each, with no names, logos, characters or likenesses.
 * Each is drawn in a 120 x 180 box and has to read at about 28 x 42 on the wall. */
(function (g) {
  'use strict';
  const S = (d, f, x = '') => `<path d="${d}" fill="${f}" ${x}/>`, C = (x, y, r, f, e = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" ${e}/>`;
  const L = (d, c, w, e = '') => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${e}/>`;
  const list = [
    { id: 'rider', name: 'Last light', art: (u) => `<defs><linearGradient id="${u}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7d1418"/><stop offset=".62" stop-color="#d93a1e"/><stop offset="1" stop-color="#f08a2c"/></linearGradient></defs><rect width="120" height="180" fill="url(#${u})"/>`
      + C(60, 88, 41, '#ffd98a') + S('M0,112 L10,110 L14,86 L36,86 L41,110 L56,116 H120 V180 H0Z', '#a3231a') + S('M120,104 L112,102 L108,74 L92,74 L88,104 L74,116 H120Z', '#a3231a') + S('M0,134 Q36,118 74,128 T120,124 V180 H0Z', '#1d0a0c')
      // horse and rider, walking left
      + S('M44,98 Q58,103 74,97 Q83,98 83,107 Q82,115 74,115 Q60,119 48,115 Q41,112 39,104 Q35,97 34,91 L27,97 Q22,99 21,95 L29,82 Q32,77 37,77 L38,72 L41,77 Q46,84 47,97Z', '#1d0a0c')
      + L('M46,112 L43,123 L45,135 M50,114 L55,123 L50,132', '#1d0a0c', 3.6) + L('M74,111 L80,122 L77,135 M70,112 L69,124 L64,134', '#1d0a0c', 3.8) + S('M81,99 Q91,101 90,122 Q86,112 80,107Z', '#1d0a0c')
      + S('M52,100 L51,82 Q52,73 59,72 Q67,73 68,83 L69,100Z', '#1d0a0c') + L('M58,98 L53,109 L55,119', '#1d0a0c', 5) + L('M54,80 L46,89', '#1d0a0c', 4) + L('M46,89 L30,93', '#1d0a0c', 1) + C(59, 67, 4.600, '#1d0a0c') + S('M45,64 Q59,68 73,64 Q68,61 65,61 L63.500,54 Q59,51.500 55,54 L53,61 Q50,61 45,64Z', '#1d0a0c')
      + L('M14,150 l0,-16 M14,143 h-6 v-6 M14,146 h6 v-7', '#1d0a0c', 4) },
    { id: 'signal', name: 'Cold signal', art: (u) => `<defs><linearGradient id="${u}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#05080d"/><stop offset="1" stop-color="#1b3340"/></linearGradient></defs><rect width="120" height="180" fill="url(#${u})"/>`
      + [54, 43, 32].map((r, i) => C(60, 78, r, 'none', `stroke="#6fa8b8" stroke-width="${1.2 + i * 0.6}" opacity="${0.25 + i * 0.16}"`)).join('')
      + S('M60,18 L82,74 L66,150 L60,162Z', '#8fb9c6') + S('M60,18 L38,70 L52,148 L60,162Z', '#dcecf0') + S('M38,70 L60,86 L82,74 L60,60Z', '#2c4a58') + S('M60,86 L82,74 L66,150 L60,162Z', '#4d7a8a')
      + S('M24,104 L34,122 L28,152 L18,132Z', '#34596a') + S('M96,98 L104,120 L95,146 L88,124Z', '#456f80') + S('M14,60 L20,72 L15,84 L9,72Z', '#2a4756') + S('M104,46 L110,58 L104,70 L98,58Z', '#2a4756')
      + L('M0,168 H34 L40,160 L46,174 L52,152 L58,176 L64,158 L70,172 L76,164 L82,168 H120', '#9fd4e2', 2) },
    { id: 'rooftop', name: 'Above the old city', art: (u) => `<defs><linearGradient id="${u}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1c5560"/><stop offset=".7" stop-color="#e2b46a"/><stop offset="1" stop-color="#f3d79a"/></linearGradient></defs><rect width="120" height="180" fill="url(#${u})"/>`
      + C(30, 40, 12, '#f7ecc8') + S('M0,122 H8 V104 Q18,86 28,104 V122 H40 V84 L46,66 L52,84 V122 H66 V108 Q80,84 94,108 V122 H100 V92 L105,80 L110,92 V122 H120 V180 H0Z', '#b87f4e') + S('M18,95 V82 M80,96 V82', 'none', 'stroke="#b87f4e" stroke-width="2.500"')
      + S('M0,140 H20 V128 H36 V142 H60 V132 H84 V144 H120 V180 H0Z', '#7c4a3a') + [12, 28, 50, 72, 92].map((x, i) => `<rect x="${x}" y="${150 + (i % 2) * 8}" width="5" height="8" rx="2.500" fill="#f5c869"/>`).join('')
      // the ledge, and someone in a hooded cloak crouched on it
      + S('M120,128 H64 V137 H72 V180 H120Z', '#16142a')
      + S('M68,130 L72,112 Q74,106 82,106 L80,98 Q79,92 84,86 L79,79 Q80,64 93,61 Q106,61 109,75 L110,86 Q120,94 120,110 V132 H90 L88,120 L80,121 L78,130Z', '#16142a') + S('M81,80 Q86,74 93,75 Q95,84 90,91 L84,88Z', '#05050c') + S('M108,88 Q120,96 120,112 V172 L112,150 L106,164 L100,120Z', '#2f6f73') + L('M84,86 Q92,96 108,88', '#2f6f73', 3) + L('M73,113 L82,108', '#d99a4e', 2)
      + L('M44,46 q4,-5 8,0 q4,-5 8,0 M62,58 q3,-4 6,0 q3,-4 6,0', '#1d3a42', 2) },
    { id: 'haze', name: 'Long summer', art: (u) => `<defs><linearGradient id="${u}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff7f6b"/><stop offset=".55" stop-color="#ffb65c"/><stop offset="1" stop-color="#ffe3a3"/></linearGradient></defs><rect width="120" height="180" fill="url(#${u})"/>`
      + C(66, 82, 50, '#ffd06e', 'opacity=".55"') + C(66, 82, 34, '#fff0bd') + S('M0,112 Q30,100 60,112 T120,108 V180 H0Z', '#ff9a76', 'opacity=".9"') + S('M0,130 Q34,116 66,130 T120,126 V180 H0Z', '#e8648a') + S('M0,150 Q30,138 62,150 T120,146 V180 H0Z', '#8c3f86')
      + L('M30,168 Q36,120 30,66', '#4f2a5c', 5) + ['M30,66 Q12,48 -4,62 Q14,58 30,66', 'M30,66 Q22,38 4,34 Q20,46 30,66', 'M30,66 Q36,38 56,36 Q38,46 30,66', 'M30,66 Q50,50 64,66 Q46,60 30,66', 'M30,66 Q12,66 4,86 Q16,72 30,66', 'M30,66 Q46,68 52,88 Q42,74 30,66'].map((d) => S(d + 'Z', '#4f2a5c', 'stroke="#4f2a5c" stroke-width="3" stroke-linejoin="round"')).join('')
      + L('M76,160 h30 M70,168 h44', '#ffd06e', 2.500, 'opacity=".8"') }];
  let n = 0;
  g.Posters = { list, svg: (i, x, y, w, h, extra = '') => `<svg ${x == null ? '' : `x="${x}" y="${y}" width="${w}" height="${h}"`} viewBox="0 0 120 180" preserveAspectRatio="xMidYMid slice" ${extra}>${list[i].art('po' + (++n))}</svg>` };
})(window);
