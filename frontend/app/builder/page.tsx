import { Suspense } from "react";

import { Builder } from "@/components/Builder";

export default function BuilderPage() {
  return (
    <Suspense fallback={<p className="muted">Đang tải...</p>}>
      <Builder />
    </Suspense>
  );
}
