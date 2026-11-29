const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const params = new URLSearchParams(location.search);
const STATS = ["str", "dex", "con", "int", "wis", "cha"];
const CLS = { fighter: "Fighter", barbarian: "Barbarian", rogue: "Rogue", ranger: "Ranger", wizard: "Wizard", cleric: "Cleric", necromancer: "Necromancer", bard: "Bard" };
const RECORDS = {
  highest_roll: "Highest roll", biggest_hit: "Biggest hit", biggest_stat: "Biggest stat", most_kills: "Most kills",
  most_gold: "Most loot", highest_level: "Highest level", longest_lived: "Longest-lived", deadliest: "Deadliest foe",
};
const OUTCOME = { triumph: "✔", fled: "⚑", failed: "✘", "wiped out": "☠" };
const ROTATE_MS = 12000;
let state = null, insights = [], lastFlash = null, lastTick = -1, frame = 0, wasCombat = false;

if (params.has("panel")) {
  $("godpanel").hidden = false;
  document.querySelectorAll("#godpanel button").forEach((b) =>
    b.addEventListener("click", () =>
      fetch("/api/input", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: b.dataset.k }) })));
}

const pct = (a, b) => Math.max(0, Math.min(100, (100 * a) / Math.max(1, b)));
const meter = (cls, a, b) => `<div class="meter ${cls}"><i style="width:${pct(a, b)}%"></i></div>`;

function portrait(h) {
  const c = document.createElement("canvas");
  c.width = 12; c.height = 12;
  c.getContext("2d").drawImage(Pix.hero(h.cls, h.race), 0, 0);
  return c.toDataURL();
}
const portraits = new Map();
function portraitFor(h) {
  const key = h.cls + h.race;
  if (!portraits.has(key)) portraits.set(key, portrait(h));
  return portraits.get(key);
}

function renderHero(h) {
  const cond = h.condition === "badly hurt" ? "bad" : h.condition;
  const hpcls = cond === "hurt" ? "hurt" : cond === "bad" || cond === "down" ? "bad" : "";
  const top = STATS.reduce((a, k) => (h.stats[k] > h.stats[a] ? k : a), "str");
  const stats = STATS.map((k) => `<span class="${k === top ? "top" : ""}">${k.toUpperCase()}<b>${h.stats[k]}</b></span>`).join("");
  const mana = h.max_mana ? meter("mp", h.mana, h.max_mana) : "";
  const trinket = h.trinket ? ` · <span class="tr">${esc(h.trinket)}</span>` : "";
  return `<div class="hero ${cond} ${h.blessed ? "blessed" : ""}">
    <img class="face" src="${portraitFor(h)}" alt="">
    <div class="who">
      <div class="name">${esc(h.name)}</div>
      <div class="sub">L${h.level} ${esc(h.race)} ${esc(CLS[h.cls] || h.cls)}</div>
      <div class="cond ${cond}">${esc(h.condition.toUpperCase())}${h.blessed ? " ✧" : ""}</div>
    </div>
    <div class="bars">${meter("hp " + hpcls, h.hp, h.max_hp)}${mana}${meter("xp", h.xp, h.xp_next)}</div>
    <div class="sub">HP ${h.hp}/${h.max_hp}${h.max_mana ? ` · MP ${h.mana}/${h.max_mana}` : ""} · AC ${h.ac} · ${h.gold}g · ☠${h.kills}</div>
    <div class="stats">${stats}</div>
    <div class="kit">${esc(h.weapon.name)} · ${h.potions}♥ · ${esc(h.trait)}${trinket}</div>
  </div>`;
}

function renderStory(s) {
  const q = s.quest;
  if (!q || !q.story) {
    $("storyhead").textContent = "THE STORY";
    const last = s.saga[0];
    return `<p class="hook">${esc(s.phase_text)}.</p>` +
      (last ? `<p class="dim">Last chapter: ${OUTCOME[last.outcome] || ""} ${esc(last.title)} (${esc(last.outcome)}, day ${last.day}).</p>` : "") +
      `<p class="dim">The party is choosing its next job.</p>`;
  }
  $("storyhead").textContent = `THE STORY · ${(q.kind || "quest").toUpperCase()}`;
  const steps = q.plan.map((k, i) => `<i class="${i < q.idx ? "done" : i === q.idx && q.status === "active" ? "now" : ""}" title="${esc(k)}">${k === "boss" ? "☠" : ""}</i>`).join("");
  const diff = "★".repeat(q.difficulty) + "☆".repeat(5 - q.difficulty);
  const yes = q.story.why.filter((w) => w.includes(" voted for it"));
  const no = q.story.why.length - yes.length;
  const why = yes.slice(0, 3).map((w) => `<li>${esc(w.replace(/^(\S+) \S+ voted for it /, "$1: "))}</li>`).join("") + (no ? `<li class="dim">${no} outvoted.</li>` : "");
  const beats = q.story.beats.slice(-3).map((b) => `<li>${esc(b.replace(/^D\d+: /, ""))}</li>`).join("");
  const where = q.status === "complete" ? `Heading back to ${esc(q.town)} for the reward.` : esc(s.phase_text) + ".";
  return `<div class="quest-title">${esc(q.title)}</div>
    <div class="steps">${steps}</div>
    <div class="qmeta">${diff} · ${q.gold}g · ${esc(q.giver)}</div>
    <p class="hook">“${esc(q.story.hook)}”</p>
    <div class="cols"><div><h3>WHY THEY'RE HERE</h3><ul>${why}</ul></div>
    <div><h3>SO FAR</h3><ul class="beats">${beats}</ul><p class="dim">${where}</p></div></div>`;
}

