import { redirect } from "next/navigation";
import { Suspense } from "react";

import { PageLoading } from "@/components/AuthGate";
import { LoginClient } from "@/components/LoginClient";
import { safeNextTarget } from "@/lib/routes";
import { getServerUser } from "@/lib/serverApi";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const user = await getServerUser();
  if (user) {
    const params = await searchParams;
    redirect(safeNextTarget(params.next));
  }

  return (
    <Suspense fallback={<PageLoading />}>
      <LoginClient />
    </Suspense>
  );
}
