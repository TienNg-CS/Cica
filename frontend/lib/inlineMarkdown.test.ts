import assert from "node:assert/strict";
import { test } from "node:test";

import { parseInline } from "./inlineMarkdown.ts";

test("bold, italic and code become segments", () => {
  assert.deepEqual(parseInline("**Purging** *(Cơ chế)* dùng `BHA` nhé"), [
    { text: "Purging", bold: true },
    { text: " " },
    { text: "(Cơ chế)", italic: true },
    { text: " dùng " },
    { text: "BHA", code: true },
    { text: " nhé" },
  ]);
});

test("lone asterisks and list bullets stay as text", () => {
  assert.deepEqual(parseInline("* bước 1\n2 * 3 = 6"), [{ text: "* bước 1\n2 * 3 = 6" }]);
});

test("markup-looking text is never turned into HTML", () => {
  assert.deepEqual(parseInline("<b>x</b>"), [{ text: "<b>x</b>" }]);
});
