const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const params = new URLSearchParams(location.search);
const STATS = ["str", "dex", "con", "int", "wis", "cha"];
const cap = (s) => String(s || "").replace(/\b\w/g, (c) => c.toUpperCase());
const RECORDS = {
  highest_roll: "Highest roll", biggest_hit: "Biggest hit", biggest_stat: "Biggest stat", most_kills: "Most kills",
  most_gold: "Most loot", highest_level: "Highest level", longest_lived: "Longest-lived", deadliest: "Deadliest foe",
  discoveries: "Lands found",
};
const OUTCOME = { triumph: "✔", fled: "⚑", failed: "✘", "wiped out": "☠" };
const FATE = { died: "☠", legend: "★", retired: "🍺" };
const COND = { poisoned: "☣ POISON", burning: "🔥 BURN", stunned: "✦ STUN", petrified: "◼ STONE", frightened: "! FEAR", restrained: "⌗ WEB", fury: "♨ FURY" };
const VIEWS = ["overview", "map", "heroes", "battle", "saga", "hall"];
const AUTO_PLAN = [["overview", 45], ["map", 18], ["heroes", 32], ["overview", 30], ["saga", 18], ["hall", 18]];
const ROTATE_MS = 12000;

let state = null, insights = [], world = { version: -1, chunks: {} }, chron = null, best = null, roster = [];
let lastFlash = null, lastTick = -1, frame = 0, wasCombat = false;
let view = VIEWS.includes(params.get("view")) ? params.get("view") : "overview";
let auto = params.has("tv") || params.get("auto") === "1";
let autoStep = 0, autoSince = Date.now(), pausedUntil = 0, displaySeq = null;
let focusHero = null, heroData = null, heroFetched = 0, heroSpinAt = 0;

// ---------- small helpers ----------
const pct = (a, b) => Math.max(0, Math.min(100, (100 * a) / Math.max(1, b)));
const meter = (cls, a, b) => `<div class="meter ${cls}"><i style="width:${pct(a, b)}%"></i></div>`;
const imgCache = new Map();
function dataURL(key, make) {
  if (!imgCache.has(key)) { const src = make(); const c = document.createElement("canvas"); c.width = src.width; c.height = src.height; c.getContext("2d").drawImage(src, 0, 0); imgCache.set(key, c.toDataURL()); }
  return imgCache.get(key);
}
const portraitFor = (h) => dataURL("h" + h.cls + h.race, () => Pix.hero(h.cls, h.race));
const monIcon = (m) => dataURL("m" + m.kind, () => Pix.monster(m.kind, m.art, m.pal));
const condChips = (conds) => Object.keys(conds || {}).map((k) => `<span class="chip c-${k}">${COND[k] || k}</span>`).join("");
const mod = (v) => { const m = Math.floor((v - 10) / 2); return (m >= 0 ? "+" : "") + m; };
async function getJSON(url) { const r = await fetch(url, { cache: "no-store" }); if (!r.ok) throw new Error(r.status); return r.json(); }

// ---------- inputs ----------
if (params.has("panel")) {
  $("godpanel").hidden = false;
  document.querySelectorAll("#godpanel button").forEach((b) =>
    b.addEventListener("click", async () => {
      const r = await fetch("/api/input", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: b.dataset.k }) });
      if (r.status === 403) flash("The gods only listen on the home network.");
    }));
}
document.querySelectorAll("#tabs button[data-v]").forEach((b) => b.addEventListener("click", () => setView(b.dataset.v, true)));
$("autobtn").addEventListener("click", () => { auto = !auto; pausedUntil = 0; autoSince = Date.now(); renderTabs(); });
document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT") return;
  const n = Number(e.key);
  if (n >= 1 && n <= VIEWS.length) setView(VIEWS[n - 1], true);
  else if (e.key === "ArrowRight") setView(VIEWS[(VIEWS.indexOf(view) + 1) % VIEWS.length], true);
  else if (e.key === "ArrowLeft") setView(VIEWS[(VIEWS.indexOf(view) + VIEWS.length - 1) % VIEWS.length], true);
  else if (e.key === "a" || e.key === "A") { auto = !auto; pausedUntil = 0; renderTabs(); }
  else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && view === "heroes" && state) cycleHero(e.key === "ArrowDown" ? 1 : -1, true);
});
document.addEventListener("click", (e) => {
  const h = e.target.closest("[data-hero]");
  if (h) { focusHero = Number(h.dataset.hero); heroData = null; heroFetched = 0; setView("heroes", true); }
});

