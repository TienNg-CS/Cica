import { Suspense } from "react";

import { PageLoading } from "@/components/AuthGate";
import { Builder } from "@/components/Builder";
import { getServerFrame, getServerState, requireServerUser } from "@/lib/serverApi";

export default async function BuilderPage({
  searchParams,
}: {
  searchParams: Promise<{ frame?: string }>;
}) {
  const params = await searchParams;
  const frameId = typeof params.frame === "string" && params.frame ? params.frame : null;
  await requireServerUser("/builder", frameId ? `?frame=${encodeURIComponent(frameId)}` : "");

  const [initialFrame, initialState] = await Promise.all([
    frameId ? getServerFrame(frameId) : Promise.resolve(null),
    frameId ? Promise.resolve(null) : getServerState(),
  ]);

  return (
    <Suspense fallback={<PageLoading />}>
      <Builder initialFrame={initialFrame} initialState={initialState} />
    </Suspense>
  );
}
