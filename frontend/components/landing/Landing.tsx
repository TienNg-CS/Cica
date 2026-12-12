"use client";

// The Cica landing page (/welcome): the hero with the scanned face, the features on a 3D card
// ring over the leaves, the sample skin report, the brand line on a ring with the philosophy, the
// AI assistant with Cica's twirl, then the closing call and contact.

import { BrandRing } from "./BrandRing";
import { Closing } from "./Closing";
import { Hero } from "./Hero";
import { LandingNav } from "./LandingNav";
import { MindfulSection } from "./MindfulSection";
import { Services } from "./Services";
import { SkinReport } from "./SkinReport";

export function Landing() {
  return (
    <div className="landing min-h-dvh overflow-x-clip font-sans">
      <LandingNav />
      <main>
        <Hero />
        <Services />
        <SkinReport />
        <BrandRing />
        <MindfulSection />
        <Closing />
      </main>
    </div>
  );
}
