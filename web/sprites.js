// Hand-authored 12x12 pixel sprites + procedural 8x8 terrain, map and battle scenes.
// Letters map to palette slots; "." is transparent; k/e are outline/eyes.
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
    paladin: ["....gg......", "...kkkk.....", "..kmmmmk....", "..kmkkmk....", "..kmssmk..m.", "...kssk..kmk",
      ".kkwwwwkk.r.", "kgkwgwwkskr.", "kggkwwwk..r.", ".kkkwwwk....", "...kk.kk....", "..kkk.kkk..."],
    druid: ["b..b..b...g.", ".b.b.b...ggg", "..kaaak...g.", "..kahhak..r.", "..kssek...r.", "...kssk...r.",
      ".kkaaaakk.r.", "kakaAaaaksr.", "k.kaAaaak.r.", "..kaAaaak...", "..kAAAAAk...", "..kkk.kkk..."],
    monk: ["............", "...kkkk.....", "..kssssk....", "..ksesek....", "...kssk.....", ".kkaaaakk...",
      "ksaaAaaaask.", "kk.aAaaa.kk.", "...aAaaa....", "...kaaak....", "...kk.kk....", "..kkk.kkk..."],
    warlock: ["...kkkk.....", "..kAAAAk....", ".kAkkkkAk...", ".kAkxkxAk.x.", ".kAkkkkAkxxx", "..kAAAAk..x.",
      ".kaaAAaak.r.", "kakaAAaaksr.", "k.kaAAaak.r.", "..kaAAaak...", ".kAAAAAAAk..", ".kkkkkkkkk.."],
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
    paladin: { w: "#e8e8f0", g: "#f4c542", m: "#c0c8d8", r: "#7a4a20" },
    druid: { a: "#4a7a3a", A: "#2a4a22", g: "#6ad04a", b: "#a07a4a", r: "#7a5a30" },
    monk: { a: "#e08a2a", A: "#a05a10" },
    warlock: { a: "#3a1a4a", A: "#1a0a2a", x: "#8aff6a", r: "#5a3a5a" },
  };
  const RACE_PAL = {
    human: { s: "#f0c090", h: "#6a3a1a" }, elf: { s: "#f8dcb8", h: "#e8d070" }, dwarf: { s: "#e0a070", h: "#c05a20" },
    halfling: { s: "#f0b888", h: "#8a5a2a" }, orc: { s: "#6aa040", h: "#222222" }, gnome: { s: "#f8c8a0", h: "#e04040" },
    tiefling: { s: "#d04848", h: "#301030" }, dragonborn: { s: "#c89030", h: "#6a4a10" },
    "half-elf": { s: "#f4d0a8", h: "#4a2a10" }, goliath: { s: "#a8a8b8", h: "#3a3a48" }, aasimar: { s: "#fff0d8", h: "#f8f0a0" },
    lizardfolk: { s: "#5a9a5a", h: "#2a6a3a" }, triton: { s: "#7ac0d0", h: "#2a5a8a" }, catfolk: { s: "#e0a050", h: "#7a4a1a" },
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
    crab: ["............", "............", ".kk......kk.", "kwak....kawk", "kaak.xx.kaak", ".kk.kaak.kk.",
      "..kaaaaaak..", ".kaAaaaaAak.", "k.kaaaaaak.k", "k..kkkkkk..k", ".k.k.kk.k.k.", "............"],
    merfolk: ["...kkk....m.", "..ksssk..mmm", "..kxsxk...r.", "...ksk....r.", ".kksssskk.r.", "ks.kssk.skr.",
      "k..kaak...r.", "...kaaak....", "....kaaak...", ".....kaak...", "....kAkAk...", "...kA...Ak.."],
    serpent: ["......kkk...", ".....kaxak..", "....kaaaak..", "....kawwk...", "...kaak.....", "..kaak......",
      ".kaak..kkk..", ".kaak.kaaak.", "..kaakaAAaak", "...kaaAAaak.", "..kaaaaaak..", "..kkkkkkk..."],
    plant: ["....k.k.....", "...kak.k.k..", "..kaakakak..", ".kaAaaaaAak.", ".kaxaaaxaak.", "kaaaAAaaaaak",
      "kaAaaaaAaaak", ".kaaraaraak.", ".kaAaaaaAak.", "..kaak.kaak.", "..kAk...kAk.", ".kkk.....kkk"],
    golem: ["...kkkkk....", "..kaaaaak...", "..kaxaxak...", "..kaaaaak...", "kkkkaaakkkk.", "kaaakAkkaaak",
      "kaakaaaakaak", "kAakaAaakaAk", "kkkkaaaakkkk", "...kaakaak..", "...kaakaak..", "..kkkk.kkkk."],
    wyvern: ["k.........k.", "kak.....kak.", "kaak...kaak.", ".kaak.kaak..", "..kaakaak.kk", "...kaaaakxak",
      "...kaAaaaak.", "..kaaAAak...", ".kak.kaak...", "kak...kak...", "kk...kk.kk..", "......k....."],
    elemental: [".....a......", "....aak.....", "...kaAak....", "..kaAwAak...", "..kawxwak...", ".kaAxwxAak..",
      ".kaAwwwAak..", "kaAAwwwAAak.", "kaAAAwAAAak.", ".kaAAAAAak..", "..kaAAAak...", "...kkkkk...."],
    knight: ["..k....k....", "..kk..kk....", "...kmmk...m.", "..kmkkmk..m.", "..kmxxmk..m.", "...kmmk...m.",
      ".kkaAAakk.r.", "kmkaAAakkkr.", "kmkaAAak..k.", ".kkaAAak....", "...kmkmk....", "..kkk.kkk..."],
    hydra: ["k...k...k...", "xk.kxk.kxk..", "aak.aak.aak.", ".ak..ak..ak.", ".ak..ak..ak.", "..kaaaaaak..",
      ".kaaAaaAaak.", "kaaaaaaaaaak", "kaAaaaaaaAak", ".kaak..kaak.", ".kak....kak.", "kkk....kkk.."],
    turtle: ["............", "............", "............", "....kkkkk...", "...kAaAaAk..", "..kaAaAaAak.",
      ".kAaAaAaAaAk", "kxwkkkkkkkkk", "kaaak.kak.k.", ".kkk..kk....", "............", "............"],
    eye: ["..k.k.k.k...", "..x.x.x.x...", "..k.k.k.k...", "..kkkkkkk...", ".kaaaaaaak..", "kaaawwwaaak.",
      "kaawwxwwaak.", "kaaawwwaaak.", "kaaAkkkAaak.", ".kaawwwaak..", "..kaaaaak...", "...kkkkk...."],
    kraken: ["...kkkkk....", "..kaaaaak...", ".kaaaaaaak..", ".kaxaaaxak..", ".kaaaaaaak..", "..kaaaaak...",
      "kakakakakak.", "ka.ka.ka.ka.", "ka.ka.ka.kak", ".ka.ka.ka.k.", "..k..k..k...", "............"],
  };
  const MON_KIND = { goblin: ["humanoid", { a: "#5aa040", A: "#3a7020", b: "#8a5a2a", x: "#ff3030", m: "#b0b0b0", r: "#7a4a20" }] };
  const SITE = {
    town: ["........", ".kkkk...", "krrrrk..", "kwwwwkkk", "kwkwwkrr", "kwkwwkwk", "kkkkkkkk", "........"],
    dungeon: ["........", "..kkkk..", ".kmmmmk.", "kmmkkmmk", "kmkkkkmk", "kmkkkkmk", "kkkkkkkk", "........"],
    cave: ["........", "...kk...", "..kmmk..", ".kmkkmk.", "kmkkkkmk", "kmkkkkmk", "kkkkkkkk", "........"],
    ruin: ["........", ".k...k..", "kmk.kmk.", "kmk.kmkk", "kmk.kmkm", "kmkkkmkm", "kkkkkkkk", "........"],
    tower: ["..kkk...", ".kmmmk..", "..kmk...", "..kmk...", "..kkk...", "..kmk...", ".kmmmk..", ".kkkkk.."],
    crypt: ["...k....", "..kwk...", ".kwwwk..", "..kwk...", "..kwk...", ".kwwwk..", ".kwwwk..", "kkkkkkk."],
    lair: ["........", "..kkkk..", ".kwwwwk.", ".kwkkwk.", ".kwwwwk.", "..kwwk..", "kw.kk.wk", ".k....k."],
    temple: ["...kk...", "..kggk..", ".kkkkkk.", ".kmkmkk.", ".kmkmkm.", ".kmkmkm.", "kkkkkkkk", "........"],
    wreck: ["........", "...k....", "...kw...", "...kww..", "r..k....", "rrrrrrr.", ".rrrrr..", "........"],
    cove: ["........", "..kkkk..", ".kmmmmk.", "kmkkkkmk", "kmkkkkmk", "kmkbbkmk", "kkkkkkkk", "........"],
    pyramid: ["........", "...kk...", "..kggk..", "..kggk..", ".kggggk.", ".kggggk.", "kggggggk", "kkkkkkkk"],
    barrow: ["........", "........", "...kk...", "..kmmk..", ".kmkkmk.", "kmmkkmmk", "kkkkkkkk", "........"],
  };
  const SITE_PAL = { r: "#c03030", w: "#e8d8b0", m: "#9a9aa8", g: "#e0c060", b: "#2050b0" };
  const PARTY = ["..kk....", ".kssk.g.", ".kssk.gg", "kaaaak.g", ".kaak..k", ".kaak..k", ".k..k...", "kk..kk.."];
  const SHIP = ["...k....", "...kw...", "...kww..", "...kwww.", "g..k....", "rrrrrrrr", ".rrrrrr.", "..dddd.."];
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
  const monster = (kind, art, pal) => {
    if (art && MON[art]) return sprite(MON[art], pal || {});
    const [a, p] = MON_KIND[kind] || MON_KIND.goblin; return sprite(MON[a], p);
  };
  const site = (kind) => sprite(SITE[kind] || SITE.dungeon, SITE_PAL);
  const party = () => sprite(PARTY, { s: "#f0c090", a: "#c03030", g: "#ffd23f" });
  const ship = () => sprite(SHIP, { w: "#f0ece0", r: "#8a5a2a", d: "#5a3a1a", g: "#ffd23f" });

  function hash(x, y, s = 0) { let h = (x * 374761393 + y * 668265263 + s * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }

  // ---------- terrain ----------
  const T = {
    o: ["#123c7a", "#1a4a90", "#2a5aa8"], w: ["#2060b8", "#3a78d0", "#8ab8f0"], s: ["#d8c078", "#c8a860", "#ece0a8"],
    p: ["#4f8f34", "#5ea43c", "#43792c"], f: ["#3f7f2c", "#1e5a24", "#2e8a34"], j: ["#2a7a2a", "#1a5a1a", "#4ab040"],
    x: ["#4a5a3a", "#3a4a2a", "#6a7a4a"], d: ["#e0c070", "#c8a050", "#f0d890"], h: ["#5e8f3a", "#8a6a3a", "#b08a50"],
    m: ["#4a4a58", "#8a8a98", "#f0f0f8"], n: ["#e0e8f4", "#c4d0e4", "#ffffff"],
  };
  const WATER = (t) => t === "w" || t === "o";
  function tile(ctx, t, x, y, px, frame, gx, gy, nb) {
    const P = (dx, dy, c, w = 1, h = 1) => { ctx.fillStyle = c; ctx.fillRect(x + dx * px, y + dy * px, w * px, h * px); };
    const [base, b2, b3] = T[t] || T.p;
    P(0, 0, base, 8, 8);
    if (t === "p") {
      for (let i = 0; i < 4; i++) P(Math.floor(hash(gx, gy, i) * 8), Math.floor(hash(gx, gy, i + 9) * 8), i % 2 ? b2 : b3);
      if (hash(gx, gy, 50) < 0.12) P(Math.floor(hash(gx, gy, 51) * 7), Math.floor(hash(gx, gy, 52) * 7), "#f4e04a");
    } else if (t === "f") {
      const ox = Math.floor(hash(gx, gy, 3) * 2);
      P(1 + ox, 1, b3, 4, 1); P(ox, 2, b3, 6, 2); P(ox, 4, b2, 6, 1); P(1 + ox, 5, b2, 4, 1); P(2 + ox, 6, "#6a4a20", 2, 2);
      P(1 + ox, 2, "#4fae44", 1, 1);
    } else if (t === "j") {
      const ox = Math.floor(hash(gx, gy, 3) * 3);
      P(3 + ox % 2, 3, "#7a5a2a", 1, 5); P(1 + ox % 2, 1, b3, 5, 1); P(ox % 2, 2, b3, 2, 1); P(4 + ox % 2, 2, b3, 2, 1);
      P(6, 5, b2, 2, 2); P(0, 6, b2, 2, 2); if (hash(gx, gy, 4) < 0.3) P(2, 5, "#e04040");
    } else if (t === "x") {
      P(1, 2, "#3a5a6a", 3, 1); P(5, 5, "#3a5a6a", 2, 1); P(2, 4, b3, 1, 2); P(6, 1, b3, 1, 3); P(4, 6, b3, 1, 2);
      if (hash(gx, gy, 6) < 0.25) P(1, 5, "#c0d060");
    } else if (t === "d") {
      const ox = Math.floor(hash(gx, gy, 2) * 3);
      P(ox, 3, b3, 5, 1); P(ox + 1, 4, b2, 4, 1); P((ox + 4) % 6, 6, b3, 3, 1);
      if (hash(gx, gy, 5) < 0.06) { P(5, 3, "#3a8a3a", 1, 4); P(4, 4, "#3a8a3a"); P(6, 3, "#3a8a3a"); }
    } else if (t === "s") {
      for (let i = 0; i < 5; i++) P(Math.floor(hash(gx, gy, i) * 8), Math.floor(hash(gx, gy, i + 9) * 8), i % 2 ? b2 : b3);
    } else if (t === "h") {
      P(1, 4, b2, 6, 3); P(2, 3, b3, 4, 1); P(2, 4, b3, 2, 1); P(1, 7, base, 6, 1);
    } else if (t === "m") {
      ctx.fillStyle = "#3a4a2e"; ctx.fillRect(x, y, 8 * px, 8 * px);
      P(3, 1, b2, 2, 1); P(2, 2, b2, 4, 2); P(1, 4, b2, 6, 2); P(0, 6, b2, 8, 2); P(4, 2, base, 2, 6); P(3, 1, b3, 2, 1); P(2, 2, b3, 1, 1);
    } else if (t === "n") {
      if (hash(gx, gy, 7) < 0.3) { P(2, 3, "#6a7a8a", 4, 1); P(3, 2, "#8a9aaa", 2, 1); P(3, 2, b3, 1, 1); }
      if ((frame + Math.floor(hash(gx, gy, 8) * 20)) % 20 === 0) P(Math.floor(hash(gx, gy, 9) * 8), Math.floor(hash(gx, gy, 10) * 8), "#fff");
      P(Math.floor(hash(gx, gy, 11) * 7), Math.floor(hash(gx, gy, 12) * 7), b2);
    } else if (WATER(t)) {
      const s = (frame + Math.floor(hash(gx, gy, 7) * 8)) % 8;
      P(s, 2, b2, 2, 1); P((s + 4) % 8, 5, b2, 2, 1); if (hash(gx, gy, 8) < 0.2) P((s + 2) % 8, 3, b3, 1, 1);
      if (nb) {  // foam where the sea meets land
        const f = (frame >> 1) % 2 ? "#e8f4ff" : "#b8d8f8";
        if (nb.n) P(0, 0, f, 8, 1); if (nb.s) P(0, 7, f, 8, 1); if (nb.w) P(0, 0, f, 1, 8); if (nb.e) P(7, 0, f, 1, 8);
        if (nb.n && frame % 3 === 0) P(Math.floor(hash(gx, gy, frame) * 8), 1, f);
      }
    }
  }

  const BASE = { o: "#123c7a", w: "#2a62b8", s: "#d8c078", p: "#4f8f34", f: "#1e5a24", j: "#2a7a2a", x: "#4a5a3a", d: "#e0c070",
    h: "#8a6a3a", m: "#9a9aa8", n: "#e8eef8" };

  function weatherFor(s) {
    const mods = (s.modifiers || []).map((m) => m.name);
    if (mods.some((n) => /Storm|Tempest|Ghost Fleet/.test(n))) return "storm";
    if (s.terrain === "tundra" || (s.pos && s.pos[1] < -60)) return "snow";
    if ((s.terrain === "jungle" || s.terrain === "swamp") && Math.floor(s.day / 2) % 3 === 0) return "rain";
    if (s.at_sea && s.day % 5 === 0) return "rain";
    return null;
  }
  function weather(ctx, W, H, kind, frame, unit) {
    if (!kind) return;
    if (kind === "snow") {
      ctx.fillStyle = "rgba(255,255,255,0.85)";
      for (let i = 0; i < 70; i++) {
        const x = (hash(i, 1) * W + Math.sin((frame + i * 7) / 6) * unit * 2) % W, y = (hash(i, 2) * H + frame * unit * 0.6 * (0.5 + hash(i, 3))) % H;
        ctx.fillRect(x, y, unit, unit);
      }
    } else {
      const n = kind === "storm" ? 120 : 60;
      ctx.strokeStyle = kind === "storm" ? "rgba(200,220,255,0.55)" : "rgba(170,200,255,0.4)";
      ctx.lineWidth = Math.max(1, unit / 2);
      ctx.beginPath();
      for (let i = 0; i < n; i++) {
        const x = (hash(i, 4) * W + frame * unit * 2) % W, y = (hash(i, 5) * H + frame * unit * 5 * (0.6 + hash(i, 6))) % H;
        ctx.moveTo(x, y); ctx.lineTo(x - unit * 2, y + unit * 5);
      }
      ctx.stroke();
      if (kind === "storm" && frame % 47 < 2) { ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.fillRect(0, 0, W, H); }
    }
  }
  function lighting(ctx, W, H, cx, cy, night, frame) {
    if (!night) return;
    const flick = 1 + Math.sin(frame / 2) * 0.03;
    const g = ctx.createRadialGradient(cx, cy, 10, cx, cy, Math.max(W, H) * 0.45 * flick);
    g.addColorStop(0, "rgba(255,190,90,0.10)"); g.addColorStop(0.25, "rgba(10,14,48,0.25)"); g.addColorStop(1, "rgba(4,6,24,0.72)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
  function clouds(ctx, W, H, frame, night) {
    if (night) return;
    ctx.fillStyle = "rgba(0,0,0,0.10)";
    for (let i = 0; i < 4; i++) {
      const cx = ((hash(i, 30) * W * 1.5 + frame * (1 + i * 0.4)) % (W * 1.5)) - W * 0.25, cy = hash(i, 31) * H;
      ctx.beginPath(); ctx.ellipse(cx, cy, W * 0.14, H * 0.07, 0, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(cx + W * 0.08, cy - H * 0.03, W * 0.1, H * 0.06, 0, 0, Math.PI * 2); ctx.fill();
    }
  }

  // ---------- local map (follows the party) ----------
  function drawMap(cv, s, frame) {
    const px = 3, ts = 8 * px, VW = 32, VH = 18;
    if (cv.width !== VW * ts) { cv.width = VW * ts; cv.height = VH * ts; }
    const ctx = cv.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    const [ox, oy] = s.origin, rows = s.tiles, TW = rows[0].length, TH = rows.length;
    const at = (x, y) => { const r = rows[y - oy]; return r ? (r[x - ox] || " ") : " "; };
    const cx = s.pos[0] - (VW >> 1), cy = s.pos[1] - (VH >> 1);
    const inView = (x, y) => x >= cx && x < cx + VW && y >= cy && y < cy + VH;
    const sx = (x) => (x - cx) * ts, sy = (y) => (y - cy) * ts;
    ctx.fillStyle = "#05060d"; ctx.fillRect(0, 0, cv.width, cv.height);
    for (let y = cy; y < cy + VH; y++) for (let x = cx; x < cx + VW; x++) {
      const t = at(x, y);
      if (t !== " ") {
        let nb = null;
        if (WATER(t)) {
          const L = (a) => a !== " " && !WATER(a);
          nb = { n: L(at(x, y - 1)), s: L(at(x, y + 1)), w: L(at(x - 1, y)), e: L(at(x + 1, y)) };
        }
        tile(ctx, t, sx(x), sy(y), px, frame, x, y, nb);
      } else if (hash(x, y, 99) < 0.04) { ctx.fillStyle = "#1a1d33"; ctx.fillRect(sx(x) + ts / 2, sy(y) + ts / 2, px, px); }
    }
    ctx.fillStyle = "#ffd23f";
    s.path.forEach(([x, y], i) => { if (inView(x, y) && (i + frame) % 4 < 3) ctx.fillRect(sx(x) + ts / 2 - px, sy(y) + ts / 2 - px, px * 2, px * 2); });
    if (s.dest_pos && inView(...s.dest_pos) && !s.dest_id) {
      ctx.strokeStyle = frame % 2 ? "#ffd23f" : "#ff5a5f"; ctx.lineWidth = px;
      ctx.strokeRect(sx(s.dest_pos[0]) + px, sy(s.dest_pos[1]) + px, ts - 2 * px, ts - 2 * px);
    }
    for (const l of s.locations) {
      if (!inView(l.x, l.y)) continue;
      ctx.drawImage(site(l.kind), sx(l.x), sy(l.y), ts, ts);
      if (l.port) { ctx.fillStyle = "#5aa9ff"; ctx.fillRect(sx(l.x) + ts - 3 * px, sy(l.y) + ts - 3 * px, 2 * px, 2 * px); }
      if (l.deaths >= 3) { ctx.fillStyle = "#ff3030"; ctx.fillRect(sx(l.x) + ts - 2 * px, sy(l.y), 2 * px, 2 * px); }
    }
    clouds(ctx, cv.width, cv.height, frame, s.night);
    const bob = frame % 2 ? 0 : -px;
    if (s.at_sea) {
      ctx.fillStyle = "rgba(255,255,255,0.5)";
      for (let i = 1; i < 4; i++) ctx.fillRect(sx(s.pos[0]) - i * px * 2, sy(s.pos[1]) + ts - px * 2 + (i % 2) * px, px * 2, px);
      ctx.drawImage(ship(), sx(s.pos[0]), sy(s.pos[1]) + bob, ts, ts);
    } else {
      ctx.drawImage(party(), sx(s.pos[0]), sy(s.pos[1]) + bob, ts, ts);
    }
    lighting(ctx, cv.width, cv.height, sx(s.pos[0]) + ts / 2, sy(s.pos[1]) + ts / 2, s.night, frame);
    weather(ctx, cv.width, cv.height, weatherFor(s), frame, px);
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
    // minimap of the loaded window
    const m = 2, mw = TW * m, mh = TH * m, mx = cv.width - mw - 6, my = 6;
    ctx.fillStyle = "rgba(0,0,0,0.8)"; ctx.fillRect(mx - 3, my - 3, mw + 6, mh + 6);
    rows.forEach((row, y) => [...row].forEach((t, x) => { if (t !== " ") { ctx.fillStyle = BASE[t] || "#444"; ctx.fillRect(mx + x * m, my + y * m, m, m); } }));
    ctx.strokeStyle = "rgba(255,255,255,0.6)"; ctx.lineWidth = 1; ctx.strokeRect(mx + (cx - ox) * m + 0.5, my + (cy - oy) * m + 0.5, VW * m, VH * m);
    if (frame % 2) { ctx.fillStyle = "#ff3030"; ctx.fillRect(mx + (s.pos[0] - ox) * m - 1, my + (s.pos[1] - oy) * m - 1, m + 2, m + 2); }
    if (s.region) { ctx.fillStyle = "rgba(0,0,0,0.7)"; ctx.fillRect(6, 6, 150, 18); ctx.fillStyle = "#ff8a5a"; ctx.fillText(`DANGER ${"▲".repeat(s.region)}`, 10, 10); }
  }

  // ---------- world map (everything ever seen) ----------
  function drawWorld(cv, w, s, frame, opts = {}) {
    const ctx = cv.getContext("2d");
    const keys = Object.keys(w.chunks || {});
    if (!keys.length) return;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const k of keys) { const [cx, cy] = k.split(",").map(Number); x0 = Math.min(x0, cx * w.cw); y0 = Math.min(y0, cy * w.ch); x1 = Math.max(x1, (cx + 1) * w.cw); y1 = Math.max(y1, (cy + 1) * w.ch); }
    const pad = 4; x0 -= pad; y0 -= pad; x1 += pad; y1 += pad;
    const box = cv.parentElement.getBoundingClientRect();
    const Wpx = Math.max(200, Math.floor(box.width)), Hpx = Math.max(150, Math.floor(box.height));
    const cell = Math.max(1, Math.min(8, Math.floor(Math.min(Wpx / (x1 - x0), Hpx / (y1 - y0)))));
    const W = (x1 - x0) * cell, H = (y1 - y0) * cell;
    if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; drawWorld.base = null; }
    if (!drawWorld.base || drawWorld.version !== w.version) {
      const b = document.createElement("canvas"); b.width = W; b.height = H;
      const bx = b.getContext("2d");
      bx.fillStyle = "#04050b"; bx.fillRect(0, 0, W, H);
      for (const k of keys) {
        const [cx, cy] = k.split(",").map(Number), rows = w.chunks[k];
        rows.forEach((row, j) => { for (let i = 0; i < row.length; i++) { const t = row[i]; if (t === " ") continue;
          bx.fillStyle = BASE[t] || "#333"; bx.fillRect((cx * w.cw + i - x0) * cell, (cy * w.ch + j - y0) * cell, cell, cell); } });
      }
      drawWorld.base = b; drawWorld.version = w.version;
    }
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(drawWorld.base, 0, 0);
    const X = (x) => (x - x0) * cell + cell / 2, Y = (y) => (y - y0) * cell + cell / 2;
    if (s && s.path && s.path.length) {
      ctx.strokeStyle = "rgba(255,210,63,0.9)"; ctx.lineWidth = Math.max(1, cell / 2); ctx.setLineDash([cell * 2, cell]);
      ctx.beginPath(); ctx.moveTo(X(s.pos[0]), Y(s.pos[1])); s.path.forEach(([x, y]) => ctx.lineTo(X(x), Y(y))); ctx.stroke(); ctx.setLineDash([]);
    }
    const fs = Math.max(8, Math.min(12, cell * 3));
    ctx.font = `${fs}px 'Press Start 2P', monospace`; ctx.textBaseline = "middle"; ctx.textAlign = "center";
    const placed = [];
    const fits = (b) => !placed.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]);
    const lands = (w.landmasses || []).slice().sort((a, b) => b.size - a.size);
    for (const m of lands) {
      const label = m.name.toUpperCase(), tw = ctx.measureText(label).width;
      let bx = X(m.center[0]), by = Y(m.center[1]), box = null;
      for (const dy of [0, -fs * 1.8, fs * 1.8, -fs * 3.6, fs * 3.6]) {
        const b = [bx - tw / 2 - 4, by + dy - fs, bx + tw / 2 + 4, by + dy + fs * 0.6];
        if (fits(b)) { box = b; by += dy; break; }
      }
      if (!box) continue;
      placed.push(box);
      ctx.fillStyle = "rgba(0,0,0,0.55)"; ctx.fillRect(box[0], box[1], box[2] - box[0], box[3] - box[1]);
      ctx.fillStyle = m.kind === "continent" ? "#ffd23f" : "#9ef0ff"; ctx.fillText(label, bx, by - fs / 5);
    }
    ctx.font = `${Math.max(14, cell * 3)}px 'VT323', monospace`;
    const lost = new Set((w.relics || []).filter((r) => r.where).map((r) => r.where));
    for (const l of w.locations || []) {
      const big = l.kind === "town";
      const r = Math.max(2, cell * (big ? 1.4 : 0.9));
      ctx.fillStyle = big ? (l.port ? "#5aa9ff" : "#ffffff") : l.deaths >= 3 ? "#ff5a5f" : "#c18cff";
      ctx.fillRect(X(l.x) - r, Y(l.y) - r, r * 2, r * 2);
      if (lost.has(l.id) && frame % 2) { ctx.strokeStyle = "#ffd23f"; ctx.lineWidth = 2; ctx.strokeRect(X(l.x) - r - 3, Y(l.y) - r - 3, r * 2 + 6, r * 2 + 6); }
      if (big && cell >= 3) {
        const tw = ctx.measureText(l.name).width, b = [X(l.x) - tw / 2 - 2, Y(l.y) + r + 1, X(l.x) + tw / 2 + 2, Y(l.y) + r + 15];
        if (fits(b)) { placed.push(b); ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillRect(b[0], b[1], tw + 4, 14); ctx.fillStyle = "#fff"; ctx.fillText(l.name, X(l.x), Y(l.y) + r + 8); }
      }
    }
    if (s) {
      const r = Math.max(4, cell * 2) + (frame % 4);
      ctx.strokeStyle = "#ff3030"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(X(s.pos[0]), Y(s.pos[1]), r, 0, Math.PI * 2); ctx.stroke();
      ctx.drawImage(s.at_sea ? ship() : party(), X(s.pos[0]) - 8, Y(s.pos[1]) - 8, 16, 16);
    }
    // compass
    const cxp = W - 40, cyp = 40;
    ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.beginPath(); ctx.arc(cxp, cyp, 26, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#ffd23f"; ctx.font = "12px 'Press Start 2P', monospace"; ctx.fillText("N", cxp, cyp - 14);
    ctx.fillStyle = "#c8c8d8"; ctx.fillText("S", cxp, cyp + 15); ctx.fillText("W", cxp - 15, cyp + 1); ctx.fillText("E", cxp + 15, cyp + 1);
    ctx.textAlign = "left";
  }

  // ---------- battle ----------
  const SCENE = {
    plains: ["#6ab0f0", "#4f8f34", "#43792c", "hills"], forest: ["#4a8ac0", "#2e6a2a", "#1e4a1e", "trees"], hills: ["#7ab8f0", "#8a7a40", "#6a5a30", "hills"],
    mountain: ["#8ab0d0", "#6a6a78", "#4a4a58", "peaks"], coast: ["#7ac0f0", "#d8c078", "#b8a058", "waves"], jungle: ["#5ab0a0", "#2a6a2a", "#1a4a1a", "palms"],
    swamp: ["#6a8a7a", "#4a5a3a", "#2a3a2a", "reeds"], desert: ["#f0c890", "#e0c070", "#c8a050", "dunes"], tundra: ["#b8d0e8", "#e8eef8", "#b8c8dc", "peaks"],
    sea: ["#6ab0f0", "#8a5a2a", "#5a3a1a", "deck"], "deep sea": ["#4a80c0", "#8a5a2a", "#5a3a1a", "deck"],
    dungeon: ["#1a1a24", "#3a3a48", "#2a2a36", "bricks"], cave: ["#141018", "#3a3028", "#2a2018", "stalag"], ruin: ["#5a6a8a", "#6a6a6a", "#4a4a4a", "pillars"],
    tower: ["#3a3a6a", "#5a5a6a", "#3a3a4a", "bricks"], crypt: ["#2a2a3a", "#3a4a3a", "#2a3a2a", "bricks"], lair: ["#3a1a1a", "#5a3a2a", "#3a2418", "stalag"],
    town: ["#6ab0f0", "#8a7a5a", "#6a5a40", "roofs"], temple: ["#2a4a3a", "#5a6a4a", "#3a4a2a", "pillars"], wreck: ["#3a5a7a", "#6a5a3a", "#3a2a1a", "ribs"],
    cove: ["#1a2a3a", "#4a4a3a", "#2a2a24", "stalag"], pyramid: ["#3a2a1a", "#a08050", "#6a5030", "bricks"], barrow: ["#2a3020", "#4a4a3a", "#2a2a20", "stalag"],
  };
  const floaters = [];
  const lastHp = new Map();
  let anims = [], lastRound = -1, shake = 0, bannerUntil = 0;
  const posOf = new Map();

  function backdrop(ctx, W, H, P, scene, night, frame) {
    const [sky, ground, dark, kind] = SCENE[scene] || SCENE.plains;
    const indoor = ["bricks", "stalag", "ribs"].includes(kind);
    ctx.fillStyle = night && !indoor ? "#0a0c20" : sky; ctx.fillRect(0, 0, W * P, H * P);
    if (night && !indoor) for (let i = 0; i < 40; i++) { ctx.fillStyle = "#fff"; ctx.fillRect(Math.floor(hash(i, 1) * W) * P, Math.floor(hash(i, 2) * 70) * P, P, P); }
    ctx.fillStyle = dark;
    if (kind === "deck") {
      for (let x = 0; x < W; x += 2) { const h = 3 + Math.sin((x + frame * 2) / 9) * 2; ctx.fillStyle = (x / 2) % 2 ? "#2a5aa8" : "#3a6ad0"; ctx.fillRect(x * P, (72 - h) * P, 2 * P, (h + 16) * P); }
      ctx.fillStyle = "#5a3a1a"; ctx.fillRect(0, 84 * P, W * P, 4 * P);
      for (let x = 0; x < W; x += 16) ctx.fillRect(x * P, 76 * P, 2 * P, 10 * P);
      ctx.fillStyle = ground; ctx.fillRect(0, 88 * P, W * P, (H - 88) * P);
      ctx.fillStyle = dark; for (let y = 92; y < H; y += 8) ctx.fillRect(0, y * P, W * P, P);
      ctx.fillStyle = "#6a4a2a"; ctx.fillRect(150 * P, 0, 5 * P, 88 * P);
      ctx.fillStyle = "#f0ece0"; ctx.fillRect(120 * P, 6 * P, 30 * P, 40 * P); ctx.fillRect(155 * P, 10 * P, 26 * P, 34 * P);
      return;
    }
    if (indoor) {
      ctx.fillStyle = ground;
      for (let y = 0; y < 88; y += 8) for (let x = (y / 8) % 2 ? -8 : 0; x < W; x += 16) { ctx.fillRect(x * P + P, y * P + P, 14 * P, 6 * P); }
      if (kind === "stalag") for (let x = 0; x < W; x += 14) { const h = 6 + Math.floor(hash(x, 7) * 16); ctx.fillStyle = dark; ctx.beginPath(); ctx.moveTo(x * P, 0); ctx.lineTo((x + 7) * P, h * P); ctx.lineTo((x + 14) * P, 0); ctx.fill(); }
      for (const tx of [40, 160, 280]) { ctx.fillStyle = "#5a3a1a"; ctx.fillRect(tx * P, 40 * P, 2 * P, 10 * P); ctx.fillStyle = frame % 2 ? "#ffb030" : "#ff7020"; ctx.fillRect((tx - 1) * P, (36 - (frame % 3)) * P, 4 * P, 5 * P); }
      ctx.fillStyle = dark; ctx.fillRect(0, 88 * P, W * P, (H - 88) * P);
      ctx.fillStyle = ground; for (let i = 0; i < 50; i++) ctx.fillRect(Math.floor(hash(i, 4) * W) * P, (90 + Math.floor(hash(i, 5) * 88)) * P, 3 * P, P);
      return;
    }
    ctx.fillStyle = dark; ctx.fillRect(0, 80 * P, W * P, 8 * P);
    for (let x = 0; x < W; x += 8) {
      let h = 4 + Math.floor(hash(x, 3) * 14);
      if (kind === "peaks") h = 10 + Math.floor(hash(x, 3) * 30);
      if (kind === "dunes") h = 6 + Math.round(Math.sin(x / 20) * 5 + 5);
      ctx.fillRect(x * P, (80 - h) * P, 8 * P, h * P);
      if (kind === "trees" || kind === "palms") { ctx.fillRect((x + 3) * P, (80 - h - 10) * P, 2 * P, 10 * P); ctx.beginPath(); ctx.arc((x + 4) * P, (80 - h - 12) * P, 5 * P, 0, Math.PI * 2); ctx.fill(); }
      if (kind === "peaks" && h > 22) { ctx.fillStyle = "#f0f0f8"; ctx.fillRect(x * P, (80 - h) * P, 8 * P, 3 * P); ctx.fillStyle = dark; }
    }
    if (kind === "waves") for (let x = 0; x < W; x += 2) { ctx.fillStyle = "#3a78d0"; ctx.fillRect(x * P, (76 + Math.sin((x + frame * 3) / 7) * 2) * P, 2 * P, 6 * P); }
    ctx.fillStyle = ground; ctx.fillRect(0, 88 * P, W * P, (H - 88) * P);
    ctx.fillStyle = dark;
    for (let i = 0; i < 60; i++) ctx.fillRect(Math.floor(hash(i, 4) * W) * P, (90 + Math.floor(hash(i, 5) * 88)) * P, 2 * P, P);
    if (kind === "reeds") for (let i = 0; i < 30; i++) { ctx.fillStyle = "#6a7a3a"; ctx.fillRect(Math.floor(hash(i, 8) * W) * P, (88 + Math.floor(hash(i, 9) * 80)) * P, P, 6 * P); }
  }

  const FX_COL = { hit: "#ffffff", crit: "#ffd23f", spell: "#c18cff", aoe: "#ff8a3a", heal: "#5ee27a", buff: "#ffd23f", breath: "#ff5a20",
    fear: "#a060ff", summon: "#808080", dot: "#9adf4a", kill: "#ff3030", down: "#ff3030", miss: "#7a80a8", rise: "#ffd23f" };

  function drawBattle(cv, s, frame) {
    const W = 320, H = 180, P = 3;
    if (cv.width !== W * P) { cv.width = W * P; cv.height = H * P; }
    const ctx = cv.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    const c = s.combat;
    if (c.round !== lastRound) {
      lastRound = c.round;
      anims = (c.fx || []).slice(-10).map((f, i) => ({ ...f, start: frame + i * 2 }));
      if (anims.some((a) => a.k === "crit" || a.k === "breath")) shake = 4;
      if (c.boss_intro && c.round <= 1) bannerUntil = frame + 24;
    }
    ctx.save();
    if (shake > 0) { ctx.translate((hash(frame, 1) - 0.5) * 4 * P, (hash(frame, 2) - 0.5) * 4 * P); shake--; }
    backdrop(ctx, W, H, P, s.scene, s.night, frame);
    const heroes = s.party, foes = c.monsters;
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
    const lunge = (name) => { const a = anims.find((a) => a.a === name && frame - a.start >= 0 && frame - a.start < 3 && ["hit", "crit", "spell", "aoe"].includes(a.k)); return a ? 1 : 0; };
    const condIcons = (conds, x, y) => {
      const ic = { poisoned: "#9adf4a", burning: "#ff7a20", stunned: "#ffd23f", petrified: "#a0a0a8", frightened: "#a060ff", restrained: "#c08040", fury: "#ff3030" };
      Object.keys(conds || {}).forEach((k, i) => { ctx.fillStyle = ic[k] || "#fff"; ctx.fillRect((x + i * 5) * P, y * P, 4 * P, 4 * P); });
    };
    ctx.font = `${3 * P * 2}px 'VT323', monospace`; ctx.textBaseline = "top"; ctx.textAlign = "center";
    posOf.clear();
    for (const { e: h, x, y } of place(heroes, true)) {
      const down = h.condition === "down" || h.condition === "dead";
      const flash = hit("h" + h.id, h.hp, x + 18, y - 40);
      const bob = !down && (frame + h.id) % 2 ? -1 : 0;
      const lx = lunge(h.name) * 8;
      draw(hero(h.cls, h.race), x + lx + (flash ? -2 : 0), y + bob, 4, false, down ? 0.35 : 1, flash);
      posOf.set(h.name, [x + 24, y - 24]);
      bar(x, y + 2, 44, h.hp, h.max_hp, h.hp / h.max_hp > 0.33 ? "#5ee27a" : "#ff5a5f");
      condIcons(h.conds, x, y - 54);
      ctx.fillStyle = "#fff"; ctx.fillText(h.name.split(" ")[0], (x + 22) * P, (y + 6) * P);
    }
    for (const { e: m, x, y } of place(foes, false)) {
      const key = "m" + (m.id ?? m.name);
      if (m.hp <= 0 && !lastHp.has(key)) continue;
      const dead = m.hp <= 0;
      const scale = m.boss ? 7 : 4;
      const bx = x - (m.boss ? 20 : 0);
      const flash = hit(key, Math.max(0, m.hp), bx + 6 * scale, y - 12 * scale - 4);
      const lx = lunge(m.name) * -8;
      draw(monster(m.kind, m.art, m.pal), bx + lx + (flash ? 2 : 0), y + (dead ? 4 : 0), scale, false, dead ? 0.15 : 1, flash);
      posOf.set(m.name, [bx + 6 * scale, y - 6 * scale]);
      if (!dead) {
        bar(bx, y + 2, 12 * scale, m.hp, m.max_hp, m.boss ? "#c18cff" : "#ff5a5f");
        condIcons(m.conds, bx, y - 12 * scale - 6);
        ctx.fillStyle = m.boss ? "#c18cff" : "#fff";
        ctx.fillText(m.boss ? m.name.split(",")[0] : m.name, (bx + 6 * scale) * P, (y + 6) * P);
      }
    }
    // spell bolts, heals, breath
    for (const a of anims) {
      const t = frame - a.start;
      if (t < 0 || t > 5) continue;
      const from = posOf.get(a.a), to = posOf.get(a.t) || from;
      if (!from) continue;
      const col = FX_COL[a.k] || "#fff";
      if (["spell", "aoe"].includes(a.k) && to) {
        const k = Math.min(1, t / 3), px = from[0] + (to[0] - from[0]) * k, py = from[1] + (to[1] - from[1]) * k;
        ctx.fillStyle = col; ctx.fillRect((px - 2) * P, (py - 2) * P, 5 * P, 5 * P);
        if (t >= 3) { ctx.globalAlpha = 0.6; ctx.beginPath(); ctx.arc(to[0] * P, to[1] * P, (6 + t * 3) * P, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1; }
      } else if (a.k === "heal" || a.k === "buff" || a.k === "rise") {
        ctx.fillStyle = col; for (let i = 0; i < 6; i++) ctx.fillRect((to[0] - 10 + hash(i, a.start) * 20) * P, (to[1] + 10 - t * 4 - hash(i, 3) * 10) * P, 2 * P, 2 * P);
      } else if (a.k === "breath" && to) {
        ctx.globalAlpha = 0.55; ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(from[0] * P, from[1] * P);
        ctx.lineTo((to[0] - 14) * P, (to[1] - 14 - t * 2) * P); ctx.lineTo((to[0] - 14) * P, (to[1] + 14 + t * 2) * P); ctx.fill(); ctx.globalAlpha = 1;
      } else if (a.k === "fear" || a.k === "summon") {
        ctx.strokeStyle = col; ctx.lineWidth = P; ctx.beginPath(); ctx.arc(from[0] * P, from[1] * P, (8 + t * 6) * P, 0, Math.PI * 2); ctx.stroke();
      } else if (a.k === "miss" && to && t < 3) {
        ctx.fillStyle = col; ctx.fillText("miss", to[0] * P, (to[1] - 20 - t * 2) * P);
      } else if (a.k === "kill" && to && t < 4) {
        ctx.fillStyle = "#fff"; ctx.font = `${8 * P}px 'VT323', monospace`; ctx.fillText("☠", to[0] * P, (to[1] - 6 - t * 3) * P);
        ctx.font = `${3 * P * 2}px 'VT323', monospace`;
      }
    }
    for (let i = floaters.length - 1; i >= 0; i--) {
      const f = floaters[i]; f.t++;
      ctx.font = `${5 * P * 2}px 'VT323', monospace`;
      ctx.fillStyle = "#000"; ctx.fillText(f.text, f.x * P + P, (f.y - f.t * 3) * P + P);
      ctx.fillStyle = f.good ? "#5ee27a" : "#ffd23f"; ctx.fillText(f.text, f.x * P, (f.y - f.t * 3) * P);
      if (f.t > 8) floaters.splice(i, 1);
    }
    if (anims.some((a) => a.k === "crit" && frame - a.start === 0)) { ctx.fillStyle = "rgba(255,255,255,0.25)"; ctx.fillRect(0, 0, W * P, H * P); }
    if (s.night && !["dungeon", "cave", "crypt", "tower", "lair", "pyramid", "barrow", "cove", "wreck"].includes(s.scene)) { ctx.fillStyle = "rgba(10,12,40,0.3)"; ctx.fillRect(0, 0, W * P, H * P); }
    weather(ctx, W * P, H * P, weatherFor(s), frame, P);
    ctx.restore();
    ctx.textAlign = "left";
    ctx.font = `${8 * 3}px 'Press Start 2P', monospace`;
    ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillRect(0, 0, cv.width, 12 * P);
    ctx.fillStyle = "#ffd23f"; ctx.fillText(`ROUND ${c.round}  ·  ${c.label}`.slice(0, 48), 4 * P, 2 * P);
    if (c.boss_intro && frame < bannerUntil) {
      const b = c.boss_intro, a = Math.min(1, (bannerUntil - frame) / 6);
      ctx.globalAlpha = a; ctx.fillStyle = "rgba(0,0,0,0.75)"; ctx.fillRect(0, 60 * P, cv.width, 44 * P);
      ctx.textAlign = "center"; ctx.fillStyle = "#ff5a5f"; ctx.font = `${10 * P}px 'Press Start 2P', monospace`;
      ctx.fillText(frame % 2 ? "⚠ BOSS ⚠" : "  BOSS  ", cv.width / 2, 66 * P);
      ctx.fillStyle = "#ffd23f"; ctx.font = `${7 * P}px 'Press Start 2P', monospace`;
      ctx.fillText(`${b.name.split(",")[0]} · L${b.level} ${b.kind}`.slice(0, 34), cv.width / 2, 86 * P);
      ctx.textAlign = "left"; ctx.globalAlpha = 1;
    }
  }
  function resetBattle() { lastHp.clear(); floaters.length = 0; anims = []; lastRound = -1; }

  // a quiet camp scene for the battle view when nobody is fighting
  function drawCamp(cv, s, frame) {
    const W = 320, H = 180, P = 3;
    if (cv.width !== W * P) { cv.width = W * P; cv.height = H * P; }
    const ctx = cv.getContext("2d"); ctx.imageSmoothingEnabled = false;
    backdrop(ctx, W, H, P, s.scene in SCENE ? s.scene : s.terrain, true, frame);
    const fx = 160, fy = 140;
    ctx.fillStyle = "#5a3a1a"; ctx.fillRect((fx - 8) * P, fy * P, 16 * P, 3 * P);
    for (let i = 0; i < 5; i++) { ctx.fillStyle = ["#ffd23f", "#ff9a30", "#ff5a20"][i % 3]; ctx.fillRect((fx - 4 + hash(i, frame) * 8) * P, (fy - 4 - hash(i + 3, frame) * 14) * P, 3 * P, 4 * P); }
    const g = ctx.createRadialGradient(fx * P, fy * P, 5, fx * P, fy * P, 120 * P); g.addColorStop(0, "rgba(255,160,60,0.25)"); g.addColorStop(1, "rgba(0,0,20,0.5)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W * P, H * P);
    (s.party || []).forEach((h, i) => {
      const a = (i / Math.max(1, s.party.length)) * Math.PI * 2, x = fx + Math.cos(a) * 46 - 24, y = fy + Math.sin(a) * 18 + 24;
      const img = hero(h.cls, h.race); ctx.drawImage(img, x * P, (y - 48) * P, 48 * P / 1, 48 * P / 1);
    });
    ctx.fillStyle = "#ffd23f"; ctx.font = `${8 * 3}px 'Press Start 2P', monospace`; ctx.textAlign = "center";
    ctx.fillText(s.phase === "wiped" ? "SILENCE" : "ALL QUIET", W * P / 2, 10 * P); ctx.textAlign = "left";
  }

  return { hero, monster, site, ship, drawMap, drawWorld, drawBattle, drawCamp, resetBattle, BASE };
})();
