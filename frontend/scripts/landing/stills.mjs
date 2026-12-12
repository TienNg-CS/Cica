// Still images for the landing page sections after the hero, written to public/landing/:
//
//   leaves-2400.webp, leaves-1200.webp   the dark monstera backdrop of the "services" band,
//                                        colour-graded, with water beads on the lit leaves
//   skin-report.webp                     the sample face of the skin report, taken from the
//                                        reference video's scan screen with its drawn marks removed
//   cica-leaf.webp                       centella (gotu kola, "cica") leaves against the sky, for
//                                        the philosophy section
//
//     node scripts/landing/stills.mjs path/to/monstera.jpg path/to/centella.jpg path/to/reference.mp4
//
// monstera.jpg is "Fruit Salad Plant (Monstera deliciosa) 2" by Mokkie, CC BY-SA 3.0,
// https://commons.wikimedia.org/wiki/File:Fruit_Salad_Plant_(Monstera_deliciosa)_2.jpg
// centella.jpg is "Leaves of Centella Asiatica against the sky" by Rejin Narayanan, CC BY-SA 4.0,
// https://commons.wikimedia.org/wiki/File:Leaves_of_Centella_Asiatica_against_the_sky.jpg
// (the 1920 px copy). The edited copies keep those licences; the page footer credits both.
// reference.mp4 is the sample landing video in landing_vid/ (kept out of git). Needs ffmpeg on
// PATH and sharp (installed with Next.js); run from frontend/.

import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import sharp from "sharp";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const OUT = path.join(ROOT, "public", "landing");
const W = 2400;
const H = 1350;

/** Small deterministic random numbers, so the beads land in the same places every run. */
function rng(seed) {
  let s = seed >>> 0;
  return () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296;
}

async function leaves(src) {
  const meta = await sharp(src).metadata();
  // Trim the pale wall at the far left of the photo, keep 16:9 from the bottom.
  const left = 90;
  const cw = meta.width - left;
  const ch = Math.round((cw * 9) / 16);
  const graded = await sharp(src)
    .extract({ left, top: meta.height - ch, width: cw, height: ch })
    .resize(W, H)
    .modulate({ saturation: 1.35, brightness: 0.8 })
    .linear(1.22, -30)
    .recomb([
      [1.0, 0.05, -0.05],
      [0.0, 1.05, 0.0],
      [-0.05, 0.05, 0.95],
    ])
    .toBuffer();

  // Water beads only where a leaf catches light; none in the dark gaps.
  const lum = await sharp(graded).resize(240, 135).greyscale().raw().toBuffer();
  const lumAt = (x, y) => lum[Math.min(134, Math.max(0, Math.floor(y / 10))) * 240 + Math.min(239, Math.max(0, Math.floor(x / 10)))];
  const r = rng(7);
  let svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}"><defs>
    <radialGradient id="b" cx="45%" cy="40%" r="60%"><stop offset="0" stop-color="#fff" stop-opacity="0.10"/><stop offset="0.7" stop-color="#fff" stop-opacity="0.03"/><stop offset="1" stop-color="#000" stop-opacity="0.28"/></radialGradient>
    <radialGradient id="s" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#021a0c" stop-opacity="0.45"/><stop offset="1" stop-color="#021a0c" stop-opacity="0"/></radialGradient>
  </defs>`;
  let beads = 0;
  for (let i = 0; i < 9000 && beads < 2600; i++) {
    const x = r() * W;
    const y = r() * H;
    const l = lumAt(x, y);
    if (l < 38 || r() > (l - 30) / 70) continue;
    const size = r();
    const rx = size > 0.985 ? 7 + r() * 6 : size > 0.9 ? 4 + r() * 3 : 1.4 + r() * 2.4;
    const ry = rx * (0.8 + r() * 0.25);
    const f = (v) => v.toFixed(1);
    svg += `<ellipse cx="${f(x + rx * 0.35)}" cy="${f(y + rx * 0.55)}" rx="${f(rx * 1.25)}" ry="${f(ry * 1.25)}" fill="url(#s)"/>`;
    svg += `<ellipse cx="${f(x)}" cy="${f(y)}" rx="${f(rx)}" ry="${f(ry)}" fill="url(#b)"/>`;
    svg += `<ellipse cx="${f(x - rx * 0.32)}" cy="${f(y - ry * 0.38)}" rx="${f(rx * 0.3)}" ry="${f(ry * 0.22)}" fill="#fff" fill-opacity="${(0.55 + r() * 0.4).toFixed(2)}"/>`;
    if (rx > 3) svg += `<ellipse cx="${f(x + rx * 0.35)}" cy="${f(y + ry * 0.45)}" rx="${f(rx * 0.35)}" ry="${f(ry * 0.14)}" fill="#dfffe8" fill-opacity="0.18"/>`;
    beads++;
  }
  svg += "</svg>";

  // Vignette, and a darker top so the white headline reads.
  const shade = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}"><defs>
    <radialGradient id="v" cx="50%" cy="55%" r="75%"><stop offset="45%" stop-color="#000" stop-opacity="0"/><stop offset="100%" stop-color="#000" stop-opacity="0.7"/></radialGradient>
    <linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity="0.5"/><stop offset="0.32" stop-color="#000" stop-opacity="0"/></linearGradient>
  </defs><rect width="100%" height="100%" fill="url(#v)"/><rect width="100%" height="100%" fill="url(#t)"/></svg>`;

  const full = await sharp(graded)
    .composite([{ input: Buffer.from(svg) }, { input: Buffer.from(shade) }])
    .png()
    .toBuffer();
  await sharp(full).webp({ quality: 72, effort: 6 }).toFile(path.join(OUT, "leaves-2400.webp"));
  await sharp(full).resize(1200).webp({ quality: 74, effort: 6 }).toFile(path.join(OUT, "leaves-1200.webp"));
}

