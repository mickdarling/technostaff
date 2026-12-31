"use strict";
// Shows what the server says and sends orders. It decides nothing: limits and refusals are in mindscope/api.py.
// Text from the server goes into the page as text. Only the server's own drawings go in as markup.

const API = "/api/v1";
const $ = (id) => document.getElementById(id);
const all = (selector) => [...document.querySelectorAll(selector)];
const put = (id, text) => { const e = $(id); if (e.textContent !== text) e.textContent = text; };
const number = (v, digits, unit) => (v === null || v === undefined ? "–" : `${v.toFixed(digits)} ${unit}`.trim());

let shot = null; // the last status
let book = null; // the last state of the bench tests
let chosen = null; // id of the bench step on the screen
let failures = 0;

async function ask(method, path, body) {
  const options = { method, headers: {} };
  if (method !== "GET") options.headers["X-Mindscope"] = "1";
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const answer = await fetch(API + path, options);
  if (answer.headers.get("Content-Type").startsWith("application/json")) {
    const data = await answer.json();
    if (!answer.ok) throw new Error(data.error || `error ${answer.status}`);
    return data;
  }
  if (!answer.ok) throw new Error(`error ${answer.status}`);
  return answer.text();
}

let hush = 0;
function say(text) {
  put("message", text);
  $("message").hidden = false;
  clearTimeout(hush);
  hush = setTimeout(() => { $("message").hidden = true; }, 6000);
}

async function order(method, path, body) {
  try {
    const answer = await ask(method, path, body);
    await refresh();
    return answer;
  } catch (e) {
    say(e.message);
    return null;
  }
}

function row(...cells) {
  const tr = document.createElement("tr");
  for (const c of cells) {
    const td = document.createElement("td");
    if (c instanceof Node) td.append(c); else td.textContent = c;
    tr.append(td);
  }
  return tr;
}

function button(text, action) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = text;
  b.addEventListener("click", action);
  return b;
}

function options(select, entries) { // [value, text]; keeps the choice, and leaves the list alone while it is unchanged
  const key = JSON.stringify(entries);
  if (select.dataset.key === key) return;
  const before = select.value;
  select.replaceChildren(...entries.map(([value, text]) => new Option(text, value)));
  if (entries.some(([value]) => value === before)) select.value = before;
  select.dataset.key = key;
}

// --- live ---------------------------------------------------------------------------------------------------------

function showLive(s) {
  const i = s.interlock, lit = s.laser.lit && !s.picture.black;
  $("simulated").hidden = !s.simulated;
  $("light").dataset.lit = i && i.fault !== "NONE" ? "fault" : String(lit);
  put("light-word", lit ? "Light" : "Dark");
  put("light-why", lit ? "" : s.laser.why_dark);
  $("dark").setAttribute("aria-pressed", String(s.asked_dark));
  put("dark", s.asked_dark ? "Allow light again" : "Go dark");
  for (const li of all("#states li")) {
    if (i && li.dataset.state === i.state) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  }
  put("fault", !i ? "The interlock board does not answer. Is the key on run?"
    : i.fault !== "NONE" ? `${i.fault}: ${i.fault_text}. To clear it: ${i.cleared_by}.`
      : i.hold !== "none" ? `Dark, waits for: ${i.hold}` : "No fault.");
  put("laser-volts", i ? number(i.laser_volts, 1, "V") : "–");
  put("nearest", i ? number(i.nearest_m, 2, "m") : "–");
  put("diodes", i ? `${i.scan_counts.join(" and ")} pulses` : "–");
  put("relay", i && i.relay_release_ms ? `${i.relay_release_ms} ms` : "not yet measured");
  put("proved-cover", i && i.proved_cover ? "yes" : "no");
  put("proved-stop", i && i.proved_stop ? "yes" : "no");

  put("margin", `${Math.round(100 * s.eye_safety.class_2_share)}%`);
  $("margin-meter").value = s.eye_safety.class_2_share;
  put("mask-age", s.eye_safety.mask_age_ms === null ? "–" : `${Math.round(s.eye_safety.mask_age_ms)} ms old`);
  put("masked", `${Math.round(100 * s.eye_safety.masked_share)}% of the picture`);

  const p = s.power;
  put("charge", p.charge === null ? "–" : `${Math.round(100 * p.charge)}%`);
  put("hours", p.hours_to_full !== null ? `charging, full in about ${p.hours_to_full.toFixed(1)} h`
    : p.docked ? "on the dock" : p.hours_left === null ? "" : `about ${p.hours_left.toFixed(1)} h left`);
  put("watts", number(p.watts, 1, "W"));
  put("volts", number(p.pack_volts, 2, "V"));
  put("dock", p.dock);
  put("orders", p.orders.reasons.length ? p.orders.reasons.join("; ") : "full speed");

  const m = s.simulator;
  $("simulator").hidden = !m;
  if (m) {
    for (const e of all("input[name=key]")) e.checked = e.value === m.key;
    for (const e of all("[data-sim]")) e.checked = m[e.dataset.sim];
    put("broken", m.broken.length ? `Broken: ${m.broken.join("; ")}` : "Nothing is broken.");
    put("closest", m.closest_mm === null ? "No light has been near a head."
      : `Light has never been closer than ${m.closest_mm} mm to a head (${m.rays_checked} rays checked).`);
  }
}