// ---------- views ----------
function setView(v, manual) {
  if (!VIEWS.includes(v)) return;
  if (manual && auto) pausedUntil = Date.now() + 120000;
  if (v !== view) { Pix.resetBattle(); view = v; }
  VIEWS.forEach((x) => { $("v-" + x).hidden = x !== view; });
  renderTabs();
  if (state) renderView(state);
}
function renderTabs() {
  document.querySelectorAll("#tabs button[data-v]").forEach((b) => b.classList.toggle("on", b.dataset.v === view));
  const paused = auto && Date.now() < pausedUntil;
  $("autobtn").classList.toggle("on", auto);
  $("autobtn").textContent = auto ? (paused ? "AUTO ‖" : "AUTO ▶") : "AUTO";
}
function autoTick(s) {
  // The engine can steer every screen (a GPIO button sends a `view` input).
  if (s.display && s.display.seq !== displaySeq) {
    const first = displaySeq === null;
    displaySeq = s.display.seq;
    if (!first) {
      if (s.display.view) { auto = false; setView(s.display.view, false); } else { auto = true; autoSince = Date.now(); renderTabs(); }
      return;
    }
  }
  if (!auto || Date.now() < pausedUntil) return;
  const bossFight = s.combat && (s.combat.boss_intro || s.combat.label.startsWith("The heart") || /pirates|rises/i.test(s.combat.label));
  if (bossFight && view !== "battle") { setView("battle", false); return; }
  if (view === "battle" && s.combat) return;
  if (view === "battle" && !s.combat) { autoSince = Date.now() - 1e9; }
  const [v, secs] = AUTO_PLAN[autoStep % AUTO_PLAN.length];
  if (view !== v) { setView(v, false); autoSince = Date.now(); return; }
  if (view === "heroes" && Date.now() - heroSpinAt > 8000) { cycleHero(1, false); }
  if (Date.now() - autoSince > secs * 1000) { autoStep++; autoSince = Date.now(); const [nv] = AUTO_PLAN[autoStep % AUTO_PLAN.length]; setView(nv, false); }
}
function cycleHero(dir, manual) {
  const ids = (state.party || []).map((h) => h.id);
  if (!ids.length) return;
  const i = ids.indexOf(focusHero);
  focusHero = ids[(i + dir + ids.length) % ids.length];
  heroData = null; heroFetched = 0; heroSpinAt = Date.now();
  if (manual && auto) pausedUntil = Date.now() + 120000;
  renderHeroes(state);
}

// ---------- overview ----------
function renderHero(h) {
  const cond = h.condition === "badly hurt" ? "bad" : h.condition;
  const hpcls = cond === "hurt" ? "hurt" : cond === "bad" || cond === "down" ? "bad" : "";
  const top = STATS.reduce((a, k) => (h.stats[k] > h.stats[a] ? k : a), "str");
  const stats = STATS.map((k) => `<span class="${k === top ? "top" : ""}">${k.toUpperCase()}<b>${h.stats[k]}</b></span>`).join("");
  const mana = h.max_mana ? meter("mp", h.mana, h.max_mana) : "";
  const relic = h.relic ? ` · <span class="rl">✶ ${esc(h.relic)}</span>` : h.trinket ? ` · <span class="tr">${esc(h.trinket)}</span>` : "";
  return `<div class="hero ${cond} ${h.blessed ? "blessed" : ""}" data-hero="${h.id}" title="Click for details">
    <img class="face" src="${portraitFor(h)}" alt="">
    <div class="who">
      <div class="name">${esc(h.name)}${h.title ? ` <span class="epi">${esc(h.title)}</span>` : ""}</div>
      <div class="sub">L${h.level} ${esc(h.race)} ${esc(cap(h.cls))}</div>
      <div class="cond ${cond}">${esc(h.condition.toUpperCase())}${h.blessed ? " ✧" : ""} ${condChips(h.conds)}</div>
    </div>
    <div class="bars">${meter("hp " + hpcls, h.hp, h.max_hp)}${mana}${meter("xp", h.xp, h.xp_next)}</div>
    <div class="sub">HP ${h.hp}/${h.max_hp}${h.max_mana ? ` · MP ${h.mana}/${h.max_mana}` : ""} · AC ${h.ac} · ${h.gold}g · ☠${h.kills}</div>
    <div class="stats">${stats}</div>
    <div class="kit">${esc(h.weapon.name)} · ${h.potions}♥${relic}</div>
  </div>`;
}

