import { cn } from "@/lib/utils";

/** Wordmark: the Cica leaf-and-drop logo plus the name. */
export function Brand({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-semibold tracking-tight", className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/landing/cica-mark.png" alt="" width={28} height={28} className="size-7" />
      <span className="text-[1.05rem] tracking-[-0.03em]">Cica</span>
    </span>
  );
}
