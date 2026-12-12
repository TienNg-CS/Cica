// usage (from frontend/): node scripts/landing/cica-turn/finalize.mjs <prefix> <outDir> <width> <quality>
// Crops every frame to one shared box (the figure's extent over all frames, at the 760:1072 shape,
// standing on the bottom edge), scales it and writes transparent WebP frames NN.webp.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const require = createRequire(path.resolve("package.json"));
const sharp = require("sharp");
const [prefix, outDir, widthArg, qArg] = process.argv.slice(2);
const OUT_W = Number(widthArg), OUT_H = Math.round((OUT_W * 1072) / 760), Q = Number(qArg);
const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), "out");
const files = fs.readdirSync(OUT).filter((f) => f.startsWith(prefix) && /^\d\d\.png$/.test(f.slice(prefix.length))).sort();
let x0 = Infinity, y0 = Infinity, x1 = -1, y1 = -1, W, H;
for (const f of files) {
  const { data, info } = await sharp(path.join(OUT, f)).extractChannel(3).raw().toBuffer({ resolveWithObject: true });
  W = info.width; H = info.height;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (data[y * W + x] > 8) {
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
}
const pad = Math.round((y1 - y0) * 0.02);
let bw = x1 - x0 + 2 * pad, bh = y1 - y0 + 2 * pad;
const aspect = 760 / 1072;
if (bw / bh > aspect) bh = Math.round(bw / aspect); else bw = Math.round(bh * aspect);
const cx = (x0 + x1) / 2;
let left = Math.round(cx - bw / 2), top = y1 + pad - bh;
left = Math.max(0, Math.min(W - bw, left)); top = Math.max(0, top);
console.log({ files: files.length, figure: [x0, y0, x1, y1], box: [left, top, bw, bh] });
fs.mkdirSync(outDir, { recursive: true });
let total = 0;
for (const [i, f] of files.entries()) {
  const out = path.join(outDir, String(i).padStart(2, "0") + ".webp");
  await sharp(path.join(OUT, f)).extract({ left, top, width: bw, height: bh })
    .resize(OUT_W, OUT_H, { kernel: "lanczos3" }).webp({ quality: Q, alphaQuality: 90, effort: 6, smartSubsample: true }).toFile(out);
  total += fs.statSync(out).size;
}
console.log("written", files.length, "frames,", OUT_W + "x" + OUT_H, "total", (total / 1024).toFixed(0), "KB");