async function cicaLeaf(src) {
  // two leaves lit from behind, one over the other, sky around them; 8:9 like the photo card
  await sharp(src)
    .extract({ left: 450, top: 300, width: 720, height: 810 })
    .resize(600, 675, { kernel: "lanczos3" })
    .webp({ quality: 80, effort: 6 })
    .toFile(path.join(OUT, "cica-leaf.webp"));
}

const lum = (b, i) => 0.299 * b[i] + 0.587 * b[i + 1] + 0.114 * b[i + 2];

/**
 * The reference's scan photo at full size (its frame at 11 s), with the marks the video draws on
 * it removed: three dashed loops, three dots and the ends of three connector lines. The page draws
 * its own loops, dots and lines over the clean photo.
 */
async function skinReport(video) {
  const tmp = mkdtempSync(path.join(tmpdir(), "cica-stills-"));
  try {
    const frame = path.join(tmp, "frame.png");
    execFileSync("ffmpeg", ["-v", "error", "-y", "-ss", "11.0", "-i", video, "-frames:v", "1", frame]);
    // the photo inside its rounded frame, 417 x 583 of the 1380 x 862 video
    const crop = await sharp(frame).extract({ left: 482, top: 205, width: 417, height: 583 }).removeAlpha().png().toBuffer();
    const { data: img, info } = await sharp(crop).raw().toBuffer({ resolveWithObject: true });
    const W = info.width;
    const H = info.height;
    const med5 = await sharp(crop).median(5).raw().toBuffer();
    const med9 = await sharp(crop).median(9).raw().toBuffer();
    const inRect = (x, y, [x0, y0, x1, y1]) => x >= x0 && x <= x1 && y >= y0 && y <= y1;

    // Thin strokes stand out from a 5 px median: the dashes are brighter, the lines darker. Look
    // only where the marks are, so freckles, lashes and the eye's highlights stay.
    const loops = [
      [145, 48, 416, 218],
      [98, 232, 292, 348],
      [98, 396, 290, 578],
    ];
    const eye = [172, 200, 272, 250];
    const lines = [
      [0, 72, 106, 82],
      [0, 304, 84, 314],
      [0, 459, 56, 469],
    ];
    const mark = new Uint8Array(W * H);
    for (let y = 0; y < H; y++)
      for (let x = 0; x < W; x++) {
        const i = (y * W + x) * 3;
        if (loops.some((r) => inRect(x, y, r)) && !inRect(x, y, eye) && lum(img, i) - lum(med5, i) > 14) mark[y * W + x] = 1;
        if (lines.some((r) => inRect(x, y, r)) && lum(med5, i) - lum(img, i) > 7) mark[y * W + x] = 1;
      }
    // one more pixel around each stroke for its soft edge, then fill from the 9 px median
    const out = Buffer.from(img);
    for (let y = 1; y < H - 1; y++)
      for (let x = 1; x < W - 1; x++) {
        let hit = false;
        for (let dy = -1; dy <= 1 && !hit; dy++) for (let dx = -1; dx <= 1; dx++) if (mark[(y + dy) * W + x + dx]) hit = true;
        if (hit) for (let c = 0; c < 3; c++) out[(y * W + x) * 3 + c] = med9[(y * W + x) * 3 + c];
      }

    // The dots: clone the patch of skin whose surroundings best match each dot's, feathered.
    const R_IN = 21;
    const R_OUT = 27;
    const dots = [
      [120, 78],
      [98, 307],
      [68, 464],
    ];
    const nearDot = (x, y) => dots.some(([cx, cy]) => (x - cx) ** 2 + (y - cy) ** 2 <= (R_OUT + 2) ** 2);
    for (const [cx, cy] of dots) {
      let best = null;
      for (let dy = -70; dy <= 70; dy += 2)
        for (let dx = -70; dx <= 70; dx += 2) {
          if (dx * dx + dy * dy < (2 * R_OUT) ** 2) continue;
          const ox = cx + dx;
          const oy = cy + dy;
          if (ox - R_OUT < 0 || oy - R_OUT < 0 || ox + R_OUT >= W || oy + R_OUT >= H) continue;
          let ssd = 0;
          let clash = false;
          for (let y = -R_OUT; y <= R_OUT && !clash; y++)
            for (let x = -R_OUT; x <= R_OUT; x++) {
              const d2 = x * x + y * y;
              if (d2 > R_OUT * R_OUT) continue;
              if (nearDot(ox + x, oy + y)) {
                clash = true;
                break;
              }
              if (d2 < R_IN * R_IN) continue;
              const a = ((cy + y) * W + cx + x) * 3;
              const b = ((oy + y) * W + ox + x) * 3;
              for (let c = 0; c < 3; c++) ssd += (out[a + c] - out[b + c]) ** 2;
            }
          if (!clash && (!best || ssd < best.ssd)) best = { dx, dy, ssd };
        }
      const from = Buffer.from(out);
      for (let y = -R_OUT; y <= R_OUT; y++)
        for (let x = -R_OUT; x <= R_OUT; x++) {
          const d = Math.hypot(x, y);
          const tx = cx + x;
          const ty = cy + y;
          if (d > R_OUT || tx < 0 || ty < 0 || tx >= W || ty >= H) continue;
          const a = d <= R_IN ? 1 : 1 - (d - R_IN) / (R_OUT - R_IN);
          const t = (ty * W + tx) * 3;
          const s = ((ty + best.dy) * W + tx + best.dx) * 3;
          for (let c = 0; c < 3; c++) out[t + c] = Math.round(from[s + c] * a + from[t + c] * (1 - a));
        }
    }

    // The frame's rounded corners show the white page: fill them from just inside the curve.
    const RC = 18;
    for (const [ccx, ccy] of [
      [RC, RC],
      [W - 1 - RC, RC],
      [RC, H - 1 - RC],
      [W - 1 - RC, H - 1 - RC],
    ])
      for (let y = ccy - RC; y <= ccy + RC; y++)
        for (let x = ccx - RC; x <= ccx + RC; x++) {
          if (x < 0 || y < 0 || x >= W || y >= H) continue;
          if ((x - ccx) * Math.sign(ccx - W / 2) < 0 || (y - ccy) * Math.sign(ccy - H / 2) < 0) continue;
          const d = Math.hypot(x - ccx, y - ccy);
          if (d <= RC - 2) continue;
          const k = (RC - 3) / d;
          const s = (Math.round(ccy + (y - ccy) * k) * W + Math.round(ccx + (x - ccx) * k)) * 3;
          for (let c = 0; c < 3; c++) out[(y * W + x) * 3 + c] = out[s + c];
        }

    await sharp(out, { raw: { width: W, height: H, channels: 3 } }).webp({ quality: 88, effort: 6 }).toFile(path.join(OUT, "skin-report.webp"));
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
}

const [monstera, centella, video] = process.argv.slice(2);
if (!monstera || !centella || !video) {
  console.error("usage: node scripts/landing/stills.mjs path/to/monstera.jpg path/to/centella.jpg path/to/reference.mp4");
  process.exit(1);
}
await leaves(monstera);
await cicaLeaf(centella);
await skinReport(video);
console.log("wrote leaves-2400.webp, leaves-1200.webp, cica-leaf.webp, skin-report.webp to", OUT);
