import assert from "node:assert/strict";
import test from "node:test";

import { isPublicPath, loginUrlFor, safeNextTarget } from "./routes.ts";

test("isPublicPath recognises the landing page, public auth pages and subpaths only", () => {
  assert.equal(isPublicPath("/welcome"), true);
  assert.equal(isPublicPath("/login"), true);
  assert.equal(isPublicPath("/forgot-password"), true);
  assert.equal(isPublicPath("/reset-password"), true);
  assert.equal(isPublicPath("/reset-password/done"), true);
  assert.equal(isPublicPath("/"), false);
  assert.equal(isPublicPath("/builder"), false);
  assert.equal(isPublicPath("/products"), false);
  assert.equal(isPublicPath("/login-extra"), false);
});

test("safeNextTarget only allows internal non-login paths", () => {
  assert.equal(safeNextTarget("/builder?frame=abc"), "/builder?frame=abc");
  assert.equal(safeNextTarget("/products"), "/products");
  assert.equal(safeNextTarget("/login"), "/");
  assert.equal(safeNextTarget("//evil.example"), "/");
  assert.equal(safeNextTarget("https://evil.example"), "/");
  assert.equal(safeNextTarget(null), "/");
});

test("loginUrlFor sends the bare address to the landing page and keeps path and query", () => {
  assert.equal(loginUrlFor("/"), "/welcome");
  assert.equal(loginUrlFor("/builder", "?frame=123"), "/login?next=%2Fbuilder%3Fframe%3D123");
  assert.equal(loginUrlFor("/account", "tab=skin"), "/login?next=%2Faccount%3Ftab%3Dskin");
});
