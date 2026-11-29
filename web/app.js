const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const params = new URLSearchParams(location.search);
const STATS = ["str", "dex", "con", "int", "wis", "cha"];
const CLS = { fighter: "Ftr", barbarian: "Bbn", rogue: "Rog", ranger: "Rgr", wizard: "Wiz", cleric: "Clr", necromancer: "Nec", bard: "Brd" };
const TERRAIN = { "~": "w", '"': "f", n: "h", "^": "m", ".": "p" };
const RECORDS = {
  highest_roll: "Highest roll", biggest_hit: "Biggest hit", biggest_stat: "Biggest stat", most_kills: "Most kills",
  most_gold: "Most loot", highest_level: "Highest level", longest_lived: "Longest-lived", deadliest: "Deadliest foe",
};
let lastFlash = null;
let lastTick = -1;

if (params.has("panel")) {
  $("godpanel").hidden = false;
  document.querySelectorAll("#godpanel button").forEach((b) =>
    b.addEventListener("click", () =>
      fetch("/api/input", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: b.dataset.k }) })));
}

function pct(a, b) { return Math.max(0, Math.min(100, (100 * a) / Math.max(1, b))); }
function meter(cls, a, b) { return `<div class="meter ${cls}"><i style="width:${pct(a, b)}%"></i></div>`; }

function renderMap(s) {
  const pos = s.pos;
  return s.map.map((row, y) => [...row].map((ch, x) => {
    if (x === pos[0] && y === pos[1]) return `<span class="me">@</span>`;
    if (ch === " ") return " ";
    if (ch === "#") return `<span class="t">#</span>`;
    const t = TERRAIN[ch];
    return t ? `<span class="${t}">${esc(ch)}</span>` : `<span class="s">${esc(ch)}</span>`;
  }).join("")).join("\n");
}

function renderHero(h) {
  const cond = h.condition === "badly hurt" ? "bad" : h.condition;
  const hpcls = cond === "hurt" ? "hurt" : cond === "bad" || cond === "down" ? "bad" : "";
  const top = STATS.reduce((a, k) => (h.stats[k] > h.stats[a] ? k : a), "str");
  const stats = STATS.map((k) => `<span class="${k === top ? "top" : ""}">${k.toUpperCase()}<b>${h.stats[k]}</b></span>`).join("");
  const mana = h.max_mana ? meter("mp", h.mana, h.max_mana) : "";
  const trinket = h.trinket ? ` · <span class="tr">${esc(h.trinket)}</span>` : "";
  return `<div class="hero ${cond} ${h.blessed ? "blessed" : ""}">
    <div class="cond ${cond}">${esc(h.condition.toUpperCase())}</div>
    <div class="name">${esc(h.name)}</div>
    <div class="sub">L${h.level} ${esc(h.race)} ${esc(CLS[h.cls] || h.cls)} · ${esc(h.trait)} · ${h.gold}g</div>
    ${meter("hp " + hpcls, h.hp, h.max_hp)}${mana}${meter("xp", h.xp, h.xp_next)}
    <div class="sub">HP ${h.hp}/${h.max_hp}${h.max_mana ? ` · MP ${h.mana}/${h.max_mana}` : ""} · AC ${h.ac} · ☠${h.kills}${h.blessed ? " · ✧" : ""}</div>
    <div class="stats">${stats}</div>
    <div class="kit">${esc(h.weapon.name)} · ${h.potions}♥${trinket}</div>
  </div>`;
}

