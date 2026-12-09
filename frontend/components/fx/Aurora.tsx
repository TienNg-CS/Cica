// Slowly drifting, blurred colour blobs behind hero content. Pure CSS (keyframes in globals.css),
// so it costs nothing in JavaScript and stops when "reduce motion" is on.

import { cn } from "@/lib/utils";

export function Aurora({ className, tone = "brand" }: { className?: string; tone?: "brand" | "soft" }) {
  const blobs =
    tone === "brand"
      ? ["bg-[#7fe0c2]/45", "bg-[#d7f36b]/30", "bg-[#4fb0d9]/35"]
      : ["bg-primary/18", "bg-[#d7f36b]/25 dark:bg-[#d7f36b]/10", "bg-info/18"];
  return (
    <div aria-hidden="true" className={cn("pointer-events-none absolute inset-0 overflow-hidden", className)}>
      <span className={cn("aurora-blob absolute -top-1/4 -left-1/4 size-[70%] rounded-full blur-3xl", blobs[0])} />
      <span className={cn("aurora-blob aurora-blob-2 absolute top-1/4 -right-1/4 size-[60%] rounded-full blur-3xl", blobs[1])} />
      <span className={cn("aurora-blob aurora-blob-3 absolute -bottom-1/3 left-1/5 size-[65%] rounded-full blur-3xl", blobs[2])} />
      {/* Faint lab-paper dot grid, fading out towards the bottom. */}
      <span className="absolute inset-0 bg-[radial-gradient(currentColor_1px,transparent_1px)] [background-size:22px_22px] opacity-[0.07] [mask-image:linear-gradient(to_bottom,black,transparent_85%)]" />
    </div>
  );
}
