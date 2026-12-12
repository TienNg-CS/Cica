// Page-change curtain: a button asks for it, <RouteCurtain> (mounted once in the root layout,
// so it survives the navigation) covers the screen, changes page, then lifts.

export interface CurtainRequest {
  href: string;
  /** Where the circle starts growing from, in viewport pixels (usually the button's centre). */
  x: number;
  y: number;
}

let listener: ((request: CurtainRequest) => void) | null = null;

export function onCurtain(fn: (request: CurtainRequest) => void) {
  listener = fn;
  return () => {
    if (listener === fn) listener = null;
  };
}

/** Starts the curtain. Returns false when no curtain is mounted, so the caller navigates itself. */
export function curtainTo(request: CurtainRequest): boolean {
  if (!listener) return false;
  listener(request);
  return true;
}
