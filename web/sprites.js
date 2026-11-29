// Hand-authored 12x12 pixel sprites + procedural 8x8 terrain. Letters map to palette slots; "." is transparent.
const Pix = (() => {
  const HERO = {
    fighter: ["...kkkk.....", "..kmmmmk....", "..kmkkmk....", "..kmssmk....", "...kssk...m.", ".kkaaaakk.m.",
      "kbbkaaakskm.", "kbbkaaak.kr.", "kbbkaaak..k.", ".kkkAAAk....", "...kk.kk....", "...kk.kk...."],
    barbarian: [".k......k...", ".mk.kkkkmk..", "..kmhhhhk.m.", "..khsssk.mmm", "...kssk...r.", ".kssaassk.r.",
      "ksskaaaskkr.", "k.kaaaak..r.", "...kAAAk..r.", "...kssk.....", "...kk.kk....", "..kkk.kkk..."],
    rogue: ["...kkkk.....", "..kAaaak....", "..kAkkak....", "..kAseak....", "..kAaaak....", ".kAaaaaak...",
      "kAkaaaakk.m.", "k.kaaaaksmk.", "...kAAAk.k..", "...kAkAk....", "...kk.kk....", "..kkk.kkk..."],
    ranger: ["...kkkk..k..", "..kaaaak.kr.", "..kashsk.k.r", "..kassek.k.r", "...kssk..k.r", ".kkaaaakkk.r",
      "krkbaaaks.kr", "krkaaaak..kr", "...kAAAk.kr.", "...kAkAk.k..", "...kr.rk....", "..kkr.rkk..."],
    wizard: [".....k....g.", "....kak..kgk", "...kaaak..r.", "..kaaaaak.r.", ".kkkkkkkkkr.", "...kssek..r.",
      "...kwwwk.sr.", "..kaawwaakr.", ".kaaaaaaak..", ".kaaaaaaak..", ".kAAAAAAAk..", "..kkkkkkk..."],
    cleric: ["...gggg.....", "..g....g....", "...kkkk.....", "..khsshk....", "..kssesk.kk.", "...kssk.kmmk",
      ".kkwwwwkkmmk", "kwkwgwwks.r.", "k.kwgwwk..r.", "..kwwwwk....", "..kwwwwwk...", "..kkkkkkk..."],
    necromancer: ["...kkkk...w.", "..kaaaak.wkw", "..kakkak..w.", "..kaxkxk..r.", "..kaaaak..r.", ".kaaAaaak.r.",
      "kakaAaakksr.", "k.kaAaak..r.", "..kaAAaak.r.", "..kaaaaaak..", ".kAAAAAAAAk.", ".kkkkkkkkkk."],
    bard: ["......b.....", "...kkkkb....", "..kaaaaak...", "..khsshk....", "..kssesk....", "...kssk.....",
      ".kkaaaakk...", "kskaaaakrrk.", "k.kaaaakrkrk", "...kAAAkrrk.", "...kAkAk....", "...kk.kk...."],
  };
  const HERO_PAL = {
    fighter: { a: "#3060c0", A: "#1a3a80", b: "#c03030", m: "#b8c0d0", r: "#7a4a20" },
    barbarian: { a: "#8a4b20", A: "#5a2e10", m: "#d0d0d8", r: "#7a4a20" },
    rogue: { a: "#4a4a5e", A: "#26263a", m: "#d0d0d8", e: "#ffd23f" },
    ranger: { a: "#2e8b3a", A: "#1c5a24", b: "#8a5a2a", r: "#8a5a2a" },
    wizard: { a: "#4050d8", A: "#262f90", g: "#ffd23f", w: "#e8e8f0", r: "#8a5a2a" },
    cleric: { w: "#f0f0f0", g: "#f4c542", m: "#b8c0d0", r: "#8a5a2a" },
    necromancer: { a: "#5a3080", A: "#2a1440", x: "#6dff6d", w: "#e8e0c8", r: "#5a4a3a" },
    bard: { a: "#c03a8a", A: "#802060", b: "#ffd23f", r: "#a0602a" },
  };
  const RACE_PAL = {
    human: { s: "#f0c090", h: "#6a3a1a" }, elf: { s: "#f8dcb8", h: "#e8d070" }, dwarf: { s: "#e0a070", h: "#c05a20" },
    halfling: { s: "#f0b888", h: "#8a5a2a" }, orc: { s: "#6aa040", h: "#222222" }, gnome: { s: "#f8c8a0", h: "#e04040" },
    tiefling: { s: "#d04848", h: "#301030" }, dragonborn: { s: "#c89030", h: "#6a4a10" },
  };
  const MON = {
    humanoid: ["............", "............", "k.kkkk.k....", "kakaaakak...", ".kaxkxak....", "..kaaaak..m.",
      "...kaak...r.", "..kbbbbkkar.", ".kakbbkk..r.", "...kbbk...r.", "...kakak....", "..kk..kk...."],
    beast: ["............", "............", "kk..........", "kak.........", "kaakkkkkkk..", "kxaaaaaaaak.",
      "kkaaaaaaaaak", "w.kaAaaaAak.", "..kak.kak.k.", "..kak.kak...", "..kk..kk....", "............"],
    skeleton: ["...kkkk.....", "..kwwwwk....", "..kwkwkk....", "..kwwwwk....", "...kwkwk....", "..k.kwk.k.m.",
      ".kwkwwwkwkm.", ".k.kwkwk.km.", "...kwwwk..r.", "...kwkwk....", "...kwkwk....", "..kwk.kwk..."],
    spider: ["............", "............", "............", "k.k.kkk.k.k.", ".k.kaaak.k..", "k.kaaaaak.k.",
      ".kaxaxaaak..", "k.kaaaaak.k.", ".k.kaaak.k..", "k.k.kkk.k.k.", "............", "............"],
    brute: ["...kkkkk....", "..kaaaaak...", "..kxaxaak...", "..kaaaaak...", "..kAwwAak.kk", ".kkaaaaakkrk",
      "kaaabbbbaakr", "ka.kbbbbk.kr", "ka.kbbbbk.k.", "...kaaaak...", "...kak.kak..", "..kkak.kakk."],
    ghost: ["...kkkkk....", "..kaaaaak...", ".kakxkxaak..", ".kaaaaaaak..", ".kaakkkaak..", "kaaaaaaaaak.",
      "kaAaaaaaAak.", "kaAaaaaaAak.", ".kaaaAaaak..", ".kaAaaaAak..", "..kak.kak...", "...k...k...."],
    harpy: ["............", "kk......kk..", "kakk..kkak..", "kaaakkaaak..", ".kaaksskaak.", "..kaksxsk...",
      "...kssssk...", "...kbbbbk...", "....kbbk....", "....kAkAk...", "...kk..kk...", "............"],
    lizard: ["............", "............", "............", ".kkk........", "kxaak.......", "kaaaakkkkk..",
      "kwkaaaaaaakk", ".kkaAaAaaaak", "..kak.kak.kk", "..kk..kk....", "............", "............"],
    dragon: [".k....k.....", "kak..kak....", "kaakkaak.kk.", ".kaaaaak.kak", "kaxaaaaakaak", "kaaakkaaaak.",
      "kwkw.kaaaak.", ".kk.kaaAaak.", "...kaaAAaak.", "..kaakkaak..", "..kak..kakk.", ".kkk...kkk.."],
    demon: ["k........k..", "kak....kak..", ".kak..kak...", "..kaaaak....", "..kxaxak....", "..kaaaak....",
      "kkkaAAakkk..", "kaaaaaaaaak.", "k.kaaaaak.k.", "..kaaaaak...", "..kak.kak...", ".kkk...kkk.."],
  };
  const MON_KIND = {
    goblin: ["humanoid", { a: "#5aa040", A: "#3a7020", b: "#8a5a2a", x: "#ff3030", m: "#b0b0b0", r: "#7a4a20" }],
    bandit: ["humanoid", { a: "#e0b080", b: "#6a3030", x: "#222", m: "#c0c0c8", r: "#5a3a20" }],
    orc: ["humanoid", { a: "#6a8a40", b: "#5a5a5a", x: "#ff3030", m: "#b0b0b0", r: "#7a4a20" }],
    wolf: ["beast", { a: "#8a8a98", A: "#5a5a68", x: "#ffd23f", w: "#fff" }],
    skeleton: ["skeleton", { w: "#e8e0c8", m: "#a0a0a8", r: "#6a4a2a" }],
    ghoul: ["skeleton", { w: "#8aa080", m: "#606860", r: "#4a3a2a" }],
    lich: ["skeleton", { w: "#c8a8ff", m: "#ffd23f", r: "#5a3080" }],
    "giant spider": ["spider", { a: "#4a3050", x: "#ff3030" }],
    ogre: ["brute", { a: "#b09060", A: "#806040", b: "#6a4a2a", x: "#222", w: "#fff", r: "#5a3a20" }],
    troll: ["brute", { a: "#4a8a6a", A: "#2a5a4a", b: "#3a3a2a", x: "#ff3030", w: "#ffe", r: "#5a3a20" }],
    giant: ["brute", { a: "#e0b080", A: "#b08060", b: "#4a6ac0", x: "#222", w: "#fff", r: "#7a5a3a" }],
    harpy: ["harpy", { a: "#8a5a3a", A: "#5a3a20", s: "#e0b080", b: "#c03030", x: "#ff3030" }],
    wraith: ["ghost", { a: "#7080b0", A: "#3a4a70", x: "#9ef0ff" }],
    basilisk: ["lizard", { a: "#5a8a3a", A: "#3a6a2a", x: "#ffd23f", w: "#fff" }],
    dragon: ["dragon", { a: "#c83030", A: "#801818", x: "#ffd23f", w: "#fff" }],
    demon: ["demon", { a: "#b02424", A: "#600c0c", x: "#ffd23f" }],
  };
  const SITE = {
    town: ["........", ".kkkk...", "krrrrk..", "kwwwwkkk", "kwkwwkrr", "kwkwwkwk", "kkkkkkkk", "........"],
    dungeon: ["........", "..kkkk..", ".kmmmmk.", "kmmkkmmk", "kmkkkkmk", "kmkkkkmk", "kkkkkkkk", "........"],
    cave: ["........", "...kk...", "..kmmk..", ".kmkkmk.", "kmkkkkmk", "kmkkkkmk", "kkkkkkkk", "........"],
    ruin: ["........", ".k...k..", "kmk.kmk.", "kmk.kmkk", "kmk.kmkm", "kmkkkmkm", "kkkkkkkk", "........"],
    tower: ["..kkk...", ".kmmmk..", "..kmk...", "..kmk...", "..kkk...", "..kmk...", ".kmmmk..", ".kkkkk.."],
    crypt: ["...k....", "..kwk...", ".kwwwk..", "..kwk...", "..kwk...", ".kwwwk..", ".kwwwk..", "kkkkkkk."],
    lair: ["........", "..kkkk..", ".kwwwwk.", ".kwkkwk.", ".kwwwwk.", "..kwwk..", "kw.kk.wk", ".k....k."],
  };
  const SITE_PAL = { r: "#c03030", w: "#e8d8b0", m: "#9a9aa8" };
  const PARTY = ["..kk....", ".kssk.g.", ".kssk.gg", "kaaaak.g", ".kaak..k", ".kaak..k", ".k..k...", "kk..kk.."];
  const cache = new Map();

  function sprite(rows, pal) {
    const key = rows.join("") + JSON.stringify(pal);
    if (cache.has(key)) return cache.get(key);
    const c = document.createElement("canvas");
    c.width = rows[0].length; c.height = rows.length;
    const x = c.getContext("2d");
    const full = { k: "#0b0b12", e: "#0b0b12", ...pal };
    rows.forEach((row, y) => [...row].forEach((ch, i) => {
      if (ch === "." || !full[ch]) return;
      x.fillStyle = full[ch]; x.fillRect(i, y, 1, 1);
    }));
    cache.set(key, c);
    return c;
  }
  const hero = (cls, race) => sprite(HERO[cls] || HERO.fighter, { ...(HERO_PAL[cls] || {}), ...(RACE_PAL[race] || RACE_PAL.human) });
  const monster = (kind) => { const [arch, pal] = MON_KIND[kind] || MON_KIND.goblin; return sprite(MON[arch], pal); };
  const site = (kind) => sprite(SITE[kind] || SITE.dungeon, SITE_PAL);
  const party = () => sprite(PARTY, { s: "#f0c090", a: "#c03030", g: "#ffd23f" });

  function hash(x, y, s = 0) { let h = (x * 374761393 + y * 668265263 + s * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }

  const T = {
    p: ["#4f8f34", "#5ea43c", "#43792c"], f: ["#3f7f2c", "#1e5a24", "#2e8a34"], h: ["#5e8f3a", "#8a6a3a", "#b08a50"],
    m: ["#4a4a58", "#8a8a98", "#f0f0f8"], w: ["#2050b0", "#3a6ad0", "#7aa8f0"],
  };
  function tile(ctx, t, x, y, px, frame) {
    const P = (dx, dy, c, w = 1, h = 1) => { ctx.fillStyle = c; ctx.fillRect(x + dx * px, y + dy * px, w * px, h * px); };
    const [base, b2, b3] = T[t];
    P(0, 0, base, 8, 8);
    const gx = x / px / 8, gy = y / px / 8;
    if (t === "p") {
      for (let i = 0; i < 4; i++) P(Math.floor(hash(gx, gy, i) * 8), Math.floor(hash(gx, gy, i + 9) * 8), i % 2 ? b2 : b3);
      if (hash(gx, gy, 50) < 0.12) P(Math.floor(hash(gx, gy, 51) * 7), Math.floor(hash(gx, gy, 52) * 7), "#f4e04a");
    } else if (t === "f") {
      const ox = Math.floor(hash(gx, gy, 3) * 2);
      P(1 + ox, 1, b3, 4, 1); P(ox, 2, b3, 6, 2); P(ox, 4, b2, 6, 1); P(1 + ox, 5, b2, 4, 1); P(2 + ox, 6, "#6a4a20", 2, 2);
      P(1 + ox, 2, "#4fae44", 1, 1);
    } else if (t === "h") {
      P(1, 4, b2, 6, 3); P(2, 3, b3, 4, 1); P(2, 4, b3, 2, 1); P(1, 7, base, 6, 1);
    } else if (t === "m") {
      ctx.fillStyle = "#3a4a2e"; ctx.fillRect(x, y, 8 * px, 8 * px);
      P(3, 1, b2, 2, 1); P(2, 2, b2, 4, 2); P(1, 4, b2, 6, 2); P(0, 6, b2, 8, 2); P(4, 2, base, 2, 6); P(3, 1, b3, 2, 1); P(2, 2, b3, 1, 1);
    } else if (t === "w") {
      const s = (frame + Math.floor(hash(gx, gy, 7) * 8)) % 8;
      P(s, 2, b2, 2, 1); P((s + 4) % 8, 5, b2, 2, 1); if (hash(gx, gy, 8) < 0.2) P((s + 2) % 8, 3, b3, 1, 1);
    }
  }

  const BASE = { p: "#4f8f34", f: "#1e5a24", h: "#8a6a3a", m: "#9a9aa8", w: "#2050b0" };
  function drawMap(cv, s, frame) {
    const px = 3, ts = 8 * px, W = s.tiles[0].length, H = s.tiles.length, VW = Math.min(W, 30), VH = Math.min(H, 17);
    if (cv.width !== VW * ts) { cv.width = VW * ts; cv.height = VH * ts; }
    const ctx = cv.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    const cx = Math.max(0, Math.min(W - VW, s.pos[0] - (VW >> 1))), cy = Math.max(0, Math.min(H - VH, s.pos[1] - (VH >> 1)));
    const inView = (x, y) => x >= cx && x < cx + VW && y >= cy && y < cy + VH;
    const sx = (x) => (x - cx) * ts, sy = (y) => (y - cy) * ts;
    ctx.fillStyle = "#05060d"; ctx.fillRect(0, 0, cv.width, cv.height);
    for (let y = cy; y < cy + VH; y++) for (let x = cx; x < cx + VW; x++) {
      const t = s.tiles[y][x];
      if (t !== " ") tile(ctx, t, sx(x), sy(y), px, frame);
      else if (hash(x, y, 99) < 0.04) { ctx.fillStyle = "#1a1d33"; ctx.fillRect(sx(x) + ts / 2, sy(y) + ts / 2, px, px); }
    }
    ctx.fillStyle = "#ffd23f";
    s.path.forEach(([x, y], i) => { if (inView(x, y) && (i + frame) % 4 < 3) ctx.fillRect(sx(x) + ts / 2 - px, sy(y) + ts / 2 - px, px * 2, px * 2); });
    for (const l of s.locations) {
      if (!inView(l.x, l.y)) continue;
      ctx.drawImage(site(l.kind), sx(l.x), sy(l.y), ts, ts);
      if (l.deaths >= 3) { ctx.fillStyle = "#ff3030"; ctx.fillRect(sx(l.x) + ts - 2 * px, sy(l.y), 2 * px, 2 * px); }
    }
    ctx.drawImage(party(), sx(s.pos[0]), sy(s.pos[1]) + (frame % 2 ? 0 : -px), ts, ts);
    ctx.font = "10px 'Press Start 2P', monospace";
    ctx.textBaseline = "top";
    const rank = (l) => (l.id === s.dest_id ? 0 : l.id === s.loc_id ? 1 : l.kind === "town" ? 2 : 3);
    const placed = [];
    for (const l of s.locations.filter((l) => inView(l.x, l.y)).sort((a, b) => rank(a) - rank(b))) {
      const w = ctx.measureText(l.name).width;
      const lx = Math.max(2, Math.min(cv.width - w - 2, sx(l.x) + ts / 2 - w / 2));
      let ly = sy(l.y) + ts + 2;
      if (ly > cv.height - 12) ly = sy(l.y) - 13;
      const box = [lx - 4, ly - 3, lx + w + 4, ly + 13];
      if (placed.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
      placed.push(box);
      ctx.fillStyle = "rgba(0,0,0,0.75)"; ctx.fillRect(lx - 3, ly - 2, w + 6, 14);
      ctx.fillStyle = l.id === s.dest_id ? "#ffd23f" : l.kind === "town" ? "#ffffff" : "#c18cff";
      ctx.fillText(l.name, lx, ly);
    }
    const m = 2, mw = W * m, mh = H * m, mx = cv.width - mw - 6, my = 6;
    ctx.fillStyle = "rgba(0,0,0,0.8)"; ctx.fillRect(mx - 3, my - 3, mw + 6, mh + 6);
    s.tiles.forEach((row, y) => [...row].forEach((t, x) => { if (t !== " ") { ctx.fillStyle = BASE[t]; ctx.fillRect(mx + x * m, my + y * m, m, m); } }));
    for (const l of s.locations) if (l.kind === "town") { ctx.fillStyle = "#ffd23f"; ctx.fillRect(mx + l.x * m - 1, my + l.y * m - 1, m + 2, m + 2); }
    ctx.strokeStyle = "rgba(255,255,255,0.6)"; ctx.lineWidth = 1; ctx.strokeRect(mx + cx * m + 0.5, my + cy * m + 0.5, VW * m, VH * m);
    if (frame % 2) { ctx.fillStyle = "#ff3030"; ctx.fillRect(mx + s.pos[0] * m - 1, my + s.pos[1] * m - 1, m + 2, m + 2); }
  }

  const SCENE = {
    plains: ["#6ab0f0", "#4f8f34", "#43792c"], forest: ["#4a8ac0", "#2e6a2a", "#1e4a1e"], hills: ["#7ab8f0", "#8a7a40", "#6a5a30"],
    mountain: ["#8ab0d0", "#6a6a78", "#4a4a58"], water: ["#6ab0f0", "#c8b070", "#a08850"], dungeon: ["#1a1a24", "#3a3a48", "#2a2a36"],
    cave: ["#141018", "#3a3028", "#2a2018"], ruin: ["#5a6a8a", "#6a6a6a", "#4a4a4a"], tower: ["#3a3a6a", "#5a5a6a", "#3a3a4a"],
    crypt: ["#2a2a3a", "#3a4a3a", "#2a3a2a"], lair: ["#3a1a1a", "#5a3a2a", "#3a2418"], town: ["#6ab0f0", "#8a7a5a", "#6a5a40"],
  };
  const floaters = [];
  const lastHp = new Map();

  function drawBattle(cv, s, frame) {
    const W = 320, H = 180, P = 3;
    if (cv.width !== W * P) { cv.width = W * P; cv.height = H * P; }
    const ctx = cv.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    const [sky, ground, dark] = SCENE[s.scene] || SCENE.plains;
    const night = s.night;
    ctx.fillStyle = night ? "#0a0c20" : sky; ctx.fillRect(0, 0, cv.width, cv.height);
    for (let i = 0; i < 40; i++) {
      const sx = Math.floor(hash(i, 1) * W), sy = Math.floor(hash(i, 2) * 70);
      if (night) { ctx.fillStyle = "#fff"; ctx.fillRect(sx * P, sy * P, P, P); }
    }
    ctx.fillStyle = dark; ctx.fillRect(0, 80 * P, cv.width, 8 * P);
    for (let x = 0; x < W; x += 8) { const h = 4 + Math.floor(hash(x, 3) * 14); ctx.fillRect(x * P, (80 - h) * P, 8 * P, h * P); }
    ctx.fillStyle = ground; ctx.fillRect(0, 88 * P, cv.width, (H - 88) * P);
    ctx.fillStyle = dark;
    for (let i = 0; i < 60; i++) ctx.fillRect(Math.floor(hash(i, 4) * W) * P, (90 + Math.floor(hash(i, 5) * 88)) * P, 2 * P, P);

    const heroes = s.party, foes = s.combat.monsters;
    const place = (list, left) => list.map((e, i) => {
      const cols = list.length > (left ? 3 : 2) ? 2 : 1, col = i % cols, row = Math.floor(i / cols);
      const rows = Math.ceil(list.length / cols);
      const x = left ? 22 + col * 52 + (row % 2) * 14 : 196 + col * 54 - (row % 2) * 14;
      const y = 112 + row * (64 / Math.max(1, rows - 1 || 1)) * (rows > 1 ? 1 : 0) + (rows === 1 ? 30 : 0);
      return { e, x, y };
    });
    const draw = (img, x, y, scale, flip, alpha, flash) => {
      ctx.save(); ctx.globalAlpha = alpha;
      const w = img.width * scale * P, h = img.height * scale * P;
      ctx.translate(x * P + (flip ? w : 0), y * P - h); ctx.scale(flip ? -1 : 1, 1);
      ctx.drawImage(img, 0, 0, w, h);
      if (flash) { ctx.globalCompositeOperation = "source-atop"; ctx.fillStyle = "rgba(255,255,255,0.8)"; ctx.fillRect(0, 0, w, h); }
      ctx.restore();
    };
    const bar = (x, y, w, hp, max, col) => {
      ctx.fillStyle = "#000"; ctx.fillRect(x * P, y * P, w * P, 3 * P);
      ctx.fillStyle = col; ctx.fillRect(x * P + P / 2, y * P + P / 2, Math.max(0, (w - 1) * P * Math.max(0, hp) / Math.max(1, max)), 2 * P);
    };
    const hit = (key, hp, x, y) => {
      const prev = lastHp.get(key);
      lastHp.set(key, hp);
      if (prev !== undefined && hp !== prev) floaters.push({ x, y, text: (hp > prev ? "+" : "") + (hp - prev), good: hp > prev, t: 0 });
      return prev !== undefined && hp < prev;
    };
    ctx.font = `${3 * P * 2}px 'VT323', monospace`; ctx.textBaseline = "top"; ctx.textAlign = "center";
    for (const { e: h, x, y } of place(heroes, true)) {
      const down = h.condition === "down" || h.condition === "dead";
      const flash = hit("h" + h.id, h.hp, x + 18, y - 40);
      const bob = !down && (frame + h.id) % 2 ? -1 : 0;
      draw(hero(h.cls, h.race), x + (flash ? -2 : 0), y + bob, 4, false, down ? 0.35 : 1, flash);
      bar(x, y + 2, 44, h.hp, h.max_hp, h.hp / h.max_hp > 0.33 ? "#5ee27a" : "#ff5a5f");
      ctx.fillStyle = "#fff"; ctx.fillText(h.name.split(" ")[0], (x + 22) * P, (y + 6) * P);
    }
    for (const { e: m, x, y } of place(foes, false)) {
      if (m.hp <= 0 && !lastHp.has("m" + m.name)) continue;
      const dead = m.hp <= 0;
      const scale = m.boss ? 7 : 4;
      const flash = hit("m" + m.name, Math.max(0, m.hp), x + 6 * scale, y - 12 * scale - 4);
      draw(monster(m.kind), x - (m.boss ? 20 : 0) + (flash ? 2 : 0), y, scale, false, dead ? 0.15 : 1, flash);
      if (!dead) {
        bar(x - (m.boss ? 20 : 0), y + 2, 12 * scale, m.hp, m.max_hp, m.boss ? "#c18cff" : "#ff5a5f");
        ctx.fillStyle = m.boss ? "#c18cff" : "#fff";
        ctx.fillText(m.boss ? m.name.split(",")[0] : m.name, (x - (m.boss ? 20 : 0) + 6 * scale) * P, (y + 6) * P);
      }
    }
    for (let i = floaters.length - 1; i >= 0; i--) {
      const f = floaters[i]; f.t++;
      ctx.font = `${5 * P * 2}px 'VT323', monospace`;
      ctx.fillStyle = "#000"; ctx.fillText(f.text, f.x * P + P, (f.y - f.t * 3) * P + P);
      ctx.fillStyle = f.good ? "#5ee27a" : "#ffd23f"; ctx.fillText(f.text, f.x * P, (f.y - f.t * 3) * P);
      if (f.t > 6) floaters.splice(i, 1);
    }
    ctx.textAlign = "left";
    ctx.font = `${8 * 3}px 'Press Start 2P', monospace`;
    ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillRect(0, 0, cv.width, 12 * P);
    ctx.fillStyle = "#ffd23f"; ctx.fillText(`ROUND ${s.combat.round}  ·  ${s.combat.label}`.slice(0, 48), 4 * P, 2 * P);
  }
  function resetBattle() { lastHp.clear(); floaters.length = 0; }

  return { hero, monster, site, drawMap, drawBattle, resetBattle };
})();
