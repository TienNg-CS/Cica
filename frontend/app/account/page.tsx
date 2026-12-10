import { AccountClient } from "@/components/AccountClient";
import { getServerState, requireServerUser } from "@/lib/serverApi";
import { normalizeProfile } from "@/lib/types";

export default async function AccountPage({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string }>;
}) {
  const params = await searchParams;
  const tab = typeof params.tab === "string" && params.tab ? `?tab=${encodeURIComponent(params.tab)}` : "";
  await requireServerUser("/account", tab);
  const state = await getServerState();
  return <AccountClient initialProfile={normalizeProfile(state?.profile ?? null)} />;
}
