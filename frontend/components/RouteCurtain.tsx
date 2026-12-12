"use client";

// Full-screen transition used by the landing page's "Get started" buttons: a leaf-green circle
// grows from the button, the page changes underneath, then the curtain lifts off the new page.
// It lives in the root layout so it is not unmounted by the navigation it performs.

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { AnimatePresence, m } from "@/components/motion";
import { onCurtain, type CurtainRequest } from "@/lib/curtain";

type Phase = "cover" | "covered" | "reveal";

const EASE = [0.76, 0, 0.24, 1] as const;

export function RouteCurtain() {
  const router = useRouter();
  const pathname = usePathname();
  const [state, setState] = useState<(CurtainRequest & { phase: Phase; radius: number }) | null>(null);
  const from = useRef<string | null>(null);
  const path = useRef(pathname);
  path.current = pathname;

  useEffect(
    () =>
      onCurtain((request) => {
        from.current = path.current;
        router.prefetch(request.href);
        const w = window.innerWidth;
        const h = window.innerHeight;
        const radius = Math.hypot(Math.max(request.x, w - request.x), Math.max(request.y, h - request.y)) + 40;
        setState({ ...request, phase: "cover", radius });
      }),
    [router],
  );

  // The new page is on screen: lift the curtain.
  useEffect(() => {
    if (state?.phase !== "covered") return;
    if (pathname !== from.current) {
      const id = window.setTimeout(() => setState((s) => s && { ...s, phase: "reveal" }), 180);
      return () => window.clearTimeout(id);
    }
    // Never stay stuck over the page if the navigation did not happen.
    const id = window.setTimeout(() => setState((s) => s && { ...s, phase: "reveal" }), 2500);
    return () => window.clearTimeout(id);
  }, [pathname, state?.phase]);

  const covered = () => {
    if (!state) return;
    if (state.href === pathname) {
      setState({ ...state, phase: "reveal" });
      return;
    }
    setState({ ...state, phase: "covered" });
    router.push(state.href);
  };

  return (
    <AnimatePresence>
      {state && (
        <m.div
          key="curtain"
          aria-hidden="true"
          className="fixed inset-0 z-[100] grid place-items-center bg-[#1c4d38] text-[#f7f8f4]"
          initial={{ clipPath: `circle(0px at ${state.x}px ${state.y}px)` }}
          animate={
            state.phase === "reveal"
              ? { clipPath: `circle(${state.radius}px at ${state.x}px ${state.y}px)`, y: "-100%" }
              : { clipPath: `circle(${state.radius}px at ${state.x}px ${state.y}px)`, y: "0%" }
          }
          transition={state.phase === "reveal" ? { duration: 0.7, ease: EASE } : { duration: 0.75, ease: EASE }}
          onAnimationComplete={() => {
            if (state.phase === "cover") covered();
            else if (state.phase === "reveal") setState(null);
          }}
        >
          <m.div
            className="flex items-center gap-3"
            initial={{ opacity: 0, scale: 0.85, filter: "blur(8px)" }}
            animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }}
            transition={{ delay: 0.25, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          >
            <span className="grid size-14 place-items-center rounded-full bg-[#f7f8f4]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/landing/cica-mark.png" alt="" className="size-11" />
            </span>
            <span className="text-4xl font-semibold tracking-[-0.04em]">Cica</span>
          </m.div>
        </m.div>
      )}
    </AnimatePresence>
  );
}