function renderStory(s) {
  const q = s.quest;
  if (!q || !q.story) {
    $("storyhead").textContent = "THE STORY";
    const last = s.saga[0];
    const ship = s.ship ? `<p class="dim">⚓ ${esc(s.ship.name)} (${esc(s.ship.kind)}) · hull ${s.ship.hull}/${s.ship.max_hull}</p>` : "";
    return `<p class="hook">${esc(s.phase_text)}.</p>` + ship +
      (last ? `<p class="dim">Last chapter: ${OUTCOME[last.outcome] || ""} ${esc(last.title)} (${esc(last.outcome)}, day ${last.day}).</p>` : "") +
      `<p class="dim">The party is choosing its next job.</p>`;
  }
  $("storyhead").textContent = `THE STORY · ${(q.kind || "quest").toUpperCase()}`;
  const steps = q.plan.map((k, i) => `<i class="${i < q.idx ? "done" : i === q.idx && q.status === "active" ? "now" : ""}" title="${esc(k)}">${k === "boss" ? "☠" : k === "voyage" ? "⛵" : ""}</i>`).join("");
  const diff = "★".repeat(q.difficulty) + "☆".repeat(Math.max(0, 5 - q.difficulty));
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
  ["RECORDS", (s) => recordsHTML(s)],
  ["☠ MEMORIAL", (s) => `<ol class="list">${s.memorial.map((m) =>
    `<li class="${m.fate}" data-hero="${m.id ?? ""}"><span class="n">${FATE[m.fate] || ""} ${esc(m.name)}</span> L${m.level} ${esc(m.race)} ${esc(m.cls)} · ${m.days}d · ${esc(m.cause)}</li>`).join("")
    || "<li>No one has fallen. Yet.</li>"}</ol>`],
  ["THE SAGA", (s) => `<ol class="list">${s.saga.map((c) =>
    `<li><span class="n">${OUTCOME[c.outcome] || "·"} ${esc(c.title)}</span> <span class="dim">D${c.day} · party #${c.party_no} · ${esc(c.outcome)}</span></li>`).join("")
    || "<li>The first chapter is still being written.</li>"}</ol>`],
  ["ANALYSIS", () => insights.length ? `<ul class="insights">${insights.slice(0, 5).map((i) => `<li><b>${esc(i.title)}.</b> ${esc(i.text)}</li>`).join("")}</ul>`
    : `<p class="dim">Not enough history yet. Check back after a few quests.</p>`],
  ["LANDS", (s) => s.landmasses.length ? `<dl class="records">${s.landmasses.slice().reverse().map((m) =>
    `<dt>${m.kind === "continent" ? "◆" : "◇"} ${m.day ? "D" + m.day : "home"}</dt><dd><b>${esc(m.name)}</b> <span class="dim">${esc(m.kind)}</span></dd>`).join("")}</dl>`
    : `<p class="dim">The map ends at the shore.</p>`],
];
function recordsHTML(s) {
  return `<dl class="records">${Object.entries(RECORDS).filter(([k]) => s.records[k]).map(([k, label]) =>
    `<dt>${label}</dt><dd><b>${esc(s.records[k].value)}</b> ${esc(s.records[k].who)} <span class="dim">${esc(s.records[k].detail)}</span></dd>`).join("")}</dl>`;
}
function renderInfo(s) {
  const i = Math.floor(Date.now() / ROTATE_MS) % INFO.length;
  $("infohead").textContent = INFO[i][0];
  $("infodots").innerHTML = INFO.map((_, j) => (j === i ? "●" : "○")).join("");
  return INFO[i][1](s);
}
function renderTotals(s) {
  const t = s.totals;
  const items = [["Day", s.day], ["Kills", t.kills], ["Bosses", t.bosses], ["Gold", t.gold_earned], ["Quests", t.quests_done],
    ["Lands", t.discoveries], ["Leagues", t.leagues], ["Relics", t.relics], ["Deaths", t.deaths], ["Wipes", t.wipes],
    ["Legends", t.legends], ["Retired", t.retired], ["Nat20", t.nat20]];
  return items.map(([k, v]) => `<span>${k} <b>${Number(v || 0).toLocaleString()}</b></span>`).join("");
}
function renderOverview(s) {
  $("partyno").textContent = `#${s.party_no}${s.recruits ? ` · ${s.recruits} waiting` : ""}${s.ship ? ` · ⚓ ${s.ship.name}` : ""}`;
  $("viewhead").textContent = s.combat ? "⚔ BATTLE" : `${s.at_sea ? "AT SEA" : "WORLD"}${s.location ? " · " + s.location.toUpperCase() : ""}`;
  $("mods").textContent = s.modifiers.map((m) => `🌍 ${m.name} (until day ${m.until_day})`).join("  ");
  $("party").innerHTML = s.party.map(renderHero).join("") || `<div class="dim">No one stands. A new band gathers...</div>`;
  $("ticker").innerHTML = tickerHTML(s.ticker);
  $("story").innerHTML = renderStory(s);
  $("info").innerHTML = renderInfo(s);
}
const tickerHTML = (list) => list.map((e) =>
  `<li class="i${e.imp} k-${e.kind} ${e.tick > lastTick && lastTick >= 0 ? "new" : ""}"><span class="t">D${e.day} ${e.time}</span>${esc(e.text)}</li>`).join("");

