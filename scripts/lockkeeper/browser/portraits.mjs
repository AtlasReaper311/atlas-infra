// Draws the crew's Discord pictures from the same drawings the lock house uses, so the two always match.
//   node portraits.mjs <output folder> [--ramone <file>]
// Run it again after a character is redrawn, and give the files a new name if the picture changes: Discord keeps
// a copy of a picture by its address. --ramone also writes a matching portrait of Ramone to a file you name;
// it is not a crew voice, so it never goes in the avatars folder.
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const JS = join(dirname(fileURLToPath(import.meta.url)), "..", "static", "js");
const SIZE = 256;
// colour behind each one (the same colours as COLOURS in crew_voice.py), and the square of the drawing to show: middle x, middle y, width
const CREW = {
  quill: { bg: "#a87be0", at: [5, -64, 57] },
  sparks: { bg: "#4a86e0", at: [2, -60, 53] },
  bumper: { bg: "#5fcf86", at: [3, -82, 50] },
  tick: { bg: "#ffd37a", at: [4, -88, 50] },
};
const RAMONE = { bg: "#2a2320", at: [3, -86, 52] };

// House alarm is the house itself, not a person: the red lantern under its own little roof.
const ALARM = `<defs><radialGradient id="g"><stop offset="0" stop-color="#fff3c4" stop-opacity=".95"/><stop offset="1" stop-color="#fff3c4" stop-opacity="0"/></radialGradient></defs>
<rect width="100" height="100" fill="#f5a623"/><circle cx="50" cy="54" r="46" fill="url(#g)"/>
<g stroke="#0b0a12" stroke-linecap="round" stroke-linejoin="round">
<path d="M15,42 L7,38 M13,56 L4,56 M15,70 L7,74 M85,42 L93,38 M87,56 L96,56 M85,70 L93,74" stroke-width="4.5" fill="none"/>
<path d="M29,40 H71 L67,80 H33Z" fill="#e5484d" stroke-width="5"/><path d="M34,43 H44 L43,77 H37Z" fill="#ff8a80" stroke="none"/>
<path d="M50,50 C57,58 59,62 59,67 A9,9 0 0 1 41,67 C41,62 43,58 50,50Z" fill="#ffe9a8" stroke-width="3"/>
<path d="M50,12 L79,36 C80,39 78,41 75,41 H25 C22,41 20,39 21,36Z" fill="#c4513d" stroke-width="5"/><path d="M50,19 L31,35 H40Z" fill="#e27a5f" stroke="none"/>
<path d="M27,79 H73 L76,89 H24Z" fill="#4a3a30" stroke-width="5"/></g>`;

const out = process.argv[2];
const extra = process.argv.indexOf("--ramone") > 0 ? process.argv[process.argv.indexOf("--ramone") + 1] : null;
if (!out) { console.error("usage: node portraits.mjs <output folder> [--ramone <file>]"); process.exit(2); }
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: SIZE, height: SIZE } });
await page.setContent('<body style="margin:0"><div id="o"></div></body>');
// Tick's pocket clock shows the real time on the page. Here it always says ten past ten, so a rerun gives the same picture.
await page.evaluate(() => { Date = class extends Date { constructor() { super(2026, 0, 1, 10, 10, 35); } }; });
for (const f of ["crew.js", "ramone.js", "cast.js"]) await page.addScriptTag({ path: join(JS, f) });

async function save(svg, viewBox, path) {
  await page.evaluate(([s, v, n]) => { document.querySelector("#o").innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="${n}" height="${n}" viewBox="${v}" style="display:block">${s}</svg>`; }, [svg, viewBox, SIZE]);
  await page.screenshot({ path });
}
async function person(kind, { bg, at: [x, y, w] }, path) {
  const body = await page.evaluate((k) => Crew.snapshot(k, "idle", { time: 2.1 }).svg, kind);
  const [l, t] = [x - w / 2, y - w / 2];
  await save(`<rect x="${l}" y="${t}" width="${w}" height="${w}" fill="${bg}"/>${body}`, `${l} ${t} ${w} ${w}`, path);
}
for (const [kind, spec] of Object.entries(CREW)) await person(kind, spec, join(out, `${kind}-v2.png`));
await save(ALARM, "0 0 100 100", join(out, "house-alarm-v2.png"));
if (extra) await person("ramone", RAMONE, extra);
await browser.close();