// --- room and scenes ------------------------------------------------------------------------------------------------

function showRoom(s) {
  for (const e of all("input[name=mode]")) e.checked = e.value === s.picture.mode;
  for (const e of all("input[name=rule]")) e.checked = e.value === s.picture.rule;
  for (const e of all("input[name=steer]")) e.checked = e.value === s.picture.steer;
  const h = s.picture.sharp;
  put("sharp", s.picture.steer === "off" ? "" : !h ? "Nobody to steer by, or nothing on this wall to look at."
    : `On ${h.surface} for ${h.person}: ${h.why}. It reaches ${h.radius_deg}° to each side`
      + (h.wanted_deg > h.radius_deg ? ` and would need ${h.wanted_deg}° to be sure of the gaze.` : ".")
      + ` A mirror for a second projector would stand at ${h.mirror_deg[0]}° sideways and ${h.mirror_deg[1]}° up or down.`);
  options($("follow"), [["", "nobody"], ...s.people.map((p) => [p.name.split(" ").pop(), p.name])]);
  if (document.activeElement !== $("follow")) $("follow").value = s.follow === null ? "" : String(s.follow);
  const surfaces = s.room.surfaces, body = $("surfaces");
  options($("walls"), surfaces.map((x) => [x.name, x.name]));
  const key = JSON.stringify(surfaces);
  if (body.dataset.key === key) return;
  body.dataset.key = key;
  body.replaceChildren(...surfaces.map((x) => {
    const use = document.createElement("select");
    use.setAttribute("aria-label", `Use of ${x.name}`);
    for (const u of ["picture", "plain", "never"]) use.append(new Option(u, u, false, u === x.use));
    const path = `/room/surfaces/${encodeURIComponent(x.name)}`;
    use.addEventListener("change", () => order("PUT", path, { use: use.value }));
    return row(x.name, `${x.width.toFixed(2)} × ${x.height.toFixed(2)} m`, use,
      button("Remove", () => order("DELETE", path)));
  }));
}

async function showScenes() {
  const names = await ask("GET", "/scenes");
  $("scenes").replaceChildren(...names.map((name) => {
    const li = document.createElement("li"), path = `/scenes/${encodeURIComponent(name)}`;
    li.append(`${name} `, button("Use", () => order("POST", `${path}/use`)), " ",
      button("Delete", async () => { await order("DELETE", path); showScenes(); }));
    return li;
  }));
}

// --- calibration ------------------------------------------------------------------------------------------------------

function showCalibration(s) {
  const c = s.calibration, job = s.calibration_job, running = job.state === "running";
  put("profile", c ? `In use since ${new Date(1000 * c.made).toLocaleString()}: rays miss each other by `
    + `${c.miss_mrad.toFixed(2)} mrad, from ${c.matches} matches.` : "No profile in use. The numbers of the drawing are used.");
  $("calibrate-quick").disabled = $("calibrate-full").disabled = running;
  $("calibrate-stop").disabled = !running;
  put("job", job.state === "none" ? "" : job.state === "done" && job.result
    ? `Done. The usual miss was ${job.result.before_mrad.toFixed(2)} mrad and is now ${job.result.after_mrad.toFixed(2)} mrad.`
    : `${job.state}: ${job.text}`);
  put("job-log", job.log.join("\n"));
}

// --- bench tests ----------------------------------------------------------------------------------------------------------

const bookName = () => document.querySelector("input[name=book]:checked").value;