// ---------- map ----------
async function refreshWorld(s) {
  if (s.world_version === world.version || refreshWorld.busy) return;
  refreshWorld.busy = true;
  try { const w = await getJSON(`/api/world?since=${world.version}`); if (!w.same) world = w; } catch (e) { /* retry later */ }
  refreshWorld.busy = false;
}
function renderMap(s) {
  refreshWorld(s);
  const lands = (world.landmasses || []).slice().reverse();
  const t = s.totals;
  $("mapmeta").textContent = `${lands.length} lands · ${Object.keys(world.chunks || {}).length} regions charted`;
  const ship = s.ship ? `<div class="shipcard"><h3>⚓ ${esc(s.ship.name.toUpperCase())}</h3>
      <div class="dim">${esc(cap(s.ship.kind))}${s.ship.cannons ? ` · ${s.ship.cannons} cannon${s.ship.cannons > 1 ? "s" : ""}` : ""} · ${s.ship.leagues} leagues</div>
      ${meter("hp " + (s.ship.hull / s.ship.max_hull < 0.35 ? "bad" : ""), s.ship.hull, s.ship.max_hull)}<div class="dim">Hull ${s.ship.hull}/${s.ship.max_hull}${s.at_sea ? " · AT SEA" : s.ship.anchor ? " · at anchor" : " · in port"}</div></div>`
    : `<div class="shipcard"><h3>NO SHIP</h3><div class="dim">The party is saving for one. Until then, the sea is a wall.</div></div>`;
  const dest = s.quest ? `<p><b>Bound for:</b> ${esc(s.quest.site)}${s.quest.kind === "expedition" ? " (expedition)" : ""}</p>` : `<p class="dim">${esc(s.phase_text)}.</p>`;
  $("mapside").innerHTML = `<h2>VOYAGE</h2>${ship}${dest}
    <p class="dim">${s.terrain ? cap(s.terrain) : ""}${s.region ? ` · danger ${"▲".repeat(s.region)}` : " · home waters"} · ${t.leagues} leagues sailed · ${t.wrecks} wrecks</p>
    <h2>LANDS (${lands.length})</h2><ol class="list lands">${lands.map((m) =>
      `<li><span class="n">${m.kind === "continent" ? "◆" : "◇"} ${esc(m.name)}</span> <span class="dim">${m.day ? `found D${m.day} by ${esc(m.by)}` : "home"} · ${m.size >= 6000 ? "vast" : m.size + " leagues²"}</span></li>`).join("")}</ol>
    <p class="legend"><i style="background:#fff"></i>town <i style="background:#5aa9ff"></i>port <i style="background:#c18cff"></i>site <i style="background:#ff5a5f"></i>cursed <i style="border:2px solid #ffd23f"></i>lost relic</p>`;
}

