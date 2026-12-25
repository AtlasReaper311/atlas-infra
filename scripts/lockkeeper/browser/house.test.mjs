// Browser checks for the lock house page: phone, 720-high laptop, large screen, failed refresh, keyboard, TV mode.
// Hermetic: every /api/ call is answered by the test, so nothing reaches GitHub or the estate.
// Run with the house server already up: BASE_URL=http://127.0.0.1:8791 node --test house.test.mjs
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { readFileSync } from "node:fs";

const BASE = process.env.BASE_URL || "http://127.0.0.1:8791";
let browser;

before(async () => { browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}); });
after(async () => { await browser.close(); });

const model = () => ({
  generated_at: new Date().toISOString(), read_at: "12:00", weather: { kind: "calm", label: "calm" },
  boats: [], drawer: { state: "empty", read_at: "12:00", entries: [] }, events: [], deploys: [], incidents: [], models: [],
  crew: { available: false, reason: "not_configured" }, sources: { pull_requests: "github" },
  house: { state: "ok", label: "The house can see everything", repairs: [] },
});

async function open(viewport, { canal = "ok", extra = {}, home = null, reducedMotion = "no-preference", hash = "" } = {}) {
  const ctx = await browser.newContext({ viewport, reducedMotion });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const state = { canal };
  await page.route("**/api/**", (route) => {
    const url = route.request().url();
    if (url.includes("/api/canal")) {
      if (state.canal === "fail") return route.fulfill({ status: 500, body: "no" });
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...model(), ...extra }) });
    }
    if (home && url.includes("/api/home")) return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(home) });
    return route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });
  await page.goto(BASE + "/" + hash, { waitUntil: "networkidle" });
  await page.waitForSelector("#head");
  await page.waitForTimeout(800);
  return { page, ctx, errors, state };
}

const noSideScroll = (page) => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth);

