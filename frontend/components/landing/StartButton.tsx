"use client";

// "Get started": signed-in people go straight to their home page, everyone else to sign-in
// (which brings them home afterwards). The move plays the green curtain transition.

import { ArrowRightIcon } from "lucide-react";
import { useReducedMotion } from "motion/react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { MouseEvent, ReactNode } from "react";

import { useAuth } from "@/lib/auth";
import { curtainTo } from "@/lib/curtain";
import { cn } from "@/lib/utils";

const TONES = {
  mint: "bg-(--l-mint) text-(--l-green) hover:bg-[#bfe1d0]",
  dark: "bg-(--l-ink) text-(--l-bg) hover:bg-(--l-green)",
  light: "bg-(--l-bg) text-(--l-green) hover:bg-white",
  lime: "bg-(--l-lime) text-(--l-ink) hover:bg-white",
} as const;

export function StartButton({
  children,
  className,
  tone = "mint",
  arrow = true,
  to = "/",
}: {
  children: ReactNode;
  className?: string;
  tone?: keyof typeof TONES;
  arrow?: boolean;
  to?: string;
}) {
  const { status } = useAuth();
  const router = useRouter();
  const reduce = useReducedMotion();
  const href =
    status === "signed-in"
      ? to
      : to === "/"
        ? "/login"
        : `/login?next=${encodeURIComponent(to)}`;

  const go = (e: MouseEvent<HTMLAnchorElement>) => {
    // Let people open it in a new tab the usual way.
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    const r = e.currentTarget.getBoundingClientRect();
    if (reduce || !curtainTo({ href, x: r.left + r.width / 2, y: r.top + r.height / 2 })) router.push(href);
  };

  return (
    <Link
      href={href}
      onClick={go}
      className={cn(
        "group inline-flex h-11 items-center justify-center gap-2 rounded-full px-5 text-sm font-semibold whitespace-nowrap transition-[background-color,box-shadow,transform] duration-300",
        "outline-none focus-visible:ring-3 focus-visible:ring-(--l-green)/40 active:scale-[0.98]",
        TONES[tone],
        className,
      )}
    >
      {children}
      {arrow && (
        <span className="relative grid size-5 place-items-center overflow-hidden" aria-hidden="true">
          <ArrowRightIcon className="size-4 transition-transform duration-300 group-hover:translate-x-5" />
          <ArrowRightIcon className="absolute size-4 -translate-x-5 transition-transform duration-300 group-hover:translate-x-0" />
        </span>
      )}
    </Link>
  );
}