// ---------- heroes ----------
async function refreshRoster() {
  if (Date.now() - (refreshRoster.at || 0) < 15000) return;
  refreshRoster.at = Date.now();
  try { roster = await getJSON("/api/roster"); } catch (e) { /* keep */ }
}
async function refreshHero() {
  if (!focusHero || Date.now() - heroFetched < 4000 || refreshHero.busy) return;
  refreshHero.busy = true;
  try { heroData = await getJSON(`/api/hero/${focusHero}`); heroFetched = Date.now(); renderSpotlight(); } catch (e) { /* keep */ }
  refreshHero.busy = false;
}
function renderHeroes(s) {
  if (!focusHero || (!s.party.some((h) => h.id === focusHero) && !roster.some((r) => r.id === focusHero))) focusHero = s.party[0] && s.party[0].id;
  refreshRoster();
  refreshHero();
  const party = s.party.map((h) => `<li data-hero="${h.id}" class="${h.id === focusHero ? "on" : ""}"><img class="face sm" src="${portraitFor(h)}"><span><b>${esc(h.name)}</b><br><span class="dim">L${h.level} ${esc(cap(h.cls))}</span></span></li>`).join("");
  const fallen = roster.filter((r) => r.fate).slice(0, 40).map((r) => `<li data-hero="${r.id}" class="${r.id === focusHero ? "on" : ""} ${r.fate}"><img class="face sm" src="${portraitFor({ cls: r.class, race: r.race })}"><span>${FATE[r.fate] || ""} ${esc(r.name)}<br><span class="dim">L${r.final_level} ${esc(cap(r.class))} · party #${r.party_no}</span></span></li>`).join("");
  $("roster").innerHTML = `<h2>PARTY #${s.party_no}</h2><ul class="rlist">${party}</ul><h2>THE FALLEN & THE RETIRED</h2><ul class="rlist">${fallen || '<li class="dim">None yet.</li>'}</ul>`;
  renderSpotlight();
}
function renderSpotlight() {
  const d = heroData;
  if (!d || !d.hero || d.hero.id !== focusHero) { $("spotlight").innerHTML = `<p class="dim">Loading hero...</p>`; return; }
  const h = d.hero, p = d.public || {}, t = h.tally || {}, st = h.story || {}, first = h.name.split(" ")[0];
  const live = d.live;
  const fate = !live && d.fate ? `<div class="fate ${d.fate}">${FATE[d.fate] || ""} ${esc(d.fate.toUpperCase())} on day ${d.ended_day}: ${esc(d.cause)}</div>` : "";
  const rolls = t.rolls || 0, luck = rolls ? (t.natsum / rolls).toFixed(2) : "–";
  const goal = p.goal || (h.goal ? { text: h.goal.text, have: 0, need: 1 } : null);
  const bonds = (p.bonds || []).map((b) => `<li class="${b.score > 0 ? "friend" : "rival"}">${b.score >= 6 ? "♥" : b.score > 0 ? "♡" : "⚡"} ${esc(b.name)} <span class="dim">${b.score > 0 ? "friend" : "rival"} (${b.score > 0 ? "+" : ""}${b.score})</span></li>`).join("");
  const kills = d.kills || [], kmax = Math.max(1, ...kills.map((k) => k.n));
  const d20 = d.d20 || [], dmax = Math.max(1, ...d20.map((x) => x.n));
  const gear = [
    ["⚔", h.weapon && h.weapon.name, h.weapon && h.weapon.tier ? `tier ${h.weapon.tier}` : "starter"],
    ["⛨", h.armor && h.armor.name, h.armor && h.armor.tier ? `tier ${h.armor.tier}` : "starter"],
    ["◈", h.trinket && h.trinket.name, h.trinket ? Object.entries(h.trinket.effects).map(([k, v]) => `${k.replace("_", " ")} ${v}`).join(", ") : ""],
    ["✶", h.relic && h.relic.name, h.relic ? h.relic.lore : ""],
  ].filter((g) => g[1]).map(([i, n, x]) => `<li><b>${i} ${esc(n)}</b> <span class="dim">${esc(x)}</span></li>`).join("");
  const tallies = [["Kills", t.kills], ["Bosses", t.bosses], ["Damage dealt", t.damage], ["Damage taken", t.damage_taken], ["Heals cast", t.healing],
    ["Times downed", t.downs], ["Rose from death", t.risen], ["Crits", t.crits], ["Nat 20s", t.nat20], ["Nat 1s", t.nat1], ["Avg d20", luck],
    ["Gold earned", t.gold_earned], ["Leagues sailed", t.leagues], ["Lands found", t.discoveries], ["Storms weathered", t.storms], ["Quests", t.quests]]
    .filter(([, v]) => v !== undefined && v !== 0).map(([k, v]) => `<div><span class="dim">${k}</span><b>${typeof v === "number" ? v.toLocaleString() : v}</b></div>`).join("");
  const journal = (h.journal || []).slice().reverse().slice(0, 12).map((j) => `<li>${esc(j)}</li>`).join("");
  const big = dataURL("H" + h.cls + h.race, () => Pix.hero(h.cls, h.race));
  $("spotlight").innerHTML = `${fate}
    <div class="spot-top">
      <div class="bigface cls-${esc(h.cls)}"><img src="${big}" alt=""></div>
      <div class="spot-id">
        <div class="spot-name">${esc(h.name)} <span class="epi">${esc((h.titles || []).join(" · "))}</span></div>
        <div class="sub">Level ${h.level} ${esc(h.race)} ${esc(cap(h.cls))} · ${esc(h.trait)} · party #${h.party_no} · joined day ${h.joined_day}</div>
        ${live ? `<div class="bars">${meter("hp", h.hp, h.max_hp)}${h.max_mana ? meter("mp", h.mana, h.max_mana) : ""}${meter("xp", h.xp, p.xp_next || 1)}</div>
        <div class="sub">HP ${Math.max(0, h.hp)}/${h.max_hp}${h.max_mana ? ` · MP ${h.mana}/${h.max_mana}` : ""} · AC ${p.ac ?? "?"} · ${h.gold.toLocaleString()} gold · ${h.potions} potions ${condChips(h.conds)}</div>` : ""}
        ${goal ? `<div class="goal"><span class="dim">DREAM:</span> ${esc(goal.text)} ${meter("xp", goal.have, goal.need)}<span class="dim">${goal.have}/${goal.need}</span></div>` : ""}
      </div>
      <div class="statblock">${STATS.map((k) => `<div><span>${k.toUpperCase()}</span><b>${h.stats[k]}</b><i>${mod(h.stats[k])}</i></div>`).join("")}</div>
    </div>
    <div class="spot-cols">
      <div><h3>STORY</h3><p class="bio">From ${esc(st.origin || "parts unknown")}, once a ${esc(st.background || "wanderer")}. Took up adventuring ${esc(st.motive || "for reasons of their own")}.
        ${st.flaw ? `${esc(first)} ${esc(st.flaw)}, and ${esc(st.quirk)}.` : ""} ${!live && st.secret ? `<span class="secret">Known only now: ${esc(first)} ${esc(st.secret)}.</span>` : ""}</p>
        <h3>BONDS</h3><ul class="bonds">${bonds || '<li class="dim">Keeps to themselves.</li>'}</ul>
        <h3>JOURNAL</h3><ol class="journal">${journal || '<li class="dim">Nothing worth writing down yet.</li>'}</ol></div>
      <div><h3>GEAR</h3><ul class="gear">${gear}</ul><h3>BY THE NUMBERS</h3><div class="tallies">${tallies}</div></div>
      <div><h3>KILLS BY FOE</h3><div class="kbars">${kills.map((k) => `<div><img src="${monIcon({ kind: k.k, ...(bestArt(k.k)) })}"><span>${esc(k.k)}</span><i style="width:${pct(k.n, kmax)}%"></i><b>${k.n}</b></div>`).join("") || '<p class="dim">No kills yet.</p>'}</div>
        <h3>THEIR D20</h3><div class="d20">${Array.from({ length: 20 }, (_, i) => { const r = d20.find((x) => x.k === i + 1); const n = r ? r.n : 0; return `<div title="${i + 1}: ${n}"><i class="${i === 0 || i === 19 ? "edge" : ""}" style="height:${pct(n, dmax)}%"></i></div>`; }).join("")}</div></div>
    </div>`;
}
function bestArt(kind) { const m = best && best.monsters.find((x) => x.kind === kind); return m ? { art: m.art, pal: m.pal } : {}; }

