// Browser checks for the lock house page: phone, 720-high laptop, large screen, failed refresh, keyboard, TV mode.
// Hermetic: every /api/ call is answered by the test, so nothing reaches GitHub or the estate.
// Run with the house server already up: BASE_URL=http://127.0.0.1:8791 node --test house.test.mjs
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { readFileSync } from "node:fs";

const BASE = process.env.BASE_URL || "http://127.0.0.1:8791";
let browser;

before(async () => { browser = await chromium.launch(); });
after(async () => { await browser.close(); });

const model = () => ({
  generated_at: new Date().toISOString(), read_at: "12:00", weather: { kind: "calm", label: "calm" },
  boats: [], drawer: { state: "empty", read_at: "12:00", entries: [] }, events: [], deploys: [], incidents: [], models: [],
  crew: { available: false, reason: "not_configured" }, sources: { pull_requests: "github" },
  house: { state: "ok", label: "The house can see everything", repairs: [] },
});

async function open(viewport, { canal = "ok" } = {}) {
  const ctx = await browser.newContext({ viewport });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const state = { canal };
  await page.route("**/api/**", (route) => {
    const url = route.request().url();
    if (url.includes("/api/canal")) {
      if (state.canal === "fail") return route.fulfill({ status: 500, body: "no" });
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(model()) });
    }
    return route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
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
  assert.ok(sizes.h1 >= 48, "headline " + sizes.h1);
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
      return { room: w.room, lamp: cornerLamp, rig: w.live ? w.live.state : null, drawing: w.inner.innerHTML.length, bad: /NaN|undefined/.test(svg.innerHTML), shift: (w.inner.innerHTML.match(/translate\((-?\d+)/) || [])[1] };
    });
    const quiet = await look();
    kind = "storm";
    await page.evaluate(() => live());
    await page.waitForTimeout(1200);
    const lit = await look();
    assert.deepEqual([quiet.room, quiet.lamp, lit.lamp], ["ramone", "ok", "alert"], reducedMotion);
    if (reducedMotion === "reduce") assert.deepEqual([quiet.rig, quiet.shift, lit.shift], [null, "-8", "-22"]);
    else assert.deepEqual([quiet.rig, lit.rig], ["sit", "break"]);
    assert.equal(quiet.bad || lit.bad, false);
    assert.deepEqual(errors, []);
    await ctx.close();
  }
});
