import { Suspense } from "react";

import { PageLoading } from "@/components/AuthGate";
import { Builder } from "@/components/Builder";
import { getServerFrame, getServerState, requireServerUser } from "@/lib/serverApi";

export default async function BuilderPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const frameId = typeof params.frame === "string" && params.frame ? params.frame : null;
  const query = new URLSearchParams();
  for (const [key, val] of Object.entries(params)) {
    if (typeof val === "string" && val) query.set(key, val);
    else if (Array.isArray(val)) val.forEach((v) => v && query.append(key, v));
  }
  const qs = query.toString();
  await requireServerUser("/builder", qs ? `?${qs}` : "");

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
