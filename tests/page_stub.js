// Runs mindscope/static/app.js without a browser: just enough of a page for that one script, talking to a real server.
// Called by tests/test_mindscope.py:  node page_stub.js tree.json app.js http://127.0.0.1:PORT  -> what the page shows
"use strict";
const fs = require("fs");
const vm = require("vm");
const [tree, script, base] = [JSON.parse(fs.readFileSync(process.argv[2])), process.argv[3], process.argv[4]];

class Node {}
class Element extends Node {
  constructor(tag, attributes = {}) {
    super();
    Object.assign(this, { tag, children: [], parent: null, own: "", listeners: {}, attributes: { ...attributes } });
    this.dataset = {};
    for (const [k, v] of Object.entries(attributes)) {
      if (k.startsWith("data-")) this.dataset[k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = v;
    }
    this.hidden = "hidden" in attributes;
    this.checked = "checked" in attributes;
    this.disabled = "disabled" in attributes;
    this.value = attributes.value || "";
    this.name = attributes.name || "";
    this.className = attributes.class || "";
    this.style = {};
  }
  get id() { return this.attributes.id || ""; }
  get textContent() { return this.own + this.children.map((c) => c.textContent).join(""); }
  set textContent(t) { this.children = []; this.own = String(t); }
  set innerHTML(t) { this.children = []; this.own = ""; this.markup = t; if (t.includes("<svg")) this.append(new Element("svg")); }
  append(...nodes) {
    for (const n of nodes) {
      const e = n instanceof Node ? n : Object.assign(new Element("#text"), { own: String(n) });
      e.parent = this;
      this.children.push(e);
      if (this.tag === "select" && this.children.length === 1) this.value = e.value;
    }
  }
  replaceChildren(...nodes) { this.children = []; this.own = ""; this.append(...nodes); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  removeAttribute(k) { delete this.attributes[k]; }
  getAttribute(k) { return this.attributes[k] ?? null; }
  addEventListener(kind, f) { (this.listeners[kind] ||= []).push(f); }
  async fire(kind, more = {}) {
    if (kind === "change" && this.attributes.type === "radio") {
      for (const e of document.querySelectorAll(`input[name=${this.name}]`)) e.checked = e === this;
    }
    for (const f of this.listeners[kind] || []) await f({ target: this, preventDefault() {}, ...more });
  }
  * walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
  fits(part) {
    const [, tag, rest] = part.match(/^([a-z0-9]*)(.*)$/);
    if (tag && tag !== this.tag) return false;
    for (const [piece] of rest.matchAll(/#[\w-]+|\.[\w-]+|\[[^\]]+\]|:checked/g)) {
      if (piece[0] === "#" && this.attributes.id !== piece.slice(1)) return false;
      if (piece[0] === "." && !this.className.split(" ").includes(piece.slice(1))) return false;
      if (piece === ":checked" && !this.checked) return false;
      if (piece[0] === "[") {
        const [k, v] = piece.slice(1, -1).split("=");
        const have = k === "name" ? this.name : this.attributes[k];
        if (have === undefined || (v !== undefined && have !== v)) return false;
      }
    }
    return true;
  }
  querySelectorAll(selector) {
    const parts = selector.split(" ");
    return [...this.walk()].filter((e) => {
      if (!e.fits(parts.at(-1))) return false;
      let k = parts.length - 2;
      for (let p = e.parent; k >= 0 && p; p = p.parent) if (p.fits(parts[k])) k -= 1;
      return k < 0;
    });
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  closest(selector) { for (let e = this; e; e = e.parent) if (e.fits(selector)) return e; return null; }
  getBoundingClientRect() { return { left: 0, top: 0, width: 640, height: 216 }; }
  getScreenCTM() { return { inverse: () => ({}) }; }
  reset() {}
  scrollIntoView() {}
}

function build([tag, attributes, children]) {
  const e = new Element(tag, attributes);
  for (const c of children) if (typeof c === "string") e.own += c; else e.append(build(c));
  return e;
}

const root = build(tree);
const document = {
  hidden: false,
  activeElement: null,
  getElementById(id) {
    for (const e of root.walk()) if (e.attributes.id === id) return e;
    throw new Error(`the page has no #${id}`);
  },
  querySelector: (s) => root.querySelector(s),
  querySelectorAll: (s) => root.querySelectorAll(s),
  createElement: (tag) => new Element(tag),
  addEventListener() {},
};
class FormData {
  constructor(form) {
    this.map = new Map();
    for (const e of form.walk()) {
      if (e.name && (e.attributes.type !== "radio" && e.type !== "radio" || e.checked)) this.map.set(e.name, e.value);
    }
  }
  get(k) { return this.map.get(k) ?? null; }
  [Symbol.iterator]() { return this.map[Symbol.iterator](); }
}
class Option extends Element { constructor(text, value) { super("option"); this.own = text; this.value = value; } }
class DOMPoint { constructor(x, y) { this.x = x; this.y = y; } matrixTransform() { return this; } }

const trouble = [];
const context = vm.createContext({ document, Node, FormData, Option, DOMPoint, setTimeout, clearTimeout, Date, URL,
  window: { innerWidth: 1200 }, console: { warn: (e) => trouble.push(String(e.stack || e)) },
  fetch: (path, options) => fetch(base + path, { ...options, headers: { ...options.headers } }) });
process.on("unhandledRejection", (e) => { trouble.push(String(e.stack || e)); });

const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
async function until(what, test) {
  for (let k = 0; k < 150; k += 1) { if (test()) return; await wait(100); }
  trouble.push(`never happened: ${what}. Light: ${$("light-why").textContent}; message: ${$("message").textContent}`);
}
const pick = (selector) => root.querySelector(selector);
const open = (page) => pick(`nav button[data-page=${page}]`).fire("click");

(async () => {
  vm.runInContext(fs.readFileSync(script, "utf8"), context);
  const seen = {};
  await until("first status", () => $("light-word").textContent === "Dark");
  await pick("input[name=key][value=run]").fire("change");
  await until("safe", () => pick("#states li[aria-current=step]")?.dataset.state === "safe");
  await until("nothing amiss", () => $("light-why").textContent === "the key is not on arm");
  await pick("input[name=key][value=arm]").fire("change");
  await until("light", () => $("light-word").textContent === "Light");
  await until("drawings", () => pick(".chart[data-picture=room] .drawing").markup?.includes("<svg"));
  seen.charge = $("charge").textContent;
  await $("dark").fire("click");
  await until("dark on request", () => $("light-why").textContent === "asked to be dark");
  seen.button = $("dark").textContent;
  await $("dark").fire("click");

  await open("room");
  await until("surfaces", () => $("surfaces").children.length === 4);
  await $("map").fire("click", { clientX: 0.5, clientY: -2.8 });
  const form = $("add-surface");
  const field = (name) => form.querySelectorAll("[name]").find((e) => e.name === name);
  Object.assign(field("name"), { value: "window <b>1" });
  field("use").value = "picture";
  await form.fire("submit");
  await until("refusal", () => $("message").textContent.includes("a name has"));
  field("name").value = "window 1";
  await form.fire("submit");
  await until("new surface", () => $("surfaces").children.length === 5);
  $("save-scene").querySelectorAll("input")[0].value = "evening";
  await $("save-scene").fire("submit");
  await until("scene", () => $("scenes").textContent.includes("evening"));

  await open("calibration");
  await until("stop is off", () => $("calibrate-stop").disabled);

  await open("bench");
  await until("steps", () => $("steps").children.length > 50);
  await pick("input[name=book][value=practice]").fire("change");
  await until("practice", () => $("artifact").href.includes("practice"));
  $("operator").value = "Test Person";
  const yes = $("step-input").querySelectorAll("input")[0];
  yes.checked = true;
  await $("step-form").fire("submit");
  seen.after = $("step-title").textContent;
  await until("result", () => $("steps").textContent.includes("pass: true (Test Person)"));

  await open("events");
  await until("log", () => $("events").textContent.includes("asked to be dark") || $("events").textContent.includes("dark"));
  console.log(JSON.stringify({ seen, trouble }));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ seen: {}, trouble: [...trouble, String(e.stack)] })); process.exit(0); });
