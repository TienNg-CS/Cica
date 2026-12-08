import { Suspense } from "react";

import { PageLoading } from "@/components/AuthGate";
import { Builder } from "@/components/Builder";

export default function BuilderPage() {
  return (
    <Suspense fallback={<PageLoading />}>
      <Builder />
    </Suspense>
  );
}
