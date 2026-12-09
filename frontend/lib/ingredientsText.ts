// Turn a pasted ingredient list (INCI) into one name per item, and back.
// No imports, so `node --test` can run this file directly.

const LABEL = /^\s*ingredients?\s*[:：]\s*/i;

/** Split on new lines, semicolons and commas, except a comma inside brackets
 *  ("Water (Aqua, Eau)") or between two digits ("1,2-Hexanediol"). */
export function splitIngredients(text: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (ch === "(" || ch === "[") depth++;
    else if ((ch === ")" || ch === "]") && depth > 0) depth--;
    const inNumber = ch === "," && /\d/.test(text[i - 1] ?? "") && /\d/.test(text[i + 1] ?? "");
    const breaks = ch === "\n" || ch === "\r" || (depth === 0 && (ch === ";" || (ch === "," && !inNumber)));
    if (breaks) {
      parts.push(current);
      current = "";
    } else {
      current += ch;
    }
  }
  parts.push(current);

  const items = parts.map((p) => p.trim()).filter(Boolean);
  if (items.length) {
    items[0] = items[0].replace(LABEL, "").trim();
    items[items.length - 1] = items[items.length - 1].replace(/[.\s]+$/, "");
  }
  return items.filter(Boolean);
}

/** One ingredient per line: safe to edit, and splits back into the same list. */
export function joinIngredients(list: string[]): string {
  return list.join("\n");
}
