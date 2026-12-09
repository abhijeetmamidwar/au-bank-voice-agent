// Hand-drawn pictures for the deck: rough.js strokes and Kalam lettering, rasterised by sharp.
// Seeds are fixed, so every build draws the same wobble.
const rough = require("roughjs/bundled/rough.cjs.js");
const sharp = require("sharp");

const gen = rough.generator();
const INK = "#1F2433", MUTED = "#6B6F7B", PEN = "#2B59C3", ORANGE = "#E8833A";

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");

function paths(drawable, extra = "") {
  return gen.toPaths(drawable).map((p) =>
    `<path d="${p.d}" stroke="${p.stroke}" stroke-width="${p.strokeWidth}" fill="${p.fill || "none"}" ` +
    `stroke-linecap="round" stroke-linejoin="round" ${extra}/>`).join("");
}

function arrowHead(tip, from, o) {
  const ang = Math.atan2(tip[1] - from[1], tip[0] - from[0]);
  const len = o.headLen || 16, spread = 0.5;
  const a = [tip[0] - len * Math.cos(ang - spread), tip[1] - len * Math.sin(ang - spread)];
  const b = [tip[0] - len * Math.cos(ang + spread), tip[1] - len * Math.sin(ang + spread)];
  return paths(gen.linearPath([a, tip, b], o));
}

// A line or gentle curve through pts, with a head at the end (and at the start when both is set).
function arrow(pts, o) {
  const body = pts.length > 2 ? gen.curve(pts, o) : gen.line(pts[0][0], pts[0][1], pts[1][0], pts[1][1], o);
  let svg = paths(body, o.dash ? `stroke-dasharray="${o.dash}"` : "");
  svg += arrowHead(pts[pts.length - 1], pts[pts.length - 2], o);
  if (o.both) svg += arrowHead(pts[0], pts[1], o);
  return svg;
}

function text(x, y, s, o = {}) {
  return `<text x="${x}" y="${y}" font-family="Kalam" font-size="${o.size || 22}" font-weight="${o.weight || 400}" ` +
    `fill="${o.color || INK}" text-anchor="${o.anchor || "middle"}">${esc(s)}</text>`;
}

async function png(svgBody, w, h, scale = 2) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w * scale}" height="${h * scale}" viewBox="0 0 ${w} ${h}">${svgBody}</svg>`;
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

// A pen arrow for annotating a slide. Points are in pixels inside a w x h box.
async function penArrow(w, h, pts, seed, color = PEN) {
  return png(arrow(pts, { stroke: color, strokeWidth: 2.4, roughness: 1.3, bowing: 1.5, seed, headLen: 13 }), w, h, 3);
}

// The architecture, drawn as if on a whiteboard. 1600 x 720 px.
async function architecture() {
  const W = 1600, H = 720;
  let seed = 11;
  const o = (extra = {}) => Object.assign({ stroke: INK, strokeWidth: 2.2, roughness: 1.15, bowing: 1.3, seed: seed++ }, extra);
  let svg = "";
  const box = (x, y, w, h, title, sub, extra, patch) => {
    svg += paths(gen.rectangle(x, y, w, h, o(extra)));
    if (patch) svg += `<rect x="${x + (w - patch) / 2}" y="${y + h / 2 - 42}" width="${patch}" height="86" rx="10" fill="#F6F2EA"/>`;
    svg += text(x + w / 2, y + h / 2 - 6, title, { size: 31, weight: 700 });
    svg += text(x + w / 2, y + h / 2 + 28, sub, { size: 21, color: MUTED });
  };
  const ar = (pts, extra) => { svg += arrow(pts, o(extra)); };

  box(40, 20, 240, 100, "Caller", "any phone");
  box(340, 20, 400, 100, "Call channel", "browser now, phone line later");
  box(800, 20, 760, 100, "Voice pipeline", "hears the end of speech · speech-to-text · speech · interruptions");
  box(600, 190, 960, 100, "Agent (the language model)", "understands, keeps track of the call, words the reply · sees masked data only");
  box(340, 360, 1220, 120, "Policy gate: plain code, not a prompt",
    "checks tier, identity and confirmation on every request · refuses everything else",
    { fill: ORANGE, fillStyle: "hachure", hachureGap: 15, fillWeight: 1.4, hachureAngle: -41 }, 920);
  box(40, 360, 240, 120, "Audit log", "every turn, hash-chained");
  const services = [["Knowledge", "AU's pages, cited"], ["Mock bank", "organisers' data"], ["OTP / PIN", "who is calling"],
    ["Tickets", "complaints, requests"], ["Human teams", "right team + context"]];
  const sw = 284, gap = 25;
  services.forEach(([t, s], i) => box(40 + i * (sw + gap), 590, sw, 110, t, s));

  ar([[282, 70], [338, 70]], { both: true });
  ar([[742, 70], [798, 70]], { both: true });
  ar([[1060, 122], [1060, 188]], { both: true });
  svg += text(1080, 162, "words in, reply out", { size: 21, color: MUTED, anchor: "start" });
  ar([[1060, 292], [1060, 358]], { both: true });
  svg += text(1080, 332, "asks for an action; hears only “done” or “refused”", { size: 21, color: MUTED, anchor: "start" });
  // keypad digits skip the model entirely
  ar([[410, 124], [404, 240], [410, 356]], { stroke: PEN, strokeWidth: 2.6, dash: "10 8" });
  svg += text(428, 226, "keypad digits", { size: 23, color: PEN, anchor: "start", weight: 700 });
  svg += text(428, 254, "go straight", { size: 23, color: PEN, anchor: "start", weight: 700 });
  svg += text(428, 282, "to the gate", { size: 23, color: PEN, anchor: "start", weight: 700 });
  ar([[338, 420], [284, 420]]);
  svg += paths(gen.line(950, 482, 950, 545, o()));
  svg += paths(gen.line(182, 545, 1418, 545, o()));
  services.forEach((_, i) => ar([[182 + i * (sw + gap), 545], [182 + i * (sw + gap), 588]]));
  return { data: await png(svg, W, H, 2), w: W, h: H };
}

module.exports = { architecture, penArrow };