const INFO = [
  ["RECORDS", (s) => `<dl class="records">${Object.entries(RECORDS).filter(([k]) => s.records[k]).map(([k, label]) =>
    `<dt>${label}</dt><dd><b>${esc(s.records[k].value)}</b> ${esc(s.records[k].who)} <span class="dim">${esc(s.records[k].detail)}</span></dd>`).join("")}</dl>`],
  ["☠ MEMORIAL", (s) => `<ol class="list">${s.memorial.map((m) =>
    `<li class="${m.fate}"><span class="n">${m.fate === "legend" ? "★ " : ""}${esc(m.name)}</span> L${m.level} ${esc(m.race)} ${esc(m.cls)} · ${m.days}d · ${esc(m.cause)}</li>`).join("")
    || "<li>No one has fallen. Yet.</li>"}</ol>`],
  ["THE SAGA", (s) => `<ol class="list">${s.saga.map((c) =>
    `<li><span class="n">${OUTCOME[c.outcome] || "·"} ${esc(c.title)}</span> <span class="dim">D${c.day} · party #${c.party_no} · ${esc(c.outcome)}</span></li>`).join("")
    || "<li>The first chapter is still being written.</li>"}</ol>`],
  ["ANALYSIS", () => insights.length ? `<ul class="insights">${insights.slice(0, 5).map((i) => `<li><b>${esc(i.title)}.</b> ${esc(i.text)}</li>`).join("")}</ul>`
    : `<p class="dim">Not enough history yet. Check back after a few quests.</p>`],
  ["NEMESES", (s) => s.nemeses.length ? `<dl class="records">${s.nemeses.map((n) =>
    `<dt>☗ L${n.level}</dt><dd><b>${esc(n.name)}</b> <span class="dim">${esc(n.kind)} · ${n.kills} slain</span></dd>`).join("")}</dl>`
    : `<p class="dim">No monster has wiped out a party. The world is waiting for a villain.</p>`],
];

function renderInfo(s) {
  const i = Math.floor(Date.now() / ROTATE_MS) % INFO.length;
  $("infohead").textContent = INFO[i][0];
  $("infodots").innerHTML = INFO.map((_, j) => (j === i ? "●" : "○")).join("");
  return INFO[i][1](s);
}

function renderTotals(s) {
  const t = s.totals;
  const items = [["Day", s.day], ["Kills", t.kills], ["Bosses", t.bosses], ["Gold", t.gold_earned], ["Spent", t.gold_spent],
    ["Quests", t.quests_done], ["Fled", t.quests_abandoned], ["Nat20", t.nat20], ["Nat1", t.nat1], ["Deaths", t.deaths],
    ["Wipes", t.wipes], ["Legends", t.legends], ["Rolls", t.rolls]];
  return items.map(([k, v]) => `<span>${k} <b>${Number(v).toLocaleString()}</b></span>`).join("");
}

function render(s) {
  state = s;
  document.body.classList.toggle("night", s.night);
  $("clock").textContent = `DAY ${s.day} · ${s.time} ${s.night ? "☾" : "☀"}`;
  $("phase").textContent = "▶ " + s.phase_text;
  $("meta").textContent = `${s.speed} · DIFF ${s.difficulty.toFixed(2)}x${s.pending.length ? " · ⚡" + s.pending.length : ""}`;
  $("partyno").textContent = `#${s.party_no}${s.recruits ? ` · ${s.recruits} waiting` : ""}`;
  $("viewhead").textContent = s.combat ? "⚔ BATTLE" : `WORLD${s.location ? " · " + s.location.toUpperCase() : ""}`;
  $("mods").textContent = s.modifiers.map((m) => `🌍 ${m.name} (until day ${m.until_day})`).join("  ");
  $("party").innerHTML = s.party.map(renderHero).join("") || `<div class="dim">No one stands. A new band gathers...</div>`;
  $("ticker").innerHTML = s.ticker.map((e) =>
    `<li class="i${e.imp} k-${e.kind} ${e.tick > lastTick && lastTick >= 0 ? "new" : ""}"><span class="t">D${e.day} ${e.time}</span>${esc(e.text)}</li>`).join("");
  $("story").innerHTML = renderStory(s);
  $("info").innerHTML = renderInfo(s);
  $("totals").innerHTML = renderTotals(s);
  if (s.last_input && lastFlash !== null && s.last_input.tick !== lastFlash) flash(s.last_input.text);
  lastFlash = s.last_input ? s.last_input.tick : 0;
  lastTick = s.tick;
  if (!!s.combat !== wasCombat) Pix.resetBattle();
  wasCombat = !!s.combat;
}

function draw() {
  if (state) {
    const cv = $("view");
    if (state.combat) Pix.drawBattle(cv, state, frame); else Pix.drawMap(cv, state, frame);
  }
  frame++;
}

function flash(text) {
  const f = $("flash");
  f.hidden = true;
  void f.offsetWidth;
  f.textContent = text;
  f.hidden = false;
  clearTimeout(flash.t);
  flash.t = setTimeout(() => (f.hidden = true), 3200);
}

async function poll() {
  try {
    const r = await fetch("/api/state", { cache: "no-store" });
    if (r.ok) render(await r.json());
  } catch (e) { /* engine restarting; keep polling */ }
  setTimeout(poll, 1000);
}
async function pollInsights() {
  try { insights = await (await fetch("/api/insights")).json(); } catch (e) { /* keep last */ }
  setTimeout(pollInsights, 60000);
}
poll();
pollInsights();
setInterval(draw, 250);
