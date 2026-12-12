// Renders the scroll-driven Cica twirl (public/landing/cica-turn) from the 3D model.
//
//   1. node scripts/landing/cica-turn/server.mjs [path/to/Cica.glb] [path/to/three]
//        defaults: landing_vid/Cica.glb and node_modules/three (`npm i --no-save three` if missing)
//   2. open http://127.0.0.1:8765/?expo=0.95&start=-35&turn=-325 in Chrome and run `await saveAll("b")`
//      in the console: 31 PNGs land in scripts/landing/cica-turn/out
//   3. node scripts/landing/cica-turn/finalize.mjs b public/landing/cica-turn 900 78
//      (run from frontend/; crops all frames to one box and writes NN.webp; keep CicaTurn's WIDTH/HEIGHT in step)
//
// The closing section's still (public/landing/cica-smile.webp) comes from the same page: open
// http://127.0.0.1:8765/?expo=0.95&shadow=0, run `still(-22, 0.25); await savePng("smile.png")`, then trim the
// transparent edge, resize to 1100 wide, pad 23px on top and the sides (1146x1777) and save as WebP (quality 86).
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const glb = path.resolve(process.argv[2] ?? "landing_vid/Cica.glb");
const three = path.resolve(process.argv[3] ?? "node_modules/three");
fs.mkdirSync(path.join(here, "out"), { recursive: true });
const types = { ".html": "text/html", ".js": "text/javascript", ".glb": "model/gltf-binary" };

function resolve(p) {
  if (p === "/" || p === "/render.html") return path.join(here, "render.html");
  if (p === "/cica.glb") return glb;
  if (p.startsWith("/three-build/")) return path.join(three, "build", p.slice(13));
  if (p.startsWith("/jsm/")) return path.join(three, "examples", "jsm", p.slice(5));
  return null;
}

http
  .createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    if (req.method === "POST" && url.pathname === "/save") {
      const name = path.basename(url.searchParams.get("name") || "");
      if (!/^[\w.-]+\.png$/.test(name)) return res.writeHead(400).end();
      const chunks = [];
      req.on("data", (c) => chunks.push(c));
      req.on("end", () => {
        fs.writeFileSync(path.join(here, "out", name), Buffer.concat(chunks));
        res.writeHead(200).end("ok");
      });
      return;
    }
    const file = resolve(decodeURIComponent(url.pathname));
    if (!file || !fs.existsSync(file)) return res.writeHead(404).end();
    res.writeHead(200, { "Content-Type": types[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  })
  .listen(8765, "127.0.0.1", () => console.log("http://127.0.0.1:8765/"));