async function showBench() {
  book = await ask("GET", `/bench?book=${bookName()}`);
  $("stages").replaceChildren(...book.stages.map((x) => {
    const li = document.createElement("li");
    li.dataset.open = String(x.open);
    li.textContent = `${x.stage}. ${x.name}: ${x.passed} of ${x.gates} gates${x.released ? ", passed" : ""}`;
    return li;
  }));
  $("artifact").href = `${API}/bench/${book.book}/artifact`;
  $("bench-page").href = `${API}/bench/${book.book}/page`;
  $("steps").replaceChildren(...book.steps.map((x) => {
    const result = document.createElement("span");
    if (x.result) {
      result.className = x.result.passed ? "pass" : "fail";
      result.textContent = `${x.result.passed ? "pass" : "fail"}: ${x.result.value} (${x.result.operator})`;
    }
    return row(button(x.id, () => { chosen = x.id; showStep(); $("step").scrollIntoView(); }), x.title,
      x.mark + (x.gate ? "" : ", no gate"), result);
  }));
  if (!chosen) chosen = book.next || book.steps[0].id;
  showStep();
}

function showStep() {
  const x = book.steps.find((e) => e.id === chosen);
  put("step-title", `${x.id}  ${x.title}`);
  put("step-do", x.do);
  put("step-why", x.why);
  put("step-mark", x.mark);
  put("step-gate", x.gate ? "This is a gate." : "This is not a gate.");
  const place = $("step-input");
  place.replaceChildren();
  if (x.kind === "confirm") {
    for (const [value, text] of [["yes", "yes"], ["no", "no"]]) {
      const label = document.createElement("label"), input = document.createElement("input");
      Object.assign(input, { type: "radio", name: "value", value, required: true });
      label.append(input, ` ${text} `);
      place.append(label);
    }
  } else {
    const label = document.createElement("label"), input = document.createElement("input");
    Object.assign(input, { name: "value", required: true, type: x.kind === "number" ? "number" : "text" });
    if (x.kind === "number") input.step = "any";
    label.append("Result ", input, ` ${x.unit}`);
    place.append(label);
  }
  const result = $("step-result");
  result.className = x.result ? (x.result.passed ? "pass" : "fail") : "";
  result.textContent = x.result ? `Last result: ${x.result.value}, by ${x.result.operator} on `
    + `${new Date(1000 * x.result.at).toLocaleString()}. ${x.result.note}` : "";
}

async function storeStep(event) {
  event.preventDefault();
  const form = new FormData(event.target), x = book.steps.find((e) => e.id === chosen), raw = form.get("value");
  const value = x.kind === "confirm" ? raw === "yes" : x.kind === "number" ? Number(raw) : raw;
  const answer = await order("POST", `/bench/${book.book}/records`,
    { step: x.id, value, operator: $("operator").value, note: form.get("note") });
  if (!answer) return;
  event.target.reset();
  say(answer.passed ? `${x.id}: passed` : `${x.id}: failed. It stays on record; do the test again after a repair.`);
  if (answer.passed && answer.next) chosen = answer.next;
  await showBench();
}

// --- drawings ---------------------------------------------------------------------------------------------------------------

async function draw() {
  const live = !$("page-live").hidden;
  const wanted = live ? all(".chart[data-picture]").map((e) => [e.dataset.picture, e.querySelector(".drawing")])
    : $("page-room").hidden ? [] : [["room", $("map")]];
  await Promise.all(wanted.map(async ([name, place]) => {
    const svg = await ask("GET", `/pictures/${name}`);
    if (place.dataset.last !== svg) {
      place.dataset.last = svg;
      place.innerHTML = svg; // made by mindscope/draw.py, which escapes every name
    }
  }));
  for (const section of live ? all(".chart[data-rows]") : []) {
    const details = section.querySelector("details");
    if (details && details.open) fillTable(details.querySelector(".rows"), await ask("GET", `/${section.dataset.rows}`));
  }
}

const flat = (r) => ({ time: r.time, ...(r.temperatures || { sideways: r.sideways, forwards: r.forwards }) });

function fillTable(place, rows) {
  const table = document.createElement("table"), names = rows.length ? Object.keys(flat(rows[rows.length - 1])) : [];
  const head = document.createElement("tr");
  for (const n of names) { const th = document.createElement("th"); th.textContent = n; head.append(th); }
  table.append(head, ...rows.slice(-120).reverse().map((r) => row(...names.map((n) => String(flat(r)[n] ?? "–")))));
  place.replaceChildren(table);
}