// ---------- battle ----------
function renderBattle(s) {
  const c = s.combat;
  $("battlehead").textContent = c ? `⚔ ROUND ${c.round} · ${c.label.toUpperCase()}` : `CAMP · ${esc(s.phase_text).toUpperCase()}`;
  $("foes").innerHTML = c ? c.monsters.map((m) => `<div class="foe ${m.hp <= 0 ? "dead" : ""} ${m.boss ? "boss" : ""}">
      <img src="${monIcon(m)}"><div><b>${esc(m.name)}</b> <span class="dim">L${m.level}</span>
      ${meter("hp " + (m.boss ? "boss" : "bad"), m.hp, m.max_hp)}
      <div class="abil">${(m.abilities || []).map((a) => `<span class="chip">${esc(a)}</span>`).join("")} ${condChips(m.conds)}</div></div></div>`).join("")
    : `<p class="dim">No one is fighting. The party rests, mends gear, tells lies about old battles.</p>`;
  $("blows").innerHTML = tickerHTML(s.ticker.filter((e) => ["combat", "kill", "death", "sea"].includes(e.kind)).slice(-16));
}

// ---------- saga ----------
async function refreshChron() {
  if (Date.now() - (refreshChron.at || 0) < 15000) return;
  refreshChron.at = Date.now();
  try { chron = await getJSON("/api/chronicle"); } catch (e) { /* keep */ }
}
function renderSaga(s) {
  refreshChron();
  if (!chron) return;
  $("chapters").innerHTML = chron.saga.slice(0, 14).map((c) => `<article class="chapter ${c.outcome.replace(" ", "-")}">
    <header><span class="oc">${OUTCOME[c.outcome] || "·"}</span> <b>${esc(c.title)}</b> <span class="dim">D${c.day} · party #${c.party_no}</span></header>
    <p class="hook">“${esc(c.hook)}”</p>
    ${(c.beats || []).length ? `<ul class="beats">${c.beats.slice(-4).map((b) => `<li>${esc(b.replace(/^D\d+: /, ""))}</li>`).join("")}</ul>` : ""}
    <p class="dim">${esc(cap(c.outcome))}. ${c.survivors !== "no one" ? "Survivors: " + esc(c.survivors) : "No survivors."}</p></article>`).join("") || `<p class="dim">The first chapter is still being written.</p>`;
  let lastDay = null;
  $("chron").innerHTML = chron.events.map((e) => {
    const head = e.day !== lastDay ? `<li class="day">DAY ${e.day}</li>` : ""; lastDay = e.day;
    return `${head}<li class="i${e.imp} k-${e.kind}">${esc(e.text)}</li>`;
  }).join("");
}

