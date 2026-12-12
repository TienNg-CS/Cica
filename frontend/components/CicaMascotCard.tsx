"use client";

import { ChevronDownIcon, ChevronUpIcon, LeafIcon, SparklesIcon } from "lucide-react";
import dynamic from "next/dynamic";
import { Component, useEffect, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cicaStatusCopy, shouldReduceCicaMotion, type CicaMood } from "@/lib/cicaState";
import { useI18n } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import { cn } from "@/lib/utils";

const CicaCanvas3D = dynamic(() => import("@/components/CicaCanvas3D"), {
  ssr: false,
});

class Cica3DErrorBoundary extends Component<
  { onError: (reason: string) => void; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch() {
    this.props.onError("load");
  }

  render() {
    if (this.state.failed) return null;
    return this.props.children;
  }
}

export interface CicaMascotCardProps {
  mood: CicaMood;
  waveNonce: number;
  isTyping?: boolean;
  variant: "sidebar" | "compact";
}

function moodDotClass(mood: CicaMood): string {
  if (mood === "thinking") return "bg-amber-500 animate-pulse";
  if (mood === "alert") return "bg-destructive";
  return "bg-primary";
}

export function CicaMascotCard({ mood, waveNonce, isTyping = false, variant }: CicaMascotCardProps) {
  const { t, pick } = useI18n();
  const { prefs } = usePrefs();
  const [expanded, setExpanded] = useState(variant === "sidebar");
  const [ready, setReady] = useState(false);
  const [errorReason, setErrorReason] = useState<string | null>(null);
  const [osReducedMotion, setOsReducedMotion] = useState(false);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setOsReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setOsReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const reducedMotion = shouldReduceCicaMotion(osReducedMotion, prefs.motion);

  const statusText = pick(cicaStatusCopy(mood));

  const handleRetry = () => {
    setErrorReason(null);
    setReady(false);
    setRetryKey((k) => k + 1);
  };

  const handleToggle = () => {
    const next = !expanded;
    setExpanded(next);
    if (next) {
      setReady(false);
      setErrorReason(null);
    }
  };

  if (variant === "compact") {
    return (
      <div className="rounded-xl border border-primary/20 bg-gradient-to-br from-accent/40 via-card to-card">
        <div className="flex items-center justify-between gap-2 px-3 py-2">
          <div className="flex min-w-0 items-center gap-2">
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-primary/15 text-primary">
              <LeafIcon className="size-3.5" />
            </span>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 text-xs font-semibold">
                <span>Cica 3D</span>
                <span className={cn("size-2 rounded-full", moodDotClass(mood))} aria-hidden="true" />
              </div>
              <p className="truncate text-xs text-muted-foreground">{statusText}</p>
            </div>
          </div>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            className="h-8 shrink-0 px-2.5 text-xs"
            onClick={handleToggle}
            aria-expanded={expanded}
          >
            {expanded ? t("Thu gọn", "Hide") : t("Xem 3D", "Show 3D")}
            {expanded ? <ChevronUpIcon className="size-3.5" /> : <ChevronDownIcon className="size-3.5" />}
          </Button>
        </div>

        {expanded && (
          <div className="border-t border-border/60 px-3 pt-2 pb-3">
            <StageViewport
              heightClass="h-52"
              mood={mood}
              waveNonce={waveNonce}
              isTyping={isTyping}
              retryKey={retryKey}
              reducedMotion={reducedMotion}
              ready={ready}
              errorReason={errorReason}
              onReady={() => setReady(true)}
              onError={setErrorReason}
              onRetry={handleRetry}
            />
          </div>
        )}
      </div>
    );
  }

  return (
    <Card className="shrink-0 gap-2 overflow-hidden p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold">
          <span className={cn("size-2 rounded-full", moodDotClass(mood))} aria-hidden="true" />
          <span>{t("Trợ lý Cica", "Cica Mascot")}</span>
        </div>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          className="h-7 px-2 text-xs text-muted-foreground"
          onClick={handleToggle}
          aria-expanded={expanded}
          aria-label={expanded ? t("Thu gọn nhân vật Cica", "Collapse Cica mascot") : t("Mở nhân vật Cica", "Expand Cica mascot")}
        >
          {expanded ? <ChevronUpIcon className="size-3.5" /> : <ChevronDownIcon className="size-3.5" />}
        </Button>
      </div>

      {expanded && (
        <StageViewport
          heightClass="h-56"
          mood={mood}
          waveNonce={waveNonce}
          isTyping={isTyping}
          retryKey={retryKey}
          reducedMotion={reducedMotion}
          ready={ready}
          errorReason={errorReason}
          onReady={() => setReady(true)}
          onError={setErrorReason}
          onRetry={handleRetry}
        />
      )}

      <div className="grid gap-0.5 rounded-lg bg-muted/70 px-2.5 py-2">
        <p className="font-medium leading-snug text-foreground">{statusText}</p>
        {expanded && !errorReason && (
          <p className="text-xs text-muted-foreground">
            {reducedMotion
              ? t("Kéo để xoay ngắm Cica", "Drag to rotate Cica")
              : t("Kéo để xoay • Bấm để vẫy tay", "Drag to spin • Click to wave")}
          </p>
        )}
      </div>
    </Card>
  );
}

function StageViewport({
  heightClass,
  mood,
  waveNonce,
  isTyping,
  retryKey,
  reducedMotion,
  ready,
  errorReason,
  onReady,
  onError,
  onRetry,
}: {
  heightClass: string;
  mood: CicaMood;
  waveNonce: number;
  isTyping: boolean;
  retryKey: number;
  reducedMotion: boolean;
  ready: boolean;
  errorReason: string | null;
  onReady: () => void;
  onError: (reason: string) => void;
  onRetry: () => void;
}) {
  const { t } = useI18n();

  if (errorReason) {
    return (
      <div
        className={cn(
          "flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-primary/30 bg-accent/30 px-3 text-center",
          heightClass,
        )}
      >
        <span className="grid size-11 place-items-center rounded-full bg-primary/15 text-primary">
          <SparklesIcon className="size-5" />
        </span>
        <p className="text-xs font-medium text-foreground">
          {errorReason === "load"
            ? t("Chưa tải được nhân vật 3D lúc này", "Could not load the 3D character right now")
            : t("Chưa mở được khung 3D trên trình duyệt này", "3D preview is unavailable in this browser")}
        </p>
        <Button type="button" size="sm" variant="outline" className="h-7 text-xs" onClick={onRetry}>
          {t("Thử tải lại", "Retry")}
        </Button>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-xl border border-primary/15",
        "bg-[radial-gradient(circle_at_50%_38%,color-mix(in_oklab,var(--accent)_75%,transparent)_0%,color-mix(in_oklab,var(--muted)_55%,transparent)_70%,transparent_100%)]",
        heightClass,
      )}
      aria-label={t("Nhân vật trợ lý 3D Cica", "Cica 3D assistant character")}
    >
      <Cica3DErrorBoundary key={retryKey} onError={onError}>
        <CicaCanvas3D
          mood={mood}
          waveNonce={waveNonce}
          isTyping={isTyping}
          reducedMotion={reducedMotion}
          onReady={onReady}
          onError={onError}
        />
      </Cica3DErrorBoundary>
      {!ready && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-2 bg-card/60 backdrop-blur-[2px]">
          <span className="grid size-10 animate-pulse place-items-center rounded-full bg-primary/15 text-primary">
            <LeafIcon className="size-5" />
          </span>
          <span className="text-xs font-medium text-muted-foreground">{t("Đang gọi Cica...", "Summoning Cica...")}</span>
        </div>
      )}
    </div>
  );
}