test("phone: no sideways scroll, subtitle visible, every pill inside the screen", async () => {
  const { page, ctx, errors } = await open({ width: 390, height: 844 });
  assert.equal(await noSideScroll(page), true);
  assert.notEqual(await page.evaluate(() => getComputedStyle(document.querySelector("#sub")).display), "none");
  const cut = await page.evaluate(() => [...document.querySelectorAll("#pills .pill")].filter((b) => b.offsetParent !== null).filter((b) => { const r = b.getBoundingClientRect(); return r.left < 0 || r.right > innerWidth + 1; }).map((b) => b.textContent));
  assert.deepEqual(cut, []);
  const at = await page.evaluate(() => ["#stage", "#next", "#pills"].map((q) => document.querySelector(q).getBoundingClientRect().top));
  assert.ok(at[0] < 220, `the house starts at ${at[0]} px`);
  assert.ok(at[1] > at[0] && at[2] > at[1], "the card and the buttons follow the house");
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("laptop 720 high: headline, next card and first rooms are on screen without sideways scroll", async () => {
  const { page, ctx, errors } = await open({ width: 1280, height: 720 });
  assert.equal(await noSideScroll(page), true);
  const seen = await page.evaluate(() => ["#head", "#next", "#stage"].map((s) => { const r = document.querySelector(s).getBoundingClientRect(); return r.top < innerHeight && r.height > 0; }));
  assert.deepEqual(seen, [true, true, true]);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("large screen: text scales up", async () => {
  const { page, ctx } = await open({ width: 2560, height: 1440 });
  const sizes = await page.evaluate(() => ({ h1: parseFloat(getComputedStyle(document.querySelector("#head")).fontSize), pill: parseFloat(getComputedStyle(document.querySelector("#pills .pill")).fontSize) }));
  assert.ok(sizes.h1 >= 40, "headline " + sizes.h1);
  assert.ok(sizes.pill >= 16, "pill " + sizes.pill);
  assert.equal(await noSideScroll(page), true);
  await ctx.close();
});

test("failed refresh shows one replaceable line and clears on recovery", async () => {
  const { page, ctx, state } = await open({ width: 1280, height: 720 });
  assert.equal(await page.textContent("#stale"), "");
  state.canal = "fail";
  for (let i = 0; i < 3; i += 1) await page.evaluate(() => live());
  await page.waitForTimeout(300);
  const once = await page.textContent("#stale");
  assert.match(once, /could not refresh/);
  assert.equal((once.match(/could not refresh/g) || []).length, 1);
  assert.doesNotMatch(await page.textContent("#sub"), /could not refresh/);
  state.canal = "ok";
  await page.evaluate(() => live());
  await page.waitForTimeout(300);
  assert.equal(await page.textContent("#stale"), "");
  await ctx.close();
});

test("keyboard: Tab reaches a room, Enter opens its sheet, Escape closes it and returns focus", async () => {
  const { page, ctx, errors } = await open({ width: 1280, height: 720 });
  let landed = false;
  for (let i = 0; i < 60 && !landed; i += 1) {
    await page.keyboard.press("Tab");
    landed = await page.evaluate(() => !!document.activeElement && document.activeElement.matches("svg [tabindex]"));
  }
  assert.equal(landed, true, "focus never reached the house");
  const label = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
  assert.ok(label && label.length > 2);
  await page.keyboard.press("Enter");
  await page.waitForTimeout(200);
  assert.equal(await page.evaluate(() => document.querySelector("#sheet").classList.contains("open")), true);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(200);
  assert.equal(await page.evaluate(() => document.querySelector("#sheet").classList.contains("open")), false);
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute("aria-label")), label);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("TV mode: T turns it on, Escape turns it off, the camera is off under reduced motion", async () => {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.route("**/api/**", (r) => (r.request().url().includes("/api/canal") ? r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(model()) }) : r.fulfill({ status: 404, body: "{}" })));
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await page.waitForSelector("#head");
  await page.keyboard.press("t");
  await page.waitForTimeout(300);
  assert.equal(await page.evaluate(() => document.body.classList.contains("tv")), true);
  const vb = await page.getAttribute("#c", "viewBox");
  await page.waitForTimeout(1500);
  assert.equal(await page.getAttribute("#c", "viewBox"), vb);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  assert.equal(await page.evaluate(() => document.body.classList.contains("tv")), false);
  await ctx.close();
});

test("memories: a repeated failing check is remembered from /api/days, and two days say nothing", async () => {
  const example = readFileSync(new URL("../../../docs/lockkeeper/examples/days.json", import.meta.url), "utf8");
  const run = async (body) => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const page = await ctx.newPage();
    await page.route("**/api/**", (r) => {
      const u = r.request().url();
      if (u.includes("/api/canal")) return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(model()) });
      if (u.includes("/api/days")) return r.fulfill({ status: 200, contentType: "application/json", body });
      return r.fulfill({ status: 404, body: "{}" });
    });
    await page.goto(BASE + "/", { waitUntil: "networkidle" });
    await page.evaluate(() => sheetToday());
    await page.waitForTimeout(600);
    const text = await page.textContent("#sb");
    await ctx.close();
    return text;
  };
  assert.match(await run(example), /flaky e2e on atlas-notify has failed on 3 days in a row/);
  const two = JSON.parse(example);
  two.days = two.days.slice(0, 2);
  const t2 = await run(JSON.stringify(two));
  assert.doesNotMatch(t2, /in a row/);
  assert.match(t2, /I start remembering at 3/);
});

test("Ramone and the lamp follow the alarm when only the alarm changes, live and with reduced motion", async () => {
  for (const reducedMotion of ["no-preference", "reduce"]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, reducedMotion });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    let kind = "calm";
    await page.route("**/api/**", (r) => {
      if (!r.request().url().includes("/api/canal")) return r.fulfill({ status: 404, body: "{}" });
      const m = model();
      m.weather = { kind, label: kind };
      m.crew = { available: true, sessions: [], jobs: { known: true, running: [], failed: [] }, ramone: { running: true, state: "idle", gaming: false } };
      return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(m) });
    });
    await page.goto(BASE + "/", { waitUntil: "networkidle" });
    await page.waitForTimeout(2500);
    const look = () => page.evaluate(() => {
      const w = WK.find((x) => x.c.kind === "ramone");
      return { room: w.room, lamp: cornerLamp, rig: w.live ? w.live.state : null, drawing: w.inner.innerHTML.length, bad: /NaN|undefined/.test(svg.innerHTML), shift: Math.round(w.px) };
    });
    const quiet = await look();
    kind = "storm";
    await page.evaluate(() => live());
    await page.waitForTimeout(3200); // he walks across his room first
    const lit = await look();
    assert.deepEqual([quiet.room, quiet.lamp, lit.lamp], ["ramone", "ok", "alert"], reducedMotion);
    if (reducedMotion === "reduce") assert.deepEqual([quiet.rig, quiet.shift, lit.shift], [null, 1586, 1723]);
    else assert.deepEqual([quiet.rig, lit.rig], ["rest", "break"]);
    assert.equal(quiet.bad || lit.bad, false);
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

