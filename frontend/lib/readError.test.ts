import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { photoReadError } from "./readError.ts";

const FALLBACK = "Could not read the photos. Please enter the product by hand.";
const apiError = (status: number, detail: unknown) => Object.assign(new Error(`API ${status}`), { status, detail });

test("the /api proxy waits longer than the backend waits for the label reader", async () => {
  const py = readFileSync(new URL("../../backend/app/label_reader.py", import.meta.url), "utf8");
  const seconds = Number(/^TIMEOUT_SECONDS = ([\d.]+)/m.exec(py)?.[1]);
  assert.ok(seconds > 0, "TIMEOUT_SECONDS not found in label_reader.py");
  const configPath = "../next.config.mjs";
  const { default: config } = await import(configPath);
  // Next.js cuts proxied requests at 30 s unless experimental.proxyTimeout says otherwise.
  const proxyMs = config.experimental?.proxyTimeout ?? 30_000;
  assert.ok(proxyMs >= seconds * 1000 + 10_000, `proxy ${proxyMs} ms vs label reader ${seconds} s`);
});

test("photoReadError shows the backend's own sentence", () => {
  assert.equal(photoReadError(apiError(502, "Không đọc được ảnh, bạn nhập tay nhé."), FALLBACK), "Không đọc được ảnh, bạn nhập tay nhé.");
  assert.equal(photoReadError(apiError(429, "You have used today's photo reads."), FALLBACK), "You have used today's photo reads.");
});

test("photoReadError falls back for proxy timeouts, network errors and validation lists", () => {
  assert.equal(photoReadError(apiError(500, null), FALLBACK), FALLBACK);
  assert.equal(photoReadError(new TypeError("Failed to fetch"), FALLBACK), FALLBACK);
  assert.equal(photoReadError(apiError(422, [{ msg: "Field required" }]), FALLBACK), FALLBACK);
  assert.equal(photoReadError(null, FALLBACK), FALLBACK);
});
