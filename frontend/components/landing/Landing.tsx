"use client";

// The Cica landing page (/welcome): hero with the scanned mascot, the pinned "AI guidance" split,
// the scroll-revealed statement, how it works, skin concerns, the closing call and contact.

import { Closing } from "./Closing";
import { Features, SkinConcerns } from "./Features";
import { Hero } from "./Hero";
import { LandingNav } from "./LandingNav";
import { MindfulSection } from "./MindfulSection";
import { PhilosophyReveal } from "./PhilosophyReveal";

export function Landing() {
  return (
    <div className="landing min-h-dvh overflow-x-clip font-sans">
      <LandingNav />
      <main>
        <Hero />
        <MindfulSection />
        <PhilosophyReveal />
        <Features />
        <SkinConcerns />
        <Closing />
      </main>
    </div>
  );
}