// ---------- hall ----------
async function refreshBest() {
  if (Date.now() - (refreshBest.at || 0) < 30000) return;
  refreshBest.at = Date.now();
  try { best = await getJSON("/api/bestiary"); } catch (e) { /* keep */ }
}
function renderHall(s) {
  refreshBest();
  refreshRoster();
  $("h-records").innerHTML = recordsHTML(s);
  $("h-relics").innerHTML = s.relics.length ? `<ul class="gear">${s.relics.map((r) => `<li><b>✶ ${esc(r.name)}</b> <span class="dim">${r.holder ? "carried by " + esc(r.holder) : "LOST"}</span><br><span class="dim lore">${esc(r.lore)}</span></li>`).join("")}</ul>`
    : `<p class="dim">No relic has surfaced. They are out there.</p>`;
  const dead = roster.filter((r) => r.fate).slice(0, 60);
  $("h-memorial").innerHTML = dead.map((r) => `<li class="${r.fate}" data-hero="${r.id}"><span class="n">${FATE[r.fate] || ""} ${esc(r.name)}</span> L${r.final_level} ${esc(r.race)} ${esc(r.class)} · ${(r.ended_day || 0) - r.joined_day}d · ${esc(r.cause)}</li>`).join("") || "<li>No one has fallen. Yet.</li>";
  $("bestmeta").textContent = best ? `${best.monsters.length}/${best.total} known` : "";
  $("h-bestiary").innerHTML = best ? best.monsters.map((m) => `<div class="beast"><img src="${monIcon(m)}"><div><b>${esc(cap(m.kind))}</b>
      <div class="dim">☠${m.kills} slain · L${m.max_level} max${m.heroes_slain ? ` · <span class="red">${m.heroes_slain} heroes lost</span>` : ""}</div>
      <div class="abil">${(m.abilities || []).map((a) => `<span class="chip">${esc(a)}</span>`).join("")}</div></div></div>`).join("") +
      (best.unseen ? `<div class="beast unknown"><b>??? × ${best.unseen}</b><div class="dim">Creatures no hero has yet survived meeting.</div></div>` : "") : "";
  $("h-nemeses").innerHTML = s.nemeses.length ? `<dl class="records">${s.nemeses.map((n) =>
    `<dt>☗ L${n.level}</dt><dd><b>${esc(n.name)}</b> <span class="dim">${esc(n.kind)} · ${n.kills} slain</span></dd>`).join("")}</dl>`
    : `<p class="dim">No monster has wiped out a party. The world is waiting for a villain.</p>`;
  const t = s.totals;
  $("h-totals").innerHTML = [["Days", s.day], ["Heroes", t.heroes], ["Parties", t.parties], ["Kills", t.kills], ["Bosses", t.bosses],
    ["Quests", t.quests_done], ["Lands", t.discoveries], ["Ships", t.ships], ["Wrecks", t.wrecks], ["Relics", t.relics],
    ["Dreams", t.goals], ["Legends", t.legends], ["Retired", t.retired], ["Deaths", t.deaths]]
    .map(([k, v]) => `<div><b>${Number(v || 0).toLocaleString()}</b><span>${k}</span></div>`).join("");
}