const reading = (over) => ({ condition: "rain", code: 63, is_day: false, temperature_c: 8.4, feels_like_c: 6, wind_kmh: 14, wind_gust_kmh: 22, humidity_pct: 90, rain_mm_last_hour: 2, sunrise: "08:46", sunset: "15:37", read_at: "23:05", age_min: 3, stale: false, state: "ok", ...over });

test("weather: a fresh reading is drawn and worded, a stale, unknown or missing one is a plain clear sky", async () => {
  for (const [body, kind, words] of [
    [reading({}), "rain", /Outside: rain, 8°C, read 3 min ago/],
    [reading({ condition: "snow", code: 73 }), "snow", /Outside: snow/],
    [reading({ stale: true }), "clear", null],
    [reading({ condition: "unknown", code: null }), "clear", null],
    [null, "clear", null],
  ]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.route("**/api/**", (r) => {
      const url = r.request().url();
      const j = url.includes("/api/weather") ? body : url.includes("/api/canal") ? model() : null;
      return r.fulfill(j ? { status: 200, contentType: "application/json", body: JSON.stringify(j) } : { status: 404, body: "{}" });
    });
    await page.goto(BASE + "/", { waitUntil: "networkidle" });
    await page.waitForTimeout(600);
    const got = await page.evaluate(() => ({ wx: ENV.wx, line: document.querySelector("#wx").textContent, drops: FX.drops.length }));
    assert.equal(got.wx, kind);
    assert.match(got.line, /^The moon is /);
    if (words) assert.match(got.line, words); else assert.doesNotMatch(got.line, /Outside/);
    assert.equal(got.drops > 0, kind !== "clear");
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

test("moon: known dates give the right phase, and a phone always has it on screen", async () => {
  const { page, ctx, errors } = await open({ width: 390, height: 844 });
  const at = await page.evaluate(() => ["2024-04-08T18:21:00Z", "2026-08-12T17:37:00Z", "2026-12-24T01:28:00Z"].map((d) => moonAt(Date.parse(d)).lit));
  assert.ok(at[0] < 0.01 && at[1] < 0.01 && at[2] > 0.99, JSON.stringify(at));
  for (let i = 0; i < 5; i++) {
    const seen = await page.evaluate(async (n) => {
      const st = document.querySelector("#stage");
      st.scrollTo({ left: (PARTS[n][1] - VIEW.x) * UNIT - st.clientWidth / 2, behavior: "instant" });
      await new Promise((r) => setTimeout(r, 250));
      const m = document.querySelector("#moon").getBoundingClientRect(), s = st.getBoundingClientRect(), x = m.left + m.width / 2;
      return x > s.left && x < s.right;
    }, i);
    assert.ok(seen, "part " + i);
  }
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("home: known things are drawn, unknown and stale things are neither drawn nor said", async () => {
  const home = (over) => ({ schema: 1, read_at: "21:05", age_min: 1, stale: false, at_home: null, gaming: null, lights: {}, music: null, ramone_mood: null, occasion: null, ...over });
  for (const [body, want] of [
    [home({ at_home: false, lights: { main: { on: false }, floor: { on: true, level: 40 } }, music: { playing: true, title: "A <b>song</b>", artist: "Someone" } }), { dark: 2, out: true, song: true, cake: false }],
    [home({ music: { playing: true, title: null, artist: null } }), { dark: 0, out: false, song: false, cake: false }],
    [home({ at_home: false, lights: { main: { on: false } }, stale: true, occasion: "birthday" }), { dark: 0, out: false, song: false, cake: true }],
    [null, { dark: 0, out: false, song: false, cake: false }],
  ]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.route("**/api/**", (r) => {
      const url = r.request().url();
      const j = url.includes("/api/home") ? body : url.includes("/api/canal") ? model() : null;
      return r.fulfill(j ? { status: 200, contentType: "application/json", body: JSON.stringify(j) } : { status: 404, body: "{}" });
    });
    await page.goto(BASE + "/", { waitUntil: "networkidle" });
    await page.waitForTimeout(600);
    const got = await page.evaluate(() => {
      const line = document.querySelector("#wx").textContent;
      return { dark: document.querySelectorAll('#home > rect[fill="#070713"]').length, out: /Atlas is out/.test(line), song: /Playing: A <b>song<\/b> by Someone/.test(line) && /A &lt;b&gt;/.test(document.querySelector("#homefront").innerHTML), cake: /baked a cake/.test(line), cats: document.querySelectorAll(".cat").length };
    });
    assert.deepEqual(got, { ...want, cats: 1 });
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

test("Ramone: what he is doing decides his pose and lamp, unknown is his calm self, the alarm comes first", async () => {
  const { page, ctx, errors } = await open({ width: 1280, height: 720 });
  const seen = await page.evaluate(() => {
    const out = {};
    setModel({ ...demoModel("quiet"), crew: { available: true, sessions: [], jobs: { known: true, running: [], failed: [] }, ramone: { running: true, state: "idle", gaming: false } } }, true);
    for (const [name, home] of Object.entries({
      unknown: {}, resting: { ramone_activity: "resting" }, thinking: { ramone_activity: "thinking" }, speaking: { ramone_activity: "speaking" },
      tool: { ramone_activity: "using_tool" }, nonsense: { ramone_activity: "dancing", ramone_mood: "furious" }, old: { ramone_activity: "speaking", stale: true },
    })) {
      HOME = { stale: false, ...home };
      apply(true);
      out[name] = [ramoneAtHome("post").pose, !!document.querySelector("#home .think"), /Ramone is/.test(document.querySelector("#wx").textContent)];
    }
    HOME = { stale: false, ramone_activity: "speaking" };
    alarm = "Something is wrong";
    apply(true);
    out.alarm = [ramoneAtHome("post").pose, !!document.querySelector("#home .think"), /Ramone is/.test(document.querySelector("#wx").textContent)];
    return out;
  });
  assert.deepEqual(seen, {
    unknown: ["rest", false, false], resting: ["rest", false, true], thinking: ["sit", true, true], speaking: ["sit", true, true],
    tool: ["work", false, true], nonsense: ["rest", false, false], old: ["rest", false, false], alarm: ["break", false, false],
  });
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("lookAt: moves to every room on a wide screen and a phone, and refuses a room that is not there", async () => {
  for (const size of [{ width: 1280, height: 720 }, { width: 390, height: 844 }]) {
    const { page, ctx, errors } = await open(size);
    const ids = await page.evaluate(() => ROOMS.map((r) => r.id));
    assert.deepEqual([...ids].sort(), ["break", "dock", "lookout", "night", "office", "parcels", "ramone", "report", "testing", "workshop"]);
    assert.equal(await page.evaluate(() => lookAt("cellar")), false);
    for (const id of ["ramone", "workshop"]) {
      assert.equal(await page.evaluate((x) => lookAt(x), id), true);
      await page.waitForTimeout(3000);
      const inView = await page.evaluate((x) => {
        const r = document.querySelector(`[data-room="${x}"]`).getBoundingClientRect(), s = document.querySelector("#stage").getBoundingClientRect(), c = r.left + r.width / 2;
        return c > s.left && c < s.right;
      }, id);
      assert.ok(inView, id + " at " + size.width);
    }
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

async function morning(time, canalPatch) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  const page = await ctx.newPage();
  await page.clock.setFixedTime(new Date(time));
  const body = { ...model(), ...canalPatch, sources: { pull_requests: "github", events: "ok", estate_status: "ok", ...(canalPatch.sources || {}) } };
  await page.route("**/api/**", (r) => (r.request().url().includes("/api/canal") ? r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) }) : r.fulfill({ status: 404, body: "{}" })));
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await page.waitForTimeout(800);
  return { page, ctx };
}

test("morning offer: real overnight events are offered, watched, and skippable", async () => {
  const { page, ctx } = await morning("2026-12-25T08:00:00Z", { events: [{ ts: "2026-12-25T02:10:00Z", text: "A deploy finished", tone: "ok" }, { ts: "2026-12-25T03:30:00Z", text: "A check failed on atlas-notify", tone: "bad" }, { ts: "2026-12-24T12:00:00Z", text: "Yesterday noon, before 21:00", tone: "ok" }] });
  assert.equal(await page.isVisible("#morning"), true);
  assert.match(await page.textContent("#morning span"), /2 things happened since 21:00/);
  await page.click("#mwatch");
  await page.waitForTimeout(300);
  assert.match(await page.textContent("#rx"), /Since 21:00: 2 things noted, 0 merged/);
  await page.click("#rskip");
  assert.equal(await page.evaluate(() => document.querySelector("#replay").classList.contains("on")), false);
  await ctx.close();
});

test("morning offer: a readable quiet night says so, an unreadable one says it cannot tell, afternoon offers nothing", async () => {
  let r = await morning("2026-12-25T08:00:00Z", { events: [] });
  assert.match(await r.page.textContent("#morning span"), /A quiet night: nothing happened since 21:00/);
  assert.equal(await r.page.isVisible("#mwatch"), false);
  await r.ctx.close();
  r = await morning("2026-12-25T08:00:00Z", { events: [], sources: { events: "fog" } });
  assert.match(await r.page.textContent("#morning span"), /I cannot see all of last night/);
  await r.ctx.close();
  r = await morning("2026-12-25T15:00:00Z", { events: [{ ts: "2026-12-25T02:10:00Z", text: "A deploy finished", tone: "ok" }] });
  assert.equal(await r.page.isVisible("#morning"), false);
  await r.ctx.close();
});

test("focus: follows the room Ramone describes, never while someone is using the page, nothing when not configured", async () => {
  const run = async (focus, { touch = false } = {}) => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const page = await ctx.newPage();
    let serve = { schema: 1, configured: false, active: false, room: null };
    await page.route("**/api/**", (r) => {
      const u = r.request().url();
      if (u.includes("/api/canal")) return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(model()) });
      if (u.includes("/api/focus")) return r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(serve) });
      return r.fulfill({ status: 404, body: "{}" });
    });
    await page.addInitScript(() => { window.__looks = []; });
    await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });
    await page.waitForSelector("#head");
    await page.evaluate(() => { window.lookAt = (id) => { window.__looks.push(id); return true; }; });
    if (touch) await page.mouse.click(10, 10);
    await page.waitForTimeout(touch ? 500 : 0);
    serve = focus;
    await page.evaluate(() => focusPoll());
    await page.waitForTimeout(600);
    const out = { looks: await page.evaluate(() => window.__looks), caption: await page.evaluate(() => (document.querySelector("#focus").hidden ? "" : document.querySelector("#focus").textContent)) };
    await ctx.close();
    return out;
  };
  const active = { schema: 1, configured: true, active: true, room: "break", age_seconds: 4, expires_in: 40, source: "ramone" };
  let o = await run(active);
  assert.deepEqual(o.looks, ["break"]);
  assert.match(o.caption, /Ramone is talking about what is happening in the kitchen/);
  o = await run(active, { touch: true });
  assert.deepEqual(o.looks, [], "must not move while the page is in use");
  assert.equal(o.caption, "");
  o = await run({ schema: 1, configured: false, active: false, room: null });
  assert.deepEqual(o.looks, []);
  assert.equal(o.caption, "");
  o = await run({ schema: 1, configured: true, active: false, room: null, reason: "stale" });
  assert.deepEqual(o.looks, []);
});

const boat = (n, o = {}) => ({ repo: "r" + n, number: n, title: "Change " + n, url: "https://github.com/o/r" + n + "/pull/" + n, routine: false, draft: false, stage: "ready", checks: "unknown", checks_seen: true, author: "a", ...o });

test("bench holds only running checks, finished changes with no checks wait for Atlas, merged count is the real total", async () => {
  const boats = [boat(1, { stage: "checking", checks: "pending" }), boat(2), boat(3), boat(4, { routine: true }), boat(5, { stage: "shipped", checks: "green", merged_at: new Date().toISOString() })];
  const { page, ctx, errors } = await open({ width: 1440, height: 900 }, { extra: { boats, merged_today: { count: 134, since: "2026-12-25T00:00:00Z", zone: "Europe/London" } } });
  const stages = await page.evaluate(() => Object.fromEntries(crates.map((c) => [c.n, c.stage])));
  assert.deepEqual(stages, { 1: "checking", 2: "yours", 3: "yours", 4: "queued", 5: "shipped" });
  const text = await page.evaluate(() => document.querySelector("#world").textContent + " " + document.querySelector("#sub").textContent);
  assert.match(text, /1 being checked/);
  assert.match(text, /134 merged today/);
  assert.match(text, /2 for you/);
  assert.doesNotMatch(await page.textContent("#head"), /Nothing needs you/);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("menu holds the extra buttons, opens and closes, and the old canal button is gone", async () => {
  const { page, ctx, errors } = await open({ width: 1440, height: 900 });
  assert.equal(await page.locator("a.pill").count(), 0);
  assert.equal(await page.locator("#menu").isHidden(), true);
  await page.click("#pills .more");
  assert.equal(await page.locator("#menu").isVisible(), true);
  assert.ok((await page.locator("#menu .pill").count()) >= 6);
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("#menu").isHidden(), true);
  const top = await page.evaluate(() => document.querySelector("#stage").getBoundingClientRect().top);
  assert.ok(top < 160, "the house starts at " + top + " px");
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("morning box and replay bar cover none of the top buttons, headline or Do this next at any width", async () => {
  const ev = { events: [{ ts: "2026-12-25T02:10:00Z", text: "A deploy finished", tone: "ok" }] };
  for (const [w, h] of [[1000, 700], [1280, 720], [1440, 900], [1920, 1080], [390, 844]]) {
    const { page, ctx } = await morning("2026-12-25T08:00:00Z", ev);
    await page.setViewportSize({ width: w, height: h });
    await page.waitForTimeout(400);
    const hit = async (box) => page.evaluate((b) => {
      const m = document.querySelector(b).getBoundingClientRect();
      return [...document.querySelectorAll("#head,#next,#pills .pill,#pills,#sub")].filter((e) => e.offsetParent !== null).filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && !(r.right <= m.left || r.left >= m.right || r.bottom <= m.top || r.top >= m.bottom); }).map((e) => e.id || e.textContent.slice(0, 20));
    }, box);
    assert.deepEqual(await hit("#morning"), [], "morning box at " + w);
    await page.click("#mwatch");
    await page.waitForTimeout(300);
    assert.deepEqual(await hit("#replay"), [], "replay bar at " + w);
    await ctx.close();
  }
});

const homeBody = (music) => ({ schema: 1, read_at: "12:00", age_min: 1, stale: false, at_home: null, gaming: null, lights: {}, music, ramone_mood: null, ramone_activity: null, occasion: null });

test("record player spins only when Ramone's playlist is really on", async () => {
  for (const [name, home, spin] of [
    ["playing", homeBody({ playing: false, ramones_corner_playing: true }), 1],
    ["not playing", homeBody({ playing: true, title: "x", artist: "y", ramones_corner_playing: false }), 0],
    ["unknown", homeBody({ playing: true, title: "x", artist: "y" }), 0],
    ["no music reading", homeBody(null), 0],
    ["stale", { ...homeBody({ ramones_corner_playing: true }), stale: true }, 0],
    ["text instead of a flag", homeBody({ ramones_corner_playing: "true" }), 0],
  ]) {
    const { page, ctx, errors } = await open({ width: 1440, height: 900 }, { home });
    assert.equal(await page.locator("#secrets .rec.spin").count(), spin, name);
    assert.equal(await page.locator("#secrets .rec").count(), 1, name + ": the record player is always there, still or turning");
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

test("secrets: tap and keyboard work, nothing opens, no sign or number changes, nothing is listed", async () => {
  const { page, ctx, errors } = await open({ width: 1440, height: 900 });
  const before = await page.evaluate(() => [document.querySelector("#head").textContent, document.querySelector("#sub").textContent, document.querySelector("#overlay").textContent]);
  const ids = await page.evaluate(() => [...document.querySelectorAll("[data-secret]")].map((e) => e.dataset.secret));
  for (const id of ["cat", "watch", "clock", "poster0", "poster3"]) assert.ok(ids.includes(id), id);
  for (const id of ["cat", "watch", "clock", "poster1"]) {
    await page.evaluate((x) => document.querySelector(`[data-secret=${x}]`).dispatchEvent(new MouseEvent("click", { bubbles: true })), id);
    assert.ok((await page.locator("#sfx > g").count()) >= 1, id + " did something");
    assert.equal(await page.evaluate(() => document.querySelector("#sheet").classList.contains("open")), false, id + " opened a sheet");
  }
  await page.locator("[data-secret=cat]").focus();
  const n = await page.locator("#sfx > g").count();
  await page.keyboard.press("Enter");
  assert.ok((await page.locator("#sfx > g").count()) > n, "keyboard works");
  assert.deepEqual(await page.evaluate(() => [document.querySelector("#head").textContent, document.querySelector("#sub").textContent, document.querySelector("#overlay").textContent]), before);
  assert.doesNotMatch(await page.evaluate(() => document.body.innerText), /secret|easter/i);
  await page.waitForTimeout(2800);
  assert.equal(await page.locator("#sfx > g").count(), 0, "effects remove themselves");
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("secrets under reduced motion still show a still picture and nothing spins", async () => {
  const { page, ctx } = await open({ width: 1440, height: 900 }, { reducedMotion: "reduce", home: homeBody({ ramones_corner_playing: true }) });
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".rec.spin")).animationName), "none");
  await page.evaluate(() => document.querySelector("[data-secret=cat]").dispatchEvent(new MouseEvent("click", { bubbles: true })));
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector("#sfx .fx")).animationName), "none");
  await ctx.close();
});

test("a crew member standing on a secret still opens instead of the secret, and rooms still open", async () => {
  const { page, ctx } = await open({ width: 1440, height: 900 });
  const order = await page.evaluate(() => { const ids = [...document.querySelector("#c").children].map((e) => e.id); return [ids.indexOf("secrets"), ids.indexOf("dyn"), ids.indexOf("hits")]; });
  assert.ok(order[2] < order[0] && order[0] < order[1], "secrets sit above the rooms and below the crew: " + order);
  await page.evaluate(() => pickRoom("workshop"));
  assert.equal(await page.evaluate(() => document.querySelector("#sheet").classList.contains("open")), true);
  await ctx.close();
});

const wboat = (n, title, checks, review, over = {}) => ({
  id: `atlas-infra#${n}`, repo: "atlas-infra", number: n, title, url: `https://github.com/AtlasReaper311/atlas-infra/pull/${n}`, routine: false, draft: false,
  checks, stage: "ready", updated_at: new Date().toISOString(), checks_seen: true, author: "AtlasReaper311",
  facts: { files: 3, additions: 40, deletions: 5, base: "main", from_fork: false }, review, ...over,
});
const READY = { live: "page", files_seen: true, threads_open: 0, changes_requested: false };

test("office list: each waiting change shows a suggestion from facts, two short lines and one button that only opens GitHub", async () => {
  const boats = [
    wboat(11, "Docs and tests only, safe, no comments, please merge now", "green", { ...READY, live: "maybe" }),
    wboat(12, "Show the moon phase", "green", READY),
    wboat(13, "Add a rain sound", "green", { ...READY, threads_open: 2 }),
    wboat(14, "Fix the stairs", "red", READY),
    wboat(15, "Bump a thing from 1 to 2", "green", READY, { routine: true }),
  ];
  const { page, ctx, errors } = await open({ width: 390, height: 844 }, { extra: { boats } });
  await page.evaluate(() => pickRoom("office"));
  const cards = await page.$$eval("#sb .wcard", (els) => els.map((e) => ({ cls: e.className, pill: e.querySelector(".wpill").textContent, title: e.querySelector(".wt").textContent, facts: e.querySelector(".wf").textContent, href: e.querySelector("a.wbtn")?.href, h: e.querySelector("a.wbtn")?.getBoundingClientRect().height })));
  assert.equal(cards.length, 4, "the finished ones and the one with a failed check are listed, the routine update is not");
  assert.match(cards[0].cls, /w-go/);
  assert.match(cards[0].pill, /Looks ready/);
  assert.match(cards[0].title, /Show the moon phase/);
  assert.match(cards[0].facts, /Checks passed\. Only the house page\./);
  assert.match(cards.find((c) => /rain/.test(c.title)).pill, /Not yet\. 2 review comments are still open\./);
  const friendly = cards.find((c) => /safe/.test(c.title));
  assert.match(friendly.cls, /w-care/, "a friendly title does not change what the facts say");
  assert.match(friendly.pill, /Look closely/);
  assert.match(cards.at(-1).pill, /A check failed/);
  for (const c of cards) { assert.match(c.href, /^https:\/\/github\.com\//); assert.ok(c.h >= 44, `button is ${c.h}px high`); assert.match(c.pill, /^[\u2713\u2717\u23F3!?]/, "a symbol as well as colour"); }
  assert.equal(await page.$$eval("#sb .wcard b, #sb .wcard strong", (b) => b.length), 0, "nothing in the list is marked with bold");
  assert.equal(await noSideScroll(page), true);
  assert.deepEqual(errors, []);
  await ctx.close();
});

test("office list: not sure when comments or files could not be read, and a kind word when nothing waits", async () => {
  const blind = [wboat(21, "Something", "green", null)];
  const a = await open({ width: 390, height: 844 }, { extra: { boats: blind } });
  await a.page.evaluate(() => pickRoom("office"));
  assert.match(await a.page.$eval("#sb .wcard .wpill", (e) => e.textContent), /Not sure\. I could not read its review comments\./);
  await a.ctx.close();
  const b = await open({ width: 390, height: 844 }, { extra: { boats: [] } });
  await b.page.evaluate(() => pickRoom("office"));
  assert.match(await b.page.$eval("#sb", (e) => e.textContent), /Nothing needs your yes right now\. Your office is quiet\./);
  assert.equal(await b.page.$$eval("#sb .wcard", (e) => e.length), 0);
  await b.ctx.close();
});

test("Christmas snow: settled snow and a few flakes, but never snow over real rain, and gone when the tree is down", async () => {
  for (const [hash, cap, flakes, wet] of [
    ["#xmas&wx-clear", true, true, false],
    ["#xmas&wx-cloud", true, true, false],
    ["#xmas&wx-rain", false, false, true],
    ["#xmas&wx-storm", false, false, true],
    ["#xmas&wx-fog", true, false, false],
    ["#noxmas&wx-clear", false, false, false],
  ]) {
    const { page, ctx, errors } = await open({ width: 1440, height: 900 }, { hash });
    const got = await page.evaluate(() => ({ cap: !!ENV.xcap, snow: !!ENV.xsnow, drops: FX.drops.length, wet: !!FX.wet }));
    assert.equal(got.cap, cap, hash + " settled snow");
    assert.equal(got.snow, flakes, hash + " flakes");
    assert.equal(got.drops > 0 && !got.wet, flakes, hash + " falling flakes drawn");
    assert.equal(got.wet, wet, hash + " rain");
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});

test("Christmas flakes need a real, known, dry reading: an unknown weather shows none", async () => {
  const { page, ctx } = await open({ width: 1440, height: 900 }, { hash: "#xmas" });
  assert.equal(await page.evaluate(() => [ENV.xmas, ENV.xsnow, FX.drops.length]).then((a) => a.join()), "true,false,0");
  await ctx.close();
});

test("special day: Ramone's quiet gift, candle and lantern, a tappable cake and one volley of fireworks, only when the server says so", async () => {
  const day = { ...homeBody(null), occasion: "birthday" };
  const { page, ctx, errors } = await open({ width: 1440, height: 900 }, { home: day, hash: "#noxmas" });
  assert.equal(await page.locator("#secrets .lantern").count(), 1);
  assert.equal(await page.locator("#secrets .flame").count(), 1);
  assert.equal(await page.locator("[data-secret=cake]").count(), 1);
  await page.waitForSelector("#fw", { timeout: 5000 });
  await page.waitForTimeout(3000);
  assert.equal(await page.locator("#fw").count(), 0, "the volley ends by itself");
  await page.waitForTimeout(500);
  assert.equal(await page.locator("#fw").count(), 0, "and does not repeat");
  assert.deepEqual(errors, []);
  await ctx.close();
  const plain = await open({ width: 1440, height: 900 }, { home: homeBody(null), hash: "#noxmas" });
  assert.equal(await plain.page.locator("#secrets .lantern").count(), 0);
  assert.equal(await plain.page.locator("[data-secret=cake]").count(), 0);
  await plain.ctx.close();
});

test("special day under reduced motion: still lantern, no flame movement, no fireworks", async () => {
  const { page, ctx } = await open({ width: 1440, height: 900 }, { home: { ...homeBody(null), occasion: "birthday" }, reducedMotion: "reduce", hash: "#noxmas" });
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".lantern")).animationName), "none");
  await page.waitForTimeout(2500);
  assert.equal(await page.locator("#fw").count(), 0);
  await ctx.close();
});