async function hover(event) {
  const section = event.target.closest(".chart[data-rows]"), svg = section && section.querySelector("svg[data-from]");
  if (!svg) { $("tip").hidden = true; return; }
  const box = svg.getBoundingClientRect(), d = svg.dataset;
  const x = (event.clientX - box.left) * 640 / box.width, share = (x - d.left) / (d.right - d.left);
  if (share < 0 || share > 1) { $("tip").hidden = true; return; }
  if (!hover.rows || hover.name !== section.dataset.rows || Date.now() - hover.at > 1000) {
    Object.assign(hover, { name: section.dataset.rows, at: Date.now(), rows: hover.rows || [] });
    hover.rows = await ask("GET", `/${section.dataset.rows}`);
  }
  if (!hover.rows.length) return;
  const at = Number(d.from) + share * (d.to - d.from);
  const r = hover.rows.reduce((a, b) => (Math.abs(b.time - at) < Math.abs(a.time - at) ? b : a));
  const values = section.dataset.picture === "charge" ? { charge: `${(100 * r.charge).toFixed(1)}%`, power: `${r.watts} W` }
    : flat(r);
  const tip = $("tip");
  tip.textContent = [`second ${r.time}`, ...Object.entries(values).filter(([k]) => k !== "time")
    .map(([k, v]) => `${k}  ${v ?? "–"}`)].join("\n");
  tip.style.left = `${Math.min(event.clientX + 14, window.innerWidth - 180)}px`;
  tip.style.top = `${event.clientY + 14}px`;
  tip.hidden = false;
}

function clickMap(event) {
  const svg = $("map").querySelector("svg");
  if (!svg) return;
  const at = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
  order("POST", "/aim", { x: at.x, y: -at.y, z: Number($("aim-height").value) });
}

// --- the page's own clock --------------------------------------------------------------------------------------------------

async function refresh() {
  try {
    shot = await ask("GET", "/status");
    failures = 0;
  } catch {
    failures += 1;
  }
  $("lost").hidden = failures < 3;
  if (!shot || failures) return;
  showLive(shot);
  showRoom(shot);
  showCalibration(shot);
  if (!$("page-events").hidden) {
    $("events").replaceChildren(...[...shot.events].reverse().map((e) => row(e.time.toFixed(2), e.kind, e.text)));
  }
}

async function forever(job, ms) {
  for (;;) {
    if (!document.hidden) { try { await job(); } catch (e) { console.warn(e); } }
    await new Promise((done) => setTimeout(done, ms));
  }
}

function openPage(name) {
  for (const m of all("main")) m.hidden = m.id !== `page-${name}`;
  for (const b of all("nav button")) {
    if (b.dataset.page === name) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  }
  if (name === "bench") showBench().catch((e) => say(e.message));
  if (name === "room") showScenes().catch((e) => say(e.message));
}

for (const b of all("nav button")) b.addEventListener("click", () => openPage(b.dataset.page));
$("dark").addEventListener("click", () => order("POST", "/dark", { dark: !(shot && shot.asked_dark) }));
for (const e of all("input[name=mode]")) e.addEventListener("change", () => order("POST", "/mode", { mode: e.value }));
for (const e of all("input[name=rule]")) e.addEventListener("change", () => order("POST", "/rule", { rule: e.value }));
for (const e of all("input[name=steer]")) e.addEventListener("change", () => order("POST", "/steer", { steer: e.value }));
for (const e of all("input[name=key]")) e.addEventListener("change", () => order("POST", "/simulator", { key: e.value }));
for (const e of all("[data-sim]")) {
  e.addEventListener("change", () => order("POST", "/simulator", { [e.dataset.sim]: e.checked }));
}
for (const e of all("input[name=book]")) e.addEventListener("change", () => { chosen = null; showBench(); });
$("follow").addEventListener("change", (e) => order("POST", "/follow", { person: e.target.value === "" ? null : Number(e.target.value) }));
$("break").addEventListener("click", () => order("POST", "/simulator", { break_part: $("faults").value }));
$("mend").addEventListener("click", () => order("POST", "/simulator", { mend: true }));
$("calibrate-quick").addEventListener("click", () => order("POST", "/calibration", { full: false }));
$("calibrate-full").addEventListener("click", () => order("POST", "/calibration", { full: true }));
$("calibrate-stop").addEventListener("click", () => order("DELETE", "/calibration"));
$("step-form").addEventListener("submit", storeStep);
$("map").addEventListener("click", clickMap);
document.addEventListener("mousemove", (e) => { hover(e).catch(() => {}); });
$("add-surface").addEventListener("submit", (event) => {
  event.preventDefault();
  const f = Object.fromEntries(new FormData(event.target)), { name, on, use, ...sizes } = f;
  const numbers = Object.fromEntries(Object.entries(sizes).map(([k, v]) => [k, Number(v)]));
  order("PUT", `/room/surfaces/${encodeURIComponent(name)}`, { on, use, ...numbers });
});
$("save-scene").addEventListener("submit", async (event) => {
  event.preventDefault();
  await order("PUT", `/scenes/${encodeURIComponent(new FormData(event.target).get("name"))}`);
  showScenes();
});

ask("GET", "/simulator/faults").then((names) => options($("faults"), names.map((n) => [n, n]))).catch(() => {});
forever(refresh, 250);
forever(draw, 500);