function renderQuest(s) {
  if (s.combat) {
    $("qhead").textContent = `⚔ BATTLE · ROUND ${s.combat.round}`;
    return `<div class="quest-title">${esc(s.combat.label)}</div>` + s.combat.monsters.map((m) =>
      `<div class="foe ${m.boss ? "boss" : ""} ${m.hp <= 0 ? "dead" : ""}"><span class="g">${esc(m.glyph)}</span>
       <span class="fn">${esc(m.name)} <span class="dim">L${m.level}</span></span>${meter("", m.hp, m.max_hp)}</div>`).join("");
  }
  $("qhead").textContent = "QUEST";
  if (!s.quest) return `<div class="dim">${esc(s.phase_text)}</div>`;
  const q = s.quest;
  const steps = Array.from({ length: q.steps }, (_, i) => `<i class="${i < q.idx ? "done" : i === q.idx && q.status === "active" ? "now" : ""}"></i>`).join("");
  const diff = "★".repeat(q.difficulty) + "☆".repeat(5 - q.difficulty);
  return `<div class="quest-title">${esc(q.title)}</div><div class="steps">${steps}</div>
    <div><span class="dim">Risk</span> ${diff} · <span class="dim">from</span> ${esc(q.giver)}</div>
    <div class="dim">${q.status === "complete" ? "Returning to collect the reward" : esc(s.phase_text)}</div>`;
}

function renderRecords(s) {
  const r = s.records;
  let out = Object.entries(RECORDS).filter(([k]) => r[k]).map(([k, label]) =>
    `<dt>${label}</dt><dd><b>${esc(r[k].value)}</b> ${esc(r[k].who)} <span class="dim">${esc(r[k].detail)}</span></dd>`).join("");
  if (s.nemeses.length) {
    out += `<div class="sep">NEMESES</div>` + s.nemeses.map((n) =>
      `<dt>☗ L${n.level}</dt><dd><b>${esc(n.name)}</b> <span class="dim">${n.kills} slain</span></dd>`).join("");
  }
  return out;
}

function renderTotals(s) {
  const t = s.totals;
  const items = [["Day", s.day], ["Kills", t.kills], ["Bosses", t.bosses], ["Gold", t.gold_earned], ["Spent", t.gold_spent],
    ["Quests", t.quests_done], ["Fled", t.quests_abandoned], ["Nat20", t.nat20], ["Nat1", t.nat1], ["Deaths", t.deaths],
    ["Wipes", t.wipes], ["Legends", t.legends], ["Rolls", t.rolls]];
  return items.map(([k, v]) => `<span>${k} <b>${Number(v).toLocaleString()}</b></span>`).join("");
}

function render(s) {
  document.body.classList.toggle("night", s.night);
  $("clock").textContent = `DAY ${s.day} · ${s.time} ${s.night ? "☾" : "☀"}`;
  $("phase").textContent = "▶ " + s.phase_text;
  $("meta").textContent = `DIFF ${s.difficulty.toFixed(2)}x${s.pending.length ? " · ⚡" + s.pending.length : ""}`;
  $("loc").textContent = s.location ? `· ${s.location}` : "";
  $("partyno").textContent = `#${s.party_no}${s.recruits ? ` · ${s.recruits} waiting` : ""}`;
  $("map").innerHTML = renderMap(s);
  $("mods").textContent = s.modifiers.map((m) => `🌍 ${m.name} (until day ${m.until_day})`).join("  ");
  $("party").innerHTML = s.party.map(renderHero).join("") || `<div class="dim">No one stands. A new band gathers...</div>`;
  $("ticker").innerHTML = s.ticker.map((e) =>
    `<li class="i${e.imp} k-${e.kind} ${e.tick > lastTick && lastTick >= 0 ? "new" : ""}"><span class="t">D${e.day} ${e.time}</span>${esc(e.text)}</li>`).join("");
  $("quest").innerHTML = renderQuest(s);
  $("records").innerHTML = renderRecords(s);
  $("memorial").innerHTML = s.memorial.map((m) =>
    `<li class="${m.fate}"><span class="n">${m.fate === "legend" ? "★ " : ""}${esc(m.name)}</span> L${m.level} ${esc(m.race)} ${esc(m.cls)} · ${m.days}d · ${esc(m.cause)}</li>`).join("")
    || `<li>No one has fallen. Yet.</li>`;
  $("totals").innerHTML = renderTotals(s);
  if (s.last_input && lastFlash !== null && s.last_input.tick !== lastFlash) flash(s.last_input.text);
  lastFlash = s.last_input ? s.last_input.tick : 0;
  lastTick = s.tick;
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
poll();