// ---------- main render ----------
function renderView(s) {
  if (view === "overview") renderOverview(s);
  else if (view === "map") renderMap(s);
  else if (view === "heroes") renderHeroes(s);
  else if (view === "battle") renderBattle(s);
  else if (view === "saga") renderSaga(s);
  else if (view === "hall") renderHall(s);
}
function render(s) {
  state = s;
  document.body.classList.toggle("night", s.night);
  $("clock").textContent = `DAY ${s.day} · ${s.time} ${s.night ? "☾" : "☀"}`;
  $("phase").textContent = "▶ " + s.phase_text;
  $("meta").textContent = `${s.speed} · DIFF ${s.difficulty.toFixed(2)}x${s.pending.length ? " · ⚡" + s.pending.length : ""}`;
  autoTick(s);
  renderView(s);
  $("totals").innerHTML = renderTotals(s);
  if (s.last_input && lastFlash !== null && s.last_input.tick !== lastFlash) flash(s.last_input.text);
  lastFlash = s.last_input ? s.last_input.tick : 0;
  lastTick = s.tick;
  if (!!s.combat !== wasCombat) Pix.resetBattle();
  wasCombat = !!s.combat;
}

function draw() {
  if (state) {
    if (view === "overview") { const cv = $("view"); if (state.combat) Pix.drawBattle(cv, state, frame); else Pix.drawMap(cv, state, frame); }
    else if (view === "battle") { const cv = $("battlecv"); if (state.combat) Pix.drawBattle(cv, state, frame); else Pix.drawCamp(cv, state, frame); }
    else if (view === "map" && frame % 2 === 0) Pix.drawWorld($("worldcv"), world, state, frame >> 1);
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
  try { render(await getJSON("/api/state")); } catch (e) { /* engine restarting; keep polling */ }
  setTimeout(poll, 1000);
}
async function pollInsights() {
  try { insights = await getJSON("/api/insights"); } catch (e) { /* keep last */ }
  setTimeout(pollInsights, 60000);
}
setView(view, false);
poll();
pollInsights();
refreshBest();
setInterval(draw, 200);
