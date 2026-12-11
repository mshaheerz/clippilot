/* Shared flat icon library for the 2D kits (Flat Glow, Sketchbook): every icon is a few SVG paths in a
   100x100 box, drawn in order. f = fill slot ("a" main, "b" second, "c" third colour, null = no fill),
   s = false for a fill-only part. All original, simple geometric drawings. */
"use strict";
function _circle(cx, cy, r) { return `M${cx - r} ${cy} A${r} ${r} 0 1 0 ${cx + r} ${cy} A${r} ${r} 0 1 0 ${cx - r} ${cy} Z`; }
function _ellipse(cx, cy, rx, ry) { return `M${cx - rx} ${cy} A${rx} ${ry} 0 1 0 ${cx + rx} ${cy} A${rx} ${ry} 0 1 0 ${cx - rx} ${cy} Z`; }
function _star(cx, cy, r1, r2, n = 5) { let d = ""; for (let i = 0; i < n * 2; i++) { const r = i % 2 ? r2 : r1, a = -Math.PI / 2 + i * Math.PI / n; d += (i ? "L" : "M") + (cx + r * Math.cos(a)).toFixed(1) + " " + (cy + r * Math.sin(a)).toFixed(1) + " "; } return d + "Z"; }
function _rays(cx, cy, r1, r2, n) { let d = ""; for (let i = 0; i < n; i++) { const a = i * 2 * Math.PI / n; d += `M${(cx + r1 * Math.cos(a)).toFixed(1)} ${(cy + r1 * Math.sin(a)).toFixed(1)} L${(cx + r2 * Math.cos(a)).toFixed(1)} ${(cy + r2 * Math.sin(a)).toFixed(1)} `; } return d; }
function _gear(cx, cy, r1, r2, n) { let d = ""; for (let i = 0; i < n * 4; i++) { const r = (i % 4 < 2) ? r2 : r1, a = (i - .5) * Math.PI * 2 / (n * 4); d += (i ? "L" : "M") + (cx + r * Math.cos(a)).toFixed(1) + " " + (cy + r * Math.sin(a)).toFixed(1) + " "; } return d + "Z"; }

