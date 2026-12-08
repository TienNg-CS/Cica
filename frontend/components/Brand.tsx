import { cn } from "@/lib/utils";

/** Wordmark: a dropper bottle drawn as a label, plus the name. */
export function Brand({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-semibold tracking-tight", className)}>
      <svg viewBox="0 0 24 24" className="size-6 text-primary" aria-hidden="true">
        <rect x="9" y="1.5" width="6" height="4" rx="1.2" fill="currentColor" />
        <path d="M7 8.5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2V20a2.5 2.5 0 0 1-2.5 2.5h-5A2.5 2.5 0 0 1 7 20Z" fill="currentColor" opacity=".18" />
        <path d="M7 8.5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2V20a2.5 2.5 0 0 1-2.5 2.5h-5A2.5 2.5 0 0 1 7 20Z" fill="none" stroke="currentColor" strokeWidth="1.5" />
        <path d="M9.5 12.5h5M9.5 15.5h5M9.5 18.5h3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
      <span>
        Skin<span className="text-primary">Routine</span>
      </span>
    </span>
  );
}
