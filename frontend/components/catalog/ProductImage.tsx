"use client";

import { DropletIcon, DropletsIcon, EyeIcon, FlaskConicalIcon, PipetteIcon, SparklesIcon, SunIcon, WavesIcon, type LucideIcon } from "lucide-react";
import { useState } from "react";

import type { Product } from "@/lib/types";
import { cn } from "@/lib/utils";

const ICONS: Record<string, LucideIcon> = {
  makeup_remover: DropletsIcon,
  cleanser: WavesIcon,
  toner: DropletIcon,
  essence: SparklesIcon,
  serum: PipetteIcon,
  treatment: FlaskConicalIcon,
  eye_cream: EyeIcon,
  moisturizer: DropletIcon,
  sunscreen: SunIcon,
};

/** The product's picture, or a drawing for its category when there is none or it fails to load. */
export function ProductImage({ product, className }: { product: Product; className?: string }) {
  const [failed, setFailed] = useState<string | null>(null);
  const src = product.image_url;
  const Icon = ICONS[product.category] ?? FlaskConicalIcon;
  return (
    <span className={cn("relative grid place-items-center overflow-hidden rounded-lg", src && failed !== src ? "bg-white" : "bg-accent/60", className)}>
      {src && failed !== src ? (
        // eslint-disable-next-line @next/next/no-img-element -- pictures can come from any host
        <img src={src} alt="" loading="lazy" className="absolute inset-0 size-full object-contain p-2" onError={() => setFailed(src)} />
      ) : (
        <Icon className="size-10 text-primary/60" strokeWidth={1.25} aria-hidden="true" />
      )}
    </span>
  );
}