const ICONS = {
  drop: [{ d: "M50 8 C46 18 20 44 20 64 A30 30 0 0 0 80 64 C80 44 54 18 50 8 Z", f: "a" }, { d: "M34 62 C34 72 40 80 48 82" }],
  wave: [{ d: "M6 40 Q17 28 28 40 T50 40 T72 40 T94 40" }, { d: "M6 60 Q17 48 28 60 T50 60 T72 60 T94 60" }, { d: "M6 80 Q17 68 28 80 T50 80 T72 80 T94 80" }],
  sun: [{ d: _circle(50, 50, 20), f: "a" }, { d: _rays(50, 50, 29, 42, 10) }],
  moon: [{ d: "M60 12 A38 38 0 1 0 90 64 A30 30 0 1 1 60 12 Z", f: "a" }, { d: _star(80, 22, 6, 2.5), f: "b" }],
  cloud: [{ d: "M24 74 A16 16 0 0 1 26 42 A22 22 0 0 1 66 34 A18 18 0 0 1 78 74 Z", f: "a" }],
  rain: [{ d: "M24 56 A15 15 0 0 1 26 28 A20 20 0 0 1 64 22 A16 16 0 0 1 76 56 Z", f: "a" }, { d: "M34 66 L28 82 M52 66 L46 82 M70 66 L64 82" }],
  mountain: [{ d: "M4 86 L38 24 L55 54 L68 38 L96 86 Z", f: "a" }, { d: "M38 24 L30 40 L38 36 L46 41 Z", f: "b" }],
  rock: [{ d: "M14 80 L20 54 L42 36 L68 40 L86 60 L84 80 Z", f: "a" }, { d: "M42 36 L50 58 L86 60 M50 58 L36 80" }],
  tree: [{ d: "M45 60 L45 92 L55 92 L55 60", f: "b" }, { d: _circle(50, 40, 28), f: "a" }, { d: "M50 52 L50 66 M50 58 L40 50" }],
  flower: [{ d: "M50 50 Q46 72 50 94 M50 76 Q62 66 70 70" }, { d: _circle(50, 22, 11), f: "a" }, { d: _circle(70, 36, 11), f: "a" }, { d: _circle(30, 36, 11), f: "a" }, { d: _circle(38, 56, 10), f: "a" }, { d: _circle(62, 56, 10), f: "a" }, { d: _circle(50, 40, 9), f: "b" }],
  leaf: [{ d: "M14 86 C14 42 48 14 88 12 C86 52 60 86 14 86 Z", f: "a" }, { d: "M14 86 L66 34 M40 60 L38 44 M40 60 L56 62 M54 46 L54 32 M54 46 L68 48" }],
  bee: [{ d: _ellipse(36, 34, 14, 18), f: "c" }, { d: _ellipse(62, 34, 14, 18), f: "c" }, { d: _ellipse(50, 60, 26, 20), f: "a" }, { d: "M40 42 L40 78 M58 42 L58 78", w: 2 }, { d: "M76 60 L88 60" }, { d: "M30 46 Q22 30 18 28 M34 44 Q30 30 30 26" }],
  honey: [{ d: "M32 22 L68 22 L68 34 L32 34 Z", f: "b" }, { d: "M28 34 L72 34 L76 86 Q76 92 70 92 L30 92 Q24 92 24 86 Z", f: "a" }, { d: "M28 48 L72 48 M40 48 Q40 60 44 60 Q48 60 48 48" }],
  hive: [{ d: "M30 30 Q50 10 70 30 Z", f: "a" }, { d: "M24 30 L76 30 Q82 40 76 50 L24 50 Q18 40 24 30 Z", f: "a" }, { d: "M20 50 L80 50 Q86 61 80 72 L20 72 Q14 61 20 50 Z", f: "a" }, { d: "M24 72 L76 72 Q80 82 74 90 L26 90 Q20 82 24 72 Z", f: "a" }, { d: "M42 90 L42 80 Q50 72 58 80 L58 90 Z", f: "b" }],
  salt: [{ d: "M30 40 Q30 16 50 16 Q70 16 70 40 Z", f: "b" }, { d: "M30 40 L70 40 L76 90 L24 90 Z", f: "a" }, { d: "M44 26 L44 27 M50 22 L50 23 M56 26 L56 27", w: 2.4 }, { d: "M36 56 L64 56 M34 70 L66 70" }],
  fish: [{ d: "M12 50 Q42 18 74 50 Q42 82 12 50 Z", f: "a" }, { d: "M74 50 L92 34 L90 66 Z", f: "b" }, { d: _circle(28, 46, 3), f: "c" }, { d: "M44 36 Q52 50 44 64" }],
  river: [{ d: "M20 4 C60 20 10 46 50 60 C80 70 40 86 70 98", w: 1.4 }, { d: "M40 4 C80 20 30 46 70 60 C100 70 60 86 90 98", w: 1.4 }],
  house: [{ d: "M22 46 L22 88 L78 88 L78 46 Z", f: "a" }, { d: "M12 52 L50 16 L88 52 Z", f: "b" }, { d: "M42 88 L42 64 L58 64 L58 88", f: "c" }, { d: "M28 56 L38 56 L38 66 L28 66 Z M62 56 L72 56 L72 66 L62 66 Z" }],
  bed: [{ d: "M8 40 L8 86 M8 70 L92 70 L92 86" }, { d: "M14 48 L34 48 Q38 48 38 54 L38 62 L14 62 Z", f: "b" }, { d: "M40 52 L86 52 Q92 52 92 60 L92 70 L40 70 Z", f: "a" }, { d: "M60 22 L72 22 L60 34 L72 34 M76 10 L84 10 L76 18 L84 18", w: .8 }],
  phone: [{ d: "M32 8 L68 8 Q76 8 76 16 L76 84 Q76 92 68 92 L32 92 Q24 92 24 84 L24 16 Q24 8 32 8 Z", f: "a" }, { d: "M30 20 L70 20 L70 76 L30 76 Z", f: "b" }, { d: "M44 84 L56 84" }],
  clock: [{ d: _circle(50, 50, 38), f: "a" }, { d: "M50 50 L50 26 M50 50 L66 58", w: 1.3 }, { d: "M50 16 L50 20 M84 50 L80 50 M50 84 L50 80 M16 50 L20 50" }],
  coffee: [{ d: "M20 40 L72 40 L68 84 Q66 90 60 90 L32 90 Q26 90 24 84 Z", f: "a" }, { d: "M71 50 Q88 50 86 62 Q84 74 68 72" }, { d: "M36 30 Q30 22 36 14 M50 30 Q44 22 50 14 M64 30 Q58 22 64 14" }],
  brain: [{ d: "M50 18 C36 10 18 18 20 36 C8 44 12 64 24 68 C24 82 40 88 50 80 Z", f: "a" }, { d: "M50 18 C64 10 82 18 80 36 C92 44 88 64 76 68 C76 82 60 88 50 80 Z", f: "b" }, { d: "M50 18 L50 80 M30 36 Q40 40 38 52 M70 36 Q60 40 62 52 M28 62 Q36 58 42 66 M72 62 Q64 58 58 66" }],
  heart: [{ d: "M50 86 C20 64 8 46 14 30 C20 14 42 12 50 30 C58 12 80 14 86 30 C92 46 80 64 50 86 Z", f: "a" }, { d: "M28 34 Q30 26 38 26" }],
  bulb: [{ d: "M36 62 C20 52 22 16 50 14 C78 16 80 52 64 62 L64 72 L36 72 Z", f: "a" }, { d: "M38 80 L62 80 M42 88 L58 88" }, { d: "M42 62 L42 46 L50 52 L58 46 L58 62" }, { d: _rays(50, 38, 42, 50, 7) }],
  star: [{ d: _star(50, 52, 42, 18), f: "a" }],
  book: [{ d: "M50 26 C38 18 20 18 8 22 L8 80 C20 76 38 76 50 84 Z", f: "a" }, { d: "M50 26 C62 18 80 18 92 22 L92 80 C80 76 62 76 50 84 Z", f: "b" }, { d: "M18 36 L40 36 M18 48 L40 48 M60 36 L82 36 M60 48 L82 48" }],
  globe: [{ d: _circle(50, 50, 38), f: "a" }, { d: _ellipse(50, 50, 16, 38) }, { d: "M12 50 L88 50 M18 30 L82 30 M18 70 L82 70" }],
  rocket: [{ d: "M50 6 C68 22 68 54 62 72 L38 72 C32 54 32 22 50 6 Z", f: "a" }, { d: _circle(50, 36, 8), f: "c" }, { d: "M38 56 L24 76 L38 72 Z M62 56 L76 76 L62 72 Z", f: "b" }, { d: "M42 76 Q50 100 58 76 Z", f: "b" }],
  coin: [{ d: _circle(50, 50, 38), f: "a" }, { d: _circle(50, 50, 28) }, { d: "M60 38 Q50 30 42 36 Q36 44 50 50 Q64 56 58 64 Q50 70 40 62 M50 26 L50 74", w: .9 }],
  chart: [{ d: "M12 10 L12 88 L92 88" }, { d: "M22 64 L36 64 L36 88 L22 88 Z", f: "b" }, { d: "M44 48 L58 48 L58 88 L44 88 Z", f: "b" }, { d: "M66 30 L80 30 L80 88 L66 88 Z", f: "a" }, { d: "M20 52 L48 32 L60 40 L88 14 M76 14 L88 14 L88 26" }],
  check: [{ d: _circle(50, 50, 40), f: "a" }, { d: "M28 52 L44 68 L74 34", w: 1.6 }],
  cross: [{ d: _circle(50, 50, 40), f: "a" }, { d: "M33 33 L67 67 M67 33 L33 67", w: 1.6 }],
  question: [{ d: "M32 34 C32 12 68 12 68 34 C68 48 50 50 50 64 L50 68", w: 1.6 }, { d: _circle(50, 84, 5), f: "a" }],
  fire: [{ d: "M50 92 C24 92 18 66 30 50 C34 60 40 60 42 54 C38 40 44 18 58 8 C58 30 82 42 78 66 C78 82 66 92 50 92 Z", f: "a" }, { d: "M50 92 C40 92 36 82 42 72 C46 78 50 76 50 70 C56 74 62 80 58 88 Q56 92 50 92 Z", f: "b" }],
  battery: [{ d: "M14 30 L80 30 L80 74 L14 74 Z", f: "c" }, { d: "M80 42 L88 42 L88 62 L80 62" }, { d: "M22 38 L36 38 L36 66 L22 66 Z M40 38 L54 38 L54 66 L40 66 Z M58 38 L72 38 L72 66 L58 66 Z", f: "a" }],
  person: [{ d: _circle(50, 28, 16), f: "b" }, { d: "M20 92 C20 58 80 58 80 92 Z", f: "a" }],
  eye: [{ d: "M6 50 Q50 6 94 50 Q50 94 6 50 Z", f: "c" }, { d: _circle(50, 50, 18), f: "a" }, { d: _circle(50, 50, 7), f: "b" }],
  bolt: [{ d: "M58 6 L22 56 L46 56 L38 94 L78 40 L54 40 Z", f: "a" }],
  gear: [{ d: _gear(50, 50, 30, 40, 8), f: "a" }, { d: _circle(50, 50, 12) }],
  target: [{ d: _circle(50, 50, 40), f: "c" }, { d: _circle(50, 50, 26), f: "a" }, { d: _circle(50, 50, 11), f: "c" }, { d: "M50 50 L86 14 M78 12 L86 14 L88 22" }],
  lock: [{ d: "M32 46 L32 32 Q32 14 50 14 Q68 14 68 32 L68 46" }, { d: "M22 46 L78 46 L78 90 L22 90 Z", f: "a" }, { d: _circle(50, 64, 6), f: "b" }, { d: "M50 70 L50 80" }],
  plant: [{ d: "M30 66 L70 66 L64 92 L36 92 Z", f: "b" }, { d: "M50 66 L50 34" }, { d: "M50 46 C30 46 22 32 24 20 C38 20 50 30 50 46 Z", f: "a" }, { d: "M50 38 C64 38 76 28 76 14 C62 14 50 24 50 38 Z", f: "a" }],
  food: [{ d: "M8 52 L92 52 Q90 86 50 86 Q10 86 8 52 Z", f: "a" }, { d: "M24 52 Q24 36 38 38 Q44 26 56 32 Q70 28 74 42 Q80 46 78 52", f: "b" }, { d: "M40 18 Q36 10 40 4 M56 20 Q52 12 56 6" }],
  music: [{ d: "M36 74 L36 22 L80 12 L80 64" }, { d: _ellipse(28, 74, 10, 8), f: "a" }, { d: _ellipse(72, 64, 10, 8), f: "a" }, { d: "M36 34 L80 24", w: 1.4 }],
  car: [{ d: "M10 64 L14 46 Q16 42 22 42 L30 42 L40 28 L66 28 L78 42 L86 44 Q92 46 92 54 L92 64 Z", f: "a" }, { d: "M42 32 L64 32 L72 42 L36 42 Z", f: "c" }, { d: _circle(28, 66, 10), f: "b" }, { d: _circle(74, 66, 10), f: "b" }],
  smile: [{ d: _circle(50, 50, 40), f: "a" }, { d: _circle(36, 42, 4), f: "b" }, { d: _circle(64, 42, 4), f: "b" }, { d: "M30 60 Q50 78 70 60" }],
  zzz: [{ d: "M20 30 L44 30 L20 58 L44 58", w: 1.4 }, { d: "M54 18 L72 18 L54 40 L72 40" }, { d: "M76 50 L90 50 L76 66 L90 66", w: .8 }],
  arrow: [{ d: "M10 74 C30 74 52 62 64 34", w: 1.4 }, { d: "M50 34 L66 26 L72 44", w: 1.4 }],
  bell: [{ d: "M24 70 C28 58 26 26 50 22 C74 26 72 58 76 70 Z", f: "a" }, { d: "M18 70 L82 70" }, { d: "M42 78 Q50 88 58 78", f: "b" }, { d: "M50 14 L50 22" }],
  dna: [{ d: "M30 6 C30 34 70 34 70 50 C70 66 30 66 30 94", w: 1.3 }, { d: "M70 6 C70 34 30 34 30 50 C30 66 70 66 70 94", w: 1.3 }, { d: "M38 18 L62 18 M36 82 L64 82 M40 36 L60 36 M40 64 L60 64" }],
  atom: [{ d: _ellipse(50, 50, 42, 15) }, { d: "M29 13 C50 10 92 70 71 87 C50 90 8 30 29 13 Z" }, { d: "M71 13 C92 30 50 90 29 87 C8 70 50 10 71 13 Z" }, { d: _circle(50, 50, 8), f: "a" }],
  shield: [{ d: "M50 8 L86 22 Q86 70 50 92 Q14 70 14 22 Z", f: "a" }, { d: "M32 50 L46 64 L70 36", w: 1.4 }],
  gift: [{ d: "M14 40 L86 40 L86 56 L14 56 Z", f: "b" }, { d: "M20 56 L80 56 L80 92 L20 92 Z", f: "a" }, { d: "M50 40 L50 92" }, { d: "M50 40 C38 20 22 28 30 40 M50 40 C62 20 78 28 70 40" }],
  map: [{ d: "M8 22 L36 12 L64 22 L92 12 L92 80 L64 90 L36 80 L8 90 Z", f: "a" }, { d: "M36 12 L36 80 M64 22 L64 90" }, { d: "M20 66 Q40 40 56 56 T84 36", w: .8 }],
};
const ICON_ALIAS = { water: "drop", ocean: "wave", sea: "wave", earth: "globe", world: "globe", idea: "bulb", light: "bulb", time: "clock", money: "coin", growth: "chart", stats: "chart", yes: "check", no: "cross", sleep: "zzz", night: "moon", energy: "bolt", power: "bolt", love: "heart", health: "heart", science: "atom", tea: "coffee", gold: "coin", honeybee: "bee", nature: "leaf", home: "house", user: "person", people: "person", mind: "brain", think: "brain", ship: "rocket", travel: "map", journey: "map", reward: "gift", safe: "shield", security: "shield", goal: "target", focus: "target", settings: "gear", tool: "gear", happy: "smile", song: "music", tree2: "tree", snow: "cloud" };
function iconName(n) { n = String(n || "").toLowerCase().trim(); return ICONS[n] ? n : (ICONS[ICON_ALIAS[n]] ? ICON_ALIAS[n] : "star"); }
